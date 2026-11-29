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
