<script lang="ts">
  import { onMount } from "svelte";
  import { contractV1, gateway, type AssuranceGateResponse } from "../lib/api";
  import { askApi } from "../lib/ask.api";
  import { KUN_4000_DEV_REFERENCE, KUN_10000_DEV_REFERENCE, KUN_EXTENDED_LADDER_RUNGS, KUN_SPEC_PROVENANCE } from "../lib/kunNumbers";
  import { normalizeClaimStatus, type NormalizedClaimStatus } from "../lib/claimStatusNormalizer";
  import KunSpecPanel from "../components/KunSpecPanel.svelte";
  import KunSurfacesPanel from "../components/KunSurfacesPanel.svelte";
  import CryptographicOrbitChamber from "../components/CryptographicOrbitChamber.svelte";
  import WitnessSoundnessViz from "../components/WitnessSoundnessViz.svelte";
  import ProvChip from "../components/ProvChip.svelte";

  const leg = KUN_SPEC_PROVENANCE.legacyProfileReference;

  let claim = $state<NormalizedClaimStatus>(normalizeClaimStatus(null));
  let claimProv = $state<"live" | "error" | "mock">("mock");
  let claimErr = $state("");

  let schemaReport = $state<Record<string, unknown> | null>(null);
  let schemaProv = $state<"live" | "error" | "mock">("mock");
  let schemaErr = $state("");

  let policy = $state<Record<string, unknown> | null>(null);
  let policyProv = $state<"live" | "error" | "mock">("mock");
  let assurance = $state<AssuranceGateResponse | null>(null);
  let assuranceProv = $state<"live" | "error" | "mock">("mock");

  const ledgerBars = $derived.by(() => {
    const items = [
      { label: "Commit (binding)", val: claim.ledger.commit, max: 1200, tone: "intel" },
      { label: "Fiat-Shamir (fs)", val: claim.ledger.fs, max: 1200, tone: "proof" },
      { label: "Proximity (superseded)", val: claim.ledger.prox, max: 1200, tone: "mute" },
      { label: "v4 Quantum Ceiling", val: claim.ceilings.v4QuantumCeilingBits, max: 1200, tone: "amber" },
    ];
    return items.map((it) => ({
      ...it,
      pct: it.val !== null ? Math.min(100, Math.round((it.val / it.max) * 100)) : 0,
    }));
  });

  onMount(() => {
    let alive = true;

    gateway.kun
      .claimStatus()
      .then((res) => {
        if (!alive) return;
        if (res && res.ok !== false) {
          claim = normalizeClaimStatus(res);
          claimProv = "live";
        } else {
          claimProv = "error";
          claimErr = typeof res?.error === "string" ? res.error : "claim-status unavailable";
        }
      })
      .catch((e) => {
        if (!alive) return;
        claimProv = "error";
        claimErr = e instanceof Error ? e.message : "gateway unreachable";
      });

    askApi
      .schemaReport()
      .then((d) => {
        if (!alive) return;
        schemaReport = d;
        schemaProv = "live";
      })
      .catch((e) => {
        if (!alive) return;
        schemaProv = "error";
        schemaErr = e instanceof Error ? e.message : "schema-report unavailable";
      });

    askApi
      .policy()
      .then((d) => {
        if (!alive) return;
        policy = d;
        policyProv = "live";
      })
      .catch(() => {
        if (!alive) return;
        policyProv = "error";
      });

    contractV1.assuranceGate()
      .then((res) => {
        if (!alive) return;
        if (res && res.ok !== false) { assurance = res; assuranceProv = "live"; }
        else assuranceProv = "error";
      })
      .catch(() => { if (alive) assuranceProv = "error"; });

    return () => {
      alive = false;
    };
  });
</script>

