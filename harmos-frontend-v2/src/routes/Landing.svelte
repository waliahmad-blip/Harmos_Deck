<script lang="ts">
  const merkleAscentPromise = import("../components/MerkleAscent.svelte");
    // LANDING - THE THRESHOLD. Architectural Quantum Astrolabe & Projection
  // Monolith: four public portals orbit a calibrated post-quantum ledger ring
  // with live photon tethers feeding the gimbaled Citadel sovereign core.
  // House ambient (void, aurora, grid-floor, drifting motes) preserved
  // untouched. Pure CSS + SVG, zero libraries.
  import { go } from "../lib/router.svelte";
  import { gate } from "../lib/gateState.svelte";
  import { connectionSummary, deckClock } from "../lib/live.svelte";

  type PortalId = "bazar" | "ask" | "verify" | "forge" | "cockpit";

  interface PortalSpec {
    id: PortalId;
    code: string;
    keyNum: string;
    name: string;
    tag: string;
    line: string;
    primitive: string;
    bearing: string;
    angle: number;
    tx: number;
    ty: number;
    color: string;
    glow: string;
    cta: string;
    operator: boolean;
    aria: string;
  }

  const PORTALS: PortalSpec[] = [
    {
      id: "bazar",
      code: "01",
      keyNum: "1",
      name: "BAZAR",
      tag: "MARKET",
      line: "Browse, post and seal deals in the community square: a notary built into every handshake.",
      primitive: "DUAL-KEY ESCROW · NOTARIZED HANDSHAKE",
      bearing: "315° NW",
      angle: -45,
      tx: 98,
      ty: 98,
      color: "#f59e0b",
      glow: "rgba(245, 158, 11, 0.34)",
      cta: "ENTER THE SQUARE",
      operator: false,
      aria: "Notary: browse, post and seal deals in the community square"
    },
    {
      id: "ask",
      code: "02",
      keyNum: "2",
      name: "ASK",
      tag: "VERDICT",
      line: "Ask anything. Receive a sealed, sourced verdict: free, no signup, no guesswork.",
      primitive: "SEALED CITATION · ZERO SIGNUP",
      bearing: "045° NE",
      angle: 45,
      tx: 362,
      ty: 98,
      color: "#00e5ff",
      glow: "rgba(0, 229, 255, 0.34)",
      cta: "OPEN THE ORACLE",
      operator: false,
      aria: "Ask: ask anything, get a sealed sourced verdict"
    },
    {
      id: "verify",
      code: "03",
      keyNum: "3",
      name: "VERIFY",
      tag: "PROOF",
      line: "Check any receipt's signature, chain link and evidence root: three runes, reported separately.",
      primitive: "3-RUNE AUDIT · SIG / CHAIN / ROOT",
      bearing: "135° SE",
      angle: 135,
      tx: 362,
      ty: 362,
      color: "#67e8f9",
      glow: "rgba(103, 232, 249, 0.34)",
      cta: "RAISE THE MONUMENT",
      operator: false,
      aria: "Verify: check a receipt's signature, chain and evidence"
    },
    {
      id: "forge",
      code: "04",
      keyNum: "4",
      name: "FORGE",
      tag: "PRIMITIVES",
      line: "Forge SHA-512 digests and batch proofs live, in your own browser: see the math yourself.",
      primitive: "LOCAL SHA-512 · BROWSER MERKLE",
      bearing: "225° SW",
      angle: -135,
      tx: 98,
      ty: 362,
      color: "#a855f7",
      glow: "rgba(168, 85, 247, 0.34)",
      cta: "LIGHT THE CRUCIBLE",
      operator: false,
      aria: "Forge: forge SHA-512 and batch proofs live in your browser"
    },
    {
      id: "cockpit",
      code: "05",
      keyNum: "5",
      name: "CITADEL",
      tag: "OPERATOR",
      line: "The sovereign command console: every plane, one quorum, sealed behind your key.",
      primitive: "MULTI-PLANE QUORUM · KEY-GATED",
      bearing: "000° CORE",
      angle: 0,
      tx: 230,
      ty: 230,
      color: "#22c55e",
      glow: "rgba(34, 197, 94, 0.36)",
      cta: "ENTER THE DECK",
      operator: true,
      aria: "Citadel: the Suite A command console"
    }
  ];

  const DIAL_TICKS = Array.from({ length: 36 }, (_, i) => i * 10);

  let activeId = $state<PortalId>("bazar");
  const activePortal = $derived(PORTALS.find((p) => p.id === activeId) ?? PORTALS[0]);

  const summary = $derived(connectionSummary());
  const clock = $derived.by(() => {
    void deckClock.t;
    const d = new Date();
    return `${String(d.getUTCHours()).padStart(2, "0")}:${String(d.getUTCMinutes()).padStart(2, "0")}:${String(d.getUTCSeconds()).padStart(2, "0")}Z`;
  });

  const heartbeat = $derived.by(() => {
    const n = Math.abs(Number(deckClock.t) || 0);
    return `SYNC #${String(n % 10000).padStart(4, "0")}`;
  });

  function enter(id: string, _operator = false): void {
    go("/" + id);
  }

  function key(e: KeyboardEvent, id: string, operator = false): void {
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); enter(id, operator); }
  }

  function onWindowKey(e: KeyboardEvent): void {
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    const t = e.target;
    if (t instanceof HTMLElement && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.tagName === "BUTTON" || t.isContentEditable)) return;

    if (e.key === "1") { e.preventDefault(); activeId = "bazar"; enter("bazar"); }
    else if (e.key === "2") { e.preventDefault(); activeId = "ask"; enter("ask"); }
    else if (e.key === "3") { e.preventDefault(); activeId = "verify"; enter("verify"); }
    else if (e.key === "4") { e.preventDefault(); activeId = "forge"; enter("forge"); }
    else if (e.key === "5") { e.preventDefault(); activeId = "cockpit"; enter("cockpit", true); }
    else if (e.key === "ArrowRight" || e.key === "ArrowDown") {
      e.preventDefault();
      const idx = PORTALS.findIndex((p) => p.id === activeId);
      activeId = PORTALS[(idx + 1) % PORTALS.length].id;
    } else if (e.key === "ArrowLeft" || e.key === "ArrowUp") {
      e.preventDefault();
      const idx = PORTALS.findIndex((p) => p.id === activeId);
      activeId = PORTALS[(idx - 1 + PORTALS.length) % PORTALS.length].id;
    } else if (e.key === "Enter") {
      e.preventDefault();
      enter(activePortal.id, activePortal.operator);
    }
  }

  function trackPointer(e: PointerEvent): void {
    const el = e.currentTarget as HTMLElement;
    const rect = el.getBoundingClientRect();
    el.style.setProperty("--mx", `${((e.clientX - rect.left) / rect.width) * 100}%`);
    el.style.setProperty("--my", `${((e.clientY - rect.top) / rect.height) * 100}%`);
  }
</script>

<svelte:window onkeydown={onWindowKey} />

