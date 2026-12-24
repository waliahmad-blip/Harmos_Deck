<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // SquareTape — THE SQUARE'S LIVE TAPE (Phase 21 · deck surface)
  // ─────────────────────────────────────────────────────────────────────
  // A single honest strip pinned inside ACTIVE OPERATIONS, directly above
  // the LANES QUIET footer bar: the bazar's floor counters, live from the
  // 15s moduleStats cycle (the "bazar" pulls land them; this component
  // OWNS NO FETCH — one owner per number, the engine is the owner).
  //
  // DATA SOURCES (pre-existing engine landings — zero new cadence)
  //   liveStats["bazar"]  → LIVE LISTINGS · THE SQUARE (moduleStats §3)
  //                         HERALDS · DEALS SEALED (phase 21 pull)
  //   statAgeSec("bazar") → freshness: seconds since the last landing
  //   link.gatewayUp      → the honesty gate (live.svelte ladder)
  //
  // HONESTY CONTRACT
  //   The tape renders what the gateway counted — nothing else. Before
  //   the first landing the cells read "—" (never 0: an un-landed number
  //   is unknown, and unknown is not zero). When the gateway is down the
  //   strip dims to OFFLINE and holds the last landed counters greyed —
  //   stale truth, labelled stale. An empty square reads EMPTY SHELF.
  //
  // OBSERVER DOCTRINE
  //   The tape is navigation, not action: the whole strip routes to
  //   #/bazar on click (data-nav), the veil never gates a look at the
  //   square. No token is read, none is needed — stats/public is public.
  // USPTO Patent #63/915,788 · Three sovereigns. One quorum.
  // ═════════════════════════════════════════════════════════════════════
  import { link } from "../lib/live.svelte";
  import { liveStats, statAgeSec } from "../lib/moduleStats.svelte";
  import { go } from "../lib/router.svelte";
  import { reducedMotion } from "../lib/motion.svelte";

  // ── derived readings ─────────────────────────────────────────────────
  const stats = $derived(liveStats["bazar"] ?? []);

  /** Pull one landed stat by label; undefined when the cycle has not
      landed it yet (first boot, breaker tripped before any success). */
  function statValue(label: string): string | undefined {
    return stats.find((s) => s.label === label)?.value;
  }

  /** Leading integer of a landed value ("12 SEALED" → 12); null when
      the stat has not landed — unknown is not zero. */
  function statNum(label: string): number | null {
    const v = statValue(label);
    if (!v) return null;
    const m = v.match(/-?\d+/);
    return m ? Number(m[0]) : null;
  }

  const listings = $derived(statNum("LIVE LISTINGS"));
  const heralds = $derived(statNum("HERALDS"));
  const deals = $derived(statNum("DEALS SEALED"));
  const squareState = $derived(statValue("THE SQUARE") ?? null);

  // The state chip's vocabulary: OFFLINE when the ladder is down,
  // SYNCING before the first landing, then the engine's own words.
  const chip = $derived(
    !link.gatewayUp ? "OFFLINE"
    : stats.length === 0 ? "SYNCING"
    : squareState ?? "SYNCING");
  const chipTone = $derived(
    chip === "STOCKED" ? "proof"
    : chip === "EMPTY SHELF" ? "amber"
    : "dim");

  // ── freshness tick — "SYNCED Xs AGO" must move even between cycles ──
  let tick = $state(0);
  $effect(() => {
    const t = setInterval(() => { tick++; }, 5_000);
    return () => clearInterval(t);
  });
  const ageSec = $derived.by(() => {
    void tick;  // re-read every 5s tick so the line moves between cycles
    return statAgeSec("bazar");
  });
  const freshLine = $derived(
    !link.gatewayUp ? "LINK DOWN — HOLDING LAST COUNTERS"
    : ageSec <= 0 ? "FIRST SWEEP IN FLIGHT"
    : ageSec < 90 ? `SYNCED ${ageSec}s AGO`
    : `LAST LANDING ${Math.floor(ageSec / 60)}m AGO`);

  function openSquare(): void {
    go("/bazar");
  }

  /** Enter key on the strip mirrors the button — the tape is one nav. */
  function onKey(e: KeyboardEvent): void {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      openSquare();
    }
  }
</script>

<!-- The tape: one row on wide decks, wrapping cells on narrow ones.
     role="link" + tabindex make the strip itself the nav surface; the
     inner button carries the explicit affordance for pointer users. -->
