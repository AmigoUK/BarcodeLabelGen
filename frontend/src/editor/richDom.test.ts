// @vitest-environment jsdom
import { describe, expect, it } from "vitest";
import vectors from "../../../docs/fixtures/rich-text-vectors.json";
import { parse, serialize } from "../lib/richText";
import {
  clampSelection,
  convertToRich,
  domToLines,
  linesToHtml,
  selectPlainRange,
} from "./richDom";

const el = (html: string) => {
  const d = document.createElement("div");
  d.innerHTML = html;
  return d;
};

describe("linesToHtml ⇄ domToLines", () => {
  it.each(vectors.parse)("round-trips $markup", ({ markup }) => {
    const lines = parse(markup);
    expect(domToLines(el(linesToHtml(lines)))).toEqual(lines);
  });

  it("escapes text in HTML", () => {
    expect(linesToHtml(parse("&lt;b&gt;"))).toBe("<div>&lt;b&gt;</div>");
  });

  it("reads Chrome-style inline CSS", () => {
    const lines = domToLines(
      el(
        '<div>a<span style="font-weight: bold">b</span><span style="font-style: italic">c</span><span style="text-decoration: underline">d</span></div>',
      ),
    );
    expect(serialize(lines)).toBe("a<b>b</b><i>c</i><u>d</u>");
  });

  it("treats strong/em and pasted paragraphs", () => {
    expect(serialize(domToLines(el("<p><strong>x</strong></p><p><em>y</em></p>")))).toBe(
      "<b>x</b>\n<i>y</i>",
    );
  });

  it("handles bare text at root, <br> line breaks and nbsp", () => {
    expect(serialize(domToLines(el("first<div>second<br>third</div>")))).toBe(
      "first\nsecond\nthird",
    );
    expect(serialize(domToLines(el("<div>a&nbsp;b</div>")))).toBe("a b");
  });

  it("keeps empty lines from <div><br></div>", () => {
    expect(serialize(domToLines(el("<div>a</div><div><br></div><div>b</div>")))).toBe("a\n\nb");
  });

  it("returns one empty line for an empty editor", () => {
    expect(domToLines(el(""))).toEqual([{ heading: false, runs: [] }]);
  });

  it("marks data-h lines as headings", () => {
    expect(serialize(domToLines(el('<div data-h="1">T</div><div>b</div>')))).toBe("<h>T</h>\nb");
  });
});

describe("convertToRich", () => {
  it("escapes text and folds object-level styles into the markup", () => {
    expect(convertToRich({ text: "a<b", fontWeight: "bold", fontStyle: "normal" })).toEqual({
      rich: true,
      text: "<b>a&lt;b</b>",
      fontWeight: "normal",
      fontStyle: "normal",
    });
  });
  it("wraps every line (tags never span lines)", () => {
    expect(convertToRich({ text: "a\nb", fontStyle: "italic" }).text).toBe("<i>a</i>\n<i>b</i>");
  });
  it("plain object stays unstyled", () => {
    expect(convertToRich({ text: "x" }).text).toBe("x");
  });
});

describe("selection helpers", () => {
  it("clamps and orders offsets", () => {
    expect(clampSelection(3, 5, -1)).toEqual([0, 3]);
    expect(clampSelection(10, 4, 2)).toEqual([2, 4]);
  });
  it("selects a plain-text range across lines (newline counts as 1)", () => {
    const root = el(linesToHtml(parse("ab <b>cd</b>\nef")));
    document.body.appendChild(root);
    selectPlainRange(root, 3, 7);
    expect(window.getSelection()?.toString().replace(/\n/g, "|")).toMatch(/^cd(\|)?e$/);
    root.remove();
  });
});
