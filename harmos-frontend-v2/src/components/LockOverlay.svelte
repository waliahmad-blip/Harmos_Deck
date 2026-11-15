<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // LockOverlay — OBSERVER MODE's sovereign checkpoint.
  // Summoned when a visitor attempts any action on the open deck. The
  // full GateLock renders over the live page — translucent and blurred,
  // so the deck stays visible behind the verification. That IS the
  // pitch: "you just experienced Harmos verification, first-hand."
  // Dismiss returns to the tour; a correct sequence unlocks everything.
  // ═════════════════════════════════════════════════════════════════════
  import GateLock from "./GateLock.svelte";
  import { gate } from "../lib/gateState.svelte";

  function dismiss(): void {
    gate.lockOpen = false;
  }

  function onKey(e: KeyboardEvent): void {
    if (e.key === "Escape") dismiss();
  }
</script>

<svelte:window onkeydown={onKey} />

<div class="observer-overlay" role="dialog" aria-modal="true" aria-label="Sovereign clearance required">
  <div class="ov-topbar">
    <span class="ov-line mono">
      <span class="ov-dot" aria-hidden="true"></span>
      SOVEREIGN CLEARANCE REQUIRED — you just experienced Harmos verification, first-hand
    </span>
    <button class="ov-dismiss mono" onclick={dismiss} type="button">&#8592; CONTINUE OBSERVING</button>
  </div>
  <GateLock />
</div>

<style>
  .observer-overlay {
    position: fixed;
    inset: 0;
    z-index: 300;
    animation: ov-in 0.35s ease-out both;
  }
  @keyframes ov-in {
    from { opacity: 0; }
    to { opacity: 1; }
  }

  /* GateLock renders its own fixed full-screen root (z 200) inside this
     overlay — make it translucent so the live deck breathes behind it. */
  .observer-overlay :global(.gate-root) {
    background: rgb(var(--pal-020406) / 0.72);
    backdrop-filter: blur(14px) saturate(0.85);
    -webkit-backdrop-filter: blur(14px) saturate(0.85);
  }

  .ov-topbar {
    position: fixed;
    top: 0; left: 0; right: 0;
    z-index: 320;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 10px 16px;
    background: linear-gradient(180deg, rgb(var(--pal-020406) / 0.94), rgb(var(--pal-020406) / 0.62));
    border-bottom: 1px solid rgb(var(--pal-00e5ff) / 0.18);
  }
  .ov-line {
    display: inline-flex;
    align-items: center;
    gap: 9px;
    font-size: 10px;
    letter-spacing: 0.18em;
    color: rgb(var(--pal-67e8f9));
    text-transform: uppercase;
  }
  .ov-dot {
    width: 7px; height: 7px; border-radius: 50%;
    background: rgb(var(--pal-f59e0b));
    box-shadow: 0 0 8px rgb(var(--pal-f59e0b) / 0.8);
    animation: ov-pulse 1.6s ease-in-out infinite;
  }
  @keyframes ov-pulse {
    0%, 100% { opacity: 1; }
    50% { opacity: 0.35; }
  }
  .ov-dismiss {
    font: inherit;
    font-size: 10px;
    letter-spacing: 0.18em;
    text-transform: uppercase;
    color: rgb(var(--pal-e6edf4));
    background: rgb(var(--pal-00e5ff) / 0.08);
    border: 1px solid rgb(var(--pal-00e5ff) / 0.35);
    border-radius: 6px;
    padding: 7px 14px;
    cursor: pointer;
    transition: background 0.2s ease, box-shadow 0.2s ease;
  }
  .ov-dismiss:hover {
    background: rgb(var(--pal-00e5ff) / 0.18);
    box-shadow: 0 0 16px rgb(var(--pal-00e5ff) / 0.25);
  }

  @media (max-width: 560px) {
    .ov-line { display: none; }
    .ov-topbar { justify-content: center; }
  }

  @media (prefers-reduced-motion: reduce) {
    .observer-overlay, .ov-dot { animation: none; }
  }
</style>
