/**
 * Connector version shipped with this app release. Every release attaches
 * connector binaries built from connector/version.go (release.yml), and the
 * wizard downloads releases/latest — so the const in that file, read at
 * build time, is the version a fresh install gets.
 */
import versionGo from "../../../connector/version.go?raw";

export function parseGoVersion(source: string): string | null {
  return /const\s+Version\s*=\s*"([^"]+)"/.exec(source)?.[1] ?? null;
}

export const CURRENT_CONNECTOR_VERSION: string | null = parseGoVersion(versionGo);

function parts(v: string): number[] | null {
  const m = /^v?(\d+(?:\.\d+)*)$/.exec(v.trim());
  return m ? m[1].split(".").map(Number) : null;
}

/** <0 / 0 / >0 like a comparator; null when either side is not numeric. */
export function compareVersions(a: string, b: string): number | null {
  const pa = parts(a);
  const pb = parts(b);
  if (!pa || !pb) return null;
  for (let i = 0; i < Math.max(pa.length, pb.length); i++) {
    const d = (pa[i] ?? 0) - (pb[i] ?? 0);
    if (d !== 0) return d;
  }
  return 0;
}

export const ONLINE_WINDOW_MS = 60_000;

export type ConnectorState = { seen: "never" | "online" | "offline"; outdated: boolean };

export function connectorState(
  device: { last_seen_at: string | null; agent_version: string | null },
  current: string | null,
  now: number = Date.now(),
): ConnectorState {
  const seen = !device.last_seen_at
    ? "never"
    : now - new Date(device.last_seen_at).getTime() < ONLINE_WINDOW_MS
      ? "online"
      : "offline";
  const cmp =
    device.agent_version && current ? compareVersions(device.agent_version, current) : null;
  return { seen, outdated: cmp !== null && cmp < 0 };
}
