<script lang="ts">
  import { pal } from "../../lib/palette.svelte";
  // ═════════════════════════════════════════════════════════════════════
  // HeraldPassport — 5.2A "Consul Stamps" (4/26)
  // #/bazar/herald/:id — someone else's passport, examined the way a
  // consul reads a foreign document: every proven counter pressed onto
  // the page as a round rubber stamp, inked at its own angle. Staking a
  // vouch presses YOUR stamp beside theirs.
  // Motifs unique to this screen: large round ink stamps in muted consular
  // colors, pressed at angles. Not the small square hallmark punches (W5),
  // not the brass embosser (W6) — these are ink, not metal.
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
  let vouchStamped = $state(false);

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
      vouchMsg = "VOUCH STAKED: your Verdict now rides on theirs.";
      vouchNote = "";
      vouchStamped = true;
    } catch (e) {
      vouchErr = errLine(e);
    } finally {
      vouchBusy = false;
    }
  }

  interface Stamp {
    label: string; value: string; ink: string; tilt: number;
  }

  // One stamp per proven counter. Deterministic tilts, honest values —
  // an unproven field reads "—", it is never dressed up.
  const stamps = $derived.by((): Stamp[] => {
    if (!passport) return [];
    const p = passport;
    return [
      { label: "SEALED DEALS", value: String(p.deal_count ?? "—"),
        ink: pal("ffffff", 0.9), tilt: -6 },
      { label: "KEPT WORD", value: p.kept_word_pct != null ? `${p.kept_word_pct}%` : "—",
        ink: pal("7ec8a0", 0.85), tilt: 4 },
      { label: "VOUCHES GIVEN", value: String(p.vouches_given ?? "—"),
        ink: pal("94a3b8", 0.8), tilt: -3 },
      { label: "VOUCHES HELD", value: String(p.vouches_received ?? "—"),
        ink: pal("a882dc", 0.85), tilt: 7 },
      { label: "DISPUTES LOST", value: String(p.disputes_lost ?? "—"),
        ink: pal("dc6464", 0.8), tilt: -8 },
      { label: "ON THE LEDGER SINCE", value: fmtTs(p.created_at),
        ink: pal("94a3b8", 0.7), tilt: 5 },
    ];
  });
</script>

