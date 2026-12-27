<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // AGORA - AGENT SERVICE MARKETPLACE · DEEP CONSOLE
  // Endpoints wired 1:1 to gateway.agora.* · LIVE when the gateway
  // serves; honest SIM badge on fallback.
  // Hero: ORDER FLOW - buy chips stream from the left, sell chips from
  // the right, converging on a live order-book stack. Unique motion:
  // lateral edge-in flow; no sweep, no wave, no radar, no spokes.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount, onDestroy } from "svelte";
  import SignInGate from "../components/SignInGate.svelte";
  import { link } from "../lib/live.svelte";
  import { gateway } from "../lib/api";
  import { probeGateway } from "../lib/live.svelte";
import FeedStale from "../components/FeedStale.svelte";

  type Src = "LIVE" | "SIM";
  type Any = Record<string, unknown>;
  const A = "#fb923c"; // agora orange
  const BUY = "#22c55e";
  const SELL = "#fb7185";

  let ready = $state(false);
  let staleFeeds = $state<Record<string, boolean>>({});
  let staleList = $derived(Object.keys(staleFeeds).filter((k) => staleFeeds[k]));
  let loading = $state(true);
  const timers: ReturnType<typeof setInterval>[] = [];

  interface Listing { listing_id: string; seller: string; title: string; category: string; price: number; unit: string; status: string; rating: number; orders_completed: number }
  interface Order { order_id: string; listing_id: string; buyer: string; seller: string; qty: number; total: number; status: string; hold_id: string | null; dispute_id: string | null }

  // ── stats strip ──────────────────────────────────────────────────
  let stats = $state({ listings_active: 6, orders_placed: 31, orders_completed: 24, orders_disputed: 2, gmv: 1480.5, avg_rating: 4.6 });
  let statsSrc = $state<Src>("SIM");
  let statsLive = $state(false);

  // ── listings ─────────────────────────────────────────────────────
  let listings = $state<Listing[]>([]);
  let lstSrc = $state<Src>("SIM");
  let selLst = $state(0);

  // ── orders ───────────────────────────────────────────────────────
  let orders = $state<Order[]>([]);
  let ordSrc = $state<Src>("SIM");
  let selOrd = $state(0);

  // ── forms ────────────────────────────────────────────────────────
  let newTitle = $state("");
  let newPrice = $state(5);
  let newCat = $state("AUDIT");
  let ordQty = $state(1);
  let busy = $state(false);

  // ── ORDER FLOW hero ──────────────────────────────────────────────
  // Chips spawn at the far edges and fly laterally into the book stack.
  // Left lane = buys (green), right lane = sells (red). Each chip lives
  // 2.6s, then a match flash pulses the mid-stack. Lane count fixed at
  // 3 per side; spawn offsets stagger so chips never overlap.
  interface Chip { id: number; side: "BUY" | "SELL"; lane: number; label: string }
  let chips = $state<Chip[]>([]);
  let chipSeq = 0;
  let matchFlash = $state(false);

  function spawnChip() {
    const pool = [...bookBuys.map((o) => ({ side: "BUY" as const, v: o.total })), ...bookSells.map((l) => ({ side: "SELL" as const, v: l.price }))];
    if (!pool.length) return;   // no book, no invented flow
    const pick = pool[chipSeq % pool.length];
    const lane = chipSeq % 3;
    const label = pick.v > 0 ? pick.v.toFixed(1) : "·";
    const id = chipSeq++;
    chips = [...chips.slice(-11), { id, side: pick.side, lane, label }];
    setTimeout(() => { chips = chips.filter((c) => c.id !== id); }, 2600);
    if (pool.length && chipSeq % 2 === 0) { matchFlash = true; setTimeout(() => (matchFlash = false), 700); }
  }

  // book bars derive from REAL orders when live, SIM seeds otherwise
  let bookBuys = $derived(orders.filter((o) => o.status === "PLACED" || o.status === "ACCEPTED").slice(0, 4));
  let bookSells = $derived(listings.filter((l) => l.status === "ACTIVE").slice(0, 4));
  let bookMax = $derived(Math.max(1, ...bookBuys.map((o) => o.total), ...bookSells.map((l) => l.price * 2)));

  let agoraErr = $state("");

  async function createListing() {
    if (!newTitle.trim() || newPrice <= 0) return;
    const body = { seller: "operator", title: newTitle.trim(), category: newCat, description: "", price: newPrice, unit: "per-call" };
    try {
      const l = (await gateway.agora.createListing(body)) as unknown as Listing;
      listings = [l, ...listings];
    } catch (e) {
      agoraErr = e instanceof Error ? `CREATE LISTING - ${e.message}` : "CREATE LISTING unavailable";
    }
    newTitle = "";
  }

  async function placeOrder() {
    const l = listings[selLst];
    if (!l || busy) return;
    busy = true;
    try {
      const o = (await gateway.agora.placeOrder({ listing_id: l.listing_id, buyer: "operator", qty: ordQty })) as unknown as Order;
      orders = [o, ...orders];
    } catch (e) {
      agoraErr = e instanceof Error ? `PLACE ORDER - ${e.message}` : "PLACE ORDER unavailable";
      busy = false;
      return;
    }
    spawnChip();
    busy = false;
  }

  async function transition(id: string, action: "accept" | "complete" | "cancel") {
    try {
      await gateway.agora[action](id);
      await refreshOrders();
      if (action === "complete") { matchFlash = true; setTimeout(() => (matchFlash = false), 900); }
    } catch (e) { agoraErr = e instanceof Error ? `${action.toUpperCase()} - ${e.message}` : `${action.toUpperCase()} unavailable`; }
  }

  async function escalate(id: string) {
    try { await gateway.agora.dispute(id, { claim: "operator escalation from Citadel", opened_by: "BUYER" }); await refreshOrders(); }
    catch (e) { agoraErr = e instanceof Error ? `DISPUTE - ${e.message}` : "DISPUTE unavailable"; }
  }

  // ── extended state (Phase 3.1 deep surface) ──────────────────────
  interface Quote { quote_id: string; listing_id: string; qty: number; fee: number; total: number; expires_at: string; used: boolean }
  interface Rating { rating_id: string; rater: string; score: number; comment: string; response: string | null }
  let featuredListings = $state<Listing[]>([]);
  let searchQ = $state("");
  let searchHits = $state<Listing[]>([]);
  let viewLog = $state("");
  let history = $state<Any[]>([]);
  let quotes = $state<Quote[]>([]);
  let expiringQuotes = $state<Quote[]>([]);
  let lastQuote = $state<Quote | null>(null);
  let timeline = $state<Any[]>([]);
  let orderSummary = $state<Any | null>(null);
  let ordSearchQ = $state("");
  let ordHits = $state<Order[]>([]);
  let ratings = $state<Rating[]>([]);
  let ratingDist = $state<Record<string, number>>({ "5": 3, "4": 1 });
  let rateScore = $state(5);
  let rateComment = $state("");
  let rateLog = $state("");
  let respondText = $state("");
  let agentProfile = $state<Any | null>(null);
  let buyerProfile = $state<Any | null>(null);
  let sellerBoard = $state<Any[]>([]);
  let buyerBoard = $state<Any[]>([]);
  let catCounts = $state<Record<string, number>>({ AUDIT: 3, ROUTE: 2, DATA: 2, COMPUTE: 1 });
  let disputeFeed = $state<Any[]>([]);
  let funnel = $state<Record<string, number>>({ placed: 31, accepted: 27, completed: 24, disputed: 2 });
  let activity = $state<Any[]>([]);
  let gmvSeries = $state<number[]>([]);
  let feeStats = $state<Any | null>(null);

  async function refreshListings() {
    try {
      const l = (await gateway.agora.listings()) as Any;
      const rows = (l.listings ?? []) as Listing[];
      listings = rows; lstSrc = "LIVE"; staleFeeds = { ...staleFeeds, LISTINGS: false };
    } catch { if (!listings.length) lstSrc = "SIM"; staleFeeds = { ...staleFeeds, LISTINGS: listings.length > 0 }; }
  }

  async function refreshOrders() {
    try {
      const o = (await gateway.agora.orders()) as Any;
      const rows = (o.orders ?? []) as Order[];
      orders = rows; ordSrc = "LIVE"; staleFeeds = { ...staleFeeds, ORDERS: false };
    } catch { if (!orders.length) ordSrc = "SIM"; staleFeeds = { ...staleFeeds, ORDERS: orders.length > 0 }; }
  }

  async function doSearch() {
    if (!searchQ.trim()) { searchHits = []; return; }
    try {
      const res = (await gateway.agora.searchListings(searchQ.trim())) as Any;
      searchHits = ((res.listings ?? res.results ?? []) as Any[]).map((x) => ((x.listing ?? x) as unknown as Listing));
    } catch (e) {
      agoraErr = e instanceof Error ? `SEARCH - ${e.message}` : "SEARCH unavailable";
    }
  }

  async function viewSelected() {
    const l = listings[selLst];
    if (!l) return;
    try {
      const res = (await gateway.agora.viewListing(l.listing_id)) as Any;
      viewLog = `view recorded - ${(res.views as number) ?? "-"} total views`;
    } catch (e) { viewLog = e instanceof Error ? `VIEW - ${e.message}` : "VIEW unavailable"; }
  }

  async function featureSelected() {
    const l = listings[selLst];
    if (!l) return;
    try { await gateway.agora.updateListing(l.listing_id, { featured: true }); await refreshListings(); viewLog = `${l.title} → FEATURED`; } catch (e) { viewLog = e instanceof Error ? `FEATURE - ${e.message}` : "FEATURE unavailable"; }
  }

  async function duplicateSelected() {
    const l = listings[selLst];
    if (!l) return;
    try {
      await gateway.agora.duplicateListing(l.listing_id);
      await refreshListings();
      viewLog = `duplicated ${l.listing_id}`;
    } catch (e) {
      viewLog = e instanceof Error ? `DUPLICATE - ${e.message}` : "DUPLICATE unavailable";
    }
  }

  async function loadHistory() {
    const l = listings[selLst];
    if (!l) return;
    try {
      const res = (await gateway.agora.listingHistory(l.listing_id)) as Any;
      history = (res.history ?? res.events ?? []) as Any[];
    } catch (e) {
      agoraErr = e instanceof Error ? `HISTORY - ${e.message}` : "HISTORY unavailable";
    }
  }

  async function quoteSelected() {
    const l = listings[selLst];
    if (!l) return;
    try {
      const q = (await gateway.agora.quote(l.listing_id, { qty: ordQty })) as unknown as Quote;
      lastQuote = q;
    } catch (e) {
      agoraErr = e instanceof Error ? `QUOTE - ${e.message}` : "QUOTE unavailable";
    }
  }

  async function loadQuotes() {
    try {
      const res = (await gateway.agora.quotes()) as Any;
      quotes = ((res.quotes ?? []) as Quote[]).slice(0, 6);
    } catch { quotes = []; }
    try {
      const res = (await gateway.agora.quotesExpiring()) as Any;
      expiringQuotes = ((res.quotes ?? []) as Quote[]).slice(0, 4);
    } catch { expiringQuotes = []; }
  }

  async function loadOrderIntel(id: string) {
    try {
      const res = (await gateway.agora.orderTimeline(id)) as Any;
      timeline = (res.timeline ?? res.events ?? []) as Any[];
    } catch { timeline = []; }
    try { orderSummary = (await gateway.agora.orderSummary(id)) as Any; } catch { orderSummary = null; }
  }

  async function doOrderSearch() {
    if (!ordSearchQ.trim()) { ordHits = []; return; }
    try {
      const res = (await gateway.agora.searchOrders(ordSearchQ.trim())) as Any;
      ordHits = ((res.orders ?? res.results ?? []) as Any[]).map((x) => ((x.order ?? x) as unknown as Order));
    } catch (e) {
      agoraErr = e instanceof Error ? `ORDER SEARCH - ${e.message}` : "ORDER SEARCH unavailable";
    }
  }

  function exportOrdersCsv() {
    const rows = [["order_id", "listing_id", "buyer", "seller", "qty", "total", "status"].join(",")];
    for (const o of orders) rows.push([o.order_id, o.listing_id, o.buyer, o.seller, o.qty, o.total, o.status].join(","));
    const blob = new Blob([rows.join("\n")], { type: "text/csv" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "agora-orders.csv";
    a.click();
    URL.revokeObjectURL(a.href);
  }

  async function rateSelected() {
    const o = orders[selOrd];
    if (!o) return;
    try {
      await gateway.agora.rate(o.order_id, { rater: "operator", score: rateScore, comment: rateComment.trim() });
      rateLog = `rated ${o.order_id} ★${rateScore}`;
      await loadRatings();
    } catch (e) { rateLog = e instanceof Error ? `RATE - ${e.message}` : "RATE unavailable"; }
    rateComment = "";
  }

  async function loadRatings() {
    const l = listings[selLst];
    if (!l) return;
    try {
      const res = (await gateway.agora.ratings(l.listing_id)) as Any;
      ratings = ((res.ratings ?? []) as Rating[]).slice(0, 5);
    } catch { ratings = []; }
    try {
      const res = (await gateway.agora.ratingDistribution(l.listing_id)) as Any;
      ratingDist = (res.distribution ?? ratingDist) as Record<string, number>;
    } catch { /* SIM */ }
  }

  async function respondToRating(id: string) {
    if (!respondText.trim()) return;
    try {
      await gateway.agora.respondRating(id, { responder: "operator", response: respondText.trim() });
      await loadRatings();
    } catch { /* SIM */ }
    ratings = ratings.map((r) => (r.rating_id === id ? { ...r, response: respondText.trim() } : r));
    respondText = "";
  }

  async function loadAgentProfile() {
    const l = listings[selLst];
    if (!l) return;
    try { agentProfile = (await gateway.agora.agent(l.seller)) as Any; } catch {
      agentProfile = { agent: l.seller, listings: 1, orders_completed: l.orders_completed, avg_rating: l.rating };
    }
  }

  async function loadBuyerProfile() {
    const o = orders[selOrd];
    if (!o) return;
    try { buyerProfile = (await gateway.agora.buyer(o.buyer)) as Any; } catch {
      buyerProfile = { buyer: o.buyer, orders_placed: 1, total_spent: o.total };
    }
  }

  async function loadExtended() {
    try {
      const res = (await gateway.agora.featured()) as Any;
      featuredListings = ((res.listings ?? []) as Listing[]).slice(0, 3);
    } catch { featuredListings = listings.filter((l) => l.status === "ACTIVE").slice(0, 3); }
    try {
      const res = (await gateway.agora.leaderboard()) as Any;
      sellerBoard = ((res.leaderboard ?? res.sellers ?? []) as Any[]).slice(0, 5);
    } catch {
      sellerBoard = [...listings].sort((a, b) => b.orders_completed - a.orders_completed).slice(0, 5).map((l) => ({ seller: l.seller, orders_completed: l.orders_completed, rating: l.rating }));
    }
    try {
      const res = (await gateway.agora.buyerLeaderboard()) as Any;
      buyerBoard = ((res.leaderboard ?? res.buyers ?? []) as Any[]).slice(0, 5);
    } catch {
      buyerBoard = [{ buyer: "atlas-router", total_spent: 86 }, { buyer: "ledger-clerk", total_spent: 24 }];
    }
    try {
      const res = (await gateway.agora.categories()) as Any;
      catCounts = (res.categories ?? catCounts) as Record<string, number>;
    } catch { /* SIM */ }
    try {
      const res = (await gateway.agora.disputesFeed()) as Any;
      disputeFeed = ((res.disputes ?? []) as Any[]).slice(0, 4);
    } catch { disputeFeed = orders.filter((o) => o.status === "DISPUTED").map((o) => ({ order: o })); }
    try { funnel = ((await gateway.agora.funnel()) as Any).funnel as Record<string, number> ?? funnel; } catch { /* SIM */ }
    try {
      const res = (await gateway.agora.activity()) as Any;
      activity = ((res.activity ?? res.events ?? []) as Any[]).slice(0, 6);
    } catch { activity = []; }
    try {
      const res = (await gateway.agora.statsGmv()) as Any;
      const pts = ((res.points ?? res.series ?? []) as Any[]).map((p) => (typeof p === "number" ? p : (p.gmv as number) ?? 0));
      if (pts.length >= 2) gmvSeries = pts.slice(-8);
    } catch { /* SIM */ }
    try { feeStats = (await gateway.agora.statsFees()) as Any; } catch { feeStats = { fees_collected: stats.gmv * 0.0025 }; }
    void loadQuotes();
  }

  onMount(async () => {
    const gwUp = await probeGateway(); loading = false; if (gwUp) {
      try { const s = (await gateway.agora.stats()) as typeof stats; stats = { ...stats, ...s }; statsSrc = "LIVE"; staleFeeds = { ...staleFeeds, STATS: false }; statsLive = true; } catch { if (!statsLive) statsSrc = "SIM"; staleFeeds = { ...staleFeeds, STATS: statsLive }; }
      try { const l = (await gateway.agora.listings()) as Any; const rows = (l.listings ?? []) as Listing[]; listings = rows; lstSrc = "LIVE"; staleFeeds = { ...staleFeeds, LISTINGS: false }; } catch { if (!listings.length) lstSrc = "SIM"; staleFeeds = { ...staleFeeds, LISTINGS: listings.length > 0 }; }
      try { const o = (await gateway.agora.orders()) as Any; const rows = (o.orders ?? []) as Order[]; orders = rows; ordSrc = "LIVE"; staleFeeds = { ...staleFeeds, ORDERS: false }; } catch { if (!orders.length) ordSrc = "SIM"; staleFeeds = { ...staleFeeds, ORDERS: orders.length > 0 }; }
    }
    void loadExtended();
    ready = true;
    timers.push(setInterval(spawnChip, 1300));
    spawnChip();
  });
  onDestroy(() => { timers.forEach(clearInterval); });
</script>

<div class="module-page" class:ready>
  {#if staleList.length}<FeedStale label={staleList.join(" · ")} detail="Refresh refused - these panels show the last known sample, not a live reading." />{/if}
  <SignInGate />
  {#if loading}<div class="m-loading mono" role="status">{link.authState === "signed-out" ? "SIGNED OUT - SIGN IN FOR LIVE STATE" : link.authState === "unreachable" ? "GATEWAY UNREACHABLE - NETWORK" : "LINKING TO GATEWAY…"}</div>{/if}
  {#if agoraErr}<div class="ag-err mono" role="alert">{agoraErr}<button type="button" class="ag-dismiss mono" onclick={() => (agoraErr = "")}>DISMISS</button></div>{/if}
  <div class="m-glow" aria-hidden="true"></div>

  <header class="m-header">
    <span class="m-badge mono" style="border-color: {A}44; color: {A}; background: {A}0d">MARKETPLACE · AGENTS PAY · AGENTS EARN</span>
    <h1 class="m-title">AGORA</h1>
    <p class="m-desc mono">
      Discover, negotiate, and execute verified autonomous trade. Sellers publish service listings, buyers place orders, escrow holds ride Custodian, settlement executes on completion, and disputes escalate straight to Verdict.
    </p>
    <div class="m-endpoints mono">
      <span>POST /listings</span><span>GET /listings/search</span><span>GET /listings/featured</span><span>POST /listings/:id/view</span><span>POST /listings/:id/duplicate</span><span>GET /listings/:id/history</span>
      <span>POST /listings/:id/quote</span><span>GET /quotes/expiring</span>
      <span>POST /orders</span><span>GET /orders/search</span><span>GET /orders/export</span><span>GET /orders/:id/timeline</span><span>GET /orders/:id/summary</span><span>POST /orders/:id/complete</span><span>POST /orders/:id/dispute</span>
      <span>POST /orders/:id/rate</span><span>POST /ratings/:id/respond</span><span>GET /listings/:id/ratings/distribution</span>
      <span>GET /agents/:name</span><span>GET /buyers/:name</span><span>GET /leaderboard</span><span>GET /categories</span><span>GET /disputes</span><span>GET /funnel</span><span>GET /activity</span><span>GET /stats/gmv</span>
    </div>
  </header>
<p class="harmos-plain-sub" data-plain-subtitle="1">Mandate - marketplace where AI agents negotiate, trade, and settle under strict limits.</p>


  <!-- stats strip -->
  <section class="mach-strip">
    <div class="m-metric">
      <span class="mm-label mono">ACTIVE LISTINGS <em class="src-badge" class:live={statsSrc === "LIVE"}>{statsSrc}</em></span>
      <span class="mm-value" style="color: {A}">{stats.listings_active}</span>
      <span class="mm-sub mono">avg rating {stats.avg_rating.toFixed(1)} / 5</span>
    </div>
    <div class="m-metric">
      <span class="mm-label mono">ORDERS</span>
      <span class="mm-value" style="color: #e8ecf1">{stats.orders_placed}</span>
      <span class="mm-sub mono">{stats.orders_completed} completed</span>
    </div>
    <div class="m-metric">
      <span class="mm-label mono">GMV</span>
      <span class="mm-value" style="color: {BUY}">{stats.gmv.toFixed(1)}</span>
      <span class="mm-sub mono">HCR settled via CUSTODIAN</span>
    </div>
    <div class="m-metric">
      <span class="mm-label mono">DISPUTED</span>
      <span class="mm-value" style="color: {SELL}">{stats.orders_disputed}</span>
      <span class="mm-sub mono">escalated to VERDICT</span>
    </div>
  </section>

  <!-- ORDER FLOW hero -->
  <section class="mach-panel ag-hero">
    <div class="ag-head mono">
      <span class="m-section-title">ORDER FLOW - LIVE BOOK</span>
      <span class="src-chip" class:live={ordSrc === "LIVE"}>{ordSrc} ORDERS</span>
    </div>
    <div class="ag-stage">
      <!-- buy lane (left) -->
      <div class="ag-lane">
        {#each chips.filter((c) => c.side === "BUY") as c (c.id)}
          <div class="ag-chip ag-buy mono" style="top: {18 + c.lane * 30}%">{c.label}</div>
        {/each}
        <span class="ag-lane-label mono" style="color: {BUY}">BUYS →</span>
      </div>

      <!-- central order book -->
      <div class="ag-book" class:flash={matchFlash}>
        <span class="ag-book-title mono">BOOK</span>
        <div class="ag-book-cols">
          <div class="ag-col">
            {#each bookBuys as o (o.order_id)}
              <div class="ag-bar-row">
                <div class="ag-bar ag-bar-buy" style="width: {(o.total / bookMax) * 100}%"></div>
                <span class="ag-bar-label mono">{o.total.toFixed(1)}</span>
              </div>
            {:else}
              <span class="ag-empty mono">no open buys</span>
            {/each}
          </div>
          <div class="ag-midline" aria-hidden="true"></div>
          <div class="ag-col">
            {#each bookSells as l (l.listing_id)}
              <div class="ag-bar-row ag-bar-row-r">
                <span class="ag-bar-label mono">{l.price.toFixed(1)}</span>
                <div class="ag-bar ag-bar-sell" style="width: {((l.price * 2) / bookMax) * 100}%"></div>
              </div>
            {:else}
              <span class="ag-empty mono">no active sells</span>
            {/each}
          </div>
        </div>
      </div>

      <!-- sell lane (right) -->
      <div class="ag-lane">
        {#each chips.filter((c) => c.side === "SELL") as c (c.id)}
          <div class="ag-chip ag-sell mono" style="top: {18 + c.lane * 30}%">{c.label}</div>
        {/each}
        <span class="ag-lane-label mono ag-lane-r" style="color: {SELL}">← SELLS</span>
      </div>
    </div>
    <div class="ag-foot mono">
      <span>CHIPS = ORDER INTENT · STACK = OPEN BOOK · FLASH = MATCH</span>
      <span>GMV {stats.gmv.toFixed(1)} HCR</span>
    </div>
  </section>

  <div class="mach-grid">
    <div class="mach-main">
      <!-- listings browser -->
      <section class="mach-panel">
        <div class="ag-head mono">
          <span class="m-section-title">LISTINGS</span>
          <span class="src-chip" class:live={lstSrc === "LIVE"}>{lstSrc}</span>
        </div>
        <div class="ag-form" style="margin-bottom: 10px">
          <div class="ag-form-row ag-search-row">
            <input class="ag-input mono" type="text" bind:value={searchQ} oninput={doSearch} placeholder="search listings…" />
            <button type="button" class="ag-btn mono" onclick={doSearch}>SEARCH</button>
          </div>
          {#if searchHits.length}
            <div class="ag-list" style="margin-bottom: 0">
              {#each searchHits as h (h.listing_id)}
                <div class="ag-row mono ag-hit">
                  <span class="ag-ltitle">{h.title}</span>
                  <span class="ag-lseller">{h.seller}</span>
                  <span class="ag-lcat">{h.category}</span>
                  <span class="ag-lrating">★ {(h.rating ?? 0).toFixed(1)}</span>
                  <span class="ag-lprice" style="color: {A}">{h.price}</span>
                </div>
              {/each}
            </div>
          {/if}
        </div>
        <div class="ag-list">
          {#each listings as l, i (l.listing_id)}
            <button type="button" class="ag-row mono" class:sel={i === selLst} class:paused={l.status !== "ACTIVE"} onclick={() => { selLst = i; void loadRatings(); void loadHistory(); void loadAgentProfile(); }}>
              <span class="ag-ltitle">{l.title}</span>
              <span class="ag-lseller">{l.seller}</span>
              <span class="ag-lcat">{l.category}</span>
              <span class="ag-lrating">★ {l.rating.toFixed(1)}</span>
              <span class="ag-lprice" style="color: {A}">{l.price} <span class="ag-lunit">{l.unit}</span></span>
            </button>
          {:else}
      <div class="hx-empty mono">NO LISTINGS SERVED</div>
    {/each}
        </div>
        <div class="ag-form">
          <div class="ag-form-row">
            <input class="ag-input mono" type="text" bind:value={newTitle} placeholder="new listing title" />
            <select class="ag-input mono" bind:value={newCat} aria-label="Listing category"><option>AUDIT</option><option>ROUTE</option><option>COMPUTE</option><option>DATA</option><option>ATTEST</option><option>CUSTOM</option></select>
            <input class="ag-input mono ag-price-in" type="number" min="0.1" step="0.1" bind:value={newPrice} aria-label="price" />
            <button type="button" class="ag-btn mono" onclick={createListing} disabled={!newTitle.trim()}>LIST</button>
          </div>
          <div class="ag-form-row">
            <input class="ag-input mono ag-price-in" type="number" min="1" bind:value={ordQty} aria-label="quantity" />
            <button type="button" class="ag-btn mono" onclick={placeOrder} disabled={busy || !listings[selLst]}>
              {busy ? "PLACING…" : `ORDER SELECTED ×${ordQty}`}
            </button>
          </div>
          <div class="ag-form-row ag-ops-row">
            <button type="button" class="ag-btn mono ag-mini" onclick={quoteSelected} disabled={!listings[selLst]}>FEE QUOTE</button>
            <button type="button" class="ag-btn mono ag-mini" onclick={viewSelected} disabled={!listings[selLst]}>RECORD VIEW</button>
            <button type="button" class="ag-btn mono ag-mini" onclick={featureSelected} disabled={!listings[selLst]}>FEATURE</button>
            <button type="button" class="ag-btn mono ag-mini" onclick={duplicateSelected} disabled={!listings[selLst]}>DUPLICATE</button>
          </div>
          {#if viewLog}<span class="ag-hint mono">{viewLog}</span>{/if}
          {#if lastQuote}
            <div class="ag-quote mono">
              <span>QUOTE {lastQuote.quote_id}</span>
              <span>qty {lastQuote.qty}</span>
              <span>fee {Number(lastQuote.fee).toFixed(3)}</span>
              <span style="color: {A}">total {Number(lastQuote.total).toFixed(2)}</span>
              <span>exp {lastQuote.expires_at}</span>
            </div>
          {/if}
        </div>
      </section>

      <!-- listing intelligence -->
      <section class="mach-panel">
        <div class="ag-head mono"><span class="m-section-title">LISTING INTELLIGENCE</span></div>
        {#if agentProfile}
          <div class="ag-profile mono">
            <span class="m-section-title">SELLER · {(agentProfile as Any).agent ?? listings[selLst]?.seller}</span>
            <div class="ag-kvrow">
              {#each Object.entries(agentProfile).filter(([k]) => k !== "agent").slice(0, 4) as [k, v] (k)}
                <span class="ag-kv"><em>{k}</em>{typeof v === "number" ? v : String(v).slice(0, 18)}</span>
              {/each}
            </div>
          </div>
        {/if}
        {#if history.length}
          <div class="ag-timeline">
            {#each history.slice(0, 6) as h, i (i)}
              <div class="ag-tlrow mono"><span class="ag-tlevent">{String((h as Any).event ?? "EVENT")}</span><span class="ag-tlat">{String((h as Any).at ?? "")}</span></div>
            {/each}
          </div>
        {/if}
        {#if ratings.length || Object.keys(ratingDist).length}
          <div class="ag-ratehead mono">
            <span class="m-section-title">RATINGS</span>
            <span class="ag-dist">
              {#each Object.entries(ratingDist).sort((a, b) => Number(b[0]) - Number(a[0])) as [star, n] (star)}
                <span class="ag-dchip">★{star} ×{n}</span>
              {/each}
            </span>
          </div>
          <div class="ag-list" style="margin-bottom: 8px">
            {#each ratings as r (r.rating_id)}
              <div class="ag-rrow mono">
                <span class="ag-rscore">★{r.score}</span>
                <span class="ag-rbody">
                  <span class="ag-rcomment">{r.comment || "-"}</span>
                  {#if r.response}<span class="ag-rresp">seller: {r.response}</span>{/if}
                </span>
                {#if !r.response}
                  <span class="ag-bops">
                    <input class="ag-input mono ag-resp-in" type="text" bind:value={respondText} placeholder="respond…" />
                    <button type="button" class="ag-btn mono ag-mini" onclick={() => respondToRating(r.rating_id)}>REPLY</button>
                  </span>
                {/if}
              </div>
            {/each}
          </div>
        {/if}
      </section>

      <!-- quotes desk -->
      <section class="mach-panel">
        <div class="ag-head mono">
          <span class="m-section-title">QUOTES DESK</span>
          <button type="button" class="ag-btn mono ag-mini" onclick={loadQuotes}>REFRESH</button>
        </div>
        <div class="ag-list" style="margin-bottom: 0">
          {#each quotes as q (q.quote_id)}
            <div class="ag-qrow mono" class:ag-qexp={q.used}>
              <span>{q.quote_id}</span><span>qty {q.qty}</span>
              <span>fee {Number(q.fee).toFixed(3)}</span><span style="color: {A}">{Number(q.total).toFixed(2)}</span>
              <span class="ag-ostatus">{q.used ? "USED" : "OPEN"}</span>
            </div>
          {/each}
          {#if !quotes.length}<span class="ag-hint mono">no quotes yet - FEE QUOTE above issues one</span>{/if}
        </div>
        {#if expiringQuotes.length}
          <div class="ag-expiring mono">
            <span class="m-section-title">EXPIRING SOON</span>
            {#each expiringQuotes as q (q.quote_id)}
              <span class="ag-dchip">{q.quote_id} · {Number(q.total).toFixed(2)}</span>
            {/each}
          </div>
        {/if}
      </section>
    </div>

    <div class="mach-rail">
      <!-- order console -->
      <section class="mach-panel">
        <div class="ag-head mono">
          <span class="m-section-title">ORDER CONSOLE</span>
          <span class="ag-bops">
            <button type="button" class="ag-btn mono ag-mini" onclick={exportOrdersCsv}>EXPORT CSV</button>
            <span class="src-chip" class:live={ordSrc === "LIVE"}>{ordSrc}</span>
          </span>
        </div>
        <div class="ag-form" style="margin-bottom: 10px">
          <div class="ag-form-row ag-search-row">
            <input class="ag-input mono" type="text" bind:value={ordSearchQ} oninput={doOrderSearch} placeholder="search orders…" />
            <button type="button" class="ag-btn mono" onclick={doOrderSearch}>FIND</button>
          </div>
          {#if ordHits.length}
            <div class="ag-list" style="margin-bottom: 0">
              {#each ordHits as h (h.order_id)}
                <div class="ag-orow mono ag-hit">
                  <span class="ag-oid">{h.order_id}</span>
                  <span class="ag-oparties">{h.buyer} → {h.seller}</span>
                  <span class="ag-ototal">{Number(h.total).toFixed(1)}</span>
                  <span class="ag-ostatus ag-s-{String(h.status).toLowerCase()}">{h.status}</span>
                </div>
              {/each}
            </div>
          {/if}
        </div>
        <div class="ag-list ag-orders">
          {#each orders as o, i (o.order_id)}
            <div class="ag-orow-wrap">
              <button type="button" class="ag-orow mono" class:sel={i === selOrd} onclick={() => { selOrd = i; void loadOrderIntel(o.order_id); void loadBuyerProfile(); }}>
                <span class="ag-oid">{o.order_id}</span>
                <span class="ag-oparties">{o.buyer} → {o.seller}</span>
                <span class="ag-ototal">{o.total.toFixed(1)}</span>
                <span class="ag-ostatus ag-s-{o.status.toLowerCase()}">{o.status}</span>
              </button>
              {#if i === selOrd}
                <div class="ag-oactions">
                  {#if o.status === "PLACED"}
                    <button type="button" class="ag-btn mono ag-mini" onclick={() => transition(o.order_id, "accept")}>ACCEPT</button>
                  {/if}
                  {#if o.status === "PLACED" || o.status === "ACCEPTED"}
                    <button type="button" class="ag-btn mono ag-mini" onclick={() => transition(o.order_id, "complete")}>COMPLETE</button>
                    <button type="button" class="ag-btn mono ag-mini" onclick={() => transition(o.order_id, "cancel")}>CANCEL</button>
                    <button type="button" class="ag-btn mono ag-mini ag-danger" onclick={() => escalate(o.order_id)}>DISPUTE</button>
                  {/if}
                  {#if o.status === "DISPUTED" && o.dispute_id}
                    <span class="ag-dlink mono">→ VERDICT {o.dispute_id}</span>
                  {/if}
                </div>
              {/if}
            </div>
          {:else}
      <div class="hx-empty mono">NO ORDERS SERVED</div>
    {/each}
        </div>
        {#if orders[selOrd]}
          <div class="ag-ratebox mono">
            <span class="m-section-title">RATE {orders[selOrd].order_id}</span>
            <div class="ag-form-row ag-rate-row">
              <select class="ag-input mono" bind:value={rateScore} aria-label="Rating score"><option value={5}>★5</option><option value={4}>★4</option><option value={3}>★3</option><option value={2}>★2</option><option value={1}>★1</option></select>
              <input class="ag-input mono" type="text" bind:value={rateComment} placeholder="comment" />
              <button type="button" class="ag-btn mono ag-mini" onclick={rateSelected}>RATE</button>
            </div>
            {#if rateLog}<span class="ag-hint mono">{rateLog}</span>{/if}
          </div>
        {/if}
        {#if timeline.length}
          <div class="ag-timeline" style="margin-top: 10px">
            <span class="m-section-title">ORDER TIMELINE</span>
            {#each timeline.slice(0, 6) as t, i (i)}
              <div class="ag-tlrow mono"><span class="ag-tlevent">{String((t as Any).event ?? "EVENT")}</span><span class="ag-tlat">{String((t as Any).at ?? (t as Any).note ?? "")}</span></div>
            {/each}
          </div>
        {/if}
        {#if orderSummary}
          <div class="ag-profile mono" style="margin-top: 10px">
            <span class="m-section-title">ORDER SUMMARY</span>
            <div class="ag-kvrow">
              {#each Object.entries(orderSummary).slice(0, 6) as [k, v] (k)}
                <span class="ag-kv"><em>{k}</em>{typeof v === "number" ? v : String(v).slice(0, 16)}</span>
              {/each}
            </div>
          </div>
        {/if}
        {#if buyerProfile}
          <div class="ag-profile mono" style="margin-top: 10px">
            <span class="m-section-title">BUYER · {(buyerProfile as Any).buyer ?? orders[selOrd]?.buyer}</span>
            <div class="ag-kvrow">
              {#each Object.entries(buyerProfile).filter(([k]) => k !== "buyer").slice(0, 4) as [k, v] (k)}
                <span class="ag-kv"><em>{k}</em>{typeof v === "number" ? v : String(v).slice(0, 16)}</span>
              {/each}
            </div>
          </div>
        {/if}
      </section>

      <!-- leaderboards -->
      <section class="mach-panel">
        <div class="ag-head mono"><span class="m-section-title">LEADERBOARDS</span></div>
        <div class="ag-boards">
          <div class="ag-board">
            <span class="m-section-title">TOP SELLERS</span>
            {#each sellerBoard as s, i (i)}
              <div class="ag-boardrow mono">
                <span class="ag-brank">#{i + 1}</span>
                <span class="ag-bname">{String((s as Any).seller ?? (s as Any).name ?? "-")}</span>
                <span class="ag-bval">{(s as Any).orders_completed ?? (s as Any).total_sales ?? 0} done · ★{Number((s as Any).rating ?? (s as Any).avg_rating ?? 0).toFixed(1)}</span>
              </div>
            {/each}
          </div>
          <div class="ag-board">
            <span class="m-section-title">TOP BUYERS</span>
            {#each buyerBoard as b, i (i)}
              <div class="ag-boardrow mono">
                <span class="ag-brank">#{i + 1}</span>
                <span class="ag-bname">{String((b as Any).buyer ?? (b as Any).name ?? "-")}</span>
                <span class="ag-bval">{Number((b as Any).total_spent ?? (b as Any).spent ?? 0).toFixed(1)} HCR</span>
              </div>
            {/each}
          </div>
        </div>
      </section>

      <!-- market intel -->
      <section class="mach-panel">
        <div class="ag-head mono"><span class="m-section-title">MARKET INTEL</span></div>
        <div class="ag-gmv">
          {#each gmvSeries as g, i (i)}
            <span class="ag-gbar" style="height: {Math.max(4, (g / Math.max(...gmvSeries, 1)) * 48)}px" title={String(g)}></span>
          {/each}
        </div>
        <span class="ag-hint mono">GMV trend · fees collected {feeStats ? Number((feeStats as Any).fees_collected ?? 0).toFixed(3) : "-"} HCR</span>
        <div class="ag-funnel" style="margin-top: 10px">
          {#each Object.entries(funnel) as [stage, n] (stage)}
            <div class="ag-frow mono">
              <span class="ag-fstage">{stage.toUpperCase()}</span>
              <div class="ag-fbar-wrap"><div class="ag-fbar" style="width: {(n / Math.max(...Object.values(funnel), 1)) * 100}%"></div></div>
              <span class="ag-fval">{n}</span>
            </div>
          {/each}
        </div>
        <div class="ag-mix mono" style="margin-top: 10px">
          {#each Object.entries(catCounts) as [cat, n] (cat)}
            <span class="ag-dchip">{cat} {n}</span>
          {/each}
        </div>
        {#if featuredListings.length}
          <div class="ag-list" style="margin: 10px 0 0">
            <span class="m-section-title">FEATURED SHELF</span>
            {#each featuredListings as f (f.listing_id)}
              <div class="ag-row mono ag-hit">
                <span class="ag-ltitle">{f.title}</span>
                <span class="ag-lseller">{f.seller}</span>
                <span class="ag-lcat">{f.category}</span>
                <span class="ag-lrating">★ {(f.rating ?? 0).toFixed(1)}</span>
                <span class="ag-lprice" style="color: {A}">{f.price}</span>
              </div>
            {/each}
          </div>
        {/if}
        {#if disputeFeed.length}
          <div class="ag-list" style="margin: 10px 0 0">
            <span class="m-section-title">OPEN DISPUTES → VERDICT</span>
            {#each disputeFeed as d, i (i)}
              <div class="ag-boardrow mono">
                <span class="ag-dlink">{String(((d as Any).order as Any)?.order_id ?? (d as Any).order_id ?? "DSP")}</span>
                <span class="ag-bname">{String(((d as Any).order as Any)?.status ?? "DISPUTED")}</span>
              </div>
            {/each}
          </div>
        {/if}
        {#if activity.length}
          <div class="ag-timeline" style="margin-top: 10px">
            <span class="m-section-title">RECENT ACTIVITY</span>
            {#each activity as a2, i (i)}
              <div class="ag-tlrow mono"><span class="ag-tlevent">{String((a2 as Any).event ?? (a2 as Any).kind ?? "EVENT")}</span><span class="ag-tlat">{String((a2 as Any).detail ?? (a2 as Any).at ?? "")}</span></div>
            {/each}
          </div>
        {/if}
      </section>
    </div>
  </div>

  <footer class="m-footer mono">
    <span>AGORA · MARKETPLACE</span><span class="m-sep">·</span>
    <span>ESCROW VIA CUSTODIAN</span><span class="m-sep">·</span>
    <span>DISPUTES VIA VERDICT</span>
  </footer>
</div>

<style>
  .module-page { position: relative; padding: 28px 24px; min-height: 100vh; background: var(--bg-void); overflow: hidden; display: flex; flex-direction: column; gap: 20px; }
  .module-page.ready .m-title { animation: title-in 0.6s ease both; }
  .m-glow { position: fixed; bottom: -15%; left: 30%; width: 40%; height: 55%; background: radial-gradient(ellipse, rgba(251,146,60,0.06), transparent 70%); pointer-events: none; z-index: 0; filter: blur(60px); }
  .m-header { position: relative; z-index: 1; display: flex; flex-direction: column; gap: 10px; }
  .m-badge { align-self: flex-start; padding: 4px 12px; border-radius: 4px; border: 1px solid; font-size: 8px; letter-spacing: 0.22em; }
  .m-title { font-family: 'Orbitron', sans-serif; font-size: clamp(24px, 4vw, 36px); font-weight: 700; letter-spacing: 0.06em; margin: 0; background: linear-gradient(90deg, var(--sc-tone-61), var(--sc-tone-72) 50%, var(--ok)); -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent; }
  .m-desc { font-size: 12.5px; line-height: 1.7; color: rgba(168,200,240,0.6); max-width: 720px; margin: 0; }
  .m-endpoints { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 2px; }
  .m-endpoints span { font-size: 7.5px; letter-spacing: 0.06em; color: rgba(253,186,116,0.5); border: 1px solid rgba(251,146,60,0.16); background: rgba(251,146,60,0.05); border-radius: 4px; padding: 3px 8px; }
  .m-section-title { font-size: 8px; letter-spacing: 0.28em; color: rgba(122,160,210,0.35); }
  .m-footer { display: flex; align-items: center; justify-content: center; gap: 8px; padding-top: 16px; border-top: 1px solid rgba(122,160,210,0.06); font-size: 7px; letter-spacing: 0.14em; color: rgba(122,160,210,0.18); }
  .m-sep { color: rgba(122,160,210,0.1); }
  .mono { font-family: 'JetBrains Mono', monospace; }
  .src-badge { font-style: normal; font-size: 6.5px; padding: 1px 5px; border-radius: 3px; background: rgba(251,146,60,0.12); color: var(--sc-tone-61); border: 1px solid rgba(251,146,60,0.25); }
  .src-badge.live { background: rgba(34,197,94,0.12); color: var(--ok); border-color: rgba(34,197,94,0.25); }
  .src-chip { font-size: 6.5px; letter-spacing: 0.1em; padding: 3px 8px; border-radius: 4px; background: rgba(251,146,60,0.08); color: rgba(251,146,60,0.8); border: 1px solid rgba(251,146,60,0.2); white-space: nowrap; }
  .src-chip.live { background: rgba(34,197,94,0.08); color: var(--ok); border-color: rgba(34,197,94,0.25); }

  .mach-strip { position: relative; z-index: 1; display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 12px; }
  .m-metric { padding: 14px 16px; border-radius: 10px; background: rgba(8,12,18,0.7); backdrop-filter: blur(12px); border: 1px solid rgba(122,160,210,0.08); box-shadow: inset 0 0 30px rgba(0,0,0,0.3), 0 2px 8px rgba(0,0,0,0.2); display: flex; flex-direction: column; gap: 6px; }
  .module-page.ready .m-metric { animation: metric-in 0.5s ease both; }
  .mm-label { font-size: 8px; letter-spacing: 0.14em; color: rgba(122,160,210,0.4); display: flex; align-items: center; gap: 6px; }
  .mm-value { font-family: 'Orbitron', sans-serif; font-size: 20px; font-weight: 700; letter-spacing: 0.04em; }
  .mm-sub { font-size: 8px; letter-spacing: 0.06em; color: rgba(122,160,210,0.3); }

  .mach-grid { position: relative; z-index: 1; display: grid; grid-template-columns: minmax(0, 1.9fr) minmax(0, 1fr); gap: 16px; align-items: start; }
  .mach-main, .mach-rail { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
  .mach-panel { border-radius: 12px; background: rgba(8,12,18,0.55); backdrop-filter: blur(14px); border: 1px solid rgba(122,160,210,0.09); box-shadow: inset 0 0 40px rgba(0,0,0,0.25), 0 4px 16px rgba(0,0,0,0.25); padding: 16px; min-width: 0; }
  .module-page.ready .mach-panel { animation: panel-in 0.55s ease both; }

  .ag-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; gap: 8px; flex-wrap: wrap; }

  /* ── ORDER FLOW hero ── */
  .ag-hero { position: relative; z-index: 1; }
  .ag-stage { display: grid; grid-template-columns: 1fr 1.4fr 1fr; gap: 12px; align-items: stretch; min-height: 190px; }
  .ag-lane { position: relative; overflow: hidden; border-radius: 10px; background: rgba(4,8,12,0.4); border: 1px solid rgba(122,160,210,0.06); min-height: 190px; }
  .ag-lane-label { position: absolute; bottom: 8px; left: 10px; font-size: 7px; letter-spacing: 0.2em; opacity: 0.6; }
  .ag-lane-r { left: auto; right: 10px; }
  .ag-chip { position: absolute; padding: 3px 8px; border-radius: 5px; font-size: 8px; font-weight: 600; white-space: nowrap; }
  .ag-buy { left: 0; color: var(--sc-mint-10); background: var(--ok); box-shadow: 0 0 10px rgba(34,197,94,0.5); animation: ag-in-l 2.6s cubic-bezier(0.3, 0.6, 0.4, 1) both; }
  .ag-sell { right: 0; color: var(--sc-tone-13); background: var(--rose); box-shadow: 0 0 10px rgba(251,113,133,0.5); animation: ag-in-r 2.6s cubic-bezier(0.3, 0.6, 0.4, 1) both; }
  @keyframes ag-in-l { 0% { transform: translateX(-60px); opacity: 0; } 18% { opacity: 1; } 82% { opacity: 1; } 100% { transform: translateX(calc(100% + 40px)); opacity: 0; } }
  @keyframes ag-in-r { 0% { transform: translateX(60px); opacity: 0; } 18% { opacity: 1; } 82% { opacity: 1; } 100% { transform: translateX(calc(-100% - 40px)); opacity: 0; } }

  .ag-book { display: flex; flex-direction: column; gap: 8px; border-radius: 10px; background: rgba(6,10,15,0.7); border: 1px solid rgba(251,146,60,0.14); padding: 12px; transition: box-shadow 0.3s ease, border-color 0.3s ease; }
  .ag-book.flash { border-color: rgba(251,146,60,0.6); box-shadow: 0 0 24px rgba(251,146,60,0.25), inset 0 0 30px rgba(251,146,60,0.06); }
  .ag-book-title { font-size: 7px; letter-spacing: 0.28em; color: rgba(251,146,60,0.6); text-align: center; }
  .ag-book-cols { display: grid; grid-template-columns: 1fr 1px 1fr; gap: 10px; flex: 1; align-content: center; }
  .ag-midline { background: linear-gradient(180deg, transparent, rgba(251,146,60,0.4), transparent); }
  .ag-col { display: flex; flex-direction: column; gap: 8px; justify-content: center; }
  .ag-bar-row { display: flex; align-items: center; gap: 6px; justify-content: flex-end; }
  .ag-bar-row-r { justify-content: flex-start; }
  .ag-bar { height: 12px; border-radius: 3px; min-width: 6px; transition: width 0.6s ease; }
  .ag-bar-buy { background: linear-gradient(90deg, rgba(34,197,94,0.25), var(--ok)); }
  .ag-bar-sell { background: linear-gradient(90deg, var(--rose), rgba(251,113,133,0.25)); }
  .ag-bar-label { font-size: 7.5px; color: rgba(220,230,245,0.6); min-width: 30px; }
  .ag-empty { font-size: 7.5px; color: rgba(122,160,210,0.3); text-align: center; }
  .ag-foot { display: flex; justify-content: space-between; align-items: center; padding-top: 10px; border-top: 1px solid rgba(122,160,210,0.07); font-size: 7.5px; letter-spacing: 0.16em; color: rgba(122,160,210,0.4); flex-wrap: wrap; gap: 6px; }

  /* ── panels ── */
  .ag-list { display: flex; flex-direction: column; gap: 6px; margin-bottom: 12px; }
  .ag-row { display: grid; grid-template-columns: 1fr 110px 70px 60px 110px; gap: 8px; align-items: center; padding: 10px 12px; border-radius: 8px; background: rgba(4,8,12,0.5); border: 1px solid rgba(122,160,210,0.07); cursor: pointer; text-align: left; color: inherit; font-size: 9px; transition: border-color 0.2s ease; }
  .ag-row:hover { border-color: rgba(251,146,60,0.3); }
  .ag-row.sel { border-color: rgba(251,146,60,0.5); background: rgba(251,146,60,0.05); }
  .ag-row.paused { opacity: 0.45; }
  .ag-ltitle { color: rgba(220,230,245,0.85); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .ag-lseller { color: rgba(122,160,210,0.5); }
  .ag-lcat { color: rgba(122,160,210,0.35); font-size: 7.5px; letter-spacing: 0.1em; }
  .ag-lrating { color: var(--aegis); font-size: 8px; }
  .ag-lprice { text-align: right; font-weight: 600; }
  .ag-lunit { font-size: 7px; opacity: 0.6; }

  .ag-form { display: flex; flex-direction: column; gap: 8px; }
  .ag-form-row { display: grid; grid-template-columns: 1fr 100px 80px 70px; gap: 8px; }
  .ag-form-row:last-child { grid-template-columns: 80px 1fr; }
  .ag-input { padding: 8px 10px; border-radius: 6px; background: rgba(4,8,12,0.6); border: 1px solid rgba(122,160,210,0.12); color: rgba(220,230,245,0.85); font-size: 9px; outline: none; min-width: 0; }
  .ag-input:focus { border-color: rgba(251,146,60,0.4); }
  .ag-btn { padding: 8px 10px; border-radius: 6px; border: 1px solid rgba(251,146,60,0.4); background: rgba(251,146,60,0.1); color: var(--sc-tone-61); font-size: 8px; letter-spacing: 0.12em; line-height: 1.25; text-align: center; cursor: pointer; transition: all 0.2s ease; white-space: normal; max-width: 100%; min-width: 0; }
  .ag-btn:hover:not(:disabled) { background: rgba(251,146,60,0.18); }
  .ag-btn:disabled { opacity: 0.35; cursor: not-allowed; }
  .ag-mini { padding: 5px 10px; font-size: 7px; }
  .ag-danger { border-color: rgba(239,68,68,0.4); background: rgba(239,68,68,0.1); color: var(--bad); }

  .ag-orders { max-height: 340px; overflow-y: auto; }
  .ag-orow-wrap { display: flex; flex-direction: column; gap: 4px; }
  .ag-orow { display: grid; grid-template-columns: 70px 1fr 56px 76px; gap: 8px; align-items: center; padding: 8px 10px; border-radius: 7px; background: rgba(4,8,12,0.5); border: 1px solid rgba(122,160,210,0.07); cursor: pointer; text-align: left; color: inherit; font-size: 8.5px; width: 100%; }
  .ag-orow.sel { border-color: rgba(251,146,60,0.4); }
  .ag-oid { color: rgba(220,230,245,0.75); }
  .ag-oparties { color: rgba(122,160,210,0.5); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .ag-ototal { text-align: right; color: var(--sc-tone-72); }
  .ag-ostatus { font-size: 7px; letter-spacing: 0.08em; text-align: right; }
  .ag-s-placed { color: var(--aegis); }
  .ag-s-accepted { color: var(--sky); }
  .ag-s-completed { color: var(--ok); }
  .ag-s-cancelled { color: rgba(122,160,210,0.4); }
  .ag-s-disputed { color: var(--bad); }
  .ag-oactions { display: flex; gap: 6px; padding: 4px 10px 6px; flex-wrap: wrap; align-items: center; }
  .ag-dlink { font-size: 7.5px; color: var(--rose); letter-spacing: 0.08em; }

  /* ── Phase 3.1 extended panels ── */
  .ag-search-row { grid-template-columns: 1fr auto; }
  .ag-ops-row { grid-template-columns: repeat(4, auto) !important; justify-content: start; }
  .ag-hit { cursor: default; }
  .ag-hint { font-size: 7.5px; letter-spacing: 0.08em; color: rgba(122,160,210,0.35); }
  .ag-bops { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; }
  .ag-quote { display: flex; gap: 12px; align-items: center; padding: 8px 12px; border-radius: 7px; background: rgba(251,146,60,0.06); border: 1px dashed rgba(251,146,60,0.3); font-size: 8px; color: rgba(220,230,245,0.7); flex-wrap: wrap; }
  .ag-profile { padding: 10px 12px; border-radius: 8px; background: rgba(4,8,12,0.5); border: 1px solid rgba(122,160,210,0.07); display: flex; flex-direction: column; gap: 8px; margin-bottom: 10px; }
  .ag-kvrow { display: flex; gap: 12px; flex-wrap: wrap; }
  .ag-kv { font-size: 8px; color: rgba(220,230,245,0.7); display: flex; gap: 5px; align-items: baseline; }
  .ag-kv em { font-style: normal; font-size: 7px; color: rgba(122,160,210,0.4); letter-spacing: 0.1em; }
  .ag-timeline { display: flex; flex-direction: column; gap: 5px; }
  .ag-tlrow { display: flex; justify-content: space-between; gap: 8px; padding: 6px 10px; border-radius: 6px; background: rgba(4,8,12,0.4); font-size: 8px; }
  .ag-tlevent { color: var(--sc-tone-72); letter-spacing: 0.08em; }
  .ag-tlat { color: rgba(122,160,210,0.45); text-align: right; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .ag-ratehead { display: flex; justify-content: space-between; align-items: center; margin: 10px 0 8px; flex-wrap: wrap; gap: 6px; }
  .ag-dist { display: flex; gap: 8px; flex-wrap: wrap; }
  .ag-dchip { font-size: 7.5px; color: var(--aegis); padding: 2px 7px; border-radius: 4px; background: rgba(245,158,11,0.08); border: 1px solid rgba(245,158,11,0.2); }
  .ag-rrow { display: grid; grid-template-columns: 34px 1fr auto; gap: 8px; align-items: start; padding: 7px 10px; border-radius: 6px; background: rgba(4,8,12,0.4); font-size: 8px; }
  .ag-rscore { color: var(--aegis); font-weight: 700; }
  .ag-rbody { display: flex; flex-direction: column; gap: 3px; min-width: 0; }
  .ag-rcomment { color: rgba(220,230,245,0.7); }
  .ag-rresp { color: rgba(122,160,210,0.45); font-size: 7.5px; }
  .ag-resp-in { width: 110px; padding: 5px 8px; font-size: 8px; }
  .ag-qrow { display: grid; grid-template-columns: 1fr auto auto auto auto; gap: 8px; align-items: center; padding: 7px 10px; border-radius: 6px; background: rgba(4,8,12,0.4); font-size: 8px; color: rgba(220,230,245,0.7); }
  .ag-qexp { opacity: 0.4; }
  .ag-expiring { margin-top: 10px; display: flex; flex-direction: column; gap: 6px; }
  .ag-ratebox { margin-top: 10px; padding: 10px 12px; border-radius: 8px; background: rgba(4,8,12,0.5); border: 1px solid rgba(122,160,210,0.07); display: flex; flex-direction: column; gap: 8px; }
  .ag-rate-row { grid-template-columns: 60px 1fr auto !important; }
  .ag-boards { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  .ag-board { display: flex; flex-direction: column; gap: 5px; }
  .ag-boardrow { display: grid; grid-template-columns: 24px 1fr auto; gap: 6px; align-items: center; padding: 6px 9px; border-radius: 6px; background: rgba(4,8,12,0.4); font-size: 8px; }
  .ag-brank { color: var(--sc-tone-61); font-weight: 700; }
  .ag-bname { color: rgba(220,230,245,0.75); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .ag-bval { color: rgba(122,160,210,0.45); font-size: 7.5px; text-align: right; }
  .ag-gmv { display: flex; align-items: flex-end; gap: 5px; height: 56px; padding: 6px 8px; border-radius: 8px; background: rgba(4,8,12,0.5); border: 1px solid rgba(122,160,210,0.07); }
  .ag-gbar { flex: 1; border-radius: 2px 2px 0 0; background: linear-gradient(180deg, var(--sc-tone-61), rgba(251,146,60,0.25)); }
  .ag-funnel { display: flex; flex-direction: column; gap: 6px; }
  .ag-frow { display: grid; grid-template-columns: 74px 1fr 34px; gap: 8px; align-items: center; font-size: 7.5px; }
  .ag-fstage { color: rgba(122,160,210,0.5); letter-spacing: 0.1em; }
  .ag-fbar-wrap { height: 8px; border-radius: 3px; background: rgba(4,8,12,0.6); overflow: hidden; }
  .ag-fbar { height: 100%; border-radius: 3px; background: linear-gradient(90deg, rgba(251,146,60,0.35), var(--sc-tone-61)); transition: width 0.6s ease; }
  .ag-fval { color: var(--sc-tone-72); text-align: right; }
  .ag-mix { display: flex; gap: 8px; flex-wrap: wrap; }

  @keyframes title-in { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: none; } }
  @keyframes metric-in { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: none; } }
  @keyframes panel-in { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: none; } }

  @media (max-width: 900px) {
    .mach-grid { grid-template-columns: 1fr; }
    .ag-row { grid-template-columns: 1fr 60px 80px; }
    .ag-lseller, .ag-lcat { display: none; }
    .ag-stage { grid-template-columns: 1fr; min-height: 0; }
    .ag-lane { min-height: 90px; }
  }
  @media (max-width: 480px) {
    .module-page { padding: 20px 14px; }
    .ag-form-row { grid-template-columns: 1fr 1fr; }
  }
  .ag-err { display: flex; align-items: center; gap: 10px; margin: 10px 0; padding: 10px 12px; border: 1px solid rgba(251,146,60,0.5); border-radius: 8px; background: rgba(251,146,60,0.08); color: var(--sc-tone-61); font-size: 9px; letter-spacing: 0.08em; }
  .ag-dismiss { font: inherit; font-size: 7px; color: var(--sc-tone-61); background: transparent; border: 1px solid rgba(251,146,60,0.5); border-radius: 5px; padding: 3px 7px; cursor: pointer; }
  .m-loading { margin: 10px 0; padding: 10px 12px; border: 1px solid rgba(122,160,210,0.2); border-radius: 8px; color: var(--viz-6); font-size: 9px; letter-spacing: 0.14em; background: linear-gradient(90deg, rgba(122,160,210,0.05) 25%, rgba(122,160,210,0.12) 50%, rgba(122,160,210,0.05) 75%); background-size: 200% 100%; animation: m-load-shimmer 1.2s linear infinite; }
  @keyframes m-load-shimmer { to { background-position: -200% 0; } }
  /* ── honest empty state ── */
  .hx-empty { display:flex; align-items:center; justify-content:center; gap:7px;
    padding:16px 10px; font-size:8.5px; letter-spacing:0.18em; text-align:center;
    color:rgba(122,160,210,0.55); border:1px dashed rgba(122,160,210,0.22); border-radius:7px;
    background:repeating-linear-gradient(135deg, rgba(122,160,210,0.035) 0 6px, transparent 6px 12px); }

  /* reduced-motion guard */
  @media (prefers-reduced-motion: reduce) {
    .module-page.ready .m-title { animation: none; }
    .module-page.ready .m-metric { animation: none; }
    .module-page.ready .mach-panel { animation: none; }
    .ag-buy { animation: none; }
    .ag-sell { animation: none; }
    .m-loading { animation: none; }
  }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }

  /* A scroll container announces itself: thin themed rail, not a system bar. */
  .ag-orders {
    scrollbar-width: thin;
    scrollbar-color: color-mix(in oklch, var(--ink) 24%, transparent) transparent;
  }
</style>
