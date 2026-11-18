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
  const DURATION = 4000;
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
  <div class="seal-ripple r1" aria-hidden="true"></div>
  <div class="seal-ripple r2" aria-hidden="true"></div>
  <svg class="meridians" viewBox="0 0 400 400" aria-hidden="true">
    <path class="mer m1" d="M200 200 Q 120 120 60 150" />
    <path class="mer m2" d="M200 200 Q 290 110 350 160" />
    <path class="mer m3" d="M200 200 Q 250 300 330 320" />
    <path class="mer m4" d="M200 200 Q 130 300 70 300" />
  </svg>
  <div class="h-stage">
    <div class="h-glow" aria-hidden="true"></div>
    <img class="splash-logo" src="/harmos-logo.png" alt="Harmos" />
  </div>
  <p class="splash-slogan mono">{slogan}</p>
  <div class="splash-progress" aria-hidden="true"><i style="transform: scaleX({progress})"></i></div>
</div>

<style>
  .splash { position: fixed; inset: 0; z-index: 10000; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 26px; background: rgb(var(--pal-000000)); cursor: pointer; overflow: hidden; }
  .seal-ripple { position: absolute; top: 50%; left: 50%; width: 160px; height: 160px; margin: -80px 0 0 -80px; border: 1px solid rgb(var(--pal-3080ff) / 0.5); border-radius: 50%; opacity: 0; pointer-events: none; animation: seal-ripple 1.6s ease-out both; }
  .seal-ripple.r2 { animation-delay: 0.4s; }
  .meridians { position: absolute; top: 50%; left: 50%; width: 400px; height: 400px; transform: translate(-50%, -50%); pointer-events: none; }
  .mer { fill: none; stroke: rgb(var(--pal-3080ff) / 0.3); stroke-width: 1; stroke-dasharray: 240; stroke-dashoffset: 240; animation: mer-trace 1.4s ease-out 1s both; }
  .mer.m2 { animation-delay: 1.15s; }
  .mer.m3 { animation-delay: 1.3s; }
  .mer.m4 { animation-delay: 1.45s; }
  .h-stage { position: relative; display: flex; align-items: center; justify-content: center; z-index: 1; }
  .h-glow { position: absolute; top: 50%; left: 50%; width: 200px; height: 200px; transform: translate(-50%, -50%); background: radial-gradient(circle, rgb(var(--pal-3080ff) / 0.24) 0%, rgb(var(--pal-3080ff) / 0.08) 42%, transparent 70%); pointer-events: none; z-index: 0; animation: h-glow-breathe 3s ease-in-out infinite; }
  .splash-logo { position: relative; z-index: 1; width: clamp(180px, 32vw, 260px); height: auto; object-fit: contain; opacity: 0; animation: h-rise 1s cubic-bezier(0.2, 0.7, 0.1, 1) 1s both; }
  .splash-slogan { position: relative; z-index: 1; font-size: 12px; letter-spacing: 0.2em; line-height: 1.6; text-transform: uppercase; color: rgb(var(--pal-8cb4e6) / 0.85); max-width: 520px; min-height: 2.4em; text-align: center; padding: 0 18px; opacity: 0; animation: slogan-fade 0.8s ease-out 2.2s both; }
  .splash-progress { position: relative; z-index: 1; width: 220px; height: 2px; background: rgb(var(--pal-3080ff) / 0.15); border-radius: 1px; overflow: hidden; }
  .splash-progress i { display: block; height: 100%; width: 100%; background: rgb(var(--pal-3080ff) / 0.8); transform-origin: left center; }
  @keyframes seal-ripple { 0% { opacity: 0.55; transform: scale(0.3); } 100% { opacity: 0; transform: scale(2.6); } }
  @keyframes mer-trace { to { stroke-dashoffset: 0; } }
  @keyframes h-rise { 0% { opacity: 0; transform: translateY(12px) scale(0.94); } 100% { opacity: 1; transform: none; } }
  @keyframes h-glow-breathe { 0%, 100% { opacity: 0.5; transform: translate(-50%, -50%) scale(0.92); } 50% { opacity: 0.85; transform: translate(-50%, -50%) scale(1.06); } }
  @keyframes slogan-fade { 0% { opacity: 0; transform: translateY(8px); } 100% { opacity: 0.85; transform: none; } }
  @media (prefers-reduced-motion: reduce) {
    .seal-ripple, .mer, .splash-logo, .h-glow, .splash-slogan { animation: none; }
    .splash-logo { opacity: 1; }
    .splash-slogan { opacity: 0.85; }
    .mer { stroke-dashoffset: 0; }
    .h-glow { opacity: 0.6; }
  }
  @media (max-width: 560px) { .meridians { width: 300px; height: 300px; } .h-glow { width: 150px; height: 150px; } .splash-slogan { font-size: 10px; } }
</style>
