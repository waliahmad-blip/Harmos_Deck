<script lang="ts">
  let { vetoReady = false }: { vetoReady?: boolean } = $props();
</script>

<div
  class="orbital-hub"
  class:veto-ready={vetoReady}
  aria-label="Synod quorum orbital"
  title={vetoReady ? "Aegis veto armed · two-of-three quorum" : "Quorum nominal · two-of-three approval"}
>
  <div class="hub-center"></div>
  <div class="orbit-ring" aria-hidden="true"></div>

  <span class="seat s-h" title="Harmos: drafts the action"><span class="seat-label mono">H</span></span>
  <span class="seat s-n" title="Veritas: stress-tests for flaws"><span class="seat-label mono">N</span></span>
  <span class="seat s-a" title="Aegis: enforces safety and compliance"><span class="seat-label mono">A</span></span>

  {#if vetoReady}
    <span class="veto-ring" aria-hidden="true"></span>
  {/if}
</div>

<style>
  .orbital-hub {
    position: relative;
    width: 120px;
    height: 120px;
    display: grid;
    place-items: center;
    margin: 0 auto;
  }
  .hub-center {
    width: 16px;
    height: 16px;
    border-radius: 50%;
    background: var(--proof);
    box-shadow: 0 0 18px rgba(74, 239, 247, 0.45);
    z-index: 2;
  }
  .orbit-ring {
    position: absolute;
    inset: 10px;
    border-radius: 50%;
    border: 1px dashed rgba(122, 160, 210, 0.18);
  }

  .seat {
    position: absolute;
    left: 50%;
    top: 50%;
    width: 18px;
    height: 18px;
    margin: -9px 0 0 -9px;
    border-radius: 50%;
    display: grid;
    place-items: center;
    z-index: 3;
  }
  .seat-label {
    font-size: 8px;
    font-weight: 800;
    color: var(--paper);
    line-height: 1;
    pointer-events: none;
  }

  .s-h {
    background: var(--harmos);
    box-shadow: 0 0 12px rgba(0, 229, 255, 0.5);
    animation: orbit 7s linear infinite;
  }
  .s-n {
    background: var(--steel-violet);
    box-shadow: 0 0 12px rgba(168, 85, 247, 0.5);
    animation: orbit 7s linear infinite;
    animation-delay: -2.33s;
  }
  .s-a {
    background: var(--aegis);
    box-shadow: 0 0 12px rgba(245, 158, 11, 0.45);
    animation: orbit 7s linear infinite;
    animation-delay: -4.66s;
  }

  @keyframes orbit {
    0%   { transform: rotate(0deg)   translateX(38px) rotate(0deg); }
    100% { transform: rotate(360deg) translateX(38px) rotate(-360deg); }
  }

  .veto-ring {
    position: absolute;
    inset: 4px;
    border-radius: 50%;
    border: 2px solid var(--alert);
    opacity: 0.55;
    animation: veto-breathe 1.4s ease-in-out infinite;
    pointer-events: none;
  }
  @keyframes veto-breathe {
    0%, 100% { transform: scale(1); opacity: 0.45; }
    50%      { transform: scale(1.1); opacity: 0.75; }
  }

  @media (prefers-reduced-motion: reduce) {
    .s-h, .s-n, .s-a { animation: none; }
    .s-h { transform: rotate(0deg) translateX(38px) rotate(0deg); }
    .s-n { transform: rotate(120deg) translateX(38px) rotate(-120deg); }
    .s-a { transform: rotate(240deg) translateX(38px) rotate(-240deg); }
    .veto-ring { animation: none; opacity: 0.6; }
  }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }
</style>
