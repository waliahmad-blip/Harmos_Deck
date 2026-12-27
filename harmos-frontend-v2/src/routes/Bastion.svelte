<script lang="ts">
  import { onMount } from "svelte";
  import { askApi, type AskLegend, type AskTrustStats } from "../lib/ask.api";
  import { CONSOLE_ROUTES, SECTOR_PROFILES } from "../lib/consoleRoutes";
  import { KUN_SPEC_PROVENANCE } from "../lib/kunNumbers";
  import { consoleState } from "../lib/suiteState.svelte";
  import { go } from "../lib/router.svelte";
  import QuantumAchievementHero from "../components/QuantumAchievementHero.svelte";
  import ProvChip from "../components/ProvChip.svelte";

  const merkleAscentPromise = import("../components/MerkleAscent.svelte");

  let stats = $state<AskTrustStats | null>(null);
  let statsProv = $state<"live" | "error" | "mock">("mock");
  let statsErr = $state("");

  let health = $state<Record<string, unknown> | null>(null);
  let healthProv = $state<"live" | "error" | "mock">("mock");
  let healthErr = $state("");

  let legend = $state<AskLegend | null>(null);
  let legendProv = $state<"live" | "error" | "mock">("mock");

  const activeSector = $derived(
    SECTOR_PROFILES.find((s) => s.id === consoleState.sector) ?? SECTOR_PROFILES[0]
  );

  onMount(() => {
    let alive = true;

    askApi
      .trustStats()
      .then((d) => {
        if (!alive) return;
        stats = d;
        statsProv = "live";
      })
      .catch((e) => {
        if (!alive) return;
        statsProv = "error";
        statsErr = e instanceof Error ? e.message : "stats unavailable";
      });

    askApi
      .health()
      .then((d) => {
        if (!alive) return;
        health = d;
        healthProv = "live";
      })
      .catch((e) => {
        if (!alive) return;
        healthProv = "error";
        healthErr = e instanceof Error ? e.message : "ask health unavailable";
      });

    askApi
      .legend()
      .then((d) => {
        if (!alive) return;
        legend = d;
        legendProv = "live";
      })
      .catch(() => {
        if (!alive) return;
        legendProv = "error";
      });

    return () => {
      alive = false;
    };
  });
</script>

