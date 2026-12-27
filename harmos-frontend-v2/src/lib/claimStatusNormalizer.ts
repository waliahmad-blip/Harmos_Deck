import { KUN_SPEC_PROVENANCE } from "./kunNumbers";

export interface NormalizedObligation {
  id: string;
  status: string;
}

export interface NormalizedClaimStatus {
  mode: "live_ledger" | "profiles_only" | "fallback";
  profileId: string;
  publishedClassicalBits: number;
  ledger: {
    prox: number;
    fs: number;
    commit: number;
    bindingTerm: string;
  };
  claim512Status: string;
  obligations: NormalizedObligation[];
  kun2000: {
    quantumBits: number;
    classicalBits: number;
    floorQuantumBits: number;
    degree: number;
    spongeId: string;
    lanes: number;
    capacityBits: number;
    squeezes: number;
    outputBytes: number;
    q: number;
    n0: number;
    claimable: boolean;
    verifierBuilt: boolean;
  };
  profileCount: number;
}

function num(v: unknown, fallback: number): number {
  return typeof v === "number" && Number.isFinite(v) ? v : fallback;
}

function str(v: unknown, fallback: string): string {
  return typeof v === "string" && v.trim().length > 0 ? v.trim() : fallback;
}

export function normalizeClaimStatus(raw: unknown): NormalizedClaimStatus {
  const leg = KUN_SPEC_PROVENANCE.legacyProfileReference;
  const kun = KUN_SPEC_PROVENANCE.kun2000Reference;

  const fallback: NormalizedClaimStatus = {
    mode: "fallback",
    profileId: leg.id,
    publishedClassicalBits: leg.publishedClassicalBits,
    ledger: { ...leg.ledger },
    claim512Status: leg.claimStatus,
    obligations: leg.obligations.map((o) => ({ id: o.id, status: o.status })),
    kun2000: {
      quantumBits: kun.quantumBits,
      classicalBits: kun.classicalBits,
      floorQuantumBits: kun.floorQuantumBits,
      degree: kun.degree,
      spongeId: kun.spongeId,
      lanes: kun.lanes,
      capacityBits: kun.capacityBits,
      squeezes: kun.squeezes,
      outputBytes: kun.outputBytes,
      q: kun.q,
      n0: kun.n0,
      claimable: kun.claimable,
      verifierBuilt: kun.verifierBuilt
    },
    profileCount: 0
  };

  if (!raw || typeof raw !== "object") return fallback;
  const obj = raw as Record<string, unknown>;
  const profiles = Array.isArray(obj.profiles) ? obj.profiles : [];
  const ledgerObj = obj.ledger && typeof obj.ledger === "object"
    ? (obj.ledger as Record<string, unknown>)
    : null;
  const k2Obj = obj.kun_2000 && typeof obj.kun_2000 === "object"
    ? (obj.kun_2000 as Record<string, unknown>)
    : null;

  const hasFlatLedger =
    ledgerObj !== null ||
    k2Obj !== null ||
    typeof obj.published_classical_bits === "number" ||
    typeof obj.claim_512_status === "string";

  if (!hasFlatLedger && profiles.length > 0) {
    return { ...fallback, mode: "profiles_only", profileCount: profiles.length };
  }

  const obligations = Array.isArray(obj.obligations) && obj.obligations.length > 0
    ? obj.obligations
        .filter((item): item is Record<string, unknown> => Boolean(item && typeof item === "object"))
        .map((item) => ({
          id: str(item.id ?? item.code, "OB"),
          status: str(item.status, "OPEN")
        }))
    : fallback.obligations;

  return {
    mode: hasFlatLedger ? "live_ledger" : "fallback",
    profileId: str(obj.profile_id, fallback.profileId),
    publishedClassicalBits: num(obj.published_classical_bits, fallback.publishedClassicalBits),
    ledger: {
      prox: num(ledgerObj?.prox, fallback.ledger.prox),
      fs: num(ledgerObj?.fs, fallback.ledger.fs),
      commit: num(ledgerObj?.commit, fallback.ledger.commit),
      bindingTerm: str(ledgerObj?.binding_term, fallback.ledger.bindingTerm)
    },
    claim512Status: str(obj.claim_512_status, fallback.claim512Status),
    obligations,
    kun2000: {
      quantumBits: num(k2Obj?.quantum_bits, fallback.kun2000.quantumBits),
      classicalBits: num(k2Obj?.classical_bits, fallback.kun2000.classicalBits),
      floorQuantumBits: num(k2Obj?.floor_quantum_bits, fallback.kun2000.floorQuantumBits),
      degree: num(k2Obj?.degree, fallback.kun2000.degree),
      spongeId: str(k2Obj?.sponge_id, fallback.kun2000.spongeId),
      lanes: num(k2Obj?.lanes, fallback.kun2000.lanes),
      capacityBits: num(k2Obj?.capacity_bits, fallback.kun2000.capacityBits),
      squeezes: num(k2Obj?.squeezes, fallback.kun2000.squeezes),
      outputBytes: num(k2Obj?.output_bytes, fallback.kun2000.outputBytes),
      q: num(k2Obj?.q, fallback.kun2000.q),
      n0: num(k2Obj?.n0, fallback.kun2000.n0),
      claimable: Boolean(k2Obj?.claimable ?? false),
      verifierBuilt: Boolean(k2Obj?.verifier_built ?? false)
    },
    profileCount: profiles.length
  };
}
