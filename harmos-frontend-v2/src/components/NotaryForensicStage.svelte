<script lang="ts">
  export interface NotarySealPosture {
    label: string;
    tone: string;
    sub: string;
  }

  export interface NotaryPipelineStage {
    step: string;
    name: string;
    state: string;
    detail: string;
  }

  let {
    sealPosture,
    pipelineStages,
    busy = false,
    activeMode = "live",
    latestStoreNotice = "no public receipt store initialized",
    bundleVerifyStatus = "",
  }: {
    sealPosture: NotarySealPosture;
    pipelineStages: readonly NotaryPipelineStage[];
    busy?: boolean;
    activeMode?: "live" | "offline";
    latestStoreNotice?: string;
    bundleVerifyStatus?: string;
  } = $props();

  let motionPaused = $state(false);
  const loupeTicks = Array.from({ length: 36 }, (_, index) => index);

  const passedCount = $derived(pipelineStages.filter((s) => s.state === "pass").length);
  const hasFailure = $derived(pipelineStages.some((s) => s.state === "fail"));
  const hasWarn = $derived(pipelineStages.some((s) => s.state === "warn"));

  function toggleMotion(): void {
    motionPaused = !motionPaused;
  }
</script>

<section
  class="nfs-wrap"
  class:motion-paused={motionPaused}
  data-tone={sealPosture.tone}
  data-busy={busy ? "1" : "0"}
  aria-label="Forensic receipt verification stage"
