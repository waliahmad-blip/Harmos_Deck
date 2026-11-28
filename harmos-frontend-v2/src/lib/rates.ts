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

export { rateAge } from "./freshness";
