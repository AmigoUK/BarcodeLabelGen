import { describe, expect, it } from "vitest";
import {
  CURRENT_CONNECTOR_VERSION,
  compareVersions,
  connectorState,
  parseGoVersion,
} from "./connectorVersion";

describe("parseGoVersion", () => {
  it("reads the Version const from version.go", () => {
    expect(parseGoVersion('package main\n\n// x\nconst Version = "0.6.0"\n')).toBe("0.6.0");
  });
  it("returns null when absent", () => {
    expect(parseGoVersion("package main")).toBeNull();
  });
});

describe("CURRENT_CONNECTOR_VERSION", () => {
  it("comes from connector/version.go at build time", () => {
    expect(CURRENT_CONNECTOR_VERSION).toMatch(/^\d+\.\d+\.\d+$/);
  });
});

describe("compareVersions", () => {
  it.each([
    ["0.5.2", "0.6.0", -1],
    ["0.6.0", "0.6.0", 0],
    ["0.10.0", "0.9.9", 1],
    ["v0.6.0", "0.6.0", 0],
    ["1.0", "1.0.0", 0],
  ])("%s vs %s", (a, b, want) => {
    expect(Math.sign(compareVersions(a, b) ?? NaN)).toBe(want);
  });
  it("returns null for non-semver", () => {
    expect(compareVersions("dev", "0.6.0")).toBeNull();
  });
});

describe("connectorState", () => {
  const now = Date.parse("2026-12-16T12:00:00Z");
  const base = { last_seen_at: null as string | null, agent_version: null as string | null };
  it("never connected when no heartbeat yet", () => {
    expect(connectorState(base, "0.6.0", now)).toEqual({ seen: "never", outdated: false });
  });
  it("online within 60 s", () => {
    const d = { last_seen_at: "2026-12-16T11:59:30Z", agent_version: "0.6.0" };
    expect(connectorState(d, "0.6.0", now)).toEqual({ seen: "online", outdated: false });
  });
  it("offline after 60 s, outdated when older than current", () => {
    const d = { last_seen_at: "2026-12-16T11:00:00Z", agent_version: "0.5.2" };
    expect(connectorState(d, "0.6.0", now)).toEqual({ seen: "offline", outdated: true });
  });
  it("unknown version strings are not flagged", () => {
    const d = { last_seen_at: "2026-12-16T11:59:30Z", agent_version: "dev" };
    expect(connectorState(d, "0.6.0", now).outdated).toBe(false);
  });
});
