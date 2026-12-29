export type SoundnessTier = "PROVEN" | "CONJECTURED" | "ACCOUNTING";
export type GradeStatus = "CLOSED" | "HEURISTIC" | "OPEN" | "IN PROGRESS" | "NOT_BUILT";

export interface SoundnessRungRow {
  readonly q: number;
  readonly provenFriBits: number | null;
  readonly provenSource: string;
  readonly conjecturedSpongeBits: number | null;
  readonly accountingBits: number | null;
  readonly bottleneck: string;
  readonly status: "MEASURED" | "NOT_BUILT";
}

export interface TheoremBoardItem {
  readonly id: string;
  readonly name: string;
  readonly grade: GradeStatus | "PROVEN BINDING / HEURISTIC ENTROPY";
  readonly detail: string;
}

export interface DivisionCard {
  readonly id: string;
  readonly title: string;
  readonly status: "ACTIVE" | "IN PROGRESS" | "CONFORMANCE GATE";
  readonly summary: string;
}

export const FOUR_DIVISIONS: readonly DivisionCard[] = [
  {
    id: "KUN-1",
    title: "Proof System",
    status: "ACTIVE",
    summary: "ARX sponge hash, Merkle tree, FRI over F(FP^1536), transcript, and ledger citation root.",
  },
  {
    id: "KUN-12",
    title: "Conformance Factory",
    status: "CONFORMANCE GATE",
    summary: "Twelve checks in dev/kun/rung_conformance.py. A rung is unregistered unless all twelve pass; NOT_BUILT never passes.",
  },
  {
    id: "KUN-313",
    title: "Attack Layer",
    status: "IN PROGRESS",
    summary: "Red team, fuzzing, and adversary harness in CI. Current state: scaffold only (4 files).",
  },
  {
    id: "KUN-50000",
    title: "Evidence Chain",
    status: "ACTIVE",
    summary: "Ledger, receipts, anchors, and claim board. Every published figure traces to a generator.",
  },
] as const;

export const THEOREM_BOARD: readonly TheoremBoardItem[] = [
  {
    id: "KT-4",
    name: "Union-bound lemma",
    grade: "CLOSED",
    detail: "CLOSED in code (published_le_min test green).",
  },
  {
    id: "KT-2",
    name: "Rate-sizing rule",
    grade: "CLOSED",
    detail: "Gate CLOSED (rate_sized_to_target test green).",
  },
  {
    id: "KT-3",
    name: "Ladder cone",
    grade: "HEURISTIC",
    detail: "Cone test green, no machine-checked proof yet.",
  },
  {
    id: "KT-1",
    name: "Proximity constant",
    grade: "OPEN",
    detail: "Stands on prior art; 1625.7 bits labeled as stood on.",
  },
  {
    id: "fs_alpha",
    name: "Fiat-Shamir challenge derivation",
    grade: "PROVEN BINDING / HEURISTIC ENTROPY",
    detail: "Binding PROVEN (statement, last root, and level index absorbed every fold; exact-uniform rejection). Entropy term HEURISTIC until H2a (W11) closes.",
  },
] as const;

export const DOMAIN_TAGS = {
  leafPrefix: "KUN-FRI-LEAF-20000",
  nodePrefix: "KUN-FRI-NODE-20000",
  deepDomain: "kun/fri/deep/v9-20000",
  hashId: "KUN-W120320-v3",
} as const;

export interface CacheManifest {
  synced_at: string;
  source_repo: string;
  files: Record<string, { present: boolean; bytes: number }>;
}

export async function loadCacheManifest(): Promise<CacheManifest | null> {
  try {
    const res = await fetch("/kun-cache/manifest.json", { cache: "no-store" });
    if (!res.ok) return null;
    return (await res.json()) as CacheManifest;
  } catch {
    return null;
  }
}

export async function loadCachedJson<T = unknown>(fileName: string): Promise<T | null> {
  try {
    const res = await fetch(`/kun-cache/${fileName}`, { cache: "no-store" });
    if (!res.ok) return null;
    return (await res.json()) as T;
  } catch {
    return null;
  }
}

export function buildQ20000Summary(friTable: Record<string, unknown> | null): SoundnessRungRow {
  const hasFile = friTable !== null;
  const rawFri =
    hasFile && typeof friTable.proven_fri_bits === "number"
      ? friTable.proven_fri_bits
      : hasFile && typeof friTable.fri_bits === "number"
        ? friTable.fri_bits
        : null;

  return {
    q: 20000,
    provenFriBits: rawFri,
    provenSource: hasFile ? "dev/kun/q20000_fri_sourced_soundness_table.json" : "NOT_BUILT",
    conjecturedSpongeBits: hasFile ? 20053.33 : null,
    accountingBits: hasFile ? 20001.07 : null,
    bottleneck: hasFile
      ? "FS/accounting binds at 20001.07; FRI proven term is 1625.7 (stood on); sponge ceiling is 20053.33"
      : "NOT_BUILT",
    status: hasFile ? "MEASURED" : "NOT_BUILT",
  };
}


export interface VerificationItem {
  readonly badge: "TESTED" | "CLOSING" | "OPEN";
  readonly text: string;
}

export async function loadCachedText(fileName: string): Promise<string | null> {
  try {
    const res = await fetch(`/kun-cache/${fileName}`, { cache: "no-store" });
    if (!res.ok) return null;
    const text = await res.text();
    return text.trim().length > 0 ? text : null;
  } catch {
    return null;
  }
}

export function parseVerificationStatus(md: string): VerificationItem[] {
  const items: VerificationItem[] = [];
  for (const rawLine of md.split(/\r?\n/)) {
    const line = rawLine.trim();
    if (!line || line.startsWith("#") || line.startsWith("|---")) continue;
    const upper = line.toUpperCase();
    let badge: "TESTED" | "CLOSING" | "OPEN" | null = null;
    if (upper.includes("TESTED")) badge = "TESTED";
    else if (upper.includes("CLOSING")) badge = "CLOSING";
    else if (upper.includes("OPEN")) badge = "OPEN";
    if (!badge) continue;
    if (line.startsWith("-") || line.startsWith("*") || /^\d+\./.test(line) || line.startsWith("|")) {
      const cleaned = line
        .replace(/^[-*]\s*/, "")
        .replace(/^\d+\.\s*/, "")
        .replace(/^\||\|$/g, "")
        .replace(/\s*\|\s*/g, " | ")
        .trim();
      if (cleaned.length >= 8) {
        items.push({ badge, text: cleaned });
      }
    }
  }
  return items;
}
