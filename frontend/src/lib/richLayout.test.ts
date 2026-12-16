import { describe, expect, it } from "vitest";
import vectors from "../../../docs/fixtures/rich-text-vectors.json";
import { type Layout, layoutRich } from "./richLayout";
import { parse } from "./richText";

const fakeMeasure = (text: string, bold: boolean, _italic: boolean, size: number) =>
  text.length * size * (bold ? 0.6 : 0.5);

function closeTo(actual: unknown, expected: unknown, path = "$"): void {
  if (typeof expected === "number") {
    expect(actual, path).toBeCloseTo(expected, 6);
  } else if (Array.isArray(expected)) {
    expect(Array.isArray(actual), path).toBe(true);
    expect((actual as unknown[]).length, path).toBe(expected.length);
    expected.forEach((e, i) => closeTo((actual as unknown[])[i], e, `${path}[${i}]`));
  } else if (expected && typeof expected === "object") {
    const a = actual as Record<string, unknown>;
    expect(Object.keys(a).sort(), path).toEqual(Object.keys(expected).sort());
    for (const [k, v] of Object.entries(expected)) closeTo(a[k], v, `${path}.${k}`);
  } else {
    expect(actual, path).toBe(expected);
  }
}

const toVectorShape = (l: Layout) => ({ font_size: l.fontSize, fits: l.fits, lines: l.lines });

describe("layoutRich (shared vectors, canvas has no auto-fit)", () => {
  const cases = vectors.layout.filter((c) => c.auto_fit === null);
  it.each(cases)("$name", (c) => {
    const layout = layoutRich(parse(c.markup), {
      fontSize: c.font_size,
      width: c.width ?? undefined,
      height: c.height ?? undefined,
      align: c.align as "left" | "center" | "right",
      measure: fakeMeasure,
    });
    closeTo(toVectorShape(layout), c.expected);
  });
});
