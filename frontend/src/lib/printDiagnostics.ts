/**
 * Copyable print diagnostics. The server builds the device / job part
 * (GET /api/devices/:id/diagnostics); the browser adds its own section, and
 * builds the whole report for the local fast path (no server job exists).
 * Mirrors backend/app/services/print_diagnostics.py for ZPL redaction.
 */
import { api } from "./api";
import { APP_VERSION } from "./appVersion";
import { CURRENT_CONNECTOR_VERSION } from "./connectorVersion";
import type { LocalPrinter } from "./localAgent";

export const ZPL_LIMIT = 20_000;

export function redactZpl(zpl: string, limit = ZPL_LIMIT): string {
  let out = zpl
    .replace(
      /(:Z64:)([A-Za-z0-9+/=]+)(:[0-9A-Fa-f]{4})/g,
      (_m, a: string, d: string, c: string) => `${a}<${d.length} chars elided>${c}`,
    )
    .replace(
      /(\^GFA,\d+,\d+,\d+,)([0-9A-Fa-f]{64,})/g,
      (_m, a: string, d: string) => `${a}<${d.length} hex chars elided>`,
    );
  if (out.length > limit) {
    out = `${out.slice(0, limit)}\n… [truncated, ${out.length - limit} more chars]`;
  }
  return out;
}

export function summarizeZpl(zpl: string) {
  const upper = zpl.toUpperCase();
  const count = (needle: string) => upper.split(needle).length - 1;
  const ci = /\^CI(\d+)/i.exec(zpl);
  const lineBreaksInFd = [...zpl.matchAll(/\^FD([\s\S]*?)\^FS/g)].some((m) => m[1].includes("\n"));
  return {
    labels: count("^XA"),
    graphics: count("^GF"),
    pq: upper.includes("^PQ"),
    ci: ci ? ci[1] : null,
    lineBreaksInFd,
  };
}

export function clientSection(info: {
  now: Date;
  userAgent: string;
  origin: string;
  appVersion: string;
  currentConnector: string | null;
}): string {
  return [
    "== Browser ==",
    `time: ${info.now.toISOString()}  app (frontend): ${info.appVersion}`,
    `origin: ${info.origin}`,
    `user agent: ${info.userAgent}`,
    `expected connector: ${info.currentConnector ?? "unknown"}`,
    "",
  ].join("\n");
}

function currentClientSection(): string {
  return clientSection({
    now: new Date(),
    userAgent: navigator.userAgent,
    origin: window.location.origin,
    appVersion: APP_VERSION,
    currentConnector: CURRENT_CONNECTOR_VERSION,
  });
}

export type DiagnosticsPrinter = LocalPrinter & { driver?: string };

function printerLine(p: DiagnosticsPrinter): string {
  const kind = p.kind ?? "network";
  const parts = [`  - ${p.name} [${kind}]`];
  if (kind !== "local" && p.host) parts.push(`${p.host}:${p.port || 9100}`);
  if (p.driver) parts.push(`driver=${p.driver}`);
  return parts.join(" ");
}

export function buildLocalReport(input: {
  error: string;
  printer: string;
  copies: number;
  zpl: string;
  agent: { version?: string; platform?: string; printers: DiagnosticsPrinter[] } | null;
}): string {
  const s = summarizeZpl(input.zpl);
  const agent = input.agent;
  return [
    "BarcodeLabelGen print diagnostics (local connector)",
    "",
    "== Local connector ==",
    `connector: ${agent?.version ?? "unknown"}  platform: ${agent?.platform ?? "unknown"}`,
    `printers (${agent?.printers.length ?? 0}):`,
    ...(agent?.printers ?? []).map(printerLine),
    "",
    "== Print ==",
    `printer: ${input.printer}  copies: ${input.copies}`,
    `error: ${input.error}`,
    `payload: ${new TextEncoder().encode(input.zpl).length} bytes, labels: ${s.labels}, ` +
      `graphics (^GF): ${s.graphics}, ^PQ: ${s.pq}, ^CI: ${s.ci ?? "-"}, ` +
      `raw line breaks in ^FD: ${s.lineBreaksInFd}`,
    "--- ZPL (graphic data elided) ---",
    redactZpl(input.zpl),
    "--- end ZPL ---",
    "",
  ].join("\n");
}

/** Full report text for a device (and optionally one of its jobs). */
export async function fetchDeviceReport(deviceId: number, jobId?: number): Promise<string> {
  const q = jobId !== undefined ? `?job_id=${jobId}` : "";
  const { report } = await api<{ report: string }>(`/api/devices/${deviceId}/diagnostics${q}`);
  return `${report}\n${currentClientSection()}`;
}

export function withClientSection(report: string): string {
  return `${report}\n${currentClientSection()}`;
}
