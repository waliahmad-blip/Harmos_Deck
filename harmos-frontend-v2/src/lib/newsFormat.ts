// Pure formatting and classification for the news feed. No imports: this module
// is unit tested under plain node, where the api client's Svelte runtime cannot
// load. news.ts re-exports everything here.

export const itemId = (i: { item_id?: string; id?: string }): string => String(i.item_id ?? i.id ?? "");
export const headline = (i: { headline?: string; title?: string }): string => String(i.headline ?? i.title ?? "(untitled)");
export const publisher = (i: { publisher?: string; source?: string; source_name?: string }): string =>
  String(i.publisher ?? i.source ?? i.source_name ?? "");

/** Served timestamps are epoch seconds, sometimes fractional. */
export function newsDate(v: number | string | undefined | null): Date | null {
  if (v === undefined || v === null || v === "") return null;
  const ms = typeof v === "number" ? v * 1000 : Date.parse(v);
  return Number.isFinite(ms) ? new Date(ms) : null;
}

export function ago(v: number | string | undefined | null, now = Date.now()): string {
  const d = newsDate(v);
  if (!d) return "";
  const s = Math.max(0, Math.round((now - d.getTime()) / 1000));
  if (s < 60) return `${s}s ago`;
  if (s < 3600) return `${Math.floor(s / 60)}m ago`;
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`;
  return `${Math.floor(s / 86400)}d ago`;
}

/** An unrecognised mode is never presented as live. */
export function feedTier(mode: string): { label: string; tier: "good" | "info" | "warn" } {
  const m = String(mode ?? "").toLowerCase();
  if (m === "live") return { label: "LIVE", tier: "good" };
  if (m === "cached") return { label: "CACHED", tier: "info" };
  if (m === "seed") return { label: "SEED", tier: "warn" };
  return { label: (m || "unknown").toUpperCase(), tier: "warn" };
}

export function stanceTone(s: string | undefined): "pos" | "neg" | "neutral" {
  const v = String(s ?? "").toLowerCase();
  if (["positive", "bullish", "supportive"].includes(v)) return "pos";
  if (["negative", "bearish", "critical"].includes(v)) return "neg";
  return "neutral";
}
