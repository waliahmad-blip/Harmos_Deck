<script lang="ts">
  // LANDING — THE THRESHOLD. Five sovereign portals, each a distinct
  // artifact with its own motion, silhouette, and ghost-revealed voice,
  // anchored to a shared post-quantum ledger bus beneath. Bazar, Ask,
  // Verify and Forge open to everyone; Q-Deck answers only to a sovereign
  // key. House ambient (void, aurora, grid-floor, drifting motes) preserved
  // untouched. Pure CSS + SVG, zero libraries.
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

  function onWindowKey(e: KeyboardEvent): void {
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    const t = e.target;
    if (t instanceof HTMLElement && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.isContentEditable)) return;
    if (e.key === "1") { e.preventDefault(); enter("bazar"); }
    else if (e.key === "2") { e.preventDefault(); enter("ask"); }
    else if (e.key === "3") { e.preventDefault(); enter("verify"); }
    else if (e.key === "4") { e.preventDefault(); enter("forge"); }
    else if (e.key === "5") { e.preventDefault(); enter("cockpit", true); }
  }

  function trackPointer(e: PointerEvent): void {
    const el = e.currentTarget as HTMLElement;
    const rect = el.getBoundingClientRect();
    el.style.setProperty("--mx", `${((e.clientX - rect.left) / rect.width) * 100}%`);
    el.style.setProperty("--my", `${((e.clientY - rect.top) / rect.height) * 100}%`);
  }
</script>

