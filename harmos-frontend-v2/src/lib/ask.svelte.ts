// ═════════════════════════════════════════════════════════════════════
// ask.svelte.ts - HARMOS ASK · SESSION, STORE + SHARED VOCABULARY
// ─────────────────────────────────────────────────────────────────────
// The state half of Lane 2's lib layer. ask.api.ts owns the wire;
// THIS file owns everything the screens remember between renders:
// the active card, the query lifecycle, history, watches, the served
// legend, and the honest-state chips. Built on Svelte 5 runes - the
// same rune discipline as bazar.svelte.ts and the deck stores.
//
// LAYERING LAW (same as the deck)
//   · This file owns NO fetch - every call goes through askApi.
//   · This file owns NO markup - screens render from the stores.
//   · This file owns NO secrets - the herald token lives in the
//     Notary session (harmos.bazar.session) and is READ, never copied
//     into a second storage key. The machine key, when set, lives in
//     memory only and dies with the tab.
//
// THE PIPELINE STATE MACHINE
//   idle → validating → awaiting → rendering → done
//                     ↘ dark (evidence seam unavailable)
//                     ↘ refused (validator / policy)
//                     ↘ failed (transport / gateway)
// Every transition is a function below; the screens never mutate the
// phase directly. A phase always carries its honest reason.
//
// HONESTY CONTRACT
//   No mock layer. A screen either renders live gateway data or the
//   honest empty/offline state. An expired session is dropped on read
//   - never silently reused (same rule as the Notary store).
// USPTO Patent #63/915,788 · Three sovereigns. One quorum.
// ═════════════════════════════════════════════════════════════════════

import {
  ASK_EVENTS,
  AskApiError,
  askApi,
  normalizeCard,
  normalizePublicReceipt,
  track,
  validateAppealReason,
  validateQuestionInput,
  validateWatchCadence,
} from "./ask.api";
import type {
  AppealStatus,
  AskAppeal,
  AskCard,
  AskChannel,
  AskFeedbackKind,
  AskHistoryRow,
  AskLegend,
  AskTrustStats,
  AskWatch,
  PublicReceipt,
  PrivacyMode,
  VerifyLevel,
} from "./ask.api";
import { getBazarSession } from "./bazarSession";
import { api } from "./api";

// ─────────────────────────────────────────────────────────────────────
// SECTION 1 · SESSION BRIDGE
// Lane 2 does not mint identity - the Notary does (WhatsApp OTP, 30-day
// bearer). This bridge reads the SAME localStorage record the Notary
// store writes, so a user who entered the Notary is already signed in
// here, and a user who hasn't can still ask anonymously.
// ─────────────────────────────────────────────────────────────────────

const BAZAR_SESSION_KEY = "harmos.bazar.session";

export interface BridgedSession {
  token: string;
  herald: Record<string, unknown> | null;
  expiresAt: number | null;
}

function readBazarSession(): BridgedSession | null {
  // The Notary Join flow keeps its admitted herald in memory (bazarSession.ts);
  // the persisted copy is written by bazar.svelte.ts. Read the live session
  // first so a herald admitted in this tab is recognised without a reload,
  // and without persisting a token that Join deliberately kept in memory.
  const live = getBazarSession();
  if (live && live.token && Date.now() < live.expiresAt) {
    return {
      token: live.token,
      herald: (live.herald as unknown as Record<string, unknown>) ?? null,
      expiresAt: Math.floor(live.expiresAt / 1000),
    };
  }
  if (typeof localStorage === "undefined") return null;
  try {
    const raw = localStorage.getItem(BAZAR_SESSION_KEY);
    if (!raw) return null;
    const s = JSON.parse(raw) as {
      v?: number; token?: string;
      herald?: Record<string, unknown> | null;
      expiresAt?: number | null;
    };
    if (!s || s.v !== 1 || !s.token) return null;
    if (s.expiresAt && Date.now() / 1000 > s.expiresAt) {
      localStorage.removeItem(BAZAR_SESSION_KEY);
      return null;
    }
    return {
      token: s.token,
      herald: s.herald ?? null,
      expiresAt: s.expiresAt ?? null,
    };
  } catch {
    return null;
  }
}

/** The reactive identity bridge - `askSession.token` is the herald
 *  bearer, or null (anonymous door). */
