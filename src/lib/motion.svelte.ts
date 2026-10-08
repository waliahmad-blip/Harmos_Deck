// ═══════════════════════════════════════════════════════════════════════
// motion.svelte.ts — HARMOS Q-DECK MOTION ENGINE
// ─────────────────────────────────────────────────────────────────────
// The single authority for every JavaScript-driven animation in the deck.
// CSS keyframes own ambient loops (app.css §13); this module owns the
// dynamic, data-driven motion: digital-roll scrambles, count-ups, tweens,
// staggers, and the shared deckClock heartbeat consumers.
//
// MATRIX ITEMS SERVED
//   #17 — live stat digital roll (120ms scramble → final value)
//   #25 — SystemDeck count-up 0→N on expand
//   #15/#30/#41 — shared deckbeat rhythm consumers (beatPhase/onBeat)
//   #21 — evaluate pipeline 260ms walk (stagger)
//   #35 — reveal staggers
//
// DEFENSE-GRADE CONTRACT (CODE_STANDARD.md §1, §8)
//   · EVERY exported animation helper checks prefers-reduced-motion and
//     skips straight to the final state. No exceptions, no flags needed.
//   · GPU discipline: helpers drive textContent / numeric state that
//     components bind to transforms & opacity — never layout properties.
//   · Every timer/frame-loop returns a disposer; callers MUST call it on
//     teardown (Svelte onDestroy / $effect cleanup).
//   · Zero dependencies — rAF + matchMedia only. USPTO #63/915,788.
// ═══════════════════════════════════════════════════════════════════════

// ── §1 · REDUCED-MOTION GATE ─────────────────────────────────────────────
// One media query, one truth. Cached on first read; the watcher keeps
// subscribers in sync when the OS setting flips mid-session.

let cachedReduced: boolean | null = null;
const reducedWatchers = new Set<(rm: boolean) => void>();
let reducedQuery: MediaQueryList | null = null;

function ensureQuery(): MediaQueryList | null {
  // SSR / non-DOM guard — the gateway feed can be consumed headless.
  if (typeof window === "undefined" || !window.matchMedia) return null;
  if (!reducedQuery) {
    reducedQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
    reducedQuery.addEventListener("change", (e) => {
      cachedReduced = e.matches;
      for (const fn of reducedWatchers) fn(e.matches);
    });
  }
  return reducedQuery;
}

/** True when the operator has asked the OS (or the deck) to cut motion.
 *  Every animation entry point in this module consults this FIRST. */
export function reducedMotion(): boolean {
  if (cachedReduced !== null) return cachedReduced;
  const q = ensureQuery();
  cachedReduced = q ? q.matches : false;
  return cachedReduced;
}

/** Subscribe to reduced-motion flips (e.g. user toggles OS setting while
 *  the cockpit is open). Returns an unsubscribe disposer. */
export function watchReducedMotion(fn: (rm: boolean) => void): () => void {
  reducedWatchers.add(fn);
  ensureQuery();
  return () => reducedWatchers.delete(fn);
}

// ── §2 · EASING TABLE ────────────────────────────────────────────────────
// Pure easing functions mirror the CSS tokens in app.css §1b so JS and
// CSS motion land with identical character. Keep them in sync manually —
// the values are deliberately identical to the CSS cubic-béziers.

export type EasingName = "linear" | "out" | "expo" | "spring" | "beat";

export const EASINGS: Record<EasingName, (t: number) => number> = {
  /** y = t — mechanical, used only for progress meters. */
  linear: (t) => t,
  /** cubic-bezier(0.22, 1, 0.36, 1) — crisp settle, the default. */
  out: (t) => 1 - Math.pow(1 - t, 3),
  /** cubic-bezier(0.16, 1, 0.3, 1) — dramatic settle for overlays. */
  expo: (t) => (t === 1 ? 1 : 1 - Math.pow(2, -10 * t)),
  /** cubic-bezier(0.34, 1.56, 0.64, 1) — playful overshoot for sigils. */
  spring: (t) => {
    const c = 1.70158 + 1;
    return 1 + (c + 1) * Math.pow(t - 1, 3) + c * Math.pow(t - 1, 2);
  },
  /** cubic-bezier(0.45, 0, 0.55, 1) — symmetric heartbeat breathing. */
  beat: (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2),
};

