<script lang="ts">
  import { api } from "../lib/api";
  import { gate } from "../lib/gateState.svelte";
  import { consoleState } from "../lib/suiteState.svelte";
  import { SECTOR_PROFILES, type SectorProfileId } from "../lib/consoleRoutes";
  import { KUN_SPEC_PROVENANCE } from "../lib/kunNumbers";
  import PasskeySignIn from "./PasskeySignIn.svelte";

  let motionPaused = $state(false);

  const activeSector = $derived(
    SECTOR_PROFILES.find((s) => s.id === consoleState.sector) ?? SECTOR_PROFILES[0]
  );

  function openClearance(): void { gate.lockOpen = true; }
  function signOut(): void { api.clearToken(); gate.unlocked = false; }
  function pickSector(id: SectorProfileId): void { consoleState.setSector(id); }
  function toggleMotion(): void { motionPaused = !motionPaused; }
</script>

<section
  class="ps-card hud-panel proof glass-2 edge-hl"
  class:motion-paused={motionPaused}
  aria-label="Operator profile and session clearance"
>
  <span class="eh-t" aria-hidden="true"></span>
  <span class="eh-b" aria-hidden="true"></span>

  <header class="ps-head">
    <div>
      <div class="micro">OPERATOR PROFILE & CLEARANCE</div>
      <h2 class="ps-title font-display spectral-text">SESSION IDENTITY</h2>
    </div>
    <div class="ps-head-right">
      <span class="badge mono" class:badge-intel={gate.unlocked} class:badge-amber={!gate.unlocked}>
        {gate.unlocked ? "BEARER ACTIVE" : "READ-ONLY OBSERVER"}
      </span>
      <button type="button" class="ps-motion mono" onclick={toggleMotion} aria-pressed={motionPaused}>
        {motionPaused ? "RESUME MOTION" : "PAUSE MOTION"}
      </button>
    </div>
  </header>

  <div class="hud-rule"></div>

  <div class="ps-bus">
    <div class="ps-bus-rail mono">
      <span>INSTITUTIONAL ROUTING BUS · DEPTH: {consoleState.depthRole}</span>
      <span class="text-proof">ACTIVE: {activeSector.label.toUpperCase()}</span>
    </div>
    <svg viewBox="0 0 760 66" class="ps-bus-svg" role="img" aria-label="Institutional sector deployment routing bus">
      <line x1="28" y1="33" x2="732" y2="33" class="ps-bus-track" />
      <line x1="28" y1="33" x2="732" y2="33" class="ps-bus-flow" />
      {#each SECTOR_PROFILES as s, idx}
        {@const x = 98 + idx * 188}
        {@const active = consoleState.sector === s.id}
        <g transform={"translate(" + x + " 33)"}>
          <rect x="-74" y="-20" width="148" height="40" rx="5" class="ps-bus-node" class:active={active} />
          <circle cx="-58" cy="0" r="3.2" class="ps-bus-led" class:active={active} />
          <text x="-48" y="-3" class="ps-bus-idx">0{idx + 1}</text>
          <text x="-48" y="10" class="ps-bus-name" class:active={active}>{s.id.toUpperCase()}</text>
        </g>
      {/each}
    </svg>
  </div>

  <div class="ps-grid mono">
    <div class="ps-row"><span>Project</span><strong>{KUN_SPEC_PROVENANCE.projectName}</strong><i></i></div>
    <div class="ps-row"><span>Company</span><strong>{KUN_SPEC_PROVENANCE.companyName} ({KUN_SPEC_PROVENANCE.companyJurisdiction})</strong><i></i></div>
    <div class="ps-row"><span>Console Depth</span><strong class="text-proof">{consoleState.depthRole}</strong><i></i></div>
    <div class="ps-row"><span>Active Sector</span><strong>{activeSector.label}</strong><i></i></div>
    <div class="ps-row"><span>Code Licence</span><strong>{KUN_SPEC_PROVENANCE.codeLicence}</strong><i></i></div>
    <div class="ps-row"><span>Whitepaper</span><strong>{KUN_SPEC_PROVENANCE.whitepaperId} ({KUN_SPEC_PROVENANCE.whitepaperLicence})</strong><i></i></div>
  </div>

  <div class="ps-sectors">
    <div class="ps-sec-label mono">INSTITUTIONAL DEPLOYMENT PROFILE</div>
    <div class="ps-sec-grid">
      {#each SECTOR_PROFILES as s}
        <button
          type="button"
          class="ps-sec-card glass card-lift"
          class:active-sec={consoleState.sector === s.id}
          onclick={() => pickSector(s.id)}
        >
          <strong class="mono">{s.label}</strong>
          <span>{s.scope}</span>
        </button>
      {/each}
    </div>
  </div>

  <div class="ps-actions">
    <button type="button" class="btn-primary btn-sm mono" data-nav onclick={openClearance}>OPEN CLEARANCE GATE</button>
    {#if gate.unlocked}
      <button type="button" class="btn-ghost btn-sm mono" onclick={signOut}>CLEAR OPERATOR SESSION</button>
    {/if}
  </div>

  <div class="ps-passkey">
    <PasskeySignIn />
  </div>
</section>

<style>
  .ps-card { padding: 1.25rem 1.35rem; display: flex; flex-direction: column; gap: 1rem; background-image: repeating-linear-gradient(0deg, transparent 0 3px, rgb(var(--pal-94a3b8) / 0.012) 3px 4px); }
  .ps-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 0.75rem; }
  .ps-head-right { display: flex; flex-wrap: wrap; align-items: center; gap: 0.45rem; }
  .ps-motion { min-height: 30px; padding: 0.32rem 0.56rem; color: var(--ink-dim); background: rgb(var(--pal-05070c) / 0.72); border: 1px solid rgb(var(--pal-223048)); border-radius: 5px; cursor: pointer; font-size: 0.58rem; letter-spacing: 0.07em; }
  .ps-motion:hover { color: var(--ink); border-color: rgb(var(--pal-4aeff7) / 0.6); }
  .ps-title { margin-top: 0.2rem; font-size: 1.1rem; letter-spacing: 0.14em; }
  .ps-bus { border: 1px solid rgb(var(--pal-223048)); border-radius: 6px; background: rgb(var(--pal-05070c) / 0.8); overflow: hidden; }
  .ps-bus-rail { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 0.4rem; padding: 0.42rem 0.68rem; border-bottom: 1px solid rgb(var(--pal-223048)); font-size: 0.56rem; letter-spacing: 0.08em; color: var(--ink-faint); }
  .ps-bus-svg { width: 100%; height: auto; display: block; }
  .ps-bus-track { stroke: rgb(var(--pal-223048)); stroke-width: 1.6; }
  .ps-bus-flow { stroke: rgb(var(--pal-00e5ff) / 0.65); stroke-width: 1.6; stroke-dasharray: 6 6; animation: ps-rail-flow 1.8s linear infinite; }
  .ps-bus-node { fill: rgb(var(--pal-080e16)); stroke: rgb(var(--pal-223048)); stroke-width: 1.2; }
  .ps-bus-node.active { stroke: rgb(var(--pal-00e5ff)); fill: rgb(var(--pal-00e5ff) / 0.1); }
  .ps-bus-led { fill: rgb(var(--pal-3a4a62)); }
  .ps-bus-led.active { fill: rgb(var(--pal-3df08a)); }
  .ps-bus-idx { fill: rgb(var(--pal-94a3b8)); font-family: monospace; font-size: 7px; }
  .ps-bus-name { fill: rgb(var(--pal-94a3b8)); font-family: monospace; font-size: 9.5px; font-weight: 700; letter-spacing: 0.08em; }
  .ps-bus-name.active { fill: rgb(var(--pal-4aeff7)); }
  .ps-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); border-top: 1px solid rgb(var(--pal-223048)); border-left: 1px solid rgb(var(--pal-223048)); }
  .ps-row { position: relative; padding: 0.65rem 0.8rem; border-right: 1px solid rgb(var(--pal-223048)); border-bottom: 1px solid rgb(var(--pal-223048)); background: rgb(var(--pal-05070c) / 0.5); display: flex; flex-direction: column; gap: 0.2rem; }
  .ps-row span { font-size: 0.6rem; color: var(--ink-faint); text-transform: uppercase; letter-spacing: 0.08em; }
  .ps-row strong { font-size: 0.76rem; color: var(--ink); }
  .ps-row i { position: absolute; left: 0.8rem; bottom: -1px; width: 34%; height: 1px; background: rgb(var(--pal-00e5ff) / 0.55); transform-origin: left; animation: ps-sector-scan 5.4s ease-in-out infinite; }
  .ps-row:nth-child(even) i { animation-delay: -2.7s; }
  .ps-sec-label { font-size: 0.66rem; letter-spacing: 0.12em; color: var(--ink-faint); margin-bottom: 0.45rem; }
  .ps-sec-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 0.6rem; }
  .ps-sec-card { cursor: pointer; text-align: left; padding: 0.75rem 0.85rem; border-radius: 8px; border: 1px solid rgb(var(--pal-223048)); display: flex; flex-direction: column; gap: 0.28rem; }
  .ps-sec-card strong { font-size: 0.76rem; color: var(--ink); }
  .ps-sec-card span { font-size: 0.7rem; color: var(--ink-dim); line-height: 1.45; }
  .ps-sec-card.active-sec { border-color: var(--proof); background: rgb(var(--pal-00e5ff) / 0.1); }
  .ps-sec-card.active-sec strong { color: var(--proof); }
  .ps-actions { display: flex; flex-wrap: wrap; gap: 0.55rem; }
  .motion-paused *, .motion-paused *::before, .motion-paused *::after { animation-play-state: paused !important; }
  @keyframes ps-rail-flow { to { stroke-dashoffset: -24; } }
  @keyframes ps-sector-scan { 0%, 100% { transform: scaleX(0.16); opacity: 0.25; } 50% { transform: scaleX(1.6); opacity: 0.85; } }
  @media (prefers-reduced-motion: reduce) {
    .ps-card *, .ps-card *::before, .ps-card *::after { animation: none !important; transition-duration: 0.01ms !important; }
  }
</style>
