<script lang="ts">
  import { pal } from "../../lib/palette.svelte";
  // ═════════════════════════════════════════════════════════════════════
  // CourtDocket → THE DOCKET BOARD (screen 4.3A · #/bazar/court)
  // ─────────────────────────────────────────────────────────────────────
  // The court's front bench as a pegboard: every case is a numbered
  // placard hung on a peg, grouped into three rows — HEARING / DECIDED /
  // APPEALED. Hovering lifts a placard off its peg; a case's row is
  // drawn from its live status, never assumed. Empty rows hang bare
  // pegs — an honest board shows the hooks even when nothing hangs.
  //
  // Kept from phase 20, restyled for the tribunal: OBSERVER MODE (the
  // whole plane renders for everyone; only the docket itself waits
  // behind the veil) and THE VISIBLE COURT (the dispute-flow line and
  // the ruling anatomy as honestly-labeled instrument diagrams — never
  // mock disputes). The rows remain live-or-silent, as always.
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
import ActionRefusal from "../../components/ActionRefusal.svelte";

  interface DocketRow {
    dispute_id: string; kind: "mine" | "realm";
    title?: string; status?: string; price?: number; currency?: string;
    realm?: string; at?: number;
  }

  let rows = $state<DocketRow[]>([]);
  let refusal = $state<{ label: string; message: string } | null>(null);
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

  // ── the three peg rows: drawn from live status, never assumed ──────
  function rowOf(r: DocketRow): "hearing" | "appealed" | "decided" {
    const s = String(r.status ?? "open").toLowerCase();
    if (s.includes("appeal")) return "appealed";
    if (["open", "hearing", "deliberating", "weighing"].includes(s)) return "hearing";
    return "decided";
  }
  const hearing = $derived(rows.filter((r) => rowOf(r) === "hearing"));
  const decided = $derived(rows.filter((r) => rowOf(r) === "decided"));
  const appealed = $derived(rows.filter((r) => rowOf(r) === "appealed"));
  const pegRows = $derived([
    { id: "hearing", label: "HEARING", rows: hearing },
    { id: "decided", label: "DECIDED", rows: decided },
    { id: "appealed", label: "APPEALED", rows: appealed },
  ]);

  onMount(async () => {
    if (observer) { loading = false; return; }
    const t = bzToken()!;
    const found: DocketRow[] = [];
    try {
      const inbox = await gateway.bazar.dealsInbox(t, "disputed").catch((e) => { refusal = { label: "DEALS INBOX", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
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
          const room = await gateway.bazar.dealRoom(t, d.deal_id).catch((e) => { refusal = { label: "DEAL ROOM", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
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
        note = "NO PLACARDS ON YOUR BOARD: may it stay that way.";
      }
    } catch (e) {
      note = errLine(e);
    } finally {
      rows = found;
      loading = false;
    }
  });
</script>

<section class="bz-panel db-panel">
  {#if refusal}<ActionRefusal label={refusal.label} message={refusal.message} dismiss={() => (refusal = null)} state="NOTHING CHANGED" compact />{/if}
  <div class="bz-spread">
    <div>
      <h2 class="bz-title">THE DOCKET BOARD</h2>
<p class="harmos-plain-sub" data-plain-subtitle="1">Open trade disputes waiting for reviewer attention.</p>

      <p class="bz-sub">Your disputes — as buyer, seller, or realm owner. The pilot
        has no global feed by design: the court's business is the parties' business.</p>
    </div>
    <button class="bz-btn cyan" data-nav onclick={() => go("/bazar/synod")}>THE REVIEW PANEL</button>
  </div>

  <!-- THE DISPUTE FLOW — the plane's machinery, drawn. Static stations,
       honest labels; nothing here claims a live case exists. -->
  <div class="db-flow" role="img"
       aria-label="How a dispute flows: deal sealed, proofs land, dispute opened, tier one engine, tier two synod, ruling sealed">
    {#each FLOW as st, i (st.id)}
      <div class="db-station">
        <div class="db-placard-mini" class:db-mini-alert={st.id === "dispute"}
             class:db-mini-seal={st.id === "seal"}>
          <span class="db-peg" aria-hidden="true"></span>
          <span class="db-mini-num">{i + 1}</span>
        </div>
        <div class="db-station-label">{st.label}</div>
        <div class="db-station-hint">{st.hint}</div>
      </div>
      {#if i < FLOW.length - 1}
        <div class="db-link" aria-hidden="true">
          <svg viewBox="0 0 40 10" preserveAspectRatio="none">
            <line x1="0" y1="5" x2="34" y2="5" stroke="var(--line)" stroke-width="1.2"/>
            <polygon points="34,1.5 40,5 34,8.5" fill="var(--dim)"/>
          </svg>
        </div>
      {/if}
    {/each}
  </div>

  {#if loading}
    <div class="bz-empty">HANGING THE PLACARDS…</div>
  {:else if observer}
    <ObserverVeil
      plane="THE DOCKET"
      what="Every dispute you stand in: buyer, seller, or realm owner: hangs here as a placard: status, the deal's sealed title, the money at stake, the clock."
      sees={[
        "Your open disputes, pulled from your deal rooms and your realms",
        "One click into any case file: the evidence chain, the proofs, the rulings",
        "The honest bare board when your ledger is clean",
      ]} />
  {:else}
    <!-- the three peg rows -->
    {#each pegRows as row (row.id)}
      <div class="db-pegrow">
        <div class="db-pegrow-label">{row.label}</div>
        {#if row.rows.length === 0}
          <div class="db-barepegs" aria-hidden="true">
            <span class="db-peg-lg"></span><span class="db-peg-lg"></span><span class="db-peg-lg"></span>
            <span class="db-bare-note">bare pegs — nothing {row.label.toLowerCase()} on your ledger</span>
          </div>
        {:else}
          <div class="db-placards">
            {#each row.rows as r (r.dispute_id)}
              <button class="db-placard" data-nav onclick={() => go(`/bazar/dispute/${r.dispute_id}`)}>
                <span class="db-peg" aria-hidden="true"></span>
                <span class="db-placard-state bz-state-chip"
                      style="color:{row.id === 'hearing' ? pal("3080ff") : row.id === 'appealed' ? 'var(--amber)' : 'var(--seal)'}">
                  {String(r.status ?? "open").toUpperCase()}
                </span>
                <span class="db-title">{r.title ?? `Dispute ${r.dispute_id.slice(0, 8)}`}</span>
                <span class="db-kind">{r.kind === "realm" ? `REALM · ${r.realm}` : "YOUR DEAL"}</span>
                <span class="db-placard-foot">
                  <span class="db-price">{fmtMoney(r.price, r.currency)}</span>
                  <span class="db-when">{fmtTs(r.at)}</span>
                </span>
              </button>
            {/each}
          </div>
        {/if}
      </div>
    {/each}
    {#if note && rows.length === 0}
      <div class="bz-empty">{note}</div>
    {/if}
  {/if}
</section>

<section class="bz-panel bz-mt">
  <h3 class="bz-title" style="font-size:12px">ANATOMY OF A RULING</h3>
  <p class="bz-sub">When the engine or the bench decides, the ruling arrives exactly
    like this — outcome, reasoning, transcript hash. Drawn here as an empty
    instrument: no ruling exists until the record produces one.</p>
  <div class="db-anatomy">
    <CourtReveal tier={1} />
    <div class="db-anatomy-notes">
      <div class="db-note"><b>THE OUTCOME WORD</b><p>Buyer, seller, or split — colored so the bench reads it at arm's length.</p></div>
      <div class="db-note"><b>THE REASONING</b><p>Which chain links weighed: the payment proof, the shipping seal, the timings.</p></div>
      <div class="db-note"><b>THE TRANSCRIPT HASH</b><p>The whole file, sealed. Anyone can recompute it — the ruling stays checkable in the log.</p></div>
    </div>
  </div>
</section>

<section class="bz-panel bz-mt">
  <h3 class="bz-title" style="font-size:12px">HOW THE COURT RULES</h3>
  <div class="bz-grid three bz-mt">
    <div class="db-law"><b>TIER 1 — THE COURT</b><p>The engine weighs the sealed record — chain links, proofs, timings — and rules. Fast, mechanical, on the record.</p></div>
    <div class="db-law"><b>TIER 2 — THE SYNOD</b><p>One appeal inside the window carries the file to eight wards voting blind ballots, quorum of five.</p></div>
    <div class="db-law"><b>THE RECORD DECIDES</b><p>Nobody rules on vibes. Every ruling cites the chain and seals a transcript hash.</p></div>
  </div>
</section>


<p class="a11y-status" role="status" aria-live="polite">{#if loading}Loading…{:else}{#if rows.length}{rows.length} items loaded.{:else}No items.{/if}{/if}</p>
<style>
  .db-panel { border-color: rgb(var(--pal-3080ff) / 0.18); }

  /* ── the dispute flow line — stations as mini placards on pegs ─────── */
  .db-flow {
    display: flex; align-items: flex-start; gap: 6px;
    margin: 6px 0 18px; padding: 16px 12px 14px;
    border: 1px dashed rgb(var(--pal-3080ff) / 0.22); border-radius: 10px;
    background: rgb(var(--pal-ffffff) / 0.015);
    overflow-x: auto;
  }
  .db-station { flex: 1 0 108px; min-width: 108px; text-align: center; }
  .db-placard-mini {
    position: relative;
    width: 36px; height: 30px; margin: 0 auto 8px;
    border: 1.5px solid var(--dim); border-radius: 3px;
    display: flex; align-items: center; justify-content: center;
    background: rgb(var(--pal-ffffff) / 0.02); opacity: 0.9;
  }
  .db-mini-alert { border-color: var(--alert); }
  .db-mini-seal { border-color: var(--seal); }
  .db-mini-num { font-size: 11px; font-weight: 600; color: var(--ink); font-variant-numeric: tabular-nums; }
  .db-station-label { font-size: 8.5px; letter-spacing: 1.6px; color: var(--ink); font-weight: 600; }
  .db-station-hint { font-size: 9px; color: var(--dim); margin-top: 3px; line-height: 1.45; }
  .db-link { flex: 0 0 34px; padding-top: 10px; }
  .db-link svg { width: 100%; height: 10px; display: block; }

  /* ── the peg ───────────────────────────────────────────────────────── */
  .db-peg {
    position: absolute; top: -5px; left: 50%; margin-left: -3px;
    width: 6px; height: 6px; border-radius: 50%;
    background: radial-gradient(circle at 35% 30%, rgb(var(--pal-7ab2ff)), rgb(var(--pal-3080ff)) 60%, rgb(var(--pal-1a4fa8)));
    box-shadow: 0 1px 3px rgb(var(--pal-000000) / 0.7);
  }

  /* ── the peg rows ──────────────────────────────────────────────────── */
  .db-pegrow { margin-top: 18px; }
  .db-pegrow-label {
    font-size: 9px; letter-spacing: 2.4px; color: rgb(var(--pal-3080ff));
    padding-bottom: 6px; margin-bottom: 10px;
    border-bottom: 1px solid rgb(var(--pal-3080ff) / 0.25);
  }
  .db-barepegs {
    display: flex; align-items: center; gap: 26px; padding: 8px 4px 2px;
  }
  .db-peg-lg {
    width: 8px; height: 8px; border-radius: 50%;
    background: radial-gradient(circle at 35% 30%, rgb(var(--pal-7ab2ff)), rgb(var(--pal-3080ff)) 60%, rgb(var(--pal-1a4fa8)));
    opacity: 0.4;
  }
  .db-bare-note { font-size: 10px; letter-spacing: 1px; color: var(--dim); }

  /* ── the placards ──────────────────────────────────────────────────── */
  .db-placards { display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px; }
  @media (max-width: 720px) { .db-placards { grid-template-columns: 1fr; } }
  .db-placard {
    position: relative;
    display: flex; flex-direction: column; gap: 7px; text-align: left;
    font-family: inherit; color: var(--ink); cursor: pointer;
    background: linear-gradient(180deg, rgb(var(--pal-ffffff) / 0.03), rgb(var(--pal-ffffff) / 0.01));
    border: 1px solid var(--line); border-radius: 4px;
    padding: 14px 14px 12px;
    box-shadow: var(--bz-shadow-1, 0 2px 14px rgb(var(--pal-000000) / 0.35));
    transition: transform var(--silk-2) var(--silk-out),
                border-color var(--silk-1) var(--silk-out),
                box-shadow var(--silk-2) var(--silk-out);
  }
  .db-placard:hover {
    transform: translateY(-5px);          /* lifted off its peg */
    border-color: rgb(var(--pal-3080ff) / 0.5);
    box-shadow: 0 10px 26px rgb(var(--pal-000000) / 0.5);
  }
  .db-title { font-size: 12.5px; font-weight: 500; }
  .db-kind { font-size: 9px; letter-spacing: 1.4px; color: var(--dim); }
  .db-placard-foot { display: flex; justify-content: space-between; align-items: baseline; }
  .db-price { font-size: 12px; color: var(--bz-gold-ink, rgb(var(--pal-e8e8e8))); font-weight: 600; }
  .db-when { font-size: 10px; color: var(--dim); }

  /* ── the ruling anatomy ────────────────────────────────────────────── */
  .db-anatomy {
    display: grid; grid-template-columns: minmax(280px, 1fr) 1fr;
    gap: 18px; align-items: start; margin-top: 10px;
  }
  .db-anatomy-notes { display: flex; flex-direction: column; gap: 12px; }
  .db-note b { display: block; font-size: 9.5px; letter-spacing: 2px; color: rgb(var(--pal-3080ff)); margin-bottom: 4px; }
  .db-note p { margin: 0; font-size: 11px; color: var(--dim); line-height: 1.6; }
  @media (max-width: 860px) { .db-anatomy { grid-template-columns: 1fr; } }

  .db-law { font-size: 11.5px; color: var(--dim); line-height: 1.6; }
  .db-law b { display: block; color: var(--ink); font-size: 10px; letter-spacing: 2px; margin-bottom: 6px; }
  .db-law p { margin: 0; }

  @media (prefers-reduced-motion: reduce) {
    .db-placard { transition: border-color var(--silk-1) ease-out; }
    .db-placard:hover { transform: none; }
  }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