export const askSession = $state<{
  bridged: BridgedSession | null;
  machineKey: string | null;
}>({
  bridged: readBazarSession(),
  machineKey: null,
});

/** Re-read the Notary record - screens call this on focus so an expiry
 *  or a fresh sign-in in another tab propagates without a reload. */
export function refreshAskSession(): BridgedSession | null {
  askSession.bridged = readBazarSession();
  pushCredentials();
  return askSession.bridged;
}

/** Set (or clear) the machine key - door 2. Memory only. */
export function setMachineKey(key: string | null): void {
  askSession.machineKey = key && key.startsWith("hmk_") ? key : null;
  pushCredentials();
}

function pushCredentials(): void {
  askApi.setHeraldToken(askSession.bridged?.token ?? null);
  askApi.setMachineKey(askSession.machineKey);
  // Precedence is machine, then herald, then the deck bearer. The deck
  // token is read, never persisted, and is labelled as its own door.
  askApi.setDeckToken(api.getToken());
}

pushCredentials();

/** Which door is the next request walking through? */
export function activeDoor(): "machine" | "herald" | "deck" | "anonymous" {
  return askApi.activeDoor();
}

// ─────────────────────────────────────────────────────────────────────
// SECTION 2 · THE PIPELINE STORE - one active query at a time
// Lane 2's center of gravity. `pipeline.card` is the AskCard the
// AnswerCard renders; `pipeline.phase` drives the AskHome composer
// and the VerdictStrip's scan state.
// ─────────────────────────────────────────────────────────────────────

export type PipelinePhase =
  | "idle"         // nothing asked yet, or reset
  | "validating"   // client-side pre-check in flight
  | "awaiting"     // the gateway is thinking
  | "rendering"    // card arrived, paint cascade running
  | "done"         // card painted, interactive
  | "dark"         // evidence seam unavailable - honest UNKNOWN card
  | "refused"      // validator / policy refusal
  | "failed";      // transport / gateway fault

export interface PipelineStore {
  phase: PipelinePhase;
  phaseReason: string;          // the honest "why" for non-happy phases
  card: AskCard | null;
  error: AskApiError | null;
  startedAt: number;            // ms - drives the live latency readout
  elapsedMs: number;            // ticks while awaiting
  question: string;             // the question as submitted
}

export const pipeline = $state<PipelineStore>({
  phase: "idle",
  phaseReason: "",
  card: null,
  error: null,
  startedAt: 0,
  elapsedMs: 0,
  question: "",
});

let latencyTimer: ReturnType<typeof setInterval> | null = null;

function startLatencyClock(): void {
  stopLatencyClock();
  latencyTimer = setInterval(() => {
    if (pipeline.phase === "awaiting" && pipeline.startedAt) {
      pipeline.elapsedMs = Date.now() - pipeline.startedAt;
    }
  }, 100);
}

function stopLatencyClock(): void {
  if (latencyTimer !== null) {
    clearInterval(latencyTimer);
    latencyTimer = null;
  }
}

function setPhase(phase: PipelinePhase, reason = ""): void {
  pipeline.phase = phase;
  pipeline.phaseReason = reason;
  if (phase !== "awaiting") stopLatencyClock();
}

/** THE ask. Validates, fires, lands the card, records the phase.
 *  Every screen calls this - no screen calls askApi.ask directly. */
export async function submitQuestion(question: string, options: {
  privacy?: PrivacyMode;
  level?: VerifyLevel;
  channel?: AskChannel;
} = {}): Promise<AskCard | null> {
  const trimmed = question.trim();
  pipeline.question = trimmed;

  const check = validateQuestionInput(trimmed);
  if (!check.ok) {
    setPhase("refused", check.reason);
    return null;
  }

  setPhase("validating");
  refreshAskSession();

  pipeline.startedAt = Date.now();
  pipeline.elapsedMs = 0;
  setPhase("awaiting");
  startLatencyClock();
  track(ASK_EVENTS.QUERY_SUBMITTED, { channel: options.channel ?? "web" });

  try {
    const raw = await askApi.ask({
      question: trimmed,
      channel: options.channel ?? "web",
      privacy: options.privacy ?? "retain",
      level: options.level ?? "l1",
    });
    const card = normalizeCard(raw);
    pipeline.card = card;
    pipeline.error = null;
    setPhase("rendering");
    track(ASK_EVENTS.CARD_VIEWED, {
      query_id: card.query_id,
      verdict: card.verdict.state,
      domain: card.domain,
      cached: card.cache.hit,
    });
    // The rendering phase exists so the card's paint cascade (the
    // verdict rail sweeps before the answer text) has a phase to
    // bind to; the AnswerCard flips to done when its cascade ends.
    if (!card.evidence_available) {
      pipeline.phaseReason = card.evidence_unavailable_reason ||
        "evidence seam dark";
    }
    return card;
  } catch (err) {
    if (err instanceof AskApiError) {
      pipeline.error = err;
      if (err.code === "policy") {
        setPhase("refused", err.detail);
      } else if (err.code === "unavailable") {
        setPhase("dark", err.detail);
      } else {
        setPhase("failed", err.detail);
      }
    } else {
      pipeline.error = null;
      setPhase("failed",
        err instanceof Error ? err.message : "unknown failure");
    }
    return null;
  }
}

