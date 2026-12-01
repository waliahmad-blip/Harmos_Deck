<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // RevenueSplitRing — the 70 / 20 / 10 orbital ring
  // ─────────────────────────────────────────────────────────────────────
  // One ring, every credit accounted. Three arcs — 70 cyan, 20 violet,
  // 10 amber — draw in on mount while a dashed sweep orbits the rim.
  // Center holds the 24h gross; hero mode adds legend cards, compact
  // mode (cockpit rail echo) shrinks to ring + inline key.
  //
  // Data: lib/revenue.ts (single authority). Labels are blueprint
  // placeholders until the operator supplies the original wording.
  // USPTO Patent #63/915,788 · Three sovereigns. One quorum.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { tweened } from "svelte/motion";
  import { cubicOut } from "svelte/easing";
  import { REVENUE_SPLIT, SPLIT_GROSS_HCR, shareAmount } from "../lib/revenue";

  interface Props { compact?: boolean }
  let { compact = false }: Props = $props();

  const R = 80;
  const C = 2 * Math.PI * R; // ≈502.65

  // draw-in: 0→1 progress scales every arc from nothing to its share
  const draw = tweened(0, { duration: 1100, easing: cubicOut });
  onMount(() => { void draw.set(1); });

  interface Arc { key: string; color: string; pct: number; len: number; off: number }
  const arcs = $derived.by<Arc[]>(() => {
    let acc = 0;
    return REVENUE_SPLIT.map((s) => {
      const len = (s.pct / 100) * C * $draw;
      const off = -acc * $draw;
      acc += (s.pct / 100) * C;
      return { key: s.key, color: s.color, pct: s.pct, len, off };
    });
  });
</script>

