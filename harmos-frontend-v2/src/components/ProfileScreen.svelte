<script lang="ts">
  import { api } from "../lib/api";
  import { gate } from "../lib/gateState.svelte";
  import { consoleState } from "../lib/suiteState.svelte";
  import { SECTOR_PROFILES, type SectorProfileId } from "../lib/consoleRoutes";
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

  function pickSector(id: SectorProfileId): void {
    consoleState.setSector(id);
  }
</script>

<section class="ps-card hud-panel proof glass-2 edge-hl" aria-label="Operator profile and session clearance">
  <span class="eh-t" aria-hidden="true"></span>
  <span class="eh-b" aria-hidden="true"></span>

  <header class="ps-head">
    <div>
      <div class="micro">OPERATOR PROFILE & CLEARANCE</div>
      <h2 class="ps-title font-display spectral-text">SESSION IDENTITY</h2>
    </div>
    <span class="badge mono" class:badge-intel={gate.unlocked} class:badge-amber={!gate.unlocked}>
      {gate.unlocked ? "BEARER ACTIVE" : "READ-ONLY OBSERVER"}
    </span>
  </header>

  <div class="hud-rule"></div>

  <div class="ps-grid mono">
    <div class="ps-row glass"><span>Project</span><strong>{KUN_SPEC_PROVENANCE.projectName}</strong></div>
    <div class="ps-row glass"><span>Company</span><strong>{KUN_SPEC_PROVENANCE.companyName} ({KUN_SPEC_PROVENANCE.companyJurisdiction})</strong></div>
    <div class="ps-row glass"><span>Console Depth</span><strong class="text-proof">{consoleState.depthRole}</strong></div>
    <div class="ps-row glass"><span>Active Sector</span><strong>{activeSector.label}</strong></div>
    <div class="ps-row glass"><span>Code Licence</span><strong>{KUN_SPEC_PROVENANCE.codeLicence}</strong></div>
    <div class="ps-row glass"><span>Whitepaper</span><strong>{KUN_SPEC_PROVENANCE.whitepaperId} ({KUN_SPEC_PROVENANCE.whitepaperLicence})</strong></div>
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
  .ps-card {
    padding: 1.25rem 1.35rem;
    display: flex;
    flex-direction: column;
    gap: 1rem;
  }
  .ps-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 0.75rem;
  }
  .ps-title {
    margin-top: 0.2rem;
    font-size: 1.1rem;
    letter-spacing: 0.14em;
  }
  .ps-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(230px, 1fr));
    gap: 0.55rem;
  }
  .ps-row {
    padding: 0.6rem 0.75rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-223048));
    display: flex;
    flex-direction: column;
    gap: 0.2rem;
  }
  .ps-row span {
    font-size: 0.64rem;
    color: var(--ink-faint);
    text-transform: uppercase;
  }
  .ps-row strong {
    font-size: 0.78rem;
    color: var(--ink);
  }
  .ps-sec-label {
    font-size: 0.66rem;
    letter-spacing: 0.12em;
    color: var(--ink-faint);
    margin-bottom: 0.45rem;
  }
  .ps-sec-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 0.6rem;
  }
  .ps-sec-card {
    cursor: pointer;
    text-align: left;
    padding: 0.75rem 0.85rem;
    border-radius: 8px;
    border: 1px solid rgb(var(--pal-223048));
    display: flex;
    flex-direction: column;
    gap: 0.28rem;
  }
  .ps-sec-card strong { font-size: 0.76rem; color: var(--ink); }
  .ps-sec-card span { font-size: 0.7rem; color: var(--ink-dim); line-height: 1.45; }
  .ps-sec-card.active-sec {
    border-color: var(--proof);
    background: rgb(var(--pal-00e5ff) / 0.1);
  }
  .ps-sec-card.active-sec strong { color: var(--proof); }
  .ps-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 0.55rem;
  }
</style>
