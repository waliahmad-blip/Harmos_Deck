<script lang="ts">
  import { onDestroy, onMount } from "svelte";

  interface Props {
    labels: string[];
    counts: number[];
    total: number;
    reduced?: boolean;
  }

  let { labels, counts, total, reduced = false }: Props = $props();

  const W = 280;
  const H = 56;
  const PAD = 6;

  let wrapEl = $state<HTMLDivElement | null>(null);
  let pathEl = $state<SVGPathElement | null>(null);
  let drawn = $state(false);
  let pathLen = $state(280);
  let hoveredIdx = $state<number | null>(null);
  let io: IntersectionObserver | undefined;

  const maxCount = $derived(Math.max(1, ...counts));
  const points = $derived.by(() => {
    const n = Math.max(2, counts.length);
    return counts.map((v, i) => ({
      x: PAD + (i / (n - 1)) * (W - PAD * 2),
      y: H - PAD - (v / maxCount) * (H - PAD * 2),
      count: v,
      label: labels[i] ?? "",
    }));
  });

  const linePath = $derived(
    points.map((pt, i) => `${i === 0 ? "M" : "L"}${pt.x.toFixed(1)},${pt.y.toFixed(1)}`).join(" "),
  );

  const areaPath = $derived(
    points.length > 0
      ? `${linePath} L${points[points.length - 1].x.toFixed(1)},${(H - PAD).toFixed(1)} L${points[0].x.toFixed(1)},${(H - PAD).toFixed(1)} Z`
      : "",
  );

  function shouldSnap(): boolean {
    if (reduced) return true;
    if (typeof window === "undefined") return true;
    return (
      window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ||
      document.documentElement.dataset.reducedMotion === "true"
    );
  }

  onMount(() => {
    if (pathEl && typeof pathEl.getTotalLength === "function") {
      try {
        pathLen = Math.max(1, Math.ceil(pathEl.getTotalLength()));
      } catch {
        pathLen = 280;
      }
    }
    if (shouldSnap() || typeof IntersectionObserver === "undefined" || !wrapEl) {
      drawn = true;
      return;
    }
    io = new IntersectionObserver(
      (entries) => {
        if (entries.some((en) => en.isIntersecting)) {
          drawn = true;
          io?.disconnect();
        }
      },
      { threshold: 0.15 },
    );
    io.observe(wrapEl);
  });

  onDestroy(() => {
    io?.disconnect();
  });
</script>

<div bind:this={wrapEl} class="sp-wrap" class:is-drawn={drawn} class:is-snap={reduced}>
  <div class="sp-head mono">
    <span class="sp-k">14-DAY ACTIVITY · REAL TIMESTAMPS</span>
    <span class="sp-stat">
      {#if hoveredIdx !== null && points[hoveredIdx]}
        {points[hoveredIdx].label} · <strong>{points[hoveredIdx].count}</strong>
      {:else}
        <strong>{total}</strong> event{total === 1 ? "" : "s"}
      {/if}
    </span>
  </div>
  <svg
    class="sp-svg"
    viewBox="0 0 {W} {H}"
    role="img"
    aria-label="14-day activity sparkline showing {total} timestamped events"
  >
    <line class="sp-base" x1={PAD} y1={H - PAD} x2={W - PAD} y2={H - PAD} />
    {#if areaPath && total > 0}
      <path class="sp-area" d={areaPath} />
    {/if}
    <path
      bind:this={pathEl}
      class="sp-line"
      d={linePath}
      style="--spark-len: {pathLen}px;"
    />
    {#each points as pt, i (pt.label || i)}
      <circle
        class="sp-dot"
        class:is-hot={hoveredIdx === i}
        class:is-nonzero={pt.count > 0}
        cx={pt.x}
        cy={pt.y}
        r={hoveredIdx === i ? 3.5 : 2}
        role="presentation"
        onpointerenter={() => (hoveredIdx = i)}
        onpointerleave={() => (hoveredIdx = null)}
      >
        <title>{pt.label}: {pt.count} event{pt.count === 1 ? "" : "s"}</title>
      </circle>
    {/each}
  </svg>
  <div class="sp-axis mono">
    <span>{labels[0] ?? "14d ago"}</span>
    <span>{total === 0 ? "No timestamped events in window" : "UTC daily buckets"}</span>
    <span>{labels[labels.length - 1] ?? "Today"}</span>
  </div>
</div>

<style>
  .sp-wrap {
    display: flex;
    flex-direction: column;
    gap: 6px;
    padding: 12px 0 8px;
    color: var(--intel);
    min-width: 0;
  }
  .sp-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: baseline;
    gap: 8px;
    font-size: 9px;
    letter-spacing: 0.16em;
  }
  .sp-k { color: var(--ink-faint); }
  .sp-stat { color: var(--ink-dim); font-variant-numeric: tabular-nums; }
  .sp-stat strong { color: var(--ink-hi, var(--ink)); }
  .sp-svg { width: 100%; height: 56px; display: block; overflow: visible; }
  .sp-base { stroke: rgba(122, 160, 210, 0.22); stroke-width: 1; stroke-dasharray: 2 3; }
  .sp-area { fill: currentColor; opacity: 0.08; }
  .sp-line {
    fill: none;
    stroke: currentColor;
    stroke-width: 1.75;
    stroke-linecap: round;
    stroke-linejoin: round;
    stroke-dasharray: var(--spark-len);
    stroke-dashoffset: var(--spark-len);
  }
  .sp-wrap.is-drawn .sp-line {
    animation: pf-spark-draw 600ms cubic-bezier(0.2, 0.8, 0.2, 1) forwards;
  }
  .sp-wrap.is-snap .sp-line {
    stroke-dashoffset: 0;
    animation: none;
  }
  .sp-dot {
    fill: var(--bg, rgb(6, 9, 16));
    stroke: currentColor;
    stroke-width: 1.25;
    opacity: 0;
    cursor: default;
    transition: opacity 150ms cubic-bezier(0.2, 0.8, 0.2, 1), transform 150ms cubic-bezier(0.2, 0.8, 0.2, 1);
  }
  .sp-wrap.is-drawn .sp-dot.is-nonzero,
  .sp-wrap.is-drawn .sp-dot.is-hot { opacity: 1; }
  .sp-axis {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 6px;
    font-size: 8.5px;
    letter-spacing: 0.1em;
    color: var(--ink-faint);
  }

  @keyframes pf-spark-draw {
    from { stroke-dashoffset: var(--spark-len); }
    to { stroke-dashoffset: 0; }
  }

  @media (prefers-reduced-motion: reduce) {
    .sp-line { animation: none; stroke-dashoffset: 0; }
    .sp-dot { transition: none; }
  }
  :global(:root[data-reduced-motion="true"]) .sp-line { animation: none; stroke-dashoffset: 0; }
  :global(:root[data-reduced-motion="true"]) .sp-dot { transition: none; }
</style>
