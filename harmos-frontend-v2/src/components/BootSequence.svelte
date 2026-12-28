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

  interface GhostIntel {
    readonly id: string;
    readonly group: "PIPELINE" | "DOMAIN" | "MISSION";
    readonly code: string;
    readonly label: string;
    readonly title: string;
    readonly body: string;
  }

  const MISSION_INTEL: GhostIntel = {
    id: "mission",
    group: "MISSION",
    code: "SOVEREIGN PRE-SETTLEMENT INFRASTRUCTURE",
    label: "HARMOS AI CORE",
    title: "THE FAIL-CLOSED SECURITY BOUNDARY BEFORE IRREVERSIBLE EXECUTION",
    body: "Autonomous AI agents, treasury scripts, and machine-speed APIs can move billions, alter state records, or trigger critical infrastructure in milliseconds. Traditional logging only tells you what went wrong after the damage is irreversible. Harmos AI sits directly in front of execution: it intercepts every high-value instruction, enforces deterministic policy and revocation checks, seals every verdict with post-quantum cryptographic receipts, and enables regulators to verify integrity offline without ever touching your internal databases.",
  };

  const PIPELINE_NODES: readonly GhostIntel[] = [
    {
      id: "p1",
      group: "PIPELINE",
      code: "STAGE 01",
      label: "01 · INTERCEPT",
      title: "PRE-SETTLEMENT INTERCEPTION",
      body: "Every wire, treasury API call, sovereign directive, or autonomous AI action is intercepted in-flight before finality.",
    },
    {
      id: "p2",
      group: "PIPELINE",
      code: "STAGE 02",
      label: "02 · POLICY GATE",
      title: "FAIL-CLOSED POLICY GATE",
      body: "Deterministic policy and revocation checks evaluate every instruction. If authority is unreachable, execution halts automatically.",
    },
    {
      id: "p3",
      group: "PIPELINE",
      code: "STAGE 03",
      label: "03 · PQ SEAL",
      title: "POST-QUANTUM SEALING",
      body: "Approved and refused instructions are sealed into an append-only chronicle engineered for multi-decade quantum-era retention.",
    },
    {
      id: "p4",
      group: "PIPELINE",
      code: "STAGE 04",
      label: "04 · NOTARY",
      title: "OFFLINE NOTARY AUDIT",
      body: "Regulators, central banks, and boards verify exported receipt bundles independently with zero internal database access.",
    },
  ];

  const DOMAIN_NODES: readonly GhostIntel[] = [
    {
      id: "d1",
      group: "DOMAIN",
      code: "01 · BANKS & PAYMENT NETWORKS",
      label: "BANKS & PAYMENTS",
      title: "STOP UNAUTHORISED FUNDS BEFORE SETTLEMENT",
      body: "Sits in front of SWIFT, FedNow, SEPA, and treasury APIs with zero core-banking rewrite. Halts rogue AI or compromised API transfers in milliseconds and seals every verdict for central bank examination.",
    },
    {
      id: "d2",
      group: "DOMAIN",
      code: "02 · GOVERNMENTS & MINISTRIES",
      label: "GOVERNMENTS",
      title: "SOVEREIGN CONTROL & ISOLATED OVERSIGHT AUDIT",
      body: "Enforces statutory and clearance rules before automated state systems act. Delivers sovereign key custody and independent parliamentary or judicial receipt verification via the isolated Notary workstation.",
    },
    {
      id: "d3",
      group: "DOMAIN",
      code: "03 · DEFENCE & CRITICAL INFRA",
      label: "DEFENCE & INFRA",
      title: "FAIL-CLOSED AUTONOMOUS COMMAND INTEGRITY",
      body: "Protects classified supply chains, grid controllers, and autonomous platforms against compromised C2 APIs. Binds every command to HSM/KMS custody, instant revocation, and RAM-only operator clearance.",
    },
    {
      id: "d4",
      group: "DOMAIN",
      code: "04 · FORTUNE 500 ENTERPRISE",
      label: "FORTUNE 500",
      title: "DEPLOY AUTONOMOUS AI WITHOUT LOSING GOVERNANCE",
      body: "Creates a single cryptographic security boundary in front of ERP, procurement, and cloud automation agents. Gives boards and external auditors mathematical proof of every approval, refusal, and appeal.",
    },
  ];

  let gatewayLive = $state(false);
  let planeCount = $state(5);
  let motionPaused = $state(false);
  let activeGhost = $state<GhostIntel | null>(null);
  let fadeTimer: ReturnType<typeof setTimeout> | null = null;

  function revealGhost(item: GhostIntel): void {
    if (fadeTimer) {
      clearTimeout(fadeTimer);
      fadeTimer = null;
    }
    activeGhost = item;
  }

  function scheduleGhostFade(): void {
    if (fadeTimer) clearTimeout(fadeTimer);
    fadeTimer = setTimeout(() => {
      activeGhost = null;
      fadeTimer = null;
    }, 4500);
  }

  function onBootKey(e: KeyboardEvent): void {
    if (e.key === "Escape") onComplete();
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
      if (fadeTimer) clearTimeout(fadeTimer);
    };
  });
