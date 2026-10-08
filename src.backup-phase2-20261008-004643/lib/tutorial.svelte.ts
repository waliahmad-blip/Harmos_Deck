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
    body: "Gateway uplink status, live latency, and system controls live here. The dot color tells you if the :8002 gateway is LIVE (green) or in SIMULATED FEED (amber).",
  },
  {
    target: "[data-tour='rail-left']",
    title: "LEFT RAIL — DEFENSE STACK",
    body: "GENESIS, ORACLE, CITADEL, CORE, SENTINEL — the five protective modules. Every rail card has a FOCUS button that expands it full-width. Click any panel title for a 'what am I looking at' hint.",
  },
  {
    target: "[data-tour='map']",
    title: "REALM THEATER",
    body: "Your global operations map. DRAG to orbit, SCROLL to zoom. Green pins are gateways, amber pins are escrow vaults, and the orbiting triad is the SYNOD QUORUM (2-of-3 votes, Aegis veto).",
  },
  {
    target: "[data-tour='rail-right']",
    title: "RIGHT RAIL — PROTOCOL STACK",
    body: "STAMP (twin missions Initiation→Validation→Execution→Settlement), SYNOD (live quorum votes), CHRONICLE (Merkle audit trail), CONDUIT (p2p mesh), REALM (fleet telemetry).",
  },
  {
    target: "[data-tour='console']",
    title: "CONCLAVE CONSOLE",
    body: "The verification core: submit an evaluate request and watch the 5-agent pipeline (Worker → Red Team → Compliance → Reality Checker → Arbiter) issue a signed receipt. HITL escrow items land here for approval.",
  },
  {
    target: "[data-tour='deck']",
    title: "SYSTEM DECK",
    body: "One of your 12 Q-Deck surfaces. OPERATOR (sessions, API keys, MFA) · LEDGER (usage, credits, staking) · MACHINE ECONOMY (passports, channels, orderbook) · CHANNELS (websocket health, active alerts).",
  },
  {
    target: "[data-tour='ticker']",
    title: "LIVE TELEMETRY",
    body: "Blueprint-verified tokens only: ORACLE_SYNC_OK, CITADEL_ACTIVE, CORE_UPTIME, CHRONICLE_LOG, LATENCY. When the gateway is offline this stream runs in simulation mode.",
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
