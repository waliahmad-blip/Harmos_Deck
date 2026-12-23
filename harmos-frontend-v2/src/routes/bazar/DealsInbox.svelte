<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // DealsInbox → THE PIGEONHOLES (screen 3.3A · #/bazar/deals · batch 3)
  // ─────────────────────────────────────────────────────────────────────
  // The concierge's pigeonhole wall: every deal is a letter resting in
  // its slot — BUYING letters in the left-hand holes, SELLING in the
  // right. A letter with fresh activity slides out of its hole a finger's
  // width with an unread ribbon on its corner; hovering pulls it halfway
  // out. Opening a letter steps into the room.
  //
  // "Fresh" is honest: the two newest-updated letters in each column
  // carry the ribbon — drawn from updated_at, never invented.
  //
  // Reads the Drop 5 inbox route (GET /v1/bazar/deals). State chips
  // filter the wall. Buying and selling in one feed, newest first.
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

  // the two columns of holes — letters keep the feed's newest-first order
  const buying = $derived(items.filter((d) => d.role === "buyer"));
  const selling = $derived(items.filter((d) => d.role !== "buyer"));

  // fresh activity: the two newest-updated letters per column ride proud
  function freshIds(col: Row[]): Set<string> {
    return new Set(
      [...col]
        .sort((a, b) => (b.updated_at ?? 0) - (a.updated_at ?? 0))
        .slice(0, 2)
        .map((d) => d.deal_id));
  }
  const freshBuy = $derived(freshIds(buying));
  const freshSell = $derived(freshIds(selling));
  const columns = $derived([
    { label: "BUYING — LETTERS TO YOU", col: buying, fresh: freshBuy },
    { label: "SELLING — LETTERS FROM YOUR STALL", col: selling, fresh: freshSell },
  ]);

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
      <h2 class="bz-title">THE PIGEONHOLES</h2>
