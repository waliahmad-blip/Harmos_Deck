export interface ProvenanceObligation {
  readonly id: string;
  readonly status: string;
}

export const KUN_SPEC_PROVENANCE = {
  repoCommit: "4e7099b5",
  measurementCommit: "02a8e50",
  measurementDate: "2026-12-27",
  projectName: "Harmos AI",
  companyName: "Harmos Inc.",
  companyJurisdiction: "Delaware C-Corporation",
  codeLicence: "BSL 1.1",
  whitepaperId: "ePrint 2026/114722",
  whitepaperLicence: "CC BY-NC-ND 4.0",
  whitepaperStatus: "FROZEN",
  legacyProfileReference: {
    id: "HARMOS-W2304",
    quantumAccountingBits: 520,
    quantumAccountingLabel: "quantum accounting (conditional) - not a claim",
    publishedClassicalBits: 1000.0,
    ledger: {
      prox: 1040.0,
      fs: 1057.888725,
      commit: 1000.0,
      bindingTerm: "commit"
    },
    claimStatus: "WITHDRAWN",
    obligations: [
      { id: "H1", status: "OPEN" },
      { id: "H2a", status: "OPEN" },
      { id: "H2b", status: "CLOSED_IN_CODE" },
      { id: "H3", status: "OPEN" }
    ] as readonly ProvenanceObligation[]
  },
  kun2000Reference: {
    id: "KUN-2000",
    status: "IN DEVELOPMENT",
    claimable: false,
    verifierBuilt: false,
    prototypeNote: "a prototype prove/verify exists; benchmarks do not",
    obligationsNote: "Four obligations (H1, H2a, H2b closed in code, H3) unchanged; H3 is harder at degree 128.",
    quantumBits: 2004,
    classicalBits: 3048,
    floorQuantumBits: 2000,
    degree: 128,
    spongeId: "HARMOS-W6144",
    lanes: 104,
    capacityBits: 6144,
    squeezes: 12,
    outputBytes: 768,
    q: 501,
    n0: 512
  }
} as const;

const _leg = KUN_SPEC_PROVENANCE.legacyProfileReference;
const _kun = KUN_SPEC_PROVENANCE.kun2000Reference;

export const QUERY_CAP = _kun.n0;
export const CLASSICAL_LINE_BITS = _leg.publishedClassicalBits;

export const KUN_LAST_KNOWN = {
  commit: KUN_SPEC_PROVENANCE.measurementCommit,
  landing: "KUN-2000 IN DEV (NOT CLAIMABLE)",
  currency_label: "HISTORICAL SNAPSHOT",
  profile_id: _leg.id,
  published_classical_bits: _leg.publishedClassicalBits,
  quantum_accounting_bits: _leg.quantumAccountingBits,
  quantum_accounting_status: "CONDITIONAL",
  ledger: { ..._leg.ledger },
  claim_512_status: _leg.claimStatus,
  claim_withdrawn: true,
  obligations: _leg.obligations.map((o) => ({ ...o })),
  open_items: ["H1", "H2a", "H3"] as const,
  end_to_end_bits: _leg.quantumAccountingBits,
  proximity_bits: _leg.ledger.prox,
  fs_bits: _leg.ledger.fs,
  commit_bits: _leg.ledger.commit,
  challenge_bits: 0,
  hash_bits: 0,
  num_queries: _kun.n0,
  digest: "HARMOS-W6144",
  digest_bytes: _kun.outputBytes,
  source: "src/lib/kunNumbers.ts",
  v4_measured_quantum_ceiling_bits: 526.15,
  v4_digest_quantum_bits: 682.67,
  v4_measured_commit_phase_bits: _leg.ledger.commit,
  kun_2000: {
    status: _kun.status,
    claimable: _kun.claimable,
    verifier_built: _kun.verifierBuilt,
    quantum_bits: _kun.quantumBits,
    classical_bits: _kun.classicalBits,
    floor_quantum_bits: _kun.floorQuantumBits,
    degree: _kun.degree,
    sponge_id: _kun.spongeId,
    lanes: _kun.lanes,
    capacity_bits: _kun.capacityBits,
    squeezes: _kun.squeezes,
    output_bytes: _kun.outputBytes,
    q: _kun.q,
    n0: _kun.n0
  }
} as const;

export const KUN_LANE_SUMMARY =
  `${_kun.spongeId} · ${_kun.lanes} lanes · ${_kun.capacityBits} cap · ${_kun.squeezes} squeezes · ${_kun.outputBytes} B`;

export const KUN_DERIVATION =
  `legacy ${_leg.quantumAccountingBits}b (conditional) -> dev ${_kun.quantumBits}b (in development, claimable: false)`;

export const KUN_DIGEST_CARD = {
  profile_id: _kun.id,
  sponge_id: _kun.spongeId,
  capacity_bits: _kun.capacityBits,
  output_bytes: _kun.outputBytes,
  claimable: _kun.claimable,
  verifier_built: _kun.verifierBuilt
} as const;
