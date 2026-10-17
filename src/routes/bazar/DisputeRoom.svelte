<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // DisputeRoom — the court file (13/26 · #/bazar/dispute/:id)
  // The ruling, the evidence refs, the appeal window — party-only.
  // When a ruling exists it arrives through CourtReveal; when the appeal
  // window is open, the door to the Synod is here.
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
  <div class="bz-empty">OPENING THE COURT FILE…</div>
{:else if observer}
  <section class="bz-panel">
    <span class="bz-state-chip" style="color:var(--alert)">DISPUTE FILE</span>
    <h2 class="bz-title bz-mt" style="font-size:17px">THE DISPUTE ROOM</h2>
    <ObserverVeil
      plane="THE DISPUTE ROOM"
      what="One dispute's full file: the claim, the evidence chain leaf by leaf, the sealed proofs, the ruling when it lands, and the appeal door while the window stands. Parties only — the file is their business."
      sees={[
        "The claim and the whole evidence chain, every leaf verifiable",
        "The ruling unfolded on the page — outcome, reasoning, transcript hash",
        "The appeal door, open exactly once, inside its window",
      ]} />
    <button class="bz-btn ghost" data-nav onclick={() => go("/bazar/court")}>BACK TO THE DOCKET</button>
  </section>
{:else if err}
  <div class="bz-panel"><div class="bz-err">{err}</div>
    <button class="bz-btn ghost" data-nav onclick={() => go("/bazar/court")}>BACK TO THE DOCKET</button></div>
{:else}
  <section class="bz-panel">
    <div class="bz-spread">
      <div>
        <span class="bz-state-chip" style="color:var(--alert)">DISPUTE · {String(dispute.status ?? "open").toUpperCase()}</span>
        <h2 class="bz-title bz-mt" style="font-size:17px">{dispute.listing_title ?? `Dispute ${id.slice(0, 8)}`}</h2>
        <p class="bz-sub" style="margin:0">filed {fmtTs(dispute.created_at ?? dispute.filed_at)} ·
          stake {fmtMoney(dispute.price, dispute.currency)}</p>
      </div>
      {#if dispute.deal_id}
        <button class="bz-btn ghost" data-nav onclick={() => go(`/bazar/deal/${dispute.deal_id}`)}>THE DEAL ROOM</button>
      {/if}
    </div>

    {#if dispute.claim}
      <div class="dsp-claim">
        <span class="bz-label" style="margin-top:0">THE CLAIM</span>
        <p>{dispute.claim}</p>
      </div>
    {/if}

    {#if dispute.evidence?.length}
      <span class="bz-label">EVIDENCE ON THE RECORD</span>
      <div class="dsp-ev">
        {#each dispute.evidence as ev, i (i)}
          <div class="dsp-ev-row">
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
      <section class="bz-panel bz-mt dsp-appeal-door">
        <h3 class="bz-title" style="font-size:12px">THE APPEAL WINDOW IS OPEN</h3>
        <p class="bz-sub">One appeal per ruling, inside the window. Tier-2 is the
          Synod — eight wards, blind ballots, quorum of five.</p>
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

<style>
  .dsp-claim { margin-top: 14px; }
  .dsp-claim p { margin: 4px 0 0; font-size: 12.5px; line-height: 1.7; color: var(--ink); white-space: pre-wrap; }
  .dsp-ev { display: flex; flex-direction: column; gap: 6px; }
  .dsp-ev-row {
    display: flex; gap: 10px; align-items: center; flex-wrap: wrap;
    padding: 8px 10px; border: 1px solid var(--line); border-radius: 8px;
  }
  .dsp-appeal-door { border-color: rgba(255, 92, 92, 0.3); }
</style>
