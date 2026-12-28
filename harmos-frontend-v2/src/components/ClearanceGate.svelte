<script lang="ts">
  import { api, contractV1 } from "../lib/api";
  import {
    fingerprintToken,
    gate,
    touchOperatorActivity,
    zeroizeOperatorSession,
  } from "../lib/gateState.svelte";
  import { go } from "../lib/router.svelte";
  import { KUN_SPEC_PROVENANCE } from "../lib/kunNumbers";
  import PasskeySignIn from "./PasskeySignIn.svelte";

  let tokenInput = $state("");
  let statusMsg = $state("");
  let statusTone = $state<"idle" | "err" | "ok">("idle");
  let verifying = $state(false);
  let motionPaused = $state(false);

  const hasDraft = $derived(tokenInput.trim().length > 0);

  function closeGate(): void {
    tokenInput = "";
    gate.lockOpen = false;
    gate.phase = "bastion";
  }

  async function applyBearer(e: SubmitEvent): Promise<void> {
    e.preventDefault();
    const cleaned = tokenInput.trim();
    if (!cleaned) {
      statusTone = "err";
      statusMsg = "Enter a valid operator bearer credential issued by the Harmos gateway.";
      return;
    }
    verifying = true;
    statusTone = "idle";
    statusMsg = "Verifying credential live against GET /v1/authority/state...";
    try {
      api.setToken(cleaned);
      const res = await contractV1.authorityState();
      if (!res || res.ok === false) {
        zeroizeOperatorSession();
        statusTone = "err";
        statusMsg = "Gateway rejected credential (fail-closed). Token zeroized from memory.";
        return;
      }
      const fp = await fingerprintToken(cleaned);
      tokenInput = "";
      gate.unlocked = true;
      gate.sessionFingerprint = fp;
      gate.verifiedAtUtc = new Date().toISOString().slice(11, 19) + "Z";
      touchOperatorActivity();
      statusTone = "ok";
      statusMsg = "";
      gate.lockOpen = false;
      gate.stage = "console";
      gate.phase = "bastion";
    } catch (err) {
      zeroizeOperatorSession();
      statusTone = "err";
      const detail = err instanceof Error ? err.message : "401 Unauthorized";
      statusMsg = `Authentication refused (${detail}). Credential zeroized from RAM.`;
    } finally {
      verifying = false;
    }
  }

  function clearSession(): void {
    tokenInput = "";
    zeroizeOperatorSession();
    statusTone = "ok";
    statusMsg = "Operator token zeroized from RAM. Console returned to read-only observer mode.";
  }

  function openNotary(): void {
    tokenInput = "";
    gate.lockOpen = false;
    gate.stage = "console";
    go("/notary");
  }

  function onKeydown(e: KeyboardEvent): void {
    if (e.key === "Escape" && !verifying) closeGate();
  }

  function onBackdropClick(e: MouseEvent): void {
    if (e.target === e.currentTarget && !verifying) closeGate();
  }

  function toggleMotion(): void {
    motionPaused = !motionPaused;
  }
</script>

<svelte:window onkeydown={onKeydown} />

