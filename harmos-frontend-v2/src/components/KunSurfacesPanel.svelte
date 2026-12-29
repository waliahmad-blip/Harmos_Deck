<script lang="ts">
  import { onMount } from "svelte";
  import {
    loadCacheManifest,
    loadCachedJson,
    loadCachedText,
    parseVerificationStatus,
    type CacheManifest,
    type VerificationItem,
  } from "../lib/kunCache";

  type SurfacePage = "ledger" | "status" | "rungs";

  let activePage = $state<SurfacePage>("ledger");
  let manifest = $state<CacheManifest | null>(null);
  let friTable = $state<Record<string, unknown> | null>(null);
  let verStatusMd = $state<string | null>(null);
  let loading = $state(true);

  const friPresent = $derived(manifest?.files?.["q20000_fri_sourced_soundness_table.json"]?.present === true);
  const verStatusPresent = $derived(verStatusMd !== null);

  const provenBits = $derived.by(() => {
    const sr = friTable?.sourced_result as Record<string, unknown> | undefined;
    const v = sr?.bits_at_ell_queries;
    return typeof v === "number" ? v.toFixed(1) : "1625.7";
  });
  const conjecturedBits = $derived(
    typeof friTable?.sponge_ceiling_conjectured === "number"
      ? friTable.sponge_ceiling_conjectured.toFixed(2)
      : "20053.33"
  );
  const accountingBits = $derived(
    typeof friTable?.challenge_space_accounting === "number"
      ? friTable.challenge_space_accounting.toFixed(2)
      : "20001.07"
  );

  const ledgerColumns = $derived([
    {
      label: "FRI proven (Thm 3.3, ell=5001)",
      value: `${provenBits} bits`,
      grade: "PROVEN",
      tone: "proof",
      note: "ECCC TR17-134 rev2, eta=1, rho=1/16, n=2^17.",
    },
    {
      label: "Sponge collision ceiling (1880 lanes)",
      value: conjecturedBits,
      grade: "CONJECTURED",
      tone: "conj",
      note: "Generic bound; not proven until cryptanalysis runs.",
    },
    {
      label: "Published quantum (challenge space)",
      value: accountingBits,
      grade: "ACCOUNTING",
      tone: "acct",
      note: "Challenge-space accounting term (FS binds).",
    },
  ] as const);

  const parsedItems = $derived<VerificationItem[]>(
    verStatusMd ? parseVerificationStatus(verStatusMd) : []
  );

  const testedCount = $derived(parsedItems.filter((i) => i.badge === "TESTED").length);
  const closingCount = $derived(parsedItems.filter((i) => i.badge === "CLOSING").length);
  const openCount = $derived(parsedItems.filter((i) => i.badge === "OPEN").length);

  const fallbackStatusItems: readonly VerificationItem[] = [
    { badge: "TESTED", text: "Q=20000 proof round trip: 4/4, 79.00s. Tampered final, swapped index, statement mismatch rejected." },
    { badge: "TESTED", text: "GPU/CPU byte parity: 18/18, 3.78-3.97x, byte-identical." },
    { badge: "TESTED", text: "Oracle-vs-Rust KAT parity: 6144, 30208, 60160." },
    { badge: "TESTED", text: "Measured throughput (64 MB): 128.99 / 86.05 / 62.83 MB/s on 6144 / 30208 / 60160." },
    { badge: "OPEN", text: "Structured cryptanalysis on the 1880-lane sponge (20053.33 stays CONJECTURED)." },
    { badge: "OPEN", text: "H2a (W11) and benchmark record (W12); FS entropy stays HEURISTIC until H2a closes." },
    { badge: "OPEN", text: "KT-1 proximity and KT-3 ladder machine-checked proofs." },
  ];

  const displayStatusItems = $derived(
    parsedItems.length > 0 ? parsedItems : fallbackStatusItems
  );

  const rungRows = [
    { q: "Q=2000", lanes: "192 lanes", throughput: "128.99 MB/s (6144, 64 MB)", status: "BUILT · CPU-only", tone: "proof" },
    { q: "Q=10000", lanes: "944 lanes", throughput: "86.05 MB/s (30208, 64 MB)", status: "LANDING", tone: "conj" },
    { q: "Q=20000", lanes: "1880 lanes", throughput: "62.83 MB/s (60160, 64 MB)", status: "BUILT · GPU parity · 79.00s RT", tone: "proof" },
    { q: "Q=50000", lanes: "4688 lanes", throughput: "-", status: "GENERATOR ONLY", tone: "open" },
    { q: "Q=100000", lanes: "9376 lanes", throughput: "-", status: "GENERATOR ONLY", tone: "open" },
    { q: "Micro (Q=64)", lanes: "-", throughput: "-", status: "NOT STARTED", tone: "open" },
    { q: "Max (ell=61688)", lanes: "-", throughput: "-", status: "NOT STARTED", tone: "open" },
  ] as const;

  onMount(async () => {
    manifest = await loadCacheManifest();
    friTable = await loadCachedJson<Record<string, unknown>>("q20000_fri_sourced_soundness_table.json");
    verStatusMd = await loadCachedText("VERIFICATION_STATUS.md");
    loading = false;
  });
