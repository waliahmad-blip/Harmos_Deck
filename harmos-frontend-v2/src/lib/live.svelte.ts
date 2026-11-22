// ═══════════════════════════════════════════════════════════════════════
// live.svelte.ts — HARMOS Q-DECK LIVE DATA LAYER
// ─────────────────────────────────────────────────────────────────────
// Strategy ladder (highest wins, honest degradation at every rung):
//   1. WEBSOCKET   /v1/ws/live — push telemetry the moment it happens
//   2. REST POLL   /v1/conclave/telemetry — belt-and-suspenders alongside WS
//   3. MOCK FEED   synthetic blueprint-backed events — the deck NEVER
//                  goes blank, and every mock surface is labeled MOCK
//
// PHASE 2 ADDITIONS
//   · DECKBEAT — deckClock now writes data-deckbeat on <html> every
//     second, activating the .deck-pulse CSS heartbeat so the TopBar
//     badge, ticker tag and map quorum dots breathe as ONE organism
//     (matrix #15, #30, #41).
//   · PROVENANCE — a per-surface LIVE/SIM/MOCK registry. Phase 6+ chips
//     read from this; the honesty layer has a single source of truth.
//   · LATENCY TELEMETRY — ring-buffered gateway latency history with a
//     rolling average for the TopBar sparkline and REALM module card.
//   · EVENT DEDUPE — identical consecutive frames collapse instead of
//     spamming the ticker.
//   · JITTERED PROBE SCHEDULING — gateway probes spread ±13% to avoid
//     thundering-herd sync with other operator tabs.
//   · CONNECTION PHASE MACHINE — boot → probing → websocket|polling →
//     simulated, exposed for the CHANNELS cell and boot screen badge.
//
// DEFENSE-GRADE CONTRACT
//   · Back-compat: every pre-existing export (link, stream, onFeedEvent,
//     probeGateway, deckClock, startLive, ConnState) keeps its exact
//     name and semantics. New capabilities are additive only.
//   · Every timer and socket is owned and torn down by startLive's
//     disposer. No orphaned intervals across route changes.
//   · USPTO Patent #63/915,788.
// ═══════════════════════════════════════════════════════════════════════

import { api } from "./api";
import { offlineEvent, type FeedEvent } from "./feed";

// ── §1 · STATE CONTRACTS ────────────────────────────────────────────────

export type ConnState = "live" | "mock";

/** Connection phase machine — richer than binary live/mock: tells the
 *  boot badge, CHANNELS cell and provenance chips exactly which rung of
 *  the strategy ladder the deck is standing on right now. */
export type ConnPhase = "boot" | "probing" | "websocket" | "polling" | "simulated";

/** Data provenance declaration for any surface (CODE_STANDARD honesty
 *  layer). "live"  = served by the running gateway right now.
 *            "sim"  = blueprint-routers spec semantics, gateway route
 *                      missing — values are spec-consistent placeholders.
 *            "mock" = fabricated client-side so the deck never blanks. */
export type Provenance = "live" | "sim" | "mock";

/** Uplink state — consumed by TopBar, WarRoomMap, boot badge. */
export const link = $state({
  conn: "mock" as ConnState,
  wsChannels: 0,
  latencyMs: 0,
  gatewayUp: false,
  lastProbe: 0,
  // 401 is a sign-in requirement, never an outage.
  authState: "unknown" as "unknown" | "signed-out" | "authenticated" | "unreachable",
});

/** Set when a protected route answers 401. Panels render a sign-in gate
 *  instead of falling back to SIM or sample data. */
export const auth = $state({ required: false, lastPath: "" });
if (typeof window !== "undefined") {
  window.addEventListener("harmos-auth-ok", () => {
    auth.required = false; auth.lastPath = "";
    link.authState = "authenticated";
  });
  window.addEventListener("harmos-auth-required", (ev) => {
    const d = (ev as CustomEvent<{ path?: string }>).detail ?? {};
    auth.required = true;
    auth.lastPath = String(d.path ?? "");
    link.authState = "signed-out";
  });
}
export function clearAuthRequired(): void { auth.required = false; auth.lastPath = ""; }

