<script lang="ts">
  import { copyText } from "../lib/ask.api";
  import { KUN_SPEC_PROVENANCE, KUN_WIDE_DIGEST_V2_RECORDS } from "../lib/kunNumbers";
  import type { NormalizedKun2000, NormalizedKun10000 } from "../lib/claimStatusNormalizer";
  import ProvChip from "./ProvChip.svelte";

  let {
    kun,
    kun10000 = null,
    provSource = "mock",
    errorDetail = "",
  }: {
    kun: NormalizedKun2000;
    kun10000?: NormalizedKun10000 | null;
    provSource?: "live" | "sim" | "mock" | "error";
    errorDetail?: string;
  } = $props();

  const ref = KUN_SPEC_PROVENANCE.kun2000Reference;
  let copiedPoly = $state(false);
  let copiedPoly10k = $state(false);
  let motionPaused = $state(false);

  const activeSpongeId = $derived.by(() => {
    if (!kun.spongeId || kun.spongeId === "HARMOS-W6144-v1") return ref.spongeId;
    return kun.spongeId;
  });

  const activeProfileId = $derived.by(() => {
    if (!kun.profileId || kun.profileId === "HARMOS-2000-v1") return ref.profileId;
    return kun.profileId;
  });

  async function copyPoly(): Promise<void> {
    if (!kun.fieldPolynomial) return;
    if (await copyText(kun.fieldPolynomial)) {
      copiedPoly = true;
      setTimeout(() => (copiedPoly = false), 1800);
    }
  }

  async function copyPoly10k(): Promise<void> {
    if (!kun10000?.fieldPolynomial) return;
    if (await copyText(kun10000.fieldPolynomial)) {
      copiedPoly10k = true;
      setTimeout(() => (copiedPoly10k = false), 1800);
    }
  }

  function toggleMotion(): void {
    motionPaused = !motionPaused;
  }
</script>

<section
  class="ksp-card hud-panel amber glass-2 edge-hl"
  class:motion-paused={motionPaused}
  aria-label="HARMOS-2000 and wide-digest v2 development specification"
