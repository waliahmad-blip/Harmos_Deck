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

  const PIPELINE_STAGES = [
    {
      idx: "01",
      name: "PRE-SETTLEMENT INTERCEPT",
      detail: "Every wire, treasury API call, sovereign directive, or autonomous AI action is intercepted in-flight before finality.",
    },
    {
      idx: "02",
      name: "FAIL-CLOSED POLICY GATE",
      detail: "Deterministic policy and revocation checks evaluate every instruction. If authority is unreachable, execution halts.",
    },
    {
      idx: "03",
      name: "POST-QUANTUM SEALING",
      detail: "Approved and refused instructions are sealed into an append-only chronicle engineered for multi-decade quantum-era retention.",
    },
    {
      idx: "04",
      name: "OFFLINE NOTARY AUDIT",
      detail: "Regulators, central banks, and boards verify exported receipt bundles independently with zero internal database access.",
    },
  ] as const;

  const INSTITUTIONAL_PILLARS = [
    {
      code: "01 · BANKS & PAYMENT NETWORKS",
      title: "STOP UNAUTHORISED FUNDS BEFORE SETTLEMENT",
      body: "Sits in front of SWIFT, FedNow, SEPA, and treasury APIs with zero core-banking rewrite. Halts rogue AI or compromised API transfers in milliseconds and seals every verdict for central bank examination.",
    },
    {
      code: "02 · GOVERNMENTS & MINISTRIES",
      title: "SOVEREIGN CONTROL & ZERO VENDOR TELEMETRY",
      body: "Enforces statutory and clearance rules before automated state systems act. Delivers air-gapped sovereign key custody and offline parliamentary or judicial auditability via the isolated Notary workstation.",
    },
    {
      code: "03 · DEFENCE & CRITICAL INFRA",
      title: "FAIL-CLOSED AUTONOMOUS COMMAND INTEGRITY",
      body: "Protects classified supply chains, grid controllers, and autonomous platforms against compromised C2 APIs. Binds every command to HSM/KMS custody, instant revocation, and RAM-only operator clearance.",
    },
    {
      code: "04 · FORTUNE 500 ENTERPRISE",
      title: "DEPLOY AUTONOMOUS AI WITHOUT LOSING GOVERNANCE",
      body: "Creates a single cryptographic security boundary in front of ERP, procurement, and cloud automation agents. Gives boards and external auditors mathematical proof of every approval, refusal, and appeal.",
    },
  ] as const;

  let gatewayLive = $state(false);
  let planeCount = $state(5);
  let motionPaused = $state(false);

  function onBootKey(e: KeyboardEvent): void {
    if (e.key === "Escape" || e.key === "Enter") onComplete();
  }

  function toggleMotion(): void {
    motionPaused = !motionPaused;
  }

  onMount(() => {
    let alive = true;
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
    return () => {
      alive = false;
    };
  });
</script>

<svelte:window onkeydown={onBootKey} />

