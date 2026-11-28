// Client for GET /v1/trees and /v1/trees/proof/{id}, plus RFC 6962 verification
// done in the browser with WebCrypto (ledger D158 §5). The browser recomputes
// every root from the leaf and its path; it does not take the server's
// `verified` flag on trust.

import { api } from "./api";
import { withProvenance, live, unavailable, type Prov } from "./provenance";
import { HarmosApiError } from "./apiError.js";
import { SAMPLE_PROOF, SAMPLE_TREES } from "./trees.sample";

export interface Wire {
  version: string;
  hash: string;
  leaf_prefix_hex: string;
  node_prefix_hex: string;
  day_tree: string;
  checkpoint_domain: string;
  frozen: boolean;
  v2: string;
}
export interface Anchor { anchor_id: string; merkle_root: string; status: string; block_height: number | null; submitted_at: number | null }
export interface DayLeaf { index: number; digest: string; leaf_hash: string;
  /** Present only when the view explicitly opts in. See loadTrees. */
  receipt_id?: string }
export interface CheckpointLeaf { index: number; epoch_day: number; day_root: string; leaf: string }
export interface TreesPayload {
  as_of: string;
  epoch_day: number;
  days_with_receipts: number[];
  wire: Wire;
  day: { available: boolean; epoch_day: number; size: number; root: string | null; truncated: boolean;
         leaves: DayLeaf[]; anchor: Anchor | null; reason?: string };
  checkpoint: { available: boolean; size: number; root: string | null; leaves: CheckpointLeaf[]; reason?: string };
  registry: { available: boolean; size: number | null; root: string | null; keys_registered: number; reason: string };
}
export interface PathStep { index: number; size: number; path: string[]; root: string; verified: boolean }
export interface ReceiptProof {
  receipt_id: string;
  epoch_day: number;
  wire: Wire;
  leaf: { digest: string; leaf_hash: string };
  day: PathStep;
  checkpoint: PathStep & { leaf: string };
  anchor: Anchor | null;
}

const SAMPLE_AS_OF = "2026-11-15T00:00:00+00:00";

/**
 * The day tree is a public artifact. Receipt ids are therefore OPT-IN per view:
 * with them, anyone holding the payload can enumerate every receipt in the day.
 * The default call omits them, and the caller must never persist the opt-in —
 * a deck that always asked for ids would defeat the doctrine it claims to keep.
 */
export function loadTrees(epochDay?: number, includeReceiptIds = false): Promise<Prov<TreesPayload>> {
  const params = new URLSearchParams();
  if (epochDay) params.set("epoch_day", String(epochDay));
  if (includeReceiptIds) params.set("include_receipt_ids", "true");
  const q = params.toString() ? `?${params.toString()}` : "";
  return withProvenance(() => api.request<TreesPayload>(`/v1/trees${q}`), SAMPLE_TREES, SAMPLE_AS_OF, (v) => v.as_of);
}

/** A real receipt id goes to the backend; with no backend, only the sample id resolves. */
export async function loadProof(receiptId: string): Promise<Prov<ReceiptProof>> {
  try {
    const value = await api.request<ReceiptProof>(`/v1/trees/proof/${encodeURIComponent(receiptId)}`);
    return live(value);
  } catch (err) {
    if (err instanceof HarmosApiError && err.status === 404) {
      return unavailable<ReceiptProof>("No proof for this receipt.");
    }
    const why = err instanceof Error ? err.message : String(err);
    return { value: SAMPLE_PROOF, source: "sample", asOf: SAMPLE_AS_OF, reason: `backend unavailable (${why}); showing a labelled sample` };
  }
}

export interface ConsistencyPayload {
  from_size: number; to_size: number; path: string[]; from_root: string; to_root: string;
}

/**
 * Consistency between two checkpoint sizes. A consistency proof can never be
 * substituted with sample data: fabricating one would assert that history was
 * append-only when nothing was checked. Failure is unavailable, never a sample.
 */
export async function loadConsistency(from: number, to: number): Promise<Prov<ConsistencyPayload>> {
  try {
    const v = await api.request<ConsistencyPayload>(`/v1/trees/consistency?from_size=${from}&to_size=${to}`);
    return live(v);
  } catch (err) {
    const why = err instanceof Error ? err.message : String(err);
    return unavailable<ConsistencyPayload>(`Consistency proof unavailable (${why}).`);
  }
}

/**
 * Anchors are OpenTimestamps evidence against Bitcoin, not a Harmos seal
 * (backend 63b8f5a). Confirmation is claimed only when a block height exists;
 * a submitted anchor with no height is pending, never confirmed.
 */
export function anchorLabel(a: Anchor | null): string {
  if (!a) return "Not anchored.";
  if (typeof a.block_height === "number") return `Bitcoin-anchored at block ${a.block_height}.`;
  return "Anchor submitted; awaiting Bitcoin confirmation.";
}

export { leafHash, walkPath, shape, type ShapeNode } from "./rfc6962";