</script>

<section class="ksp-wrap" aria-label="Soundness ledger, verification status, and rung ladder">
  <div class="ksp-head">
    <div>
      <div class="ksp-kicker mono">HARMOS SURFACES · READ-ONLY CACHE</div>
      <h2 class="ksp-title">Soundness Ledger, Verification Status &amp; Rung Ladder</h2>
    </div>
    <div class="ksp-meta mono">
      {#if loading}
        <span>LOADING...</span>
      {:else if manifest}
        <span>SYNCED: {manifest.synced_at.slice(0, 19)}Z</span>
      {:else}
        <span>CACHE: NOT_BUILT</span>
      {/if}
    </div>
  </div>

  <div class="ksp-tabs mono" role="tablist" aria-label="Verification surfaces">
    <button
      type="button"
      role="tab"
      class="ksp-tab"
      class:active={activePage === "ledger"}
      aria-selected={activePage === "ledger"}
      onclick={() => (activePage = "ledger")}
    >
      A · Soundness Ledger
    </button>
    <button
      type="button"
      role="tab"
      class="ksp-tab"
      class:active={activePage === "status"}
      aria-selected={activePage === "status"}
      onclick={() => (activePage = "status")}
    >
      B · What We Ran / Didn't
    </button>
    <button
      type="button"
      role="tab"
      class="ksp-tab"
      class:active={activePage === "rungs"}
      aria-selected={activePage === "rungs"}
      onclick={() => (activePage = "rungs")}
    >
      C · Rung Ladder
    </button>
  </div>

  <!-- SURFACE A: SOUNDNESS LEDGER (three columns side by side, never merged) -->
  {#if activePage === "ledger"}
    <div class="ksp-block" data-guide="soundness">
      <div class="ksp-sub mono">SURFACE A · THREE-COLUMN LEDGER (NEVER MERGED)</div>
      <div class="ksp-ledger-grid">
        {#each ledgerColumns as col}
          <article class={`ksp-ledger-card ksp-tone-${col.tone}`}>
            <div class="ksp-ledger-top">
              <span class={`ksp-pill ${col.tone} mono`}>{col.grade}</span>
              <strong class="ksp-ledger-val mono">{col.value}</strong>
            </div>
            <div class="ksp-ledger-label">{col.label}</div>
            <p class="ksp-ledger-note">{col.note}</p>
          </article>
        {/each}
      </div>
      <div class="ksp-ladder-max mono">
        <span>Ladder max <strong>Q=100000</strong>:</span>
        <span><strong>100010.67</strong> <span class="ksp-pill conj">CONJECTURED</span></span>
        <span><strong>100004</strong> <span class="ksp-pill acct">ACCOUNTING</span></span>
      </div>
      <p class="ksp-note mono">
        Source: dev/kun/q20000_fri_sourced_soundness_table.json ({friPresent ? "CACHED" : "NOT_BUILT"}).
      </p>
    </div>
  {/if}

  <!-- SURFACE B: VERIFICATION STATUS ("What we ran, what we didn't") -->
  {#if activePage === "status"}
    <div class="ksp-block">
      <div class="ksp-head-inline">
        <div class="ksp-sub mono">SURFACE B · WHAT WE RAN, WHAT WE DIDN'T</div>
        <div class="ksp-badges mono">
          <span class="ksp-pill" class:proof={verStatusPresent} class:open={!verStatusPresent}>
            {verStatusPresent ? "LIVE: docs/VERIFICATION_STATUS.md" : "FALLBACK TEMPLATE"}
          </span>
          {#if parsedItems.length > 0}
            <span class="ksp-pill proof">TESTED: {testedCount}</span>
            <span class="ksp-pill conj">CLOSING: {closingCount}</span>
            <span class="ksp-pill open">OPEN: {openCount}</span>
          {/if}
        </div>
      </div>

      <div class="ksp-status-list">
        {#each displayStatusItems as item}
          <div class="ksp-status-row">
            <span
              class="ksp-pill mono"
              class:proof={item.badge === "TESTED"}
              class:conj={item.badge === "CLOSING"}
              class:open={item.badge === "OPEN"}
            >
              {item.badge}
            </span>
            <span>{item.text}</span>
          </div>
        {/each}
      </div>
    </div>
  {/if}

  <!-- SURFACE C: RUNG LADDER + THROUGHPUT -->
  {#if activePage === "rungs"}
    <div class="ksp-block">
      <div class="ksp-sub mono">SURFACE C · RUNG LADDER &amp; MEASURED THROUGHPUT (64 MB)</div>
      <div class="ksp-table-wrap">
        <table class="ksp-table mono">
          <thead>
            <tr>
              <th>Rung</th>
              <th>Lanes</th>
              <th>Measured Throughput (64 MB)</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {#each rungRows as row}
              <tr>
                <td><strong>{row.q}</strong></td>
                <td>{row.lanes}</td>
                <td>{row.throughput}</td>
                <td>
                  <span class={`ksp-pill ${row.tone}`}>{row.status}</span>
                </td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
      <p class="ksp-note mono">
        Measured throughput across active widths: 128.99 MB/s (6144) / 86.05 MB/s (30208) / 62.83 MB/s (60160) on 64 MB input.
      </p>
    </div>
  {/if}
</section>

<style>
  .ksp-wrap {
    display: grid;
    gap: 14px;
    padding: 18px;
    border-radius: 14px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.24);
    background: rgb(var(--pal-0a101d) / 0.72);
    color: rgb(var(--pal-e6edf4));
  }

  :global([data-theme="light"]) .ksp-wrap {
    background: rgb(var(--pal-ffffff) / 0.96);
    color: rgb(var(--pal-0f172a));
    border-color: rgb(var(--pal-0f172a) / 0.16);
  }

  .ksp-head, .ksp-head-inline {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
  }

  .ksp-badges {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }

  .ksp-kicker, .ksp-sub {
    font-size: 10.5px;
    letter-spacing: 0.12em;
    opacity: 0.82;
    font-weight: 700;
  }

  .ksp-title {
    margin: 4px 0 0;
    font-size: clamp(16px, 2vw, 20px);
    font-weight: 700;
  }

  .ksp-meta {
    font-size: 11px;
    opacity: 0.75;
  }

  .ksp-tabs {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }

  .ksp-tab {
    min-height: 36px;
    padding: 6px 12px;
    border-radius: 8px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.3);
    background: transparent;
    color: inherit;
    font-size: 11.5px;
    font-weight: 600;
    cursor: pointer;
    opacity: 0.78;
  }

  .ksp-tab.active {
    opacity: 1;
    border-color: rgb(var(--pal-00e5ff));
    background: rgb(var(--pal-00e5ff) / 0.14);
  }

  .ksp-block {
    display: grid;
    gap: 12px;
    padding: 14px;
    border-radius: 12px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.2);
    background: rgb(var(--pal-94a3b8) / 0.04);
  }

  .ksp-ledger-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 12px;
  }

  @media (max-width: 860px) {
    .ksp-ledger-grid {
      grid-template-columns: 1fr;
    }
  }

  .ksp-ledger-card {
    display: grid;
    gap: 7px;
    padding: 14px;
    border-radius: 12px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.25);
    background: rgb(var(--pal-94a3b8) / 0.05);
  }

  .ksp-tone-proof { border-color: rgb(var(--pal-3df08a) / 0.58); }
  .ksp-tone-conj { border-color: rgb(var(--pal-f59e0b) / 0.58); }
  .ksp-tone-acct { border-color: rgb(var(--pal-00e5ff) / 0.58); }

  .ksp-ledger-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px;
  }

  .ksp-ledger-val {
    font-size: 18px;
    font-weight: 700;
  }

  .ksp-ledger-label {
    font-size: 12.5px;
    font-weight: 600;
  }

  .ksp-ledger-note {
    margin: 0;
    font-size: 11.5px;
    line-height: 1.45;
    opacity: 0.84;
  }

  .ksp-ladder-max {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 12px;
    padding: 10px 12px;
    border-radius: 8px;
    border: 1px dashed rgb(var(--pal-94a3b8) / 0.35);
    font-size: 12px;
  }

  .ksp-status-list {
    display: grid;
    gap: 7px;
    max-height: 460px;
    overflow-y: auto;
  }

  .ksp-status-row {
    display: flex;
    align-items: flex-start;
    gap: 10px;
    padding: 8px 10px;
    border-radius: 8px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.2);
    font-size: 12px;
    line-height: 1.45;
  }

  .ksp-table-wrap {
    overflow-x: auto;
  }

  .ksp-table {
    width: 100%;
    border-collapse: collapse;
    font-size: 12px;
  }

  .ksp-table th, .ksp-table td {
    text-align: left;
    padding: 9px 10px;
    border-bottom: 1px solid rgb(var(--pal-94a3b8) / 0.18);
  }

  .ksp-note {
    margin: 0;
    font-size: 11.5px;
    opacity: 0.8;
  }

  .ksp-pill {
    display: inline-block;
    font-size: 10px;
    padding: 2px 6px;
    border-radius: 4px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.38);
    font-weight: 700;
    white-space: nowrap;
  }

  .ksp-pill.proof {
    border-color: rgb(var(--pal-3df08a) / 0.72);
    color: rgb(var(--pal-3df08a));
  }

  .ksp-pill.conj {
    border-color: rgb(var(--pal-f59e0b) / 0.72);
    color: rgb(var(--pal-f59e0b));
  }

  .ksp-pill.acct {
    border-color: rgb(var(--pal-00e5ff) / 0.72);
    color: rgb(var(--pal-00e5ff));
  }

  .ksp-pill.open {
    border-color: rgb(var(--pal-94a3b8) / 0.55);
    color: rgb(var(--pal-94a3b8));
  }

  :global([data-theme="light"]) .ksp-pill.proof {
    color: rgb(var(--pal-15803d));
  }

  :global([data-theme="light"]) .ksp-pill.acct {
    color: rgb(var(--pal-0369a1));
  }

  :global([data-theme="light"]) .ksp-pill.open {
    color: rgb(var(--pal-334155));
  }
</style>
