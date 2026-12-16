import { describe, expect, it } from "vitest";
import { agentSupports, resolveLanguage, suggestLanguage } from "./printerLanguage";

describe("suggestLanguage", () => {
  it.each([
    [{ name: "ZDesigner GK420d", kind: "local" as const }, "zpl"],
    [{ name: "Etykiety", driver: "ZDesigner ZD421-203dpi ZPL", kind: "local" as const }, "zpl"],
    [{ name: "TOSHIBA B-EX4D2", kind: "local" as const }, "tpcl"],
    [{ name: "Magazyn", driver: "TEC B-EX4D2 (203 dpi)", kind: "local" as const }, "tpcl"],
    [{ name: "TSC TE210", kind: "local" as const }, "tspl"],
    [{ name: "HP LaserJet M404", kind: "local" as const }, "system"],
    [
      { name: "Brother HL-L2350DW", driver: "Brother HL-L2350DW series", kind: "local" as const },
      "system",
    ],
    [{ name: "zd421-lan", kind: "network" as const }, "zpl"],
    [{ name: "spool", kind: "file" as const }, "zpl"],
    [{ name: "unknown" }, "zpl"],
  ])("%o → %s", (printer, expected) => {
    expect(suggestLanguage(printer)).toBe(expected);
  });

  it("treats Toshiba office copiers (e-STUDIO) as regular printers", () => {
    expect(
      suggestLanguage({
        name: "TOSHIBA e-STUDIO2515AC",
        driver: "TOSHIBA Universal Printer 2",
        kind: "local",
      }),
    ).toBe("system");
  });

  it("does not take 'tec' inside other words", () => {
    expect(suggestLanguage({ name: "Protected office printer", kind: "local" })).toBe("system");
  });
});

describe("resolveLanguage", () => {
  it("prefers the saved setting over the suggestion", () => {
    const saved = [{ printer_name: "HP LaserJet", language: "zpl" as const }];
    expect(resolveLanguage(saved, { name: "HP LaserJet", kind: "local" })).toBe("zpl");
    expect(resolveLanguage(saved, { name: "Other", kind: "local" })).toBe("system");
  });
});

describe("agentSupports", () => {
  it("treats a connector without a languages list as ZPL-only", () => {
    expect(agentSupports({ languages: undefined }, "zpl")).toBe(true);
    expect(agentSupports({ languages: undefined }, "tpcl")).toBe(false);
    expect(agentSupports({ languages: ["zpl", "tspl", "tpcl"] }, "tpcl")).toBe(true);
  });
});
