<script lang="ts">
  // Every light here is a served state. Nothing is green by default.
  import { onDestroy, onMount } from "svelte";
  import { loadVitals, unitTier, type Vitals } from "../lib/vitals";
  import type { Prov } from "../lib/provenance";

  let feed = $state<Prov<Vitals> | null>(null);
  const POLL_MS = 30_000;
  let pollTimer: ReturnType<typeof setInterval> | null = null;

  async function refresh(): Promise<void> { feed = await loadVitals(); }
  function start(): void {
    if (pollTimer !== null) return;
    pollTimer = setInterval(() => { if (!document.hidden) void refresh(); }, POLL_MS);
  }
  function stop(): void { if (pollTimer !== null) { clearInterval(pollTimer); pollTimer = null; } }
  function onVisibility(): void { if (document.hidden) { stop(); return; } void refresh(); start(); }
  onMount(() => { void refresh(); start(); document.addEventListener("visibilitychange", onVisibility); });
  onDestroy(() => { stop(); document.removeEventListener("visibilitychange", onVisibility); });

  const health = $derived(feed?.value?.health ?? null);
  const units = $derived.by(() => {
    const s = health?.subsystems;
    if (!s) return [];
    return Object.entries(s).map(([name, state]) => ({ name, state: String(state), tier: unitTier(String(state)) }));
  });
  const down = $derived(units.filter((u) => u.tier === "bad").length);
  const overall = $derived(unitTier(health?.status ?? ""));
  const tiers = $derived(feed?.value?.tiers ?? []);
  const maxLatency = $derived(Math.max(1, ...tiers.map((t) => t.target_latency_ms || 0)));
  const stamp = $derived(health?.timestamp ? health.timestamp.slice(11, 19) + "Z" : "——");
</script>

