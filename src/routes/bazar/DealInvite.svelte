<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // DealInvite — the shared deal link (5/26 · #/bazar/d/:id)
  // The funnel's first step: a seller shares the link, a stranger lands
  // here, sees the honest preview, and enters. Public by design.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bz, fmtMoney, errLine } from "../../lib/bazar.svelte";

  let { id }: { id: string } = $props();

  let preview = $state<Record<string, any> | null>(null);
  let err = $state("");
  let loading = $state(true);

  const authed = $derived(!!bz.session?.token);

  onMount(async () => {
    gateway.bazar.telemetry({ event: "invite_view", deal_id: id }).catch(() => {});
    try {
      preview = await gateway.bazar.dealPreview(id);
    } catch (e) {
      err = errLine(e);
    } finally {
      loading = false;
    }
  });
</script>

{#if loading}
  <div class="bz-empty">UNSEALING THE INVITE…</div>
{:else if err}
  <div class="bz-panel"><div class="bz-err">{err}</div>
    <button class="bz-btn ghost" data-nav onclick={() => go("/bazar")}>BACK TO THE SQUARE</button></div>
{:else if preview}
  <section class="bz-panel di-panel">
    <span class="bz-state-chip" style="color:var(--harmos)">DEAL INVITE · PUBLIC PREVIEW</span>
    <h2 class="bz-title bz-mt" style="font-size:19px">{preview.listing_title ?? preview.title ?? "A deal awaits"}</h2>
    <div class="di-price">{fmtMoney(preview.price, preview.currency)}</div>
    {#if preview.terms_notes || preview.notes}
      <p class="di-notes">{preview.terms_notes ?? preview.notes}</p>
    {/if}
    <dl class="bz-mt">
      <div class="bz-kv"><dt>STATE</dt><dd>{String(preview.state ?? "draft").toUpperCase()}</dd></div>
      {#if preview.seller_verdict !== undefined}
        <div class="bz-kv"><dt>SELLER VERDICT</dt><dd>V{preview.seller_verdict}</dd></div>
      {/if}
    </dl>
    <div class="bz-row bz-mt">
      {#if authed}
        <button class="bz-btn" data-nav onclick={() => go(`/bazar/deal/${id}`)}>STEP INTO THE ROOM</button>
      {:else}
        <button class="bz-btn" data-nav onclick={() => go("/bazar/enter")}>ENTER THE BAZAR TO ANSWER</button>
      {/if}
      <button class="bz-btn ghost" data-nav onclick={() => go("/bazar")}>JUST LOOKING</button>
    </div>
    <p class="di-note">Harmos never touches the money. The room seals proofs and
      promises onto a chain; the payment itself moves between the parties.</p>
  </section>
{/if}

<style>
  .di-panel { max-width: 560px; margin: 0 auto; }
  .di-price { font-size: 26px; font-weight: 600; color: #f5c66b; margin: 8px 0; }
  .di-notes { font-size: 12.5px; color: var(--ink); line-height: 1.7; white-space: pre-wrap; }
  .di-note { font-size: 10.5px; color: var(--dim); line-height: 1.6; margin: 14px 0 0; }
</style>
