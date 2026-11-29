// A signed FX quote. signature_status is the backend's own claim about whether
// an ML-DSA-87 signature exists; the UI must never imply a signature it lacks.
import { withProvenance, type Prov } from "./provenance";
import { api } from "./api";

export interface FxQuote {
  pair: string; bid: number; ask: number; mid: number; rate: number;
  ttl_seconds: number; quoted_at: string;
  signature_status: "signed" | "unsigned" | string;
  pqc_signature: string;
}

export const FX_PAIRS = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD", "USDCHF"] as const;

/** UNSIGNED: prefixes are the backend's own marker, not a signature. */
export function isReallySigned(q: FxQuote | null): boolean {
  if (!q) return false;
  const sig = String(q.pqc_signature ?? "");
  return q.signature_status === "signed" && /^[0-9a-f]+$/i.test(sig) && sig.length > 1000;
}

const SAMPLE: FxQuote = {
  pair: "EUR/USD", bid: 1.05229, ask: 1.05271, mid: 1.0525, rate: 1.0525,
  ttl_seconds: 300, quoted_at: "2026-11-15T00:00:00+00:00",
  signature_status: "unsigned", pqc_signature: "UNSIGNED: labelled sample",
};

export function loadFxQuote(pair: string): Promise<Prov<FxQuote>> {
  return withProvenance(() => api.request<FxQuote>(`/v1/stamp/fx/quotes/${encodeURIComponent(pair)}`),
    SAMPLE, SAMPLE.quoted_at, (v) => v.quoted_at);
}
