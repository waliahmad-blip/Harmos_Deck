// Client for GET /v1/proof/summary (ledger D158 §7). Every field arrives from the
// backend already carrying its provenance {value, source, asOf, reason}; if the
// route itself is unreachable the whole payload falls back to a typed SAMPLE,
// which the panel badges as not real. No randomness, no invented telemetry.

import { api } from "./api";
import { withProvenance, type Prov } from "./provenance";

export interface Field<T> { value: T | null; source: "live" | "unavailable" | "sample"; asOf: string; reason: string | null }
export interface ProofSummary {
  generated_at: string;
  ledger_counts: Field<Record<string, number>>;
  epoch_day: Field<number>;
  roots: { day: Field<{ root: string | null; size: number }>; checkpoint: Field<{ root: string | null; size: number }>; registry: Field<unknown> };
  wire: Field<{ version: string; hash: string; frozen: boolean }>;
  signature: Field<{ status: string; algorithm: string | null; fingerprint: string | null; selftest_verified: boolean }>;
  latest_receipt: Field<{ receipt_id: string; epoch_day: number; day: { size: number; root: string; verified: boolean }; checkpoint: { size: number; root: string; verified: boolean }; anchor: unknown }>;
  model_fleet: Field<{ name: string; family: string | null; parameters: string | null; bytes: number | null }[]>;
  battery: Field<{ scripts_total: number; scripts_exit_0: number; dossiers_total: number; dossiers_pass: number; failing: { script: string; rc: number }[] }>;
  suite: Field<{ exit: number; summary: string; passed?: number; failed?: number }>;
  builder: Field<{ head: string | null; tracked_files: number; t3_status: string; c21_lift: string }>;
  wire_v2: Field<{ section9: { items: number; read_closed: number; prepared: number; needs: number } | null; rulings: { total: number; prepared: number; needs: number } | null; rulings_recorded_with_ledger_d_number: number; frozen: boolean }>;
}

const S = "2026-11-15T00:00:00+00:00";
const sample = <T,>(value: T): Field<T> => ({ value, source: "sample", asOf: S, reason: "sample fixture" });
const none = (reason: string): Field<never> => ({ value: null, source: "sample", asOf: S, reason });

/** SAMPLE — rendered only when /v1/proof/summary is unreachable, always badged. */
export const SAMPLE_PROOF_SUMMARY: ProofSummary = {
  generated_at: S,
  ledger_counts: sample({ ask_receipts: 0, execution_receipts: 0, epoch_anchors: 0, anchor_proofs: 0, genesis_epoch: 0, citadel_keys: 0 }),
  epoch_day: sample(20261115),
  roots: { day: sample({ root: null, size: 0 }), checkpoint: sample({ root: null, size: 0 }), registry: none("sample: registry tree not defined in wire v1") },
  wire: sample({ version: "v1", hash: "sha256", frozen: false }),
  signature: none("sample: signer not probed"),
  latest_receipt: none("sample: no receipt"),
  model_fleet: none("sample: fleet not read"),
  battery: none("sample: battery not read"),
  suite: none("sample: suite not read"),
  builder: none("sample: builder not read"),
  wire_v2: none("sample: wire v2 not read"),
};

export function loadProofSummary(): Promise<Prov<ProofSummary>> {
  return withProvenance(() => api.request<ProofSummary>("/v1/proof/summary"), SAMPLE_PROOF_SUMMARY, S, (v) => v.generated_at);
}
