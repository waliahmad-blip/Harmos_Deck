<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // SellListing — post to the square (9/26 · #/bazar/sell)
  // The pilot publishes immediately (draft → active in one action) and
  // the manifest seals at create. Photos ride the presign seam: sign →
  // PUT bytes → reference the key — identical whether the signer points
  // at the dev byte store today or R2 on Key Day.
  //
  // Phase 17 detailing (founder pick: Live Shelf Preview + the full menu):
  //  10. live preview — every keystroke re-renders the buyer-facing card
  //  11. character counters on title + description
  //  12. photo content-hash reveal once the DropZone seals it
  //  13. prefers-reduced-motion honoured on every animation here
  //  14. POLISH WITH AI — paste raw marketplace text, the local model
  //      drafts, the seller reviews (the honest Groups-API replacement)
  //  15. FX reference line — static pilot table, labelled REFERENCE
  //  16. what-seals footer — the manifest contents, spelled out
  //  17. mobile sticky mini-preview while the form scrolls
  // ═════════════════════════════════════════════════════════════════════
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bzToken, errLine, fmtMoney, LISTING_CATEGORIES, LISTING_TYPES,
           PAYMENT_METHODS, FIAT_CURRENCIES, CRYPTO_CURRENCIES, FX_REF_USD,
           CATEGORY_GROUPS, CATEGORY_META, categoryLabel }
    from "../../lib/bazar.svelte";
  import type { ListingCategory } from "../../lib/bazar.svelte";
  import DropZone from "./w/DropZone.svelte";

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

  // detail 14 — polish flow state
  let polishRaw = $state("");
  let polishing = $state(false);
  let polishNote = $state("");       // the model's own name, shown honestly
  let polishOpen = $state(false);

  const valid = $derived(
    title.trim().length >= 4 && Number(price) > 0 && currency.trim().length >= 3);
  const methodList = $derived(Object.keys(methods).filter((m) => methods[m]));

  // detail 15 — REFERENCE-only USD approximation from the static pilot
  // table; crypto deliberately has no static rate (a fixed number for a
  // floating token would be a lie), so the line says so instead.
  const fxRef = $derived.by(() => {
    const p = Number(price);
    if (!(p > 0)) return "";
    const rate = FX_REF_USD[currency];
    if (!rate) return "NO STATIC REFERENCE FOR CRYPTO — the deal room agrees the live rate";
    return `≈ USD ${(p / rate).toLocaleString(undefined, { maximumFractionDigits: 2 })} · REFERENCE — STATIC PILOT RATES`;
  });

  async function onPhotoSealed(r: { file: File; sha256: string }): Promise<void> {
    const t = bzToken();
    if (!t) { go("/bazar/enter"); return; }
    uploading = true; err = "";
    try {
      const sign = await gateway.bazar.uploadSign(t, {
        filename: r.file.name, content_type: r.file.type || "application/octet-stream",
        byte_size: r.file.size, content_sha256: r.sha256,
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

  // detail 14 — the paste flow. The model proposes into the SAME fields the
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
    <h2 class="bz-title">POST A LISTING</h2>
    <p class="bz-sub">Post it and it's live — the pilot has no draft shelf. The
      manifest seals at publish; every later edit bumps the version and re-seals.</p>

    <!-- detail 14 — the Facebook-group paste flow -->
    <div class="sl-polish">
      <button class="sl-polish-head" data-nav onclick={() => (polishOpen = !polishOpen)}>
        <span>✦ POLISH WITH AI</span>
        <span class="sl-polish-sub">{polishOpen ? "HIDE" : "PASTE A RAW POST — THE MODEL DRAFTS, YOU REVIEW"}</span>
      </button>
      {#if polishOpen}
        <textarea class="bz-textarea" maxlength="8000" rows="4"
                  placeholder="Paste the raw marketplace post here — the model rewrites it into a clean draft. Nothing publishes from here."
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

    <label class="bz-label" for="sl-title">TITLE
      <span class="sl-count">{title.length}/120</span></label>
    <input id="sl-title" class="bz-input" maxlength="120"
           placeholder="ThinkPad X1 Carbon Gen 11 — mint, sealed box" bind:value={title} />

    <label class="bz-label" for="sl-desc">DESCRIPTION
      <span class="sl-count">{description.length}/4000</span></label>
    <textarea id="sl-desc" class="bz-textarea" maxlength="4000"
              placeholder="Condition, provenance, what's in the box, what the buyer inspects."
              bind:value={description}></textarea>

    <div class="bz-grid three">
      <div>
        <label class="bz-label" for="sl-price">PRICE</label>
        <input id="sl-price" class="bz-input" type="number" min="0" step="0.01" bind:value={price} />
      </div>
      <div>
        <label class="bz-label" for="sl-cur">CURRENCY</label>
        <select id="sl-cur" class="bz-select" bind:value={currency}>
          <optgroup label="FIAT — ISO 4217">
            {#each FIAT_CURRENCIES as c (c)}<option value={c}>{c}</option>{/each}
          </optgroup>
          <optgroup label="CRYPTO — TOKENS">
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

    <span class="bz-label">ACCEPTED PAYMENT METHODS</span>
    <div class="bz-row">
      {#each PAYMENT_METHODS as m (m)}
        <button class="bz-chip" class:enter={methods[m]} style="cursor:pointer"
                onclick={() => (methods[m] = !methods[m])}>
          {m.replace(/_/g, " ").toUpperCase()}
        </button>
      {/each}
    </div>

    <span class="bz-label">PHOTO — CONTENT-HASHED BEFORE IT MOVES</span>
    <DropZone hint="Drop a photo of the goods — the hash seals with the manifest"
              onsealed={onPhotoSealed} />
    {#if uploading}<p class="bz-dim" style="font-size:11px">UPLOADING THE BYTES…</p>{/if}
    {#if photoKey}
      <div class="bz-ok">PHOTO SEALED TO KEY <span class="bz-hash">{photoKey}</span></div>
      <!-- detail 12 — the hash, not just the key -->
      <div class="sl-photohash">SHA-256 <span class="bz-hash">{photoHash.slice(0, 12)}…</span>
        — this exact hash is what the manifest seals</div>
    {/if}

    <div class="bz-row bz-mt">
      <button class="bz-btn" onclick={publish} disabled={!valid || busy || uploading}>
        {busy ? "SEALING THE MANIFEST…" : "PUBLISH TO THE SQUARE"}
      </button>
      <button class="bz-btn ghost" data-nav onclick={() => go("/bazar")}>CANCEL</button>
    </div>
    {#if err}<div class="bz-err">{err}</div>{/if}

    <!-- detail 16 — what the seal actually covers -->
    <div class="sl-seals">
      SEALED AT PUBLISH: TITLE · DESCRIPTION · PRICE · CURRENCY · PHOTO HASHES · VERSION 1 —
      any later edit bumps the version and re-seals; the version a buyer engaged against stays provable.
    </div>
  </section>

  <!-- detail 10 — Live Shelf Preview: this is the buyer-facing card,
       rendered from the same state the form writes to -->
  <aside class="sl-preview">
    <div class="sl-preview-tag">SHELF PREVIEW — NOT ON THE SQUARE YET</div>
    <div class="sl-preview-card" class:ready={valid}>
      <div class="sq-card-top">
        <span class="sq-type">{listingType}</span>
        <span class="sq-cat">{categoryLabel(category)}</span>
      </div>
      <div class="sl-pv-title">{title.trim() || "Your title lands here"}</div>
      <div class="sl-pv-price">
        {Number(price) > 0 ? fmtMoney(Number(price), currency) : "— price —"}
      </div>
      <div class="sl-pv-meta">
        <span>{[city.trim(), country.trim()].filter(Boolean).join(", ") || "location"}</span>
        <span>·</span>
        <span>INSPECTION {inspectionHours || "—"}h</span>
        {#if shipsWorldwide}<span>·</span><span>SHIPS WORLDWIDE</span>{/if}
      </div>
      {#if methodList.length}
        <div class="sl-pv-rails">
          {#each methodList.slice(0, 4) as m (m)}
            <span class="sl-pv-rail">{m.replace(/_/g, " ")}</span>
          {/each}
          {#if methodList.length > 4}<span class="sl-pv-rail more">+{methodList.length - 4}</span>{/if}
        </div>
      {/if}
      <div class="sl-pv-seal">
        {#if photoHash}
          PHOTO {photoHash.slice(0, 12)}… · SEALS WITH THE MANIFEST
        {:else}
          MANIFEST SEALS ON PUBLISH
        {/if}
      </div>
      <div class="sl-pv-state">{valid ? "◆ READY TO SEAL" : "FILL TITLE + PRICE TO ARM THE SEAL"}</div>
    </div>
  </aside>
</div>

<!-- detail 17 — mobile: the preview follows the form as a sticky mini bar -->
<div class="sl-mini">
  <span class="sl-mini-title">{title.trim() || "NEW LISTING"}</span>
  <span class="sl-mini-price">
    {Number(price) > 0 ? fmtMoney(Number(price), currency) : "—"}
  </span>
</div>

<style>
  .sl-wrap {
    display: grid; grid-template-columns: minmax(0, 1fr) 320px;
    gap: 18px; align-items: start;
  }
  .sl-panel { max-width: 700px; }
  .sl-ship { display: flex; flex-direction: column; }
  .sl-check {
    display: flex; gap: 8px; align-items: center; font-size: 11px;
    color: var(--ink); letter-spacing: 1px; padding: 10px 0;
  }
  .sl-check input { accent-color: #f59e0b; }

  .sl-count { float: right; letter-spacing: 1px; color: var(--dim); }

  /* detail 14 — polish panel chrome */
  .sl-polish {
    border: 1px dashed rgba(74, 239, 247, 0.25); border-radius: 10px;
    padding: 10px 12px; margin-bottom: 6px;
  }
  .sl-polish-head {
    display: flex; justify-content: space-between; align-items: baseline;
    width: 100%; background: none; border: none; cursor: pointer;
    font-family: inherit; font-size: 10.5px; letter-spacing: 2px;
    color: rgba(74, 239, 247, 0.9); padding: 2px 0 8px;
  }
  .sl-polish-sub { font-size: 8.5px; color: var(--dim); letter-spacing: 1.4px; }
  .sl-aichip {
    margin-top: 8px; font-size: 8.5px; letter-spacing: 1.6px;
    color: var(--amber); border: 1px solid rgba(255, 176, 0, 0.35);
    border-radius: 4px; padding: 3px 8px; display: inline-block;
  }

  /* detail 15 — reference line */
  .sl-fx {
    margin-top: 6px; font-size: 9px; letter-spacing: 1.4px; color: var(--dim);
  }

  .sl-photohash { font-size: 9.5px; letter-spacing: 1px; color: var(--dim); margin-top: 6px; }

  .sl-seals {
    margin-top: 18px; padding-top: 12px; border-top: 1px solid var(--line);
    font-size: 8.5px; letter-spacing: 1.4px; color: var(--dim); line-height: 1.8;
  }

  /* detail 10 — the live shelf preview card (founder pick C) */
  .sl-cat-hint {
    margin-top: 5px; font-size: 9.5px; letter-spacing: 1px;
    color: var(--dim); opacity: 0.8;
  }
  .sl-preview { position: sticky; top: 14px; }
  .sl-preview-tag {
    font-size: 8.5px; letter-spacing: 2px; color: var(--dim); margin-bottom: 8px;
  }
  .sl-preview-card {
    position: relative; border-radius: 12px; padding: 16px;
    background: rgba(255, 255, 255, 0.02);
    display: flex; flex-direction: column; gap: 9px; overflow: hidden;
  }
  /* the conic shimmer border — a living edge while the listing is unsealed */
  .sl-preview-card::before {
    content: ""; position: absolute; inset: 0; border-radius: 12px; padding: 1px;
    background: conic-gradient(from var(--sa, 0deg),
      rgba(74, 239, 247, 0.55), rgba(255, 176, 0, 0.35),
      rgba(74, 239, 247, 0.10), rgba(74, 239, 247, 0.55));
    -webkit-mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
    mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
    -webkit-mask-composite: xor; mask-composite: exclude;
    animation: sl-spin 5s linear infinite;
    pointer-events: none;
  }
  .sl-preview-card.ready::before {
    background: conic-gradient(from var(--sa, 0deg),
      rgba(255, 176, 0, 0.75), rgba(74, 239, 247, 0.4),
      rgba(255, 176, 0, 0.75));
  }
  @property --sa { syntax: "<angle>"; initial-value: 0deg; inherits: false; }
  @keyframes sl-spin { to { --sa: 360deg; } }

  .sl-pv-title { font-size: 14px; font-weight: 500; line-height: 1.4; min-height: 2.6em; }
  .sl-pv-price { font-size: 17px; color: #f5c66b; font-weight: 600; }
  .sl-pv-meta {
    display: flex; flex-wrap: wrap; gap: 6px;
    font-size: 9px; letter-spacing: 1.2px; color: var(--dim); text-transform: uppercase;
  }
  .sl-pv-rails { display: flex; flex-wrap: wrap; gap: 5px; }
  .sl-pv-rail {
    font-size: 8px; letter-spacing: 1px; text-transform: uppercase;
    color: var(--dim); background: rgba(255, 255, 255, 0.04);
    border-radius: 4px; padding: 2px 6px;
  }
  .sl-pv-rail.more { color: rgba(245, 158, 11, 0.8); }
  .sl-pv-seal {
    font-size: 8.5px; letter-spacing: 1.4px; color: rgba(74, 239, 247, 0.7);
  }
  .sl-pv-state { font-size: 9px; letter-spacing: 2px; color: var(--amber); }
  .sl-preview-card:not(.ready) .sl-pv-state { color: var(--dim); }

  /* detail 17 — mobile mini bar (hidden on desktop). Fixed, not sticky:
     the bazar shell's overflow ancestors break sticky's scroll context. */
  .sl-mini {
    display: none; position: fixed; left: 12px; right: 12px; bottom: 10px;
    z-index: 40; padding: 10px 14px; border-radius: 10px;
    border: 1px solid rgba(74, 239, 247, 0.25);
    background: rgba(5, 7, 11, 0.92);
    justify-content: space-between; align-items: baseline; gap: 10px;
    backdrop-filter: blur(6px);
  }
  .sl-mini-title {
    font-size: 11px; color: var(--ink); overflow: hidden;
    text-overflow: ellipsis; white-space: nowrap; max-width: 60%;
  }
  .sl-mini-price { font-size: 12px; color: #f5c66b; font-weight: 600; }

  @media (max-width: 900px) {
    .sl-wrap { grid-template-columns: minmax(0, 1fr); }
    .sl-preview { display: none; }   /* the fixed mini carries mobile */
    .sl-mini { display: flex; }
    .sl-panel { max-width: none; margin-bottom: 64px; }  /* room for the bar */
  }

  /* detail 13 — motion is garnish, never information */
  @media (prefers-reduced-motion: reduce) {
    .sl-preview-card::before { animation: none; }
  }
</style>
