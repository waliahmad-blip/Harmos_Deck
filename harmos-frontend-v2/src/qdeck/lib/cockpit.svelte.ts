// Cockpit Store — Svelte 5 runes (QUANTUM COMMAND)
// USPTO Patent #63/915,788

export type RailSide = "left" | "right" | "deck" | "center";

export interface ModuleDef {
  id: string;
  name: string;
  subtitle: string;
  rail: RailSide;
  color: "intel" | "amber" | "proof" | "harmos" | "noorix" | "aegis";
  /** One-line blueprint-accurate explanation for tooltips + tutorial */
  brief: string;
  /** What the operator can DO in this module (tutorial step copy) */
  hint: string;
}

/** The 10 blueprint Platform Modules + Conclave console + System Deck.
 *  Mapping of legacy panels: Receipts→Chronicle, Studio→Genesis,
 *  Machina→Stamp, Defcon→Sentinel, Fleet→map layer, Conclave→console. */
export const MODULES: readonly ModuleDef[] = [
  // ── LEFT RAIL ────────────────────────────────────────────────
  { id: "genesis",  name: "GENESIS",  subtitle: "AGENT STUDIO & SANDBOXING", rail: "left", color: "intel",
    brief: "Spawn WASM sandboxes, deploy modules, audit syscalls and meter fuel for agent code.",
    hint: "Click FOCUS to open the sandbox console — spawn a sandbox or inspect the syscall allowlist." },
  { id: "oracle",   name: "ORACLE",   subtitle: "SEMANTIC INTEL · 4-TIER RISK ROUTER", rail: "left", color: "proof",
    brief: "Routes every signal through a 4-tier risk router; epistemic scan, drift detection, RAG search.",
    hint: "Watch the risk tier router update. Use FOCUS to run a route request against the live gateway.",
  },
  { id: "citadel",  name: "CITADEL",  subtitle: "HW ENCLAVE · PQ KEY VAULT", rail: "left", color: "proof",
    brief: "Hardware-attested enclaves (SEV-SNP/TDX), PCR registers, post-quantum key vault, PUF challenge-response.",
    hint: "Green means attestation is fresh. FOCUS shows PCR registers and lets you rotate keys.",
  },
  { id: "core",     name: "CORE",     subtitle: "KERNEL · MLTA ENGINE", rail: "left", color: "intel",
    brief: "The Merkle-Ledger Trust Anchor kernel: receipt verification, Merkle proofs, manifest integrity.",
    hint: "This is the trust root — every receipt chains back to CORE. FOCUS opens manifest + Merkle status.",
  },
  { id: "sentinel", name: "SENTINEL", subtitle: "THREAT DEFENSE · ISOLATION", rail: "left", color: "amber",
    brief: "Watchdogs, circuit breakers, dead-man's switch, quarantine and slashing enforcement.",
    hint: "Amber = a breaker is tripped or a quarantine is active. FOCUS exposes trip/reset controls.",
  },
  { id: "verdict",  name: "VERDICT",  subtitle: "ADJUDICATION · DISPUTE ENGINE", rail: "left", color: "proof",
    brief: "Dispute intake, evidence pools with provenance hashing, margin-based rulings, appeals and a hash-chained verdict ledger.",
    hint: "Open the module page for the full ruling chamber — dry-run a ruling before you seal it.",
  },
  { id: "custodian", name: "CUSTODIAN", subtitle: "TREASURY · ESCROW CUSTODY", rail: "left", color: "harmos",
    brief: "Wallets, escrow holds, settlement batches with a 25bps fee, payout schedules and co-sign withdrawal policies.",
    hint: "Custody mode is SIMULATED — the ledger is hash-chained and final, the money movement is not real yet.",
  },
  // ── RIGHT RAIL ───────────────────────────────────────────────
  { id: "stamp",    name: "STAMP",    subtitle: "TRUST & VERIFICATION PROTOCOL", rail: "right", color: "proof",
    brief: "Digital twins bound by PUF chips, 3-of-4 threshold escrow, cross-border manifests, FX lock.",
    hint: "The phase strip shows the mission lifecycle: Initiation → Validation → Execution → Settlement.",
  },
  { id: "synod",    name: "SYNOD",    subtitle: "TRI-AGENT COUNCIL", rail: "right", color: "aegis",
    brief: "Harmos (#00E5FF) + Noorix (#A855F7) + Aegis (#F59E0B). 2-of-3 quorum; Aegis holds unconditional veto.",
    hint: "Live votes stream from /ws/synod. FOCUS opens deliberation transcripts and quorum simulation.",
  },
  { id: "chronicle", name: "CHRONICLE", subtitle: "MERKLE AUDIT TRAIL", rail: "right", color: "proof",
    brief: "Append-only Merkle-DAG of every event. Inclusion proofs, zkML verification, external anchors.",
    hint: "Every receipt that lands in the ticker is sealed here. FOCUS opens the DAG explorer.",
  },
  { id: "conduit",  name: "CONDUIT",  subtitle: "P2P MESH SYNC", rail: "right", color: "intel",
    brief: "Noise-encrypted peer mesh: Kademlia DHT, PBFT consensus, CRDT delta sync, ingress sanitizer.",
    hint: "Node count and sync lag update live. FOCUS shows the DHT routing table and BFT round.",
  },
  { id: "realm",    name: "REALM",    subtitle: "COCKPIT TELEMETRY", rail: "right", color: "intel",
    brief: "Fleet posture, DEFCON level, active agents, gateway health and system uptime.",
    hint: "This is your situational summary. DEFCON changes propagate to every rail.",
  },
  { id: "herald",   name: "HERALD",   subtitle: "NOTIFICATION PLANE · BROADCAST MESH", rail: "right", color: "intel",
    brief: "Every verdict, settlement and order event publishes here and fans out to subscriptions with tracked, retryable delivery.",
    hint: "The dispatch web lights a spoke per delivery. Webhook egress is simulated in Phase 3.",
  },
  { id: "agora",    name: "AGORA",    subtitle: "AGENT SERVICE MARKETPLACE", rail: "right", color: "amber",
    brief: "Sellers publish service listings, buyers place orders, escrow rides CUSTODIAN, disputes escalate to VERDICT.",
    hint: "Place an order on the module page — watch the escrow hold appear in CUSTODIAN.",
  },
  { id: "bazar",    name: "BAZAR",    subtitle: "SEALED P2P MARKETPLACE", rail: "right", color: "harmos",
    brief: "The community market square with a notary: listings sealed by manifest hash, deals hash-chained, Verdict reputation recomputed from the chain.",
    hint: "Opens the live Bazar square — browse, post, and seal deals end-to-end.",
  },
];

