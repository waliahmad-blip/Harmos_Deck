<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // Square — the market square (screen 1/26 · #/bazar)
  // Search the square before signup — the funnel's front shelf. Filters
  // stack (q, category, type, currency, price band); paging is cursor-
  // shaped, exactly as the gateway serves it. Every card is live or the
  // page says why not — no mock listings, ever.
  //
  // Phase 17 detailing (founder pick: Merkle Rain ambience + the full
  // nine-detail menu):
  //   1. skeleton shelves while the first sweep is in flight
  //   2. JUST SEALED flash when a sweep finds a new head of the shelf
  //   3. honest result-count line under the filters
  //   4. manifest-hash prefix on every card (the seal, made visible)
  //   5. freshness chip — how long ago the listing was sealed
  //   6. VerdictBadge on cards (replaces bare V-score text)
  //   7. realm tag from the card's own realm_id
  //   8. accepted-payment mini-chips from the card's own list
  //   9. "/" focuses search from anywhere on the page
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
  import MerkleRain from "./w/MerkleRain.svelte";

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
  // EMPTY-SHELF vs NO-MATCH (phase 19): "searched" only means a sweep
  // completed — the first load is a sweep too. The enriched empty-shelf
  // hero belongs to a genuinely bare square; the no-match line belongs to
  // an ACTIVE filter stack that came back dry.
  const filtering = $derived(!!(q.trim() || category || listingType
    || minPrice.toString().trim() || maxPrice.toString().trim()));
  let justSealedId = $state("");
  let searchEl: HTMLInputElement | undefined;

  const live = $derived(link.gatewayUp);
  // detail 3 — the count line never pretends: "24+" only when the gateway
  // itself says there is another page behind the cursor.
  const countLine = $derived(
    `${items.length}${nextCursor ? "+" : ""} ${items.length === 1 && !nextCursor ? "LISTING" : "LISTINGS"} ON THE SHELF`);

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
      // detail 2 — a fresh head of the shelf is a seal event the eye can
      // catch; flash it amber for a few seconds, then settle.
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

  // detail 5 — freshness from the seal's own timestamp
  function timeAgo(ts?: number): string {
    if (!ts) return "";
    const s = Math.max(0, Date.now() / 1000 - ts);
    if (s < 60) return "JUST NOW";
    if (s < 3600) return `${Math.floor(s / 60)}m AGO`;
    if (s < 86400) return `${Math.floor(s / 3600)}h AGO`;
    return `${Math.floor(s / 86400)}d AGO`;
  }

  // detail 7 — realm_id "rlm_bazar_genesis" → "BAZAR GENESIS"
  function realmTag(realmId?: string): string {
    return (realmId ?? "").replace(/^rlm_/, "").replace(/_/g, " ").toUpperCase();
  }

  // detail 9 — "/" focuses search, unless the operator is already typing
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

