<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // EventTicker - Suite A TELEMETRY STRIP (blueprint tokens only)
  // ─────────────────────────────────────────────────────────────────────
  // The rolling voice of the gateway. Every event enters with a clip-path
  // wipe and a letter-spacing token bloom; the tag chip rides the shared
  // deckClock heartbeat; the whole strip declares its provenance honestly.
  //
  // MATRIX ITEMS SERVED
  //   #28 - entry wipe-in (hud-in clip-path) + amber→green settle
  //   #29 - token letter-spacing expand on entry (.tok-in)
  //   #30 - tag chip pulse-dot synced to the shared deckbeat
  //
  // DATA SOURCES (live.svelte.ts)
  //   stream.events  - rolling feed (WS → poll → mock ladder)
  //   connPhase      - which ladder rung is active right now
  //   FEED_TOKENS    - the one blueprint token vocabulary
  //   feedStats      - per-token counters for the filter chips
  //
  // A11Y: the stream is aria-live=polite - screen readers hear telemetry
  // without spam; the filter chips are real toggles with aria-pressed.
  // USPTO Patent #63/915,788.
  // ═════════════════════════════════════════════════════════════════════
  import { stream, connPhase, FEED_TOKENS, feedStats, getProvenance } from "../lib/live.svelte";
  import type { FeedEvent, Token } from "../lib/feed";

  const TOKEN_KEYS = Object.keys(FEED_TOKENS) as Token[];

  /** Active token filter - null shows everything. */
  let filter = $state<Token | null>(null);

  /** Expanded mode - click the strip to open the full 12-event log. */
  let expanded = $state(false);

  /** Connection label from the shared badge vocabulary. */
  const summary = $derived.by(() => {
    switch (connPhase.phase) {
      case "websocket": return { short: "LIVE", tone: "intel" };
      case "polling":   return { short: "LIVE", tone: "intel" };
      case "probing":   return { short: "PROBE", tone: "proof" };
      case "simulated":return { short: "SIM", tone: "amber" };
      default:          return { short: "BOOT", tone: "mute" };
    }
  });

  /** Events that pass the filter. The strip shows 2 in compact mode and
   *  the full ring (12) when expanded. */
  let pinSnapshot = $state<FeedEvent[]>([]);
  let pinned = $state(false);
  const shown = $derived(
    (pinned
      ? pinSnapshot
      : filter ? stream.events.filter((e) => e.token === filter) : stream.events
    ).slice(0, expanded ? 12 : 2),
  );

  function toggleFilter(t: Token): void {
    filter = filter === t ? null : t;
  }

  function timeLabel(e: FeedEvent): string {
    const d = new Date(e.t);
    return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
  }

  // ── §1 · EVENT INSPECTOR ────────────────────────────────────────────
  // Clicking a frame freezes it into the inspector: full ISO timestamp,
  // the blueprint hint for its token, its session count, and a copy
  // button so operators can paste evidence into tickets and reports.
  // Defense-grade detail: telemetry is evidence, and evidence must be
  // exportable in one click.

  let selected = $state<FeedEvent | null>(null);

  function inspect(e: FeedEvent): void {
    selected = selected?.t === e.t ? null : e;
  }

  function isoLabel(e: FeedEvent): string {
    return new Date(e.t).toISOString();
  }

  async function copyFrame(e: FeedEvent): Promise<void> {
    const line = `[${isoLabel(e)}] ${e.token} :: ${e.text}`;
    try {
      await navigator.clipboard.writeText(line);
      copied = true;
      setTimeout(() => (copied = false), 1400);
    } catch {
      // Clipboard API unavailable (insecure context / permission denied).
      // Not deck-critical: the operator can still read the frame text.
      copied = false;
    }
  }

  let copied = $state(false);

  // ── §2 · FEED PROVENANCE ─────────────────────────────────────────────
  // The chip that declares where these frames COME from. One read of the
  // live-layer registry - the same source the whole deck trusts.
  const feedLevel = $derived(getProvenance("feed"));

  // ── §3 · REDUCED-MOTION NOTE ─────────────────────────────────────────
  // Entry animations (hud-in/settle/tok-in) collapse via the global gate.
  // The stream itself is content, not motion - it always renders.

  // ── §4 · STREAM PINNING ──────────────────────────────────────────────
  // Reviewing a frame? Pin the stream: the visible list freezes, the
  // live layer keeps collecting underneath (nothing is lost - the ring
  // still updates), and unpinning snaps to the freshest frames. This is
  // the operator-grade version of "stop the world while I read".

  /** Frozen snapshot taken at pin-time. */

  function togglePin(): void {
    pinned = !pinned;
    if (pinned) pinSnapshot = [...stream.events];
    else selected = null; // unpin clears the inspector selection too
  }

  // ── §5 · KEYBOARD NAVIGATION ─────────────────────────────────────────
  // Arrow keys walk the visible frames (selection follows), ESC clears
  // the selection and the inspector. Keyboard operators can audit
  // telemetry without ever touching a mouse - the a11y contract.
  function onKey(e: KeyboardEvent): void {
    if (e.key === "Escape" && selected) { selected = null; return; }
    const pool = pinned ? pinSnapshot : stream.events;
    if (!pool.length) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault(); // keep arrows on the frames, not the page
      const idx = selected ? pool.findIndex((f) => f.t === selected!.t) : -1;
      const next = e.key === "ArrowDown"
        ? pool[Math.min(pool.length - 1, idx + 1)]
        : pool[Math.max(0, idx === -1 ? 0 : idx - 1)];
      if (next) selected = next;
    }
  }
