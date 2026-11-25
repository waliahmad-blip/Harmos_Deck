// tutorial.svelte.ts — guided onboarding engine (Svelte 5 runes)
// First-run walkthrough + replayable tour + per-module help.
// USPTO Patent #63/915,788

export interface TourStep {
  /** CSS selector the spotlight centers on (first match) */
  target: string;
  title: string;
  body: string;
}

export const TOUR_STEPS: TourStep[] = [
  {
    target: "[data-tour='topbar']",
    title: "COMMAND BAR",
    body: "Gateway uplink status, live latency sparkline, and system controls. The beacon icon replays this tour anytime. The dot tells you if the gateway is LIVE (green) or in OFFLINE FEED (amber) — the deck never hides which one you're looking at.",
  },
  {
    target: "[data-tour='rail-left']",
    title: "LEFT RAIL — DEFENSE STACK (7 MODULES)",
    body: "GENESIS (agent studio & sandboxing) · ORACLE (semantic intel, 4-tier risk router) · CITADEL (HW enclave, PQ key vault) · CORE (kernel + MLTA engine) · SENTINEL (threat defense & isolation) — plus the economy wing: VERDICT (dispute adjudication with evidence, timelines and precedent citations) and CUSTODIAN (treasury custody: wallets, holds, settlements, payouts). Click any card to open its full module page; FOCUS expands it wide.",
  },
  {
    target: ".chamber-root",
    title: "SOVEREIGN CHAMBER",
    body: "The deliberation core. Choose a scenario tile — PAY AN INVOICE, VERIFY A CONTRACT, MINT A PASSPORT, AUDIT THE LEDGER, CONTAIN A THREAT — or type a command, then SUMMON REVIEW VOTE to run the 5-agent pipeline: Worker → Red Team → Compliance → Reality Checker → Arbiter.",
  },
  {
    target: "[data-tour='dock']",
    title: "MODULE DOCK — ALL 16 SURFACES",
    body: "Every sovereign surface, one tap away: SYNOD · ORACLE · GENESIS · CITADEL · CORE · SENTINEL · STAMP · CHRONICLE · CONDUIT · REALM · MACHINA · FLEET · VERDICT · CUSTODIAN · HERALD · AGORA — plus REVIEW VOTE and the COMMAND DECK at center. Route-owning modules open their page; CORE, CHRONICLE and REALM open their focus view. The dot shows live data status.",
  },
  {
    target: "[data-tour='widgets']",
    title: "DECK WIDGETS",
    body: "THREAT RADAR sweeps for probes and containment. CONSENSUS ORBITAL shows the Synod quorum as a living orbit. RECEIPT STREAM is the Merkle-sealed audit trail, sealing in real time.",
  },
  {
    target: "[data-tour='rail-right']",
    title: "RIGHT RAIL — PROTOCOL STACK (7 MODULES)",
    body: "STAMP (twin missions) · SYNOD (live quorum votes) · CHRONICLE (Merkle audit trail) · CONDUIT (p2p mesh) · REALM (fleet telemetry) — plus the machine-economy pair: HERALD (notification plane: broadcasts, subscriptions, webhooks, templates, dead-letter queue) and AGORA (agent service marketplace: listings, orders, quotes, ratings, disputes). Same click-to-open contract as the left rail.",
  },
  {
    target: "[data-tour='telemetry']",
    title: "TELEMETRY + ECONOMY FLOW",
    body: "DEFENSE TELEMETRY (left rail) and PROTOCOL TELEMETRY (right rail) aggregate defense and protocol vitals on 15s pulls. Below them: VERDICT FEED (latest Synod rulings) on the left, ECONOMY FLOW on the right — CUSTODIAN credit totals, pool epoch, and AGORA channel volume, straight from the gateway when it's live.",
  },
  {
    target: "[data-tour='ops']",
    title: "ACTIVE OPERATIONS",
    body: "Every in-flight operation across the mesh: escrows awaiting signatures, open payment channels, fleet dispatches, sealed verifications: plus the 24h throughput histogram at the panel floor.",
  },
  {
    target: "[data-tour='deck']",
    title: "SYSTEM DECK",
    body: "OPERATOR (sessions, API keys, MFA) · LEDGER (usage, credits, staking — settled by CUSTODIAN) · MACHINE ECONOMY (passports, channels, orderbook — cleared through AGORA) · CHANNELS (websocket health, alerts — carried by HERALD). Click a cell to open its full popup — ESC closes.",
  },
  {
    target: "[data-tour='codex']",
    title: "THE CODEX — EVERY PANEL, DOCUMENTED",
    body: "The operator's reference: all sixteen modules, every panel explained — what it shows, what you can do, and where the data comes from. Search any term; deep links jump straight into the module you're reading about.",
  },
  {
    target: "[data-tour='agent']",
    title: "ASK Harmos: TALK TO THE DECK",
    body: "The sovereign agent dock, bottom right. Ask anything about the system — it answers from a local model with an honest LIVE / OFFLINE badge, and it refuses to invent answers when the core is down. Talking to Harmos is always allowed, even in observer mode.",
  },
  {
    target: "[data-tour='ticker']",
    title: "LIVE TELEMETRY",
    body: "Blueprint-verified tokens only: ORACLE_SYNC_OK, CITADEL_ACTIVE, CORE_UPTIME, CHRONICLE_LOG, LATENCY. When the gateway is offline this stream runs in simulation mode. Tour complete — press 1–0 to jump modules, Ctrl K for commands.",
  },
];

export const tutorial = $state({
  active: false,
  step: 0,
});

export function startTour(force = false) {
  if (!force) {
    const seen = localStorage.getItem("harmos_tour_done");
    if (seen) return;
  }
  tutorial.active = true;
  tutorial.step = 0;
}

export function nextStep() {
  if (tutorial.step < TOUR_STEPS.length - 1) tutorial.step++;
  else endTour();
}

export function prevStep() {
  if (tutorial.step > 0) tutorial.step--;
}

export function endTour() {
  tutorial.active = false;
  localStorage.setItem("harmos_tour_done", "1");
}