/** The AnswerCard calls this when its paint cascade completes. */
export function markCardRendered(): void {
  if (pipeline.phase === "rendering") {
    if (pipeline.card && !pipeline.card.evidence_available) {
      setPhase("dark",
        pipeline.card.evidence_unavailable_reason ||
        "evidence seam dark");
    } else {
      setPhase("done");
    }
  }
}

/** Reset to idle - the composer's clear button. */
export function resetPipeline(): void {
  pipeline.card = null;
  pipeline.error = null;
  pipeline.question = "";
  pipeline.elapsedMs = 0;
  setPhase("idle");
}

/** Load a past card by id (history tap, share-link landing). */
export async function loadQuery(queryId: string): Promise<AskCard | null> {
  refreshAskSession();
  setPhase("awaiting");
  pipeline.startedAt = Date.now();
  startLatencyClock();
  try {
    const raw = await askApi.getQuery(queryId);
    const card = normalizeCard(raw);
    pipeline.card = card;
    pipeline.question = card.question;
    pipeline.error = null;
    setPhase("rendering");
    track(ASK_EVENTS.CARD_VIEWED, {
      query_id: card.query_id, source: "history",
    });
    return card;
  } catch (err) {
    pipeline.error = err instanceof AskApiError ? err : null;
    setPhase("failed",
      err instanceof AskApiError ? err.detail : "load failed");
    return null;
  }
}

// ─────────────────────────────────────────────────────────────────────
// SECTION 3 · CARD ACTIONS - feedback, appeal, watch, share
// All operate on the ACTIVE card. Each returns a short human result
// string for the toast lane; each throws nothing (screens never catch).
// ─────────────────────────────────────────────────────────────────────

export const cardActions = $state<{
  busy: string;                 // which action is in flight, or ""
  toast: string;                // last human result line
  toastTone: "ok" | "warn" | "err";
  feedbackGiven: Record<string, AskFeedbackKind>;
  watchCreated: AskWatch | null;
  appealed: boolean;
}>({
  busy: "",
  toast: "",
  toastTone: "ok",
  feedbackGiven: {},
  watchCreated: null,
  appealed: false,
});

function say(text: string, tone: "ok" | "warn" | "err" = "ok"): string {
  cardActions.toast = text;
  cardActions.toastTone = tone;
  return text;
}

export async function giveFeedback(kind: AskFeedbackKind,
                                   note = ""): Promise<string> {
  const card = pipeline.card;
  if (!card) return say("No active card.", "warn");
  if (cardActions.busy) return cardActions.toast;
  cardActions.busy = "feedback";
  try {
    await askApi.feedback(card.query_id, { kind, note });
    cardActions.feedbackGiven = {
      ...cardActions.feedbackGiven, [card.query_id]: kind,
    };
    track(ASK_EVENTS.FEEDBACK_GIVEN, { query_id: card.query_id, kind });
    if (kind === "repair_accepted") track(ASK_EVENTS.REPAIR_ACCEPTED,
      { query_id: card.query_id });
    return say("Noted - thank you.");
  } catch (err) {
    return say(err instanceof AskApiError ? err.detail : "Not recorded.",
      "err");
  } finally {
    cardActions.busy = "";
  }
}

