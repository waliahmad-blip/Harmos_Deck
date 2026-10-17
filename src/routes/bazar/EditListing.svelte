<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // EditListing — seller-only edit (10/26 · #/bazar/sell/:id)
  // Any content change bumps the version and re-seals the manifest hash —
  // a buyer who engaged against version 3 can prove what version 3 said.
  // A RESERVED listing refuses edits: content is sealed while a room is
  // open against it, and this page relays that refusal verbatim.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bzToken, errLine, shortHash, LISTING_TYPES, CATEGORY_GROUPS, CATEGORY_META }
    from "../../lib/bazar.svelte";
  import ObserverVeil from "./ObserverVeil.svelte";

  let { id }: { id: string } = $props();

  let title = $state("");
  let description = $state("");
  let price = $state("");
  let category = $state("other");
  let listingType = $state("physical");
  let version = $state(1);
  let manifestHash = $state("");
  let status = $state("");
  let busy = $state(false);
  let err = $state("");
  let saved = $state(false);
  let loading = $state(true);

  const sealed = $derived(status === "reserved");
  // OBSERVER SEAM (phase 20): no token renders the page behind the veil
  // instead of bouncing to the phone gate.
  const observer = !bzToken();

  onMount(async () => {
    const t = bzToken();
    if (!t) { loading = false; return; }  // observer: the veil stands in
    try {
      const res = await gateway.bazar.listingCard(id);
      const l = res.listing ?? res;
      title = l.title ?? "";
      description = l.description ?? "";
      price = l.price != null ? String(l.price) : "";
      category = l.category ?? "other";
      listingType = l.listing_type ?? "physical";
      version = l.version ?? 1;
      manifestHash = l.manifest_hash ?? "";
      status = String(l.status ?? "").toLowerCase();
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
      const res = await gateway.bazar.listingEdit(t, id, {
        title: title.trim() || undefined,
        description: description.trim() || undefined,
        price: price ? Number(price) : undefined,
        category,
        listing_type: listingType,
      });
      const l = res.listing ?? res;
      version = l.version ?? version + 1;
      manifestHash = l.manifest_hash ?? manifestHash;
      saved = true;
    } catch (e) {
      err = errLine(e);
    } finally {
      busy = false;
    }
  }
</script>

<section class="bz-panel el-panel">
  <div class="bz-spread">
    <div>
      <h2 class="bz-title">EDIT THE LISTING</h2>
      <p class="bz-sub">Every save re-seals the manifest — v{version} → v{version + 1}.
        Old versions stay provable forever.</p>
    </div>
    <span class="bz-state-chip" style="color:var(--amber)">v{version}</span>
  </div>

  {#if loading}
    <div class="bz-empty">READING THE MANIFEST…</div>
  {:else if observer}
    <ObserverVeil
      plane="EDIT THE LISTING"
      what="Every save re-seals the manifest — the version climbs, and old versions stay provable forever. Owners edit; the floor reads."
      sees={[
        "Your listing's current manifest, with its seal hash on top",
        "The edit form — title, description, price, category, type",
        "The honest lock when a deal room has the listing reserved",
      ]} />
    <div class="bz-row bz-mt">
      <button class="bz-btn ghost" data-nav onclick={() => go(`/bazar/listing/${id}`)}>VIEW THE CARD</button>
    </div>
  {:else}
    {#if sealed}
      <div class="bz-err">THIS LISTING IS RESERVED — a deal room is open against it,
        so the content is sealed until the room closes. That is the notary working
        as designed, not a bug.</div>
    {/if}
    {#if manifestHash}
      <p class="bz-hash" style="font-size:10px">CURRENT MANIFEST SEAL · {shortHash(manifestHash, 16)}</p>
    {/if}

    <fieldset class="el-fields" disabled={sealed || busy}>
      <label class="bz-label" for="el-title">TITLE</label>
      <input id="el-title" class="bz-input" maxlength="120" bind:value={title} />

      <label class="bz-label" for="el-desc">DESCRIPTION</label>
      <textarea id="el-desc" class="bz-textarea" maxlength="4000" bind:value={description}></textarea>

      <div class="bz-grid three">
        <div>
          <label class="bz-label" for="el-price">PRICE</label>
          <input id="el-price" class="bz-input" type="number" min="0" step="0.01" bind:value={price} />
        </div>
        <div>
          <label class="bz-label" for="el-cat">CATEGORY</label>
          <select id="el-cat" class="bz-select" bind:value={category}>
            {#each CATEGORY_GROUPS as g (g.id)}
              <optgroup label={g.label}>
                {#each g.slugs as c (c)}<option value={c}>{CATEGORY_META[c].label}</option>{/each}
              </optgroup>
            {/each}
          </select>
        </div>
        <div>
          <label class="bz-label" for="el-type">TYPE</label>
          <select id="el-type" class="bz-select" bind:value={listingType}>
            {#each LISTING_TYPES as t (t)}<option value={t}>{t.toUpperCase()}</option>{/each}
          </select>
        </div>
      </div>
    </fieldset>

    <div class="bz-row bz-mt">
      <button class="bz-btn" onclick={save} disabled={sealed || busy}>
        {busy ? "RE-SEALING…" : "SAVE & RE-SEAL"}
      </button>
      <button class="bz-btn ghost" data-nav onclick={() => go(`/bazar/listing/${id}`)}>VIEW THE CARD</button>
    </div>
    {#if saved}<div class="bz-ok">RE-SEALED AS v{version} — the new manifest hash is on the ledger.</div>{/if}
    {#if err}<div class="bz-err">{err}</div>{/if}
  {/if}
</section>

<style>
  .el-panel { max-width: 700px; margin: 0 auto; }
  .el-fields { border: none; padding: 0; margin: 0; }
  .el-fields:disabled { opacity: 0.55; }
</style>