<main class="bastion-page">
  <section class="bastion-hero">
    <div class="bh-meta mono">
      <span>{KUN_SPEC_PROVENANCE.projectName} · {KUN_SPEC_PROVENANCE.companyName} ({KUN_SPEC_PROVENANCE.companyJurisdiction})</span>
      <span>Depth: {consoleState.depthRole} · Sector: {activeSector.label}</span>
    </div>
    <h1 class="bh-title font-display">BASTION COMMAND DASHBOARD</h1>
    <p class="bh-sub">
      Global institutional pre-settlement security console. Stop unauthorised AI and API instructions before settlement, seal approved instructions against future quantum attack, and allow regulators to verify offline. No core-banking replacement.
    </p>
    <div class="bh-sector mono">
      Active deployment profile: <strong>{activeSector.label}</strong> - {activeSector.scope}
    </div>
  </section>

  <QuantumAchievementHero />

  <section class="bastion-grid" aria-label="Live gateway surfaces">
    <article class="b-panel">
      <header class="b-panel-head">
        <h2 class="font-display">PUBLIC VERIFICATION STATS</h2>
        <ProvChip source={statsProv} title={statsErr || "GET /v1/ask/stats/public"} />
      </header>
      {#if stats}
        <div class="b-metrics mono">
          <div><span>Sealed Verifications</span><strong>{stats.verifications_sealed}</strong></div>
          <div><span>Abstention Rate</span><strong>{(stats.abstention_rate * 100).toFixed(1)}%</strong></div>
          <div><span>Cache Hit Share</span><strong>{(stats.cache_hit_share * 100).toFixed(1)}%</strong></div>
          <div><span>Appeals Overturned</span><strong>{stats.appeals_overturned}</strong></div>
        </div>
      {:else}
        <p class="b-empty mono">GET /v1/ask/stats/public unavailable ({statsErr || "connecting"}).</p>
      {/if}
    </article>

    <article class="b-panel">
      <header class="b-panel-head">
        <h2 class="font-display">ASK PLANE HEALTH</h2>
        <ProvChip source={healthProv} title={healthErr || "GET /v1/ask/meta/health"} />
      </header>
      {#if health}
        <dl class="b-kv mono">
          {#each Object.entries(health).slice(0, 8) as [k, v]}
            <div>
              <dt>{k}</dt>
              <dd>{typeof v === "object" && v !== null ? JSON.stringify(v) : String(v)}</dd>
            </div>
          {/each}
        </dl>
      {:else}
        <p class="b-empty mono">GET /v1/ask/meta/health unavailable ({healthErr || "connecting"}). System-wide health endpoint is not served yet.</p>
      {/if}
    </article>

    <article class="b-panel">
      <header class="b-panel-head">
        <h2 class="font-display">VERDICT LEGEND</h2>
        <ProvChip source={legendProv} title="GET /v1/ask/meta/verdict-legend" />
      </header>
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
    <h2 class="br-heading font-display">OPERATIONAL SURFACES</h2>
    <div class="br-grid">
      {#each CONSOLE_ROUTES.filter((r) => r.id !== "bastion") as item}
        <button type="button" class="br-card" data-nav onclick={() => go(item.path)}>
          <div class="br-card-top mono">
            <strong>{item.name}</strong>
            <span>{item.path}</span>
          </div>
          <p>{item.summary}</p>
        </button>
      {/each}
    </div>
  </section>

  <section class="bastion-visual" aria-label="Cryptographic Merkle ascent visual">
    {#await merkleAscentPromise then { default: MerkleAscent }}
      <MerkleAscent />
    {/await}
  </section>

  <footer class="bastion-foot mono">
    <span>Project: {KUN_SPEC_PROVENANCE.projectName}</span>
    <span>Company: {KUN_SPEC_PROVENANCE.companyName} ({KUN_SPEC_PROVENANCE.companyJurisdiction})</span>
    <span>Code: {KUN_SPEC_PROVENANCE.codeLicence}</span>
    <span>Whitepaper: {KUN_SPEC_PROVENANCE.whitepaperId} ({KUN_SPEC_PROVENANCE.whitepaperLicence}, {KUN_SPEC_PROVENANCE.whitepaperStatus})</span>
  </footer>
</main>

<style>
  .bastion-page {
    max-width: 1380px;
    margin: 0 auto;
    padding: 1.1rem;
    display: flex;
    flex-direction: column;
    gap: 1.15rem;
  }
  .bastion-hero {
    padding: 1.25rem;
    border-radius: 10px;
    border: 1px solid rgb(var(--pal-00e5ff) / 0.28);
    background: rgb(var(--pal-080e16) / 0.9);
    display: flex;
    flex-direction: column;
    gap: 0.65rem;
  }
  .bh-meta {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 0.5rem;
    font-size: 0.7rem;
    letter-spacing: 0.1em;
    color: rgb(var(--pal-4aeff7));
  }
  .bh-title {
    font-size: clamp(1.3rem, 2.4vw, 1.9rem);
    letter-spacing: 0.12em;
    color: rgb(var(--pal-e8ecf1, 232 236 241));
  }
  .bh-sub {
    max-width: 82ch;
    font-size: 0.88rem;
    color: rgb(var(--pal-cbd5e1, 203 213 225));
  }
  .bh-sector {
    font-size: 0.74rem;
    padding: 0.5rem 0.75rem;
    border-radius: 6px;
    background: rgb(var(--pal-05070c));
    border: 1px solid rgb(var(--pal-223048));
    color: rgb(var(--pal-94a3b8, 148 163 184));
  }
  .bh-sector strong {
    color: rgb(var(--pal-e8ecf1, 232 236 241));
  }
  .bastion-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
    gap: 0.9rem;
  }
  .b-panel {
    padding: 1rem;
    border-radius: 10px;
    border: 1px solid rgb(var(--pal-223048));
    background: rgb(var(--pal-080e16) / 0.9);
    display: flex;
    flex-direction: column;
    gap: 0.75rem;
  }
  .b-panel-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 0.5rem;
  }
  .b-panel-head h2 {
    font-size: 0.82rem;
    letter-spacing: 0.1em;
    color: rgb(var(--pal-e8ecf1, 232 236 241));
  }
  .b-metrics {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 0.55rem;
  }
  .b-metrics div {
    padding: 0.6rem;
    border-radius: 6px;
    background: rgb(var(--pal-05070c));
    border: 1px solid rgb(var(--pal-223048));
    display: flex;
    flex-direction: column;
    gap: 0.2rem;
  }
  .b-metrics span {
    font-size: 0.66rem;
    color: rgb(var(--pal-94a3b8, 148 163 184));
  }
  .b-metrics strong {
    font-size: 1rem;
    color: rgb(var(--pal-00e5ff));
  }
  .b-kv {
    display: flex;
    flex-direction: column;
    gap: 0.4rem;
    font-size: 0.74rem;
  }
  .b-kv div {
    display: flex;
    justify-content: space-between;
    gap: 0.75rem;
    padding: 0.35rem 0.55rem;
    border-radius: 4px;
    background: rgb(var(--pal-05070c));
  }
  .b-kv dt {
    color: rgb(var(--pal-94a3b8, 148 163 184));
  }
  .b-kv dd {
    color: rgb(var(--pal-e8ecf1, 232 236 241));
    overflow-wrap: anywhere;
    text-align: right;
  }
  .b-legend {
    list-style: none;
    display: flex;
    flex-direction: column;
    gap: 0.45rem;
    font-size: 0.74rem;
  }
  .b-legend li {
    display: flex;
    flex-direction: column;
    gap: 0.15rem;
    padding: 0.45rem 0.6rem;
    border-radius: 6px;
    background: rgb(var(--pal-05070c));
    border: 1px solid rgb(var(--pal-223048));
  }
  .b-legend strong {
    color: rgb(var(--pal-4aeff7));
  }
  .b-legend span {
    color: rgb(var(--pal-cbd5e1, 203 213 225));
  }
  .b-empty {
    font-size: 0.76rem;
    color: rgb(var(--pal-94a3b8, 148 163 184));
  }
  .br-heading {
    font-size: 0.85rem;
    letter-spacing: 0.12em;
    color: rgb(var(--pal-4aeff7));
    margin-bottom: 0.65rem;
  }
  .br-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
    gap: 0.75rem;
  }
  .br-card {
    cursor: pointer;
    text-align: left;
    padding: 0.95rem;
    border-radius: 8px;
    border: 1px solid rgb(var(--pal-3a4a62) / 0.75);
    background: rgb(var(--pal-080e16));
    color: rgb(var(--pal-e8ecf1, 232 236 241));
    display: flex;
    flex-direction: column;
    gap: 0.45rem;
  }
  .br-card:hover {
    border-color: rgb(var(--pal-00e5ff));
  }
  .br-card-top {
    display: flex;
    justify-content: space-between;
    font-size: 0.78rem;
    color: rgb(var(--pal-00e5ff));
  }
  .br-card p {
    font-size: 0.78rem;
    color: rgb(var(--pal-cbd5e1, 203 213 225));
  }
  .bastion-visual {
    border-radius: 10px;
    overflow: hidden;
    border: 1px solid rgb(var(--pal-223048));
  }
  .bastion-foot {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 0.75rem;
    padding: 0.85rem 1rem;
    border-radius: 8px;
    border: 1px solid rgb(var(--pal-223048));
    background: rgb(var(--pal-05070c));
    font-size: 0.7rem;
    color: rgb(var(--pal-94a3b8, 148 163 184));
  }
</style>