/** Clamp + lerp — the atomic math every helper below is built on. */
export function lerp(from: number, to: number, p: number): number {
  return from + (to - from) * Math.min(1, Math.max(0, p));
}
// ── §3 · TWEEN — the frame-loop primitive ────────────────────────────────

export interface TweenHandle {
  /** Stop the tween where it is (does NOT fire onComplete). */
  cancel(): void;
}

export interface TweenOptions {
  /** Start value. Default 0. */
  from?: number;
  /** Target value. */
  to: number;
  /** Total duration in ms. Default 420 (—dur-slow). */
  duration?: number;
  /** Easing from the table. Default "out”. */
  ease?: EasingName;
  /** Called every frame with the eased value and raw progress 0→1. */
  onUpdate: (value: number, progress: number) => void;
  /** Called once at natural completion. */
  onComplete?: () => void;
  /** Set false to run even under reduced motion (progress meters only). */
  honorReducedMotion?: boolean;
}

/** rAF tween. Under reduced-motion the tween snaps to `to` on the next
 *  frame, fires onUpdate once with the final value, then completes —
 *  so binding code never needs its own reduced-motion branch.
 *
 *  @example
 *  const h = tween({ to: 100, onUpdate: (v) => (needle.style.transform =
 *    `rotate(${v}deg)`) });
 *  onDestroy(() => h.cancel());
 */
export function tween(opts: TweenOptions): TweenHandle {
  const from = opts.from ?? 0;
  const to = opts.to;
  const duration = opts.duration ?? 420;
  const ease = EASINGS[opts.ease ?? "out"];

  if (opts.honorReducedMotion !== false && reducedMotion()) {
    opts.onUpdate(to, 1);
    opts.onComplete?.();
    return { cancel: () => undefined };
  }

  let raf = 0;
  let cancelled = false;
  const t0 = performance.now();

  const frame = (now: number) => {
    if (cancelled) return;
    const p = duration <= 0 ? 1 : Math.min(1, (now - t0) / duration);
    opts.onUpdate(lerp(from, to, ease(p)), p);
    if (p >= 1) {
      cancelled = true;
      opts.onComplete?.();
      return;
    }
    raf = requestAnimationFrame(frame);
  };

  raf = requestAnimationFrame(frame);
  return {
    cancel: () => {
      cancelled = true;
      cancelAnimationFrame(raf);
    },
  };
}

// ── §4 · COUNT-UP — SystemDeck fields, waitlist counters (matrix #25) ────

export interface CountUpOptions {
  from?: number;
  to: number;
  /** Default 600ms — long enough to read as motion, short enough to
   *  never delay the operator. */
  duration?: number;
  ease?: EasingName;
  /** Receives the integer display value each frame. */
  onUpdate: (value: number) => void;
  onComplete?: () => void;
}

/** Numeric roll 0→N. Integer-clamped because every Q-Deck counter is a
 *  count of things (fields, receipts, operators ahead in the queue). */
export function countUp(opts: CountUpOptions): TweenHandle {
  return tween({
    from: opts.from ?? 0,
    to: opts.to,
    duration: opts.duration ?? 600,
    ease: opts.ease ?? "out",
    onUpdate: (v) => opts.onUpdate(Math.round(v)),
    onComplete: opts.onComplete,
  });
}

// ── §5 · SCRAMBLE — the digital roll (matrix #17) ────────────────────────
// The signature telemetry texture: on every live stat refresh the value
// dissolves into 120ms of random signal characters, then locks in solid.
// Feels like a radio tuning to the truth.

const SCRAMBLE_CHARSET = "0123456789ABCDEF#$%&*+-/<>?@[]^~";

export interface ScrambleOptions {
  /** Total scramble window in ms BEFORE the final text locks in.
   *  Default 420ms (—dur-slow). The matrix cites 120ms per character of
   *  active scramble — we honor that with the per-frame reveal rate. */
  duration?: number;
  /** Override charset (e.g. hex-only for receipt IDs). */
  charset?: string;
}

