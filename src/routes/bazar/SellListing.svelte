<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // SellListing — post to the square (9/26 · #/bazar/sell)
  // The pilot publishes immediately (draft → active in one action) and
  // the manifest seals at create. Photos ride the presign seam: sign →
  // PUT bytes → reference the key — identical whether the signer points
  // at the dev byte store today or R2 on Key Day.
  // ═════════════════════════════════════════════════════════════════════
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bzToken, errLine, LISTING_CATEGORIES, LISTING_TYPES, PAYMENT_METHODS }
    from "../../lib/bazar.svelte";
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

  const valid = $derived(
    title.trim().length >= 4 && Number(price) > 0 && currency.trim().length >= 3);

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
        accepted_methods: Object.keys(methods).filter((m) => methods[m]),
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

<section class="bz-panel sl-panel">
  <h2 class="bz-title">POST A LISTING</h2>
  <p class="bz-sub">Post it and it's live — the pilot has no draft shelf. The
    manifest seals at publish; every later edit bumps the version and re-seals.</p>

  <label class="bz-label" for="sl-title">TITLE</label>
  <input id="sl-title" class="bz-input" maxlength="120"
         placeholder="ThinkPad X1 Carbon Gen 11 — mint, sealed box" bind:value={title} />

  <label class="bz-label" for="sl-desc">DESCRIPTION</label>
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
      <input id="sl-cur" class="bz-input" maxlength="6" bind:value={currency} />
    </div>
    <div>
      <label class="bz-label" for="sl-insp">INSPECTION HOURS</label>
      <input id="sl-insp" class="bz-input" type="number" min="0" bind:value={inspectionHours} />
    </div>
  </div>

  <div class="bz-grid three">
    <div>
      <label class="bz-label" for="sl-cat">CATEGORY</label>
      <select id="sl-cat" class="bz-select" bind:value={category}>
        {#each LISTING_CATEGORIES as c (c)}<option value={c}>{c.toUpperCase()}</option>{/each}
      </select>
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
      <input id="sl-country" class="bz-input" maxlength="56" placeholder="Pakistan" bind:value={country} />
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
        {m.replace("_", " ").toUpperCase()}
      </button>
    {/each}
  </div>

  <span class="bz-label">PHOTO — CONTENT-HASHED BEFORE IT MOVES</span>
  <DropZone hint="Drop a photo of the goods — the hash seals with the manifest"
            onsealed={onPhotoSealed} />
  {#if uploading}<p class="bz-dim" style="font-size:11px">UPLOADING THE BYTES…</p>{/if}
  {#if photoKey}<div class="bz-ok">PHOTO SEALED TO KEY <span class="bz-hash">{photoKey}</span></div>{/if}

  <div class="bz-row bz-mt">
    <button class="bz-btn" onclick={publish} disabled={!valid || busy || uploading}>
      {busy ? "SEALING THE MANIFEST…" : "PUBLISH TO THE SQUARE"}
    </button>
    <button class="bz-btn ghost" onclick={() => go("/bazar")}>CANCEL</button>
  </div>
  {#if err}<div class="bz-err">{err}</div>{/if}
</section>

<style>
  .sl-panel { max-width: 700px; margin: 0 auto; }
  .sl-ship { display: flex; flex-direction: column; }
  .sl-check {
    display: flex; gap: 8px; align-items: center; font-size: 11px;
    color: var(--ink); letter-spacing: 1px; padding: 10px 0;
  }
  .sl-check input { accent-color: #f59e0b; }
</style>
