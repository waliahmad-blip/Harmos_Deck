<script lang="ts">
  // LANDING — THE THRESHOLD. Five sovereign portals, each a distinct
  // artifact with its own motion and ghost-revealed voice. Bazar, Ask,
  // Verify and Forge open to everyone; Q-Deck answers only to a sovereign
  // key. The house ambient (void, aurora, grid-floor, drifting motes) is
  // preserved untouched. Pure CSS + SVG, zero libraries.
  import { go } from "../lib/router.svelte";
  import { gate } from "../lib/gateState.svelte";
  import { connectionSummary, deckClock } from "../lib/live.svelte";

  const summary = $derived(connectionSummary());
  const clock = $derived.by(() => {
    void deckClock.t;
    const d = new Date();
    return `${String(d.getUTCHours()).padStart(2, "0")}:${String(d.getUTCMinutes()).padStart(2, "0")}:${String(d.getUTCSeconds()).padStart(2, "0")}Z`;
  });

  function enter(id: string, operator = false): void {
    if (operator && !gate.unlocked) { gate.lockOpen = true; return; }
    go("/" + id);
  }
  function key(e: KeyboardEvent, id: string, operator = false): void {
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); enter(id, operator); }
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
      <svg class="brand-mark" viewBox="0 0 64 64" aria-hidden="true"><path d="M16 8v48M48 8v48M16 32h32" stroke="#00e5ff" stroke-width="6" stroke-linecap="round" fill="none"/></svg>
      <div class="brand-text">
        <span class="wordmark font-display">HARMOS <span class="spectral">Q-DECK</span></span>
        <span class="edition mono">SOVEREIGN THRESHOLD · v3.0.0</span>
      </div>
    </div>
    <div class="l-top-right">
      <span class="conn-chip mono" data-tone={summary.tone}><i class="conn-dot" class:live={summary.isLive}></i>{summary.short} · {summary.label}</span>
      <span class="utc mono">{clock}</span>
    </div>
  </header>

  <div class="hero">
    <span class="kicker mono ghost" style="--gd:.05s">CHOOSE YOUR THRESHOLD</span>
    <h1 class="title font-display ghost" style="--gd:.18s">FIVE SOVEREIGN <span class="title-accent">PORTALS</span></h1>
    <p class="sub ghost" style="--gd:.34s">One post-quantum ledger beneath them all. Four open to anyone; the command deck answers only to a sovereign key.</p>
  </div>

  <main class="portals">
    <!-- ══ BAZAR — the gilded arch ══ -->
    <article class="portal p-bazar" role="button" tabindex="0" aria-label="Bazar — browse, post and seal deals in the community square"
             onclick={() => enter("bazar")} onkeydown={(e) => key(e, "bazar")}>
      <div class="art">
        <svg viewBox="0 0 120 150" aria-hidden="true">
          <defs><linearGradient id="bz-g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fde68a"/><stop offset="1" stop-color="#f59e0b"/></linearGradient></defs>
          <path class="bz-arch" d="M22 140 V64 A38 38 0 0 1 98 64 V140" fill="none" stroke="url(#bz-g)" stroke-width="2"/>
          <circle class="bz-lantern" cx="60" cy="40" r="9" fill="#fbbf24"/>
          <g class="bz-orbit"><circle cx="60" cy="20" r="2.4" fill="#fde68a"/><circle cx="92" cy="78" r="2" fill="#f59e0b"/><circle cx="28" cy="78" r="2" fill="#fcd34d"/></g>
          <g class="bz-coin">
            <circle cx="60" cy="86" r="24" fill="none" stroke="url(#bz-g)" stroke-width="2"/>
            <path d="M60 68 L74 77 V95 L60 104 L46 95 V77 Z" fill="none" stroke="#fde68a" stroke-width="1.4"/>
            <path d="M52 82 H68 M52 90 H68" stroke="#f59e0b" stroke-width="1.4"/>
          </g>
        </svg>
      </div>
      <span class="p-tag mono ghost" style="--gd:.5s">MARKET</span>
      <h2 class="p-name font-display ghost" style="--gd:.6s">BAZAR</h2>
      <p class="p-line ghost" style="--gd:.72s">Browse, post and seal deals in the community square — a notary built into every handshake.</p>
      <span class="p-enter mono">ENTER THE SQUARE <i>→</i></span>
    </article>

    <!-- ══ ASK — the oracle iris ══ -->
    <article class="portal p-ask" role="button" tabindex="0" aria-label="Ask — ask anything, get a sealed sourced verdict"
             onclick={() => enter("ask")} onkeydown={(e) => key(e, "ask")}>
      <div class="art">
        <svg viewBox="0 0 120 120" aria-hidden="true">
          <g class="ak-rays" stroke="#00e5ff" stroke-width="1">
            <line x1="60" y1="6" x2="60" y2="20"/><line x1="60" y1="100" x2="60" y2="114"/><line x1="6" y1="60" x2="20" y2="60"/><line x1="100" y1="60" x2="114" y2="60"/>
            <line x1="22" y1="22" x2="32" y2="32"/><line x1="88" y1="88" x2="98" y2="98"/><line x1="98" y1="22" x2="88" y2="32"/><line x1="32" y1="88" x2="22" y2="98"/>
          </g>
          <circle class="ak-iris i3" cx="60" cy="60" r="34" fill="none" stroke="#00e5ff" stroke-width="1" opacity="0.3"/>
          <circle class="ak-iris i2" cx="60" cy="60" r="24" fill="none" stroke="#67e8f9" stroke-width="1.2" opacity="0.5"/>
          <circle class="ak-iris i1" cx="60" cy="60" r="14" fill="none" stroke="#00e5ff" stroke-width="1.6"/>
          <path class="ak-sweep" d="M60 60 L60 26 A34 34 0 0 1 90 50 Z" fill="rgba(0,229,255,0.14)"/>
          <path class="ak-star" d="M60 48 L63 57 L72 60 L63 63 L60 72 L57 63 L48 60 L57 57 Z" fill="#67e8f9"/>
        </svg>
      </div>
      <span class="p-tag mono ghost" style="--gd:.56s">VERDICT</span>
      <h2 class="p-name font-display ghost" style="--gd:.66s">ASK</h2>
      <p class="p-line ghost" style="--gd:.78s">Ask anything. Receive a sealed, sourced verdict — free, no signup, no guesswork.</p>
      <span class="p-enter mono">OPEN THE ORACLE <i>→</i></span>
    </article>

    <!-- ══ VERIFY — the obsidian monolith ══ -->
    <article class="portal p-verify" role="button" tabindex="0" aria-label="Verify — check a receipt's signature, chain and evidence"
             onclick={() => enter("verify")} onkeydown={(e) => key(e, "verify")}>
      <div class="art">
        <svg viewBox="0 0 90 150" aria-hidden="true">
          <defs><linearGradient id="vf-g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0b1622"/><stop offset="1" stop-color="#04080e"/></linearGradient></defs>
          <path d="M30 12 L60 12 L66 140 L24 140 Z" fill="url(#vf-g)" stroke="#67e8f9" stroke-width="1.4"/>
          <rect class="vf-scan" x="24" y="12" width="42" height="3" fill="rgba(103,232,249,0.5)"/>
          <path class="vf-rune r1" d="M38 34 L52 34 M45 28 V40" stroke="#67e8f9" stroke-width="2" stroke-linecap="round"/>
          <path class="vf-rune r2" d="M37 72 H53 M37 78 H53" stroke="#67e8f9" stroke-width="2" stroke-linecap="round"/>
          <path class="vf-rune r3" d="M38 112 L43 118 L53 106" fill="none" stroke="#67e8f9" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
          <ellipse cx="45" cy="146" rx="30" ry="4" fill="rgba(103,232,249,0.12)"/>
        </svg>
      </div>
      <span class="p-tag mono ghost" style="--gd:.62s">PROOF</span>
      <h2 class="p-name font-display ghost" style="--gd:.72s">VERIFY</h2>
      <p class="p-line ghost" style="--gd:.84s">Check any receipt's signature, chain link and evidence root — three runes, reported separately.</p>
      <span class="p-enter mono">RAISE THE MONUMENT <i>→</i></span>
    </article>

    <!-- ══ FORGE — the crucible lattice ══ -->
    <article class="portal p-forge" role="button" tabindex="0" aria-label="Forge — forge SHA-512 and Merkle proofs live in your browser"
             onclick={() => enter("forge")} onkeydown={(e) => key(e, "forge")}>
      <div class="art">
        <svg viewBox="0 0 120 140" aria-hidden="true">
          <g stroke="#a855f7" stroke-width="1.2" opacity="0.6">
            <line x1="60" y1="22" x2="36" y2="56"/><line x1="60" y1="22" x2="84" y2="56"/>
            <line x1="36" y1="56" x2="24" y2="90"/><line x1="36" y1="56" x2="48" y2="90"/><line x1="84" y1="56" x2="72" y2="90"/><line x1="84" y1="56" x2="96" y2="90"/>
          </g>
          <g fill="#c084fc">
            <circle class="fg-node n0" cx="60" cy="22" r="4"/><circle class="fg-node n1" cx="36" cy="56" r="3.4"/><circle class="fg-node n2" cx="84" cy="56" r="3.4"/>
            <circle class="fg-node n3" cx="24" cy="90" r="3"/><circle class="fg-node n4" cx="48" cy="90" r="3"/><circle class="fg-node n5" cx="72" cy="90" r="3"/><circle class="fg-node n6" cx="96" cy="90" r="3"/>
          </g>
          <path d="M34 108 H86 L78 128 H42 Z" fill="none" stroke="#a855f7" stroke-width="1.6"/>
          <ellipse class="fg-glow" cx="60" cy="112" rx="22" ry="5" fill="rgba(168,85,247,0.4)"/>
          <circle class="fg-ember e1" cx="52" cy="110" r="2" fill="#e9d5ff"/><circle class="fg-ember e2" cx="60" cy="112" r="1.6" fill="#c084fc"/><circle class="fg-ember e3" cx="68" cy="110" r="2" fill="#e9d5ff"/>
        </svg>
      </div>
      <span class="p-tag mono ghost" style="--gd:.68s">PRIMITIVES</span>
      <h2 class="p-name font-display ghost" style="--gd:.78s">FORGE</h2>
      <p class="p-line ghost" style="--gd:.9s">Forge SHA-512 digests and Merkle proofs live, in your own browser — see the math yourself.</p>
      <span class="p-enter mono">LIGHT THE CRUCIBLE <i>→</i></span>
    </article>

    <!-- ══ Q-DECK — the command hex ══ -->
    <article class="portal p-qdeck" class:locked={!gate.unlocked} role="button" tabindex="0" aria-label="Q-Deck — the sovereign command console"
             onclick={() => enter("cockpit", true)} onkeydown={(e) => key(e, "cockpit", true)}>
      <div class="art">
        <svg viewBox="0 0 120 120" aria-hidden="true">
          <polygon class="qd-hex" points="60,12 102,36 102,84 60,108 18,84 18,36" fill="none" stroke="#22c55e" stroke-width="1.6" stroke-dasharray="7 9"/>
          <polygon points="60,26 90,43 90,77 60,94 30,77 30,43" fill="rgba(34,197,94,0.06)" stroke="#22c55e" stroke-width="1" opacity="0.5"/>
          <path class="qd-h" d="M46 42 V78 M74 42 V78 M46 60 H74" stroke="#4ade80" stroke-width="4" stroke-linecap="round" fill="none"/>
          <g fill="#22c55e"><circle class="qd-dot d1" cx="60" cy="20" r="2"/><circle class="qd-dot d2" cx="96" cy="60" r="2"/><circle class="qd-dot d3" cx="60" cy="100" r="2"/><circle class="qd-dot d4" cx="24" cy="60" r="2"/></g>
        </svg>
      </div>
      <span class="p-tag mono ghost" style="--gd:.74s">OPERATOR</span>
      <h2 class="p-name font-display ghost" style="--gd:.84s">Q-DECK</h2>
      <p class="p-line ghost" style="--gd:.96s">The sovereign command console — every plane, one quorum, sealed behind your key.</p>
      <span class="p-lock mono" class:open={gate.unlocked}>{gate.unlocked ? "◈ UNLOCKED" : "◈ SOVEREIGN LOCK"}</span>
      <span class="p-enter mono">{gate.unlocked ? "ENTER THE DECK" : "UNLOCK TO ENTER"} <i>→</i></span>
    </article>
  </main>

  <footer class="l-foot">
    <span class="foot-line mono">POST-QUANTUM · SECRETLESS VERIFICATION · ZERO CLOUD</span>
    <button class="foot-waitlist mono" data-nav onclick={() => go("/waitlist")} type="button">JOIN THE WAITLIST →</button>
  </footer>
