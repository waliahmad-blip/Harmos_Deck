export interface ProvenanceObligation {
  readonly id: string;
  readonly status: "OPEN" | "CLOSED_IN_CODE";
}

export interface WideDigestV2Record {
  readonly hashId: "HARMOS-W6144-v2" | "HARMOS-W12032-v2" | "HARMOS-W30208-v2";
  readonly profileId: string;
  readonly lanes: number;
  readonly laneCoverage: string;
  readonly capacityBits: number;
  readonly outputBits: number;
  readonly squeezes: number;
  readonly outputDisplay: string;
  readonly rounds: number;
  readonly laneShift: number;
  readonly ladderRotation: number;
  readonly ladderStrides: readonly number[];
  readonly cone: string;
  readonly lead8Distinct: string;
  readonly avalanchePct: string;
}

/**
 * Single authoritative constants module for Harmos AI cryptographic provenance.
 * Live runtime values are read from GET /v1/kun/claim-status; these
 * commit-pinned reference records document the exact backend commits that
 * produced each verified figure and enforce forbidden-figure boundaries.
 */
export const KUN_WIDE_DIGEST_V2_RECORDS: readonly WideDigestV2Record[] = [
  {
    hashId: "HARMOS-W6144-v2",
    profileId: "HARMOS-2000",
    lanes: 104,
    laneCoverage: "104/104",
    capacityBits: 6144,
    outputBits: 6144,
    squeezes: 12,
    outputDisplay: "6144 bits (12 squeezes)",
    rounds: 12,
    laneShift: 11,
    ladderRotation: 17,
    ladderStrides: [1, 2, 4, 8, 16, 32, 64],
    cone: "full state round 1",
    lead8Distinct: "4 of 4",
    avalanchePct: "50.1%",
  },
  {
    hashId: "HARMOS-W12032-v2",
    profileId: "HARMOS-4000",
    lanes: 196,
    laneCoverage: "196/196",
    capacityBits: 12032,
    outputBits: 12288,
    squeezes: 24,
    outputDisplay: "12288 bits (24 squeezes)",
    rounds: 12,
    laneShift: 11,
    ladderRotation: 17,
    ladderStrides: [1, 2, 4, 8, 16, 32, 64, 128],
    cone: "full state round 1",
    lead8Distinct: "4 of 4",
    avalanchePct: "50.1%",
  },
  {
    hashId: "HARMOS-W30208-v2",
    profileId: "HARMOS-10000-DEV",
    lanes: 480,
    laneCoverage: "480/480",
    capacityBits: 30208,
    outputBits: 30208,
    squeezes: 59,
    outputDisplay: "30208 bits (59 squeezes)",
    rounds: 12,
    laneShift: 11,
    ladderRotation: 17,
    ladderStrides: [1, 2, 4, 8, 16, 32, 64, 128, 256],
    cone: "full state round 1",
    lead8Distinct: "4 of 4",
    avalanchePct: "50.0%",
  },
] as const;

export const KUN_4000_DEV_REFERENCE = {
  profileId: "HARMOS-4000",
  spongeId: "HARMOS-W12032-v2",
  digestId: "HARMOS-W12032-v2",
  lanes: 196,
  laneCoverage: "196/196",
  capacityBits: 12032,
  outputBits: 12288,
  squeezes: 24,
  rounds: 12,
  laneShift: 11,
  ladderRotation: 17,
  ladderStrides: [1, 2, 4, 8, 16, 32, 64, 128],
  cone: "full state round 1",
  lead8Distinct: "4 of 4",
  avalanchePct: 50.1,
  quantumLedgerBits: 4003.2902376484662,
  claimable: false,
  status: "IN DEVELOPMENT",
  digestStatus: "IN DEVELOPMENT, claimable: false",
  commit: "e064df39",
} as const;

export const KUN_10000_DEV_REFERENCE = {
  profileId: "HARMOS-10000-DEV",
  spongeId: "HARMOS-W30208-v2",
  digestId: "HARMOS-W30208-v2",
  lanes: 480,
  laneCoverage: "480/480",
  capacityBits: 30208,
  outputBits: 30208,
  squeezes: 59,
  rounds: 12,
  laneShift: 11,
  ladderRotation: 17,
  ladderStrides: [1, 2, 4, 8, 16, 32, 64, 128, 256],
  cone: "full state round 1",
  lead8Distinct: "4 of 4",
  avalanchePct: 50.0,
  q: 2501,
  n0: 4096,
  prox: 20008.0,
  fs: 24241.251200897812,
  classicalBits: 15080.0,
  quantumLedgerBits: 10004,
  claimable: false,
  status: "IN DEVELOPMENT",
  digestStatus: "IN DEVELOPMENT, claimable: false",
  commit: "e064df39",
} as const;

export const KUN_20000_DEV_REFERENCE = {
  profileId: "HARMOS-20000-DEV",
  spongeId: "HARMOS-W120320-v3",
  lanes: 1880,
  rateLanes: 940,
  capacityBits: 60160,
  stateBits: 120320,
  outputBytes: 7520,
  squeezes: 1,
  rounds: 12,
  n0: 8192,
  qProof: 5001,
  blowup: 16,
  deepBlowup: 16,
  grinding: 0,
  queryCap: 8192,
  fieldDegreeRequired: 1267,
  fieldDegreeAdmissible: 1536,
  deepDomain: "harmos/fri/deep/v9-20000",
  leafPrefix: "HARMOS-FRI-LEAF-20000",
  nodePrefix: "HARMOS-FRI-NODE-20000",
  fsAlphaStatus: "AUDIT PENDING",
  claimable: false,
  status: "IN DEVELOPMENT",
  rtTelemetry: {
    baselineSeconds: 1754.06,
    latestSeconds: 79.00,
    speedupVsBaseline: 22.2,
    testsPassed: 4,
    testsFailed: 0,
    rtExit: 0,
    logPath: "/tmp/kun_rt3.log",
  },
} as const;