<main class="witness-page" data-holo-route="witness">
  <header class="w-head hud-panel holo-card proof spectral-border">
    <div>
      <div class="micro">WITNESS · SOUNDNESS LEDGER & CRYPTANALYSIS PROVENANCE</div>
      <h1 class="w-title font-display spectral-text">SOUNDNESS & HARMOS SPECIFICATION</h1>
    </div>
    <div class="w-head-right">
      <span class="badge badge-intel mono">TARGET: Q=20000 (IN DEVELOPMENT)</span>
      <ProvChip source={claimProv} title={claimErr || "GET /v1/kun/claim-status"} />
    </div>
  </header>

  <WitnessSoundnessViz {claim} {assurance} {assuranceProv} />

  <section class="w-grid">
    <article class="w-panel hud-panel glass-2 glow-raise">
      <header class="hud-head">
        <div>
          <h2 class="hud-title font-display">LEGACY SOUNDNESS LEDGER ({leg.id})</h2>
          <div class="hud-sub mono">PUBLISHED CLASSICAL: {claim.publishedClassicalBits !== null ? `${claim.publishedClassicalBits.toFixed(1)} BITS` : "UNAVAILABLE"}</div>
        </div>
      </header>
      <div class="hud-rule"></div>

      <p class="w-highlight glass mono">{leg.quantumAccountingDisplay}</p>

      <!-- Proportional Live Ledger Bars (Zero Fabricated Values) -->
      <div class="w-bars mono">
        {#each ledgerBars as bar}
          <div class="w-bar-row">
            <div class="w-bar-meta">
              <span>{bar.label}</span>
              <strong>{bar.val !== null ? `${bar.val} bits` : "UNAVAILABLE"}</strong>
            </div>
            <div class="w-track">
              <div class="w-fill" data-tone={bar.tone} style={`width: ${bar.pct}%`}></div>
            </div>
          </div>
        {/each}
      </div>

      <div class="w-binding mono">
        <span>Binding Term:</span>
        <strong class="text-intel">{claim.ledger.bindingTerm || "UNAVAILABLE"}</strong>
      </div>
    </article>

    <article class="w-panel hud-panel amber glass-2 glow-raise">
      <header class="hud-head">
        <div>
          <h2 class="hud-title font-display">FOUR PROOF OBLIGATIONS</h2>
          <div class="hud-sub mono">ACTIVE SOUNDNESS &amp; PROOF SPECIFICATION</div>
        </div>
      </header>
      <div class="hud-rule"></div>

      {#if claim.obligations.length > 0}
        <ul class="w-obs mono">
          {#each claim.obligations as ob}
            <li class="glass">
              <div class="w-ob-id">
                <span class="pulse-dot" class:amber={ob.status !== "CLOSED_IN_CODE"}></span>
                <strong>{ob.id}</strong>
              </div>
              <span class="badge" class:badge-intel={ob.status === "CLOSED_IN_CODE"} class:badge-amber={ob.status !== "CLOSED_IN_CODE"}>
                {ob.status}
              </span>
            </li>
          {/each}
        </ul>
      {:else}
        <p class="w-empty mono">Obligations not reported ({claimErr || "awaiting live /v1/kun/claim-status"}).</p>
      {/if}

      <div class="w-gap glass mono">
        <ProvChip source={assuranceProv} title="GET /v1/assurance/gate" />
        {#if assurance && assurance.status === "AVAILABLE"}
          <strong>ASSURANCE GATE:</strong> {assurance.passed_checks}/{assurance.total_checks} passed (commit {assurance.commit || "n/a"})
        {:else}
          <strong>ASSURANCE GATE:</strong> {assurance?.status || "UNAVAILABLE"} - no gate counts fabricated.
        {/if}
      </div>
      <div class="w-gap glass mono">
        <strong>WIDE-DIGEST V2 DEV PROFILES (IN DEVELOPMENT · CLAIMABLE: FALSE):</strong>
        {KUN_SPEC_PROVENANCE.kun2000Reference.profileId} ({KUN_SPEC_PROVENANCE.kun2000Reference.spongeId}, {KUN_SPEC_PROVENANCE.kun2000Reference.laneCoverage} lanes) · quantum {KUN_SPEC_PROVENANCE.kun2000Reference.quantumBits} (IN DEVELOPMENT, claimable: {String(KUN_SPEC_PROVENANCE.kun2000Reference.claimable)}) ·
        {KUN_4000_DEV_REFERENCE.profileId} ({KUN_4000_DEV_REFERENCE.spongeId}, {KUN_4000_DEV_REFERENCE.laneCoverage} lanes) · quantum {KUN_4000_DEV_REFERENCE.quantumLedgerBits} (IN DEVELOPMENT, claimable: {String(KUN_4000_DEV_REFERENCE.claimable)}) ·
        {KUN_10000_DEV_REFERENCE.profileId} ({KUN_10000_DEV_REFERENCE.spongeId}, {KUN_10000_DEV_REFERENCE.laneCoverage} lanes) · quantum {KUN_10000_DEV_REFERENCE.quantumLedgerBits} (IN DEVELOPMENT, claimable: {String(KUN_10000_DEV_REFERENCE.claimable)}, NOT an established security claim).
      </div>
      <div class="w-gap glass mono">
        <strong>EXTENDED LADDER (ARITHMETIC ONLY · NO PRIMITIVE BUILT):</strong>
        {#each KUN_EXTENDED_LADDER_RUNGS as rung, idx}{idx > 0 ? " · " : ""}Q={rung.targetQ} → {rung.quantumLedgerBits} ({rung.status}, claimable: {String(rung.claimable)}, {rung.primitiveStatus}){/each}
      </div>
    </article>
</section>

  <KunSurfacesPanel />

  <CryptographicOrbitChamber />

  <details style="margin-top: 8px; opacity: 0.9;">
    <summary class="mono" style="cursor: pointer; font-size: 11px; letter-spacing: 0.1em; padding: 8px 0;">[ + ] INSPECT RAW SPEC TABLES &amp; PIPELINE RECORDS</summary>
    <KunSpecPanel kun={claim.kun2000} kun10000={claim.kun10000} provSource={claimProv} errorDetail={claimErr} />
  </details>

  <section class="w-grid">
    <article class="w-panel hud-panel proof glass">
      <header class="hud-head">
        <div>
          <h2 class="hud-title font-display">SCHEMA REPORT</h2>
          <div class="hud-sub mono">GET /v1/ask/meta/schema-report</div>
        </div>
        <ProvChip source={schemaProv} title={schemaErr || "GET /v1/ask/meta/schema-report"} />
      </header>
      <div class="hud-rule"></div>
      {#if schemaReport}
        <pre class="w-pre mono">{JSON.stringify(schemaReport, null, 2)}</pre>
      {:else}
        <p class="w-empty mono">GET /v1/ask/meta/schema-report unavailable ({schemaErr || "connecting"}).</p>
      {/if}
    </article>

    <article class="w-panel hud-panel glass">
      <header class="hud-head">
        <div>
          <h2 class="hud-title font-display">ACTIVE ASK POLICY</h2>
          <div class="hud-sub mono">GET /v1/ask/meta/policy</div>
        </div>
        <ProvChip source={policyProv} title="GET /v1/ask/meta/policy" />
      </header>
      <div class="hud-rule"></div>
      {#if policy}
        <pre class="w-pre mono">{JSON.stringify(policy, null, 2)}</pre>
      {:else}
        <p class="w-empty mono">GET /v1/ask/meta/policy unavailable.</p>
      {/if}
    </article>
  </section>
</main>

<style>
  .witness-page {
    max-width: 1400px;
    margin: 0 auto;
    padding: 1.25rem 1.25rem 6rem;
    display: flex;
    flex-direction: column;
    gap: 1.2rem;
  }
  .w-head {
    padding: 1.2rem 1.4rem;
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 0.75rem;
  }
  .w-head-right {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.55rem;
  }
  .w-title {
    margin-top: 0.25rem;
    font-size: clamp(1.25rem, 2.3vw, 1.75rem);
    letter-spacing: 0.12em;
  }
  .w-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
    gap: 1rem;
  }
  .w-panel {
    padding: 1.15rem 1.25rem;
    display: flex;
    flex-direction: column;
    gap: 0.8rem;
    animation: row-in 380ms ease-out both;
  }
  .w-panel .hud-head {
    justify-content: space-between;
    align-items: flex-start;
    margin-bottom: 0;
  }
  .w-highlight {
    padding: 0.65rem 0.85rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-4aeff7) / 0.35);
    color: var(--proof);
    font-size: 0.78rem;
  }
  .w-bars {
    display: flex;
    flex-direction: column;
    gap: 0.65rem;
  }
  .w-bar-row {
    display: flex;
    flex-direction: column;
    gap: 0.28rem;
  }
  .w-bar-meta {
    display: flex;
    justify-content: space-between;
    font-size: 0.74rem;
  }
  .w-bar-meta span { color: var(--ink-dim); }
  .w-bar-meta strong { color: var(--ink); }
  .w-track {
    height: 7px;
    border-radius: 999px;
    background: rgb(var(--pal-05070c));
    border: 1px solid rgb(var(--pal-223048));
    overflow: hidden;
  }
  .w-fill {
    height: 100%;
    border-radius: 999px;
    transition: width 500ms cubic-bezier(0.22, 1, 0.36, 1);
    background: var(--proof);
  }
  .w-fill[data-tone="intel"] { background: var(--intel); }
  .w-fill[data-tone="amber"] { background: var(--amber); }
  .w-fill[data-tone="mute"] { background: var(--ink-faint); }
  .w-binding {
    display: flex;
    justify-content: space-between;
    padding: 0.5rem 0.75rem;
    border-radius: 6px;
    background: rgb(var(--pal-05070c));
    border: 1px solid rgb(var(--pal-223048));
    font-size: 0.76rem;
  }
  .w-obs {
    list-style: none;
    display: flex;
    flex-direction: column;
    gap: 0.5rem;
    font-size: 0.78rem;
  }
  .w-obs li {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 0.6rem 0.8rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-223048));
  }
  .w-ob-id {
    display: inline-flex;
    align-items: center;
    gap: 0.5rem;
    color: var(--ink);
  }
  .w-gap {
    padding: 0.65rem 0.8rem;
    border-radius: 6px;
    border: 1px dashed rgb(var(--pal-f59e0b) / 0.45);
    font-size: 0.72rem;
    color: var(--ink-dim);
    line-height: 1.5;
  }
  .w-gap strong { color: var(--amber); }
  .w-empty {
    font-size: 0.75rem;
    color: var(--ink-dim);
  }
  .w-pre {
    max-height: 280px;
    overflow: auto;
    padding: 0.8rem;
    border-radius: 6px;
    background: rgb(var(--pal-05070c));
    border: 1px solid rgb(var(--pal-223048));
    font-size: 0.72rem;
    color: var(--ink-dim);
  }
  @media (prefers-reduced-motion: reduce) {
    .w-panel { animation: none !important; }
  }
</style>
