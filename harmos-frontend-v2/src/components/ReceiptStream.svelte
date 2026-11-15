<script lang="ts">
  interface Receipt {
    id: string;
    hash: string;
    time: string;
    status: "sealed" | "pending" | "breach";
  }

  let { receipts }: { receipts?: Receipt[] } = $props();

  const defaults: Receipt[] = [
    { id: "r1", hash: "a3f7…8e2d", time: "14:02:11Z", status: "sealed" },
    { id: "r2", hash: "b9c1…4a71", time: "14:01:58Z", status: "sealed" },
    { id: "r3", hash: "d204…f91a", time: "14:01:33Z", status: "sealed" },
    { id: "r4", hash: "e581…c603", time: "14:00:49Z", status: "pending" },
    { id: "r5", hash: "7aa2…11b4", time: "13:59:22Z", status: "sealed" },
    { id: "r6", hash: "ff10…29e8", time: "13:58:07Z", status: "sealed" },
  ];

  const list = $derived(receipts ?? defaults);
  let c = $state<HTMLDivElement>();
</script>

<article class="receipt-stream hud-panel" role="region" aria-label="Receipt stream">
  <header class="hud-head">
    <span class="hud-title">RECEIPT STREAM</span>
    <span class="chip chip-live">LIVE</span>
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
  .r-top-fade { top: 0; background: linear-gradient(180deg, rgb(var(--pal-0d1520) / 0.95), transparent); }
  .r-bot-fade { bottom: 0; background: linear-gradient(0deg, rgb(var(--pal-0d1520) / 0.95), transparent); }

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
  .r-row:hover { background: rgb(var(--pal-7aa0d2) / 0.06); }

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
  .r-status.s-sealed { color: var(--intel); background: var(--intel-dim); border-color: rgb(var(--pal-3df08a) / 0.35); }
  .r-status.s-pending { color: var(--amber); background: var(--amber-dim); border-color: rgb(var(--pal-ffb000) / 0.35); }
  .r-status.s-breach  { color: color-mix(in oklch, var(--alert) 85%, var(--ink)); background: var(--alert-dim); border-color: rgb(var(--pal-ff4d5e) / 0.4); }

  @media (max-width: 767px) {
    .receipt-stream { width: 100%; max-width: 100%; }
    .r-scroll { max-height: 160px; }
  }
</style>
