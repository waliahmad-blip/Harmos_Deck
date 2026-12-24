// Single fallback constant module for last-known KUN figures.
// Shown ONLY as a clearly labelled LAST KNOWN · backend not running fallback
// when GET /v1/kun/claim-status is unreachable, 404s, or omits fields.
//
// Source: KUN-FL L7 landing commit 28dcd2d0 (992.0 bits end-to-end;
// measured quantum ceiling 526.15 bits; digest quantum ceiling 682 bits;
// HARMOS-W2048; 256-byte roots; NOT_CERTIFIABLE; claim withdrawn).
// Never hardcode KUN figures outside this file.

export interface KunLastKnownSnapshot {
  readonly commit: string;
  readonly landing: string;
  readonly currency_label: "LAST KNOWN";
  readonly reported_gate: string;
  readonly reported_tests: string;
  readonly end_to_end_bits: number;
  readonly num_queries: number | null;
  readonly proximity_bits: number | null;
  readonly fs_bits: number | null;
  readonly commit_bits: number | null;
  readonly challenge_bits: number | null;
  readonly hash_bits: number | null;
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
  num_queries: null,
  proximity_bits: null,
  fs_bits: null,
  commit_bits: null,
  challenge_bits: null,
  hash_bits: null,
  digest: "HARMOS-W2048",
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
