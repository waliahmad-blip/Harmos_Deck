<script lang="ts">
  import { onMount } from "svelte";
  import { contractV1 } from "../lib/api";
  import { KUN_SPEC_PROVENANCE } from "../lib/kunNumbers";

  let {
    onComplete,
    onOpenNotary,
  }: {
    onComplete: () => void;
    onOpenNotary: () => void;
  } = $props();

  interface BootMovement {
    readonly step: string;
    readonly code: string;
    readonly title: string;
    readonly body: string;
    readonly metric: string;
  }

  const MOVEMENTS: readonly BootMovement[] = [
    {
      step: "01",
      code: "PRE-SETTLEMENT INTERCEPTION",
      title: "STOP UNAUTHORISED AI & API INSTRUCTIONS BEFORE EXECUTION",
      body: "Harmos intercepts high-value banking, sovereign, defense, and enterprise instructions at machine speed before funds move or systems act.",
      metric: "FAIL-CLOSED POLICY GATE · ZERO CORE REPLACEMENT",
    },
    {
      step: "02",
      code: "POST-QUANTUM SEALING",
      title: "MULTI-DECADE CRYPTOGRAPHIC INTEGRITY FOR SOVEREIGN RECORDS",
      body: "Every approved or refused instruction is bound into an append-only chronicle with post-quantum signatures and Harmos wide-digest engineering.",
      metric: "POST-QUANTUM RECEIPTS · 20,000-BIT TARGET LADDER",
    },
    {
      step: "03",
      code: "ISOLATED REGULATORY AUDIT",
      title: "OFFLINE VERIFICATION WITH ZERO INTERNAL DATABASE ACCESS",
      body: "Regulators, central banks, and oversight bodies verify exported receipt bundles independently through the isolated Notary workstation.",
      metric: "5-BOOLEAN SERVER GATE · ZERO INTERNAL TELEMETRY",
    },
  ];

  const vernierTicks = Array.from({ length: 36 }, (_, i) => i);

  let activeIdx = $state(0);
  let gatewayLive = $state(false);
  let planeCount = $state(0);
  let motionPaused = $state(false);
  let progressPct = $state(0);

  const current = $derived(MOVEMENTS[activeIdx] ?? MOVEMENTS[0]);

  function onBootKey(e: KeyboardEvent): void {
    if (e.key === "Escape") onComplete();
    else if (e.key === "ArrowRight") nextStep();
    else if (e.key === "ArrowLeft" && activeIdx > 0) {
      activeIdx -= 1;
      progressPct = Math.round(((activeIdx + 1) / MOVEMENTS.length) * 100);
    } else if (e.key === "1" || e.key === "2" || e.key === "3") {
      activeIdx = Number(e.key) - 1;
      progressPct = Math.round(((activeIdx + 1) / MOVEMENTS.length) * 100);
    }
  }

  function toggleMotion(): void {
    motionPaused = !motionPaused;
  }

  function nextStep(): void {
    if (activeIdx < MOVEMENTS.length - 1) {
      activeIdx += 1;
      progressPct = Math.round(((activeIdx + 1) / MOVEMENTS.length) * 100);
    } else {
      onComplete();
    }
  }

  onMount(() => {
    let alive = true;
    const reduced =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    contractV1
      .systemHealth()
      .then((res) => {
        if (!alive) return;
        if (res && res.ok !== false) {
          gatewayLive = true;
          planeCount = res.planes ? Object.keys(res.planes).length : 5;
        }
      })
      .catch(() => {});

    if (reduced) {
      progressPct = 100;
      return () => {
        alive = false;
      };
    }

    progressPct = 34;
    const t1 = setTimeout(() => {
      if (!alive || motionPaused) return;
      activeIdx = 1;
      progressPct = 68;
    }, 2400);
    const t2 = setTimeout(() => {
      if (!alive || motionPaused) return;
      activeIdx = 2;
      progressPct = 100;
    }, 4800);

    return () => {
      alive = false;
      clearTimeout(t1);
      clearTimeout(t2);
    };
  });
</script>

<svelte:window onkeydown={onBootKey} />

