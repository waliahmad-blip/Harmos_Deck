// Oracle news, against the served shape: epoch-float timestamps, publisher,
// source tier, stance, and a cursor. The list carries feed_mode itself, so the
// badge never depends on a second call succeeding.
import { withProvenance, type Prov } from "./provenance";
import { api } from "./api";
import { itemId, headline, publisher, newsDate, ago, feedTier, stanceTone } from "./newsFormat";

export interface NewsCorrection {
  correction_id?: string; item_id?: string; reason?: string;
  original_content_hash?: string; new_content_hash?: string; corrected_at?: string;
}
export interface NewsItem {
  item_id?: string; id?: string; receipt_id?: string;
  headline?: string; title?: string; summary?: string; url?: string;
  publisher?: string; source?: string; source_name?: string;
  source_tier?: string; stance?: string; topic?: string;
  assets?: string[]; cluster_id?: string;
  published_at?: number | string; retrieved_at?: number | string; fetched_at?: string;
  content_hash?: string; leaf_hash?: string;
  corrections?: NewsCorrection[];
}
export interface NewsPayload {
  as_of?: string; base_topic?: string; next_cursor?: string | null;
  feed_mode: "live" | "seed" | "cached" | string;
  reason?: string; items: NewsItem[];
}
export interface NewsHealth {
  feed_mode?: string; upstream_configured?: boolean; upstream_url_masked?: string | null;
  item_count?: number; last_fetch_at?: number | null; last_fetch_iso?: string | null; as_of?: string;
}

export { itemId, headline, publisher, newsDate, ago, feedTier, stanceTone } from "./newsFormat";

const SAMPLE: NewsPayload = {
  as_of: "2026-11-15T00:00:00+00:00", feed_mode: "seed",
  reason: "labelled sample — no backend", items: [], next_cursor: null,
};

export function loadNews(topic?: string, cursor?: string): Promise<Prov<NewsPayload>> {
  const p = new URLSearchParams();
  if (topic) p.set("topic", topic);
  if (cursor) p.set("cursor", cursor);
  const q = p.toString() ? `?${p}` : "";
  return withProvenance(() => api.request<NewsPayload>(`/v1/oracle/news${q}`), SAMPLE, SAMPLE.as_of!, (v) => String(v.as_of ?? ""));
}

export function loadNewsHealth(): Promise<Prov<NewsHealth>> {
  return withProvenance(() => api.request<NewsHealth>("/v1/oracle/news/health"),
    { feed_mode: "seed", upstream_configured: false, item_count: 0 },
    SAMPLE.as_of!, (v) => String(v.as_of ?? v.last_fetch_iso ?? ""));
}

export function loadNewsItem(id: string): Promise<Prov<NewsItem>> {
  return withProvenance(() => api.request<NewsItem>(`/v1/oracle/news/${encodeURIComponent(id)}`),
    {} as NewsItem, SAMPLE.as_of!, (v) => String(v.retrieved_at ?? v.published_at ?? ""));
}

export function loadNewsProof(id: string): Promise<Prov<Record<string, unknown>>> {
  return withProvenance(() => api.request<Record<string, unknown>>(`/v1/oracle/news/${encodeURIComponent(id)}/proof`),
    {}, SAMPLE.as_of!, () => "");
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