/** The active strategy-ladder rung. Svelte 5 forbids reassigning
 *  exported $state from a module, so the phase lives behind a `.phase`
 *  property — mutation-only, deeply reactive. */
export const connPhase = $state({ phase: "boot" as ConnPhase });

/** Rolling telemetry stream consumed by ticker + map pulses. */
export const stream = $state({
  events: [] as FeedEvent[],
});

/** Per-surface provenance registry (keyed by module id or arbitrary
 *  surface key). Chips read via getProvenance(); writers call
 *  setProvenance() whenever a data source resolves or degrades. */
export const provenance = $state<Record<string, Provenance>>({});

/** Set the provenance for a surface. Safe to call repeatedly. */
/** scalar — safe display unwrap for live gateway values.
 *  The gateway sometimes answers with nested objects or arrays where the
 *  UI expects a number/string; naive String(v) prints "[object Object]".
 *  scalar() digs to the first meaningful primitive instead. */
export function scalar(v: unknown, max = 26): string {
  if (v === null || v === undefined) return "—";
  if (typeof v === "number" || typeof v === "boolean") return String(v);
  if (typeof v === "string") return v.slice(0, max);
  if (Array.isArray(v)) {
    if (!v.length) return "0";
    return typeof v[0] === "object" && v[0] !== null ? String(v.length) : scalar(v[0], max);
  }
  if (typeof v === "object") {
    const o = v as Record<string, unknown>;
    for (const k of ["status", "state", "value", "count", "level", "mode", "posture", "health", "label"]) {
      if (k in o) return scalar(o[k], max);
    }
    const keys = Object.keys(o);
    return keys.length ? scalar(o[keys[0]], max) : "OK";
  }
  return String(v).slice(0, max);
}

export function setProvenance(key: string, level: Provenance): void {
  provenance[key] = level;
}

/** Read the provenance for a surface. Defaults to "mock" for unknown
 *  keys — unknown surfaces are never trusted by default. */
export function getProvenance(key: string): Provenance {
  return provenance[key] ?? "mock";
}

/** Gateway latency telemetry — ring buffer of the last 40 observations
 *  plus a rolling average. The TopBar sparkline and REALM card read
 *  `history` directly (Svelte 5 deep reactivity makes the array live). */
export const latency = $state({
  current: 0,
  avg: 0,
  history: [] as number[],
});

const LATENCY_WINDOW = 40;

function recordLatency(ms: number): void {
  latency.current = ms;
  latency.history = [...latency.history.slice(-(LATENCY_WINDOW - 1)), ms];
  latency.avg = Math.round(
    latency.history.reduce((a, b) => a + b, 0) / latency.history.length,
  );
}

// ── §2 · EVENT BUS + DEDUPE ─────────────────────────────────────────────

const listeners = new Set<(e: FeedEvent) => void>();

/** Subscribe to every live feed event (map pulses, ticker, deck
 *  instrumentation). Returns an unsubscribe disposer. */