<section class="bz-panel sq-hero">
  <MerkleRain />
  <div class="sq-hero-body">
    <div class="bz-spread">
      <div>
        <h2 class="bz-title">THE SQUARE</h2>
        <p class="bz-sub">Every listing on the floor — sealed manifests, masked sellers,
          Verdict scores on the shelf-edge. Browse freely; opening a deal room asks you to enter.</p>
      </div>
      <button class="bz-btn cyan" data-nav onclick={() => go("/bazar/sell")}>+ POST A LISTING</button>
    </div>

    <div class="sq-filters">
      <input class="bz-input sq-q" placeholder="Search titles and descriptions…"
             bind:this={searchEl}
             bind:value={q} onkeydown={(e) => e.key === "Enter" && sweep()} />
      <select class="bz-select" bind:value={category} onchange={() => sweep()}>
        <option value="">ALL CATEGORIES</option>
        {#each CATEGORY_GROUPS as g (g.id)}
          <optgroup label={g.label}>
            {#each g.slugs as c (c)}<option value={c}>{CATEGORY_META[c].label}</option>{/each}
          </optgroup>
        {/each}
      </select>
      <select class="bz-select" bind:value={listingType} onchange={() => sweep()}>
        <option value="">ALL TYPES</option>
        {#each LISTING_TYPES as t (t)}<option value={t}>{t.toUpperCase()}</option>{/each}
      </select>
      <input class="bz-input sq-num" type="number" min="0" placeholder="MIN" bind:value={minPrice} />
      <input class="bz-input sq-num" type="number" min="0" placeholder="MAX" bind:value={maxPrice} />
      <button class="bz-btn" data-nav onclick={() => sweep()} disabled={loading}>
        {loading ? "SWEEPING…" : "SEARCH"}
      </button>
      <span class="sq-slash" title="Press / to jump to search">/</span>
    </div>

    {#if searched && !err && live}
      <div class="sq-count">{countLine}</div>
    {/if}

    {#if err && live}<div class="bz-err">{err}</div>{/if}

    {#if loading && items.length === 0}
      <!-- detail 1 — skeleton shelves: the shape of the answer while the
           gateway is still answering -->
      <div class="bz-grid three bz-mt" aria-busy="true">
        {#each Array(6) as _, i (i)}
          <div class="sq-skel">
            <div class="sq-skel-row"></div>
            <div class="sq-skel-title"></div>
            <div class="sq-skel-price"></div>
            <div class="sq-skel-row"></div>
          </div>
        {/each}
      </div>
    {:else if (!err || !live) && items.length === 0}
      <div class="bz-empty">
        {#if !live}
          GATEWAY OFFLINE — the square renders nothing it cannot prove.
        {:else if searched && filtering}
          NOTHING ON THE SHELVES MATCHES — widen the filters or post the first listing.
        {:else}
          <!-- EMPTY-SHELF ENRICHMENT (phase 19): an empty floor still shows
               the work — the seal sigil, what every card will carry on its
               face, and the full 20-tag street vocabulary, live from
               CATEGORY_GROUPS (never a hardcoded copy). -->
          <div class="sq-emptyhero">
            <svg class="sq-sigil" viewBox="0 0 96 96" aria-hidden="true">
              <circle cx="48" cy="48" r="34" fill="none" stroke="#f59e0b"
                      stroke-width="1.5" opacity="0.5" class="sq-sigil-pulse"/>
              <polygon points="48,28 65,38 65,58 48,68 31,58 31,38" fill="none"
                       stroke="#f59e0b" stroke-width="3"/>
              <polygon points="48,40 55,44 55,52 48,56 41,52 41,44" fill="none"
                       stroke="#4aeff7" stroke-width="2" class="sq-sigil-pulse"/>
              <circle cx="48" cy="48" r="2.5" fill="#e6edf4"/>
            </svg>
            <div class="sq-emptyhero-title">THE SHELF IS EMPTY — THE FIRST SEAL IS YOURS</div>
            <p class="sq-emptyhero-sub">Every card that lands here carries its
              receipt on its face — seal hash · Verdict · realm · payment
              rails · age. Nothing hides in a profile page.</p>
            <div class="sq-vocab">
              {#each CATEGORY_GROUPS as g (g.id)}
                <div class="sq-vocab-row">
                  <span class="sq-vocab-group">{g.label}</span>
                  <span class="sq-vocab-tags">
                    {#each g.slugs as c (c)}<span class="sq-vocab-chip">{CATEGORY_META[c].label}</span>{/each}
                  </span>
                </div>
              {/each}
            </div>
            <button class="bz-btn cyan" data-nav onclick={() => go("/bazar/sell")}>+ POST THE FIRST LISTING</button>
          </div>
        {/if}
      </div>
    {/if}

    <div class="bz-grid three bz-mt">
      {#each items as c (c.listing_id)}
        <button class="sq-card" data-nav class:sq-flash={c.listing_id === justSealedId}
                onclick={() => open(c)}>
          <div class="sq-card-top">
            <span class="sq-type">{c.listing_type ?? "physical"}</span>
            <span class="sq-cat">{categoryLabel(c.category ?? "other")}</span>
          </div>
          <div class="sq-title">{c.title}</div>
          <div class="sq-price">{fmtMoney(c.price, c.currency)}</div>

          <div class="sq-meta">
            {#if c.manifest_hash}
              <!-- detail 4 — the seal, visible on the shelf-edge -->
              <span class="sq-seal" title="manifest hash">SEAL {c.manifest_hash.slice(0, 8)}…</span>
            {/if}
            {#if c.published_at ?? c.created_at}
              <!-- detail 5 — freshness -->
              <span class="sq-age">{timeAgo(c.published_at ?? c.created_at)}</span>
            {/if}
            {#if realmTag(c.realm_id)}
              <!-- detail 7 — realm tag -->
              <span class="sq-realm">{realmTag(c.realm_id)}</span>
            {/if}
          </div>

          {#if c.accepted_methods && c.accepted_methods.length}
            <!-- detail 8 — the rails this seller takes, from the card itself -->
            <div class="sq-rails">
              {#each c.accepted_methods.slice(0, 3) as m (m)}
                <span class="sq-rail">{m.replace(/_/g, " ")}</span>
              {/each}
              {#if c.accepted_methods.length > 3}
                <span class="sq-rail more">+{c.accepted_methods.length - 3}</span>
              {/if}
            </div>
          {/if}

          {#if c.seller_trust}
            <!-- phase 22 — the trust chips, computed server-side from the
                 ledger; the card renders, never decides -->
            <TrustTags trust={c.seller_trust} compact />
          {/if}

          {#if c.listing_id === justSealedId}
            <div class="sq-justsealed">◆ JUST SEALED</div>
          {/if}

          <div class="sq-foot">
            <span class="sq-loc">{[c.city, c.country].filter(Boolean).join(", ") || "—"}</span>
            {#if c.seller_verdict !== undefined}
              <!-- detail 6 — the badge, not bare text -->
              <span class="sq-badge">
                <VerdictBadge score={c.seller_verdict} size={16} />
                <span class="sq-v" style="color:{verdictColor(c.seller_verdict)}">V{c.seller_verdict}</span>
              </span>
            {/if}
          </div>
        </button>
      {/each}
    </div>

    {#if nextCursor}
      <div class="sq-more">
        <button class="bz-btn ghost" data-nav onclick={() => { cursor = nextCursor; sweep(true); }} disabled={loading}>
          LOAD MORE SHELVES
        </button>
      </div>
    {/if}
  </div>
</section>

<section class="bz-panel bz-mt">
  <h3 class="bz-title" style="font-size:12px">HOW THE SQUARE KEEPS YOU SAFE</h3>
  <div class="bz-grid three bz-mt">
    <div class="sq-law"><b>SEALED MANIFEST</b><p>The listing you engage against is hash-sealed. If the seller edits it later, the version you saw is provable.</p></div>
    <div class="sq-law"><b>MASKED SELLERS</b><p>Verdict score and sealed history are public; identity is not. Trust the ledger, not the stranger.</p></div>
    <div class="sq-law"><b>ONE ROOM PER LISTING</b><p>Opening a deal reserves the listing — no bidding wars inside the notary, first come first served.</p></div>
  </div>
</section>

<style>
  /* hero: the rain lives behind the panel chrome, never over the text */
  .sq-hero { position: relative; overflow: hidden; }
  .sq-hero-body { position: relative; z-index: 1; }

  .sq-filters { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; }
  .sq-q { flex: 2; min-width: 200px; }
  .sq-filters .bz-select { flex: 1; min-width: 130px; }
  .sq-num { width: 90px; flex: none; }
  .sq-slash {
    font-size: 10px; color: var(--dim); border: 1px solid var(--line);
    border-radius: 5px; padding: 2px 8px; user-select: none;
  }

  .sq-count {
    margin-top: 10px; font-size: 9.5px; letter-spacing: 2px; color: var(--dim);
  }

  .sq-card {
    text-align: left; cursor: pointer; font-family: inherit;
    border: 1px solid var(--line); border-radius: 10px;
    background: rgba(255, 255, 255, 0.02); padding: 14px;
    color: var(--ink); display: flex; flex-direction: column; gap: 8px;
    transition: transform 0.15s, border-color 0.2s, box-shadow 0.2s;
  }
  .sq-card:hover {
    transform: translateY(-2px); border-color: rgba(245, 158, 11, 0.4);
    box-shadow: 0 6px 24px rgba(0, 0, 0, 0.35);
  }
  .sq-card-top { display: flex; justify-content: space-between; }
  .sq-type, .sq-cat {
    font-size: 8.5px; letter-spacing: 1.6px; color: var(--dim);
    text-transform: uppercase;
  }
  .sq-title { font-size: 13.5px; font-weight: 500; line-height: 1.4; min-height: 2.6em; }
  .sq-price { font-size: 16px; color: #f5c66b; font-weight: 600; }

  .sq-meta { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
  .sq-seal {
    font-size: 8.5px; letter-spacing: 1px; color: rgba(74, 239, 247, 0.75);
    border: 1px solid rgba(74, 239, 247, 0.22); border-radius: 4px;
    padding: 2px 6px;
  }
  .sq-age { font-size: 8.5px; letter-spacing: 1px; color: var(--dim); }
  .sq-realm {
    font-size: 8px; letter-spacing: 1.4px; color: var(--dim);
    border: 1px solid var(--line); border-radius: 4px; padding: 2px 6px;
  }
  .sq-rails { display: flex; flex-wrap: wrap; gap: 5px; }
  .sq-rail {
    font-size: 8px; letter-spacing: 1px; text-transform: uppercase;
    color: var(--dim); background: rgba(255, 255, 255, 0.03);
    border-radius: 4px; padding: 2px 6px;
  }
  .sq-rail.more { color: rgba(245, 158, 11, 0.8); }

  .sq-justsealed {
    font-size: 9px; letter-spacing: 2px; color: var(--amber);
    animation: sq-pulse 1.2s ease-in-out infinite;
  }
  .sq-flash {
    border-color: rgba(255, 176, 0, 0.65);
    box-shadow: 0 0 18px rgba(255, 176, 0, 0.18);
  }
  @keyframes sq-pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.45; } }

  .sq-foot { display: flex; justify-content: space-between; font-size: 10.5px; color: var(--dim); }
  .sq-badge { display: inline-flex; align-items: center; gap: 6px; }
  .sq-v { font-weight: 600; }
  .sq-more { text-align: center; margin-top: 22px; }
  .sq-law { font-size: 11.5px; color: var(--dim); line-height: 1.6; }
  .sq-law b { display: block; color: var(--ink); font-size: 10px; letter-spacing: 2px; margin-bottom: 6px; }
  .sq-law p { margin: 0; }

  /* skeleton shelves — same card geometry, shimmering placeholders */
  .sq-skel {
    border: 1px solid var(--line); border-radius: 10px; padding: 14px;
    display: flex; flex-direction: column; gap: 10px;
    background: rgba(255, 255, 255, 0.015);
  }
  .sq-skel-row, .sq-skel-title, .sq-skel-price {
    border-radius: 5px;
    background: linear-gradient(90deg,
      rgba(255,255,255,0.03) 25%, rgba(255,255,255,0.07) 50%,
      rgba(255,255,255,0.03) 75%);
    background-size: 200% 100%;
    animation: sq-shimmer 1.4s linear infinite;
  }
  .sq-skel-row { height: 10px; width: 60%; }
  .sq-skel-title { height: 34px; width: 100%; }
  .sq-skel-price { height: 16px; width: 40%; }
  @keyframes sq-shimmer {
    from { background-position: 200% 0; }
    to { background-position: -200% 0; }
  }

  @media (prefers-reduced-motion: reduce) {
    .sq-justsealed, .sq-skel-row, .sq-skel-title, .sq-skel-price {
      animation: none;
    }
    .sq-flash { box-shadow: none; }
    .sq-sigil-pulse { animation: none; }
  }

  /* ── EMPTY-SHELF ENRICHMENT (phase 19) — sigil reuses sq-pulse; no new
     keyframes (the "no duplicate animations" rule holds). ── */
  .sq-emptyhero { text-align: center; padding: 30px 14px 10px; }
  .sq-sigil { width: 72px; height: 72px; margin-bottom: 14px; }
  .sq-sigil-pulse { animation: sq-pulse 3.2s ease-in-out infinite; }
  .sq-emptyhero-title {
    font-size: 12.5px; letter-spacing: 3px; color: var(--ink);
    margin-bottom: 10px; font-weight: 500;
  }
  .sq-emptyhero-sub {
    font-size: 11.5px; color: var(--dim); line-height: 1.7;
    max-width: 520px; margin: 0 auto 20px;
  }
  .sq-vocab {
    display: flex; flex-direction: column; gap: 8px;
    max-width: 660px; margin: 0 auto 22px;
  }
  .sq-vocab-row {
    display: flex; gap: 12px; align-items: baseline;
    flex-wrap: wrap; justify-content: center;
  }
  .sq-vocab-group {
    font-size: 9px; letter-spacing: 2px; color: var(--amber);
    min-width: 132px; text-align: right; flex-shrink: 0;
  }
  .sq-vocab-tags { display: flex; gap: 5px; flex-wrap: wrap; flex: 1; }
  .sq-vocab-chip {
    font-size: 9px; letter-spacing: 1.2px; color: var(--dim);
    border: 1px solid var(--line); border-radius: 999px; padding: 3px 9px;
  }
  @media (max-width: 700px) {
    .sq-vocab-group { min-width: 0; width: 100%; text-align: left; }
  }
</style>