<main class="boot-shell" class:motion-paused={motionPaused} aria-label="Harmos AI Institutional Initialization">
  <div class="boot-stage hud-panel proof glass-3 spectral-border edge-hl">
    <span class="eh-t" aria-hidden="true"></span>
    <span class="eh-b" aria-hidden="true"></span>
    <span class="boot-corner tl" aria-hidden="true"></span>
    <span class="boot-corner tr" aria-hidden="true"></span>
    <span class="boot-corner bl" aria-hidden="true"></span>
    <span class="boot-corner br" aria-hidden="true"></span>
    <div class="boot-ambient" aria-hidden="true"></div>

    <header class="boot-top mono">
      <div class="boot-status">
        <span class="pulse-dot q-sync" class:proof={gatewayLive} class:amber={!gatewayLive}></span>
        <span>
          {KUN_SPEC_PROVENANCE.projectName.toUpperCase()} ·
          {gatewayLive ? `GATEWAY LIVE (${planeCount} PLANES)` : "STANDBY INITIALIZATION"}
        </span>
      </div>
      <div class="boot-top-actions">
        <button type="button" class="boot-ctrl mono" onclick={toggleMotion} aria-pressed={motionPaused}>
          {motionPaused ? "RESUME MOTION" : "PAUSE MOTION"}
        </button>
        <button type="button" class="boot-ctrl mono" onclick={onComplete}>SKIP INTRO</button>
      </div>
    </header>

    <div class="boot-center">
      <div class="boot-crest-wrap">
        <svg viewBox="0 0 200 200" class="boot-crest-svg" role="img" aria-labelledby="boot-emblem-title boot-emblem-desc">
          <title id="boot-emblem-title">Harmos AI Sovereign Initialization Emblem</title>
          <desc id="boot-emblem-desc">Calibrated 36-tick vernier dial, counter-rotating gyro rings, and optical scan beam framing the hexagonal Harmos emblem.</desc>
          <defs>
            <clipPath id="boot-hex-clip">
              <polygon points="100,32 158,66 158,134 100,168 42,134 42,66" />
            </clipPath>
            <linearGradient id="boot-scan-grad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="rgb(var(--pal-00e5ff))" stop-opacity="0" />
              <stop offset="50%" stop-color="rgb(var(--pal-00e5ff))" stop-opacity="0.35" />
              <stop offset="100%" stop-color="rgb(var(--pal-00e5ff))" stop-opacity="0" />
            </linearGradient>
          </defs>

          <circle cx="100" cy="100" r="92" class="boot-ring outer" />
          <circle cx="100" cy="100" r="76" class="boot-ring mid" />

          <g class="boot-vernier">
            {#each vernierTicks as tick}
              <line
                x1="100"
                y1="6"
                x2="100"
                y2={tick % 9 === 0 ? 15 : tick % 3 === 0 ? 12 : 9}
                transform={"rotate(" + tick * 10 + " 100 100)"}
                class="boot-tick"
                class:major={tick % 9 === 0}
              />
            {/each}
          </g>

          <g class="boot-orbit-group">
            <path d="M 100 18 A 82 82 0 0 1 171 59" class="boot-arc" />
            <path d="M 100 182 A 82 82 0 0 1 29 141" class="boot-arc" />
            <circle cx="100" cy="18" r="3.2" class="boot-sat" />
            <circle cx="100" cy="182" r="3.2" class="boot-sat" />
          </g>

          <g class="boot-gyro-inner">
            <circle cx="100" cy="100" r="68" class="boot-gyro-ring" />
          </g>

          <circle cx="100" cy="100" r="44" class="boot-core-pulse" />
          <polygon points="100,32 158,66 158,134 100,168 42,134 42,66" class="boot-hex" />
          <polygon points="100,44 147,72 147,128 100,156 53,128 53,72" class="boot-hex inner" />

          <g clip-path="url(#boot-hex-clip)">
            <rect x="40" y="30" width="120" height="22" fill="url(#boot-scan-grad)" class="boot-scan-beam" />
          </g>

          <path d="M 78 72 L 90 72 L 90 94 L 110 94 L 110 72 L 122 72 L 122 128 L 110 128 L 110 106 L 90 106 L 90 128 L 78 128 Z" class="boot-h-mark" />
        </svg>
        <div class="boot-brand font-display spectral-text">HARMOS AI</div>
        <div class="boot-tagline mono">PRE-SETTLEMENT SECURITY · POST-QUANTUM SEALING · SOVEREIGN AUDIT</div>
      </div>

      <div class="boot-movement">
        {#key activeIdx}
          <div class="boot-mov-card">
            <div class="boot-mov-meta mono">
              <span class="badge badge-proof">MOVEMENT {current.step} / 03</span>
              <span class="boot-mov-code">{current.code}</span>
            </div>
            <h1 class="boot-mov-title font-display">{current.title}</h1>
            <p class="boot-mov-body">{current.body}</p>
            <div class="boot-mov-metric mono">{current.metric}</div>
          </div>
        {/key}

        <div class="boot-handshake mono" aria-label="Initialization handshake channels">
          <div class="boot-hs-node" class:live={gatewayLive}><span>01</span><strong>HEALTH</strong></div>
          <i class="boot-hs-line" class:live={gatewayLive}></i>
          <div class="boot-hs-node" class:live={activeIdx >= 1}><span>02</span><strong>POLICY</strong></div>
          <i class="boot-hs-line" class:live={activeIdx >= 2}></i>
          <div class="boot-hs-node" class:live={activeIdx >= 2}><span>03</span><strong>VAULT</strong></div>
        </div>

        <div class="boot-dots" role="tablist" aria-label="Initialization movements">
          {#each MOVEMENTS as mov, idx}
            <button
              type="button"
              class="boot-dot mono"
              class:active={activeIdx === idx}
              onclick={() => { activeIdx = idx; progressPct = Math.round(((idx + 1) / MOVEMENTS.length) * 100); }}
            >
              <span>{mov.step}</span>
              <small>{mov.code}</small>
            </button>
          {/each}
        </div>
      </div>
    </div>

    <div class="boot-progress-track" aria-hidden="true">
      <div class="boot-progress-fill" style={`width: ${progressPct}%`}></div>
    </div>

    <footer class="boot-foot">
      <div class="boot-foot-meta mono">
        <span>{KUN_SPEC_PROVENANCE.companyName} ({KUN_SPEC_PROVENANCE.companyJurisdiction})</span>
        <span>Code: {KUN_SPEC_PROVENANCE.codeLicence} · Whitepaper: {KUN_SPEC_PROVENANCE.whitepaperId} · Keys: [1-3] Jump · [Esc] Skip</span>
      </div>
      <div class="boot-foot-actions">
        <button type="button" class="btn-ghost proof btn-sm mono" onclick={onOpenNotary}>
          ISOLATED NOTARY VERIFIER
        </button>
        <button type="button" class="btn-primary btn-sm mono" onclick={nextStep}>
          {activeIdx < MOVEMENTS.length - 1 ? "NEXT BRIEFING ->" : "SELECT SOVEREIGN DOMAIN ->"}
        </button>
      </div>
    </footer>
  </div>
</main>

<style>
  .boot-shell {
    min-height: 100vh;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 1.5rem 1.25rem;
  }
  .boot-stage {
    position: relative;
    overflow: hidden;
    overflow: clip;
    width: min(1060px, 100%);
    padding: 1.65rem 1.8rem;
    display: flex;
    flex-direction: column;
    gap: 1.3rem;
    isolation: isolate;
  }
  .boot-stage > :not(.boot-ambient):not(.boot-corner) { position: relative; z-index: 1; }
  .boot-corner {
    position: absolute;
    width: 14px;
    height: 14px;
    pointer-events: none;
    border-color: rgb(var(--pal-00e5ff) / 0.65);
    z-index: 2;
  }
  .boot-corner.tl { top: 8px; left: 8px; border-top: 1.5px solid; border-left: 1.5px solid; }
  .boot-corner.tr { top: 8px; right: 8px; border-top: 1.5px solid; border-right: 1.5px solid; }
  .boot-corner.bl { bottom: 8px; left: 8px; border-bottom: 1.5px solid; border-left: 1.5px solid; }
  .boot-corner.br { bottom: 8px; right: 8px; border-bottom: 1.5px solid; border-right: 1.5px solid; }

  .boot-ambient {
    position: absolute;
    inset: -30% -15% auto;
    height: 55%;
    pointer-events: none;
    background: radial-gradient(ellipse, rgb(var(--pal-00e5ff) / 0.1), transparent 68%);
    animation: boot-ambient-drift 7.5s ease-in-out infinite;
  }
  .boot-top {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 0.75rem;
    padding-bottom: 0.8rem;
    border-bottom: 1px solid rgb(var(--pal-223048));
    font-size: 0.64rem;
    letter-spacing: 0.12em;
    color: var(--ink-dim);
  }
  .boot-status { display: inline-flex; align-items: center; gap: 0.5rem; }
  .boot-top-actions { display: flex; flex-wrap: wrap; gap: 0.45rem; }
  .boot-ctrl {
    cursor: pointer;
    padding: 0.34rem 0.62rem;
    border-radius: 5px;
    border: 1px solid rgb(var(--pal-223048));
    background: rgb(var(--pal-05070c) / 0.7);
    color: var(--ink-dim);
    font-size: 0.6rem;
    letter-spacing: 0.08em;
  }
  .boot-ctrl:hover { color: var(--ink); border-color: rgb(var(--pal-00e5ff) / 0.65); }

  .boot-center {
    display: grid;
    grid-template-columns: minmax(250px, 320px) minmax(0, 1fr);
    gap: 1.65rem;
    align-items: center;
  }
  .boot-crest-wrap {
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    gap: 0.55rem;
    padding: 0.4rem;
  }
  .boot-crest-svg { width: 192px; height: 192px; display: block; }
  .boot-ring { fill: none; stroke: rgb(var(--pal-223048)); stroke-width: 1; stroke-dasharray: 2 5; }
  .boot-ring.outer { stroke: rgb(var(--pal-4aeff7) / 0.35); }
  .boot-tick { stroke: rgb(var(--pal-4aeff7) / 0.35); stroke-width: 1; }
  .boot-tick.major { stroke: rgb(var(--pal-00e5ff) / 0.85); stroke-width: 1.5; }
  .boot-orbit-group { transform-origin: 100px 100px; animation: boot-orbit-spin 18s linear infinite; }
  .boot-gyro-inner { transform-origin: 100px 100px; animation: boot-gyro-rev 14s linear infinite; }
  .boot-gyro-ring { fill: none; stroke: rgb(var(--pal-3df08a) / 0.36); stroke-width: 1.1; stroke-dasharray: 10 8; }
  .boot-arc { fill: none; stroke: rgb(var(--pal-00e5ff)); stroke-width: 2.2; stroke-linecap: round; }
  .boot-sat { fill: rgb(var(--pal-3df08a)); }
  .boot-core-pulse {
    fill: none;
    stroke: rgb(var(--pal-00e5ff) / 0.5);
    stroke-width: 1.2;
    transform-box: fill-box;
    transform-origin: center;
    animation: boot-core-ping 2.8s ease-out infinite;
  }
  .boot-hex { fill: rgb(var(--pal-05070c) / 0.85); stroke: rgb(var(--pal-00e5ff) / 0.72); stroke-width: 1.5; }
  .boot-hex.inner { fill: rgb(var(--pal-00e5ff) / 0.06); stroke: rgb(var(--pal-3df08a) / 0.45); stroke-dasharray: 4 3; }
  .boot-scan-beam { animation: boot-scan-beam 3.2s ease-in-out infinite; }
  .boot-h-mark { fill: rgb(var(--pal-e8ecf1)); }
  .boot-brand { font-size: 1.55rem; font-weight: 800; letter-spacing: 0.24em; }
  .boot-tagline { font-size: 0.58rem; letter-spacing: 0.11em; color: var(--ink-faint); line-height: 1.5; }

  .boot-movement { display: flex; flex-direction: column; gap: 0.9rem; min-width: 0; }
  .boot-mov-card { display: flex; flex-direction: column; gap: 0.75rem; animation: row-in 340ms ease-out both; }
  .boot-mov-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 0.6rem; font-size: 0.66rem; letter-spacing: 0.12em; }
  .boot-mov-code { color: var(--proof); font-weight: 700; }
  .boot-mov-title { font-size: clamp(1.2rem, 2.2vw, 1.65rem); letter-spacing: 0.08em; line-height: 1.25; color: var(--ink); }
  .boot-mov-body { font-size: 0.88rem; line-height: 1.65; color: var(--ink-dim); }
  .boot-mov-metric {
    padding: 0.55rem 0.8rem;
    border-radius: 6px;
    background: rgb(var(--pal-05070c) / 0.65);
    border-left: 2.5px solid rgb(var(--pal-00e5ff));
    color: var(--proof);
    font-size: 0.68rem;
    letter-spacing: 0.09em;
  }

  .boot-handshake {
    display: grid;
    grid-template-columns: auto 1fr auto 1fr auto;
    align-items: center;
    gap: 0.5rem;
    padding: 0.5rem 0.75rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-223048));
    background: rgb(var(--pal-05070c) / 0.55);
    font-size: 0.6rem;
    letter-spacing: 0.08em;
  }
  .boot-hs-node { display: inline-flex; align-items: center; gap: 0.38rem; color: var(--ink-faint); }
  .boot-hs-node span { color: var(--ink-faint); }
  .boot-hs-node.live { color: var(--intel); }
  .boot-hs-node.live span { color: var(--proof); }
  .boot-hs-line {
    height: 1.5px;
    background: repeating-linear-gradient(90deg, rgb(var(--pal-223048)) 0 6px, transparent 6px 12px);
  }
  .boot-hs-line.live {
    background: repeating-linear-gradient(90deg, rgb(var(--pal-3df08a)) 0 6px, transparent 6px 12px);
    background-size: 24px 2px;
    animation: boot-rail-march 1.2s linear infinite;
  }

  .boot-dots { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 0.55rem; }
  .boot-dot {
    cursor: pointer;
    text-align: left;
    padding: 0.55rem 0.68rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-223048));
    background: rgb(var(--pal-05070c) / 0.6);
    color: var(--ink-dim);
    display: flex;
    flex-direction: column;
    gap: 0.18rem;
    transition: border-color 180ms ease, background 180ms ease;
  }
  .boot-dot span { font-size: 0.62rem; color: var(--proof); font-weight: 700; }
  .boot-dot small { font-size: 0.56rem; letter-spacing: 0.05em; line-height: 1.35; }
  .boot-dot.active {
    border-color: rgb(var(--pal-00e5ff) / 0.8);
    background: rgb(var(--pal-00e5ff) / 0.12);
    color: var(--ink);
  }

  .boot-progress-track { height: 3px; border-radius: 999px; background: rgb(var(--pal-223048)); overflow: hidden; }
  .boot-progress-fill { height: 100%; background: linear-gradient(90deg, rgb(var(--pal-00e5ff)), rgb(var(--pal-3df08a))); transition: width 420ms cubic-bezier(0.22, 1, 0.36, 1); }

  .boot-foot { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 0.85rem; }
  .boot-foot-meta { display: flex; flex-direction: column; gap: 0.15rem; font-size: 0.64rem; color: var(--ink-faint); }
  .boot-foot-actions { display: flex; flex-wrap: wrap; gap: 0.55rem; }

  .motion-paused *, .motion-paused *::before, .motion-paused *::after { animation-play-state: paused !important; }
  @keyframes boot-orbit-spin { to { transform: rotate(360deg); } }
  @keyframes boot-gyro-rev { to { transform: rotate(-360deg); } }
  @keyframes boot-scan-beam { 0%, 100% { transform: translateY(0px); } 50% { transform: translateY(118px); } }
  @keyframes boot-core-ping { from { transform: scale(0.75); opacity: 0.8; } to { transform: scale(1.45); opacity: 0; } }
  @keyframes boot-rail-march { from { background-position: 0 0; } to { background-position: 24px 0; } }
  @keyframes boot-ambient-drift { 0%, 100% { transform: translateX(-3%) scale(0.95); opacity: 0.55; } 50% { transform: translateX(3%) scale(1.06); opacity: 0.95; } }

  @media (max-width: 840px) {
    .boot-center { grid-template-columns: 1fr; }
    .boot-dots { grid-template-columns: 1fr; }
  }
  @media (prefers-reduced-motion: reduce) {
    .boot-shell *, .boot-shell *::before, .boot-shell *::after { animation: none !important; transition-duration: 0.01ms !important; }
  }
</style>