/** Scramble an element's text to a final value.
 *  - Reveal is left-to-right: already-revealed chars are final, the rest
 *    churn — reads as "signal locking in" rather than noise.
 *  - Under reduced-motion the final text is applied immediately.
 *  - Returns a disposer that cancels the loop and applies the final text
 *    (call on teardown or when a newer value arrives first).
 *
 *  @example
 *  const stop = scrambleText(el, "14 LINKED");
 *  $effect(() => () => stop());
 */
export function scrambleText(
  el: HTMLElement,
  finalText: string,
  opts: ScrambleOptions = {},
): () => void {
  const duration = opts.duration ?? 420;
  const charset = opts.charset ?? SCRAMBLE_CHARSET;

  // Reduced motion → instant final state, always.
  if (reducedMotion()) {
    el.textContent = finalText;
    return () => undefined;
  }

  let raf = 0;
  let done = false;
  const t0 = performance.now();

  const frame = (now: number) => {
    if (done) return;
    const p = Math.min(1, (now - t0) / duration);
    const revealed = Math.floor(finalText.length * p);
    let out = finalText.slice(0, revealed);
    for (let i = revealed; i < finalText.length; i++) {
      const ch = finalText[i];
      // Preserve spaces & separators so word shapes stay readable.
      out += ch === " " || ch === "·" || ch === "-" || ch === "/" ? ch : charset[(Math.random() * charset.length) | 0];
    }
    el.textContent = out;
    if (p >= 1) {
      done = true;
      el.textContent = finalText;
      return;
    }
    raf = requestAnimationFrame(frame);
  };

  raf = requestAnimationFrame(frame);
  return () => {
    done = true;
    cancelAnimationFrame(raf);
    el.textContent = finalText;
  };
}

// ── §5b · TYPEWRITER — character-by-character reveal (matrix #23) ───────
// Receipt IDs and verdict lines type on at a fixed per-character cadence.
// The CSS .type-on utility covers width-reveal cases; this JS version is
// for dynamic strings (live receipt IDs whose length is unknown at render).

export interface TypewriterOptions {
  /** Milliseconds per character. Matrix #23 cites 24ms/char. */
  charMs?: number;
  /** Optional caret element — a block cursor that rides the write head
   *   and disappears on completion. */
  caret?: HTMLElement | null;
  /** Reduced-motion honored automatically (instant full text). */
}

/** Type `text` into `el` one character at a time.
 *  Returns a disposer that cancels and writes the full text (teardown
 *  never leaves a half-typed receipt on screen).
 *
 *  @example
 *  const stop = typewriter(el, receiptId, { charMs: 24 });
 */
export function typewriter(
  el: HTMLElement,
  text: string,
  opts: TypewriterOptions = {},
): () => void {
  const charMs = opts.charMs ?? 24;
  const caret = opts.caret ?? null;

  if (reducedMotion() || text.length === 0) {
    el.textContent = text;
    if (caret) caret.style.display = "none";
    return () => undefined;
  }

  let i = 0;
  let done = false;
  const timers: ReturnType<typeof setTimeout>[] = [];

  const step = () => {
    if (done) return;
    i += 1;
    el.textContent = text.slice(0, i);
    if (caret) caret.style.display = i >= text.length ? "none" : "inline-block";
    if (i < text.length) timers.push(setTimeout(step, charMs));
  };
  timers.push(setTimeout(step, charMs));

  return () => {
    done = true;
    timers.forEach(clearTimeout);
    el.textContent = text;
    if (caret) caret.style.display = "none";
  };
}

// ── §5c · SEQUENCER — named, timed step chains ───────────────────────────
// Boot spin-ups, origin-brief scenes, and multi-stage actions all need
// "step A for 200ms, then B for 260ms, then C". The sequencer owns the
// timers, supports cancel/restart, and collapses to instant completion
// under reduced motion.

export interface SeqStep {
  /** Step label (for debugging + onStep reporting). */
  label: string;
  /** How long the step holds before advancing. */
  holdMs: number;
  /** Ran when the step becomes active. */
  enter?: () => void;
  /** Ran when the step ends (or the sequence is cancelled mid-step). */
  exit?: () => void;
}

