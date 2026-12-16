/**
 * DOM ⇄ rich-text conversion for the contenteditable field in the right
 * panel. The stored value is always canonical markup (lib/richText); raw
 * browser HTML never leaves this module.
 *
 * Editor DOM shape: one block (`<div>`, `data-h="1"` for headings) per line,
 * inline `<b>/<i>/<u>`; an empty line is `<div><br></div>`.
 */
import { type Line, type Run, escapeText, parse, serialize } from "../lib/richText";
import type { TextObject } from "./types";

type Style = Pick<Run, "bold" | "italic" | "underline">;

const BLOCK_TAGS = new Set(["div", "p", "h1", "h2", "h3", "h4", "h5", "h6", "li"]);
const HEADING_TAG = /^h[1-6]$/;

function runHtml(run: Run): string {
  let s = escapeText(run.text);
  if (run.underline) s = `<u>${s}</u>`;
  if (run.italic) s = `<i>${s}</i>`;
  if (run.bold) s = `<b>${s}</b>`;
  return s;
}

export function linesToHtml(lines: Line[]): string {
  return lines
    .map((line) => {
      const body = line.runs.map(runHtml).join("") || "<br>";
      return `<div${line.heading ? ' data-h="1"' : ""}>${body}</div>`;
    })
    .join("");
}

function styleOf(el: HTMLElement, parent: Style): Style {
  const tag = el.tagName.toLowerCase();
  const css = el.style;
  const weight = css.fontWeight;
  return {
    bold:
      parent.bold ||
      tag === "b" ||
      tag === "strong" ||
      weight === "bold" ||
      weight === "bolder" ||
      Number(weight) >= 600,
    italic: parent.italic || tag === "i" || tag === "em" || css.fontStyle === "italic",
    underline:
      parent.underline ||
      tag === "u" ||
      css.textDecoration.includes("underline") ||
      css.textDecorationLine.includes("underline"),
  };
}

export function domToLines(root: HTMLElement): Line[] {
  const lines: Line[] = [];
  let cur: Line | null = null;
  const ensure = (heading: boolean): Line => (cur ??= { heading, runs: [] });
  const end = () => {
    if (cur) lines.push(cur);
    cur = null;
  };

  const walk = (node: Node, style: Style, heading: boolean) => {
    if (node.nodeType === Node.TEXT_NODE) {
      const text = (node.textContent ?? "").replace(/\u00a0/g, " ");
      if (text) ensure(heading).runs.push({ text, ...style });
      return;
    }
    if (node.nodeType !== Node.ELEMENT_NODE) return;
    const el = node as HTMLElement;
    const tag = el.tagName.toLowerCase();
    if (tag === "br") {
      const parentTag = el.parentElement?.tagName.toLowerCase() ?? "";
      const lastInBlock = !el.nextSibling && el.parentElement !== root && BLOCK_TAGS.has(parentTag);
      ensure(heading);
      if (!lastInBlock) end();
      return;
    }
    if (BLOCK_TAGS.has(tag)) {
      end();
      const h = el.dataset.h === "1" || HEADING_TAG.test(tag);
      el.childNodes.forEach((child) => walk(child, style, h));
      ensure(h);
      end();
      return;
    }
    const next = styleOf(el, style);
    el.childNodes.forEach((child) => walk(child, next, heading));
  };

  root.childNodes.forEach((child) =>
    walk(child, { bold: false, italic: false, underline: false }, false),
  );
  end();
  if (lines.length === 0) lines.push({ heading: false, runs: [] });
  // Canonicalise (merge equal neighbours, drop empty runs).
  return parse(serialize(lines));
}

/** Patch that turns a plain text object into a rich one: text escaped,
 *  object-level bold/italic folded into every line, object fields reset. */
export function convertToRich(
  obj: Pick<TextObject, "text" | "fontWeight" | "fontStyle">,
): Partial<TextObject> {
  const bold = obj.fontWeight === "bold";
  const italic = obj.fontStyle === "italic";
  const lines = parse(escapeText(obj.text)).map((line) => ({
    ...line,
    runs: line.runs.map((r) => ({ ...r, bold: r.bold || bold, italic: r.italic || italic })),
  }));
  return { rich: true, text: serialize(lines), fontWeight: "normal", fontStyle: "normal" };
}

export function clampSelection(length: number, a: number, b: number): [number, number] {
  const lo = Math.max(0, Math.min(length, Math.min(a, b)));
  const hi = Math.max(0, Math.min(length, Math.max(a, b)));
  return [lo, hi];
}

/** Select [start, end) of the editor's plain text (line breaks count as 1),
 *  e.g. to re-apply a textarea selection after converting to rich. */
export function selectPlainRange(root: HTMLElement, start: number, end: number): void {
  const points: { node: Text; offset: number }[] = [];
  let pos = 0;
  let found: { node: Node; offset: number } | null = null;
  let foundEnd: { node: Node; offset: number } | null = null;
  const blocks = Array.from(root.children);
  blocks.forEach((block, bi) => {
    if (bi > 0) pos += 1; // the "\n" between lines
    const walker = document.createTreeWalker(block, NodeFilter.SHOW_TEXT);
    for (let n = walker.nextNode(); n; n = walker.nextNode()) {
      const text = n as Text;
      const len = text.data.length;
      if (!found && start <= pos + len) found = { node: text, offset: start - pos };
      if (!foundEnd && end <= pos + len) foundEnd = { node: text, offset: end - pos };
      points.push({ node: text, offset: pos });
      pos += len;
    }
  });
  const last = points[points.length - 1];
  const fallback = last
    ? { node: last.node, offset: last.node.data.length }
    : { node: root, offset: 0 };
  const range = document.createRange();
  const s = found ?? fallback;
  const e = foundEnd ?? fallback;
  range.setStart(s.node, Math.max(0, s.offset));
  range.setEnd(e.node, Math.max(0, e.offset));
  const sel = window.getSelection();
  sel?.removeAllRanges();
  sel?.addRange(range);
}
