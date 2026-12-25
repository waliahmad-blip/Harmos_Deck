// Single fallback constant module for last-known KUN figures.
// FALLBACK ONLY: shown ONLY as a clearly labelled LAST KNOWN (backend not running)
// fallback (with ProvChip source="sim") when GET /v1/kun/claim-status is
// unreachable, 404s, or omits fields. When the endpoint responds live,
// KunClaims.svelte and OperatorProfile.svelte read the live payload directly.
//
// Source commit: 4cba99e9
// (HARMOS-W2304-v1, 256-byte roots, 1040.0 bits end-to-end; 1024-classical
// line crossed +16; proximity 1040.0 [BINDING]; FS 1081.888725; commit 1128.0;
// hash_bits 1152; QUERY_CAP = 4096; measured quantum ceiling 526.15 bits;
// digest quantum ceiling 768.0 bits; 512-bit quantum claim WITHDRAWN with
// obligations H1, H2a, H2b, H3; Q300 = NOT_CERTIFIABLE / "claim withdrawn").
// Keep KUN numeric constants strictly inside this file. Do not quote test counts.

export const QUERY_CAP = 4096;
export const CLASSICAL_LINE_BITS = 1024;
export const KUN_DIGEST_CARD =
  "HARMOS-W2304: 44 lanes, state 2816, capacity 2304, classical 1152, quantum 768 (BHT), 12 rounds, rotation by 13, output 256 B";
export const KUN_LANE_SUMMARY = KUN_DIGEST_CARD;
export const KUN_DERIVATION =
  "proximity 1040.0 | FS 1081.888725 | commit 1128.0 -> PROXIMITY binding";
export const KUN_OBLIGATIONS = ["H1", "H2a", "H2b", "H3"] as const;

export interface KunLastKnownSnapshot {
  readonly commit: string;
  readonly landing: string;
  readonly currency_label: "LAST KNOWN";
  readonly end_to_end_bits: number;
  readonly num_queries: number;
  readonly query_cap: number;
  readonly proximity_bits: number;
  readonly fs_bits: number;
  readonly commit_bits: number;
  readonly challenge_bits: number;
  readonly hash_bits: number;
  readonly digest: string;
  readonly digest_bytes: number;
  readonly source: string;
  readonly claim_withdrawn: boolean;
  readonly obligations: readonly string[];
  readonly v4_quantum_ceiling_bits: number;
  readonly v4_measured_quantum_ceiling_bits: number;
  readonly v4_digest_quantum_bits: number;
  readonly v4_measured_commit_phase_bits: number | null;
  readonly lane_summary: string;
  readonly derivation: string;
  readonly open_items: readonly string[];
}

export const KUN_LAST_KNOWN: KunLastKnownSnapshot = {
  commit: "4cba99e9",
  landing: "KUN-FL (W2304)",
  currency_label: "LAST KNOWN",
  end_to_end_bits: 1040.0,
  num_queries: 130,
  query_cap: QUERY_CAP,
  proximity_bits: 1040.0,
  fs_bits: 1081.888725,
  commit_bits: 1128.0,
  challenge_bits: 1073.888725,
  hash_bits: 1152,
  digest: "HARMOS-W2304-v1",
  digest_bytes: 256,
  source: "KUN-FL (4cba99e9)",
  claim_withdrawn: true,
  obligations: KUN_OBLIGATIONS,
  v4_quantum_ceiling_bits: 526.15,
  v4_measured_quantum_ceiling_bits: 526.15,
  v4_digest_quantum_bits: 768.0,
  v4_measured_commit_phase_bits: null,
  lane_summary: KUN_LANE_SUMMARY,
  derivation: KUN_DERIVATION,
  open_items: [
    "capacity-2304 sponge margin",
    "v4 query-index derivation audit",
    "batched-layer proofs",
  ],
};