<div class="cg-backdrop" class:motion-paused={motionPaused} role="dialog" aria-modal="true" aria-label="Harmos AI ClearanceGate" tabindex="-1" onclick={onBackdropClick}>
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
          <div class="micro">{KUN_SPEC_PROVENANCE.projectName} · {KUN_SPEC_PROVENANCE.companyName} · ZERO-PERSISTENCE VAULT</div>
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
        <span>RAM-ONLY CREDENTIAL HANDSHAKE · 15M AUTO-LOCK</span>
        <span class:text-intel={gate.unlocked} class:text-amber={!gate.unlocked}>
          {gate.unlocked
            ? `VERIFIED · FP ${gate.sessionFingerprint || "RAM"} (${gate.verifiedAtUtc || "LIVE"})`
            : verifying
              ? "CHALLENGING GATEWAY..."
              : hasDraft
                ? "CREDENTIAL STAGED"
                : "READ-ONLY OBSERVER"}
        </span>
      </div>
      <svg viewBox="0 0 680 68" class="cg-hs-svg" role="img" aria-label="Operator credential handshake flow">
        <defs>
          <marker id="cg-arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 0 L 8 4 L 0 8 Z" fill="rgb(var(--pal-00e5ff))" />
          </marker>
        </defs>
        <line x1="172" y1="34" x2="262" y2="34" class="cg-hs-link" class:active={hasDraft || gate.unlocked || verifying} marker-end="url(#cg-arrow)" />
        <line x1="418" y1="34" x2="508" y2="34" class="cg-hs-link" class:active={gate.unlocked} marker-end="url(#cg-arrow)" />

        <g transform="translate(18 12)">
          <rect width="154" height="44" rx="5" class="cg-hs-box" class:active={hasDraft || gate.unlocked} />
          <text x="77" y="19" text-anchor="middle" class="cg-hs-k">01 RAM CUSTODY</text>
          <text x="77" y="34" text-anchor="middle" class="cg-hs-v">ZERO DISK STORAGE</text>
        </g>
        <g transform="translate(264 12)">
          <rect width="154" height="44" rx="5" class="cg-hs-box" class:active={verifying || gate.unlocked} />
          <text x="77" y="19" text-anchor="middle" class="cg-hs-k">02 LIVE CHALLENGE</text>
          <text x="77" y="34" text-anchor="middle" class="cg-hs-v">/v1/authority/state</text>
        </g>
        <g transform="translate(510 12)">
          <rect width="154" height="44" rx="5" class="cg-hs-box" class:active={gate.unlocked} />
          <text x="77" y="19" text-anchor="middle" class="cg-hs-k">03 CLEARANCE</text>
          <text x="77" y="34" text-anchor="middle" class="cg-hs-v">{gate.unlocked ? "UNLOCKED" : "FAIL-CLOSED"}</text>
        </g>
      </svg>
    </div>

    <div class="cg-facts mono">
      <span class="badge badge-proof">{KUN_SPEC_PROVENANCE.companyJurisdiction}</span>
      <span class="badge badge-intel">Code: {KUN_SPEC_PROVENANCE.codeLicence}</span>
      <span class="badge badge-amber">Whitepaper: {KUN_SPEC_PROVENANCE.whitepaperId} ({KUN_SPEC_PROVENANCE.whitepaperLicence})</span>
    </div>

    <div class="cg-security-notes mono">
      <span>NEVER WRITTEN TO LOCALSTORAGE, COOKIES, OR LOGS</span>
      <span>LIVE 200 OK REQUIRED BEFORE UNLOCK</span>
      <span>AUTO-ZEROIZE AFTER 15 MIN IDLE</span>
    </div>

    <div class="hud-rule"></div>

    <form class="cg-form" onsubmit={applyBearer} autocomplete="off">
      <label class="cg-label mono" for="cg-token">OPERATOR BEARER CREDENTIAL (LIVE-VERIFIED · ZEROIZED FROM INPUT ON SUBMIT)</label>
      <div class="cg-row">
        <input
          id="cg-token"
          class="field mono"
          type="password"
          placeholder="Paste operator bearer token"
          bind:value={tokenInput}
          autocomplete="new-password"
          spellcheck="false"
          data-lpignore="true"
          disabled={verifying}
        />
        <button type="submit" class="btn-primary btn-sm mono" disabled={verifying}>
          {verifying ? "VERIFYING..." : "VERIFY & UNLOCK"}
        </button>
        {#if gate.unlocked}
          <button type="button" class="btn-ghost btn-sm mono" onclick={clearSession}>LOCK & ZEROIZE</button>
        {/if}
      </div>
      {#if statusMsg}
        <p class="cg-msg mono" class:is-ok={statusTone === "ok"} role="status">{statusMsg}</p>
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
  .cg-hs-rail { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 0.5rem; padding: 0.42rem 0.68rem; border-bottom: 1px solid rgb(var(--pal-223048)); font-size: 0.56rem; letter-spacing: 0.08em; color: var(--ink-faint); }
  .cg-hs-svg { width: 100%; height: auto; display: block; }
  .cg-hs-link { stroke: rgb(var(--pal-3a4a62)); stroke-width: 1.6; stroke-dasharray: 5 5; }
  .cg-hs-link.active { stroke: rgb(var(--pal-00e5ff)); animation: cg-handshake-flow 1.4s linear infinite; }
  .cg-hs-box { fill: rgb(var(--pal-080e16)); stroke: rgb(var(--pal-223048)); stroke-width: 1.2; }
  .cg-hs-box.active { stroke: rgb(var(--pal-3df08a) / 0.75); }
  .cg-hs-k { fill: rgb(var(--pal-94a3b8)); font-family: monospace; font-size: 7.5px; letter-spacing: 0.08em; }
  .cg-hs-v { fill: rgb(var(--pal-e8ecf1)); font-family: monospace; font-size: 8.8px; font-weight: 700; }
  .cg-facts { display: flex; flex-wrap: wrap; gap: 0.45rem; }
  .cg-security-notes {
    display: flex;
    flex-wrap: wrap;
    gap: 0.45rem;
    font-size: 0.6rem;
    letter-spacing: 0.07em;
    color: var(--ink-dim);
  }
  .cg-security-notes span {
    padding: 0.3rem 0.55rem;
    border-radius: 5px;
    border: 1px solid rgb(var(--pal-223048));
    background: rgb(var(--pal-05070c) / 0.55);
  }
  .cg-title { margin-top: 0.2rem; font-size: 1.28rem; letter-spacing: 0.16em; }
  .cg-form { display: flex; flex-direction: column; gap: 0.5rem; }
  .cg-label { font-size: 0.66rem; letter-spacing: 0.1em; color: var(--ink-faint); }
  .cg-row { display: flex; flex-wrap: wrap; gap: 0.55rem; }
  .cg-row .field { flex: 1 1 260px; }
  .cg-msg { font-size: 0.74rem; color: var(--amber); }
  .cg-msg.is-ok { color: var(--intel); }
  .cg-foot { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 0.75rem; padding-top: 0.75rem; border-top: 1px solid rgb(var(--pal-223048)); font-size: 0.72rem; color: var(--ink-dim); }
  .motion-paused *, .motion-paused *::before, .motion-paused *::after { animation-play-state: paused !important; }
  @keyframes cg-iris-rotate { to { transform: rotate(360deg); } }
  @keyframes cg-handshake-flow { to { stroke-dashoffset: -20; } }
  @keyframes cg-ambient-breathe { 0%, 100% { transform: translateX(-3%) scale(0.95); opacity: 0.5; } 50% { transform: translateX(3%) scale(1.06); opacity: 0.95; } }
  @media (prefers-reduced-motion: reduce) {
    .cg-backdrop *, .cg-backdrop *::before, .cg-backdrop *::after { animation: none !important; transition-duration: 0.01ms !important; }
  }
</style>