</script>

<svelte:window onkeydown={onKey} />

<div
  class="ticker mono"
  data-tour="ticker"
  aria-label="Live telemetry"
  role="region"
>
  <!-- Tag chip - pulse-dot rides the shared deckClock heartbeat (#30).
       The tone can never disagree with the connection phase because both
       read the same state machine. -->
  <button
    class="tag"
    class:sim={summary.tone === "amber"}
    class:probe={summary.tone === "proof"}
    onclick={() => (expanded = !expanded)}
    aria-expanded={expanded}
    title="Toggle full telemetry log"
  >
    <span class="pulse-dot deck-pulse {summary.tone}"></span>
    {summary.short} TELEMETRY
  </button>

  <div class="body">
    <!-- Pin control - freeze the stream for evidence review -->
    <div class="row-top">
      <div class="filters" role="group" aria-label="Filter telemetry by token">
        {#each TOKEN_KEYS as t (t)}
          <button
            class="fchip"
            class:active={filter === t}
            style="--tok: {FEED_TOKENS[t].cssVar}"
            onclick={() => toggleFilter(t)}
            aria-pressed={filter === t}
            title={FEED_TOKENS[t].hint}
          >
            {t}<span class="count">{feedStats.counts[t] ?? 0}</span>
          </button>
        {/each}
      </div>
      <button class="pin mono" class:active={pinned} onclick={togglePin} aria-pressed={pinned}
        title="Pin freezes the visible stream while collection continues">
        {pinned ? "◉ PINNED" : "○ PIN"}
      </button>
    </div>

    <div class="stream" aria-live="polite" class:expanded>
      {#each shown as e, i (e.t + "-" + i)}
        <button
          class="ev hud-in settle"
          class:selected={selected?.t === e.t}
          style="animation-duration:0.3s"
          onclick={() => inspect(e)}
          title="Inspect frame"
        >
          <span class="time text-faint">{timeLabel(e)}</span>
          <span class="tok tok-in" style="color:{FEED_TOKENS[e.token].cssVar}">{e.token}</span>
          <span class="sep">│</span>
          {e.text}
        </button>
      {:else}
        <span class="ev text-faint">
          {filter ? `no ${filter} frames this session` : "awaiting first telemetry frame…"}
        </span>
      {/each}
    </div>

    <!-- §1 Event inspector - frozen frame with copyable evidence -->
    {#if selected}
      <div class="inspector mono" role="note" aria-label="Selected telemetry frame">
        <span class="i-time">{isoLabel(selected)}</span>
        <span class="i-tok" style="color:{FEED_TOKENS[selected.token].cssVar}">
          {selected.token} - {FEED_TOKENS[selected.token].hint}
        </span>
        <span class="i-text">{selected.text}</span>
        <span class="i-meta">seen ×{feedStats.counts[selected.token] ?? 1} this session</span>
        <button class="i-copy" onclick={() => void copyFrame(selected!)}>
          {copied ? "COPIED ✓" : "COPY"}
        </button>
        <button class="i-close" onclick={() => (selected = null)} aria-label="Dismiss frame">✕</button>
      </div>
    {/if}

    <!-- §2 Feed provenance chip - the honesty line -->
    <span class="prov chip chip-{feedLevel}" title="Data source for this stream">
      FEED {feedLevel}
    </span>
  </div>
</div>
<style>
  /* ── Ticker frame - glass strip with a spectral left edge ───────────── */
  .ticker {
    display: flex;
    align-items: stretch;
    gap: 12px;
    margin: 0 16px 12px;
    max-width: 1880px;
    padding: 7px 12px;
    border-radius: 4px;
    background: var(--glass-bg);
    backdrop-filter: blur(var(--glass-blur));
    -webkit-backdrop-filter: blur(var(--glass-blur));
    border: 1px solid var(--line);
    border-left: 2px solid transparent;
    border-image: none;
    box-shadow: var(--glass-inner-light), var(--shadow-1);
    position: relative;
    overflow: hidden;
  }
  /* Spectral left edge - the triad thread that runs the whole deck */
  .ticker::before {
    content: "";
    position: absolute;
    left: 0; top: 0; bottom: 0;
    width: 2px;
    background: var(--spectrum);
    opacity: 0.7;
    pointer-events: none;
  }

  /* ── Tag chip ───────────────────────────────────────────────────────── */
  .tag {
    flex-shrink: 0;
    display: inline-flex;
    align-items: center;
    gap: 7px;
    align-self: center;
    font-family: var(--font-mono);
    font-size: 9px;
    letter-spacing: 0.16em;
    color: var(--intel);
    padding: 4px 9px;
    border: 1px solid rgba(61, 240, 138, 0.4);
    border-radius: 3px;
    background: rgba(61, 240, 138, 0.08);
    cursor: pointer;
    transition: background 0.18s var(--ease-beat), border-color 0.18s var(--ease-beat);
  }
  .tag:hover { background: rgba(61, 240, 138, 0.16); border-color: var(--intel); }
  .tag.sim {
    color: var(--amber);
    border-color: rgba(255, 176, 0, 0.4);
    background: rgba(255, 176, 0, 0.08);
  }
  .tag.sim:hover { background: rgba(255, 176, 0, 0.14); border-color: var(--amber); }
  .tag.probe {
    color: var(--proof);
    border-color: rgba(74, 239, 247, 0.4);
    background: rgba(74, 239, 247, 0.07);
  }
  .tag .pulse-dot { width: 5px; height: 5px; }
  .tag .pulse-dot.intel  { background: var(--intel);  box-shadow: 0 0 6px rgba(61, 240, 138, 0.7); }
  .tag .pulse-dot.amber  { background: var(--amber);  box-shadow: 0 0 6px rgba(255, 176, 0, 0.7); }
  .tag .pulse-dot.proof  { background: var(--proof);  box-shadow: 0 0 6px rgba(74, 239, 247, 0.7); }
  .tag .pulse-dot.mute   { background: var(--ink-faint); box-shadow: none; }

  /* ── Body: filters + stream ─────────────────────────────────────────── */
  .body {
    display: flex;
    flex-direction: column;
    gap: 4px;
    min-width: 0;
    flex: 1;
  }
  .row-top { display: flex; align-items: center; gap: 8px; min-width: 0; }

  /* ── Pin control ────────────────────────────────────────────────────── */
  .pin {
    margin-left: auto;
    flex-shrink: 0;
    font-family: var(--font-mono);
    font-size: 8px;
    letter-spacing: 0.14em;
    padding: 1px 7px;
    color: var(--ink-faint);
    background: transparent;
    border: 1px solid rgba(122, 160, 210, 0.16);
    border-radius: 2px;
    cursor: pointer;
    transition: color 0.15s var(--ease-out), border-color 0.15s var(--ease-out);
  }
  .pin:hover { color: var(--ink-dim); border-color: rgba(122, 160, 210, 0.34); }
  .pin.active { color: var(--amber); border-color: rgba(255, 176, 0, 0.45); background: rgba(255, 176, 0, 0.06); }

  .filters {
    display: flex;
    gap: 4px;
    flex-wrap: wrap;
  }
  .fchip {
    font-family: var(--font-mono);
    font-size: 8px;
    letter-spacing: 0.1em;
    padding: 1px 6px;
    color: var(--ink-faint);
    background: transparent;
    border: 1px solid rgba(122, 160, 210, 0.16);
    border-radius: 2px;
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    gap: 4px;
    transition: color 0.15s var(--ease-out), border-color 0.15s var(--ease-out), background 0.15s var(--ease-out);
  }
  .fchip:hover { color: var(--ink-dim); border-color: rgba(122, 160, 210, 0.34); }
  .fchip.active {
    color: var(--tok);
    border-color: var(--tok);
    background: color-mix(in srgb, var(--tok) 10%, transparent);
  }
  .fchip .count { opacity: 0.55; }

  /* ── Stream ─────────────────────────────────────────────────────────── */
  .stream {
    display: flex;
    flex-direction: column;
    gap: 1px;
    font-size: 10px;
    line-height: 1.5;
    color: var(--ink-dim);
    max-height: 32px;
    overflow: hidden;
    mask-image: linear-gradient(180deg, black 55%, transparent);
    -webkit-mask-image: linear-gradient(180deg, black 55%, transparent);
    transition: max-height 0.35s var(--ease-out);
  }
  .stream.expanded {
    max-height: 220px;
    overflow-y: auto;
    mask-image: none;
    -webkit-mask-image: none;
  }
  .stream.expanded .ev {
    white-space: normal;
    overflow-wrap: anywhere;
  }
  /* ── Event rows - clickable evidence frames ─────────────────────────── */
  .ev {
    width: 100%;
    max-width: 100%;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    background: none;
    border: none;
    padding: 0;
    font: inherit;
    color: inherit;
    text-align: left;
    cursor: pointer;
    border-radius: 2px;
    transition: color 0.15s var(--ease-out);
  }
  .ev:hover { color: var(--ink); }
  .ev.selected { color: var(--proof); }
  .ev .time { margin-right: 8px; font-size: 9px; }
  .tok { letter-spacing: 0.08em; }
  .sep { color: var(--ink-faint); margin: 0 8px; }

  /* ── §1 Inspector - frozen frame with copyable evidence ────────────── */
  .inspector {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
    padding: 5px 8px;
    margin-top: 4px;
    background: rgba(5, 7, 12, 0.85);
    border: 1px solid rgba(74, 239, 247, 0.3);
    border-radius: 3px;
    font-size: 9px;
    letter-spacing: 0.06em;
    animation: hud-in 0.3s var(--ease-out) both;
  }
  .inspector .i-time { color: var(--ink-faint); }
  .inspector .i-tok { letter-spacing: 0.1em; }
  .inspector .i-text { color: var(--ink); flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; }
  .inspector .i-meta { color: var(--ink-faint); }
  .inspector .i-copy,
  .inspector .i-close {
    font-family: var(--font-mono);
    font-size: 8px;
    letter-spacing: 0.12em;
    padding: 2px 7px;
    background: transparent;
    border: 1px solid rgba(122, 160, 210, 0.25);
    border-radius: 2px;
    color: var(--ink-dim);
    cursor: pointer;
    transition: color 0.15s var(--ease-out), border-color 0.15s var(--ease-out);
  }
  .inspector .i-copy:hover { color: var(--proof); border-color: var(--proof); }
  .inspector .i-close:hover { color: var(--alert); border-color: var(--alert); }

  /* ── §2 Provenance chip - honesty always visible ───────────────────── */
  .prov { align-self: center; flex-shrink: 0; }

  /* ── Responsive + reduced motion + print ──────────────────────────── */
  @media (max-width: 991px) {
    .filters { display: none; }
  }
  @media (max-width: 767px) {
    .ticker { margin: 0 10px 10px; padding: 6px 10px; }
    .tag { font-size: 8px; padding: 3px 7px; }
    .inspector { font-size: 8px; gap: 6px; }
    .inspector .i-meta { display: none; }
  }
  @media (prefers-reduced-motion: reduce) {
    .stream { transition: none; max-height: 220px; mask-image: none; -webkit-mask-image: none; }
    .inspector { animation: none; }
  }
  /* Print - the telemetry strip is evidence; it prints as a clean table */
  @media print {
    .ticker { border: 1px solid #ccc; background: var(--paper); }
    .ticker::before { display: none; }
    .ev, .inspector, .tag { color: #111; }
    .fchip, .pin, .i-copy, .i-close { display: none; }
    .stream { max-height: none; overflow: visible; }
  }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }

  /* A scroll container announces itself: thin themed rail, not a system bar. */
  .stream.expanded {
    scrollbar-width: thin;
    scrollbar-color: color-mix(in oklch, var(--ink) 24%, transparent) transparent;
  }
</style>

<!-- ═════════════════════════════════════════════════════════════════════
     EventTicker - SECTION MAP & INTEGRATION NOTES
     ─────────────────────────────────────────────────────────────────
     SCRIPT SECTIONS
       §0  Header contract - matrix items, data sources, a11y note
       §1  Event inspector - freeze-frame + copyable evidence
       §2  Feed provenance - the honesty chip (LIVE/SIM/MOCK)
       §3  Reduced-motion note - content always renders
       §4  Stream pinning - evidence review without data loss
       §5  Keyboard navigation - arrows walk frames, ESC clears

     MARKUP BLOCKS
       .ticker    - glass frame + spectral left edge
       .tag       - deckbeat-synced connection chip (click: expand log)
       .row-top   - token filter chips (feedStats counts) + pin control
       .stream    - aria-live frames (compact 2 / expanded 12)
       .inspector - frozen frame: ISO time, token hint, copy, dismiss
       .prov      - provenance chip

     STATE MATRIX (CODE_STANDARD §4 - complete)
       LOADING  → "awaiting first telemetry frame…" placeholder row
       EMPTY    → per-filter "no {token} frames this session" row
       LIVE     → badge reads connectionSummary() intel tone
       SIM      → badge amber; provenance chip MOCK/SIM
       PINNED   → pin chip amber; stream frozen; collection continues
       REDUCED  → global gate collapses entry animations; stream static
       PRINT    → clean evidence table, controls hidden

     KEYBOARD CONTRACT
       ↑ / ↓    - walk visible frames (selection + inspector follow)
       ESC      - clear selection / dismiss inspector
       (click)   - toggle pin, toggle expand, select frame, copy
       TAB       - native focus order: tag → filters → pin → frames
       ⏎ on frame - same as click (native button semantics)

     FUTURE (Phase 5/14)
       The stream consumes onFeedEvent via live.svelte's WS ladder; the
       filter counts come from feedStats; when /v1/ws/live lands on the
       gateway, this component changes NOTHING - the ladder does.

     FAILURE MODES (all honest, none silent)
       Clipboard denied   → copy button no-ops with a comment; frame text
                            remains selectable for manual copy.
       Filter empty       → explicit "no frames" row, never a blank box.
       Feed offline       → tag flips SIM, prov chip flips MOCK - both
                            driven by the one connection state machine.
     ═════════════════════════════════════════════════════════════════
     End of EventTicker - Phase 2 · Motion Engine · HARMOS.AI SUITE A.
     ═════════════════════════════════════════════════════════════════ -->