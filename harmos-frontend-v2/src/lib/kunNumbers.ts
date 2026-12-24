// Single fallback constant module for last-known KUN figures.
// These numbers are NOT live, NOT certified, and are rendered ONLY as a
// clearly labelled LAST KNOWN fallback when GET /v1/kun/claim-status is
// unreachable, 404s, or omits a figure field.
//
// Source: KUN-FL L7 landing commit 28dcd2d0 (reported end-to-end figure:
// 992.0 bits; gate 60/60; 2 029 passed / 0 failed). Sub-fields not confirmed
// in that landing summary or by a live endpoint read remain null so stale
// values from earlier landings are never attributed to 28dcd2d0.

export interface KunLastKnownSnapshot {
  readonly commit: string;
  readonly landing: string;
  readonly currency_label: "LAST KNOWN";
  readonly reported_gate: string;
  readonly reported_tests: string;
  readonly end_to_end_bits: number;
  readonly deep_proximity_bits: number | null;
  readonly deep_fs_bits: number | null;
  readonly deep_eps_commit_bits: number | null;
  readonly batched_v4_composed_bits: number | null;
  readonly v4_measured_quantum_ceiling_bits: number | null;
  readonly v4_measured_commit_phase_bits: number | null;
  readonly parameter_width: string | null;
  readonly root_bytes: number | null;
  readonly open_items: readonly string[];
}

export const KUN_LAST_KNOWN: KunLastKnownSnapshot = {
  commit: "28dcd2d0",
  landing: "KUN-FL L7",
  currency_label: "LAST KNOWN",
  reported_gate: "60/60",
  reported_tests: "2 029 passed / 0 failed",
  end_to_end_bits: 992.0,
  deep_proximity_bits: null,
  deep_fs_bits: null,
  deep_eps_commit_bits: null,
  batched_v4_composed_bits: null,
  v4_measured_quantum_ceiling_bits: null,
  v4_measured_commit_phase_bits: null,
  parameter_width: null,
  root_bytes: null,
  open_items: [
    "capacity-2048 sponge margin",
    "v4 query-index derivation audit",
    "batched-layer proofs",
  ],
};