<svelte:window onkeydown={onWindowKey} />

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
      <div class="brand-badge" aria-hidden="true">
        <svg class="brand-mark" viewBox="0 0 64 64">
          <polygon points="32,4 58,18 58,46 32,60 6,46 6,18" fill="none" stroke="rgba(0,229,255,0.28)" stroke-width="1.5"/>
          <path d="M20 14v36M44 14v36M20 32h24" stroke="#00e5ff" stroke-width="5.5" stroke-linecap="round" fill="none"/>
        </svg>
      </div>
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

  <section class="hero">
    <div class="kicker-row ghost" style="--gd:.04s">
      <span class="kicker-rule" aria-hidden="true"></span>
      <span class="kicker mono">◈ CHOOSE YOUR THRESHOLD ◈</span>
      <span class="kicker-rule" aria-hidden="true"></span>
    </div>
    <h1 class="title font-display ghost" style="--gd:.16s">FIVE SOVEREIGN <span class="title-accent">PORTALS</span></h1>
    <p class="sub ghost" style="--gd:.3s">One post-quantum ledger beneath them all. Four open to anyone; the command deck answers only to a sovereign key.</p>
    <div class="proto-strip mono ghost" style="--gd:.42s" aria-hidden="true">
      <span>ML-DSA-87 SIGNATURES</span>
      <i>◇</i>
      <span>SHA-512 MERKLE PROOFS</span>
      <i>◇</i>
      <span>SEALED VERDICTS</span>
      <i>◇</i>
      <span>ZERO-CLOUD VERIFICATION</span>
    </div>
  </section>

  <main class="threshold-stage">
    <div class="portals">
      <!-- ══ 01 BAZAR — the gilded arch ══ -->
      <article class="portal p-bazar" role="button" tabindex="0"
               aria-label="Bazar — browse, post and seal deals in the community square"
               onpointermove={trackPointer}
               onclick={() => enter("bazar")} onkeydown={(e) => key(e, "bazar")}>
        <div class="p-meta mono">
          <span class="p-idx">01 // ESCROW</span>
          <kbd class="p-key">1</kbd>
        </div>
        <div class="art">
          <svg viewBox="0 0 120 150" aria-hidden="true">
            <defs>
              <linearGradient id="bz-g" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0" stop-color="#fef3c7"/>
                <stop offset="0.5" stop-color="#fbbf24"/>
                <stop offset="1" stop-color="#d97706"/>
              </linearGradient>
              <radialGradient id="bz-halo" cx="50%" cy="30%" r="50%">
                <stop offset="0" stop-color="rgba(251,191,36,0.35)"/>
                <stop offset="1" stop-color="rgba(245,158,11,0)"/>
              </radialGradient>
            </defs>
            <circle cx="60" cy="52" r="46" fill="url(#bz-halo)"/>
            <path class="bz-arch" d="M20 142 V64 A40 40 0 0 1 100 64 V142" fill="none" stroke="url(#bz-g)" stroke-width="2"/>
            <path d="M27 142 V66 A33 33 0 0 1 93 66 V142" fill="none" stroke="rgba(253,230,138,0.28)" stroke-width="1" stroke-dasharray="3 3"/>
            <polygon points="60,16 65,23 60,30 55,23" fill="#fde68a"/>
            <line x1="60" y1="30" x2="60" y2="38" stroke="#fde68a" stroke-width="1.2"/>
            <circle class="bz-lantern" cx="60" cy="43" r="6.5" fill="#fbbf24"/>
            <g class="bz-orbit">
              <circle cx="60" cy="18" r="2.2" fill="#fef3c7"/>
              <circle cx="94" cy="82" r="2" fill="#f59e0b"/>
              <circle cx="26" cy="82" r="2" fill="#fcd34d"/>
            </g>
            <g class="bz-coin">
              <circle cx="60" cy="90" r="24" fill="rgba(245,158,11,0.06)" stroke="url(#bz-g)" stroke-width="1.8"/>
              <circle cx="60" cy="90" r="19" fill="none" stroke="rgba(253,230,138,0.35)" stroke-width="0.9"/>
              <path d="M60 73 L74 81.5 V98.5 L60 107 L46 98.5 V81.5 Z" fill="none" stroke="#fde68a" stroke-width="1.4"/>
              <path d="M52 86 H68 M52 94 H68" stroke="#f59e0b" stroke-width="1.5" stroke-linecap="round"/>
            </g>
            <line x1="14" y1="142" x2="106" y2="142" stroke="rgba(245,158,11,0.4)" stroke-width="1.2"/>
          </svg>
        </div>
        <span class="p-tag mono ghost" style="--gd:.5s">MARKET</span>
        <h2 class="p-name font-display ghost" style="--gd:.6s">BAZAR</h2>
        <p class="p-line ghost" style="--gd:.72s">Browse, post and seal deals in the community square — a notary built into every handshake.</p>
        <span class="p-spec mono">PUBLIC SQUARE · NOTARIZED</span>
        <span class="p-enter mono">ENTER THE SQUARE <i>→</i></span>
        <span class="p-socket" aria-hidden="true"></span>
      </article>

      <!-- ══ 02 ASK — the oracle iris ══ -->
      <article class="portal p-ask" role="button" tabindex="0"
               aria-label="Ask — ask anything, get a sealed sourced verdict"
               onpointermove={trackPointer}
               onclick={() => enter("ask")} onkeydown={(e) => key(e, "ask")}>
        <div class="p-meta mono">
          <span class="p-idx">02 // ORACLE</span>
          <kbd class="p-key">2</kbd>
        </div>
        <div class="art">
          <svg viewBox="0 0 120 120" aria-hidden="true">
            <defs>
              <radialGradient id="ak-glow" cx="50%" cy="50%" r="50%">
                <stop offset="0" stop-color="rgba(0,229,255,0.28)"/>
                <stop offset="1" stop-color="rgba(0,229,255,0)"/>
              </radialGradient>
            </defs>
            <circle cx="60" cy="60" r="48" fill="url(#ak-glow)"/>
            <g class="ak-rays" stroke="#00e5ff" stroke-width="1.1" stroke-linecap="round">
              <line x1="60" y1="5" x2="60" y2="18"/><line x1="60" y1="102" x2="60" y2="115"/>
              <line x1="5" y1="60" x2="18" y2="60"/><line x1="102" y1="60" x2="115" y2="60"/>
              <line x1="21" y1="21" x2="30" y2="30"/><line x1="90" y1="90" x2="99" y2="99"/>
              <line x1="99" y1="21" x2="90" y2="30"/><line x1="30" y1="90" x2="21" y2="99"/>
            </g>
            <circle cx="60" cy="60" r="42" fill="none" stroke="rgba(0,229,255,0.22)" stroke-width="1" stroke-dasharray="2 6"/>
            <circle class="ak-iris i3" cx="60" cy="60" r="34" fill="none" stroke="#00e5ff" stroke-width="1" opacity="0.35"/>
            <circle class="ak-iris i2" cx="60" cy="60" r="24" fill="none" stroke="#67e8f9" stroke-width="1.3" opacity="0.55"/>
            <circle class="ak-iris i1" cx="60" cy="60" r="14" fill="none" stroke="#00e5ff" stroke-width="1.6"/>
            <path class="ak-sweep" d="M60 60 L60 26 A34 34 0 0 1 90 50 Z" fill="rgba(0,229,255,0.18)"/>
            <path class="ak-star" d="M60 47 L63.2 56.8 L73 60 L63.2 63.2 L60 73 L56.8 63.2 L47 60 L56.8 56.8 Z" fill="#a5f3fc"/>
          </svg>
        </div>
        <span class="p-tag mono ghost" style="--gd:.56s">VERDICT</span>
        <h2 class="p-name font-display ghost" style="--gd:.66s">ASK</h2>
        <p class="p-line ghost" style="--gd:.78s">Ask anything. Receive a sealed, sourced verdict — free, no signup, no guesswork.</p>
        <span class="p-spec mono">OPEN ACCESS · SOURCED</span>
        <span class="p-enter mono">OPEN THE ORACLE <i>→</i></span>
        <span class="p-socket" aria-hidden="true"></span>
      </article>

      <!-- ══ 03 VERIFY — the obsidian monolith (center keystone) ══ -->
      <article class="portal p-verify" role="button" tabindex="0"
               aria-label="Verify — check a receipt's signature, chain and evidence"
               onpointermove={trackPointer}
               onclick={() => enter("verify")} onkeydown={(e) => key(e, "verify")}>
        <div class="p-meta mono">
          <span class="p-idx">03 // KEYSTONE</span>
          <kbd class="p-key">3</kbd>
        </div>
        <div class="art">
          <svg viewBox="0 0 100 156" aria-hidden="true">
            <defs>
              <linearGradient id="vf-g" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0" stop-color="#102336"/>
                <stop offset="0.55" stop-color="#07101a"/>
                <stop offset="1" stop-color="#03070c"/>
              </linearGradient>
              <linearGradient id="vf-beam" x1="0" y1="0" x2="1" y2="0">
                <stop offset="0" stop-color="rgba(103,232,249,0)"/>
                <stop offset="0.5" stop-color="rgba(103,232,249,0.85)"/>
                <stop offset="1" stop-color="rgba(103,232,249,0)"/>
              </linearGradient>
            </defs>
            <!-- Obelisk silhouette -->
            <path d="M50 6 L66 18 L73 142 L27 142 L34 18 Z" fill="url(#vf-g)" stroke="#67e8f9" stroke-width="1.4"/>
            <path d="M50 13 L61 22 L66 138 L34 138 L39 22 Z" fill="none" stroke="rgba(103,232,249,0.22)" stroke-width="0.9"/>
            <!-- Laser scan bar -->
            <rect class="vf-scan" x="26" y="16" width="48" height="3.5" rx="1.5" fill="url(#vf-beam)"/>
            <!-- Three cryptographic runes -->
            <g class="vf-rune r1">
              <circle cx="50" cy="42" r="10" fill="none" stroke="rgba(103,232,249,0.3)" stroke-width="1"/>
              <path d="M43 42 H57 M50 35 V49" stroke="#67e8f9" stroke-width="2" stroke-linecap="round"/>
            </g>
            <g class="vf-rune r2">
              <circle cx="50" cy="78" r="10" fill="none" stroke="rgba(103,232,249,0.3)" stroke-width="1"/>
              <path d="M42 75 H58 M42 81 H58" stroke="#67e8f9" stroke-width="2" stroke-linecap="round"/>
            </g>
            <g class="vf-rune r3">
              <circle cx="50" cy="114" r="10" fill="none" stroke="rgba(103,232,249,0.3)" stroke-width="1"/>
              <path d="M44 114 L48.5 119 L57 109" fill="none" stroke="#67e8f9" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/>
            </g>
            <!-- Holographic base plinth -->
            <ellipse cx="50" cy="149" rx="34" ry="4.5" fill="rgba(103,232,249,0.16)" stroke="rgba(103,232,249,0.35)" stroke-width="0.8"/>
          </svg>
        </div>
        <span class="p-tag mono ghost" style="--gd:.62s">PROOF</span>
        <h2 class="p-name font-display ghost" style="--gd:.72s">VERIFY</h2>
        <p class="p-line ghost" style="--gd:.84s">Check any receipt's signature, chain link and evidence root — three runes, reported separately.</p>
        <span class="p-spec mono">3-RUNE AUDIT · DETERMINISTIC</span>
        <span class="p-enter mono">RAISE THE MONUMENT <i>→</i></span>
        <span class="p-socket" aria-hidden="true"></span>
      </article>

      <!-- ══ 04 FORGE — the crucible lattice ══ -->
      <article class="portal p-forge" role="button" tabindex="0"
               aria-label="Forge — forge SHA-512 and Merkle proofs live in your browser"
               onpointermove={trackPointer}
               onclick={() => enter("forge")} onkeydown={(e) => key(e, "forge")}>
        <div class="p-meta mono">
          <span class="p-idx">04 // CRUCIBLE</span>
          <kbd class="p-key">4</kbd>
        </div>
        <div class="art">
          <svg viewBox="0 0 120 144" aria-hidden="true">
            <defs>
              <radialGradient id="fg-hearth" cx="50%" cy="80%" r="45%">
                <stop offset="0" stop-color="rgba(168,85,247,0.45)"/>
                <stop offset="1" stop-color="rgba(168,85,247,0)"/>
              </radialGradient>
            </defs>
            <circle cx="60" cy="112" r="42" fill="url(#fg-hearth)"/>
            <!-- Merkle tree edges -->
            <g stroke="#a855f7" stroke-width="1.3" opacity="0.65">
              <line x1="60" y1="20" x2="36" y2="54"/><line x1="60" y1="20" x2="84" y2="54"/>
              <line x1="36" y1="54" x2="22" y2="88"/><line x1="36" y1="54" x2="48" y2="88"/>
              <line x1="84" y1="54" x2="72" y2="88"/><line x1="84" y1="54" x2="98" y2="88"/>
            </g>
            <!-- Root crown ring -->
            <circle cx="60" cy="20" r="8" fill="none" stroke="rgba(192,132,252,0.4)" stroke-width="1"/>
            <!-- Merkle nodes -->
            <g fill="#d8b4fe">
              <circle class="fg-node n0" cx="60" cy="20" r="4.2"/>
              <circle class="fg-node n1" cx="36" cy="54" r="3.5"/><circle class="fg-node n2" cx="84" cy="54" r="3.5"/>
              <circle class="fg-node n3" cx="22" cy="88" r="3"/><circle class="fg-node n4" cx="48" cy="88" r="3"/>
              <circle class="fg-node n5" cx="72" cy="88" r="3"/><circle class="fg-node n6" cx="98" cy="88" r="3"/>
            </g>
            <!-- Crucible vessel -->
            <path d="M30 108 H90 L80 132 H40 Z" fill="rgba(168,85,247,0.1)" stroke="#a855f7" stroke-width="1.6" stroke-linejoin="round"/>
            <line x1="25" y1="108" x2="95" y2="108" stroke="#c084fc" stroke-width="1.6" stroke-linecap="round"/>
            <ellipse class="fg-glow" cx="60" cy="113" rx="24" ry="5" fill="rgba(192,132,252,0.5)"/>
            <circle class="fg-ember e1" cx="50" cy="110" r="2" fill="#f3e8ff"/>
            <circle class="fg-ember e2" cx="60" cy="112" r="1.8" fill="#c084fc"/>
            <circle class="fg-ember e3" cx="70" cy="110" r="2" fill="#f3e8ff"/>
          </svg>
        </div>
        <span class="p-tag mono ghost" style="--gd:.68s">PRIMITIVES</span>
        <h2 class="p-name font-display ghost" style="--gd:.78s">FORGE</h2>
        <p class="p-line ghost" style="--gd:.9s">Forge SHA-512 digests and Merkle proofs live, in your own browser — see the math yourself.</p>
        <span class="p-spec mono">CLIENT-SIDE · ZERO TRUST</span>
        <span class="p-enter mono">LIGHT THE CRUCIBLE <i>→</i></span>
        <span class="p-socket" aria-hidden="true"></span>
      </article>

      <!-- ══ 05 Q-DECK — the command hex ══ -->
      <article class="portal p-qdeck" class:locked={!gate.unlocked} role="button" tabindex="0"
               aria-label="Q-Deck — the sovereign command console"
               onpointermove={trackPointer}
               onclick={() => enter("cockpit", true)} onkeydown={(e) => key(e, "cockpit", true)}>
        <div class="p-meta mono">
          <span class="p-idx">05 // QUORUM</span>
          <kbd class="p-key">5</kbd>
        </div>
        <div class="art">
          <svg viewBox="0 0 120 120" aria-hidden="true">
            <defs>
              <radialGradient id="qd-aura" cx="50%" cy="50%" r="50%">
                <stop offset="0" stop-color="rgba(34,197,94,0.28)"/>
                <stop offset="1" stop-color="rgba(34,197,94,0)"/>
              </radialGradient>
            </defs>
            <circle cx="60" cy="60" r="48" fill="url(#qd-aura)"/>
            <polygon class="qd-hex" points="60,10 104,35 104,85 60,110 16,85 16,35" fill="none" stroke="#22c55e" stroke-width="1.6" stroke-dasharray="7 8"/>
            <polygon class="qd-hex-inner" points="60,24 91,42 91,78 60,96 29,78 29,42" fill="rgba(34,197,94,0.07)" stroke="#4ade80" stroke-width="1.1" opacity="0.65"/>
            <path class="qd-h" d="M46 42 V78 M74 42 V78 M46 60 H74" stroke="#86efac" stroke-width="4.2" stroke-linecap="round" fill="none"/>
            <g fill="#4ade80">
              <circle class="qd-dot d1" cx="60" cy="18" r="2.3"/><circle class="qd-dot d2" cx="98" cy="60" r="2.3"/>
              <circle class="qd-dot d3" cx="60" cy="102" r="2.3"/><circle class="qd-dot d4" cx="22" cy="60" r="2.3"/>
            </g>
          </svg>
        </div>
        <span class="p-tag mono ghost" style="--gd:.74s">OPERATOR</span>
        <h2 class="p-name font-display ghost" style="--gd:.84s">Q-DECK</h2>
        <p class="p-line ghost" style="--gd:.96s">The sovereign command console — every plane, one quorum, sealed behind your key.</p>
        <span class="p-lock mono" class:open={gate.unlocked}>{gate.unlocked ? "◈ KEY ACTIVE · UNLOCKED" : "◈ SOVEREIGN LOCK"}</span>
        <span class="p-enter mono">{gate.unlocked ? "ENTER THE DECK" : "UNLOCK TO ENTER"} <i>→</i></span>
        <span class="p-socket" aria-hidden="true"></span>
      </article>
    </div>

    <!-- Shared Post-Quantum Ledger Conduit beneath all five portals -->
    <div class="ledger-bus" aria-hidden="true">
      <div class="bus-track">
        <span class="bus-pulse p1"></span>
        <span class="bus-pulse p2"></span>
      </div>
      <div class="bus-nodes">
        <span class="b-node n-bazar"></span>
        <span class="b-node n-ask"></span>
        <span class="b-node n-verify"></span>
        <span class="b-node n-forge"></span>
        <span class="b-node n-qdeck"></span>
      </div>
    </div>
  </main>

  <footer class="l-foot">
    <div class="foot-left mono">
      <span class="foot-line">POST-QUANTUM · SECRETLESS VERIFICATION · ZERO CLOUD</span>
      <span class="foot-hint">SHORTCUTS [1–5]</span>
    </div>
    <button class="foot-waitlist mono" data-nav onclick={() => go("/waitlist")} type="button">JOIN THE WAITLIST →</button>
  </footer>
