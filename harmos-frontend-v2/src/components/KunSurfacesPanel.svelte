<script lang="ts">
  import { onMount } from "svelte";
  import {
    DOMAIN_TAGS,
    FOUR_DIVISIONS,
    THEOREM_BOARD,
    buildQ20000Summary,
    loadCacheManifest,
    loadCachedJson,
    type CacheManifest,
  } from "../lib/kunCache";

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

  let manifest = $state<CacheManifest | null>(null);
  let friTable = $state<Record<string, unknown> | null>(null);
  let kat = $state<KatPayload | null>(null);
  let loading = $state(true);

  const q20000Row = $derived(buildQ20000Summary(friTable));
  const friPresent = $derived(manifest?.files?.["q20000_fri_sourced_soundness_table.json"]?.present === true);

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
    kat = await loadCachedJson<KatPayload>("wide_digest60160_kat.json");
    loading = false;
  });
</script>

<section class="ksp-wrap" aria-label="Soundness ledger, KAT viewer, proof explorer, and theorem board">
  <div class="ksp-head">
    <div>
      <div class="ksp-kicker mono">HARMOS INTEGRATION SURFACES · READ-ONLY CACHE</div>
      <h2 class="ksp-title">Soundness Ladder, Proof Explorer, KATs &amp; Theorem Board</h2>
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

  <!-- 1. Soundness Ledger (three columns NEVER merged) -->
  <div class="ksp-block" data-guide="soundness">
    <div class="ksp-sub mono">01 · SOUNDNESS LEDGER (PROVEN / CONJECTURED / ACCOUNTING SEPARATED)</div>
    <div class="ksp-table-wrap">
      <table class="ksp-table mono">
        <thead>
          <tr>
            <th>Rung (Q)</th>
            <th>PROVEN (FRI Thm 3.3)</th>
            <th>CONJECTURED (Sponge)</th>
            <th>ACCOUNTING (FS/2)</th>
            <th>Bottleneck</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td><strong>Q=20000</strong></td>
            <td>
              {#if friPresent && q20000Row.provenFriBits !== null}
                {q20000Row.provenFriBits} bits
              {:else}
                <span class="ksp-pill warn">NOT_BUILT</span>
              {/if}
            </td>
            <td>{friPresent && q20000Row.conjecturedSpongeBits !== null ? `${q20000Row.conjecturedSpongeBits} bits` : "NOT_BUILT"}</td>
            <td>{friPresent && q20000Row.accountingBits !== null ? `${q20000Row.accountingBits} bits` : "NOT_BUILT"}</td>
            <td>{friPresent ? q20000Row.bottleneck : "q20000_fri_sourced_soundness_table.json missing"}</td>
          </tr>
          <tr>
            <td>Q=2000 / 10000 / 50000 / 100000</td>
            <td><span class="ksp-pill">NOT_BUILT</span></td>
            <td><span class="ksp-pill">NOT_BUILT</span></td>
            <td><span class="ksp-pill">NOT_BUILT</span></td>
            <td>Awaiting per-rung generator output</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>

  <!-- 2. Proof Explorer (domain tags + two-level Merkle path) -->
  <div class="ksp-block" data-guide="astrolabe">
    <div class="ksp-sub mono">02 · PROOF EXPLORER (GET /v1/receipts/&#123;id&#125;/merkle-proof)</div>
    <div class="ksp-tags mono">
      <span class="ksp-tag">Leaf prefix: {kat?.leaf_prefix_hex ? `${kat.leaf_prefix_hex.slice(0, 14)}...` : DOMAIN_TAGS.leafPrefix}</span>
      <span class="ksp-tag">Node prefix: {kat?.node_prefix_hex ? `${kat.node_prefix_hex.slice(0, 14)}...` : DOMAIN_TAGS.nodePrefix}</span>
      <span class="ksp-tag">DEEP domain: {kat?.deep_domain_hex ? `${kat.deep_domain_hex.slice(0, 14)}...` : DOMAIN_TAGS.deepDomain}</span>
    </div>
    <p class="ksp-note">Two-level inclusion path: receipt leaf &rarr; day root &rarr; checkpoint root.</p>
  </div>

  <!-- 3. KAT Viewer (live cached wide_digest60160_kat.json) -->
  <div class="ksp-block">
    <div class="ksp-sub mono">03 · KAT VIEWER (wide_digest60160_kat.json)</div>
    {#if kat}
      <div class="ksp-kat-grid mono">
        <div><span>Lanes</span><strong>{kat.lanes ?? "NOT_BUILT"}</strong></div>
        <div><span>Output Bytes</span><strong>{kat.out_bytes ?? "NOT_BUILT"}</strong></div>
        <div><span>Hash ID</span><strong>{kat.hash_id ?? DOMAIN_TAGS.hashId}</strong></div>
        <div><span>Rounds / Squeeze</span><strong>12 rounds / 1 squeeze</strong></div>
      </div>
      <div class="ksp-kat-rows mono">
        <div class="ksp-kat-row">
          <span>empty_domain_kat</span>
          <code>{truncHex(kat.empty_domain_kat)}</code>
          <button type="button" class="ksp-btn" onclick={() => downloadKat("empty_domain_kat", kat?.empty_domain_kat)}>Download</button>
        </div>
        <div class="ksp-kat-row">
          <span>abc_domain_kat</span>
          <code>{truncHex(kat.abc_domain_kat)}</code>
          <button type="button" class="ksp-btn" onclick={() => downloadKat("abc_domain_kat", kat?.abc_domain_kat)}>Download</button>
        </div>
      </div>
    {:else}
      <span class="ksp-pill warn">NOT_BUILT</span>
    {/if}
  </div>

  <!-- 4. Four Divisions + Theorem Board -->
  <div class="ksp-split">
    <div class="ksp-block">
      <div class="ksp-sub mono">04 · FOUR DIVISIONS</div>
      <div class="ksp-cards">
        {#each FOUR_DIVISIONS as div}
          <article class="ksp-card">
            <div class="ksp-card-top mono">
              <strong>{div.id} · {div.title}</strong>
              <span class="ksp-pill">{div.status}</span>
            </div>
            <p>{div.summary}</p>
          </article>
        {/each}
      </div>
    </div>

    <div class="ksp-block">
      <div class="ksp-sub mono">05 · THEOREM BOARD (HONEST GRADES)</div>
      <div class="ksp-cards">
        {#each THEOREM_BOARD as item}
          <article class="ksp-card">
            <div class="ksp-card-top mono">
              <strong>{item.id} · {item.name}</strong>
              <span class="ksp-pill" class:warn={item.grade === "OPEN" || item.grade === "HEURISTIC"}>{item.grade}</span>
            </div>
            <p>{item.detail}</p>
          </article>
        {/each}
      </div>
    </div>
  </div>
</section>

<style>
  .ksp-wrap {
    display: grid;
    gap: 16px;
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
    padding: 8px 10px;
    border-bottom: 1px solid rgb(var(--pal-94a3b8) / 0.18);
  }

  .ksp-tags {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }

  .ksp-tag {
    font-size: 11px;
    padding: 4px 9px;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-00e5ff) / 0.35);
    background: rgb(var(--pal-00e5ff) / 0.08);
  }

  .ksp-note {
    margin: 0;
    font-size: 12.5px;
    opacity: 0.85;
  }

  .ksp-kat-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    gap: 8px;
    font-size: 12px;
  }

  .ksp-kat-grid > div {
    display: grid;
    gap: 2px;
    padding: 8px 10px;
    border-radius: 8px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.2);
  }

  .ksp-kat-grid span {
    font-size: 10px;
    opacity: 0.72;
    text-transform: uppercase;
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

  .ksp-split {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 12px;
  }

  @media (max-width: 860px) {
    .ksp-split {
      grid-template-columns: 1fr;
    }
  }

  .ksp-cards {
    display: grid;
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
    flex-wrap: wrap;
    gap: 6px;
    font-size: 11.5px;
    margin-bottom: 4px;
  }

  .ksp-card p {
    margin: 0;
    font-size: 12px;
    line-height: 1.45;
    opacity: 0.85;
  }

  .ksp-pill {
    font-size: 10px;
    padding: 2px 6px;
    border-radius: 4px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.35);
    font-weight: 700;
  }

  .ksp-pill.warn {
    border-color: rgb(var(--pal-f59e0b) / 0.65);
    color: rgb(var(--pal-f59e0b));
  }
</style>
