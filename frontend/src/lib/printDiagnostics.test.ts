import { describe, expect, it } from "vitest";

import { buildLocalReport, clientSection, redactZpl, summarizeZpl } from "./printDiagnostics";

const GFA = "^FO1,1^GFA,282,282,6,:Z64:" + "A".repeat(500) + ":386D^FS";

describe("print diagnostics", () => {
  it("elides graphic data and truncates", () => {
    expect(redactZpl("^XA" + GFA + "^XZ")).toContain(":Z64:<500 chars elided>:386D");
    const long = redactZpl("^XA^FD" + "x".repeat(30_000) + "^FS^XZ", 1000);
    expect(long.length).toBeLessThan(1200);
    expect(long).toContain("truncated");
  });

  it("summarizes the payload", () => {
    expect(summarizeZpl("^XA^CI28" + GFA + "^PQ3^XZ\n^XA^FDa\nb^FS^XZ")).toEqual({
      labels: 2,
      graphics: 1,
      pq: true,
      ci: "28",
      lineBreaksInFd: true,
    });
  });

  it("client section names browser, origin and expected connector", () => {
    const s = clientSection({
      now: new Date("2026-12-16T12:00:00Z"),
      userAgent: "Mozilla/5.0 (Windows NT 10.0)",
      origin: "https://blg.example",
      appVersion: "0.28.0",
      currentConnector: "0.7.0",
    });
    expect(s).toContain("== Browser ==");
    expect(s).toContain("Mozilla/5.0 (Windows NT 10.0)");
    expect(s).toContain("https://blg.example");
    expect(s).toContain("expected connector: 0.7.0");
    expect(s).toContain("2026-12-16T12:00:00.000Z");
  });

  it("local fast-path report carries the error, agent and ZPL", () => {
    const r = buildLocalReport({
      error: "printer ZDesigner GK420d (local queue): The data is invalid.",
      printer: "ZDesigner GK420d",
      copies: 2,
      zpl: "^XA^FDx^FS^XZ",
      agent: {
        version: "0.6.1",
        platform: "windows/amd64",
        printers: [
          {
            name: "ZDesigner GK420d",
            host: "",
            port: 9100,
            kind: "local",
            driver: "ZDesigner GK420d",
          },
        ],
      },
    });
    for (const part of [
      "BarcodeLabelGen print diagnostics (local connector)",
      "connector: 0.6.1  platform: windows/amd64",
      "ZDesigner GK420d [local] driver=ZDesigner GK420d",
      "The data is invalid.",
      "copies: 2",
      "labels: 1",
      "^XA^FDx^FS^XZ",
    ]) {
      expect(r).toContain(part);
    }
  });
});
