<script lang="ts">
  // The feed's mode leads, because a seed feed dressed as live news is the exact
  // lie this deck refuses. Corrections render as hash transitions, never edits.
  import { loadNews, loadNewsHealth, loadNewsItem, loadNewsProof, submitCorrection,
           feedTier, stanceTone, itemId, headline, publisher, ago,
           type NewsPayload, type NewsHealth, type NewsItem, type NewsCorrection } from "../lib/news";
  import { verifyNewsProof, type NewsProofVerdict, type NewsProofShape } from "../lib/newsProof";
  type NewsProofShapeLike = NewsProofShape;
  import type { Prov } from "../lib/provenance";

  let feed = $state<Prov<NewsPayload> | null>(null);
  let health = $state<Prov<NewsHealth> | null>(null);
  let rows = $state<NewsItem[]>([]);
  let cursor = $state<string | null>(null);
  let open = $state<string | null>(null);
  let detail = $state<NewsItem | null>(null);
  let proof = $state<Record<string, unknown> | null>(null);
  let pv = $state<NewsProofVerdict | null>(null);
  let proving = $state(false);
  let busy = $state(false);
  let more = $state(false);
  let announce = $state("");
  let reason = $state("");
  let newHead = $state("");
  let sending = $state(false);
  let outcome = $state<string | null>(null);
  let outcomeOk = $state(false);
  let now = $state(Date.now());

  const f = $derived(feed?.value ?? null);
  const h = $derived(health?.value ?? null);
  const tier = $derived(feedTier(h?.feed_mode ?? f?.feed_mode ?? ""));
  const corrections = $derived((detail?.corrections ?? []) as NewsCorrection[]);


  async function refresh(): Promise<void> {
    busy = true;
    const [n, hl] = await Promise.all([loadNews(), loadNewsHealth()]);
    feed = n; health = hl;
    rows = n.value?.items ?? [];
    cursor = n.value?.next_cursor ?? null;
    busy = false;
    announce = n.source === "live"
      ? `Feed ${tier.label}, ${rows.length} item${rows.length === 1 ? "" : "s"}.`
      : `Feed: ${n.reason ?? "unavailable"}.`;
  }

  async function loadMore(): Promise<void> {
    if (!cursor || more) return;
    more = true;
    const n = await loadNews(undefined, cursor);
    const add = n.value?.items ?? [];
    const seen = new Set(rows.map(itemId));
    rows = [...rows, ...add.filter((x) => !seen.has(itemId(x)))];
    cursor = n.value?.next_cursor ?? null;
    more = false;
    announce = `${add.length} more item${add.length === 1 ? "" : "s"} loaded.`;
  }

  async function pick(id: string): Promise<void> {
    if (!id) return;
    open = id; outcome = null; detail = null; proof = null;
    const d = await loadNewsItem(id);
    detail = d.source === "live" ? d.value : (rows.find((r) => itemId(r) === id) ?? null);
    const pf = await loadNewsProof(id);
    proof = pf.source === "live" ? pf.value : null;
    pv = null;
    announce = "Item opened.";
  }

  async function runProof(): Promise<void> {
    if (!proof || proving) return;
    proving = true;
    pv = await verifyNewsProof(proof as NewsProofShapeLike, detail ?? undefined);
    proving = false;
    announce = `${pv.headline}. ${pv.detail}`;
  }

  async function correct(): Promise<void> {
    if (!open || sending) return;
    sending = true; outcome = null;
    const r = await submitCorrection(open, { reason, new_headline: newHead || undefined });
    sending = false; outcomeOk = r.ok;
    outcome = r.ok
      ? `Correction recorded. Hash ${String(r.value.original_content_hash ?? "?").slice(0, 12)}… → ${String(r.value.new_content_hash ?? "?").slice(0, 12)}…`
      : r.reason;
    announce = outcome;
    if (r.ok) { reason = ""; newHead = ""; await pick(open); }
  }

  $effect(() => { void refresh(); });
  $effect(() => {
    const id = setInterval(() => { if (!document.hidden) now = Date.now(); }, 30000);
    return () => clearInterval(id);
  });
</script>

