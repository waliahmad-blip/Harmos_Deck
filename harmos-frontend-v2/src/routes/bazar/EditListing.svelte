<script lang="ts">
  import ProvChip from "../../components/ProvChip.svelte";
  // ═════════════════════════════════════════════════════════════════════
  // EditListing → THE AMENDMENT SLIP (screen 2.4A · #/bazar/sell/:id)
  // ─────────────────────────────────────────────────────────────────────
  // Seller-only edit, re-hung as the market's amendment practice: you
  // never rewrite the original notice — you clip an amendment slip onto
  // it. The fields below ARE the slip, clipped under the manifest line.
  //
  //   · THE VERSION DIAL — a brass dial top-right that CLICKS +1 the
  //     moment a save seals (one notch, silk-spring, then still).
  //   · THE FILED SLIPS — previous versions fan out behind the notice
  //     like slips in a folder: one edge per past version (capped at 5
  //     visible edges, then a "+N earlier" count — honest, not faked).
  //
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
  let dialTick = $state(0);   // bumps on every seal — the dial clicks once

  const sealed = $derived(status === "reserved");
  // OBSERVER SEAM (phase 20): no token renders the page behind the veil
  // instead of bouncing to the phone gate.
  const observer = !bzToken();

  // the filed slips: one visible edge per past version, capped at 5
  const filedSlips = $derived(Math.min(5, Math.max(0, version - 1)));
  const earlierSlips = $derived(Math.max(0, version - 1 - 5));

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
      dialTick += 1;   // the dial clicks to the new version
    } catch (e) {
      err = errLine(e);
    } finally {
      busy = false;
    }
  }
</script>

<section class="bz-panel am-panel">
  <div class="bz-spread">
    <div>
      <h2 class="bz-title">FILE AN AMENDMENT <ProvChip source={loading ? "sim" : err ? "mock" : "live"} /></h2>