<p class="harmos-plain-sub" data-plain-subtitle="1">Keep every offer, reply, and active trade with people in one place.</p>

      <p class="bz-sub">Every room where you are buyer or seller, filed as letters —
        buying left, selling right. Pull a letter to step inside: terms,
        proofs, the chain, the court door.</p>
    </div>
    <button class="bz-btn cyan" data-nav onclick={() => go("/bazar")}>BROWSE THE BOARD</button>
  </div>

  {#if observer}
    <ObserverVeil
      plane="THE DEAL INBOX"
      what="Buying and selling in one feed: every room where you stand as buyer or seller, newest activity first, filtered by deal state."
      sees={[
        "Every deal room you stand in, with its live state chip",
        "One click into any room: terms, proofs, the chain, the court door",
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
    <div class="bz-empty">LOADING DEALS...</div>
  {:else if items.length === 0 && !err}
    <div class="bz-empty">NO LETTERS {filter ? `IN ${DEAL_STATE_META[filter]?.label ?? filter.toUpperCase()}` : "YET"} —
      the board is where the first one starts.</div>
  {:else}
    <div class="ph-wall">
      {#each columns as c (c.label)}
        <div class="ph-col">
          <div class="ph-col-label">{c.label}</div>
          {#if c.col.length === 0}
            <div class="ph-hole-empty">AN EMPTY HOLE — no letters on this side.</div>
          {:else}
            <div class="ph-holes">
              {#each c.col as d (d.deal_id)}
                <button class="ph-letter" data-nav
                        class:ph-fresh={c.fresh.has(d.deal_id)}
                        onclick={() => go(`/bazar/deal/${d.deal_id}`)}>
                  {#if c.fresh.has(d.deal_id)}
                    <span class="ph-ribbon" aria-hidden="true"></span>
                  {/if}
                  <span class="ph-row1">
                    <span class="ph-state bz-state-chip"
                          style="color:{DEAL_STATE_META[d.state]?.color ?? 'var(--dim)'}">
                      {DEAL_STATE_META[d.state]?.label ?? d.state.toUpperCase()}
                    </span>
                    <span class="ph-when">{fmtAgo(d.updated_at)}</span>
                  </span>
                  <span class="ph-title">{d.listing_title ?? `Deal ${d.deal_no ?? d.deal_id.slice(0, 8)}`}</span>
                  <span class="ph-row2">
                    <span class="ph-role">{d.role === "buyer" ? "YOU BUY" : "YOU SELL"}</span>
                    <span class="ph-price">{fmtMoney(d.price, d.currency)}</span>
                  </span>
                </button>
              {/each}
            </div>
          {/if}
        </div>
      {/each}
    </div>
  {/if}
  {/if}
</section>


<p class="a11y-status" role="status" aria-live="polite">{#if err}err{/if}</p>
<style>
  /* ── the wall: two banks of holes ─────────────────────────────────── */
  .ph-wall { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
  @media (max-width: 760px) { .ph-wall { grid-template-columns: 1fr; } }
  .ph-col-label {
    font-size: 9px; letter-spacing: 2.2px; color: var(--bz-gold-ink, rgb(var(--pal-e8e8e8)));
    margin-bottom: 10px; padding-bottom: 6px;
    border-bottom: 1px solid var(--bz-gold-line, rgb(var(--pal-ffffff) / 0.32));
  }
  .ph-hole-empty {
    border: 1px dashed var(--line); border-radius: 6px;
    padding: 22px 14px; text-align: center;
    font-size: 10.5px; letter-spacing: 1px; color: var(--dim);
  }
  .ph-holes { display: flex; flex-direction: column; gap: 9px; }

  /* ── the letter in its slot ───────────────────────────────────────── */
  .ph-letter {
    position: relative;
    display: flex; flex-direction: column; gap: 6px; text-align: left;
    font-family: inherit; color: var(--ink); cursor: pointer;
    background: linear-gradient(180deg, rgb(var(--pal-ffffff) / 0.03), rgb(var(--pal-ffffff) / 0.01));
    border: 1px solid var(--line); border-radius: 3px;
    padding: 11px 13px;
    /* the slot's shadow above the letter — it reads as resting IN a hole */
    box-shadow: inset 0 6px 10px -8px rgb(var(--pal-000000) / 0.9);
    transition: transform var(--silk-2) var(--silk-out),
                border-color var(--silk-1) var(--silk-out),
                box-shadow var(--silk-2) var(--silk-out);
  }
  .ph-letter:hover {
    transform: translateX(9px);           /* pulled halfway out */
    border-color: var(--bz-gold-line-hi, rgb(var(--pal-ffffff) / 0.55));
    box-shadow: inset 0 6px 10px -8px rgb(var(--pal-000000) / 0.9),
                var(--bz-shadow-gold, 0 4px 26px rgb(var(--pal-ffffff) / 0.14));
  }
  /* fresh activity: the letter already rides a finger's width proud */
  .ph-letter.ph-fresh {
    transform: translateX(5px);
    border-color: var(--bz-gold-line, rgb(var(--pal-ffffff) / 0.32));
  }
  .ph-letter.ph-fresh:hover { transform: translateX(11px); }

  /* the unread ribbon on the corner */
  .ph-ribbon {
    position: absolute; top: -1px; right: 12px;
    width: 8px; height: 16px;
    background: linear-gradient(180deg, var(--bz-gold, rgb(var(--pal-f5f5f5))), var(--bz-gold-lo, rgb(var(--pal-6b6b6b))));
    clip-path: polygon(0 0, 100% 0, 100% 100%, 50% 72%, 0 100%);
  }

  .ph-row1 { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
  .ph-row2 { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; }
  .ph-title {
    font-size: 12.5px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  }
  .ph-role { font-size: 9px; letter-spacing: 1.6px; color: var(--dim); }
  .ph-price { font-size: 12.5px; color: var(--bz-gold-ink, rgb(var(--pal-e8e8e8))); font-weight: 600; }
  .ph-when { font-size: 10px; color: var(--dim); }

  @media (prefers-reduced-motion: reduce) {
    .ph-letter, .ph-letter.ph-fresh { transition: none; transform: none; }
    .ph-letter:hover { transform: none; }
  }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); clip-path: inset(50%); white-space: nowrap; }
</style>