{#if loading}
  <div class="bz-empty">VERIFYING CREDENTIALS...</div>
{:else if err}
  <div class="bz-panel"><div class="bz-err">{err}</div>
    <button class="bz-btn ghost" data-nav onclick={() => go("/bazar")}>BACK TO THE SQUARE</button></div>
{:else if passport}
  <div class="cs-grid">
    <section class="bz-panel cs-main">
      <div class="cs-head">
        <VerdictBadge score={passport.verdict_score ?? null} label="VERDICT" size={110} />
        <div>
          <h2 class="bz-title" style="font-size:18px">{passport.display_name ?? "A HERALD"}</h2>
<p class="harmos-plain-sub" data-plain-subtitle="1">See this person's standing and completed trade history before trading.</p>

          <p class="bz-sub" style="margin-bottom:6px">{passport.trade_focus ?? "Trade focus unstated"}</p>
          <span class="bz-chip">HERALD {id.slice(0, 10)}…</span>
          {#if passport.trust}
            <div class="cs-trust"><TrustTags trust={passport.trust} /></div>
          {/if}
        </div>
      </div>
      {#if passport.bio}<p class="cs-bio">{passport.bio}</p>{/if}

      <!-- the consular stamps: each proven counter pressed in ink -->
      <div class="cs-stamps" role="list">
        {#each stamps as st, i (st.label)}
          <div class="cs-stamp" role="listitem"
               style="--i:{i}; --ink:{st.ink}; --tilt:{st.tilt}deg">
            <span class="cs-stamp-val">{st.value}</span>
            <span class="cs-stamp-label">{st.label}</span>
          </div>
        {/each}
      </div>

      <p class="cs-note">Masked by design — no phone, no name you did not choose to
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
        <label class="bz-label" for="cs-note">NOTE — OPTIONAL, PUBLIC</label>
        <textarea id="cs-note" class="bz-textarea" maxlength="280"
                  placeholder="Why do you stand behind this herald?"
                  bind:value={vouchNote}></textarea>
        <button class="bz-btn bz-mt" onclick={stakeVouch} disabled={vouchBusy || vouchStamped}>
          {vouchBusy ? "STAKING…" : vouchStamped ? "YOUR STAMP IS ON THE PAGE" : "STAKE MY VERDICT"}
        </button>
        {#if vouchStamped}
          <!-- your own stamp, pressed the moment the vow seals -->
          <div class="cs-vouchstamp" aria-hidden="true">
            <span class="cs-vouchstamp-in">VOUCHED</span>
          </div>
        {/if}
        {#if vouchMsg}<div class="bz-ok">{vouchMsg}</div>{/if}
        {#if vouchErr}<div class="bz-err">{vouchErr}</div>{/if}
      {/if}
    </section>
  </div>
{/if}


<p class="a11y-status" role="status" aria-live="polite">{#if err}err{/if}</p>
<style>
  .cs-grid { display: grid; grid-template-columns: 1.5fr 1fr; gap: 16px; }
  @media (max-width: 860px) { .cs-grid { grid-template-columns: 1fr; } }
  .cs-head { display: flex; gap: 18px; align-items: center; flex-wrap: wrap; }
  .cs-trust { margin-top: 8px; }
  .cs-bio { font-size: 12.5px; line-height: 1.7; color: var(--ink); margin: 14px 0 0; white-space: pre-wrap; }
  .cs-note { font-size: 10.5px; color: var(--dim); line-height: 1.6; margin: 16px 0 0; }

  /* ── consular stamps ─────────────────────────────────────────────── */
  .cs-stamps {
    display: flex; flex-wrap: wrap; gap: 14px; margin-top: 18px;
    padding: 6px 2px;
  }
  .cs-stamp { transform: rotate(var(--tilt)) scale(1); opacity: 0.9; 
    width: 108px; height: 108px; border-radius: 50%;
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    gap: 4px; text-align: center; padding: 12px;
    border: 2.5px solid var(--ink);
    outline: 1px solid var(--ink); outline-offset: -6px;
    color: var(--ink);
    transform: rotate(var(--tilt));
    opacity: 0.9;
    mix-blend-mode: screen;
    
    
  }
  .cs-stamp-val {
    font-family: var(--font-mono); font-size: 14px; font-weight: 700;
    letter-spacing: 0.5px; line-height: 1.1;
  }
  .cs-stamp-label {
    font-size: 6.5px; letter-spacing: 1.6px; font-weight: 600;
    line-height: 1.4;
  }

  /* ── your vouch stamp ────────────────────────────────────────────── */
  .cs-vouchstamp { transform: rotate(var(--tilt)) scale(1); opacity: 0.9; 
    margin-top: 14px; display: grid; place-items: center;
    width: 120px; height: 120px; border-radius: 50%;
    border: 3px double rgb(var(--pal-ffffff) / 0.85);
    color: var(--bz-gold-ink);
    transform: rotate(-9deg);
    
  }
  .cs-vouchstamp-in {
    font-size: 10px; letter-spacing: 3px; font-weight: 700;
    border-top: 1px solid rgb(var(--pal-ffffff) / 0.6);
    border-bottom: 1px solid rgb(var(--pal-ffffff) / 0.6);
    padding: 4px 2px;
  }

  @media (prefers-reduced-motion: reduce) {
  }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  button:hover:not(:disabled) { filter: brightness(1.09); }
  button:active:not(:disabled) { filter: brightness(.96); }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  textarea:focus-visible { outline: 2px solid var(--acc, #00e5ff); outline-offset: 1px; }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); clip-path: inset(50%); white-space: nowrap; }
</style>
