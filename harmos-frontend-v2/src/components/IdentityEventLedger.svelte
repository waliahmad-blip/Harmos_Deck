<script lang="ts">
  import { onMount } from "svelte";
  import { api } from "../lib/api";
  import { eventsQuery, hasMore, sourceBadge, eventsRefusal, shortHash,
           type EventsPage, type IdentityEvent } from "../lib/identityEvents";

  let events = $state<IdentityEvent[]>([]);
  let page = $state<EventsPage | null>(null);
  let loading = $state(true);
  let more = $state(false);
  let refusal = $state<ReturnType<typeof eventsRefusal> | null>(null);
  let copied = $state<string | null>(null);

  async function read(beforeSeq: number | null): Promise<EventsPage | null> {
    return await api.request<EventsPage>(eventsQuery({ eventType: "CREDENTIAL_USED", limit: 20, beforeSeq }));
  }
  async function load(): Promise<void> {
    loading = true; refusal = null;
    try { page = await read(null); events = page?.events ?? []; }
    catch (e) { refusal = eventsRefusal((e as { status?: number }).status); events = []; page = null; }
    loading = false;
  }
  async function loadMore(): Promise<void> {
    if (!hasMore(page) || more) return;
    more = true;
    try {
      const next = await read(page!.next_before_seq);
      if (next) { events = [...events, ...next.events]; page = next; }
    } catch (e) { refusal = eventsRefusal((e as { status?: number }).status); }
    more = false;
  }
  async function copy(v: string, tag: string): Promise<void> {
    try { await navigator.clipboard.writeText(v); copied = tag; setTimeout(() => { if (copied === tag) copied = null; }, 1400); } catch { copied = null; }
  }
  function when(ts: number): string {
    return Number.isFinite(ts) ? new Date(ts * 1000).toISOString().replace("T", " ").slice(0, 19) + "Z" : "—";
  }
  onMount(() => { void load(); });
  const src = $derived(sourceBadge(page?.source));
</script>

