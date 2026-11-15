<script lang="ts">
  import { pal } from "../lib/palette.svelte";
  // ═════════════════════════════════════════════════════════════════════
  // LANDING — THE THRESHOLD · HARMOS home base after unlock
  // ─────────────────────────────────────────────────────────────────────
  // Not a redirect — a destination. The hero screen: sovereign triad,
  // live system status, module orbit, and the ENTER gate to Cockpit.
  // Live numbers come from the shared live.svelte engine — the same
  // $state the TopBar reads, so this page can never disagree with the
  // deck about what state the system is in.
  // Charts/animation: CSS keyframes + SVG only — zero libraries.
  // ═════════════════════════════════════════════════════════════════════
  import { go } from "../lib/router.svelte";
  import { gate } from "../lib/gateState.svelte";
  import {
    link, connPhase, connectionSummary, deckClock, feedStats,
    latency, sessionUptimeLabel,
  } from "../lib/live.svelte";

  const summary = $derived(connectionSummary());

  // ── LANE 2 GATE — the Ask lane opens only for unlocked sessions.
  //    Locked visitors meet the sovereign lock overlay instead; the door
  //    stays visible so the lane is discoverable, never enterable.
  function openAsk(): void {
    if (gate.unlocked) { go("/ask"); } else { gate.lockOpen = true; }
  }

  // ── LIVE CELLS — every read touches deckClock.t so the whole page
  //    breathes on the shared one-second heartbeat (no extra timers).
  const clock = $derived.by(() => {
    void deckClock.t;
    const d = new Date();
    return `${String(d.getUTCHours()).padStart(2, "0")}:${String(d.getUTCMinutes()).padStart(2, "0")}:${String(d.getUTCSeconds()).padStart(2, "0")}Z`;
  });
  const uptime = $derived.by(() => { void deckClock.t; return sessionUptimeLabel(); });
  const latencyMs = $derived.by(() => { void deckClock.t; return link.latencyMs; });
  const blockNo = $derived.by(() => { void deckClock.t; return 1_249_032 + deckClock.t; });
  const feedTotal = $derived.by(() => { void deckClock.t; return feedStats.total; });

  // ── SOVEREIGN TRIAD ─────────────────────────────────────────────
  interface Sovereign { key: string; name: string; role: string; color: string; glow: string;
    sigil: string; duties: string[]; weight: number }
  const SOVEREIGNS: Sovereign[] = $derived([
    { key: "H", name: "HARMOS", role: "ENGINEERING", color: pal("00e5ff"), glow: pal("00e5ff", 0.35),
      sigil: "M12 2 L20 7 V17 L12 22 L4 17 V7 Z M12 7 V17 M7 10 L17 14",
      duties: ["System architecture", "Kernel & ledger", "Module forge"], weight: 45 },
    { key: "N", name: "NOORIX", role: "INTELLIGENCE", color: pal("a855f7"), glow: pal("a855f7", 0.35),
      sigil: "M12 3 L14.5 9.5 L21 12 L14.5 14.5 L12 21 L9.5 14.5 L3 12 L9.5 9.5 Z",
      duties: ["Epistemic routing", "Knowledge graph", "Risk calibration"], weight: 32 },
    { key: "A", name: "AEGIS", role: "VIGILANCE", color: pal("f59e0b"), glow: pal("f59e0b", 0.35),
      sigil: "M12 3 L19 6 V12 C19 16.5 16 19.5 12 21 C8 19.5 5 16.5 5 12 V6 Z M9 12 L11 14 L15 9.5",
      duties: ["Threat defense", "Enclave attestation", "Quorum veto"], weight: 23 },
  ]);

  // ── MODULE ORBIT — every sovereign surface, one tap from here.
  //    SENTINEL / STUDIO / EXPLORER restored: the orbit is the complete
  //    feature map, not a subset — eleven destinations, zero hidden pages.
  interface Orb { id: string; name: string; color: string; tag: string; coin?: boolean }
  const ORBIT: Orb[] = $derived([
    // BAZAR leads the orbit — the marketplace, hex-coin identity (phase 11),
    // gold against the cool module palette so it stands apart on sight.
    { id: "bazar",    name: "BAZAR",    color: pal("f59e0b"), tag: "MARKET", coin: true },
    { id: "synod",    name: "SYNOD",    color: pal("00e5ff"), tag: "GOVERNANCE" },
    { id: "oracle",   name: "ORACLE",   color: pal("a855f7"), tag: "INTELLIGENCE" },
    { id: "genesis",  name: "GENESIS",  color: pal("f59e0b"), tag: "CREATION" },
    { id: "citadel",  name: "CITADEL",  color: pal("00e5ff"), tag: "SECURITY" },
    { id: "conduit",  name: "CONDUIT",  color: pal("a855f7"), tag: "TRANSPORT" },
    { id: "machina",  name: "MACHINA",  color: pal("f59e0b"), tag: "ECONOMY" },
    { id: "stamp",    name: "STAMP",    color: pal("00e5ff"), tag: "ATTESTATION" },
    { id: "fleet",    name: "FLEET",    color: pal("a855f7"), tag: "EXECUTION" },
    { id: "sentinel", name: "SENTINEL", color: pal("ef4444"), tag: "DEFENSE" },
    { id: "studio",   name: "STUDIO",   color: pal("22c55e"), tag: "BUILD" },
    { id: "explorer", name: "EXPLORER", color: pal("67e8f9"), tag: "INSPECT" },
  ]);

  // ── SOVEREIGN TRUST LAYER — the four consumer tiers (final names).
  //    VERDICT is free and ships first; CUSTODIAN rides the existing
  //    conclave/stamp escrow rails through a licensed partner (HARMOS
  //    never touches funds); HERALD and AGORA are SIM until their
  //    backend modules land — every card carries its honest chip.
  interface Tier { name: string; sigil: string; color: string; glow: string;
    tag: string; duties: string[]; price: string; priceTone: "free" | "deal" | "sim" }
  const TIERS: Tier[] = $derived([
    { name: "VERDICT", sigil: "M12 3 L21 8 V16 L12 21 L3 16 V8 Z M12 8 V13 M8.5 10.5 L15.5 10.5", color: pal("00e5ff"), glow: pal("00e5ff", 0.35),
      tag: "PRE-DEAL TRUST CHECK",
      duties: ["Counterparty risk verdict in seconds", "Merkle-sealed report receipt", "No signup · no funds touched"],
      price: "FREE", priceTone: "free" },
    { name: "CUSTODIAN", sigil: "M12 3 L20 7 V12 C20 17 16.5 20 12 21 C7.5 20 4 17 4 12 V7 Z M12 8 V16 M8 12 H16", color: pal("f59e0b"), glow: pal("f59e0b", 0.35),
      tag: "ESCROW PROOF LAYER",
      duties: ["3-of-4 threshold escrow proof", "Licensed partner holds funds — never us", "Dispute arbitration trail, sealed"],
      price: "1–2% PER DEAL", priceTone: "deal" },
    { name: "HERALD", sigil: "M12 2 L14.8 9.2 L22 12 L14.8 14.8 L12 22 L9.2 14.8 L2 12 L9.2 9.2 Z", color: pal("a855f7"), glow: pal("a855f7", 0.35),
      tag: "PORTABLE TRUST PASSPORT",
      duties: ["Your verified history travels with you", "DID-bound, ML-DSA-87 signed", "Revocable · zkML attestations"],
      price: "SUBSCRIPTION · SIM", priceTone: "sim" },
    { name: "AGORA", sigil: "M4 7 H20 M4 12 H20 M4 17 H20 M12 4 V20", color: pal("22c55e"), glow: pal("22c55e", 0.35),
      tag: "MARKETPLACE TRUST API",
      duties: ["Trust scores for listing platforms", "Verdict + Custodian rails as an API", "Built for zameen/pakwheels-class markets"],
      price: "B2B API · SIM", priceTone: "sim" },
  ]);

  // ── THE CRYPTOGRAPHIC MOAT — the three levels that make the ledger
  //    absolute. Honesty law applies in public copy: L1/L2 machinery is in
  //    build, L3 is a designed API shape — the state chips say so forever.
  interface Moat { level: string; name: string; tag: string; line: string;
    color: string; glow: string; state: string; stateTone: "build" | "design" }
  const MOAT: Moat[] = $derived([
    { level: "LEVEL 1 · PRE-FLIGHT", name: "EPISTEMIC VETOING", tag: "THE I-DON'T-KNOW PROTOCOL",
      line: "Before an answer exists, the wards classify whether the question is knowable at all. Temporally impossible, ambiguous, or unsupported questions meet a sealed Epistemic Veto — and the model is cryptographically rewarded for refusing, never forced to guess. Honesty enforced before the GPU spins up.",
      color: pal("4aeff7"), glow: pal("4aeff7", 0.3), state: "MACHINERY IN BUILD", stateTone: "build" },
    { level: "LEVEL 2 · DATA-LINEAGE", name: "RAG-CONTEXT HASHING", tag: "THE BLAME SPLITTER",
      line: "Retrieved context is hashed and bound into the answer's receipt before the model speaks. When an answer fails, the ledger proves forensically whether the model hallucinated — or the pipeline fed it poison. The blame game ends in math.",
      color: pal("f59e0b"), glow: pal("f59e0b", 0.3), state: "MACHINERY IN BUILD", stateTone: "build" },
    { level: "LEVEL 3 · INFERENCE", name: "zkML PROVENANCE", tag: "PROOF OF WHICH BRAIN SPOKE",
      line: "Zero-knowledge proofs of inference bind every answer to the exact model and weights that produced it — ezkl-style circuits over the forward pass. Provenance stops being a claim and becomes a proof.",
      color: pal("a855f7"), glow: pal("a855f7", 0.3), state: "DESIGNED API SHAPE", stateTone: "design" },
  ]);
