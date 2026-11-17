<script lang="ts">
  import { onMount, onDestroy } from "svelte";
  import { gate } from "../lib/gateState.svelte";

  const SLOGANS = [
    "From code to cargo — every trade, sealed sovereign.",
    "One seal for machines, merchants, and global supply chains.",
    "Bits, goods, capital — one provable receipt layer.",
    "The sovereign receipt for everything that moves.",
    "From the machine economy to the seven seas — proof that travels.",
    "Every deal provable, from silicon to shipment.",
    "The court, the notary, the escrow — for global trade.",
    "Trust that crosses borders, chains, and centuries.",
    "Seal the handshake. Prove the shipment. Settle the ledger.",
    "Where machines and merchants share one sovereign seal.",
    "Provable trade for a post-quantum world.",
    "Every action receipts. Every receipt verifies.",
    "From factory floor to freight lane — one quorum of proof.",
    "The receipt layer beneath global commerce.",
    "Sovereign proof for goods, code, and capital.",
    "Trade freely. Prove everything. Trust no one's word alone.",
    "Notarized by math. Settled by quorum.",
    "One ledger of truth for the machine and merchant economy.",
    "From the agent economy to the open ocean — sealed.",
    "Verification that outlives the quantum.",
    "Every shipment a receipt. Every receipt a proof.",
    "The notary for everything that changes hands.",
    "Cross-border trade, cross-quantum proof.",
    "Where supply chains meet sovereign cryptography.",
    "Seal once. Verify anywhere. Forever.",
    "The escrow for the machine economy and the high seas alike.",
    "Goods move. Proof stays. Sovereign.",
    "From microchips to megaships — one provable record.",
    "Trust, sealed in post-quantum stone.",
    "The sovereign standard for provable trade.",
    "Every trade tells the truth. Every truth holds a seal.",
    "Commerce you can verify, from code to container.",
  ];

  function pickSlogan(): string {
    let last = -1;
    try { last = Number(localStorage.getItem("harmos_boot_slogan") ?? "-1"); } catch { last = -1; }
    let i = Math.floor(Math.random() * SLOGANS.length);
    if (SLOGANS.length > 1 && i === last) i = (i + 1) % SLOGANS.length;
    try { localStorage.setItem("harmos_boot_slogan", String(i)); } catch { /* private mode */ }
    return SLOGANS[i];
  }

  const slogan = pickSlogan();
  const DURATION = 3000;
  let progress = $state(0);
  let timer: ReturnType<typeof setTimeout> | undefined;
  let raf = 0;

  function advance(): void {
    if (gate.phase === "splash") gate.phase = "story";
  }

  onMount(() => {
    const start = performance.now();
    const tick = (now: number) => {
      const p = Math.min(1, (now - start) / DURATION);
      progress = p;
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    timer = setTimeout(advance, DURATION);
  });

  onDestroy(() => {
    if (timer) clearTimeout(timer);
    if (raf) cancelAnimationFrame(raf);
  });

  function onKey(e: KeyboardEvent): void {
    if (e.key === "Enter" || e.key === " " || e.key === "Escape") { e.preventDefault(); advance(); }
  }
</script>

<div class="splash" role="button" tabindex="0" aria-label="Harmos — continue to boot" onclick={advance} onkeydown={onKey}>
  <div class="splash-inner">
    <img class="splash-logo" src="/harmos-logo.png" alt="Harmos" />
    <div class="splash-wordmark font-display">HARMOS <span>QUANTUM DECK</span></div>
    <p class="splash-slogan mono">{slogan}</p>
    <div class="splash-progress" aria-hidden="true"><i style="transform: scaleX({progress})"></i></div>
    <span class="splash-hint mono">CLICK TO CONTINUE</span>
  </div>
</div>

<style>
  .splash { position: fixed; inset: 0; z-index: 10000; display: flex; align-items: center; justify-content: center; background: rgb(var(--pal-000000)); cursor: pointer; }
  .splash-inner { display: flex; flex-direction: column; align-items: center; gap: 18px; padding: 24px; text-align: center; animation: splash-rise 0.6s ease-out both; }
  .splash-logo { width: 132px; height: 132px; object-fit: contain; filter: drop-shadow(0 0 24px rgb(var(--pal-7aa0d2) / 0.25)); }
  .splash-wordmark { font-size: 22px; letter-spacing: 0.32em; font-weight: 600; color: rgb(var(--pal-e6edf4)); }
  .splash-wordmark span { color: rgb(var(--pal-7aa0d2)); }
  .splash-slogan { font-size: 12px; letter-spacing: 0.18em; line-height: 1.6; text-transform: uppercase; color: rgb(var(--pal-7aa0d2) / 0.85); max-width: 520px; min-height: 2.4em; }
  .splash-progress { width: 220px; height: 2px; background: rgb(var(--pal-7aa0d2) / 0.15); border-radius: 1px; overflow: hidden; }
  .splash-progress i { display: block; height: 100%; width: 100%; background: rgb(var(--pal-7aa0d2)); transform-origin: left center; }
  .splash-hint { font-size: 8px; letter-spacing: 0.3em; color: rgb(var(--pal-7aa0d2) / 0.4); }
  @keyframes splash-rise { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: none; } }
  @media (prefers-reduced-motion: reduce) { .splash-inner { animation: none; } }
  @media (max-width: 560px) { .splash-logo { width: 96px; height: 96px; } .splash-wordmark { font-size: 16px; letter-spacing: 0.24em; } .splash-slogan { font-size: 10px; } }
</style>