export async function openAppeal(reason: string): Promise<string> {
  const card = pipeline.card;
  if (!card) return say("No active card.", "warn");
  const check = validateAppealReason(reason);
  if (!check.ok) return say(check.reason, "warn");
  if (cardActions.busy) return cardActions.toast;
  cardActions.busy = "appeal";
  try {
    await askApi.appeal(card.query_id, { reason: reason.trim() });
    cardActions.appealed = true;
    track(ASK_EVENTS.APPEAL_OPENED, { query_id: card.query_id });
    return say("Appeal opened: the docket will carry it.");
  } catch (err) {
    return say(err instanceof AskApiError ? err.detail : "Appeal failed.",
      "err");
  } finally {
    cardActions.busy = "";
  }
}

export async function createWatch(cadenceHours = 24): Promise<string> {
  const card = pipeline.card;
  if (!card) return say("No active card.", "warn");
  const check = validateWatchCadence(cadenceHours);
  if (!check.ok) return say(check.reason, "warn");
  if (cardActions.busy) return cardActions.toast;
  cardActions.busy = "watch";
  try {
    const w = await askApi.watch(card.query_id, {
      cadence_hours: cadenceHours,
    });
    cardActions.watchCreated = w;
    track(ASK_EVENTS.WATCH_CREATED, { query_id: card.query_id });
    return say("Watching: you'll hear if this answer moves.");
  } catch (err) {
    return say(err instanceof AskApiError ? err.detail : "Watch failed.",
      "err");
  } finally {
    cardActions.busy = "";
  }
}

export async function publishReceipt(isPublic: boolean,
                                     visibility = ""): Promise<string> {
  const card = pipeline.card;
  if (!card) return say("No active card.", "warn");
  if (cardActions.busy) return cardActions.toast;
  cardActions.busy = "visibility";
  const vis = visibility || (isPublic ? "public" : "private");
  try {
    await askApi.setReceiptVisibility(
      card.query_id, isPublic,
      vis as import("./ask.api").ReceiptVisibility);
    pipeline.card = {
      ...card,
      receipt: { ...card.receipt, is_public: isPublic,
                 visibility: vis as import("./ask.api").ReceiptVisibility },
    };
    if (vis !== "private") track(ASK_EVENTS.RECEIPT_SHARED,
      { query_id: card.query_id });
    return say(
      vis === "public"
        ? "Receipt is public: anyone with the link can verify."
        : vis === "unlisted"
          ? "Receipt is unlisted: the link verifies, no public surface."
          : "Receipt is private again.");
  } catch (err) {
    return say(err instanceof AskApiError ? err.detail : "Not changed.",
      "err");
  } finally {
    cardActions.busy = "";
  }
}

// ─────────────────────────────────────────────────────────────────────
// SECTION 4 · HISTORY STORE - the herald's own ledger
// Loaded lazily (the history rail opens → loadHistory runs). Anonymous
// users get the honest "sign in to keep a ledger" state, not a 401
// storm.
// ─────────────────────────────────────────────────────────────────────

export const history = $state<{
  rows: AskHistoryRow[];
  total: number;
  loading: boolean;
  error: string;
  opened: boolean;
}>({
  rows: [],
  total: 0,
  loading: false,
  error: "",
  opened: false,
});

export async function loadHistory(limit = 30, offset = 0): Promise<void> {
  refreshAskSession();
  if (!askApi.hasCredential()) {
    history.error = "";
    history.rows = [];
    return;    // the rail renders its sign-in nudge - no 401 storm
  }
  history.loading = true;
  history.error = "";
  try {
    const page = await askApi.history(limit, offset);
    history.rows = offset === 0
      ? page.rows
      : [...history.rows, ...page.rows];
    history.total = page.total;
  } catch (err) {
    history.error = err instanceof AskApiError
      ? err.detail
      : "history unavailable";
  } finally {
    history.loading = false;
  }
}

export function openHistory(): void {
  if (!history.opened) {
    history.opened = true;
    track(ASK_EVENTS.HISTORY_OPENED);
    void loadHistory();
  }
}

// ─────────────────────────────────────────────────────────────────────
// SECTION 5 · LEGEND STORE - served copy, never hardcoded
// The verdict words are doctrine; the UI serves what the backend
// serves. Fetched once per session, cached in-module (this is COPY,
// not a verdict - caching it is honest).
// ─────────────────────────────────────────────────────────────────────

export const legend = $state<{
  data: AskLegend | null;
  loading: boolean;
  opened: boolean;
}>({
  data: null,
  loading: false,
  opened: false,
});

