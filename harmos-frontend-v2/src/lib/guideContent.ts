export interface GuideScenario {
  readonly sector: string;
  readonly example: string;
}

export interface GuideTopic {
  readonly id: string;
  readonly title: string;
  readonly plain: string;
  readonly math: string;
  readonly scenarios: readonly GuideScenario[];
}

export const HARMOS_GUIDE_TOPICS: readonly GuideTopic[] = [
  {
    id: "soundness",
    title: "Soundness Ledger",
    plain:
      "How hard it is to fake a Harmos approval. We lead with the mathematically proven number first, and keep early estimates and accounting checks clearly separated.",
    math:
      "PROVEN: 1625.7 bits (FRI Theorem 3.3, ECCC TR17-134 rev2, ell=5001, rho=1/16). CONJECTURED: 20053.33 bits generic sponge ceiling. ACCOUNTING: 20001.07 quantum bits (challenge space halved, FS alpha AUDIT PENDING).",
    scenarios: [
      {
        sector: "Banks & Clearing",
        example: "Before an AI agent releases a multi-million wire, compliance gets a mathematical guarantee the check cannot be forged.",
      },
      {
        sector: "Governments",
        example: "Public procurement and defense approvals stay provable even if an attacker records traffic today for future quantum hardware.",
      },
    ],
  },
  {
    id: "speed",
    title: "Verification Velocity",
    plain:
      "Heavy security used to mean waiting nearly half an hour. Harmos cut full proof round-trip time to under 80 seconds, making real-time institutional checks practical.",
    math:
      "Baseline 1754.06s (old 948-lane sponge) reduced to 78.99s (1880-lane sponge, 7520-byte digest in 1 squeeze). Measured speedup: 22.21x, 4/4 tests green.",
    scenarios: [
      {
        sector: "Treasury & Payments",
        example: "Batch verification keeps pace with intraday settlement windows instead of stalling overnight queues.",
      },
      {
        sector: "Healthcare & Insurance",
        example: "Claims reviewed by AI can be sealed and audited in minutes rather than blocking patient authorizations.",
      },
    ],
  },
  {
    id: "astrolabe",
    title: "Proof Ring (Merkle Ledger)",
    plain:
      "Think of this like a linked wax seal. If someone alters even one digit of an old receipt, the entire ring visibly breaks and alerts auditors instantly.",
    math:
      "SHA-512 (64-byte digest) with domain-separated leaf and node prefixes. Odd nodes promote structurally with no extra hash step.",
    scenarios: [
      {
        sector: "Regulators & Courts",
        example: "An external inspector can confirm one specific decision belongs to the locked archive without reading private customer records.",
      },
      {
        sector: "Supply Chain & Customs",
        example: "Every customs manifest or inspection event becomes a tamper-evident link from factory floor to border gate.",
      },
    ],
  },
  {
    id: "sandbox",
    title: "Threat Sandbox",
    plain:
      "A live crash-test room. It shows how Harmos blocks tampered keys, replayed approvals, and forged signatures before they ever touch real money or records.",
    math:
      "5-boolean verification gate checks integrity, domain separation, quorum consensus, freshness, and signature validity against a 16-row attack docket.",
    scenarios: [
      {
        sector: "Central Banks & CISOs",
        example: "Security teams test failure scenarios visually during audits without risking production rails.",
      },
      {
        sector: "Enterprise AI Teams",
        example: "Engineers verify policy guardrails hold under adversarial prompts before connecting autonomous agents to live APIs.",
      },
    ],
  },
] as const;

export const HARMOS_TOUR_STEPS = [
  {
    id: "tour-soundness",
    targetTopicId: "soundness",
    stepLabel: "01 / 04",
    title: "Start with What Is Proven",
    body: "Harmos never blends estimates with math. Our proven security floor is 1625.7 bits, front and center, so banks and auditors can verify what matters.",
  },
  {
    id: "tour-speed",
    targetTopicId: "speed",
    stepLabel: "02 / 04",
    title: "Built for Real-Time Speed",
    body: "Full verification round-trips dropped from 1754.06 seconds to 78.99 seconds, a 22.21x speedup ready for real-world institutional workflows.",
  },
  {
    id: "tour-astrolabe",
    targetTopicId: "astrolabe",
    stepLabel: "03 / 04",
    title: "Tamper-Evident Receipts",
    body: "Every decision is sealed like a cryptographic wax stamp. Change one letter later and the Proof Ring flags it immediately.",
  },
  {
    id: "tour-sandbox",
    targetTopicId: "sandbox",
    stepLabel: "04 / 04",
    title: "Explore Anywhere with Gaze & Tap",
    body: "Hover over any section on desktop, or tap the Guide button on mobile, to get plain-English explanations and real-world bank or government scenarios anytime.",
  },
] as const;
