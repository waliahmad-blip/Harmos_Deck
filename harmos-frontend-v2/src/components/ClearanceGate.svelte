<script lang="ts">
  import { api } from "../lib/api";
  import { gate } from "../lib/gateState.svelte";
  import { go } from "../lib/router.svelte";
  import { KUN_SPEC_PROVENANCE } from "../lib/kunNumbers";
  import PasskeySignIn from "./PasskeySignIn.svelte";

  let tokenInput = $state("");
  let statusMsg = $state("");
  let motionPaused = $state(false);

  const hasDraft = $derived(tokenInput.trim().length > 0);

  function closeGate(): void {
    gate.lockOpen = false;
    gate.phase = "bastion";
  }

  function applyBearer(e: SubmitEvent): void {
    e.preventDefault();
    const cleaned = tokenInput.trim();
    if (!cleaned) {
      statusMsg = "Enter a valid operator bearer token issued by the gateway.";
      return;
    }
    api.setToken(cleaned);
    gate.unlocked = api.hasToken();
    gate.lockOpen = false;
    gate.phase = "bastion";
    statusMsg = "";
  }

  function clearSession(): void {
    api.clearToken();
    gate.unlocked = false;
    statusMsg = "Operator token cleared.";
  }

  function openNotary(): void {
    gate.lockOpen = false;
    go("/notary");
  }

  function toggleMotion(): void {
    motionPaused = !motionPaused;
  }
</script>

