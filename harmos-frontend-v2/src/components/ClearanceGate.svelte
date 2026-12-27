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
  <div class="cg-panel">
    <div class="cg-head">
      <div>
        <div class="cg-kicker mono">{KUN_SPEC_PROVENANCE.projectName} · {KUN_SPEC_PROVENANCE.companyName} ({KUN_SPEC_PROVENANCE.companyJurisdiction})</div>
        <h2 class="cg-title font-display">CLEARANCE GATE</h2>
      </div>
      <button type="button" class="cg-close mono" data-nav onclick={closeGate}>CONTINUE READ-ONLY</button>
    </div>

    <p class="cg-lead">
      Global institutional pre-settlement security console. Stop unauthorised AI and API instructions before settlement, seal approved instructions against future quantum attack, and allow regulators to verify receipts offline without core-banking replacement.
    </p>

    <div class="cg-facts mono">
      <span>Code licence: {KUN_SPEC_PROVENANCE.codeLicence}</span>
      <span>Whitepaper: {KUN_SPEC_PROVENANCE.whitepaperId} ({KUN_SPEC_PROVENANCE.whitepaperLicence}, {KUN_SPEC_PROVENANCE.whitepaperStatus})</span>
    </div>

    <form class="cg-form" onsubmit={applyBearer}>
      <label class="cg-label mono" for="cg-token">GATEWAY BEARER CREDENTIAL (OPTIONAL FOR READ-ONLY INSPECTION)</label>
      <div class="cg-row">
        <input
          id="cg-token"
          class="cg-input mono"
          type="password"
          placeholder="Paste operator bearer token"
          bind:value={tokenInput}
          autocomplete="off"
        />
        <button type="submit" class="cg-submit mono">ACTIVATE SESSION</button>
        {#if gate.unlocked}
          <button type="button" class="cg-clear mono" onclick={clearSession}>SIGN OUT</button>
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
      <button type="button" class="cg-notary mono" data-nav onclick={openNotary}>OPEN NOTARY VERIFIER</button>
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
    background: rgb(var(--pal-020406) / 0.88);
    backdrop-filter: blur(14px);
  }
  .cg-panel {
    width: min(720px, 100%);
    padding: 1.4rem;
    border-radius: 12px;
    border: 1px solid rgb(var(--pal-00e5ff) / 0.38);
    background: rgb(var(--pal-080e16));
    box-shadow: 0 24px 64px rgb(var(--pal-000000) / 0.72);
    display: flex;
    flex-direction: column;
    gap: 1rem;
  }
  .cg-head {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 1rem;
  }
  .cg-kicker {
    font-size: 0.68rem;
    letter-spacing: 0.14em;
    color: rgb(var(--pal-4aeff7));
  }
  .cg-title {
    margin-top: 0.25rem;
    font-size: 1.25rem;
    letter-spacing: 0.14em;
    color: rgb(var(--pal-e8ecf1, 232 236 241));
  }
  .cg-close {
    cursor: pointer;
    padding: 0.45rem 0.8rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-3a4a62));
    background: rgb(var(--pal-0d1520));
    color: rgb(var(--pal-e8ecf1, 232 236 241));
    font-size: 0.72rem;
  }
  .cg-lead {
    font-size: 0.86rem;
    line-height: 1.55;
    color: rgb(var(--pal-cbd5e1, 203 213 225));
  }
  .cg-facts {
    display: flex;
    flex-wrap: wrap;
    gap: 0.8rem;
    font-size: 0.72rem;
    padding: 0.55rem 0.75rem;
    border-radius: 6px;
    background: rgb(var(--pal-05070c));
    border: 1px solid rgb(var(--pal-223048));
    color: rgb(var(--pal-94a3b8, 148 163 184));
  }
  .cg-form {
    display: flex;
    flex-direction: column;
    gap: 0.45rem;
  }
  .cg-label {
    font-size: 0.68rem;
    letter-spacing: 0.1em;
    color: rgb(var(--pal-94a3b8, 148 163 184));
  }
  .cg-row {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
  }
  .cg-input {
    flex: 1 1 260px;
    padding: 0.55rem 0.75rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-3a4a62));
    background: rgb(var(--pal-05070c));
    color: rgb(var(--pal-e8ecf1, 232 236 241));
    font-size: 0.8rem;
  }
  .cg-submit {
    cursor: pointer;
    padding: 0.55rem 0.9rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-00e5ff));
    background: rgb(var(--pal-00e5ff) / 0.16);
    color: rgb(var(--pal-00e5ff));
    font-size: 0.74rem;
  }
  .cg-clear {
    cursor: pointer;
    padding: 0.55rem 0.8rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-f59e0b) / 0.5);
    background: transparent;
    color: rgb(var(--pal-f59e0b));
    font-size: 0.74rem;
  }
  .cg-msg {
    font-size: 0.74rem;
    color: rgb(var(--pal-f59e0b));
  }
  .cg-foot {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
    padding-top: 0.65rem;
    border-top: 1px solid rgb(var(--pal-223048));
    font-size: 0.74rem;
    color: rgb(var(--pal-94a3b8, 148 163 184));
  }
  .cg-notary {
    cursor: pointer;
    padding: 0.45rem 0.85rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-10b981) / 0.6);
    background: rgb(var(--pal-10b981) / 0.14);
    color: rgb(var(--pal-34d399));
    font-size: 0.72rem;
  }
</style>
