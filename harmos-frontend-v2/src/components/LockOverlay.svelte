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
    gate.pendingClick = null;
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
    background: rgba(2, 4, 6, 0.72);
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
    background: linear-gradient(180deg, rgba(2, 4, 6, 0.94), rgba(2, 4, 6, 0.62));
    border-bottom: 1px solid rgba(0, 229, 255, 0.18);
  }
  .ov-line {
    display: inline-flex;
    align-items: center;
    gap: 9px;
    font-size: 10px;
    letter-spacing: 0.18em;
    color: var(--acc-soft);
    text-transform: uppercase;
  }
  .ov-dot {
    width: 7px; height: 7px; border-radius: 50%;
    background: var(--aegis);
    box-shadow: 0 0 8px rgba(245, 158, 11, 0.8);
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
    color: var(--ink);
    background: rgba(0, 229, 255, 0.08);
    border: 1px solid rgba(0, 229, 255, 0.35);
    border-radius: 6px;
    padding: 7px 14px;
    cursor: pointer;
    transition: background 0.2s ease, box-shadow 0.2s ease;
  }
  .ov-dismiss:hover {
    background: rgba(0, 229, 255, 0.18);
    box-shadow: 0 0 16px rgba(0, 229, 255, 0.25);
  }

  @media (max-width: 560px) {
    .ov-line { display: none; }
    .ov-topbar { justify-content: center; }
  }

  @media (prefers-reduced-motion: reduce) {
    .observer-overlay, .ov-dot { animation: none; }
  }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }
</style>
