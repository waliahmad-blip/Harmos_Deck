<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // DealsInbox — the m06 list (11/26 · #/bazar/deals)
  // Buying and selling in one feed, newest activity first. Reads the
  // Drop 5 inbox route (GET /v1/bazar/deals) — the service method shipped
  // with Drop 2, the route is this drop's rider. State chips filter.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bzToken, fmtMoney, fmtAgo, errLine, DEAL_STATES, DEAL_STATE_META }
    from "../../lib/bazar.svelte";
  import ObserverVeil from "./ObserverVeil.svelte";

  interface Row {
    deal_id: string; deal_no?: string; state: string; price?: number;
    currency?: string; listing_title?: string; role: string; updated_at?: number;
  }

  let items = $state<Row[]>([]);
  let filter = $state("");
  let err = $state("");
  let loading = $state(true);
  // OBSERVER SEAM (phase 20): no token renders the plane behind the veil
  // instead of bouncing to the phone gate.
  const observer = !bzToken();

  async function sweep(): Promise<void> {
    const t = bzToken();
    if (!t) { loading = false; return; }  // observer: the veil stands in
    loading = true; err = "";
    try {
      const res = await gateway.bazar.dealsInbox(t, filter || undefined);
      items = (res.items ?? []) as Row[];
    } catch (e) {
      err = errLine(e);
      items = [];
    } finally {
      loading = false;
    }
  }

  function setFilter(s: string): void {
    filter = s;
    sweep();
  }

  onMount(sweep);
</script>

<section class="bz-panel">
  <div class="bz-spread">
    <div>
      <h2 class="bz-title">DEAL INBOX</h2>
      <p class="bz-sub">Every room where you are buyer or seller. Tap a row to step
        inside — terms, proofs, the chain, the court door.</p>
    </div>
    <button class="bz-btn cyan" data-nav onclick={() => go("/bazar")}>BROWSE THE SQUARE</button>
  </div>

  {#if observer}
    <ObserverVeil
      plane="THE DEAL INBOX"
      what="Buying and selling in one feed — every room where you stand as buyer or seller, newest activity first, filtered by deal state."
      sees={[
        "Every deal room you stand in, with its live state chip",
        "One click into any room — terms, proofs, the chain, the court door",
        "State filters across the nine deal states",
      ]} />
  {:else}
  <div class="bz-row" style="margin-bottom:14px">
    <button class="bz-chip" class:enter={filter === ""} style="cursor:pointer"
            onclick={() => setFilter("")}>ALL</button>
    {#each DEAL_STATES as s (s)}
      <button class="bz-chip" class:enter={filter === s} style="cursor:pointer"
              onclick={() => setFilter(s)}>
        {DEAL_STATE_META[s]?.label ?? s.toUpperCase()}
      </button>
    {/each}
  </div>

  {#if err}<div class="bz-err">{err}</div>{/if}
  {#if loading}
    <div class="bz-empty">READING THE INBOX…</div>
  {:else if items.length === 0 && !err}
    <div class="bz-empty">NO ROOMS {filter ? `IN ${DEAL_STATE_META[filter]?.label ?? filter.toUpperCase()}` : "YET"} —
      the square is where the first one starts.</div>
  {:else}
    <div class="di-list">
      {#each items as d (d.deal_id)}
        <button class="di-row" data-nav onclick={() => go(`/bazar/deal/${d.deal_id}`)}>
          <span class="di-state bz-state-chip"
                style="color:{DEAL_STATE_META[d.state]?.color ?? 'var(--dim)'}">
            {DEAL_STATE_META[d.state]?.label ?? d.state.toUpperCase()}
          </span>
          <span class="di-title">{d.listing_title ?? `Deal ${d.deal_no ?? d.deal_id.slice(0, 8)}`}</span>
          <span class="di-role">{d.role === "buyer" ? "YOU BUY" : "YOU SELL"}</span>
          <span class="di-price">{fmtMoney(d.price, d.currency)}</span>
          <span class="di-when">{fmtAgo(d.updated_at)}</span>
        </button>
      {/each}
    </div>
  {/if}
  {/if}
</section>

<style>
  .di-list { display: flex; flex-direction: column; gap: 8px; }
  .di-row {
    display: grid; grid-template-columns: 130px 1fr 90px 110px 80px;
    gap: 12px; align-items: center; text-align: left;
    background: rgba(255, 255, 255, 0.02); border: 1px solid var(--line);
    border-radius: 9px; padding: 12px 14px; cursor: pointer;
    font-family: inherit; color: var(--ink);
    transition: border-color 0.2s, transform 0.15s;
  }
  .di-row:hover { border-color: rgba(245, 158, 11, 0.4); transform: translateX(3px); }
  .di-title { font-size: 12.5px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .di-role { font-size: 9px; letter-spacing: 1.6px; color: var(--dim); }
  .di-price { font-size: 12.5px; color: #f5c66b; font-weight: 600; text-align: right; }
  .di-when { font-size: 10px; color: var(--dim); text-align: right; }
  @media (max-width: 720px) {
    .di-row { grid-template-columns: 110px 1fr 80px; }
    .di-role, .di-when { display: none; }
  }
</style>
