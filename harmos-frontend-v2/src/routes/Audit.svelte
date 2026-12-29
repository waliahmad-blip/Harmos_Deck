<script lang="ts">
  import { onMount } from "svelte";
  import { go } from "../lib/router.svelte";
  import { loadCachedText } from "../lib/kunCache";

  type AuditTab = "executed" | "pqc" | "scenarios" | "regions";
  let activeTab = $state<AuditTab>("executed");
  let scenarioGroup = $state<string>("ALL");
  let auditMd = $state<string | null>(null);
  let loading = $state(true);

  const auditorSources = [
    { name: "CertiK", status: "VERIFIED", note: "6,302+ audits, PQC migration tracker, formal verification" },
    { name: "Zellic", status: "VERIFIED", note: "Applied cryptography, ZK underconstrained-circuit hunting" },
    { name: "Trail of Bits", status: "UNVERIFIED", note: "Fetch failure logged in repo; unverified lineage" },
    { name: "NCC Group", status: "UNVERIFIED", note: "Fetch failure logged in repo; unverified lineage" },
  ] as const;

  const executedTests = [
    { id: "E1", name: "KAT parity", result: "30/30 byte-identical" },
    { id: "E2", name: "Q=20000 round trip", result: "4/4 green, 79.00s" },
    { id: "E3", name: "GPU/CPU parity", result: "18/18 byte-identical, 3.78-3.97x" },
    { id: "E4", name: "Avalanche", result: "50.0% (6144), 60160 recorded" },
    { id: "E5", name: "Determinism", result: "Serial deterministic" },
    { id: "E6", name: "Throughput (64 MB)", result: "128.99 / 86.05 / 62.83 MB/s" },
    { id: "E7", name: "Statement binding", result: "PROVEN (Q=20000)" },
    { id: "E8", name: "Non-affinity", result: "Measured" },
    { id: "E9", name: "Period-4 subspace", result: "Measured" },
    { id: "E10", name: "Constants derivation", result: "Verified" },
    { id: "E11", name: "Union bound", result: "Checked" },
    { id: "E12", name: "Rate sizing", result: "Verified across active rungs" },
  ] as const;

  const pqcPasses = [
    { id: "P1", name: "Harvest-now-decrypt-later (HNDL)", status: "PLANNED" },
    { id: "P2", name: "Hybrid binding", status: "PLANNED" },
    { id: "P3", name: "Downgrade prevention", status: "PLANNED" },
    { id: "P4", name: "FIPS 203/204/205 conformance", status: "PLANNED" },
    { id: "P5", name: "Key lifetime", status: "PLANNED" },
  ] as const;

  const auditScenarios = [
    { id: "S1", group: "Sponge", title: "Differential trail search", status: "PLANNED" },
    { id: "S2", group: "Sponge", title: "Linear trail search", status: "PLANNED" },
    { id: "S3", group: "Sponge", title: "Reduced-round collision hunt", status: "PLANNED" },
    { id: "S4", group: "Sponge", title: "Weak-key / invariant subspace sweep", status: "PLANNED" },
    { id: "S5", group: "Sponge", title: "Algebraic degree & branch number", status: "PLANNED" },
    { id: "S6", group: "Sponge", title: "Zero/constant input symmetry", status: "PLANNED" },
    { id: "S7", group: "Merkle", title: "Second-preimage resistance", status: "PLANNED" },
    { id: "S8", group: "Merkle", title: "Deep-tree depth & memory stress", status: "PLANNED" },
    { id: "S9", group: "Merkle", title: "Duplicate leaf / domain confusion", status: "PLANNED" },
    { id: "S10", group: "Merkle", title: "Parallel rayon vs serial determinism", status: "PLANNED" },
    { id: "S11", group: "FRI", title: "Statement substitution (lower rungs)", status: "PLANNED" },
    { id: "S12", group: "FRI", title: "Query index replay & bias check", status: "PLANNED" },
    { id: "S13", group: "FRI", title: "Final poly tamper sweep", status: "PLANNED" },
    { id: "S14", group: "FRI", title: "Fold consistency & degree bound", status: "PLANNED" },
    { id: "S15", group: "Transcript", title: "Transcript collision tests", status: "PLANNED" },
    { id: "S16", group: "Transcript", title: "Domain separation across rungs", status: "PLANNED" },
    { id: "S17", group: "Transcript", title: "H2a order enforcement audit", status: "PLANNED" },
    { id: "S18", group: "System", title: "Continuous fuzzing targets", status: "PLANNED" },
    { id: "S19", group: "System", title: "Constant-time / timing side-channel", status: "PLANNED" },
    { id: "S20", group: "System", title: "DoS / malformed input resilience", status: "PLANNED" },
    { id: "S21", group: "System", title: "Concurrency & race audit", status: "PLANNED" },
    { id: "S22", group: "System", title: "Cross-rung wire/version isolation", status: "PLANNED" },
    { id: "S23", group: "System", title: "271-failure audit report triage", status: "PLANNED" },
    { id: "S24", group: "System", title: "Stale doc formula reconciliation", status: "PLANNED" },
  ] as const;

  const regionalScenarios = [
    { region: "Middle East", focus: "RWA/VARA proofs, sovereign 30-year HNDL threat, rig terminals" },
    { region: "EU", focus: "DORA evidence chains, MiCA reserve proofs, eIDAS PQC" },
    { region: "China", focus: "Guomi dual-stack hybrid binding, PIPL proof-over-data" },
    { region: "Pakistan", focus: "Audit-infrastructure gap, transparent proofs as substitute" },
    { region: "India", focus: "CERT-In PQC migration, UPI-scale batch proofs" },
    { region: "London", focus: "FCA reserve proofs, adversarial-math doctrine" },
    { region: "Canada", focus: "CSE hybrid KEM alignment" },
    { region: "USA", focus: "NIST FIPS conformance, SEC evidence chains" },
    { region: "Africa", focus: "Mobile-money solvency proofs, 2G/3G micro-rung verification" },
  ] as const;

  const scenarioGroups = ["ALL", "Sponge", "Merkle", "FRI", "Transcript", "System"] as const;
  const filteredScenarios = $derived(
    scenarioGroup === "ALL"
      ? auditScenarios
      : auditScenarios.filter((s) => s.group === scenarioGroup)
  );

  onMount(async () => {
    auditMd = await loadCachedText("AUDIT_METHODOLOGY.md");
    loading = false;
  });
