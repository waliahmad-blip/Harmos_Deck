<script lang="ts">
  import { liveStats } from "../lib/moduleStats.svelte";
  import { link } from "../lib/live.svelte";

  const tally = $derived.by(() => {
    const ids = Object.keys(liveStats);
    const live = ids.length;
    const all = 10;
    const sim = link.gatewayUp && live < all ? all - live : 0;
    const mock = !link.gatewayUp ? all : 0;
    const total = all;
    return {
      livePct: Math.round((live / total) * 100),
      simPct: Math.round((sim / total) * 100),
      mockPct: Math.round((mock / total) * 100),
      live, sim, mock,
    };
  });
</script>

<div class="provenance-ribbon" role="status" aria-label="Data provenance summary">
  <div class="p-bar">
    {#if tally.livePct > 0}<span class="p-seg seg-intel" style="width:{tally.livePct}%"></span>{/if}
    {#if tally.simPct > 0}<span class="p-seg seg-amber" style="width:{tally.simPct}%"></span>{/if}
    {#if tally.mockPct > 0}<span class="p-seg seg-mock" style="width:{tally.mockPct}%"></span>{/if}
  </div>
  <div class="p-labels mono">
    <span><span class="dot d-intel"></span>{tally.live} LIVE</span>
    <span><span class="dot d-amber"></span>{tally.sim} SIM</span>
    <span><span class="dot d-mock"></span>{tally.mock} MOCK</span>
  </div>
</div>

<style>
  .provenance-ribbon { display: flex; flex-direction: column; gap: 6px; width: 100%; max-width: 600px; margin: 0 auto; padding: 0 12px; }
  .p-bar { display: flex; height: 3px; border-radius: var(--r-full); overflow: hidden; background: rgba(122,160,210,0.08); }
  .p-seg { display: block; height: 100%; transition: width 0.6s var(--ease-out); }
  .seg-intel { background: var(--intel); }
  .seg-amber { background: var(--amber); }
  .seg-mock { background: var(--ink-faint); opacity: 0.5; }
  .p-labels { display: flex; justify-content: center; gap: 16px; font-size: 9px; letter-spacing: 0.12em; color: var(--ink-faint); }
  .p-labels span { display: inline-flex; align-items: center; gap: 5px; }
  .dot { width: 5px; height: 5px; border-radius: 50%; }
  .d-intel { background: var(--intel); box-shadow: 0 0 5px var(--intel); }
  .d-amber { background: var(--amber); box-shadow: 0 0 5px var(--amber); }
  .d-mock { background: var(--ink-faint); }
  @media (max-width: 767px) { .provenance-ribbon { display: none; } }
  @media print { .provenance-ribbon { display: none; } }

  /* Reduced motion: durations collapse rather than vanish, so animationend
     still fires and nothing that waits on it hangs. */
  @media (prefers-reduced-motion: reduce) {
    *, *::before, *::after {
      animation-duration: .001ms !important;
      animation-iteration-count: 1 !important;
      transition-duration: .001ms !important;
      scroll-behavior: auto !important;
    }
  }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }
</style>
