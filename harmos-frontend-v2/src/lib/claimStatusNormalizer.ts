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

export type ClaimStatusMode = "live" | "unavailable";

export interface NormalizedClaimStatus {
  mode: ClaimStatusMode;
  publishedClassicalBits: number | null;
  claim512Status: string;
  ledger: ClaimLedger;
  ceilings: ClaimCeilings;
  obligations: KunObligation[];
  kun2000: NormalizedKun2000;
}

function numOrNull(v: unknown): number | null {
  return typeof v === "number" && Number.isFinite(v) ? v : null;
}

function strOrEmpty(v: unknown): string {
  return typeof v === "string" ? v : "";
}

export function normalizeClaimStatus(raw: unknown): NormalizedClaimStatus {
  if (!raw || typeof raw !== "object") {
    return {
      mode: "unavailable",
      publishedClassicalBits: null,
      claim512Status: "UNAVAILABLE",
      ledger: { prox: null, fs: null, commit: null, bindingTerm: "" },
      ceilings: { v4QuantumCeilingBits: null, v4DigestQuantumBits: null },
      obligations: [],
      kun2000: {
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
      },
    };
  }

  const env = raw as Record<string, unknown>;
  const r = (env.data && typeof env.data === "object" && !Array.isArray(env.data)
    ? env.data
    : env) as Record<string, unknown>;
  const rawLedger = (r.ledger && typeof r.ledger === "object" ? r.ledger : {}) as Record<string, unknown>;
  const rawCeilings = (r.ceilings && typeof r.ceilings === "object" ? r.ceilings : {}) as Record<string, unknown>;
  const rawK = (r.kun_2000 && typeof r.kun_2000 === "object" ? r.kun_2000 : null) as Record<string, unknown> | null;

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

  const kunStatus = rawK ? strOrEmpty(rawK.status) || "IN DEVELOPMENT" : "UNAVAILABLE";
  const kunAvailable = Boolean(rawK && kunStatus.toUpperCase() !== "UNAVAILABLE");

  return {
    mode: "live",
    publishedClassicalBits: numOrNull(r.published_classical_bits),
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
    kun2000: {
      available: kunAvailable,
      profileId: rawK ? strOrEmpty(rawK.profile_id) : "",
      status: kunStatus,
      claimable: false,
      verifierBuilt: Boolean(rawK?.verifier_built ?? false),
      prototypeVerifier: Boolean(rawK?.prototype_verifier ?? false),
      benchmarksExist: Boolean(rawK?.benchmarks_exist ?? false),
      floorQuantumBits: rawK ? numOrNull(rawK.floor_quantum_bits) : null,
      quantumBits: rawK ? numOrNull(rawK.quantum_bits) : null,
      classicalBits: rawK ? numOrNull(rawK.classical_bits) : null,
      degree: rawK ? numOrNull(rawK.degree) : null,
      fieldPolynomial: rawK ? strOrEmpty(rawK.field_polynomial) : "",
      spongeId: rawK ? strOrEmpty(rawK.sponge_id) : "",
      lanes: rawK ? numOrNull(rawK.lanes) : null,
      capacityBits: rawK ? numOrNull(rawK.capacity_bits) : null,
      squeezes: rawK ? numOrNull(rawK.squeezes) : null,
      outputBytes: rawK ? numOrNull(rawK.output_bytes) : null,
      q: rawK ? numOrNull(rawK.q) : null,
      n0: rawK ? numOrNull(rawK.n0) : null,
    },
  };
}
