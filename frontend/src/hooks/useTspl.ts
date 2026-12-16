import { useMutation } from "@tanstack/react-query";
import type { CanvasData } from "../editor/types";
import { readCsrfCookie } from "../lib/csrf";

export type TsplWarning = { object_id: string; row?: number; message: string };

export type TsplGenerateResult = {
  tspl: string;
  warnings: TsplWarning[];
};

/**
 * Generate TSPL from a canvas (single-label mode). Sends the live editor
 * canvas and reads the optional `X-TSPL-Warnings` header (e.g. an image
 * object that can't be emitted, or an approximated font).
 */
async function generateText(
  endpoint: string,
  warningsHeader: string,
  label: string,
  input: { canvas_data: CanvasData; dpi: number },
): Promise<{ text: string; warnings: TsplWarning[] }> {
  const csrf = readCsrfCookie();
  const response = await fetch(endpoint, {
    method: "POST",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(csrf ? { "X-CSRF-Token": csrf } : {}),
    },
    body: JSON.stringify(input),
  });
  if (!response.ok) {
    let detail = `${label} generation failed`;
    try {
      const body = (await response.json()) as { error?: string; detail?: string };
      detail = body.detail ?? body.error ?? detail;
    } catch {
      // non-JSON body — keep generic message
    }
    throw new Error(detail);
  }
  let warnings: TsplWarning[] = [];
  const raw = response.headers.get(warningsHeader);
  if (raw) {
    try {
      const parsed = JSON.parse(raw) as unknown;
      if (Array.isArray(parsed)) warnings = parsed as TsplWarning[];
    } catch {
      // corrupt header — no warnings chip
    }
  }
  return { text: await response.text(), warnings };
}

export function useGenerateTspl() {
  return useMutation({
    mutationFn: async (input: {
      canvas_data: CanvasData;
      dpi: number;
    }): Promise<TsplGenerateResult> => {
      const { text, warnings } = await generateText(
        "/api/tspl/generate",
        "X-TSPL-Warnings",
        "TSPL",
        input,
      );
      return { tspl: text, warnings };
    },
  });
}

/** F42: TPCL (Toshiba TEC) for the print dialog. */
export function useGenerateTpcl() {
  return useMutation({
    mutationFn: async (input: {
      canvas_data: CanvasData;
      dpi: number;
    }): Promise<{ tpcl: string; warnings: TsplWarning[] }> => {
      const { text, warnings } = await generateText(
        "/api/tpcl/generate",
        "X-TPCL-Warnings",
        "TPCL",
        input,
      );
      return { tpcl: text, warnings };
    },
  });
}
