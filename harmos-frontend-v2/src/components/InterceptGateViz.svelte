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

  let motionPaused = $state(false);
  const apertureTicks = Array.from({ length: 32 }, (_, index) => index);
  const verdictTicks = Array.from({ length: 24 }, (_, index) => index);

  const gateState = $derived.by(() => {
    if (submitting) return { label: "SCANNING INSTRUCTION", tone: "proof" };
    const state = activeCard?.verdict?.state?.toUpperCase() || "";
    if (!state) return { label: "GATE ARMED · STANDBY", tone: "proof" };
    if (state.includes("DO_NOT_USE") || state.includes("REFUSE") || state.includes("HALT")) return { label: "HALTED · " + state, tone: "alert" };
    if (state.includes("CHECK") || state.includes("CAUTION") || state.includes("ABSTAIN")) return { label: "FLAGGED · " + state, tone: "amber" };
    return { label: "VERIFIED · " + state, tone: "intel" };
  });

  const flowPhase = $derived(submitting ? 1 : activeCard ? 2 : 0);
  const breakdown = $derived.by(() => {
    const counts = { clear: 0, caution: 0, halt: 0 };
    for (const row of historyRows) {
      const state = (row.verdict_state || "").toUpperCase();
      if (state.includes("DO_NOT_USE") || state.includes("REFUSE") || state.includes("HALT")) counts.halt += 1;
      else if (state.includes("CHECK") || state.includes("CAUTION") || state.includes("ABSTAIN")) counts.caution += 1;
      else counts.clear += 1;
    }
    const total = historyRows.length;
    const circumference = 2 * Math.PI * 34;
    if (total === 0) return { total, counts, C: circumference, clearLen: 0, cautionLen: 0, haltLen: 0, clearPct: 0, cautionPct: 0, haltPct: 0 };
    return {
      total,
      counts,
      C: circumference,
      clearLen: (counts.clear / total) * circumference,
      cautionLen: (counts.caution / total) * circumference,
      haltLen: (counts.halt / total) * circumference,
      clearPct: (counts.clear / total) * 100,
      cautionPct: (counts.caution / total) * 100,
      haltPct: (counts.halt / total) * 100,
    };
  });
  function toggleMotion(): void { motionPaused = !motionPaused; }
</script>

