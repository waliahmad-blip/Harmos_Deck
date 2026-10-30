<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // Square → THE NOTICE WALL (screen 2.1B · #/bazar · batch 2)
  // ─────────────────────────────────────────────────────────────────────
  // The market floor re-hung as a merchant's pinned-notice wall. Every
  // listing is a notice card held to the wall by a single brass pin.
  //
  //   · THE RE-PIN — a sweep (search, filter, page) lifts the matching
  //     notices and pins them back with a --silk-stagger cadence between
  //     siblings; each card carries a hair of deterministic lean drawn
  //     from its own id, so the wall feels hand-pinned, never gridded.
  //   · THE TACK RAIL — every active filter becomes a brass tack on the
  //     rail above the wall; pulling a tack out removes that filter and
  //     the wall re-pins. The filter row stays for editing; the rail
  //     tells the truth at a glance.
  //   · THE CRIER'S POST — the search input, engraved with its "/" key.
  //
  // Phase 17 detailing kept in full: skeleton notices while the first
  // sweep is in flight · JUST SEALED flash on a new head of the wall ·
  // honest result-count line · manifest-hash prefix on every card ·
  // freshness chip · VerdictBadge · realm tag · payment mini-chips ·
  // "/" focuses search. Every card is live or the page says why not —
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
  // completed — the first load is a sweep too. The enriched empty-wall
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
    `${items.length}${nextCursor ? "+" : ""} ${items.length === 1 && !nextCursor ? "NOTICE" : "NOTICES"} PINNED`);

  // THE TACK RAIL — active filters, each removable with one pull.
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
      // detail 2 — a fresh head of the wall is a seal event the eye can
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

  // the hand-pinned lean: ±1.6°, drawn deterministically from the card's
  // own id so the same notice always leans the same way — character,
  // not noise.
  function lean(id: string): number {
    let h = 0;
    for (let i = 0; i < id.length; i++) h = (h * 31 + id.charCodeAt(i)) >>> 0;
    return ((h % 33) - 16) / 10;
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

<section class="bz-panel nw-hero">
  <MerkleRain />
  <div class="nw-hero-body">
    <div class="bz-spread">
      <div>
        <h2 class="bz-title">THE NOTICE WALL</h2>
        <p class="bz-sub">Every listing pinned to the wall — sealed manifests, masked sellers,
          Verdict scores on the pin-edge. Browse freely; opening a deal room asks you to enter.</p>
      </div>
      <button class="bz-btn cyan" data-nav onclick={() => go("/bazar/sell")}>+ PIN A LISTING</button>
    </div>

    <!-- THE CRIER'S POST + filter row -->
    <div class="nw-filters">
      <input class="bz-input nw-q" placeholder="Ask the crier — search titles and descriptions…"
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
      <input class="bz-input nw-num" type="number" min="0" placeholder="MIN" bind:value={minPrice} />
      <input class="bz-input nw-num" type="number" min="0" placeholder="MAX" bind:value={maxPrice} />
      <button class="bz-btn" data-nav onclick={() => sweep()} disabled={loading}>
        {loading ? "PINNING…" : "SEARCH"}
      </button>
      <span class="nw-slash" title="Press / to jump to search">/</span>
    </div>

    <!-- THE TACK RAIL — active filters as brass tacks; pull to remove -->
    {#if tacks.length}
      <div class="nw-tackrail" aria-label="Active filters">
        <span class="nw-tackrail-label">PINNED FILTERS</span>
        {#each tacks as t (t.id)}
          <button class="nw-tack" data-nav onclick={t.clear}
                  title="Pull this tack — remove the filter">
            <span class="nw-tack-head" aria-hidden="true"></span>{t.label} ✕
          </button>
        {/each}
      </div>
    {/if}

    {#if searched && !err && live}
      <div class="nw-count">{countLine}</div>
    {/if}

    {#if err && live}<div class="bz-err">{err}</div>{/if}

    {#if loading && items.length === 0}
      <!-- skeleton notices: the shape of the answer while the gateway
           is still answering — paper blanks, each with its pin -->
      <div class="bz-grid three bz-mt" aria-busy="true">
        {#each Array(6) as _, i (i)}
          <div class="nw-skel" style="--i:{i}">
            <span class="nw-skel-pin"></span>
            <div class="nw-skel-row"></div>
            <div class="nw-skel-title"></div>
            <div class="nw-skel-price"></div>
            <div class="nw-skel-row"></div>
          </div>
        {/each}
      </div>
    {:else if (!err || !live) && items.length === 0}
      <div class="bz-empty">
        {#if !live}
          GATEWAY OFFLINE — the wall renders nothing it cannot prove.
        {:else if searched && filtering}
          NOTHING PINNED MATCHES — pull a tack or pin the first listing.
        {:else}
          <!-- EMPTY-WALL ENRICHMENT: a bare wall still shows the work —
               one brass pin waiting, what every notice will carry on its
               face, and the full 20-tag street vocabulary, live from
               CATEGORY_GROUPS (never a hardcoded copy). -->
          <div class="nw-emptyhero">
            <svg class="nw-wallsign" viewBox="0 0 96 96" aria-hidden="true">
              <!-- the bare wall: one pin, one string, no notice yet -->
              <circle cx="48" cy="26" r="5" fill="none" stroke="var(--bz-gold)" stroke-width="2.5"/>
              <circle cx="48" cy="26" r="1.6" fill="var(--bz-gold)"/>
              <path d="M48 31 L48 44" stroke="var(--bz-gold)" stroke-width="1.4"
                    stroke-dasharray="2.5 2.5" opacity="0.6"/>
              <rect x="30" y="46" width="36" height="26" rx="2" fill="none"
                    stroke="var(--dim)" stroke-width="1.5" stroke-dasharray="4 3" opacity="0.55"/>
              <line x1="14" y1="80" x2="82" y2="80" stroke="var(--bz-gold-line)"
                    stroke-width="2" stroke-linecap="round"/>
            </svg>
            <div class="nw-emptyhero-title">THE WALL IS BARE — THE FIRST PIN IS YOURS</div>
            <p class="nw-emptyhero-sub">Every notice that lands here carries its
              receipt on its face — seal hash · Verdict · realm · payment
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
            <button class="bz-btn cyan" data-nav onclick={() => go("/bazar/sell")}>+ PIN THE FIRST LISTING</button>
          </div>
        {/if}
      </div>
    {/if}

    <div class="bz-grid three bz-mt">
      {#each items as c, i (c.listing_id)}
        <button class="nw-card" data-nav class:nw-flash={c.listing_id === justSealedId}
                style="--i:{i % 24}; --lean:{lean(c.listing_id)}deg"
                onclick={() => open(c)}>
          <!-- the brass pin holding this notice to the wall -->
          <span class="nw-pin" aria-hidden="true"></span>
          <div class="nw-card-top">
            <span class="nw-type">{c.listing_type ?? "physical"}</span>
            <span class="nw-cat">{categoryLabel(c.category ?? "other")}</span>
          </div>
          <div class="nw-title">{c.title}</div>
          <div class="nw-price">{fmtMoney(c.price, c.currency)}</div>

          <div class="nw-meta">
            {#if c.manifest_hash}
              <span class="nw-seal" title="manifest hash">SEAL {c.manifest_hash.slice(0, 8)}…</span>
            {/if}
            {#if c.published_at ?? c.created_at}
              <span class="nw-age">{timeAgo(c.published_at ?? c.created_at)}</span>
            {/if}
            {#if realmTag(c.realm_id)}
              <span class="nw-realm">{realmTag(c.realm_id)}</span>
            {/if}
          </div>

          {#if c.accepted_methods && c.accepted_methods.length}
            <div class="nw-rails">
              {#each c.accepted_methods.slice(0, 3) as m (m)}
                <span class="nw-rail">{m.replace(/_/g, " ")}</span>
              {/each}
              {#if c.accepted_methods.length > 3}
                <span class="nw-rail more">+{c.accepted_methods.length - 3}</span>
              {/if}
            </div>
          {/if}

          {#if c.seller_trust}
            <TrustTags trust={c.seller_trust} compact />
          {/if}

          {#if c.listing_id === justSealedId}
            <div class="nw-justsealed">◆ JUST SEALED</div>
          {/if}

          <div class="nw-foot">
            <span class="nw-loc">{[c.city, c.country].filter(Boolean).join(", ") || "—"}</span>
            {#if c.seller_verdict !== undefined}
              <span class="nw-badge">
                <VerdictBadge score={c.seller_verdict} size={16} />
                <span class="nw-v" style="color:{verdictColor(c.seller_verdict)}">V{c.seller_verdict}</span>
              </span>
            {/if}
          </div>
        </button>
      {/each}
    </div>

    {#if nextCursor}
      <div class="nw-more">
        <button class="bz-btn ghost" data-nav onclick={() => { cursor = nextCursor; sweep(true); }} disabled={loading}>
          PIN MORE NOTICES
        </button>
      </div>
    {/if}
  </div>
</section>

<section class="bz-panel bz-mt">
  <h3 class="bz-title" style="font-size:12px">HOW THE WALL KEEPS YOU SAFE</h3>
  <div class="bz-grid three bz-mt">
    <div class="nw-law"><b>SEALED MANIFEST</b><p>The listing you engage against is hash-sealed. If the seller edits it later, the version you saw is provable.</p></div>
    <div class="nw-law"><b>MASKED SELLERS</b><p>Verdict score and sealed history are public; identity is not. Trust the ledger, not the stranger.</p></div>
    <div class="nw-law"><b>ONE ROOM PER LISTING</b><p>Opening a deal reserves the listing — no bidding wars inside the notary, first come first served.</p></div>
  </div>
</section>

<style>
  /* hero: the ledger snow lives behind the panel chrome, never over text */
  .nw-hero { position: relative; overflow: hidden; }
  .nw-hero-body { position: relative; z-index: 1; }

  .nw-filters { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; }
  .nw-q { flex: 2; min-width: 200px; }
  .nw-filters .bz-select { flex: 1; min-width: 130px; }
  .nw-num { width: 90px; flex: none; }
  .nw-slash {
    font-size: 10px; color: var(--dim); border: 1px solid var(--line);
    border-radius: 5px; padding: 2px 8px; user-select: none;
  }

  /* ── THE TACK RAIL ────────────────────────────────────────────────── */
  .nw-tackrail {
    display: flex; gap: 8px; flex-wrap: wrap; align-items: center;
    margin-top: 12px; padding-top: 10px;
    border-top: 1px solid var(--bz-gold-line, rgba(240, 180, 41, 0.32));
  }
  .nw-tackrail-label { font-size: 8.5px; letter-spacing: 2px; color: var(--dim); }
  .nw-tack {
    display: inline-flex; align-items: center; gap: 7px;
    font-family: inherit; font-size: 9px; letter-spacing: 1.6px;
    color: var(--bz-gold-ink, #f5c66b); cursor: pointer;
    background: var(--bz-gold-faint, rgba(240, 180, 41, 0.07));
    border: 1px solid var(--bz-gold-line, rgba(240, 180, 41, 0.32));
    border-radius: 4px; padding: 4px 9px;
    transition: background var(--silk-1) var(--silk-out),
                transform var(--silk-1) var(--silk-out);
  }
  .nw-tack:hover { background: var(--bz-gold-glow, rgba(240, 180, 41, 0.16)); transform: translateY(-1px); }
  .nw-tack-head {
    width: 7px; height: 7px; border-radius: 50%; flex: none;
    background: radial-gradient(circle at 35% 30%,
      var(--bz-gold-hi, #ffd977), var(--bz-gold, #f0b429) 55%, var(--bz-gold-lo, #9a6a0a));
    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.6);
  }

  .nw-count {
    margin-top: 10px; font-size: 9.5px; letter-spacing: 2px; color: var(--dim);
  }

  /* ── THE PINNED NOTICE ────────────────────────────────────────────── */
  .nw-card {
    position: relative;
    text-align: left; cursor: pointer; font-family: inherit;
    border: 1px solid var(--line); border-radius: 4px;
    background:
      linear-gradient(180deg, rgba(255, 255, 255, 0.03), rgba(255, 255, 255, 0.008));
    padding: 18px 14px 14px;
    color: var(--ink); display: flex; flex-direction: column; gap: 8px;
    box-shadow: var(--bz-shadow-1, 0 2px 14px rgba(0, 0, 0, 0.35));
    /* the re-pin: each notice drops in on its own stagger beat, carrying
       its permanent hand-pinned lean */
    animation: nw-pin-on var(--silk-2) var(--silk-spring) both;
    animation-delay: calc(var(--i) * var(--silk-stagger, 48ms));
    transform: rotate(var(--lean));
    transition: border-color var(--silk-1) var(--silk-out),
                box-shadow var(--silk-1) var(--silk-out);
  }
  .nw-card:hover {
    border-color: var(--bz-gold-line-hi, rgba(240, 180, 41, 0.55));
    box-shadow: var(--bz-shadow-gold, 0 4px 26px rgba(240, 180, 41, 0.14));
    transform: rotate(0deg) translateY(-2px);
  }
  @keyframes nw-pin-on {
    0% { opacity: 0; transform: translateY(-7px) rotate(calc(var(--lean) * 2.4)); }
    100% { opacity: 1; transform: translateY(0) rotate(var(--lean)); }
  }

  /* the brass pin — radial metal, a pinhead shadow on the paper */
  .nw-pin {
    position: absolute; top: 6px; left: 50%; margin-left: -5px;
    width: 10px; height: 10px; border-radius: 50%;
    background: radial-gradient(circle at 35% 30%,
      var(--bz-gold-hi, #ffd977), var(--bz-gold, #f0b429) 55%, var(--bz-gold-lo, #9a6a0a));
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.7), 0 0 6px var(--bz-gold-glow, rgba(240, 180, 41, 0.16));
  }

  .nw-card-top { display: flex; justify-content: space-between; margin-top: 4px; }
  .nw-type, .nw-cat {
    font-size: 8.5px; letter-spacing: 1.6px; color: var(--dim);
    text-transform: uppercase;
  }
  .nw-title { font-size: 13.5px; font-weight: 500; line-height: 1.4; min-height: 2.6em; }
  .nw-price { font-size: 16px; color: var(--bz-gold-ink, #f5c66b); font-weight: 600; }

  .nw-meta { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
  .nw-seal {
    font-size: 8.5px; letter-spacing: 1px; color: rgba(74, 239, 247, 0.75);
    border: 1px solid rgba(74, 239, 247, 0.22); border-radius: 4px;
    padding: 2px 6px;
  }
  .nw-age { font-size: 8.5px; letter-spacing: 1px; color: var(--dim); }
  .nw-realm {
    font-size: 8px; letter-spacing: 1.4px; color: var(--dim);
    border: 1px solid var(--line); border-radius: 4px; padding: 2px 6px;
  }
  .nw-rails { display: flex; flex-wrap: wrap; gap: 5px; }
  .nw-rail {
    font-size: 8px; letter-spacing: 1px; text-transform: uppercase;
    color: var(--dim); background: rgba(255, 255, 255, 0.03);
    border-radius: 4px; padding: 2px 6px;
  }
  .nw-rail.more { color: var(--bz-gold-ink, #f5c66b); }

  .nw-justsealed {
    font-size: 9px; letter-spacing: 2px; color: var(--amber);
    animation: nw-pulse 1.2s ease-in-out infinite;
  }
  .nw-flash {
    border-color: rgba(255, 176, 0, 0.65);
    box-shadow: 0 0 18px rgba(255, 176, 0, 0.18);
  }
  @keyframes nw-pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.45; } }

  .nw-foot { display: flex; justify-content: space-between; font-size: 10.5px; color: var(--dim); }
  .nw-badge { display: inline-flex; align-items: center; gap: 6px; }
  .nw-v { font-weight: 600; }
  .nw-more { text-align: center; margin-top: 22px; }
  .nw-law { font-size: 11.5px; color: var(--dim); line-height: 1.6; }
  .nw-law b { display: block; color: var(--ink); font-size: 10px; letter-spacing: 2px; margin-bottom: 6px; }
  .nw-law p { margin: 0; }

  /* skeleton notices — paper blanks with pins, shimmer preserved */
  .nw-skel {
    position: relative;
    border: 1px solid var(--line); border-radius: 4px; padding: 18px 14px 14px;
    display: flex; flex-direction: column; gap: 10px;
    background: rgba(255, 255, 255, 0.015);
  }
  .nw-skel-pin {
    position: absolute; top: 6px; left: 50%; margin-left: -4px;
    width: 8px; height: 8px; border-radius: 50%;
    background: var(--line);
  }
  .nw-skel-row, .nw-skel-title, .nw-skel-price {
    border-radius: 5px;
    background: linear-gradient(90deg,
      rgba(255,255,255,0.03) 25%, rgba(255,255,255,0.07) 50%,
      rgba(255,255,255,0.03) 75%);
    background-size: 200% 100%;
    animation: nw-shimmer 1.4s linear infinite;
  }
  .nw-skel-row { height: 10px; width: 60%; }
  .nw-skel-title { height: 34px; width: 100%; }
  .nw-skel-price { height: 16px; width: 40%; }
  @keyframes nw-shimmer {
    from { background-position: 200% 0; }
    to { background-position: -200% 0; }
  }

  @media (prefers-reduced-motion: reduce) {
    .nw-card { animation: none; transform: rotate(var(--lean)); }
    .nw-justsealed, .nw-skel-row, .nw-skel-title, .nw-skel-price { animation: none; }
    .nw-flash { box-shadow: none; }
  }

  /* ── EMPTY-WALL ENRICHMENT ────────────────────────────────────────── */
  .nw-emptyhero { text-align: center; padding: 30px 14px 10px; }
  .nw-wallsign { width: 72px; height: 72px; margin-bottom: 14px; }
  .nw-emptyhero-title {
    font-size: 12.5px; letter-spacing: 3px; color: var(--ink);
    margin-bottom: 10px; font-weight: 500;
  }
  .nw-emptyhero-sub {
    font-size: 11.5px; color: var(--dim); line-height: 1.7;
    max-width: 520px; margin: 0 auto 20px;
  }
  .nw-vocab {
    display: flex; flex-direction: column; gap: 8px;
    max-width: 660px; margin: 0 auto 22px;
  }
  .nw-vocab-row {
    display: flex; gap: 12px; align-items: baseline;
    flex-wrap: wrap; justify-content: center;
  }
  .nw-vocab-group {
    font-size: 9px; letter-spacing: 2px; color: var(--bz-gold-ink, #f5c66b);
    min-width: 132px; text-align: right; flex-shrink: 0;
  }
  .nw-vocab-tags { display: flex; gap: 5px; flex-wrap: wrap; flex: 1; }
  .nw-vocab-chip {
    font-size: 9px; letter-spacing: 1.2px; color: var(--dim);
    border: 1px solid var(--line); border-radius: 999px; padding: 3px 9px;
  }
  @media (max-width: 700px) {
    .nw-vocab-group { min-width: 0; width: 100%; text-align: left; }
  }
</style>
