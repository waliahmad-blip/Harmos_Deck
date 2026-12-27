<script lang="ts">
  import { api } from "../lib/api";
  import { gate } from "../lib/gateState.svelte";
  import { go } from "../lib/router.svelte";
  import { KUN_SPEC_PROVENANCE } from "../lib/kunNumbers";
  import PasskeySignIn from "./PasskeySignIn.svelte";

  let tokenInput = $state("");
  let statusMsg = $state("");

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
</script>

<div class="cg-backdrop" role="dialog" aria-modal="true" aria-label="Harmos AI ClearanceGate">
  <div class="cg-panel hud-panel proof glass-3 spectral-border edge-hl">
    <span class="eh-t" aria-hidden="true"></span>
    <span class="eh-b" aria-hidden="true"></span>

    <div class="cg-head">
      <div class="cg-id">
        <svg class="cg-crest" viewBox="0 0 48 48" width="40" height="40" aria-hidden="true">
          <polygon points="24,3 43,13.5 43,34.5 24,45 5,34.5 5,13.5" fill="none" stroke="currentColor" stroke-width="1.4" opacity="0.6" />
          <circle cx="24" cy="24" r="11" fill="none" stroke="currentColor" stroke-width="1" stroke-dasharray="4 3" class="cg-ring" />
          <circle cx="24" cy="24" r="3.5" fill="currentColor" />
        </svg>
        <div>
          <div class="micro">{KUN_SPEC_PROVENANCE.projectName} · {KUN_SPEC_PROVENANCE.companyName}</div>
          <h2 class="cg-title font-display spectral-text">CLEARANCE GATE</h2>
        </div>
      </div>
      <button type="button" class="btn-ghost btn-sm mono" data-nav onclick={closeGate}>CONTINUE READ-ONLY</button>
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
    width: min(760px, 100%);
    padding: 1.6rem;
    display: flex;
    flex-direction: column;
    gap: 1.05rem;
  }
  .cg-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: flex-start;
    gap: 1rem;
  }
  .cg-id {
    display: flex;
    align-items: center;
    gap: 0.85rem;
  }
  .cg-crest {
    color: var(--proof, rgb(var(--pal-00e5ff)));
    flex-shrink: 0;
  }
  .cg-ring {
    transform-origin: 24px 24px;
    animation: spin 18s linear infinite;
  }
  .cg-title {
    margin-top: 0.2rem;
    font-size: 1.3rem;
    letter-spacing: 0.16em;
  }
  .cg-lead {
    font-size: 0.86rem;
    line-height: 1.6;
    color: var(--ink-dim);
  }
  .cg-facts {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
  }
  .cg-form {
    display: flex;
    flex-direction: column;
    gap: 0.5rem;
  }
  .cg-label {
    font-size: 0.68rem;
    letter-spacing: 0.1em;
    color: var(--ink-faint);
  }
  .cg-row {
    display: flex;
    flex-wrap: wrap;
    gap: 0.55rem;
  }
  .cg-row .field {
    flex: 1 1 260px;
  }
  .cg-msg {
    font-size: 0.74rem;
    color: var(--amber);
  }
  .cg-foot {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
    padding-top: 0.75rem;
    border-top: 1px solid rgb(var(--pal-223048));
    font-size: 0.74rem;
    color: var(--ink-dim);
  }
  @media (prefers-reduced-motion: reduce) {
    .cg-backdrop, .cg-ring { animation: none !important; }
  }
</style>