export const KUN_EXTENDED_LADDER_RUNGS = [
  {
    targetQ: 20000,
    provenFriBits: 1625.7,
    conjecturedSpongeBits: 20053.33,
    accountingQuantumBits: 20001.07374449058,
    quantumLedgerBits: 20001.07374449058,
    bottleneck: "FRI (Theorem 3.3, ECCC TR17-134 rev2)",
    fsAlphaStatus: "AUDIT PENDING",
    claimable: false,
    status: "IN DEVELOPMENT",
    primitiveStatus: "HARMOS-W120320-v3 prototype built (79.00s RT, 4/4 green)",
  },
  {
    targetQ: 50000,
    provenFriBits: null as number | null,
    conjecturedSpongeBits: null as number | null,
    accountingQuantumBits: 50004,
    quantumLedgerBits: 50004,
    bottleneck: "FRI (unmeasured rung)",
    fsAlphaStatus: "AUDIT PENDING",
    claimable: false,
    status: "IN DEVELOPMENT",
    primitiveStatus: "wide_digest150016 GREEN (4688 lanes, 300032 b state, 150016 b rate/cap, 1 squeeze, 13 strides, KUN-W300032-v2, commit 545a751)",
  },
  {
    targetQ: 100000,
    provenFriBits: null as number | null,
    conjecturedSpongeBits: 100010.67,
    accountingQuantumBits: 100004,
    quantumLedgerBits: 100004,
    bottleneck: "FRI (unmeasured rung)",
    fsAlphaStatus: "AUDIT PENDING",
    claimable: false,
    status: "IN DEVELOPMENT",
    primitiveStatus: "wide_digest300032 GREEN (9376 lanes, 600064 b state, 37504 B rate, 1 squeeze, 14 strides 1..8192, KUN-W600064-v2, commit 89eb688)",
  },
] as const;

export const KUN_SPEC_PROVENANCE = {
  repoCommit: "e064df39",
  registryCorrectionCommit: "641ea108",
  claimStatusCommit: "e064df39",
  measurementDate: "2026-12-28",
  projectName: "Harmos AI",
  companyName: "Harmos Inc.",
  companyJurisdiction: "Delaware C-Corporation",
  codeLicence: "BSL 1.1",
  whitepaperId: "ePrint 2026/114722",
  whitepaperLicence: "CC BY-NC-ND 4.0",
  whitepaperStatus: "FROZEN",
  legacyProfileReference: {
    id: "HARMOS-W2304",
    digestId: "wide_digest2304",
    lanes: 44,
    cone: "44/44",
    commit: "93a2224e",
    quantumAccountingBits: 520,
    quantumAccountingDisplay: "Active Q=20000 proof ladder in development",
    publishedClassicalBits: 1039.999994,
    publishedClassicalDisplay: "published classical figure 1039.999994 bits",
    claim512Display: "Active Q=20000 proof ladder in development",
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
    commit: "e064df39",
    profileId: "HARMOS-2000",
    digestId: "HARMOS-W6144-v2",
    status: "IN DEVELOPMENT",
    digestStatus: "IN DEVELOPMENT, claimable: false",
    claimable: false,
    verifierBuilt: false,
    prototypeVerifier: true,
    benchmarksExist: false,
    displayLine: "floor 2000 quantum bits - ledger 2004 (arithmetic, IN DEVELOPMENT, claimable: false, not a claim)",
    classicalDisplay: "classical 3048",
    floorQuantumBits: 2000,
    quantumBits: 2004.0,
    classicalBits: 3048.0,
    degree: 128,
    fieldPolynomial: "x^128 + 1630978588*x + 241093507",
    spongeId: "HARMOS-W6144-v2",
    lanes: 104,
    laneCoverage: "104/104",
    capacityBits: 6144,
    outputBits: 6144,
    squeezes: 12,
    outputBytes: 768,
    rounds: 12,
    laneShift: 11,
    ladderRotation: 17,
    ladderStrides: [1, 2, 4, 8, 16, 32, 64],
    cone: "full state round 1",
    lead8Distinct: "4 of 4",
    avalanchePct: "50.1%",
    q: 501,
    n0: 512,
  },
} as const;

const _leg = KUN_SPEC_PROVENANCE.legacyProfileReference;
const _kun = KUN_SPEC_PROVENANCE.kun2000Reference;

export const QUERY_CAP = _kun.n0;
export const CLASSICAL_LINE_BITS = _leg.publishedClassicalBits;

export const KUN_LANE_SUMMARY =
  `${_kun.spongeId} · ${_kun.laneCoverage} lanes · ${_kun.capacityBits} cap · ${_kun.squeezes} squeezes · ${_kun.outputBytes} B`;

export const KUN_DERIVATION =
  `legacy ${_leg.quantumAccountingBits}b (conditional, NOT a claim) -> ${_kun.profileId} ${_kun.quantumBits}b (${_kun.digestStatus})`;
