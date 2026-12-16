import { describe, expect, it } from "vitest";
import pkg from "../../package.json";
import { APP_VERSION, releaseUrl } from "./appVersion";

describe("appVersion", () => {
  it("builds the GitHub release URL for a version", () => {
    expect(releaseUrl("0.24.0")).toBe(
      "https://github.com/AmigoUK/BarcodeLabelGen/releases/tag/v0.24.0",
    );
  });
  it("is the package.json version", () => {
    expect(APP_VERSION).toMatch(/^\d+\.\d+\.\d+$/);
    expect(APP_VERSION).toBe(pkg.version);
  });
});
