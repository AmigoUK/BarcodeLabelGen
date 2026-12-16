/**
 * Right-panel width logic for the editor: limits, clamping and
 * localStorage persistence. Kept free of React/DOM so it is unit-testable.
 */

/** Today's fixed width (Tailwind `w-72`) — also the default and the floor. */
export const PANEL_MIN = 288;
/** Absolute ceiling; the effective max is also capped at half the viewport. */
export const PANEL_MAX = 720;
export const PANEL_STORAGE_KEY = "blg.editor.rightPanelWidth";

export function maxPanelWidth(viewport: number): number {
  return Math.max(PANEL_MIN, Math.min(PANEL_MAX, Math.floor(viewport * 0.5)));
}

export function clampPanelWidth(width: number, viewport: number): number {
  if (!Number.isFinite(width)) return PANEL_MIN;
  return Math.round(Math.min(maxPanelWidth(viewport), Math.max(PANEL_MIN, width)));
}

export function loadPanelWidth(
  storage: Pick<Storage, "getItem"> | null,
  viewport: number,
): number {
  let raw: string | null = null;
  try {
    raw = storage?.getItem(PANEL_STORAGE_KEY) ?? null;
  } catch {
    raw = null; // private mode / disabled storage
  }
  const parsed = raw === null ? NaN : Number(raw);
  return clampPanelWidth(parsed, viewport);
}

export function savePanelWidth(storage: Pick<Storage, "setItem"> | null, width: number): void {
  try {
    storage?.setItem(PANEL_STORAGE_KEY, String(Math.round(width)));
  } catch {
    // Quota exceeded / storage disabled — width still works in-session.
  }
}
