import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";
import type { PrinterLanguage, PrinterSetting } from "../lib/printerLanguage";

const KEY = ["printer-settings"] as const;

export function usePrinterSettings() {
  return useQuery({
    queryKey: KEY,
    queryFn: () =>
      api<{ settings: PrinterSetting[] }>("/api/printer-settings").then((r) => r.settings),
  });
}

export function useSavePrinterLanguage() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: { printer_name: string; language: PrinterLanguage }) =>
      api<{ setting: PrinterSetting }>("/api/printer-settings", {
        method: "PUT",
        body: JSON.stringify(input),
      }).then((r) => r.setting),
    onSuccess: (setting) => {
      qc.setQueryData<PrinterSetting[]>(KEY, (old) => [
        ...(old ?? []).filter((s) => s.printer_name !== setting.printer_name),
        setting,
      ]);
    },
  });
}