<main class="boot-shell" class:motion-paused={motionPaused} aria-label="Harmos AI Sovereign Command Briefing">
  <div class="boot-stage hud-panel proof glass-3 edge-hl">
    <span class="eh-t" aria-hidden="true"></span>
    <span class="eh-b" aria-hidden="true"></span>
    <div class="boot-ambient" aria-hidden="true"></div>

    <!-- Top Command Bar (Zero Dead Space) -->
    <header class="boot-top mono">
      <div class="boot-status">
        <span class="pulse-dot q-sync" class:proof={gatewayLive} class:amber={!gatewayLive}></span>
        <span>
          {KUN_SPEC_PROVENANCE.projectName.toUpperCase()} · {KUN_SPEC_PROVENANCE.companyName.toUpperCase()} ·
          {gatewayLive ? `GATEWAY LIVE (${planeCount} PLANES)` : "GATEWAY STANDBY · FAIL-CLOSED READY"}
        </span>
      </div>
      <div class="boot-top-actions">
        <button type="button" class="boot-ctrl mono" onclick={toggleMotion} aria-pressed={motionPaused}>
          {motionPaused ? "RESUME MOTION" : "PAUSE MOTION"}
        </button>
        <button type="button" class="btn-ghost proof btn-sm mono" onclick={onOpenNotary}>
          ISOLATED NOTARY VERIFIER
        </button>
        <button type="button" class="btn-primary btn-sm mono" onclick={onComplete}>
          SELECT SOVEREIGN DOMAIN &rarr;
        </button>
      </div>
    </header>

    <!-- Live System & Cryptographic Posture Strip -->
    <section class="boot-telemetry mono" aria-label="Sovereign architecture posture">
      <div class="bt-cell"><span>MISSION LAYER</span><strong class="text-proof">PRE-SETTLEMENT INTERCEPTION</strong></div>
      <div class="bt-cell"><span>EXECUTION POSTURE</span><strong class="text-intel">FAIL-CLOSED · ZERO CORE REWRITE</strong></div>
      <div class="bt-cell"><span>OPERATOR CUSTODY</span><strong class="text-amber">RAM-ONLY · 15M AUTO-ZEROIZE</strong></div>
      <div class="bt-cell"><span>REGULATORY AUDIT</span><strong class="text-intel">5-FLAG OFFLINE NOTARY GATE</strong></div>
    </section>

    <!-- Hero Manifesto + Enlarged Original Harmos H Emblem & Live Signal Gate -->
    <section class="boot-hero">
      <div class="boot-hero-copy">
        <div class="boot-kicker mono">
          <span class="badge badge-proof">SOVEREIGN PRE-SETTLEMENT INFRASTRUCTURE</span>
          <span>BUILT FOR BANKS · GOVERNMENTS · DEFENCE · FORTUNE 500</span>
        </div>
        <h1 class="boot-headline font-display spectral-text">
          THE FAIL-CLOSED SECURITY BOUNDARY BEFORE IRREVERSIBLE EXECUTION.
        </h1>
        <p class="boot-manifesto">
          Autonomous AI agents, treasury scripts, and machine-speed APIs can move billions, alter state records, or trigger critical infrastructure in milliseconds. Traditional logging only tells you what went wrong <strong>after</strong> the damage is irreversible. <strong>Harmos AI</strong> sits directly in front of execution: it intercepts every high-value instruction, enforces deterministic policy and revocation checks, seals every verdict with post-quantum cryptographic receipts, and enables regulators to verify integrity offline without ever touching your internal databases.
        </p>
        <div class="boot-cta-row">
          <button type="button" class="btn-primary btn-sm mono" onclick={onComplete}>
            ENTER SOVEREIGN DOMAIN GATEWAY &rarr;
          </button>
          <button type="button" class="btn-ghost proof btn-sm mono" onclick={onOpenNotary}>
            OPEN ISOLATED REGULATOR NOTARY
          </button>
        </div>
      </div>

      <div class="boot-emblem-panel">
        <div class="boot-emblem-frame">
          <div class="boot-logo-wrap">
            <img src="/harmos-logo-clean.png" alt="Harmos AI Emblem" class="boot-logo-img" />
          </div>
          <div class="boot-emblem-meta">
            <div class="boot-brand font-display spectral-text">HARMOS AI</div>
            <div class="boot-tagline mono">PRE-SETTLEMENT SECURITY · POST-QUANTUM SEALING</div>
          </div>
        </div>

        <svg viewBox="0 0 460 96" class="boot-signal-svg" role="img" aria-label="Live pre-settlement interception conduit">
          <line x1="20" y1="48" x2="178" y2="48" class="boot-rail-line" />
          <line x1="282" y1="48" x2="440" y2="48" class="boot-rail-line ok" />
          <rect x="16" y="24" width="112" height="48" rx="6" class="boot-node" />
          <text x="72" y="45" text-anchor="middle" class="boot-n-k">AI / WIRE API</text>
          <text x="72" y="60" text-anchor="middle" class="boot-n-v">UNTRUSTED INPUT</text>

          <rect x="176" y="16" width="108" height="64" rx="7" class="boot-node gate" />
          <text x="230" y="43" text-anchor="middle" class="boot-n-gate">HARMOS GATE</text>
          <text x="230" y="60" text-anchor="middle" class="boot-n-v">HALT OR PQ SEAL</text>

          <rect x="332" y="24" width="112" height="48" rx="6" class="boot-node ok" />
          <text x="388" y="45" text-anchor="middle" class="boot-n-k">SETTLEMENT</text>
          <text x="388" y="60" text-anchor="middle" class="boot-n-v">VERIFIED ONLY</text>
        </svg>
      </div>
    </section>

    <!-- 4-Stage Execution Pipeline -->
    <section class="boot-pipeline" aria-label="Four-stage execution guarantee">
      {#each PIPELINE_STAGES as st}
        <article class="boot-stage-card">
          <div class="boot-st-head mono">
            <span class="boot-st-idx">{st.idx}</span>
            <strong>{st.name}</strong>
          </div>
          <p>{st.detail}</p>
        </article>
      {/each}
    </section>

    <!-- 4 Institutional Domain Value Matrix -->
    <section class="boot-domains" aria-label="What Harmos delivers for each institutional domain">
      {#each INSTITUTIONAL_PILLARS as p}
        <article class="boot-dom-card">
          <div class="boot-dom-code mono">{p.code}</div>
          <h2 class="font-display">{p.title}</h2>
          <p>{p.body}</p>
        </article>
      {/each}
    </section>

    <footer class="boot-foot mono">
      <span>{KUN_SPEC_PROVENANCE.companyName} ({KUN_SPEC_PROVENANCE.companyJurisdiction}) · Code: {KUN_SPEC_PROVENANCE.codeLicence} · Whitepaper: {KUN_SPEC_PROVENANCE.whitepaperId}</span>
      <span>Press [Enter] or [Esc] to enter Sovereign Domain Gateway</span>
    </footer>
  </div>
</main>

<style>
  .boot-shell {
    width: 100vw;
    min-height: 100vh;
    display: flex;
    padding: 0;
  }
  .boot-stage {
    position: relative;
    overflow: hidden;
    overflow: clip;
    width: 100%;
    min-height: 100vh;
    max-width: none;
    border-radius: 0;
    border: 0;
    padding: 1rem 2rem 1.75rem;
    display: flex;
    flex-direction: column;
    gap: 1.05rem;
    isolation: isolate;
  }
  .boot-stage > :not(.boot-ambient) { position: relative; z-index: 1; }
  .boot-ambient {
    position: absolute;
    inset: -25% -15% auto;
    height: 45%;
    pointer-events: none;
    background: radial-gradient(ellipse, rgb(var(--pal-00e5ff) / 0.08), transparent 68%);
    animation: boot-ambient-drift 7.5s ease-in-out infinite;
  }

  .boot-top {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 0.75rem;
    padding-bottom: 0.75rem;
    border-bottom: 1px solid rgb(var(--pal-223048));
    font-size: 0.64rem;
    letter-spacing: 0.11em;
    color: var(--ink-dim);
  }
  .boot-status { display: inline-flex; align-items: center; gap: 0.5rem; }
  .boot-top-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 0.5rem; }
  .boot-ctrl {
    cursor: pointer;
    padding: 0.36rem 0.64rem;
    border-radius: 5px;
    border: 1px solid rgb(var(--pal-223048));
    background: rgb(var(--pal-05070c) / 0.72);
    color: var(--ink-dim);
    font-size: 0.6rem;
    letter-spacing: 0.08em;
  }
  .boot-ctrl:hover { color: var(--ink); border-color: rgb(var(--pal-00e5ff) / 0.65); }

  .boot-telemetry {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 0.7rem;
  }
  .bt-cell {
    padding: 0.6rem 0.85rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-223048));
    background: rgb(var(--pal-05070c) / 0.7);
    display: flex;
    flex-direction: column;
    gap: 0.16rem;
  }
  .bt-cell span { font-size: 0.56rem; letter-spacing: 0.1em; color: var(--ink-faint); }
  .bt-cell strong { font-size: 0.72rem; letter-spacing: 0.06em; }

  .boot-hero {
    display: grid;
    grid-template-columns: minmax(0, 1.35fr) minmax(320px, 0.95fr);
    gap: 1.4rem;
    align-items: stretch;
  }
  .boot-hero-copy {
    padding: 1.25rem 1.4rem;
    border-radius: 8px;
    border: 1px solid rgb(var(--pal-223048));
    background: rgb(var(--pal-05070c) / 0.72);
    display: flex;
    flex-direction: column;
    gap: 0.85rem;
  }
  .boot-kicker { display: flex; flex-wrap: wrap; align-items: center; gap: 0.6rem; font-size: 0.6rem; letter-spacing: 0.1em; color: var(--ink-faint); }
  .boot-headline { font-size: clamp(1.35rem, 2.3vw, 2rem); letter-spacing: 0.09em; line-height: 1.2; }
  .boot-manifesto { font-size: 0.88rem; line-height: 1.68; color: var(--ink-dim); }
  .boot-manifesto strong { color: var(--ink); }
  .boot-cta-row { display: flex; flex-wrap: wrap; gap: 0.6rem; margin-top: auto; padding-top: 0.25rem; }

  .boot-emblem-panel {
    padding: 1.15rem 1.25rem;
    border-radius: 8px;
    border: 1px solid rgb(var(--pal-4aeff7) / 0.35);
    background: rgb(var(--pal-05070c) / 0.78);
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 0.9rem;
  }
  .boot-emblem-frame {
    display: flex;
    align-items: center;
    gap: 1rem;
  }
  .boot-logo-wrap {
    width: 96px;
    height: 96px;
    flex-shrink: 0;
    border-radius: 10px;
    border: 1px solid rgb(var(--pal-00e5ff) / 0.45);
    background: rgb(var(--pal-080e16));
    display: grid;
    place-items: center;
    padding: 0.45rem;
  }
  .boot-logo-img { width: 82px; height: 82px; object-fit: contain; display: block; }
  .boot-logo-svg { color: var(--proof); display: block; }
  .boot-emblem-meta { display: flex; flex-direction: column; gap: 0.25rem; }
  .boot-brand { font-size: 1.6rem; font-weight: 800; letter-spacing: 0.22em; }
  .boot-tagline { font-size: 0.6rem; letter-spacing: 0.1em; color: var(--ink-faint); }

  .boot-signal-svg { width: 100%; height: auto; display: block; }
  .boot-rail-line { stroke: rgb(var(--pal-00e5ff)); stroke-width: 2; stroke-dasharray: 6 5; animation: boot-rail-march 1.2s linear infinite; }
  .boot-rail-line.ok { stroke: rgb(var(--pal-3df08a)); }
  .boot-node { fill: rgb(var(--pal-080e16)); stroke: rgb(var(--pal-3a4a62)); stroke-width: 1.2; }
  .boot-node.gate { stroke: rgb(var(--pal-00e5ff)); fill: rgb(var(--pal-00e5ff) / 0.08); }
  .boot-node.ok { stroke: rgb(var(--pal-3df08a)); fill: rgb(var(--pal-3df08a) / 0.08); }
  .boot-n-k { fill: rgb(var(--pal-4aeff7)); font-family: monospace; font-size: 8.5px; font-weight: 700; }
  .boot-n-gate { fill: rgb(var(--pal-e8ecf1)); font-family: monospace; font-size: 9.5px; font-weight: 800; letter-spacing: 0.06em; }
  .boot-n-v { fill: rgb(var(--pal-94a3b8)); font-family: monospace; font-size: 7.4px; }

  .boot-pipeline {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 0.75rem;
  }
  .boot-stage-card {
    padding: 0.85rem 0.95rem;
    border-radius: 7px;
    border: 1px solid rgb(var(--pal-223048));
    background: rgb(var(--pal-05070c) / 0.68);
    display: flex;
    flex-direction: column;
    gap: 0.4rem;
  }
  .boot-st-head { display: flex; align-items: center; gap: 0.45rem; font-size: 0.64rem; letter-spacing: 0.08em; color: var(--ink); }
  .boot-st-idx { color: var(--proof); font-weight: 800; }
  .boot-stage-card p { font-size: 0.76rem; line-height: 1.52; color: var(--ink-dim); }

  .boot-domains {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 0.75rem;
  }
  .boot-dom-card {
    padding: 0.95rem 1rem;
    border-radius: 7px;
    border: 1px solid rgb(var(--pal-223048));
    border-top: 2px solid rgb(var(--pal-00e5ff) / 0.55);
    background: rgb(var(--pal-05070c) / 0.72);
    display: flex;
    flex-direction: column;
    gap: 0.42rem;
  }
  .boot-dom-code { font-size: 0.58rem; letter-spacing: 0.1em; color: var(--proof); font-weight: 700; }
  .boot-dom-card h2 { font-size: 0.78rem; letter-spacing: 0.07em; color: var(--ink); line-height: 1.35; }
  .boot-dom-card p { font-size: 0.75rem; line-height: 1.55; color: var(--ink-dim); }

  .boot-foot {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 0.6rem;
    padding-top: 0.65rem;
    border-top: 1px solid rgb(var(--pal-223048));
    font-size: 0.62rem;
    color: var(--ink-faint);
  }

  .motion-paused *, .motion-paused *::before, .motion-paused *::after { animation-play-state: paused !important; }
  @keyframes boot-rail-march { to { stroke-dashoffset: -22; } }
  @keyframes boot-ambient-drift { 0%, 100% { transform: translateX(-3%) scale(0.95); opacity: 0.5; } 50% { transform: translateX(3%) scale(1.06); opacity: 0.9; } }

  @media (max-width: 1120px) {
    .boot-hero { grid-template-columns: 1fr; }
    .boot-telemetry, .boot-pipeline, .boot-domains { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  }
  @media (max-width: 680px) {
    .boot-stage { padding: 0.85rem 1rem 1.5rem; }
    .boot-telemetry, .boot-pipeline, .boot-domains { grid-template-columns: 1fr; }
  }
  @media (prefers-reduced-motion: reduce) {
    .boot-shell *, .boot-shell *::before, .boot-shell *::after { animation: none !important; transition-duration: 0.01ms !important; }
  }
</style>
