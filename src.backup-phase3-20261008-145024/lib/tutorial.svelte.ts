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
    body: "Gateway uplink status, live latency sparkline, and system controls. The beacon icon opens this tour anytime. The dot tells you if the :8002 gateway is LIVE (green) or in SIMULATED FEED (amber).",
  },
  {
    target: "[data-tour='rail-left']",
    title: "LEFT RAIL — DEFENSE STACK",
    body: "GENESIS, ORACLE, CITADEL, CORE, SENTINEL — the protective modules. Click any card to open its full module page. The FOCUS button expands a card full-width instead.",
  },
  {
    target: ".chamber-root",
    title: "SOVEREIGN CHAMBER",
    body: "The deliberation core. Choose a scenario tile — PAY AN INVOICE, VERIFY A CONTRACT, MINT A PASSPORT, AUDIT THE LEDGER, CONTAIN A THREAT — or type a command, then SUMMON CONCLAVE to run the 5-agent pipeline: Worker → Red Team → Compliance → Reality Checker → Arbiter.",
  },
  {
    target: "[data-tour='dock']",
    title: "MODULE DOCK — ALL 12 FEATURES",
    body: "Every sovereign surface, one tap away: SYNOD · ORACLE · GENESIS · CITADEL · CORE · SENTINEL · STAMP · CHRONICLE · CONDUIT · REALM · MACHINA · FLEET. Route-owning modules open their page; CORE, CHRONICLE and REALM open their focus view. The dot shows live data status.",
  },
  {
    target: "[data-tour='widgets']",
    title: "DECK WIDGETS",
    body: "THREAT RADAR sweeps for probes and containment. CONSENSUS ORBITAL shows the Synod quorum as a living orbit. RECEIPT STREAM is the Merkle-sealed audit trail, sealing in real time.",
  },
  {
    target: "[data-tour='rail-right']",
    title: "RIGHT RAIL — PROTOCOL STACK",
    body: "STAMP (twin missions), SYNOD (live quorum votes), CHRONICLE (Merkle audit trail), CONDUIT (p2p mesh), REALM (fleet telemetry) — same click-to-open contract as the left rail.",
  },
  {
    target: "[data-tour='telemetry']",
    title: "RAIL TELEMETRY + FLOWS",
    body: "RAIL TELEMETRY aggregates defense and protocol vitals on 15s pulls. Below them: VERDICT FEED (latest Synod rulings) on the left, ECONOMY FLOW (credits, pool epoch, channel volume) on the right.",
  },
  {
    target: "[data-tour='ops']",
    title: "ACTIVE OPERATIONS",
    body: "Every in-flight operation across the mesh — escrows awaiting signatures, open payment channels, fleet dispatches, sealed verifications — plus the 24h throughput histogram at the panel floor.",
  },
  {
    target: "[data-tour='deck']",
    title: "SYSTEM DECK",
    body: "OPERATOR (sessions, API keys, MFA) · LEDGER (usage, credits, staking) · MACHINE ECONOMY (passports, channels, orderbook) · CHANNELS (websocket health, alerts). Click a cell to open its full popup — ESC closes.",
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
