// Public live rates: GET /v1/billing/currencies/quotes (no auth).
// A price is never fabricated. If the service does not answer, the strip says
// so and shows nothing — there is no sample rate, because an invented price on
// a financial surface is the most damaging kind of lie this deck could tell.
import { api } from "./api";
import { live, unavailable, type Prov } from "./provenance";

export interface RateQuote { asset: string; rate_usd: number; last_updated: number }
export interface RatesPayload { quotes: Record<string, RateQuote>; base_currency: string }

export async function loadRates(): Promise<Prov<RatesPayload>> {
  try {
    const v = await api.request<RatesPayload>("/v1/billing/currencies/quotes");
    if (!v || typeof v !== "object" || !v.quotes || Object.keys(v.quotes).length === 0) {
      return unavailable<RatesPayload>("The rates service returned no quotes.");
    }
    return live(v);
  } catch (err) {
    const why = err instanceof Error ? err.message : String(err);
    return unavailable<RatesPayload>(`Rates unavailable (${why}).`);
  }
}

/** Freshness from the quote's own timestamp — never from when we fetched it. */
export function rateAge(lastUpdated: number, now = Date.now()): { label: string; tier: "fresh" | "aging" | "stale" } {
  const s = Math.max(0, Math.floor(now / 1000 - lastUpdated));
  const label = s < 60 ? "just now" : s < 3600 ? `${Math.floor(s / 60)}m ago` : s < 86400 ? `${Math.floor(s / 3600)}h ago` : `${Math.floor(s / 86400)}d ago`;
  return { label, tier: s < 300 ? "fresh" : s < 1800 ? "aging" : "stale" };
}
