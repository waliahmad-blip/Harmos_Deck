<script lang="ts">
  interface Receipt {
    id: string;
    hash: string;
    time: string;
    status: "sealed" | "pending" | "breach" | "unreported";
  }

  let { receipts, level }: { receipts?: Receipt[]; level?: "live" | "sim" | "mock" } = $props();

  // No fabricated receipts: a hash is evidence, and an invented one is a lie.
  // With no gateway rows the feed shows an honest empty state, never a seed.
  const list = $derived(receipts ?? []);
  const shown = $derived(level ?? (list.length ? "live" : "mock"));
  let c = $state<HTMLDivElement>();
</script>

<article class="receipt-stream hud-panel" role="region" aria-label="Receipt stream">
  <header class="hud-head">
    <span class="hud-title">RECEIPT STREAM</span>
    <span class="chip chip-{shown}" title="Data source: {shown}">{shown}</span>
    <div class="hud-rule"></div>
  </header>

  <div class="r-scroll" bind:this={c}>
    <div class="r-top-fade" aria-hidden="true"></div>
    {#each list as r (r.id)}
      <div class="r-row">
        <span class="r-hash mono" title="Full hash: {r.hash}">{r.hash}</span>
        <span class="r-time mono">{r.time}</span>
        <span class="r-status s-{r.status}">{r.status}</span>
      </div>
    {:else}
      <div class="r-empty">
        <span class="r-empty-orb" aria-hidden="true"></span>
        <span class="r-empty-t mono">NO RECEIPTS SERVED</span>
        <span class="r-empty-s mono">the gateway returned no receipt rows</span>
      </div>
    {/each}
    <div class="r-bot-fade" aria-hidden="true"></div>
  </div>
</article>

<style>
  .receipt-stream { width: 100%; padding: 12px 14px; display: flex; flex-direction: column; }
  .r-scroll {
    position: relative;
    display: flex;
    flex-direction: column;
    gap: 4px;
    max-height: 220px;
    overflow: auto;
    margin: 0 -4px;
    padding: 4px;
  }

  .r-top-fade, .r-bot-fade {
    position: sticky;
    left: 0;
    right: 0;
    height: 18px;
    pointer-events: none;
    z-index: 2;
  }
  .r-top-fade { top: 0; background: linear-gradient(180deg, rgba(13, 21, 32, 0.95), transparent); }
  .r-bot-fade { bottom: 0; background: linear-gradient(0deg, rgba(13, 21, 32, 0.95), transparent); }

  .r-row {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 5px 6px;
    border-radius: var(--r-xs);
    font-family: var(--font-mono);
    font-size: 10px;
    transition: background 0.15s var(--ease-out);
  }
  .r-row:hover { background: rgba(122, 160, 210, 0.06); }

  .r-hash { color: var(--ink-dim); min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; flex: 1; }
  .r-time { color: var(--ink-faint); font-variant-numeric: tabular-nums; white-space: nowrap; }
  .r-status {
    font-size: 8px;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    padding: 1px 6px;
    border-radius: var(--r-xs);
    border: 1px solid transparent;
    white-space: nowrap;
  }
  .r-status.s-sealed { color: var(--intel); background: var(--intel-dim); border-color: rgba(61, 240, 138, 0.35); }
  .r-status.s-pending { color: var(--amber); background: var(--amber-dim); border-color: rgba(255, 176, 0, 0.35); }
  .r-status.s-breach  { color: var(--alert); background: var(--alert-dim); border-color: rgba(255, 77, 94, 0.4); }

  @media (max-width: 767px) {
    .receipt-stream { width: 100%; max-width: 100%; }
    .r-scroll { max-height: 160px; }
  }
  /* ── provenance + empty state micro-detail ── */
  .chip-live { color: var(--ok-soft); border: 1px solid rgba(34,197,94,0.5); background: rgba(34,197,94,0.10); }
  .chip-sim { color: var(--warn-hi); border: 1px solid rgba(245,158,11,0.5); background: rgba(245,158,11,0.10); }
  .chip-mock { color: var(--sc-azure-70); border: 1px solid rgba(122,160,210,0.35); background: rgba(122,160,210,0.08); }
  .r-row { display: flex; align-items: center; gap: 8px; padding: 3px 5px; margin: 0 -5px; border-radius: 5px;
    transition: background 0.16s ease, transform 0.16s ease; }
  .r-row:hover { background: rgba(103,232,249,0.06); transform: translateX(-2px); }
  .r-hash, .r-time { font-variant-numeric: tabular-nums; }
  .r-status { position: relative; padding-left: 11px; }
  .r-status::before { content: ""; position: absolute; left: 0; top: 50%; transform: translateY(-50%);
    width: 5px; height: 5px; border-radius: 50%; background: currentColor; box-shadow: 0 0 6px currentColor; }
  .r-empty { display: flex; flex-direction: column; align-items: center; gap: 6px; padding: 26px 10px; text-align: center; }
  .r-empty-orb { width: 26px; height: 26px; border-radius: 50%; border: 1px dashed rgba(122,160,210,0.4);
    background: radial-gradient(circle at 50% 50%, rgba(122,160,210,0.14), transparent 70%);
    animation: r-empty-pulse 2.6s ease-in-out infinite; }
  @keyframes r-empty-pulse { 0%,100% { opacity: 0.5; transform: scale(0.94); } 50% { opacity: 1; transform: scale(1.06); } }
  .r-empty-t { font-size: 9px; letter-spacing: 0.2em; color: rgba(232,236,241,0.6); }
  .r-empty-s { font-size: 8px; letter-spacing: 0.08em; color: rgba(122,160,210,0.5); }
  @media (prefers-reduced-motion: reduce) { .r-empty-orb { animation: none; } .r-row:hover { transform: none; } }
  .s-unreported { color: var(--sc-azure-70); opacity: 0.85; }

  /* A scroll container announces itself: thin themed rail, not a system bar. */
  .r-scroll {
    scrollbar-width: thin;
    scrollbar-color: color-mix(in oklch, var(--ink) 24%, transparent) transparent;
  }
</style>
