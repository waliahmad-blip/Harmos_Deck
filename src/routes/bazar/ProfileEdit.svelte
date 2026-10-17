<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // ProfileEdit — cosmetic edits only (7/26 · #/bazar/me/edit)
  // Display name, trade focus, bio, currency, locale. Verdict, tier, and
  // counts are NOT settable here by design — they move only via sealed
  // events. The form says so on its face.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bzToken, errLine } from "../../lib/bazar.svelte";
  import ObserverVeil from "./ObserverVeil.svelte";

  let displayName = $state("");
  let tradeFocus = $state("");
  let bio = $state("");
  let currency = $state("");
  let locale = $state("");
  let busy = $state(false);
  let err = $state("");
  let saved = $state(false);
  let loading = $state(true);
  // OBSERVER SEAM (phase 20): no token renders the page behind the veil
  // instead of bouncing to the phone gate.
  const observer = !bzToken();

  onMount(async () => {
    const t = bzToken();
    if (!t) { loading = false; return; }  // observer: the veil stands in
    try {
      const me = await gateway.bazar.heraldMe(t);
      const h = me.herald ?? me;
      displayName = h.display_name ?? "";
      tradeFocus = h.trade_focus ?? "";
      bio = h.bio ?? "";
      currency = h.display_currency ?? "";
      locale = h.locale ?? "";
    } catch (e) {
      err = errLine(e);
    } finally {
      loading = false;
    }
  });

  async function save(): Promise<void> {
    const t = bzToken();
    if (!t) { go("/bazar/enter"); return; }
    busy = true; err = ""; saved = false;
    try {
      await gateway.bazar.heraldUpdate(t, {
        display_name: displayName.trim() || undefined,
        trade_focus: tradeFocus.trim() || undefined,
        bio: bio.trim() || undefined,
        display_currency: currency.trim() || undefined,
        locale: locale.trim() || undefined,
      });
      saved = true;
    } catch (e) {
      err = errLine(e);
    } finally {
      busy = false;
    }
  }
</script>

<section class="bz-panel pe-panel">
  <h2 class="bz-title">EDIT THE PASSPORT</h2>
  <p class="bz-sub">Cosmetics only. Your Verdict, tier, and sealed counts answer to
    the chain — not to this form.</p>

  {#if loading}
    <div class="bz-empty">LOADING…</div>
  {:else if observer}
    <ObserverVeil
      plane="EDIT THE PASSPORT"
      what="Cosmetics only — display name, trade focus, bio, currency, locale. Your Verdict, tier, and sealed counts answer to the chain, never to this form."
      sees={[
        "The five cosmetic fields, prefilled from your live passport",
        "Edits sealed and visible on your public passport immediately",
      ]} />
    <div class="bz-row bz-mt">
      <button class="bz-btn ghost" data-nav onclick={() => go("/bazar/me")}>BACK TO MY PASSPORT</button>
    </div>
  {:else}
    <label class="bz-label" for="pe-name">DISPLAY NAME — SHOWN ON YOUR PASSPORT</label>
    <input id="pe-name" class="bz-input" maxlength="60" bind:value={displayName} />

    <label class="bz-label" for="pe-focus">TRADE FOCUS — ONE LINE</label>
    <input id="pe-focus" class="bz-input" maxlength="90"
           placeholder="Refurbished laptops · Lahore" bind:value={tradeFocus} />

    <label class="bz-label" for="pe-bio">BIO — THE PUBLIC PARAGRAPH</label>
    <textarea id="pe-bio" class="bz-textarea" maxlength="560" bind:value={bio}></textarea>

    <div class="bz-grid two">
      <div>
        <label class="bz-label" for="pe-cur">DISPLAY CURRENCY</label>
        <input id="pe-cur" class="bz-input" maxlength="6" placeholder="USD" bind:value={currency} />
      </div>
      <div>
        <label class="bz-label" for="pe-loc">LOCALE</label>
        <input id="pe-loc" class="bz-input" maxlength="12" placeholder="en-PK" bind:value={locale} />
      </div>
    </div>

    <div class="bz-row bz-mt">
      <button class="bz-btn" onclick={save} disabled={busy}>{busy ? "SEALING…" : "SAVE THE EDITS"}</button>
      <button class="bz-btn ghost" data-nav onclick={() => go("/bazar/me")}>BACK TO MY PASSPORT</button>
    </div>
    {#if saved}<div class="bz-ok">SAVED — the passport shows the new face immediately.</div>{/if}
    {#if err}<div class="bz-err">{err}</div>{/if}
  {/if}
</section>

<style>
  .pe-panel { max-width: 620px; margin: 0 auto; }
</style>