</script>

<svelte:window onkeydown={onBootKey} />

<main class="bh-shell" class:motion-paused={motionPaused} aria-label="Harmos AI Sovereign Command Entry">
  <div class="bh-stage">
    <div class="bh-aurora" aria-hidden="true"></div>
    <div class="bh-grid-plane" aria-hidden="true"></div>

    <!-- Minimal Top Command Strip -->
    <header class="bh-top mono">
      <div class="bh-status">
        <span class="pulse-dot q-sync" class:proof={gatewayLive} class:amber={!gatewayLive}></span>
        <span>
          {KUN_SPEC_PROVENANCE.projectName.toUpperCase()} ·
          {gatewayLive ? `GATEWAY LIVE (${planeCount} PLANES)` : "STANDBY · FAIL-CLOSED"}
        </span>
      </div>
      <div class="bh-top-actions">
        <button type="button" class="bh-ctrl mono" onclick={toggleMotion} aria-pressed={motionPaused}>
          {motionPaused ? "RESUME MOTION" : "PAUSE MOTION"}
        </button>
        <button type="button" class="btn-ghost proof btn-sm mono" onclick={onOpenNotary}>
          ISOLATED NOTARY
        </button>
        <button type="button" class="btn-primary btn-sm mono" onclick={onComplete}>
          ENTER SOVEREIGN DOMAINS &rarr;
        </button>
      </div>
    </header>

    <!-- Centerpiece Chamber: Monumental Harmos H Logo + Ghost Projection -->
    <section class="bh-center">
      <button
        type="button"
        class="bh-monolith"
        onmouseenter={() => revealGhost(MISSION_INTEL)}
        onmouseleave={scheduleGhostFade}
        onfocus={() => revealGhost(MISSION_INTEL)}
        onblur={scheduleGhostFade}
        onclick={() => revealGhost(MISSION_INTEL)}
        aria-label="Inspect Harmos AI Sovereign Mission"
      >
        <span class="bh-halo outer" aria-hidden="true"></span>
        <span class="bh-halo inner" aria-hidden="true"></span>
        <span class="bh-lens-sweep" aria-hidden="true"></span>
        <div class="bh-logo-core">
          <img src="/harmos-logo-clean.png" alt="Harmos AI Emblem" class="bh-logo-img" />
        </div>
      </button>

      <div class="bh-title-block">
        <h1 class="bh-brand font-display spectral-text">HARMOS AI</h1>
        <p class="bh-sub mono">PRE-SETTLEMENT SECURITY · POST-QUANTUM SEALING · OFFLINE REGULATORY AUDIT</p>
      </div>

      <!-- Ghost-Hologram Projection Zone (Reveals on Hover, Auto-Dissolves) -->
      <div class="bh-ghost-zone" aria-live="polite">
        {#if activeGhost}
          {#key activeGhost.id}
            <article class="bh-ghost-card">
              <div class="bh-ghost-meta mono">
                <span class="badge badge-proof">{activeGhost.group}</span>
                <span>{activeGhost.code}</span>
              </div>
              <h2 class="bh-ghost-title font-display">{activeGhost.title}</h2>
              <p class="bh-ghost-body">{activeGhost.body}</p>
            </article>
          {/key}
        {:else}
          <p class="bh-ghost-hint mono">
            HOVER THE HARMOS EMBLEM OR ANY NODE BELOW TO MATERIALIZE BRIEFING INTEL
          </p>
        {/if}
      </div>

      <!-- Primary Entry Action -->
      <div class="bh-cta-bar">
        <button type="button" class="btn-primary btn-sm mono" onclick={onComplete}>
          SELECT SOVEREIGN DOMAIN &rarr;
        </button>
        <button type="button" class="btn-ghost proof btn-sm mono" onclick={onOpenNotary}>
          OPEN ISOLATED REGULATOR NOTARY
        </button>
      </div>
    </section>

    <!-- Sleek Uncongested Interactive Telemetry Dock (Hover to Materialize Ghost Intel) -->
    <section class="bh-dock" aria-label="Interactive briefing nodes">
      <div class="bh-dock-row">
        <span class="bh-dock-tag mono">PIPELINE</span>
        <div class="bh-pill-strip">
          {#each PIPELINE_NODES as node}
            <button
              type="button"
              class="bh-pill mono"
              class:active={activeGhost?.id === node.id}
              onmouseenter={() => revealGhost(node)}
              onmouseleave={scheduleGhostFade}
              onfocus={() => revealGhost(node)}
              onblur={scheduleGhostFade}
              onclick={() => revealGhost(node)}
            >
              {node.label}
            </button>
          {/each}
        </div>
      </div>

      <div class="bh-dock-row">
        <span class="bh-dock-tag mono">DOMAINS</span>
        <div class="bh-pill-strip">
          {#each DOMAIN_NODES as node}
            <button
              type="button"
              class="bh-pill domain mono"
              class:active={activeGhost?.id === node.id}
              onmouseenter={() => revealGhost(node)}
              onmouseleave={scheduleGhostFade}
              onfocus={() => revealGhost(node)}
              onblur={scheduleGhostFade}
              onclick={() => revealGhost(node)}
            >
              {node.label}
            </button>
          {/each}
        </div>
      </div>
    </section>

    <footer class="bh-foot mono">
      <span>{KUN_SPEC_PROVENANCE.companyName} ({KUN_SPEC_PROVENANCE.companyJurisdiction}) · {KUN_SPEC_PROVENANCE.codeLicence}</span>
      <span>RAM-ONLY OPERATOR VAULT · ZERO CORE REWRITE · [ESC] ENTER</span>
    </footer>
  </div>
</main>

<style>
  .bh-shell {
    width: 100vw;
    min-height: 100vh;
    display: flex;
    background: var(--bg-0, rgb(var(--pal-020406)));
  }
  .bh-stage {
    position: relative;
    overflow: hidden;
    overflow: clip;
    width: 100%;
    min-height: 100vh;
    padding: 1.15rem 2.25rem 1.35rem;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 1rem;
    isolation: isolate;
  }
  .bh-stage > :not(.bh-aurora):not(.bh-grid-plane) { position: relative; z-index: 1; }

  .bh-aurora {
    position: absolute;
    inset: -20% -10%;
    pointer-events: none;
    background:
      radial-gradient(circle at 50% 38%, rgb(var(--pal-00e5ff) / 0.14), transparent 46%),
      radial-gradient(circle at 22% 68%, rgb(var(--pal-3df08a) / 0.07), transparent 42%),
      radial-gradient(circle at 78% 68%, rgb(var(--pal-8b5cf6) / 0.08), transparent 42%);
    animation: bh-aurora-breathe 9s ease-in-out infinite;
  }
  .bh-grid-plane {
    position: absolute;
    inset: 0;
    pointer-events: none;
    background-image:
      linear-gradient(90deg, rgb(var(--pal-4aeff7) / 0.03) 1px, transparent 1px),
      linear-gradient(0deg, rgb(var(--pal-4aeff7) / 0.03) 1px, transparent 1px);
    background-size: 56px 56px;
    mask-image: radial-gradient(circle at 50% 42%, rgb(var(--pal-000000)) 25%, transparent 78%);
  }

  .bh-top {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 0.75rem;
    padding-bottom: 0.7rem;
    border-bottom: 1px solid rgb(var(--pal-223048) / 0.7);
    font-size: 0.62rem;
    letter-spacing: 0.12em;
    color: var(--ink-dim);
  }
  .bh-status { display: inline-flex; align-items: center; gap: 0.5rem; }
  .bh-top-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 0.5rem; }
  .bh-ctrl {
    cursor: pointer;
    padding: 0.36rem 0.64rem;
    border-radius: 5px;
    border: 1px solid rgb(var(--pal-223048));
    background: rgb(var(--pal-05070c) / 0.68);
    color: var(--ink-dim);
    font-size: 0.6rem;
    letter-spacing: 0.08em;
  }
  .bh-ctrl:hover { color: var(--ink); border-color: rgb(var(--pal-00e5ff) / 0.65); }

  .bh-center {
    flex: 1;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 1.1rem;
    text-align: center;
    padding: 0.5rem 0;
  }

  .bh-monolith {
    position: relative;
    width: 244px;
    height: 244px;
    border: none;
    background: transparent;
    cursor: pointer;
    display: grid;
    place-items: center;
    border-radius: 50%;
  }
  .bh-monolith:focus-visible { outline: 2px solid rgb(var(--pal-00e5ff)); outline-offset: 6px; }
  .bh-halo {
    position: absolute;
    inset: 0;
    border-radius: 50%;
    pointer-events: none;
  }
  .bh-halo.outer {
    border: 1px solid rgb(var(--pal-00e5ff) / 0.34);
    box-shadow: 0 0 42px rgb(var(--pal-00e5ff) / 0.14), inset 0 0 28px rgb(var(--pal-00e5ff) / 0.08);
    animation: bh-halo-pulse 4.8s ease-in-out infinite;
  }
  .bh-halo.inner {
    inset: 16px;
    border: 1px dashed rgb(var(--pal-3df08a) / 0.38);
    animation: bh-lens-drift 18s linear infinite;
  }
  .bh-lens-sweep {
    position: absolute;
    inset: 24px;
    border-radius: 50%;
    pointer-events: none;
    background: conic-gradient(from 0deg, transparent 0deg, rgb(var(--pal-00e5ff) / 0.22) 50deg, transparent 110deg);
    animation: bh-lens-drift 8s linear infinite;
  }
  .bh-logo-core {
    position: relative;
    z-index: 2;
    width: 186px;
    height: 186px;
    border-radius: 50%;
    background: radial-gradient(circle, rgb(var(--pal-080e16) / 0.96) 55%, rgb(var(--pal-05070c) / 0.92));
    border: 1px solid rgb(var(--pal-4aeff7) / 0.45);
    display: grid;
    place-items: center;
    transition: transform 280ms cubic-bezier(0.22, 1, 0.36, 1), border-color 280ms ease;
  }
  .bh-monolith:hover .bh-logo-core {
    transform: scale(1.04);
    border-color: rgb(var(--pal-00e5ff));
  }
  .bh-logo-img {
    width: 158px;
    height: 158px;
    object-fit: contain;
    display: block;
  }

  .bh-title-block { display: flex; flex-direction: column; gap: 0.3rem; }
  .bh-brand { font-size: clamp(1.9rem, 3.4vw, 2.8rem); font-weight: 800; letter-spacing: 0.28em; }
  .bh-sub { font-size: 0.66rem; letter-spacing: 0.16em; color: var(--ink-dim); }

  /* Ghost-Hologram Projection Zone */
  .bh-ghost-zone {
    width: min(820px, 100%);
    min-height: 144px;
    display: flex;
    align-items: center;
    justify-content: center;
  }
  .bh-ghost-hint {
    font-size: 0.64rem;
    letter-spacing: 0.14em;
    color: var(--ink-faint);
    padding: 0.65rem 1.15rem;
    border-radius: 999px;
    border: 1px dashed rgb(var(--pal-223048));
    background: rgb(var(--pal-05070c) / 0.4);
  }
  .bh-ghost-card {
    width: 100%;
    text-align: left;
    padding: 1.05rem 1.3rem;
    border-radius: 10px;
    border: 1px solid rgb(var(--pal-00e5ff) / 0.42);
    background: rgb(var(--pal-05070c) / 0.78);
    backdrop-filter: blur(14px);
    box-shadow: 0 14px 40px rgb(var(--pal-000000) / 0.35), 0 0 28px rgb(var(--pal-00e5ff) / 0.12);
    display: flex;
    flex-direction: column;
    gap: 0.45rem;
    animation: bh-ghost-materialize 380ms cubic-bezier(0.22, 1, 0.36, 1) both;
  }
  .bh-ghost-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 0.55rem; font-size: 0.6rem; letter-spacing: 0.1em; color: var(--proof); }
  .bh-ghost-title { font-size: 0.96rem; letter-spacing: 0.08em; color: var(--ink); }
  .bh-ghost-body { font-size: 0.82rem; line-height: 1.62; color: var(--ink-dim); }

  .bh-cta-bar { display: flex; flex-wrap: wrap; justify-content: center; gap: 0.65rem; }

  /* Uncongested Interactive Telemetry Dock */
  .bh-dock {
    width: min(1040px, 100%);
    margin: 0 auto;
    display: flex;
    flex-direction: column;
    gap: 0.55rem;
  }
  .bh-dock-row {
    display: grid;
    grid-template-columns: 78px minmax(0, 1fr);
    align-items: center;
    gap: 0.75rem;
  }
  .bh-dock-tag { font-size: 0.58rem; letter-spacing: 0.12em; color: var(--ink-faint); text-align: right; }
  .bh-pill-strip {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 0.55rem;
  }
  .bh-pill {
    cursor: pointer;
    padding: 0.52rem 0.7rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-223048));
    background: rgb(var(--pal-05070c) / 0.62);
    color: var(--ink-dim);
    font-size: 0.64rem;
    letter-spacing: 0.09em;
    transition: border-color 200ms ease, color 200ms ease, background 200ms ease, transform 200ms ease;
  }
  .bh-pill:hover, .bh-pill.active {
    border-color: rgb(var(--pal-00e5ff) / 0.85);
    background: rgb(var(--pal-00e5ff) / 0.12);
    color: var(--ink);
    transform: translateY(-2px);
  }
  .bh-pill.domain:hover, .bh-pill.domain.active {
    border-color: rgb(var(--pal-3df08a) / 0.85);
    background: rgb(var(--pal-3df08a) / 0.1);
  }

  .bh-foot {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 0.6rem;
    padding-top: 0.65rem;
    border-top: 1px solid rgb(var(--pal-223048) / 0.7);
    font-size: 0.6rem;
    letter-spacing: 0.08em;
    color: var(--ink-faint);
  }

  .motion-paused *, .motion-paused *::before, .motion-paused *::after { animation-play-state: paused !important; }
  @keyframes bh-aurora-breathe { 0%, 100% { transform: scale(0.96); opacity: 0.65; } 50% { transform: scale(1.06); opacity: 1; } }
  @keyframes bh-halo-pulse { 0%, 100% { transform: scale(0.97); opacity: 0.65; } 50% { transform: scale(1.03); opacity: 1; } }
  @keyframes bh-lens-drift { to { transform: rotate(360deg); } }
  @keyframes bh-ghost-materialize {
    from { opacity: 0; transform: translateY(10px) scale(0.98); filter: blur(6px); }
    to { opacity: 1; transform: translateY(0) scale(1); filter: blur(0); }
  }

  @media (max-width: 820px) {
    .bh-stage { padding: 0.9rem 1rem 1.25rem; }
    .bh-dock-row { grid-template-columns: 1fr; gap: 0.35rem; }
    .bh-dock-tag { text-align: left; }
    .bh-pill-strip { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .bh-monolith { width: 196px; height: 196px; }
    .bh-logo-core { width: 148px; height: 148px; }
    .bh-logo-img { width: 124px; height: 124px; }
  }
  @media (prefers-reduced-motion: reduce) {
    .bh-shell *, .bh-shell *::before, .bh-shell *::after { animation: none !important; transition-duration: 0.01ms !important; }
  }
</style>