let legendFetched = false;

export async function loadLegend(): Promise<void> {
  if (legendFetched || legend.loading) return;
  legend.loading = true;
  try {
    legend.data = await askApi.legend();
    legendFetched = true;
  } catch {
    legend.data = null;   // the overlay renders its honest fallback
  } finally {
    legend.loading = false;
  }
}

export function openLegend(): void {
  legend.opened = true;
  track(ASK_EVENTS.VERDICT_LEGEND_OPENED);
  void loadLegend();
}

export function closeLegend(): void {
  legend.opened = false;
}

/** Fallback copy when the legend endpoint is unreachable. Matches the
 *  backend's VERDICT_LEGEND in spirit, plainly labeled as offline copy. */
export const OFFLINE_LEGEND: Record<string, {
  label: string; headline: string; simple: string;
}> = {
  use: {
    label: "USE",
    headline: "This answer looks reliable for ordinary use.",
    simple: "Looks good. You can use this.",
  },
  check: {
    label: "CHECK",
    headline: "Check this before acting on it.",
    simple: "Verify the details yourself first.",
  },
  do_not_use: {
    label: "DO NOT USE",
    headline: "Do not rely on this answer.",
    simple: "This one failed its checks.",
  },
  unknown: {
    label: "UNKNOWN",
    headline: "We couldn't verify this either way.",
    simple: "We don't know: and we say so.",
  },
};

// ─────────────────────────────────────────────────────────────────────
// SECTION 6 · TRUST STRIP - the public aggregate for the landing rail
// Impersonal numbers, fetched anonymously, cached in-module per
// session. A dark trust strip shows nothing - never a zero.
// ─────────────────────────────────────────────────────────────────────

export const trustStrip = $state<{
  stats: AskTrustStats | null;
  loading: boolean;
  failed: boolean;   // gateway unreachable - the honest chip shows
}>({
  stats: null,
  loading: false,
  failed: false,
});

let trustFetched = false;

export async function loadTrustStats(): Promise<void> {
  if (trustFetched || trustStrip.loading) return;
  trustStrip.loading = true;
  try {
    trustStrip.stats = await askApi.trustStats();
    trustStrip.failed = false;
    trustFetched = true;
  } catch {
    trustStrip.stats = null;
    trustStrip.failed = true;
    // the honest chip paints from this flag - its showing is signal too
    track(ASK_EVENTS.OFFLINE_CHIP_SEEN);
  } finally {
    trustStrip.loading = false;
  }
}

// ─────────────────────────────────────────────────────────────────────
// SECTION 7 · WATCHES + APPEALS STORES - the herald's standing orders
// ─────────────────────────────────────────────────────────────────────

export const watches = $state<{
  rows: AskWatch[];
  loading: boolean;
  error: string;
}>({ rows: [], loading: false, error: "" });

export async function loadWatches(): Promise<void> {
  refreshAskSession();
  if (!askApi.hasCredential()) { watches.rows = []; return; }
  watches.loading = true;
  watches.error = "";
  try {
    const res = await askApi.watches();
    watches.rows = res.rows;
  } catch (err) {
    watches.error = err instanceof AskApiError
      ? err.detail : "watches unavailable";
  } finally {
    watches.loading = false;
  }
}

export async function closeWatch(watchId: string): Promise<string> {
  try {
    await askApi.closeWatch(watchId);
    watches.rows = watches.rows.map((w: AskWatch) =>
      w.watch_id === watchId ? { ...w, status: "closed" as const } : w);
    return "Watch closed.";
  } catch (err) {
    return err instanceof AskApiError ? err.detail : "Close failed.";
  }
}

export const appeals = $state<{
  rows: AskAppeal[];
  loading: boolean;
  error: string;
}>({ rows: [], loading: false, error: "" });

export async function loadAppeals(): Promise<void> {
  refreshAskSession();
  if (!askApi.hasCredential()) { appeals.rows = []; return; }
  appeals.loading = true;
  appeals.error = "";
  try {
    const res = await askApi.appeals();
    appeals.rows = res.rows;
  } catch (err) {
    appeals.error = err instanceof AskApiError
      ? err.detail : "appeals unavailable";
  } finally {
    appeals.loading = false;
  }
}