export function onFeedEvent(fn: (e: FeedEvent) => void): () => void {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

/** Last-frame fingerprint for dedupe — identical consecutive frames
 *  collapse; operators never see the same line spammed twice. */
let lastFingerprint = "";

function pushEvent(e: FeedEvent, opts: { dedupe?: boolean } = {}): void {
  if (opts.dedupe !== false) {
    const fp = `${e.token}|${e.text}`;
    if (fp === lastFingerprint) return; // duplicate frame — collapse
    lastFingerprint = fp;
  }
  stream.events = [e, ...stream.events].slice(0, 12);
  countEvent(e.token); // §5b stats — every ingress rung reports identically
  for (const fn of listeners) fn(e);
}

// ── §3 · DECKCLOCK + DECKBEAT — the shared heartbeat ────────────────────
// One tick per second for timestamp math; each tick ALSO flips
// data-deckbeat on <html> so every .deck-pulse element (TopBar badge,
// ticker tag, map quorum dots) breathes in a single shared rhythm —
// the whole deck is one organism on one clock (matrix #15/#30/#41).

export const deckClock = $state({ t: 0 });

if (typeof window !== "undefined") {
  setInterval(() => {
    deckClock.t += 1;
    if (typeof document !== "undefined") {
      document.documentElement.dataset.deckbeat = String(deckClock.t % 2);
    }
  }, 1000);
}

// ── §4 · GATEWAY PROBE ──────────────────────────────────────────────────

let probeInFlight = false;

/** Probe the gateway health endpoint (Vite proxies /healthz → :8002).
 *  Aborts after `timeoutMs` (default 2500 — the boot failsafe budget).
 *  Records latency telemetry and provenance for the gateway surface.
 *  Concurrent probes collapse — one in-flight probe at a time. */
export async function probeGateway(timeoutMs = 8000): Promise<boolean> {
  if (probeInFlight) return link.gatewayUp;
  probeInFlight = true;
  connPhase.phase = "probing";
  const ctrl = new AbortController();
  const to = setTimeout(() => ctrl.abort(), timeoutMs);
  const t0 = performance.now();
  try {
    // Same URL contract as every other caller: VITE_API_URL wins (prod →
    // api.harmos.ai), empty base = same-origin (dev → Vite proxy). A bare
    // "/healthz" on prod asks NETLIFY for a path only the gateway serves —
    // 404 spam and a false "gateway down" verdict while the agent works.
    const probeBase = (import.meta.env.VITE_API_URL as string | undefined) ?? "";
    const res = await fetch(`${probeBase}/healthz`, { signal: ctrl.signal });
    // The Vite dev server answers EVERY unknown path with 200 text/html
    // (SPA fallback) — a status check alone would declare the gateway up
    // and send WS + polls into the void. Only a JSON body counts as live.
    const ct = res.headers.get("content-type") ?? "";
    const up = res.ok && ct.includes("application/json");
    link.gatewayUp = up;
    link.authState = !up ? "unreachable" : (link.authState === "signed-out" ? "signed-out" : "unknown");
    recordLatency(Math.max(1, Math.round(performance.now() - t0)));
    setProvenance("gateway", up ? "live" : "mock");
    return up;
  } catch {
    // Gateway unreachable — NOT an error state for the deck; the strategy
    // ladder simply stands on a lower rung and says so honestly.
    link.gatewayUp = false;
    link.authState = "unreachable";
    setProvenance("gateway", "mock");
    return false;
  } finally {
    clearTimeout(to);
    probeInFlight = false;
    link.lastProbe = Date.now();
  }
}

/** Next probe delay with ±13% jitter — N operator tabs probing in lockstep
 *  would spike the gateway; jittered probes spread the herd. */
function nextProbeDelay(baseMs: number): number {
  const jitter = 0.13;
  const factor = 1 + (Math.random() * 2 - 1) * jitter;
  return Math.round(baseMs * factor);
}

// ── §5 · WEBSOCKET RUNG ─────────────────────────────────────────────────

let ws: WebSocket | null = null;
let wsRetry = 0;
const WS_RETRY_CEILING = 30_000; // ms — exponential backoff caps here

function wsBackoff(): number {
  const delay = Math.min(WS_RETRY_CEILING, 1000 * 2 ** wsRetry);
  wsRetry += 1;
  return nextProbeDelay(delay);
}

/** Map arbitrary gateway WS payloads onto blueprint tokens. The gateway
 *  emits heterogeneous frames; we classify by keyword so the ticker and
 *  map pulses always speak the blueprint vocabulary. */
function classifyFrame(data: Record<string, unknown>): FeedEvent {
  const kind = String(data.type ?? data.channel ?? "CHRONICLE_LOG").toUpperCase();
  const token = (["ORACLE_SYNC_OK", "CITADEL_ACTIVE", "CORE_UPTIME", "CHRONICLE_LOG", "LATENCY"].find(
    (t) => kind.includes(t.split("_")[0]),
  ) ?? "CHRONICLE_LOG") as FeedEvent["token"];
  return {
    token,
    text: String(data.text ?? data.detail ?? "event received"),
    ok: true,
    t: Date.now(),
  };
}

function openWs(): boolean {
  if (typeof WebSocket === "undefined") return false;
  try {
    const proto = location.protocol === "https:" ? "wss" : "ws";
    const url = import.meta.env.VITE_API_URL
      ? import.meta.env.VITE_API_URL.replace(/^http/, "ws")
      : `${proto}://${location.host}`;
    ws = new WebSocket(`${url}/v1/ws/live`);
    ws.onopen = () => {
      link.conn = "live";
      connPhase.phase = "websocket";
      wsRetry = 0; // healthy connection resets the backoff ladder
      setProvenance("feed", "live");
    };
    ws.onmessage = (msg) => {
      try {
        pushEvent(classifyFrame(JSON.parse(msg.data) as Record<string, unknown>));
      } catch {
        /* non-JSON frames ignored — heart frames from proxies, etc. */
      }
    };
    ws.onclose = () => {
      ws = null;
      // If the gateway is still up, schedule a reconnect with backoff;
      // otherwise the probe cycle will re-open when it returns.
      if (link.gatewayUp) setTimeout(() => { if (!ws) void tryWs(); }, wsBackoff());
    };
    ws.onerror = () => {
      try { ws?.close(); } catch { /* socket already dead */ }
      ws = null;
    };
    return true;
  } catch {
    ws = null;
    return false;
  }
}

async function tryWs(): Promise<boolean> {
  return openWs();
}

// ── §5b · FEED STATISTICS — token counters + tempo ───────────────────────
// The ticker filter chips (Phase 5) and REALM card need to know how
// chatty each blueprint token is and the overall feed tempo. Counted at
// the single ingress point (pushEvent) so WS, polling and mock all
// report identically — the stats never lie about which rung ran.

export const feedStats = $state({
  /** Times each blueprint token has fired this session. */
  counts: {} as Record<string, number>,
  /** Total events ingressed this session. */
  total: 0,
  /** Epoch ms when the feed booted — uptime math for REALM. */
  startedAt: 0,
  /** Rolling events-per-minute estimate (sampled every 30s). */
  eventsPerMinute: 0,
});

let lastSampleTotal = 0;
let sampleTimer: ReturnType<typeof setInterval> | undefined;

function startFeedStats(): void {
  if (sampleTimer || typeof window === "undefined") return;
  feedStats.startedAt = Date.now();
  sampleTimer = setInterval(() => {
    const delta = feedStats.total - lastSampleTotal;
    lastSampleTotal = feedStats.total;
    feedStats.eventsPerMinute = delta * 2; // 30s window × 2 → per minute
  }, 30_000);
}

function stopFeedStats(): void {
  if (sampleTimer) { clearInterval(sampleTimer); sampleTimer = undefined; }
}

function countEvent(token: string): void {
  feedStats.total += 1;
  feedStats.counts[token] = (feedStats.counts[token] ?? 0) + 1;
}

// ── §5c · CONNECTION SUMMARY — display-ready badge contract ───────────
// One mapping from the strategy ladder to badge copy + tone, shared by
// the boot gateway badge, TopBar LIVE/SIM chip and CHANNELS cell so the
// three surfaces can never disagree about what state the deck is in.

export interface ConnSummary {
  /** Short machine label — LIVE / SIM / PROBE. */
  short: string;
  /** Full operator-facing label. */
  label: string;
  /** Tone class for badges/chips — intel | amber | proof | mute. */
  tone: "intel" | "amber" | "proof" | "mute";
  /** True when data flows from a real gateway. */
  isLive: boolean;
}

export function connectionSummary(): ConnSummary {
  // A 401 is a sign-in requirement; a failed probe is a network outage.
  // They are never rendered as the same condition.
  if (link.authState === "signed-out") {
    return { short: "AUTH", label: "SIGNED OUT · SIGN IN FOR LIVE STATE", tone: "amber", isLive: false };
  }
  if (link.authState === "unreachable") {
    return { short: "DOWN", label: "GATEWAY UNREACHABLE · NETWORK", tone: "amber", isLive: false };
  }
  switch (connPhase.phase) {
    case "websocket":
      return { short: "LIVE", label: "WS PUSH · GATEWAY :8002", tone: "intel", isLive: true };
    case "polling":
      return { short: "LIVE", label: "REST POLL · GATEWAY :8002", tone: "intel", isLive: true };
    case "probing":
      return { short: "PROBE", label: "PROBING GATEWAY…", tone: "proof", isLive: false };
    case "simulated":
      return { short: "SIM", label: "OFFLINE FEED · OFFLINE", tone: "amber", isLive: false };
    default:
      return { short: "BOOT", label: "DECK SPINNING UP", tone: "mute", isLive: false };
  }
}

// ── §5d · FEED TOKEN CONTRACT — one vocabulary everywhere ───────────────
// Blueprint tokens with their display tone. EventTicker, boot lines and
// the map pulse router all read this single table — adding a token here
// lights it up everywhere at once.

import type { Token } from "./feed";

export const FEED_TOKENS: Record<Token, { tone: string; cssVar: string; hint: string }> = {
  ORACLE_SYNC_OK:  { tone: "proof", cssVar: "var(--proof)", hint: "4-tier risk router nominal" },
  CITADEL_ACTIVE:  { tone: "amber", cssVar: "var(--amber)", hint: "hardware enclave attested" },
  CORE_UPTIME:     { tone: "intel", cssVar: "var(--intel)", hint: "kernel heartbeat + manifest" },
  CHRONICLE_LOG:   { tone: "proof", cssVar: "var(--proof)", hint: "receipt sealed to merkle-dag" },
  LATENCY:         { tone: "intel", cssVar: "var(--intel)", hint: "gateway round-trip timing" },
};

// ── §6 · REST POLLING RUNG ──────────────────────────────────────────────

let pollTimer: ReturnType<typeof setInterval> | undefined;

function startPolling() {
  if (pollTimer) return;
  connPhase.phase = "polling";
  setProvenance("feed", "live");
  pollTimer = setInterval(async () => {
    const t0 = performance.now();
    try {
      // Same URL contract as probeGateway and the WS rung: VITE_API_URL
      // wins (prod → api.harmos.ai), empty base = same-origin (dev → Vite
      // proxy). A bare "/v1" here asked NETLIFY for the telemetry route —
      // a 404 every 6s forever on the live site.
      const res = await fetch(`${(import.meta.env.VITE_API_URL as string | undefined) ?? ""}/v1/conclave/telemetry`);
      if (res.ok) {
        recordLatency(Math.max(1, Math.round(performance.now() - t0)));
        link.latencyMs = latency.current;
        await res.json(); // payload classified upstream; keep the frame hot
        pushEvent({
          token: "CORE_UPTIME",
          text: `telemetry sync ok · ${latency.current}ms`,
          ok: true,
          t: Date.now(),
        });
      }
    } catch {
      /* gateway dropped mid-poll — mock feed keeps the deck alive */
    }
  }, 6000);
}

function stopPolling() {
  if (pollTimer) { clearInterval(pollTimer); pollTimer = undefined; }
}

// ── §7 · MOCK FEED RUNG — blueprint-backed, clearly labeled ─────────────

let mockTimer: ReturnType<typeof setInterval> | undefined;

function startMock() {
  link.conn = "mock";
  if (connPhase.phase === "simulated") return;
  connPhase.phase = "simulated";
  setProvenance("feed", "mock");
  stopMock();
  // Honest offline notice — no fabricated telemetry, no fake PQ evidence.
  pushEvent(offlineEvent(), { dedupe: false });
}

function stopMock() {
  if (mockTimer) { clearInterval(mockTimer); mockTimer = undefined; }
}

// ── §8 · LIFECYCLE — boot the live layer, own every timer ───────────────

/** Boot the live data layer. Call ONCE from the App root (or per route
 *  mount — the disposer makes either safe). Strategy: probe → WS →
 *  polling alongside WS → mock only when both live rungs are out.
 *  Returns a disposer that tears down every timer and socket. */
export function startLive(): () => void {
  let probeTimer: ReturnType<typeof setTimeout> | undefined;
  let stopped = false;

  startFeedStats(); // §5b — token counters + tempo sampler live with the feed

  void (async () => {
    const up = await probeGateway();
    if (stopped) return; // route unmounted mid-probe — do not arm timers
    if (up && (await tryWs())) {
      link.conn = "live";
      stopMock();
      startPolling(); // belt-and-suspenders: poll telemetry alongside WS
    } else {
      startMock();
    }
  })();

  // Probe cycle with jitter — re-opens WS / flips to mock as the gateway
  // comes and goes. The deck self-heals without operator action.
  const armProbe = () => {
    probeTimer = setTimeout(() => {
      void probeGateway().then((up) => {
        if (stopped) return;
        if (up && !ws) { void tryWs(); stopMock(); }
        else if (!up && !mockTimer) { stopPolling(); startMock(); }
        armProbe();
      });
    }, nextProbeDelay(30_000));
  };
  armProbe();

  return () => {
    stopped = true;
    if (probeTimer) clearTimeout(probeTimer);
    stopFeedStats(); // §5b — sampler never outlives the route
    stopMock();
    stopPolling();
    if (ws) { try { ws.close(); } catch { /* already closed */ } ws = null; }
  };
}

// ── §8b · SESSION HEALTH — uptime + tempo readouts ──────────────────────
// REALM card and TopBar render session-level telemetry. Pure derivations
// over feedStats — no extra timers, no extra state.

/** Seconds since the feed booted (0 before first startLive). */
export function sessionUptimeSec(): number {
  if (!feedStats.startedAt) return 0;
  return Math.max(0, Math.round((Date.now() - feedStats.startedAt) / 1000));
}

/** Human uptime label — "04:12" / "1H 22M" / "—". */
export function sessionUptimeLabel(): string {
  const s = sessionUptimeSec();
  if (s === 0) return "—";
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const sec = s % 60;
  if (h > 0) return `${h}H ${String(m).padStart(2, "0")}M`;
  return `${String(m).padStart(2, "0")}:${String(sec).padStart(2, "0")}`;
}

/** Feed tempo label for the REALM card — "12 EPM" style. */
export function feedRateLabel(): string {
  return feedStats.eventsPerMinute > 0 ? `${feedStats.eventsPerMinute} EPM` : "—";
}

/** Dominant token this session — what the deck has been talking about. */
export function dominantToken(): string {
  let best = "—";
  let max = 0;
  for (const [k, v] of Object.entries(feedStats.counts)) {
    if (v > max) { max = v; best = k; }
  }
  return best;
}

// ── §9 · API INDEX (for CODE_STANDARD §11 review) ───────────────────────
//   link                    — uplink reactive state (legacy, preserved)
//   connPhase               — strategy-ladder rung (NEW)
//   stream                  — rolling event feed (legacy, preserved)
//   provenance, setProvenance, getProvenance — honesty registry (NEW)
//   latency                 — ring-buffered gateway latency (NEW)
//   onFeedEvent(fn)         — event subscription (legacy, preserved)
//   deckClock               — shared tick + deckbeat writer (upgraded)
//   probeGateway(timeout?)   — health probe (upgraded: dedupe + latency)
//   startLive()             — lifecycle boot + disposer (upgraded: jitter
//                              + self-healing probe cycle)
//   ConnState, ConnPhase, Provenance — type contracts
//   feedStats, sessionUptimeLabel, feedRateLabel, dominantToken — telemetry
//   connectionSummary() — shared badge vocabulary
//   FEED_TOKENS — one token table for ticker, boot lines, map pulses
//
// ═══════════════════════════════════════════════════════════════════════
// END live.svelte.ts — Phase 2 · Motion Engine deck (HARMOS Q-DECK)
// Three sovereigns. One quorum. One heartbeat.
// ═══════════════════════════════════════════════════════════════════════