// Pure verdict logic for an inclusion proof. No imports: unit tested under node.
// A proof that cannot be recomputed is INCOMPLETE, never VERIFIED.

export interface LegFacts { present: boolean; ok: boolean; reason: string; size: number; hops: number }

export type VerdictKind = "good" | "warn" | "bad" | "idle";
export interface Verdict { kind: VerdictKind; label: string; detail: string }

export function missingLegFields(leg: unknown): string[] {
  const l = (leg ?? {}) as Record<string, unknown>;
  const out: string[] = [];
  if (typeof l.index !== "number") out.push("index");
  if (typeof l.size !== "number" || (l.size as number) <= 0) out.push("size");
  if (!Array.isArray(l.path)) out.push("path");
  if (typeof l.root !== "string" || !l.root) out.push("root");
  return out;
}

export function verdictFor(i: {
  live: boolean; day: LegFacts; checkpoint: LegFacts; leafOk: boolean | null; why?: string;
}): Verdict {
  if (!i.live) return { kind: "idle", label: "UNAVAILABLE", detail: i.why || "No proof was served for this receipt." };
  if (i.leafOk === false)
    return { kind: "bad", label: "LEAF MISMATCH", detail: "The recomputed leaf hash does not match the served leaf hash." };
  if (!i.day.present || !i.checkpoint.present) {
    const parts: string[] = [];
    if (!i.day.present) parts.push(`day leg missing ${i.day.reason}`);
    if (!i.checkpoint.present) parts.push(`checkpoint leg missing ${i.checkpoint.reason}`);
    return { kind: "warn", label: "INCOMPLETE", detail: `${parts.join("; ")}. Inclusion cannot be recomputed from what was served.` };
  }
  if (i.day.ok && i.checkpoint.ok)
    return { kind: "good", label: "VERIFIED HERE",
      detail: `Recomputed in this browser: leaf to a day root of ${i.day.size} leaves, then to a checkpoint root of ${i.checkpoint.size} days.` };
  return { kind: "bad", label: "TAMPERED", detail: i.day.reason || i.checkpoint.reason || "A recomputed root does not match the served root." };
}

/** What an anchor status actually means, without upgrading pending to committed. */
export function anchorNote(status?: string, height?: number | null): string {
  const s = String(status ?? "").toLowerCase();
  if (!s) return "No anchor information was served.";
  if (s === "pending") return "Anchor pending — nothing has been committed to an external ledger yet.";
  if (s === "confirmed" || s === "anchored" || s === "committed")
    return typeof height === "number" ? `Anchored at block ${height.toLocaleString()}.` : "Anchored; no block height was served.";
  if (s === "failed" || s === "error") return "Anchor attempt failed.";
  return `Anchor status: ${s}.`;
}

/** A recomputed leaf is only evidence under a stated domain. A difference is
 *  reported as a difference, not as tampering, because the service may hash a
 *  different preimage. */
export type LeafCheck = "match" | "differs" | "uncomputable";
export function leafCheckNote(c: LeafCheck, domain: string): string {
  if (c === "match") return `Leaf hash recomputed from content_hash under ${domain} — matches.`;
  if (c === "differs") return `Leaf hash recomputed under ${domain} does not match the served leaf_hash. The service may derive the leaf from a different preimage; this is a difference, not proof of tampering.`;
  return "content_hash or leaf_hash was not served, so the leaf cannot be recomputed.";
}
