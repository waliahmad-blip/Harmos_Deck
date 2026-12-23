<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // DealInvite → THE DOORSTEP (screen 3.1B · #/bazar/d/:id · batch 3)
  // ─────────────────────────────────────────────────────────────────────
  // The shared deal link as a shop doorstep at dusk: a door standing
  // ajar, warm light spilling onto the step, and the deal's honest
  // summary hung on a shingle that sways gently.
  //
  //   · THE SHINGLE — the preview itself, hung from two short chains,
  //     swaying on a silk-drift curve. Everything a stranger needs is
  //     on the sign; nothing is hidden inside.
  //   · THE DOOR — entering swings it open (rotateY on its hinges) and
  //     the threshold light widens; then the route carries you through.
  //
  // The funnel's first step: a seller shares the link, a stranger lands
  // here, reads the honest sign, and enters. Public by design.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bz, fmtMoney, errLine } from "../../lib/bazar.svelte";

  let { id }: { id: string } = $props();

  let preview = $state<Record<string, any> | null>(null);
  let err = $state("");
  let loading = $state(true);
  let doorOpen = $state(false);

  const authed = $derived(!!bz.session?.token);

  function enter(): void {
    doorOpen = true;
    const dest = authed ? `/bazar/deal/${id}` : "/bazar/enter";
    // let the door swing before the route turns — the step-through lands
    setTimeout(() => go(dest), 420);
  }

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
  <div class="bz-empty">WALKING TO THE DOOR…</div>
{:else if err}
  <div class="bz-panel"><div class="bz-err">{err}</div>
    <button class="bz-btn ghost" data-nav onclick={() => go("/bazar")}>BACK TO THE BOARD</button></div>
{:else if preview}
  <section class="ds-scene" class:ds-through={doorOpen}>
    <!-- the door, ajar, light spilling onto the step -->
    <div class="ds-frame" aria-hidden="true">
      <div class="ds-light"></div>
      <div class="ds-door"></div>
    </div>

    <!-- THE SHINGLE — the honest summary, hung on chains -->
    <div class="ds-shingle">
      <span class="ds-chain left" aria-hidden="true"></span>
      <span class="ds-chain right" aria-hidden="true"></span>
      <span class="bz-state-chip" style="color:var(--harmos)">DEAL INVITE · PUBLIC PREVIEW</span>
      <h2 class="bz-title bz-mt" style="font-size:19px">{preview.listing_title ?? preview.title ?? "A deal awaits"}</h2>
<p class="harmos-plain-sub" data-plain-subtitle="1">Share a private link to invite a buyer or seller straight into this deal.</p>

      <div class="ds-price">{fmtMoney(preview.price, preview.currency)}</div>
      {#if preview.terms_notes || preview.notes}
        <p class="ds-notes">{preview.terms_notes ?? preview.notes}</p>
      {/if}
      <dl class="bz-mt">
        <div class="bz-kv"><dt>STATE</dt><dd>{String(preview.state ?? "draft").toUpperCase()}</dd></div>
        {#if preview.seller_verdict !== undefined}
          <div class="bz-kv"><dt>SELLER VERDICT</dt><dd>V{preview.seller_verdict}</dd></div>
        {/if}
      </dl>
    </div>

    <div class="bz-row bz-mt ds-actions">
      <button class="bz-btn" onclick={enter} disabled={doorOpen}>
        {doorOpen ? "STEPPING THROUGH…" : authed ? "STEP INTO THE ROOM" : "ENTER THE BAZAR TO ANSWER"}
      </button>
      <button class="bz-btn ghost" data-nav onclick={() => go("/bazar")}>JUST LOOKING</button>
    </div>
    <p class="ds-note">Harmos never touches the money. The room seals proofs and
      promises onto a chain; the payment itself moves between the parties.</p>
  </section>
{/if}


<p class="a11y-status" role="status" aria-live="polite">{#if err}err{/if}</p>
<style>
  .ds-scene { text-align: center; }

  /* ── the door, ajar ───────────────────────────────────────────────── */
  .ds-frame {
    position: relative; width: 150px; height: 190px; margin: 0 auto;
    perspective: 800px;
    border: 2px solid var(--line); border-bottom: none;
    border-radius: 6px 6px 0 0;
    background: rgb(var(--pal-0a0805));
    overflow: visible;
  }
  /* the warm light spilling out and onto the step */
  .ds-light {
    position: absolute; inset: 0;
    background: linear-gradient(180deg,
      var(--bz-gold-glow, rgb(var(--pal-ffffff) / 0.16)),
      var(--bz-gold-faint, rgb(var(--pal-ffffff) / 0.07)) 70%);
    transition: opacity var(--silk-3) var(--silk-out);
  }
  .ds-light::after {
    content: "";
    position: absolute; top: 100%; left: 12%; right: 12%; height: 26px;
    background: linear-gradient(180deg,
      var(--bz-gold-faint, rgb(var(--pal-ffffff) / 0.07)), transparent);
    clip-path: polygon(18% 0, 82% 0, 100% 100%, 0 100%);
  }
  .ds-door {
    position: absolute; inset: 0;
    background: linear-gradient(180deg, rgb(var(--pal-0a0a0a)), rgb(var(--pal-050505)));
    border: 1px solid var(--bz-gold-line, rgb(var(--pal-ffffff) / 0.32));
    transform-origin: left center;
    transform: rotateY(-28deg);            /* standing ajar */
    transition: transform var(--silk-3) var(--silk-in-out);
  }
  .ds-door::after {
    content: "";                            /* the knob */
    position: absolute; right: 10px; top: 50%;
    width: 6px; height: 6px; border-radius: 50%;
    background: var(--bz-gold, rgb(var(--pal-f5f5f5)));
  }
  .ds-through .ds-door { transform: rotateY(-84deg); }   /* swings open */
  .ds-through .ds-light { opacity: 1; }

  /* ── the shingle — hung on two chains, swaying gently ─────────────── */
  .ds-shingle {
    position: relative;
    margin-top: 34px; padding: 18px 20px 16px;
    border: 1px solid var(--bz-gold-line, rgb(var(--pal-ffffff) / 0.32));
    border-radius: 6px;
    background:
      linear-gradient(180deg, rgb(var(--pal-ffffff) / 0.03), rgb(var(--pal-ffffff) / 0.008));
    box-shadow: var(--bz-shadow-2, 0 6px 28px rgb(var(--pal-000000) / 0.45));
    text-align: left;
    transform-origin: 50% -34px;
    
  }
  .ds-chain {
    position: absolute; top: -34px; width: 1.5px; height: 34px;
    background: repeating-linear-gradient(180deg,
      var(--bz-gold-line-hi, rgb(var(--pal-ffffff) / 0.55)) 0 3px, transparent 3px 6px);
  }
  .ds-chain.left { left: 18%; }
  .ds-chain.right { right: 18%; }

  .ds-price { font-size: 26px; font-weight: 600; color: var(--bz-gold-ink, rgb(var(--pal-e8e8e8))); margin: 8px 0; }
  .ds-notes { font-size: 12.5px; color: var(--ink); line-height: 1.7; white-space: pre-wrap; }
  .ds-actions { justify-content: center; }
  .ds-note { font-size: 10.5px; color: var(--dim); line-height: 1.6; margin: 14px 0 0; }

  @media (prefers-reduced-motion: reduce) {
    .ds-door, .ds-light { transition: none; }
  }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  button:hover:not(:disabled) { filter: brightness(1.09); }
  button:active:not(:disabled) { filter: brightness(.96); }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); clip-path: inset(50%); white-space: nowrap; }
</style>
