<script lang="ts">
  import type { AuthorityStateResponse } from "../lib/api";
  import { SECTOR_PROFILES } from "../lib/consoleRoutes";
  import { consoleState } from "../lib/suiteState.svelte";

  let {
    authority = null,
    policy = null,
  }: {
    authority?: AuthorityStateResponse | null;
    policy?: Record<string, unknown> | null;
  } = $props();

  let motionPaused = $state(false);
  const unlocked = $derived(authority?.status === "AVAILABLE");
  const activeSector = $derived(SECTOR_PROFILES.find((sector) => sector.id === consoleState.sector) ?? SECTOR_PROFILES[0]);
  const policyKeyCount = $derived(policy ? Object.keys(policy).length : 0);
  const vaultTicks = Array.from({ length: 64 }, (_, index) => index);
  const custodyPath = $derived.by(() => [
    { label: "AUTHORITY GATE", value: authority?.status || "LOCKED", active: unlocked },
    { label: "POLICY RECORD", value: policyKeyCount > 0 ? policyKeyCount + " LIVE FIELDS" : "PENDING", active: policyKeyCount > 0 },
    { label: "CUSTODY BACKEND", value: authority?.custody_backend || "LOCKED", active: Boolean(authority?.custody_backend) },
    { label: "ENFORCEMENT MODE", value: authority?.enforcement_mode || "BEARER REQUIRED", active: Boolean(authority?.enforcement_mode) },
  ]);
  function toggleMotion(): void { motionPaused = !motionPaused; }
</script>