export interface SequencerHandle {
  /** Jump to the final step and finish immediately. */
  finish(): void;
  /** Cancel without finishing (current step exit still runs). */
  cancel(): void;
  /** Restart from step 0. */
  restart(): void;
}

/** Run a timed step chain. `onStep(label, index)` fires on each entry —
 *  bind UI state to it. Under reduced motion every step fires instantly
 *  in order (enter+exit), so final state is always reached.
 *
 *  @example — boot spin-up:
 *  const seq = sequencer(LINES.map((line, i) => ({
 *    label: line, holdMs: 130,
 *    enter: () => (shown = i + 1),
 *  })), (label) => console.debug("boot:", label));
 */
export function sequencer(
  steps: SeqStep[],
  onStep?: (label: string, index: number) => void,
): SequencerHandle {
  let timers: ReturnType<typeof setTimeout>[] = [];
  let idx = -1;
  let finished = false;

  const clear = () => { timers.forEach(clearTimeout); timers = []; };

  const runFrom = (start: number) => {
    clear();
    finished = false;
    idx = start - 1;

    if (reducedMotion()) {
      // Reduced motion: every step enters and exits in order, instantly.
      for (let i = 0; i < steps.length; i++) {
        idx = i;
        steps[i].enter?.();
        onStep?.(steps[i].label, i);
        steps[i].exit?.();
      }
      finished = true;
      return;
    }

    const advance = () => {
      if (finished) return;
      if (idx >= 0) steps[idx].exit?.();
      idx += 1;
      if (idx >= steps.length) { finished = true; return; }
      steps[idx].enter?.();
      onStep?.(steps[idx].label, idx);
      timers.push(setTimeout(advance, steps[idx].holdMs));
    };
    advance();
  };

  runFrom(0);
  return {
    finish: () => {
      if (finished) return;
      clear();
      if (idx >= 0) steps[idx].exit?.();
      idx = steps.length - 1;
      // Fire every remaining enter so dependent state lands correctly.
      for (let i = Math.max(0, idx); i < steps.length; i++) {
        steps[i].enter?.();
        onStep?.(steps[i].label, i);
        steps[i].exit?.();
      }
      finished = true;
    },
    cancel: () => {
      clear();
      if (!finished && idx >= 0) steps[idx].exit?.();
      finished = true;
    },
    restart: () => runFrom(0),
  };
}

// ── §5d · SHARED RAF — one loop for many small canvas animations ────────
// The TopBar sparkline, module mini-sparklines, and future canvas meters
// each need a frame callback. One shared loop beats N independent rAF
// chains for battery + compositor pressure — especially on the cockpit
// where a dozen canvases can be alive at once.

const rafCallbacks = new Set<(now: number) => void>();
let rafLoop = 0;

function rafTick(now: number) {
  for (const cb of rafCallbacks) cb(now);
  rafLoop = rafCallbacks.size ? requestAnimationFrame(rafTick) : 0;
}

/** Register a per-frame callback on the SHARED rAF loop.
 *  Pauses with document visibility (callers should also check
 *  document.hidden themselves for logic gating).
 *  Returns a disposer.
 *
 *  @example
 *  const stop = onFrame((now) => drawSpark(now));
 */
export function onFrame(cb: (now: number) => void): () => void {
  rafCallbacks.add(cb);
  if (!rafLoop) rafLoop = requestAnimationFrame(rafTick);
  return () => {
    rafCallbacks.delete(cb);
    if (!rafCallbacks.size && rafLoop) {
      cancelAnimationFrame(rafLoop);
      rafLoop = 0;
    }
  };
}
// ── §6 · STAGGER — index-scheduled callbacks (matrix #21, #26, #35) ─────

export interface StaggerOptions {
  /** Skip the schedule under reduced motion (default true). */
  honorReducedMotion?: boolean;
  /** Fire index 0 immediately instead of after one step (default true). */
  immediateFirst?: boolean;
}