// ─────────────────────────────────────────────────────────────────────
// SECTION 8 · VERIFY STORE - the public receipt page's state
// Anonymous by design; the verify page works for anyone with the link.
// ─────────────────────────────────────────────────────────────────────

export const verify = $state<{
  receipt: PublicReceipt | null;
  loading: boolean;
  error: string;
  receiptId: string;
}>({
  receipt: null,
  loading: false,
  error: "",
  receiptId: "",
});

export async function loadReceipt(receiptId: string): Promise<void> {
  verify.receiptId = receiptId;
  verify.loading = true;
  verify.error = "";
  verify.receipt = null;
  try {
    const raw = await askApi.verifyReceipt(receiptId);
    verify.receipt = normalizePublicReceipt(raw);
    track(ASK_EVENTS.RECEIPT_VERIFY_VIEWED, { receipt: receiptId });
  } catch (err) {
    verify.error = err instanceof AskApiError
      ? (err.code === "not_found"
        ? "No public receipt with that id: it may be private, or never existed."
        : err.detail)
      : "verification unavailable";
  } finally {
    verify.loading = false;
  }
}

// ─────────────────────────────────────────────────────────────────────
// SECTION 9 · SHARED VOCABULARY - the maps the screens render from
// Colors are referenced by TOKEN NAME, never by hex: the screens bind
// these to var(--intel) etc. so the deck's theme remains the single
// source of truth.
// ─────────────────────────────────────────────────────────────────────

export interface VerdictFace {
  label: string;
  token: string;          // css var name suffix: intel/amber/alert/proof
  glyph: string;          // the single character on the rail
  simple: string;         // plain-language one-liner (offline fallback)
}

export const VERDICT_FACES: Record<string, VerdictFace> = {
  use: {
    label: "USE", token: "intel", glyph: "●",
    simple: "Looks good. You can use this.",
  },
  check: {
    label: "CHECK", token: "amber", glyph: "◐",
    simple: "Verify the details yourself first.",
  },
  do_not_use: {
    label: "DO NOT USE", token: "alert", glyph: "○",
    simple: "This one failed its checks.",
  },
  unknown: {
    label: "UNKNOWN", token: "proof", glyph: "◌",
    simple: "We don't know: and we say so.",
  },
};

export const TIER_FACES: Record<string, { label: string; hint: string }> = {
  t1: { label: "T1", hint: "Official or academic source" },
  t2: { label: "T2", hint: "Wire service or broadsheet" },
  t3: { label: "T3", hint: "Industry or specialist source" },
  t4: { label: "T4", hint: "Community or forum source" },
  t5: { label: "T5", hint: "Excluded - unreliable shape" },
};

export const STANCE_FACES: Record<string, {
  label: string; token: string;
}> = {
  supports: { label: "SUPPORTS", token: "intel" },
  contradicts: { label: "CONTRADICTS", token: "alert" },
  neutral: { label: "NEUTRAL", token: "proof" },
};

export const SUPPORT_FACES: Record<string, {
  label: string; token: string;
}> = {
  supported: { label: "SUPPORTED", token: "intel" },
  mixed: { label: "MIXED", token: "amber" },
  unsupported: { label: "UNSUPPORTED", token: "alert" },
  unknown: { label: "UNCHECKED", token: "proof" },
};

export const RISK_FACES: Record<string, { label: string; token: string }> = {
  low: { label: "LOW RISK", token: "intel" },
  medium: { label: "MEDIUM RISK", token: "proof" },
  high: { label: "HIGH RISK", token: "amber" },
  critical: { label: "CRITICAL RISK", token: "alert" },
};

export const DOMAIN_FACES: Record<string, string> = {
  general: "GENERAL",
  news: "NEWS",
  health: "HEALTH",
  legal: "LEGAL",
  finance: "FINANCE",
  code: "CODE",
  math: "MATH",
  science: "SCIENCE",
  consumer: "CONSUMER",
  safety: "SAFETY",
  education: "EDUCATION",
};

export const WATCH_STATUS_FACES: Record<string, {
  label: string; token: string;
}> = {
  active: { label: "WATCHING", token: "proof" },
  triggered: { label: "CHANGED", token: "amber" },
  closed: { label: "CLOSED", token: "ink-faint" },
};

