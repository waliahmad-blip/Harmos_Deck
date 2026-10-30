<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // ListingCard → THE HANGING TAG (screen 2.2B · #/bazar/listing/:id)
  // ─────────────────────────────────────────────────────────────────────
  // The public listing as an oversized price tag hung from a brass
  // eyelet: it swings in on a silk-spring and settles dead still, the
  // way a real tag does.
  //
  //   · FRONT — what the seller wants you to see: type, category,
  //     title, price, description, the plain facts.
  //   · THE FLIP — tap the tag and it turns on its string (rotateY):
  //     the back is the NOTARY'S SIDE — manifest seal, full version
  //     lineage, listed date, status. The receipt is literally on the
  //     back of the price tag.
  //
  //   The deal-room door rides BESIDE the tag, never on a flipping
  //   face — a call to action should never be on the far side of a
  //   gesture. Masked seller panel keeps its own column.
  //   No display case, no velvet — the case vocabulary is retired.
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
    // flipping is a tag gesture; buttons nested in a face must not flip it
    const t = e.target as HTMLElement | null;
    if (t && t.closest("button, a, input, select, textarea")) return;
    flipped = !flipped;
  }
</script>

{#if loading}
  <div class="bz-empty">LIFTING THE TAG…</div>
{:else if err}
  <div class="bz-panel"><div class="bz-err">{err}</div>
    <button class="bz-btn ghost" data-nav onclick={() => go("/bazar")}>BACK TO THE WALL</button>
  </div>
{:else}
  <div class="ht-grid">
    <div class="ht-left">
      <!-- THE TAG — swings in from the eyelet, flips on its string -->
      <div class="ht-string" aria-hidden="true"></div>
      <div class="ht-stage" style="perspective: 900px">
        <div class="ht-tag" class:ht-flipped={flipped}
             role="button" tabindex="0" aria-pressed={flipped}
             aria-label="Listing tag — activate to flip to the sealed side"
             onclick={flip}
             onkeydown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); flipped = !flipped; } }}>

          <!-- FRONT — the seller's face -->
          <div class="ht-face ht-front">
            <span class="ht-eyelet" aria-hidden="true"></span>
            <div class="bz-spread">
              <span class="bz-state-chip" style="color:var(--harmos)">{(listing.listing_type ?? "physical").toUpperCase()}</span>
              <span class="bz-dim" style="font-size:10px">{categoryLabel(listing.category ?? "other")}</span>
            </div>
            <h2 class="bz-title bz-mt" style="font-size:20px">{listing.title}</h2>
            <div class="ht-price">{fmtMoney(listing.price, listing.currency)}</div>
            {#if listing.description}
              <p class="ht-desc">{listing.description}</p>
            {/if}
            <dl class="bz-mt">
              <div class="bz-kv"><dt>LOCATION</dt><dd>{[listing.city, listing.country].filter(Boolean).join(", ") || "—"}</dd></div>
              <div class="bz-kv"><dt>SHIPS WORLDWIDE</dt><dd>{listing.ships_worldwide ? "YES" : "NO"}</dd></div>
              <div class="bz-kv"><dt>INSPECTION WINDOW</dt><dd>{listing.inspection_hours ?? "—"} hours</dd></div>
            </dl>
            <div class="ht-fliphint">TAP THE TAG — THE SEAL IS ON THE BACK</div>
          </div>

          <!-- BACK — the notary's side: the receipt -->
          <div class="ht-face ht-back">
            <span class="ht-eyelet" aria-hidden="true"></span>
            <div class="ht-back-head">THE SEALED SIDE</div>
            <dl class="bz-mt">
              <div class="bz-kv"><dt>MANIFEST VERSION</dt><dd>v{listing.version ?? 1}</dd></div>
              {#if listing.manifest_hash}
                <div class="bz-kv"><dt>MANIFEST SEAL</dt><dd class="bz-hash">{shortHash(listing.manifest_hash, 14)}</dd></div>
              {/if}
              <div class="bz-kv"><dt>LISTED</dt><dd>{fmtTs(listing.created_at)}</dd></div>
              {#if listing.status}
                <div class="bz-kv"><dt>STATUS</dt><dd>{String(listing.status).toUpperCase()}</dd></div>
              {/if}
            </dl>
            <p class="ht-note">If this tag ever changes, the version you saw
              stays provable — the wall keeps every impression.</p>
            <div class="ht-fliphint">TAP AGAIN — BACK TO THE FRONT</div>
          </div>
        </div>
      </div>

      <!-- the deal-room door — beside the tag, never on a flipping face -->
      <div class="bz-row bz-mt">
        {#if authed}
          <button class="bz-btn" onclick={openRoom} disabled={opening}>
            {opening ? "OPENING THE ROOM…" : "OPEN A DEAL ROOM"}
          </button>
        {:else}
          <button class="bz-btn" data-nav onclick={() => go("/bazar/enter")}>ENTER TO DEAL</button>
        {/if}
        <button class="bz-btn ghost" data-nav onclick={() => go("/bazar")}>BACK TO THE WALL</button>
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
          <div class="bz-kv"><dt>SEALED DEALS</dt><dd>{seller.deal_count ?? "—"}</dd></div>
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

<style>
  .ht-grid { display: grid; grid-template-columns: 1.6fr 1fr; gap: 16px; }
  @media (max-width: 860px) { .ht-grid { grid-template-columns: 1fr; } }

  /* ── the string + eyelet ──────────────────────────────────────────── */
  .ht-string {
    width: 2px; height: 26px; margin: 0 auto -2px;
    background: linear-gradient(180deg,
      transparent, var(--bz-gold-line, rgba(240, 180, 41, 0.32)) 40%,
      var(--bz-gold-line-hi, rgba(240, 180, 41, 0.55)));
  }

  .ht-tag {
    position: relative;
    transform-style: preserve-3d;
    transform-origin: 50% 0%;
    cursor: pointer;
    /* the swing-in: hung and settling, one overshoot, then dead still */
    animation: ht-swing var(--silk-3) var(--silk-spring) both;
    transition: transform var(--silk-3) var(--silk-in-out);
  }
  .ht-tag.ht-flipped { transform: rotateY(180deg); animation: none; }
  @keyframes ht-swing {
    0% { transform: rotate(4.5deg); }
    55% { transform: rotate(-2.2deg); }
    80% { transform: rotate(0.8deg); }
    100% { transform: rotate(0deg); }
  }

  /* ── the tag faces — punched corner + eyelet hole, not a rectangle ── */
  .ht-face {
    backface-visibility: hidden;
    -webkit-backface-visibility: hidden;
    border: 1px solid var(--bz-gold-line, rgba(240, 180, 41, 0.32));
    border-radius: 10px;
    clip-path: polygon(0 0, 100% 0, 100% 100%, 12% 100%, 0 88%);
    background:
      linear-gradient(180deg, rgba(255, 255, 255, 0.03), rgba(255, 255, 255, 0.008)),
      linear-gradient(180deg, var(--bz-gold-ghost, rgba(240, 180, 41, 0.035)), transparent 30%);
    padding: 26px 22px 20px;
    min-height: 380px;
    box-shadow: var(--bz-shadow-2, 0 6px 28px rgba(0, 0, 0, 0.45));
    position: relative;
  }
  .ht-back {
    position: absolute; inset: 0;
    transform: rotateY(180deg);
    background:
      linear-gradient(180deg, rgba(240, 180, 41, 0.05), transparent 40%),
      #0a0d12;
  }
  .ht-eyelet {
    position: absolute; top: 9px; left: 50%; margin-left: -7px;
    width: 14px; height: 14px; border-radius: 50%;
    border: 3px solid var(--bz-gold, #f0b429);
    background: var(--bg, #020406);
    box-shadow: inset 0 1px 2px rgba(0, 0, 0, 0.8),
                0 0 6px var(--bz-gold-glow, rgba(240, 180, 41, 0.16));
  }

  .ht-price { font-size: 28px; font-weight: 600; color: var(--bz-gold-ink, #f5c66b); margin: 8px 0 4px; }
  .ht-desc { font-size: 13px; line-height: 1.7; color: var(--ink); white-space: pre-wrap; }
  .ht-note { font-size: 10.5px; color: var(--dim); line-height: 1.6; margin: 12px 0 0; }

  .ht-back-head {
    font-size: 10px; letter-spacing: 2.6px; font-weight: 600;
    color: var(--bz-gold-ink, #f5c66b); margin-top: 8px;
  }

  .ht-fliphint {
    margin-top: 16px; text-align: center;
    font-size: 8.5px; letter-spacing: 2.2px; color: var(--dim);
    border-top: 1px dashed rgba(255, 255, 255, 0.07); padding-top: 10px;
  }

  .ht-seller-core { display: flex; gap: 16px; align-items: center; margin-top: 14px; flex-wrap: wrap; }
  .ht-trust { margin-top: 12px; }

  @media (prefers-reduced-motion: reduce) {
    .ht-tag { animation: none; transition: none; }
  }
</style>