{#if compact}
  <!-- ── rail echo: ring + inline key, one glance ─────────────────── -->
  <div class="rsr-compact" role="img" aria-label="Revenue split: 70 / 20 / 10">
    <svg viewBox="0 0 200 200" class="rsr-svg" aria-hidden="true">
      <circle cx="100" cy="100" r={R} class="rsr-track" />
      {#each arcs as a (a.key)}
        <circle cx="100" cy="100" r={R} class="rsr-seg" stroke={a.color}
          stroke-dasharray="{a.len} {C}" stroke-dashoffset={a.off} />
      {/each}
      <circle cx="100" cy="100" r="97" class="rsr-sweep" />
    </svg>
    <div class="rsr-key mono">
      <span class="rsr-title">REVENUE SPLIT</span>
      <span class="rsr-sub">Fee and escrow distribution</span>
      {#each REVENUE_SPLIT as s (s.key)}
        <span class="rsr-k"><i style="background:{s.color}"></i>{s.pct} {s.key}</span>
      {/each}
    </div>
  </div>
{:else}
  <!-- ── Machina hero: ring + legend cards ────────────────────────── -->
  <div class="rsr-hero">
    <div class="rsr-ringwrap">
      <svg viewBox="0 0 200 200" class="rsr-svg" aria-hidden="true">
        <circle cx="100" cy="100" r={R} class="rsr-track" />
        {#each arcs as a (a.key)}
          <circle cx="100" cy="100" r={R} class="rsr-seg" stroke={a.color}
            stroke-dasharray="{a.len} {C}" stroke-dashoffset={a.off}
            style="filter:drop-shadow(0 0 6px {a.color})" />
        {/each}
        <circle cx="100" cy="100" r="97" class="rsr-sweep" />
      </svg>
      <div class="rsr-center">
        <div class="rsr-gross">{SPLIT_GROSS_HCR.toLocaleString("en-US")} <span>HCR</span></div>
        <div class="rsr-per mono">GROSS · 24H · 100% SPLIT</div>
      </div>
    </div>
    <div class="rsr-legend">
      {#each REVENUE_SPLIT as s (s.key)}
        <div class="rsr-li">
          <span class="rsr-sw" style="background:{s.color}; box-shadow:0 0 10px {s.color}"></span>
          <span class="rsr-pct" style="color:{s.color}">{s.pct}%</span>
          <span class="rsr-tx">
            <span class="rsr-lbl mono">{s.label}</span>
            <span class="rsr-desc">{s.desc}</span>
          </span>
          <span class="rsr-amt mono">{shareAmount(s.pct)}</span>
        </div>
      {/each}
    </div>
  </div>
{/if}

<style>
  .rsr-svg { width: 100%; height: 100%; transform: rotate(-90deg); overflow: visible; }
  .rsr-track { fill: none; stroke: rgba(122,160,210,0.08); stroke-width: 34; }
  .rsr-seg { fill: none; stroke-width: 34; transition: stroke-dasharray 0.2s linear, stroke-dashoffset 0.2s linear; }
  .rsr-sweep { fill: none; stroke: rgba(234,244,255,0.3); stroke-width: 3; stroke-dasharray: 4 10;
    animation: rsr-rot 14s linear infinite; transform-origin: center; transform-box: fill-box; }
  @keyframes rsr-rot { to { transform: rotate(360deg); } }

  /* hero */
  .rsr-hero { display: flex; align-items: center; gap: 42px; flex-wrap: wrap; }
  .rsr-ringwrap { position: relative; width: 300px; height: 300px; flex: none; }
  .rsr-center { position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center; }
  .rsr-gross { font-size: 30px; font-weight: 800; color: var(--sc-azure-96); }
  .rsr-gross span { font-size: 13px; color: rgba(122,160,210,0.55); }
  .rsr-per { font-size: 8px; letter-spacing: 0.2em; color: rgba(122,160,210,0.5); margin-top: 5px; }
  .rsr-legend { flex: 1; min-width: 260px; display: flex; flex-direction: column; gap: 12px; }
  .rsr-li { display: flex; align-items: center; gap: 14px; padding: 12px 16px;
    border: 1px solid rgba(122,160,210,0.14); border-radius: 6px; background: rgba(8,14,24,0.6); }
  .rsr-sw { width: 12px; height: 12px; border-radius: 3px; flex: none; }
  .rsr-pct { font-size: 24px; font-weight: 800; width: 78px; flex: none; }
  .rsr-tx { flex: 1; display: flex; flex-direction: column; gap: 2px; min-width: 0; }
  .rsr-lbl { font-size: 9px; letter-spacing: 0.16em; color: rgba(143,180,221,0.9); }
  .rsr-desc { font-size: 11px; color: rgba(125,156,196,0.85); line-height: 1.45; }
  .rsr-amt { font-size: 11px; color: var(--sc-azure-89-3); flex: none; }

  /* compact rail echo */
  .rsr-compact { display: flex; align-items: center; gap: 10px; padding: 6px 2px 2px; }
  .rsr-compact .rsr-svg { width: 52px; height: 52px; flex: none; }
  .rsr-compact .rsr-track, .rsr-compact .rsr-seg { stroke-width: 40; }
  .rsr-compact .rsr-sweep { stroke-width: 4; stroke-dasharray: 3 9; }
  .rsr-key { display: flex; align-items: center; gap: 9px; flex-wrap: wrap; }
  .rsr-title { font-size: 7px; letter-spacing: 0.18em; color: var(--ink-faint); width: 100%; }
  .rsr-k { display: inline-flex; align-items: center; gap: 4px; font-size: 8px; letter-spacing: 0.1em; color: var(--ink); }
  .rsr-k i { width: 7px; height: 7px; border-radius: 2px; display: inline-block; }

  @media (max-width: 767px) {
    .rsr-hero { gap: 22px; justify-content: center; }
    .rsr-ringwrap { width: 220px; height: 220px; }
    .rsr-pct { font-size: 19px; width: 62px; }
  }
  @media (prefers-reduced-motion: reduce) {
    .rsr-sweep { animation: none; }
    .rsr-seg { transition: none; }
  }
  .rsr-sub { display: block; margin-top: 2px; font-family: 'JetBrains Mono', ui-monospace, monospace; font-size: 7px; letter-spacing: .13em; color: rgba(180, 196, 214, 0.66); }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }
</style>