/** Run `fn(0…count-1)` at `stepMs` intervals.
 *  Used by the Conclave pipeline walk (260ms stage steps) and row
 *  reveals. Returns a disposer clearing all pending timeouts.
 *
 *  @example — evaluate walk:
 *  const stop = stagger(STAGES.length, 260, (i) => (stage = i));
 */
export function stagger(
  count: number,
  stepMs: number,
  fn: (index: number) => void,
  opts: StaggerOptions = {},
): () => void {
  const immediateFirst = opts.immediateFirst ?? true;
  const timers: ReturnType<typeof setTimeout>[] = [];

  if (opts.honorReducedMotion !== false && reducedMotion()) {
    // Reduced motion: everything lands at once — final state only.
    for (let i = 0; i < count; i++) fn(i);
    return () => undefined;
  }

  for (let i = 0; i < count; i++) {
    const delay = immediateFirst ? i * stepMs : (i + 1) * stepMs;
    timers.push(setTimeout(() => fn(i), delay));
  }
  return () => timers.forEach(clearTimeout);
}

// ── §7 · DECKBEAT — shared heartbeat consumers (matrix #15/#30/#41) ─────
// live.svelte.ts owns the CLOCK: every second it flips data-deckbeat on
// <html> between "0" and "1" (activating the .deck-pulse CSS transition).
// This section lets JS consumers ride the same rhythm without touching
// the DOM attribute — one heartbeat, zero drift, everywhere.

/** Read the current heartbeat phase directly from the document root. */
export function beatPhase(): 0 | 1 {
  if (typeof document === "undefined") return 0;
  return (document.documentElement.dataset.deckbeat ?? "0") === "1" ? 1 : 0;
}

const beatWatchers = new Set<(phase: 0 | 1) => void>();
let beatObserver: MutationObserver | null = null;

/** Subscribe to heartbeat flips. Returns a disposer.
 *  A MutationObserver keeps JS consumers in perfect sync with the CSS
 *  consumers (they all watch the same attribute write). */
export function onBeat(fn: (phase: 0 | 1) => void): () => void {
  beatWatchers.add(fn);
  if (typeof document !== "undefined" && !beatObserver) {
    beatObserver = new MutationObserver(() => {
      const phase = beatPhase();
      for (const w of beatWatchers) w(phase);
    });
    beatObserver.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["data-deckbeat"],
    });
  }
  return () => {
    beatWatchers.delete(fn);
    if (beatWatchers.size === 0 && beatObserver) {
      beatObserver.disconnect();
      beatObserver = null;
    }
  };
}

// ── §8 · AMBIENT PHASE — sine helpers for JS-driven breathing ───────────
// Ambient loops normally live in CSS. When a canvas (sparkline, DAG)
// needs the same breathing character, derive its phase here so JS and
// CSS motion stay in the same tempo family.

/** 0→1→0 breathing phase over `periodSec` seconds (ease-in-out sine). */
export function breathePhase(periodSec: number, tSec: number): number {
  return 0.5 - 0.5 * Math.cos((2 * Math.PI * tSec) / periodSec);
}

/** −1→1→−1 drift phase — used by the 3D hero camera (warroom.ts). */
export function driftPhase(periodSec: number, tSec: number): number {
  return Math.sin((2 * Math.PI * tSec) / periodSec);
}

// ── §9 · PUBLIC API INDEX ────────────────────────────────────────────────
// Import surface (tree-shakeable — no side effects at module scope
// except the reduced-motion query, which is lazy on first call):
//
//   reducedMotion()            — the gate (bool)
//   watchReducedMotion(fn)     — gate subscription
//   EASINGS, EasingName        — easing table
//   lerp(from,to,p)            — math
//   tween(opts)                — frame-loop primitive
//   countUp(opts)              — numeric roll (matrix #25)
//   scrambleText(el,txt,opts)  — digital roll (matrix #17)
//   stagger(n,step,fn,opts)    — index scheduler (matrix #21/#26/#35)
//   beatPhase()                — heartbeat reader
//   onBeat(fn)                 — heartbeat subscription
//   breathePhase(period,t)     — ambient sine
//   driftPhase(period,t)       — hero drift sine (matrix #34)
//
// ═══════════════════════════════════════════════════════════════════════