<section class="sv" aria-label="Oracle system vitals">
  <header class="sv-head">
    <span class="sv-title mono">SYSTEM VITALS</span>
    {#if health}
      <span class="sv-status mono" class:good={overall === "good"} class:warn={overall === "warn"} class:bad={overall === "bad"}>{health.status}</span>
      <span class="sv-stamp mono">{stamp}</span>
    {/if}
  </header>

  {#if feed && feed.source !== "live"}
    <p class="sv-none mono">{feed.reason ?? "Vitals unavailable."} No state is assumed in its place.</p>
  {:else if !health}
    <p class="sv-none mono">Reading the oracle…</p>
  {:else}
    {#if down > 0}
      <p class="sv-alert mono">{down} unit{down === 1 ? "" : "s"} reporting failure. The deck shows it rather than hiding it.</p>
    {/if}
    <ul class="sv-grid">
      {#each units as u, i (u.name)}
        <li class="sv-unit mono" data-tier={u.tier} style="--i:{i}" title={`${u.name} · ${u.state}`}>
          <i class="sv-dot" aria-hidden="true"></i>
          <span class="sv-name">{u.name.replace(/_/g, " ")}</span>
          <span class="sv-state">{u.state}</span>
        </li>
      {/each}
    </ul>

    {#if tiers.length}
      <div class="sv-ladder">
        <span class="sv-ladder-h mono">ROUTING TIERS · target latency</span>
        {#each tiers as t, i (t.value)}
          <div class="sv-rung" style="--i:{i}">
            <span class="sv-rung-n mono">{t.display_name.replace(/^TIER_\d+_/, "").replace(/_/g, " ")}</span>
            <span class="sv-bar" aria-hidden="true"><i style="--w:{Math.max(4, (t.target_latency_ms / maxLatency) * 100)}%"></i></span>
            <span class="sv-ms mono">{t.target_latency_ms}ms</span>
            {#if t.requires_operator_confirm}<span class="sv-confirm mono" title="Requires operator confirmation">CONFIRM</span>{/if}
          </div>
        {/each}
      </div>
    {/if}
  {/if}
</section>


<p class="a11y-status" role="status" aria-live="polite">{#if feed}Vitals source: {feed.source}.{#if feed.reason} {feed.reason}{/if}{/if}</p>
<style>
  .sv { border: 1px solid var(--line); border-radius: 10px; padding: 12px 14px;
    background: color-mix(in oklch, var(--ink) 3%, transparent); }
  .sv-head { display: flex; align-items: center; gap: 9px; margin-bottom: 10px; }
  .sv-title { font-size: 9px; font-weight: 700; letter-spacing: .22em; color: var(--ink); }
  .sv-status { font-size: 8.5px; font-weight: 700; letter-spacing: .16em; padding: 3px 8px; border-radius: 999px;
    border: 1px solid var(--line); color: var(--ink-dim); }
  .sv-status.good { color: var(--ok, #3ddc97); border-color: color-mix(in oklch, var(--ok, #3ddc97) 50%, transparent); }
  .sv-status.warn { color: var(--amber); border-color: color-mix(in oklch, var(--amber) 55%, transparent);
    background: color-mix(in oklch, var(--amber) 8%, transparent); }
  .sv-status.bad { color: var(--bad, #ff5d6c); border-color: color-mix(in oklch, var(--bad, #ff5d6c) 55%, transparent); }
  .sv-stamp { margin-left: auto; font-size: 8.5px; letter-spacing: .12em; color: var(--ink-dim); }
  .sv-none { margin: 0; font-size: 10px; line-height: 1.5; color: var(--ink-dim);
    border-left: 2px solid var(--amber); padding-left: 9px; }
  .sv-alert { margin: 0 0 9px; font-size: 9.5px; line-height: 1.5; color: var(--bad, #ff5d6c);
    border-left: 2px solid var(--bad, #ff5d6c); padding-left: 9px; }
  .sv-grid { list-style: none; margin: 0 0 12px; padding: 0; display: grid; gap: 5px;
    grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); }
  .sv-unit { display: flex; align-items: center; gap: 7px; padding: 5px 8px; border-radius: 6px;
    border: 1px solid var(--line); background: color-mix(in oklch, var(--ink) 3%, transparent);
    animation: sv-in .26s calc(var(--i) * 35ms) ease both; transition: border-color .15s ease; }
  .sv-unit:hover { border-color: color-mix(in oklch, var(--acc, #00e5ff) 38%, transparent); }
  .sv-dot { flex: none; width: 6px; height: 6px; border-radius: 50%; background: var(--ink-dim); }
  .sv-unit[data-tier="good"] .sv-dot { background: var(--ok, #3ddc97); }
  .sv-unit[data-tier="warn"] .sv-dot { background: var(--amber); }
  .sv-unit[data-tier="bad"] .sv-dot { background: var(--bad, #ff5d6c); animation: sv-blink 1.6s ease-in-out infinite; }
  .sv-name { font-size: 9px; letter-spacing: .08em; color: var(--ink); text-transform: uppercase;
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .sv-state { margin-left: auto; font-size: 8.5px; letter-spacing: .1em; color: var(--ink-dim); }
  .sv-unit[data-tier="bad"] .sv-state { color: var(--bad, #ff5d6c); }
  .sv-ladder { border-top: 1px solid var(--line); padding-top: 10px; }
  .sv-ladder-h { display: block; font-size: 8px; letter-spacing: .2em; color: var(--ink-dim); margin-bottom: 7px; }
  .sv-rung { display: flex; align-items: center; gap: 8px; padding: 3px 0;
    animation: sv-in .26s calc(var(--i) * 55ms) ease both; }
  .sv-rung-n { flex: 0 1 148px; min-width: 0; font-size: 8.5px; letter-spacing: .08em; line-height: 1.25; color: var(--ink);
    white-space: normal; overflow-wrap: anywhere; }
  .sv-bar { flex: 1 1 36px; min-width: 28px; height: 4px; border-radius: 2px; background: color-mix(in oklch, var(--ink) 8%, transparent); overflow: hidden; }
  .sv-bar > i { display: block; height: 100%; width: var(--w); border-radius: 2px;
    background: linear-gradient(90deg, var(--acc, #00e5ff), var(--amber));
    animation: sv-grow .5s ease both; }
  .sv-ms { flex: none; font-size: 8.5px; color: var(--ink-dim); font-variant-numeric: tabular-nums; }
  .sv-confirm { flex: none; font-size: 7.5px; letter-spacing: .12em; padding: 1px 5px; border-radius: 999px;
    color: var(--amber); border: 1px dashed color-mix(in oklch, var(--amber) 55%, transparent); }
  @keyframes sv-in { from { opacity: 0; transform: translateY(3px); } to { opacity: 1; transform: none; } }
  @keyframes sv-grow { from { transform: scaleX(0); transform-origin: left; } to { transform: scaleX(1); } }
  @keyframes sv-blink { 0%,100% { opacity: 1; } 50% { opacity: .3; } }
  @media (max-width: 620px) { .sv-grid { grid-template-columns: 1fr; } .sv-rung-n { flex-basis: 118px; } }
  @media (prefers-reduced-motion: reduce) {
    .sv-unit, .sv-rung, .sv-bar > i, .sv-unit[data-tier="bad"] .sv-dot { animation: none; }
  }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
