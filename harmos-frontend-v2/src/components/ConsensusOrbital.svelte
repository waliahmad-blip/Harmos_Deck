<script lang="ts">
  let { vetoReady = false }: { vetoReady?: boolean } = $props();
</script>

<div
  class="orbital-hub"
  class:veto-ready={vetoReady}
  aria-label="Synod quorum orbital"
  title={vetoReady ? "Aegis veto armed" : "Quorum nominal"}
>
  <div class="hub-center"></div>
  <div class="orbit-ring" aria-hidden="true"></div>

  <span class="seat s-h" title="Harmos — Engineer"><span class="seat-label mono">H</span></span>
  <span class="seat s-n" title="Noorix — Intelligence"><span class="seat-label mono">N</span></span>
  <span class="seat s-a" title="Aegis — Watcher"><span class="seat-label mono">A</span></span>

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
    box-shadow: 0 0 18px rgb(var(--pal-4aeff7) / 0.45);
    z-index: 2;
  }
  .orbit-ring {
    position: absolute;
    inset: 10px;
    border-radius: 50%;
    border: 1px dashed rgb(var(--pal-7aa0d2) / 0.18);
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
    color: rgb(var(--pal-ffffff));
    line-height: 1;
    pointer-events: none;
  }

  .s-h {
    background: var(--harmos);
    box-shadow: 0 0 12px rgb(var(--pal-00e5ff) / 0.5);
    animation: orbit 7s linear infinite;
  }
  .s-n {
    background: var(--noorix);
    box-shadow: 0 0 12px rgb(var(--pal-a855f7) / 0.5);
    animation: orbit 7s linear infinite;
    animation-delay: -2.33s;
  }
  .s-a {
    background: var(--aegis);
    box-shadow: 0 0 12px rgb(var(--pal-f59e0b) / 0.45);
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
</style>
