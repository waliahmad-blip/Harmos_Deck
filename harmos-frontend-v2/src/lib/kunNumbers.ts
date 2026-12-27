export interface ProvenanceObligation {
  readonly id: string;
  readonly status: "OPEN" | "CLOSED_IN_CODE";
}

/**
 * Single authoritative constants module for Harmos AI cryptographic provenance.
 * Live runtime values are always read from GET /v1/kun/claim-status; these
 * commit-pinned reference records document the exact backend commits that
 * produced each verified figure and enforce forbidden-figure boundaries.
 */
export const KUN_4000_DEV_REFERENCE = {
  profileId: "KUN-4000",
  digestId: "wide_digest12032",
  quantumLedgerBits: 4003.2902376484662,
  claimable: false,
  status: "IN DEVELOPMENT",
  digestStatus: "digest under revision",
} as const;

export const KUN_10000_DEV_REFERENCE = {
  profileId: "KUN-10000-DEV",
  spongeId: "W30208",
  digestId: "wide_digest30208",
  lanes: 480,
  capacityBits: 30208,
  outputBits: 12288,
  squeezes: 59,
  avalanchePct: 46.3,
  q: 2501,
  n0: 4096,
  prox: 20008.0,
  fs: 24241.251200897812,
  classicalBits: 15080.0,
  quantumLedgerBits: 10004,
  claimable: false,
  status: "IN DEVELOPMENT",
  digestStatus: "digest under revision",
  commit: "dc37752e",
} as const;

export const KUN_EXTENDED_LADDER_RUNGS = [
  {
    targetQ: 20000,
    quantumLedgerBits: 20001.07374449058,
    claimable: false,
    status: "IN DEVELOPMENT",
    primitiveStatus: "no primitive built",
  },
  {
    targetQ: 50000,
    quantumLedgerBits: 50004,
    claimable: false,
    status: "IN DEVELOPMENT",
    primitiveStatus: "no primitive built",
  },
  {
    targetQ: 100000,
    quantumLedgerBits: 100004,
    claimable: false,
    status: "IN DEVELOPMENT",
    primitiveStatus: "no primitive built",
  },
] as const;

export const KUN_SPEC_PROVENANCE = {
  repoCommit: "93a2224e",
  registryCorrectionCommit: "641ea108",
  claimStatusCommit: "93a2224e",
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
    commit: "93a2224e",
    quantumAccountingBits: 520,
    quantumAccountingDisplay: "520 quantum bits - conditional accounting, NOT a claim",
    publishedClassicalBits: 1000.0,
    publishedClassicalDisplay: "published classical figure 1000.0 bits",
    claim512Display: "512-bit quantum claim WITHDRAWN",
    ledger: {
      prox: 1040.0,
      fs: 1057.888725,
      commit: 1000.0,
      bindingTerm: "commit",
    },
    claimStatus: "WITHDRAWN",
    obligations: [
      { id: "H1", status: "OPEN" },
      { id: "H2a", status: "OPEN" },
      { id: "H2b", status: "CLOSED_IN_CODE" },
      { id: "H3", status: "OPEN" },
    ] as readonly ProvenanceObligation[],
  },
  ceilingsReference: {
    commit: "641ea108",
    v4QuantumCeilingBits: 526.15,
    v4DigestQuantumBits: 682.6666666666666,
  },
  kun2000Reference: {
    commit: "93a2224e",
    profileId: "KUN-2000-v1",
    digestId: "wide_digest6144",
    status: "IN DEVELOPMENT",
    digestStatus: "digest under revision",
    claimable: false,
    verifierBuilt: false,
    prototypeVerifier: true,
    benchmarksExist: false,
    displayLine: "floor 2000 quantum bits - ledger 2004 (arithmetic, IN DEVELOPMENT, digest under revision, not a claim)",
    classicalDisplay: "classical 3048",
    floorQuantumBits: 2000,
    quantumBits: 2004.0,
    classicalBits: 3048.0,
    degree: 128,
    fieldPolynomial: "x^128 + 1630978588*x + 241093507",
    spongeId: "HARMOS-W6144-v1",
    lanes: 104,
    capacityBits: 6144,
    squeezes: 12,
    outputBytes: 768,
    q: 501,
    n0: 512,
  },
} as const;

const _leg = KUN_SPEC_PROVENANCE.legacyProfileReference;
const _kun = KUN_SPEC_PROVENANCE.kun2000Reference;

export const QUERY_CAP = _kun.n0;
export const CLASSICAL_LINE_BITS = _leg.publishedClassicalBits;

export const KUN_LANE_SUMMARY =
  `${_kun.spongeId} · ${_kun.lanes} lanes · ${_kun.capacityBits} cap · ${_kun.squeezes} squeezes · ${_kun.outputBytes} B`;

export const KUN_DERIVATION =
  `legacy ${_leg.quantumAccountingBits}b (conditional, NOT a claim) -> ${_kun.profileId} ${_kun.quantumBits}b (IN DEVELOPMENT, claimable: false, ${_kun.digestStatus})`;
