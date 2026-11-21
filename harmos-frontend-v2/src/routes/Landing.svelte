<script lang="ts">
  // LANDING — THE THRESHOLD. Five gates over the sovereign ambient:
  // Bazar, Ask, Verify, Forge open to everyone; Q-Deck is the operator
  // console and meets the sovereign lock when the session is sealed.
  // The background, aurora, grid-floor and drifting particles are the
  // house ambient — untouched. Charts/animation: CSS + SVG, zero libs.
  import { go } from "../lib/router.svelte";
  import { gate } from "../lib/gateState.svelte";
  import { connectionSummary, deckClock } from "../lib/live.svelte";

  const summary = $derived(connectionSummary());
  const clock = $derived.by(() => {
    void deckClock.t;
    const d = new Date();
    return `${String(d.getUTCHours()).padStart(2, "0")}:${String(d.getUTCMinutes()).padStart(2, "0")}:${String(d.getUTCSeconds()).padStart(2, "0")}Z`;
  });

  interface Gate {
    id: string; name: string; tag: string; line: string;
    color: string; glow: string; sigil: string; operator?: boolean;
  }
  const GATES: Gate[] = [
    { id: "bazar", name: "BAZAR", tag: "MARKET", color: "#f59e0b", glow: "rgba(245,158,11,0.35)",
      line: "Browse, post and seal deals in the community square — notary built in.",
      sigil: "M12 2 L20 7 V17 L12 22 L4 17 V7 Z M8 10 H16 M8 14 H16" },
    { id: "ask", name: "ASK", tag: "VERDICT", color: "#00e5ff", glow: "rgba(0,229,255,0.35)",
      line: "Ask anything. Get a sealed, sourced verdict — free, no signup.",
      sigil: "M12 3 L14.5 9.5 L21 12 L14.5 14.5 L12 21 L9.5 14.5 L3 12 L9.5 9.5 Z" },
    { id: "verify", name: "VERIFY", tag: "PROOF", color: "#67e8f9", glow: "rgba(103,232,249,0.35)",
      line: "Check any receipt's signature, chain link and evidence root — separately.",
      sigil: "M12 3 L19 6 V12 C19 16.5 16 19.5 12 21 C8 19.5 5 16.5 5 12 V6 Z M9 12 L11 14 L15 9.5" },
    { id: "forge", name: "FORGE", tag: "PRIMITIVES", color: "#a855f7", glow: "rgba(168,85,247,0.35)",
      line: "Forge SHA-512 digests and Merkle proofs live, in your own browser.",
      sigil: "M4 7 H20 M4 12 H20 M4 17 H20 M12 4 V20" },
    { id: "cockpit", name: "Q-DECK", tag: "OPERATOR", color: "#22c55e", glow: "rgba(34,197,94,0.35)",
      line: "The sovereign command console — every plane, one quorum.", operator: true,
      sigil: "M12 2 L20 7 V17 L12 22 L4 17 V7 Z M12 7 V17 M7 10 L17 14" },
  ];

  function enter(g: Gate): void {
    if (g.operator && !gate.unlocked) { gate.lockOpen = true; return; }
    go("/" + g.id);
  }
  function onKey(e: KeyboardEvent, g: Gate): void {
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); enter(g); }
  }
</script>