</script>

<main class="am-page">
  <header class="am-top">
    <div class="am-top-left">
      <button type="button" class="am-back mono" data-nav="/" onclick={() => go("/")}>
        &larr; HOME
      </button>
      <button type="button" class="am-back mono" data-nav="/witness" onclick={() => go("/witness")}>
        WITNESS
      </button>
    </div>
    <div class="am-source mono">
      {#if loading}
        <span class="am-pill open">LOADING...</span>
      {:else if auditMd}
        <span class="am-pill proof">LIVE: AUDIT_METHODOLOGY.md</span>
      {:else}
        <span class="am-pill conj">TEMPLATE MODE</span>
      {/if}
    </div>
  </header>

  <section class="am-hero">
    <div class="am-kicker mono">HARMOS ASSURANCE · EXECUTED VS PLANNED</div>
    <h1 class="am-title font-display">Audit Methodology</h1>
    <p class="am-lead">
      Every executed test is graded separately from planned adversarial scenarios and unverified external lineage. No imagined passes.
    </p>

    <div class="am-kpi-row mono">
      <div class="am-kpi proof"><strong>12</strong><span>EXECUTED (E1-E12)</span></div>
      <div class="am-kpi conj"><strong>5</strong><span>PQC PASSES (P1-P5)</span></div>
      <div class="am-kpi open"><strong>24</strong><span>SCENARIOS (S1-S24)</span></div>
      <div class="am-kpi acct"><strong>9</strong><span>REGIONS</span></div>
    </div>
  </section>

  <!-- Auditor Source Roster -->
  <section class="am-panel">
    <div class="am-sub mono">AUDITOR LINEAGE &amp; SOURCE VERIFICATION</div>
    <div class="am-roster-grid">
      {#each auditorSources as firm}
        <article class="am-card mono">
          <div class="am-card-head">
            <strong>{firm.name}</strong>
            <span class="am-pill" class:proof={firm.status === "VERIFIED"} class:conj={firm.status !== "VERIFIED"}>
              {firm.status}
            </span>
          </div>
          <small>{firm.note}</small>
        </article>
      {/each}
    </div>
  </section>

  <!-- Tab Switcher -->
  <section class="am-panel">
    <div class="am-tabs mono" role="tablist" aria-label="Audit methodology sections">
      <button type="button" role="tab" class="am-tab" class:active={activeTab === "executed"} onclick={() => (activeTab = "executed")}>
        Tests We Ran (E1-E12)
      </button>
      <button type="button" role="tab" class="am-tab" class:active={activeTab === "pqc"} onclick={() => (activeTab = "pqc")}>
        PQC Passes (P1-P5)
      </button>
      <button type="button" role="tab" class="am-tab" class:active={activeTab === "scenarios"} onclick={() => (activeTab = "scenarios")}>
        The Audit Plan (S1-S24)
      </button>
      <button type="button" role="tab" class="am-tab" class:active={activeTab === "regions"} onclick={() => (activeTab = "regions")}>
        Regional Layer (9)
      </button>
    </div>

    {#if activeTab === "executed"}
      <div class="am-list">
        {#each executedTests as t}
          <div class="am-row mono">
            <span class="am-pill proof">EXECUTED</span>
            <strong>{t.id} · {t.name}</strong>
            <span class="am-res">{t.result}</span>
          </div>
        {/each}
      </div>
    {:else if activeTab === "pqc"}
      <div class="am-list">
        {#each pqcPasses as p}
          <div class="am-row mono">
            <span class="am-pill conj">{p.status}</span>
            <strong>{p.id} · {p.name}</strong>
          </div>
        {/each}
      </div>
    {:else if activeTab === "scenarios"}
      <div class="am-filter-row mono">
        {#each scenarioGroups as grp}
          <button
            type="button"
            class="am-chip"
            class:active={scenarioGroup === grp}
            onclick={() => (scenarioGroup = grp)}
          >
            {grp}
          </button>
        {/each}
      </div>
      <div class="am-list">
        {#each filteredScenarios as s}
          <div class="am-row mono">
            <span class="am-pill open">{s.status}</span>
            <strong>{s.id} · [{s.group}]</strong>
            <span class="am-res">{s.title}</span>
          </div>
        {/each}
      </div>
    {:else}
      <div class="am-region-grid">
        {#each regionalScenarios as r}
          <article class="am-card">
            <div class="am-card-head mono">
              <strong>{r.region}</strong>
              <span class="am-pill acct">SCENARIO</span>
            </div>
            <p>{r.focus}</p>
          </article>
        {/each}
      </div>
    {/if}
  </section>

  {#if auditMd}
    <details class="am-raw mono">
      <summary>[ + ] INSPECT RAW AUDIT_METHODOLOGY.md</summary>
      <pre>{auditMd}</pre>
    </details>
  {/if}
</main>

<style>
  .am-page {
    max-width: 1220px;
    margin: 0 auto;
    padding: 20px 18px 64px;
    display: grid;
    gap: 18px;
    color: rgb(var(--pal-e6edf4));
  }

  :global([data-theme="light"]) .am-page {
    color: rgb(var(--pal-0f172a));
  }

  .am-top, .am-top-left, .am-card-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
  }

  .am-back {
    min-height: 36px;
    padding: 6px 13px;
    border-radius: 999px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.35);
    background: rgb(var(--pal-0a101d) / 0.7);
    color: inherit;
    font-size: 11px;
    font-weight: 700;
    cursor: pointer;
  }

  :global([data-theme="light"]) .am-back {
    background: rgb(var(--pal-ffffff));
    border-color: rgb(var(--pal-0f172a) / 0.2);
  }

  .am-hero, .am-panel {
    display: grid;
    gap: 14px;
    padding: 20px;
    border-radius: 16px;
    border: 1px solid rgb(var(--pal-00e5ff) / 0.22);
    background: rgb(var(--pal-0a101d) / 0.78);
  }

  :global([data-theme="light"]) .am-hero,
  :global([data-theme="light"]) .am-panel {
    background: rgb(var(--pal-ffffff) / 0.96);
    border-color: rgb(var(--pal-0f172a) / 0.14);
  }

  .am-kicker, .am-sub {
    font-size: 10.5px;
    letter-spacing: 0.14em;
    opacity: 0.78;
    font-weight: 700;
  }

  .am-title {
    font-size: clamp(22px, 3vw, 32px);
    letter-spacing: 0.04em;
    margin: 0;
  }

  .am-lead {
    margin: 0;
    font-size: 13.5px;
    line-height: 1.55;
    max-width: 72ch;
    opacity: 0.88;
  }

  .am-kpi-row {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    gap: 10px;
  }

  .am-kpi {
    display: grid;
    gap: 3px;
    padding: 12px 14px;
    border-radius: 12px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.28);
    background: rgb(var(--pal-94a3b8) / 0.05);
  }

  .am-kpi strong { font-size: 22px; font-weight: 700; }
  .am-kpi span { font-size: 10px; letter-spacing: 0.08em; opacity: 0.78; }
  .am-kpi.proof { border-color: rgb(var(--pal-3df08a) / 0.55); }
  .am-kpi.conj { border-color: rgb(var(--pal-f59e0b) / 0.55); }
  .am-kpi.acct { border-color: rgb(var(--pal-00e5ff) / 0.55); }

  .am-roster-grid, .am-region-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 10px;
  }

  .am-card {
    display: grid;
    gap: 6px;
    padding: 12px 14px;
    border-radius: 12px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.22);
    background: rgb(var(--pal-94a3b8) / 0.04);
  }

  .am-card small, .am-card p {
    margin: 0;
    font-size: 12px;
    line-height: 1.45;
    opacity: 0.84;
  }

  .am-tabs, .am-filter-row {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }

  .am-tab, .am-chip {
    min-height: 36px;
    padding: 6px 13px;
    border-radius: 999px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.3);
    background: transparent;
    color: inherit;
    font-size: 11.5px;
    font-weight: 600;
    cursor: pointer;
    opacity: 0.78;
  }

  .am-tab.active, .am-chip.active {
    opacity: 1;
    border-color: rgb(var(--pal-00e5ff));
    background: rgb(var(--pal-00e5ff) / 0.14);
  }

  .am-list {
    display: grid;
    gap: 7px;
  }

  .am-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 10px;
    padding: 10px 12px;
    border-radius: 9px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.18);
    font-size: 12px;
  }

  .am-res { opacity: 0.84; }

  .am-pill {
    display: inline-block;
    font-size: 10px;
    padding: 2px 7px;
    border-radius: 4px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.4);
    font-weight: 700;
    white-space: nowrap;
  }

  .am-pill.proof { border-color: rgb(var(--pal-3df08a) / 0.72); color: rgb(var(--pal-3df08a)); }
  .am-pill.conj { border-color: rgb(var(--pal-f59e0b) / 0.72); color: rgb(var(--pal-f59e0b)); }
  .am-pill.acct { border-color: rgb(var(--pal-00e5ff) / 0.72); color: rgb(var(--pal-00e5ff)); }
  .am-pill.open { border-color: rgb(var(--pal-94a3b8) / 0.55); color: rgb(var(--pal-94a3b8)); }

  :global([data-theme="light"]) .am-pill.proof { color: rgb(var(--pal-15803d)); }
  :global([data-theme="light"]) .am-pill.acct { color: rgb(var(--pal-0369a1)); }
  :global([data-theme="light"]) .am-pill.open { color: rgb(var(--pal-334155)); }

  .am-raw {
    padding: 12px 14px;
    border-radius: 12px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.24);
    background: rgb(var(--pal-0a101d) / 0.65);
    font-size: 11px;
  }

  :global([data-theme="light"]) .am-raw {
    background: rgb(var(--pal-ffffff));
  }

  .am-raw summary { cursor: pointer; font-weight: 700; }
  .am-raw pre {
    margin: 12px 0 0;
    white-space: pre-wrap;
    word-break: break-word;
    max-height: 460px;
    overflow: auto;
    line-height: 1.45;
  }
</style>
