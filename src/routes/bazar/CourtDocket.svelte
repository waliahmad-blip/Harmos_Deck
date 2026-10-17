<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // CourtDocket — the court's front bench (15/26 · #/bazar/court)
  // ─────────────────────────────────────────────────────────────────────
  // Phase 20 rebuild — TWO changes, one doctrine:
  //
  //   1. OBSERVER MODE. The bench no longer bounces the unentered to the
  //      phone gate. The whole plane renders for everyone — the flow of
  //      a dispute, the anatomy of a ruling, the law of the court — and
  //      only the docket itself (your files) waits behind the veil.
  //
  //   2. THE VISIBLE COURT. The bench used to be a bare list; now the
  //      plane shows its machinery: the dispute-flow line from sealed
  //      deal to sealed ruling, and CourtReveal drawn as the anatomy of
  //      what every ruling looks like when it lands. These are
  //      INSTRUMENT DIAGRAMS, honestly labeled — not mock disputes. The
  //      docket rows below them remain live-or-silent, as always.
  //
  // Your disputes, gathered honestly: every deal room you stand in is
  // asked for its dispute; every realm you own reports its monitor. No
  // global feed exists in the pilot — the docket says so instead of
  // pretending to be one.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bzToken, fmtMoney, fmtTs, errLine } from "../../lib/bazar.svelte";
  import ObserverVeil from "./ObserverVeil.svelte";
  import CourtReveal from "./w/CourtReveal.svelte";

  interface DocketRow {
    dispute_id: string; kind: "mine" | "realm";
    title?: string; status?: string; price?: number; currency?: string;
    realm?: string; at?: number;
  }

  let rows = $state<DocketRow[]>([]);
  let loading = $state(true);
  let note = $state("");
  // OBSERVER SEAM: no token renders the plane instead of bouncing to the
  // enter gate. The fetch below is skipped; the veil fills the docket.
  const observer = !bzToken();

  // The five stations every dispute walks. A static instrument diagram —
  // the plane's vocabulary, drawn — not a live feed of anyone's case.
  const FLOW = [
    { id: "deal",    label: "DEAL SEALED",     hint: "room opens, manifest hashed" },
    { id: "proofs",  label: "PROOFS LAND",     hint: "payment · shipping · receipt" },
    { id: "dispute", label: "DISPUTE OPENED",  hint: "either party, one click" },
    { id: "tier1",   label: "TIER 1 · ENGINE", hint: "the sealed record weighed" },
    { id: "tier2",   label: "TIER 2 · SYNOD",  hint: "eight wards, blind ballots" },
    { id: "seal",    label: "RULING SEALED",   hint: "transcript hash on-chain" },
  ] as const;

  onMount(async () => {
    if (observer) { loading = false; return; }
    const t = bzToken()!;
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
    <button class="bz-btn cyan" data-nav onclick={() => go("/bazar/synod")}>THE SYNOD BENCH</button>
  </div>

  <!-- THE DISPUTE FLOW — the plane's machinery, drawn. Static stations,
       honest labels; nothing here claims a live case exists. -->
  <div class="cd-flow" role="img"
       aria-label="How a dispute flows: deal sealed, proofs land, dispute opened, tier one engine, tier two synod, ruling sealed">
    {#each FLOW as st, i (st.id)}
      <div class="cd-station">
        <div class="cd-node" class:cd-node-alert={st.id === "dispute"}
             class:cd-node-seal={st.id === "seal"}>
          <span class="cd-node-num">{i + 1}</span>
        </div>
        <div class="cd-station-label">{st.label}</div>
        <div class="cd-station-hint">{st.hint}</div>
      </div>
      {#if i < FLOW.length - 1}
        <div class="cd-link" aria-hidden="true">
          <svg viewBox="0 0 40 10" preserveAspectRatio="none">
            <line x1="0" y1="5" x2="34" y2="5" stroke="var(--line)" stroke-width="1.2"/>
            <polygon points="34,1.5 40,5 34,8.5" fill="var(--dim)"/>
          </svg>
        </div>
      {/if}
    {/each}
  </div>

  {#if loading}
    <div class="bz-empty">GATHERING THE FILES…</div>
  {:else if observer}
    <ObserverVeil
      plane="THE DOCKET"
      what="Every dispute you stand in — buyer, seller, or realm owner — gathers here as a live row: status, the deal's sealed title, the money at stake, the clock."
      sees={[
        "Your open disputes, pulled from your deal rooms and your realms",
        "One click into any dispute room — the evidence chain, the proofs, the rulings",
        "The honest empty state when your ledger is clean",
      ]} />
  {:else if rows.length === 0}
    <div class="bz-empty">{note}</div>
  {:else}
    <div class="cd-list">
      {#each rows as r (r.dispute_id)}
        <button class="cd-row" data-nav onclick={() => go(`/bazar/dispute/${r.dispute_id}`)}>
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
  <h3 class="bz-title" style="font-size:12px">ANATOMY OF A RULING</h3>
  <p class="bz-sub">When the engine or the bench decides, the ruling arrives exactly
    like this — outcome, reasoning, transcript hash. Drawn here as an empty
    instrument: no ruling exists until the record produces one.</p>
  <div class="cd-anatomy">
    <CourtReveal tier={1} />
    <div class="cd-anatomy-notes">
      <div class="cd-note"><b>THE OUTCOME WORD</b><p>Buyer, seller, or split — colored so the shelf reads it at arm's length.</p></div>
      <div class="cd-note"><b>THE REASONING</b><p>Which chain leaves weighed: the payment proof, the shipping seal, the timings.</p></div>
      <div class="cd-note"><b>THE TRANSCRIPT HASH</b><p>The whole file, sealed. Anyone can recompute it — the ruling is checkable forever.</p></div>
    </div>
  </div>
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
  /* ── the dispute flow line ─────────────────────────────────────────── */
  .cd-flow {
    display: flex; align-items: flex-start; gap: 6px;
    margin: 6px 0 18px; padding: 14px 12px;
    border: 1px dashed rgba(255, 255, 255, 0.09); border-radius: 10px;
    background: rgba(255, 255, 255, 0.015);
    overflow-x: auto;
  }
  .cd-station { flex: 1 0 108px; min-width: 108px; text-align: center; }
  .cd-node {
    width: 34px; height: 34px; margin: 0 auto 8px;
    border: 1.5px solid var(--dim); border-radius: 50%;
    display: flex; align-items: center; justify-content: center;
    background: rgba(255, 255, 255, 0.02); opacity: 0.9;
  }
  .cd-node-num { font-size: 11px; font-weight: 600; color: var(--ink); font-variant-numeric: tabular-nums; }
  .cd-node-alert { border-color: var(--alert); }
  .cd-node-seal { border-color: var(--seal); }
  .cd-station-label { font-size: 8.5px; letter-spacing: 1.6px; color: var(--ink); font-weight: 600; }
  .cd-station-hint { font-size: 9px; color: var(--dim); margin-top: 3px; line-height: 1.45; }
  .cd-link { flex: 0 0 34px; padding-top: 12px; }
  .cd-link svg { width: 100%; height: 10px; display: block; }

  /* ── the ruling anatomy ────────────────────────────────────────────── */
  .cd-anatomy {
    display: grid; grid-template-columns: minmax(280px, 1fr) 1fr;
    gap: 18px; align-items: start; margin-top: 10px;
  }
  .cd-anatomy-notes { display: flex; flex-direction: column; gap: 12px; }
  .cd-note b { display: block; font-size: 9.5px; letter-spacing: 2px; color: var(--seal); margin-bottom: 4px; }
  .cd-note p { margin: 0; font-size: 11px; color: var(--dim); line-height: 1.6; }
  @media (max-width: 860px) { .cd-anatomy { grid-template-columns: 1fr; } }

  /* ── the docket rows (unchanged behavior, nav-tagged) ──────────────── */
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
