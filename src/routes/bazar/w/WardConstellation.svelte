<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // WardConstellation — eight wards, blind ballots (anim 3/5)
  // The Synod bench drawn as a constellation: eight ward stars on an
  // ellipse, quorum arc in the middle. Ballots are BLIND — a star
  // lights when its ward's ballot lands, but the vote itself is never
  // shown until the bench seals. Props:
  //   votes   — number of ballots landed (0..8)
  //   quorum  — ballots needed (5 in the pilot)
  //   sealed  — bench sealed: stars settle into the outcome color
  //   outcome — "uphold" | "overturn" | null (only meaningful sealed)
  // ═════════════════════════════════════════════════════════════════════
  let { votes = 0, quorum = 5, sealed = false, outcome = null as string | null }:
    { votes?: number; quorum?: number; sealed?: boolean; outcome?: string | null } = $props();

  const WARDS = [
    "WORKER", "RED TEAM", "COMPLIANCE", "REALITY",
    "ARBITER", "SCRIBE", "WITNESS", "WARDEN",
  ];

  function starPos(i: number): { x: number; y: number } {
    const a = (i / WARDS.length) * Math.PI * 2 - Math.PI / 2;
    return { x: 50 + 42 * Math.cos(a), y: 50 + 40 * Math.sin(a) };
  }

  const outcomeColor = $derived(
    !sealed ? "var(--harmos)"
    : outcome === "overturn" ? "var(--alert)"
    : outcome === "uphold" ? "var(--seal)" : "var(--amber)");
</script>

<div class="wc" aria-label="Synod ward constellation">
  <svg viewBox="0 0 100 100" class="wc-svg" role="img"
       aria-label={`${votes} of ${WARDS.length} blind ballots landed, quorum ${quorum}`}>
    <ellipse cx="50" cy="50" rx="42" ry="40" fill="none"
             stroke="var(--line)" stroke-width="0.4" stroke-dasharray="2 2"/>
    {#each WARDS as w, i (w)}
      {@const p = starPos(i)}
      <g class="wc-star" class:lit={i < votes}
         style="--sc:{sealed ? outcomeColor : 'var(--harmos)'}">
        <circle cx={p.x} cy={p.y} r="6.5" class="wc-halo"/>
        <polygon points="{p.x},{p.y - 5} {p.x + 4.4},{p.y + 3.2} {p.x - 4.4},{p.y + 3.2}"
                 class="wc-tri"/>
        <text x={p.x} y={p.y > 50 ? p.y + 12 : p.y - 9}
              class="wc-name" text-anchor="middle">{w}</text>
      </g>
    {/each}
    <text x="50" y="47" class="wc-count" text-anchor="middle">{votes}/{WARDS.length}</text>
    <text x="50" y="56" class="wc-quorum" text-anchor="middle">
      {sealed ? (outcome ? outcome.toUpperCase() : "SEALED") : `QUORUM ${quorum}`}
    </text>
  </svg>
</div>

<style>
  .wc { width: 100%; display: flex; justify-content: center; }
  .wc-svg { width: min(340px, 86vw); height: auto; }
  .wc-halo { fill: none; stroke: var(--dim); stroke-width: 0.5; opacity: 0.5; transition: all 0.3s; }
  .wc-tri { fill: none; stroke: var(--dim); stroke-width: 1; opacity: 0.55; transition: all 0.3s; }
  .wc-star.lit .wc-halo { stroke: var(--sc); opacity: 1; animation: wc-glow 0.7s ease; }
  .wc-star.lit .wc-tri { stroke: var(--sc); fill: var(--sc); fill-opacity: 0.25; opacity: 1; }
  .wc-name { font-size: 4.4px; fill: var(--dim); letter-spacing: 0.6px; }
  .wc-count { font-size: 11px; fill: var(--ink); font-weight: 600; font-variant-numeric: tabular-nums; }
  .wc-quorum { font-size: 4.6px; fill: var(--dim); letter-spacing: 1.4px; }
  @keyframes wc-glow {
    0% { stroke-width: 0.5; } 50% { stroke-width: 2.2; } 100% { stroke-width: 0.9; }
  }
  @media (prefers-reduced-motion: reduce) {
    .wc-star.lit .wc-halo { animation: none; }
  }
</style>
