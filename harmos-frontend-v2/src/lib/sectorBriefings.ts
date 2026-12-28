import type { SectorProfileId } from "./consoleRoutes";

export interface SectorCapability {
  readonly code: string;
  readonly title: string;
  readonly detail: string;
}

export interface SectorBriefing {
  readonly id: SectorProfileId;
  readonly index: string;
  readonly name: string;
  readonly shortLabel: string;
  readonly accent: "proof" | "intel" | "amber";
  readonly kicker: string;
  readonly headline: string;
  readonly manifesto: string;
  readonly threatStopped: string;
  readonly deploymentModel: string;
  readonly capabilities: readonly SectorCapability[];
  readonly outcomes: readonly string[];
}

export const SECTOR_BRIEFINGS: readonly SectorBriefing[] = [
  {
    id: "banking",
    index: "01",
    name: "Banks & Payment Networks",
    shortLabel: "BANKS & PAYMENTS",
    accent: "proof",
    kicker: "PRE-SETTLEMENT AUTHORIZATION LAYER",
    headline: "STOP UNAUTHORISED INSTRUCTIONS BEFORE A SINGLE CENT SETTLES.",
    manifesto:
      "Modern banking rails move at machine speed, where a single compromised AI agent, treasury script, or API key can drain liquidity in milliseconds. Harmos sits directly in front of settlement: every instruction is evaluated fail-closed, sealed with a post-quantum receipt, and made verifiable offline by central bank examiners without touching your core banking ledger.",
    threatStopped:
      "Rogue autonomous treasury transfers, prompt-injected payment APIs, and harvest-now-decrypt-later attacks on long-lived settlement archives.",
    deploymentModel:
      "Inline pre-settlement policy gate with zero core-banking replacement. Drops in front of SWIFT, FedNow, SEPA, and internal treasury APIs.",
    capabilities: [
      {
        code: "PRE-01",
        title: "Fail-Closed Pre-Settlement Interception",
        detail: "Halt anomalous wire, liquidity, and API instructions before finality. If policy or custody is unreachable, execution stops automatically.",
      },
      {
        code: "PQC-02",
        title: "Post-Quantum Execution Receipts",
        detail: "Every approved or refused instruction receives a tamper-evident cryptographic receipt engineered for multi-decade quantum-era retention.",
      },
      {
        code: "AUD-03",
        title: "Zero-Access Regulator Notary",
        detail: "Examiners verify exported receipt bundles offline or via the isolated Notary surface with zero access to internal bank databases.",
      },
    ],
    outcomes: [
      "Zero core-banking rewrite required",
      "Machine-speed interception before funds move",
      "Cryptographic non-repudiation for every instruction",
      "Isolated regulator verification with zero internal telemetry",
    ],
  },
  {
    id: "government",
    index: "02",
    name: "Governments & Sovereign Ministries",
    shortLabel: "GOVERNMENTS",
    accent: "intel",
    kicker: "SOVEREIGN AI & INTER-AGENCY COMMAND GATING",
    headline: "SOVEREIGN CONTROL OVER AUTONOMOUS DECISIONS AND NATIONAL ARCHIVES.",
    manifesto:
      "Public-sector agencies cannot outsource trust to opaque AI vendors or unverified logs. Harmos enforces constitutional and statutory guardrails before any automated directive executes, seals every decision into an append-only cryptographic chronicle, and lets oversight bodies verify exported receipt bundles via the isolated Notary surface.",
    threatStopped:
      "Unauthorised inter-agency automation, silent policy drift, falsified audit trails, and foreign quantum decryption of sovereign state records.",
    deploymentModel:
      "Sovereign-cloud deployment with strict surface isolation between operator command consoles and independent oversight verifiers.",
    capabilities: [
      {
        code: "SOV-01",
        title: "Statutory Policy Enforcement Gate",
        detail: "Enforce binding legal, jurisdictional, and clearance rules before AI or automated workflows trigger public-sector actions.",
      },
      {
        code: "NOT-02",
        title: "Isolated Oversight & Parliamentary Audit",
        detail: "Independent inspectors verify sealed receipts through the isolated Notary workstation without touching operational databases.",
      },
      {
        code: "ARC-03",
        title: "Multi-Decade Quantum-Era Integrity",
        detail: "Archival receipts are bound with NUL-terminated domain tags and Harmos post-quantum cryptography designed for long-horizon state records.",
      },
    ],
    outcomes: [
      "Isolated regulator Notary surface with zero internal DB access",
      "Full sovereign custody of signing keys and policy state",
      "Offline regulatory and judicial receipt verification",
      "Verifiable chain of custody across every automated directive",
    ],
  },
  {
    id: "defense",
    index: "03",
    name: "Defence Contractors & Critical Infrastructure",
    shortLabel: "DEFENCE & INFRA",
    accent: "amber",
    kicker: "FAIL-CLOSED AUTONOMOUS SYSTEMS & CUSTODY",
    headline: "CRYPTOGRAPHIC COMMAND INTEGRITY FOR MISSION-CRITICAL SYSTEMS.",
    manifesto:
      "When autonomous platforms, grid controllers, or classified supply-chain pipelines act at machine speed, post-incident forensics is too late. Harmos enforces deterministic fail-closed authorization before actuation, binds every command to hardware-backed custody posture, and seals telemetry against future quantum cryptanalysis.",
    threatStopped:
      "Compromised command-and-control APIs, supply-chain instruction tampering, unauthorized autonomous actuation, and quantum-era intelligence harvesting.",
    deploymentModel:
      "Hardened fail-closed enclave and HSM/KMS-ready custody architecture with RAM-only operator clearance and zero persistent browser credentials.",
    capabilities: [
      {
        code: "DEF-01",
        title: "Fail-Closed Command Interception",
        detail: "Every autonomous or API-driven command is gated against active mission policy and revocation registries before execution.",
      },
      {
        code: "HSM-02",
        title: "Sovereign Custody & Instant Revocation",
        detail: "Centralized authority state tracks active signing keys, rotation audit trails, and immediate actor/key revocation.",
      },
      {
        code: "QNT-03",
        title: "Post-Quantum Receipt Sealing",
        detail: "Execution receipts carry verifiable post-quantum signatures and Merkle chain linkage built for high-assurance defense compliance.",
      },
    ],
    outcomes: [
      "Fail-closed posture under degraded or contested links",
      "RAM-only operator token custody with auto-zeroize",
      "Strict 5-boolean cryptographic receipt verification gate",
      "Deterministic audit trail for classified program oversight",
    ],
  },
  {
    id: "enterprise",
    index: "04",
    name: "Fortune 500 Enterprise",
    shortLabel: "FORTUNE 500",
    accent: "proof",
    kicker: "AUTONOMOUS AI & HIGH-VALUE API GUARDRAILS",
    headline: "DEPLOY AUTONOMOUS AI AT SCALE WITHOUT SURRENDERING GOVERNANCE.",
    manifesto:
      "Enterprises are wiring AI agents directly into ERP, procurement, cloud infrastructure, and customer operations. Harmos provides the single pre-execution security boundary: intercepting high-value actions before they commit, recording verifiable verdicts and appeals, and giving boards and external auditors mathematical proof of compliance.",
    threatStopped:
      "Hallucinated ERP/procurement actions, runaway agentic workflows, unverified AI outputs, and indefensible compliance audits.",
    deploymentModel:
      "Non-invasive API gateway integration across internal AI agents, copilot pipelines, and enterprise automation buses.",
    capabilities: [
      {
        code: "ENT-01",
        title: "Real-Time Agentic Execution Gating",
        detail: "Inspect, approve, flag, or halt autonomous AI instructions and high-value API calls before they mutate production systems.",
      },
      {
        code: "APL-02",
        title: "Structured Appeals & Watchlist Governance",
        detail: "Every verdict can be challenged through a formal appeal docket or monitored continuously for policy and evidence drift.",
      },
      {
        code: "BRD-03",
        title: "Board-Ready Cryptographic Proof",
        detail: "Export self-contained receipt bundles that external auditors can verify in seconds without privileged access to internal infrastructure.",
      },
    ],
    outcomes: [
      "Safe adoption of autonomous AI across mission-critical workflows",
      "End-to-end verdict history, appeals, and refusal logging",
      "Zero-trust verification for external auditors and partners",
      "Future-proof post-quantum cryptographic foundation",
    ],
  },
] as const;

export function getSectorBriefing(id: SectorProfileId): SectorBriefing {
  return SECTOR_BRIEFINGS.find((s) => s.id === id) ?? SECTOR_BRIEFINGS[0];
}
