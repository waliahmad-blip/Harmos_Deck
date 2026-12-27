<script lang="ts">
  import type { AssuranceGateResponse } from "../lib/api";
  import type { NormalizedClaimStatus } from "../lib/claimStatusNormalizer";
  import ProvChip from "./ProvChip.svelte";

  let {
    claim,
    assurance = null,
    assuranceProv = "mock",
  }: {
    claim: NormalizedClaimStatus;
    assurance?: AssuranceGateResponse | null;
    assuranceProv?: "live" | "error" | "mock";
  } = $props();

  const diffusionProfiles = [
    {
      name: "LEGACY W2304",
      digest: "wide_digest2304",
      coneLanes: 44,
      totalLanes: 44,
      status: "UNAFFECTED (44 <= 56-lane cone)",
      ok: true,
    },
    {
      name: "KUN-2000 (2004)",
      digest: "wide_digest6144",
      coneLanes: 56,
      totalLanes: 104,
      status: "DIGEST UNDER REVISION · 56 / 104 LANES",
      ok: false,
    },
    {
      name: "KUN-4000 (4003.29)",
      digest: "wide_digest12032",
      coneLanes: 56,
      totalLanes: 196,
      status: "DIGEST UNDER REVISION · 56 / 196 LANES",
      ok: false,
    },
    {
      name: "KUN-10000-DEV (10004)",
      digest: "wide_digest30208",
      coneLanes: 56,
      totalLanes: 480,
      status: "DIGEST UNDER REVISION · 56 / 480 LANES",
      ok: false,
    },
  ] as const;

  const horizonBars = $derived.by(() => {
    const rows = [
      { label: "Fiat-Shamir (fs)", bits: claim.ledger.fs, color: "rgb(var(--pal-00e5ff))" },
      { label: "Proximity (prox)", bits: claim.ledger.prox, color: "rgb(var(--pal-94a3b8))" },
      { label: "Commit (binding)", bits: claim.ledger.commit, color: "rgb(var(--pal-3df08a))" },
      { label: "v4 Digest Quantum", bits: claim.ceilings.v4DigestQuantumBits, color: "rgb(var(--pal-a855f7))" },
      { label: "v4 Quantum Ceiling", bits: claim.ceilings.v4QuantumCeilingBits, color: "rgb(var(--pal-f59e0b))" },
    ];
    return rows.map((r) => ({
      ...r,
      width: r.bits !== null ? Math.min(310, Math.max(4, Math.round((r.bits / 1200) * 310))) : 0,
    }));
  });

  const gateTiles = $derived.by(() => {
    if (!assurance || assurance.status !== "AVAILABLE") return [] as Array<{ id: string; passed: boolean; idx: number }>;
    const extended = assurance as unknown as {
      checks?: Array<{ id?: string; name?: string; passed?: boolean; ok?: boolean }>;
      failed_checks?: number;
    };
    if (Array.isArray(extended.checks) && extended.checks.length > 0) {
      return extended.checks.map((c, idx) => ({
        id: c.name || c.id || `check-${idx + 1}`,
        passed: c.passed !== false && c.ok !== false,
        idx,
      }));
    }
    const total = Math.max(0, Math.min(120, assurance.total_checks ?? 0));
    const passed = Math.max(0, Math.min(total, assurance.passed_checks ?? 0));
    return Array.from({ length: total }, (_, idx) => ({
      id: `gate-check-${idx + 1}`,
      passed: idx < passed,
      idx,
    }));
  });

  const gateRatio = $derived(
    assurance && assurance.status === "AVAILABLE" && assurance.total_checks > 0
      ? assurance.passed_checks / assurance.total_checks
      : 0
  );
  const ringCircumference = 2 * Math.PI * 34;
  const ringOffset = $derived(ringCircumference * (1 - gateRatio));
</script>

