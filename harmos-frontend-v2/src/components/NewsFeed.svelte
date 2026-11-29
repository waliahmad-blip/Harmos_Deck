<script lang="ts">
  // The feed's mode is the first thing shown, because a seed feed dressed as
  // live news is the exact lie this deck exists to refuse. Corrections are
  // rendered as hash transitions, not silent edits.
  import { loadNews, loadNewsItem, submitCorrection, feedTier, itemId, headline,
           type NewsPayload, type NewsItem, type NewsCorrection } from "../lib/news";
  import type { Prov } from "../lib/provenance";

  let feed = $state<Prov<NewsPayload> | null>(null);
  let open = $state<string | null>(null);
  let detail = $state<NewsItem | null>(null);
  let busy = $state(false);
  let announce = $state("");
  let reason = $state("");
  let newHead = $state("");
  let sending = $state(false);
  let outcome = $state<string | null>(null);
  let outcomeOk = $state(false);

  const f = $derived(feed?.value ?? null);
  const tier = $derived(feedTier(f?.feed_mode ?? ""));
  const items = $derived(f?.items ?? []);
  const corrections = $derived((detail?.corrections ?? []) as NewsCorrection[]);

  async function refresh(): Promise<void> {
    busy = true;
    feed = await loadNews();
    busy = false;
    announce = feed.source === "live"
      ? `Feed loaded, ${tier.label}, ${items.length} item${items.length === 1 ? "" : "s"}.`
      : `Feed: ${feed.reason ?? "unavailable"}.`;
  }

  async function pick(id: string): Promise<void> {
    if (!id) return;
    open = id; outcome = null; detail = null;
    const d = await loadNewsItem(id);
    detail = d.value;
    announce = d.source === "live" ? "Item opened." : `Item: ${d.reason ?? "unavailable"}.`;
  }

  async function correct(): Promise<void> {
    if (!open || sending) return;
    sending = true; outcome = null;
    const r = await submitCorrection(open, { reason, new_headline: newHead || undefined });
    sending = false;
    outcomeOk = r.ok;
    outcome = r.ok
      ? `Correction recorded. Hash moved from ${String(r.value.original_content_hash ?? "?").slice(0, 12)}… to ${String(r.value.new_content_hash ?? "?").slice(0, 12)}…`
      : r.reason;
    announce = outcome;
    if (r.ok) { reason = ""; newHead = ""; await pick(open); }
  }

  $effect(() => { void refresh(); });
</script>

