<script lang="ts">
  import ProvChip from "../../components/ProvChip.svelte";
  // ═════════════════════════════════════════════════════════════════════
  // SellListing → RAISING THE STALL (screen 2.3A · #/bazar/sell · batch 2)
  // ─────────────────────────────────────────────────────────────────────
  // Posting a listing as raising a market stall: every form section
  // arrives as a sliding crate, and the side preview ASSEMBLES A STALL
  // as you complete fields - the canopy when the title lands, the
  // signboard when the category is chosen, the counter when the price
  // holds. The shutter stays down until the card is valid; publishing
  // rolls the shutter up and the stall opens onto the square.
  //
  // Phase 17 detailing kept in full:
  //  10. live preview - now the assembling stall, same state
  //  11. character counters on title + description
  //  12. photo content-hash reveal once the Notary Press seals it
  //  13. prefers-reduced-motion honoured on every animation here
  //  14. POLISH WITH AI - paste raw marketplace text, the local model
  //      drafts, the seller reviews (the honest Groups-API replacement)
  //  15. FX reference line - static pilot table, labelled REFERENCE
  //  16. what-seals footer - the manifest contents, spelled out
  //  17. mobile sticky mini-preview while the form scrolls
  //
  // The conic shimmer border is retired (banned motif) - readiness is
  // now told by the stall itself: pieces stand or they don't.
  // ═════════════════════════════════════════════════════════════════════
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bzToken, errLine, fmtMoney, LISTING_CATEGORIES, LISTING_TYPES,
           PAYMENT_METHODS, FIAT_CURRENCIES, CRYPTO_CURRENCIES, FX_REF_USD,
           CATEGORY_GROUPS, CATEGORY_META, categoryLabel }
    from "../../lib/bazar.svelte";
  import type { ListingCategory } from "../../lib/bazar.svelte";
  import DropZone from "./w/DropZone.svelte";

  let copied = $state<string | null>(null);
  async function copy(hash: string) {
    try {
      await navigator.clipboard.writeText(hash);
      copied = hash;
      setTimeout(() => { if (copied === hash) copied = null; }, 1500);
    } catch { /* clipboard unavailable */ }
  }


  let title = $state("");
  let description = $state("");
  let price = $state("");
  let currency = $state("USD");
  let category = $state("other");
  let listingType = $state("physical");
  let country = $state("");
  let city = $state("");
  let shipsWorldwide = $state(false);
  let inspectionHours = $state("48");
  let methods = $state<Record<string, boolean>>({ bank_transfer: true });
  let photoKey = $state("");
  let photoHash = $state("");
  let uploading = $state(false);
  let busy = $state(false);
  let err = $state("");

  // detail 14 - polish flow state
  let polishRaw = $state("");
  let polishing = $state(false);
  let polishNote = $state("");       // the model's own name, shown honestly
  let polishOpen = $state(false);

  const valid = $derived(
    title.trim().length >= 4 && Number(price) > 0 && currency.trim().length >= 3);
  const methodList = $derived(Object.keys(methods).filter((m) => methods[m]));

  // THE STALL - which pieces stand, derived from the same state:
  const stall = $derived({
    canopy: title.trim().length >= 4,              // the roof goes up on a real title
    signboard: category !== "other",               // the sign is painted on a chosen aisle
    counter: Number(price) > 0,                    // the counter is set when priced
    rails: methodList.length > 0,                  // the payment rail is hung
    stocked: !!photoHash,                          // goods on the counter (photo sealed)
  });

  // detail 15 - REFERENCE-only USD approximation from the static pilot
  // table; crypto deliberately has no static rate (a fixed number for a
  // floating token would be a lie), so the line says so instead.
  const fxRef = $derived.by(() => {
    const p = Number(price);
    if (!(p > 0)) return "";
    const rate = FX_REF_USD[currency];
    if (!rate) return "NO STATIC REFERENCE FOR CRYPTO: the deal room agrees the live rate";
    return `≈ USD ${(p / rate).toLocaleString(undefined, { maximumFractionDigits: 2 })} · REFERENCE - STATIC PILOT RATES`;
  });

  async function onPhotoSealed(r: { file: File; sha256: string }): Promise<void> {
    const t = bzToken();
    if (!t) { go("/bazar/enter"); return; }
    uploading = true; err = "";
    try {
      const sign = await gateway.bazar.uploadSign(t, {
        filename: r.file.name, content_type: r.file.type || "application/octet-stream",
        byte_size: r.file.size, content_sha256: r.sha256, // legacy wire name; value is 128-hex SHA-512
      });
      await gateway.bazar.uploadPut(sign.upload_url, sign.headers ?? {}, r.file);
      photoKey = sign.key ?? sign.r2_key ?? "";
      photoHash = r.sha256;
    } catch (e) {
      err = errLine(e);
    } finally {
      uploading = false;
    }
  }

  // detail 14 - the paste flow. The model proposes into the SAME fields the
  // seller was already editing; nothing is published by this path, ever.
  async function polish(): Promise<void> {
    const t = bzToken();
    if (!t) { go("/bazar/enter"); return; }
    if (polishRaw.trim().length < 4) { err = "PASTE THE LISTING TEXT FIRST"; return; }
    polishing = true; err = "";
    try {
      const res = await gateway.bazar.listingPolish(t, { raw_text: polishRaw.trim() });
      if (res.title) title = String(res.title).slice(0, 120);
      if (res.description) description = String(res.description).slice(0, 4000);
      if (res.category && (LISTING_CATEGORIES as readonly string[]).includes(res.category))
        category = res.category;
      if (res.listing_type && (LISTING_TYPES as readonly string[]).includes(res.listing_type))
        listingType = res.listing_type;
      polishNote = res.model ? String(res.model) : "local model";
    } catch (e) {
      err = errLine(e);
    } finally {
      polishing = false;
    }
  }

  async function publish(): Promise<void> {
    const t = bzToken();
    if (!t) { go("/bazar/enter"); return; }
    busy = true; err = "";
    try {
      const res = await gateway.bazar.listingCreate(t, {
        title: title.trim(),
        description: description.trim() || undefined,
        price: Number(price),
        currency: currency.trim().toUpperCase(),
        category,
        listing_type: listingType,
        country: country.trim() || undefined,
        city: city.trim() || undefined,
        ships_worldwide: shipsWorldwide,
        inspection_hours: Number(inspectionHours) || undefined,
        accepted_methods: methodList,
        photo_keys: photoKey ? [photoKey] : undefined,
      });
      go(`/bazar/listing/${res.listing_id}`);
    } catch (e) {
      err = errLine(e);
    } finally {
      busy = false;
    }
  }