<section class="wsv-grid" aria-label="Soundness horizon, diffusion coverage, and assurance matrix">
  <article class="wsv-card hud-panel holo-card proof glass-2 edge-hl">
    <span class="eh-t" aria-hidden="true"></span>
    <span class="eh-b" aria-hidden="true"></span>

    <header class="wsv-head">
      <div>
        <div class="micro">SOUNDNESS MARGIN HORIZON · LIVE /v1/kun/claim-status</div>
        <h2 class="hud-title font-display">BIT-SECURITY LEDGER GRAPH</h2>
      </div>
      <span class="badge badge-amber mono">512b LINE: {claim.claim512Status}</span>
    </header>

    <div class="wsv-svg-box glass">
      <svg viewBox="0 0 460 194" class="wsv-svg" role="img" aria-label="Comparative bit security chart against 512-bit withdrawn threshold">
        <!-- 512-bit withdrawn marker -->
        <line x1="252" y1="12" x2="252" y2="176" stroke="rgb(var(--pal-ef4444) / 0.75)" stroke-dasharray="4 3" stroke-width="1.2" />
        <text x="256" y="21" fill="rgb(var(--pal-ef4444))" font-size="8" font-family="monospace">512b WITHDRAWN</text>

        <!-- 1000-bit classical marker -->
        <line x1="378" y1="12" x2="378" y2="176" stroke="rgb(var(--pal-3df08a) / 0.55)" stroke-dasharray="3 4" stroke-width="1.2" />
        <text x="382" y="21" fill="rgb(var(--pal-3df08a))" font-size="8" font-family="monospace">1000b</text>

        {#each horizonBars as bar, i}
          {@const y = 36 + i * 28}
          <text x="10" y={y + 11} fill="rgb(var(--pal-94a3b8))" font-size="8.5" font-family="monospace">{bar.label}</text>
          <rect x="120" y={y} width="310" height="14" rx="4" fill="rgb(var(--pal-05070c))" stroke="rgb(var(--pal-223048))" stroke-width="1" />
          <rect x="120" y={y} width={bar.width} height="14" rx="4" fill={bar.color} opacity="0.86" class="wsv-bar-rect" />
          <text x="436" y={y + 11} text-anchor="end" fill="rgb(var(--pal-e8ecf1))" font-size="8.5" font-weight="700" font-family="monospace">
            {bar.bits !== null ? bar.bits.toFixed(1) : "N/A"}
          </text>
        {/each}
      </svg>
    </div>

    <div class="wsv-diffusion">
      <div class="micro">12-ROUND DIFFUSION CONE COVERAGE (56-LANE CONE VS SPONGE WIDTH)</div>
      {#each diffusionProfiles as dp}
        {@const pct = Math.round((dp.coneLanes / dp.totalLanes) * 100)}
        <div class="wsv-diff-row mono">
          <div class="wsv-diff-meta">
            <strong>{dp.name} · {dp.digest}</strong>
            <span class:text-intel={dp.ok} class:text-amber={!dp.ok}>{dp.status}</span>
          </div>
          <div class="wsv-diff-track">
            <div class="wsv-diff-fill" class:ok={dp.ok} style={`width: ${pct}%`}></div>
          </div>
        </div>
      {/each}
    </div>
  </article>

  <article class="wsv-card hud-panel holo-card amber glass-2 edge-hl">
    <span class="eh-t" aria-hidden="true"></span>
    <span class="eh-b" aria-hidden="true"></span>

    <header class="wsv-head">
      <div>
        <div class="micro">ADVISOR GATE LIVE RECORD · GET /v1/assurance/gate</div>
        <h2 class="hud-title font-display">LIVE ASSURANCE MATRIX</h2>
      </div>
      <ProvChip source={assuranceProv} title="GET /v1/assurance/gate" />
    </header>

    <div class="wsv-gate-top">
      <svg viewBox="0 0 92 92" class="wsv-ring-svg" role="img" aria-label="Assurance gate pass ratio ring">
        <circle cx="46" cy="46" r="34" fill="none" stroke="rgb(var(--pal-223048))" stroke-width="7" />
        <circle
          cx="46"
          cy="46"
          r="34"
          fill="none"
          stroke={gateRatio === 1 ? "rgb(var(--pal-3df08a))" : "rgb(var(--pal-f59e0b))"}
          stroke-width="7"
          stroke-linecap="round"
          stroke-dasharray={ringCircumference}
          stroke-dashoffset={ringOffset}
          transform="rotate(-90 46 46)"
          class="wsv-ring-arc"
        />
        <text x="46" y="45" text-anchor="middle" fill="rgb(var(--pal-e8ecf1))" font-size="14" font-weight="800" font-family="monospace">
          {assurance && assurance.status === "AVAILABLE" ? `${assurance.passed_checks}/${assurance.total_checks}` : "N/A"}
        </text>
        <text x="46" y="58" text-anchor="middle" fill="rgb(var(--pal-94a3b8))" font-size="7" font-family="monospace">
          {assurance?.status || "UNAVAILABLE"}
        </text>
      </svg>

      <div class="wsv-gate-meta mono">
        <div><span>RECORD COMMIT:</span> <strong class="text-proof">{assurance?.commit || "UNAVAILABLE"}</strong></div>
        <div><span>PASSED CHECKS:</span> <strong class="text-intel">{assurance?.passed_checks ?? "--"}</strong></div>
        <div><span>TOTAL CHECKS:</span> <strong>{assurance?.total_checks ?? "--"}</strong></div>
        <div><span>SOURCE:</span> <strong>LIVE GATEWAY ONLY</strong></div>
      </div>
    </div>

    {#if gateTiles.length > 0}
      <div class="wsv-tile-grid" aria-label="Individual assurance check tiles">
        {#each gateTiles as tile}
          <span
            class="wsv-tile"
            class:pass={tile.passed}
            class:fail={!tile.passed}
            style={`animation-delay: ${(tile.idx % 14) * 140}ms`}
            title={`${tile.id}: ${tile.passed ? "PASS" : "FAIL"}`}
          ></span>
        {/each}
      </div>
    {:else}
      <p class="wsv-empty mono">Assurance gate tile matrix awaiting AVAILABLE record from GET /v1/assurance/gate.</p>
    {/if}
  </article>
</section>

<style>
  .wsv-grid {
    display: grid;
    grid-template-columns: minmax(0, 1.35fr) minmax(0, 1fr);
    gap: 1rem;
  }
  .wsv-card {
    padding: 1.15rem 1.25rem;
    display: flex;
    flex-direction: column;
    gap: 0.85rem;
  }
  .wsv-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: flex-start;
    gap: 0.6rem;
  }
  .wsv-svg-box {
    padding: 0.5rem;
    border-radius: 8px;
    border: 1px solid rgb(var(--pal-4aeff7) / 0.25);
    background: rgb(var(--pal-05070c) / 0.85);
  }
  .wsv-svg {
    width: 100%;
    height: auto;
    display: block;
  }
  .wsv-bar-rect {
    transition: width 550ms cubic-bezier(0.22, 1, 0.36, 1);
  }
  .wsv-diffusion {
    display: flex;
    flex-direction: column;
    gap: 0.5rem;
  }
  .wsv-diff-row {
    display: flex;
    flex-direction: column;
    gap: 0.22rem;
    font-size: 0.68rem;
  }
  .wsv-diff-meta {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 0.4rem;
  }
  .wsv-diff-meta strong { color: var(--ink); }
  .wsv-diff-track {
    height: 7px;
    border-radius: 999px;
    background: rgb(var(--pal-05070c));
    border: 1px solid rgb(var(--pal-223048));
    overflow: hidden;
  }
  .wsv-diff-fill {
    height: 100%;
    border-radius: 999px;
    background: linear-gradient(90deg, rgb(var(--pal-f59e0b)), rgb(var(--pal-ef4444)));
  }
  .wsv-diff-fill.ok {
    background: linear-gradient(90deg, rgb(var(--pal-00e5ff)), rgb(var(--pal-3df08a)));
  }
  .wsv-gate-top {
    display: flex;
    align-items: center;
    gap: 1rem;
  }
  .wsv-ring-svg {
    width: 92px;
    height: 92px;
    flex-shrink: 0;
  }
  .wsv-ring-arc {
    transition: stroke-dashoffset 700ms cubic-bezier(0.22, 1, 0.36, 1);
  }
  .wsv-gate-meta {
    display: flex;
    flex-direction: column;
    gap: 0.28rem;
    font-size: 0.72rem;
    color: var(--ink-dim);
  }
  .wsv-gate-meta strong { color: var(--ink); }
  .wsv-tile-grid {
    display: grid;
    grid-template-columns: repeat(14, minmax(0, 1fr));
    gap: 5px;
    padding: 0.65rem;
    border-radius: 8px;
    background: rgb(var(--pal-05070c));
    border: 1px solid rgb(var(--pal-223048));
  }
  .wsv-tile {
    aspect-ratio: 1;
    border-radius: 3px;
    animation: hv-tile-pulse 3.6s ease-in-out infinite;
  }
  .wsv-tile.pass {
    background: rgb(var(--pal-3df08a) / 0.8);
    box-shadow: 0 0 8px rgb(var(--pal-3df08a) / 0.35);
  }
  .wsv-tile.fail {
    background: rgb(var(--pal-ef4444) / 0.9);
    box-shadow: 0 0 8px rgb(var(--pal-ef4444) / 0.45);
  }
  .wsv-empty {
    font-size: 0.74rem;
    color: var(--ink-dim);
  }
  @keyframes hv-tile-pulse {
    0%, 100% { opacity: 0.72; }
    50% { opacity: 1; }
  }
  @media (max-width: 1020px) {
    .wsv-grid { grid-template-columns: 1fr; }
    .wsv-tile-grid { grid-template-columns: repeat(8, minmax(0, 1fr)); }
  }
  @media (prefers-reduced-motion: reduce) {
    .wsv-tile { animation: none !important; opacity: 0.9; }
  }
</style>
