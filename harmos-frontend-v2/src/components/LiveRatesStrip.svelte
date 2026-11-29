<script lang="ts">
  // Live rates rail. Every number traces to /v1/billing/currencies/quotes.
  // No quote -> no tile. No history is served, so no sparkline is drawn.
  import { onDestroy, onMount } from "svelte";
  import { loadRates, rateAge, type RatesPayload } from "../lib/rates";
  import type { Prov } from "../lib/provenance";

  let feed = $state<Prov<RatesPayload> | null>(null);
  let now = $state(Date.now());
  const POLL_MS = 60_000;
  let pollTimer: ReturnType<typeof setInterval> | null = null;
  let clockTimer: ReturnType<typeof setInterval> | null = null;

  async function refresh(): Promise<void> { feed = await loadRates(); now = Date.now(); }
  function start(): void {
    if (pollTimer !== null) return;
    pollTimer = setInterval(() => { if (!document.hidden) void refresh(); }, POLL_MS);
    clockTimer = setInterval(() => { if (!document.hidden) now = Date.now(); }, 15_000);
  }
  function stop(): void {
    if (pollTimer !== null) { clearInterval(pollTimer); pollTimer = null; }
    if (clockTimer !== null) { clearInterval(clockTimer); clockTimer = null; }
  }
  function onVisibility(): void { if (document.hidden) { stop(); return; } void refresh(); start(); }

  onMount(() => { void refresh(); start(); document.addEventListener("visibilitychange", onVisibility); });
  onDestroy(() => { stop(); document.removeEventListener("visibilitychange", onVisibility); });

  const rows = $derived.by(() => {
    const q = feed?.value?.quotes;
    if (!q) return [];
    return Object.values(q)
      .filter((r) => typeof r?.rate_usd === "number" && Number.isFinite(r.rate_usd))
      .sort((a, b) => a.asset.localeCompare(b.asset));
  });
  const base = $derived(feed?.value?.base_currency ?? "USD");
  const fmt = (n: number) => new Intl.NumberFormat("en-US", {
    style: "currency", currency: "USD",
    minimumFractionDigits: n >= 100 ? 2 : 4, maximumFractionDigits: n >= 100 ? 2 : 4,
  }).format(n);
</script>

<section class="lr" aria-label="Currency and asset rates as served">
  <header class="lr-head">
    <span class="lr-title mono">ASSET RATES</span>
    <span class="lr-base mono">base {base}</span>
    {#if feed?.source === "live"}
      <span class="lr-pulse" aria-hidden="true"></span>
    {/if}
  </header>

  {#if feed && feed.source !== "live"}
    <p class="lr-none mono">{feed.reason ?? "Rates unavailable."} Nothing is estimated in its place.</p>
  {:else if rows.length === 0}
    <p class="lr-none mono">Reading the rates service…</p>
  {:else}
    <ul class="lr-grid">
      {#each rows as r, i (r.asset)}
        {@const age = rateAge(r.last_updated, now)}
        <li class="lr-tile" class:aging={age.tier === "aging"} class:stale={age.tier === "stale"}
            style="--i:{i}" title={`${r.asset} · ${fmt(r.rate_usd)} · updated ${age.label}`}>
          <span class="lr-asset mono">{r.asset}</span>
          <span class="lr-rate mono">{fmt(r.rate_usd)}</span>
          <span class="lr-age mono"><i class="lr-dot" aria-hidden="true"></i>{age.label}</span>
        </li>
      {/each}
    </ul>
  {/if}
</section>


<p class="a11y-status" role="status" aria-live="polite">{#if feed}Rates source: {feed.source}.{#if feed.reason} {feed.reason}{/if}{/if}</p>
<style>
  .lr { border: 1px solid var(--line); border-radius: 10px; padding: 11px 13px;
    background: color-mix(in oklch, var(--ink) 3%, transparent); }
  .lr-head { display: flex; align-items: center; gap: 9px; margin-bottom: 9px; }
  .lr-title { font-size: 9px; font-weight: 700; letter-spacing: .22em; color: var(--ink); }
  .lr-base { font-size: 8.5px; letter-spacing: .14em; color: var(--ink-dim);
    padding: 2px 6px; border: 1px dashed var(--line); border-radius: 999px; }
  .lr-pulse { margin-left: auto; width: 6px; height: 6px; border-radius: 50%;
    background: var(--ok, #3ddc97); animation: lr-beat 2.4s ease-in-out infinite; }
  .lr-none { margin: 0; font-size: 10px; line-height: 1.5; color: var(--ink-dim);
    border-left: 2px solid var(--amber); padding-left: 9px; }
  .lr-grid { list-style: none; margin: 0; padding: 0; display: grid; gap: 7px;
    grid-template-columns: repeat(auto-fit, minmax(118px, 1fr)); }
  .lr-tile { position: relative; display: flex; flex-direction: column; gap: 2px;
    padding: 8px 10px; border-radius: 7px; overflow: hidden;
    border: 1px solid var(--line); background: color-mix(in oklch, var(--ink) 4%, transparent);
    animation: lr-in .3s calc(var(--i) * 45ms) ease both; transition: border-color .16s ease, transform .16s ease; }
  .lr-tile::before { content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 2px;
    background: var(--ok, #3ddc97); opacity: .55; }
  .lr-tile.aging::before { background: var(--amber); }
  .lr-tile.stale::before { background: var(--bad, #ff5d6c); }
  .lr-tile:hover { transform: translateY(-1px); border-color: color-mix(in oklch, var(--acc, #00e5ff) 40%, transparent); }
  .lr-asset { font-size: 9px; font-weight: 700; letter-spacing: .16em; color: var(--ink-dim); }
  .lr-rate { font-size: 13px; font-weight: 700; color: var(--ink); font-variant-numeric: tabular-nums; }
  .lr-age { display: flex; align-items: center; gap: 4px; font-size: 8px; letter-spacing: .1em; color: var(--ink-dim); }
  .lr-dot { width: 4px; height: 4px; border-radius: 50%; background: var(--ok, #3ddc97); }
  .lr-tile.aging .lr-dot { background: var(--amber); }
  .lr-tile.stale .lr-dot { background: var(--bad, #ff5d6c); }
  @keyframes lr-in { from { opacity: 0; transform: translateY(4px); } to { opacity: 1; transform: none; } }
  @keyframes lr-beat { 0%,100% { opacity: .35; transform: scale(.85); } 50% { opacity: 1; transform: scale(1.15); } }
  @media (max-width: 620px) { .lr-grid { grid-template-columns: repeat(auto-fit, minmax(104px, 1fr)); } .lr-rate { font-size: 12px; } }
  @media (prefers-reduced-motion: reduce) { .lr-tile, .lr-pulse { animation: none; } .lr-tile:hover { transform: none; } }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