</script>

<div class="landing">
  <div class="aurora" aria-hidden="true"></div>
  <div class="grid-floor" aria-hidden="true"></div>
  <div class="drift" aria-hidden="true">
    {#each Array(14) as _, i}
      <i style="--dx:{(i * 137) % 100}vw; --dy:{(i * 251) % 100}vh; --dd:{(i % 7) * 1.4}s; --ds:{2 + (i % 4)}s"></i>
    {/each}
  </div>

  <!-- TOP BAR -->
  <header class="l-top">
    <div class="brand">
      <img src="/harmos-logo.png" alt="HARMOS" class="brand-logo" />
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

  <!-- HERO -->
  <section class="hero">
    <span class="hero-kicker mono">THREE SOVEREIGNS · ONE QUORUM · ZERO CLOUD</span>
    <h1 class="hero-title font-display">
      SOVEREIGN<br /><span class="hero-gradient">INTELLIGENCE OS</span>
    </h1>
    <p class="hero-sub">
      A quantum-secure, decentralized operating layer for autonomous agents.
      Governance, perception, security, transport and economy — sealed inside
      hardware attestation, signed into an immutable ledger.
    </p>
    <div class="hero-cta">
      <button class="enter-btn font-display" data-nav onclick={() => go("/cockpit")}>
        <span class="enter-glow" aria-hidden="true"></span>
        ENTER THE DECK <span class="enter-arrow">→</span>
      </button>
      <span class="enter-hint mono">or press any module below · Ctrl+K palette inside</span>
    </div>
  </section>

  <!-- LANE 2 DOOR — the consumer threshold. One calm door on the operator
       landing: daily users tap through to Ask, operators keep the deck.
       Motif: the threshold seam — a parting line with a travelling glint. -->
  <section class="lane2-door" aria-label="lane 2 — ask harmos">
    <div class="door-frame">
      <i class="door-seam" aria-hidden="true"></i>
      <div class="door-copy">
        <span class="door-kicker mono">LANE 2 · TRUST DECISION LAYER · FOR EVERYONE</span>
        <h2 class="door-title font-display">ASK ANYTHING.<br /><span class="door-accent">GET A VERDICT.</span></h2>
        <p class="door-sub">
          Every answer sealed as a verdict — with its evidence, its repair, and a
          public receipt anyone can verify. No signup. No funds touched.
          UNKNOWN is an answer, not a failure.
        </p>
        <div class="door-faces mono" aria-hidden="true">
          <span class="df df-use">USE</span>
          <span class="df df-check">CHECK</span>
          <span class="df df-dnu">DO&nbsp;NOT&nbsp;USE</span>
          <span class="df df-unk">UNKNOWN</span>
        </div>
      </div>
      <button class="door-enter font-display" onclick={openAsk} type="button">
        <svg viewBox="0 0 24 24" class="door-sigil" aria-hidden="true">
          <path d="M5 21 V8 L12 3 L19 8 V21" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round" stroke-linecap="round"/>
          <path d="M5 21 H19" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
          <path d="M10.4 10.4 c0-1.4 1-2.3 2.2-2.3 c1.2 0 2.1.9 2.1 2.1 c0 1.7-2 1.8-2 3.3" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
          <circle cx="12.7" cy="16.3" r="0.9" fill="currentColor"/>
        </svg>
        <span class="door-enter-text">OPEN ASK</span>
        {#if !gate.unlocked}
          <span class="door-lock mono">◈ LOCKED · UNLOCK TO ENTER</span>
        {:else}
          <span class="door-enter-sub mono">FREE · NO SIGNUP</span>
        {/if}
      </button>
    </div>
  </section>

  <!-- SOVEREIGN TRIAD -->
  <section class="triad" aria-label="sovereign triad">
    {#each SOVEREIGNS as s (s.name)}
      <article class="sov-card" style="--sc:{s.color}; --sg:{s.glow}">
        <div class="sov-head">
          <svg viewBox="0 0 24 24" class="sov-sigil" aria-hidden="true">
            <path d={s.sigil} fill="none" stroke={s.color} stroke-width="1.4" stroke-linejoin="round" stroke-linecap="round" />
          </svg>
          <div class="sov-ids">
            <span class="sov-name font-display">{s.name}</span>
            <span class="sov-role mono">{s.role}</span>
          </div>
          <i class="sov-pulse" aria-hidden="true"></i>
        </div>
        <ul class="sov-duties">
          {#each s.duties as d (d)}<li class="mono">{d}</li>{/each}
        </ul>
        <div class="sov-weight">
          <div class="sov-track"><i style="width:{s.weight}%"></i></div>
          <span class="mono">{s.weight}% WEIGHT</span>
        </div>
        <span class="sov-status mono" style="color:{s.color}">◉ ALIGNED · QUORUM 1/1</span>
      </article>
    {/each}
  </section>

  <!-- SOVEREIGN TRUST LAYER — the consumer tiers -->
  <section class="tiers" aria-label="sovereign trust layer">
    <span class="tiers-title mono">SOVEREIGN TRUST LAYER · CONSUMER TIERS</span>
    <div class="tiers-row">
      {#each TIERS as t (t.name)}
        <article class="tier-card" style="--tc:{t.color}; --tg:{t.glow}">
          <div class="tier-head">
            <svg viewBox="0 0 24 24" class="tier-sigil" aria-hidden="true">
              <path d={t.sigil} fill="none" stroke={t.color} stroke-width="1.3" stroke-linejoin="round" stroke-linecap="round" />
            </svg>
            <div class="tier-ids">
              <span class="tier-name font-display">{t.name}</span>
              <span class="tier-tag mono">{t.tag}</span>
            </div>
            <span class="tier-price mono" class:tp-free={t.priceTone === "free"} class:tp-deal={t.priceTone === "deal"} class:tp-sim={t.priceTone === "sim"}>{t.price}</span>
          </div>
          <ul class="tier-duties">
            {#each t.duties as d (d)}<li class="mono">{d}</li>{/each}
          </ul>
        </article>
      {/each}
    </div>
  </section>

  <!-- LIVE STATUS STRIP -->
  <section class="status-strip" aria-label="live system status">
    <div class="cell"><span class="c-label mono">GATEWAY</span><span class="c-val mono" data-tone={summary.tone}>{summary.short}</span></div>
    <div class="cell"><span class="c-label mono">PHASE</span><span class="c-val mono">{connPhase.phase.toUpperCase()}</span></div>
    <div class="cell"><span class="c-label mono">LATENCY</span><span class="c-val mono" style="color:rgb(var(--pal-00e5ff))">{latencyMs}ms</span></div>
    <div class="cell"><span class="c-label mono">BLOCK</span><span class="c-val mono" style="color:rgb(var(--pal-f59e0b))">#{blockNo.toLocaleString()}</span></div>
    <div class="cell"><span class="c-label mono">FEED</span><span class="c-val mono" style="color:rgb(var(--pal-a855f7))">{feedTotal} EVT</span></div>
    <div class="cell"><span class="c-label mono">UPTIME</span><span class="c-val mono" style="color:rgb(var(--pal-22c55e))">{uptime}</span></div>
    <div class="cell"><span class="c-label mono">OPERATORS</span><span class="c-val mono">22/25</span></div>
    <div class="cell"><span class="c-label mono">THREAT</span><span class="c-val mono" style="color:rgb(var(--pal-22c55e))">LOW</span></div>
  </section>

  <!-- THE CRYPTOGRAPHIC MOAT — the three levels that make the ledger absolute -->
  <section class="moat" aria-label="the cryptographic moat">
    <span class="moat-title mono">THE CRYPTOGRAPHIC MOAT · PROOF BEATS PROMISE</span>
    <div class="moat-row">
      {#each MOAT as lv (lv.level)}
        <article class="moat-card" style="--mc:{lv.color}; --mg:{lv.glow}">
          <div class="moat-head">
            <span class="moat-level mono">{lv.level}</span>
            <span class="moat-state mono" class:ms-build={lv.stateTone === "build"} class:ms-design={lv.stateTone === "design"}>{lv.state}</span>
          </div>
          <h3 class="moat-name font-display">{lv.name}</h3>
          <span class="moat-tag mono">{lv.tag}</span>
          <p class="moat-line">{lv.line}</p>
        </article>
      {/each}
    </div>
  </section>

  <!-- MODULE ORBIT -->
  <section class="orbit" aria-label="module orbit">
    <span class="orbit-title mono">SOVEREIGN MODULES · TAP TO BREACH STRAIGHT IN</span>
    <div class="orbit-row">
      {#each ORBIT as m (m.id)}
        <button class="orb-chip" data-nav style="--oc:{m.color}" onclick={() => go("/" + m.id)} type="button">
          <span class="orb-glyph font-display">
            {#if m.coin}
              <!-- BAZAR hex-coin — same mark as the ModuleDock identity -->
              <svg viewBox="0 0 96 96" width="24" height="24" aria-hidden="true">
                <circle cx="48" cy="48" r="32" fill="none" stroke="currentColor" stroke-width="5"/>
                <circle cx="48" cy="48" r="25" fill="none" stroke="currentColor" stroke-width="1.8" opacity="0.45"/>
                <polygon points="48,32 62,40 62,56 48,64 34,56 34,40" fill="none" stroke={`${pal("00e5ff")}`} stroke-width="4.5"/>
                <circle cx="48" cy="48" r="4.5" fill={`${pal("00e5ff")}`}/>
                <path class="coin-shine" d="M30 26 a30 30 0 0 1 20 -8" fill="none" stroke={`${pal("ffffff")}`} stroke-width="4" opacity="0.6" stroke-linecap="round"/>
              </svg>
            {:else}
              {m.name.slice(0, 1)}
            {/if}
          </span>
          <span class="orb-name mono">{m.name}</span>
          <span class="orb-tag mono">{m.tag}</span>
        </button>
      {/each}
    </div>
  </section>

  <footer class="l-foot mono">
    <span>HARMOS v3.0.0 · SOVEREIGN BUILD</span>
    <span class="sep">|</span>
    <span>USPTO #63/915,788</span>
    <span class="sep">|</span>
    <span>SESSION ENTROPY <b class="entropy">{Array.from({ length: 8 }, (_, i) => "0123456789abcdef"[(deckClock.t + i * 7) % 16]).join("")}</b></span>
  </footer>
</div>

<style>
  /* overflow-x only — the trust-tier section grows the page and the page
     scrolls; vertical clipping would amputate it (v6 dead-space law). */
  .landing { position: relative; min-height: 100vh; background: rgb(var(--pal-020406)); color: rgb(var(--pal-e8ecf1)); overflow-x: hidden; display: flex; flex-direction: column; align-items: center; gap: clamp(14px, 2.4vh, 26px); padding: 18px clamp(16px, 4vw, 56px) 14px; z-index: 0; }

  /* ── ambient ─────────────────────────────────────────────── */
  .aurora { position: fixed; inset: -20%; pointer-events: none; z-index: 0; filter: blur(90px); background:
    radial-gradient(38% 30% at 18% 22%, rgb(var(--pal-00e5ff) / 0.10), transparent 70%),
    radial-gradient(34% 28% at 82% 26%, rgb(var(--pal-a855f7) / 0.10), transparent 70%),
    radial-gradient(40% 32% at 50% 92%, rgb(var(--pal-f59e0b) / 0.07), transparent 70%); }
  .grid-floor { position: fixed; left: -20%; right: -20%; bottom: -6%; height: 46vh; pointer-events: none; z-index: 0; transform: perspective(340px) rotateX(62deg); transform-origin: bottom; background:
    linear-gradient(rgb(var(--pal-00e5ff) / 0.05) 1px, transparent 1px) 0 0 / 100% 34px,
    linear-gradient(90deg, rgb(var(--pal-00e5ff) / 0.05) 1px, transparent 1px) 0 0 / 34px 100%;
    mask-image: linear-gradient(to top, rgb(var(--pal-000000) / 0.9), transparent 85%);
    -webkit-mask-image: linear-gradient(to top, rgb(var(--pal-000000) / 0.9), transparent 85%);
    animation: floor-slide 7s linear infinite; }
  @keyframes floor-slide { to { background-position: 0 34px, 0 0; } }
  .drift { position: fixed; inset: 0; pointer-events: none; z-index: 0; }
  .drift i { position: absolute; left: var(--dx); top: var(--dy); width: 2px; height: 2px; border-radius: 50%; background: rgb(var(--pal-8cc8ff) / 0.5); box-shadow: 0 0 6px rgb(var(--pal-00e5ff) / 0.6); animation: rise var(--ds) linear infinite; animation-delay: var(--dd); opacity: 0; }
  @keyframes rise { 0% { transform: translateY(0); opacity: 0; } 12% { opacity: 0.8; } 88% { opacity: 0.5; } 100% { transform: translateY(-42vh); opacity: 0; } }

  .landing > *:not(.aurora):not(.grid-floor):not(.drift) { position: relative; z-index: 2; }

  .mono { font-family: 'JetBrains Mono', monospace; }
  .font-display { font-family: 'Orbitron', sans-serif; }

  /* ── top bar ─────────────────────────────────────────────── */
  .l-top { width: 100%; display: flex; justify-content: space-between; align-items: center; gap: 12px; }
  .brand { display: flex; align-items: center; gap: 10px; min-width: 0; }
  .brand-logo { width: 34px; height: 34px; object-fit: contain; filter: drop-shadow(0 0 10px rgb(var(--pal-00e5ff) / 0.35)); }
  .wordmark { font-size: 15px; font-weight: 700; letter-spacing: 0.08em; display: block; }
  .spectral { background: linear-gradient(90deg, rgb(var(--pal-00e5ff)), rgb(var(--pal-a855f7)), rgb(var(--pal-f59e0b))); -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent; }
  .edition { font-size: 7px; letter-spacing: 0.24em; color: rgb(var(--pal-7aa0d2) / 0.45); display: block; margin-top: 2px; }
  .l-top-right { display: flex; align-items: center; gap: 10px; }
  .conn-chip { display: inline-flex; align-items: center; gap: 6px; font-size: 7.5px; letter-spacing: 0.1em; padding: 5px 10px; border-radius: 6px; border: 1px solid rgb(var(--pal-7aa0d2) / 0.15); background: rgb(var(--pal-080c12) / 0.6); color: rgb(var(--pal-a8c8f0) / 0.7); }
  .conn-chip[data-tone="intel"] { border-color: rgb(var(--pal-00e5ff) / 0.3); color: rgb(var(--pal-67e8f9)); }
  .conn-chip[data-tone="amber"] { border-color: rgb(var(--pal-f59e0b) / 0.3); color: rgb(var(--pal-fbbf24)); }
  .conn-dot { width: 6px; height: 6px; border-radius: 50%; background: rgb(var(--pal-f59e0b)); }
  .conn-dot.live { background: rgb(var(--pal-22c55e)); box-shadow: 0 0 8px rgb(var(--pal-22c55e)); animation: blink 1.6s ease-in-out infinite; }
  @keyframes blink { 50% { opacity: 0.4; } }
  .utc { font-size: 8.5px; letter-spacing: 0.12em; color: rgb(var(--pal-7aa0d2) / 0.5); }

  /* ── hero ────────────────────────────────────────────────── */
  .hero { text-align: center; display: flex; flex-direction: column; align-items: center; gap: 12px; margin-top: clamp(4px, 2vh, 18px); }
  .hero-kicker { font-size: 8px; letter-spacing: 0.42em; color: rgb(var(--pal-00e5ff) / 0.55); }
  .hero-title { margin: 0; font-size: clamp(34px, 6.4vw, 72px); font-weight: 800; line-height: 1.02; letter-spacing: 0.04em; }
  .hero-gradient { background: linear-gradient(92deg, rgb(var(--pal-00e5ff)) 0%, rgb(var(--pal-a855f7)) 45%, rgb(var(--pal-f59e0b)) 80%, rgb(var(--pal-00e5ff)) 100%); background-size: 220% 100%; -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent; animation: sheen 7s linear infinite; }
  @keyframes sheen { to { background-position: 220% 0; } }
  .hero-sub { font-size: 12px; line-height: 1.75; color: rgb(var(--pal-a8c8f0) / 0.6); max-width: 560px; margin: 0; }
  .hero-cta { display: flex; align-items: center; gap: 16px; flex-wrap: wrap; justify-content: center; margin-top: 6px; }
  .enter-btn { position: relative; overflow: hidden; cursor: pointer; font-size: 13px; font-weight: 700; letter-spacing: 0.22em; color: rgb(var(--pal-04121a)); background: linear-gradient(90deg, rgb(var(--pal-00e5ff)), rgb(var(--pal-67e8f9))); border: none; border-radius: 10px; padding: 15px 34px; box-shadow: 0 0 26px rgb(var(--pal-00e5ff) / 0.35), inset 0 0 0 1px rgb(var(--pal-ffffff) / 0.25); transition: transform 0.2s ease, box-shadow 0.2s ease; }
  .enter-btn:hover { transform: translateY(-2px); box-shadow: 0 0 44px rgb(var(--pal-00e5ff) / 0.55), inset 0 0 0 1px rgb(var(--pal-ffffff) / 0.35); }
  .enter-glow { position: absolute; top: 0; bottom: 0; width: 40%; left: -60%; background: linear-gradient(100deg, transparent, rgb(var(--pal-ffffff) / 0.65), transparent); transform: skewX(-18deg); animation: sweep 2.8s ease-in-out infinite; }
  @keyframes sweep { 60%, 100% { left: 130%; } }
  .enter-arrow { display: inline-block; animation: nudge 1.4s ease-in-out infinite; }
  @keyframes nudge { 50% { transform: translateX(5px); } }
  .enter-hint { font-size: 7.5px; letter-spacing: 0.1em; color: rgb(var(--pal-7aa0d2) / 0.4); }

  /* ── triad ───────────────────────────────────────────────── */
  .triad { display: grid; grid-template-columns: repeat(3, minmax(0, 300px)); gap: 14px; justify-content: center; width: 100%; }
  .sov-card { --sc: rgb(var(--pal-00e5ff)); --sg: rgb(var(--pal-00e5ff) / 0.3); border-radius: 14px; padding: 14px 16px; background: rgb(var(--pal-080c12) / 0.6); backdrop-filter: blur(14px); border: 1px solid rgb(var(--pal-7aa0d2) / 0.1); box-shadow: inset 0 0 34px rgb(var(--pal-000000) / 0.3), 0 6px 20px rgb(var(--pal-000000) / 0.3); display: flex; flex-direction: column; gap: 10px; transition: transform 0.25s ease, border-color 0.25s ease, box-shadow 0.25s ease; }
  .sov-card:hover { transform: translateY(-4px); border-color: color-mix(in srgb, var(--sc) 55%, transparent); box-shadow: inset 0 0 34px rgb(var(--pal-000000) / 0.3), 0 10px 30px rgb(var(--pal-000000) / 0.4), 0 0 24px var(--sg); }
  .sov-head { display: flex; align-items: center; gap: 10px; }
  .sov-sigil { width: 34px; height: 34px; flex-shrink: 0; filter: drop-shadow(0 0 7px var(--sg)); }
  .sov-ids { flex: 1; min-width: 0; }
  .sov-name { font-size: 14px; font-weight: 700; letter-spacing: 0.12em; display: block; }
  .sov-role { font-size: 6.5px; letter-spacing: 0.26em; color: rgb(var(--pal-7aa0d2) / 0.5); display: block; margin-top: 2px; }
  .sov-pulse { width: 7px; height: 7px; border-radius: 50%; background: var(--sc); box-shadow: 0 0 9px var(--sc); animation: blink 1.8s ease-in-out infinite; flex-shrink: 0; }
  .sov-duties { list-style: none; display: flex; flex-direction: column; gap: 4px; margin: 0; padding: 8px 0; border-top: 1px solid rgb(var(--pal-7aa0d2) / 0.07); border-bottom: 1px solid rgb(var(--pal-7aa0d2) / 0.07); }
  .sov-duties li { font-size: 8.5px; color: rgb(var(--pal-a8c8f0) / 0.6); padding-left: 12px; position: relative; }
  .sov-duties li::before { content: "▸"; position: absolute; left: 0; color: var(--sc); font-size: 7px; }
  .sov-weight { display: flex; align-items: center; gap: 8px; }
  .sov-track { flex: 1; height: 4px; border-radius: 2px; background: rgb(var(--pal-7aa0d2) / 0.08); overflow: hidden; }
  .sov-track i { display: block; height: 100%; background: linear-gradient(90deg, var(--sc), transparent 130%); border-radius: 2px; }
  .sov-weight span { font-size: 6.5px; letter-spacing: 0.14em; color: rgb(var(--pal-7aa0d2) / 0.45); }
  .sov-status { font-size: 7px; letter-spacing: 0.18em; }

  /* ── trust tiers ─────────────────────────────────────────── */
  .tiers { display: flex; flex-direction: column; align-items: center; gap: 12px; width: 100%; }
  .tiers-title { font-size: 7px; letter-spacing: 0.3em; color: rgb(var(--pal-7aa0d2) / 0.35); }
  .tiers-row { display: grid; grid-template-columns: repeat(4, minmax(0, 260px)); gap: 12px; justify-content: center; width: 100%; max-width: 1120px; }
  .tier-card { --tc: rgb(var(--pal-00e5ff)); --tg: rgb(var(--pal-00e5ff) / 0.3); border-radius: 13px; padding: 13px 15px; background: rgb(var(--pal-080c12) / 0.6); backdrop-filter: blur(14px); border: 1px solid rgb(var(--pal-7aa0d2) / 0.1); border-top: 2px solid var(--tc); box-shadow: inset 0 0 30px rgb(var(--pal-000000) / 0.3), 0 6px 18px rgb(var(--pal-000000) / 0.3); display: flex; flex-direction: column; gap: 9px; transition: transform 0.25s ease, box-shadow 0.25s ease; }
  .tier-card:hover { transform: translateY(-3px); box-shadow: inset 0 0 30px rgb(var(--pal-000000) / 0.3), 0 10px 26px rgb(var(--pal-000000) / 0.4), 0 0 22px var(--tg); }
  .tier-head { display: flex; align-items: center; gap: 9px; }
  .tier-sigil { width: 28px; height: 28px; flex-shrink: 0; filter: drop-shadow(0 0 6px var(--tg)); }
  .tier-ids { flex: 1; min-width: 0; }
  .tier-name { font-size: 12.5px; font-weight: 700; letter-spacing: 0.12em; display: block; color: var(--tc); }
  .tier-tag { font-size: 6px; letter-spacing: 0.2em; color: rgb(var(--pal-7aa0d2) / 0.5); display: block; margin-top: 2px; }
  .tier-price { font-size: 6.5px; letter-spacing: 0.12em; padding: 3px 8px; border-radius: 4px; border: 1px solid; white-space: nowrap; }
  .tp-free { color: color-mix(in oklch, rgb(var(--pal-22c55e)) 95%, var(--ink)); border-color: rgb(var(--pal-22c55e) / 0.45); background: rgb(var(--pal-22c55e) / 0.08); }
  .tp-deal { color: color-mix(in oklch, rgb(var(--pal-f59e0b)) 95%, var(--ink)); border-color: rgb(var(--pal-f59e0b) / 0.45); background: rgb(var(--pal-f59e0b) / 0.08); }
  .tp-sim  { color: color-mix(in oklch, rgb(var(--pal-7aa0d2)) 95%, var(--ink)); border-color: rgb(var(--pal-7aa0d2) / 0.3); background: rgb(var(--pal-7aa0d2) / 0.06); }
  .tier-duties { list-style: none; display: flex; flex-direction: column; gap: 4px; margin: 0; padding: 7px 0 0; border-top: 1px solid rgb(var(--pal-7aa0d2) / 0.07); }
  .tier-duties li { font-size: 8px; color: rgb(var(--pal-a8c8f0) / 0.6); padding-left: 12px; position: relative; line-height: 1.5; }
  .tier-duties li::before { content: "▸"; position: absolute; left: 0; color: var(--tc); font-size: 7px; }

  /* ── status strip ────────────────────────────────────────── */
  .status-strip { display: grid; grid-template-columns: repeat(8, minmax(0, 1fr)); gap: 8px; width: 100%; max-width: 1080px; }
  .cell { border-radius: 9px; background: rgb(var(--pal-080c12) / 0.55); backdrop-filter: blur(10px); border: 1px solid rgb(var(--pal-7aa0d2) / 0.08); padding: 8px 12px; display: flex; flex-direction: column; gap: 3px; }
  .c-label { font-size: 6px; letter-spacing: 0.2em; color: rgb(var(--pal-7aa0d2) / 0.4); }
  .c-val { font-size: 11px; font-weight: 600; letter-spacing: 0.04em; }

  /* ── module orbit ────────────────────────────────────────── */
  .orbit { display: flex; flex-direction: column; align-items: center; gap: 10px; width: 100%; }
  .orbit-title { font-size: 7px; letter-spacing: 0.3em; color: rgb(var(--pal-7aa0d2) / 0.35); }
  .orbit-row { display: flex; flex-wrap: wrap; gap: 10px; justify-content: center; width: 100%; max-width: 1000px; }
  .orb-chip { --oc: rgb(var(--pal-00e5ff)); cursor: pointer; width: 108px; flex: 0 0 auto; border-radius: 11px; background: rgb(var(--pal-080c12) / 0.55); backdrop-filter: blur(10px); border: 1px solid rgb(var(--pal-7aa0d2) / 0.1); padding: 10px 8px; display: flex; flex-direction: column; align-items: center; gap: 3px; transition: transform 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease; }
  .orb-chip:hover { transform: translateY(-3px); border-color: var(--oc); box-shadow: 0 0 20px color-mix(in srgb, var(--oc) 30%, transparent); }
  .orb-glyph { width: 30px; height: 30px; border-radius: 8px; display: grid; place-items: center; font-size: 14px; font-weight: 800; color: var(--oc); background: color-mix(in srgb, var(--oc) 9%, transparent); border: 1px solid color-mix(in srgb, var(--oc) 30%, transparent); }

  /* Phase 20b: the same shine sweep the dock coin carries — one motion
     vocabulary for the flagship mark, component-scoped here as there. */
  .coin-shine {
    transform-box: view-box;
    transform-origin: 48px 48px;
    animation: orbitcoin-sweep 9s linear infinite;
  }
  @keyframes orbitcoin-sweep { to { transform: rotate(360deg); } }
  @media (prefers-reduced-motion: reduce) { .coin-shine { animation: none; } }
  .orb-name { font-size: 8px; letter-spacing: 0.16em; color: rgb(var(--pal-e8ecf1) / 0.85); }
  .orb-tag { font-size: 5.5px; letter-spacing: 0.18em; color: rgb(var(--pal-7aa0d2) / 0.4); }

  /* ── footer ──────────────────────────────────────────────── */
  .l-foot { display: flex; align-items: center; gap: 10px; font-size: 6.5px; letter-spacing: 0.14em; color: rgb(var(--pal-7aa0d2) / 0.3); padding-top: 6px; }
  .sep { color: rgb(var(--pal-7aa0d2) / 0.15); }
  .entropy { color: rgb(var(--pal-a855f7) / 0.7); font-weight: 400; }

  /* ── cryptographic moat ──────────────────────────────────────────── */
  .moat { display: flex; flex-direction: column; align-items: center; gap: 12px; width: 100%; }
  .moat-title { font-size: 7px; letter-spacing: 0.3em; color: rgb(var(--pal-7aa0d2) / 0.35); }
  .moat-row { display: grid; grid-template-columns: repeat(3, minmax(0, 300px)); gap: 12px; justify-content: center; width: 100%; }
  .moat-card { --mc: rgb(var(--pal-4aeff7)); --mg: rgb(var(--pal-4aeff7) / 0.3); border-radius: 13px; padding: 15px 16px;
    background: linear-gradient(180deg, rgb(var(--pal-0a121e) / 0.55), rgb(var(--pal-060a10) / 0.72));
    border: 1px solid rgb(var(--pal-7aa0d2) / 0.14); border-top: 2px solid var(--mc);
    box-shadow: inset 0 0 30px rgb(var(--pal-000000) / 0.3);
    transition: transform 0.2s var(--ease-out), box-shadow 0.2s var(--ease-out); }
  .moat-card:hover { transform: translateY(-3px); box-shadow: inset 0 0 30px rgb(var(--pal-000000) / 0.3), 0 10px 28px var(--mg); }
  .moat-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 8px; }
  .moat-level { font-size: 7px; letter-spacing: 0.22em; color: var(--mc); }
  .moat-state { font-size: 6.5px; letter-spacing: 0.16em; padding: 3px 7px; border-radius: 4px; white-space: nowrap; }
  .ms-build { color: var(--mc); border: 1px solid var(--mc); opacity: 0.9; }
  .ms-design { color: rgb(var(--pal-7aa0d2) / 0.55); border: 1px solid rgb(var(--pal-7aa0d2) / 0.25); }
  .moat-name { font-size: 13.5px; font-weight: 700; letter-spacing: 0.12em; color: rgb(var(--pal-eaf4ff)); margin: 0 0 3px; }
  .moat-tag { font-size: 6.5px; letter-spacing: 0.2em; color: var(--mc); display: block; margin-bottom: 8px; }
  .moat-line { font-size: 9.5px; line-height: 1.7; color: rgb(var(--pal-a8c8f0) / 0.62); margin: 0; }

  @media (max-width: 1080px) {
    .triad { grid-template-columns: repeat(3, minmax(0, 1fr)); max-width: 760px; }
    .tiers-row { grid-template-columns: repeat(2, minmax(0, 260px)); }
    .status-strip { grid-template-columns: repeat(4, minmax(0, 1fr)); max-width: 640px; }
    .orbit-row { max-width: 470px; }
    .moat-row { grid-template-columns: repeat(3, minmax(0, 1fr)); max-width: 760px; }
  }
  @media (max-width: 720px) {
    .triad { grid-template-columns: minmax(0, 1fr); max-width: 380px; }
    .tiers-row { grid-template-columns: minmax(0, 1fr); max-width: 380px; }
    .status-strip { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .orbit-row { max-width: 230px; }
    .orb-chip { width: 104px; }
    .hero-title { font-size: 32px; }
    .utc { display: none; }
    .moat-row { grid-template-columns: minmax(0, 1fr); max-width: 380px; }
  }
  @media (prefers-reduced-motion: reduce) {
    .grid-floor, .drift i, .hero-gradient, .enter-glow, .enter-arrow, .sov-pulse, .conn-dot.live { animation: none; }
  }

  /* ── LANE 2 DOOR — the consumer threshold ─────────────────── */
  .lane2-door { width: 100%; max-width: 1180px; }
  .door-frame { position: relative; display: flex; align-items: center; gap: clamp(18px, 4vw, 48px); padding: clamp(20px, 3.4vh, 34px) clamp(20px, 3.6vw, 44px); border-radius: 18px; background: linear-gradient(160deg, rgb(var(--pal-0e1622) / 0.72), rgb(var(--pal-070b12) / 0.92)); border: 1px solid rgb(var(--pal-00e5ff) / 0.16); backdrop-filter: blur(14px); overflow: hidden; transition: border-color .3s ease; }
  .door-frame:hover { border-color: rgb(var(--pal-00e5ff) / 0.3); }

  /* the threshold seam — a parting line down the middle, one glint travels it */
  .door-seam { position: absolute; top: 0; bottom: 0; left: 50%; width: 1px; background: linear-gradient(180deg, transparent, rgb(var(--pal-00e5ff) / 0.35), transparent); opacity: .45; transition: opacity .3s ease; }
  .door-frame:hover .door-seam { opacity: .9; }
  .door-seam::after { content: ""; position: absolute; left: -2px; width: 5px; height: 26px; border-radius: 3px; background: rgb(var(--pal-00e5ff)); filter: blur(2px); opacity: 0; animation: lane2-seam-glint 5.2s ease-in-out infinite; }
  @keyframes lane2-seam-glint {
    0% { top: 6%; opacity: 0; }
    15% { opacity: .9; }
    55% { top: 78%; }
    70% { opacity: .9; }
    85%, 100% { top: 88%; opacity: 0; }
  }

  .door-copy { display: flex; flex-direction: column; gap: 10px; max-width: 640px; }
  .door-kicker { font-size: 10px; letter-spacing: .28em; color: rgb(var(--pal-67e8f9)); }
  .door-title { font-size: clamp(26px, 4.4vw, 46px); line-height: 1.02; margin: 0; letter-spacing: .02em; }
  .door-accent { color: rgb(var(--pal-00e5ff)); text-shadow: 0 0 26px rgb(var(--pal-00e5ff) / 0.45); }
  .door-sub { font-size: 13.5px; line-height: 1.55; color: rgb(var(--pal-9aa7b8)); margin: 0; max-width: 56ch; }
  .door-faces { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 4px; }
  .df { font-size: 9.5px; letter-spacing: .18em; padding: 4px 10px; border-radius: 999px; border: 1px solid; }
  .df-use { color: color-mix(in oklch, rgb(var(--pal-34d399)) 95%, var(--ink)); border-color: rgb(var(--pal-34d399) / 0.4); background: rgb(var(--pal-34d399) / 0.08); }
  .df-check { color: rgb(var(--pal-fbbf24)); border-color: rgb(var(--pal-fbbf24) / 0.4); background: rgb(var(--pal-fbbf24) / 0.08); }
  .df-dnu { color: color-mix(in oklch, rgb(var(--pal-f87171)) 95%, var(--ink)); border-color: rgb(var(--pal-f87171) / 0.4); background: rgb(var(--pal-f87171) / 0.08); }
  .df-unk { color: color-mix(in oklch, rgb(var(--pal-c084fc)) 95%, var(--ink)); border-color: rgb(var(--pal-c084fc) / 0.4); background: rgb(var(--pal-c084fc) / 0.08); }

  .door-enter { position: relative; margin-left: auto; flex-shrink: 0; display: flex; flex-direction: column; align-items: center; gap: 10px; padding: 22px 28px; border-radius: 14px; border: 1px solid rgb(var(--pal-00e5ff) / 0.35); background: rgb(var(--pal-00e5ff) / 0.06); color: rgb(var(--pal-00e5ff)); cursor: pointer; font-size: 15px; letter-spacing: .14em; transition: transform .25s ease, border-color .25s ease, background .25s ease; }
  .door-enter:hover { transform: translateY(-2px); border-color: rgb(var(--pal-00e5ff) / 0.75); background: rgb(var(--pal-00e5ff) / 0.12); }
  .door-enter:focus-visible { outline: 2px solid rgb(var(--pal-00e5ff) / 0.8); outline-offset: 3px; }
  .door-sigil { width: 34px; height: 34px; transition: transform .3s ease; }
  .door-enter:hover .door-sigil { transform: scale(1.08); }
  .door-enter-sub { font-size: 8.5px; letter-spacing: .22em; color: rgb(var(--pal-7f8ea1)); }
  .door-lock { font-size: 8px; letter-spacing: .2em; color: color-mix(in oklch, rgb(var(--pal-f59e0b)) 95%, var(--ink)); border: 1px solid rgb(var(--pal-f59e0b) / 0.4); background: rgb(var(--pal-f59e0b) / 0.07); border-radius: 999px; padding: 3px 9px; }

  @media (max-width: 860px) {
    .door-frame { flex-direction: column; align-items: stretch; }
    .door-seam { display: none; }
    .door-enter { margin-left: 0; flex-direction: row; justify-content: center; padding: 16px 20px; }
    .door-sigil { width: 24px; height: 24px; }
  }
  @media (prefers-reduced-motion: reduce) {
    .door-seam::after { animation: none; opacity: .35; top: 40%; }
    .door-enter, .door-sigil { transition: none; }
  }
</style>