export const APPEAL_STATUS_FACES: Record<string, {
  label: string; token: string;
}> = {
  open: { label: "OPEN", token: "amber" },
  upheld: { label: "UPHELD", token: "intel" },
  overturned: { label: "OVERTURNED", token: "alert" },
  dismissed: { label: "DISMISSED", token: "ink-faint" },
};

// ─────────────────────────────────────────────────────────────────────
// SECTION 10 · SMALL HONEST HELPERS - formatting the screens all need
// ─────────────────────────────────────────────────────────────────────

/** "3 hours ago" - the age line for cache badges and history rows. */
export function humanAge(epochSeconds: number): string {
  const delta = Date.now() / 1000 - epochSeconds;
  if (delta < 90) return "just now";
  const minutes = Math.floor(delta / 60);
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 48) return `${hours} hour${hours === 1 ? "" : "s"} ago`;
  const days = Math.floor(hours / 24);
  return `${days} day${days === 1 ? "" : "s"} ago`;
}

/** Absolute stamp for receipts: 2026-10-19 14:03 UTC. */
export function stampUtc(epochSeconds: number): string {
  try {
    const d = new Date(epochSeconds * 1000);
    const p = (n: number) => String(n).padStart(2, "0");
    return `${d.getUTCFullYear()}-${p(d.getUTCMonth() + 1)}-` +
      `${p(d.getUTCDate())} ${p(d.getUTCHours())}:${p(d.getUTCMinutes())} UTC`;
  } catch {
    return "-";
  }
}

/** Truncate a hash for display: 8f2ac1…9d04. Full value on title. */
export function shortHash(hash: string, head = 8, tail = 4): string {
  if (!hash) return "-";
  if (hash.length <= head + tail + 1) return hash;
  return `${hash.slice(0, head)}…${hash.slice(-tail)}`;
}

/** Milliseconds → "1.4s" - the latency chip. */
export function msLabel(ms: number): string {
  if (ms < 1000) return `${Math.max(0, Math.round(ms))}ms`;
  return `${(ms / 1000).toFixed(1)}s`;
}

/** Rate → "12%" for the trust strip. Rounded, labeled, honest. */
export function rateLabel(rate: number): string {
  if (!Number.isFinite(rate)) return "-";
  return `${Math.round(rate * 100)}%`;
}

/** The appeal status normalizer - backend serves AppealStatus values. */
export function appealStatusFace(status: AppealStatus) {
  return APPEAL_STATUS_FACES[status] ?? APPEAL_STATUS_FACES.open;
}

// ─────────────────────────────────────────────────────────────────────
// SECTION 11 · COMPOSER STATE - the AskHome input's draft + privacy
// The composer is a screen, but its draft lives here so navigating to
// history and back never loses a half-written question. The privacy
// toggle persists - a zero-retention user stays zero-retention.
// ─────────────────────────────────────────────────────────────────────

const PRIVACY_KEY = "harmos.ask.privacy";

function readPrivacy(): PrivacyMode {
  try {
    const v = localStorage.getItem(PRIVACY_KEY);
    return v === "zero" ? "zero" : "retain";
  } catch {
    return "retain";
  }
}

export const composer = $state<{
  draft: string;
  privacy: PrivacyMode;
  level: VerifyLevel;
  focused: boolean;
}>({
  draft: "",
  privacy: readPrivacy(),
  level: "l1",
  focused: false,
});

export function setPrivacy(mode: PrivacyMode): void {
  composer.privacy = mode;
  try { localStorage.setItem(PRIVACY_KEY, mode); } catch { /* private */ }
}

export function setLevel(level: VerifyLevel): void {
  composer.level = level;
}

/** Submit the composer's draft through the pipeline. */
export async function submitDraft(): Promise<AskCard | null> {
  const card = await submitQuestion(composer.draft, {
    privacy: composer.privacy,
    level: composer.level,
    channel: "web",
  });
  if (card) composer.draft = "";
  return card;
}

// ─────────────────────────────────────────────────────────────────────
// SECTION 12 · UI PRIMITIVES STATE - drawer, toast lane, legend overlay
// The EvidenceDrawer and the legend are app-level overlays: one store
// key each, toggled by the card's action rail, rendered by AskHome.
// ─────────────────────────────────────────────────────────────────────

