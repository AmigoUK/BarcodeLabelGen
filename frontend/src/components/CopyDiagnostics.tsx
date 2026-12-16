import { useState } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "./ui/Button";

/**
 * "Diagnostics — copy log": builds a plain-text report and copies it to the
 * clipboard. The report is also shown in a read-only box so it can be copied
 * by hand where the Clipboard API is unavailable (plain-http LAN origins).
 */
export function CopyDiagnostics({ getReport }: { getReport: () => Promise<string> }) {
  const { t } = useTranslation();
  const [state, setState] = useState<"idle" | "busy" | "copied" | "manual" | "error">("idle");
  const [report, setReport] = useState("");

  const run = async () => {
    setState("busy");
    let text: string;
    try {
      text = await getReport();
    } catch {
      setState("error");
      return;
    }
    setReport(text);
    try {
      await navigator.clipboard.writeText(text);
      setState("copied");
    } catch {
      setState("manual");
    }
  };

  return (
    <div className="space-y-2">
      <Button variant="ghost" onClick={() => void run()} disabled={state === "busy"}>
        🩺 {t("diagnostics.copy")}
      </Button>
      {state === "copied" && <p className="text-xs text-emerald-400">{t("diagnostics.copied")}</p>}
      {state === "manual" && <p className="text-xs text-amber-300">{t("diagnostics.manual")}</p>}
      {state === "error" && <p className="text-xs text-rose-300">{t("diagnostics.error")}</p>}
      {report && (
        <textarea
          readOnly
          aria-label={t("diagnostics.copy")}
          value={report}
          rows={8}
          onFocus={(e) => e.currentTarget.select()}
          className="w-full rounded bg-slate-950 p-2 font-mono text-[11px] text-slate-300"
        />
      )}
    </div>
  );
}
