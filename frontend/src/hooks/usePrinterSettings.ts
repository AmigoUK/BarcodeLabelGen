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
    // Optimistic: the dialog generates in the new language right away; a
    // failed save rolls back to the server's list.
    onMutate: (input) => {
      const previous = qc.getQueryData<PrinterSetting[]>(KEY);
      qc.setQueryData<PrinterSetting[]>(KEY, (old) => [
        ...(old ?? []).filter((s) => s.printer_name !== input.printer_name),
        input,
      ]);
      return { previous };
    },
    onError: (_err, _input, context) => {
      qc.setQueryData(KEY, context?.previous);
    },
    onSettled: () => {
      void qc.invalidateQueries({ queryKey: KEY });
    },
  });
}
