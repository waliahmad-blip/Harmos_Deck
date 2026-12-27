<script lang="ts">
  import Join from "./Join.svelte";

  let openSeal = $state("");
  let copiedSeal = $state("");
  let sealTimer: ReturnType<typeof setTimeout> | undefined;
  function stopClick(node: HTMLElement) {
    const guard = (e: Event) => e.stopPropagation();
    node.addEventListener("click", guard);
    return { destroy() { node.removeEventListener("click", guard); } };
  }
  function toggleSeal(h: string): void { openSeal = openSeal === h ? "" : h; }
  async function copySeal(h: string): Promise<void> {
    try { await navigator.clipboard.writeText(h); copiedSeal = h; }
    catch { copiedSeal = "!" + h; }
    clearTimeout(sealTimer);
    sealTimer = setTimeout(() => (copiedSeal = ""), 1900);
  }

  // ═════════════════════════════════════════════════════════════════════
  // Square → THE QUOTE BOARD (screen 2.1C · #/bazar · exchange doctrine)
  // ─────────────────────────────────────────────────────────────────────
  // The market floor re-set as an exchange quote board. Every listing
  // is a quoted line on the tape: type, title, seal, price, verdict,
  // age - one row per quote, hairline-ruled, numbered like a board.
  //
  //   · THE RE-QUOTE - a sweep (search, filter, page) lifts the matching
  //     quotes onto the board with a --silk-stagger cadence between
  //     siblings; rows rise, never lean. The board is a terminal, not
  //     a wall.
  //   · THE FILTER STRIP - every active filter becomes a chip on the
  //     strip above the board; clearing one re-quotes the board.
  //   · THE QUOTE LINE - the search input, engraved with its "/" key.
  //
  // Phase 17 detailing kept in full: skeleton quotes while the first
  // sweep is in flight · JUST SEALED flash on a new head of the board ·
  // honest result-count line · manifest-hash prefix on every quote ·
  // freshness chip · VerdictBadge · realm tag · payment mini-chips ·
  // "/" focuses search. Every quote is live or the page says why not -
  // no mock listings, ever. Ambience: the Ledger Snow (W4).
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { link } from "../../lib/live.svelte";
  import { fmtMoney, errLine, LISTING_TYPES, verdictColor, CATEGORY_GROUPS,
    CATEGORY_META, categoryLabel }
    from "../../lib/bazar.svelte";
  import VerdictBadge from "./w/VerdictBadge.svelte";
  import TrustTags from "./w/TrustTags.svelte";
  import DelegationBundle from "./DelegationBundle.svelte";


  interface Card {
    listing_id: string; title: string; price?: number; currency?: string;
    category?: string; listing_type?: string; city?: string; country?: string;
    seller_verdict?: number; seller_deal_count?: number; view_count?: number;
    seller_trust?: Record<string, unknown>;
    created_at?: number; published_at?: number; status?: string;
    manifest_hash?: string; accepted_methods?: string[]; realm_id?: string;
  }

  let q = $state("");
  let category = $state("");
  let listingType = $state("");
  let minPrice = $state("");
  let maxPrice = $state("");
  let items = $state<Card[]>([]);
  let cursor = $state<string | null>(null);
  let nextCursor = $state<string | null>(null);
  let loading = $state(false);
  let err = $state("");
  let searched = $state(false);
  // EMPTY-BOARD vs NO-MATCH (phase 19): "searched" only means a sweep
  // completed - the first load is a sweep too. The enriched empty-board
  // hero belongs to a genuinely bare square; the no-match line belongs to
  // an ACTIVE filter stack that came back dry.
  const filtering = $derived(!!(q.trim() || category || listingType
    || minPrice.toString().trim() || maxPrice.toString().trim()));
  let justSealedId = $state("");
  let searchEl: HTMLInputElement | undefined;

  const live = $derived(link.gatewayUp);
  // detail 3 - the count line never pretends: "24+" only when the gateway
  // itself says there is another page behind the cursor.
  const countLine = $derived(
    `${items.length}${nextCursor ? "+" : ""} ${items.length === 1 && !nextCursor ? "QUOTE" : "QUOTES"} ON THE BOARD`);

  // THE FILTER STRIP - active filters, each removable with one tap.
  interface Tack { id: string; label: string; clear: () => void }
  const tacks = $derived<Tack[]>([
    ...(q.trim() ? [{ id: "q", label: `“${q.trim().slice(0, 18)}”`, clear: () => { q = ""; sweep(); } }] : []),
    ...(category ? [{ id: "cat", label: categoryLabel(category), clear: () => { category = ""; sweep(); } }] : []),
    ...(listingType ? [{ id: "type", label: listingType.toUpperCase(), clear: () => { listingType = ""; sweep(); } }] : []),
    ...(minPrice.toString().trim() ? [{ id: "min", label: `MIN ${minPrice}`, clear: () => { minPrice = ""; sweep(); } }] : []),
    ...(maxPrice.toString().trim() ? [{ id: "max", label: `MAX ${maxPrice}`, clear: () => { maxPrice = ""; sweep(); } }] : []),
  ]);

  let prevFirstId = "";
  let flashTimer: ReturnType<typeof setTimeout> | undefined;

  async function sweep(append = false): Promise<void> {
    loading = true; err = "";
    try {
      const res = await gateway.bazar.listings({
        q: q || undefined,
        category: category || undefined,
        listing_type: listingType || undefined,
        min_price: minPrice ? Number(minPrice) : undefined,
        max_price: maxPrice ? Number(maxPrice) : undefined,
        cursor: append && cursor ? cursor : undefined,
        limit: 24,
      });
      const list = (res.items ?? res.listings ?? []) as Card[];
      items = append ? [...items, ...list] : list;
      nextCursor = res.next_cursor ?? null;
      cursor = res.cursor ?? null;
      searched = true;
      // detail 2 - a fresh head of the board is a seal event the eye can
      // catch; flash it emerald for a few seconds, then settle.
      const head = !append && items.length ? items[0].listing_id : "";
      if (head && prevFirstId && head !== prevFirstId) {
        justSealedId = head;
        if (flashTimer) clearTimeout(flashTimer);
        flashTimer = setTimeout(() => { justSealedId = ""; }, 6000);
      }
      if (!append) prevFirstId = head || prevFirstId;
    } catch (e) {
      err = errLine(e);
      if (!append) items = [];
    } finally {
      loading = false;
    }
  }

  function open(c: Card): void {
    gateway.bazar.telemetry({ event: "listing_view", listing_id: c.listing_id })
      .catch(() => { /* telemetry is best-effort, never blocks */ });
    go(`/bazar/listing/${c.listing_id}`);
  }

  // detail 5 - freshness from the seal's own timestamp
  function timeAgo(ts?: number): string {
    if (!ts) return "";
    const s = Math.max(0, Date.now() / 1000 - ts);
    if (s < 60) return "JUST NOW";
    if (s < 3600) return `${Math.floor(s / 60)}m AGO`;
    if (s < 86400) return `${Math.floor(s / 3600)}h AGO`;
    return `${Math.floor(s / 86400)}d AGO`;
  }

  // detail 7 - realm_id "rlm_bazar_genesis" → "BAZAR GENESIS"
  function realmTag(realmId?: string): string {
    return (realmId ?? "").replace(/^rlm_/, "").replace(/_/g, " ").toUpperCase();
  }

  // detail 9 - "/" focuses search, unless the operator is already typing
  function onKey(e: KeyboardEvent): void {
    if (e.key !== "/" || e.metaKey || e.ctrlKey || e.altKey) return;
    const t = e.target as HTMLElement | null;
    if (t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA"
              || t.tagName === "SELECT" || t.isContentEditable)) return;
    e.preventDefault();
    searchEl?.focus();
  }

  onMount(() => {
    sweep();
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
      if (flashTimer) clearTimeout(flashTimer);
    };
  });
