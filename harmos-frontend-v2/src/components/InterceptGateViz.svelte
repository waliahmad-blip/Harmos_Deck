<script lang="ts">
  import type { AskCard, AskHistoryRow } from "../lib/ask.api";

  let {
    submitting = false,
    activeCard = null,
    historyRows = [],
    charPct = 0,
    refusalCount = 0,
  }: {
    submitting?: boolean;
    activeCard?: AskCard | null;
    historyRows?: AskHistoryRow[];
    charPct?: number;
    refusalCount?: number;
  } = $props();

  const gateState = $derived.by(() => {
    if (submitting) return { label: "SCANNING INSTRUCTION", tone: "proof" };
    const st = activeCard?.verdict?.state?.toUpperCase() || "";
    if (!st) return { label: "GATE ARMED · STANDBY", tone: "proof" };
    if (st.includes("DO_NOT_USE") || st.includes("REFUSE") || st.includes("HALT")) {
      return { label: `HALTED · ${st}`, tone: "alert" };
    }
    if (st.includes("CHECK") || st.includes("CAUTION") || st.includes("ABSTAIN")) {
      return { label: `FLAGGED · ${st}`, tone: "amber" };
    }
    return { label: `VERIFIED · ${st}`, tone: "intel" };
  });

  const breakdown = $derived.by(() => {
    const counts = { clear: 0, caution: 0, halt: 0 };
    for (const r of historyRows) {
      const s = (r.verdict_state || "").toUpperCase();
      if (s.includes("DO_NOT_USE") || s.includes("REFUSE") || s.includes("HALT")) counts.halt += 1;
      else if (s.includes("CHECK") || s.includes("CAUTION") || s.includes("ABSTAIN")) counts.caution += 1;
      else counts.clear += 1;
    }
    const total = historyRows.length;
    const C = 2 * Math.PI * 30;
    if (total === 0) {
      return { total, counts, C, clearLen: 0, cautionLen: 0, haltLen: 0 };
    }
    return {
      total,
      counts,
      C,
      clearLen: (counts.clear / total) * C,
      cautionLen: (counts.caution / total) * C,
      haltLen: (counts.halt / total) * C,
    };
  });
</script>

