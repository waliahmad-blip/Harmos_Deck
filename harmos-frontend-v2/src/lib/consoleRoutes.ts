export type ConsoleDepthRole = "OPERATOR" | "AUDITOR";
export type ConsoleRouteId = "bastion" | "witness" | "intercept" | "mandate" | "notary";
export type SectorProfileId = "banking" | "enterprise" | "defense" | "government";

export interface ConsoleRouteSpec {
  readonly id: ConsoleRouteId;
  readonly name: "Bastion" | "Witness" | "Intercept" | "Mandate" | "Notary";
  readonly path: "/" | "/witness" | "/intercept" | "/mandate" | "/notary";
  readonly hash: "#/" | "#/witness" | "#/intercept" | "#/mandate" | "#/notary";
  readonly isolatedVerifierView: boolean;
  readonly summary: string;
}

export interface SectorProfile {
  readonly id: SectorProfileId;
  readonly label: string;
  readonly scope: string;
}

export const CONSOLE_ROUTES: readonly ConsoleRouteSpec[] = [
  {
    id: "bastion",
    name: "Bastion",
    path: "/",
    hash: "#/",
    isolatedVerifierView: false,
    summary: "Single pre-settlement command dashboard and live truth posture.",
  },
  {
    id: "witness",
    name: "Witness",
    path: "/witness",
    hash: "#/witness",
    isolatedVerifierView: false,
    summary: "Soundness ledger, withdrawn 512-bit claim, obligations, and KUN-2000 dev specification.",
  },
  {
    id: "intercept",
    name: "Intercept",
    path: "/intercept",
    hash: "#/intercept",
    isolatedVerifierView: false,
    summary: "Incoming instruction verification channels, history, watchlist, and appeals.",
  },
  {
    id: "mandate",
    name: "Mandate",
    path: "/mandate",
    hash: "#/mandate",
    isolatedVerifierView: false,
    summary: "Authority policies, custody readiness, revocation, and operator profile.",
  },
  {
    id: "notary",
    name: "Notary",
    path: "/notary",
    hash: "#/notary",
    isolatedVerifierView: true,
    summary: "Isolated regulator receipt verifier with zero internal telemetry or database access.",
  },
] as const;

export const SECTOR_PROFILES: readonly SectorProfile[] = [
  { id: "banking", label: "Banks & Payment Networks", scope: "Pre-settlement instruction authorization (no core-banking replacement)" },
  { id: "enterprise", label: "Fortune 500 Enterprise", scope: "Autonomous AI and high-value API execution gating" },
  { id: "defense", label: "Defence Contractors", scope: "Post-quantum sealing and verifiable execution receipts" },
  { id: "government", label: "Governments", scope: "Machine-speed attack interception and offline regulatory audit" },
] as const;
