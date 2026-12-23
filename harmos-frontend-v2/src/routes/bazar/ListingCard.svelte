<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // ListingCard → THE QUOTE SHEET (screen 2.2C · #/bazar/listing/:id)
  // ─────────────────────────────────────────────────────────────────────
  // The public listing as an exchange quote sheet — a punched ticket
  // that flips on its perforation:
  //
  //   · FRONT — the quote: type, category, title, the big mono price,
  //     description, the plain facts.
  //   · THE FLIP — tap the sheet and it turns (rotateY): the back is
  //     the TAPE — manifest seal, full version lineage, listed date,
  //     status. The receipt is literally on the back of the quote.
  //
  //   The deal-room door rides BESIDE the sheet, never on a flipping
  //   face — a call to action should never be on the far side of a
  //   gesture. Masked seller panel keeps its own column.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bz, fmtMoney, fmtTs, shortHash, errLine, categoryLabel } from "../../lib/bazar.svelte";
  import VerdictBadge from "./w/VerdictBadge.svelte";
  import TrustTags from "./w/TrustTags.svelte";

  let { id }: { id: string } = $props();

  let card = $state<Record<string, any> | null>(null);
  let err = $state("");
  let loading = $state(true);
  let opening = $state(false);
  let openErr = $state("");
  let flipped = $state(false);

  const authed = $derived(!!bz.session?.token);
  const listing = $derived(card?.listing ?? card ?? {});
  const seller = $derived(card?.seller ?? {});

  onMount(async () => {
    try {
      card = await gateway.bazar.listingCard(id);
    } catch (e) {
      err = errLine(e);
    } finally {
      loading = false;
    }
  });

  async function openRoom(): Promise<void> {
    if (!bz.session?.token) { go("/bazar/enter"); return; }
    opening = true; openErr = "";
    try {
      const res = await gateway.bazar.dealOpen(bz.session.token, { listing_id: id });
      const dealId = res.deal?.deal_id ?? res.deal_id;
      go(`/bazar/deal/${dealId}`);
    } catch (e) {
      openErr = errLine(e);
    } finally {
      opening = false;
    }
  }

  function flip(e: MouseEvent | KeyboardEvent): void {
    // flipping is a sheet gesture; buttons nested in a face must not flip it
    const t = e.target as HTMLElement | null;
    if (t && t.closest("button, a, input, select, textarea")) return;
    flipped = !flipped;
  }
</script>

{#if loading}
  <div class="bz-empty">PULLING THE QUOTE…</div>
{:else if err}
  <div class="bz-panel"><div class="bz-err">{err}</div>
    <button class="bz-btn ghost" data-nav onclick={() => go("/bazar")}>BACK TO THE BOARD</button>
  </div>
{:else}
  <div class="ht-grid">
    <div class="ht-left">
      <!-- THE QUOTE SHEET — rises onto the board, flips on its edge -->
      <div class="ht-stage" style="perspective: 900px">
        <div class="ht-tag" class:ht-flipped={flipped}
             role="button" tabindex="0" aria-pressed={flipped}
             aria-label="Quote sheet: activate to flip to the sealed side"
             onclick={flip}
             onkeydown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); flipped = !flipped; } }}>

          <!-- FRONT — the seller's quote -->
          <div class="ht-face ht-front">
            <span class="ht-perf" aria-hidden="true"></span>
            <div class="bz-spread">
              <span class="bz-state-chip" style="color:var(--seal)">{(listing.listing_type ?? "physical").toUpperCase()}</span>
              <span class="bz-dim" style="font-size:10px">{categoryLabel(listing.category ?? "other")}</span>
            </div>
            <h2 class="bz-title bz-mt" style="font-size:20px">{listing.title}</h2>
