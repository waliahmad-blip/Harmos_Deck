// Oracle news. The list response carries feed_mode itself, so the badge does not
// depend on /news/health. A seed feed is labelled seed, never dressed as live.
import { withProvenance, type Prov } from "./provenance";
import { api } from "./api";

export interface NewsCorrection {
  correction_id?: string; item_id?: string; reason?: string;
  original_content_hash?: string; new_content_hash?: string; corrected_at?: string;
}
export interface NewsItem {
  item_id?: string; id?: string;
  headline?: string; title?: string; summary?: string;
  source?: string; source_name?: string; url?: string;
  published_at?: string; fetched_at?: string;
  content_hash?: string; topic?: string;
  corrections?: NewsCorrection[];
}
export interface NewsPayload {
  as_of: string; base_topic?: string; next_cursor?: string | null;
  feed_mode: "live" | "seed" | "cached" | string;
  reason?: string; items: NewsItem[];
}

export const itemId = (i: NewsItem): string => String(i.item_id ?? i.id ?? "");
export const headline = (i: NewsItem): string => String(i.headline ?? i.title ?? "(untitled)");

/** An unrecognised mode is never presented as live. */
export function feedTier(mode: string): { label: string; tier: "good" | "info" | "warn" } {
  const m = String(mode ?? "").toLowerCase();
  if (m === "live") return { label: "LIVE", tier: "good" };
  if (m === "cached") return { label: "CACHED", tier: "info" };
  if (m === "seed") return { label: "SEED", tier: "warn" };
  return { label: (m || "unknown").toUpperCase(), tier: "warn" };
}

const SAMPLE: NewsPayload = {
  as_of: "2026-11-15T00:00:00+00:00", feed_mode: "seed",
  reason: "labelled sample — no backend", items: [],
};

export function loadNews(topic?: string): Promise<Prov<NewsPayload>> {
  const q = topic ? `?topic=${encodeURIComponent(topic)}` : "";
  return withProvenance(() => api.request<NewsPayload>(`/v1/oracle/news${q}`), SAMPLE, SAMPLE.as_of, (v) => v.as_of);
}

export function loadNewsItem(id: string): Promise<Prov<NewsItem>> {
  return withProvenance(() => api.request<NewsItem>(`/v1/oracle/news/${encodeURIComponent(id)}`),
    {} as NewsItem, SAMPLE.as_of, (v) => String(v.fetched_at ?? v.published_at ?? ""));
}

/** The item's inclusion proof, served separately from the item itself. */
export function loadNewsProof(id: string): Promise<Prov<Record<string, unknown>>> {
  return withProvenance(() => api.request<Record<string, unknown>>(`/v1/oracle/news/${encodeURIComponent(id)}/proof`),
    {}, SAMPLE.as_of, () => "");
}

export type CorrectionResult =
  | { ok: true; value: NewsCorrection }
  | { ok: false; reason: string };

/** A correction is a new content hash, not an edit in place. The server rejects
 *  an identical hash; that refusal is surfaced, never swallowed. */
export async function submitCorrection(
  id: string, body: { reason: string; new_headline?: string; new_summary?: string },
): Promise<CorrectionResult> {
  if (!body.reason.trim()) return { ok: false, reason: "A correction needs a reason." };
  if (!body.new_headline?.trim() && !body.new_summary?.trim())
    return { ok: false, reason: "Change the headline or the summary — an identical hash is rejected." };
  try {
    const value = await api.request<NewsCorrection>(
      `/v1/oracle/news/${encodeURIComponent(id)}/correct`,
      { method: "POST", body: JSON.stringify(body) });
    return { ok: true, value };
  } catch (err) {
    const msg = err instanceof Error ? err.message : String(err);
    return { ok: false, reason: msg || "The correction was refused." };
  }
}