</script>

<div class="sl-wrap">
  <section class="bz-panel sl-panel">
    <h2 class="bz-title">RAISE YOUR STALL <ProvChip source={err ? "mock" : undefined} /></h2>
<p class="harmos-plain-sub" data-plain-subtitle="1">Share photos, set a price, and reach buyers in Notary.</p>

    <p class="bz-sub">Post it and it's live - the pilot has no draft shelf. The
      manifest seals at publish; every later edit bumps the version and re-seals.</p>

    <!-- crate 0 · the polish chute -->
    <div class="sl-crate" style="--i:0">
      <div class="sl-polish">
        <button class="sl-polish-head" data-nav onclick={() => (polishOpen = !polishOpen)}>
          <span>✦ POLISH WITH AI</span>
          <span class="sl-polish-sub">{polishOpen ? "HIDE" : "PASTE A RAW POST - THE MODEL DRAFTS, YOU REVIEW"}</span>
        </button>
        {#if polishOpen}
          <textarea class="bz-textarea" maxlength="8000" rows="4"
                    placeholder="Paste the raw marketplace post here: the model rewrites it into a clean draft. Nothing publishes from here."
                    bind:value={polishRaw}></textarea>
          <div class="bz-row" style="margin-top:8px">
            <button class="bz-btn ghost" onclick={polish}
                    disabled={polishing || polishRaw.trim().length < 4}>
              {polishing ? "DRAFTING…" : "DRAFT MY LISTING"}
            </button>
          </div>
        {/if}
        {#if polishNote}
          <div class="sl-aichip">AI-ASSISTED DRAFT · {polishNote} · REVIEW BEFORE PUBLISH</div>
        {/if}
      </div>
    </div>

    <!-- crate 1 · the words -->
    <div class="sl-crate" style="--i:1">
      <label class="bz-label" for="sl-title">TITLE
        <span class="sl-count">{title.length}/120</span></label>
      <input id="sl-title" class="bz-input" maxlength="120"
             placeholder="ThinkPad X1 Carbon Gen 11: mint, sealed box" bind:value={title} />

      <label class="bz-label" for="sl-desc">DESCRIPTION
        <span class="sl-count">{description.length}/4000</span></label>
      <textarea id="sl-desc" class="bz-textarea" maxlength="4000"
                placeholder="Condition, provenance, what's in the box, what the buyer inspects."
                bind:value={description}></textarea>
    </div>

    <!-- crate 2 · the price -->
    <div class="sl-crate" style="--i:2">
      <div class="bz-grid three">
        <div>
          <label class="bz-label" for="sl-price">PRICE</label>
          <input id="sl-price" class="bz-input" type="number" min="0" step="0.01" bind:value={price} />
        </div>
        <div>
          <label class="bz-label" for="sl-cur">CURRENCY</label>
          <select id="sl-cur" class="bz-select" bind:value={currency}>
            <optgroup label="FIAT - ISO 4217">
              {#each FIAT_CURRENCIES as c (c)}<option value={c}>{c}</option>{/each}
            </optgroup>
            <optgroup label="CRYPTO - TOKENS">
              {#each CRYPTO_CURRENCIES as c (c)}<option value={c}>{c}</option>{/each}
            </optgroup>
          </select>
        </div>
        <div>
          <label class="bz-label" for="sl-insp">INSPECTION HOURS</label>
          <input id="sl-insp" class="bz-input" type="number" min="0" bind:value={inspectionHours} />
        </div>
      </div>
      {#if fxRef}<div class="sl-fx">{fxRef}</div>{/if}
    </div>

    <!-- crate 3 · the aisle -->
    <div class="sl-crate" style="--i:3">
      <div class="bz-grid three">
        <div>
          <label class="bz-label" for="sl-cat">CATEGORY</label>
          <select id="sl-cat" class="bz-select" bind:value={category}>
            {#each CATEGORY_GROUPS as g (g.id)}
              <optgroup label={g.label}>
                {#each g.slugs as c (c)}<option value={c}>{CATEGORY_META[c].label}</option>{/each}
              </optgroup>
            {/each}
          </select>
          <div class="sl-cat-hint">{CATEGORY_META[category as ListingCategory]?.hint ?? ""}</div>
        </div>
        <div>
          <label class="bz-label" for="sl-type">TYPE</label>
          <select id="sl-type" class="bz-select" bind:value={listingType}>
            {#each LISTING_TYPES as t (t)}<option value={t}>{t.toUpperCase()}</option>{/each}
          </select>
        </div>
        <div class="sl-ship">
          <span class="bz-label">SHIPPING</span>
          <label class="sl-check">
            <input type="checkbox" bind:checked={shipsWorldwide} /> SHIPS WORLDWIDE
          </label>
        </div>
      </div>
    </div>

    <!-- crate 4 · the ground -->
    <div class="sl-crate" style="--i:4">
      <div class="bz-grid two">
        <div>
          <label class="bz-label" for="sl-country">COUNTRY</label>
          <input id="sl-country" class="bz-input" maxlength="56"
                 placeholder="Pakistan or PK" bind:value={country} />
        </div>
        <div>
          <label class="bz-label" for="sl-city">CITY</label>
          <input id="sl-city" class="bz-input" maxlength="56" placeholder="Lahore" bind:value={city} />
        </div>
      </div>
    </div>

    <!-- crate 5 · the rails -->
    <div class="sl-crate" style="--i:5">
      <span class="bz-label">ACCEPTED PAYMENT METHODS</span>
      <div class="bz-row">
        {#each PAYMENT_METHODS as m (m)}
          <button class="bz-chip" class:enter={methods[m]} style="cursor:pointer"
                  onclick={() => (methods[m] = !methods[m])}>
            {m.replace(/_/g, " ").toUpperCase()}
          </button>
        {/each}
      </div>
    </div>

    <!-- crate 6 · the goods -->
    <div class="sl-crate" style="--i:6">
      <span class="bz-label">PHOTO - CONTENT-HASHED BEFORE IT MOVES</span>
      <DropZone hint="Lay a photo of the goods on the press: the hash seals with the manifest"
                onsealed={onPhotoSealed} />
      {#if uploading}<p class="bz-dim" style="font-size:11px">UPLOADING THE BYTES…</p>{/if}
      {#if photoKey}
        <div class="bz-ok">PHOTO SEALED TO KEY <span class="bz-hash">{photoKey}</span></div>
        <div class="sl-photohash">File Fingerprint (SHA-512): <span class="bz-hash" title={photoHash}>{photoHash.slice(0, 12)}…</span> <button type="button" class="tr-copy" onclick={() => copy(photoHash)} aria-label="Copy photo hash">{copied === (photoHash) ? "COPIED" : "COPY"}</button>
          - this exact hash is what the manifest seals</div>
      {/if}
    </div>

    <div class="bz-row bz-mt">
      <button class="bz-btn" onclick={publish} disabled={!valid || busy || uploading}>
        {busy ? "ROLLING THE SHUTTER UP…" : "OPEN THE STALL"}
      </button>
      <button class="bz-btn ghost" data-nav onclick={() => go("/bazar")}>CANCEL</button>
    </div>
    {#if err}<div class="bz-err">{err}</div>{/if}

    <!-- detail 16 - what the seal actually covers -->
    <div class="sl-seals">
      SEALED AT PUBLISH: TITLE · DESCRIPTION · PRICE · CURRENCY · PHOTO HASHES · VERSION 1 -
      any later edit bumps the version and re-seals; the version a buyer engaged against stays provable.
    </div>
  </section>

  <!-- THE STALL - assembles piece by piece from the same state -->
  <aside class="sl-stallcol">
    <div class="sl-stall-tag">YOUR STALL - RISES AS YOU COMPLETE</div>
    <div class="sl-stall" class:open={busy}>
      <!-- canopy: up when the title holds -->
      <div class="sl-canopy" class:up={stall.canopy} aria-hidden="true">
        <div class="sl-canopy-cloth"></div>
        <div class="sl-canopy-valance"></div>
      </div>
      <!-- signboard: painted when an aisle is chosen -->
      <div class="sl-signboard" class:up={stall.signboard}>
        {stall.signboard ? categoryLabel(category) : "- UNPAINTED SIGN -"}
      </div>
      <!-- the stall body -->
      <div class="sl-body">
        <div class="sl-pv-title">{title.trim() || "Your title hangs here"}</div>
        <div class="sl-pv-price">
          {Number(price) > 0 ? fmtMoney(Number(price), currency) : "- price -"}
        </div>
        <div class="sl-pv-meta">
          <span>{[city.trim(), country.trim()].filter(Boolean).join(", ") || "location"}</span>
          <span>·</span>
          <span>INSPECTION {inspectionHours || "-"}h</span>
          {#if shipsWorldwide}<span>·</span><span>SHIPS WORLDWIDE</span>{/if}
        </div>
        {#if methodList.length}
          <div class="sl-pv-rails" class:up={stall.rails}>
            {#each methodList.slice(0, 4) as m (m)}
              <span class="sl-pv-rail">{m.replace(/_/g, " ")}</span>
            {/each}
            {#if methodList.length > 4}<span class="sl-pv-rail more">+{methodList.length - 4}</span>{/if}
          </div>
        {/if}
        {#if stall.stocked}
          <div class="sl-pv-seal" title={photoHash}>GOODS ON THE COUNTER · PHOTO {photoHash.slice(0, 12)}…</div>
        {/if}
        <!-- the shutter - down until the card is valid; rolls up on publish -->
        <div class="sl-shutter" class:up={valid || busy} aria-hidden="true"></div>
      </div>
      <!-- counter: set when the price holds -->
      <div class="sl-counter" class:up={stall.counter} aria-hidden="true"></div>
      <div class="sl-pv-state">{busy ? "THE SHUTTER RISES - SEALING…" : valid ? "◆ STALL READY - SHUTTER ARMED" : "FILL TITLE + PRICE TO RAISE THE STALL"}</div>
    </div>
  </aside>
</div>

<!-- detail 17 - mobile: the mini bar follows the form -->
<div class="sl-mini">
  <span class="sl-mini-title">{title.trim() || "NEW LISTING"}</span>
  <span class="sl-mini-price">
    {Number(price) > 0 ? fmtMoney(Number(price), currency) : "-"}
  </span>
</div>


<p class="a11y-status" role="status" aria-live="polite">{#if err}err{/if}</p>
<style>
  .sl-wrap {
    display: grid; grid-template-columns: minmax(0, 1fr) 320px;
    gap: 18px; align-items: start;
  }
  .sl-panel { width: 100%; }
  .sl-ship { display: flex; flex-direction: column; }
  .sl-check {
    display: flex; gap: 8px; align-items: center; font-size: 11px;
    color: var(--ink); letter-spacing: 1px; padding: 10px 0;
  }
  .sl-check input { accent-color: var(--bz-gold, rgb(var(--pal-f5f5f5))); }

  .sl-count { float: right; letter-spacing: 1px; color: var(--dim); }

  /* ── THE CRATES - form sections slide in on the stagger beat ─────── */
  .sl-crate { opacity: 1; transform: translateX(0); 
    
    
  }

  /* detail 14 - polish panel chrome */
  .sl-polish {
    border: 1px dashed var(--bz-gold-line, rgb(var(--pal-ffffff) / 0.32)); border-radius: 10px;
    padding: 10px 12px; margin-bottom: 6px;
  }
  .sl-polish-head {
    display: flex; justify-content: space-between; align-items: baseline;
    width: 100%; background: none; border: none; cursor: pointer;
    font-family: inherit; font-size: 10.5px; letter-spacing: 2px;
    color: var(--bz-gold-ink, rgb(var(--pal-e8e8e8))); padding: 2px 0 8px;
  }
  .sl-polish-sub { font-size: 8.5px; color: var(--dim); letter-spacing: 1.4px; }
  .sl-aichip {
    margin-top: 8px; font-size: 8.5px; letter-spacing: 1.6px;
    color: var(--amber); border: 1px solid rgb(var(--pal-e5e5e5) / 0.35);
    border-radius: 4px; padding: 3px 8px; display: inline-block;
  }

  /* detail 15 - reference line */
  .sl-fx {
    margin-top: 6px; font-size: 9px; letter-spacing: 1.4px; color: var(--dim);
  }

  .sl-photohash { font-size: 9.5px; letter-spacing: 1px; color: var(--dim); margin-top: 6px; }

  .sl-seals {
    margin-top: 18px; padding-top: 12px; border-top: 1px solid var(--line);
    font-size: 8.5px; letter-spacing: 1.4px; color: var(--dim); line-height: 1.8;
  }
  .sl-cat-hint {
    margin-top: 5px; font-size: 9.5px; letter-spacing: 1px;
    color: var(--dim); opacity: 0.8;
  }

  /* ── THE STALL ────────────────────────────────────────────────────── */
  .sl-stallcol { position: sticky; top: 14px; }
  .sl-stall-tag {
    font-size: 8.5px; letter-spacing: 2px; color: var(--dim); margin-bottom: 8px;
  }
  .sl-stall {
    position: relative; border: 1px solid var(--line); border-radius: 8px 8px 4px 4px;
    background: rgb(var(--pal-ffffff) / 0.02);
    padding: 0 16px 16px; overflow: hidden;
    display: flex; flex-direction: column; gap: 9px;
  }

  /* the canopy - slides down into place from above */
  .sl-canopy {
    margin: 0 -16px;
    transform: translateY(-100%);
    transition: transform var(--silk-3) var(--silk-out);
  }
  .sl-canopy.up { transform: translateY(0); }
  .sl-canopy-cloth {
    height: 16px;
    background: linear-gradient(180deg, var(--bz-gold-lo, rgb(var(--pal-6b6b6b))), var(--bz-gold, rgb(var(--pal-f5f5f5))));
  }
  .sl-canopy-valance {
    height: 8px;
    background: repeating-linear-gradient(90deg,
      var(--bz-gold, rgb(var(--pal-f5f5f5))) 0 12px, var(--bz-gold-lo, rgb(var(--pal-6b6b6b))) 12px 24px);
    clip-path: polygon(0 0, 100% 0, 100% 40%, 95.8% 100%, 91.6% 40%, 87.4% 100%, 83.2% 40%, 79% 100%, 74.8% 40%, 70.6% 100%, 66.4% 40%, 62.2% 100%, 58% 40%, 53.8% 100%, 49.6% 40%, 45.4% 100%, 41.2% 40%, 37% 100%, 32.8% 40%, 28.6% 100%, 24.4% 40%, 20.2% 100%, 16% 40%, 11.8% 100%, 7.6% 40%, 3.4% 100%, 0 40%);
  }

  /* the signboard - swings up under the canopy */
  .sl-signboard {
    align-self: center;
    font-size: 9px; letter-spacing: 2px; font-weight: 600;
    color: var(--bz-gold-ink, rgb(var(--pal-e8e8e8)));
    border: 1px solid var(--bz-gold-line, rgb(var(--pal-ffffff) / 0.32));
    border-radius: 3px; padding: 5px 14px; margin-top: 10px;
    opacity: 0.35;
    transform: rotateX(60deg); transform-origin: top center;
    transition: transform var(--silk-2) var(--silk-spring), opacity var(--silk-2) var(--silk-out);
  }
  .sl-signboard.up { opacity: 1; transform: rotateX(0deg); }

  .sl-body { position: relative; display: flex; flex-direction: column; gap: 9px; }
  .sl-pv-title { font-size: 14px; font-weight: 500; line-height: 1.4; min-height: 2.6em; }
  .sl-pv-price { font-size: 17px; color: var(--bz-gold-ink, rgb(var(--pal-e8e8e8))); font-weight: 600; }
  .sl-pv-meta {
    display: flex; flex-wrap: wrap; gap: 6px;
    font-size: 9px; letter-spacing: 1.2px; color: var(--dim); text-transform: uppercase;
  }
  .sl-pv-rails { display: flex; flex-wrap: wrap; gap: 5px; }
  .sl-pv-rail {
    font-size: 8px; letter-spacing: 1px; text-transform: uppercase;
    color: var(--dim); background: rgb(var(--pal-ffffff) / 0.04);
    border-radius: 4px; padding: 2px 6px;
  }
  .sl-pv-rail.more { color: var(--bz-gold-ink, rgb(var(--pal-e8e8e8))); }
  .sl-pv-seal {
    font-size: 8.5px; letter-spacing: 1.4px; color: var(--bz-gold-ink, rgb(var(--pal-e8e8e8)));
  }

  /* the shutter - pleated slats that roll up when the stall opens */
  .sl-shutter {
    position: absolute; inset: -4px -6px;
    background: repeating-linear-gradient(180deg,
      rgb(var(--pal-0c0a06) / 0.94) 0 10px, rgb(var(--pal-18130a) / 0.94) 10px 12px);
    border: 1px solid var(--line);
    transform: translateY(0);
    transform-origin: top center;
    transition: transform var(--silk-3) var(--silk-in-out);
    pointer-events: none;
  }
  .sl-shutter.up { transform: translateY(-104%); }

  /* the counter - rises from the bottom edge when priced */
  .sl-counter {
    height: 10px; margin: 2px -16px -16px;
    background: linear-gradient(180deg, var(--bz-gold-lo, rgb(var(--pal-6b6b6b))), rgb(var(--pal-4a3405)));
    transform: translateY(110%);
    transition: transform var(--silk-3) var(--silk-out);
  }
  .sl-counter.up { transform: translateY(0); }

  .sl-pv-state { font-size: 9px; letter-spacing: 2px; color: var(--bz-gold-ink, rgb(var(--pal-e8e8e8))); }
  .sl-stall:not(.open) .sl-pv-state { color: var(--dim); }
  .sl-stall .sl-pv-state { margin-top: 4px; }

  /* detail 17 - mobile mini bar (hidden on desktop). Fixed, not sticky:
     the bazar shell's overflow ancestors break sticky's scroll context. */
  .sl-mini {
    display: none; position: fixed; left: 12px; right: 12px; bottom: 10px;
    z-index: 40; padding: 10px 14px; border-radius: 10px;
    border: 1px solid var(--bz-gold-line, rgb(var(--pal-ffffff) / 0.32));
    background: rgb(var(--pal-05070b) / 0.92);
    justify-content: space-between; align-items: baseline; gap: 10px;
    backdrop-filter: blur(6px);
  }
  .sl-mini-title {
    font-size: 11px; color: var(--ink); overflow: hidden;
    text-overflow: ellipsis; white-space: nowrap; max-width: 60%;
  }
  .sl-mini-price { font-size: 12px; color: var(--bz-gold-ink, rgb(var(--pal-e8e8e8))); font-weight: 600; }

  @media (max-width: 900px) {
    .sl-wrap { grid-template-columns: minmax(0, 1fr); }
    .sl-stallcol { display: none; }   /* the fixed mini carries mobile */
    .sl-mini { display: flex; }
    .sl-panel { max-width: none; margin-bottom: 64px; }  /* room for the bar */
  }

  /* detail 13 - motion is garnish, never information */
  @media (prefers-reduced-motion: reduce) {
    .sl-canopy, .sl-signboard, .sl-shutter, .sl-counter { transition: none; }
  }
  .tr-copy { font: inherit; font-size: 10px; background: none; border: 1px solid var(--line); color: var(--ink-dim); border-radius: 3px; padding: 0 6px; cursor: pointer; }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  button:hover:not(:disabled) { filter: brightness(1.09); }
  button:active:not(:disabled) { filter: brightness(.96); }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  input:focus-visible, textarea:focus-visible, select:focus-visible { outline: 2px solid var(--acc, #00e5ff); outline-offset: 1px; }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); clip-path: inset(50%); white-space: nowrap; }
</style>
