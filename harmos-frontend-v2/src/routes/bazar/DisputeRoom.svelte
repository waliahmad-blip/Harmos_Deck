<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // DisputeRoom → THE CASE FILE (screen 4.1A · #/bazar/dispute/:id)
  // ─────────────────────────────────────────────────────────────────────
  // The dispute as a dark-violet dossier on the tribunal's desk:
  //
  //   · THE EXHIBITS — evidence refs are paperclipped to the folder,
  //     each one lifting off its clip a breath on hover.
  //   · THE WINDOW BAND — while the appeal window stands, a violet band
  //     runs down the folder's edge; when the file carries the window's
  //     close time, the band says exactly when it shuts. No countdown
  //     is ever faked — the band exists only while the gateway says OPEN.
  //   · THE RULING — arrives through W2 (the Scroll): unrolls once,
  //     verdict illuminates last.
  //
  // Party-only. The violet is the tribunal's own color — it never
  // leaks into the market families.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bzToken, fmtTs, fmtMoney, shortHash, errLine } from "../../lib/bazar.svelte";
  import ObserverVeil from "./ObserverVeil.svelte";
  import CourtReveal from "./w/CourtReveal.svelte";

  let { id }: { id: string } = $props();

  let file = $state<Record<string, any> | null>(null);
  let err = $state("");
  let loading = $state(true);
  // OBSERVER SEAM (phase 20): no token renders the plane behind the veil
  // instead of bouncing to the phone gate.
  const observer = !bzToken();

  const dispute = $derived(file?.dispute ?? file ?? {});
  const ruling = $derived(file?.ruling ?? null);
  const appeal = $derived(file?.appeal ?? null);
  const windowOpen = $derived(!!file?.appeal_window_open);
  const windowUntil = $derived(
    (file?.appeal_window_until ?? dispute.appeal_window_until ?? 0) as number);

  onMount(async () => {
    const t = bzToken();
    if (!t) { loading = false; return; }  // observer: the veil stands in
    try {
      file = await gateway.bazar.disputeRoom(t, id);
    } catch (e) {
      err = errLine(e);
    } finally {
      loading = false;
    }
  });
</script>