<section class="nf" aria-label="Oracle news feed">
  <header class="nf-head">
    <h3 class="nf-title">ORACLE · NEWS</h3>
    <span class="nf-badge {tier.tier}" class:pulse={tier.label === "LIVE"}>{tier.label}</span>
    <span class="nf-count mono">{rows.length}</span>
    {#if feed && feed.source !== "live"}<span class="nf-src">{feed.source}</span>{/if}
    <span class="nf-gap"></span>
    {#if h?.upstream_url_masked}
      <span class="nf-up mono" title="Upstream host only — never the full URL">{h.upstream_url_masked}</span>
    {/if}
  </header>

  {#if tier.label !== "LIVE"}
    <p class="nf-why">
      {f?.reason ?? "This feed is not live."}
      {#if tier.label === "SEED"}Seed items are fixtures, not reported events.{/if}
      {#if h && h.upstream_configured === false}No upstream is configured.{/if}
    </p>
  {/if}

  {#if busy && rows.length === 0}
    <ul class="nf-list" aria-hidden="true">
      {#each Array(4) as _, i (i)}
        <li class="nf-sk" style="--d:{i * 70}ms"><span></span><span></span></li>
      {/each}
    </ul>
  {:else if rows.length === 0}
    <div class="nf-empty">
      <span class="nf-orb" aria-hidden="true"></span>
      <p class="nf-empty-t mono">NO ITEMS</p>
      <p class="nf-empty-s">The feed answered, and it is empty. Nothing is invented to fill this space.</p>
    </div>
  {:else}
    <ul class="nf-list">
      {#each rows as it, i (itemId(it) || i)}
        {@const id = itemId(it)}
        {@const st = stanceTone(it.stance)}
        <li style="--i:{i}">
          <button type="button" class="nf-row" class:on={open === id} onclick={() => pick(id)}>
            <i class="nf-stance {st}" aria-hidden="true" title="stance: {it.stance ?? 'neutral'}"></i>
            <span class="nf-body">
              <span class="nf-h">{headline(it)}</span>
              <span class="nf-meta mono">
                {#if publisher(it)}<span class="nf-pub">{publisher(it)}</span>{/if}
                {#if it.source_tier}<span class="nf-tier">{it.source_tier.toUpperCase()}</span>{/if}
                {#if ago(it.published_at, now)}<span>{ago(it.published_at, now)}</span>{/if}
                {#if (it.corrections ?? []).length}<span class="nf-corr">CORRECTED ×{(it.corrections ?? []).length}</span>{/if}
              </span>
            </span>
            <i class="nf-chev" aria-hidden="true">›</i>
          </button>
        </li>
      {/each}
    </ul>
    {#if cursor}
      <button type="button" class="nf-more mono" onclick={loadMore} disabled={more}>
        {more ? "LOADING…" : "LOAD MORE"}
      </button>
    {/if}
  {/if}

  {#if open && detail}
    <div class="nf-detail">
      <h4 class="nf-dh">{headline(detail)}</h4>
      {#if detail.summary}<p class="nf-ds">{detail.summary}</p>{/if}
      <div class="nf-facts mono">
        {#if detail.content_hash}<span>content {String(detail.content_hash).slice(0, 20)}…</span>{/if}
        {#if detail.leaf_hash}<span>leaf {String(detail.leaf_hash).slice(0, 20)}…</span>{/if}
        {#if detail.receipt_id}<span>receipt {detail.receipt_id}</span>{/if}
        {#if detail.cluster_id}<span>cluster {detail.cluster_id}</span>{/if}
      </div>
      {#if detail.url}
        <a class="nf-link mono" href={detail.url} target="_blank" rel="noopener noreferrer">OPEN SOURCE ↗</a>
      {/if}
      <div class="nf-proofbox">
        <div class="nf-proofhead">
          <span class="nf-k mono">INCLUSION PROOF</span>
          {#if pv}<span class="nf-vpill" class:warn={pv.headline !== "PATH SERVED"}>{pv.headline}</span>{/if}
          <span class="nf-gap"></span>
          {#if proof}
            <button type="button" class="nf-vrun" onclick={runProof} disabled={proving}>
              {proving ? "CHECKING…" : pv ? "RE-CHECK" : "CHECK PROOF"}
            </button>
          {/if}
        </div>
        {#if !proof}
          <p class="nf-proof mono">No inclusion proof was served for this item.</p>
        {:else if !pv}
          <p class="nf-proof mono">A proof object was served. Nothing has been recomputed yet.</p>
        {:else}
          <p class="nf-proof mono" class:warnline={!pv.inclusionPossible}>{pv.detail}</p>
          <p class="nf-proof mono" class:okline={pv.leaf === "match"} class:warnline={pv.leaf === "differs"}>{pv.leafNote}</p>
          <p class="nf-proof mono">{pv.anchor}</p>
        {/if}
      </div>

      {#if corrections.length}
        <ul class="nf-corrlist">
          {#each corrections as c, i (c.correction_id ?? i)}
            <li class="nf-corrrow">
              <span class="nf-corrwhy">{c.reason ?? "corrected"}</span>
              <span class="nf-hashmove mono">
                {String(c.original_content_hash ?? "?").slice(0, 10)}…<i aria-hidden="true">→</i>{String(c.new_content_hash ?? "?").slice(0, 10)}…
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
    background: radial-gradient(140% 100% at 100% 0%, color-mix(in oklch, var(--violet-soft) 6%, transparent), transparent 60%),
      color-mix(in oklch, var(--ink) 3%, transparent); }
  .nf-head { display: flex; align-items: center; gap: 8px; margin-bottom: 10px; flex-wrap: wrap; }
  .nf-gap { flex: 1; }
  .nf-title { margin: 0; font: 700 10.5px/1 var(--mono, monospace); letter-spacing: .24em; color: var(--ink); }
  .nf-badge { font: 700 8px/1 var(--mono, monospace); letter-spacing: .16em; padding: 4px 8px; border-radius: 999px;
    animation: nf-pop .32s cubic-bezier(.2,1.3,.4,1) both; }
  .nf-badge.good { color: var(--ok); background: color-mix(in oklch, var(--ok) 12%, transparent);
    border: 1px solid color-mix(in oklch, var(--ok) 50%, transparent); }
  .nf-badge.warn { color: var(--warn-hi); background: color-mix(in oklch, var(--warn-hi) 12%, transparent);
    border: 1px solid color-mix(in oklch, var(--warn-hi) 50%, transparent); }
  .nf-badge.info { color: var(--acc-soft); background: color-mix(in oklch, var(--acc-soft) 12%, transparent);
    border: 1px solid color-mix(in oklch, var(--acc-soft) 50%, transparent); }
  .nf-badge.pulse { animation: nf-pop .32s cubic-bezier(.2,1.3,.4,1) both, nf-live 2.4s ease-in-out 1s infinite; }
  .nf-count { font-size: 9px; color: var(--ink-dim); }
  .nf-src, .nf-up { font: 700 7.5px/1 var(--mono, monospace); letter-spacing: .14em; color: var(--ink-faint); }
  .nf-why { margin: 0 0 10px; font-size: 9.5px; line-height: 1.55; color: var(--warn-hi);
    border-left: 2px solid var(--warn-hi); padding-left: 10px; }
  .nf-list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 2px; }
  .nf-list li { animation: nf-in .34s ease calc(var(--i, 0) * 40ms) both; }
  .nf-row { width: 100%; text-align: left; display: flex; align-items: center; gap: 9px;
    padding: 8px 9px; border-radius: 8px; cursor: pointer; background: transparent; border: 1px solid transparent;
    transition: background .16s ease, border-color .16s ease, transform .16s ease; }
  .nf-row:hover { background: color-mix(in oklch, var(--ink) 6%, transparent); transform: translateX(3px); }
  .nf-row:hover .nf-chev { opacity: 1; transform: translateX(2px); }
  .nf-row.on { border-color: color-mix(in oklch, var(--acc-soft) 45%, transparent);
    background: color-mix(in oklch, var(--acc-soft) 8%, transparent); }
  .nf-row:focus-visible, .nf-go:focus-visible, .nf-i:focus-visible, .nf-more:focus-visible, .nf-link:focus-visible {
    outline: 2px solid var(--acc-soft); outline-offset: 2px; }
  .nf-stance { flex: none; width: 5px; height: 5px; border-radius: 50%; background: var(--ink-faint); }
  .nf-stance.pos { background: var(--ok); box-shadow: 0 0 7px color-mix(in oklch, var(--ok) 60%, transparent); }
  .nf-stance.neg { background: var(--bad); box-shadow: 0 0 7px color-mix(in oklch, var(--bad) 60%, transparent); }
  .nf-body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 3px; }
  .nf-h { font-size: 11px; line-height: 1.4; color: var(--ink); text-wrap: pretty; }
  .nf-meta { display: flex; gap: 7px; flex-wrap: wrap; font-size: 7.5px; letter-spacing: .1em; color: var(--ink-faint); }
  .nf-pub { color: var(--ink-dim); }
  .nf-tier { border: 1px solid var(--line); border-radius: 3px; padding: 1px 4px; }
  .nf-corr { color: var(--warn-hi); border: 1px solid color-mix(in oklch, var(--warn-hi) 45%, transparent);
    border-radius: 999px; padding: 1px 6px; }
  .nf-chev { flex: none; font-style: normal; font-size: 13px; color: var(--acc-soft); opacity: 0;
    transition: opacity .16s ease, transform .16s ease; }
  .nf-sk { display: flex; flex-direction: column; gap: 5px; padding: 8px 9px; }
  .nf-sk span { height: 9px; border-radius: 4px; background: linear-gradient(90deg,
      color-mix(in oklch, var(--ink) 6%, transparent), color-mix(in oklch, var(--ink) 14%, transparent),
      color-mix(in oklch, var(--ink) 6%, transparent)); background-size: 220% 100%;
    animation: nf-shim 1.25s ease-in-out var(--d, 0ms) infinite; }
  .nf-sk span:last-child { width: 45%; height: 7px; }
  .nf-more { margin-top: 8px; width: 100%; padding: 7px; border-radius: 7px; cursor: pointer;
    font-size: 8px; letter-spacing: .18em; color: var(--acc-soft); background: transparent;
    border: 1px dashed color-mix(in oklch, var(--acc-soft) 40%, transparent); transition: background .16s ease; }
  .nf-more:hover:not(:disabled) { background: color-mix(in oklch, var(--acc-soft) 10%, transparent); }
  .nf-more:disabled { opacity: .45; cursor: not-allowed; }
  .nf-empty { display: flex; flex-direction: column; align-items: center; gap: 6px; padding: 20px 10px; text-align: center; }
  .nf-orb { width: 22px; height: 22px; border-radius: 50%; border: 1px dashed var(--line);
    background: radial-gradient(circle, color-mix(in oklch, var(--ink-dim) 22%, transparent), transparent 70%);
    animation: nf-breathe 2.8s ease-in-out infinite; }
  .nf-empty-t { margin: 0; font-size: 9px; letter-spacing: .2em; color: var(--ink-dim); }
  .nf-empty-s { margin: 0; font-size: 9px; line-height: 1.5; color: var(--ink-faint); max-width: 34ch; }
  .nf-detail { margin-top: 11px; padding-top: 11px; border-top: 1px dashed var(--line); animation: nf-rise .3s ease both; }
  .nf-dh { margin: 0 0 5px; font-size: 12px; color: var(--ink); text-wrap: balance; }
  .nf-ds { margin: 0 0 7px; font-size: 10px; line-height: 1.6; color: var(--ink-dim); }
  .nf-facts { display: flex; gap: 9px; flex-wrap: wrap; font-size: 8px; color: var(--ink-faint); margin-bottom: 7px; }
  .nf-link { display: inline-block; font-size: 8px; letter-spacing: .14em; color: var(--acc-soft);
    text-decoration: none; border-bottom: 1px solid color-mix(in oklch, var(--acc-soft) 40%, transparent); margin-bottom: 8px; }
  .nf-link:hover { color: var(--ink); }
  .nf-proof { margin: 0 0 8px; font-size: 8.5px; line-height: 1.5; color: var(--ink-faint); }
  .nf-proofbox { margin: 0 0 10px; padding: 9px 10px; border-radius: 8px;
    border: 1px solid var(--line); background: color-mix(in oklch, var(--ink) 4%, transparent); }
  .nf-proofhead { display: flex; align-items: center; gap: 7px; margin-bottom: 6px; flex-wrap: wrap; }
  .nf-vpill { font: 700 7px/1 var(--mono, monospace); letter-spacing: .14em; padding: 3px 7px;
    border-radius: 999px; color: var(--ok); border: 1px solid color-mix(in oklch, var(--ok) 48%, transparent);
    animation: nf-pop .3s cubic-bezier(.2,1.3,.4,1) both; }
  .nf-vpill.warn { color: var(--warn-hi); border-color: color-mix(in oklch, var(--warn-hi) 48%, transparent); }
  .nf-vrun { font: 700 7px/1 var(--mono, monospace); letter-spacing: .14em; padding: 5px 9px;
    border-radius: 999px; cursor: pointer; color: var(--acc-soft); background: transparent;
    border: 1px solid color-mix(in oklch, var(--acc-soft) 45%, transparent); transition: background .16s ease; }
  .nf-vrun:hover:not(:disabled) { background: color-mix(in oklch, var(--acc-soft) 12%, transparent); }
  .nf-vrun:disabled { opacity: .45; cursor: not-allowed; }
  .nf-vrun:focus-visible { outline: 2px solid var(--acc-soft); outline-offset: 2px; }
  .nf-proof.okline { color: var(--ok); }
  .nf-proof.warnline { color: var(--warn-hi); }
  .nf-corrlist { list-style: none; margin: 0 0 9px; padding: 0; display: flex; flex-direction: column; gap: 5px; }
  .nf-corrrow { display: flex; align-items: baseline; gap: 8px; flex-wrap: wrap; padding: 6px 8px;
    border-radius: 6px; border-left: 2px solid var(--warn-hi); background: color-mix(in oklch, var(--warn-hi) 6%, transparent); }
  .nf-corrwhy { flex: 1; min-width: 0; font-size: 9.5px; color: var(--ink-dim); }
  .nf-hashmove { font-size: 8.5px; color: var(--ink-faint); display: inline-flex; gap: 5px; align-items: center; }
  .nf-hashmove i { font-style: normal; color: var(--warn-hi); }
  .nf-nocorr { margin: 0 0 9px; font-size: 8.5px; color: var(--ink-faint); }
  .nf-form { display: flex; gap: 8px; align-items: flex-end; flex-wrap: wrap; }
  .nf-l { flex: 1 1 150px; display: flex; flex-direction: column; gap: 4px; }
  .nf-k { font-size: 7.5px; letter-spacing: .18em; color: var(--ink-dim); }
  .nf-i { padding: 7px 9px; border-radius: 6px; font-size: 11px; color: var(--ink);
    background: color-mix(in oklch, var(--ink) 6%, transparent); border: 1px solid var(--line); }
  .nf-go { flex: none; padding: 8px 13px; border-radius: 6px; cursor: pointer;
    font: 700 8px/1 var(--mono, monospace); letter-spacing: .16em; color: var(--bg-void);
    background: var(--acc-soft); border: 0; transition: filter .16s ease, transform .16s ease; }
  .nf-go:hover:not(:disabled) { transform: translateY(-1px); filter: brightness(1.08); }
  .nf-go:disabled { opacity: .45; cursor: not-allowed; }
  .nf-out { margin: 9px 0 0; font-size: 9px; line-height: 1.55; color: var(--bad);
    border-left: 2px solid var(--bad); padding-left: 9px; overflow-wrap: anywhere; }
  .nf-out.ok { color: var(--ok); border-left-color: var(--ok); }
  .sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
  @keyframes nf-pop { from { opacity: 0; transform: scale(.84); } to { opacity: 1; transform: scale(1); } }
  @keyframes nf-live { 0%,100% { box-shadow: 0 0 0 0 color-mix(in oklch, var(--ok) 40%, transparent); }
    50% { box-shadow: 0 0 0 4px color-mix(in oklch, var(--ok) 0%, transparent); } }
  @keyframes nf-in { from { opacity: 0; transform: translateY(5px); } to { opacity: 1; transform: translateY(0); } }
  @keyframes nf-shim { 0% { background-position: 120% 0; } 100% { background-position: -120% 0; } }
  @keyframes nf-breathe { 0%,100% { opacity: .5; transform: scale(.94); } 50% { opacity: 1; transform: scale(1.06); } }
  @keyframes nf-rise { from { opacity: 0; transform: translateY(4px); } to { opacity: 1; transform: translateY(0); } }
  @media (prefers-reduced-motion: reduce) {
    .nf-badge, .nf-badge.pulse, .nf-list li, .nf-orb, .nf-detail, .nf-sk span, .nf-vpill { animation: none; }
    .nf-row, .nf-go, .nf-chev, .nf-more, .nf-vrun { transition: none; }
    .nf-row:hover, .nf-go:hover:not(:disabled), .nf-row:hover .nf-chev { transform: none; }
  }
</style>