<div class="landing" data-theme="dark">
  <div class="aurora" aria-hidden="true"></div>
  <div class="grid-floor" aria-hidden="true"></div>
  <div class="drift" aria-hidden="true">
    {#each Array(14) as _, i}
      <i style="--dx:{(i * 137) % 100}vw; --dy:{(i * 251) % 100}vh; --dd:{(i % 7) * 1.4}s; --ds:{2 + (i % 4)}s"></i>
    {/each}
  </div>

  <header class="l-top">
    <div class="brand">
      <svg class="brand-mark" viewBox="0 0 64 64" aria-hidden="true">
        <path d="M16 8v48M48 8v48M16 32h32" stroke="#00e5ff" stroke-width="6" stroke-linecap="round" fill="none"/>
      </svg>
      <div class="brand-text">
        <span class="wordmark font-display">HARMOS <span class="spectral">Q-DECK</span></span>
        <span class="edition mono">SOVEREIGN THRESHOLD · v3.0.0</span>
      </div>
    </div>
    <div class="l-top-right">
      <span class="conn-chip mono" data-tone={summary.tone}>
        <i class="conn-dot" class:live={summary.isLive}></i>{summary.short} · {summary.label}
      </span>
      <span class="utc mono">{clock}</span>
    </div>
  </header>

  <main class="threshold">
    <div class="intro">
      <span class="kicker mono">CHOOSE YOUR THRESHOLD</span>
      <h1 class="title font-display">FIVE GATES.<br /><span class="title-accent">ONE SOVEREIGN LEDGER.</span></h1>
      <p class="sub">Every surface below is sealed by the same post-quantum ledger. Four open to anyone; the command deck answers only to a sovereign key.</p>
    </div>

    <div class="gates">
      {#each GATES as g, i}
        <div class="gate" class:operator={g.operator} role="button" tabindex="0"
             style="--gc:{g.color}; --gg:{g.glow}; --gi:{i}"
             onclick={() => enter(g)} onkeydown={(e) => onKey(e, g)}
             aria-label={`${g.name} — ${g.line}`}>
          <span class="gate-sheen" aria-hidden="true"></span>
          <div class="gate-sigil" aria-hidden="true">
            <svg class="ring" viewBox="0 0 80 80"><circle cx="40" cy="40" r="34" fill="none" stroke={g.color} stroke-width="1.5" stroke-dasharray="6 10" opacity="0.55"/></svg>
            <svg class="glyph" viewBox="0 0 24 24"><path d={g.sigil} fill="none" stroke={g.color} stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>
          </div>
          <span class="gate-tag mono">{g.tag}</span>
          <h2 class="gate-name font-display">{g.name}</h2>
          <p class="gate-line">{g.line}</p>
          <div class="gate-foot">
            {#if g.operator}
              <span class="gate-badge mono" class:locked={!gate.unlocked}>
                {#if gate.unlocked}◈ UNLOCKED{:else}◈ SOVEREIGN LOCK{/if}
              </span>
            {:else}
              <span class="gate-badge public mono">OPEN · NO SIGNUP</span>
            {/if}
            <span class="gate-enter font-display">ENTER <span class="arr">→</span></span>
          </div>
        </div>
      {/each}
    </div>
  </main>

  <footer class="l-foot">
    <span class="foot-line mono">POST-QUANTUM · SECRETLESS VERIFICATION · ZERO CLOUD</span>
    <button class="foot-waitlist mono" data-nav onclick={() => go("/waitlist")} type="button">JOIN THE WAITLIST →</button>
  </footer>
</div>

<style>
  .landing { position: relative; min-height: 100vh; background: #020406; color: #e8ecf1; overflow-x: hidden; display: flex; flex-direction: column; align-items: center; gap: clamp(14px, 2.4vh, 26px); padding: 18px clamp(16px, 4vw, 56px) 14px; z-index: 0; }

  /* ── ambient (house standard — preserved) ─────────────────── */
  .aurora { position: fixed; inset: -20%; pointer-events: none; z-index: 0; filter: blur(90px); background:
    radial-gradient(38% 30% at 18% 22%, rgba(0,229,255,0.10), transparent 70%),
    radial-gradient(34% 28% at 82% 26%, rgba(168,85,247,0.10), transparent 70%),
    radial-gradient(40% 32% at 50% 92%, rgba(245,158,11,0.07), transparent 70%); }
  .grid-floor { position: fixed; left: -20%; right: -20%; bottom: -6%; height: 46vh; pointer-events: none; z-index: 0; transform: perspective(340px) rotateX(62deg); transform-origin: bottom; background:
    linear-gradient(rgba(0,229,255,0.05) 1px, transparent 1px) 0 0 / 100% 34px,
    linear-gradient(90deg, rgba(0,229,255,0.05) 1px, transparent 1px) 0 0 / 34px 100%;
    mask-image: linear-gradient(to top, rgba(0,0,0,0.9), transparent 85%);
    -webkit-mask-image: linear-gradient(to top, rgba(0,0,0,0.9), transparent 85%);
    animation: floor-slide 7s linear infinite; }
  @keyframes floor-slide { to { background-position: 0 34px, 0 0; } }
  .drift { position: fixed; inset: 0; pointer-events: none; z-index: 0; }
  .drift i { position: absolute; left: var(--dx); top: var(--dy); width: 2px; height: 2px; border-radius: 50%; background: rgba(140,200,255,0.5); box-shadow: 0 0 6px rgba(0,229,255,0.6); animation: rise var(--ds) linear infinite; animation-delay: var(--dd); opacity: 0; }
  @keyframes rise { 0% { transform: translateY(0); opacity: 0; } 12% { opacity: 0.8; } 88% { opacity: 0.5; } 100% { transform: translateY(-42vh); opacity: 0; } }

  .landing > *:not(.aurora):not(.grid-floor):not(.drift) { position: relative; z-index: 2; }
  .mono { font-family: 'JetBrains Mono', monospace; }
  .font-display { font-family: 'Orbitron', sans-serif; }

  /* ── top bar ─────────────────────────────────────────────── */
  .l-top { width: 100%; display: flex; justify-content: space-between; align-items: center; gap: 12px; }
  .brand { display: flex; align-items: center; gap: 10px; min-width: 0; }
  .brand-mark { width: 34px; height: 34px; filter: drop-shadow(0 0 10px rgba(0,229,255,0.45)); }
  .wordmark { font-size: 15px; font-weight: 700; letter-spacing: 0.08em; display: block; }
  .spectral { background: linear-gradient(90deg, #00e5ff, #a855f7, #f59e0b); -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent; }
  .edition { font-size: 7px; letter-spacing: 0.24em; color: rgba(122,160,210,0.45); display: block; margin-top: 2px; }
  .l-top-right { display: flex; align-items: center; gap: 10px; }
  .conn-chip { display: inline-flex; align-items: center; gap: 6px; font-size: 7.5px; letter-spacing: 0.1em; padding: 5px 10px; border-radius: 6px; border: 1px solid rgba(122,160,210,0.15); background: rgba(8,12,18,0.6); color: rgba(168,200,240,0.7); }
  .conn-chip[data-tone="intel"] { border-color: rgba(0,229,255,0.3); color: #67e8f9; }
  .conn-chip[data-tone="amber"] { border-color: rgba(245,158,11,0.3); color: #fbbf24; }
  .conn-dot { width: 6px; height: 6px; border-radius: 50%; background: #f59e0b; }
  .conn-dot.live { background: #22c55e; box-shadow: 0 0 8px #22c55e; animation: blink 1.6s ease-in-out infinite; }
  @keyframes blink { 50% { opacity: 0.4; } }
  .utc { font-size: 8.5px; letter-spacing: 0.12em; color: rgba(122,160,210,0.5); }

  /* ── threshold ───────────────────────────────────────────── */
  .threshold { width: 100%; max-width: 1180px; flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: clamp(26px, 5vh, 54px); padding: clamp(10px, 3vh, 30px) 0; }
  .intro { text-align: center; display: flex; flex-direction: column; align-items: center; gap: 12px; animation: gate-in 0.7s cubic-bezier(0.2,0.7,0.1,1) both; }
  .kicker { font-size: 10px; letter-spacing: 0.34em; color: #67e8f9; }
  .title { font-size: clamp(30px, 5.4vw, 58px); line-height: 1.02; margin: 0; letter-spacing: 0.02em; }
  .title-accent { background: linear-gradient(92deg, #00e5ff 0%, #a855f7 45%, #f59e0b 80%, #00e5ff 100%); background-size: 220% 100%; -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent; animation: sheen 7s linear infinite; }
  @keyframes sheen { to { background-position: 220% 0; } }
  .sub { font-size: 13.5px; line-height: 1.6; color: #9aa7b8; margin: 0; max-width: 60ch; }

  .gates { width: 100%; display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: clamp(14px, 1.8vw, 22px); }
  .gate { position: relative; overflow: hidden; cursor: pointer; border-radius: 18px; padding: 26px 22px 20px; display: flex; flex-direction: column; align-items: flex-start; gap: 10px;
    background: linear-gradient(160deg, rgba(14,22,34,0.72), rgba(7,11,18,0.92)); border: 1px solid rgba(122,160,210,0.12); backdrop-filter: blur(14px);
    box-shadow: inset 0 0 34px rgba(0,0,0,0.3), 0 6px 20px rgba(0,0,0,0.3);
    transition: transform 0.28s cubic-bezier(0.2,0.7,0.1,1), border-color 0.28s ease, box-shadow 0.28s ease;
    animation: gate-in 0.7s cubic-bezier(0.2,0.7,0.1,1) both; animation-delay: calc(0.12s + var(--gi) * 0.09s); }
  .gate::before { content: ""; position: absolute; inset: 0; border-radius: 18px; padding: 1.5px; background: linear-gradient(135deg, var(--gc), transparent 62%); -webkit-mask: linear-gradient(#fff 0 0) content-box, linear-gradient(#fff 0 0); mask: linear-gradient(#fff 0 0) content-box, linear-gradient(#fff 0 0); -webkit-mask-composite: xor; mask-composite: exclude; opacity: 0.35; transition: opacity 0.3s ease; pointer-events: none; }
  .gate:hover, .gate:focus-visible { transform: translateY(-6px); border-color: var(--gc); box-shadow: 0 16px 44px var(--gg), inset 0 0 26px color-mix(in srgb, var(--gc) 12%, transparent); outline: none; }
  .gate:hover::before, .gate:focus-visible::before { opacity: 0.9; }
  .gate-sheen { position: absolute; top: 0; bottom: 0; width: 45%; left: -70%; background: linear-gradient(100deg, transparent, rgba(255,255,255,0.14), transparent); transform: skewX(-18deg); pointer-events: none; }
  .gate:hover .gate-sheen { animation: sweep 0.9s ease; }
  @keyframes sweep { to { left: 130%; } }
  @keyframes gate-in { from { opacity: 0; transform: translateY(18px); } to { opacity: 1; transform: none; } }

  .gate-sigil { position: relative; width: 64px; height: 64px; display: grid; place-items: center; margin-bottom: 4px; }
  .gate-sigil .ring { position: absolute; inset: 0; width: 64px; height: 64px; animation: spin 14s linear infinite; }
  .gate:hover .gate-sigil .ring { animation-duration: 5s; }
  .gate-sigil .glyph { width: 30px; height: 30px; filter: drop-shadow(0 0 8px var(--gg)); transition: transform 0.3s ease; }
  .gate:hover .gate-sigil .glyph { transform: scale(1.12); }
  @keyframes spin { to { transform: rotate(360deg); } }

  .gate-tag { font-size: 8px; letter-spacing: 0.26em; color: var(--gc); }
  .gate-name { font-size: 22px; margin: 0; letter-spacing: 0.04em; color: #f2f6fb; }
  .gate-line { font-size: 11.5px; line-height: 1.55; color: #9aa7b8; margin: 0; flex: 1; }
  .gate-foot { width: 100%; display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-top: 6px; }
  .gate-badge { font-size: 7.5px; letter-spacing: 0.16em; padding: 4px 8px; border-radius: 999px; border: 1px solid rgba(122,160,210,0.2); color: #7f8ea1; }
  .gate-badge.public { border-color: rgba(34,197,94,0.3); color: #4ade80; }
  .gate-badge.locked { border-color: rgba(245,158,11,0.4); color: #fbbf24; background: rgba(245,158,11,0.07); }
  .gate-enter { font-size: 11px; letter-spacing: 0.14em; color: var(--gc); display: inline-flex; align-items: center; gap: 6px; }
  .gate-enter .arr { transition: transform 0.25s ease; }
  .gate:hover .gate-enter .arr { transform: translateX(4px); }
  .gate.operator { background: linear-gradient(160deg, rgba(10,26,20,0.72), rgba(7,11,18,0.92)); }

  /* ── footer ──────────────────────────────────────────────── */
  .l-foot { width: 100%; max-width: 1180px; display: flex; align-items: center; justify-content: space-between; gap: 12px; padding-top: 8px; border-top: 1px solid rgba(122,160,210,0.08); }
  .foot-line { font-size: 8px; letter-spacing: 0.2em; color: rgba(122,160,210,0.4); }
  .foot-waitlist { font: inherit; font-size: 9px; letter-spacing: 0.18em; color: #7aa0d2; background: transparent; border: 1px solid rgba(122,160,210,0.3); border-radius: 999px; padding: 6px 14px; cursor: pointer; transition: border-color 0.2s ease, color 0.2s ease; }
  .foot-waitlist:hover { border-color: rgba(0,229,255,0.5); color: #67e8f9; }

  @media (max-width: 640px) {
    .gates { grid-template-columns: 1fr 1fr; }
    .gate.operator { grid-column: 1 / -1; }
    .l-foot { flex-direction: column; align-items: flex-start; gap: 8px; }
    .edition { display: none; }
  }
  @media (max-width: 420px) { .gates { grid-template-columns: 1fr; } }
  @media (prefers-reduced-motion: reduce) {
    .gate, .intro, .gate-sigil .ring, .title-accent, .grid-floor, .drift i, .conn-dot.live { animation: none; }
    .gate:hover .gate-sheen { animation: none; }
  }
</style>
