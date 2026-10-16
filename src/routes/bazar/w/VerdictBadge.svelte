<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // VerdictBadge — the seal stamp (DROP 5 animation 1/5)
  // A herald's Verdict or a ruling's outcome, stamped into existence:
  // the hex slams in once, the ring sweeps, the score counts up. Used
  // wherever trust is displayed — passports, listings, roster, court.
  // Owns its own keyframes; touches nothing global.
  // ═════════════════════════════════════════════════════════════════════
  import { verdictColor } from "../../../lib/bazar.svelte";

  let { score = null as number | null, label = "", size = 84, stamp = true }:
    { score?: number | null; label?: string; size?: number; stamp?: boolean } = $props();

  const color = $derived(verdictColor(score));
  const shown = $state({ n: 0 });

  $effect(() => {
    const target = typeof score === "number" ? score : null;
    if (target === null) { shown.n = -1; return; }
    let raf = 0;
    const t0 = performance.now();
    const tick = (t: number) => {
      const p = Math.min(1, (t - t0) / 900);
      shown.n = Math.round(target * (1 - Math.pow(1 - p, 3)));
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  });
</script>

<div class="vb" class:stamp style="--vc:{color}; --vs:{size}px" role="img"
     aria-label={label || `Verdict ${score ?? "unknown"}`}>
  <svg viewBox="0 0 96 96" width={size} height={size} aria-hidden="true">
    <polygon class="vb-ring" points="48,8 82,28 82,68 48,88 14,68 14,28"
             fill="none" stroke="var(--vc)" stroke-width="3"/>
    <polygon points="48,16 74,31 74,65 48,80 22,65 22,31"
             fill="none" stroke="var(--vc)" stroke-width="1" opacity="0.35"/>
  </svg>
  <div class="vb-core">
    {#if shown.n >= 0}
      <span class="vb-num">{shown.n}</span>
    {:else}
      <span class="vb-num dim">?</span>
    {/if}
    {#if label}<span class="vb-label">{label}</span>{/if}
  </div>
</div>

<style>
  .vb { position: relative; width: var(--vs); height: var(--vs); display: inline-block; }
  .vb-ring {
    stroke-dasharray: 260; stroke-dashoffset: 260;
    transform-origin: 50% 50%;
  }
  .vb.stamp .vb-ring { animation: vb-sweep 1.1s cubic-bezier(0.22, 1, 0.36, 1) forwards; }
  .vb.stamp { animation: vb-slam 0.5s cubic-bezier(0.34, 1.56, 0.64, 1) both; }
  .vb-core {
    position: absolute; inset: 0; display: flex; flex-direction: column;
    align-items: center; justify-content: center; gap: 2px;
  }
  .vb-num {
    font-size: calc(var(--vs) * 0.3); font-weight: 600; color: var(--vc);
    font-variant-numeric: tabular-nums; line-height: 1;
    text-shadow: 0 0 14px var(--vc);
  }
  .vb-num.dim { color: var(--dim); text-shadow: none; }
  .vb-label {
    font-size: calc(var(--vs) * 0.09); letter-spacing: 1.5px; color: var(--dim);
    max-width: calc(var(--vs) * 0.8); text-align: center; overflow: hidden;
    text-overflow: ellipsis; white-space: nowrap;
  }
  @keyframes vb-sweep { to { stroke-dashoffset: 0; } }
  @keyframes vb-slam {
    0% { transform: scale(1.7) rotate(-14deg); opacity: 0; }
    60% { transform: scale(0.94) rotate(2deg); opacity: 1; }
    100% { transform: scale(1) rotate(0deg); opacity: 1; }
  }
  @media (prefers-reduced-motion: reduce) {
    .vb.stamp, .vb.stamp .vb-ring { animation: none; }
    .vb-ring { stroke-dashoffset: 0; }
  }
</style>
