<script lang="ts">
  import type { AssuranceGateResponse } from "../lib/api";
  import type { NormalizedClaimStatus } from "../lib/claimStatusNormalizer";
  import ProvChip from "./ProvChip.svelte";

  let {
    claim,
    assurance = null,
    assuranceProv = "mock",
  }: {
    claim: NormalizedClaimStatus;
    assurance?: AssuranceGateResponse | null;
    assuranceProv?: "live" | "error" | "mock";
  } = $props();

  let motionPaused = $state(false);
  const classicalRefBits = $derived(claim.publishedClassicalBits ?? 1000);
  const classicalRefLabel = $derived(
    claim.publishedClassicalBits !== null
      ? claim.publishedClassicalBits.toFixed(1) + "-BIT CLASSICAL"
      : "CLASSICAL REF"
  );
  const profilePostureRows = $derived([
    {
      name: "LEGACY W2304",
      digest: claim.digestBytes !== null ? `wide_digest2304 · 44 lanes · ${claim.digestBytes} bytes` : "wide_digest2304 · 44 lanes",
      fillPct: 100,
      badge: "44/44",
      status:
        (claim.publishedClassicalBits !== null
          ? claim.publishedClassicalBits.toFixed(1) + " CLASSICAL"
          : "CLASSICAL FROM PAYLOAD") + " · 512-BIT WITHDRAWN",
      ok: true,
    },
    { name: "KUN-2000 (2004)", digest: "HARMOS-W6144-v2 · 104 lanes", fillPct: 100, badge: "104/104", status: "IN DEVELOPMENT, claimable: false", ok: false },
    { name: "KUN-4000 (4003.2902376484662)", digest: "HARMOS-W12032-v2 · 196 lanes", fillPct: 100, badge: "196/196", status: "IN DEVELOPMENT, claimable: false", ok: false },
    { name: "KUN-10000-DEV (10004)", digest: "HARMOS-W30208-v2 · 480 lanes", fillPct: 100, badge: "480/480", status: "IN DEVELOPMENT, claimable: false", ok: false },
  ]);

  const TRACK_X = 176;
  const TRACK_W = 286;

  const securityTicks = [0, 256, 512, 768, 1000, 1200];
  const matrixSegments = Array.from({ length: 40 }, (_, index) => index);
  const ringTicks = Array.from({ length: 36 }, (_, index) => index);

  const horizonBars = $derived.by(() => {
    const rows = [
      { label: "Fiat-Shamir Security", bits: claim.ledger.fs, color: "rgb(var(--pal-00e5ff))" },
      { label: "Proximity Security", bits: claim.ledger.prox, color: "rgb(var(--pal-94a3b8))" },
      { label: "Commitment Binding", bits: claim.ledger.commit, color: "rgb(var(--pal-3df08a))" },
      { label: "Version 4 Digest Quantum", bits: claim.ceilings.v4DigestQuantumBits, color: "rgb(var(--pal-a855f7))" },
      { label: "Version 4 Quantum Ceiling", bits: claim.ceilings.v4QuantumCeilingBits, color: "rgb(var(--pal-f59e0b))" },
    ];
    return rows.map((row) => ({
      ...row,
      width: row.bits !== null ? Math.min(TRACK_W, Math.max(3, (row.bits / 1200) * TRACK_W)) : 0,
    }));
  });

  const gateTiles = $derived.by(() => {
    if (!assurance || assurance.status !== "AVAILABLE") return [] as Array<{ id: string; passed: boolean; idx: number }>;
    const extended = assurance as unknown as {
      checks?: Array<{ id?: string; name?: string; status?: string; passed?: boolean; ok?: boolean }>;
    };
    if (Array.isArray(extended.checks) && extended.checks.length > 0) {
      return extended.checks.map((check, idx) => ({
        id: check.name || check.id || "Assurance check " + (idx + 1),
        passed: check.status ? check.status === "PASS" : (check.passed !== false && check.ok !== false),
        idx,
      }));
    }
    const total = Math.max(0, Math.min(120, assurance.total_checks ?? 0));
    const passed = Math.max(0, Math.min(total, assurance.passed_checks ?? 0));
    return Array.from({ length: total }, (_, idx) => ({ id: "Assurance check " + (idx + 1), passed: idx < passed, idx }));
  });

  const gateRatio = $derived(
    assurance && assurance.status === "AVAILABLE" && assurance.total_checks > 0
      ? assurance.passed_checks / assurance.total_checks
      : 0
  );
  const ringCircumference = 2 * Math.PI * 42;
  const ringOffset = $derived(ringCircumference * (1 - gateRatio));
  const gatePercentage = $derived(Math.round(gateRatio * 100));
  function toggleMotion(): void { motionPaused = !motionPaused; }
  function tickPosition(bits: number): number { return TRACK_X + (bits / 1200) * TRACK_W; }