<p class="harmos-plain-sub harmos-plain-sub--compact" data-plain-subtitle="1">Price, seller standing, and verification tags at a glance.</p>

            <div class="ht-price">{fmtMoney(listing.price, listing.currency)}</div>
            {#if listing.description}
              <p class="ht-desc">{listing.description}</p>
            {/if}
            <dl class="bz-mt">
              <div class="bz-kv"><dt>LOCATION</dt><dd>{[listing.city, listing.country].filter(Boolean).join(", ") || "—"}</dd></div>
              <div class="bz-kv"><dt>SHIPS WORLDWIDE</dt><dd>{listing.ships_worldwide ? "YES" : "NO"}</dd></div>
              <div class="bz-kv"><dt>INSPECTION WINDOW</dt><dd>{listing.inspection_hours ?? "—"} hours</dd></div>
            </dl>
            <div class="ht-fliphint">TAP THE SHEET — THE SEAL IS ON THE BACK</div>
          </div>

          <!-- BACK — the tape: the receipt -->
          <div class="ht-face ht-back">
            <span class="ht-perf" aria-hidden="true"></span>
            <div class="ht-back-head">THE SEALED SIDE</div>
            <dl class="bz-mt">
              <div class="bz-kv"><dt>MANIFEST VERSION</dt><dd>v{listing.version ?? 1}</dd></div>
              {#if listing.manifest_hash}
                <div class="bz-kv"><dt>MANIFEST SEAL</dt><dd class="bz-hash" title={listing.manifest_hash}>{shortHash(listing.manifest_hash, 14)}</dd></div>
              {/if}
              <div class="bz-kv"><dt>LISTED</dt><dd>{fmtTs(listing.created_at)}</dd></div>
              {#if listing.status}
                <div class="bz-kv"><dt>STATUS</dt><dd>{String(listing.status).toUpperCase()}</dd></div>
              {/if}
            </dl>
            <p class="ht-note">If this quote ever changes, the version you saw
              stays provable — the board keeps every impression.</p>
            <div class="ht-fliphint">TAP AGAIN — BACK TO THE FRONT</div>
          </div>
        </div>
      </div>

      <!-- the deal-room door — beside the sheet, never on a flipping face -->
      <div class="bz-row bz-mt">
        {#if authed}
          <button class="bz-btn" onclick={openRoom} disabled={opening}>
            {opening ? "OPENING THE ROOM…" : "OPEN A DEAL ROOM"}
          </button>
        {:else}
          <button class="bz-btn" data-nav onclick={() => go("/bazar/enter")}>ENTER TO DEAL</button>
        {/if}
        <button class="bz-btn ghost" data-nav onclick={() => go("/bazar")}>BACK TO THE BOARD</button>
      </div>
      {#if openErr}<div class="bz-err">{openErr}</div>{/if}
      <p class="ht-note">Opening a room reserves the listing — one room at a time,
        first come first served. Your free-seal quota is consumed here.</p>
    </div>

    <section class="bz-panel ht-seller">
      <h3 class="bz-title" style="font-size:12px">THE SELLER — MASKED, PROVEN</h3>
      <div class="ht-seller-core">
        <VerdictBadge score={seller.verdict_score ?? null} label="VERDICT" size={92} />
        <dl style="flex:1; min-width:140px">
          <div class="bz-kv"><dt>DEALS RECORDED</dt><dd>{seller.deal_count ?? "—"}</dd></div>
          <div class="bz-kv"><dt>KEPT WORD</dt><dd>{seller.kept_word_pct != null ? `${seller.kept_word_pct}%` : "—"}</dd></div>
          <div class="bz-kv"><dt>VOUCHES HELD</dt><dd>{seller.vouch_count ?? "—"}</dd></div>
        </dl>
      </div>
      {#if seller.trust}
        <div class="ht-trust"><TrustTags trust={seller.trust} /></div>
      {/if}
      {#if seller.herald_id}
        <button class="bz-btn ghost bz-mt" data-nav onclick={() => go(`/bazar/herald/${seller.herald_id}`)}>
          VIEW THE FULL PASSPORT
        </button>
      {/if}
      <p class="ht-note">Identity stays masked until a deal seals — the ledger is
        what you are trusting, and it is public.</p>
    </section>
  </div>
{/if}


<p class="a11y-status" role="status" aria-live="polite">{#if err}err{/if}</p>
<style>
  .ht-grid { display: grid; grid-template-columns: 1.6fr 1fr; gap: 16px; }
  @media (max-width: 860px) { .ht-grid { grid-template-columns: 1fr; } }

  .ht-tag {
    position: relative;
    transform-style: preserve-3d;
    cursor: pointer;
    /* the quote lands on the board: one rise, dead still */
    animation: ht-rise var(--silk-3) var(--silk-out) both;
    transition: transform var(--silk-3) var(--silk-in-out);
  }
  .ht-tag.ht-flipped { transform: rotateY(180deg); animation: none; }
  @keyframes ht-rise {
    0% { opacity: 0; transform: translateY(12px); }
    100% { opacity: 1; transform: translateY(0); }
  }

  /* ── the sheet faces — ticket corner cut + perforation strip ─────── */
  .ht-face {
    backface-visibility: hidden;
    -webkit-backface-visibility: hidden;
    border: 1px solid var(--bz-gold-line, rgb(var(--pal-2e2e2e)));
    border-radius: 4px;
    clip-path: polygon(0 0, 100% 0, 100% 100%, 12% 100%, 0 88%);
    background:
      linear-gradient(180deg, rgb(var(--pal-ffffff) / 0.03), rgb(var(--pal-ffffff) / 0.008));
    padding: 26px 22px 20px;
    min-height: 380px;
    box-shadow: var(--bz-shadow-2, 0 10px 40px rgb(var(--pal-000000) / 0.6));
    position: relative;
  }
  .ht-back {
    position: absolute; inset: 0;
    transform: rotateY(180deg);
    background:
      linear-gradient(180deg, rgb(var(--pal-ffffff) / 0.04), transparent 40%),
      rgb(var(--pal-050505));
  }
  /* the perforation — a dashed tear line across the top of the sheet */
  .ht-perf {
    position: absolute; top: 12px; left: 18px; right: 18px; height: 0;
    border-top: 1px dashed var(--bz-gold-line-hi, rgb(var(--pal-525252)));
    opacity: 0.7;
  }

  .ht-price {
    font-family: var(--font-mono);
    font-size: 30px; font-weight: 600; letter-spacing: 0.5px;
    color: var(--bz-gold-ink, rgb(var(--pal-e8e8e8))); margin: 10px 0 4px;
    font-variant-numeric: tabular-nums;
  }
  .ht-desc { font-size: 13px; line-height: 1.7; color: var(--ink); white-space: pre-wrap; }
  .ht-note { font-size: 10.5px; color: var(--dim); line-height: 1.6; margin: 12px 0 0; }

  .ht-back-head {
    font-size: 10px; letter-spacing: 2.6px; font-weight: 600;
    color: var(--bz-gold-ink, rgb(var(--pal-e8e8e8))); margin-top: 8px;
    font-family: var(--font-mono);
  }

  .ht-fliphint {
    margin-top: 16px; text-align: center;
    font-size: 8.5px; letter-spacing: 2.2px; color: var(--dim);
    border-top: 1px dashed rgb(var(--pal-ffffff) / 0.07); padding-top: 10px;
    font-family: var(--font-mono);
  }

  .ht-seller-core { display: flex; gap: 16px; align-items: center; margin-top: 14px; flex-wrap: wrap; }
  .ht-trust { margin-top: 12px; }

  @media (prefers-reduced-motion: reduce) {
    .ht-tag { animation: none; transition: none; }
  }

  /* reduced-motion guard */
  @media (prefers-reduced-motion: reduce) {
    .ht-tag.ht-flipped { animation: none; }
  }

  button:focus-visible, [role="button"]:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  button:hover:not(:disabled) { filter: brightness(1.09); }
  button:active:not(:disabled) { filter: brightness(.96); }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); clip-path: inset(50%); white-space: nowrap; }
</style>