<div class="sttape mono" class:st-off={!link.gatewayUp} role="link"
     tabindex="0" aria-label="The Square: live bazar counters. Activate to open the bazar."
     onclick={openSquare} onkeydown={onKey}>

  <span class="st-brand">
    <svg class="st-sigil" viewBox="0 0 24 24" aria-hidden="true">
      <polygon points="12,2 20,7 20,17 12,22 4,17 4,7"
               fill="none" stroke="var(--amber)" stroke-width="1.6"/>
      <polygon points="12,7 15.5,9.2 15.5,14.8 12,17 8.5,14.8 8.5,9.2"
               fill="none" stroke="var(--proof)" stroke-width="1"
               class:st-sigil-pulse={!reducedMotion()}/>
    </svg>
    <span class="st-name">THE SQUARE</span>
    <span class="st-chip st-{chipTone}">{chip}</span>
  </span>

  <span class="st-cells">
    <span class="st-cell" title="Listings sealed and live on the floor">
      {#if listings === null}<b class="st-na">—</b>{:else}<b>{listings.toLocaleString("en-US")}</b>{/if}
      <i>LISTINGS</i>
    </span>
    <span class="st-sep" aria-hidden="true"></span>
    <span class="st-cell" title="Member cards minted">
      {#if heralds === null}<b class="st-na">—</b>{:else}<b>{heralds.toLocaleString("en-US")}</b>{/if}
      <i>HERALDS</i>
    </span>
    <span class="st-sep" aria-hidden="true"></span>
    <span class="st-cell" title="Deals the notary has sealed to terminal state">
      {#if deals === null}<b class="st-na">—</b>{:else}<b>{deals.toLocaleString("en-US")}</b>{/if}
      <i>DEALS SEALED</i>
    </span>
  </span>

  <span class="st-fresh">{freshLine}</span>

  <button class="st-go" data-nav tabindex="-1" onclick={(e) => { e.stopPropagation(); openSquare(); }}>
    OPEN THE SQUARE →
  </button>
</div>

<style>
  /* ── the strip ─────────────────────────────────────────────────────
     Lives inside .ops (ActiveOperations) directly above .ops-foot;
     the parent owns no knowledge of it beyond the mount point. */
  .sttape {
    display: flex; align-items: center; gap: 14px; flex-wrap: wrap; min-width: 0; max-width: 100%;
    margin: 14px 0 0; padding: 8px 12px;
    border: 1px solid rgba(255, 176, 0, 0.22);
    border-radius: 6px;
    background:
      linear-gradient(90deg, rgba(255, 176, 0, 0.05), rgba(74, 239, 247, 0.03) 55%, transparent);
    cursor: pointer;
    transition: border-color 0.2s, background 0.25s;
  }
  .sttape:hover, .sttape:focus-visible {
    border-color: rgba(255, 176, 0, 0.45);
    background:
      linear-gradient(90deg, rgba(255, 176, 0, 0.08), rgba(74, 239, 247, 0.05) 55%, transparent);
    outline: none;
  }
  .sttape.st-off { opacity: 0.55; cursor: default; }

  /* ── brand block: sigil + name + state chip ─────────────────────── */
  .st-brand { display: inline-flex; align-items: center; gap: 8px; }
  .st-sigil { width: 16px; height: 16px; flex: none; }
  .st-sigil-pulse { animation: st-pulse 3.2s ease-in-out infinite; }
  .st-name {
    font-size: 9px; letter-spacing: 0.22em; color: var(--amber);
    font-weight: 600; white-space: nowrap;
  }
  .st-chip {
    font-size: 7px; letter-spacing: 0.18em; padding: 2px 7px;
    border-radius: 3px; border: 1px solid; white-space: nowrap;
  }
  .st-proof { color: var(--proof); border-color: rgba(74, 239, 247, 0.4); background: rgba(74, 239, 247, 0.08); }
  .st-amber { color: var(--amber); border-color: rgba(255, 176, 0, 0.4); background: var(--amber-dim); }
  .st-dim   { color: var(--ink-faint); border-color: rgba(122, 160, 210, 0.25); background: transparent; }

  /* ── counter cells ──────────────────────────────────────────────── */
  .st-cells { display: inline-flex; align-items: center; gap: 12px; }
  .st-cell { display: inline-flex; align-items: baseline; gap: 6px; white-space: nowrap; }
  .st-cell b {
    font-size: 11px; font-weight: 600; color: var(--proof);
    font-variant-numeric: tabular-nums;
  }
  .st-cell b.st-na { color: var(--ink-faint); font-weight: 400; }
  .st-cell i {
    font-style: normal; font-size: 7px; letter-spacing: 0.18em;
    color: var(--ink-faint);
  }
  .st-sep { width: 1px; height: 12px; background: rgba(122, 160, 210, 0.18); }

  /* ── freshness line — the honesty stamp ─────────────────────────── */
  .st-fresh {
    margin-left: auto; font-size: 7px; letter-spacing: 0.18em;
    color: var(--ink-faint); opacity: 0.8; white-space: nowrap;
  }

  /* ── the nav affordance ─────────────────────────────────────────── */
  .st-go {
    font-family: inherit; font-size: 8px; letter-spacing: 0.16em;
    color: var(--amber); background: transparent;
    border: 1px solid rgba(255, 176, 0, 0.35); border-radius: 4px;
    padding: 4px 10px; cursor: pointer; white-space: nowrap;
    transition: background 0.2s, border-color 0.2s, color 0.2s;
  }
  .st-go:hover { background: rgba(255, 176, 0, 0.12); border-color: rgba(255, 176, 0, 0.6); }

  @keyframes st-pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.35; } }

  @media (prefers-reduced-motion: reduce) {
    .st-sigil-pulse { animation: none; }
    .sttape, .st-go { transition: none; }
  }

  /* ── narrow decks / phones: brand row, then cells, then the door ── */
  @media (max-width: 900px) {
    .sttape { gap: 10px; }
    .st-fresh { margin-left: 0; flex-basis: 100%; order: 4; }
  }
  @media (max-width: 640px) {
    .st-brand { flex-wrap: wrap; min-width: 0; }
    .st-name, .st-fresh { white-space: normal; }
    .st-cells { flex-wrap: wrap; gap: 8px 10px; row-gap: 6px; min-width: 0; }
    .st-sep { display: none; }
    .st-go { flex: 1 1 100%; min-width: 0; white-space: normal; text-align: center; }
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }
</style>