<div class="landing" data-theme="dark" style="--ac: {activePortal.color}; --ag: {activePortal.glow};">
  <div class="aurora" aria-hidden="true"></div>
  <div class="grid-floor" aria-hidden="true"></div>
  <div class="drift" aria-hidden="true">
    {#each Array(14) as _, i}
      <i style="--dx:{(i * 137) % 100}vw; --dy:{(i * 251) % 100}vh; --dd:{(i % 7) * 1.4}s; --ds:{2 + (i % 4)}s"></i>
    {/each}
  </div>

  <!-- ══ TOP TELEMETRY BAR ══ -->
  <header class="l-top">
    <div class="brand">
      <svg class="brand-mark" viewBox="0 0 64 64" aria-hidden="true">
        <polygon points="32,4 58,18 58,46 32,60 6,46 6,18" fill="none" stroke="rgba(0,229,255,0.28)" stroke-width="1.5"/>
        <path d="M20 14v36M44 14v36M20 32h24" stroke="#00e5ff" stroke-width="5.5" stroke-linecap="round" fill="none"/>
      </svg>
      <div class="brand-text">
        <span class="wordmark font-display">Harmos <span class="spectral">SUITE A</span></span>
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

  <!-- ══ TWO-ZONE ARCHITECTURAL STAGE ══ -->
  <main class="stage">
    <!-- LEFT CHAMBER: THE QUANTUM ASTROLABE & SOVEREIGN CORE -->
    <section class="astrolabe-pane" aria-label="Sovereign Portal Astrolabe" onpointermove={trackPointer}>
      <div class="astro-header mono">
        <span class="astro-coord">AZIMUTH // {activePortal.bearing}</span>
        <span class="astro-status">SUBSTRATE · ML-DSA-87 · {heartbeat}</span>
      </div>

      <div class="astrolabe">
        <!-- Precision SVG Instrument Rings, Calibrated Bezel, Optical Tethers & Slewing Reticle -->
        <svg class="astro-svg" viewBox="0 0 460 460" aria-hidden="true">
          <defs>
            <radialGradient id="core-well" cx="50%" cy="50%" r="50%">
              <stop offset="0%" stop-color="rgba(34, 197, 94, 0.16)"/>
              <stop offset="65%" stop-color="rgba(6, 12, 20, 0.85)"/>
              <stop offset="100%" stop-color="rgba(2, 4, 6, 0)"/>
            </radialGradient>
          </defs>

          <!-- Ambient well -->
          <circle cx="230" cy="230" r="200" fill="url(#core-well)"/>

          <!-- Outer architectural calibration rings -->
          <circle cx="230" cy="230" r="212" fill="none" stroke="rgba(122, 160, 210, 0.14)" stroke-width="1"/>
          <circle class="astro-ring-dash" cx="230" cy="230" r="188" fill="none" stroke="rgba(0, 229, 255, 0.2)" stroke-width="1" stroke-dasharray="3 9"/>
          <circle cx="230" cy="230" r="144" fill="none" stroke="rgba(122, 160, 210, 0.12)" stroke-width="1"/>
          <circle cx="230" cy="230" r="98" fill="none" stroke="rgba(34, 197, 94, 0.24)" stroke-width="1" stroke-dasharray="6 6"/>

          <!-- 360° Calibrated Bezel Ticks -->
          <g class="astro-ticks">
            {#each DIAL_TICKS as deg}
              <line
                x1="230"
                y1={deg % 90 === 0 ? 11 : deg % 45 === 0 ? 13 : 16}
                x2="230"
                y2="21"
                stroke={deg % 45 === 0 ? "rgba(148, 182, 226, 0.45)" : "rgba(122, 160, 210, 0.18)"}
                stroke-width={deg % 90 === 0 ? "1.5" : "1"}
                transform="rotate({deg} 230 230)"
              />
            {/each}
          </g>

          <!-- Cardinal Degree Labels -->
          <g class="astro-deg-labels" fill="rgba(148, 182, 226, 0.36)" font-family="'JetBrains Mono', monospace" font-size="7.5" text-anchor="middle">
            <text x="230" y="9">000°</text>
            <text x="451" y="233">090°</text>
            <text x="230" y="456">180°</text>
            <text x="11" y="233">270°</text>
          </g>

          <!-- Crosshair axes -->
          <line x1="230" y1="24" x2="230" y2="436" stroke="rgba(122, 160, 210, 0.08)" stroke-width="1"/>
          <line x1="24" y1="230" x2="436" y2="230" stroke="rgba(122, 160, 210, 0.08)" stroke-width="1"/>

          <!-- Optical ledger tethers linking all 4 public portals into the core -->
          <line class="astro-tether" class:active={activeId === "bazar"} x1="98" y1="98" x2="230" y2="230" stroke="#f59e0b"/>
          <line class="astro-tether" class:active={activeId === "ask"} x1="362" y1="98" x2="230" y2="230" stroke="#00e5ff"/>
          <line class="astro-tether" class:active={activeId === "verify"} x1="362" y1="362" x2="230" y2="230" stroke="#67e8f9"/>
          <line class="astro-tether" class:active={activeId === "forge"} x1="98" y1="362" x2="230" y2="230" stroke="#a855f7"/>

          <!-- Live Photon Packet traveling along the active orbital tether -->
          {#if activePortal.id !== "cockpit"}
            <g style="--sx: {activePortal.tx}px; --sy: {activePortal.ty}px;">
              <circle class="tether-photon" cx="0" cy="0" r="4" fill={activePortal.color}/>
            </g>
          {/if}

          <!-- Slewing Azimuth Reticle (rotates smoothly to the active portal's bearing) -->
          <g class="astro-reticle" style="transform: rotate({activePortal.angle}deg);">
            <line x1="230" y1="230" x2="230" y2="26" stroke={activePortal.color} stroke-width="1.5" stroke-dasharray="4 4" opacity="0.8"/>
            <polygon points="230,15 224,27 236,27" fill={activePortal.color}/>
            <circle cx="230" cy="230" r="112" fill="none" stroke={activePortal.color} stroke-width="1.6" stroke-dasharray="28 324" opacity="0.88"/>
          </g>
        </svg>

        <!-- 01 BAZAR (NW Orbital Station) -->
        <button type="button" class="orbit-node n-bazar" class:is-active={activeId === "bazar"}
                aria-label={PORTALS[0].aria}
                onpointerenter={() => (activeId = "bazar")}
                onfocus={() => (activeId = "bazar")}
                onclick={() => enter("bazar")}
                onkeydown={(e) => key(e, "bazar")}>
          <span class="node-disc">
            <svg viewBox="0 0 36 36" aria-hidden="true">
              <path d="M8 31 V16 A10 10 0 0 1 28 16 V31" fill="none" stroke="#fbbf24" stroke-width="1.8"/>
              <circle class="mini-pulse" cx="18" cy="11" r="2.2" fill="#fde68a"/>
              <circle cx="18" cy="21" r="5" fill="none" stroke="#fde68a" stroke-width="1.4"/>
            </svg>
          </span>
          <span class="node-code mono">01 · [1]</span>
          <span class="node-label font-display">BAZAR</span>
          <span class="node-sub mono">MARKET · OPEN</span>
        </button>

        <!-- 02 ASK (NE Orbital Station) -->
        <button type="button" class="orbit-node n-ask" class:is-active={activeId === "ask"}
                aria-label={PORTALS[1].aria}
                onpointerenter={() => (activeId = "ask")}
                onfocus={() => (activeId = "ask")}
                onclick={() => enter("ask")}
                onkeydown={(e) => key(e, "ask")}>
          <span class="node-disc">
            <svg viewBox="0 0 36 36" aria-hidden="true">
              <circle cx="18" cy="18" r="10" fill="none" stroke="#00e5ff" stroke-width="1.4" stroke-dasharray="4 3"/>
              <circle class="mini-pulse" cx="18" cy="18" r="5" fill="none" stroke="#67e8f9" stroke-width="1.4"/>
              <circle cx="18" cy="18" r="2.2" fill="#a5f3fc"/>
            </svg>
          </span>
          <span class="node-code mono">02 · [2]</span>
          <span class="node-label font-display">ASK</span>
          <span class="node-sub mono">ORACLE · OPEN</span>
        </button>

        <!-- 03 VERIFY (SE Orbital Station) -->
        <button type="button" class="orbit-node n-verify" class:is-active={activeId === "verify"}
                aria-label={PORTALS[2].aria}
                onpointerenter={() => (activeId = "verify")}
                onfocus={() => (activeId = "verify")}
                onclick={() => enter("verify")}
                onkeydown={(e) => key(e, "verify")}>
          <span class="node-disc">
            <svg viewBox="0 0 36 36" aria-hidden="true">
              <polygon points="18,5 25,11 27,31 9,31 11,11" fill="none" stroke="#67e8f9" stroke-width="1.6"/>
              <path class="mini-pulse" d="M14 20 L17 23 L23 16" fill="none" stroke="#a5f3fc" stroke-width="1.9" stroke-linecap="round"/>
            </svg>
          </span>
          <span class="node-code mono">03 · [3]</span>
          <span class="node-label font-display">VERIFY</span>
          <span class="node-sub mono">PROOF · OPEN</span>
        </button>

        <!-- 04 FORGE (SW Orbital Station) -->
        <button type="button" class="orbit-node n-forge" class:is-active={activeId === "forge"}
                aria-label={PORTALS[3].aria}
                onpointerenter={() => (activeId = "forge")}
                onfocus={() => (activeId = "forge")}
                onclick={() => enter("forge")}
                onkeydown={(e) => key(e, "forge")}>
          <span class="node-disc">
            <svg viewBox="0 0 36 36" aria-hidden="true">
              <circle class="mini-pulse" cx="18" cy="9" r="2.6" fill="#e9d5ff"/>
              <circle cx="11" cy="21" r="2.2" fill="#c084fc"/>
              <circle cx="25" cy="21" r="2.2" fill="#c084fc"/>
              <line x1="18" y1="9" x2="11" y2="21" stroke="#a855f7" stroke-width="1.4"/>
              <line x1="18" y1="9" x2="25" y2="21" stroke="#a855f7" stroke-width="1.4"/>
              <path d="M10 27 H26 L23 32 H13 Z" fill="none" stroke="#c084fc" stroke-width="1.4"/>
            </svg>
          </span>
          <span class="node-code mono">04 · [4]</span>
          <span class="node-label font-display">FORGE</span>
          <span class="node-sub mono">LOCAL · OPEN</span>
        </button>

        <!-- 05 SUITE A (GIMBALED SOVEREIGN CORE AT CENTER) -->
        <button type="button" class="core-sanctum"
                class:is-active={activeId === "cockpit"}
                class:is-unlocked={gate.unlocked}
                aria-label={PORTALS[4].aria}
                onpointerenter={() => (activeId = "cockpit")}
                onfocus={() => (activeId = "cockpit")}
                onclick={() => enter("cockpit", true)}
                onkeydown={(e) => key(e, "cockpit", true)}>
          <svg class="core-ring-1" viewBox="0 0 160 160" aria-hidden="true">
            <polygon points="80,8 142,44 142,116 80,152 18,116 18,44" fill="none" stroke={gate.unlocked ? "#22c55e" : "#f59e0b"} stroke-width="1.5" stroke-dasharray="8 6"/>
          </svg>
          <svg class="core-ring-2" viewBox="0 0 160 160" aria-hidden="true">
            <circle cx="80" cy="80" r="58" fill="none" stroke="rgba(74, 222, 128, 0.38)" stroke-width="1.1" stroke-dasharray="2 5"/>
          </svg>
          <div class="core-badge">
            <span class="core-code mono">05 · [5] CORE</span>
            <span class="core-title font-display">CITADEL</span>
            <span class="core-state mono">{gate.unlocked ? "◈ SESSION ACTIVE" : "◈ OPEN TO EXPLORE"}</span>
          </div>
        </button>
      </div>

      <!-- Unified Post-Quantum Ledger Rail beneath the Astrolabe -->
      <div class="ledger-rail">
        <span class="rail-label mono">PQ LEDGER BUS</span>
        <div class="rail-track" aria-hidden="true">
          <span class="rail-pulse"></span>
        </div>
        <div class="rail-nodes" role="group" aria-label="Ledger Bus Nodes">
          {#each PORTALS as p}
            <button type="button"
                    class="rail-dot"
                    class:active={activeId === p.id}
                    style="--dc: {p.color};"
                    aria-label="Focus {p.name}"
                    onpointerenter={() => (activeId = p.id)}
                    onclick={() => (activeId = p.id)}>
            </button>
          {/each}
        </div>
      </div>
    </section>

    <!-- RIGHT CHAMBER: HERO THESIS & ARTIFACT PROJECTION MONOLITH -->
    <section class="monolith-pane" aria-label="Selected Portal Dossier">
      <div class="hero-block">
        <span class="kicker mono ghost" style="--gd:.05s">◈ CHOOSE YOUR THRESHOLD</span>
        <h1 class="title font-display ghost" style="--gd:.16s">CORE <span class="title-accent">PORTALS</span></h1>
<p class="harmos-plain-sub" data-plain-subtitle="1">Verify what happened, who signed it, and whether it still holds. People trade on Notary; AI agents trade on Mandate.</p>

        <p class="sub ghost" style="--gd:.28s">The court, notary, and escrow for the machine economy. One post-quantum ledger beneath every portal. Four are open to anyone; the command deck answers only to a verified key.</p>
      </div>

      <!-- Live Projection Monolith for the Active Portal -->
      <article class="dossier" onpointermove={trackPointer}>
        <div class="dossier-top mono">
          <span class="d-code">PORTAL {activePortal.code} / 05 · {activePortal.tag}</span>
          <span class="d-bearing">{activePortal.bearing} · KEY [{activePortal.keyNum}]</span>
        </div>

        {#key activePortal.id}
          <div class="d-stage holo-in">
            <div class="d-art">
              <span class="bracket tl" aria-hidden="true"></span>
              <span class="bracket tr" aria-hidden="true"></span>
              <span class="bracket bl" aria-hidden="true"></span>
              <span class="bracket br" aria-hidden="true"></span>

              {#if activePortal.id === "bazar"}
                <svg viewBox="0 0 120 150" aria-hidden="true">
                  <defs><linearGradient id="bz-g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fde68a"/><stop offset="1" stop-color="#f59e0b"/></linearGradient></defs>
                  <path class="bz-arch" d="M22 140 V64 A38 38 0 0 1 98 64 V140" fill="none" stroke="url(#bz-g)" stroke-width="2.2"/>
                  <circle class="bz-lantern" cx="60" cy="40" r="9" fill="#fbbf24"/>
                  <g class="bz-orbit"><circle cx="60" cy="20" r="2.4" fill="#fde68a"/><circle cx="92" cy="78" r="2" fill="#f59e0b"/><circle cx="28" cy="78" r="2" fill="#fcd34d"/></g>
                  <g class="bz-coin">
                    <circle cx="60" cy="86" r="24" fill="none" stroke="url(#bz-g)" stroke-width="2"/>
                    <path d="M60 68 L74 77 V95 L60 104 L46 95 V77 Z" fill="none" stroke="#fde68a" stroke-width="1.4"/>
                    <path d="M52 82 H68 M52 90 H68" stroke="#f59e0b" stroke-width="1.4"/>
                  </g>
                </svg>
              {:else if activePortal.id === "ask"}
                <svg viewBox="0 0 120 120" aria-hidden="true">
                  <g class="ak-rays" stroke="#00e5ff" stroke-width="1.2">
                    <line x1="60" y1="6" x2="60" y2="20"/><line x1="60" y1="100" x2="60" y2="114"/><line x1="6" y1="60" x2="20" y2="60"/><line x1="100" y1="60" x2="114" y2="60"/>
                    <line x1="22" y1="22" x2="32" y2="32"/><line x1="88" y1="88" x2="98" y2="98"/><line x1="98" y1="22" x2="88" y2="32"/><line x1="32" y1="88" x2="22" y2="98"/>
                  </g>
                  <circle class="ak-iris i3" cx="60" cy="60" r="34" fill="none" stroke="#00e5ff" stroke-width="1" opacity="0.35"/>
                  <circle class="ak-iris i2" cx="60" cy="60" r="24" fill="none" stroke="#67e8f9" stroke-width="1.3" opacity="0.55"/>
                  <circle class="ak-iris i1" cx="60" cy="60" r="14" fill="none" stroke="#00e5ff" stroke-width="1.7"/>
                  <path class="ak-sweep" d="M60 60 L60 26 A34 34 0 0 1 90 50 Z" fill="rgba(0,229,255,0.18)"/>
                  <path class="ak-star" d="M60 48 L63 57 L72 60 L63 63 L60 72 L57 63 L48 60 L57 57 Z" fill="#67e8f9"/>
                </svg>
              {:else if activePortal.id === "verify"}
                <svg viewBox="0 0 90 150" aria-hidden="true">
                  <defs><linearGradient id="vf-g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0e1d2d"/><stop offset="1" stop-color="#04080e"/></linearGradient></defs>
                  <path d="M30 12 L60 12 L66 140 L24 140 Z" fill="url(#vf-g)" stroke="#67e8f9" stroke-width="1.5"/>
                  <rect class="vf-scan" x="24" y="12" width="42" height="3.5" fill="rgba(103,232,249,0.65)"/>
                  <path class="vf-rune r1" d="M38 34 L52 34 M45 28 V40" stroke="#67e8f9" stroke-width="2" stroke-linecap="round"/>
                  <path class="vf-rune r2" d="M37 72 H53 M37 78 H53" stroke="#67e8f9" stroke-width="2" stroke-linecap="round"/>
                  <path class="vf-rune r3" d="M38 112 L43 118 L53 106" fill="none" stroke="#67e8f9" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
                  <ellipse cx="45" cy="146" rx="30" ry="4" fill="rgba(103,232,249,0.16)"/>
                </svg>
              {:else if activePortal.id === "forge"}
                <svg viewBox="0 0 120 140" aria-hidden="true">
                  <g stroke="#a855f7" stroke-width="1.3" opacity="0.65">
                    <line x1="60" y1="22" x2="36" y2="56"/><line x1="60" y1="22" x2="84" y2="56"/>
                    <line x1="36" y1="56" x2="24" y2="90"/><line x1="36" y1="56" x2="48" y2="90"/><line x1="84" y1="56" x2="72" y2="90"/><line x1="84" y1="56" x2="96" y2="90"/>
                  </g>
                  <g fill="#c084fc">
                    <circle class="fg-node n0" cx="60" cy="22" r="4.2"/><circle class="fg-node n1" cx="36" cy="56" r="3.5"/><circle class="fg-node n2" cx="84" cy="56" r="3.5"/>
                    <circle class="fg-node n3" cx="24" cy="90" r="3"/><circle class="fg-node n4" cx="48" cy="90" r="3"/><circle class="fg-node n5" cx="72" cy="90" r="3"/><circle class="fg-node n6" cx="96" cy="90" r="3"/>
                  </g>
                  <path d="M34 108 H86 L78 128 H42 Z" fill="none" stroke="#a855f7" stroke-width="1.7"/>
                  <ellipse class="fg-glow" cx="60" cy="112" rx="22" ry="5" fill="rgba(168,85,247,0.45)"/>
                  <circle class="fg-ember e1" cx="52" cy="110" r="2" fill="#e9d5ff"/><circle class="fg-ember e2" cx="60" cy="112" r="1.7" fill="#c084fc"/><circle class="fg-ember e3" cx="68" cy="110" r="2" fill="#e9d5ff"/>
                </svg>
              {:else}
                <svg viewBox="0 0 120 120" aria-hidden="true">
                  <polygon class="qd-hex" points="60,12 102,36 102,84 60,108 18,84 18,36" fill="none" stroke="#22c55e" stroke-width="1.7" stroke-dasharray="7 9"/>
                  <polygon class="qd-hex-inner" points="60,26 90,43 90,77 60,94 30,77 30,43" fill="rgba(34,197,94,0.08)" stroke="#22c55e" stroke-width="1.1" opacity="0.65"/>
                  <path class="qd-h" d="M46 42 V78 M74 42 V78 M46 60 H74" stroke="#4ade80" stroke-width="4.2" stroke-linecap="round" fill="none"/>
                  <g fill="#22c55e"><circle class="qd-dot d1" cx="60" cy="20" r="2.2"/><circle class="qd-dot d2" cx="96" cy="60" r="2.2"/><circle class="qd-dot d3" cx="60" cy="100" r="2.2"/><circle class="qd-dot d4" cx="24" cy="60" r="2.2"/></g>
                </svg>
              {/if}
            </div>

            <div class="d-body">
              <div class="d-tag-row">
                <span class="d-access mono">{activePortal.operator ? "OPERATOR SANCTUM" : "PUBLIC THRESHOLD"}</span>
                {#if activePortal.operator}
                  <span class="d-lock mono" class:open={gate.unlocked}>{gate.unlocked ? "◈ SESSION ACTIVE" : "◈ SIGN IN FOR ACTIONS"}</span>
                {/if}
              </div>
              <h2 class="d-name font-display">{activePortal.name}</h2>
              <p class="d-line">{activePortal.line}</p>
              <span class="d-spec mono">{activePortal.primitive}</span>
            </div>
          </div>
        {/key}

        <button type="button" class="d-cta mono"
                onclick={() => enter(activePortal.id, activePortal.operator)}>
          <span>{activePortal.cta}</span>
          <i>→</i>
        </button>
      </article>

      <!-- Direct 5-Portal Switcher Strip (supports touch + rapid selection) -->
      <nav class="station-strip" aria-label="Portal Index">
        {#each PORTALS as p}
          <button type="button" class="st-pill mono"
                  class:active={activeId === p.id}
                  aria-pressed={activeId === p.id}
                  style="--sc: {p.color};"
                  onpointerenter={() => (activeId = p.id)}
                  onfocus={() => (activeId = p.id)}
                  onclick={() => enter(p.id, p.operator)}>
            <span class="st-num">{p.code}</span>
            <span class="st-name">{p.name}</span>
          </button>
        {/each}
      </nav>
    </section>
  </main>

  <!-- ══ FOOTER ══ -->
  <footer class="l-foot">
    <div class="foot-left mono">
      <span class="foot-line">POST-QUANTUM · NO ACCOUNT NEEDED VERIFICATION · ZERO CLOUD</span>
      <span class="foot-keys">KEYS [1–5] · ARROWS SLEW · ENTER LAUNCH</span>
    </div>
    <nav class="foot-primary mono" aria-label="Primary destinations">
        <button class="foot-nav-btn" data-nav onclick={() => go("/bazar")} type="button">BAZAR</button>
        <button class="foot-nav-btn" data-nav onclick={() => go("/agora")} type="button">AGORA</button>
        <button class="foot-nav-btn" data-nav onclick={() => go("/verify")} type="button">VERIFY</button>
        <button class="foot-nav-btn" data-nav onclick={() => go("/kun")} type="button">KUN</button>
        <button class="foot-nav-btn foot-prof" data-nav onclick={() => go("/profile")} type="button">PROFILE · LABS</button>
      </nav>
      <button class="foot-waitlist mono" data-nav onclick={() => go("/waitlist")} type="button">JOIN THE WAITLIST →</button>
  </footer>
</div>

<!-- Harmos PROVENANCE LATTICE HOLOGRAM -->
<div class="lattice-container">
  {#await merkleAscentPromise then { default: MerkleAscent }}
    <MerkleAscent />
  {/await}
  <div class="lattice-scanline" aria-hidden="true"></div>
  <div class="lattice-edge" aria-hidden="true"></div>
  <span class="lat-bracket tl" aria-hidden="true"></span>
  <span class="lat-bracket tr" aria-hidden="true"></span>
  <span class="lat-bracket bl" aria-hidden="true"></span>
  <span class="lat-bracket br" aria-hidden="true"></span>
  <div class="lattice-hud">
    <span class="hud-dot" aria-hidden="true"></span>
    <span class="hud-text">SOVEREIGN RECEIPT TOPOLOGY · LIVE</span>
  </div>
  <div class="lattice-foot" aria-hidden="true">
    <span class="lf-key">SHA-512</span><span class="lf-sep">·</span><span class="lf-key">BINARY</span><span class="lf-sep">·</span><span class="lf-key">ODD-PROMOTE</span>
  </div>
</div>

<style>
  .landing {
    --ac: var(--aegis);
    --ag: rgba(245, 158, 11, 0.34);
    position: relative;
    min-height: 100vh;
    background: var(--bg-void);
    color: var(--ink-hi);
    overflow-x: hidden;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    align-items: center;
    gap: clamp(10px, 1.8vh, 18px);
    padding: 16px clamp(16px, 3.6vw, 48px) 16px;
    z-index: 0;
  }

  /* ── house ambient - preserved verbatim ───────────────────── */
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
  .ghost { animation: ghost-in 1.1s cubic-bezier(0.2,0.7,0.1,1) both; animation-delay: var(--gd, 0s); }
  @keyframes ghost-in { 0% { opacity: 0; filter: blur(14px); transform: translateY(10px); } 60% { opacity: 0.72; filter: blur(4px); } 100% { opacity: 1; filter: blur(0); transform: none; } }

  /* ── top HUD bar ─────────────────────────────────────────── */
  .l-top { width: 100%; max-width: 1320px; display: flex; justify-content: space-between; align-items: center; gap: 12px; padding-bottom: 10px; border-bottom: 1px solid rgba(122,160,210,0.1); }
  .brand { display: flex; align-items: center; gap: 11px; min-width: 0; }
  .brand-mark { width: 36px; height: 36px; filter: drop-shadow(0 0 10px rgba(0,229,255,0.45)); }
  .wordmark { font-size: 15px; font-weight: 700; letter-spacing: 0.08em; display: block; color: var(--sc-azure-97); }
  .spectral { background: linear-gradient(90deg, var(--harmos), var(--steel-violet), var(--aegis)); -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent; }
  .edition { font-size: 7.5px; letter-spacing: 0.24em; color: rgba(122,160,210,0.48); display: block; margin-top: 2px; }
  .l-top-right { display: flex; align-items: center; gap: 10px; }
  .conn-chip { display: inline-flex; align-items: center; gap: 6px; font-size: 7.5px; letter-spacing: 0.1em; padding: 5px 10px; border-radius: 6px; border: 1px solid rgba(122,160,210,0.16); background: rgba(8,12,18,0.68); color: rgba(168,200,240,0.75); }
  .conn-chip[data-tone="intel"] { border-color: rgba(0,229,255,0.34); color: var(--acc-soft); }
  .conn-chip[data-tone="amber"] { border-color: rgba(245,158,11,0.34); color: var(--warn-hi); }
  .conn-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--aegis); }
  .conn-dot.live { background: var(--ok); box-shadow: 0 0 8px var(--ok); animation: blink 1.6s ease-in-out infinite; }
  @keyframes blink { 50% { opacity: 0.4; } }
  .utc { font-size: 8.5px; letter-spacing: 0.14em; color: rgba(148,182,226,0.6); padding: 4px 8px; border-radius: 6px; border: 1px solid rgba(122,160,210,0.1); background: rgba(8,12,18,0.45); }

  /* ── two-zone architectural stage ────────────────────────── */
  .stage {
    width: 100%;
    max-width: 1320px;
    flex: 1;
    display: grid;
    grid-template-columns: 1.08fr 0.92fr;
    gap: clamp(20px, 3vw, 44px);
    align-items: center;
  }

  /* ── LEFT: QUANTUM ASTROLABE & SOVEREIGN CORE ────────────── */
  .astrolabe-pane {
    --mx: 50%;
    --my: 50%;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 12px;
    padding: 16px 18px 14px;
    border-radius: 24px;
    background:
      radial-gradient(360px circle at var(--mx) var(--my), color-mix(in srgb, var(--ac) 8%, transparent), transparent 72%),
      linear-gradient(165deg, rgba(10, 17, 28, 0.65), rgba(4, 7, 12, 0.9));
    border: 1px solid rgba(122, 160, 210, 0.14);
    box-shadow: inset 0 1px 0 rgba(255,255,255,0.08), 0 20px 50px rgba(0,0,0,0.5);
    backdrop-filter: blur(16px);
  }
  .astro-header {
    width: 100%;
    display: flex;
    justify-content: space-between;
    gap: 8px;
    font-size: 7.5px;
    letter-spacing: 0.18em;
    color: rgba(148, 182, 226, 0.55);
  }
  .astro-coord { color: var(--ac); transition: color 0.3s ease; }

  .astrolabe {
    position: relative;
    width: min(100%, 444px);
    aspect-ratio: 1;
    display: grid;
    place-items: center;
  }
  .astro-svg { width: 100%; height: 100%; overflow: visible; pointer-events: none; }
  .astro-ring-dash { transform-origin: 230px 230px; animation: slow-spin 48s linear infinite; }
  @keyframes slow-spin { to { transform: rotate(360deg); } }

  .astro-tether { stroke-width: 1; stroke-dasharray: 4 6; opacity: 0.24; transition: opacity 0.35s ease, stroke-width 0.35s ease; }
  .astro-tether.active { opacity: 0.92; stroke-width: 2; stroke-dasharray: none; }

  /* Photon packet traveling from active orbital station to core */
  .tether-photon {
    filter: drop-shadow(0 0 6px var(--ac));
    animation: photon-feed 1.8s cubic-bezier(0.35, 0, 0.2, 1) infinite;
  }
  @keyframes photon-feed {
    0% { transform: translate(var(--sx), var(--sy)) scale(0.6); opacity: 0; }
    15% { opacity: 1; }
    85% { opacity: 1; }
    100% { transform: translate(230px, 230px) scale(1.2); opacity: 0; }
  }

  .astro-reticle {
    transform-origin: 230px 230px;
    transition: transform 0.55s cubic-bezier(0.22, 1, 0.36, 1);
  }

  /* Orbital Waypoint Nodes (01–04) */
  .orbit-node {
    position: absolute;
    transform: translate(-50%, -50%);
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 3px;
    padding: 9px 11px;
    min-width: 98px;
    border-radius: 16px;
    cursor: pointer;
    color: var(--ink-hi);
    background: linear-gradient(165deg, rgba(14, 22, 36, 0.9), rgba(5, 9, 15, 0.96));
    border: 1px solid rgba(122, 160, 210, 0.2);
    box-shadow: 0 10px 26px rgba(0, 0, 0, 0.55), inset 0 1px 0 rgba(255, 255, 255, 0.1);
    transition: transform 0.3s cubic-bezier(0.2, 0.7, 0.1, 1), border-color 0.3s ease, box-shadow 0.3s ease;
  }
  .n-bazar  { left: 21.3%; top: 21.3%; --nc: var(--aegis); --ng: rgba(245,158,11,0.4); }
  .n-ask    { left: 78.7%; top: 21.3%; --nc: var(--harmos); --ng: rgba(0,229,255,0.4); }
  .n-verify { left: 78.7%; top: 78.7%; --nc: var(--acc-soft); --ng: rgba(103,232,249,0.4); }
  .n-forge  { left: 21.3%; top: 78.7%; --nc: var(--steel-violet); --ng: rgba(168,85,247,0.4); }

  .orbit-node:hover, .orbit-node:focus-visible, .orbit-node.is-active {
    outline: none;
    transform: translate(-50%, -50%) scale(1.07);
    border-color: var(--nc);
    box-shadow: 0 14px 34px var(--ng), inset 0 0 18px color-mix(in srgb, var(--nc) 16%, transparent);
  }
  .node-disc { width: 32px; height: 32px; display: grid; place-items: center; }
  .node-disc svg { width: 30px; height: 30px; }
  .mini-pulse { animation: mini-breathe 2.4s ease-in-out infinite; }
  @keyframes mini-breathe { 0%,100% { opacity: 0.5; } 50% { opacity: 1; } }
  .node-code { font-size: 7px; letter-spacing: 0.16em; color: var(--nc); }
  .node-label { font-size: 12px; font-weight: 700; letter-spacing: 0.08em; color: var(--sc-azure-97-4); }
  .node-sub { font-size: 6.5px; letter-spacing: 0.16em; color: rgba(148, 182, 226, 0.55); }

  /* Gimbaled Sovereign Core at Center (05 SUITE A) */
  .core-sanctum {
    position: relative;
    width: 154px;
    height: 154px;
    border-radius: 50%;
    cursor: pointer;
    display: grid;
    place-items: center;
    background: radial-gradient(circle, rgba(12, 32, 24, 0.94), rgba(4, 9, 13, 0.98));
    border: 1px solid rgba(245, 158, 11, 0.35);
    box-shadow: 0 0 40px rgba(245, 158, 11, 0.12), inset 0 0 24px rgba(34, 197, 94, 0.12);
    transition: transform 0.35s cubic-bezier(0.2, 0.7, 0.1, 1), border-color 0.35s ease, box-shadow 0.35s ease;
  }
  .core-sanctum.is-unlocked {
    border-color: rgba(34, 197, 94, 0.42);
    box-shadow: 0 0 44px rgba(34, 197, 94, 0.2), inset 0 0 26px rgba(34, 197, 94, 0.16);
  }
  .core-sanctum:hover, .core-sanctum:focus-visible, .core-sanctum.is-active {
    outline: none;
    transform: scale(1.06);
    border-color: var(--ok-soft);
    box-shadow: 0 0 56px rgba(34, 197, 94, 0.38), inset 0 0 30px rgba(34, 197, 94, 0.22);
  }
  .core-ring-1, .core-ring-2 { position: absolute; inset: 4px; width: calc(100% - 8px); height: calc(100% - 8px); pointer-events: none; }
  .core-ring-1 { animation: qd-spin 18s linear infinite; }
  .core-ring-2 { animation: qd-spin 26s linear infinite reverse; }
  .core-badge { position: relative; z-index: 1; display: flex; flex-direction: column; align-items: center; gap: 3px; text-align: center; }
  .core-code { font-size: 7px; letter-spacing: 0.16em; color: var(--ok-soft); }
  .core-title { font-size: 14px; font-weight: 700; letter-spacing: 0.08em; color: var(--sc-azure-97); text-shadow: 0 0 16px rgba(34, 197, 94, 0.45); }
  .core-state { font-size: 6.8px; letter-spacing: 0.14em; padding: 2px 7px; border-radius: 999px; border: 1px solid rgba(245, 158, 11, 0.45); color: var(--warn-hi); background: rgba(245, 158, 11, 0.08); margin-top: 2px; }
  .core-sanctum.is-unlocked .core-state { border-color: rgba(34, 197, 94, 0.5); color: var(--ok-soft); background: rgba(34, 197, 94, 0.1); }

  /* Unified Post-Quantum Ledger Rail */
  .ledger-rail {
    width: 100%;
    display: grid;
    grid-template-columns: auto 1fr auto;
    align-items: center;
    gap: 10px;
    padding-top: 8px;
    border-top: 1px solid rgba(122, 160, 210, 0.1);
  }
  .rail-label { font-size: 7px; letter-spacing: 0.18em; color: rgba(148, 182, 226, 0.5); }
  .rail-track { position: relative; height: 2px; background: rgba(122, 160, 210, 0.16); border-radius: 999px; overflow: hidden; }
  .rail-pulse { position: absolute; inset: 0; width: 28%; background: linear-gradient(90deg, transparent, var(--ac), transparent); animation: rail-flow 3.2s linear infinite; }
  @keyframes rail-flow { 0% { transform: translateX(-120%); } 100% { transform: translateX(420%); } }
  .rail-nodes { display: flex; align-items: center; gap: 7px; }
  .rail-dot { width: 8px; height: 8px; padding: 0; border: none; border-radius: 50%; cursor: pointer; background: rgba(122, 160, 210, 0.26); transition: transform 0.25s ease, background 0.25s ease, box-shadow 0.25s ease; }
  .rail-dot:hover, .rail-dot.active { background: var(--dc); transform: scale(1.35); box-shadow: 0 0 8px var(--dc); }

  /* ── RIGHT: HERO THESIS & ARTIFACT PROJECTION MONOLITH ─────── */
  .monolith-pane {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }
  .hero-block { display: flex; flex-direction: column; gap: 8px; }
  .kicker { font-size: 9.5px; letter-spacing: 0.32em; color: var(--acc-soft); }
  .title { font-size: clamp(26px, 3.6vw, 46px); margin: 0; letter-spacing: 0.03em; line-height: 1.06; }
  .title-accent { background: linear-gradient(92deg, var(--harmos), var(--steel-violet), var(--aegis), var(--harmos)); background-size: 220% 100%; -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent; animation: sheen 7s linear infinite; }
  @keyframes sheen { to { background-position: 220% 0; } }
  .sub { font-size: 12.5px; line-height: 1.6; color: var(--sc-slate-66); margin: 0; max-width: 54ch; }

  /* Projection Dossier Card */
  .dossier {
    --mx: 25%;
    --my: 25%;
    position: relative;
    display: flex;
    flex-direction: column;
    gap: 16px;
    padding: 20px 22px;
    border-radius: 22px;
    background:
      radial-gradient(280px circle at var(--mx) var(--my), color-mix(in srgb, var(--ac) 14%, transparent), transparent 70%),
      linear-gradient(165deg, rgba(13, 21, 34, 0.82), rgba(5, 9, 15, 0.96));
    border: 1px solid color-mix(in srgb, var(--ac) 44%, rgba(122, 160, 210, 0.16));
    box-shadow: 0 22px 54px rgba(0, 0, 0, 0.55), 0 0 36px var(--ag), inset 0 1px 0 rgba(255, 255, 255, 0.12);
    backdrop-filter: blur(16px);
    transition: border-color 0.35s ease, box-shadow 0.35s ease;
  }
  .dossier-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 8px;
    letter-spacing: 0.2em;
    color: rgba(168, 200, 240, 0.62);
    padding-bottom: 10px;
    border-bottom: 1px solid rgba(122, 160, 210, 0.12);
  }
  .d-code { color: var(--ac); }

  .d-stage {
    display: grid;
    grid-template-columns: 128px 1fr;
    gap: 18px;
    align-items: center;
  }
  .holo-in {
    animation: holo-materialize 0.28s cubic-bezier(0.2, 0.8, 0.2, 1) both;
  }
  @keyframes holo-materialize {
    0% { opacity: 0.2; filter: blur(6px); transform: translateY(4px) scale(0.985); }
    100% { opacity: 1; filter: blur(0); transform: none; }
  }

  .d-art {
    position: relative;
    width: 128px;
    height: 150px;
    display: grid;
    place-items: center;
    border-radius: 16px;
    background: radial-gradient(circle at 50% 45%, color-mix(in srgb, var(--ac) 10%, transparent), rgba(3, 6, 11, 0.78));
    border: 1px solid rgba(122, 160, 210, 0.14);
  }
  .d-art svg { width: auto; height: 132px; overflow: visible; }

  /* Viewfinder corner brackets inside artifact chamber */
  .bracket { position: absolute; width: 9px; height: 9px; border-color: color-mix(in srgb, var(--ac) 65%, transparent); border-style: solid; pointer-events: none; }
  .bracket.tl { top: 6px; left: 6px; border-width: 1.5px 0 0 1.5px; border-radius: 2px 0 0 0; }
  .bracket.tr { top: 6px; right: 6px; border-width: 1.5px 1.5px 0 0; border-radius: 0 2px 0 0; }
  .bracket.bl { bottom: 6px; left: 6px; border-width: 0 0 1.5px 1.5px; border-radius: 0 0 0 2px; }
  .bracket.br { bottom: 6px; right: 6px; border-width: 0 1.5px 1.5px 0; border-radius: 0 0 2px 0; }

  .d-body { display: flex; flex-direction: column; gap: 7px; }
  .d-tag-row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .d-access { font-size: 8px; letter-spacing: 0.24em; color: var(--ac); }
  .d-lock { font-size: 7.5px; letter-spacing: 0.14em; padding: 2px 8px; border-radius: 999px; border: 1px solid rgba(245,158,11,0.45); color: var(--warn-hi); background: rgba(245,158,11,0.08); }
  .d-lock.open { border-color: rgba(34,197,94,0.45); color: var(--ok-soft); background: rgba(34,197,94,0.08); }
  .d-name { font-size: clamp(22px, 2.4vw, 30px); margin: 0; letter-spacing: 0.06em; color: var(--sc-azure-97-4); text-shadow: 0 0 24px var(--ag); }
  .d-line { font-size: 12px; line-height: 1.6; color: var(--sc-azure-76); margin: 0; }
  .d-spec { align-self: flex-start; font-size: 7.5px; letter-spacing: 0.16em; padding: 4px 9px; border-radius: 6px; border: 1px solid rgba(122,160,210,0.16); background: rgba(4,8,14,0.6); color: rgba(168,200,240,0.72); margin-top: 2px; }

  .d-cta {
    width: 100%;
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 13px 18px;
    border-radius: 12px;
    cursor: pointer;
    font-size: 9.5px;
    font-weight: 700;
    letter-spacing: 0.22em;
    color: var(--sc-azure-3);
    background: var(--ac);
    border: none;
    box-shadow: 0 8px 26px var(--ag);
    transition: transform 0.25s ease, filter 0.25s ease;
  }
  .d-cta:hover, .d-cta:focus-visible { outline: none; transform: translateY(-2px); filter: brightness(1.08); }
  .d-cta i { font-style: normal; font-size: 13px; transition: transform 0.25s ease; }
  .d-cta:hover i { transform: translateX(5px); }

  /* 5-Station Quick Switcher Strip */
  .station-strip {
    display: grid;
    grid-template-columns: repeat(5, 1fr);
    gap: 8px;
  }
  .st-pill {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 2px;
    padding: 8px 6px;
    border-radius: 10px;
    cursor: pointer;
    background: rgba(8, 13, 22, 0.72);
    border: 1px solid rgba(122, 160, 210, 0.14);
    color: rgba(168, 200, 240, 0.7);
    transition: border-color 0.25s ease, color 0.25s ease, transform 0.25s ease;
  }
  .st-pill:hover, .st-pill:focus-visible, .st-pill.active {
    outline: none;
    border-color: var(--sc);
    color: var(--sc-azure-97-4);
    transform: translateY(-2px);
    box-shadow: 0 6px 18px color-mix(in srgb, var(--sc) 24%, transparent);
  }
  .st-num { font-size: 7px; letter-spacing: 0.16em; color: var(--sc); }
  .st-name { font-size: 8px; font-weight: 600; letter-spacing: 0.12em; }

  /* ── SVG Artifact Keyframes ──────────────────────────────── */
  .bz-coin { transform-origin: 60px 86px; animation: bz-spin 12s linear infinite; }
  .bz-orbit { transform-origin: 60px 78px; animation: bz-spin 8s linear infinite reverse; }
  .bz-lantern { animation: bz-flicker 2.4s ease-in-out infinite; filter: drop-shadow(0 0 8px var(--aegis)); }
  .bz-arch { stroke-dasharray: 320; stroke-dashoffset: 320; animation: bz-draw 1.6s ease forwards .1s; }
  @keyframes bz-spin { to { transform: rotate(360deg); } }
  @keyframes bz-flicker { 0%,100% { opacity: 0.9; } 45% { opacity: 0.5; } 70% { opacity: 1; } }
  @keyframes bz-draw { to { stroke-dashoffset: 0; } }

  .ak-iris { transform-origin: 60px 60px; }
  .ak-iris.i1 { animation: ak-pulse 2.6s ease-in-out infinite; }
  .ak-iris.i2 { animation: ak-pulse 2.6s ease-in-out infinite .3s; }
  .ak-iris.i3 { animation: ak-pulse 2.6s ease-in-out infinite .6s; }
  .ak-sweep { transform-origin: 60px 60px; animation: ak-spin 4s linear infinite; }
  .ak-rays { animation: ak-rays 3s ease-in-out infinite; }
  .ak-star { transform-origin: 60px 60px; animation: ak-star 2.6s ease-in-out infinite; filter: drop-shadow(0 0 6px var(--harmos)); }
  @keyframes ak-pulse { 0%,100% { transform: scale(1); opacity: 0.5; } 50% { transform: scale(1.12); opacity: 1; } }
  @keyframes ak-spin { to { transform: rotate(360deg); } }
  @keyframes ak-rays { 0%,100% { opacity: 0.3; } 50% { opacity: 0.9; } }
  @keyframes ak-star { 0%,100% { transform: scale(1) rotate(0); } 50% { transform: scale(1.2) rotate(45deg); } }

  .vf-scan { animation: vf-scan 3.4s ease-in-out infinite; }
  .vf-rune { opacity: 0.2; filter: drop-shadow(0 0 5px var(--acc-soft)); }
  .vf-rune.r1 { animation: vf-ignite 3.4s ease-in-out infinite; }
  .vf-rune.r2 { animation: vf-ignite 3.4s ease-in-out infinite .5s; }
  .vf-rune.r3 { animation: vf-ignite 3.4s ease-in-out infinite 1s; }
  @keyframes vf-scan { 0% { transform: translateY(0); opacity: 0; } 15% { opacity: 0.85; } 85% { opacity: 0.85; } 100% { transform: translateY(124px); opacity: 0; } }
  @keyframes vf-ignite { 0%,20% { opacity: 0.2; } 35%,80% { opacity: 1; } 100% { opacity: 0.2; } }

  .fg-node { animation: fg-pulse 2.2s ease-in-out infinite; filter: drop-shadow(0 0 5px var(--steel-violet)); }
  .fg-node.n1 { animation-delay: .2s; } .fg-node.n2 { animation-delay: .4s; } .fg-node.n3 { animation-delay: .6s; }
  .fg-node.n4 { animation-delay: .8s; } .fg-node.n5 { animation-delay: 1s; } .fg-node.n6 { animation-delay: 1.2s; }
  .fg-glow { animation: fg-glow 2s ease-in-out infinite; }
  .fg-ember { animation: fg-rise 2.4s ease-in infinite; }
  .fg-ember.e2 { animation-delay: .8s; } .fg-ember.e3 { animation-delay: 1.5s; }
  @keyframes fg-pulse { 0%,100% { opacity: 0.5; } 50% { opacity: 1; } }
  @keyframes fg-glow { 0%,100% { opacity: 0.4; } 50% { opacity: 0.9; } }
  @keyframes fg-rise { 0% { transform: translateY(0); opacity: 0; } 20% { opacity: 1; } 100% { transform: translateY(-46px); opacity: 0; } }

  .qd-hex { transform-origin: 60px 60px; animation: qd-spin 16s linear infinite; }
  .qd-hex-inner { transform-origin: 60px 60px; animation: qd-spin 22s linear infinite reverse; }
  .qd-h { filter: drop-shadow(0 0 8px rgba(34,197,94,0.6)); animation: qd-breathe 3s ease-in-out infinite; }
  .qd-dot { animation: qd-dot 2s ease-in-out infinite; }
  .qd-dot.d2 { animation-delay: .5s; } .qd-dot.d3 { animation-delay: 1s; } .qd-dot.d4 { animation-delay: 1.5s; }
  @keyframes qd-spin { to { transform: rotate(360deg); } }
  @keyframes qd-breathe { 0%,100% { opacity: 0.8; } 50% { opacity: 1; } }
  @keyframes qd-dot { 0%,100% { opacity: 0.3; } 50% { opacity: 1; } }

  /* ── footer ──────────────────────────────────────────────── */
  .l-foot { width: 100%; max-width: 1320px; display: flex; align-items: center; justify-content: space-between; gap: 12px; padding-top: 10px; border-top: 1px solid rgba(122,160,210,0.1); }
  .foot-left { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
  .foot-line { font-size: 8px; letter-spacing: 0.2em; color: rgba(122,160,210,0.45); }
  .foot-keys { font-size: 7.5px; letter-spacing: 0.16em; padding: 2px 7px; border-radius: 4px; border: 1px solid rgba(122,160,210,0.14); color: rgba(148,182,226,0.55); }
  .foot-waitlist { font: inherit; font-size: 9px; letter-spacing: 0.18em; color: var(--viz-6); background: transparent; border: 1px solid rgba(122,160,210,0.3); border-radius: 999px; padding: 6px 14px; cursor: pointer; transition: border-color 0.2s, color 0.2s; }
  .foot-waitlist:hover { border-color: rgba(0,229,255,0.5); color: var(--acc-soft); }

  @media (max-width: 1024px) {
    .stage { grid-template-columns: 1fr; gap: 22px; }
    .astrolabe { width: min(100%, 380px); }
    .hero-block { text-align: center; align-items: center; }
  }
  @media (max-width: 540px) {
    .astrolabe { width: min(100%, 310px); }
    .orbit-node { min-width: 80px; padding: 6px 7px; }
    .node-label { font-size: 10px; }
    .core-sanctum { width: 120px; height: 120px; }
    .core-title { font-size: 12px; }
    .d-stage { grid-template-columns: 1fr; text-align: center; }
    .d-art { margin: 0 auto; }
    .d-tag-row, .d-spec { align-self: center; justify-content: center; }
    .station-strip { grid-template-columns: repeat(3, 1fr); }
    .edition, .foot-keys { display: none; }
    .l-foot { flex-direction: column; align-items: flex-start; gap: 8px; }
  }
  @media (prefers-reduced-motion: reduce) {
    .ghost, .astro-ring-dash, .tether-photon, .mini-pulse, .holo-in, .rail-pulse,
    .bz-coin, .bz-orbit, .bz-lantern, .bz-arch, .ak-iris, .ak-sweep, .ak-rays, .ak-star,
    .vf-scan, .vf-rune, .fg-node, .fg-glow, .fg-ember,
    .qd-hex, .qd-hex-inner, .qd-h, .qd-dot, .title-accent, .grid-floor, .drift i, .conn-dot.live { animation: none; }
    .ghost, .holo-in { opacity: 1; filter: none; transform: none; }
    .bz-arch { stroke-dashoffset: 0; }
    .vf-rune { opacity: 1; }
  }
  .lattice-container { position: relative; width: 100%; max-width: 1200px; height: 70vh; min-height: 680px; margin: 2rem auto; border: 1px solid rgba(171, 93, 247, 0.2); border-radius: 4px; background: rgba(2, 3, 4, 0.6); backdrop-filter: blur(8px); overflow: hidden; box-shadow: 0 0 40px rgba(171, 93, 247, 0.05), inset 0 0 20px rgba(2, 3, 4, 0.8); }
  .lattice-scanline { position: absolute; inset: 0; pointer-events: none; background: repeating-linear-gradient(0deg, transparent, transparent 2px, rgba(171, 93, 247, 0.02) 2px, rgba(171, 93, 247, 0.02) 4px); z-index: 5; }

  /* ── Lattice stage micro-detail ─────────────────────────────────────── */
  .lattice-container {
    transition: border-color 0.35s ease, box-shadow 0.45s ease;
  }
  .lattice-container:hover {
    border-color: rgba(171, 93, 247, 0.38);
    box-shadow: 0 0 56px rgba(171, 93, 247, 0.10), inset 0 0 24px rgba(2, 3, 4, 0.86);
  }
  .lattice-edge {
    position: absolute; inset: 0; z-index: 4; pointer-events: none;
    background:
      linear-gradient(to bottom, rgba(2,3,4,0.72) 0%, rgba(2,3,4,0) 14%),
      linear-gradient(to top,    rgba(2,3,4,0.78) 0%, rgba(2,3,4,0) 16%),
      linear-gradient(to right,  rgba(2,3,4,0.55) 0%, rgba(2,3,4,0) 8%),
      linear-gradient(to left,   rgba(2,3,4,0.55) 0%, rgba(2,3,4,0) 8%);
  }
  .lat-bracket {
    position: absolute; width: 18px; height: 18px; z-index: 6;
    pointer-events: none; opacity: 0.34;
    transition: opacity 0.35s ease, width 0.35s ease, height 0.35s ease;
  }
  .lat-bracket.tl { top: 8px;    left: 8px;    border-top: 1px solid var(--violet); border-left: 1px solid var(--violet); }
  .lat-bracket.tr { top: 8px;    right: 8px;   border-top: 1px solid var(--violet); border-right: 1px solid var(--violet); }
  .lat-bracket.bl { bottom: 8px; left: 8px;    border-bottom: 1px solid var(--violet); border-left: 1px solid var(--violet); }
  .lat-bracket.br { bottom: 8px; right: 8px;   border-bottom: 1px solid var(--violet); border-right: 1px solid var(--violet); }
  .lattice-container:hover .lat-bracket { opacity: 0.8; width: 24px; height: 24px; }
  .lattice-hud {
    position: absolute; bottom: 14px; left: 16px; z-index: 3;
    display: flex; align-items: center; gap: 8px; pointer-events: none;
    font-family: 'JetBrains Mono', monospace; font-size: 9px;
    letter-spacing: 0.15em; color: rgba(171, 93, 247, 0.72);
    text-shadow: 0 0 10px rgba(171, 93, 247, 0.25);
    transition: color 0.35s ease;
  }
  .lattice-container:hover .lattice-hud { color: rgba(196, 132, 252, 0.92); }
  .hud-dot {
    width: 4px; height: 4px; border-radius: 50%; background: var(--violet);
    box-shadow: 0 0 8px var(--violet); animation: lattice-pulse 2s ease-in-out infinite;
  }
  .lattice-foot {
    position: absolute; bottom: 14px; right: 16px; z-index: 3;
    display: flex; align-items: center; gap: 7px; pointer-events: none;
    font-family: 'JetBrains Mono', monospace; font-size: 8px; letter-spacing: 0.14em;
  }
  .lf-key {
    color: rgba(168, 200, 240, 0.62); padding: 2px 7px; border-radius: 4px;
    border: 1px solid rgba(122, 160, 210, 0.16); background: rgba(8, 12, 18, 0.55);
  }
  .lf-sep { color: rgba(122, 160, 210, 0.32); }
  @keyframes lattice-pulse { 0%, 100% { opacity: 0.4; transform: scale(1); } 50% { opacity: 1; transform: scale(1.25); } }
  @media (max-width: 760px) {
    .lattice-foot { display: none; }
    .lattice-hud { font-size: 8px; bottom: 12px; left: 12px; letter-spacing: 0.12em; }
    .lat-bracket { width: 14px; height: 14px; }
    .lattice-container:hover .lat-bracket { width: 18px; height: 18px; }
  }
  @media (prefers-reduced-motion: reduce) {
    .hud-dot { animation: none; opacity: 0.85; }
    .lattice-container, .lat-bracket, .lattice-hud { transition: none; }
  }

  /* reduced-motion guard */
  @media (prefers-reduced-motion: reduce) {
    .core-ring-1 { animation: none; }
    .core-ring-2 { animation: none; }
    .ak-iris.i1 { animation: none; }
    .ak-iris.i2 { animation: none; }
    .ak-iris.i3 { animation: none; }
    .vf-rune.r1 { animation: none; }
    .vf-rune.r2 { animation: none; }
    .vf-rune.r3 { animation: none; }
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }

  .foot-primary {
    display: inline-flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
  }
  .foot-nav-btn {
    font: inherit;
    font-size: 9.5px;
    letter-spacing: 0.16em;
    padding: 5px 10px;
    color: var(--ink-dim);
    background: transparent;
    border: 1px solid var(--line);
    border-radius: 4px;
    cursor: pointer;
    transition: border-color 0.2s ease, color 0.2s ease;
  }
  .foot-nav-btn:hover,
  .foot-nav-btn:focus-visible {
    color: var(--ink-hi, var(--ink));
    border-color: var(--acc);
    outline: none;
  }
  .foot-nav-btn.foot-prof {
    border-color: var(--line-strong, var(--line));
    color: var(--ink);
  }
</style>
