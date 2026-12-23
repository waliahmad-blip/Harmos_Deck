<script lang="ts">
  import ProvChip from "../../components/ProvChip.svelte";
  // ═════════════════════════════════════════════════════════════════════
  // ProfileEdit — 5.3A "The Retouch Desk" (7/26 · #/bazar/me/edit)
  // Cosmetic edits only. The passport face lies on a retoucher's desk,
  // taped down at the corners; each field you touch gets a brush mark
  // beneath it, and the new face hangs on the drying line above, live.
  // Verdict, tier, and counts are NOT settable here by design — the form
  // says so on its face.
  // Motifs unique to this screen: corner tape strips, the drying-line
  // preview, per-field brush marks. No stamps (5.2A), no visa boxes
  // (5.1A), no paperclips (2.4A).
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
  // The loaded face, kept so a field can show its brush mark only when
  // it actually differs from what the chain already holds.
  let base = $state({ name: "", focus: "", bio: "", cur: "", loc: "" });
  // OBSERVER SEAM (phase 20): no token renders the page behind the veil
  // instead of bouncing to the phone gate.
  const observer = !bzToken();

  const dirtyName  = $derived(displayName.trim() !== base.name);
  const dirtyFocus = $derived(tradeFocus.trim() !== base.focus);
  const dirtyBio   = $derived(bio.trim() !== base.bio);
  const dirtyCur   = $derived(currency.trim() !== base.cur);
  const dirtyLoc   = $derived(locale.trim() !== base.loc);
  const anyDirty   = $derived(dirtyName || dirtyFocus || dirtyBio || dirtyCur || dirtyLoc);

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
      base = {
        name: displayName.trim(), focus: tradeFocus.trim(), bio: bio.trim(),
        cur: currency.trim(), loc: locale.trim(),
      };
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
      // The desk now rests on the new face — brush marks clear honestly.
      base = {
        name: displayName.trim(), focus: tradeFocus.trim(), bio: bio.trim(),
        cur: currency.trim(), loc: locale.trim(),
      };
    } catch (e) {
      err = errLine(e);
    } finally {
      busy = false;
    }
  }
</script>

<section class="bz-panel rt-panel">
  <span class="rt-tape rt-tape-tl" aria-hidden="true"></span>
  <span class="rt-tape rt-tape-tr" aria-hidden="true"></span>
  <span class="rt-tape rt-tape-bl" aria-hidden="true"></span>
  <span class="rt-tape rt-tape-br" aria-hidden="true"></span>

  <h2 class="bz-title">THE RETOUCH DESK <ProvChip source={loading ? "sim" : err ? "mock" : "live"} /></h2>
