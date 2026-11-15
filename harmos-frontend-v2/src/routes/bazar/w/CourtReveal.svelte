<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // CourtReveal → THE SCROLL (W2 · batch 8 full replacement)
  // ─────────────────────────────────────────────────────────────────────
  // The ruling arrives as a gold-banded scroll that UNROLLS top to
  // bottom, once: the upper roller holds, the body of the parchment
  // extends downward (clip-path reveal, --silk-3), the lower roller
  // travels with the leading edge, and the verdict line illuminates
  // LAST — the court speaks after the document has fully opened.
  //
  // Reduced-motion: the scroll simply fades in whole, verdict lit.
  // No hex draw, no perspective unfold — the old CourtReveal motion
  // vocabulary is retired. Owns its own keyframes; touches nothing global.
  //
  // Props (unchanged): outcome, summary, transcriptHash, ruledAt, tier.
  // ═════════════════════════════════════════════════════════════════════
  import { fmtTs, shortHash } from "../../../lib/bazar.svelte";

  let { outcome = "", summary = "", transcriptHash = "", ruledAt = 0, tier = 1 }:
    { outcome?: string; summary?: string; transcriptHash?: string;
      ruledAt?: number; tier?: number } = $props();

  const tone = $derived(
    outcome === "buyer" ? "var(--harmos)"
    : outcome === "seller" ? "var(--amber)"
    : outcome === "split" ? "var(--intel)" : "var(--dim)");
</script>

<div class="sc" style="--oc:{tone}" role="article" aria-label="Court ruling">
  <!-- the upper roller — fixed, gold-banded ends -->
  <div class="sc-roller" aria-hidden="true">
    <span class="sc-knob"></span><span class="sc-rod"></span><span class="sc-knob"></span>
  </div>

  <!-- the parchment body: unrolls downward once -->
  <div class="sc-body">
    <div class="sc-kicker">TIER-{tier} RULING · SEALED</div>
    <div class="sc-outcome">
      {#if outcome}FOR THE {outcome.toUpperCase()}{:else}RULING SEALED{/if}
    </div>
    {#if summary}<p class="sc-summary">{summary}</p>{/if}
    <div class="sc-foot">
      {#if transcriptHash}
        <span class="bz-hash">transcript {shortHash(transcriptHash, 12)}</span>
      {/if}
      {#if ruledAt}<span class="sc-at">{fmtTs(ruledAt)}</span>{/if}
    </div>
  </div>

  <!-- the lower roller travels with the leading edge -->
  <div class="sc-roller sc-roller-low" aria-hidden="true">
    <span class="sc-knob"></span><span class="sc-rod"></span><span class="sc-knob"></span>
  </div>
</div>

<style>
  .sc { position: relative; padding: 0 6px; }

  /* ── the rollers ──────────────────────────────────────────────────── */
  .sc-roller {
    display: flex; align-items: center; gap: 0;
    height: 12px; position: relative; z-index: 2;
  }
  .sc-rod {
    flex: 1; height: 7px; border-radius: 4px;
    background: linear-gradient(180deg,
      var(--bz-gold-hi, rgb(var(--pal-ffffff))) 0%, var(--bz-gold, rgb(var(--pal-f5f5f5))) 45%, var(--bz-gold-lo, rgb(var(--pal-6b6b6b))) 100%);
    box-shadow: 0 1px 6px rgb(var(--pal-000000) / 0.5);
  }
  .sc-knob {
    width: 9px; height: 12px; border-radius: 3px; flex: none;
    background: linear-gradient(180deg,
      var(--bz-gold-hi, rgb(var(--pal-ffffff))), var(--bz-gold-lo, rgb(var(--pal-6b6b6b))));
  }
  .sc-roller-low {
    animation: sc-travel var(--silk-3, 560ms) var(--silk-in-out, ease) both;
  }

  /* ── the parchment: clip-reveal top → bottom ─────────────────────── */
  .sc-body {
    border-left: 1px solid var(--oc);
    border-right: 1px solid var(--oc);
    background:
      linear-gradient(180deg, color-mix(in srgb, var(--oc) 7%, transparent), transparent 55%),
      rgb(var(--pal-ffffff) / 0.015);
    padding: 16px 20px 14px;
    margin: -2px 3px;
    clip-path: inset(0 0 100% 0);
    animation: sc-unroll var(--silk-3, 560ms) var(--silk-in-out, ease) 60ms both;
  }
  .sc-kicker { font-size: 9px; letter-spacing: 2.2px; color: var(--dim); }

  /* the verdict line illuminates LAST — after the parchment has opened */
  .sc-outcome {
    font-size: 19px; letter-spacing: 2.5px; font-weight: 600; color: var(--oc);
    opacity: 0.25;
    animation: sc-speak var(--silk-2, 320ms) var(--silk-out, ease-out)
               calc(var(--silk-3, 560ms) + 120ms) both;
  }
  .sc-summary { margin: 14px 0 0; font-size: 12.5px; line-height: 1.7; color: var(--ink); }
  .sc-foot {
    display: flex; justify-content: space-between; gap: 10px; flex-wrap: wrap;
    margin-top: 14px; padding-top: 10px;
    border-top: 1px dashed rgb(var(--pal-ffffff) / 0.08);
  }
  .sc-at { font-size: 10px; color: var(--dim); }

  @keyframes sc-unroll {
    0% { clip-path: inset(0 0 100% 0); }
    100% { clip-path: inset(0 0 0% 0); }
  }
  @keyframes sc-travel {
    0% { transform: translateY(calc(-100% + 12px)); opacity: 0; }
    12% { opacity: 1; }
    100% { transform: translateY(0); opacity: 1; }
  }
  @keyframes sc-speak {
    0% { opacity: 0.25; text-shadow: none; }
    100% { opacity: 1; text-shadow: 0 0 18px color-mix(in srgb, var(--oc) 55%, transparent); }
  }

  @media (prefers-reduced-motion: reduce) {
    .sc-body { animation: sc-fade var(--silk-1, 160ms) ease-out both; clip-path: none; }
    .sc-roller-low { animation: none; }
    .sc-outcome { animation: none; opacity: 1; }
  }
  @keyframes sc-fade { from { opacity: 0; } to { opacity: 1; } }
</style>
