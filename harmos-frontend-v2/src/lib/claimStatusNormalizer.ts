export type ObligationStatus = "OPEN" | "CLOSED_IN_CODE" | "CLOSED" | "WITHDRAWN";

export interface KunObligation {
  id: string;
  status: ObligationStatus;
  summary?: string;
}

export type NormalizedObligation = KunObligation;

export interface ClaimLedger {
  prox: number | null;
  fs: number | null;
  commit: number | null;
  bindingTerm: string;
}

export interface ClaimCeilings {
  v4QuantumCeilingBits: number | null;
  v4DigestQuantumBits: number | null;
}

export interface NormalizedKun2000 {
  available: boolean;
  profileId: string;
  status: string;
  claimable: false;
  verifierBuilt: boolean;
  prototypeVerifier: boolean;
  benchmarksExist: boolean;
  floorQuantumBits: number | null;
  quantumBits: number | null;
  classicalBits: number | null;
  degree: number | null;
  fieldPolynomial: string;
  spongeId: string;
  lanes: number | null;
  capacityBits: number | null;
  squeezes: number | null;
  outputBytes: number | null;
  q: number | null;
  n0: number | null;
}

export interface NormalizedKun10000 extends NormalizedKun2000 {
  queryCap: number | null;
  requiredQueryCap: number | null;
  pipelineRecord: Record<string, unknown> | null;
}

export type ClaimStatusMode = "live" | "unavailable";

export interface NormalizedClaimStatus {
  mode: ClaimStatusMode;
  publishedClassicalBits: number | null;
  digestBytes: number | null;
  claim512Status: string;
  ledger: ClaimLedger;
  ceilings: ClaimCeilings;
  obligations: KunObligation[];
  kun2000: NormalizedKun2000;
  kun10000: NormalizedKun10000;
}

function numOrNull(v: unknown): number | null {
  return typeof v === "number" && Number.isFinite(v) ? v : null;
}

function strOrEmpty(v: unknown): string {
  return typeof v === "string" ? v : "";
}

function emptyKun2000(): NormalizedKun2000 {
  return {
    available: false,
    profileId: "",
    status: "UNAVAILABLE",
    claimable: false,
    verifierBuilt: false,
    prototypeVerifier: false,
    benchmarksExist: false,
    floorQuantumBits: null,
    quantumBits: null,
    classicalBits: null,
    degree: null,
    fieldPolynomial: "",
    spongeId: "",
    lanes: null,
    capacityBits: null,
    squeezes: null,
    outputBytes: null,
    q: null,
    n0: null,
  };
}

function emptyKun10000(): NormalizedKun10000 {
  return {
    ...emptyKun2000(),
    queryCap: null,
    requiredQueryCap: null,
    pipelineRecord: null,
  };
}

function parseKunBlock(rawK: Record<string, unknown> | null): NormalizedKun2000 {
  if (!rawK) return emptyKun2000();
  const status = strOrEmpty(rawK.status) || "IN DEVELOPMENT";
  const available = status.toUpperCase() !== "UNAVAILABLE";
  return {
    available,
    profileId: strOrEmpty(rawK.profile_id),
    status,
    claimable: false,
    verifierBuilt: Boolean(rawK.verifier_built ?? false),
    prototypeVerifier: Boolean(rawK.prototype_verifier ?? false),
    benchmarksExist: Boolean(rawK.benchmarks_exist ?? false),
    floorQuantumBits: numOrNull(rawK.floor_quantum_bits),
    quantumBits: numOrNull(rawK.quantum_bits),
    classicalBits: numOrNull(rawK.classical_bits),
    degree: numOrNull(rawK.degree),
    fieldPolynomial: strOrEmpty(rawK.field_polynomial),
    spongeId: strOrEmpty(rawK.sponge_id),
    lanes: numOrNull(rawK.lanes),
    capacityBits: numOrNull(rawK.capacity_bits),
    squeezes: numOrNull(rawK.squeezes),
    outputBytes: numOrNull(rawK.output_bytes),
    q: numOrNull(rawK.q),
    n0: numOrNull(rawK.n0),
  };
}

export function normalizeClaimStatus(raw: unknown): NormalizedClaimStatus {
  if (!raw || typeof raw !== "object") {
    return {
      mode: "unavailable",
      publishedClassicalBits: null,
      digestBytes: null,
      claim512Status: "UNAVAILABLE",
      ledger: { prox: null, fs: null, commit: null, bindingTerm: "" },
      ceilings: { v4QuantumCeilingBits: null, v4DigestQuantumBits: null },
      obligations: [],
      kun2000: emptyKun2000(),
      kun10000: emptyKun10000(),
    };
  }

  const env = raw as Record<string, unknown>;
  const r = (env.data && typeof env.data === "object" && !Array.isArray(env.data)
    ? env.data
    : env) as Record<string, unknown>;
  const rawFigure = (r.figure && typeof r.figure === "object" ? r.figure : {}) as Record<string, unknown>;
  const rawLedger = (r.ledger && typeof r.ledger === "object" ? r.ledger : {}) as Record<string, unknown>;
  const rawCeilings = (r.ceilings && typeof r.ceilings === "object" ? r.ceilings : {}) as Record<string, unknown>;
  const rawK2 = (r.kun_2000 && typeof r.kun_2000 === "object" ? r.kun_2000 : null) as Record<string, unknown> | null;
  const rawK10 = (r.kun_10000 && typeof r.kun_10000 === "object" ? r.kun_10000 : null) as Record<string, unknown> | null;

  const obligations: KunObligation[] = Array.isArray(r.obligations)
    ? r.obligations.map((item) => {
        const o = (item && typeof item === "object" ? item : {}) as Record<string, unknown>;
        return {
          id: strOrEmpty(o.id),
          status: (strOrEmpty(o.status) || "OPEN") as ObligationStatus,
          summary: typeof o.summary === "string" ? o.summary : undefined,
        };
      })
    : [];

  const kun10000Base = parseKunBlock(rawK10);

  return {
    mode: "live",
    publishedClassicalBits: numOrNull(r.published_classical_bits),
    digestBytes: numOrNull(rawFigure.digest_bytes),
    claim512Status: strOrEmpty(r.claim_512_status) || "WITHDRAWN",
    ledger: {
      prox: numOrNull(rawLedger.prox),
      fs: numOrNull(rawLedger.fs),
      commit: numOrNull(rawLedger.commit),
      bindingTerm: strOrEmpty(rawLedger.binding_term),
    },
    ceilings: {
      v4QuantumCeilingBits: numOrNull(rawCeilings.v4_quantum_ceiling_bits),
      v4DigestQuantumBits: numOrNull(rawCeilings.v4_digest_quantum_bits),
    },
    obligations,
    kun2000: parseKunBlock(rawK2),
    kun10000: {
      ...kun10000Base,
      queryCap: rawK10 ? numOrNull(rawK10.query_cap) : null,
      requiredQueryCap: rawK10 ? numOrNull(rawK10.required_query_cap) : null,
      pipelineRecord:
        rawK10 && rawK10.pipeline_record && typeof rawK10.pipeline_record === "object" && !Array.isArray(rawK10.pipeline_record)
          ? (rawK10.pipeline_record as Record<string, unknown>)
          : null,
    },
  };
}