<p class="harmos-plain-sub" data-plain-subtitle="1">Keep your display name, contact info, and bio up to date.</p>

  <p class="bz-sub">Cosmetics only. Your Verdict, tier, and sealed counts answer to
    the chain — not to this form.</p>

  {#if loading}
    <div class="bz-empty">LOADING…</div>
  {:else if observer}
    <ObserverVeil
      plane="EDIT THE PASSPORT"
      what="Cosmetics only: display name, trade focus, bio, currency, locale. Your Verdict, tier, and sealed counts answer to the chain, never to this form."
      sees={[
        "The five cosmetic fields, prefilled from your live passport",
        "Edits sealed and visible on your public passport immediately",
      ]} />
    <div class="bz-row bz-mt">
      <button class="bz-btn ghost" data-nav onclick={() => go("/bazar/me")}>BACK TO MY PASSPORT</button>
    </div>
  {:else}
    <!-- the drying line: the new face, hanging live as you brush -->
    <div class="rt-line" aria-live="polite">
      <span class="rt-line-cord" aria-hidden="true"></span>
      <div class="rt-preview" class:rt-preview-dirty={anyDirty}>
        <span class="rt-preview-clip" aria-hidden="true"></span>
        <div class="rt-preview-name">{displayName.trim() || "UNNAMED HERALD"}</div>
        <div class="rt-preview-focus">{tradeFocus.trim() || "Trade focus unstated"}</div>
        {#if bio.trim()}<div class="rt-preview-bio">{bio.trim().slice(0, 120)}{bio.trim().length > 120 ? "…" : ""}</div>{/if}
        <div class="rt-preview-meta">
          {(currency.trim() || "—").toUpperCase()} · {(locale.trim() || "—")}
        </div>
        {#if anyDirty}<span class="rt-preview-tag">DRYING — UNSEALED</span>{/if}
      </div>
    </div>

    <div class="rt-field" class:rt-dirty={dirtyName}>
      <label class="bz-label" for="rt-name">DISPLAY NAME — SHOWN ON YOUR PASSPORT</label>
      <input id="rt-name" class="bz-input" maxlength="60" bind:value={displayName} />
      <span class="rt-brush" aria-hidden="true"></span>
    </div>

    <div class="rt-field" class:rt-dirty={dirtyFocus}>
      <label class="bz-label" for="rt-focus">TRADE FOCUS — ONE LINE</label>
      <input id="rt-focus" class="bz-input" maxlength="90"
             placeholder="Refurbished laptops · Lahore" bind:value={tradeFocus} />
      <span class="rt-brush" aria-hidden="true"></span>
    </div>

    <div class="rt-field" class:rt-dirty={dirtyBio}>
      <label class="bz-label" for="rt-bio">BIO — THE PUBLIC PARAGRAPH</label>
      <textarea id="rt-bio" class="bz-textarea" maxlength="560" bind:value={bio}></textarea>
      <span class="rt-brush" aria-hidden="true"></span>
    </div>

    <div class="bz-grid two">
      <div class="rt-field" class:rt-dirty={dirtyCur}>
        <label class="bz-label" for="rt-cur">DISPLAY CURRENCY</label>
        <input id="rt-cur" class="bz-input" maxlength="6" placeholder="USD" bind:value={currency} />
        <span class="rt-brush" aria-hidden="true"></span>
      </div>
      <div class="rt-field" class:rt-dirty={dirtyLoc}>
        <label class="bz-label" for="rt-loc">LOCALE</label>
        <input id="rt-loc" class="bz-input" maxlength="12" placeholder="en-PK" bind:value={locale} />
        <span class="rt-brush" aria-hidden="true"></span>
      </div>
    </div>

    <div class="bz-row bz-mt">
      <button class="bz-btn" onclick={save} disabled={busy || !anyDirty}>
        {busy ? "SEALING…" : anyDirty ? "SEAL THE RETOUCH" : "NOTHING RETOUCHED"}
      </button>
      <button class="bz-btn ghost" data-nav onclick={() => go("/bazar/me")}>BACK TO MY PASSPORT</button>
    </div>
    {#if saved}<div class="bz-ok">SAVED — the passport shows the new face immediately.</div>{/if}
    {#if err}<div class="bz-err">{err}</div>{/if}
  {/if}
</section>

<style>
  .rt-panel { position: relative; }

  /* ── corner tape: the face is taped to the desk ──────────────────── */
  .rt-tape {
    position: absolute; width: 54px; height: 16px;
    background: rgb(var(--pal-ffffff) / 0.14);
    border-left: 1px dashed rgb(var(--pal-ffffff) / 0.35);
    border-right: 1px dashed rgb(var(--pal-ffffff) / 0.35);
    pointer-events: none;
  }
  .rt-tape-tl { top: -7px; left: 18px; transform: rotate(-38deg); }
  .rt-tape-tr { top: -7px; right: 18px; transform: rotate(38deg); }
  .rt-tape-bl { bottom: -7px; left: 18px; transform: rotate(38deg); }
  .rt-tape-br { bottom: -7px; right: 18px; transform: rotate(-38deg); }

  /* ── the drying line ─────────────────────────────────────────────── */
  .rt-line { position: relative; margin: 14px 0 18px; padding-top: 10px; }
  .rt-line-cord {
    position: absolute; top: 0; left: 0; right: 0; height: 1px;
    background: var(--bz-gold-faint);
  }
  .rt-preview {
    position: relative; max-width: 320px; margin: 0 auto;
    border: 1px solid var(--line); border-radius: 6px;
    background: rgb(var(--pal-ffffff) / 0.02);
    padding: 16px 16px 12px; text-align: center;
    transform: rotate(-0.6deg);
    transition: border-color var(--silk-2) var(--silk-out),
                transform var(--silk-2) var(--silk-spring);
  }
  .rt-preview-dirty {
    border-color: var(--bz-gold-line);
    transform: rotate(-0.6deg) translateY(2px);
    
  }
  .rt-preview-clip {
    position: absolute; top: -8px; left: 50%; transform: translateX(-50%);
    width: 10px; height: 14px; border: 1.5px solid var(--bz-gold-line);
    border-radius: 3px; background: rgb(var(--pal-020406) / 0.8);
  }
  .rt-preview-name { font-family: var(--font-display); font-size: 15px; color: var(--bz-gold-ink); letter-spacing: 0.4px; }
  .rt-preview-focus { font-size: 10px; color: var(--ink); margin-top: 4px; letter-spacing: 0.6px; }
  .rt-preview-bio { font-size: 10px; color: var(--dim); line-height: 1.55; margin-top: 8px; }
  .rt-preview-meta { font-family: var(--font-mono); font-size: 8.5px; color: var(--dim); letter-spacing: 1.4px; margin-top: 10px; }
  .rt-preview-tag {
    display: inline-block; margin-top: 8px; font-size: 7.5px;
    letter-spacing: 2px; color: var(--bz-gold-hi); font-weight: 600;
    border-top: 1px solid var(--bz-gold-faint); padding-top: 6px;
  }

  /* ── brush marks under touched fields ────────────────────────────── */
  .rt-field { position: relative; }
  .rt-brush {
    position: absolute; left: 2px; right: 2px; bottom: -2px; height: 4px;
    background: linear-gradient(90deg, transparent, var(--bz-gold) 18%, var(--bz-gold-hi) 55%, transparent 96%);
    border-radius: 3px;
    opacity: 0; transform: scaleX(0.2); transform-origin: left center;
    transition: opacity var(--silk-2) var(--silk-out), transform var(--silk-3) var(--silk-out);
    pointer-events: none;
  }
  .rt-dirty .rt-brush { opacity: 0.85; transform: scaleX(1); }

  @media (prefers-reduced-motion: reduce) {
    .rt-preview, .rt-brush { transition: none; }
  }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  button:hover:not(:disabled) { filter: brightness(1.09); }
  button:active:not(:disabled) { filter: brightness(.96); }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  input:focus-visible, textarea:focus-visible { outline: 2px solid var(--acc, #00e5ff); outline-offset: 1px; }
</style>
