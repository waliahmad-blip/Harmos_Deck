<script lang="ts">
  import { api } from "../lib/api";
  import { gate } from "../lib/gateState.svelte";
  import { consoleState } from "../lib/suiteState.svelte";
  import { SECTOR_PROFILES } from "../lib/consoleRoutes";
  import { KUN_SPEC_PROVENANCE } from "../lib/kunNumbers";
  import PasskeySignIn from "./PasskeySignIn.svelte";

  const activeSector = $derived(
    SECTOR_PROFILES.find((s) => s.id === consoleState.sector) ?? SECTOR_PROFILES[0]
  );

  function openClearance(): void {
    gate.lockOpen = true;
  }

  function signOut(): void {
    api.clearToken();
    gate.unlocked = false;
  }
</script>

<section class="ps-card" aria-label="Operator profile and session clearance">
  <header class="ps-head">
    <div>
      <div class="ps-kicker mono">OPERATOR PROFILE & CLEARANCE</div>
      <h2 class="ps-title font-display">SESSION IDENTITY</h2>
    </div>
    <span class="ps-pill mono">{gate.unlocked ? "BEARER ACTIVE" : "READ-ONLY OBSERVER"}</span>
  </header>

  <div class="ps-grid mono">
    <div class="ps-row"><span>Project</span><strong>{KUN_SPEC_PROVENANCE.projectName}</strong></div>
    <div class="ps-row"><span>Company</span><strong>{KUN_SPEC_PROVENANCE.companyName} ({KUN_SPEC_PROVENANCE.companyJurisdiction})</strong></div>
    <div class="ps-row"><span>Console Depth</span><strong>{consoleState.depthRole}</strong></div>
    <div class="ps-row"><span>Active Sector</span><strong>{activeSector.label}</strong></div>
    <div class="ps-row"><span>Sector Scope</span><strong>{activeSector.scope}</strong></div>
    <div class="ps-row"><span>Code / Whitepaper Licence</span><strong>{KUN_SPEC_PROVENANCE.codeLicence} / {KUN_SPEC_PROVENANCE.whitepaperLicence} ({KUN_SPEC_PROVENANCE.whitepaperId})</strong></div>
  </div>

  <div class="ps-actions">
    <button type="button" class="ps-btn mono" data-nav onclick={openClearance}>OPEN CLEARANCE GATE</button>
    {#if gate.unlocked}
      <button type="button" class="ps-btn ps-warn mono" onclick={signOut}>CLEAR OPERATOR SESSION</button>
    {/if}
  </div>

  <div class="ps-passkey">
    <PasskeySignIn />
  </div>
</section>

<style>
  .ps-card {
    padding: 1.1rem 1.2rem;
    border-radius: 10px;
    border: 1px solid rgb(var(--pal-4aeff7) / 0.28);
    background: rgb(var(--pal-080e16) / 0.92);
    display: flex;
    flex-direction: column;
    gap: 0.9rem;
  }
  .ps-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 0.75rem;
  }
  .ps-kicker {
    font-size: 0.68rem;
    letter-spacing: 0.14em;
    color: rgb(var(--pal-4aeff7));
  }
  .ps-title {
    margin-top: 0.2rem;
    font-size: 1rem;
    letter-spacing: 0.12em;
    color: rgb(var(--pal-e8ecf1, 232 236 241));
  }
  .ps-pill {
    font-size: 0.68rem;
    padding: 0.22rem 0.6rem;
    border-radius: 999px;
    border: 1px solid rgb(var(--pal-00e5ff) / 0.45);
    color: rgb(var(--pal-00e5ff));
    background: rgb(var(--pal-00e5ff) / 0.1);
  }
  .ps-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
    gap: 0.55rem;
  }
  .ps-row {
    padding: 0.6rem 0.75rem;
    border-radius: 6px;
    background: rgb(var(--pal-05070c));
    border: 1px solid rgb(var(--pal-223048));
    display: flex;
    flex-direction: column;
    gap: 0.2rem;
  }
  .ps-row span {
    font-size: 0.66rem;
    color: rgb(var(--pal-94a3b8, 148 163 184));
    text-transform: uppercase;
  }
  .ps-row strong {
    font-size: 0.78rem;
    color: rgb(var(--pal-e8ecf1, 232 236 241));
  }
  .ps-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 0.55rem;
  }
  .ps-btn {
    cursor: pointer;
    padding: 0.48rem 0.85rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-00e5ff) / 0.5);
    background: rgb(var(--pal-00e5ff) / 0.14);
    color: rgb(var(--pal-00e5ff));
    font-size: 0.72rem;
  }
  .ps-warn {
    border-color: rgb(var(--pal-f59e0b) / 0.55);
    background: rgb(var(--pal-f59e0b) / 0.12);
    color: rgb(var(--pal-f59e0b));
  }
</style>
