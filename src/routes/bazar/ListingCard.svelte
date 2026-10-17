<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // ListingCard — the public card a shared link lands on (3/26)
  // #/bazar/listing/:id — listing + masked seller, version + manifest
  // seal shown honestly, OPEN DEAL ROOM for the authed, ENTER door for
  // everyone else. View count moves on the server for non-owners.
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
</script>

{#if loading}
  <div class="bz-empty">OPENING THE CARD…</div>
{:else if err}
  <div class="bz-panel"><div class="bz-err">{err}</div>
    <button class="bz-btn ghost" data-nav onclick={() => go("/bazar")}>BACK TO THE SQUARE</button>
  </div>
{:else}
  <div class="lc-grid">
    <section class="bz-panel">
      <div class="bz-spread">
        <span class="bz-state-chip" style="color:var(--harmos)">{(listing.listing_type ?? "physical").toUpperCase()}</span>
        <span class="bz-dim" style="font-size:10px">{categoryLabel(listing.category ?? "other")}</span>
      </div>
      <h2 class="bz-title bz-mt" style="font-size:20px">{listing.title}</h2>
      <div class="lc-price">{fmtMoney(listing.price, listing.currency)}</div>
      {#if listing.description}
        <p class="lc-desc">{listing.description}</p>
      {/if}
      <dl class="bz-mt">
        <div class="bz-kv"><dt>LOCATION</dt><dd>{[listing.city, listing.country].filter(Boolean).join(", ") || "—"}</dd></div>
        <div class="bz-kv"><dt>SHIPS WORLDWIDE</dt><dd>{listing.ships_worldwide ? "YES" : "NO"}</dd></div>
        <div class="bz-kv"><dt>INSPECTION WINDOW</dt><dd>{listing.inspection_hours ?? "—"} hours</dd></div>
        <div class="bz-kv"><dt>LISTED</dt><dd>{fmtTs(listing.created_at)}</dd></div>
        <div class="bz-kv"><dt>MANIFEST VERSION</dt><dd>v{listing.version ?? 1}</dd></div>
        {#if listing.manifest_hash}
          <div class="bz-kv"><dt>MANIFEST SEAL</dt><dd class="bz-hash">{shortHash(listing.manifest_hash, 14)}</dd></div>
        {/if}
        {#if listing.status}
          <div class="bz-kv"><dt>STATUS</dt><dd>{String(listing.status).toUpperCase()}</dd></div>
        {/if}
      </dl>
      <div class="bz-row bz-mt">
        {#if authed}
          <button class="bz-btn" onclick={openRoom} disabled={opening}>
            {opening ? "OPENING THE ROOM…" : "OPEN A DEAL ROOM"}
          </button>
        {:else}
          <button class="bz-btn" data-nav onclick={() => go("/bazar/enter")}>ENTER TO DEAL</button>
        {/if}
        <button class="bz-btn ghost" data-nav onclick={() => go("/bazar")}>BACK TO THE SQUARE</button>
      </div>
      {#if openErr}<div class="bz-err">{openErr}</div>{/if}
      <p class="lc-note">Opening a room reserves the listing — one room at a time,
        first come first served. Your free-seal quota is consumed here.</p>
    </section>

    <section class="bz-panel lc-seller">
      <h3 class="bz-title" style="font-size:12px">THE SELLER — MASKED, PROVEN</h3>
      <div class="lc-seller-core">
        <VerdictBadge score={seller.verdict_score ?? null} label="VERDICT" size={92} />
        <dl style="flex:1; min-width:140px">
          <div class="bz-kv"><dt>SEALED DEALS</dt><dd>{seller.deal_count ?? "—"}</dd></div>
          <div class="bz-kv"><dt>KEPT WORD</dt><dd>{seller.kept_word_pct != null ? `${seller.kept_word_pct}%` : "—"}</dd></div>
          <div class="bz-kv"><dt>VOUCHES HELD</dt><dd>{seller.vouch_count ?? "—"}</dd></div>
        </dl>
      </div>
      {#if seller.trust}
        <!-- phase 22 — the trust chips: what the ledger says about THIS
             seller, before any room is opened -->
        <div class="lc-trust"><TrustTags trust={seller.trust} /></div>
      {/if}
      {#if seller.herald_id}
        <button class="bz-btn ghost bz-mt" data-nav onclick={() => go(`/bazar/herald/${seller.herald_id}`)}>
          VIEW THE FULL PASSPORT
        </button>
      {/if}
      <p class="lc-note">Identity stays masked until a deal seals — the ledger is
        what you are trusting, and it is public.</p>
    </section>
  </div>
{/if}

<style>
  .lc-grid { display: grid; grid-template-columns: 1.6fr 1fr; gap: 16px; }
  @media (max-width: 860px) { .lc-grid { grid-template-columns: 1fr; } }
  .lc-price { font-size: 28px; font-weight: 600; color: #f5c66b; margin: 8px 0 4px; }
  .lc-desc { font-size: 13px; line-height: 1.7; color: var(--ink); white-space: pre-wrap; }
  .lc-note { font-size: 10.5px; color: var(--dim); line-height: 1.6; margin: 12px 0 0; }
  .lc-seller-core { display: flex; gap: 16px; align-items: center; margin-top: 14px; flex-wrap: wrap; }
  .lc-trust { margin-top: 12px; }
</style>
