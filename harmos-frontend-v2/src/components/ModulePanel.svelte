<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // ModulePanel — compact HUD rail card for one platform module
  // ─────────────────────────────────────────────────────────────────────
  // The atomic card of both cockpit rails. Shows live gateway stats when
  // reachable, blueprint-consistent mock stats offline (clearly chipped),
  // and scrambles every refreshed value through the digital roll so the
  // operator SEES data arrive. FOCUS expands to the full module surface.
  //
  // MATRIX ITEMS SERVED
  //   #17 — live stat digital roll: 120ms/char scramble then final value
  //          on every moduleStats refresh (15s cycle)
  //   #18 — status dot pulse glow tinted per module color
  //   #19 — FOCUS hover: corner brackets flare proof-cyan + card lifts
  //   #20 — brief text: [ ] brackets slide outward on hover
  //
  // DATA SOURCES
  //   liveStats[mod.id] — real gateway pull (moduleStats.svelte.ts, 15s)
  //   MOCK_STATS[mod.id] — blueprint-consistent offline fallback
  //
  // SCRAMBLE CONTRACT (motion.svelte.ts section 5)
  //   The $effect below diffs stats by label; only CHANGED values scramble
  //   — untouched values never flicker. Reduced-motion skips straight to
  //   the final text (handled inside scrambleText itself).
  // USPTO Patent #63/915,788.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import type { ModuleDef } from "../lib/cockpit.svelte";
  import { cockpit, focusModule } from "../lib/cockpit.svelte";
  import { go } from "../lib/router.svelte";
  import { MOCK_STATS } from "../lib/mock";
  import { liveStats } from "../lib/moduleStats.svelte";
  import { link, setProvenance } from "../lib/live.svelte";
  import { scrambleText } from "../lib/motion.svelte";
  import MerkleRain from "../routes/bazar/w/MerkleRain.svelte";

  let { mod }: { mod: ModuleDef } = $props();

  /** Live stats if the 15s pull has landed for this module; mock otherwise. */
  const stats = $derived(liveStats[mod.id] ?? MOCK_STATS[mod.id] ?? []);

  /** Honest provenance for THIS card: live pull / sim spec / mock fallback. */
  const level = $derived(liveStats[mod.id] ? "live" : link.gatewayUp ? "sim" : "mock");

  // Keep the shared registry in sync so every surface agrees.
  $effect(() => { setProvenance(mod.id, level); });

  /** Module color thread — one token per module flavor. */
  const colorVar = $derived(
    mod.color === "amber" ? "var(--amber)"
    : mod.color === "proof" ? "var(--proof)"
    : mod.color === "harmos" ? "var(--harmos)"
    : mod.color === "noorix" ? "var(--noorix)"
    : mod.color === "aegis" ? "var(--aegis)"
    : "var(--intel)",
  );

  // ── §1 · DIGITAL ROLL — the scramble engine (matrix #17) ──────────────
  // Value spans are bound by stat label; the effect diffs label to value
  // and scrambles ONLY what changed. Disposers collapse when values race.
  // $state (not a plain object) — Svelte 5 requires reactive containers for
  // bind:this member bindings; a plain object floods the console with
  // binding_property_non_reactive on every stat cell render.
  let valueEls: Record<string, HTMLElement | undefined> = $state({});
  const prevValues: Record<string, string> = {};
  const disposers: Record<string, () => void> = {};

  $effect(() => {
    for (const s of stats) {
      const el = valueEls[s.label];
      if (!el) continue;
      if (prevValues[s.label] === s.value) continue; // unchanged — no roll
      prevValues[s.label] = s.value;
      disposers[s.label]?.();        // a newer value outran the last roll
      disposers[s.label] = scrambleText(el, s.value);
    }
  });

  onMount(() => () => { for (const k of Object.keys(disposers)) disposers[k](); });

  // ── §2 · CARD STATES ────────────────────────────────────────────────
  /** First-paint skeleton while the moduleStats pull is in flight. */
  const loading = $derived(!liveStats[mod.id] && link.gatewayUp && !MOCK_STATS[mod.id]);

  /** FOCUS hover state — drives the bracket flare + lift (matrix #19). */
  let focusHover = $state(false);

  /** Focused (overlay open for this module) — the engaged state. */
  const engaged = $derived(cockpit.focusedModule === mod.id);

  /** Card-local keyboard: F opens FOCUS when the card owns focus. */
  function onCardKey(e: KeyboardEvent): void {
    if (e.key.toLowerCase() === "f" && !e.metaKey && !e.ctrlKey && !e.altKey) {
      e.preventDefault();
      focusModule(mod.id);
    }
    if (e.key === "Enter") {
      e.preventDefault();
      openModule();
    }
  }

  // ── CARD OPEN — the whole card is the launch surface ───────────────
  // Modules with a dedicated page navigate there; rail-only surfaces
  // (CORE / REALM / CHRONICLE) open the FocusOverlay deep view instead.
  const ROUTE_SET = new Set(["synod", "oracle", "genesis", "citadel", "conduit", "machina", "stamp", "fleet", "sentinel", "verdict", "custodian", "herald", "agora", "bazar"]);
  const hasPage = $derived(ROUTE_SET.has(mod.id));

  function openModule(): void {
    if (ROUTE_SET.has(mod.id)) go("/" + mod.id);
    else focusModule(mod.id);
  }

  // ── §3 · REFRESH CYCLE — the 15s heartbeat made visible ─────────────
  // moduleStats pulls every 15 seconds. The operator sees exactly where
  // the cycle is: a spectral meter that fills between pulls and a
  // last-pull timestamp. When the pull lands, the meter snaps to zero
  // and the scramble rolls. Pure display — the pull owns its own timer.

  const CYCLE_MS = 15_000;
  let cyclePct = $state(0);
  let lastPull = $state(0);
  let cycleTimer: ReturnType<typeof setInterval> | undefined;

  $effect(() => {
    // Watch the stats object identity: every pull replaces the array,
    // so this effect re-fires exactly once per refresh.
    void stats;
    lastPull = Date.now();
    cyclePct = 0;
    clearInterval(cycleTimer);
    cycleTimer = setInterval(() => {
      const p = ((Date.now() - lastPull) / CYCLE_MS) * 100;
      cyclePct = p >= 100 ? 100 : p;
    }, 250);
    return () => clearInterval(cycleTimer);
  });

  /** Human "moments ago" label for the last pull. */
  const lastPullLabel = $derived(
    lastPull === 0 ? "—" : `${Math.max(0, Math.round((Date.now() - lastPull) / 1000))}s ago`,
  );

  // ── §4 · MINI SPARKLINE — the module's own numeric history ─────────
  // Many blueprint stats carry a leading number (PEERS 14 LINKED, DEFCON
  // 5, 3 PENDING). The first numeric stat becomes this card's tracked
  // series: every 15s pull appends a point and the sparkline shows the
  // module's shape over time — the operator sees TREND, not just state.
  // Purely observational; the pull owns all timing.

  function firstNumber(v: string): number | null {
    const m = v.match(/-?\d+(\.\d+)?/);
    return m ? Number(m[0]) : null;
  }

  const trackedLabel = $derived.by(() => {
    for (const s of stats) if (firstNumber(s.value) !== null) return s.label;
    return null;
  });

  let history = $state<number[]>([]);
  // Plain mirror — the writer effect must never READ the $state it writes
  // (reading .length/.at inside the same effect that pushes is the
  // classic self-invalidation loop → effect_update_depth_exceeded).
  let acc: number[] = [];

  $effect(() => {
    if (!trackedLabel) return;
    const stat = stats.find((s) => s.label === trackedLabel);
    const n = stat ? firstNumber(stat.value) : null;
    if (n === null) return;
    acc = [...acc, n];
    if (acc.length > 40) acc = acc.slice(-40);
    history = acc; // write-only here — reads happen in the canvas effect
  });

  let sparkCanvas = $state<HTMLCanvasElement>();

  $effect(() => {
    void history;
    if (!sparkCanvas || history.length < 2) return;
    const ctx = sparkCanvas.getContext("2d");
    if (!ctx) return; // canvas 2d unavailable — numeric rows still live
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const w = sparkCanvas.clientWidth, h = sparkCanvas.clientHeight;
    sparkCanvas.width = w * dpr;
    sparkCanvas.height = h * dpr;
    ctx.scale(dpr, dpr);
    ctx.clearRect(0, 0, w, h);
    const min = Math.min(...history);
    const max = Math.max(...history);
    const span = max - min || 1;
    ctx.strokeStyle = colorVar;
    ctx.lineWidth = 1;
    ctx.beginPath();
    history.forEach((v, i) => {
      const x = (i / (history.length - 1)) * w;
      const y = h - 2 - ((v - min) / span) * (h - 4);
      i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
    });
    ctx.stroke();
  });