<section class="igv-grid" class:motion-paused={motionPaused} aria-label="Pre-settlement gate scanner and verdict telemetry">
  <article class="igv-card hud-panel holo-card proof glass-2 edge-hl">
    <span class="eh-t" aria-hidden="true"></span><span class="eh-b" aria-hidden="true"></span>
    <div class="igv-material" aria-hidden="true"></div>
    <header class="igv-head">
      <div class="igv-heading">
        <div class="micro">PRE-SETTLEMENT APERTURE · LIVE STATE TELEMETRY</div>
        <h2 class="hud-title font-display">INTERCEPTION CONDUIT</h2>
        <p>Instruction ingress, policy evaluation, and receipt release on one directional path.</p>
      </div>
      <div class="igv-actions">
        <span class="badge mono" class:badge-proof={gateState.tone === "proof"} class:badge-intel={gateState.tone === "intel"} class:badge-amber={gateState.tone === "amber" || gateState.tone === "alert"}>{gateState.label}</span>
        <button class="igv-motion mono" type="button" onclick={toggleMotion} aria-pressed={motionPaused}>{motionPaused ? "RESUME MOTION" : "PAUSE MOTION"}</button>
      </div>
    </header>

    <div class="igv-scanner" data-tone={gateState.tone} data-busy={submitting ? "1" : "0"}>
      <div class="igv-scanner-rail mono"><span>DIRECTIONAL INSTRUCTION PATH</span><span>FAIL-CLOSED POLICY CHAMBER</span></div>
      <svg viewBox="0 0 600 236" class="igv-svg" role="img" aria-labelledby="igv-title igv-desc">
        <title id="igv-title">Live pre-settlement interception scanner</title>
        <desc id="igv-desc">Instruction payload flows from ingress through the policy gate to the verdict receipt.</desc>
        <defs>
          <marker id="igv-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M 0 0 L 10 5 L 0 10 Z" fill="rgb(var(--pal-00e5ff))" /></marker>
          <radialGradient id="igv-core-fill"><stop offset="0" stop-color="rgb(var(--pal-00e5ff))" stop-opacity="0.22" /><stop offset="1" stop-color="rgb(var(--pal-00e5ff))" stop-opacity="0.01" /></radialGradient>
          <filter id="igv-glow" x="-80%" y="-80%" width="260%" height="260%"><feGaussianBlur stdDeviation="3" result="blur" /><feMerge><feMergeNode in="blur" /><feMergeNode in="SourceGraphic" /></feMerge></filter>
        </defs>

        <line x1="126" y1="106" x2="210" y2="106" class="igv-rail" marker-end="url(#igv-arrow)" />
        <line x1="390" y1="106" x2="474" y2="106" class="igv-rail" marker-end="url(#igv-arrow)" />
        <line x1="126" y1="106" x2="210" y2="106" class="igv-flow" />
        <line x1="390" y1="106" x2="474" y2="106" class="igv-flow" />

        <g class="igv-port">
          <path d="M 22 72 L 34 60 L 114 60 L 126 72 L 126 142 L 114 154 L 34 154 L 22 142 Z" class="igv-port-shell" />
          <text x="74" y="86" text-anchor="middle" class="igv-port-label">INGRESS PAYLOAD</text>
          <text x="74" y="114" text-anchor="middle" class="igv-port-value">{charPct}% LOAD</text>
          <text x="74" y="135" text-anchor="middle" class="igv-port-subtitle">INSTRUCTION INPUT</text>
          <rect x="38" y="160" width="72" height="20" rx="3" class="igv-meter-tray" />
          {#each [0, 1, 2, 3, 4] as bar}
            {@const bh = Math.max(2, Math.min(14, (charPct / 100) * 14))}
            <rect x={46 + bar * 12} y={177 - bh} width="7" height={bh} rx="1" class="igv-load-bar" style={"transition-delay: " + bar * 40 + "ms"} />
          {/each}
        </g>

        <g class="igv-gate">
          <circle cx="300" cy="106" r="82" fill="url(#igv-core-fill)" class="igv-aperture-field" />
          <g class="igv-aperture-dial">
            {#each apertureTicks as tick}
              <line x1="300" y1="17" x2="300" y2={tick % 4 === 0 ? 27 : 22} transform={"rotate(" + tick * 11.25 + " 300 106)"} class="igv-aperture-tick" />
            {/each}
          </g>
          <polygon points="252,42 348,42 382,106 348,170 252,170 218,106" class="igv-chamber-shell" />
          <polygon points="263,55 337,55 361,106 337,157 263,157 239,106" class="igv-chamber-inner" />
          <path d="M 240 64 L 282 82 L 282 130 L 240 148 Z" class="igv-shutter left" />
          <path d="M 360 64 L 318 82 L 318 130 L 360 148 Z" class="igv-shutter right" />
          <rect x="294" y="54" width="12" height="104" class="igv-beam" />
          <circle cx="300" cy="106" r="35" class="igv-gate-core" filter="url(#igv-glow)" />
          <text x="300" y="102" text-anchor="middle" class="igv-gate-label">POLICY GATE</text>
          <text x="300" y="116" text-anchor="middle" class="igv-gate-state">{submitting ? "EVALUATING" : "FAIL-CLOSED"}</text>

          <rect x="196" y="206" width="208" height="18" rx="4" class="igv-caption-pill" />
          <text x="300" y="218" text-anchor="middle" class="igv-gate-caption">PRE-SETTLEMENT INTERCEPTION CHAMBER</text>
        </g>

        <g class="igv-port receipt">
          <path d="M 474 72 L 486 60 L 566 60 L 578 72 L 578 142 L 566 154 L 486 154 L 474 142 Z" class="igv-port-shell" />
          <text x="526" y="86" text-anchor="middle" class="igv-port-label">VERDICT RECEIPT</text>
          <text x="526" y="114" text-anchor="middle" class="igv-port-value">{activeCard ? activeCard.verdict.state.toUpperCase() : "READY"}</text>
          <text x="526" y="135" text-anchor="middle" class="igv-port-subtitle">SETTLEMENT OUTPUT</text>
          <circle cx="526" cy="168" r="4" class="igv-receipt-light" />
        </g>

        {#if submitting}
          <circle cx="130" cy="106" r="4" class="igv-packet ingress" /><circle cx="394" cy="106" r="4" class="igv-packet egress" />
        {/if}
      </svg>
    </div>

    <ol class="igv-phase-list mono" aria-label="Instruction processing phase">
      <li class:active={flowPhase >= 0}><span>01</span><div><strong>RECEIVED</strong><small>Instruction enters the gateway</small></div></li>
      <li class:active={flowPhase >= 1}><span>02</span><div><strong>EVALUATED</strong><small>Policy checks execute before settlement</small></div></li>
      <li class:active={flowPhase >= 2}><span>03</span><div><strong>RESOLVED</strong><small>Verdict and receipt become available</small></div></li>
    </ol>
  </article>

  <article class="igv-card hud-panel glass-2 edge-hl igv-verdict-card">
    <span class="eh-t" aria-hidden="true"></span><span class="eh-b" aria-hidden="true"></span>
    <div class="igv-material secondary" aria-hidden="true"></div>
    <header class="igv-head">
      <div class="igv-heading">
        <div class="micro">LIVE HISTORY DISTRIBUTION · GET /v1/ask/history</div>
        <h2 class="hud-title font-display">VERDICT TELEMETRY</h2>
        <p>Approved, flagged, and halted outcomes from the live history record.</p>
      </div>
      <span class="badge badge-amber mono">REFUSALS: {refusalCount}</span>
    </header>

    <div class="igv-donut-row">
      <svg viewBox="0 0 120 120" class="igv-donut" role="img" aria-label="Live verdict distribution ring">
        <g class="igv-verdict-dial">
          {#each verdictTicks as tick}<line x1="60" y1="4" x2="60" y2="9" transform={"rotate(" + tick * 15 + " 60 60)"} class="igv-verdict-tick" />{/each}
        </g>
        <circle cx="60" cy="60" r="34" class="igv-donut-track" />
        {#if breakdown.total > 0}
          <circle cx="60" cy="60" r="34" class="igv-donut-segment clear" stroke-dasharray={breakdown.clearLen + " " + breakdown.C} transform="rotate(-90 60 60)" />
          <circle cx="60" cy="60" r="34" class="igv-donut-segment caution" stroke-dasharray={breakdown.cautionLen + " " + breakdown.C} stroke-dashoffset={-breakdown.clearLen} transform="rotate(-90 60 60)" />
          <circle cx="60" cy="60" r="34" class="igv-donut-segment halt" stroke-dasharray={breakdown.haltLen + " " + breakdown.C} stroke-dashoffset={-(breakdown.clearLen + breakdown.cautionLen)} transform="rotate(-90 60 60)" />
        {/if}
        <circle cx="60" cy="60" r="25" class="igv-donut-core" />
        <text x="60" y="59" text-anchor="middle" class="igv-donut-value">{breakdown.total}</text>
        <text x="60" y="72" text-anchor="middle" class="igv-donut-label">LOGGED VERDICTS</text>
      </svg>
      <div class="igv-total mono"><span>HISTORY RECORD</span><strong>{breakdown.total > 0 ? "LIVE DISTRIBUTION" : "AWAITING RECORDS"}</strong><small>Every segment is calculated from returned verdict states.</small></div>
    </div>

    <div class="igv-stack" aria-label="Verdict proportion bar">
      {#if breakdown.total > 0}
        <i class="clear" style={"width: " + breakdown.clearPct + "%"}></i><i class="caution" style={"width: " + breakdown.cautionPct + "%"}></i><i class="halt" style={"width: " + breakdown.haltPct + "%"}></i>
      {:else}<i class="empty" style="width: 100%"></i>{/if}
    </div>
    <div class="igv-legend mono">
      <div><i class="igv-dot clear"></i><span>APPROVED / SEALED</span><strong>{breakdown.counts.clear}</strong><small>{breakdown.total ? Math.round(breakdown.clearPct) : 0}%</small></div>
      <div><i class="igv-dot caution"></i><span>CHECK / ABSTAIN</span><strong>{breakdown.counts.caution}</strong><small>{breakdown.total ? Math.round(breakdown.cautionPct) : 0}%</small></div>
      <div><i class="igv-dot halt"></i><span>HALT / DO NOT USE</span><strong>{breakdown.counts.halt}</strong><small>{breakdown.total ? Math.round(breakdown.haltPct) : 0}%</small></div>
    </div>
  </article>
</section>

<style>
  .igv-grid { display: grid; grid-template-columns: minmax(0, 1.5fr) minmax(330px, 0.82fr); gap: 1rem; isolation: isolate; }
  .igv-card { position: relative; overflow: hidden; overflow: clip; padding: 1.2rem 1.3rem; display: flex; flex-direction: column; gap: 0.95rem; background-image: repeating-linear-gradient(0deg, transparent 0 3px, rgb(var(--pal-94a3b8) / 0.012) 3px 4px); transition: transform 180ms ease-out, border-color 180ms ease-out; min-width: 0; }
  .igv-card:hover { transform: translateY(-2px); border-color: rgb(var(--pal-4aeff7) / 0.36); }
  .igv-card > :not(.igv-material) { position: relative; z-index: 1; }
  .igv-material { position: absolute; inset: -25% -10% auto; height: 52%; pointer-events: none; background: radial-gradient(ellipse, rgb(var(--pal-00e5ff) / 0.08), transparent 68%); animation: igv-material-drift 7s ease-in-out infinite; }
  .igv-material.secondary { background: radial-gradient(ellipse, rgb(var(--pal-f59e0b) / 0.06), transparent 68%); animation-delay: -3.5s; }
  .igv-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-start; gap: 0.65rem; }
  .igv-heading { display: flex; flex-direction: column; gap: 0.28rem; min-width: 0; }
  .igv-heading p { margin: 0; color: var(--ink-dim); font-size: 0.78rem; line-height: 1.5; max-width: 62ch; }
  .igv-actions { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 0.45rem; }
  .igv-motion { min-height: 32px; padding: 0.38rem 0.58rem; color: var(--ink-dim); background: rgb(var(--pal-05070c) / 0.62); border: 1px solid rgb(var(--pal-223048)); border-radius: 5px; cursor: pointer; font-size: 0.6rem; letter-spacing: 0.07em; transition: color 160ms ease-out, border-color 160ms ease-out, transform 160ms ease-out; }
  .igv-motion:hover { color: var(--ink); border-color: rgb(var(--pal-4aeff7) / 0.6); }
  .igv-motion:active { transform: scale(0.97); }
  .igv-motion:focus-visible { outline: 2px solid rgb(var(--pal-00e5ff)); outline-offset: 3px; }
  .igv-scanner { overflow: hidden; border: 1px solid rgb(var(--pal-4aeff7) / 0.28); border-radius: 8px; background: rgb(var(--pal-05070c) / 0.86); transition: border-color 220ms ease-out; }
  .igv-scanner[data-tone="alert"] { border-color: rgb(var(--pal-ef4444) / 0.65); }
  .igv-scanner[data-tone="intel"] { border-color: rgb(var(--pal-3df08a) / 0.65); }
  .igv-scanner-rail { display: flex; justify-content: space-between; gap: 0.5rem; padding: 0.48rem 0.65rem; border-bottom: 1px solid rgb(var(--pal-223048)); color: var(--ink-faint); font-size: 0.56rem; letter-spacing: 0.08em; }
  .igv-svg { width: 100%; height: auto; display: block; }
  .igv-rail { stroke: rgb(var(--pal-223048)); stroke-width: 5; }
  .igv-flow { stroke: rgb(var(--pal-00e5ff) / 0.74); stroke-width: 1.6; stroke-dasharray: 5 7; animation: igv-packet-march 1.4s linear infinite; }
  .igv-port-shell { fill: rgb(var(--pal-080e16)); stroke: rgb(var(--pal-4aeff7) / 0.6); stroke-width: 1.2; }
  .igv-port.receipt .igv-port-shell { stroke: rgb(var(--pal-3df08a) / 0.6); }
  .igv-port-label { fill: rgb(var(--pal-4aeff7)); font-family: monospace; font-size: 7.4px; letter-spacing: 0.05em; }
  .receipt .igv-port-label { fill: rgb(var(--pal-3df08a)); }
  .igv-port-value { fill: rgb(var(--pal-e8ecf1)); font-family: monospace; font-size: 9px; font-weight: 800; }
  .igv-port-subtitle { fill: rgb(var(--pal-94a3b8)); font-family: monospace; font-size: 6.2px; }
  .igv-meter-tray { fill: rgb(var(--pal-080e16)); stroke: rgb(var(--pal-223048)); stroke-width: 0.9; }
  .igv-load-bar { fill: rgb(var(--pal-00e5ff) / 0.62); transition: height 240ms ease-out, y 240ms ease-out; }
  .igv-receipt-light { fill: rgb(var(--pal-3df08a)); filter: drop-shadow(0 0 5px rgb(var(--pal-3df08a))); animation: igv-light-pulse 2s ease-in-out infinite; }
  .igv-aperture-field { stroke: rgb(var(--pal-00e5ff) / 0.2); stroke-width: 1; }
  .igv-aperture-dial { transform-origin: 300px 106px; animation: igv-aperture-spin 24s linear infinite; }
  .igv-aperture-tick { stroke: rgb(var(--pal-00e5ff) / 0.5); stroke-width: 1.2; }
  .igv-chamber-shell { fill: rgb(var(--pal-080e16)); stroke: rgb(var(--pal-00e5ff)); stroke-width: 1.5; }
  .igv-chamber-inner { fill: rgb(var(--pal-00e5ff) / 0.04); stroke: rgb(var(--pal-4aeff7) / 0.35); stroke-dasharray: 3 4; }
  .igv-shutter { fill: rgb(var(--pal-00e5ff) / 0.1); stroke: rgb(var(--pal-4aeff7) / 0.35); }
  .igv-shutter.left { transform-origin: 282px 106px; animation: igv-shutter-left 4s ease-in-out infinite; }
  .igv-shutter.right { transform-origin: 318px 106px; animation: igv-shutter-right 4s ease-in-out infinite; }
  .igv-beam { fill: rgb(var(--pal-00e5ff) / 0.26); transform-box: fill-box; transform-origin: center; animation: igv-gate-scan 2.4s ease-in-out infinite; filter: drop-shadow(0 0 7px rgb(var(--pal-00e5ff))); }
  .igv-scanner[data-busy="1"] .igv-beam { animation-duration: 0.7s; }
  .igv-scanner[data-busy="1"] .igv-aperture-dial { animation-duration: 5s; }
  .igv-gate-core { fill: rgb(var(--pal-05070c)); stroke: rgb(var(--pal-4aeff7) / 0.65); stroke-width: 1.2; }
  .igv-gate-label { fill: rgb(var(--pal-e8ecf1)); font-family: monospace; font-size: 7.4px; font-weight: 800; letter-spacing: 0.04em; }
  .igv-gate-state { fill: rgb(var(--pal-3df08a)); font-family: monospace; font-size: 6.4px; }
  .igv-caption-pill { fill: rgb(var(--pal-080e16)); stroke: rgb(var(--pal-223048)); stroke-width: 0.9; }
  .igv-gate-caption { fill: rgb(var(--pal-94a3b8)); font-family: monospace; font-size: 6px; letter-spacing: 0.08em; }
  .igv-packet { fill: rgb(var(--pal-ffffff)); filter: drop-shadow(0 0 6px rgb(var(--pal-00e5ff))); }
  .igv-packet.ingress { animation: igv-packet-ingress 1.5s ease-in-out infinite; }
  .igv-packet.egress { animation: igv-packet-egress 1.5s ease-in-out infinite; animation-delay: -0.75s; }
  .igv-phase-list { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); border-block: 1px solid rgb(var(--pal-223048)); }
  .igv-phase-list li { position: relative; display: grid; grid-template-columns: 26px 1fr; gap: 0.45rem; padding: 0.65rem; opacity: 0.42; border-right: 1px solid rgb(var(--pal-223048)); transition: opacity 220ms ease-out, background-color 220ms ease-out; }
  .igv-phase-list li:last-child { border-right: 0; }
  .igv-phase-list li.active { opacity: 1; background: rgb(var(--pal-00e5ff) / 0.025); }
  .igv-phase-list li > span { color: rgb(var(--pal-00e5ff)); font-size: 0.62rem; }
  .igv-phase-list strong { display: block; font-size: 0.63rem; letter-spacing: 0.07em; }
  .igv-phase-list small { display: block; margin-top: 0.2rem; color: var(--ink-faint); font-size: 0.56rem; line-height: 1.45; }
  .igv-donut-row { display: grid; grid-template-columns: 132px minmax(0, 1fr); align-items: center; gap: 0.8rem; }
  .igv-donut { width: 128px; height: 128px; }
  .igv-verdict-dial { transform-origin: 60px 60px; animation: igv-aperture-spin 32s linear infinite reverse; }
  .igv-verdict-tick { stroke: rgb(var(--pal-94a3b8) / 0.38); }
  .igv-donut-track { fill: none; stroke: rgb(var(--pal-223048)); stroke-width: 8; }
  .igv-donut-segment { fill: none; stroke-width: 8; transition: stroke-dasharray 500ms ease-out, stroke-dashoffset 500ms ease-out; }
  .igv-donut-segment.clear { stroke: rgb(var(--pal-3df08a)); }
  .igv-donut-segment.caution { stroke: rgb(var(--pal-f59e0b)); }
  .igv-donut-segment.halt { stroke: rgb(var(--pal-ef4444)); }
  .igv-donut-core { fill: rgb(var(--pal-05070c)); stroke: rgb(var(--pal-223048)); }
  .igv-donut-value { fill: rgb(var(--pal-e8ecf1)); font-family: monospace; font-size: 19px; font-weight: 800; }
  .igv-donut-label { fill: rgb(var(--pal-94a3b8)); font-family: monospace; font-size: 5.5px; }
  .igv-total { display: flex; flex-direction: column; gap: 0.35rem; min-width: 0; }
  .igv-total > span { color: var(--ink-faint); font-size: 0.55rem; letter-spacing: 0.08em; }
  .igv-total strong { color: var(--ink); font-size: 0.72rem; }
  .igv-total small { color: var(--ink-dim); font-size: 0.61rem; line-height: 1.55; }
  .igv-stack { display: flex; height: 8px; overflow: hidden; background: rgb(var(--pal-05070c)); border: 1px solid rgb(var(--pal-223048)); }
  .igv-stack i { display: block; height: 100%; transition: width 500ms ease-out; }
  .igv-stack i.clear { background: rgb(var(--pal-3df08a)); }
  .igv-stack i.caution { background: rgb(var(--pal-f59e0b)); }
  .igv-stack i.halt { background: rgb(var(--pal-ef4444)); }
  .igv-stack i.empty { background: rgb(var(--pal-223048)); }
  .igv-legend { display: flex; flex-direction: column; font-size: 0.66rem; color: var(--ink-dim); }
  .igv-legend > div { display: grid; grid-template-columns: 10px minmax(0, 1fr) auto 34px; align-items: center; gap: 0.5rem; min-height: 39px; border-bottom: 1px solid rgb(var(--pal-223048)); }
  .igv-legend strong { color: var(--ink); }
  .igv-legend small { text-align: right; color: var(--ink-faint); }
  .igv-dot { width: 7px; height: 7px; border-radius: 50%; }
  .igv-dot.clear { background: rgb(var(--pal-3df08a)); box-shadow: 0 0 7px rgb(var(--pal-3df08a) / 0.55); }
  .igv-dot.caution { background: rgb(var(--pal-f59e0b)); }
  .igv-dot.halt { background: rgb(var(--pal-ef4444)); }
  .motion-paused *, .motion-paused *::before, .motion-paused *::after { animation-play-state: paused !important; }
  @keyframes igv-packet-march { to { stroke-dashoffset: -24; } }
  @keyframes igv-aperture-spin { to { transform: rotate(360deg); } }
  @keyframes igv-gate-scan { 0%, 100% { transform: scaleY(0.15); opacity: 0.3; } 50% { transform: scaleY(1); opacity: 0.95; } }
  @keyframes igv-shutter-left { 0%, 100% { transform: translateX(0); opacity: 0.6; } 50% { transform: translateX(-5px); opacity: 1; } }
  @keyframes igv-shutter-right { 0%, 100% { transform: translateX(0); opacity: 0.6; } 50% { transform: translateX(5px); opacity: 1; } }
  @keyframes igv-packet-ingress { 0% { transform: translateX(0); opacity: 0; } 15%, 80% { opacity: 1; } 100% { transform: translateX(72px); opacity: 0; } }
  @keyframes igv-packet-egress { 0% { transform: translateX(0); opacity: 0; } 15%, 80% { opacity: 1; } 100% { transform: translateX(72px); opacity: 0; } }
  @keyframes igv-light-pulse { 0%, 100% { opacity: 0.5; } 50% { opacity: 1; } }
  @keyframes igv-material-drift { 0%, 100% { transform: translateX(-3%) scale(0.95); opacity: 0.55; } 50% { transform: translateX(3%) scale(1.06); opacity: 1; } }
  @media (max-width: 1080px) { .igv-grid { grid-template-columns: 1fr; } }
  @media (max-width: 680px) { .igv-card { padding: 1rem; } .igv-phase-list { grid-template-columns: 1fr; } .igv-phase-list li { border-right: 0; border-bottom: 1px solid rgb(var(--pal-223048)); } .igv-donut-row { grid-template-columns: 120px minmax(0, 1fr); } .igv-scanner-rail { flex-direction: column; } .igv-motion { min-height: 44px; } .igv-heading p { font-size: 0.875rem; } }
  @media (prefers-reduced-motion: reduce) { .igv-grid *, .igv-grid *::before, .igv-grid *::after { animation: none !important; transition-duration: 0.01ms !important; } .igv-card:hover { transform: none; } }
</style>