<section class="igv-grid" aria-label="Pre-settlement gate scanner and verdict telemetry">
  <article class="igv-card hud-panel holo-card proof glass-2 edge-hl">
    <span class="eh-t" aria-hidden="true"></span>
    <span class="eh-b" aria-hidden="true"></span>

    <header class="igv-head">
      <div>
        <div class="micro">PRE-SETTLEMENT APERTURE · LIVE STATE TELEMETRY</div>
        <h2 class="hud-title font-display">INTERCEPTION CONDUIT</h2>
      </div>
      <span
        class="badge mono"
        class:badge-proof={gateState.tone === "proof"}
        class:badge-intel={gateState.tone === "intel"}
        class:badge-amber={gateState.tone === "amber" || gateState.tone === "alert"}
      >
        {gateState.label}
      </span>
    </header>

    <div class="igv-scanner glass" data-tone={gateState.tone} data-busy={submitting ? "1" : "0"}>
      <svg viewBox="0 0 460 116" class="igv-svg" role="img" aria-label="Live pre-settlement interception scanner">
        <line x1="20" y1="58" x2="440" y2="58" stroke="rgb(var(--pal-223048))" stroke-width="2" />
        <line x1="20" y1="58" x2="440" y2="58" stroke="rgb(var(--pal-00e5ff) / 0.65)" stroke-width="2" stroke-dasharray="6 6" class="igv-flow" />

        <!-- Left ingress port -->
        <rect x="18" y="34" width="92" height="48" rx="6" fill="rgb(var(--pal-05070c))" stroke="rgb(var(--pal-4aeff7) / 0.65)" stroke-width="1.3" />
        <text x="64" y="54" text-anchor="middle" fill="rgb(var(--pal-4aeff7))" font-size="8.5" font-family="monospace">INGRESS</text>
        <text x="64" y="69" text-anchor="middle" fill="rgb(var(--pal-e8ecf1))" font-size="9" font-weight="700" font-family="monospace">{charPct}% LOAD</text>

        <!-- Center interception gate chamber -->
        <polygon points="184,18 276,18 292,58 276,98 184,98 168,58" fill="rgb(var(--pal-080e16))" stroke="rgb(var(--pal-00e5ff))" stroke-width="1.6" />
        <rect x="190" y="24" width="80" height="68" fill="rgb(var(--pal-00e5ff) / 0.12)" class="igv-beam" />
        <text x="230" y="53" text-anchor="middle" fill="rgb(var(--pal-e8ecf1))" font-size="9.5" font-weight="800" font-family="monospace">POLICY GATE</text>
        <text x="230" y="69" text-anchor="middle" fill="rgb(var(--pal-3df08a))" font-size="8" font-family="monospace">{submitting ? "EVALUATING" : "FAIL-CLOSED"}</text>

        <!-- Right settlement release port -->
        <rect x="350" y="34" width="92" height="48" rx="6" fill="rgb(var(--pal-05070c))" stroke="rgb(var(--pal-3df08a) / 0.65)" stroke-width="1.3" />
        <text x="396" y="54" text-anchor="middle" fill="rgb(var(--pal-3df08a))" font-size="8.5" font-family="monospace">RECEIPT</text>
        <text x="396" y="69" text-anchor="middle" fill="rgb(var(--pal-e8ecf1))" font-size="9" font-weight="700" font-family="monospace">
          {activeCard ? activeCard.verdict.state.toUpperCase() : "READY"}
        </text>
      </svg>
    </div>
  </article>

  <article class="igv-card hud-panel glass-2 edge-hl">
    <span class="eh-t" aria-hidden="true"></span>
    <span class="eh-b" aria-hidden="true"></span>

    <header class="igv-head">
      <div>
        <div class="micro">LIVE HISTORY DISTRIBUTION · GET /v1/ask/history</div>
        <h2 class="hud-title font-display">VERDICT TELEMETRY</h2>
      </div>
      <span class="badge badge-amber mono">REFUSALS: {refusalCount}</span>
    </header>

    <div class="igv-donut-row">
      <svg viewBox="0 0 88 88" class="igv-donut" role="img" aria-label="Live verdict distribution ring">
        <circle cx="44" cy="44" r="30" fill="none" stroke="rgb(var(--pal-223048))" stroke-width="8" />
        {#if breakdown.total > 0}
          <circle
            cx="44"
            cy="44"
            r="30"
            fill="none"
            stroke="rgb(var(--pal-3df08a))"
            stroke-width="8"
            stroke-dasharray={`${breakdown.clearLen} ${breakdown.C}`}
            transform="rotate(-90 44 44)"
          />
          <circle
            cx="44"
            cy="44"
            r="30"
            fill="none"
            stroke="rgb(var(--pal-f59e0b))"
            stroke-width="8"
            stroke-dasharray={`${breakdown.cautionLen} ${breakdown.C}`}
            stroke-dashoffset={-breakdown.clearLen}
            transform="rotate(-90 44 44)"
          />
          <circle
            cx="44"
            cy="44"
            r="30"
            fill="none"
            stroke="rgb(var(--pal-ef4444))"
            stroke-width="8"
            stroke-dasharray={`${breakdown.haltLen} ${breakdown.C}`}
            stroke-dashoffset={-(breakdown.clearLen + breakdown.cautionLen)}
            transform="rotate(-90 44 44)"
          />
        {/if}
        <text x="44" y="43" text-anchor="middle" fill="rgb(var(--pal-e8ecf1))" font-size="14" font-weight="800" font-family="monospace">{breakdown.total}</text>
        <text x="44" y="55" text-anchor="middle" fill="rgb(var(--pal-94a3b8))" font-size="6.8" font-family="monospace">LOGGED</text>
      </svg>

      <div class="igv-legend mono">
        <div><i class="igv-dot clear"></i><span>APPROVED / SEALED</span><strong>{breakdown.counts.clear}</strong></div>
        <div><i class="igv-dot caution"></i><span>CHECK / ABSTAIN</span><strong>{breakdown.counts.caution}</strong></div>
        <div><i class="igv-dot halt"></i><span>HALT / DO NOT USE</span><strong>{breakdown.counts.halt}</strong></div>
      </div>
    </div>
  </article>
</section>

<style>
  .igv-grid {
    display: grid;
    grid-template-columns: minmax(0, 1.45fr) minmax(0, 1fr);
    gap: 1rem;
  }
  .igv-card {
    padding: 1.1rem 1.25rem;
    display: flex;
    flex-direction: column;
    gap: 0.75rem;
  }
  .igv-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: flex-start;
    gap: 0.55rem;
  }
  .igv-scanner {
    padding: 0.45rem;
    border-radius: 8px;
    border: 1px solid rgb(var(--pal-4aeff7) / 0.3);
    background: rgb(var(--pal-05070c) / 0.85);
  }
  .igv-scanner[data-tone="alert"] {
    border-color: rgb(var(--pal-ef4444) / 0.65);
  }
  .igv-scanner[data-tone="intel"] {
    border-color: rgb(var(--pal-3df08a) / 0.65);
  }
  .igv-svg {
    width: 100%;
    height: auto;
    display: block;
  }
  .igv-flow {
    animation: hv-packet-march 1.6s linear infinite;
  }
  .igv-beam {
    transform-box: fill-box;
    transform-origin: center;
    animation: hv-gate-scan 2.8s ease-in-out infinite;
  }
  .igv-scanner[data-busy="1"] .igv-beam {
    animation-duration: 0.75s;
  }
  .igv-donut-row {
    display: flex;
    align-items: center;
    gap: 1.1rem;
  }
  .igv-donut {
    width: 88px;
    height: 88px;
    flex-shrink: 0;
  }
  .igv-legend {
    flex: 1;
    display: flex;
    flex-direction: column;
    gap: 0.45rem;
    font-size: 0.72rem;
    color: var(--ink-dim);
  }
  .igv-legend div {
    display: grid;
    grid-template-columns: 10px 1fr auto;
    align-items: center;
    gap: 0.5rem;
  }
  .igv-legend strong { color: var(--ink); }
  .igv-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
  }
  .igv-dot.clear { background: rgb(var(--pal-3df08a)); }
  .igv-dot.caution { background: rgb(var(--pal-f59e0b)); }
  .igv-dot.halt { background: rgb(var(--pal-ef4444)); }
  @keyframes hv-gate-scan {
    0%, 100% { transform: scaleY(0.18); opacity: 0.35; }
    50% { transform: scaleY(1); opacity: 0.9; }
  }
  @media (max-width: 980px) {
    .igv-grid { grid-template-columns: 1fr; }
  }
  @media (prefers-reduced-motion: reduce) {
    .igv-flow, .igv-beam { animation: none !important; }
  }
</style>
