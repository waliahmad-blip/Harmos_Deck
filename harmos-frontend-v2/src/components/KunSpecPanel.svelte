<script lang="ts">
  import { KUN_SPEC_PROVENANCE } from "../lib/kunNumbers";
  import type { NormalizedKun2000 } from "../lib/claimStatusNormalizer";
  import ProvChip from "./ProvChip.svelte";

  let {
    kun,
    provSource = "mock",
    errorDetail = "",
  }: {
    kun: NormalizedKun2000;
    provSource?: "live" | "sim" | "mock" | "error";
    errorDetail?: string;
  } = $props();

  const ref = KUN_SPEC_PROVENANCE.kun2000Reference;
</script>

<section class="ksp-card" aria-label="KUN-2000 development specification">
  <header class="ksp-head">
    <div>
      <div class="ksp-kicker mono">KUN-2000 DEVELOPMENT SPECIFICATION · REF COMMIT {ref.commit}</div>
      <h2 class="ksp-title font-display">{kun.profileId || ref.profileId}</h2>
    </div>
    <div class="ksp-badges">
      <ProvChip source={provSource} title={errorDetail || "GET /v1/kun/claim-status"} />
      <span class="ksp-pill mono">{kun.status}</span>
      <span class="ksp-pill ksp-warn mono">claimable: {String(kun.claimable)}</span>
    </div>
  </header>

  {#if kun.available}
    <p class="ksp-banner mono">
      floor {kun.floorQuantumBits} quantum bits - ledger {kun.quantumBits} (arithmetic, IN DEVELOPMENT, not a claim) · classical {kun.classicalBits}
    </p>

    <div class="ksp-grid mono">
      <div class="ksp-cell"><span>Profile ID</span><strong>{kun.profileId}</strong></div>
      <div class="ksp-cell"><span>Status</span><strong>{kun.status}</strong></div>
      <div class="ksp-cell"><span>Quantum Floor</span><strong>{kun.floorQuantumBits} bits</strong></div>
      <div class="ksp-cell"><span>Quantum Ledger</span><strong>{kun.quantumBits} bits (arithmetic)</strong></div>
      <div class="ksp-cell"><span>Classical Bits</span><strong>{kun.classicalBits}</strong></div>
      <div class="ksp-cell"><span>Extension Degree</span><strong>{kun.degree}</strong></div>
      <div class="ksp-cell"><span>Sponge ID</span><strong>{kun.spongeId}</strong></div>
      <div class="ksp-cell"><span>Lanes</span><strong>{kun.lanes}</strong></div>
      <div class="ksp-cell"><span>Capacity</span><strong>{kun.capacityBits} bits</strong></div>
      <div class="ksp-cell"><span>Squeezes / Output</span><strong>{kun.squeezes} / {kun.outputBytes} B</strong></div>
      <div class="ksp-cell"><span>Queries (q / n0)</span><strong>{kun.q} / {kun.n0}</strong></div>
      <div class="ksp-cell"><span>Verifier Built</span><strong>{String(kun.verifierBuilt)}</strong></div>
      <div class="ksp-cell"><span>Prototype Verifier</span><strong>{String(kun.prototypeVerifier)}</strong></div>
      <div class="ksp-cell"><span>Benchmarks Exist</span><strong>{String(kun.benchmarksExist)}</strong></div>
    </div>

    <div class="ksp-poly mono">
      <span>Field Polynomial:</span>
      <code>{kun.fieldPolynomial || "NOT REPORTED"}</code>
    </div>
  {:else}
    <div class="ksp-unavail mono" role="status">
      KUN-2000 block reported UNAVAILABLE by live API ({errorDetail || "module unavailable or gateway offline"}). No values fabricated.
    </div>
  {/if}
</section>

<style>
  .ksp-card {
    padding: 1.1rem 1.2rem;
    border-radius: 10px;
    border: 1px dashed rgb(var(--pal-f59e0b) / 0.55);
    background: rgb(var(--pal-080e16) / 0.92);
    display: flex;
    flex-direction: column;
    gap: 0.9rem;
  }
  .ksp-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: flex-start;
    gap: 0.75rem;
  }
  .ksp-kicker {
    font-size: 0.68rem;
    letter-spacing: 0.14em;
    color: rgb(var(--pal-f59e0b));
  }
  .ksp-title {
    margin-top: 0.2rem;
    font-size: 1.05rem;
    letter-spacing: 0.1em;
    color: rgb(var(--pal-e8ecf1, 232 236 241));
  }
  .ksp-badges {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.45rem;
  }
  .ksp-pill {
    font-size: 0.68rem;
    padding: 0.2rem 0.55rem;
    border-radius: 999px;
    border: 1px solid rgb(var(--pal-4aeff7) / 0.4);
    color: rgb(var(--pal-4aeff7));
    background: rgb(var(--pal-4aeff7) / 0.1);
  }
  .ksp-warn {
    border-color: rgb(var(--pal-f59e0b) / 0.55);
    color: rgb(var(--pal-f59e0b));
    background: rgb(var(--pal-f59e0b) / 0.12);
  }
  .ksp-banner {
    padding: 0.65rem 0.85rem;
    border-radius: 8px;
    border: 1px solid rgb(var(--pal-f59e0b) / 0.4);
    background: rgb(var(--pal-05070c));
    color: rgb(var(--pal-f59e0b));
    font-size: 0.78rem;
  }
  .ksp-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
    gap: 0.55rem;
  }
  .ksp-cell {
    padding: 0.55rem 0.7rem;
    border-radius: 6px;
    background: rgb(var(--pal-05070c));
    border: 1px solid rgb(var(--pal-223048));
    display: flex;
    flex-direction: column;
    gap: 0.18rem;
  }
  .ksp-cell span {
    font-size: 0.66rem;
    color: rgb(var(--pal-94a3b8, 148 163 184));
    text-transform: uppercase;
    letter-spacing: 0.08em;
  }
  .ksp-cell strong {
    font-size: 0.8rem;
    color: rgb(var(--pal-e8ecf1, 232 236 241));
  }
  .ksp-poly {
    padding: 0.55rem 0.75rem;
    border-radius: 6px;
    background: rgb(var(--pal-05070c));
    border: 1px solid rgb(var(--pal-223048));
    font-size: 0.75rem;
    color: rgb(var(--pal-cbd5e1, 203 213 225));
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
  }
  .ksp-poly code {
    color: rgb(var(--pal-4aeff7));
    overflow-wrap: anywhere;
  }
  .ksp-unavail {
    padding: 0.8rem;
    border-radius: 8px;
    background: rgb(var(--pal-05070c));
    border: 1px solid rgb(var(--pal-f59e0b) / 0.4);
    color: rgb(var(--pal-f59e0b));
    font-size: 0.78rem;
  }
</style>