<section class="nf" aria-label="Oracle news feed">
  <header class="nf-head">
    <h3 class="nf-title">ORACLE · NEWS</h3>
    {#if f}
      <span class="nf-badge {tier.tier}">{tier.label}</span>
      <span class="nf-count mono">{items.length}</span>
    {/if}
    {#if feed && feed.source !== "live"}<span class="nf-src">{feed.source}</span>{/if}
  </header>

  {#if f && tier.label !== "LIVE"}
    <p class="nf-why">
      {f.reason ?? "This feed is not live."}
      {#if tier.label === "SEED"}Seed items are fixtures, not reported events.{/if}
    </p>
  {/if}

  {#if busy && !f}
    <p class="nf-empty mono">Loading feed…</p>
  {:else if items.length === 0}
    <div class="nf-empty">
      <span class="nf-orb" aria-hidden="true"></span>
      <p class="nf-empty-t mono">NO ITEMS</p>
      <p class="nf-empty-s">The feed answered, and it is empty. Nothing is invented to fill this space.</p>
    </div>
  {:else}
    <ul class="nf-list">
      {#each items as it, i (itemId(it) || i)}
        {@const id = itemId(it)}
        <li>
          <button type="button" class="nf-row" class:on={open === id} onclick={() => pick(id)}>
            <span class="nf-h">{headline(it)}</span>
            {#if it.source || it.source_name}<span class="nf-s mono">{it.source ?? it.source_name}</span>{/if}
            {#if (it.corrections ?? []).length}
              <span class="nf-corr mono" title="This item has been corrected">CORRECTED ×{(it.corrections ?? []).length}</span>
            {/if}
          </button>
        </li>
      {/each}
    </ul>
  {/if}

  {#if open && detail}
    <div class="nf-detail">
      <h4 class="nf-dh">{headline(detail)}</h4>
      {#if detail.summary}<p class="nf-ds">{detail.summary}</p>{/if}
      {#if detail.content_hash}
        <p class="nf-hash mono">content {String(detail.content_hash).slice(0, 24)}…</p>
      {/if}

      {#if corrections.length}
        <ul class="nf-corrlist">
          {#each corrections as c, i (c.correction_id ?? i)}
            <li class="nf-corrrow">
              <span class="nf-corrwhy">{c.reason ?? "corrected"}</span>
              <span class="nf-hashmove mono">
                {String(c.original_content_hash ?? "?").slice(0, 10)}…
                <i aria-hidden="true">→</i>
                {String(c.new_content_hash ?? "?").slice(0, 10)}…
              </span>
            </li>
          {/each}
        </ul>
      {:else}
        <p class="nf-nocorr mono">No corrections. The original hash stands.</p>
      {/if}

      <div class="nf-form">
        <label class="nf-l"><span class="nf-k mono">REASON</span>
          <input class="nf-i" bind:value={reason} placeholder="what was wrong" /></label>
        <label class="nf-l"><span class="nf-k mono">NEW HEADLINE</span>
          <input class="nf-i" bind:value={newHead} placeholder="leave blank to keep" /></label>
        <button type="button" class="nf-go" onclick={correct}
          disabled={sending || !reason.trim() || !newHead.trim()}>
          {sending ? "SENDING…" : "SUBMIT CORRECTION"}
        </button>
      </div>
      {#if outcome}<p class="nf-out mono" class:ok={outcomeOk}>{outcome}</p>{/if}
    </div>
  {/if}
  <p class="sr-only" role="status" aria-live="polite">{announce}</p>
</section>

<style>
  .nf { border: 1px solid var(--line); border-radius: 12px; padding: 13px 15px;
    background: color-mix(in oklch, var(--ink) 3%, transparent); }
  .nf-head { display: flex; align-items: center; gap: 9px; margin-bottom: 10px; flex-wrap: wrap; }
  .nf-title { margin: 0; font: 700 10.5px/1 var(--mono, monospace); letter-spacing: .24em; color: var(--ink); }
  .nf-badge { font: 700 8px/1 var(--mono, monospace); letter-spacing: .16em; padding: 4px 8px; border-radius: 999px;
    animation: nf-pop .32s cubic-bezier(.2,1.3,.4,1) both; }
  .nf-badge.good { color: var(--ok); background: color-mix(in oklch, var(--ok) 12%, transparent);
    border: 1px solid color-mix(in oklch, var(--ok) 50%, transparent); }
  .nf-badge.warn { color: var(--warn); background: color-mix(in oklch, var(--warn) 12%, transparent);
    border: 1px solid color-mix(in oklch, var(--warn) 50%, transparent); }
  .nf-badge.info { color: var(--acc-soft); background: color-mix(in oklch, var(--acc-soft) 12%, transparent);
    border: 1px solid color-mix(in oklch, var(--acc-soft) 50%, transparent); }
  .nf-count { font-size: 9px; color: var(--ink-dim); font-variant-numeric: tabular-nums; }
  .nf-src { font: 700 7.5px/1 var(--mono, monospace); letter-spacing: .16em; color: var(--ink-dim); text-transform: uppercase; }
  .nf-why { margin: 0 0 10px; font-size: 9.5px; line-height: 1.55; color: var(--warn);
    border-left: 2px solid var(--warn); padding-left: 10px; }
  .nf-empty { display: flex; flex-direction: column; align-items: center; gap: 6px; padding: 20px 10px; text-align: center; }
  .nf-orb { width: 22px; height: 22px; border-radius: 50%; border: 1px dashed var(--line);
    background: radial-gradient(circle, color-mix(in oklch, var(--ink-dim) 22%, transparent), transparent 70%);
    animation: nf-breathe 2.8s ease-in-out infinite; }
  .nf-empty-t { margin: 0; font-size: 9px; letter-spacing: .2em; color: var(--ink-dim); }
  .nf-empty-s { margin: 0; font-size: 9px; line-height: 1.5; color: var(--ink-faint); max-width: 34ch; }
  .nf-list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 3px; }
  .nf-row { width: 100%; text-align: left; display: flex; align-items: baseline; gap: 8px; flex-wrap: wrap;
    padding: 7px 8px; border-radius: 7px; cursor: pointer; background: transparent; border: 1px solid transparent;
    transition: background .16s ease, border-color .16s ease, transform .16s ease; }
  .nf-row:hover { background: color-mix(in oklch, var(--ink) 6%, transparent); transform: translateX(2px); }
  .nf-row.on { border-color: color-mix(in oklch, var(--acc-soft) 45%, transparent);
    background: color-mix(in oklch, var(--acc-soft) 8%, transparent); }
  .nf-row:focus-visible, .nf-go:focus-visible, .nf-i:focus-visible { outline: 2px solid var(--acc-soft); outline-offset: 2px; }
  .nf-h { flex: 1; min-width: 0; font-size: 11px; color: var(--ink); }
  .nf-s { font-size: 8px; color: var(--ink-faint); letter-spacing: .1em; }
  .nf-corr { font-size: 7.5px; letter-spacing: .12em; color: var(--warn);
    border: 1px solid color-mix(in oklch, var(--warn) 45%, transparent); border-radius: 999px; padding: 2px 6px; }
  .nf-detail { margin-top: 11px; padding-top: 11px; border-top: 1px dashed var(--line);
    animation: nf-rise .3s ease both; }
  .nf-dh { margin: 0 0 5px; font-size: 12px; color: var(--ink); text-wrap: balance; }
  .nf-ds { margin: 0 0 7px; font-size: 10px; line-height: 1.6; color: var(--ink-dim); }
  .nf-hash { margin: 0 0 8px; font-size: 8.5px; color: var(--ink-faint); overflow-wrap: anywhere; }
  .nf-corrlist { list-style: none; margin: 0 0 9px; padding: 0; display: flex; flex-direction: column; gap: 5px; }
  .nf-corrrow { display: flex; align-items: baseline; gap: 8px; flex-wrap: wrap; padding: 6px 8px;
    border-radius: 6px; border-left: 2px solid var(--warn); background: color-mix(in oklch, var(--warn) 6%, transparent); }
  .nf-corrwhy { flex: 1; min-width: 0; font-size: 9.5px; color: var(--ink-dim); }
  .nf-hashmove { font-size: 8.5px; color: var(--ink-faint); display: inline-flex; gap: 5px; align-items: center; }
  .nf-hashmove i { font-style: normal; color: var(--warn); }
  .nf-nocorr { margin: 0 0 9px; font-size: 8.5px; color: var(--ink-faint); }
  .nf-form { display: flex; gap: 8px; align-items: flex-end; flex-wrap: wrap; }
  .nf-l { flex: 1 1 150px; display: flex; flex-direction: column; gap: 4px; }
  .nf-k { font-size: 7.5px; letter-spacing: .18em; color: var(--ink-dim); }
  .nf-i { padding: 7px 9px; border-radius: 6px; font-size: 11px; color: var(--ink);
    background: color-mix(in oklch, var(--ink) 6%, transparent); border: 1px solid var(--line); }
  .nf-go { flex: none; padding: 8px 13px; border-radius: 6px; cursor: pointer;
    font: 700 8px/1 var(--mono, monospace); letter-spacing: .16em; color: var(--bg-void);
    background: var(--acc-soft); border: 0; transition: filter .16s ease, transform .16s ease; }
  .nf-go:hover:not(:disabled) { transform: translateY(-1px); }
  .nf-go:disabled { opacity: .45; cursor: not-allowed; }
  .nf-out { margin: 9px 0 0; font-size: 9px; line-height: 1.55; color: var(--bad);
    border-left: 2px solid var(--bad); padding-left: 9px; overflow-wrap: anywhere; }
  .nf-out.ok { color: var(--ok); border-left-color: var(--ok); }
  .sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
  @keyframes nf-pop { from { opacity: 0; transform: scale(.84); } to { opacity: 1; transform: scale(1); } }
  @keyframes nf-breathe { 0%,100% { opacity: .5; transform: scale(.94); } 50% { opacity: 1; transform: scale(1.06); } }
  @keyframes nf-rise { from { opacity: 0; transform: translateY(4px); } to { opacity: 1; transform: translateY(0); } }
  @media (prefers-reduced-motion: reduce) {
    .nf-badge, .nf-orb, .nf-detail { animation: none; }
    .nf-row, .nf-go { transition: none; }
    .nf-row:hover, .nf-go:hover:not(:disabled) { transform: none; }
  }
</style>