</div>

<style>
  .landing { position: relative; min-height: 100vh; background: #020406; color: #e8ecf1; overflow-x: hidden; display: flex; flex-direction: column; align-items: center; justify-content: space-between; gap: clamp(10px, 1.8vh, 20px); padding: 16px clamp(16px, 4vw, 52px) 16px; z-index: 0; }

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
  .ghost { animation: ghost-in 1.15s cubic-bezier(0.2,0.7,0.1,1) both; animation-delay: var(--gd, 0s); }
  @keyframes ghost-in { 0% { opacity: 0; filter: blur(14px); transform: translateY(10px); } 60% { opacity: 0.72; filter: blur(4px); } 100% { opacity: 1; filter: blur(0); transform: none; } }

  /* ── top HUD bar ─────────────────────────────────────────── */
  .l-top { width: 100%; max-width: 1280px; display: flex; justify-content: space-between; align-items: center; gap: 12px; padding-bottom: 10px; border-bottom: 1px solid rgba(122,160,210,0.1); }
  .brand { display: flex; align-items: center; gap: 11px; min-width: 0; }
  .brand-badge { display: grid; place-items: center; }
  .brand-mark { width: 36px; height: 36px; filter: drop-shadow(0 0 12px rgba(0,229,255,0.45)); }
  .wordmark { font-size: 15px; font-weight: 700; letter-spacing: 0.09em; display: block; color: #f4f8fc; }
  .spectral { background: linear-gradient(90deg, #00e5ff, #a855f7, #f59e0b); -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent; }
  .edition { font-size: 7.5px; letter-spacing: 0.24em; color: rgba(122,160,210,0.5); display: block; margin-top: 2px; }
  .l-top-right { display: flex; align-items: center; gap: 10px; }
  .conn-chip { display: inline-flex; align-items: center; gap: 6px; font-size: 7.5px; letter-spacing: 0.1em; padding: 5px 10px; border-radius: 6px; border: 1px solid rgba(122,160,210,0.16); background: rgba(8,12,18,0.68); color: rgba(168,200,240,0.75); backdrop-filter: blur(8px); }
  .conn-chip[data-tone="intel"] { border-color: rgba(0,229,255,0.34); color: #67e8f9; }
  .conn-chip[data-tone="amber"] { border-color: rgba(245,158,11,0.34); color: #fbbf24; }
  .conn-dot { width: 6px; height: 6px; border-radius: 50%; background: #f59e0b; }
  .conn-dot.live { background: #22c55e; box-shadow: 0 0 8px #22c55e; animation: blink 1.6s ease-in-out infinite; }
  @keyframes blink { 50% { opacity: 0.4; } }
  .utc { font-size: 8.5px; letter-spacing: 0.14em; color: rgba(148,182,226,0.62); padding: 5px 8px; border-radius: 6px; background: rgba(8,12,18,0.5); border: 1px solid rgba(122,160,210,0.1); }

  /* ── hero ────────────────────────────────────────────────── */
  .hero { text-align: center; display: flex; flex-direction: column; align-items: center; gap: 9px; max-width: 760px; }
  .kicker-row { display: flex; align-items: center; gap: 12px; }
  .kicker-rule { width: 34px; height: 1px; background: linear-gradient(90deg, transparent, rgba(0,229,255,0.5), transparent); }
  .kicker { font-size: 9.5px; letter-spacing: 0.34em; color: #67e8f9; }
  .title { font-size: clamp(28px, 4.8vw, 54px); margin: 0; letter-spacing: 0.04em; line-height: 1.06; text-shadow: 0 4px 30px rgba(0,0,0,0.65); }
  .title-accent { background: linear-gradient(92deg, #00e5ff, #a855f7, #f59e0b, #00e5ff); background-size: 220% 100%; -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent; animation: sheen 7s linear infinite; }
  @keyframes sheen { to { background-position: 220% 0; } }
  .sub { font-size: 13px; line-height: 1.6; color: #a1b0c2; margin: 0; max-width: 60ch; }
  .proto-strip { display: flex; flex-wrap: wrap; justify-content: center; align-items: center; gap: 8px; margin-top: 2px; padding: 5px 14px; border-radius: 999px; border: 1px solid rgba(122,160,210,0.12); background: rgba(7,12,19,0.58); font-size: 7.5px; letter-spacing: 0.16em; color: rgba(148,182,226,0.62); }
  .proto-strip i { font-style: normal; color: rgba(0,229,255,0.45); }

  /* ── threshold stage & portal gallery ────────────────────── */
  .threshold-stage { width: 100%; max-width: 1280px; flex: 1; display: flex; flex-direction: column; justify-content: center; gap: 12px; }
  .portals { width: 100%; display: grid; grid-template-columns: repeat(5, 1fr); gap: clamp(12px, 1.4vw, 20px); align-items: end; padding-top: 8px; }

  .portal {
    --mx: 50%;
    --my: 24%;
    position: relative;
    overflow: hidden;
    cursor: pointer;
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    gap: 7px;
    padding: 14px 16px 18px;
    min-height: 344px;
    background:
      radial-gradient(240px circle at var(--mx) var(--my), color-mix(in srgb, var(--pc) 13%, transparent), transparent 72%),
      linear-gradient(168deg, rgba(14,22,36,0.74), rgba(5,9,15,0.94));
    border: 1px solid rgba(122,160,210,0.15);
    backdrop-filter: blur(16px);
    box-shadow:
      inset 0 1px 0 rgba(255,255,255,0.11),
      inset 0 0 36px rgba(0,0,0,0.42),
      0 14px 34px rgba(0,0,0,0.45);
    transition: transform 0.36s cubic-bezier(0.2,0.7,0.1,1), border-color 0.35s ease, box-shadow 0.35s ease;
  }

  /* Inner engraved hairline bezel */
  .portal::before {
    content: "";
    position: absolute;
    inset: 5px;
    border-radius: inherit;
    border: 1px solid rgba(255,255,255,0.035);
    pointer-events: none;
    transition: border-color 0.35s ease;
  }

  /* Ambient crown aura on hover */
  .portal::after {
    content: "";
    position: absolute;
    inset: 0;
    pointer-events: none;
    opacity: 0;
    transition: opacity 0.4s ease;
    background: radial-gradient(70% 42% at 50% 0%, var(--pg), transparent 72%);
  }

  .portal:hover, .portal:focus-visible {
    transform: translateY(-10px);
    outline: none;
    border-color: var(--pc);
    box-shadow:
      inset 0 1px 0 rgba(255,255,255,0.22),
      0 24px 62px var(--pg),
      inset 0 0 32px color-mix(in srgb, var(--pc) 12%, transparent);
  }
  .portal:hover::before, .portal:focus-visible::before { border-color: color-mix(in srgb, var(--pc) 25%, transparent); }
  .portal:hover::after, .portal:focus-visible::after { opacity: 1; }

  .p-meta { width: 100%; display: flex; align-items: center; justify-content: space-between; font-size: 7.5px; letter-spacing: 0.16em; color: rgba(148,182,226,0.48); z-index: 1; }
  .p-key { font-family: inherit; font-size: 7.5px; padding: 1px 6px; border-radius: 4px; border: 1px solid rgba(122,160,210,0.2); background: rgba(4,8,14,0.65); color: rgba(186,214,248,0.65); transition: border-color 0.25s, color 0.25s; }
  .portal:hover .p-key, .portal:focus-visible .p-key { border-color: var(--pc); color: var(--pc); }

  .art { width: 100%; height: 148px; display: grid; place-items: center; z-index: 1; }
  .art svg { width: auto; height: 148px; overflow: visible; }
  .p-tag { font-size: 8px; letter-spacing: 0.28em; color: var(--pc); z-index: 1; }
  .p-name { font-size: 21px; margin: 0; letter-spacing: 0.06em; color: #f4f8fc; text-shadow: 0 0 24px var(--pg); z-index: 1; }
  .p-line { font-size: 10.5px; line-height: 1.55; color: #96a5b8; margin: 0; flex: 1; z-index: 1; }
  .p-spec { font-size: 7px; letter-spacing: 0.16em; padding: 3px 8px; border-radius: 999px; border: 1px solid rgba(122,160,210,0.14); color: rgba(168,200,240,0.58); background: rgba(4,8,14,0.45); z-index: 1; }
  .p-enter { font-size: 8.5px; letter-spacing: 0.18em; color: var(--pc); display: inline-flex; align-items: center; gap: 6px; margin-top: 3px; z-index: 1; }
  .p-enter i { font-style: normal; transition: transform 0.25s ease; }
  .portal:hover .p-enter i { transform: translateX(5px); }

  .p-lock { font-size: 7.5px; letter-spacing: 0.16em; padding: 3px 9px; border-radius: 999px; border: 1px solid rgba(245,158,11,0.42); color: #fbbf24; background: rgba(245,158,11,0.08); z-index: 1; }
  .p-lock.open { border-color: rgba(34,197,94,0.45); color: #4ade80; background: rgba(34,197,94,0.09); }

  /* Hardware ledger socket at bottom edge of each portal */
  .p-socket { position: absolute; bottom: 0; left: 50%; transform: translateX(-50%); width: 28px; height: 3px; border-radius: 3px 3px 0 0; background: color-mix(in srgb, var(--pc) 55%, transparent); box-shadow: 0 0 10px var(--pc); transition: width 0.3s ease, background 0.3s ease; }
  .portal:hover .p-socket { width: 54px; background: var(--pc); }

  /* 01 BAZAR — gilded cathedral arch */
  .p-bazar { --pc: #f59e0b; --pg: rgba(245,158,11,0.3); border-radius: 84px 84px 16px 16px; }
  .p-bazar .p-meta { padding: 4px 14px 0; }
  .bz-coin { transform-origin: 60px 90px; animation: bz-spin 14s linear infinite; }
  .bz-orbit { transform-origin: 60px 82px; animation: bz-spin 9s linear infinite reverse; }
  .bz-lantern { animation: bz-flicker 2.4s ease-in-out infinite; filter: drop-shadow(0 0 9px #f59e0b); }
  .bz-arch { stroke-dasharray: 340; stroke-dashoffset: 340; animation: bz-draw 2s ease forwards .25s; }
  @keyframes bz-spin { to { transform: rotate(360deg); } }
  @keyframes bz-flicker { 0%,100% { opacity: 0.92; } 45% { opacity: 0.55; } 70% { opacity: 1; } }
  @keyframes bz-draw { to { stroke-dashoffset: 0; } }
  .portal:hover .bz-coin { animation-duration: 4.5s; }

  /* 02 ASK — oracle iris */
  .p-ask { --pc: #00e5ff; --pg: rgba(0,229,255,0.3); border-radius: 20px; min-height: 360px; }
  .ak-iris { transform-origin: 60px 60px; }
  .ak-iris.i1 { animation: ak-pulse 2.6s ease-in-out infinite; }
  .ak-iris.i2 { animation: ak-pulse 2.6s ease-in-out infinite .3s; }
  .ak-iris.i3 { animation: ak-pulse 2.6s ease-in-out infinite .6s; }
  .ak-sweep { transform-origin: 60px 60px; animation: ak-spin 4s linear infinite; }
  .ak-rays { animation: ak-rays 3s ease-in-out infinite; }
  .ak-star { transform-origin: 60px 60px; animation: ak-star 2.6s ease-in-out infinite; filter: drop-shadow(0 0 7px #00e5ff); }
  @keyframes ak-pulse { 0%,100% { transform: scale(1); opacity: 0.5; } 50% { transform: scale(1.11); opacity: 1; } }
  @keyframes ak-spin { to { transform: rotate(360deg); } }
  @keyframes ak-rays { 0%,100% { opacity: 0.35; } 50% { opacity: 0.95; } }
  @keyframes ak-star { 0%,100% { transform: scale(1) rotate(0); } 50% { transform: scale(1.2) rotate(45deg); } }
  .portal:hover .ak-sweep { animation-duration: 1.6s; }

  /* 03 VERIFY — obsidian monolith (tallest central keystone) */
  .p-verify { --pc: #67e8f9; --pg: rgba(103,232,249,0.34); border-radius: 14px; min-height: 396px; border-color: rgba(103,232,249,0.24); }
  .vf-scan { animation: vf-scan 3.4s ease-in-out infinite; }
  .vf-rune { opacity: 0.22; filter: drop-shadow(0 0 6px #67e8f9); }
  .vf-rune.r1 { animation: vf-ignite 3.4s ease-in-out infinite; }
  .vf-rune.r2 { animation: vf-ignite 3.4s ease-in-out infinite .55s; }
  .vf-rune.r3 { animation: vf-ignite 3.4s ease-in-out infinite 1.1s; }
  @keyframes vf-scan { 0% { transform: translateY(0); opacity: 0; } 14% { opacity: 0.9; } 86% { opacity: 0.9; } 100% { transform: translateY(120px); opacity: 0; } }
  @keyframes vf-ignite { 0%,18% { opacity: 0.22; } 34%,80% { opacity: 1; } 100% { opacity: 0.22; } }

  /* 04 FORGE — crucible lattice */
  .p-forge { --pc: #a855f7; --pg: rgba(168,85,247,0.3); border-radius: 20px; min-height: 360px; }
  .fg-node { animation: fg-pulse 2.2s ease-in-out infinite; filter: drop-shadow(0 0 6px #a855f7); }
  .fg-node.n1 { animation-delay: .2s; } .fg-node.n2 { animation-delay: .4s; } .fg-node.n3 { animation-delay: .6s; }
  .fg-node.n4 { animation-delay: .8s; } .fg-node.n5 { animation-delay: 1s; } .fg-node.n6 { animation-delay: 1.2s; }
  .fg-glow { animation: fg-glow 2s ease-in-out infinite; }
  .fg-ember { animation: fg-rise 2.4s ease-in infinite; }
  .fg-ember.e2 { animation-delay: .8s; } .fg-ember.e3 { animation-delay: 1.5s; }
  @keyframes fg-pulse { 0%,100% { opacity: 0.5; } 50% { opacity: 1; } }
  @keyframes fg-glow { 0%,100% { opacity: 0.45; } 50% { opacity: 0.95; } }
  @keyframes fg-rise { 0% { transform: translateY(0); opacity: 0; } 20% { opacity: 1; } 100% { transform: translateY(-48px); opacity: 0; } }

  /* 05 Q-DECK — sovereign command vault */
  .p-qdeck { --pc: #22c55e; --pg: rgba(34,197,94,0.32); border-radius: 18px 18px 28px 28px; background:
    radial-gradient(240px circle at var(--mx) var(--my), rgba(34,197,94,0.14), transparent 72%),
    linear-gradient(168deg, rgba(10,28,21,0.74), rgba(5,10,14,0.94)); }
  .qd-hex { transform-origin: 60px 60px; animation: qd-spin 18s linear infinite; }
  .qd-hex-inner { transform-origin: 60px 60px; animation: qd-spin 24s linear infinite reverse; }
  .qd-h { filter: drop-shadow(0 0 9px rgba(74,222,128,0.65)); animation: qd-breathe 3s ease-in-out infinite; }
  .qd-dot { animation: qd-dot 2s ease-in-out infinite; }
  .qd-dot.d2 { animation-delay: .5s; } .qd-dot.d3 { animation-delay: 1s; } .qd-dot.d4 { animation-delay: 1.5s; }
  @keyframes qd-spin { to { transform: rotate(360deg); } }
  @keyframes qd-breathe { 0%,100% { opacity: 0.82; } 50% { opacity: 1; } }
  @keyframes qd-dot { 0%,100% { opacity: 0.3; } 50% { opacity: 1; } }
  .portal:hover .qd-hex { animation-duration: 6s; }

  /* ── post-quantum ledger substrate bus ───────────────────── */
  .ledger-bus { position: relative; width: 100%; height: 14px; display: flex; align-items: center; padding: 0 9%; }
  .bus-track { position: relative; width: 100%; height: 1px; background: linear-gradient(90deg, rgba(245,158,11,0.45), rgba(0,229,255,0.5), rgba(103,232,249,0.65), rgba(168,85,247,0.5), rgba(34,197,94,0.45)); overflow: hidden; }
  .bus-pulse { position: absolute; top: -1px; left: -12%; width: 12%; height: 3px; border-radius: 999px; background: linear-gradient(90deg, transparent, #67e8f9, #ffffff, transparent); box-shadow: 0 0 10px #00e5ff; animation: bus-travel 4.6s cubic-bezier(0.4,0,0.2,1) infinite; }
  .bus-pulse.p2 { animation-delay: 2.3s; background: linear-gradient(90deg, transparent, #c084fc, #fde68a, transparent); box-shadow: 0 0 10px #a855f7; }
  @keyframes bus-travel { 0% { left: -12%; opacity: 0; } 10% { opacity: 1; } 90% { opacity: 1; } 100% { left: 100%; opacity: 0; } }
  .bus-nodes { position: absolute; inset: 0 9%; display: flex; justify-content: space-between; align-items: center; pointer-events: none; }
  .b-node { width: 7px; height: 7px; border-radius: 50%; background: #05090f; border: 1.5px solid #67e8f9; }
  .b-node.n-bazar { border-color: #f59e0b; box-shadow: 0 0 8px rgba(245,158,11,0.6); }
  .b-node.n-ask { border-color: #00e5ff; box-shadow: 0 0 8px rgba(0,229,255,0.6); }
  .b-node.n-verify { border-color: #67e8f9; box-shadow: 0 0 10px rgba(103,232,249,0.8); }
  .b-node.n-forge { border-color: #a855f7; box-shadow: 0 0 8px rgba(168,85,247,0.6); }
  .b-node.n-qdeck { border-color: #22c55e; box-shadow: 0 0 8px rgba(34,197,94,0.6); }

  /* ── footer ──────────────────────────────────────────────── */
  .l-foot { width: 100%; max-width: 1280px; display: flex; align-items: center; justify-content: space-between; gap: 12px; padding-top: 10px; border-top: 1px solid rgba(122,160,210,0.1); }
  .foot-left { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
  .foot-line { font-size: 8px; letter-spacing: 0.2em; color: rgba(122,160,210,0.46); }
  .foot-hint { font-size: 7.5px; letter-spacing: 0.16em; padding: 2px 7px; border-radius: 4px; border: 1px solid rgba(122,160,210,0.14); color: rgba(148,182,226,0.52); }
  .foot-waitlist { font: inherit; font-size: 9px; letter-spacing: 0.18em; color: #7aa0d2; background: rgba(8,14,22,0.55); border: 1px solid rgba(122,160,210,0.3); border-radius: 999px; padding: 6px 15px; cursor: pointer; transition: border-color 0.25s, color 0.25s, box-shadow 0.25s; }
  .foot-waitlist:hover { border-color: rgba(0,229,255,0.6); color: #67e8f9; box-shadow: 0 0 18px rgba(0,229,255,0.18); }

  @media (max-width: 1080px) {
    .portals { grid-template-columns: repeat(3, 1fr); }
    .p-qdeck { grid-column: span 3; min-height: 300px; }
    .ledger-bus { display: none; }
  }
  @media (max-width: 720px) {
    .portals { grid-template-columns: 1fr 1fr; }
    .p-qdeck { grid-column: span 2; }
    .p-verify, .p-ask, .p-forge { min-height: 344px; }
    .foot-hint { display: none; }
  }
  @media (max-width: 460px) {
    .portals { grid-template-columns: 1fr; }
    .p-qdeck { grid-column: span 1; }
    .edition, .proto-strip { display: none; }
    .l-foot { flex-direction: column; align-items: flex-start; gap: 8px; }
  }
  @media (prefers-reduced-motion: reduce) {
    .ghost, .bz-coin, .bz-orbit, .bz-lantern, .bz-arch, .ak-iris, .ak-sweep, .ak-rays, .ak-star,
    .vf-scan, .vf-rune, .fg-node, .fg-glow, .fg-ember, .qd-hex, .qd-hex-inner, .qd-h, .qd-dot,
    .title-accent, .grid-floor, .drift i, .conn-dot.live, .bus-pulse { animation: none; }
    .ghost { opacity: 1; filter: none; transform: none; }
    .bz-arch { stroke-dashoffset: 0; }
    .vf-rune { opacity: 1; }
  }
</style>
