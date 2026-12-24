// Single fallback constant module for last-known KUN figures.
// FALLBACK ONLY: shown ONLY as a clearly labelled LAST KNOWN · backend not running
// fallback when GET /v1/kun/claim-status is unreachable, 404s, or omits fields.
// When the endpoint responds live, KunClaims.svelte and OperatorProfile.svelte
// render the live `figure`, `ceilings`, and `profiles` fields directly without
// mixing in fallback values.
//
// Source commit: 7d1a54ab (HARMOS-W2048-v1, 256-byte roots, 1000.0 bits
// end-to-end; commit = hash_bits - 2*log2(4096) = 1024 - 24 = 1000;
// proximity 1040.0; FS 1081.8887; QUERY_CAP = 4096;
// 40 lanes, capacity 2048, quantum 682; measured classical ceiling 526.15 bits;
// digest quantum ceiling 682 bits; NOT_CERTIFIABLE; claim withdrawn).
// Keep KUN numeric constants strictly inside this file.

export const QUERY_CAP = 4096;
export const KUN_LANE_SUMMARY = "40 lanes, capacity 2048, quantum 682";
export const KUN_DERIVATION = "commit = hash_bits - 2*log2(4096) = 1024 - 24 = 1000";

export interface KunLastKnownSnapshot {
  readonly commit: string;
  readonly landing: string;
  readonly currency_label: "LAST KNOWN";
  readonly reported_gate: string;
  readonly reported_tests: string;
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
  readonly v4_measured_quantum_ceiling_bits: number;
  readonly v4_digest_quantum_bits: number;
  readonly v4_measured_commit_phase_bits: number | null;
  readonly lane_summary: string;
  readonly derivation: string;
  readonly open_items: readonly string[];
}

export const KUN_LAST_KNOWN: KunLastKnownSnapshot = {
  commit: "7d1a54ab",
  landing: "KUN-FL (W2048)",
  currency_label: "LAST KNOWN",
  reported_gate: "60/60",
  reported_tests: "2 029 passed / 0 failed",
  end_to_end_bits: 1000.0,
  num_queries: 130,
  query_cap: QUERY_CAP,
  proximity_bits: 1040.0,
  fs_bits: 1081.8887,
  commit_bits: 1000.0,
  challenge_bits: 1073.888725,
  hash_bits: 1024,
  digest: "HARMOS-W2048-v1",
  digest_bytes: 256,
  source: "KUN-FL (7d1a54ab)",
  claim_withdrawn: true,
  v4_measured_quantum_ceiling_bits: 526.15,
  v4_digest_quantum_bits: 682,
  v4_measured_commit_phase_bits: null,
  lane_summary: KUN_LANE_SUMMARY,
  derivation: KUN_DERIVATION,
  open_items: [
    "capacity-2048 sponge margin",
    "v4 query-index derivation audit",
    "batched-layer proofs",
  ],
};
