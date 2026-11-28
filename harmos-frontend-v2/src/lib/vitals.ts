// Public system vitals: GET /v1/oracle/health and /v1/oracle/risk-tiers.
// Health is used rather than /v1/oracle/subsystems: health carries a timestamp
// and reports real failures (embedder down, pqc_signer error), while subsystems
// reports every unit OPERATIONAL. A panel must show the pessimistic truth.
import { api } from "./api";
import { live, unavailable, type Prov } from "./provenance";

export interface OracleHealth { status: string; timestamp: string; subsystems: Record<string, string> }
export interface RiskTier {
  tier: string; value: number; display_name: string;
  target_latency_ms: number; requires_operator_confirm: boolean;
}
export interface Vitals { health: OracleHealth; tiers: RiskTier[] }

export async function loadVitals(): Promise<Prov<Vitals>> {
  try {
    const h = await api.request<OracleHealth>("/v1/oracle/health");
    if (!h || typeof h !== "object" || !h.status) {
      return unavailable<Vitals>("The oracle did not report its health.");
    }
    let tiers: RiskTier[] = [];
    try {
      const t = await api.request<{ tiers?: RiskTier[] }>("/v1/oracle/risk-tiers");
      tiers = Array.isArray(t?.tiers) ? t.tiers : [];
    } catch { /* tiers are supplementary; health alone is still honest */ }
    return live({ health: h, tiers });
  } catch (err) {
    const why = err instanceof Error ? err.message : String(err);
    return unavailable<Vitals>(`System vitals unavailable (${why}).`);
  }
}

export type UnitTier = "good" | "warn" | "bad" | "unknown";
export function unitTier(state: string): UnitTier {
  const s = String(state ?? "").toLowerCase();
  if (/^(ok|online|operational|active|ready|healthy|up)$/.test(s)) return "good";
  if (/degraded|warn|partial|starting/.test(s)) return "warn";
  if (/down|error|offline|failed|fault/.test(s)) return "bad";
  return "unknown";
}