{#if loading}
  <div class="bz-empty">OPENING THE CASE FILE…</div>
{:else if observer}
  <section class="bz-panel">
    <span class="bz-state-chip" style="color:var(--alert)">DISPUTE FILE</span>
    <h2 class="bz-title bz-mt" style="font-size:17px">THE CASE FILE</h2>
<p class="harmos-plain-sub" data-plain-subtitle="1">Share proof calmly and work toward a fair outcome.</p>

    <ObserverVeil
      plane="THE DISPUTE ROOM"
      what="One dispute's full file: the claim, the evidence chain link by link, the sealed proofs, the ruling when it lands, and the appeal door while the window stands. Parties only: the file is their business."
      sees={[
        "The claim and the whole evidence chain, every link verifiable",
        "The ruling unrolled on the page: outcome, reasoning, transcript hash",
        "The appeal door, open exactly once, inside its window",
      ]} />
    <button class="bz-btn ghost" data-nav onclick={() => go("/bazar/court")}>BACK TO THE DOCKET</button>
  </section>
{:else if err}
  <div class="bz-panel"><div class="bz-err">{err}</div>
    <button class="bz-btn ghost" data-nav onclick={() => go("/bazar/court")}>BACK TO THE DOCKET</button></div>
{:else}
  <!-- the dossier: the violet window band rides its right edge -->
  <section class="bz-panel cf-dossier" class:cf-window={windowOpen && !appeal}>
    {#if windowOpen && !appeal}
      <div class="cf-band" aria-hidden="true"></div>
    {/if}
    <div class="bz-spread">
      <div>
        <span class="bz-state-chip" style="color:rgb(var(--pal-3080ff))">CASE FILE · {String(dispute.status ?? "open").toUpperCase()}</span>
        <h2 class="bz-title bz-mt" style="font-size:17px">{dispute.listing_title ?? `Dispute ${id.slice(0, 8)}`}</h2>
        <p class="bz-sub" style="margin:0">filed {fmtTs(dispute.created_at ?? dispute.filed_at)} ·
          stake {fmtMoney(dispute.price, dispute.currency)}</p>
      </div>
      {#if dispute.deal_id}
        <button class="bz-btn ghost" data-nav onclick={() => go(`/bazar/deal/${dispute.deal_id}`)}>THE LEDGER TABLE</button>
      {/if}
    </div>

    {#if dispute.claim}
      <div class="cf-claim">
        <span class="bz-label" style="margin-top:0">THE CLAIM</span>
        <p>{dispute.claim}</p>
      </div>
    {/if}

    {#if dispute.evidence?.length}
      <span class="bz-label">EXHIBITS ON THE RECORD</span>
      <div class="cf-ex">
        {#each dispute.evidence as ev, i (i)}
          <div class="cf-exhibit">
            <span class="cf-clip" aria-hidden="true"></span>
            <span class="bz-chip">{String(ev.kind ?? "ref").toUpperCase()}</span>
            <span class="bz-hash">{shortHash(ev.ref ?? ev.hash ?? "", 18)}</span>
            <span class="bz-dim" style="font-size:10px">{fmtTs(ev.at ?? ev.created_at)}</span>
          </div>
        {/each}
      </div>
    {/if}
  </section>

  {#if ruling}
    <div class="bz-mt">
      <CourtReveal
        outcome={ruling.outcome ?? ""}
        summary={ruling.summary ?? ruling.reasoning ?? ""}
        transcriptHash={ruling.transcript_hash ?? ""}
        ruledAt={ruling.ruled_at ?? ruling.created_at ?? 0}
        tier={ruling.tier ?? 1} />
    </div>

    {#if windowOpen && !appeal}
      <section class="bz-panel bz-mt cf-appeal-door">
        <h3 class="bz-title" style="font-size:12px">THE APPEAL WINDOW IS OPEN</h3>
        <p class="bz-sub">One appeal per ruling, inside the window.
          {#if windowUntil}The gateway says it closes {fmtTs(windowUntil)}.{/if}
          Tier-2 is the Review Panel — eight wards, blind ballots, quorum of five.</p>
        <button class="bz-btn danger" data-nav onclick={() => go(`/bazar/appeal/${id}`)}>CARRY IT TO THE SYNOD</button>
      </section>
    {:else if appeal}
      <section class="bz-panel bz-mt">
        <div class="bz-spread">
          <h3 class="bz-title" style="font-size:12px">APPEALED — THE SYNOD HAS IT</h3>
          <button class="bz-btn cyan" data-nav onclick={() => go("/bazar/synod")}>WATCH THE BENCH</button>
        </div>
        <dl class="bz-mt">
          <div class="bz-kv"><dt>APPEALED</dt><dd>{fmtTs(appeal.created_at ?? appeal.appealed_at)}</dd></div>
          <div class="bz-kv"><dt>STATUS</dt><dd>{String(appeal.status ?? "deliberating").toUpperCase()}</dd></div>
          {#if appeal.transcript_hash}
            <div class="bz-kv"><dt>APPEAL TRANSCRIPT</dt><dd class="bz-hash">{shortHash(appeal.transcript_hash, 14)}</dd></div>
          {/if}
        </dl>
      </section>
    {/if}
  {:else}
    <div class="bz-empty bz-mt">THE COURT IS WEIGHING THE RECORD — the ruling seals here when it lands.</div>
  {/if}
{/if}


<p class="a11y-status" role="status" aria-live="polite">{#if err}err{/if}</p>
<style>
  /* the dossier carries the tribunal's violet */
  .cf-dossier { position: relative; border-color: rgb(var(--pal-3080ff) / 0.22); }
  .cf-band {
    position: absolute; top: 10px; bottom: 10px; right: -1px; width: 3px;
    background: linear-gradient(180deg,
      rgb(var(--pal-3080ff) / 0.9), rgb(var(--pal-3080ff) / 0.25));
    border-radius: 2px;
  }
  .cf-claim { margin-top: 14px; }
  .cf-claim p { margin: 4px 0 0; font-size: 12.5px; line-height: 1.7; color: var(--ink); white-space: pre-wrap; }

  /* the exhibits — paperclipped to the folder */
  .cf-ex { display: flex; flex-direction: column; gap: 8px; }
  .cf-exhibit {
    position: relative;
    display: flex; gap: 10px; align-items: center; flex-wrap: wrap;
    padding: 9px 12px 9px 16px;
    border: 1px solid var(--line); border-radius: 4px;
    background: rgb(var(--pal-ffffff) / 0.015);
    transition: transform var(--silk-1) var(--silk-out),
                border-color var(--silk-1) var(--silk-out);
  }
  .cf-exhibit:hover {
    transform: translateY(-2px);      /* lifts off its clip a breath */
    border-color: rgb(var(--pal-3080ff) / 0.4);
  }
  .cf-clip {
    position: absolute; left: -5px; top: 50%; margin-top: -8px;
    width: 8px; height: 16px;
    border: 2px solid rgb(var(--pal-3080ff) / 0.75);
    border-right: none;
    border-radius: 5px 0 0 5px;
  }
  .cf-appeal-door { border-color: rgb(var(--pal-3080ff) / 0.35); }

  @media (prefers-reduced-motion: reduce) {
    .cf-exhibit { transition: border-color var(--silk-1) ease-out; }
    .cf-exhibit:hover { transform: none; }
  }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); clip-path: inset(50%); white-space: nowrap; }
</style>
