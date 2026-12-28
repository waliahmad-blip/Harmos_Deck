<script lang="ts">
  import type { SectorProfileId } from "../lib/consoleRoutes";
  import { SECTOR_BRIEFINGS } from "../lib/sectorBriefings";
  import { KUN_SPEC_PROVENANCE } from "../lib/kunNumbers";
  import { link } from "../lib/live.svelte";
  import ThemeToggle from "./ThemeToggle.svelte";

  let {
    onSelectSector,
    onEnterConsole,
    onOpenNotary,
    onReplayBoot,
  }: {
    onSelectSector: (id: SectorProfileId) => void;
    onEnterConsole: () => void;
    onOpenNotary: () => void;
    onReplayBoot: () => void;
  } = $props();

  let motionPaused = $state(false);
</script>

<main class="sg-shell" class:motion-paused={motionPaused} aria-label="Harmos AI Sovereign Domain Gateway">
  <header class="sg-top hud-panel proof glass-2 edge-hl">
    <span class="eh-t" aria-hidden="true"></span>
    <span class="eh-b" aria-hidden="true"></span>
    <div class="sg-top-left">
      <div class="micro">HARMOS AI · SOVEREIGN INSTITUTIONAL ACCESS PORTAL</div>
      <h1 class="sg-title font-display spectral-text">SELECT YOUR SOVEREIGN DOMAIN</h1>
      <p class="sg-sub">
        Choose your institutional sector to inspect dedicated pre-settlement protection, post-quantum sealing, and private deployment architecture before entering the live command console.
      </p>
    </div>
    <div class="sg-top-right">
      <span class="badge mono" class:badge-intel={link.gatewayUp} class:badge-amber={!link.gatewayUp}>
        {link.gatewayUp ? "GATEWAY LIVE" : "GATEWAY STANDBY"}
      </span>
      <ThemeToggle />
      <button type="button" class="sg-ctrl mono" onclick={() => (motionPaused = !motionPaused)} aria-pressed={motionPaused}>
        {motionPaused ? "RESUME MOTION" : "PAUSE MOTION"}
      </button>
      <button type="button" class="sg-ctrl mono" onclick={onReplayBoot}>REPLAY INTRO</button>
    </div>
  </header>

  <section class="sg-grid" aria-label="Four institutional domain portals">
    {#each SECTOR_BRIEFINGS as sector, idx}
      <button
        type="button"
        class="sg-card hud-panel glass-2 card-lift edge-hl"
        class:proof={sector.accent === "proof"}
        class:amber={sector.accent === "amber"}
        style={`animation-delay: ${idx * 70}ms`}
        onclick={() => onSelectSector(sector.id)}
      >
        <span class="eh-t" aria-hidden="true"></span>
        <span class="eh-b" aria-hidden="true"></span>
        <span class="sg-holo-beam" aria-hidden="true"></span>

        <div class="sg-card-head mono">
          <div class="sg-head-left">
            <svg viewBox="0 0 36 36" width="28" height="28" class="sg-mini-svg" aria-hidden="true">
              {#if sector.id === "banking"}
                <polygon points="18,3 33,18 18,33 3,18" class="sg-ico-frame" />
                <line x1="9" y1="18" x2="27" y2="18" class="sg-ico-accent" />
                <circle cx="18" cy="18" r="3.2" class="sg-ico-dot" />
              {:else if sector.id === "government"}
                <polygon points="18,3 31,10 31,26 18,33 5,26 5,10" class="sg-ico-frame" />
                <line x1="12" y1="13" x2="12" y2="23" class="sg-ico-accent" />
                <line x1="18" y1="11" x2="18" y2="25" class="sg-ico-accent" />
                <line x1="24" y1="13" x2="24" y2="23" class="sg-ico-accent" />
              {:else if sector.id === "defense"}
                <circle cx="18" cy="18" r="14" class="sg-ico-frame dash" />
                <circle cx="18" cy="18" r="7" class="sg-ico-accent" />
                <circle cx="18" cy="18" r="2.6" class="sg-ico-dot" />
              {:else}
                <rect x="4" y="6" width="28" height="24" rx="4" class="sg-ico-frame" />
                <line x1="9" y1="14" x2="27" y2="14" class="sg-ico-accent" />
                <line x1="9" y1="22" x2="27" y2="22" class="sg-ico-accent" />
                <circle cx="14" cy="14" r="2.2" class="sg-ico-dot" />
                <circle cx="22" cy="22" r="2.2" class="sg-ico-dot" />
              {/if}
            </svg>
          <span class="badge" class:badge-proof={sector.accent === "proof"} class:badge-intel={sector.accent === "intel"} class:badge-amber={sector.accent === "amber"}>
            PORTAL {sector.index}
          </span>
          </div>
          <span class="sg-kicker">{sector.kicker}</span>
        </div>

        <h2 class="sg-card-title font-display">{sector.name}</h2>
        <p class="sg-card-headline">{sector.headline}</p>
        <p class="sg-card-body">{sector.manifesto}</p>

        <ul class="sg-outcomes mono">
          {#each sector.outcomes.slice(0, 3) as item}
            <li><i aria-hidden="true"></i><span>{item}</span></li>
          {/each}
        </ul>

        <div class="sg-card-cta mono">
          <span>ENTER PRIVATE {sector.shortLabel} BRIEFING</span>
          <span class="sg-arrow" aria-hidden="true">-></span>
        </div>
        <i class="sg-scanline" aria-hidden="true"></i>
      </button>
    {/each}
  </section>

  <footer class="sg-foot hud-panel glass-2">
    <div class="sg-foot-copy mono">
      <strong>DIRECT CONSOLE & REGULATOR ACCESS</strong>
      <span>{KUN_SPEC_PROVENANCE.projectName} · {KUN_SPEC_PROVENANCE.companyName} ({KUN_SPEC_PROVENANCE.companyJurisdiction}) · {KUN_SPEC_PROVENANCE.codeLicence}</span>
    </div>
    <div class="sg-foot-actions">
      <button type="button" class="btn-ghost proof btn-sm mono" onclick={onOpenNotary}>
        ISOLATED REGULATOR NOTARY
      </button>
      <button type="button" class="btn-primary btn-sm mono" onclick={onEnterConsole}>
        ENTER LIVE BASTION CONSOLE
      </button>
    </div>
  </footer>
</main>

<style>
  .sg-shell {
    max-width: 1360px;
    margin: 0 auto;
    padding: 1.5rem 1.25rem 3rem;
    display: flex;
    flex-direction: column;
    gap: 1.25rem;
  }
  .sg-top {
    padding: 1.35rem 1.5rem;
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: flex-start;
    gap: 1rem;
  }
  .sg-top-left { display: flex; flex-direction: column; gap: 0.45rem; max-width: 78ch; }
  .sg-title { font-size: clamp(1.35rem, 2.5vw, 2rem); letter-spacing: 0.14em; }
  .sg-sub { font-size: 0.86rem; line-height: 1.6; color: var(--ink-dim); }
  .sg-top-right { display: flex; flex-wrap: wrap; align-items: center; gap: 0.5rem; }
  .sg-ctrl {
    cursor: pointer;
    padding: 0.38rem 0.65rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-223048));
    background: rgb(var(--pal-05070c) / 0.72);
    color: var(--ink-dim);
    font-size: 0.62rem;
    letter-spacing: 0.08em;
  }
  .sg-ctrl:hover { color: var(--ink); border-color: rgb(var(--pal-00e5ff) / 0.65); }

  .sg-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 1.05rem;
  }
  .sg-card {
    position: relative;
    overflow: hidden;
    overflow: clip;
    cursor: pointer;
    text-align: left;
    padding: 1.3rem 1.4rem;
    display: flex;
    flex-direction: column;
    gap: 0.72rem;
    color: var(--ink);
    animation: row-in 420ms ease-out both;
  }
  .sg-card-head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
    font-size: 0.6rem;
    letter-spacing: 0.09em;
    color: var(--ink-faint);
  }
  .sg-kicker { color: var(--ink-faint); }
  .sg-card-title { font-size: 1.12rem; letter-spacing: 0.1em; color: var(--ink); }
  .sg-card-headline { font-size: 0.8rem; font-weight: 700; letter-spacing: 0.04em; color: var(--proof); line-height: 1.45; }
  .sg-card.amber .sg-card-headline { color: var(--amber); }
  .sg-card-body { font-size: 0.8rem; line-height: 1.58; color: var(--ink-dim); }
  .sg-outcomes {
    list-style: none;
    display: flex;
    flex-direction: column;
    gap: 0.35rem;
    font-size: 0.68rem;
    color: var(--ink-dim);
    margin-top: auto;
    padding-top: 0.45rem;
    border-top: 1px solid rgb(var(--pal-223048));
  }
  .sg-outcomes li { display: flex; align-items: center; gap: 0.45rem; }
  .sg-outcomes i { width: 5px; height: 5px; border-radius: 50%; background: rgb(var(--pal-3df08a)); flex-shrink: 0; }
  .sg-card-cta {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding-top: 0.55rem;
    font-size: 0.68rem;
    font-weight: 700;
    letter-spacing: 0.1em;
    color: var(--proof);
  }
  .sg-card.amber .sg-card-cta { color: var(--amber); }
  .sg-arrow { display: inline-block; transition: transform 180ms ease-out; }
  .sg-card:hover .sg-arrow { transform: translateX(4px); }
  .sg-card:focus-visible { outline: 2px solid rgb(var(--pal-00e5ff)); outline-offset: 3px; }
  .sg-scanline {
    position: absolute;
    left: 1.2rem;
    right: 1.2rem;
    bottom: 0;
    height: 1.5px;
    background: rgb(var(--pal-00e5ff) / 0.55);
    transform-origin: left;
    animation: sg-portal-scan 5.6s ease-in-out infinite;
  }
  .sg-card.amber .sg-scanline { background: rgb(var(--pal-f59e0b) / 0.65); }

  .sg-foot {
    padding: 1rem 1.25rem;
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 0.85rem;
  }
  .sg-foot-copy { display: flex; flex-direction: column; gap: 0.2rem; font-size: 0.68rem; color: var(--ink-dim); }
  .sg-foot-copy strong { color: var(--ink); letter-spacing: 0.08em; }
  .sg-foot-actions { display: flex; flex-wrap: wrap; gap: 0.55rem; }

  .motion-paused *, .motion-paused *::before, .motion-paused *::after { animation-play-state: paused !important; }
  .sg-head-left { display: inline-flex; align-items: center; gap: 0.55rem; }
  .sg-mini-svg { flex-shrink: 0; }
  .sg-ico-frame { fill: rgb(var(--pal-05070c) / 0.8); stroke: rgb(var(--pal-00e5ff) / 0.7); stroke-width: 1.3; }
  .sg-ico-frame.dash { stroke-dasharray: 4 3; }
  .sg-ico-accent { fill: none; stroke: rgb(var(--pal-3df08a)); stroke-width: 1.5; }
  .sg-ico-dot { fill: rgb(var(--pal-4aeff7)); }
  .sg-card.amber .sg-ico-frame { stroke: rgb(var(--pal-f59e0b) / 0.75); }
  .sg-card.amber .sg-ico-accent { stroke: rgb(var(--pal-f59e0b)); }
  .sg-holo-beam {
    position: absolute;
    inset: 0;
    pointer-events: none;
    background: linear-gradient(112deg, transparent 36%, rgb(var(--pal-00e5ff) / 0.14) 50%, transparent 64%);
    transform: translateX(-130%) skewX(-18deg);
    animation: sg-holo-sweep 7.2s cubic-bezier(0.22, 1, 0.36, 1) infinite;
  }
  .sg-card.amber .sg-holo-beam {
    background: linear-gradient(112deg, transparent 36%, rgb(var(--pal-f59e0b) / 0.14) 50%, transparent 64%);
  }
  @keyframes sg-holo-sweep { 0%, 72% { transform: translateX(-130%) skewX(-18deg); opacity: 0; } 80% { opacity: 0.9; } 100% { transform: translateX(145%) skewX(-18deg); opacity: 0; } }
  @keyframes sg-portal-scan { 0%, 100% { transform: scaleX(0.12); opacity: 0.25; } 50% { transform: scaleX(1); opacity: 0.85; } }

  @media (max-width: 920px) {
    .sg-grid { grid-template-columns: 1fr; }
  }
  @media (prefers-reduced-motion: reduce) {
    .sg-shell *, .sg-shell *::before, .sg-shell *::after { animation: none !important; transition-duration: 0.01ms !important; }
  }
</style>
