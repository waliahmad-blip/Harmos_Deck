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
  let timer: ReturnType<typeof setTimeout> | undefined;

  function advance(): void {
    if (gate.phase === "splash") gate.phase = "story";
  }

  onMount(() => { timer = setTimeout(advance, DURATION); });
  onDestroy(() => { if (timer) clearTimeout(timer); });

  function onKey(e: KeyboardEvent): void {
    if (e.key === "Enter" || e.key === " " || e.key === "Escape") { e.preventDefault(); advance(); }
  }
</script>

<div class="splash" role="button" tabindex="0" aria-label="Harmos — continue to boot" onclick={advance} onkeydown={onKey}>
  <div class="h-stage">
    <div class="h-glow" aria-hidden="true"></div>
    <img class="splash-logo" src="/harmos-logo.png" alt="Harmos" />
  </div>
  <p class="splash-slogan mono">{slogan}</p>
</div>

<style>
  .splash { position: fixed; inset: 0; z-index: 10000; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 30px; background: rgb(var(--pal-000000)); cursor: pointer; overflow: hidden; }
  .h-stage { position: relative; display: flex; align-items: center; justify-content: center; }
  .h-glow { position: absolute; top: 50%; left: 50%; width: 180px; height: 180px; transform: translate(-50%, -50%); background: radial-gradient(circle, rgb(var(--pal-3080ff) / 0.22) 0%, rgb(var(--pal-3080ff) / 0.08) 42%, transparent 70%); pointer-events: none; z-index: 0; animation: h-glow-pulse 3.2s ease-in-out infinite; }
  .splash-logo { position: relative; z-index: 1; width: clamp(180px, 32vw, 260px); height: auto; object-fit: contain; }
  .splash-slogan { position: relative; z-index: 1; font-size: 12px; letter-spacing: 0.2em; line-height: 1.6; text-transform: uppercase; color: rgb(var(--pal-8cb4e6) / 0.85); max-width: 520px; min-height: 2.4em; text-align: center; padding: 0 18px; }
  @keyframes h-glow-pulse { 0%, 100% { opacity: 0.45; transform: translate(-50%, -50%) scale(0.92); } 50% { opacity: 0.75; transform: translate(-50%, -50%) scale(1.04); } }
  @media (prefers-reduced-motion: reduce) { .h-glow { animation: none; opacity: 0.6; } }
  @media (max-width: 560px) { .h-glow { width: 150px; height: 150px; } .splash-slogan { font-size: 10px; } }
</style>