</script>

<section class="wsv-grid" class:motion-paused={motionPaused} aria-label="Soundness horizon, profile posture, and assurance matrix">
  <article class="wsv-card hud-panel holo-card proof glass-2 edge-hl">
    <span class="eh-t" aria-hidden="true"></span><span class="eh-b" aria-hidden="true"></span>
    <div class="wsv-material" aria-hidden="true"></div>
    <header class="wsv-head">
      <div class="wsv-heading">
        <div class="micro">SOUNDNESS MARGIN HORIZON · LIVE /v1/kun/claim-status</div>
        <h2 class="hud-title font-display">BIT-SECURITY LEDGER INSTRUMENT</h2>
        <p>Five live security measures on one calibrated twelve-hundred-bit scale.</p>
      </div>
      <div class="wsv-head-actions">
        <span class="badge badge-amber mono">512-BIT LINE: {claim.claim512Status}</span>
        <button class="wsv-motion mono" type="button" onclick={toggleMotion} aria-pressed={motionPaused}>{motionPaused ? "RESUME MOTION" : "PAUSE MOTION"}</button>
      </div>
    </header>

    <div class="wsv-svg-box">
      <div class="wsv-rail mono"><span>COMPARATIVE SECURITY MAGNITUDE</span><span>SCALE · 0 TO 1200 BITS</span></div>
      <svg viewBox="0 0 580 238" class="wsv-svg" role="img" aria-labelledby="wsv-chart-title wsv-chart-desc">
        <title id="wsv-chart-title">Live bit-security comparison</title>
        <desc id="wsv-chart-desc">Five measured security values against the withdrawn 512-bit line and the live classical reference.</desc>
        <defs>
          <filter id="wsv-bar-glow" x="-20%" y="-120%" width="140%" height="340%"><feGaussianBlur stdDeviation="3.5" result="blur" /><feMerge><feMergeNode in="blur" /><feMergeNode in="SourceGraphic" /></feMerge></filter>
          <linearGradient id="wsv-bar-sheen" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="rgb(var(--pal-ffffff))" stop-opacity="0" /><stop offset="0.5" stop-color="rgb(var(--pal-ffffff))" stop-opacity="0.44" /><stop offset="1" stop-color="rgb(var(--pal-ffffff))" stop-opacity="0" /></linearGradient>
          <clipPath id="wsv-track-clip"><rect x={TRACK_X} y="40" width={TRACK_W + 6} height="164" /></clipPath>
        </defs>

        {#each securityTicks as tick}
          <line x1={tickPosition(tick)} y1="40" x2={tickPosition(tick)} y2="202" class="wsv-scale-line" class:major={tick === 512 || tick === 1000} />
          <text x={tickPosition(tick)} y="222" text-anchor="middle" class="wsv-scale-label">{tick}</text>
        {/each}
        <text x={tickPosition(512)} y="29" text-anchor="middle" class="wsv-threshold-label danger">512-BIT WITHDRAWN</text>
        <line x1={tickPosition(classicalRefBits)} y1="36" x2={tickPosition(classicalRefBits)} y2="202" class="wsv-quantum-beam" />
        <text x={tickPosition(classicalRefBits)} y="29" text-anchor="middle" class="wsv-threshold-label safe glow">{classicalRefLabel}</text>

        {#each horizonBars as bar, index}
          {@const y = 47 + index * 30}
          <text x="12" y={y + 12} class="wsv-row-label prominent">{bar.label}</text>
          <rect x={TRACK_X} y={y} width={TRACK_W} height="18" rx="3" class="wsv-bar-track" />
          {#if bar.bits !== null}
            <g clip-path="url(#wsv-track-clip)">
              <g class="wsv-soundness-pulse" style={"animation-delay: " + (index * -0.45) + "s"}>
                <rect x={TRACK_X} y={y} width={bar.width} height="18" rx="3" fill={bar.color} class="wsv-bar-rect" filter="url(#wsv-bar-glow)" />
                <rect x={TRACK_X} y={y} width={bar.width} height="18" rx="3" fill="url(#wsv-bar-sheen)" class="wsv-bar-sheen" />
                <line x1={TRACK_X + bar.width} y1={y - 3} x2={TRACK_X + bar.width} y2={y + 21} stroke={bar.color} class="wsv-bar-cap" />
                <circle cx={TRACK_X + bar.width} cy={y + 9} r="3.2" fill="rgb(var(--pal-ffffff))" class="wsv-cap-beacon" />
              </g>
            </g>
            <text x="568" y={y + 13} text-anchor="end" class="wsv-value-label glow">{bar.bits.toFixed(1)} BITS</text>
          {:else}
            <text x="568" y={y + 13} text-anchor="end" class="wsv-value-label">STANDBY</text>
          {/if}
        {/each}
      </svg>
    </div>

    <div class="wsv-envelope">
      <div class="wsv-section-title">
        <div><div class="micro">WIDE-DIGEST LANE COVERAGE & POSTURE</div><strong>COMMIT e064df39 PARAMETER POSTURE</strong></div>
        <span class="mono">LANE REGISTER</span>
      </div>
      {#each profilePostureRows as profile}
        {@const activeSegments = Math.round((profile.fillPct / 100) * matrixSegments.length)}
        <div class="wsv-diff-row mono">
          <div class="wsv-diff-meta">
            <div><strong>{profile.name}</strong><span>{profile.digest}</span></div>
            <span class:text-intel={profile.ok} class:text-amber={!profile.ok}>{profile.status}</span>
          </div>
          <div class="wsv-diff-visual">
            <div class="wsv-segments" role="img" aria-label={profile.name + " lanes " + profile.badge + " " + profile.status}>
              {#each matrixSegments as segment}
                <i class:active={segment < activeSegments} class:ok={profile.ok} style={"transition-delay: " + segment * 8 + "ms"}></i>
              {/each}
            </div>
            <strong class:text-intel={profile.ok} class:text-amber={!profile.ok}>{profile.badge}</strong>
          </div>
        </div>
      {/each}
    </div>
  </article>

  <article class="wsv-card hud-panel holo-card amber glass-2 edge-hl wsv-assurance-card">
    <span class="eh-t" aria-hidden="true"></span><span class="eh-b" aria-hidden="true"></span>
    <div class="wsv-material secondary" aria-hidden="true"></div>
    <header class="wsv-head">
      <div class="wsv-heading">
        <div class="micro">ADVISOR GATE LIVE RECORD · GET /v1/assurance/gate</div>
        <h2 class="hud-title font-display">LIVE ASSURANCE MATRIX</h2>
        <p>Individual gate checks arranged as a live verification field.</p>
      </div>
      <ProvChip source={assuranceProv} title="GET /v1/assurance/gate" />
    </header>

    <div class="wsv-gate-top">
      <div class="wsv-ring-wrap">
        <svg viewBox="0 0 120 120" class="wsv-ring-svg" role="img" aria-label="Assurance gate pass ratio">
          <g class="wsv-ring-dial">
            {#each ringTicks as tick}
              <line x1="60" y1="3" x2="60" y2={tick % 3 === 0 ? 9 : 6} transform={"rotate(" + tick * 10 + " 60 60)"} class="wsv-ring-tick" />
            {/each}
          </g>
          <circle cx="60" cy="60" r="42" class="wsv-ring-track" />
          <circle cx="60" cy="60" r="42" class="wsv-ring-arc" class:complete={gateRatio === 1} stroke-dasharray={ringCircumference} stroke-dashoffset={ringOffset} transform="rotate(-90 60 60)" />
          <circle cx="60" cy="60" r="31" class="wsv-ring-core" />
          <text x="60" y="57" text-anchor="middle" class="wsv-ring-value">{assurance && assurance.status === "AVAILABLE" ? gatePercentage + "%" : "N/A"}</text>
          <text x="60" y="70" text-anchor="middle" class="wsv-ring-label">CHECKS PASSED</text>
        </svg>
        <span class="wsv-ring-status mono" class:text-intel={gateRatio === 1} class:text-amber={gateRatio < 1}>{assurance?.status || "UNAVAILABLE"}</span>
      </div>

      <div class="wsv-gate-meta mono">
        <div><span>RECORD COMMIT</span><strong class="text-proof">{assurance?.commit || "UNAVAILABLE"}</strong></div>
        <div><span>PASSED CHECKS</span><strong class="text-intel">{assurance?.passed_checks ?? "--"}</strong></div>
        <div><span>TOTAL CHECKS</span><strong>{assurance?.total_checks ?? "--"}</strong></div>
        <div><span>VERIFICATION SOURCE</span><strong>LIVE GATEWAY ONLY</strong></div>
      </div>
    </div>

    <div class="wsv-matrix-head mono"><span>INDIVIDUAL CHECK FIELD</span><span>{gateTiles.length} RECORDED CHECKS</span></div>
    {#if gateTiles.length > 0}
      <div class="wsv-tile-grid" aria-label="Individual assurance check tiles">
        {#each gateTiles as tile}
          <span class="wsv-tile" class:pass={tile.passed} class:fail={!tile.passed} style={"animation-delay: " + (tile.idx % 14) * 120 + "ms"} title={tile.id + ": " + (tile.passed ? "PASS" : "FAIL")}><i></i></span>
        {/each}
      </div>
      <div class="wsv-matrix-legend mono"><span><i class="pass"></i>PASSED CHECK</span><span><i class="fail"></i>FAILED CHECK</span></div>
    {:else}
      <div class="wsv-empty mono"><span class="wsv-empty-scanner" aria-hidden="true"></span><p>Assurance check matrix awaiting an AVAILABLE record from GET /v1/assurance/gate.</p></div>
    {/if}
  </article>
</section>

<style>
  .wsv-grid { display: grid; grid-template-columns: minmax(0, 1.38fr) minmax(340px, 0.9fr); align-items: start; gap: 1rem; isolation: isolate; }
  .wsv-card { position: relative; overflow: hidden; overflow: clip; padding: 1.2rem 1.3rem; display: flex; flex-direction: column; gap: 0.95rem; background-image: repeating-linear-gradient(0deg, transparent 0 3px, rgb(var(--pal-94a3b8) / 0.012) 3px 4px); transition: transform 180ms ease-out, border-color 180ms ease-out; min-width: 0; }
  .wsv-card:hover { transform: translateY(-2px); border-color: rgb(var(--pal-f59e0b) / 0.36); }
  .wsv-card > :not(.wsv-material) { position: relative; z-index: 1; }
  .wsv-material { position: absolute; width: 70%; height: 45%; right: -20%; top: -20%; pointer-events: none; background: radial-gradient(ellipse, rgb(var(--pal-00e5ff) / 0.075), transparent 68%); animation: wsv-material-drift 8s ease-in-out infinite; }
  .wsv-material.secondary { background: radial-gradient(ellipse, rgb(var(--pal-f59e0b) / 0.075), transparent 68%); animation-delay: -4s; }
  .wsv-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-start; gap: 0.7rem; }
  .wsv-heading { display: flex; flex-direction: column; gap: 0.28rem; min-width: 0; }
  .wsv-heading p { margin: 0; color: var(--ink-dim); font-size: 0.78rem; line-height: 1.5; max-width: 60ch; }
  .wsv-head-actions { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 0.45rem; }
  .wsv-motion { min-height: 32px; padding: 0.38rem 0.58rem; color: var(--ink-dim); background: rgb(var(--pal-05070c) / 0.62); border: 1px solid rgb(var(--pal-223048)); border-radius: 5px; cursor: pointer; font-size: 0.6rem; letter-spacing: 0.07em; transition: color 160ms ease-out, border-color 160ms ease-out, transform 160ms ease-out; }
  .wsv-motion:hover { color: var(--ink); border-color: rgb(var(--pal-f59e0b) / 0.65); }
  .wsv-motion:active { transform: scale(0.97); }
  .wsv-motion:focus-visible { outline: 2px solid rgb(var(--pal-f59e0b)); outline-offset: 3px; }
  .wsv-svg-box { overflow: hidden; border: 1px solid rgb(var(--pal-4aeff7) / 0.22); border-radius: 8px; background: rgb(var(--pal-05070c) / 0.85); }
  .wsv-rail { display: flex; justify-content: space-between; gap: 0.5rem; padding: 0.48rem 0.65rem; border-bottom: 1px solid rgb(var(--pal-223048)); color: var(--ink-faint); font-size: 0.56rem; letter-spacing: 0.08em; }
  .wsv-svg { width: 100%; height: auto; display: block; }
  .wsv-scale-line { stroke: rgb(var(--pal-223048)); stroke-width: 0.8; stroke-dasharray: 2 5; }
  .wsv-scale-line.major { stroke-dasharray: 5 4; stroke: rgb(var(--pal-f59e0b) / 0.52); }
  .wsv-scale-label { fill: rgb(var(--pal-94a3b8)); font-family: monospace; font-size: 7px; }
  .wsv-threshold-label { font-family: monospace; font-size: 6.4px; letter-spacing: 0.04em; }
  .wsv-threshold-label.danger { fill: rgb(var(--pal-ef4444)); }
  .wsv-threshold-label.safe { fill: rgb(var(--pal-3df08a)); }
  .wsv-row-label { fill: rgb(var(--pal-94a3b8)); font-family: monospace; font-size: 7.4px; }
  .wsv-row-label.prominent { fill: rgb(var(--pal-e8ecf1)); font-weight: 700; letter-spacing: 0.03em; }
  .wsv-value-label { fill: rgb(var(--pal-e8ecf1)); font-family: monospace; font-size: 7.8px; font-weight: 700; }
  .wsv-value-label.glow { fill: rgb(var(--pal-4aeff7)); font-size: 8.4px; font-weight: 800; filter: drop-shadow(0 0 8px rgb(var(--pal-00e5ff) / 0.72)); }
  .wsv-bar-track { fill: rgb(var(--pal-080e16)); stroke: rgb(var(--pal-4aeff7) / 0.32); }
  .wsv-bar-rect { opacity: 0.96; transition: width 600ms cubic-bezier(0.22, 1, 0.36, 1); }
  .wsv-bar-sheen { pointer-events: none; transform-box: fill-box; animation: wsv-sheen-pass 3.2s ease-in-out infinite; }
  .wsv-bar-cap { stroke-width: 2.2; opacity: 1; }
  .wsv-cap-beacon { filter: drop-shadow(0 0 6px rgb(var(--pal-ffffff))); }
  .wsv-soundness-pulse { transform-box: fill-box; transform-origin: left center; animation: wsv-soundness-glow 2.8s ease-in-out infinite; }
  .wsv-envelope { display: flex; flex-direction: column; gap: 0.72rem; }
  .wsv-section-title { display: flex; justify-content: space-between; align-items: flex-end; gap: 0.7rem; padding-top: 0.25rem; border-top: 1px solid rgb(var(--pal-223048)); }
  .wsv-section-title strong { display: block; margin-top: 0.25rem; font-size: 0.67rem; color: var(--ink-dim); }
  .wsv-section-title > span { color: var(--ink-faint); font-size: 0.54rem; }
  .wsv-diff-row { display: flex; flex-direction: column; gap: 0.34rem; font-size: 0.63rem; }
  .wsv-diff-meta { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 0.4rem; }
  .wsv-diff-meta > div { display: flex; flex-wrap: wrap; gap: 0.45rem; }
  .wsv-diff-meta strong { color: var(--ink); }
  .wsv-diff-meta > div span { color: var(--ink-faint); }
  .wsv-diff-visual { display: grid; grid-template-columns: minmax(0, 1fr) 58px; align-items: center; gap: 0.6rem; }
  .wsv-diff-visual > strong { text-align: right; font-size: 0.64rem; }
  .wsv-segments { display: grid; grid-template-columns: repeat(40, minmax(1px, 1fr)); gap: 2px; height: 12px; }
  .wsv-segments i { display: block; background: rgb(var(--pal-223048)); transform: scaleY(0.55); transition: transform 180ms ease-out, background-color 180ms ease-out, opacity 180ms ease-out; }
  .wsv-segments i.active { transform: scaleY(1); background: rgb(var(--pal-f59e0b) / 0.82); box-shadow: 0 0 5px rgb(var(--pal-f59e0b) / 0.24); }
  .wsv-segments i.active.ok { background: rgb(var(--pal-3df08a) / 0.86); box-shadow: 0 0 5px rgb(var(--pal-3df08a) / 0.28); }
  .wsv-gate-top { display: grid; grid-template-columns: 140px minmax(0, 1fr); align-items: center; gap: 1rem; padding-block: 0.3rem; }
  .wsv-ring-wrap { display: flex; flex-direction: column; align-items: center; gap: 0.25rem; }
  .wsv-ring-svg { width: 128px; height: 128px; }
  .wsv-ring-status { font-size: 0.56rem; letter-spacing: 0.08em; }
  .wsv-ring-dial { transform-origin: 60px 60px; animation: wsv-ring-rotate 28s linear infinite; }
  .wsv-ring-tick { stroke: rgb(var(--pal-f59e0b) / 0.48); stroke-width: 1; }
  .wsv-ring-track { fill: none; stroke: rgb(var(--pal-223048)); stroke-width: 6; }
  .wsv-ring-arc { fill: none; stroke: rgb(var(--pal-f59e0b)); stroke-width: 6; stroke-linecap: butt; transition: stroke-dashoffset 700ms cubic-bezier(0.22, 1, 0.36, 1); filter: drop-shadow(0 0 4px rgb(var(--pal-f59e0b) / 0.45)); }
  .wsv-ring-arc.complete { stroke: rgb(var(--pal-3df08a)); filter: drop-shadow(0 0 4px rgb(var(--pal-3df08a) / 0.45)); }
  .wsv-ring-core { fill: rgb(var(--pal-f59e0b) / 0.035); stroke: rgb(var(--pal-223048)); }
  .wsv-ring-value { fill: rgb(var(--pal-e8ecf1)); font-family: monospace; font-size: 17px; font-weight: 800; }
  .wsv-ring-label { fill: rgb(var(--pal-94a3b8)); font-family: monospace; font-size: 5.5px; letter-spacing: 0.06em; }
  .wsv-gate-meta { display: flex; flex-direction: column; min-width: 0; font-size: 0.66rem; }
  .wsv-gate-meta > div { display: grid; grid-template-columns: minmax(110px, 0.8fr) minmax(0, 1fr); gap: 0.5rem; padding: 0.58rem 0; border-bottom: 1px solid rgb(var(--pal-223048)); }
  .wsv-gate-meta span { color: var(--ink-faint); }
  .wsv-gate-meta strong { color: var(--ink); overflow-wrap: anywhere; }
  .wsv-matrix-head { display: flex; justify-content: space-between; gap: 0.5rem; color: var(--ink-faint); font-size: 0.56rem; letter-spacing: 0.07em; }
  .wsv-tile-grid { display: grid; grid-template-columns: repeat(14, minmax(0, 1fr)); gap: 5px; padding: 0.75rem; border: 1px solid rgb(var(--pal-223048)); background: rgb(var(--pal-05070c) / 0.8); }
  .wsv-tile { position: relative; aspect-ratio: 1; background: rgb(var(--pal-223048)); overflow: hidden; animation: wsv-tile-breathe 3.8s ease-in-out infinite; }
  .wsv-tile i { position: absolute; inset: 2px; display: block; }
  .wsv-tile.pass i { background: rgb(var(--pal-3df08a) / 0.78); box-shadow: 0 0 7px rgb(var(--pal-3df08a) / 0.32); }
  .wsv-tile.fail i { background: rgb(var(--pal-ef4444) / 0.88); box-shadow: 0 0 7px rgb(var(--pal-ef4444) / 0.4); }
  .wsv-matrix-legend { display: flex; gap: 1rem; color: var(--ink-faint); font-size: 0.56rem; }
  .wsv-matrix-legend span { display: inline-flex; align-items: center; gap: 0.35rem; }
  .wsv-matrix-legend i { width: 7px; height: 7px; }
  .wsv-matrix-legend i.pass { background: rgb(var(--pal-3df08a)); }
  .wsv-matrix-legend i.fail { background: rgb(var(--pal-ef4444)); }
  .wsv-empty { position: relative; overflow: hidden; min-height: 92px; display: grid; place-items: center; border: 1px dashed rgb(var(--pal-223048)); color: var(--ink-dim); font-size: 0.7rem; text-align: center; }
  .wsv-empty p { position: relative; max-width: 45ch; line-height: 1.6; }
  .wsv-empty-scanner { position: absolute; inset: 0; background: linear-gradient(90deg, transparent, rgb(var(--pal-f59e0b) / 0.06), transparent); animation: wsv-empty-scan 3s ease-in-out infinite; }
  .motion-paused *, .motion-paused *::before, .motion-paused *::after { animation-play-state: paused !important; }
  .wsv-quantum-beam { stroke: rgb(var(--pal-3df08a) / 0.88); stroke-width: 2; stroke-dasharray: 12 6; animation: wsv-ray-sweep 2.6s linear infinite; filter: drop-shadow(0 0 6px rgb(var(--pal-3df08a) / 0.75)); }
  .wsv-threshold-label.safe.glow { font-weight: 800; filter: drop-shadow(0 0 6px rgb(var(--pal-3df08a) / 0.75)); }
  @keyframes wsv-ray-sweep { to { stroke-dashoffset: -36; } }
  @keyframes wsv-ring-rotate { to { transform: rotate(360deg); } }
  @keyframes wsv-tile-breathe { 0%, 100% { opacity: 0.58; } 50% { opacity: 1; } }
  @keyframes wsv-material-drift { 0%, 100% { transform: translate(-4%, 0) scale(0.95); opacity: 0.55; } 50% { transform: translate(4%, 8%) scale(1.08); opacity: 1; } }
  @keyframes wsv-sheen-pass { 0%, 100% { opacity: 0; transform: translateX(-35%); } 45%, 55% { opacity: 1; } 50% { transform: translateX(35%); } }
  @keyframes wsv-soundness-glow { 0%, 100% { opacity: 0.82; } 50% { opacity: 1; } }
  @keyframes wsv-empty-scan { from { transform: translateX(-100%); } to { transform: translateX(100%); } }
  @media (max-width: 1120px) { .wsv-grid { grid-template-columns: 1fr; } .wsv-assurance-card { min-height: auto; } }
  @media (max-width: 680px) { .wsv-card { padding: 1rem; } .wsv-gate-top { grid-template-columns: 1fr; } .wsv-tile-grid { grid-template-columns: repeat(8, minmax(0, 1fr)); } .wsv-segments { grid-template-columns: repeat(40, minmax(1px, 1fr)); gap: 1px; height: 14px; } .wsv-rail, .wsv-section-title { flex-direction: column; align-items: flex-start; } .wsv-motion { min-height: 44px; } .wsv-heading p { font-size: 0.875rem; } }
  @media (prefers-reduced-motion: reduce) { .wsv-grid *, .wsv-grid *::before, .wsv-grid *::after { animation: none !important; transition-duration: 0.01ms !important; } .wsv-card:hover { transform: none; } }
</style>
