// Pure judgement, no dependencies: how old a served timestamp is, and whether a
// served state string is healthy. Kept free of the API layer so it can be unit
// tested directly — the rule that turns a light red must itself be checked.

/** Freshness from the payload's own timestamp, never from when we fetched it. */
export function rateAge(
  lastUpdated: number,
  now = Date.now(),
): { label: string; tier: "fresh" | "aging" | "stale" } {
  const s = Math.max(0, Math.floor(now / 1000 - lastUpdated));
  const label =
    s < 60 ? "just now"
    : s < 3600 ? `${Math.floor(s / 60)}m ago`
    : s < 86400 ? `${Math.floor(s / 3600)}h ago`
    : `${Math.floor(s / 86400)}d ago`;
  return { label, tier: s < 300 ? "fresh" : s < 1800 ? "aging" : "stale" };
}

export type UnitTier = "good" | "warn" | "bad" | "unknown";

/** An unrecognised state is unknown, never good. Silence is not health. */
export function unitTier(state: string): UnitTier {
  const s = String(state ?? "").toLowerCase();
  if (/^(ok|online|operational|active|ready|healthy|up)$/.test(s)) return "good";
  if (/degraded|warn|partial|starting/.test(s)) return "warn";
  if (/down|error|offline|failed|fault/.test(s)) return "bad";
  return "unknown";
}