export const CONCLAVE_ID = "conclave";
export const SYSTEM_DECK = ["operator", "ledger", "economy", "channels"] as const;
export type SystemDeckId = (typeof SYSTEM_DECK)[number];

// CONCLAVE and COMMAND DECK are center surfaces — deep-linked from Landing.
const CENTER_DEFS: ModuleDef[] = [
  { id: CONCLAVE_ID, name: "CONCLAVE", subtitle: "5-AGENT VERIFICATION PIPELINE", rail: "center", color: "proof",
    brief: "Submit evaluate requests through the 5-agent pipeline. Issues ML-DSA-87 sealed receipts.",
    hint: "Run an evaluate to watch the pipeline issue a receipt." },
  { id: "cmd-deck", name: "COMMAND DECK", subtitle: "OPERATOR | LEDGER | ECONOMY | CHANNELS", rail: "center", color: "proof",
    brief: "Sessions, API keys, billing, credits, orderbook, websocket health and alerts.",
    hint: "Expand any cell to see its deep operator surface." },
];
export const MODULE_MAP: Record<string, ModuleDef> = Object.fromEntries([
  ...MODULES.map((m) => [m.id, m]),
  ...CENTER_DEFS.map((m) => [m.id, m]),
]);

export const cockpit = $state({
  focusedModule: null as string | null,
  activeDeck: null as string | null,
  audioEnabled: false,
  isFullscreen: false,
  tourActive: false,
});

export function focusModule(id: string | null) {
  cockpit.focusedModule = id;
}

export function setDeck(id: string | null) {
  cockpit.activeDeck = id;
}

export function toggleAudio() {
  cockpit.audioEnabled = !cockpit.audioEnabled;
}

export function toggleFullscreen() {
  if (typeof document === "undefined") return;
  if (!document.fullscreenElement) {
    void document.documentElement.requestFullscreen();
    cockpit.isFullscreen = true;
  } else {
    void document.exitFullscreen();
    cockpit.isFullscreen = false;
  }
}
