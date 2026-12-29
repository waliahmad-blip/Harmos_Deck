<script lang="ts">
  import { onMount } from "svelte";
  import {
    loadCacheManifest,
    loadCachedJson,
    type CacheManifest,
  } from "../lib/kunCache";

  type SurfacePage = "ledger" | "rungs" | "verify";

  interface KatPayload {
    hash_id?: string;
    lanes?: number;
    out_bytes?: number;
    empty_domain_kat?: string;
    abc_domain_kat?: string;
    deep_domain_hex?: string;
    leaf_prefix_hex?: string;
    node_prefix_hex?: string;
  }

  let activePage = $state<SurfacePage>("ledger");
  let manifest = $state<CacheManifest | null>(null);
  let friTable = $state<Record<string, unknown> | null>(null);
  let kat60160 = $state<KatPayload | null>(null);
  let rec6144 = $state<Record<string, unknown> | null>(null);
  let loading = $state(true);

  const provenBits = $derived.by(() => {
    const sr = friTable?.sourced_result as Record<string, unknown> | undefined;
    const v = sr?.bits_at_ell_queries;
    return typeof v === "number" ? v.toFixed(1) : "NOT_BUILT";
  });
  const conjecturedBits = $derived(
    typeof friTable?.sponge_ceiling_conjectured === "number"
      ? friTable.sponge_ceiling_conjectured.toFixed(2)
      : "NOT_BUILT"
  );
  const accountingBits = $derived(
    typeof friTable?.challenge_space_accounting === "number"
      ? friTable.challenge_space_accounting.toFixed(2)
      : "NOT_BUILT"
  );

  const friPresent = $derived(manifest?.files?.["q20000_fri_sourced_soundness_table.json"]?.present === true);
  const katPresent = $derived(manifest?.files?.["wide_digest60160_kat.json"]?.present === true);
  const rec6144Present = $derived(manifest?.files?.["wide_digest6144_record.json"]?.present === true);
  const roadmapPresent = $derived(manifest?.files?.["ROADMAP.md"]?.present === true);

  const rungRows = [
    {
      q: "Q=2000",
      lanes: "192 lanes",
      runtime: "CPU-only",
      status: "BUILT",
      note: "Built rung module (CPU-only).",
    },
    {
      q: "Q=10000",
      lanes: "Generator-only",
      runtime: "Pending module",
      status: "GENERATOR-ONLY",
      note: "Awaiting module build.",
    },
    {
      q: "Q=20000",
      lanes: "1880 lanes",
      runtime: "79.00s RT · GPU parity 3.78-3.97x",
      status: "BUILT",
      note: "120320-bit state, 1 squeeze, byte-identical root/paths.",
    },
    {
      q: "Q=50000",
      lanes: "Generator-only",
      runtime: "Pending module",
      status: "GENERATOR-ONLY",
      note: "Awaiting module build.",
    },
    {
      q: "Q=100000",
      lanes: "Generator-only",
      runtime: "Pending module",
      status: "GENERATOR-ONLY",
      note: "Awaiting module build.",
    },
  ] as const;

  const tamperChecks = [
    { name: "Tampered final polynomial", result: "REJECTED" },
    { name: "Swapped query index", result: "REJECTED" },
    { name: "Statement mismatch", result: "REJECTED" },
    { name: "Valid proof baseline", result: "ACCEPTED" },
  ] as const;

  function truncHex(val: string | undefined): string {
    if (!val) return "NOT_BUILT";
    if (val.length <= 36) return val;
    return `${val.slice(0, 18)}...${val.slice(-14)} (${val.length} hex / ${val.length / 2} B)`;
  }

  function downloadKat(name: string, hex: string | undefined) {
    if (!hex || typeof window === "undefined") return;
    const blob = new Blob([hex + "\n"], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${name}.hex`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }

  onMount(async () => {
    manifest = await loadCacheManifest();
    friTable = await loadCachedJson<Record<string, unknown>>("q20000_fri_sourced_soundness_table.json");
    kat60160 = await loadCachedJson<KatPayload>("wide_digest60160_kat.json");
    rec6144 = await loadCachedJson<Record<string, unknown>>("wide_digest6144_record.json");
    loading = false;
  });
</script>

<section class="ksp-wrap" aria-label="Soundness ledger, rung ladder, and verification surfaces">
  <div class="ksp-head">
    <div>
      <div class="ksp-kicker mono">HARMOS SURFACES · READ-ONLY CACHE</div>
      <h2 class="ksp-title">Soundness Ledger, Rung Ladder &amp; Verification</h2>
    </div>
    <div class="ksp-meta mono">
      {#if loading}
        <span>LOADING CACHE...</span>
      {:else if manifest}
        <span>SYNCED: {manifest.synced_at.slice(0, 19)}Z</span>
      {:else}
        <span>CACHE: NOT_BUILT</span>
      {/if}
    </div>
  </div>

  <!-- 3-Page Navigation -->
  <div class="ksp-tabs mono" role="tablist" aria-label="Verification surfaces">
    <button
      type="button"
      role="tab"
      class="ksp-tab"
      class:active={activePage === "ledger"}
      aria-selected={activePage === "ledger"}
      onclick={() => (activePage = "ledger")}
    >
      01 · Soundness Ledger
    </button>
    <button
      type="button"
      role="tab"
      class="ksp-tab"
      class:active={activePage === "rungs"}
      aria-selected={activePage === "rungs"}
      onclick={() => (activePage = "rungs")}
    >
      02 · Rung Ladder
    </button>
    <button
      type="button"
      role="tab"
      class="ksp-tab"
      class:active={activePage === "verify"}
      aria-selected={activePage === "verify"}
      onclick={() => (activePage = "verify")}
    >
      03 · Verification
    </button>
  </div>

  <!-- PAGE 1: SOUNDNESS LEDGER (3 columns, NEVER merged) -->
  {#if activePage === "ledger"}
    <div class="ksp-block" data-guide="soundness">
      <div class="ksp-sub mono">THREE-COLUMN LEDGER (NEVER MERGED)</div>
      <div class="ksp-table-wrap">
        <table class="ksp-table mono">
          <thead>
            <tr>
              <th>Rung</th>
              <th>PROVEN · FRI (Thm 3.3, ECCC TR17-134 rev2)</th>
              <th>CONJECTURED · Sponge Ceiling</th>
              <th>ACCOUNTING · Published Quantum</th>
              <th>Source</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td><strong>Q=20000</strong></td>
              <td>
                <span class="ksp-pill proof">PROVEN</span>
                <strong>{provenBits} bits</strong>
              </td>
              <td>
                <span class="ksp-pill warn">CONJECTURED</span>
                <strong>{conjecturedBits} bits</strong>
                <div class="ksp-cell-note">Generic bound until cryptanalysis runs</div>
              </td>
              <td>
                <span class="ksp-pill acct">ACCOUNTING</span>
                <strong>{accountingBits} bits</strong>
                <div class="ksp-cell-note">FS term binds (not proven)</div>
              </td>
              <td>
                {#if friPresent}
                  <span class="ksp-pill proof">CACHED JSON</span>
                {:else}
                  <span class="ksp-pill warn">AWAITING SWEEP</span>
                {/if}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <p class="ksp-note mono">
        Source of truth: dev/kun/q20000_fri_sourced_soundness_table.json ({friPresent ? "loaded" : "NOT_BUILT on cached master"}) · Ladder ref: docs/ROADMAP.md section 1 ({roadmapPresent ? "cached" : "NOT_BUILT"}).
      </p>
    </div>
  {/if}

  <!-- PAGE 2: RUNG LADDER -->
  {#if activePage === "rungs"}
    <div class="ksp-block">
      <div class="ksp-sub mono">RUNG LADDER (Q=2000 THROUGH Q=100000)</div>
      <div class="ksp-table-wrap">
        <table class="ksp-table mono">
          <thead>
            <tr>
              <th>Rung</th>
              <th>Width</th>
              <th>Measured Runtime / Parity</th>
              <th>Build Status</th>
              <th>Notes</th>
            </tr>
          </thead>
          <tbody>
            {#each rungRows as row}
              <tr>
                <td><strong>{row.q}</strong></td>
                <td>{row.lanes}</td>
                <td>{row.runtime}</td>
                <td>
                  <span class="ksp-pill" class:proof={row.status === "BUILT"} class:warn={row.status !== "BUILT"}>
                    {row.status}
                  </span>
                </td>
                <td>{row.note}</td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    </div>
  {/if}

  <!-- PAGE 3: VERIFICATION -->
  {#if activePage === "verify"}
    <div class="ksp-block">
      <div class="ksp-sub mono">TAMPER-TEST RESULTS (4/4 GREEN)</div>
      <div class="ksp-cards">
        {#each tamperChecks as chk}
          <div class="ksp-card mono">
            <div class="ksp-card-top">
              <strong>{chk.name}</strong>
              <span class="ksp-pill proof">{chk.result}</span>
            </div>
          </div>
        {/each}
      </div>
    </div>

    <div class="ksp-block">
      <div class="ksp-sub mono">KAT ARTIFACTS &amp; DOC GATE</div>
      <div class="ksp-kat-grid mono">
        <div>
          <span>wide_digest60160_kat.json</span>
          <strong>{katPresent ? "CACHED" : "NOT_BUILT"}</strong>
        </div>
        <div>
          <span>wide_digest6144_record.json</span>
          <strong>{rec6144Present ? "CACHED" : "NOT_BUILT"}</strong>
        </div>
        <div>
          <span>Sponge Params</span>
          <strong>{kat60160?.lanes ?? 1880} lanes · {kat60160?.out_bytes ?? 7520} B</strong>
        </div>
        <div>
          <span>Doc Gate</span>
          <strong>{friPresent && katPresent ? "READY" : "AWAITING SWEEP"}</strong>
        </div>
      </div>

      {#if kat60160}
        <div class="ksp-kat-rows mono">
          <div class="ksp-kat-row">
            <span>empty_domain_kat</span>
            <code>{truncHex(kat60160.empty_domain_kat)}</code>
            <button type="button" class="ksp-btn" onclick={() => downloadKat("empty_domain_kat", kat60160?.empty_domain_kat)}>Download</button>
          </div>
          <div class="ksp-kat-row">
            <span>abc_domain_kat</span>
            <code>{truncHex(kat60160.abc_domain_kat)}</code>
            <button type="button" class="ksp-btn" onclick={() => downloadKat("abc_domain_kat", kat60160?.abc_domain_kat)}>Download</button>
          </div>
        </div>
      {/if}

      {#if rec6144}
        <div class="ksp-note mono">
          wide_digest6144_record.json keys: {Object.keys(rec6144).slice(0, 8).join(", ")}
        </div>
      {/if}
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

  .ksp-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: flex-start;
    gap: 10px;
  }

  .ksp-kicker, .ksp-sub {
    font-size: 10.5px;
    letter-spacing: 0.12em;
    opacity: 0.8;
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
    gap: 10px;
    padding: 14px;
    border-radius: 12px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.2);
    background: rgb(var(--pal-94a3b8) / 0.04);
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
    vertical-align: top;
  }

  .ksp-cell-note {
    font-size: 10.5px;
    opacity: 0.75;
    margin-top: 3px;
  }

  .ksp-note {
    margin: 0;
    font-size: 11.5px;
    opacity: 0.8;
  }

  .ksp-kat-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
    gap: 8px;
    font-size: 12px;
  }

  .ksp-kat-grid > div {
    display: grid;
    gap: 3px;
    padding: 9px 11px;
    border-radius: 8px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.2);
  }

  .ksp-kat-grid span {
    font-size: 10px;
    opacity: 0.72;
  }

  .ksp-kat-rows {
    display: grid;
    gap: 8px;
  }

  .ksp-kat-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    font-size: 11.5px;
    padding: 8px 10px;
    border-radius: 8px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.2);
  }

  .ksp-btn {
    min-height: 32px;
    padding: 4px 10px;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-00e5ff) / 0.55);
    background: rgb(var(--pal-00e5ff) / 0.14);
    color: inherit;
    font-size: 11px;
    font-weight: 600;
    cursor: pointer;
  }

  .ksp-cards {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 8px;
  }

  .ksp-card {
    padding: 10px 12px;
    border-radius: 10px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.2);
  }

  .ksp-card-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    font-size: 11.5px;
  }

  .ksp-pill {
    display: inline-block;
    font-size: 10px;
    padding: 2px 6px;
    border-radius: 4px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.35);
    font-weight: 700;
    margin-right: 4px;
  }

  .ksp-pill.proof {
    border-color: rgb(var(--pal-3df08a) / 0.65);
    color: rgb(var(--pal-3df08a));
  }

  .ksp-pill.warn {
    border-color: rgb(var(--pal-f59e0b) / 0.65);
    color: rgb(var(--pal-f59e0b));
  }

  .ksp-pill.acct {
    border-color: rgb(var(--pal-00e5ff) / 0.65);
    color: rgb(var(--pal-00e5ff));
  }

  :global([data-theme="light"]) .ksp-pill.proof {
    color: rgb(var(--pal-15803d));
  }

  :global([data-theme="light"]) .ksp-pill.acct {
    color: rgb(var(--pal-0369a1));
  }
</style>