>
  <div class="nfs-ambient" aria-hidden="true"></div>

  <div class="nfs-top-rail mono">
    <div class="nfs-rail-meta">
      <span class="nfs-led" class:live={passedCount === 5 && !hasFailure} class:warn={hasWarn || activeMode === "offline"} class:fail={hasFailure}></span>
      <span>FORENSIC BENCH · {activeMode === "live" ? "LIVE GATEWAY LOOKUP" : "OFFLINE BUNDLE INSPECTOR"}</span>
      <span class="nfs-sep">|</span>
      <span>DOMAIN TAG: harmos/merkle/leaf/v2-sha512</span>
    </div>
    <button class="nfs-motion mono" type="button" onclick={toggleMotion} aria-pressed={motionPaused}>
      <span class:paused={motionPaused} aria-hidden="true"></span>{motionPaused ? "RESUME MOTION" : "PAUSE MOTION"}
    </button>
  </div>

  <div class="nfs-main-grid">
    <!-- Left Instrument: Archival Optical Loupe & Octagonal Regulator Seal Press -->
    <div class="nfs-loupe-panel">
      <svg viewBox="0 0 220 220" class="nfs-loupe-svg" role="img" aria-labelledby="nfs-loupe-title nfs-loupe-desc">
        <title id="nfs-loupe-title">Archival regulator verification seal</title>
        <desc id="nfs-loupe-desc">An octagonal forensic loupe displaying receipt seal status and optical vernier sweep.</desc>
        <defs>
          <radialGradient id="nfs-seal-glow" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stop-color="currentColor" stop-opacity="0.22" />
            <stop offset="100%" stop-color="rgb(var(--pal-05070c))" stop-opacity="0" />
          </radialGradient>
          <clipPath id="nfs-lens-clip">
            <circle cx="110" cy="110" r="64" />
          </clipPath>
          <filter id="nfs-glow" x="-60%" y="-60%" width="220%" height="220%">
            <feGaussianBlur stdDeviation="2.4" result="blur" />
            <feMerge><feMergeNode in="blur" /><feMergeNode in="SourceGraphic" /></feMerge>
          </filter>
        </defs>

        <!-- Background field & precision octagonal archival frame -->
        <circle cx="110" cy="110" r="98" fill="url(#nfs-seal-glow)" />
        <polygon
          points="74,16 146,16 204,74 204,146 146,204 74,204 16,146 16,74"
          class="nfs-oct-outer"
        />
        <polygon
          points="80,26 140,26 194,80 194,140 140,194 80,194 26,140 26,80"
          class="nfs-oct-inner"
        />

        <!-- Fixed vernier degree ticks -->
        <g class="nfs-ticks">
          {#each loupeTicks as tick}
            <line
              x1="110"
              y1="30"
              x2="110"
              y2={tick % 9 === 0 ? 40 : tick % 3 === 0 ? 36 : 33}
              transform={"rotate(" + tick * 10 + " 110 110)"}
              class="nfs-tick"
              class:major={tick % 9 === 0}
            />
          {/each}
        </g>

        <!-- Crosshair reticles -->
        <line x1="22" y1="110" x2="54" y2="110" class="nfs-crosshair" />
        <line x1="166" y1="110" x2="198" y2="110" class="nfs-crosshair" />
        <line x1="110" y1="22" x2="110" y2="54" class="nfs-crosshair" />
        <line x1="110" y1="166" x2="110" y2="198" class="nfs-crosshair" />

        <!-- Lens interior: engraved document lines + horizontal optical prism sweep -->
        <g clip-path="url(#nfs-lens-clip)">
          <circle cx="110" cy="110" r="64" class="nfs-lens-bg" />
          <line x1="58" y1="86" x2="162" y2="86" class="nfs-doc-line" />
          <line x1="66" y1="98" x2="154" y2="98" class="nfs-doc-line" />
          <line x1="58" y1="110" x2="162" y2="110" class="nfs-doc-line strong" />
          <line x1="66" y1="122" x2="148" y2="122" class="nfs-doc-line" />
          <line x1="74" y1="134" x2="142" y2="134" class="nfs-doc-line" />
          <rect x="46" y="46" width="128" height="18" class="nfs-prism-bar" />
        </g>

        <!-- Precision caliper ring -->
        <circle cx="110" cy="110" r="64" class="nfs-lens-rim" filter="url(#nfs-glow)" />
        <g class="nfs-caliper-arc">
          <path d="M 110 40 A 70 70 0 0 1 171 75" class="nfs-arc-seg" />
          <path d="M 110 180 A 70 70 0 0 1 49 145" class="nfs-arc-seg" />
        </g>

        <!-- Center seal emblem -->
        <circle cx="110" cy="110" r="24" class="nfs-seal-core" />
        {#if sealPosture.tone === "intel"}
          <path d="M 99 110 L 107 118 L 122 102" class="nfs-seal-mark" />
        {:else if sealPosture.tone === "alert"}
          <path d="M 101 101 L 119 119 M 119 101 L 101 119" class="nfs-seal-mark" />
        {:else}
          <polygon points="110,96 122,103 122,117 110,124 98,117 98,103" class="nfs-seal-hex" />
        {/if}
        <rect x="60" y="144" width="100" height="16" rx="4" fill="rgb(var(--pal-05070c) / 0.92)" stroke="rgb(var(--pal-223048))" stroke-width="0.9" />
        <text x="110" y="155" text-anchor="middle" class="nfs-stage-count">{passedCount} / 5 VERIFIED</text>
      </svg>

      <div class="nfs-posture-copy">
        <div class="nfs-posture-label font-display">{sealPosture.label}</div>
        <p class="mono">{sealPosture.sub}</p>
        <div class="nfs-store-note mono">
          <span>STORE: {latestStoreNotice}</span>
          {#if bundleVerifyStatus}
            <span>BUNDLE: {bundleVerifyStatus}</span>
          {/if}
        </div>
      </div>
    </div>

    <!-- Right Instrument: Directional 5-Stage Forensic Verification Rail -->
    <div class="nfs-rail-panel">
      <div class="nfs-rail-head mono">
        <span>FIVE-STAGE CRYPTOGRAPHIC PROOF CONDUIT</span>
        <span>SERVER-AUTHORITATIVE · ZERO CLIENT RECOMPUTATION</span>
      </div>

      <!-- Desktop horizontal forensic rail SVG -->
      <svg viewBox="0 0 760 116" class="nfs-rail-svg desktop" role="img" aria-label="Five-stage cryptographic receipt verification conduit">
        <defs>
          <marker id="nfs-arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 0 L 8 4 L 0 8 Z" fill="rgb(var(--pal-4aeff7))" />
          </marker>
          <marker id="nfs-arrow-pass" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 0 L 8 4 L 0 8 Z" fill="rgb(var(--pal-3df08a))" />
          </marker>
        </defs>

        <!-- Base calibration rail -->
        <line x1="68" y1="48" x2="692" y2="48" class="nfs-rail-base" />

        {#each pipelineStages as st, idx}
          {@const cx = 68 + idx * 156}
          {#if idx < pipelineStages.length - 1}
            <line
              x1={cx + 28}
              y1="48"
              x2={cx + 124}
              y2="48"
              class="nfs-rail-link"
              class:pass={st.state === "pass"}
              class:active={st.state === "active" || busy}
              marker-end={st.state === "pass" ? "url(#nfs-arrow-pass)" : "url(#nfs-arrow)"}
            />
          {/if}

          <g transform={"translate(" + cx + " 48)"} class="nfs-node" data-state={st.state}>
            <title>{st.step + " " + st.name + ": " + st.detail}</title>
            {#if st.state === "active" || st.state === "pass"}
              <circle r="27" class="nfs-node-halo" />
            {/if}
            <polygon points="-24,0 -12,-21 12,-21 24,0 12,21 -12,21" class="nfs-node-hex" />
            <circle cy="-9" r="2.4" class="nfs-node-led" />
            <text y="4" text-anchor="middle" class="nfs-node-step">{st.step}</text>
            <text y="38" text-anchor="middle" class="nfs-node-name">{st.name}</text>
            <text y="51" text-anchor="middle" class="nfs-node-state">{st.state.toUpperCase()}</text>
          </g>
        {/each}
      </svg>

      <!-- Calibrated 5-column forensic detail cards with hairline scanlines -->
      <div class="nfs-stage-cards mono">
        {#each pipelineStages as st, idx}
          <div class="nfs-stage-card" data-state={st.state}>
            <div class="nfs-sc-top">
              <span>{st.step}</span>
              <strong>{st.state.toUpperCase()}</strong>
            </div>
            <div class="nfs-sc-name font-display">{st.name}</div>
            <div class="nfs-sc-detail">{st.detail}</div>
            <i class="nfs-sc-bar" style={"animation-delay: " + (idx * -0.9) + "s"}></i>
          </div>
        {/each}
      </div>
    </div>
  </div>
</section>

<style>
  .nfs-wrap {
    position: relative;
    overflow: hidden;
    overflow: clip;
    border-radius: 8px;
    border: 1px solid rgb(var(--pal-4aeff7) / 0.28);
    background: rgb(var(--pal-05070c) / 0.78);
    background-image: repeating-linear-gradient(0deg, transparent 0 3px, rgb(var(--pal-94a3b8) / 0.012) 3px 4px);
    display: flex;
    flex-direction: column;
    color: var(--proof, rgb(var(--pal-00e5ff)));
    isolation: isolate;
  }
  .nfs-wrap[data-tone="intel"] { color: var(--intel, rgb(var(--pal-3df08a))); border-color: rgb(var(--pal-3df08a) / 0.5); }
  .nfs-wrap[data-tone="amber"] { color: var(--amber, rgb(var(--pal-f59e0b))); border-color: rgb(var(--pal-f59e0b) / 0.5); }
  .nfs-wrap[data-tone="alert"] { color: var(--alert, rgb(var(--pal-ef4444))); border-color: rgb(var(--pal-ef4444) / 0.6); }
  .nfs-wrap[data-tone="mute"]  { color: rgb(var(--pal-4aeff7)); }
  .nfs-wrap > :not(.nfs-ambient) { position: relative; z-index: 1; }

  .nfs-ambient {
    position: absolute;
    inset: -35% -10% auto;
    height: 55%;
    pointer-events: none;
    background: radial-gradient(ellipse, rgb(var(--pal-3df08a) / 0.075), transparent 68%);
    animation: nfs-ambient-breathe 7.5s ease-in-out infinite;
  }
  .nfs-top-rail {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 0.6rem;
    padding: 0.52rem 0.8rem;
    border-bottom: 1px solid rgb(var(--pal-223048));
    font-size: 0.58rem;
    letter-spacing: 0.09em;
    color: var(--ink-faint);
  }
  .nfs-rail-meta {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.48rem;
  }
  .nfs-sep { opacity: 0.4; }
  .nfs-led {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: rgb(var(--pal-4aeff7));
    box-shadow: 0 0 8px rgb(var(--pal-4aeff7) / 0.7);
    animation: nfs-stage-pulse 2.2s ease-in-out infinite;
  }
  .nfs-led.live { background: rgb(var(--pal-3df08a)); box-shadow: 0 0 8px rgb(var(--pal-3df08a) / 0.8); }
  .nfs-led.warn { background: rgb(var(--pal-f59e0b)); box-shadow: 0 0 8px rgb(var(--pal-f59e0b) / 0.8); }
  .nfs-led.fail { background: rgb(var(--pal-ef4444)); box-shadow: 0 0 8px rgb(var(--pal-ef4444) / 0.85); }

  .nfs-motion {
    min-height: 30px;
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    padding: 0.32rem 0.56rem;
    color: var(--ink-dim);
    background: rgb(var(--pal-080e16) / 0.8);
    border: 1px solid rgb(var(--pal-223048));
    border-radius: 5px;
    cursor: pointer;
    font-size: 0.58rem;
    letter-spacing: 0.07em;
    transition: color 160ms ease-out, border-color 160ms ease-out, transform 160ms ease-out;
  }
  .nfs-motion:hover { color: var(--ink); border-color: rgb(var(--pal-4aeff7) / 0.6); }
  .nfs-motion:active { transform: scale(0.97); }
  .nfs-motion:focus-visible { outline: 2px solid rgb(var(--pal-00e5ff)); outline-offset: 2px; }
  .nfs-motion > span {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: rgb(var(--pal-3df08a));
    animation: nfs-stage-pulse 1.8s ease-in-out infinite;
  }
  .nfs-motion > span.paused { background: rgb(var(--pal-f59e0b)); animation: none; }

  .nfs-main-grid {
    display: grid;
    grid-template-columns: minmax(250px, 310px) minmax(0, 1fr);
    gap: 0;
  }
  .nfs-loupe-panel {
    padding: 1rem;
    border-right: 1px solid rgb(var(--pal-223048));
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 0.75rem;
  }
  .nfs-loupe-svg {
    width: 196px;
    max-width: 100%;
    height: auto;
    display: block;
  }
  .nfs-oct-outer { fill: none; stroke: rgb(var(--pal-223048)); stroke-width: 1.2; }
  .nfs-oct-inner { fill: rgb(var(--pal-080e16) / 0.55); stroke: currentColor; stroke-opacity: 0.35; stroke-width: 1; stroke-dasharray: 4 4; }
  .nfs-tick { stroke: currentColor; stroke-opacity: 0.38; stroke-width: 1; }
  .nfs-tick.major { stroke-opacity: 0.85; stroke-width: 1.5; }
  .nfs-crosshair { stroke: rgb(var(--pal-4aeff7) / 0.42); stroke-width: 1; stroke-dasharray: 2 3; }
  .nfs-lens-bg { fill: rgb(var(--pal-05070c) / 0.92); }
  .nfs-doc-line { stroke: rgb(var(--pal-94a3b8) / 0.24); stroke-width: 1.2; stroke-dasharray: 10 4; }
  .nfs-doc-line.strong { stroke: currentColor; stroke-opacity: 0.35; }
  .nfs-prism-bar {
    fill: currentColor;
    opacity: 0.16;
    animation: nfs-loupe-sweep 4.6s ease-in-out infinite;
  }
  .nfs-wrap[data-busy="1"] .nfs-prism-bar { animation-duration: 1.1s; opacity: 0.32; }
  .nfs-lens-rim { fill: none; stroke: currentColor; stroke-width: 1.5; }
  .nfs-caliper-arc {
    transform-origin: 110px 110px;
    animation: nfs-caliper-pan 16s ease-in-out infinite alternate;
  }
  .nfs-wrap[data-busy="1"] .nfs-caliper-arc { animation-duration: 2.2s; }
  .nfs-arc-seg { fill: none; stroke: currentColor; stroke-width: 2.6; stroke-linecap: round; opacity: 0.82; }
  .nfs-seal-core { fill: rgb(var(--pal-05070c)); stroke: currentColor; stroke-width: 1.4; }
  .nfs-seal-mark { fill: none; stroke: currentColor; stroke-width: 2.6; stroke-linecap: round; stroke-linejoin: round; }
  .nfs-seal-hex { fill: currentColor; fill-opacity: 0.14; stroke: currentColor; stroke-width: 1.5; }
  .nfs-stage-count { fill: rgb(var(--pal-e8ecf1)); font-family: monospace; font-size: 8px; font-weight: 700; letter-spacing: 0.1em; }

  .nfs-posture-copy {
    width: 100%;
    text-align: center;
    display: flex;
    flex-direction: column;
    gap: 0.32rem;
  }
  .nfs-posture-label {
    font-size: 0.82rem;
    font-weight: 800;
    letter-spacing: 0.12em;
    color: currentColor;
  }
  .nfs-posture-copy p {
    font-size: 0.7rem;
    color: var(--ink-dim);
    line-height: 1.48;
  }
  .nfs-store-note {
    margin-top: 0.25rem;
    padding-top: 0.45rem;
    border-top: 1px solid rgb(var(--pal-223048));
    display: flex;
    flex-direction: column;
    gap: 0.2rem;
    font-size: 0.6rem;
    color: var(--ink-faint);
    overflow-wrap: anywhere;
  }

  .nfs-rail-panel {
    display: flex;
    flex-direction: column;
    min-width: 0;
  }
  .nfs-rail-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 0.4rem;
    padding: 0.52rem 0.85rem;
    border-bottom: 1px solid rgb(var(--pal-223048));
    font-size: 0.56rem;
    letter-spacing: 0.08em;
    color: var(--ink-faint);
  }
  .nfs-rail-svg {
    width: 100%;
    height: auto;
    display: block;
    padding: 0.65rem 0.6rem 0.25rem;
  }
  .nfs-rail-base { stroke: rgb(var(--pal-223048)); stroke-width: 1.2; stroke-dasharray: 2 5; }
  .nfs-rail-link { stroke: rgb(var(--pal-4aeff7) / 0.42); stroke-width: 1.6; stroke-dasharray: 5 5; }
  .nfs-rail-link.pass { stroke: rgb(var(--pal-3df08a) / 0.8); animation: nfs-rail-flow 1.8s linear infinite; }
  .nfs-rail-link.active { stroke: rgb(var(--pal-00e5ff)); animation: nfs-rail-flow 0.9s linear infinite; }

  .nfs-node-hex { fill: rgb(var(--pal-080e16)); stroke: rgb(var(--pal-3a4a62)); stroke-width: 1.4; }
  .nfs-node[data-state="pass"] .nfs-node-hex { stroke: rgb(var(--pal-3df08a)); fill: rgb(var(--pal-3df08a) / 0.08); }
  .nfs-node[data-state="active"] .nfs-node-hex { stroke: rgb(var(--pal-00e5ff)); fill: rgb(var(--pal-00e5ff) / 0.12); }
  .nfs-node[data-state="warn"] .nfs-node-hex { stroke: rgb(var(--pal-f59e0b)); fill: rgb(var(--pal-f59e0b) / 0.1); }
  .nfs-node[data-state="fail"] .nfs-node-hex { stroke: rgb(var(--pal-ef4444)); fill: rgb(var(--pal-ef4444) / 0.12); }

  .nfs-node-halo { fill: none; stroke: rgb(var(--pal-3df08a) / 0.45); stroke-width: 1; transform-box: fill-box; transform-origin: center; animation: nfs-prism-glint 2.6s ease-out infinite; }
  .nfs-node[data-state="active"] .nfs-node-halo { stroke: rgb(var(--pal-00e5ff) / 0.65); }

  .nfs-node-led { fill: rgb(var(--pal-94a3b8)); }
  .nfs-node[data-state="pass"] .nfs-node-led { fill: rgb(var(--pal-3df08a)); }
  .nfs-node[data-state="active"] .nfs-node-led { fill: rgb(var(--pal-00e5ff)); }
  .nfs-node[data-state="warn"] .nfs-node-led { fill: rgb(var(--pal-f59e0b)); }
  .nfs-node[data-state="fail"] .nfs-node-led { fill: rgb(var(--pal-ef4444)); }

  .nfs-node-step { fill: rgb(var(--pal-e8ecf1)); font-family: monospace; font-size: 10px; font-weight: 800; }
  .nfs-node-name { fill: rgb(var(--pal-e8ecf1)); font-family: monospace; font-size: 7.4px; font-weight: 700; letter-spacing: 0.06em; }
  .nfs-node-state { fill: rgb(var(--pal-94a3b8)); font-family: monospace; font-size: 6.4px; letter-spacing: 0.08em; }
  .nfs-node[data-state="pass"] .nfs-node-state { fill: rgb(var(--pal-3df08a)); }
  .nfs-node[data-state="fail"] .nfs-node-state { fill: rgb(var(--pal-ef4444)); }
  .nfs-node[data-state="warn"] .nfs-node-state { fill: rgb(var(--pal-f59e0b)); }

  .nfs-stage-cards {
    margin-top: auto;
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    border-top: 1px solid rgb(var(--pal-223048));
  }
  .nfs-stage-card {
    position: relative;
    padding: 0.72rem 0.7rem;
    border-right: 1px solid rgb(var(--pal-223048));
    display: flex;
    flex-direction: column;
    gap: 0.25rem;
    min-width: 0;
  }
  .nfs-stage-card:last-child { border-right: 0; }
  .nfs-sc-top {
    display: flex;
    justify-content: space-between;
    font-size: 0.56rem;
    color: var(--ink-faint);
  }
  .nfs-stage-card[data-state="pass"] .nfs-sc-top strong { color: rgb(var(--pal-3df08a)); }
  .nfs-stage-card[data-state="active"] .nfs-sc-top strong { color: rgb(var(--pal-00e5ff)); }
  .nfs-stage-card[data-state="warn"] .nfs-sc-top strong { color: rgb(var(--pal-f59e0b)); }
  .nfs-stage-card[data-state="fail"] .nfs-sc-top strong { color: rgb(var(--pal-ef4444)); }
  .nfs-sc-name { font-size: 0.68rem; letter-spacing: 0.07em; color: var(--ink); }
  .nfs-sc-detail { font-size: 0.62rem; color: var(--ink-dim); overflow-wrap: anywhere; line-height: 1.4; }
  .nfs-sc-bar {
    position: absolute;
    left: 0.7rem;
    right: 0.7rem;
    bottom: 0;
    height: 1.5px;
    background: rgb(var(--pal-4aeff7) / 0.45);
    transform-origin: left;
    animation: nfs-stage-pulse 4.5s ease-in-out infinite;
  }
  .nfs-stage-card[data-state="pass"] .nfs-sc-bar { background: rgb(var(--pal-3df08a) / 0.85); }
  .nfs-stage-card[data-state="fail"] .nfs-sc-bar { background: rgb(var(--pal-ef4444) / 0.9); }
  .nfs-stage-card[data-state="warn"] .nfs-sc-bar { background: rgb(var(--pal-f59e0b) / 0.9); }

  .motion-paused *, .motion-paused *::before, .motion-paused *::after { animation-play-state: paused !important; }

  @keyframes nfs-ambient-breathe { 0%, 100% { transform: translateX(-3%) scale(0.95); opacity: 0.5; } 50% { transform: translateX(3%) scale(1.06); opacity: 0.95; } }
  @keyframes nfs-loupe-sweep { 0%, 100% { transform: translateY(0px); } 50% { transform: translateY(110px); } }
  @keyframes nfs-caliper-pan { from { transform: rotate(-28deg); } to { transform: rotate(28deg); } }
  @keyframes nfs-rail-flow { to { stroke-dashoffset: -20; } }
  @keyframes nfs-stage-pulse { 0%, 100% { opacity: 0.45; } 50% { opacity: 1; } }
  @keyframes nfs-prism-glint { from { transform: scale(0.76); opacity: 0.8; } to { transform: scale(1.32); opacity: 0; } }

  @media (max-width: 1020px) {
    .nfs-main-grid { grid-template-columns: 1fr; }
    .nfs-loupe-panel { border-right: 0; border-bottom: 1px solid rgb(var(--pal-223048)); }
    .nfs-stage-cards { grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); }
    .nfs-stage-card { border-bottom: 1px solid rgb(var(--pal-223048)); }
  }
  @media (max-width: 680px) {
    .nfs-rail-svg.desktop { display: none; }
    .nfs-motion { min-height: 40px; }
  }
  @media print {
    .nfs-motion, .nfs-ambient { display: none !important; }
    .nfs-wrap *, .nfs-wrap *::before, .nfs-wrap *::after { animation: none !important; }
  }
  @media (prefers-reduced-motion: reduce) {
    .nfs-wrap *, .nfs-wrap *::before, .nfs-wrap *::after { animation: none !important; transition-duration: 0.01ms !important; }
  }
</style>
