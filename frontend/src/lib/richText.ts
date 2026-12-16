/**
 * Rich-text core: the tiny markup used by `rich` text objects.
 *
 * Grammar (anything else is literal text):
 *  - inline `<b>`, `<i>`, `<u>` — nestable in any order;
 *  - a line starting with `<h>` is a heading; a trailing `</h>` is dropped;
 *  - entities `&lt;` `&gt;` `&amp;`.
 *
 * Lenient, never throws. Mirrors backend/app/services/rich_text.py; both are
 * pinned to docs/fixtures/rich-text-vectors.json.
 */

export type Run = { text: string; bold: boolean; italic: boolean; underline: boolean };
export type Line = { heading: boolean; runs: Run[] };

const TOKEN_RE = /<(\/?)([biu])>|&(lt|gt|amp);/g;
const ENTITIES: Record<string, string> = { lt: "<", gt: ">", amp: "&" };
const H_OPEN = "<h>";
const H_CLOSE = "</h>";

const sameStyle = (a: Run, b: Run) =>
  a.bold === b.bold && a.italic === b.italic && a.underline === b.underline;

function normalizeRuns(runs: Run[]): Run[] {
  const out: Run[] = [];
  for (const run of runs) {
    if (!run.text) continue;
    const last = out[out.length - 1];
    if (last && sameStyle(last, run)) out[out.length - 1] = { ...last, text: last.text + run.text };
    else out.push({ ...run });
  }
  return out;
}

function parseLine(raw: string): Line {
  const heading = raw.startsWith(H_OPEN);
  let content = raw;
  if (heading) {
    content = raw.slice(H_OPEN.length);
    if (content.endsWith(H_CLOSE)) content = content.slice(0, -H_CLOSE.length);
  }
  const depth: Record<string, number> = { b: 0, i: 0, u: 0 };
  const runs: Run[] = [];
  let buf = "";
  const flush = () => {
    if (buf) {
      runs.push({ text: buf, bold: depth.b > 0, italic: depth.i > 0, underline: depth.u > 0 });
      buf = "";
    }
  };
  let pos = 0;
  for (const m of content.matchAll(TOKEN_RE)) {
    const start = m.index ?? 0;
    buf += content.slice(pos, start);
    pos = start + m[0].length;
    const [, closing, tag, entity] = m;
    if (entity) {
      buf += ENTITIES[entity];
      continue;
    }
    flush();
    if (closing) {
      if (depth[tag] > 0) depth[tag] -= 1;
    } else {
      depth[tag] += 1;
    }
  }
  buf += content.slice(pos);
  flush();
  return { heading, runs: normalizeRuns(runs) };
}

export function parse(markup: string): Line[] {
  return markup.split("\n").map(parseLine);
}

export function escapeText(text: string): string {
  return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function serializeRun(run: Run): string {
  let s = escapeText(run.text);
  if (run.underline) s = `<u>${s}</u>`;
  if (run.italic) s = `<i>${s}</i>`;
  if (run.bold) s = `<b>${s}</b>`;
  return s;
}

export function serialize(lines: Line[]): string {
  return lines
    .map((line) => {
      const body = normalizeRuns(line.runs).map(serializeRun).join("");
      return line.heading ? `${H_OPEN}${body}${H_CLOSE}` : body;
    })
    .join("\n");
}

export const linePlain = (line: Line): string => line.runs.map((r) => r.text).join("");

export function stripToPlain(markup: string): string {
  return parse(markup).map(linePlain).join("\n");
}

const escapeRegExp = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

/** Case-insensitive whole-word alternation over all forms, longest first. */
export function compileTerms(forms: string[]): RegExp | null {
  const cleaned = [...new Set(forms.map((f) => f.trim().toLowerCase()).filter(Boolean))].sort(
    (a, b) => b.length - a.length,
  );
  if (cleaned.length === 0) return null;
  const alts = cleaned.map((f) => f.split(/\s+/).map(escapeRegExp).join("\\s+"));
  return new RegExp(`(?<![\\p{L}\\p{N}])(?:${alts.join("|")})(?![\\p{L}\\p{N}])`, "giu");
}

/** Bold every match; never removes bold. Matches on each line's plain text. */
export function applyEmphasis(lines: Line[], re: RegExp | null): Line[] {
  if (!re) return lines;
  return lines.map((line) => {
    const plain = linePlain(line);
    const mask = new Array<boolean>(plain.length).fill(false);
    let any = false;
    for (const m of plain.matchAll(re)) {
      const start = m.index ?? 0;
      for (let k = start; k < start + m[0].length; k++) mask[k] = true;
      any = true;
    }
    if (!any) return line;
    const pieces: Run[] = [];
    let offset = 0;
    for (const run of line.runs) {
      let start = 0;
      for (let k = 1; k <= run.text.length; k++) {
        if (k === run.text.length || mask[offset + k] !== mask[offset + start]) {
          pieces.push({
            ...run,
            text: run.text.slice(start, k),
            bold: run.bold || mask[offset + start],
          });
          start = k;
        }
      }
      offset += run.text.length;
    }
    return { heading: line.heading, runs: normalizeRuns(pieces) };
  });
}

/** Column / date key of a {{...}} body. In rich markup, tags (formatting
 *  applied to part of a field) and entities are not part of the column
 *  name; plain text is taken literally. Mirrors rich_text.placeholder_key. */
export function placeholderKey(raw: string, rich: boolean): string {
  if (!rich) return raw.trim();
  return raw
    .replace(/<\/?[biuh]>/g, "")
    .replace(/&(lt|gt|amp);/g, (_, e: string) => (e === "lt" ? "<" : e === "gt" ? ">" : "&"))
    .trim();
}