<section class="iel" aria-label="Credential use ledger">
  <header class="iel-head">
    <h3 class="iel-title mono">CREDENTIAL USE · LEDGER</h3>
    {#if page}<span class="iel-src mono" data-tone={src.tone}>{src.label}</span>{/if}
  </header>
  <p class="iel-lede">{page ? src.detail : "Every use of your credential is chained and provable."}</p>

  <div aria-live="polite" role="status">
    {#if loading}
      {#each Array(3) as _, i (i)}<div class="iel-row iel-skel" style="--i:{i}"></div>{/each}
    {:else if refusal}
      <div class="iel-refusal" role="alert">
        <b class="mono">{refusal.headline}</b>
        <span>{refusal.detail}</span>
        {#if refusal.retryable}<button type="button" class="iel-btn mono" onclick={() => void load()}>RETRY</button>{/if}
      </div>
    {:else if events.length === 0}
      <div class="iel-empty mono">NO CREDENTIAL USE RECORDED YET.</div>
    {:else}
      {#each events as ev, i (ev.global_seq)}
        <article class="iel-row" style="--i:{i}">
          <div class="iel-line">
            <b class="mono iel-type">{ev.event_type}</b>
            <span class="mono iel-seq">#{ev.global_seq}</span>
            <span class="mono iel-when">{when(ev.occurred_at)}</span>
          </div>
          <div class="iel-kv"><span>PRINCIPAL</span><b class="mono">{ev.principal_id || "—"}</b></div>
          <div class="iel-kv"><span>CREDENTIAL</span><b class="mono">{ev.credential_id || "—"}</b></div>
          <div class="iel-hash">
            <span class="mono">LEAF {shortHash(ev.leaf_hash)}</span>
            <button type="button" class="iel-mini mono" onclick={() => copy(ev.leaf_hash, "l" + ev.global_seq)}>{copied === "l" + ev.global_seq ? "COPIED" : "COPY"}</button>
          </div>
        </article>
      {/each}
      {#if hasMore(page)}
        <button type="button" class="iel-btn mono" disabled={more} onclick={() => void loadMore()}>{more ? "LOADING…" : "LOAD OLDER"}</button>
      {:else}
        <p class="iel-end mono">END OF LEDGER.</p>
      {/if}
    {/if}
  </div>
</section>

<style>
  .iel { margin-top: 1.1rem; display: flex; flex-direction: column; gap: .5rem; }
  .iel-head { display: flex; align-items: center; gap: .6rem; }
  .iel-title { margin: 0; font-size: .72rem; letter-spacing: .16em; opacity: .8; }
  .iel-src { font-size: .58rem; letter-spacing: .12em; padding: .15rem .45rem; border-radius: .3rem;
    border: 1px solid color-mix(in srgb, var(--intel) 30%, transparent); }
  .iel-src[data-tone="ok"] { color: var(--proof); border-color: color-mix(in srgb, var(--proof) 45%, transparent); }
  .iel-src[data-tone="warn"] { color: var(--amber); border-color: color-mix(in srgb, var(--amber) 45%, transparent); }
  .iel-lede { margin: 0; font-size: .72rem; opacity: .7; }
  .iel-row { display: flex; flex-direction: column; gap: .25rem; padding: .6rem .7rem; margin-bottom: .4rem;
    border: 1px solid color-mix(in srgb, var(--intel) 20%, transparent); border-radius: .5rem;
    background: color-mix(in srgb, var(--intel) 5%, transparent);
    animation: iel-in .38s ease both; animation-delay: calc(var(--i) * 60ms);
    transition: border-color .15s ease, transform .15s ease; }
  .iel-row:hover { border-color: var(--intel); transform: translateY(-1px); }
  .iel-line { display: flex; align-items: baseline; gap: .5rem; flex-wrap: wrap; }
  .iel-type { font-size: .74rem; letter-spacing: .08em; }
  .iel-seq, .iel-when { font-size: .62rem; opacity: .65; font-variant-numeric: tabular-nums; }
  .iel-kv { display: flex; gap: .5rem; font-size: .66rem; }
  .iel-kv span { min-width: 5.4rem; opacity: .55; letter-spacing: .1em; font-size: .58rem; }
  .iel-kv b { font-weight: 600; word-break: break-all; }
  .iel-hash { display: flex; align-items: center; gap: .5rem; font-size: .62rem; opacity: .8; }
  .iel-mini, .iel-btn { cursor: pointer; font-size: .6rem; letter-spacing: .1em; padding: .3rem .6rem;
    border-radius: .3rem; background: none; color: inherit;
    border: 1px solid color-mix(in srgb, var(--intel) 35%, transparent);
    transition: border-color .14s ease, background .14s ease, transform .12s ease; }
  .iel-mini:hover, .iel-btn:hover:not(:disabled) { border-color: var(--intel); background: color-mix(in srgb, var(--intel) 12%, transparent); }
  .iel-mini:focus-visible, .iel-btn:focus-visible { outline: 2px solid var(--intel); outline-offset: 2px; }
  .iel-btn:disabled { opacity: .45; cursor: not-allowed; }
  .iel-refusal { display: flex; flex-direction: column; gap: .3rem; padding: .7rem; border-radius: .5rem;
    border: 1px solid color-mix(in srgb, var(--amber) 45%, transparent);
    background: color-mix(in srgb, var(--amber) 8%, transparent); font-size: .7rem; }
  .iel-empty, .iel-end { font-size: .66rem; opacity: .6; padding: .5rem 0; }
  .iel-skel { min-height: 4.2rem; animation: iel-pulse 1.2s ease-in-out infinite;
    background: color-mix(in srgb, var(--intel) 9%, transparent); }
  @keyframes iel-in { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: none; } }
  @keyframes iel-pulse { 0%,100% { opacity: .5; } 50% { opacity: 1; } }
  @media (prefers-reduced-motion: reduce) {
    .iel-row, .iel-skel { animation: none; }
    .iel-row:hover { transform: none; }
    .iel-mini, .iel-btn { transition: none; }
  }
</style>
