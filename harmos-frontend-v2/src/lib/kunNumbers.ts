// Single fallback constant module for last-known KUN figures.
// Shown ONLY as a clearly labelled LAST KNOWN · backend not running fallback
// when GET /v1/kun/claim-status is unreachable, 404s, or omits fields.
// When the endpoint responds live, KunClaims.svelte renders the live
// `figure`, `ceilings`, and `profiles` fields directly without mixing in
// fallback values.
//
// Source: KUN-FL L7 landing commit 28dcd2d0 (HARMOS-W2048-v1, 256-byte roots,
// 992.0 bits end-to-end; measured quantum ceiling 526.15 bits; digest quantum
// ceiling 682 bits; NOT_CERTIFIABLE; claim withdrawn).
// Keep KUN numeric constants strictly inside this file.

export interface KunLastKnownSnapshot {
  readonly commit: string;
  readonly landing: string;
  readonly currency_label: "LAST KNOWN";
  readonly reported_gate: string;
  readonly reported_tests: string;
  readonly end_to_end_bits: number;
  readonly num_queries: number;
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
  readonly open_items: readonly string[];
}

export const KUN_LAST_KNOWN: KunLastKnownSnapshot = {
  commit: "28dcd2d0",
  landing: "KUN-FL L7",
  currency_label: "LAST KNOWN",
  reported_gate: "60/60",
  reported_tests: "2 029 passed / 0 failed",
  end_to_end_bits: 992.0,
  num_queries: 130,
  proximity_bits: 1040.0,
  fs_bits: 1081.888725,
  commit_bits: 992.0,
  challenge_bits: 1073.888725,
  hash_bits: 1024,
  digest: "HARMOS-W2048-v1",
  digest_bytes: 256,
  source: "KUN-FL L7 (28dcd2d0)",
  claim_withdrawn: true,
  v4_measured_quantum_ceiling_bits: 526.15,
  v4_digest_quantum_bits: 682,
  v4_measured_commit_phase_bits: null,
  open_items: [
    "capacity-2048 sponge margin",
    "v4 query-index derivation audit",
    "batched-layer proofs",
  ],
};
