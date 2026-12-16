import { describe, expect, it } from "vitest";
import vectors from "../../../docs/fixtures/rich-text-vectors.json";
import {
  placeholderKey,
  type Line,
  applyEmphasis,
  compileTerms,
  escapeText,
  parse,
  serialize,
  stripToPlain,
} from "./richText";

describe("rich text vectors (shared with backend)", () => {
  it.each(vectors.parse)("parse $markup", ({ markup, lines }) => {
    expect(parse(markup)).toEqual(lines);
  });
  it.each(vectors.serialize)("serialize → $markup", ({ lines, markup }) => {
    expect(serialize(lines as Line[])).toBe(markup);
  });
  it.each(vectors.escape)("escape $text", ({ text, escaped }) => {
    expect(escapeText(text)).toBe(escaped);
  });
  it.each(vectors.strip)("strip $markup", ({ markup, plain }) => {
    expect(stripToPlain(markup)).toBe(plain);
  });
  it.each(vectors.emphasis)("emphasis $markup", ({ markup, forms, expected }) => {
    expect(serialize(applyEmphasis(parse(markup), compileTerms(forms)))).toBe(expected);
  });
});

describe("compileTerms", () => {
  it("returns null for no usable forms", () => {
    expect(compileTerms([])).toBeNull();
    expect(compileTerms(["  ", ""])).toBeNull();
  });
  it("is reusable across calls (no stale lastIndex)", () => {
    const re = compileTerms(["milk"]);
    const a = serialize(applyEmphasis(parse("milk"), re));
    const b = serialize(applyEmphasis(parse("milk"), re));
    expect(a).toBe(b);
  });
});

describe("placeholderKey (shared vectors)", () => {
  for (const c of vectors.placeholder_key) {
    it(`${c.rich ? "rich" : "plain"}: ${c.raw}`, () => {
      expect(placeholderKey(c.raw, c.rich)).toBe(c.key);
    });
  }
});