</script>

<section class="bz-panel nw-hero">
  <div class="nw-hero-body">
    <div class="bz-spread">
      <div>
        <h2 class="bz-title">THE SQUARE - QUOTE BOARD</h2>
<p class="harmos-plain-sub" data-plain-subtitle="1">Discover listings from verified people in your Notary community.</p>

        <p class="bz-sub">Every listing quoted on the board - sealed manifests, masked sellers,
          Verdict scores on the line. Browse freely; opening a deal room asks you to enter.</p>
      </div>
      <button class="bz-btn cyan" data-nav onclick={() => go("/bazar/sell")}>+ LIST AN ASSET</button>
    </div>

    <!-- THE QUOTE LINE + filter row -->
    <div class="nw-filters">
      <input class="bz-input nw-q" placeholder="Query the tape: search titles and descriptions…"
             bind:this={searchEl}
             bind:value={q} onkeydown={(e) => e.key === "Enter" && sweep()} />
      <select aria-label="Filter category" class="bz-select" bind:value={category} onchange={() => sweep()}>
        <option value="">ALL CATEGORIES</option>
        {#each CATEGORY_GROUPS as g (g.id)}
          <optgroup label={g.label}>
            {#each g.slugs as c (c)}<option value={c}>{CATEGORY_META[c].label}</option>{/each}
          </optgroup>
        {/each}
      </select>
      <select aria-label="Filter listing type" class="bz-select" bind:value={listingType} onchange={() => sweep()}>
        <option value="">ALL TYPES</option>
        {#each LISTING_TYPES as t (t)}<option value={t}>{t.toUpperCase()}</option>{/each}
      </select>
      <input class="bz-input nw-num" type="number" min="0" placeholder="MIN" bind:value={minPrice} />
      <input class="bz-input nw-num" type="number" min="0" placeholder="MAX" bind:value={maxPrice} />
      <button class="bz-btn" data-nav onclick={() => sweep()} disabled={loading}>
        {loading ? "QUOTING…" : "SEARCH"}
      </button>
      <span class="nw-slash" title="Press / to jump to search">/</span>
    </div>

    <!-- THE FILTER STRIP - active filters as chips; tap to clear -->
    {#if tacks.length}
      <div class="nw-tackrail" aria-label="Active filters">
        <span class="nw-tackrail-label">ACTIVE FILTERS</span>
        {#each tacks as t (t.id)}
          <button class="nw-tack" data-nav onclick={t.clear}
                  title="Clear this filter">
            {t.label} ✕
          </button>
        {/each}
      </div>
    {/if}

    {#if searched && !err && live}
      <div class="nw-count">{countLine}</div>
    {/if}

    {#if err && live}<div class="bz-err">{err}</div>{/if}

    {#if loading && items.length === 0}
      <!-- skeleton quotes: the shape of the answer while the gateway
           is still answering - blank quote rows on the board -->
      <div class="nw-board bz-mt" aria-busy="true">
        {#each Array(6) as _, i (i)}
          <div class="nw-skel" style="--i:{i}">
            <div class="nw-skel-cell" style="width:64px"></div>
            <div class="nw-skel-cell" style="width:100%"></div>
            <div class="nw-skel-cell" style="width:88px"></div>
            <div class="nw-skel-cell" style="width:64px"></div>
            <div class="nw-skel-cell" style="width:44px"></div>
          </div>
        {/each}
      </div>
    {:else if (!err || !live) && items.length === 0}
      <div class="bz-empty">
        {#if !live}
          GATEWAY OFFLINE - the board quotes nothing it cannot prove.
        {:else if searched && filtering}
          NO QUOTE MATCHES - clear a filter or list the first asset.
        {:else}
          <!-- EMPTY-BOARD ENRICHMENT: a bare board still shows the work -
               what every quote will carry on its line, and the full
               20-tag street vocabulary, live from CATEGORY_GROUPS
               (never a hardcoded copy). -->
          <div class="nw-emptyhero">
            <svg class="nw-wallsign" viewBox="0 0 96 96" aria-hidden="true">
              <!-- the bare board: three quote bars, no quote yet -->
              <line x1="16" y1="78" x2="80" y2="78" stroke="var(--bz-gold)" stroke-width="2.5"
                    stroke-linecap="round"/>
              <rect x="26" y="54" width="7" height="18" fill="none"
                    stroke="var(--dim)" stroke-width="1.5" opacity="0.55"/>
              <rect x="44" y="40" width="7" height="32" fill="none"
                    stroke="var(--dim)" stroke-width="1.5" opacity="0.7"/>
              <rect x="62" y="24" width="7" height="48" fill="none"
                    stroke="var(--bz-gold)" stroke-width="1.8"/>
              <circle cx="47.5" cy="24" r="2.4" fill="var(--seal)"/>
              <path d="M20 34 L34 30 L44 32" stroke="var(--dim)" stroke-width="1.2"
                    stroke-dasharray="2.5 2.5" fill="none" opacity="0.5"/>
            </svg>
            <div class="nw-emptyhero-title">THE BOARD IS BARE - THE FIRST QUOTE IS YOURS</div>
            <p class="nw-emptyhero-sub">Every quote that lands here carries its
              receipt on its line - seal hash · Verdict · realm · payment
              rails · age. Nothing hides in a profile page.</p>
            <div class="nw-vocab">
              {#each CATEGORY_GROUPS as g (g.id)}
                <div class="nw-vocab-row">
                  <span class="nw-vocab-group">{g.label}</span>
                  <span class="nw-vocab-tags">
                    {#each g.slugs as c (c)}<span class="nw-vocab-chip">{CATEGORY_META[c].label}</span>{/each}
                  </span>
                </div>
              {/each}
            </div>
            <button class="bz-btn cyan" data-nav onclick={() => go("/bazar/sell")}>+ LIST THE FIRST ASSET</button>
          </div>
        {/if}
      </div>
    {/if}

    {#if items.length}
      <!-- THE QUOTE BOARD - one ruled line per listing -->
      <div class="nw-board bz-mt">
        <div class="nw-board-head" aria-hidden="true">
          <span>TYPE / CATEGORY</span>
          <span>LISTING</span>
          <span>SEAL</span>
          <span class="nw-num-col">PRICE</span>
          <span class="nw-num-col">VERDICT</span>
        </div>
        {#each items as c, i (c.listing_id)}
          <button class="nw-row" data-nav class:nw-flash={c.listing_id === justSealedId}
                  style="--i:{i % 24}"
                  onclick={() => open(c)}>
            <span class="nw-cell nw-kind">
              <span class="nw-type">{c.listing_type ?? "physical"}</span>
              <span class="nw-cat">{categoryLabel(c.category ?? "other")}</span>
            </span>
            <span class="nw-cell nw-main">
              <span class="nw-title">{c.title}</span>
              <span class="nw-sub">
                <span class="nw-loc">{[c.city, c.country].filter(Boolean).join(", ") || "-"}</span>
                {#if realmTag(c.realm_id)}
                  <span class="nw-realm">{realmTag(c.realm_id)}</span>
                {/if}
                {#if c.accepted_methods && c.accepted_methods.length}
                  {#each c.accepted_methods.slice(0, 3) as m (m)}
                    <span class="nw-rail">{m.replace(/_/g, " ")}</span>
                  {/each}
                  {#if c.accepted_methods.length > 3}
                    <span class="nw-rail more">+{c.accepted_methods.length - 3}</span>
                  {/if}
                {/if}
              </span>
              {#if c.seller_trust}
                <TrustTags trust={c.seller_trust} compact />
              {/if}
              {#if c.listing_id === justSealedId}
                <span class="nw-justsealed">◆ JUST SEALED</span>
              {/if}
            </span>
            <span class="nw-cell nw-sealcol">
              {#if c.manifest_hash}
                {@const h = c.manifest_hash}
                <span class="nw-seal" role="button" tabindex="0" title={h} class:open={openSeal === h}
                  aria-expanded={openSeal === h} aria-label={"Inspect full manifest seal " + h}
                  onclick={(e) => { e.stopPropagation(); toggleSeal(h); }}
                  onkeydown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); e.stopPropagation(); toggleSeal(h); } else if (e.key === "Escape") { openSeal = ""; } }}><i class="nw-seal-dot" aria-hidden="true"></i>SEAL {h.slice(0, 8)}…<i class="nw-seal-caret" aria-hidden="true"></i></span>
                {#if openSeal === h}
                  <div class="nw-seal-read" role="group" aria-label="Manifest seal detail" use:stopClick>
                    <div class="nsr-head"><span class="nsr-k">MANIFEST SEAL</span><span class="nsr-meta">{h.length} HEX · FULL VALUE</span></div>
                    <code class="nsr-hex">{h}</code>
                    <div class="nsr-ops">
                      <span class="nsr-copy" role="button" tabindex="0" onclick={(e) => { e.stopPropagation(); void copySeal(h); }}
                        onkeydown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); e.stopPropagation(); void copySeal(h); } }}>{copiedSeal === h ? "COPIED ✓" : copiedSeal === "!" + h ? "COPY REFUSED" : "COPY FULL"}</span>
                      <span class="nsr-close" role="button" tabindex="0" onclick={(e) => { e.stopPropagation(); openSeal = ""; }}
                        onkeydown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); e.stopPropagation(); openSeal = ""; } }}>CLOSE</span>
                    </div>
                  </div>
                {/if}
              {/if}
              {#if c.published_at ?? c.created_at}
                <span class="nw-age">{timeAgo(c.published_at ?? c.created_at)}</span>
              {/if}
            </span>
            <span class="nw-cell nw-price">{fmtMoney(c.price, c.currency)}</span>
            <span class="nw-cell nw-verdict">
              {#if c.seller_verdict !== undefined}
                <VerdictBadge score={c.seller_verdict} size={16} />
                <span class="nw-v" style="color:{verdictColor(c.seller_verdict)}">V{c.seller_verdict}</span>
              {:else}
                <span class="nw-age">-</span>
              {/if}
            </span>
          </button>
        {/each}
      </div>
    {/if}

    {#if nextCursor}
      <div class="nw-more">
        <button class="bz-btn ghost" data-nav onclick={() => { cursor = nextCursor; sweep(true); }} disabled={loading}>
          LOAD MORE QUOTES
        </button>
      </div>
    {/if}
  </div>
</section>

<section class="bz-panel bz-mt">
  <h3 class="bz-title" style="font-size:12px">HOW THE EXCHANGE KEEPS YOU SAFE</h3>
  <div class="bz-grid three bz-mt">
    <div class="nw-law"><b>SEALED MANIFEST</b><p>The listing you engage against is hash-sealed. If the seller edits it later, the version you saw is provable.</p></div>
    <div class="nw-law"><b>MASKED SELLERS</b><p>Verdict score and sealed history are public; identity is not. Trust the ledger, not the stranger.</p></div>
    <div class="nw-law"><b>ONE ROOM PER LISTING</b><p>Opening a deal reserves the listing - no bidding wars inside the notary, first come first served.</p></div>
  
  <DelegationBundle />
</div>
</section>

<Join />


<p class="a11y-status" role="status" aria-live="polite">{#if err}err{/if}</p>
<style>
  /* hero: the ledger snow lives behind the panel chrome, never over text */
  .nw-hero { position: relative; overflow: hidden; }
  .nw-hero-body { position: relative; z-index: 1; }

  .nw-filters { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; }
  .nw-q { flex: 2; min-width: 200px; font-family: var(--font-mono); font-size: 12px; }
  .nw-filters .bz-select { flex: 1; min-width: 130px; }
  .nw-num { width: 90px; flex: none; }
  .nw-slash {
    font-size: 10px; color: var(--dim); border: 1px solid var(--line);
    border-radius: 3px; padding: 2px 8px; user-select: none;
    font-family: var(--font-mono);
  }

  /* ── THE FILTER STRIP ─────────────────────────────────────────────── */
  .nw-tackrail {
    display: flex; gap: 8px; flex-wrap: wrap; align-items: center;
    margin-top: 12px; padding-top: 10px;
    border-top: 1px solid var(--bz-gold-line, rgb(var(--pal-2e2e2e)));
  }
  .nw-tackrail-label { font-size: 8.5px; letter-spacing: 2px; color: var(--dim); }
  .nw-tack {
    display: inline-flex; align-items: center; gap: 7px;
    font-family: var(--font-mono); font-size: 9px; letter-spacing: 1.6px;
    color: var(--bz-gold-ink, rgb(var(--pal-e8e8e8))); cursor: pointer;
    background: var(--bz-gold-faint, rgb(var(--pal-ffffff) / 0.05));
    border: 1px solid var(--bz-gold-line, rgb(var(--pal-2e2e2e)));
    border-radius: 3px; padding: 4px 9px;
    transition: background var(--silk-1) var(--silk-out),
                transform var(--silk-1) var(--silk-out);
  }
  .nw-tack:hover { background: var(--bz-gold-glow, rgb(var(--pal-ffffff) / 0.08)); transform: translateY(-1px); }

  .nw-count {
    margin-top: 10px; font-size: 9.5px; letter-spacing: 2px; color: var(--dim);
    font-family: var(--font-mono);
  }

  /* ── THE QUOTE BOARD ──────────────────────────────────────────────── */
  .nw-board {
    border: 1px solid var(--line); border-radius: 4px;
    overflow: hidden;
    background: rgb(var(--pal-ffffff) / 0.012);
  }
  .nw-board-head {
    display: grid;
    grid-template-columns: 150px 1fr 150px 130px 100px;
    gap: 14px; align-items: center;
    padding: 9px 16px;
    border-bottom: 1px solid var(--line);
    background: rgb(var(--pal-ffffff) / 0.03);
    font-size: 8.5px; letter-spacing: 2.2px; color: var(--dim);
    font-family: var(--font-mono);
  }
  .nw-num-col { text-align: right; }

  .nw-row {
    display: grid;
    grid-template-columns: 150px 1fr 150px 130px 100px;
    gap: 14px; align-items: center;
    width: 100%; text-align: left; cursor: pointer; font-family: inherit;
    border: none; border-bottom: 1px solid var(--line);
    border-left: 2px solid transparent;
    background: none;
    padding: 12px 16px 12px 14px;
    color: var(--ink);
    animation: nw-quote-in var(--silk-2) var(--silk-out) both;
    animation-delay: calc(var(--i) * var(--silk-stagger, 48ms));
    transition: background var(--silk-1) var(--silk-out),
                border-left-color var(--silk-1) var(--silk-out);
  }
  .nw-row:last-child { border-bottom: none; }
  .nw-row:hover {
    background: rgb(var(--pal-ffffff) / 0.035);
    border-left-color: var(--bz-gold);
  }
  @keyframes nw-quote-in {
    0% { opacity: 0; transform: translateY(-6px); }
    100% { opacity: 1; transform: translateY(0); }
  }

  .nw-cell { display: flex; flex-direction: column; gap: 4px; min-width: 0; }
  .nw-type, .nw-cat {
    font-size: 8.5px; letter-spacing: 1.6px; color: var(--dim);
    text-transform: uppercase; font-family: var(--font-mono);
  }
  .nw-type { color: var(--bz-gold-ink, rgb(var(--pal-e8e8e8))); }
  .nw-main { gap: 5px; }
  .nw-title {
    font-size: 13.5px; font-weight: 500; line-height: 1.35;
    overflow: hidden; text-overflow: ellipsis;
    display: -webkit-box; -webkit-line-clamp: 2; line-clamp: 2; -webkit-box-orient: vertical;
  }
  .nw-sub { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
  .nw-loc { font-size: 9.5px; color: var(--dim); letter-spacing: 0.6px; }
  .nw-realm {
    font-size: 8px; letter-spacing: 1.4px; color: var(--dim);
    border: 1px solid var(--line); border-radius: 3px; padding: 2px 6px;
  }
  .nw-rail {
    font-size: 8px; letter-spacing: 1px; text-transform: uppercase;
    color: var(--dim); background: rgb(var(--pal-ffffff) / 0.03);
    border-radius: 3px; padding: 2px 6px; font-family: var(--font-mono);
  }
  .nw-rail.more { color: var(--bz-gold-ink, rgb(var(--pal-e8e8e8))); }

  .nw-sealcol { gap: 5px; }
  .nw-seal {
    font-size: 8.5px; letter-spacing: 1px; color: var(--seal);
    border: 1px solid rgb(var(--pal-00bb7f) / 0.25); border-radius: 3px;
    padding: 2px 6px; font-family: var(--font-mono);
    align-self: flex-start;
  }
  .nw-age { font-size: 8.5px; letter-spacing: 1px; color: var(--dim); font-family: var(--font-mono); }

  .nw-price {
    font-family: var(--font-mono); font-size: 15px; font-weight: 600;
    color: var(--bz-gold-ink, rgb(var(--pal-e8e8e8))); text-align: right;
    font-variant-numeric: tabular-nums;
  }
  .nw-verdict {
    flex-direction: row; align-items: center; gap: 6px;
    justify-content: flex-end;
  }
  .nw-v { font-weight: 600; font-family: var(--font-mono); font-size: 12px; }

  .nw-justsealed {
    font-size: 9px; letter-spacing: 2px; color: var(--seal);
    font-family: var(--font-mono);
    animation: nw-pulse 1.2s ease-in-out infinite;
  }
  .nw-flash {
    border-left-color: var(--seal);
    background: rgb(var(--pal-00bb7f) / 0.05);
  }
  @keyframes nw-pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.45; } }

  .nw-more { text-align: center; margin-top: 22px; }
  .nw-law { font-size: 11.5px; color: var(--dim); line-height: 1.6; }
  .nw-law b { display: block; color: var(--ink); font-size: 10px; letter-spacing: 2px; margin-bottom: 6px; }
  .nw-law p { margin: 0; }

  /* skeleton quotes - blank ruled lines, shimmer preserved */
  .nw-skel {
    display: grid;
    grid-template-columns: 150px 1fr 150px 130px 100px;
    gap: 14px; align-items: center;
    padding: 14px 16px;
    border-bottom: 1px solid var(--line);
  }
  .nw-skel:last-child { border-bottom: none; }
  .nw-skel-cell {
    height: 12px; border-radius: 3px;
    background: linear-gradient(90deg,
      rgb(var(--pal-ffffff) / 0.03) 25%, rgb(var(--pal-ffffff) / 0.07) 50%,
      rgb(var(--pal-ffffff) / 0.03) 75%);
    background-size: 200% 100%;
    animation: nw-shimmer 1.4s linear infinite;
  }
  @keyframes nw-shimmer {
    from { background-position: 200% 0; }
    to { background-position: -200% 0; }
  }

  @media (prefers-reduced-motion: reduce) {
    .nw-row { animation: none; }
    .nw-justsealed, .nw-skel-cell { animation: none; }
    .nw-flash { background: none; }
  }

  /* ── EMPTY-BOARD ENRICHMENT ───────────────────────────────────────── */
  .nw-emptyhero { text-align: center; padding: 30px 14px 10px; }
  .nw-wallsign { width: 72px; height: 72px; margin-bottom: 14px; }
  .nw-emptyhero-title {
    font-size: 12.5px; letter-spacing: 3px; color: var(--ink);
    margin-bottom: 10px; font-weight: 500;
  }
  .nw-emptyhero-sub {
    font-size: 11.5px; color: var(--dim); line-height: 1.7;
    margin: 0 0 20px;
  }
  .nw-vocab {
    display: flex; flex-direction: column; gap: 8px;
    margin: 0 0 22px;
  }
  .nw-vocab-row {
    display: flex; gap: 12px; align-items: baseline;
    flex-wrap: wrap; justify-content: center;
  }
  .nw-vocab-group {
    font-size: 9px; letter-spacing: 2px; color: var(--bz-gold-ink, rgb(var(--pal-e8e8e8)));
    min-width: 132px; text-align: right; flex-shrink: 0;
    font-family: var(--font-mono);
  }
  .nw-vocab-tags { display: flex; gap: 5px; flex-wrap: wrap; flex: 1; }
  .nw-vocab-chip {
    font-size: 9px; letter-spacing: 1.2px; color: var(--dim);
    border: 1px solid var(--line); border-radius: 999px; padding: 3px 9px;
  }
  @media (max-width: 900px) {
    .nw-board-head { display: none; }
    .nw-row, .nw-skel {
      grid-template-columns: 1fr 120px;
      grid-template-areas:
        "main price"
        "kind verdict"
        "seal seal";
    }
    .nw-kind { grid-area: kind; flex-direction: row; gap: 8px; }
    .nw-main { grid-area: main; }
    .nw-sealcol { grid-area: seal; flex-direction: row; align-items: center; }
    .nw-price { grid-area: price; align-self: start; }
    .nw-verdict { grid-area: verdict; }
  }
  @media (max-width: 700px) {
    .nw-vocab-group { min-width: 0; width: 100%; text-align: left; }
  }

  .nw-seal { cursor: pointer; user-select: none; display: inline-flex; align-items: center; gap: 5px; transition: color .18s ease, border-color .18s ease, background .18s ease; }
  .nw-seal:hover { color: var(--warn-hi); border-color: rgba(251,191,36,0.5); background: rgba(251,191,36,0.06); }
  .nw-seal:active { transform: translateY(1px); }
  .nw-seal:focus-visible { outline: none; border-color: var(--warn-hi); box-shadow: 0 0 0 2px rgba(251,191,36,0.25); }
  .nw-seal.open { color: var(--warn-hi); border-color: rgba(251,191,36,0.55); }
  .nw-seal-dot { width: 4px; height: 4px; border-radius: 50%; background: var(--aegis); box-shadow: 0 0 6px rgba(245,158,11,0.8); animation: nsr-breathe 2.6s ease-in-out infinite; flex: none; }
  .nw-seal-caret { width: 0; height: 0; border-left: 3px solid transparent; border-right: 3px solid transparent; border-top: 4px solid currentColor; opacity: 0.55; transition: transform .22s ease, opacity .22s ease; flex: none; }
  .nw-seal.open .nw-seal-caret { transform: rotate(180deg); opacity: 1; }
  .nw-seal-read { display: flex; flex-direction: column; gap: 7px; margin-top: 6px; padding: 9px 11px; border-radius: 6px; border: 1px solid rgba(251,191,36,0.28); border-left: 2px solid rgba(251,191,36,0.6); background: rgba(8,12,18,0.72); box-shadow: 0 6px 22px rgba(0,0,0,0.4); animation: nsr-in .24s cubic-bezier(.2,.7,.2,1) both; }
  .nsr-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; font-family: 'JetBrains Mono', monospace; font-size: 7.5px; letter-spacing: 0.14em; }
  .nsr-k { color: rgba(251,191,36,0.85); }
  .nsr-meta { color: rgba(122,160,210,0.55); }
  .nsr-hex { display: block; font-family: 'JetBrains Mono', monospace; font-size: 9px; line-height: 1.75; letter-spacing: 0.04em; font-variant-numeric: tabular-nums; word-break: break-all; user-select: text; color: rgba(200,222,248,0.9); padding: 6px 8px; border-radius: 4px; background: rgba(2,4,6,0.6); border: 1px solid rgba(122,160,210,0.14); }
  .nsr-ops { display: flex; gap: 6px; }
  .nsr-copy, .nsr-close { font-family: 'JetBrains Mono', monospace; font-size: 7px; letter-spacing: 0.12em; padding: 3px 9px; border-radius: 4px; cursor: pointer; user-select: none; border: 1px solid rgba(122,160,210,0.22); color: rgba(168,200,240,0.75); transition: color .16s ease, border-color .16s ease, background .16s ease, transform .1s ease; }
  .nsr-copy:hover { color: var(--warn-hi); border-color: rgba(251,191,36,0.5); background: rgba(251,191,36,0.07); }
  .nsr-close:hover { color: rgba(200,222,248,0.95); border-color: rgba(122,160,210,0.45); }
  .nsr-copy:active, .nsr-close:active { transform: translateY(1px); }
  .nsr-copy:focus-visible, .nsr-close:focus-visible { outline: none; border-color: var(--warn-hi); box-shadow: 0 0 0 2px rgba(251,191,36,0.25); }
  @keyframes nsr-breathe { 0%,100% { opacity: .45; } 50% { opacity: 1; } }
  @keyframes nsr-in { from { opacity: 0; transform: translateY(-4px); } to { opacity: 1; transform: none; } }
  @media (max-width: 760px) { .nsr-hex { font-size: 8px; } .nsr-head { font-size: 7px; } .nw-seal-read { padding: 8px 9px; } }
  @media (prefers-reduced-motion: reduce) { .nw-seal-dot { animation: none; opacity: .9; } .nw-seal-read { animation: none; } .nw-seal, .nw-seal-caret, .nsr-copy, .nsr-close { transition: none; } .nw-seal:active, .nsr-copy:active, .nsr-close:active { transform: none; } }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  input:focus-visible, select:focus-visible { outline: 2px solid var(--acc, #00e5ff); outline-offset: 1px; }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); clip-path: inset(50%); white-space: nowrap; }
</style>
