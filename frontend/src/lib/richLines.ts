import type { TextObject } from "../editor/types";
import { type Line, applyEmphasis, compileTerms, escapeText, parse } from "./richText";

/** Lines to draw: markup (or literal text) + object-level style + emphasis. */
export function richLinesFor(
  obj: Pick<TextObject, "text" | "rich" | "boldAllergens" | "fontWeight" | "fontStyle">,
  forms: string[],
): Line[] {
  const baseBold = obj.fontWeight === "bold";
  const baseItalic = obj.fontStyle === "italic";
  let lines = parse(obj.rich ? obj.text : escapeText(obj.text));
  if (baseBold || baseItalic) {
    lines = lines.map((l) => ({
      ...l,
      runs: l.runs.map((r) => ({ ...r, bold: r.bold || baseBold, italic: r.italic || baseItalic })),
    }));
  }
  return obj.boldAllergens ? applyEmphasis(lines, compileTerms(forms)) : lines;
}