</div>

<style>
  .landing { position: relative; min-height: 100vh; background: #020406; color: #e8ecf1; overflow-x: hidden; display: flex; flex-direction: column; align-items: center; gap: clamp(12px, 2vh, 22px); padding: 18px clamp(16px, 4vw, 56px) 14px; z-index: 0; }

  /* ── house ambient — preserved verbatim ───────────────────── */
  .aurora { position: fixed; inset: -20%; pointer-events: none; z-index: 0; filter: blur(90px); background:
    radial-gradient(38% 30% at 18% 22%, rgba(0,229,255,0.10), transparent 70%),
    radial-gradient(34% 28% at 82% 26%, rgba(168,85,247,0.10), transparent 70%),
    radial-gradient(40% 32% at 50% 92%, rgba(245,158,11,0.07), transparent 70%); }
  .grid-floor { position: fixed; left: -20%; right: -20%; bottom: -6%; height: 46vh; pointer-events: none; z-index: 0; transform: perspective(340px) rotateX(62deg); transform-origin: bottom; background:
    linear-gradient(rgba(0,229,255,0.05) 1px, transparent 1px) 0 0 / 100% 34px,
    linear-gradient(90deg, rgba(0,229,255,0.05) 1px, transparent 1px) 0 0 / 34px 100%;
    mask-image: linear-gradient(to top, rgba(0,0,0,0.9), transparent 85%); -webkit-mask-image: linear-gradient(to top, rgba(0,0,0,0.9), transparent 85%);
    animation: floor-slide 7s linear infinite; }
  @keyframes floor-slide { to { background-position: 0 34px, 0 0; } }
  .drift { position: fixed; inset: 0; pointer-events: none; z-index: 0; }
  .drift i { position: absolute; left: var(--dx); top: var(--dy); width: 2px; height: 2px; border-radius: 50%; background: rgba(140,200,255,0.5); box-shadow: 0 0 6px rgba(0,229,255,0.6); animation: rise var(--ds) linear infinite; animation-delay: var(--dd); opacity: 0; }
  @keyframes rise { 0% { transform: translateY(0); opacity: 0; } 12% { opacity: 0.8; } 88% { opacity: 0.5; } 100% { transform: translateY(-42vh); opacity: 0; } }
  .landing > *:not(.aurora):not(.grid-floor):not(.drift) { position: relative; z-index: 2; }
  .mono { font-family: 'JetBrains Mono', monospace; }
  .font-display { font-family: 'Orbitron', sans-serif; }

  /* ── ghost reveal ─────────────────────────────────────────── */
  .ghost { animation: ghost-in 1.2s cubic-bezier(0.2,0.7,0.1,1) both; animation-delay: var(--gd, 0s); }
  @keyframes ghost-in { 0% { opacity: 0; filter: blur(14px); transform: translateY(10px); } 60% { opacity: 0.7; filter: blur(4px); } 100% { opacity: 1; filter: blur(0); transform: none; } }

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

  /* ── hero ────────────────────────────────────────────────── */
  .hero { text-align: center; display: flex; flex-direction: column; align-items: center; gap: 10px; }
  .kicker { font-size: 10px; letter-spacing: 0.34em; color: #67e8f9; }
  .title { font-size: clamp(28px, 5vw, 54px); margin: 0; letter-spacing: 0.03em; }
  .title-accent { background: linear-gradient(92deg, #00e5ff, #a855f7, #f59e0b, #00e5ff); background-size: 220% 100%; -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent; animation: sheen 7s linear infinite; }
  @keyframes sheen { to { background-position: 220% 0; } }
  .sub { font-size: 13px; line-height: 1.6; color: #9aa7b8; margin: 0; max-width: 62ch; }

  /* ── portal gallery ──────────────────────────────────────── */
  .portals { width: 100%; max-width: 1240px; flex: 1; display: grid; grid-template-columns: repeat(5, 1fr); gap: clamp(12px, 1.4vw, 20px); align-items: end; padding: clamp(8px, 2vh, 22px) 0; }
  .portal { position: relative; overflow: hidden; cursor: pointer; display: flex; flex-direction: column; align-items: center; text-align: center; gap: 8px; padding: 22px 16px 18px; min-height: 330px;
    background: linear-gradient(165deg, rgba(13,20,32,0.66), rgba(5,9,15,0.92)); border: 1px solid rgba(122,160,210,0.12); backdrop-filter: blur(14px);
    box-shadow: inset 0 0 40px rgba(0,0,0,0.35), 0 10px 30px rgba(0,0,0,0.35);
    transition: transform 0.35s cubic-bezier(0.2,0.7,0.1,1), border-color 0.35s ease, box-shadow 0.35s ease; }
  .portal::after { content: ""; position: absolute; inset: 0; pointer-events: none; opacity: 0; transition: opacity 0.4s ease; background: radial-gradient(60% 40% at 50% 0%, var(--pg), transparent 70%); }
  .portal:hover, .portal:focus-visible { transform: translateY(-10px); outline: none; border-color: var(--pc); box-shadow: 0 24px 60px var(--pg), inset 0 0 30px color-mix(in srgb, var(--pc) 10%, transparent); }
  .portal:hover::after, .portal:focus-visible::after { opacity: 1; }
  .art { width: 100%; height: 150px; display: grid; place-items: center; }
  .art svg { width: auto; height: 150px; overflow: visible; }
  .p-tag { font-size: 8px; letter-spacing: 0.28em; color: var(--pc); }
  .p-name { font-size: 21px; margin: 0; letter-spacing: 0.05em; color: #f2f6fb; text-shadow: 0 0 22px var(--pg); }
  .p-line { font-size: 10.5px; line-height: 1.55; color: #93a1b3; margin: 0; flex: 1; }
  .p-enter { font-size: 8.5px; letter-spacing: 0.18em; color: var(--pc); display: inline-flex; align-items: center; gap: 6px; margin-top: 4px; }
  .p-enter i { font-style: normal; transition: transform 0.25s ease; }
  .portal:hover .p-enter i { transform: translateX(5px); }
  .p-lock { font-size: 7.5px; letter-spacing: 0.16em; padding: 3px 9px; border-radius: 999px; border: 1px solid rgba(245,158,11,0.4); color: #fbbf24; background: rgba(245,158,11,0.07); }
  .p-lock.open { border-color: rgba(34,197,94,0.4); color: #4ade80; background: rgba(34,197,94,0.07); }

  /* BAZAR — gilded arch */
  .p-bazar { --pc: #f59e0b; --pg: rgba(245,158,11,0.3); border-radius: 70px 70px 16px 16px; }
  .bz-coin { transform-origin: 60px 86px; animation: bz-spin 12s linear infinite; }
  .bz-orbit { transform-origin: 60px 78px; animation: bz-spin 8s linear infinite reverse; }
  .bz-lantern { animation: bz-flicker 2.4s ease-in-out infinite; filter: drop-shadow(0 0 8px #f59e0b); }
  .bz-arch { stroke-dasharray: 320; stroke-dashoffset: 320; animation: bz-draw 2s ease forwards .3s; }
  @keyframes bz-spin { to { transform: rotate(360deg); } }
  @keyframes bz-flicker { 0%,100% { opacity: 0.9; } 45% { opacity: 0.5; } 70% { opacity: 1; } }
  @keyframes bz-draw { to { stroke-dashoffset: 0; } }
  .portal:hover .bz-coin { animation-duration: 4s; }

  /* ASK — oracle iris */
  .p-ask { --pc: #00e5ff; --pg: rgba(0,229,255,0.3); border-radius: 16px; }
  .ak-iris { transform-origin: 60px 60px; }
  .ak-iris.i1 { animation: ak-pulse 2.6s ease-in-out infinite; }
  .ak-iris.i2 { animation: ak-pulse 2.6s ease-in-out infinite .3s; }
  .ak-iris.i3 { animation: ak-pulse 2.6s ease-in-out infinite .6s; }
  .ak-sweep { transform-origin: 60px 60px; animation: ak-spin 4s linear infinite; }
  .ak-rays { animation: ak-rays 3s ease-in-out infinite; }
  .ak-star { transform-origin: 60px 60px; animation: ak-star 2.6s ease-in-out infinite; filter: drop-shadow(0 0 6px #00e5ff); }
  @keyframes ak-pulse { 0%,100% { transform: scale(1); opacity: 0.5; } 50% { transform: scale(1.12); opacity: 1; } }
  @keyframes ak-spin { to { transform: rotate(360deg); } }
  @keyframes ak-rays { 0%,100% { opacity: 0.3; } 50% { opacity: 0.9; } }
  @keyframes ak-star { 0%,100% { transform: scale(1) rotate(0); } 50% { transform: scale(1.2) rotate(45deg); } }
  .portal:hover .ak-sweep { animation-duration: 1.6s; }

  /* VERIFY — obsidian monolith */
  .p-verify { --pc: #67e8f9; --pg: rgba(103,232,249,0.3); border-radius: 10px; min-height: 360px; }
  .vf-scan { animation: vf-scan 3.4s ease-in-out infinite; }
  .vf-rune { opacity: 0.2; filter: drop-shadow(0 0 5px #67e8f9); }
  .vf-rune.r1 { animation: vf-ignite 3.4s ease-in-out infinite; }
  .vf-rune.r2 { animation: vf-ignite 3.4s ease-in-out infinite .5s; }
  .vf-rune.r3 { animation: vf-ignite 3.4s ease-in-out infinite 1s; }
  @keyframes vf-scan { 0% { transform: translateY(0); opacity: 0; } 15% { opacity: 0.8; } 85% { opacity: 0.8; } 100% { transform: translateY(126px); opacity: 0; } }
  @keyframes vf-ignite { 0%,20% { opacity: 0.2; } 35%,80% { opacity: 1; } 100% { opacity: 0.2; } }

  /* FORGE — crucible lattice */
  .p-forge { --pc: #a855f7; --pg: rgba(168,85,247,0.3); border-radius: 16px 16px 26px 26px; }
  .fg-node { animation: fg-pulse 2.2s ease-in-out infinite; filter: drop-shadow(0 0 5px #a855f7); }
  .fg-node.n1 { animation-delay: .2s; } .fg-node.n2 { animation-delay: .4s; } .fg-node.n3 { animation-delay: .6s; }
  .fg-node.n4 { animation-delay: .8s; } .fg-node.n5 { animation-delay: 1s; } .fg-node.n6 { animation-delay: 1.2s; }
  .fg-glow { animation: fg-glow 2s ease-in-out infinite; }
  .fg-ember { animation: fg-rise 2.4s ease-in infinite; }
  .fg-ember.e2 { animation-delay: .8s; } .fg-ember.e3 { animation-delay: 1.5s; }
  @keyframes fg-pulse { 0%,100% { opacity: 0.5; } 50% { opacity: 1; } }
  @keyframes fg-glow { 0%,100% { opacity: 0.4; } 50% { opacity: 0.9; } }
  @keyframes fg-rise { 0% { transform: translateY(0); opacity: 0; } 20% { opacity: 1; } 100% { transform: translateY(-46px); opacity: 0; } }

  /* Q-DECK — command hex */
  .p-qdeck { --pc: #22c55e; --pg: rgba(34,197,94,0.3); border-radius: 16px; background: linear-gradient(165deg, rgba(10,26,20,0.66), rgba(5,9,15,0.92)); }
  .qd-hex { transform-origin: 60px 60px; animation: qd-spin 16s linear infinite; }
  .qd-h { filter: drop-shadow(0 0 8px rgba(34,197,94,0.6)); animation: qd-breathe 3s ease-in-out infinite; }
  .qd-dot { animation: qd-dot 2s ease-in-out infinite; }
  .qd-dot.d2 { animation-delay: .5s; } .qd-dot.d3 { animation-delay: 1s; } .qd-dot.d4 { animation-delay: 1.5s; }
  @keyframes qd-spin { to { transform: rotate(360deg); } }
  @keyframes qd-breathe { 0%,100% { opacity: 0.8; } 50% { opacity: 1; } }
  @keyframes qd-dot { 0%,100% { opacity: 0.3; } 50% { opacity: 1; } }
  .portal:hover .qd-hex { animation-duration: 6s; }

  /* ── footer ──────────────────────────────────────────────── */
  .l-foot { width: 100%; max-width: 1240px; display: flex; align-items: center; justify-content: space-between; gap: 12px; padding-top: 8px; border-top: 1px solid rgba(122,160,210,0.08); }
  .foot-line { font-size: 8px; letter-spacing: 0.2em; color: rgba(122,160,210,0.4); }
  .foot-waitlist { font: inherit; font-size: 9px; letter-spacing: 0.18em; color: #7aa0d2; background: transparent; border: 1px solid rgba(122,160,210,0.3); border-radius: 999px; padding: 6px 14px; cursor: pointer; transition: border-color 0.2s, color 0.2s; }
  .foot-waitlist:hover { border-color: rgba(0,229,255,0.5); color: #67e8f9; }

  @media (max-width: 1080px) { .portals { grid-template-columns: repeat(3, 1fr); } .p-qdeck { grid-column: span 3; min-height: 300px; } }
  @media (max-width: 720px) { .portals { grid-template-columns: 1fr 1fr; } .p-qdeck { grid-column: span 2; } .p-verify { min-height: 330px; } }
  @media (max-width: 460px) { .portals { grid-template-columns: 1fr; } .p-qdeck { grid-column: span 1; } .edition { display: none; } .l-foot { flex-direction: column; align-items: flex-start; gap: 8px; } }
  @media (prefers-reduced-motion: reduce) {
    .ghost, .bz-coin, .bz-orbit, .bz-lantern, .bz-arch, .ak-iris, .ak-sweep, .ak-rays, .ak-star,
    .vf-scan, .vf-rune, .fg-node, .fg-glow, .fg-ember, .qd-hex, .qd-h, .qd-dot, .title-accent, .grid-floor, .drift i, .conn-dot.live { animation: none; }
    .ghost { opacity: 1; filter: none; transform: none; } .bz-arch { stroke-dashoffset: 0; } .vf-rune { opacity: 1; }
  }
</style>