export const overlays = $state<{
  evidenceOpen: boolean;
  repairExpanded: boolean;
  appealDraftOpen: boolean;
  shareOpen: boolean;
}>({
  evidenceOpen: false,
  repairExpanded: false,
  appealDraftOpen: false,
  shareOpen: false,
});

export function openEvidence(): void {
  overlays.evidenceOpen = true;
  const card = pipeline.card;
  track(ASK_EVENTS.EVIDENCE_OPENED,
    card ? { query_id: card.query_id } : undefined);
}

export function closeEvidence(): void {
  overlays.evidenceOpen = false;
}

export function toggleRepair(): void {
  overlays.repairExpanded = !overlays.repairExpanded;
  if (overlays.repairExpanded) {
    const card = pipeline.card;
    track(ASK_EVENTS.REPAIR_VIEWED,
      card ? { query_id: card.query_id } : undefined);
  }
}

export function openAppealDraft(): void {
  overlays.appealDraftOpen = true;
}

export function closeAppealDraft(): void {
  overlays.appealDraftOpen = false;
}

export function openShare(): void {
  overlays.shareOpen = true;
}

export function closeShare(): void {
  overlays.shareOpen = false;
}

// ─────────────────────────────────────────────────────────────────────
// SECTION 13 · PHASE FACES - the composer's status line vocabulary
// One entry per PipelinePhase: the chip text and the token. The
// composer renders the phase line from this map; the map is the only
// place phase words live.
// ─────────────────────────────────────────────────────────────────────

export const PHASE_FACES: Record<PipelinePhase, {
  chip: string; token: string;
}> = {
  idle: { chip: "READY", token: "ink-faint" },
  validating: { chip: "CHECKING QUESTION", token: "proof" },
  awaiting: { chip: "VERIFYING", token: "proof" },
  rendering: { chip: "SEALING", token: "proof" },
  done: { chip: "VERIFIED", token: "intel" },
  dark: { chip: "UNVERIFIED - SEAM DARK", token: "amber" },
  refused: { chip: "REFUSED", token: "amber" },
  failed: { chip: "UNREACHABLE", token: "alert" },
};

/** The await-phase rotating status lines - honest stage names, never
 *  fake progress bars. The composer cycles these by elapsed time. */
export const AWAIT_LINES: ReadonlyArray<{
  afterMs: number; line: string;
}> = [
  { afterMs: 0, line: "Guarding the question" },
  { afterMs: 1200, line: "Classifying domain and risk" },
  { afterMs: 2600, line: "Drafting the answer" },
  { afterMs: 5200, line: "Breaking it into checkable claims" },
  { afterMs: 8000, line: "Retrieving independent sources" },
  { afterMs: 12000, line: "Binding claims to evidence" },
  { afterMs: 16000, line: "Sealing the receipt" },
];

export function awaitLine(elapsedMs: number): string {
  let line = AWAIT_LINES[0].line;
  for (const step of AWAIT_LINES) {
    if (elapsedMs >= step.afterMs) line = step.line;
  }
  return line;
}

// ─────────────────────────────────────────────────────────────────────
// SECTION 14 · BOOT + TEARDOWN - the screens' lifecycle entry
// AskHome calls askBoot() on mount: refresh the session, warm the
// trust strip, open nothing. PublicReceipt calls nothing - it only
// needs loadReceipt(). Kept explicit so each screen's boot is one
// readable line.
// ─────────────────────────────────────────────────────────────────────

export function askBoot(): void {
  refreshAskSession();
  void loadTrustStats();
  track(ASK_EVENTS.ASK_VIEW);
}

/** A fresh question clears the per-card action residue - a new card
 *  must never inherit the last card's watch or appeal state. */
export function resetCardActions(): void {
  cardActions.busy = "";
  cardActions.toast = "";
  cardActions.watchCreated = null;
  cardActions.appealed = false;
  overlays.evidenceOpen = false;
  overlays.repairExpanded = false;
  overlays.appealDraftOpen = false;
  overlays.shareOpen = false;
}

// ─────────────────────────────────────────────────────────────────────
// SECTION 15 · MODULE SEAL
// Everything above is the whole vocabulary of Lane 2's state layer.
// A screen that needs something not exported here is a screen that
// should not exist yet - extend the store, never bypass it.
// ─────────────────────────────────────────────────────────────────────

export const ASK_STORE_VERSION = "ask.svelte.ts@phase24";
export const ASK_STORE_SECTIONS = 15;
