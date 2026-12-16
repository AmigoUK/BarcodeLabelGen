import { describe, expect, it } from "vitest";
import {
  PANEL_MAX,
  PANEL_MIN,
  PANEL_STORAGE_KEY,
  clampPanelWidth,
  loadPanelWidth,
  savePanelWidth,
} from "./panelWidth";

const store = (value: string | null) => ({ getItem: () => value });

describe("clampPanelWidth", () => {
  it("enforces the 288 px minimum", () => expect(clampPanelWidth(100, 1920)).toBe(288));
  it("caps at 720 px on wide screens", () => expect(clampPanelWidth(5000, 1920)).toBe(720));
  it("caps at half the viewport on narrower screens", () =>
    expect(clampPanelWidth(500, 800)).toBe(400));
  it("lets the minimum win when half the viewport is smaller", () =>
    expect(clampPanelWidth(500, 400)).toBe(288));
  it("treats NaN as the minimum", () => expect(clampPanelWidth(NaN, 1920)).toBe(288));
  it("exposes the limits", () => {
    expect(PANEL_MIN).toBe(288);
    expect(PANEL_MAX).toBe(720);
  });
});

describe("loadPanelWidth", () => {
  it("falls back to the default for garbage", () =>
    expect(loadPanelWidth(store("abc"), 1920)).toBe(288));
  it("falls back to the default when nothing is stored", () =>
    expect(loadPanelWidth(store(null), 1920)).toBe(288));
  it("clamps an out-of-range stored value", () =>
    expect(loadPanelWidth(store("9999"), 1920)).toBe(720));
  it("returns a valid stored value", () => expect(loadPanelWidth(store("450"), 1920)).toBe(450));
  it("survives a throwing storage", () => {
    const throwing = {
      getItem: () => {
        throw new Error("denied");
      },
    };
    expect(loadPanelWidth(throwing, 1920)).toBe(288);
  });
  it("handles missing storage", () => expect(loadPanelWidth(null, 1920)).toBe(288));
});

describe("savePanelWidth", () => {
  it("stores the rounded width under the editor key", () => {
    const saved: Record<string, string> = {};
    savePanelWidth({ setItem: (k, v) => void (saved[k] = v) }, 450.6);
    expect(saved[PANEL_STORAGE_KEY]).toBe("451");
    expect(PANEL_STORAGE_KEY).toBe("blg.editor.rightPanelWidth");
  });
  it("does not throw when storage throws", () => {
    const throwing = {
      setItem: () => {
        throw new Error("quota");
      },
    };
    expect(() => savePanelWidth(throwing, 400)).not.toThrow();
  });
});
