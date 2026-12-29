<script lang="ts">
  import { onMount } from "svelte";
  import { askApi, type AskLegend, type AskTrustStats } from "../lib/ask.api";
  import {
    contractV1,
    type PipelineMetricsResponse,
    type SystemHealthResponse,
  } from "../lib/api";
  import { CONSOLE_ROUTES, SECTOR_PROFILES } from "../lib/consoleRoutes";
  import { KUN_10000_DEV_REFERENCE, KUN_SPEC_PROVENANCE } from "../lib/kunNumbers";
  import { consoleState } from "../lib/suiteState.svelte";
  import { go } from "../lib/router.svelte";
  import QuantumAchievementHero from "../components/QuantumAchievementHero.svelte";
  import LiveTelemetryDeck from "../components/LiveTelemetryDeck.svelte";
  import ProvChip from "../components/ProvChip.svelte";

  const merkleAscentPromise = import("../components/MerkleAscent.svelte");
  const kunRef = KUN_SPEC_PROVENANCE.kun2000Reference;

  let stats = $state<AskTrustStats | null>(null);
  let statsProv = $state<"live" | "error" | "mock">("mock");
  let statsErr = $state("");

  let sysHealth = $state<SystemHealthResponse | null>(null);
  let health = $state<Record<string, unknown> | null>(null);
  let healthProv = $state<"live" | "error" | "mock">("mock");
  let healthErr = $state("");

  let pipeline = $state<PipelineMetricsResponse | null>(null);
  let pipelineProv = $state<"live" | "error" | "mock">("mock");
  let pipelineErr = $state("");

  let legend = $state<AskLegend | null>(null);
  let legendProv = $state<"live" | "error" | "mock">("mock");

  const activeSector = $derived(
    SECTOR_PROFILES.find((s) => s.id === consoleState.sector) ?? SECTOR_PROFILES[0]
  );

  onMount(() => {
    let alive = true;

    askApi.trustStats()
      .then((d) => { if (alive) { stats = d; statsProv = "live"; } })
      .catch((e) => { if (alive) { statsProv = "error"; statsErr = e instanceof Error ? e.message : "stats unavailable"; } });

    contractV1.systemHealth()
      .then((res) => {
        if (!alive) return;
        if (res && res.ok !== false) {
          sysHealth = res;
          health = res as unknown as Record<string, unknown>;
          healthProv = "live";
        } else {
          return askApi.health().then((d) => {
            if (!alive) return;
            health = d;
            healthProv = "live";
          });
        }
      })
      .catch((e) => {
        if (!alive) return;
        healthProv = "error";
        healthErr = e instanceof Error ? e.message : "system health unavailable";
      });

    contractV1.pipelineMetrics()
      .then((res) => {
        if (!alive) return;
        if (res && res.ok !== false) {
          pipeline = res;
          pipelineProv = "live";
        } else {
          pipelineProv = "error";
          pipelineErr = res?.detail || "pipeline metrics unavailable";
        }
      })
      .catch((e) => {
        if (!alive) return;
        pipelineProv = "error";
        pipelineErr = e instanceof Error ? e.message : "pipeline metrics unavailable";
      });

    askApi.legend()
      .then((d) => { if (alive) { legend = d; legendProv = "live"; } })
      .catch(() => { if (alive) legendProv = "error"; });

    return () => { alive = false; };
  });
</script>

