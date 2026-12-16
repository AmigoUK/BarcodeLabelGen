/**
 * Line layout for rich text blocks — mirror of
 * backend/app/services/rich_layout.py without auto-fit (the canvas renders
 * at fontSize, like plain text). Pinned to the `layout` vectors in
 * docs/fixtures/rich-text-vectors.json.
 */
import type { Line, Run } from "./richText";

export const HEADING_RATIO = 1.4;
export const LINE_HEIGHT = 1.2;

export type Measure = (text: string, bold: boolean, italic: boolean, size: number) => number;

export type Segment = {
  x: number;
  text: string;
  bold: boolean;
  italic: boolean;
  underline: boolean;
  width: number;
};
export type LaidLine = {
  top: number;
  size: number;
  height: number;
  width: number;
  segments: Segment[];
};
export type Layout = { fontSize: number; fits: boolean; lines: LaidLine[] };

export type LayoutOptions = {
  fontSize: number;
  width?: number;
  height?: number;
  align: "left" | "center" | "right";
  measure: Measure;
};

const sameStyle = (a: Run, b: Run) =>
  a.bold === b.bold && a.italic === b.italic && a.underline === b.underline;

function splitWords(runs: Run[], forceBold: boolean): { words: Run[][]; spaces: Run[] } {
  const words: Run[][] = [[]];
  const spaces: Run[] = [];
  for (const run of runs) {
    const style = { bold: run.bold || forceBold, italic: run.italic, underline: run.underline };
    run.text.split(" ").forEach((part, k) => {
      if (k > 0) {
        spaces.push({ text: " ", ...style });
        words.push([]);
      }
      if (part) words[words.length - 1].push({ text: part, ...style });
    });
  }
  return { words, spaces };
}

function merge(pieces: Run[]): Run[] {
  const out: Run[] = [];
  for (const p of pieces) {
    const last = out[out.length - 1];
    if (last && sameStyle(last, p)) out[out.length - 1] = { ...last, text: last.text + p.text };
    else if (p.text) out.push({ ...p });
  }
  return out;
}

export function layoutRich(lines: Line[], opts: LayoutOptions): Layout {
  const { fontSize, width, height, align, measure } = opts;
  const piecesWidth = (pieces: Run[], size: number) =>
    pieces.reduce((acc, p) => acc + measure(p.text, p.bold, p.italic, size), 0);

  const laid: LaidLine[] = [];
  let top = 0;
  for (const line of lines) {
    const size = fontSize * (line.heading ? HEADING_RATIO : 1);
    const lineHeight = size * LINE_HEIGHT;
    const { words, spaces } = splitWords(line.runs, line.heading);

    const rows: Run[][] = [];
    let current: Run[] = [...words[0]];
    let currentW = piecesWidth(current, size);
    for (let k = 1; k < words.length; k++) {
      const space = spaces[k - 1];
      const word = words[k];
      const spaceW = measure(space.text, space.bold, space.italic, size);
      const wordW = piecesWidth(word, size);
      if (width !== undefined && currentW + spaceW + wordW > width) {
        rows.push(current);
        current = [...word];
        currentW = wordW;
      } else {
        current = [...current, space, ...word];
        currentW += spaceW + wordW;
      }
    }
    rows.push(current);

    for (const row of rows) {
      const merged = merge(row);
      const widths = merged.map((p) => measure(p.text, p.bold, p.italic, size));
      const rowW = widths.reduce((a, b) => a + b, 0);
      let x = 0;
      if (width !== undefined && align === "center") x = (width - rowW) / 2;
      else if (width !== undefined && align === "right") x = width - rowW;
      const segments: Segment[] = merged.map((p, i) => {
        const seg = {
          x,
          text: p.text,
          bold: p.bold,
          italic: p.italic,
          underline: p.underline,
          width: widths[i],
        };
        x += widths[i];
        return seg;
      });
      laid.push({ top, size, height: lineHeight, width: rowW, segments });
      top += lineHeight;
    }
  }

  const tooWide = width !== undefined && laid.some((l) => l.width > width + 1e-9);
  const tooTall = height !== undefined && laid.reduce((a, l) => a + l.height, 0) > height + 1e-9;
  return { fontSize, fits: !tooWide && !tooTall, lines: laid };
}
