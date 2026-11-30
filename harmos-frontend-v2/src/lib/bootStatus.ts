// Pure, dependency-free boot-panel classifiers. node --test loads this directly.
export type Tone = "ok" | "warn" | "neutral";
export interface Badge { tone: Tone; label: string; detail: string; announce: string; }
export function feedBadge(mode: unknown): Badge {
  const m = String(mode ?? "").toLowerCase();
  if (m === "live") return { tone: "ok", label: "LIVE", detail: "Fetched from upstream.", announce: "News feed: live." };
  if (m === "cached") return { tone: "neutral", label: "CACHED", detail: "Served from cache.", announce: "News feed: cached." };
  if (m === "seed") return { tone: "warn", label: "SEED", detail: "Bundled sample — not a live feed.", announce: "News feed: seed, not live." };
  return { tone: "warn", label: "UNKNOWN", detail: "Feed mode unreported.", announce: "News feed: mode unknown." };
}
export function treeBadge(root: unknown, size: unknown): Badge {
  const n = typeof size === "number" && Number.isFinite(size) ? size : 0;
  if (typeof root !== "string" || root.length === 0 || n === 0)
    return { tone: "neutral", label: "NO LEAVES YET", detail: "The day tree is empty.", announce: "Day tree: no leaves yet." };
  return { tone: "ok", label: n === 1 ? "1 LEAF" : n + " LEAVES", detail: "Day root served.", announce: "Day tree: " + n + (n === 1 ? " leaf." : " leaves.") };
}
export function signerBadge(list: unknown): Badge {
  const arr = Array.isArray(list) ? list : [];
  if (arr.length === 0) return { tone: "warn", label: "NO SIGNERS", detail: "No active signer served.", announce: "Signers: none served." };
  return { tone: "ok", label: arr.length + " ACTIVE", detail: "Registered signers.", announce: "Signers: " + arr.length + " active." };
}
export function revocationBadge(doc: unknown): Badge {
  const planes = doc && typeof doc === "object" && "planes" in (doc as Record<string, unknown>)
    ? (doc as Record<string, unknown>).planes : null;
  if (!planes || typeof planes !== "object") return { tone: "warn", label: "UNAVAILABLE", detail: "Revocation status not served.", announce: "Revocation: unavailable." };
  const names = Object.keys(planes as Record<string, unknown>);
  if (names.length === 0) return { tone: "warn", label: "EMPTY", detail: "No planes in bundle.", announce: "Revocation: empty bundle." };
  return { tone: "ok", label: names.length + " PLANES", detail: "Signed revocation scopes.", announce: "Revocation: " + names.length + " planes." };
}
