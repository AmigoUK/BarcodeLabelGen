/**
 * Printer language per printer (F42): what the connector sends to it.
 * "system" is a regular (A4/office) printer that takes no raw label data.
 */

export type PrinterLanguage = "zpl" | "tspl" | "tpcl" | "system";

export const PRINTER_LANGUAGES: PrinterLanguage[] = ["zpl", "tpcl", "tspl", "system"];

export type PrinterSetting = { printer_name: string; language: PrinterLanguage };

type PrinterInfo = { name: string; driver?: string; kind?: "network" | "file" | "local" };

const RULES: [RegExp, PrinterLanguage][] = [
  [/\b(zdesigner|zebra)\b/i, "zpl"],
  [/\b(toshiba|tec|b-ex\w*|b-fv\w*|b-sx\w*)\b/i, "tpcl"],
  [/\btsc\b/i, "tspl"],
];

/** Best guess from the queue / driver name. Network (port 9100) and file
 * printers keep today's behaviour (ZPL); unknown local queues are treated as
 * regular printers so raw ZPL is never sent to an office printer. */
// Office copiers from label-printer brands (Toshiba e-STUDIO) take PCL/PS.
const OFFICE = /\b(e-studio|universal printer)\b/i;

export function suggestLanguage(p: PrinterInfo): PrinterLanguage {
  const haystack = `${p.name} ${p.driver ?? ""}`;
  if (OFFICE.test(haystack)) return "system";
  for (const [re, lang] of RULES) if (re.test(haystack)) return lang;
  return p.kind === "local" ? "system" : "zpl";
}

export function resolveLanguage(
  saved: PrinterSetting[] | undefined,
  p: PrinterInfo,
): PrinterLanguage {
  return saved?.find((s) => s.printer_name === p.name)?.language ?? suggestLanguage(p);
}

/** Connectors before 0.8.0 report no `languages` and only print ZPL. */
export function agentSupports(
  agent: { languages?: string[] | undefined },
  lang: PrinterLanguage,
): boolean {
  return (agent.languages ?? ["zpl"]).includes(lang);
}
