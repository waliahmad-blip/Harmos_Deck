<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // Square — the market square (screen 1/26 · #/bazar)
  // Search the square before signup — the funnel's front shelf. Filters
  // stack (q, category, type, currency, price band); paging is cursor-
  // shaped, exactly as the gateway serves it. Every card is live or the
  // page says why not — no mock listings, ever.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { link } from "../../lib/live.svelte";
  import { fmtMoney, errLine, LISTING_CATEGORIES, LISTING_TYPES, verdictColor }
    from "../../lib/bazar.svelte";
  import VerdictBadge from "./w/VerdictBadge.svelte";

  interface Card {
    listing_id: string; title: string; price?: number; currency?: string;
    category?: string; listing_type?: string; city?: string; country?: string;
    seller_verdict?: number; seller_deal_count?: number; view_count?: number;
    created_at?: number; status?: string;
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

  const live = $derived(link.gatewayUp);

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

  onMount(() => { sweep(); });
</script>

<section class="bz-panel">
  <div class="bz-spread">
    <div>
      <h2 class="bz-title">THE SQUARE</h2>
      <p class="bz-sub">Every listing on the floor — sealed manifests, masked sellers,
        Verdict scores on the shelf-edge. Browse freely; opening a deal room asks you to enter.</p>
    </div>
    <button class="bz-btn cyan" onclick={() => go("/bazar/sell")}>+ POST A LISTING</button>
  </div>

  <div class="sq-filters">
    <input class="bz-input sq-q" placeholder="Search titles and descriptions…"
           bind:value={q} onkeydown={(e) => e.key === "Enter" && sweep()} />
    <select class="bz-select" bind:value={category} onchange={() => sweep()}>
      <option value="">ALL CATEGORIES</option>
      {#each LISTING_CATEGORIES as c (c)}<option value={c}>{c.toUpperCase()}</option>{/each}
    </select>
    <select class="bz-select" bind:value={listingType} onchange={() => sweep()}>
      <option value="">ALL TYPES</option>
      {#each LISTING_TYPES as t (t)}<option value={t}>{t.toUpperCase()}</option>{/each}
    </select>
    <input class="bz-input sq-num" type="number" min="0" placeholder="MIN" bind:value={minPrice} />
    <input class="bz-input sq-num" type="number" min="0" placeholder="MAX" bind:value={maxPrice} />
    <button class="bz-btn" onclick={() => sweep()} disabled={loading}>
      {loading ? "SWEEPING…" : "SEARCH"}
    </button>
  </div>

  {#if err && live}<div class="bz-err">{err}</div>{/if}

  {#if (!err || !live) && items.length === 0 && !loading}
    <div class="bz-empty">
      {#if !live}
        GATEWAY OFFLINE — the square renders nothing it cannot prove.
      {:else if searched}
        NOTHING ON THE SHELVES MATCHES — widen the filters or post the first listing.
      {:else}
        THE SQUARE IS EMPTY — the first listing is one tap away.
      {/if}
    </div>
  {/if}

  <div class="bz-grid three bz-mt">
    {#each items as c (c.listing_id)}
      <button class="sq-card" onclick={() => open(c)}>
        <div class="sq-card-top">
          <span class="sq-type">{c.listing_type ?? "physical"}</span>
          <span class="sq-cat">{c.category ?? "other"}</span>
        </div>
        <div class="sq-title">{c.title}</div>
        <div class="sq-price">{fmtMoney(c.price, c.currency)}</div>
        <div class="sq-foot">
          <span class="sq-loc">{[c.city, c.country].filter(Boolean).join(", ") || "—"}</span>
          {#if c.seller_verdict !== undefined}
            <span class="sq-v" style="color:{verdictColor(c.seller_verdict)}">V{c.seller_verdict}</span>
          {/if}
        </div>
      </button>
    {/each}
  </div>

  {#if nextCursor}
    <div class="sq-more">
      <button class="bz-btn ghost" onclick={() => { cursor = nextCursor; sweep(true); }} disabled={loading}>
        LOAD MORE SHELVES
      </button>
    </div>
  {/if}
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
  .sq-filters { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; }
  .sq-q { flex: 2; min-width: 200px; }
  .sq-filters .bz-select { flex: 1; min-width: 130px; }
  .sq-num { width: 90px; flex: none; }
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
  .sq-foot { display: flex; justify-content: space-between; font-size: 10.5px; color: var(--dim); }
  .sq-v { font-weight: 600; }
  .sq-more { text-align: center; margin-top: 22px; }
  .sq-law { font-size: 11.5px; color: var(--dim); line-height: 1.6; }
  .sq-law b { display: block; color: var(--ink); font-size: 10px; letter-spacing: 2px; margin-bottom: 6px; }
  .sq-law p { margin: 0; }
</style>
