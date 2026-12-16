import { describe, expect, it } from "vitest";
import { richLinesFor } from "./richLines";
import { serialize } from "./richText";

describe("richLinesFor", () => {
  it("takes plain text literally (no markup injection)", () => {
    const lines = richLinesFor({ text: "Milk <b>2%</b>", boldAllergens: true }, []);
    expect(lines[0].runs).toEqual([
      { text: "Milk <b>2%</b>", bold: false, italic: false, underline: false },
    ]);
  });
  it("parses markup for rich objects", () => {
    expect(serialize(richLinesFor({ text: "a <b>b</b>", rich: true }, []))).toBe("a <b>b</b>");
  });
  it("applies object-level bold/italic as base style", () => {
    const lines = richLinesFor(
      { text: "x", rich: true, fontWeight: "bold", fontStyle: "italic" },
      [],
    );
    expect(lines[0].runs[0]).toMatchObject({ bold: true, italic: true });
  });
  it("emphasises only when boldAllergens is on", () => {
    expect(serialize(richLinesFor({ text: "milk", rich: true }, ["milk"]))).toBe("milk");
    expect(serialize(richLinesFor({ text: "milk", boldAllergens: true }, ["milk"]))).toBe(
      "<b>milk</b>",
    );
  });
});