<div class="cg-backdrop" class:motion-paused={motionPaused} role="dialog" aria-modal="true" aria-label="Harmos AI ClearanceGate">
  <div class="cg-panel hud-panel proof glass-3 spectral-border edge-hl">
    <span class="eh-t" aria-hidden="true"></span>
    <span class="eh-b" aria-hidden="true"></span>
    <div class="cg-ambient" aria-hidden="true"></div>

    <div class="cg-head">
      <div class="cg-id">
        <svg class="cg-crest" viewBox="0 0 64 64" width="52" height="52" role="img" aria-label="Clearance aperture emblem">
          <circle cx="32" cy="32" r="29" class="cg-outer-rim" />
          <g class="cg-iris-blades" class:unlocked={gate.unlocked}>
            <path d="M 32 8 L 46 22 L 32 28 Z" class="cg-blade" />
            <path d="M 56 32 L 42 46 L 36 32 Z" class="cg-blade" />
            <path d="M 32 56 L 18 42 L 32 36 Z" class="cg-blade" />
            <path d="M 8 32 L 22 18 L 28 32 Z" class="cg-blade" />
          </g>
          <circle cx="32" cy="32" r="9" class="cg-core" class:unlocked={gate.unlocked} />
          <circle cx="32" cy="32" r="3" class="cg-dot" class:unlocked={gate.unlocked} />
        </svg>
        <div>
          <div class="micro">{KUN_SPEC_PROVENANCE.projectName} · {KUN_SPEC_PROVENANCE.companyName}</div>
          <h2 class="cg-title font-display spectral-text">CLEARANCE GATE</h2>
        </div>
      </div>

      <div class="cg-head-actions">
        <button type="button" class="cg-motion mono" onclick={toggleMotion} aria-pressed={motionPaused}>
          {motionPaused ? "RESUME MOTION" : "PAUSE MOTION"}
        </button>
        <button type="button" class="btn-ghost btn-sm mono" data-nav onclick={closeGate}>CONTINUE READ-ONLY</button>
      </div>
    </div>

    <div class="cg-handshake">
      <div class="cg-hs-rail mono">
        <span>CREDENTIAL HANDSHAKE CHANNEL</span>
        <span class:text-intel={gate.unlocked} class:text-amber={!gate.unlocked}>
          {gate.unlocked ? "OPERATOR BEARER ACTIVE" : hasDraft ? "CREDENTIAL STAGED" : "READ-ONLY OBSERVER"}
        </span>
      </div>
      <svg viewBox="0 0 680 68" class="cg-hs-svg" role="img" aria-label="Operator credential handshake flow">
        <defs>
          <marker id="cg-arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 0 L 8 4 L 0 8 Z" fill="rgb(var(--pal-00e5ff))" />
          </marker>
        </defs>
        <line x1="172" y1="34" x2="262" y2="34" class="cg-hs-link" class:active={hasDraft || gate.unlocked} marker-end="url(#cg-arrow)" />
        <line x1="418" y1="34" x2="508" y2="34" class="cg-hs-link" class:active={gate.unlocked} marker-end="url(#cg-arrow)" />

        <g transform="translate(18 12)">
          <rect width="154" height="44" rx="5" class="cg-hs-box" class:active={hasDraft || gate.unlocked} />
          <text x="77" y="19" text-anchor="middle" class="cg-hs-k">01 CREDENTIAL</text>
          <text x="77" y="34" text-anchor="middle" class="cg-hs-v">BEARER / PASSKEY</text>
        </g>
        <g transform="translate(264 12)">
          <rect width="154" height="44" rx="5" class="cg-hs-box" class:active={gate.unlocked} />
          <text x="77" y="19" text-anchor="middle" class="cg-hs-k">02 GATEWAY AUTH</text>
          <text x="77" y="34" text-anchor="middle" class="cg-hs-v">FAIL-CLOSED CHECK</text>
        </g>
        <g transform="translate(510 12)">
          <rect width="154" height="44" rx="5" class="cg-hs-box" class:active={gate.unlocked} />
          <text x="77" y="19" text-anchor="middle" class="cg-hs-k">03 CLEARANCE</text>
          <text x="77" y="34" text-anchor="middle" class="cg-hs-v">{gate.unlocked ? "UNLOCKED" : "READ-ONLY"}</text>
        </g>
      </svg>
    </div>

    <p class="cg-lead">
      Global institutional pre-settlement security console. Stop unauthorised AI and API instructions before settlement, seal approved instructions against future quantum attack, and allow regulators to verify receipts offline without core-banking replacement.
    </p>

    <div class="cg-facts mono">
      <span class="badge badge-proof">{KUN_SPEC_PROVENANCE.companyJurisdiction}</span>
      <span class="badge badge-intel">Code: {KUN_SPEC_PROVENANCE.codeLicence}</span>
      <span class="badge badge-amber">Whitepaper: {KUN_SPEC_PROVENANCE.whitepaperId} ({KUN_SPEC_PROVENANCE.whitepaperLicence})</span>
    </div>

    <div class="hud-rule"></div>

    <form class="cg-form" onsubmit={applyBearer}>
      <label class="cg-label mono" for="cg-token">OPERATOR BEARER CREDENTIAL (OPTIONAL FOR READ-ONLY INSPECTION)</label>
      <div class="cg-row">
        <input
          id="cg-token"
          class="field mono"
          type="password"
          placeholder="Paste operator bearer token"
          bind:value={tokenInput}
          autocomplete="off"
        />
        <button type="submit" class="btn-primary btn-sm mono">ACTIVATE SESSION</button>
        {#if gate.unlocked}
          <button type="button" class="btn-ghost btn-sm mono" onclick={clearSession}>SIGN OUT</button>
        {/if}
      </div>
      {#if statusMsg}
        <p class="cg-msg mono" role="status">{statusMsg}</p>
      {/if}
    </form>

    <div class="cg-passkey">
      <PasskeySignIn />
    </div>

    <div class="cg-foot">
      <span class="mono">External regulator? Open the isolated verifier with zero internal telemetry.</span>
      <button type="button" class="btn-ghost proof btn-sm mono" data-nav onclick={openNotary}>OPEN NOTARY VERIFIER</button>
    </div>
  </div>
</div>

<style>
  .cg-backdrop {
    position: fixed;
    inset: 0;
    z-index: 320;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 1.25rem;
    background: rgb(var(--pal-020406) / 0.86);
    backdrop-filter: blur(18px);
    animation: hud-in 260ms ease-out both;
  }
  .cg-panel {
    position: relative;
    overflow: hidden;
    overflow: clip;
    width: min(780px, 100%);
    max-height: 92vh;
    overflow-y: auto;
    padding: 1.5rem;
    display: flex;
    flex-direction: column;
    gap: 1rem;
    background-image: repeating-linear-gradient(0deg, transparent 0 3px, rgb(var(--pal-94a3b8) / 0.012) 3px 4px);
    isolation: isolate;
  }
  .cg-panel > :not(.cg-ambient) { position: relative; z-index: 1; }
  .cg-ambient {
    position: absolute;
    inset: -30% -10% auto;
    height: 42%;
    pointer-events: none;
    background: radial-gradient(ellipse, rgb(var(--pal-00e5ff) / 0.09), transparent 68%);
    animation: cg-ambient-breathe 6.8s ease-in-out infinite;
  }
  .cg-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-start; gap: 0.85rem; }
  .cg-id { display: flex; align-items: center; gap: 0.85rem; }
  .cg-head-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 0.45rem; }
  .cg-motion {
    min-height: 32px;
    padding: 0.34rem 0.56rem;
    color: var(--ink-dim);
    background: rgb(var(--pal-05070c) / 0.7);
    border: 1px solid rgb(var(--pal-223048));
    border-radius: 5px;
    cursor: pointer;
    font-size: 0.58rem;
    letter-spacing: 0.07em;
  }
  .cg-motion:hover { color: var(--ink); border-color: rgb(var(--pal-4aeff7) / 0.6); }
  .cg-crest { flex-shrink: 0; }
  .cg-outer-rim { fill: rgb(var(--pal-05070c)); stroke: rgb(var(--pal-4aeff7) / 0.45); stroke-width: 1.3; stroke-dasharray: 4 3; }
  .cg-iris-blades { transform-origin: 32px 32px; animation: cg-iris-rotate 20s linear infinite; }
  .cg-blade { fill: rgb(var(--pal-00e5ff) / 0.16); stroke: rgb(var(--pal-4aeff7) / 0.72); stroke-width: 1; }
  .cg-iris-blades.unlocked .cg-blade { fill: rgb(var(--pal-3df08a) / 0.18); stroke: rgb(var(--pal-3df08a)); }
  .cg-core { fill: rgb(var(--pal-05070c)); stroke: rgb(var(--pal-f59e0b)); stroke-width: 1.4; }
  .cg-core.unlocked { stroke: rgb(var(--pal-3df08a)); }
  .cg-dot { fill: rgb(var(--pal-f59e0b)); }
  .cg-dot.unlocked { fill: rgb(var(--pal-3df08a)); }
  .cg-handshake { border: 1px solid rgb(var(--pal-223048)); border-radius: 6px; background: rgb(var(--pal-05070c) / 0.8); overflow: hidden; }
  .cg-hs-rail { display: flex; justify-content: space-between; gap: 0.5rem; padding: 0.42rem 0.68rem; border-bottom: 1px solid rgb(var(--pal-223048)); font-size: 0.56rem; letter-spacing: 0.08em; color: var(--ink-faint); }
  .cg-hs-svg { width: 100%; height: auto; display: block; }
  .cg-hs-link { stroke: rgb(var(--pal-3a4a62)); stroke-width: 1.6; stroke-dasharray: 5 5; }
  .cg-hs-link.active { stroke: rgb(var(--pal-00e5ff)); animation: cg-handshake-flow 1.4s linear infinite; }
  .cg-hs-box { fill: rgb(var(--pal-080e16)); stroke: rgb(var(--pal-223048)); stroke-width: 1.2; }
  .cg-hs-box.active { stroke: rgb(var(--pal-3df08a) / 0.75); }
  .cg-hs-k { fill: rgb(var(--pal-94a3b8)); font-family: monospace; font-size: 7.5px; letter-spacing: 0.08em; }
  .cg-hs-v { fill: rgb(var(--pal-e8ecf1)); font-family: monospace; font-size: 9px; font-weight: 700; }
  .cg-title { margin-top: 0.2rem; font-size: 1.28rem; letter-spacing: 0.16em; }
  .cg-lead { font-size: 0.82rem; line-height: 1.58; color: var(--ink-dim); }
  .cg-facts { display: flex; flex-wrap: wrap; gap: 0.5rem; }
  .cg-form { display: flex; flex-direction: column; gap: 0.5rem; }
  .cg-label { font-size: 0.66rem; letter-spacing: 0.1em; color: var(--ink-faint); }
  .cg-row { display: flex; flex-wrap: wrap; gap: 0.55rem; }
  .cg-row .field { flex: 1 1 260px; }
  .cg-msg { font-size: 0.74rem; color: var(--amber); }
  .cg-foot { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 0.75rem; padding-top: 0.75rem; border-top: 1px solid rgb(var(--pal-223048)); font-size: 0.72rem; color: var(--ink-dim); }
  .motion-paused *, .motion-paused *::before, .motion-paused *::after { animation-play-state: paused !important; }
  @keyframes cg-iris-rotate { to { transform: rotate(360deg); } }
  @keyframes cg-handshake-flow { to { stroke-dashoffset: -20; } }
  @keyframes cg-ambient-breathe { 0%, 100% { transform: translateX(-3%) scale(0.95); opacity: 0.5; } 50% { transform: translateX(3%) scale(1.06); opacity: 0.95; } }
  @media (prefers-reduced-motion: reduce) {
    .cg-backdrop *, .cg-backdrop *::before, .cg-backdrop *::after { animation: none !important; transition-duration: 0.01ms !important; }
  }
</style>
