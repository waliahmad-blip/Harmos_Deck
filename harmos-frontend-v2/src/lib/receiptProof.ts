// Inclusion proof for a single receipt, reachable from the receipt itself. The
// canonical path is tried first; the conclave alias is a fallback, not a substitute.
import { withProvenance, type Prov } from "./provenance";
import { api } from "./api";
import { leafHash, walkPath, anchorLabel, type ReceiptProof } from "./trees";
import { missingLegFields, type LegFacts } from "./proofVerdict";

const AS_OF = "2026-11-15T00:00:00+00:00";
export type PartialProof = Partial<ReceiptProof>;

export function loadReceiptProof(receiptId: string): Promise<Prov<PartialProof>> {
  const id = encodeURIComponent(receiptId);
  return withProvenance(async () => {
    try {
      return await api.request<PartialProof>(`/v1/receipts/${id}/merkle-proof`);
    } catch {
      return await api.request<PartialProof>(`/v1/conclave/receipts/${id}/merkle-proof`);
    }
  }, {} as PartialProof, AS_OF, (v) => String(v.receipt_id ?? ""));
}

async function leg(digest: string | undefined, step: unknown): Promise<LegFacts> {
  const missing = missingLegFields(step);
  const s = (step ?? {}) as { index: number; size: number; path: string[]; root: string };
  if (missing.length || !digest)
    return { present: false, ok: false, reason: missing.join(", ") || "leaf digest", size: 0, hops: 0 };
  const w = await walkPath(digest, s.index, s.size, s.path, s.root);
  return { present: true, ok: w.ok, reason: w.reason ?? "", size: s.size, hops: s.path.length };
}

export async function verifyReceiptProof(p: PartialProof): Promise<{
  day: LegFacts; checkpoint: LegFacts; leafOk: boolean | null; anchor: string;
}> {
  const digest = p.leaf?.digest;
  const day = await leg(digest, p.day);
  const cpDigest = (p.checkpoint as { leaf?: string } | undefined)?.leaf;
  const checkpoint = await leg(cpDigest, p.checkpoint);
  let leafOk: boolean | null = null;
  if (digest && p.leaf?.leaf_hash) leafOk = (await leafHash(digest)) === p.leaf.leaf_hash;
  return { day, checkpoint, leafOk, anchor: anchorLabel(p.anchor ?? null) };
}