>
  <span class="eh-t" aria-hidden="true"></span>
  <span class="eh-b" aria-hidden="true"></span>
  <div class="ksp-ambient" aria-hidden="true"></div>

  <header class="ksp-head">
    <div>
      <div class="micro">HARMOS DEVELOPMENT SPECIFICATION · REF COMMIT {ref.commit}</div>
      <h2 class="ksp-title font-display spectral-text">{activeProfileId} · {activeSpongeId}</h2>
    </div>
    <div class="ksp-badges">
      <ProvChip source={provSource} title={errorDetail || "GET /v1/kun/claim-status"} />
      <span class="badge badge-proof mono">{kun.status || ref.status}</span>
      <span class="badge badge-amber mono">claimable: {String(kun.claimable)}</span>
      <button type="button" class="ksp-motion mono" onclick={toggleMotion} aria-pressed={motionPaused}>
        {motionPaused ? "RESUME MOTION" : "PAUSE MOTION"}
      </button>
    </div>
  </header>

  <div class="hud-rule"></div>

  {#if kun.available}
    <div class="ksp-banner mono">
      <span class="pulse-dot amber q-sync"></span>
      <span>
        floor {kun.floorQuantumBits} quantum bits - ledger {kun.quantumBits} (arithmetic, IN DEVELOPMENT, claimable: false, not a claim) · classical {kun.classicalBits}
      </span>
    </div>

    <div class="ksp-blueprint">
      <div class="ksp-bp-rail mono">
        <span>PROFILE SPECIFICATION · {activeSpongeId} ({ref.laneCoverage} LANES)</span>
        <span class="text-amber">IN DEVELOPMENT, claimable: false</span>
      </div>
      <svg viewBox="0 0 760 116" class="ksp-bp-svg" role="img" aria-labelledby="ksp-svg-title ksp-svg-desc">
        <title id="ksp-svg-title">HARMOS-2000 v2 digest parameter schematic</title>
        <desc id="ksp-svg-desc">State lane register, squeeze parameter bank, and output register for HARMOS-W6144-v2.</desc>
        <defs>
          <marker id="ksp-arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 0 L 8 4 L 0 8 Z" fill="rgb(var(--pal-f59e0b))" />
          </marker>
        </defs>

        <g transform="translate(22 20)">
          <rect width="320" height="76" rx="5" class="ksp-box amber" />
          <text x="160" y="19" text-anchor="middle" class="ksp-bp-k">HASH ID · {activeSpongeId}</text>
          <rect x="20" y="27" width="280" height="10" rx="3" class="ksp-lane-bg" />
          <rect x="20" y="27" width="280" height="10" rx="3" class="ksp-lane-cone" />
          <text x="160" y="53" text-anchor="middle" class="ksp-bp-big amber">LANES {ref.laneCoverage} · {ref.rounds} ROUNDS</text>
          <text x="160" y="67" text-anchor="middle" class="ksp-bp-dim">IN DEVELOPMENT · CLAIMABLE: FALSE</text>
        </g>

        <line x1="350" y1="58" x2="414" y2="58" class="ksp-flow-link" marker-end="url(#ksp-arrow)" />

        <g transform="translate(422 20)">
          <rect width="146" height="76" rx="5" class="ksp-box" />
          <text x="73" y="22" text-anchor="middle" class="ksp-bp-k">PARAMETER BANK</text>
          <text x="73" y="45" text-anchor="middle" class="ksp-bp-big">{kun.squeezes ?? ref.squeezes} SQUEEZES</text>
          <text x="73" y="63" text-anchor="middle" class="ksp-bp-dim">DEGREE {kun.degree} · q={kun.q}</text>
        </g>

        <line x1="574" y1="58" x2="612" y2="58" class="ksp-flow-link" marker-end="url(#ksp-arrow)" />

        <g transform="translate(618 20)">
          <rect width="120" height="76" rx="5" class="ksp-box amber" />
          <text x="60" y="22" text-anchor="middle" class="ksp-bp-k">OUTPUT REGISTER</text>
          <text x="60" y="45" text-anchor="middle" class="ksp-bp-big amber">{ref.outputBits} b</text>
          <text x="60" y="63" text-anchor="middle" class="ksp-bp-dim">{kun.outputBytes ?? ref.outputBytes} B · n0={kun.n0}</text>
        </g>
      </svg>
    </div>

    <div class="ksp-grid mono">
      <div class="ksp-cell"><span>Profile ID</span><strong>{activeProfileId}</strong></div>
      <div class="ksp-cell"><span>Status</span><strong class="text-amber">IN DEVELOPMENT, claimable: false</strong></div>
      <div class="ksp-cell"><span>Hash ID</span><strong class="text-proof">{activeSpongeId}</strong></div>
      <div class="ksp-cell"><span>Quantum Floor</span><strong class="text-proof">{kun.floorQuantumBits} bits</strong></div>
      <div class="ksp-cell"><span>Quantum Ledger</span><strong class="text-amber">{kun.quantumBits} bits (unclaimable)</strong></div>
      <div class="ksp-cell"><span>Classical Bits</span><strong>{kun.classicalBits}</strong></div>
      <div class="ksp-cell"><span>Extension Degree</span><strong>{kun.degree}</strong></div>
      <div class="ksp-cell"><span>Lanes</span><strong>{ref.laneCoverage}</strong></div>
      <div class="ksp-cell"><span>Capacity / Output</span><strong>{kun.capacityBits ?? ref.capacityBits} / {ref.outputBits} bits</strong></div>
      <div class="ksp-cell"><span>Squeezes / Bytes</span><strong>{kun.squeezes ?? ref.squeezes} / {kun.outputBytes ?? ref.outputBytes} B</strong></div>
      <div class="ksp-cell"><span>Queries (q / n0)</span><strong>{kun.q} / {kun.n0}</strong></div>
      <div class="ksp-cell"><span>Verifier / Prototype</span><strong>{String(kun.verifierBuilt)} / <span class="text-intel">{String(kun.prototypeVerifier)}</span></strong></div>
      <div class="ksp-cell"><span>Benchmarks Exist</span><strong>{String(kun.benchmarksExist)}</strong></div>
    </div>

    <div class="ksp-poly mono">
      <span class="ksp-poly-label">FIELD POLYNOMIAL</span>
      <code>{kun.fieldPolynomial || "NOT REPORTED"}</code>
      {#if kun.fieldPolynomial}
        <button type="button" class="btn-ghost proof btn-sm mono" onclick={copyPoly}>
          {copiedPoly ? "COPIED" : "COPY"}
        </button>
      {/if}
    </div>
  {:else}
    <div class="ksp-unavail mono" role="status">
      HARMOS-2000 block reported UNAVAILABLE by live API ({errorDetail || "module unavailable or gateway offline"}). No values fabricated.
    </div>
  {/if}


  <div class="ksp-10k-section" aria-label="HARMOS-10000 live development specification">
    <div class="ksp-v2-head mono">
      <span>LIVE HARMOS-10000 PROFILE · GET /v1/kun/claim-status (kun_10000)</span>
      <span class="text-amber">{kun10000?.available ? `${kun10000.status} · claimable: ${String(kun10000.claimable)}` : "UNAVAILABLE"}</span>
    </div>
    {#if kun10000?.available}
      <div class="ksp-10k-body">
        <div class="ksp-grid mono">
          <div class="ksp-cell"><span>Profile ID</span><strong class="text-proof">{kun10000.profileId}</strong></div>
          <div class="ksp-cell"><span>Status</span><strong class="text-amber">{kun10000.status}</strong></div>
          <div class="ksp-cell"><span>Claimable</span><strong class="text-amber">{String(kun10000.claimable)}</strong></div>
          <div class="ksp-cell"><span>Verifier Built (impl. fact)</span><strong class:text-intel={kun10000.verifierBuilt} class:text-amber={!kun10000.verifierBuilt}>{kun10000.verifierBuilt ? "true (impl. fact, not grade)" : "false"}</strong></div>
          <div class="ksp-cell"><span>Prototype Verifier</span><strong class="text-amber">{String(kun10000.prototypeVerifier)}</strong></div>
          <div class="ksp-cell"><span>Benchmarks Exist</span><strong class:text-intel={kun10000.benchmarksExist} class:text-amber={!kun10000.benchmarksExist}>{kun10000.benchmarksExist ? "true (measured on one host, arithmetic, not a security claim)" : "false"}</strong></div>
          <div class="ksp-cell"><span>Quantum Floor</span><strong class="text-proof">{kun10000.floorQuantumBits} bits</strong></div>
          <div class="ksp-cell"><span>Quantum Ledger</span><strong class="text-amber">{kun10000.quantumBits} bits (unclaimable)</strong></div>
          <div class="ksp-cell"><span>Classical Bits</span><strong>{kun10000.classicalBits}</strong></div>
          <div class="ksp-cell"><span>Extension Degree</span><strong>{kun10000.degree}</strong></div>
          <div class="ksp-cell"><span>Sponge ID</span><strong class="text-proof">{kun10000.spongeId}</strong></div>
          <div class="ksp-cell"><span>Lanes</span><strong>{kun10000.lanes}</strong></div>
          <div class="ksp-cell"><span>Capacity</span><strong>{kun10000.capacityBits} bits</strong></div>
          <div class="ksp-cell"><span>Squeezes / Output</span><strong>{kun10000.squeezes} / {kun10000.outputBytes} B</strong></div>
          <div class="ksp-cell"><span>Queries (q / n0)</span><strong>{kun10000.q} / {kun10000.n0}</strong></div>
          <div class="ksp-cell"><span>Query Cap / Required</span><strong>{kun10000.queryCap} / {kun10000.requiredQueryCap}</strong></div>
        </div>
                {#if kun10000.pipelineRecord}
          <div class="ksp-10k-pipe mono" aria-label="HARMOS-10000 executed pipeline record">
            <div class="ksp-10k-pipe-head">
              <span>EXECUTED PIPELINE RECORD (kun_10000.pipeline_record)</span>
              <span class="text-intel">IMPLEMENTATION FACT · CLAIMABLE: FALSE</span>
            </div>
            <div class="ksp-grid">
              {#each Object.entries(kun10000.pipelineRecord) as [k, v]}
                <div class="ksp-cell">
                  <span>{k}</span>
                  <strong>{typeof v === "object" && v !== null ? JSON.stringify(v) : String(v)}</strong>
                </div>
              {/each}
            </div>
          </div>
        {/if}

        <div class="ksp-poly mono">
          <span class="ksp-poly-label">HARMOS-10000 FIELD POLYNOMIAL</span>
          <code>{kun10000.fieldPolynomial || "NOT REPORTED"}</code>
          {#if kun10000.fieldPolynomial}
            <button type="button" class="btn-ghost proof btn-sm mono" onclick={copyPoly10k}>
              {copiedPoly10k ? "COPIED" : "COPY"}
            </button>
          {/if}
        </div>
      </div>
    {:else}
      <div class="ksp-10k-unavail mono" role="status">
        kun_10000 block reported UNAVAILABLE by live API ({errorDetail || "awaiting gateway /v1/kun/claim-status"}). No values fabricated.
      </div>
    {/if}
  </div>

  <div class="ksp-v2-wrap">
    <div class="ksp-v2-head mono">
      <span>REGENERATED WIDE-DIGEST V2 RECORDS · COMMIT {ref.commit}</span>
      <span class="text-amber">IN DEVELOPMENT · CLAIMABLE: FALSE</span>
    </div>
    <div class="ksp-v2-scroll">
      <table class="ksp-v2-table mono">
        <thead>
          <tr>
            <th>Hash ID</th>
            <th>Profile</th>
            <th>Lanes</th>
            <th>Capacity</th>
            <th>Output</th>
            <th>Rounds</th>
            <th>Shift / Rot</th>
            <th>Ladder Strides</th>
            <th>Cone</th>
            <th>Lead8</th>
            <th>Avalanche</th>
          </tr>
        </thead>
        <tbody>
          {#each KUN_WIDE_DIGEST_V2_RECORDS as rec}
            <tr>
              <td class="text-proof">{rec.hashId}</td>
              <td>{rec.profileId}</td>
              <td>{rec.laneCoverage}</td>
              <td>{rec.capacityBits}</td>
              <td>{rec.outputDisplay}</td>
              <td>{rec.rounds}</td>
              <td>{rec.laneShift} / {rec.ladderRotation}</td>
              <td>[{rec.ladderStrides.join(",")}]</td>
              <td>{rec.cone}</td>
              <td>{rec.lead8Distinct}</td>
              <td class="text-intel">{rec.avalanchePct}</td>
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
  </div>
</section>

<style>
  .ksp-card { position: relative; overflow: hidden; overflow: clip; padding: 1.25rem 1.35rem; display: flex; flex-direction: column; gap: 0.95rem; background-image: repeating-linear-gradient(0deg, transparent 0 3px, rgb(var(--pal-94a3b8) / 0.012) 3px 4px); isolation: isolate; }
  .ksp-card > :not(.ksp-ambient) { position: relative; z-index: 1; }
  .ksp-ambient { position: absolute; inset: -30% -10% auto; height: 44%; pointer-events: none; background: radial-gradient(ellipse, rgb(var(--pal-f59e0b) / 0.07), transparent 68%); animation: ksp-ambient-breathe 7.4s ease-in-out infinite; }
  .ksp-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-start; gap: 0.75rem; }
  .ksp-title { margin-top: 0.25rem; font-size: 1.12rem; letter-spacing: 0.13em; }
  .ksp-badges { display: flex; flex-wrap: wrap; align-items: center; gap: 0.45rem; }
  .ksp-motion { min-height: 30px; padding: 0.32rem 0.56rem; color: var(--ink-dim); background: rgb(var(--pal-05070c) / 0.72); border: 1px solid rgb(var(--pal-223048)); border-radius: 5px; cursor: pointer; font-size: 0.58rem; letter-spacing: 0.07em; }
  .ksp-motion:hover { color: var(--ink); border-color: rgb(var(--pal-f59e0b) / 0.6); }
  .ksp-banner { display: flex; align-items: center; gap: 0.55rem; padding: 0.7rem 0.9rem; border-radius: 8px; background: rgb(var(--pal-05070c) / 0.68); border: 1px solid rgb(var(--pal-f59e0b) / 0.45); color: var(--amber); font-size: 0.76rem; line-height: 1.5; }
  .ksp-blueprint { border: 1px solid rgb(var(--pal-223048)); border-radius: 6px; background: rgb(var(--pal-05070c) / 0.84); overflow: hidden; }
  .ksp-bp-rail { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 0.4rem; padding: 0.44rem 0.7rem; border-bottom: 1px solid rgb(var(--pal-223048)); font-size: 0.56rem; letter-spacing: 0.08em; color: var(--ink-faint); }
  .ksp-bp-svg { width: 100%; height: auto; display: block; }
  .ksp-bp-k { fill: rgb(var(--pal-94a3b8)); font-family: monospace; font-size: 7.5px; letter-spacing: 0.07em; }
  .ksp-bp-big { fill: rgb(var(--pal-4aeff7)); font-family: monospace; font-size: 10.5px; font-weight: 800; }
  .ksp-bp-big.amber { fill: rgb(var(--pal-f59e0b)); }
  .ksp-bp-dim { fill: rgb(var(--pal-94a3b8)); font-family: monospace; font-size: 7.5px; }
  .ksp-lane-bg { fill: rgb(var(--pal-080e16)); stroke: rgb(var(--pal-3a4a62)); stroke-width: 1; }
  .ksp-lane-cone { fill: rgb(var(--pal-f59e0b) / 0.82); animation: ksp-cone-pulse 3.4s ease-in-out infinite; }
  .ksp-flow-link { stroke: rgb(var(--pal-f59e0b) / 0.75); stroke-width: 1.8; stroke-dasharray: 5 5; animation: ksp-squeeze-flow 1.6s linear infinite; }
  .ksp-box { fill: rgb(var(--pal-080e16)); stroke: rgb(var(--pal-4aeff7) / 0.45); stroke-width: 1.2; }
  .ksp-box.amber { stroke: rgb(var(--pal-f59e0b) / 0.65); }
  .ksp-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(185px, 1fr)); gap: 0.55rem; }
  .ksp-cell { padding: 0.6rem 0.75rem; border-radius: 6px; background: rgb(var(--pal-05070c) / 0.65); border: 1px solid rgb(var(--pal-223048)); display: flex; flex-direction: column; gap: 0.2rem; transition: border-color 180ms ease; min-width: 0; }
  .ksp-cell:hover { border-color: rgb(var(--pal-4aeff7) / 0.45); }
  .ksp-cell span { font-size: 0.62rem; color: var(--ink-faint); text-transform: uppercase; letter-spacing: 0.08em; }
  .ksp-cell strong { font-size: 0.78rem; color: var(--ink); overflow-wrap: anywhere; }
  .ksp-poly { padding: 0.65rem 0.85rem; border-radius: 6px; background: rgb(var(--pal-05070c) / 0.65); border: 1px solid rgb(var(--pal-4aeff7) / 0.28); font-size: 0.75rem; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 0.65rem; }
  .ksp-poly-label { font-size: 0.66rem; letter-spacing: 0.1em; color: var(--ink-faint); }
  .ksp-poly code { flex: 1 1 260px; color: var(--proof); overflow-wrap: anywhere; }
  .ksp-unavail { padding: 0.85rem; border-radius: 8px; background: rgb(var(--pal-05070c) / 0.68); border: 1px solid rgb(var(--pal-f59e0b) / 0.45); color: var(--amber); font-size: 0.78rem; }
  .ksp-10k-section { border: 1px solid rgb(var(--pal-223048)); border-radius: 6px; background: rgb(var(--pal-05070c) / 0.72); overflow: hidden; }
  .ksp-10k-body { padding: 0.75rem; display: flex; flex-direction: column; gap: 0.65rem; }
  .ksp-10k-pipe { border: 1px solid rgb(var(--pal-3df08a) / 0.35); border-radius: 6px; padding: 0.65rem; background: rgb(var(--pal-080e16) / 0.8); display: flex; flex-direction: column; gap: 0.5rem; }
  .ksp-10k-pipe-head { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 0.5rem; font-size: 0.58rem; letter-spacing: 0.08em; color: var(--ink-faint); }
  .ksp-10k-unavail { padding: 0.75rem; color: var(--amber); font-size: 0.74rem; }
  .ksp-v2-wrap { border: 1px solid rgb(var(--pal-223048)); border-radius: 6px; background: rgb(var(--pal-05070c) / 0.78); overflow: hidden; }
  .ksp-v2-head { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 0.5rem; padding: 0.5rem 0.75rem; border-bottom: 1px solid rgb(var(--pal-223048)); font-size: 0.58rem; letter-spacing: 0.08em; color: var(--ink-faint); }
  .ksp-v2-scroll { overflow-x: auto; }
  .ksp-v2-table { width: 100%; border-collapse: collapse; font-size: 0.68rem; font-variant-numeric: tabular-nums; }
  .ksp-v2-table th, .ksp-v2-table td { padding: 0.52rem 0.65rem; text-align: left; border-bottom: 1px solid rgb(var(--pal-223048) / 0.75); white-space: nowrap; }
  .ksp-v2-table th { font-size: 0.58rem; text-transform: uppercase; letter-spacing: 0.07em; color: var(--ink-faint); background: rgb(var(--pal-080e16)); }
  .ksp-v2-table tbody tr:last-child td { border-bottom: 0; }
  .motion-paused *, .motion-paused *::before, .motion-paused *::after { animation-play-state: paused !important; }
  @keyframes ksp-squeeze-flow { to { stroke-dashoffset: -20; } }
  @keyframes ksp-cone-pulse { 0%, 100% { opacity: 0.72; } 50% { opacity: 1; } }
  @keyframes ksp-ambient-breathe { 0%, 100% { transform: translateX(-3%) scale(0.95); opacity: 0.5; } 50% { transform: translateX(3%) scale(1.06); opacity: 0.95; } }
  @media (prefers-reduced-motion: reduce) {
    .ksp-card *, .ksp-card *::before, .ksp-card *::after { animation: none !important; transition-duration: 0.01ms !important; }
  }
</style>
