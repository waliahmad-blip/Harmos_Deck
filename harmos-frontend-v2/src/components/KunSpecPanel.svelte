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
  let motionPaused = $state(false);

  const laneTotal = $derived(kun.lanes ?? ref.lanes);
  const coneCovered = 56;
  const coneWidth = $derived(Math.round((Math.min(coneCovered, laneTotal) / Math.max(1, laneTotal)) * 320));

  async function copyPoly(): Promise<void> {
    if (!kun.fieldPolynomial) return;
    if (await copyText(kun.fieldPolynomial)) {
      copiedPoly = true;
      setTimeout(() => (copiedPoly = false), 1800);
    }
  }

  function toggleMotion(): void {
    motionPaused = !motionPaused;
  }
</script>

<section
  class="ksp-card hud-panel amber glass-2 edge-hl"
  class:motion-paused={motionPaused}
  aria-label="KUN-2000 development specification"
>
  <span class="eh-t" aria-hidden="true"></span>
  <span class="eh-b" aria-hidden="true"></span>
  <div class="ksp-ambient" aria-hidden="true"></div>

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
      <button type="button" class="ksp-motion mono" onclick={toggleMotion} aria-pressed={motionPaused}>
        {motionPaused ? "RESUME MOTION" : "PAUSE MOTION"}
      </button>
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

    <div class="ksp-blueprint">
      <div class="ksp-bp-rail mono">
        <span>SPONGE ARCHITECTURE BLUEPRINT · {kun.spongeId || ref.spongeId} ({ref.digestId})</span>
        <span class="text-amber">12-ROUND CONE: 56 / {laneTotal} LANES · DIGEST UNDER REVISION</span>
      </div>
      <svg viewBox="0 0 760 112" class="ksp-bp-svg" role="img" aria-label="Sponge lane geometry and squeeze schematic for KUN-2000">
        <defs>
          <marker id="ksp-arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 0 L 8 4 L 0 8 Z" fill="rgb(var(--pal-f59e0b))" />
          </marker>
        </defs>

        <g transform="translate(22 18)">
          <text x="0" y="10" class="ksp-bp-k">SPONGE STATE ({laneTotal} LANES · CAPACITY {kun.capacityBits} BITS)</text>
          <rect x="0" y="18" width="320" height="34" rx="4" class="ksp-lane-bg" />
          <rect x="0" y="18" width={coneWidth} height="34" rx="4" class="ksp-lane-cone" />
          <line x1={coneWidth} y1="14" x2={coneWidth} y2="56" class="ksp-cone-cut" />
          <text x="8" y="39" class="ksp-bp-v">56-LANE CONE</text>
          <text x="312" y="39" text-anchor="end" class="ksp-bp-dim">{Math.max(0, laneTotal - coneCovered)} UNCOVERED</text>
          <text x="0" y="70" class="ksp-bp-note">DIFFUSION LAYER UNDER STRUCTURAL REVISION (NOT CLAIMABLE)</text>
        </g>

        <line x1="354" y1="53" x2="416" y2="53" class="ksp-flow-link" marker-end="url(#ksp-arrow)" />

        <g transform="translate(422 22)">
          <rect width="144" height="62" rx="5" class="ksp-box" />
          <text x="72" y="22" text-anchor="middle" class="ksp-bp-k">SQUEEZE BANK</text>
          <text x="72" y="40" text-anchor="middle" class="ksp-bp-big">{kun.squeezes} SQUEEZES</text>
          <text x="72" y="54" text-anchor="middle" class="ksp-bp-dim">DEGREE {kun.degree} · q={kun.q}</text>
        </g>

        <line x1="566" y1="53" x2="612" y2="53" class="ksp-flow-link" marker-end="url(#ksp-arrow)" />

        <g transform="translate(618 22)">
          <rect width="122" height="62" rx="5" class="ksp-box amber" />
          <text x="61" y="22" text-anchor="middle" class="ksp-bp-k">OUTPUT REGISTER</text>
          <text x="61" y="40" text-anchor="middle" class="ksp-bp-big amber">{kun.outputBytes} B</text>
          <text x="61" y="54" text-anchor="middle" class="ksp-bp-dim">n0={kun.n0}</text>
        </g>
      </svg>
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
  .ksp-card { position: relative; overflow: hidden; overflow: clip; padding: 1.25rem 1.35rem; display: flex; flex-direction: column; gap: 0.95rem; background-image: repeating-linear-gradient(0deg, transparent 0 3px, rgb(var(--pal-94a3b8) / 0.012) 3px 4px); isolation: isolate; }
  .ksp-card > :not(.ksp-ambient) { position: relative; z-index: 1; }
  .ksp-ambient { position: absolute; inset: -30% -10% auto; height: 44%; pointer-events: none; background: radial-gradient(ellipse, rgb(var(--pal-f59e0b) / 0.07), transparent 68%); animation: ksp-ambient-breathe 7.4s ease-in-out infinite; }
  .ksp-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-start; gap: 0.75rem; }
  .ksp-title { margin-top: 0.25rem; font-size: 1.15rem; letter-spacing: 0.14em; }
  .ksp-badges { display: flex; flex-wrap: wrap; align-items: center; gap: 0.45rem; }
  .ksp-motion { min-height: 30px; padding: 0.32rem 0.56rem; color: var(--ink-dim); background: rgb(var(--pal-05070c) / 0.72); border: 1px solid rgb(var(--pal-223048)); border-radius: 5px; cursor: pointer; font-size: 0.58rem; letter-spacing: 0.07em; }
  .ksp-motion:hover { color: var(--ink); border-color: rgb(var(--pal-f59e0b) / 0.6); }
  .ksp-banner { display: flex; align-items: center; gap: 0.55rem; padding: 0.7rem 0.9rem; border-radius: 8px; border: 1px solid rgb(var(--pal-f59e0b) / 0.45); color: var(--amber); font-size: 0.78rem; }
  .ksp-blueprint { border: 1px solid rgb(var(--pal-223048)); border-radius: 6px; background: rgb(var(--pal-05070c) / 0.84); overflow: hidden; }
  .ksp-bp-rail { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 0.4rem; padding: 0.44rem 0.7rem; border-bottom: 1px solid rgb(var(--pal-223048)); font-size: 0.56rem; letter-spacing: 0.08em; color: var(--ink-faint); }
  .ksp-bp-svg { width: 100%; height: auto; display: block; }
  .ksp-bp-k { fill: rgb(var(--pal-94a3b8)); font-family: monospace; font-size: 7.5px; letter-spacing: 0.07em; }
  .ksp-bp-v { fill: rgb(var(--pal-05070c)); font-family: monospace; font-size: 8.5px; font-weight: 800; }
  .ksp-bp-big { fill: rgb(var(--pal-4aeff7)); font-family: monospace; font-size: 11px; font-weight: 800; }
  .ksp-bp-big.amber { fill: rgb(var(--pal-f59e0b)); }
  .ksp-bp-dim { fill: rgb(var(--pal-94a3b8)); font-family: monospace; font-size: 7.5px; }
  .ksp-bp-note { fill: rgb(var(--pal-f59e0b)); font-family: monospace; font-size: 7px; letter-spacing: 0.06em; }
  .ksp-lane-bg { fill: rgb(var(--pal-080e16)); stroke: rgb(var(--pal-3a4a62)); stroke-width: 1.2; }
  .ksp-lane-cone { fill: rgb(var(--pal-f59e0b) / 0.82); animation: ksp-cone-pulse 3.4s ease-in-out infinite; }
  .ksp-cone-cut { stroke: rgb(var(--pal-ef4444)); stroke-width: 1.5; stroke-dasharray: 3 2; }
  .ksp-flow-link { stroke: rgb(var(--pal-f59e0b) / 0.75); stroke-width: 1.8; stroke-dasharray: 5 5; animation: ksp-squeeze-flow 1.6s linear infinite; }
  .ksp-box { fill: rgb(var(--pal-080e16)); stroke: rgb(var(--pal-4aeff7) / 0.45); stroke-width: 1.2; }
  .ksp-box.amber { stroke: rgb(var(--pal-f59e0b) / 0.65); }
  .ksp-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(185px, 1fr)); gap: 0.55rem; }
  .ksp-cell { padding: 0.6rem 0.75rem; border-radius: 6px; border: 1px solid rgb(var(--pal-223048)); display: flex; flex-direction: column; gap: 0.2rem; transition: border-color 180ms ease; }
  .ksp-cell:hover { border-color: rgb(var(--pal-4aeff7) / 0.45); }
  .ksp-cell span { font-size: 0.64rem; color: var(--ink-faint); text-transform: uppercase; letter-spacing: 0.08em; }
  .ksp-cell strong { font-size: 0.8rem; color: var(--ink); }
  .ksp-poly { padding: 0.65rem 0.85rem; border-radius: 6px; border: 1px solid rgb(var(--pal-4aeff7) / 0.28); font-size: 0.75rem; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 0.65rem; }
  .ksp-poly-label { font-size: 0.66rem; letter-spacing: 0.1em; color: var(--ink-faint); }
  .ksp-poly code { flex: 1 1 260px; color: var(--proof); overflow-wrap: anywhere; }
  .ksp-unavail { padding: 0.85rem; border-radius: 8px; border: 1px solid rgb(var(--pal-f59e0b) / 0.45); color: var(--amber); font-size: 0.78rem; }
  .motion-paused *, .motion-paused *::before, .motion-paused *::after { animation-play-state: paused !important; }
  @keyframes ksp-squeeze-flow { to { stroke-dashoffset: -20; } }
  @keyframes ksp-cone-pulse { 0%, 100% { opacity: 0.7; } 50% { opacity: 1; } }
  @keyframes ksp-ambient-breathe { 0%, 100% { transform: translateX(-3%) scale(0.95); opacity: 0.5; } 50% { transform: translateX(3%) scale(1.06); opacity: 0.95; } }
  @media (prefers-reduced-motion: reduce) {
    .ksp-card *, .ksp-card *::before, .ksp-card *::after { animation: none !important; transition-duration: 0.01ms !important; }
  }
</style>
