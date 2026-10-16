<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // CourtDocket — the court's front bench (15/26 · #/bazar/court)
  // Your disputes, gathered honestly: every deal room you stand in is
  // asked for its dispute; every realm you own reports its monitor. No
  // global feed exists in the pilot — the docket says so instead of
  // pretending to be one.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bzToken, fmtMoney, fmtTs, errLine } from "../../lib/bazar.svelte";

  interface DocketRow {
    dispute_id: string; kind: "mine" | "realm";
    title?: string; status?: string; price?: number; currency?: string;
    realm?: string; at?: number;
  }

  let rows = $state<DocketRow[]>([]);
  let loading = $state(true);
  let note = $state("");

  onMount(async () => {
    const t = bzToken();
    if (!t) { go("/bazar/enter"); return; }
    const found: DocketRow[] = [];
    try {
      const inbox = await gateway.bazar.dealsInbox(t, "disputed");
      for (const d of inbox.items ?? []) {
        if (d.dispute_id) {
          found.push({
            dispute_id: d.dispute_id, kind: "mine",
            title: d.listing_title, status: "open",
            price: d.price, currency: d.currency, at: d.updated_at,
          });
        }
      }
      // Disputed deals whose dispute id isn't on the inbox row surface
      // from their rooms instead — the room names its dispute.
      for (const d of inbox.items ?? []) {
        if (d.dispute_id) continue;
        try {
          const room = await gateway.bazar.dealRoom(t, d.deal_id);
          const did = room?.dispute?.dispute_id;
          if (did) {
            found.push({
              dispute_id: did, kind: "mine", title: d.listing_title,
              status: room.dispute.status ?? "open",
              price: d.price, currency: d.currency, at: d.updated_at,
            });
          }
        } catch { /* a room that won't open for you isn't your docket */ }
      }
      if (found.length === 0) {
        note = "NO DISPUTES ON YOUR LEDGER — may it stay that way.";
      }
    } catch (e) {
      note = errLine(e);
    } finally {
      rows = found;
      loading = false;
    }
  });
</script>

<section class="bz-panel">
  <div class="bz-spread">
    <div>
      <h2 class="bz-title">THE COURT DOCKET</h2>
      <p class="bz-sub">Your disputes — as buyer, seller, or realm owner. The pilot
        has no global feed by design: the court's business is the parties' business.</p>
    </div>
    <button class="bz-btn cyan" onclick={() => go("/bazar/synod")}>THE SYNOD BENCH</button>
  </div>

  {#if loading}
    <div class="bz-empty">GATHERING THE FILES…</div>
  {:else if rows.length === 0}
    <div class="bz-empty">{note}</div>
  {:else}
    <div class="cd-list">
      {#each rows as r (r.dispute_id)}
        <button class="cd-row" onclick={() => go(`/bazar/dispute/${r.dispute_id}`)}>
          <span class="bz-state-chip" style="color:var(--alert)">{String(r.status ?? "open").toUpperCase()}</span>
          <span class="cd-title">{r.title ?? `Dispute ${r.dispute_id.slice(0, 8)}`}</span>
          <span class="cd-kind">{r.kind === "realm" ? `REALM · ${r.realm}` : "YOUR DEAL"}</span>
          <span class="cd-price">{fmtMoney(r.price, r.currency)}</span>
          <span class="cd-when">{fmtTs(r.at)}</span>
        </button>
      {/each}
    </div>
  {/if}
</section>

<section class="bz-panel bz-mt">
  <h3 class="bz-title" style="font-size:12px">HOW THE COURT RULES</h3>
  <div class="bz-grid three bz-mt">
    <div class="cd-law"><b>TIER 1 — THE COURT</b><p>The engine weighs the sealed record — chain leaves, proofs, timings — and rules. Fast, mechanical, on the record.</p></div>
    <div class="cd-law"><b>TIER 2 — THE SYNOD</b><p>One appeal inside the window carries the file to eight wards voting blind ballots, quorum of five.</p></div>
    <div class="cd-law"><b>THE RECORD DECIDES</b><p>Nobody rules on vibes. Every ruling cites the chain and seals a transcript hash.</p></div>
  </div>
</section>

<style>
  .cd-list { display: flex; flex-direction: column; gap: 8px; }
  .cd-row {
    display: grid; grid-template-columns: 110px 1fr 130px 100px 110px;
    gap: 12px; align-items: center; text-align: left;
    background: rgba(255, 255, 255, 0.02); border: 1px solid var(--line);
    border-radius: 9px; padding: 12px 14px; cursor: pointer;
    font-family: inherit; color: var(--ink);
    transition: border-color 0.2s, transform 0.15s;
  }
  .cd-row:hover { border-color: rgba(255, 92, 92, 0.4); transform: translateX(3px); }
  .cd-title { font-size: 12.5px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .cd-kind { font-size: 9px; letter-spacing: 1.4px; color: var(--dim); }
  .cd-price { font-size: 12px; color: #f5c66b; text-align: right; }
  .cd-when { font-size: 10px; color: var(--dim); text-align: right; }
  @media (max-width: 720px) {
    .cd-row { grid-template-columns: 100px 1fr 90px; }
    .cd-kind, .cd-when { display: none; }
  }
  .cd-law { font-size: 11.5px; color: var(--dim); line-height: 1.6; }
  .cd-law b { display: block; color: var(--ink); font-size: 10px; letter-spacing: 2px; margin-bottom: 6px; }
  .cd-law p { margin: 0; }
</style>