<section class="mvv-card hud-panel holo-card glass-2 edge-hl" class:proof={unlocked} class:amber={!unlocked} class:motion-paused={motionPaused} aria-label="Institutional custody vault visualization">
  <span class="eh-t" aria-hidden="true"></span><span class="eh-b" aria-hidden="true"></span>
  <div class="mvv-material" aria-hidden="true"></div>
  <header class="mvv-head">
    <div class="mvv-heading">
      <div class="micro">ACTIVE CUSTODY & GOVERNANCE TOPOLOGY</div>
      <h2 class="hud-title font-display">{activeSector.label.toUpperCase()}</h2>
      <p class="mvv-scope">{activeSector.scope}</p>
    </div>
    <div class="mvv-actions">
      <span class="badge mono" class:badge-intel={unlocked} class:badge-amber={!unlocked}>{unlocked ? "AUTHORITY LIVE" : "FAIL-CLOSED CUSTODY"}</span>
      <button class="mvv-motion mono" type="button" onclick={toggleMotion} aria-pressed={motionPaused}>{motionPaused ? "RESUME MOTION" : "PAUSE MOTION"}</button>
    </div>
  </header>

  <div class="mvv-layout">
    <div class="mvv-vault">
      <svg viewBox="0 0 260 282" class="mvv-svg" role="img" aria-labelledby="mvv-vault-title mvv-vault-desc">
        <title id="mvv-vault-title">Institutional custody posture</title>
        <desc id="mvv-vault-desc">A mechanical vault display showing whether live authority is unlocked or sealed.</desc>
        <defs>
          <radialGradient id="mvv-core-gradient"><stop offset="0" stop-color={unlocked ? "rgb(var(--pal-3df08a))" : "rgb(var(--pal-f59e0b))"} stop-opacity="0.2" /><stop offset="1" stop-color="rgb(var(--pal-05070c))" stop-opacity="0" /></radialGradient>
          <filter id="mvv-core-glow" x="-100%" y="-100%" width="300%" height="300%"><feGaussianBlur stdDeviation="3" result="blur" /><feMerge><feMergeNode in="blur" /><feMergeNode in="SourceGraphic" /></feMerge></filter>
        </defs>
        <circle cx="130" cy="124" r="112" fill="url(#mvv-core-gradient)" class="mvv-field" />
        <circle cx="130" cy="124" r="104" class="mvv-orbit outer" />
        <circle cx="130" cy="124" r="90" class="mvv-orbit" />
        <g class="mvv-tick-dial">
          {#each vaultTicks as tick}
            <line x1="130" y1="14" x2="130" y2={tick % 8 === 0 ? 25 : tick % 4 === 0 ? 21 : 18} transform={"rotate(" + tick * 5.625 + " 130 124)"} class="mvv-tick" class:major={tick % 8 === 0} />
          {/each}
        </g>
        <g class="mvv-ring-cw">
          <circle cx="130" cy="124" r="76" class="mvv-ring outer" />
          <path d="M 130 48 A 76 76 0 0 1 196 86" class="mvv-arc-highlight" />
          <path d="M 130 200 A 76 76 0 0 1 64 162" class="mvv-arc-highlight" />
        </g>
        <g class="mvv-ring-ccw">
          <circle cx="130" cy="124" r="59" class="mvv-ring inner" />
          <circle cx="130" cy="65" r="4" class="mvv-orbit-satellite" />
          <circle cx="130" cy="183" r="4" class="mvv-orbit-satellite" />
        </g>
        <polygon points="130,64 182,94 182,154 130,184 78,154 78,94" class="mvv-core-hex" />
        <polygon points="130,76 171,100 171,148 130,172 89,148 89,100" class="mvv-core-hex inner" />
        <circle cx="130" cy="124" r="35" class="mvv-lock-core" filter="url(#mvv-core-glow)" />
        <path d="M 118 118 L 118 111 C 118 95 142 95 142 111 L 142 118" class="mvv-lock-shackle" />
        <rect x="111" y="117" width="38" height="31" rx="4" class="mvv-lock-body" />
        <circle cx="130" cy="130" r="3.6" class="mvv-lock-keyhole" />
        <line x1="130" y1="133" x2="130" y2="140" class="mvv-lock-keyhole" />

        <rect x="58" y="244" width="144" height="30" rx="5" class="mvv-plate" />
        <text x="130" y="257" text-anchor="middle" class="mvv-vault-state">{unlocked ? "UNLOCKED" : "SEALED"}</text>
        <text x="130" y="269" text-anchor="middle" class="mvv-vault-substate">{unlocked ? "AUTHORITY LIVE" : "FAIL-CLOSED"}</text>
      </svg>
      <div class="mvv-vault-caption mono"><span class:up={unlocked}></span><strong>{unlocked ? "CUSTODY CHANNEL AUTHENTICATED" : "CUSTODY CHANNEL AWAITING AUTHORITY"}</strong></div>
    </div>

    <div class="mvv-info">
      <div class="mvv-readout mono"><span>VAULT INSTRUMENT</span><strong>CONCENTRIC CUSTODY POSTURE</strong><small>Live authority, policy, custody, and enforcement state.</small></div>
      <div class="mvv-stats mono">
        <div class="mvv-stat"><span>AUTHORITY GATE</span><strong class:text-intel={unlocked} class:text-amber={!unlocked}>{authority?.status || "FAIL-CLOSED (401)"}</strong><i></i></div>
        <div class="mvv-stat"><span>ENFORCEMENT MODE</span><strong>{authority?.enforcement_mode || "BEARER REQUIRED"}</strong><i></i></div>
        <div class="mvv-stat"><span>CUSTODY BACKEND</span><strong>{authority?.custody_backend || "LOCKED"}</strong><i></i></div>
        <div class="mvv-stat"><span>POLICY FIELDS</span><strong class="text-proof">{policyKeyCount > 0 ? policyKeyCount + " LIVE FIELDS" : "PENDING"}</strong><i></i></div>
      </div>
    </div>
  </div>

  <div class="mvv-path-wrap">
    <div class="mvv-path-rail mono"><span>LIVE GOVERNANCE PATH</span><span>AUTHORITY -> POLICY -> CUSTODY -> ENFORCEMENT</span></div>
    <svg viewBox="0 0 800 124" class="mvv-path-svg" role="img" aria-label="Directional live governance path">
      <defs><marker id="mvv-path-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M 0 0 L 10 5 L 0 10 Z" fill="rgb(var(--pal-00e5ff))" /></marker></defs>
      {#each custodyPath as node, index}
        {@const cx = 100 + index * 200}
        {#if index < custodyPath.length - 1}
          <line x1={cx + 34} y1="42" x2={cx + 162} y2="42" class="mvv-path-link" class:active={node.active} marker-end="url(#mvv-path-arrow)" />
        {/if}
        <g transform={"translate(" + cx + " 42)"} class="mvv-path-node" class:active={node.active}>
          <circle r="27" class="mvv-path-shell" /><circle r="21" class="mvv-path-inner" /><circle cy="-10" r="2.6" class="mvv-path-light" />
          <text y="6" text-anchor="middle" class="mvv-path-index">{String(index + 1).padStart(2, "0")}</text>
          <text y="46" text-anchor="middle" class="mvv-path-label">{node.label}</text>
          <text y="61" text-anchor="middle" class="mvv-path-value">{node.value}</text>
        </g>
      {/each}
    </svg>
    <svg viewBox="0 0 320 440" class="mvv-path-svg mobile" role="img" aria-label="Vertical live governance path">
      <defs><marker id="mvv-mobile-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M 0 0 L 10 5 L 0 10 Z" fill="rgb(var(--pal-00e5ff))" /></marker></defs>
      {#each custodyPath as node, index}
        {@const cy = 54 + index * 110}
        {#if index < custodyPath.length - 1}
          <line x1="58" y1={cy + 31} x2="58" y2={cy + 75} class="mvv-path-link" class:active={node.active} marker-end="url(#mvv-mobile-arrow)" />
        {/if}
        <g transform={"translate(58 " + cy + ")"} class="mvv-path-node" class:active={node.active}>
          <circle r="25" class="mvv-path-shell" /><circle r="19" class="mvv-path-inner" /><circle cy="-9" r="2.4" class="mvv-path-light" />
          <text y="5" text-anchor="middle" class="mvv-path-index">{String(index + 1).padStart(2, "0")}</text>
          <text x="38" y="-3" text-anchor="start" class="mvv-path-label">{node.label}</text>
          <text x="38" y="13" text-anchor="start" class="mvv-path-value">{node.value}</text>
        </g>
      {/each}
    </svg>
  </div>
</section>

<style>
  .mvv-card { position: relative; overflow: hidden; overflow: clip; padding: 1.2rem 1.3rem; display: flex; flex-direction: column; gap: 1rem; background-image: repeating-linear-gradient(0deg, transparent 0 3px, rgb(var(--pal-94a3b8) / 0.012) 3px 4px); isolation: isolate; }
  .mvv-card > :not(.mvv-material) { position: relative; z-index: 1; }
  .mvv-material { position: absolute; width: 55%; height: 80%; left: -15%; top: -20%; pointer-events: none; background: radial-gradient(ellipse, rgb(var(--pal-f59e0b) / 0.07), transparent 68%); animation: mvv-material-breathe 8s ease-in-out infinite; }
  .mvv-card.proof .mvv-material { background: radial-gradient(ellipse, rgb(var(--pal-3df08a) / 0.065), transparent 68%); }
  .mvv-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-start; gap: 0.7rem; }
  .mvv-heading { display: flex; flex-direction: column; gap: 0.28rem; min-width: 0; }
  .mvv-scope { margin: 0; color: var(--ink-dim); font-size: 0.82rem; line-height: 1.55; max-width: 70ch; }
  .mvv-actions { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 0.45rem; }
  .mvv-motion { min-height: 32px; padding: 0.38rem 0.58rem; color: var(--ink-dim); background: rgb(var(--pal-05070c) / 0.62); border: 1px solid rgb(var(--pal-223048)); border-radius: 5px; cursor: pointer; font-size: 0.6rem; letter-spacing: 0.07em; transition: color 160ms ease-out, border-color 160ms ease-out, transform 160ms ease-out; }
  .mvv-motion:hover { color: var(--ink); border-color: rgb(var(--pal-4aeff7) / 0.6); }
  .mvv-motion:active { transform: scale(0.97); }
  .mvv-motion:focus-visible { outline: 2px solid rgb(var(--pal-00e5ff)); outline-offset: 3px; }
  .mvv-layout { display: grid; grid-template-columns: 280px minmax(0, 1fr); gap: 1.35rem; align-items: center; }
  .mvv-vault { display: flex; flex-direction: column; align-items: center; gap: 0.45rem; }
  .mvv-svg { width: 252px; max-width: 100%; height: auto; display: block; }
  .mvv-field { stroke: rgb(var(--pal-223048)); }
  .mvv-orbit { fill: none; stroke: rgb(var(--pal-223048)); stroke-width: 1; stroke-dasharray: 2 5; }
  .mvv-orbit.outer { stroke: rgb(var(--pal-4aeff7) / 0.25); stroke-dasharray: 1 7; }
  .mvv-tick-dial { transform-origin: 130px 124px; animation: mvv-rotate 48s linear infinite; }
  .mvv-tick { stroke: rgb(var(--pal-f59e0b) / 0.38); stroke-width: 1; }
  .mvv-card.proof .mvv-tick { stroke: rgb(var(--pal-3df08a) / 0.38); }
  .mvv-tick.major { stroke-width: 1.6; opacity: 1; }
  .mvv-ring-cw, .mvv-ring-ccw { transform-origin: 130px 124px; }
  .mvv-ring-cw { animation: mvv-rotate 18s linear infinite; }
  .mvv-ring-ccw { animation: mvv-rotate-reverse 12s linear infinite; }
  .mvv-ring { fill: none; stroke: rgb(var(--pal-f59e0b) / 0.72); }
  .mvv-card.proof .mvv-ring { stroke: rgb(var(--pal-3df08a) / 0.72); }
  .mvv-ring.outer { stroke-width: 2.4; stroke-dasharray: 34 13 8 13; }
  .mvv-ring.inner { stroke: rgb(var(--pal-00e5ff) / 0.66); stroke-width: 1.8; stroke-dasharray: 16 9; }
  .mvv-arc-highlight { fill: none; stroke: rgb(var(--pal-4aeff7)); stroke-width: 3; stroke-linecap: round; filter: drop-shadow(0 0 4px rgb(var(--pal-00e5ff))); }
  .mvv-orbit-satellite { fill: rgb(var(--pal-00e5ff)); filter: drop-shadow(0 0 5px rgb(var(--pal-00e5ff))); }
  .mvv-core-hex { fill: rgb(var(--pal-080e16) / 0.76); stroke: rgb(var(--pal-f59e0b) / 0.52); stroke-width: 1.2; }
  .mvv-card.proof .mvv-core-hex { stroke: rgb(var(--pal-3df08a) / 0.52); }
  .mvv-core-hex.inner { fill: rgb(var(--pal-00e5ff) / 0.025); stroke: rgb(var(--pal-4aeff7) / 0.3); stroke-dasharray: 3 4; }
  .mvv-lock-core { fill: rgb(var(--pal-05070c)); stroke: rgb(var(--pal-f59e0b)); stroke-width: 1.4; }
  .mvv-card.proof .mvv-lock-core { stroke: rgb(var(--pal-3df08a)); }
  .mvv-lock-shackle, .mvv-lock-body { fill: none; stroke: rgb(var(--pal-f59e0b)); stroke-width: 2.8; }
  .mvv-card.proof .mvv-lock-shackle, .mvv-card.proof .mvv-lock-body { stroke: rgb(var(--pal-3df08a)); }
  .mvv-lock-body { fill: rgb(var(--pal-f59e0b) / 0.1); }
  .mvv-card.proof .mvv-lock-body { fill: rgb(var(--pal-3df08a) / 0.1); }
  .mvv-lock-keyhole { stroke: rgb(var(--pal-e8ecf1)); fill: rgb(var(--pal-e8ecf1)); stroke-width: 1.8; }
  .mvv-plate { fill: rgb(var(--pal-05070c) / 0.94); stroke: rgb(var(--pal-223048)); stroke-width: 1.1; }
  .mvv-vault-state { fill: rgb(var(--pal-e8ecf1)); font-family: monospace; font-size: 9px; font-weight: 800; letter-spacing: 0.1em; }
  .mvv-vault-substate { fill: rgb(var(--pal-f59e0b)); font-family: monospace; font-size: 6.4px; letter-spacing: 0.07em; }
  .mvv-card.proof .mvv-vault-substate { fill: rgb(var(--pal-3df08a)); }
  .mvv-vault-caption { display: flex; align-items: center; gap: 0.45rem; color: var(--ink-dim); font-size: 0.56rem; text-align: center; }
  .mvv-vault-caption > span { flex: 0 0 auto; width: 7px; height: 7px; border-radius: 50%; background: rgb(var(--pal-f59e0b)); }
  .mvv-vault-caption > span.up { background: rgb(var(--pal-3df08a)); box-shadow: 0 0 8px rgb(var(--pal-3df08a) / 0.7); animation: mvv-light-pulse 2s ease-in-out infinite; }
  .mvv-info { display: flex; flex-direction: column; gap: 0.8rem; min-width: 0; }
  .mvv-readout { display: flex; flex-direction: column; gap: 0.25rem; padding-bottom: 0.7rem; border-bottom: 1px solid rgb(var(--pal-223048)); }
  .mvv-readout > span { color: var(--ink-faint); font-size: 0.55rem; letter-spacing: 0.1em; }
  .mvv-readout strong { color: var(--ink); font-size: 0.76rem; }
  .mvv-readout small { color: var(--ink-dim); font-size: 0.65rem; line-height: 1.5; }
  .mvv-stats { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); border-top: 1px solid rgb(var(--pal-223048)); border-left: 1px solid rgb(var(--pal-223048)); }
  .mvv-stat { position: relative; min-width: 0; padding: 0.75rem; display: flex; flex-direction: column; gap: 0.32rem; border-right: 1px solid rgb(var(--pal-223048)); border-bottom: 1px solid rgb(var(--pal-223048)); }
  .mvv-stat span { font-size: 0.56rem; letter-spacing: 0.08em; color: var(--ink-faint); }
  .mvv-stat strong { font-size: 0.72rem; color: var(--ink); overflow-wrap: anywhere; }
  .mvv-stat i { position: absolute; left: 0.75rem; bottom: -1px; width: 38%; height: 1px; background: rgb(var(--pal-00e5ff) / 0.62); transform-origin: left; animation: mvv-stat-scan 5s ease-in-out infinite; }
  .mvv-stat:nth-child(2) i { animation-delay: -1.25s; }
  .mvv-stat:nth-child(3) i { animation-delay: -2.5s; }
  .mvv-stat:nth-child(4) i { animation-delay: -3.75s; }
  .mvv-path-wrap { overflow-x: auto; border: 1px solid rgb(var(--pal-223048)); border-radius: 6px; background: rgb(var(--pal-05070c) / 0.72); }
  .mvv-path-rail { display: flex; justify-content: space-between; gap: 0.5rem; padding: 0.48rem 0.65rem; border-bottom: 1px solid rgb(var(--pal-223048)); color: var(--ink-faint); font-size: 0.56rem; letter-spacing: 0.08em; }
  .mvv-path-svg { width: 100%; min-width: 640px; height: auto; display: block; }
  .mvv-path-svg.mobile { display: none; }
  .mvv-path-link { stroke: rgb(var(--pal-223048)); stroke-width: 2; stroke-dasharray: 5 5; }
  .mvv-path-link.active { stroke: rgb(var(--pal-00e5ff) / 0.7); animation: mvv-path-flow 1.8s linear infinite; }
  .mvv-path-shell { fill: rgb(var(--pal-080e16)); stroke: rgb(var(--pal-f59e0b) / 0.65); stroke-width: 1.3; stroke-dasharray: 4 3; transform-box: fill-box; transform-origin: center; }
  .mvv-path-node.active .mvv-path-shell { stroke: rgb(var(--pal-3df08a)); animation: mvv-rotate 14s linear infinite; }
  .mvv-path-inner { fill: rgb(var(--pal-f59e0b) / 0.035); stroke: rgb(var(--pal-223048)); }
  .mvv-path-node.active .mvv-path-inner { fill: rgb(var(--pal-3df08a) / 0.045); }
  .mvv-path-light { fill: rgb(var(--pal-f59e0b)); }
  .mvv-path-node.active .mvv-path-light { fill: rgb(var(--pal-3df08a)); filter: drop-shadow(0 0 4px rgb(var(--pal-3df08a))); }
  .mvv-path-index { fill: rgb(var(--pal-e8ecf1)); font-family: monospace; font-size: 10.5px; font-weight: 800; }
  .mvv-path-label { fill: rgb(var(--pal-94a3b8)); font-family: monospace; font-size: 6.4px; letter-spacing: 0.06em; }
  .mvv-path-value { fill: rgb(var(--pal-e8ecf1)); font-family: monospace; font-size: 7.4px; font-weight: 700; }
  .motion-paused *, .motion-paused *::before, .mvv-card.motion-paused *::after { animation-play-state: paused !important; }
  @keyframes mvv-rotate { to { transform: rotate(360deg); } }
  @keyframes mvv-rotate-reverse { to { transform: rotate(-360deg); } }
  @keyframes mvv-light-pulse { 0%, 100% { opacity: 0.5; } 50% { opacity: 1; } }
  @keyframes mvv-path-flow { to { stroke-dashoffset: -20; } }
  @keyframes mvv-stat-scan { 0%, 100% { transform: scaleX(0.15); opacity: 0.25; } 50% { transform: scaleX(1.8); opacity: 0.85; } }
  @keyframes mvv-material-breathe { 0%, 100% { transform: translateX(-4%) scale(0.94); opacity: 0.5; } 50% { transform: translateX(4%) scale(1.08); opacity: 1; } }
  @media (max-width: 860px) { .mvv-layout { grid-template-columns: 240px minmax(0, 1fr); } .mvv-svg { width: 230px; } }
  @media (max-width: 680px) { .mvv-card { padding: 1rem; } .mvv-layout { grid-template-columns: 1fr; } .mvv-stats { grid-template-columns: 1fr; } .mvv-path-rail { flex-direction: column; } .mvv-path-wrap { overflow-x: hidden; } .mvv-path-svg:not(.mobile) { display: none; } .mvv-path-svg.mobile { display: block; min-width: 0; } .mvv-motion { min-height: 44px; } .mvv-scope { font-size: 0.875rem; } }
  @media (prefers-reduced-motion: reduce) { .mvv-card *, .mvv-card *::before, .mvv-card *::after { animation: none !important; transition-duration: 0.01ms !important; } }
</style>
