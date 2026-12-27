export type SuiteDepthRole = "OPERATOR" | "AUDITOR";
export type SuiteRouteId = "citadel" | "witness" | "intercept" | "mandate" | "notary";
export type SectorProfileId = "banking" | "defense" | "government" | "enterprise";

export interface SuiteRouteSpec {
  id: SuiteRouteId;
  name: "Citadel" | "Witness" | "Intercept" | "Mandate" | "Notary";
  hash: "/" | "#/witness" | "#/intercept" | "#/mandate" | "#/notary";
  isolatedVerifierView: boolean;
  summary: string;
}

export interface SectorProfile {
  id: SectorProfileId;
  label: string;
  ingressChannels: readonly string[];
  protectedSystems: readonly string[];
  railsOrBoundaries: readonly string[];
  externalVerifiers: readonly string[];
  ceilingUnit: string;
}

export const HARMOS_SUITE_A: readonly SuiteRouteSpec[] = [
  {
    id: "citadel",
    name: "Citadel",
    hash: "/",
    isolatedVerifierView: false,
    summary: "Live 8-block command surface with Operator/Auditor depth toggle.",
  },
  {
    id: "witness",
    name: "Witness",
    hash: "#/witness",
    isolatedVerifierView: false,
    summary: "Pre-execution refusals, replays, anomalies, and untrusted ingress streams.",
  },
  {
    id: "intercept",
    name: "Intercept",
    hash: "#/intercept",
    isolatedVerifierView: false,
    summary: "Identity, authority scope, hard ceilings, revocation, and HSM rotation.",
  },
  {
    id: "mandate",
    name: "Mandate",
    hash: "#/mandate",
    isolatedVerifierView: false,
    summary: "Post-quantum sealing, zero-knowledge invariant proofs, and downstream adapters.",
  },
  {
    id: "notary",
    name: "Notary",
    hash: "#/notary",
    isolatedVerifierView: true,
    summary: "Standalone offline receipt verifier with zero internal system access.",
  },
] as const;

export const SECTOR_PROFILES: Record<SectorProfileId, SectorProfile> = {
  banking: {
    id: "banking",
    label: "Banking & Payments",
    ingressChannels: [
      "Mobile & Internet Banking",
      "Corporate Treasury & ERP",
      "AI Agents & Automated Bots",
      "Trade Finance Portals",
    ],
    protectedSystems: ["Temenos", "Flexcube", "Symbols"],
    railsOrBoundaries: ["PRISM+", "Raast", "1LINK", "NIFT"],
    externalVerifiers: ["Central Bank Examiners", "External Auditors", "Correspondent Banks", "Bank CISO"],
    ceilingUnit: "Transfer Cap",
  },
  defense: {
    id: "defense",
    label: "Defense & Aerospace",
    ingressChannels: [
      "Supplier & Logistics APIs",
      "Autonomous Drone / Fleet Agents",
      "CI/CD & Firmware Build Pipelines",
      "Cross-Domain Telemetry Links",
    ],
    protectedSystems: ["Air-Gapped MES", "PLM & CAD Vaults", "Command Gateways"],
    railsOrBoundaries: ["SIPR/NIPR-Style Enclaves", "Tactical Data Links", "Supply Chain Gates"],
    externalVerifiers: ["Program Oversight / IG", "Prime Contractor Auditors", "Incident Recovery Teams"],
    ceilingUnit: "Action Authority Scope",
  },
  government: {
    id: "government",
    label: "Government & Critical Infra",
    ingressChannels: [
      "Citizen & Agency Portals",
      "Inter-Ministry APIs",
      "Automated Benefit / Dispatch Bots",
      "OT / SCADA Control Bridges",
    ],
    protectedSystems: ["National Identity Registries", "Treasury Systems", "Grid & Utility Control"],
    railsOrBoundaries: ["Inter-Agency Gateways", "Regional Data Centers", "Public Procurement"],
    externalVerifiers: ["Auditor General", "Parliamentary Oversight", "National CERT"],
    ceilingUnit: "Policy Quota",
  },
  enterprise: {
    id: "enterprise",
    label: "Fortune 500 & Global Enterprise",
    ingressChannels: [
      "SaaS & Partner Webhooks",
      "AI Copilots & Autonomous Agents",
      "ERP / Finance Automation",
      "Cloud Infrastructure Control Planes",
    ],
    protectedSystems: ["SAP / Oracle ERP", "IAM / IdP Core", "Production Cloud Accounts"],
    railsOrBoundaries: ["Global API Gateways", "Multi-Cloud VPCs", "Vendor Integrations"],
    externalVerifiers: ["External CPA / SOC Auditors", "Board Risk Committee", "M&A Counterparties"],
    ceilingUnit: "Budget / Privilege Limit",
  },
};
