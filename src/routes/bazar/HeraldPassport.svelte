<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // HeraldPassport — the public trust passport (4/26)
  // #/bazar/herald/:id — what a counterparty sees before opening a room:
  // Verdict, sealed counts, kept-word %, vouch stakes. Masked by design:
  // no PII, no phone. Authed heralds can stake a vouch from here —
  // one stake per pair, ever; a vow, not a button.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bz, fmtTs, errLine } from "../../lib/bazar.svelte";
  import VerdictBadge from "./w/VerdictBadge.svelte";
  import TrustTags from "./w/TrustTags.svelte";

  let { id }: { id: string } = $props();

  let passport = $state<Record<string, any> | null>(null);
  let err = $state("");
  let loading = $state(true);
  let vouchNote = $state("");
  let vouchBusy = $state(false);
  let vouchMsg = $state("");
  let vouchErr = $state("");

  const authed = $derived(!!bz.session?.token);
  const self = $derived(
    (bz.session?.herald as { herald_id?: string } | null)?.herald_id === id);

  onMount(async () => {
    try {
      passport = await gateway.bazar.passport(id);
    } catch (e) {
      err = errLine(e);
    } finally {
      loading = false;
    }
  });

  async function stakeVouch(): Promise<void> {
    if (!bz.session?.token) return;
    vouchBusy = true; vouchErr = ""; vouchMsg = "";
    try {
      await gateway.bazar.vouch(bz.session.token, id,
        vouchNote.trim() ? { note: vouchNote.trim() } : {});
      vouchMsg = "VOUCH STAKED — your Verdict now rides on theirs.";
      vouchNote = "";
    } catch (e) {
      vouchErr = errLine(e);
    } finally {
      vouchBusy = false;
    }
  }
</script>

{#if loading}
  <div class="bz-empty">READING THE PASSPORT…</div>
{:else if err}
  <div class="bz-panel"><div class="bz-err">{err}</div>
    <button class="bz-btn ghost" data-nav onclick={() => go("/bazar")}>BACK TO THE SQUARE</button></div>
{:else if passport}
  <div class="hp-grid">
    <section class="bz-panel hp-main">
      <div class="hp-head">
        <VerdictBadge score={passport.verdict_score ?? null} label="VERDICT" size={110} />
        <div>
          <h2 class="bz-title" style="font-size:18px">{passport.display_name ?? "A HERALD"}</h2>
          <p class="bz-sub" style="margin-bottom:6px">{passport.trade_focus ?? "Trade focus unstated"}</p>
          <span class="bz-chip">HERALD {id.slice(0, 10)}…</span>
          {#if passport.trust}
            <!-- phase 22 — the trust chips, same block the square shows -->
            <div class="hp-trust"><TrustTags trust={passport.trust} /></div>
          {/if}
        </div>
      </div>
      {#if passport.bio}<p class="hp-bio">{passport.bio}</p>{/if}
      <dl class="bz-mt">
        <div class="bz-kv"><dt>SEALED DEALS</dt><dd>{passport.deal_count ?? "—"}</dd></div>
        <div class="bz-kv"><dt>KEPT WORD</dt><dd>{passport.kept_word_pct != null ? `${passport.kept_word_pct}%` : "—"}</dd></div>
        <div class="bz-kv"><dt>VOUCHES GIVEN</dt><dd>{passport.vouches_given ?? "—"}</dd></div>
        <div class="bz-kv"><dt>VOUCHES HELD</dt><dd>{passport.vouches_received ?? "—"}</dd></div>
        <div class="bz-kv"><dt>DISPUTES LOST</dt><dd>{passport.disputes_lost ?? "—"}</dd></div>
        <div class="bz-kv"><dt>ON THE LEDGER SINCE</dt><dd>{fmtTs(passport.created_at)}</dd></div>
      </dl>
      <p class="hp-note">Masked by design — no phone, no name you did not choose to
        show. What you see is what the chain can prove.</p>
    </section>

    <section class="bz-panel">
      <h3 class="bz-title" style="font-size:12px">STAKE A VOUCH</h3>
      <p class="bz-sub">+1 when their deals seal, −3 if they lose a dispute while you
        hold the stake. One stake per pair, ever.</p>
      {#if self}
        <div class="bz-empty">THIS IS YOUR OWN PASSPORT — the vow is for others.
          <br /><button class="bz-btn ghost bz-mt" data-nav onclick={() => go("/bazar/me")}>OPEN MY DESK VIEW</button>
        </div>
      {:else if !authed}
        <div class="bz-empty">ENTER THE BAZAR TO STAKE A VOUCH.
          <br /><button class="bz-btn bz-mt" data-nav onclick={() => go("/bazar/enter")}>ENTER</button>
        </div>
      {:else}
        <label class="bz-label" for="hp-note">NOTE — OPTIONAL, PUBLIC</label>
        <textarea id="hp-note" class="bz-textarea" maxlength="280"
                  placeholder="Why do you stand behind this herald?"
                  bind:value={vouchNote}></textarea>
        <button class="bz-btn bz-mt" onclick={stakeVouch} disabled={vouchBusy}>
          {vouchBusy ? "STAKING…" : "STAKE MY VERDICT"}
        </button>
        {#if vouchMsg}<div class="bz-ok">{vouchMsg}</div>{/if}
        {#if vouchErr}<div class="bz-err">{vouchErr}</div>{/if}
      {/if}
    </section>
  </div>
{/if}

<style>
  .hp-grid { display: grid; grid-template-columns: 1.5fr 1fr; gap: 16px; }
  @media (max-width: 860px) { .hp-grid { grid-template-columns: 1fr; } }
  .hp-head { display: flex; gap: 18px; align-items: center; flex-wrap: wrap; }
  .hp-trust { margin-top: 8px; }
  .hp-bio { font-size: 12.5px; line-height: 1.7; color: var(--ink); margin: 14px 0 0; white-space: pre-wrap; }
  .hp-note { font-size: 10.5px; color: var(--dim); line-height: 1.6; margin: 14px 0 0; }
</style>
