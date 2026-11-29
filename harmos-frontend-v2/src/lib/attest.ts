import { withProvenance, type Prov } from "./provenance";
import { api } from "./api";

export interface PufFingerprint {
  success?: boolean; puf_id?: string; silicon_fingerprint_sha512?: string;
  enrollment_timestamp?: number; helper_data_length?: number;
}
export interface PufCalibration {
  puf_id?: string; hamming_weight_mean?: number; intra_chip_bitflip_pct?: number;
  total_crps_evaluated?: number; operational_status?: string;
}
export interface EntropyHealth {
  health_status?: string; repetition_count_test_passed?: boolean;
  adaptive_proportion_test_passed?: boolean; total_samples_collected?: number;
  drbg_entropy_pool_bytes?: number;
}
export interface PcrBank {
  success?: boolean; pcr_registers?: Record<string, string>;
  composite_digest?: string; event_log_length?: number; hardware_tpm_active?: boolean;
}

const AS_OF = "2026-11-15T00:00:00+00:00";
export const loadPuf = (): Promise<Prov<PufFingerprint>> =>
  withProvenance(() => api.request<PufFingerprint>("/v1/citadel/puf/fingerprint"), {}, AS_OF, () => "");
export const loadCalibration = (): Promise<Prov<PufCalibration>> =>
  withProvenance(() => api.request<PufCalibration>("/v1/citadel/puf/calibration"), {}, AS_OF, (v) => String(v.operational_status ?? ""));
export const loadEntropy = (): Promise<Prov<EntropyHealth>> =>
  withProvenance(() => api.request<EntropyHealth>("/v1/citadel/entropy/health"), {}, AS_OF, (v) => String(v.health_status ?? ""));
export const loadPcr = (): Promise<Prov<PcrBank>> =>
  withProvenance(() => api.request<PcrBank>("/v1/citadel/pcr-registers"), {}, AS_OF, (v) => String(v.composite_digest ?? ""));
