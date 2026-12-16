import { describe, expect, it } from "vitest";
import { TEMPLATE_NAME_MAX, normalizeTemplateName } from "./templateName";

describe("normalizeTemplateName", () => {
  it("trims surrounding whitespace", () =>
    expect(normalizeTemplateName("  Chleb żytni  ")).toBe("Chleb żytni"));
  it("collapses internal newlines/tabs to single spaces", () =>
    expect(normalizeTemplateName("Etykieta\n\t50×30")).toBe("Etykieta 50×30"));
  it("rejects empty and whitespace-only names", () => {
    expect(normalizeTemplateName("")).toBeNull();
    expect(normalizeTemplateName("   ")).toBeNull();
  });
  it("rejects names over the backend limit of 200 chars", () => {
    expect(TEMPLATE_NAME_MAX).toBe(200);
    expect(normalizeTemplateName("a".repeat(200))).toBe("a".repeat(200));
    expect(normalizeTemplateName("a".repeat(201))).toBeNull();
  });
});
