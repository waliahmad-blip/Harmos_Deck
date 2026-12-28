<script lang="ts">
  import type { SectorProfileId } from "../lib/consoleRoutes";
  import { getSectorBriefing, SECTOR_BRIEFINGS } from "../lib/sectorBriefings";
  import { KUN_SPEC_PROVENANCE } from "../lib/kunNumbers";
  import ThemeToggle from "./ThemeToggle.svelte";

  let {
    sectorId,
    onSwitchSector,
    onBackToGateway,
    onOpenClearance,
    onEnterReadOnly,
    onOpenNotary,
    onOpenSandbox,
  }: {
    sectorId: SectorProfileId;
    onSwitchSector: (id: SectorProfileId) => void;
    onBackToGateway: () => void;
    onOpenClearance: () => void;
    onEnterReadOnly: () => void;
    onOpenNotary: () => void;
    onOpenSandbox?: () => void;
  } = $props();

  let motionPaused = $state(false);
  const briefing = $derived(getSectorBriefing(sectorId));
</script>

<main class="sl-shell" class:motion-paused={motionPaused} aria-label={`${briefing.name} private institutional briefing`}>
  <header class="sl-nav hud-panel glass-2">
    <div class="sl-nav-left">
      <button type="button" class="btn-ghost btn-sm mono" onclick={onBackToGateway}>
        &larr; ALL SOVEREIGN DOMAINS
      </button>
      <div class="sl-switcher" role="tablist" aria-label="Switch institutional domain">
        {#each SECTOR_BRIEFINGS as s}
          <button
            type="button"
            class="sl-sw-btn mono"
            class:active={s.id === briefing.id}
            onclick={() => onSwitchSector(s.id)}
          >
            {s.index} · {s.shortLabel}
          </button>
        {/each}
      </div>
    </div>
    <div class="sl-nav-right">
      <ThemeToggle />
      <button type="button" class="sl-ctrl mono" onclick={() => (motionPaused = !motionPaused)} aria-pressed={motionPaused}>
        {motionPaused ? "RESUME MOTION" : "PAUSE MOTION"}
      </button>
    </div>
  </header>

  <section
    class="sl-hero hud-panel glass-3 spectral-border edge-hl"
    class:proof={briefing.accent === "proof"}
    class:amber={briefing.accent === "amber"}
  >
    <span class="eh-t" aria-hidden="true"></span>
    <span class="eh-b" aria-hidden="true"></span>

    <div class="sl-hero-grid">
      <div class="sl-copy">
        <div class="sl-meta mono">
          <span class="badge" class:badge-proof={briefing.accent === "proof"} class:badge-intel={briefing.accent === "intel"} class:badge-amber={briefing.accent === "amber"}>
            PRIVATE DOMAIN {briefing.index} · {briefing.shortLabel}
          </span>
          <span class="sl-kicker">{briefing.kicker}</span>
        </div>

        <h1 class="sl-title font-display spectral-text">{briefing.name.toUpperCase()}</h1>
        <p class="sl-headline">{briefing.headline}</p>
        <p class="sl-manifesto">{briefing.manifesto}</p>

        <div class="sl-actions">
          <button type="button" class="btn-primary btn-sm mono" onclick={onOpenClearance}>
            UNLOCK OPERATOR CONSOLE (CLEARANCE GATE)
          </button>
          <button type="button" class="btn-ghost proof btn-sm mono" onclick={onEnterReadOnly}>
            ENTER READ-ONLY BASTION
          </button>
          <button type="button" class="btn-ghost btn-sm mono" onclick={onOpenNotary}>
            ISOLATED NOTARY VERIFIER
          </button>
        {#if onOpenSandbox}
          <button type="button" class="btn-ghost mono" onclick={onOpenSandbox}>FORENSIC SANDBOX (DRY-RUN)</button>
        {/if}
        </div>
      </div>

      <!-- Distinct Domain-Specific Animated SVG Instrument -->
      <div class="sl-instrument">
        <div class="sl-inst-rail mono">
          <span>DOMAIN ARCHITECTURE SCHEMATIC</span>
          <span>{briefing.shortLabel} · FAIL-CLOSED</span>
        </div>

        {#if briefing.id === "banking"}
          <svg viewBox="0 0 460 220" class="sl-svg" role="img" aria-labelledby="sl-bank-t sl-bank-d">
            <title id="sl-bank-t">Pre-settlement banking rail interceptor</title>
            <desc id="sl-bank-d">SWIFT, FedNow, and Treasury API rails intercepted before settlement finality with post-quantum receipt sealing.</desc>
            <defs>
              <marker id="sl-arr-c" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="5" markerHeight="5" orient="auto">
                <path d="M 0 0 L 8 4 L 0 8 Z" fill="rgb(var(--pal-00e5ff))" />
              </marker>
            </defs>
            <line x1="112" y1="54" x2="188" y2="108" class="sl-flow" marker-end="url(#sl-arr-c)" />
            <line x1="112" y1="110" x2="188" y2="110" class="sl-flow" marker-end="url(#sl-arr-c)" />
            <line x1="112" y1="166" x2="188" y2="112" class="sl-flow" marker-end="url(#sl-arr-c)" />
            <line x1="286" y1="110" x2="344" y2="110" class="sl-flow ok" marker-end="url(#sl-arr-c)" />

            <rect x="16" y="34" width="96" height="36" rx="5" class="sl-box" />
            <text x="64" y="56" text-anchor="middle" class="sl-t-k">SWIFT / WIRE</text>
            <rect x="16" y="92" width="96" height="36" rx="5" class="sl-box" />
            <text x="64" y="114" text-anchor="middle" class="sl-t-k">TREASURY API</text>
            <rect x="16" y="150" width="96" height="36" rx="5" class="sl-box" />
            <text x="64" y="172" text-anchor="middle" class="sl-t-k">AI AGENT RAIL</text>

            <rect x="192" y="56" width="94" height="108" rx="6" class="sl-box accent" />
            <circle cx="239" cy="84" r="14" class="sl-reticle" /><circle cx="239" cy="84" r="7" class="sl-pulse" /><circle cx="118" cy="110" r="3" class="sl-packet" />
            <text x="239" y="110" text-anchor="middle" class="sl-t-v">HARMOS</text>
            <text x="239" y="126" text-anchor="middle" class="sl-t-dim">PRE-SETTLEMENT</text>
            <text x="239" y="140" text-anchor="middle" class="sl-t-dim">CUTOFF GATE</text>

            <rect x="348" y="68" width="96" height="84" rx="6" class="sl-box ok" />
            <text x="396" y="98" text-anchor="middle" class="sl-t-v">PQ SEALED</text>
            <text x="396" y="116" text-anchor="middle" class="sl-t-dim">CORE LEDGER</text>
            <text x="396" y="132" text-anchor="middle" class="sl-t-dim">UNCHANGED</text>
          </svg>
        {:else if briefing.id === "government"}
          <svg viewBox="0 0 460 220" class="sl-svg" role="img" aria-labelledby="sl-gov-t sl-gov-d">
            <title id="sl-gov-t">Sovereign oversight three-pillar architecture</title>
            <desc id="sl-gov-d">Statutory Policy Gate, Append-Only Chronicle, and Isolated Oversight Notary separated by a zero-telemetry boundary.</desc>
            <rect x="20" y="26" width="126" height="114" rx="6" class="sl-box ok" />
            <text x="83" y="58" text-anchor="middle" class="sl-t-k">PILLAR 01</text>
            <text x="83" y="84" text-anchor="middle" class="sl-t-v">STATUTORY</text>
            <text x="83" y="102" text-anchor="middle" class="sl-t-dim">COMMAND GATE</text>
            <circle cx="83" cy="122" r="5" class="sl-pulse ok" />

            <rect x="167" y="26" width="126" height="114" rx="6" class="sl-box accent" />
            <text x="230" y="58" text-anchor="middle" class="sl-t-k">PILLAR 02</text>
            <text x="230" y="84" text-anchor="middle" class="sl-t-v">CHRONICLE</text>
            <text x="230" y="102" text-anchor="middle" class="sl-t-dim">PQ ARCHIVE</text>
            <circle cx="230" cy="122" r="5" class="sl-pulse" />

            <rect x="314" y="26" width="126" height="114" rx="6" class="sl-box ok" />
            <text x="377" y="58" text-anchor="middle" class="sl-t-k">PILLAR 03</text>
            <text x="377" y="84" text-anchor="middle" class="sl-t-v">ISOLATED</text>
            <text x="377" y="102" text-anchor="middle" class="sl-t-dim">NOTARY AUDIT</text>
            <circle cx="377" cy="122" r="5" class="sl-pulse ok" />

            <line x1="146" y1="83" x2="167" y2="83" class="sl-flow ok" />
            <line x1="293" y1="83" x2="314" y2="83" class="sl-flow ok" />

            <rect x="20" y="160" width="420" height="36" rx="5" class="sl-box" />
            <text x="230" y="182" text-anchor="middle" class="sl-t-k">ISOLATED NOTARY BOUNDARY · SOVEREIGN KEY CUSTODY</text>
          </svg>
        {:else if briefing.id === "defense"}
          <svg viewBox="0 0 460 220" class="sl-svg" role="img" aria-labelledby="sl-def-t sl-def-d">
            <title id="sl-def-t">Fail-closed enclave command and custody grid</title>
            <desc id="sl-def-d">Hardened enclave boundary enclosing HSM custody lock, revocation registry, and fail-closed actuation gate.</desc>
            <rect x="18" y="20" width="424" height="180" rx="8" class="sl-enclave" />
            <text x="34" y="40" class="sl-t-amber">HARDENED FAIL-CLOSED ENCLAVE PERIMETER</text>

            <rect x="36" y="58" width="118" height="118" rx="6" class="sl-box amber" />
            <text x="95" y="92" text-anchor="middle" class="sl-t-k">01 CUSTODY</text>
            <text x="95" y="114" text-anchor="middle" class="sl-t-v">HSM / KMS</text>
            <text x="95" y="132" text-anchor="middle" class="sl-t-dim">RAM-ONLY AUTH</text>
            <circle cx="95" cy="154" r="5" class="sl-pulse amber" />

            <rect x="171" y="58" width="118" height="118" rx="6" class="sl-box accent" />
            <text x="230" y="92" text-anchor="middle" class="sl-t-k">02 INTERCEPT</text>
            <text x="230" y="114" text-anchor="middle" class="sl-t-v">ACTUATION</text>
            <text x="230" y="132" text-anchor="middle" class="sl-t-dim">REVOCATION CHECK</text>
            <circle cx="230" cy="154" r="5" class="sl-pulse" />

            <rect x="306" y="58" width="118" height="118" rx="6" class="sl-box ok" />
            <text x="365" y="92" text-anchor="middle" class="sl-t-k">03 RECEIPT</text>
            <text x="365" y="114" text-anchor="middle" class="sl-t-v">PQ SEALED</text>
            <text x="365" y="132" text-anchor="middle" class="sl-t-dim">5-FLAG GATE</text>
            <circle cx="365" cy="154" r="5" class="sl-pulse ok" />

            <line x1="154" y1="117" x2="171" y2="117" class="sl-flow amber" />
            <line x1="289" y1="117" x2="306" y2="117" class="sl-flow ok" />
          </svg>
        {:else}
          <svg viewBox="0 0 460 220" class="sl-svg" role="img" aria-labelledby="sl-ent-t sl-ent-d">
            <title id="sl-ent-t">Enterprise autonomous AI execution guardrail bus</title>
            <desc id="sl-ent-d">Enterprise AI agents, ERP automation, and cloud APIs routed through Harmos verdict, appeal, and board audit verification.</desc>
            <line x1="36" y1="74" x2="424" y2="74" class="sl-flow" />
            <line x1="36" y1="146" x2="424" y2="146" class="sl-flow ok" />

            <rect x="24" y="46" width="112" height="54" rx="6" class="sl-box" />
            <text x="80" y="69" text-anchor="middle" class="sl-t-k">AI AGENTS</text>
            <text x="80" y="86" text-anchor="middle" class="sl-t-dim">ERP / CLOUD API</text>

            <rect x="174" y="46" width="112" height="54" rx="6" class="sl-box accent" />
            <text x="230" y="69" text-anchor="middle" class="sl-t-v">GUARDRAIL</text>
            <text x="230" y="86" text-anchor="middle" class="sl-t-dim">HALT OR SEAL</text>

            <rect x="324" y="46" width="112" height="54" rx="6" class="sl-box ok" />
            <text x="380" y="69" text-anchor="middle" class="sl-t-v">PRODUCTION</text>
            <text x="380" y="86" text-anchor="middle" class="sl-t-dim">VERIFIED ONLY</text>

            <rect x="74" y="122" width="136" height="50" rx="6" class="sl-box amber" />
            <text x="142" y="144" text-anchor="middle" class="sl-t-k">APPEAL DOCKET</text>
            <text x="142" y="160" text-anchor="middle" class="sl-t-dim">WATCHLIST & AUDIT</text>

            <rect x="250" y="122" width="136" height="50" rx="6" class="sl-box ok" />
            <text x="318" y="144" text-anchor="middle" class="sl-t-v">BOARD PROOF</text>
            <text x="318" y="160" text-anchor="middle" class="sl-t-dim">OFFLINE NOTARY</text>
          </svg>
        {/if}
      </div>
    </div>
  </section>

  <section class="sl-details-grid" aria-label="Threat model and deployment architecture">
    <article class="sl-box-card hud-panel glass-2">
      <div class="micro">THREAT VECTOR NEUTRALIZED</div>
      <h2 class="hud-title font-display">WHAT HARMOS STOPS</h2>
      <p>{briefing.threatStopped}</p>
    </article>
    <article class="sl-box-card hud-panel proof glass-2">
      <div class="micro">INTEGRATION POSTURE</div>
      <h2 class="hud-title font-display">DEPLOYMENT ARCHITECTURE</h2>
      <p>{briefing.deploymentModel}</p>
    </article>
  </section>

  <section class="sl-cap-grid" aria-label="Domain capabilities">
    {#each briefing.capabilities as cap, cIdx}
      <article class="sl-cap hud-panel glass-2">
        <div class="sl-cap-code mono">{cap.code}</div>
        <h3 class="font-display">{cap.title}</h3>
        <p>{cap.detail}</p>
        <i class="sl-cap-scanline" style={`animation-delay: ${cIdx * -1.4}s`} aria-hidden="true"></i>
      </article>
    {/each}
  </section>

  <section class="sl-outcomes-strip hud-panel proof glass-2" aria-label="Verified institutional outcomes">
    <div class="sl-out-head mono">
      <span>INSTITUTIONAL OUTCOMES · {briefing.shortLabel}</span>
      <span class="text-intel">FAIL-CLOSED · QUANTUM-READY</span>
    </div>
    <ul class="sl-out-list mono">
      {#each briefing.outcomes as outcome}
        <li><span class="sl-check" aria-hidden="true">+</span><span>{outcome}</span></li>
      {/each}
    </ul>
  </section>

  <footer class="sl-foot hud-panel glass-2 mono">
    <span>{KUN_SPEC_PROVENANCE.projectName} · {KUN_SPEC_PROVENANCE.companyName} ({KUN_SPEC_PROVENANCE.companyJurisdiction})</span>
    <span>Code: {KUN_SPEC_PROVENANCE.codeLicence} · Whitepaper: {KUN_SPEC_PROVENANCE.whitepaperId} ({KUN_SPEC_PROVENANCE.whitepaperStatus})</span>
  </footer>
</main>

<style>
  .sl-shell {
    max-width: 1360px;
    margin: 0 auto;
    padding: 1.25rem 1.25rem 3rem;
    display: flex;
    flex-direction: column;
    gap: 1.15rem;
  }
  .sl-nav {
    padding: 0.75rem 1rem;
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 0.75rem;
  }
  .sl-nav-left, .sl-nav-right { display: flex; flex-wrap: wrap; align-items: center; gap: 0.5rem; }
  .sl-switcher { display: flex; flex-wrap: wrap; gap: 0.35rem; }
  .sl-sw-btn, .sl-ctrl {
    cursor: pointer;
    padding: 0.36rem 0.62rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-223048));
    background: rgb(var(--pal-05070c) / 0.7);
    color: var(--ink-dim);
    font-size: 0.6rem;
    letter-spacing: 0.08em;
  }
  .sl-sw-btn.active {
    border-color: rgb(var(--pal-00e5ff));
    background: rgb(var(--pal-00e5ff) / 0.14);
    color: var(--proof);
  }
  .sl-hero { padding: 1.5rem 1.6rem; }
  .sl-hero-grid {
    display: grid;
    grid-template-columns: minmax(0, 1.12fr) minmax(0, 0.95fr);
    gap: 1.5rem;
    align-items: center;
  }
  .sl-copy { display: flex; flex-direction: column; gap: 0.85rem; min-width: 0; }
  .sl-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 0.6rem; font-size: 0.62rem; letter-spacing: 0.1em; color: var(--ink-faint); }
  .sl-title { font-size: clamp(1.35rem, 2.5vw, 2rem); letter-spacing: 0.12em; line-height: 1.18; }
  .sl-headline { font-size: 0.92rem; font-weight: 700; color: var(--proof); letter-spacing: 0.04em; line-height: 1.45; }
  .sl-hero.amber .sl-headline { color: var(--amber); }
  .sl-manifesto { font-size: 0.86rem; line-height: 1.68; color: var(--ink-dim); }
  .sl-actions { display: flex; flex-wrap: wrap; gap: 0.55rem; margin-top: 0.25rem; }

  .sl-instrument {
    border: 1px solid rgb(var(--pal-223048));
    border-radius: 8px;
    background: rgb(var(--pal-05070c) / 0.8);
    overflow: hidden;
  }
  .sl-inst-rail {
    display: flex;
    justify-content: space-between;
    gap: 0.5rem;
    padding: 0.45rem 0.7rem;
    border-bottom: 1px solid rgb(var(--pal-223048));
    font-size: 0.56rem;
    letter-spacing: 0.09em;
    color: var(--ink-faint);
  }
  .sl-svg { width: 100%; height: auto; display: block; }
  .sl-box { fill: rgb(var(--pal-080e16)); stroke: rgb(var(--pal-3a4a62)); stroke-width: 1.2; }
  .sl-box.accent { stroke: rgb(var(--pal-00e5ff)); fill: rgb(var(--pal-00e5ff) / 0.08); }
  .sl-box.ok { stroke: rgb(var(--pal-3df08a)); fill: rgb(var(--pal-3df08a) / 0.08); }
  .sl-box.amber { stroke: rgb(var(--pal-f59e0b)); fill: rgb(var(--pal-f59e0b) / 0.08); }
  .sl-enclave { fill: rgb(var(--pal-05070c) / 0.6); stroke: rgb(var(--pal-f59e0b) / 0.55); stroke-width: 1.2; stroke-dasharray: 6 4; }
  .sl-t-k { fill: rgb(var(--pal-4aeff7)); font-family: monospace; font-size: 8.5px; font-weight: 700; letter-spacing: 0.06em; }
  .sl-t-v { fill: rgb(var(--pal-e8ecf1)); font-family: monospace; font-size: 10px; font-weight: 800; letter-spacing: 0.06em; }
  .sl-t-dim { fill: rgb(var(--pal-94a3b8)); font-family: monospace; font-size: 7.5px; }
  .sl-t-amber { fill: rgb(var(--pal-f59e0b)); font-family: monospace; font-size: 7.8px; font-weight: 700; letter-spacing: 0.08em; }
  .sl-flow { stroke: rgb(var(--pal-00e5ff) / 0.8); stroke-width: 1.8; stroke-dasharray: 6 5; animation: sl-flow-dash 1.8s linear infinite; }
  .sl-flow.ok { stroke: rgb(var(--pal-3df08a) / 0.85); }
  .sl-flow.amber { stroke: rgb(var(--pal-f59e0b) / 0.85); }
  .sl-pulse { fill: rgb(var(--pal-00e5ff)); animation: sl-pulse-node 2.2s ease-in-out infinite; }
  .sl-pulse.ok { fill: rgb(var(--pal-3df08a)); }
  .sl-pulse.amber { fill: rgb(var(--pal-f59e0b)); }

  .sl-details-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 1rem; }
  .sl-box-card { padding: 1.15rem 1.3rem; display: flex; flex-direction: column; gap: 0.55rem; }
  .sl-box-card p { font-size: 0.82rem; line-height: 1.6; color: var(--ink-dim); }

  .sl-cap-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 1rem; }
  .sl-cap { position: relative; overflow: hidden; padding: 1.1rem 1.2rem; display: flex; flex-direction: column; gap: 0.45rem; }
  .sl-cap-scanline { position: absolute; left: 1rem; right: 1rem; bottom: 0; height: 1.5px; background: rgb(var(--pal-00e5ff) / 0.55); transform-origin: left; animation: sl-cap-scan 4.8s ease-in-out infinite; }
  .sl-reticle { fill: none; stroke: rgb(var(--pal-4aeff7) / 0.7); stroke-width: 1.1; stroke-dasharray: 4 3; transform-origin: 239px 84px; animation: sl-reticle-spin 12s linear infinite; }
  .sl-packet { fill: rgb(var(--pal-ffffff)); animation: sl-packet-glide 2.1s ease-in-out infinite; }
  .sl-cap-code { font-size: 0.62rem; font-weight: 700; letter-spacing: 0.12em; color: var(--proof); }
  .sl-cap h3 { font-size: 0.86rem; letter-spacing: 0.06em; color: var(--ink); }
  .sl-cap p { font-size: 0.78rem; line-height: 1.56; color: var(--ink-dim); }

  .sl-outcomes-strip { padding: 1.05rem 1.25rem; display: flex; flex-direction: column; gap: 0.7rem; }
  .sl-out-head { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 0.5rem; font-size: 0.6rem; letter-spacing: 0.1em; color: var(--ink-faint); padding-bottom: 0.5rem; border-bottom: 1px solid rgb(var(--pal-223048)); }
  .sl-out-list { list-style: none; display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 0.55rem; font-size: 0.72rem; color: var(--ink); }
  .sl-out-list li { display: flex; align-items: center; gap: 0.5rem; padding: 0.52rem 0.7rem; border-radius: 6px; background: rgb(var(--pal-05070c) / 0.6); border: 1px solid rgb(var(--pal-223048)); }
  .sl-check { color: var(--intel); font-weight: 800; flex-shrink: 0; }
  .sl-sw-btn:hover, .sl-ctrl:hover { color: var(--ink); border-color: rgb(var(--pal-00e5ff) / 0.65); }
  .sl-sw-btn:focus-visible, .sl-ctrl:focus-visible { outline: 2px solid rgb(var(--pal-00e5ff)); outline-offset: 2px; }

  .sl-foot {
    padding: 0.85rem 1.15rem;
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 0.65rem;
    font-size: 0.68rem;
    color: var(--ink-dim);
  }

  .motion-paused *, .motion-paused *::before, .motion-paused *::after { animation-play-state: paused !important; }
  @keyframes sl-flow-dash { to { stroke-dashoffset: -22; } }
  @keyframes sl-reticle-spin { to { transform: rotate(360deg); } }
  @keyframes sl-packet-glide { 0% { transform: translateX(0); opacity: 0; } 15%, 80% { opacity: 1; } 100% { transform: translateX(68px); opacity: 0; } }
  @keyframes sl-cap-scan { 0%, 100% { transform: scaleX(0.14); opacity: 0.25; } 50% { transform: scaleX(1); opacity: 0.85; } }
  @keyframes sl-pulse-node { 0%, 100% { opacity: 0.45; } 50% { opacity: 1; } }

  @media (max-width: 1020px) {
    .sl-hero-grid, .sl-details-grid, .sl-cap-grid { grid-template-columns: 1fr; }
  }
  @media (prefers-reduced-motion: reduce) {
    .sl-shell *, .sl-shell *::before, .sl-shell *::after { animation: none !important; transition-duration: 0.01ms !important; }
  }
</style>