<p class="harmos-plain-sub" data-plain-subtitle="1">Update price, photos, or availability anytime.</p>

      <p class="bz-sub">Every save re-seals the manifest — v{version} → v{version + 1}.
        Old versions stay provable in the listing history.</p>
    </div>
    <!-- THE VERSION DIAL — clicks one notch per seal -->
    {#key dialTick}
      <div class="am-dial" class:am-tick={dialTick > 0}
           title="Manifest version: climbs one notch per re-seal">
        <span class="am-dial-v">v{version}</span>
        <span class="am-dial-label">VERSION</span>
      </div>
    {/key}
  </div>

  {#if loading}
    <div class="bz-empty">LOADING LISTING...</div>
  {:else if observer}
    <ObserverVeil
      plane="EDIT THE LISTING"
      what="Every save re-seals the manifest — the version climbs, and old versions stay provable in the listing history. Owners edit; everyone else reads."
      sees={[
        "Your listing's current manifest, with its seal hash on top",
        "The edit form: title, description, price, category, type",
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

    <!-- THE NOTICE + ITS FILED SLIPS — past versions fan out behind -->
    <div class="am-stack">
      {#each Array(filedSlips) as _, i (i)}
        <div class="am-filed" style="--i:{i}" aria-hidden="true"></div>
      {/each}

      <div class="am-notice">
        {#if manifestHash}
          <p class="bz-hash am-seal-line">CURRENT MANIFEST SEAL · {shortHash(manifestHash, 16)}</p>
        {/if}
        {#if earlierSlips > 0}
          <p class="am-earlier">+{earlierSlips} EARLIER VERSION{earlierSlips === 1 ? "" : "S"} FILED — ALL PROVABLE</p>
        {/if}

        <!-- the amendment slip: clipped to the notice by one brass clip -->
        <div class="am-slip">
          <span class="am-clip" aria-hidden="true"></span>
          <fieldset class="am-fields" disabled={sealed || busy}>
            <label class="bz-label" for="el-title">AMENDED TITLE</label>
            <input id="el-title" class="bz-input" maxlength="120" bind:value={title} />

            <label class="bz-label" for="el-desc">AMENDED DESCRIPTION</label>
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
        </div>
      </div>
    </div>

    <div class="bz-row bz-mt">
      <button class="bz-btn" onclick={save} disabled={sealed || busy}>
        {busy ? "PRESSING THE SEAL…" : "FILE THE AMENDMENT"}
      </button>
      <button class="bz-btn ghost" data-nav onclick={() => go(`/bazar/listing/${id}`)}>VIEW THE CARD</button>
    </div>
    {#if saved}<div class="bz-ok">RE-SEALED AS v{version} — the new manifest hash is on the ledger.</div>{/if}
    {#if err}<div class="bz-err">{err}</div>{/if}
  {/if}
</section>


<p class="a11y-status" role="status" aria-live="polite">{#if err}err{/if}</p>
<style>
  .am-panel { max-width: 700px; margin: 0 auto; }

  /* ── THE VERSION DIAL ─────────────────────────────────────────────── */
  .am-dial {
    width: 64px; height: 64px; flex: none;
    border-radius: 50%;
    border: 2px solid var(--bz-gold-line, rgb(var(--pal-ffffff) / 0.32));
    background:
      radial-gradient(circle at 34% 28%,
        var(--bz-gold-faint, rgb(var(--pal-ffffff) / 0.07)), transparent 60%),
      rgb(var(--pal-ffffff) / 0.02);
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    box-shadow: inset 0 2px 6px rgb(var(--pal-000000) / 0.5);
  }
  .am-dial.am-tick { transform: rotate(0deg);   }
  .am-dial-v { font-family: var(--font-mono); font-size: 16px; font-weight: 600; color: var(--bz-gold-ink, rgb(var(--pal-e8e8e8))); }
  .am-dial-label { font-size: 7px; letter-spacing: 1.8px; color: var(--dim); }

  /* ── THE FILED SLIPS — edges fanning out behind the notice ────────── */
  .am-stack { position: relative; margin-top: 8px; }
  .am-filed {
    position: absolute; inset: 0;
    border: 1px solid var(--line);
    border-radius: 6px;
    background: rgb(var(--pal-ffffff) / 0.012);
    transform: rotate(calc((var(--i) + 1) * -1.3deg)) translateY(calc((var(--i) + 1) * -3px));
    transform-origin: 50% 100%;
  }

  .am-notice {
    position: relative;
    border: 1px solid var(--line); border-radius: 6px;
    background: linear-gradient(180deg, rgb(var(--pal-ffffff) / 0.02), transparent 40%);
    padding: 14px 16px;
  }
  .am-seal-line { font-size: 10px; margin: 0 0 4px; }
  .am-earlier {
    margin: 2px 0 0; font-size: 8.5px; letter-spacing: 1.8px; color: var(--dim);
  }

  /* ── THE AMENDMENT SLIP — clipped under the manifest line ─────────── */
  .am-slip {
    position: relative; margin-top: 14px;
    border: 1px dashed var(--bz-gold-line, rgb(var(--pal-ffffff) / 0.32));
    border-radius: 4px;
    background: var(--bz-gold-ghost, rgb(var(--pal-ffffff) / 0.035));
    padding: 18px 16px 10px;
  }
  .am-clip {
    position: absolute; top: -9px; left: 26px;
    width: 12px; height: 20px;
    border: 2.5px solid var(--bz-gold, rgb(var(--pal-f5f5f5)));
    border-bottom: none;
    border-radius: 6px 6px 0 0;
    background: transparent;
    box-shadow: 0 1px 3px rgb(var(--pal-000000) / 0.5);
  }
  .am-fields { border: none; padding: 0; margin: 0; }
  .am-fields:disabled { opacity: 0.55; }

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

  input:focus-visible, textarea:focus-visible, select:focus-visible { outline: 2px solid var(--acc, #00e5ff); outline-offset: 1px; }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); clip-path: inset(50%); white-space: nowrap; }
</style>
