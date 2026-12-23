// Single fallback constant module for last-known KUN figures.
// These numbers are NOT live, NOT current, and NOT certified.
// They are rendered ONLY as a clearly labelled LAST KNOWN fallback when
// GET /v1/kun/claim-status is unreachable, 404s, or omits a figure field.
// Because active KUN landings move these numbers, UI components must read
// ceilings and withdrawal status from the live registry endpoint and must
// not hardcode KUN figures outside this file.

export interface KunLastKnownSnapshot {
  readonly commit: string;
  readonly landing: string;
  readonly currency_label: "LAST KNOWN";
  readonly end_to_end_bits: number;
  readonly deep_proximity_bits: number;
  readonly deep_fs_bits: number;
  readonly deep_eps_commit_bits: number;
  readonly batched_v4_composed_bits: number;
  readonly v4_measured_quantum_ceiling_bits: number;
  readonly v4_measured_commit_phase_bits: number;
  readonly open_items: readonly string[];
}

export const KUN_LAST_KNOWN: KunLastKnownSnapshot = {
  commit: "174caf84",
  landing: "KUN-FL L6",
  currency_label: "LAST KNOWN",
  end_to_end_bits: 736.0,
  deep_proximity_bits: 760.0,
  deep_fs_bits: 1081.888725039747,
  deep_eps_commit_bits: 736.0,
  batched_v4_composed_bits: 736.0,
  v4_measured_quantum_ceiling_bits: 512.0,
  v4_measured_commit_phase_bits: 1052.3,
  open_items: [
    "capacity-2048 sponge margin",
    "v4 query-index derivation audit",
    "batched-layer proofs",
  ],
};
