<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // CourtReveal — the ruling unfolds (anim 5/5)
  // A dispute ruling arrives as a sealed scroll that unfolds once: the
  // gavel line, the outcome word (BUYER / SELLER / SPLIT), the reasoning,
  // the transcript hash. Used in DisputeRoom when a ruling exists.
  // Props: outcome, summary, transcriptHash, ruledAt, tier.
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

<div class="crv" style="--oc:{tone}" role="article" aria-label="Court ruling">
  <div class="crv-head">
    <svg viewBox="0 0 48 48" width="30" height="30" aria-hidden="true">
      <polygon points="24,4 42,14 42,34 24,44 6,34 6,14" fill="none"
               stroke="var(--oc)" stroke-width="2.5" class="crv-hex"/>
      <text x="24" y="30" text-anchor="middle" font-size="16" fill="var(--oc)">⚖</text>
    </svg>
    <div>
      <div class="crv-kicker">TIER-{tier} RULING · SEALED</div>
      <div class="crv-outcome">
        {#if outcome}FOR THE {outcome.toUpperCase()}{:else}RULING SEALED{/if}
      </div>
    </div>
  </div>
  {#if summary}<p class="crv-summary">{summary}</p>{/if}
  <div class="crv-foot">
    {#if transcriptHash}
      <span class="bz-hash">transcript {shortHash(transcriptHash, 12)}</span>
    {/if}
    {#if ruledAt}<span class="crv-at">{fmtTs(ruledAt)}</span>{/if}
  </div>
</div>

<style>
  .crv {
    border: 1px solid var(--oc); border-radius: 12px;
    background: linear-gradient(180deg, color-mix(in srgb, var(--oc) 8%, transparent), transparent 70%);
    padding: 18px 20px;
    animation: crv-unfold 0.8s cubic-bezier(0.22, 1, 0.36, 1) both;
    transform-origin: top center;
  }
  .crv-head { display: flex; gap: 14px; align-items: center; }
  .crv-hex { stroke-dasharray: 130; stroke-dashoffset: 130; animation: crv-draw 1.1s 0.2s ease forwards; }
  .crv-kicker { font-size: 9px; letter-spacing: 2.2px; color: var(--dim); }
  .crv-outcome {
    font-size: 19px; letter-spacing: 2.5px; font-weight: 600; color: var(--oc);
    text-shadow: 0 0 18px color-mix(in srgb, var(--oc) 55%, transparent);
  }
  .crv-summary { margin: 14px 0 0; font-size: 12.5px; line-height: 1.7; color: var(--ink); }
  .crv-foot {
    display: flex; justify-content: space-between; gap: 10px; flex-wrap: wrap;
    margin-top: 14px; padding-top: 10px;
    border-top: 1px dashed rgba(255, 255, 255, 0.08);
  }
  .crv-at { font-size: 10px; color: var(--dim); }
  @keyframes crv-unfold {
    0% { transform: perspective(600px) rotateX(-70deg); opacity: 0; }
    100% { transform: perspective(600px) rotateX(0deg); opacity: 1; }
  }
  @keyframes crv-draw { to { stroke-dashoffset: 0; } }
  @media (prefers-reduced-motion: reduce) {
    .crv, .crv-hex { animation: none; }
    .crv-hex { stroke-dashoffset: 0; }
  }
</style>