<main class="bastion-page" data-holo-route="bastion">
  <section class="bastion-hero hud-panel holo-card proof spectral-border edge-hl">
    <span class="eh-t" aria-hidden="true"></span>
    <span class="eh-b" aria-hidden="true"></span>

    <div class="bh-meta mono">
      <span class="micro">{KUN_SPEC_PROVENANCE.projectName} · {KUN_SPEC_PROVENANCE.companyName} ({KUN_SPEC_PROVENANCE.companyJurisdiction})</span>
      <span class="badge badge-proof">DEPTH: {consoleState.depthRole} · {activeSector.label.toUpperCase()}</span>
    </div>

    <div class="bh-layout">
      <div class="bh-copy">
        <h1 class="bh-title font-display spectral-text">BASTION COMMAND DASHBOARD</h1>
        <p class="bh-sub">
          Global institutional pre-settlement security console. Stop unauthorised AI and API instructions before settlement, seal approved instructions against future quantum attack, and allow regulators to verify offline. No core-banking replacement.
        </p>
        <div class="bh-sector mono">
          <span class="pulse-dot proof q-sync"></span>
          <span>Active deployment profile: <strong>{activeSector.label}</strong> - {activeSector.scope}</span>
        </div>
        <div class="bh-actions">
          <button type="button" class="btn-primary btn-sm mono" data-nav onclick={() => go("/intercept")}>OPEN INTERCEPT CONSOLE</button>
          <button type="button" class="btn-ghost proof btn-sm mono" data-nav onclick={() => go("/witness")}>INSPECT HARMOS-2000 & Q=10000 DEV</button>
          <button type="button" class="btn-ghost btn-sm mono" data-nav onclick={() => go("/notary")}>LAUNCH ISOLATED NOTARY</button>
        </div>
      </div>

      <div class="bh-schematic" aria-label="Pre-settlement verification pipeline schematic">
        <div class="bs-label mono">
          <span>PRE-SETTLEMENT INTERCEPTION TOPOLOGY</span>
          <span class="bs-label-sub">{kunRef.profileId} ({kunRef.spongeId}, 2004b, IN DEVELOPMENT, claimable: false) · {KUN_10000_DEV_REFERENCE.profileId} ({KUN_10000_DEV_REFERENCE.spongeId}, {KUN_10000_DEV_REFERENCE.quantumLedgerBits}b, IN DEVELOPMENT, claimable: false)</span>
        </div>
        <svg viewBox="0 0 560 172" class="bs-svg" role="img" aria-labelledby="bs-pipe-title bs-pipe-desc">
          <title id="bs-pipe-title">Pre-settlement instruction verification topology</title>
          <desc id="bs-pipe-desc">Four-stage flow from AI or API ingress through policy gate interception and post-quantum receipt sealing to isolated regulator notary verification.</desc>
          <defs>
            <linearGradient id="pipe-grad" x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stop-color="rgb(var(--pal-00e5ff))" stop-opacity="0.9" />
              <stop offset="55%" stop-color="rgb(var(--pal-3df08a))" stop-opacity="0.9" />
              <stop offset="100%" stop-color="rgb(var(--pal-f59e0b))" stop-opacity="0.9" />
            </linearGradient>
            <marker id="bs-halt-arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="5" markerHeight="5" orient="auto">
              <path d="M 0 0 L 8 4 L 0 8 Z" fill="rgb(var(--pal-f59e0b))" />
            </marker>
          </defs>

          <line x1="116" y1="62" x2="156" y2="62" stroke="url(#pipe-grad)" stroke-width="2.2" stroke-dasharray="7 5" class="bs-flow" />
          <line x1="266" y1="62" x2="306" y2="62" stroke="url(#pipe-grad)" stroke-width="2.2" stroke-dasharray="7 5" class="bs-flow" />
          <line x1="416" y1="62" x2="452" y2="62" stroke="url(#pipe-grad)" stroke-width="2.2" stroke-dasharray="7 5" class="bs-flow" />

          <circle cx="118" cy="62" r="3" fill="rgb(var(--pal-00e5ff))" class="bs-pulse bs-packet-a" />
          <circle cx="268" cy="62" r="3" fill="rgb(var(--pal-3df08a))" class="bs-pulse bs-packet-b" />
          <circle cx="418" cy="62" r="3" fill="rgb(var(--pal-f59e0b))" class="bs-pulse bs-packet-c" />

          <circle cx="136" cy="62" r="6.5" fill="none" stroke="rgb(var(--pal-00e5ff) / 0.45)" class="bs-node-ring" />
          <circle cx="286" cy="62" r="6.5" fill="none" stroke="rgb(var(--pal-3df08a) / 0.45)" class="bs-node-ring second" />
          <circle cx="434" cy="62" r="6.5" fill="none" stroke="rgb(var(--pal-f59e0b) / 0.45)" class="bs-node-ring third" />

          <g transform="translate(14, 26)">
            <rect width="102" height="72" rx="6" fill="rgb(var(--pal-05070c))" stroke="rgb(var(--pal-4aeff7) / 0.55)" stroke-width="1.2" />
            <text x="51" y="24" text-anchor="middle" fill="rgb(var(--pal-4aeff7))" font-size="8.5" font-family="monospace">01 INGRESS</text>
            <text x="51" y="43" text-anchor="middle" fill="rgb(var(--pal-e8ecf1))" font-size="10" font-weight="700">AI / API</text>
            <text x="51" y="58" text-anchor="middle" fill="rgb(var(--pal-94a3b8))" font-size="8.2">Instruction</text>
          </g>

          <g transform="translate(156, 26)">
            <rect width="110" height="72" rx="6" fill="rgb(var(--pal-05070c))" stroke="rgb(var(--pal-f59e0b) / 0.65)" stroke-width="1.4" />
            <text x="55" y="24" text-anchor="middle" fill="rgb(var(--pal-f59e0b))" font-size="8.5" font-family="monospace">02 INTERCEPT</text>
            <text x="55" y="43" text-anchor="middle" fill="rgb(var(--pal-e8ecf1))" font-size="10" font-weight="700">POLICY GATE</text>
            <text x="55" y="58" text-anchor="middle" fill="rgb(var(--pal-94a3b8))" font-size="8.2">Halt or Approve</text>
          </g>

          <g transform="translate(306, 26)">
            <rect width="110" height="72" rx="6" fill="rgb(var(--pal-05070c))" stroke="rgb(var(--pal-00e5ff) / 0.65)" stroke-width="1.4" />
            <text x="55" y="24" text-anchor="middle" fill="rgb(var(--pal-00e5ff))" font-size="8.5" font-family="monospace">03 SEAL</text>
            <text x="55" y="43" text-anchor="middle" fill="rgb(var(--pal-e8ecf1))" font-size="10" font-weight="700">PQ RECEIPT</text>
            <text x="55" y="58" text-anchor="middle" fill="rgb(var(--pal-94a3b8))" font-size="8.2">Pre-Settlement</text>
          </g>

          <g transform="translate(452, 26)">
            <rect width="94" height="72" rx="6" fill="rgb(var(--pal-05070c))" stroke="rgb(var(--pal-3df08a) / 0.65)" stroke-width="1.4" />
            <text x="47" y="24" text-anchor="middle" fill="rgb(var(--pal-3df08a))" font-size="8.5" font-family="monospace">04 NOTARY</text>
            <text x="47" y="43" text-anchor="middle" fill="rgb(var(--pal-e8ecf1))" font-size="10" font-weight="700">REGULATOR</text>
            <text x="47" y="58" text-anchor="middle" fill="rgb(var(--pal-94a3b8))" font-size="8.2">Offline Verify</text>
          </g>

          <path d="M 211 98 L 211 140 L 236 140" fill="none" stroke="rgb(var(--pal-f59e0b) / 0.65)" stroke-width="1.3" stroke-dasharray="3 3" marker-end="url(#bs-halt-arrow)" />
          <rect x="244" y="125" width="302" height="28" rx="5" fill="rgb(var(--pal-05070c))" stroke="rgb(var(--pal-f59e0b) / 0.45)" stroke-width="1" />
          <text x="395" y="143" text-anchor="middle" fill="rgb(var(--pal-f59e0b))" font-size="8.2" font-family="monospace" letter-spacing="0.04em">UNAUTHORISED INSTRUCTION HALTED PRE-SETTLEMENT</text>
        </svg>
      </div>
    </div>
  </section>

  <LiveTelemetryDeck initialHealth={sysHealth} initialPipeline={pipeline} />

  <QuantumAchievementHero />

  <section class="bastion-grid" aria-label="Live gateway surfaces">
    <article class="b-panel hud-panel glow-raise">
      <header class="hud-head">
        <div>
          <h2 class="hud-title font-display">PIPELINE METRICS</h2>
          <div class="hud-sub mono">GET /v1/pipeline/metrics</div>
        </div>
        <ProvChip source={pipelineProv} title={pipelineErr || "GET /v1/pipeline/metrics"} />
      </header>
      <div class="hud-rule"></div>
      {#if pipeline}
        <div class="b-metrics mono">
          <div class="b-metric-cell"><span>Evaluated</span><strong class="neon-text">{pipeline.instructions_evaluated}</strong></div>
          <div class="b-metric-cell"><span>Sealed</span><strong>{pipeline.instructions_sealed}</strong></div>
          <div class="b-metric-cell"><span>Refused</span><strong>{pipeline.instructions_refused}</strong></div>
          <div class="b-metric-cell"><span>Measured</span><strong>{String(pipeline.measured)}</strong></div>
        </div>
        <p class="b-empty mono">
          {pipeline.measured ? `Window ${pipeline.window_s ?? 0}s · p95 ${pipeline.p95_latency_ms ?? "null"}ms` : `no events recorded · ${pipeline.detail || "measured false"}`}
        </p>
      {:else if stats}
        <div class="b-metrics mono">
          <div class="b-metric-cell"><span>Sealed Verifications</span><strong class="neon-text">{stats.verifications_sealed}</strong></div>
          <div class="b-metric-cell"><span>Abstention Rate</span><strong>{(stats.abstention_rate * 100).toFixed(1)}%</strong></div>
          <div class="b-metric-cell"><span>Cache Hit Share</span><strong>{(stats.cache_hit_share * 100).toFixed(1)}%</strong></div>
          <div class="b-metric-cell"><span>Appeals Overturned</span><strong>{stats.appeals_overturned}</strong></div>
        </div>
      {:else}
        <p class="b-empty mono">no events recorded · GET /v1/pipeline/metrics unavailable ({pipelineErr || statsErr || "connecting"}).</p>
      {/if}
    </article>

    <article class="b-panel hud-panel proof glow-raise">
      <header class="hud-head">
        <div>
          <h2 class="hud-title font-display">SYSTEM HEALTH</h2>
          <div class="hud-sub mono">GET /v1/system/health</div>
        </div>
        <ProvChip source={healthProv} title={healthErr || "GET /v1/system/health"} />
      </header>
      <div class="hud-rule"></div>
      {#if sysHealth?.planes}
        <dl class="b-kv mono">
          {#each Object.entries(sysHealth.planes) as [plane, entry]}
            <div>
              <dt>{plane}</dt>
              <dd>{entry.status}{entry.detail ? ` - ${entry.detail}` : ""}</dd>
            </div>
          {/each}
        </dl>
      {:else if health}
        <dl class="b-kv mono">
          {#each Object.entries(health).slice(0, 8) as [k, v]}
            <div>
              <dt>{k}</dt>
              <dd>{typeof v === "object" && v !== null ? JSON.stringify(v) : String(v)}</dd>
            </div>
          {/each}
        </dl>
      {:else}
        <p class="b-empty mono">GET /v1/system/health unavailable ({healthErr || "connecting"}).</p>
      {/if}
    </article>

    <article class="b-panel hud-panel amber glow-raise">
      <header class="hud-head">
        <div>
          <h2 class="hud-title font-display">VERDICT LEGEND</h2>
          <div class="hud-sub mono">GET /v1/ask/meta/verdict-legend</div>
        </div>
        <ProvChip source={legendProv} title="GET /v1/ask/meta/verdict-legend" />
      </header>
      <div class="hud-rule"></div>
      {#if legend && legend.verdicts}
        <ul class="b-legend mono">
          {#each Object.entries(legend.verdicts) as [code, item]}
            <li>
              <strong>{item.label || code}</strong>
              <span>{item.headline || item.simple || item.detail}</span>
            </li>
          {/each}
        </ul>
      {:else}
        <p class="b-empty mono">GET /v1/ask/meta/verdict-legend unavailable.</p>
      {/if}
    </article>
  </section>

  <section class="bastion-routes" aria-label="Console surfaces">
    <div class="br-top">
      <h2 class="br-heading font-display">OPERATIONAL SURFACES</h2>
      <span class="micro">ADOPTED 5-ROUTE ARCHITECTURE</span>
    </div>
    <div class="br-grid">
      {#each CONSOLE_ROUTES.filter((r) => r.id !== "bastion") as item, i}
        <button type="button" class="br-card hud-panel card-lift edge-hl" class:proof={item.isolatedVerifierView} data-nav onclick={() => go(item.path)}>
          <span class="eh-t" aria-hidden="true"></span>
          <span class="eh-b" aria-hidden="true"></span>
          <div class="br-card-top mono">
            <strong>0{i + 2} · {item.name.toUpperCase()}</strong>
            <span class="badge" class:badge-intel={item.isolatedVerifierView} class:badge-proof={!item.isolatedVerifierView}>{item.path}</span>
          </div>
          <p>{item.summary}</p>
        </button>
      {/each}
    </div>
  </section>

  <section class="bastion-visual hud-panel proof" aria-label="Cryptographic Merkle ascent visual">
    <header class="hud-head">
      <div>
        <h2 class="hud-title font-display">CRYPTOGRAPHIC COMMITMENT FIELD</h2>
        <div class="hud-sub mono">REAL-TIME WEBGL RENDERER · FROZEN VISUAL LAYER</div>
      </div>
      <span class="badge badge-proof mono">3D INTERACTIVE VIEWPORT</span>
    </header>
    <div class="bv-frame">
      {#await merkleAscentPromise then { default: MerkleAscent }}
        <MerkleAscent />
      {/await}
    </div>
  </section>

  <footer class="bastion-foot glass mono">
    <span>Project: <strong>{KUN_SPEC_PROVENANCE.projectName}</strong></span>
    <span>Company: <strong>{KUN_SPEC_PROVENANCE.companyName}</strong> ({KUN_SPEC_PROVENANCE.companyJurisdiction})</span>
    <span>Code: <strong>{KUN_SPEC_PROVENANCE.codeLicence}</strong></span>
    <span>Whitepaper: <strong>{KUN_SPEC_PROVENANCE.whitepaperId}</strong> ({KUN_SPEC_PROVENANCE.whitepaperLicence}, {KUN_SPEC_PROVENANCE.whitepaperStatus})</span>
  </footer>
</main>

<style>
  .bastion-page {
    max-width: 1400px;
    margin: 0 auto;
    padding: 1.25rem 1.25rem 6rem;
    display: flex;
    flex-direction: column;
    gap: 1.25rem;
  }
  .bastion-hero {
    padding: 1.4rem 1.5rem;
    display: flex;
    flex-direction: column;
    gap: 1rem;
  }
  .bh-meta {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 0.6rem;
  }
  .bh-layout {
    display: grid;
    grid-template-columns: minmax(0, 1.02fr) minmax(0, 1.04fr);
    gap: 1.35rem;
    align-items: center;
  }
  .bh-copy {
    display: flex;
    flex-direction: column;
    gap: 0.85rem;
    min-width: 0;
  }
  .bh-title {
    font-size: clamp(1.4rem, 2.5vw, 2.05rem);
    letter-spacing: 0.13em;
    line-height: 1.18;
  }
  .bh-sub {
    font-size: 0.86rem;
    line-height: 1.62;
    color: var(--ink-dim);
  }
  .bh-sector {
    display: flex;
    align-items: flex-start;
    gap: 0.55rem;
    font-size: 0.74rem;
    line-height: 1.5;
    padding: 0.6rem 0.8rem;
    border-radius: 6px;
    background: rgb(var(--pal-05070c) / 0.62);
    border-left: 2px solid rgb(var(--pal-00e5ff) / 0.7);
    color: var(--ink-dim);
  }
  .bh-sector .pulse-dot {
    margin-top: 0.35rem;
    flex-shrink: 0;
  }
  .bh-sector strong { color: var(--ink); }
  .bh-actions { display: flex; flex-wrap: wrap; gap: 0.55rem; }
  .bh-schematic {
    padding: 0.85rem 0.95rem;
    border-radius: 8px;
    background: rgb(var(--pal-05070c) / 0.72);
    border: 1px solid rgb(var(--pal-223048));
    min-width: 0;
  }
  .bs-label {
    display: flex;
    flex-direction: column;
    gap: 0.2rem;
    padding-bottom: 0.55rem;
    margin-bottom: 0.45rem;
    border-bottom: 1px solid rgb(var(--pal-223048));
    font-size: 0.6rem;
    letter-spacing: 0.09em;
    color: var(--proof);
  }
  .bs-label-sub {
    color: var(--ink-faint);
    font-size: 0.56rem;
    letter-spacing: 0.05em;
    line-height: 1.45;
    overflow-wrap: anywhere;
  }
  .bs-svg { width: 100%; height: auto; display: block; }
  .bastion-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(310px, 1fr));
    gap: 1rem;
  }
  .bastion-grid .b-panel:nth-child(2) { animation-delay: 70ms; }
  .bastion-grid .b-panel:nth-child(3) { animation-delay: 140ms; }
  .b-panel {
    padding: 1.1rem 1.2rem;
    display: flex;
    flex-direction: column;
    gap: 0.75rem;
    animation: row-in 420ms ease-out both;
    min-width: 0;
  }
  .b-panel .hud-head { justify-content: space-between; align-items: flex-start; margin-bottom: 0; }
  .b-metrics { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0.6rem; }
  .b-metric-cell {
    padding: 0.7rem 0.75rem;
    border-radius: 6px;
    background: rgb(var(--pal-05070c) / 0.85);
    border: 1px solid rgb(var(--pal-223048));
    display: flex;
    flex-direction: column;
    gap: 0.22rem;
  }
  .b-metric-cell span { font-size: 0.64rem; color: var(--ink-faint); text-transform: uppercase; letter-spacing: 0.06em; }
  .b-metric-cell strong { font-size: 1.15rem; color: var(--proof); }
  .b-kv { display: flex; flex-direction: column; gap: 0.42rem; font-size: 0.74rem; }
  .b-kv div {
    display: flex;
    justify-content: space-between;
    gap: 0.75rem;
    padding: 0.42rem 0.62rem;
    border-radius: 5px;
    background: rgb(var(--pal-05070c) / 0.85);
    border: 1px solid rgb(var(--pal-223048) / 0.75);
  }
  .b-kv dt { color: var(--ink-faint); flex-shrink: 0; }
  .b-kv dd { color: var(--ink); overflow-wrap: anywhere; text-align: right; }
  .b-legend { list-style: none; display: flex; flex-direction: column; gap: 0.48rem; font-size: 0.74rem; }
  .b-legend li {
    display: flex;
    flex-direction: column;
    gap: 0.16rem;
    padding: 0.5rem 0.65rem;
    border-radius: 6px;
    background: rgb(var(--pal-05070c) / 0.85);
    border: 1px solid rgb(var(--pal-223048));
  }
  .b-legend strong { color: var(--proof); }
  .b-legend span { color: var(--ink-dim); line-height: 1.45; }
  .b-empty { font-size: 0.75rem; color: var(--ink-dim); line-height: 1.55; }
  .br-top { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 0.6rem; margin-bottom: 0.75rem; }
  .br-heading { font-size: 0.9rem; letter-spacing: 0.14em; color: var(--proof); }
  .br-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 0.85rem; }
  .br-card { cursor: pointer; text-align: left; padding: 1.05rem 1.15rem; color: var(--ink); display: flex; flex-direction: column; gap: 0.55rem; }
  .br-card-top { display: flex; justify-content: space-between; align-items: center; gap: 0.5rem; font-size: 0.78rem; color: var(--proof); }
  .br-card p { font-size: 0.78rem; line-height: 1.5; color: var(--ink-dim); }
  .bastion-visual { padding: 1.1rem 1.2rem; display: flex; flex-direction: column; gap: 0.8rem; }
  .bastion-visual .hud-head { justify-content: space-between; align-items: center; margin-bottom: 0; }
  .bv-frame { border-radius: 8px; overflow: hidden; border: 1px solid rgb(var(--pal-4aeff7) / 0.25); min-height: 220px; }
  .bastion-foot {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 0.75rem;
    padding: 0.9rem 1.1rem;
    border-radius: 8px;
    font-size: 0.72rem;
    color: var(--ink-dim);
  }
  .bastion-foot strong { color: var(--ink); }

  .bs-flow { animation: bs-packet-march 1.35s linear infinite; }
  .bs-pulse { transform-box: fill-box; transform-origin: center; filter: drop-shadow(0 0 4px currentColor); }
  .bs-packet-a { animation: bs-packet-travel-a 1.8s ease-in-out infinite; }
  .bs-packet-b { animation: bs-packet-travel-b 1.8s ease-in-out infinite; animation-delay: -0.6s; }
  .bs-packet-c { animation: bs-packet-travel-c 1.8s ease-in-out infinite; animation-delay: -1.2s; }
  .bs-node-ring { transform-box: fill-box; transform-origin: center; animation: bs-node-breathe 2.4s ease-out infinite; }
  .bs-node-ring.second { animation-delay: -0.8s; }
  .bs-node-ring.third { animation-delay: -1.6s; }

  @keyframes bs-packet-march { to { stroke-dashoffset: -24; } }
  @keyframes bs-packet-travel-a { 0% { transform: translateX(0); opacity: 0; } 15%, 80% { opacity: 1; } 100% { transform: translateX(34px); opacity: 0; } }
  @keyframes bs-packet-travel-b { 0% { transform: translateX(0); opacity: 0; } 15%, 80% { opacity: 1; } 100% { transform: translateX(34px); opacity: 0; } }
  @keyframes bs-packet-travel-c { 0% { transform: translateX(0); opacity: 0; } 15%, 80% { opacity: 1; } 100% { transform: translateX(30px); opacity: 0; } }
  @keyframes bs-node-breathe { from { transform: scale(0.6); opacity: 0.9; } to { transform: scale(1.5); opacity: 0; } }

  @media (max-width: 1060px) {
    .bh-layout { grid-template-columns: 1fr; }
  }
  @media (prefers-reduced-motion: reduce) {
    .b-panel, .bs-flow, .bs-pulse, .bs-node-ring { animation: none !important; }
  }
</style>
