<script lang="ts">
  import { copyText } from "../lib/ask.api";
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
  let copiedPoly = $state(false);

  async function copyPoly(): Promise<void> {
    if (!kun.fieldPolynomial) return;
    if (await copyText(kun.fieldPolynomial)) {
      copiedPoly = true;
      setTimeout(() => (copiedPoly = false), 1800);
    }
  }
</script>

<section class="ksp-card hud-panel amber glass-2 edge-hl" aria-label="KUN-2000 development specification">
  <span class="eh-t" aria-hidden="true"></span>
  <span class="eh-b" aria-hidden="true"></span>

  <header class="ksp-head">
    <div>
      <div class="micro">KUN-2000 DEVELOPMENT SPECIFICATION · REF COMMIT {ref.commit}</div>
      <h2 class="ksp-title font-display spectral-text">{kun.profileId || ref.profileId}</h2>
    </div>
    <div class="ksp-badges">
      <ProvChip source={provSource} title={errorDetail || "GET /v1/kun/claim-status"} />
      <span class="badge badge-proof mono">{kun.status}</span>
      <span class="badge badge-amber mono">claimable: {String(kun.claimable)}</span>
      <span class="badge badge-amber mono">{ref.digestStatus}</span>
    </div>
  </header>

  <div class="hud-rule"></div>

  {#if kun.available}
    <div class="ksp-banner glass mono">
      <span class="pulse-dot amber q-sync"></span>
      <span>
        floor {kun.floorQuantumBits} quantum bits - ledger {kun.quantumBits} (arithmetic, IN DEVELOPMENT, {ref.digestStatus}, not a claim) · classical {kun.classicalBits}
      </span>
    </div>

    <div class="ksp-grid mono">
      <div class="ksp-cell glass"><span>Profile ID</span><strong>{kun.profileId}</strong></div>
      <div class="ksp-cell glass"><span>Status</span><strong class="text-amber">{kun.status}</strong></div>
      <div class="ksp-cell glass"><span>Digest Status</span><strong class="text-amber">{ref.digestStatus}</strong></div>
      <div class="ksp-cell glass"><span>Quantum Floor</span><strong class="text-proof">{kun.floorQuantumBits} bits</strong></div>
      <div class="ksp-cell glass"><span>Quantum Ledger</span><strong class="text-amber">{kun.quantumBits} bits (arithmetic)</strong></div>
      <div class="ksp-cell glass"><span>Classical Bits</span><strong>{kun.classicalBits}</strong></div>
      <div class="ksp-cell glass"><span>Extension Degree</span><strong>{kun.degree}</strong></div>
      <div class="ksp-cell glass"><span>Sponge ID</span><strong class="text-proof">{kun.spongeId}</strong></div>
      <div class="ksp-cell glass"><span>Lanes</span><strong>{kun.lanes}</strong></div>
      <div class="ksp-cell glass"><span>Capacity</span><strong>{kun.capacityBits} bits</strong></div>
      <div class="ksp-cell glass"><span>Squeezes / Output</span><strong>{kun.squeezes} / {kun.outputBytes} B</strong></div>
      <div class="ksp-cell glass"><span>Queries (q / n0)</span><strong>{kun.q} / {kun.n0}</strong></div>
      <div class="ksp-cell glass"><span>Verifier Built</span><strong>{String(kun.verifierBuilt)}</strong></div>
      <div class="ksp-cell glass"><span>Prototype Verifier</span><strong class="text-intel">{String(kun.prototypeVerifier)}</strong></div>
      <div class="ksp-cell glass"><span>Benchmarks Exist</span><strong>{String(kun.benchmarksExist)}</strong></div>
    </div>

    <div class="ksp-poly glass mono">
      <span class="ksp-poly-label">FIELD POLYNOMIAL</span>
      <code>{kun.fieldPolynomial || "NOT REPORTED"}</code>
      {#if kun.fieldPolynomial}
        <button type="button" class="btn-ghost proof btn-sm mono" onclick={copyPoly}>
          {copiedPoly ? "COPIED" : "COPY"}
        </button>
      {/if}
    </div>
  {:else}
    <div class="ksp-unavail glass mono" role="status">
      KUN-2000 block reported UNAVAILABLE by live API ({errorDetail || "module unavailable or gateway offline"}). No values fabricated.
    </div>
  {/if}
</section>

<style>
  .ksp-card {
    padding: 1.25rem 1.35rem;
    display: flex;
    flex-direction: column;
    gap: 0.95rem;
    animation: hud-in 380ms ease-out both;
  }
  .ksp-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: flex-start;
    gap: 0.75rem;
  }
  .ksp-title {
    margin-top: 0.25rem;
    font-size: 1.15rem;
    letter-spacing: 0.14em;
  }
  .ksp-badges {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.45rem;
  }
  .ksp-banner {
    display: flex;
    align-items: center;
    gap: 0.55rem;
    padding: 0.7rem 0.9rem;
    border-radius: 8px;
    border: 1px solid rgb(var(--pal-f59e0b) / 0.45);
    color: var(--amber);
    font-size: 0.78rem;
  }
  .ksp-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(185px, 1fr));
    gap: 0.55rem;
  }
  .ksp-cell {
    padding: 0.6rem 0.75rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-223048));
    display: flex;
    flex-direction: column;
    gap: 0.2rem;
    transition: border-color 180ms ease;
  }
  .ksp-cell:hover {
    border-color: rgb(var(--pal-4aeff7) / 0.45);
  }
  .ksp-cell span {
    font-size: 0.64rem;
    color: var(--ink-faint);
    text-transform: uppercase;
    letter-spacing: 0.08em;
  }
  .ksp-cell strong {
    font-size: 0.8rem;
    color: var(--ink);
  }
  .ksp-poly {
    padding: 0.65rem 0.85rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-4aeff7) / 0.28);
    font-size: 0.75rem;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.65rem;
  }
  .ksp-poly-label {
    font-size: 0.66rem;
    letter-spacing: 0.1em;
    color: var(--ink-faint);
  }
  .ksp-poly code {
    flex: 1 1 260px;
    color: var(--proof);
    overflow-wrap: anywhere;
  }
  .ksp-unavail {
    padding: 0.85rem;
    border-radius: 8px;
    border: 1px solid rgb(var(--pal-f59e0b) / 0.45);
    color: var(--amber);
    font-size: 0.78rem;
  }
  @media (prefers-reduced-motion: reduce) {
    .ksp-card { animation: none !important; }
  }
</style>