</script>
<div
  role="button"
  class="hud-panel module sweep card-lift brief-hover glow-panel"
  class:flare={focusHover}
  style="--sweep-delay:{(mod.id.charCodeAt(0) % 6)}s"
  data-tour="module-{mod.id}"
  aria-label="{mod.name} module card — {hasPage ? 'open module page' : 'open focus view'}"
  title="{mod.name} · {hasPage ? 'OPEN PAGE' : 'FOCUS VIEW'}"
  tabindex="0"
  onkeydown={onCardKey}
  onclick={openModule}
>
  {#if mod.id === "bazar"}
    <!-- Phase 20b: the notary's weather behind the flagship card — the
         same MerkleRain the Square breathes, thinned to a whisper so the
         rail stays readable. Pure ambience: pointer-events none, honors
         reduced-motion, and the card works identically without it. -->
    <div class="mp-rain"><MerkleRain density={0.45} opacity={0.16} /></div>
  {/if}
  <header class="hud-head">
    <span class="dot breathe" style="background:{colorVar}; box-shadow:0 0 8px {colorVar}"></span>
    <div class="titles">
      <h3 class="hud-title" style="color:{colorVar}">{mod.name}</h3>
      <span class="hud-sub">{mod.subtitle}</span>
    </div>
    <span class="chip chip-{level}" title="Data source: {level}">{level}</span>
  </header>

  <!-- §2 skeleton rows while the first live pull is in flight -->
  {#if loading}
    <div class="stats mono" aria-hidden="true">
      <div class="skel-row"><span class="skeleton" style="width:55%"></span><span class="skeleton" style="width:30%"></span></div>
      <div class="skel-row"><span class="skeleton" style="width:48%"></span><span class="skeleton" style="width:36%"></span></div>
    </div>
  {:else}
    <ul class="stats mono">
      {#each stats as s (s.label)}
        <li>
          <span class="k">{s.label}</span>
          <span
            class="v settle"
            class:intel={s.tone === "intel"}
            class:amber={s.tone === "amber"}
            class:proof={s.tone === "proof"}
            class:alert={s.tone === "alert"}
            bind:this={valueEls[s.label]}
          >{s.value}</span>
        </li>
      {/each}
    </ul>
  {/if}

  <p class="brief text-faint tip" data-tip={mod.brief} title={mod.brief}>{mod.brief}</p>

  <!-- §4 mini sparkline — the tracked stat's history (2+ points) -->
  {#if trackedLabel && history.length >= 2}
    <div class="spark-line mono" title="History: {trackedLabel}">
      <span class="spark-k">{trackedLabel}</span>
      <canvas bind:this={sparkCanvas} class="spark" aria-hidden="true"></canvas>
    </div>
  {/if}

  <footer class="foot">
    <button
      class="btn-ghost btn-sm"
      class:engaged={engaged}
      onmouseover={() => (focusHover = true)}
      onfocus={() => (focusHover = true)}
      onmouseout={() => (focusHover = false)}
      onblur={() => (focusHover = false)}
      onclick={(e) => { e.stopPropagation(); focusModule(mod.id); }}
    >
      FOCUS <span class="kbd">F</span>
    </button>

    <!-- §3 refresh cycle — spectral meter + last-pull label -->
    <div class="cycle" title="Live-stat refresh cycle (15s)">
      <span class="cycle-meter"><span class="cycle-fill" style="width:{cyclePct}%"></span></span>
      <span class="cycle-label mono">{lastPullLabel}</span>
    </div>

    <span class="micro">{engaged ? "ENGAGED" : "READY"}</span>
  </footer>
</div>
<style>
  .module { cursor: pointer; padding: 12px 14px; }

  /* Phase 20b: MerkleRain host — anchored to the card (.hud-panel is
     already position:relative), clipped to the panel's radius, never
     clickable. Card content lifts one layer above the weather. */
  .mp-rain {
    position: absolute; inset: 0; z-index: 0;
    pointer-events: none; border-radius: inherit; overflow: hidden;
  }
  .module > :not(.mp-rain) { position: relative; z-index: 1; }
  .module:focus-visible { outline: 2px solid var(--proof); outline-offset: 2px; }

  /* §19 flare — FOCUS hover: brackets flash proof-cyan (the global
     .bracket-flash keyframes via the flare class) + card already lifts
     via .card-lift. The flare animation runs once per hover-in. */
  .module.flare::before,
  .module.flare::after {
    animation: bracket-flash 0.5s ease-out;
    filter: drop-shadow(0 0 8px rgb(var(--pal-4aeff7) / 0.7));
  }

  .hud-head { margin-bottom: 8px; gap: 8px; align-items: center; }
  .dot { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }
  h3 { margin: 0; font-size: 12px; letter-spacing: 0.16em; }
  .hud-sub { display: block; font-size: 8px; letter-spacing: 0.14em; line-height: 1.45; margin-top: 2px; overflow-wrap: break-word; text-wrap: pretty; }

  .stats {
    list-style: none;
    margin: 0 0 8px;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: 3px;
  }
  .stats li {
    display: flex;
    justify-content: space-between;
    gap: 8px;
    font-size: 10px;
  }
  .k { color: var(--ink-faint); letter-spacing: 0.06em; }
  .v { text-align: right; font-variant-numeric: tabular-nums; max-width: 62%; overflow-wrap: break-word; }
  .v.intel { color: var(--intel); }
  .v.amber { color: var(--amber); }
  .v.proof { color: var(--proof); }
  .v.alert { color: var(--alert); }

  .stats .skel-row {
    display: flex;
    justify-content: space-between;
    gap: 8px;
    height: 15px;
  }
  .stats .skel-row .skeleton { height: 10px; align-self: center; }

  .brief {
    font-size: 10px;
    line-height: 1.5;
    margin: 0 0 10px;
    display: -webkit-box;
    -webkit-line-clamp: 4; line-clamp: 4;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }

  .foot { display: flex; align-items: center; justify-content: space-between; }
  .foot .btn-ghost { font-size: 10px; }
  .foot .btn-ghost.engaged {
    border-color: var(--intel);
    color: var(--intel);
    background: var(--intel-dim);
  }

  .module .chip { margin-left: auto; }

  /* ── §3 Refresh cycle meter — 15s sweep made visible ───────────────── */
  .cycle {
    display: flex;
    align-items: center;
    gap: 6px;
    margin: 0 8px;
  }
  .cycle-meter {
    display: inline-block;
    width: 44px;
    height: 3px;
    border-radius: 2px;
    background: rgb(var(--pal-7aa0d2) / 0.12);
    overflow: hidden;
  }
  .cycle-fill {
    display: block;
    height: 100%;
    background: var(--spectrum);
    border-radius: inherit;
    transition: width 0.25s linear;
  }
  .cycle-label {
    font-size: 8px;
    letter-spacing: 0.08em;
    color: var(--ink-faint);
    white-space: nowrap;
    font-variant-numeric: tabular-nums;
  }

  /* Tooltip inside a narrow card — anchor left so it never clips the
     rail edge (overrides the global centered .tip). */
  .module .tip::after {
    left: 0;
    transform: translateY(4px);
    max-width: 220px;
    white-space: normal;
    line-height: 1.5;
  }
  .module .tip:hover::after,
  .module .tip:focus-visible::after { transform: translateY(0); }

  /* Engaged pulse — while the FOCUS overlay is open for this module,
     the button carries a slow intel breathing so the operator can spot
     the engaged card in the rail instantly. */
  .foot .btn-ghost.engaged { animation: engaged-pulse 3s ease-in-out infinite; }
  @keyframes engaged-pulse {
    0%, 100% { box-shadow: 0 0 0 0 rgb(var(--pal-3df08a) / 0.3); }
    50% { box-shadow: 0 0 10px 1px rgb(var(--pal-3df08a) / 0.35); }
  }

  /* Stat row hover — the row you are reading brightens its value */
  .stats { max-height: 140px; overflow-y: auto; }
  .stats::-webkit-scrollbar { width: 3px; }
  .stats::-webkit-scrollbar-thumb { background: rgb(var(--pal-7aa0d2) / 0.1); border-radius: 2px; }
  .stats li { transition: background 0.15s var(--ease-out); border-radius: 2px; padding: 1px 3px; margin: 0 -3px; }
  .stats li:hover { background: rgb(var(--pal-7aa0d2) / 0.05); }
  .stats li:hover .k { color: var(--ink-dim); }

  /* ── §4 Mini sparkline — tracked stat history ───────────────────────── */
  .spark-line {
    display: flex;
    align-items: center;
    gap: 8px;
    margin: 0 0 8px;
  }
  .spark-line .spark-k {
    font-size: 8px;
    letter-spacing: 0.08em;
    color: var(--ink-faint);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    max-width: 40%;
  }
  .spark-line .spark {
    flex: 1;
    height: 18px;
    display: block;
    opacity: 0.85;
  }

  @media (max-width: 1199px) {
    .module .brief { -webkit-line-clamp: 3; line-clamp: 3; }
  }
  @media (max-width: 767px) {
    .module { padding: 10px 12px; min-height: auto; overflow: visible; }
    .stats li { font-size: 9px; }
  }

  @media (prefers-reduced-motion: reduce) {
    .module.flare::before,
    .module.flare::after {
      animation: none;
      border-color: var(--proof);
    }
    .foot .btn-ghost.engaged { animation: none; }
    .cycle-fill { transition: none; }
  }

  @media print {
    .module { break-inside: avoid; }
    .module .btn-ghost, .module .kbd { display: none; }
  }

  @media (forced-colors: active) {
    .dot, .chip { border: 1px solid CanvasText; }
  }
</style>

<!-- ═════════════════════════════════════════════════════════════════════
     ModulePanel — SECTION MAP & INTEGRATION NOTES
     ─────────────────────────────────────────────────────────────────
     SCRIPT SECTIONS
       §0  Header contract — matrix items (#17 #18 #19 #20), data sources
       §1  Digital roll — label-diffed scramble engine, disposer-owned
       §2  Card states — skeleton · hover flare · engaged · keyboard F
       §3  Refresh cycle — 15s meter + last-pull label (pure display)
       §4  Mini sparkline — first numeric stat tracked across pulls

     CYCLE MATH
       moduleStats owns the 15s pull timer; this card derives the meter
       from wall-clock deltas between stats-array replacements. The meter
       is therefore always honest even if the pull jitters or backs off.

     CONSUMERS
       Rendered once per module by Cockpit.svelte rails (left defense
       stack + right protocol stack). Mobile menu renders it compacted.

     MARKUP BLOCKS
       .hud-head   — breathe dot + title/sub + provenance chip
       .stats      — skeleton rows (loading) or live/mock stat rows
                     with per-label scramble-bound value spans
       .brief      — clamp-2 blueprint explanation + zero-JS tooltip
       .foot       — FOCUS button (F kbd hint) + READY/ENGAGED state

     STATE MATRIX
       LOADING  → skeleton rows (gateway up, first pull in flight)
       LIVE     → chip reads live; scramble rolls on every 15s refresh
       SIM/MOCK → chip reads sim/mock; MOCK_STATS show through — the
                  card is never blank
       ENGAGED  → FOCUS button intel-tinted; footer reads ENGAGED
       FLARE    → hover/focus on FOCUS: bracket flash + card lift
       REDUCED  → scramble instant, sweep/flare static, all legible
       PRINT    → evidence card; buttons hidden

     SCRAMBLE SEMANTICS (matrix #17)
       Only CHANGED values roll — the diff is by stat label, so a
       refresh that touches one stat animates one row. The 420ms window
       reveals left-to-right so word shapes stay readable mid-roll.

     SPARKLINE SEMANTICS (§4)
       The tracked series is the FIRST stat whose value contains a
       number — blueprint stats are word-shaped ("14 LINKED"), so the
       regex pulls the signal out. Renders only after 2 points exist;
       hidden entirely for non-numeric modules (read-only surfaces).

     KEYBOARD CONTRACT (card-local)
       F        — open FOCUS for this module (card focused)
       TAB      — natural order: card → stat rows → FOCUS button
       ⏎        — activates focused FOCUS button (native semantics)

     LIFECYCLE
       Scramble disposers + cycle timer torn down on unmount; sparkline
       redraws only on history changes (event-driven, never polling).
       No interval, listener, or rAF registration survives unmount.

     FAILURE MODES
       Stats pull fails  → liveStats stays empty → mock shows through,
                           chip honestly reads mock; nothing is blank.
       Scramble race     → disposers collapse superseded rolls; the last
                           write always wins and lands the final text.
       Provenance drift  → setProvenance runs in $effect; the registry
                           can never go stale relative to this card.

     FUTURE (Phase 6)
       Per-module mini sparkline of its own stat history (SHIPPED in §4
       ahead of schedule — Phase 6 polishes rail layout on top); the
       tutorial step targeting stays stable via data-tour=module-{id}.
       Phase 6 also considers: hover-scrub readout on the sparkline and
       a per-module EPM badge fed from feedStats.
     ═════════════════════════════════════════════════════════════════
     End of ModulePanel — Phase 2 · Motion Engine · HARMOS Q-DECK.
     ═════════════════════════════════════════════════════════════════ -->