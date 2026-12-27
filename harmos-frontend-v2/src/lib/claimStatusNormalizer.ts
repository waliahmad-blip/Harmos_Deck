export type ObligationStatus = "OPEN" | "CLOSED_IN_CODE" | "CLOSED" | "WITHDRAWN";

export interface KunObligation {
  id: string;
  status: ObligationStatus;
  summary?: string;
}

export type NormalizedObligation = KunObligation;

export interface H1Budget {
  l_max_for_floor: number;
  meets_floor: boolean;
  claimable: false;
}

export interface Kun2000PipelineRecord {
  profile_id: string;
  ledger_version: string;
  transcript_version: string;
  wire_version: string;
  source_modules: string[];
  q_proof: number;
  n0: number;
  query_cap: number;
  ledger: Record<string, number>;
  h1_budget: H1Budget;
  verifier_built: boolean;
  claimable: false;
  branch: "B";
  open_gaps: string[];
  scope: string;
}

export interface NormalizedKun2000 {
  quantum_bits: number;
  quantumBits: number;
  floorQuantumBits: number;
  classicalBits: number;
  degree: number;
  spongeId: string;
  lanes: number;
  capacityBits: number;
  squeezes: number;
  outputBytes: number;
  q: number;
  n0: number;
  label: string;
  status: "IN DEVELOPMENT";
  claimable: false;
  verifier_built: boolean;
  verifierBuilt: boolean;
  prototype_verifier: boolean;
  benchmarks_exist: boolean;
  branch: "B";
  open_gaps: string[];
  pipeline_record: Kun2000PipelineRecord | null;
}

export type ClaimStatusMode = "ledger_arithmetic" | "live_ledger" | "profiles_only";

export interface NormalizedClaimStatus {
  published_classical_bits: number;
  publishedClassicalBits: number;
  corrected_from_bits: number;
  claim_512_status: "WITHDRAWN";
  claim512Status: "WITHDRAWN";
  advisor_gate: string;
  mode: ClaimStatusMode;
  profileId: string;
  profileCount: number;
  ledger: Record<string, number>;
  obligations: KunObligation[];
  kun_2000: NormalizedKun2000;
  kun2000: NormalizedKun2000;
}

const DEFAULT_OBLIGATIONS: KunObligation[] = [
  { id: "H1", status: "OPEN" },
  { id: "H2a", status: "OPEN" },
  { id: "H2b", status: "CLOSED_IN_CODE" },
  { id: "H3", status: "OPEN" },
];

export function normalizeClaimStatus(raw: any): NormalizedClaimStatus {
  const k = raw?.kun_2000 ?? raw?.kun2000 ?? {};
  const pr = k?.pipeline_record ?? null;

  const obligations: KunObligation[] =
    Array.isArray(raw?.obligations) && raw.obligations.length > 0
      ? raw.obligations.map((o: any) => ({
          id: String(o?.id ?? ""),
          status: (o?.status ?? "OPEN") as ObligationStatus,
          summary: o?.summary ? String(o.summary) : undefined,
        }))
      : DEFAULT_OBLIGATIONS;

  const publishedClassicalBits =
    typeof raw?.published_classical_bits === "number"
      ? raw.published_classical_bits
      : typeof raw?.publishedClassicalBits === "number"
        ? raw.publishedClassicalBits
        : 1000.0;

  const ledger: Record<string, number> =
    pr?.ledger && typeof pr.ledger === "object"
      ? pr.ledger
      : raw?.ledger && typeof raw.ledger === "object"
        ? raw.ledger
        : {};

  const verifierBuilt = Boolean(k?.verifier_built ?? k?.verifierBuilt ?? false);
  const quantumBits = typeof k?.quantum_bits === "number" ? k.quantum_bits : 0;
  const floorQuantumBits =
    typeof k?.floorQuantumBits === "number"
      ? k.floorQuantumBits
      : typeof pr?.h1_budget?.l_max_for_floor === "number"
        ? pr.h1_budget.l_max_for_floor
        : quantumBits;

  const kun2000: NormalizedKun2000 = {
    quantum_bits: quantumBits,
    quantumBits,
    floorQuantumBits,
    classicalBits: typeof k?.classicalBits === "number" ? k.classicalBits : publishedClassicalBits,
    degree: typeof k?.degree === "number" ? k.degree : 0,
    spongeId: String(k?.spongeId ?? pr?.profile_id ?? "KUN-2000-B"),
    lanes: typeof k?.lanes === "number" ? k.lanes : 0,
    capacityBits: typeof k?.capacityBits === "number" ? k.capacityBits : 0,
    squeezes: typeof k?.squeezes === "number" ? k.squeezes : 0,
    outputBytes: typeof k?.outputBytes === "number" ? k.outputBytes : 0,
    q: typeof k?.q === "number" ? k.q : typeof pr?.q_proof === "number" ? pr.q_proof : 0,
    n0: typeof k?.n0 === "number" ? k.n0 : typeof pr?.n0 === "number" ? pr.n0 : 0,
    label: "Ledger arithmetic — IN DEVELOPMENT (not an established security claim)",
    status: "IN DEVELOPMENT",
    claimable: false,
    verifier_built: verifierBuilt,
    verifierBuilt,
    prototype_verifier: Boolean(k?.prototype_verifier ?? false),
    benchmarks_exist: Boolean(k?.benchmarks_exist ?? false),
    branch: "B",
    open_gaps: Array.isArray(pr?.open_gaps)
      ? pr.open_gaps.map(String)
      : Array.isArray(k?.open_gaps)
        ? k.open_gaps.map(String)
        : ["G11", "G12"],
    pipeline_record: pr
      ? {
          ...pr,
          claimable: false,
          branch: "B",
          h1_budget: pr.h1_budget
            ? { ...pr.h1_budget, claimable: false }
            : { l_max_for_floor: 0, meets_floor: false, claimable: false },
        }
      : null,
  };

  const profileId = String(pr?.profile_id ?? raw?.profileId ?? "KUN-2000-B");
  const profileCount = typeof raw?.profileCount === "number" ? raw.profileCount : 0;
  const mode: ClaimStatusMode =
    raw?.mode === "live_ledger" || raw?.mode === "profiles_only"
      ? raw.mode
      : "ledger_arithmetic";

  return {
    published_classical_bits: publishedClassicalBits,
    publishedClassicalBits,
    corrected_from_bits: 1040.0,
    claim_512_status: "WITHDRAWN",
    claim512Status: "WITHDRAWN",
    advisor_gate: "68/68",
    mode,
    profileId,
    profileCount,
    ledger,
    obligations,
    kun_2000: kun2000,
    kun2000,
  };
}
