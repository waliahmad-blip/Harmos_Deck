export interface GuideScenario {
  readonly sector: string;
  readonly outcome: string;
  readonly example: string;
}

export interface GuideTopic {
  readonly id: string;
  readonly title: string;
  readonly analogy: string;
  readonly plain: string;
  readonly math: string;
  readonly scenarios: readonly GuideScenario[];
}

export const HARMOS_GUIDE_TOPICS: readonly GuideTopic[] = [
  {
    id: "soundness",
    title: "Soundness Ledger",
    analogy: "Like a vault rating tested by engineers, not guessed by marketing.",
    plain:
      "How hard it is to fake a Harmos approval. We put our mathematically proven number first, and keep early estimates and accounting checks strictly separated so auditors always know what is proven today.",
    math:
      "PROVEN: 1625.7 bits (FRI Theorem 3.3, ECCC TR17-134 rev2, ell=5001, rho=1/16, n=2^17). CONJECTURED: 20053.33 bits generic sponge ceiling (min(n,r,c)/3 at 1880 lanes). ACCOUNTING: 20001.07 quantum bits (challenge space halved, FS alpha AUDIT PENDING).",
    scenarios: [
      {
        sector: "Tier-1 Banks & Clearing",
        outcome: "Unforgeable pre-settlement checks",
        example: "Before an autonomous agent clears a $50M wire, risk officers get a proven floor showing the approval math cannot be forged.",
      },
      {
        sector: "Sovereign Ministries",
        outcome: "Long-horizon archive integrity",
        example: "National procurement and defense records stay verifiable even against adversaries harvesting encrypted traffic today.",
      },
      {
        sector: "External Auditors",
        outcome: "Zero blended claims",
        example: "Inspectors review PROVEN, CONJECTURED, and ACCOUNTING in separate lanes with no inflated headline score.",
      },
    ],
  },
  {
    id: "speed",
    title: "Verification Velocity",
    analogy: "Like replacing a manual bag search with an instant biometric gate.",
    plain:
      "Strong math used to be painfully slow. Harmos cut full proof round-trip time from nearly half an hour down to under 80 seconds, making real-time institutional checks practical.",
    math:
      "Baseline 1754.06s (old 948-lane sponge) reduced to 78.99s (1880-lane sponge, 7520-byte digest in 1 squeeze). Measured speedup: 22.21x, 4/4 tests green.",
    scenarios: [
      {
        sector: "Treasury & Payments",
        outcome: "Intraday settlement fit",
        example: "Batch verification completes inside active clearing windows instead of pushing transactions to overnight settlement.",
      },
      {
        sector: "Healthcare & Insurance",
        outcome: "Faster patient approvals",
        example: "AI-assisted pre-authorizations can be cryptographically sealed in minutes without delaying care decisions.",
      },
    ],
  },
  {
    id: "astrolabe",
    title: "Proof Ring (Merkle Ledger)",
    analogy: "Like a chain of linked wax seals on a royal ledger.",
    plain:
      "Every decision is linked to the ones before it. If someone quietly changes even a single digit of a past record, the mathematical chain breaks immediately and alerts everyone inspecting the ring.",
    math:
      "SHA-512 (64-byte digest) with domain-separated leaf and node prefixes. Odd nodes promote structurally with no redundant hash step.",
    scenarios: [
      {
        sector: "Regulators & Courts",
        outcome: "Selective proof without exposure",
        example: "Prove one specific ruling belongs to the locked archive without handing over sensitive private customer files.",
      },
      {
        sector: "Supply Chain & Customs",
        outcome: "End-to-end provenance",
        example: "Customs manifests and factory inspection logs link into one tamper-evident chain from origin port to border.",
      },
    ],
  },
  {
    id: "sandbox",
    title: "Threat Sandbox",
    analogy: "Like a flight simulator where pilots safely trigger every alarm.",
    plain:
      "A live crash-test room. It shows how Harmos blocks tampered keys, replayed approvals, and forged signatures before they ever touch real money, infrastructure, or citizen records.",
    math:
      "5-boolean verification gate checks integrity, domain separation, quorum consensus, freshness, and signature validity against a 16-row attack docket.",
    scenarios: [
      {
        sector: "Central Banks & CISOs",
        outcome: "Board-ready resilience demos",
        example: "Security leaders demonstrate real attack blocking during regulatory exams without risking production rails.",
      },
      {
        sector: "Enterprise AI Teams",
        outcome: "Safe pre-launch testing",
        example: "Verify policy guardrails hold against adversarial prompts before connecting autonomous agents to live APIs.",
      },
    ],
  },
  {
    id: "notary",
    title: "Independent Verifier",
    analogy: "Like verifying a passport watermark with your own UV light.",
    plain:
      "You do not have to trust Harmos to check a Harmos receipt. Anyone with the receipt ID and signature can confirm independently that the approval is genuine and untouched.",
    math:
      "Post-quantum ML-DSA-87 signature verification paired with Merkle inclusion path recomputation. Zero telemetry emitted by the verifier surface.",
    scenarios: [
      {
        sector: "Cross-Border Settlement",
        outcome: "Shared trust without a middleman",
        example: "Two banks in different countries verify the same payment receipt independently without sharing internal databases.",
      },
      {
        sector: "Legal Discovery",
        outcome: "Courtroom-ready receipts",
        example: "Opposing counsel or a judge can confirm an AI decision record was never altered after it was issued.",
      },
    ],
  },
  {
    id: "intercept",
    title: "Policy Gate",
    analogy: "Like an air-traffic controller approving every takeoff first.",
    plain:
      "Every sensitive AI action passes through a verification checkpoint before it executes. Risky or out-of-policy requests are paused or blocked automatically with a full audit trail.",
    math:
      "Multi-agent quorum evaluation with explicit policy verdicts and cryptographic citation binding.",
    scenarios: [
      {
        sector: "Energy & Critical Grids",
        outcome: "No silent runaway actions",
        example: "Autonomous load-balancing recommendations are policy-checked before reaching substation actuators.",
      },
      {
        sector: "Capital Markets",
        outcome: "Pre-trade compliance lock",
        example: "Out-of-mandate trades are intercepted and logged before reaching the execution venue.",
      },
    ],
  },
  {
    id: "mandate",
    title: "Authority & Governance",
    analogy: "Like dual-key launch codes tied to named officers.",
    plain:
      "Defines who is allowed to sign, approve, revoke, or override actions. Every key and permission change is recorded so accountability is always clear.",
    math:
      "Role-bound cryptographic identity plane with explicit key lifecycle and revocation gates.",
    scenarios: [
      {
        sector: "Board & Executive Oversight",
        outcome: "Clear chain of command",
        example: "Instant key revocation when an executive or vendor leaves, with every prior action permanently attributable.",
      },
      {
        sector: "Public Agencies",
        outcome: "Statutory compliance",
        example: "Strict separation between operators who propose actions and officers authorized to seal them.",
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
    body: "Harmos never hides estimates inside math. Our proven security floor is 1625.7 bits, front and center, with Conjectured and Accounting kept in separate lanes.",
  },
  {
    id: "tour-speed",
    targetTopicId: "speed",
    stepLabel: "02 / 04",
    title: "Built for Real-Time Speed",
    body: "Full verification round-trips dropped from 1754.06 seconds to 78.99 seconds, a 22.21x speedup built for live banking and government workflows.",
  },
  {
    id: "tour-astrolabe",
    targetTopicId: "astrolabe",
    stepLabel: "03 / 04",
    title: "Tamper-Evident Proof Ring",
    body: "Every decision links together like a chain of wax seals. Alter a single letter later and the Proof Ring flags it instantly.",
  },
  {
    id: "tour-sandbox",
    targetTopicId: "sandbox",
    stepLabel: "04 / 04",
    title: "Gaze, Hover, or Tap Anywhere",
    body: "Pause your cursor over any section on desktop, tap Guide on mobile, or press G anytime for plain-English explanations and real-world scenarios.",
  },
] as const;
