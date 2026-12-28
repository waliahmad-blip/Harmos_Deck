<script lang="ts">
  import { onMount } from "svelte";
  import { gateway } from "../lib/api";
  import { KUN_SPEC_PROVENANCE } from "../lib/kunNumbers";
  import { normalizeClaimStatus, type NormalizedClaimStatus, type NormalizedObligation } from "../lib/claimStatusNormalizer";
  import ProvChip from "./ProvChip.svelte";

  const leg = KUN_SPEC_PROVENANCE.legacyProfileReference;
  const kunRef = KUN_SPEC_PROVENANCE.kun2000Reference;

  let claimState = $state<NormalizedClaimStatus>(normalizeClaimStatus(null));
  let provSource = $state<"live" | "error" | "mock">("mock");
  let errorDetail = $state("");
  let animatedQuantum = $state<number>(leg.quantumAccountingBits);
  let motionPaused = $state(false);

  const scaleTicks = Array.from({ length: 41 }, (_, i) => i);

  const obligationsText = $derived(
    claimState.obligations.length > 0
      ? claimState.obligations.map((o: NormalizedObligation) => o.id + " " + o.status).join(" · ")
      : "NOT REPORTED"
  );

  const activeSpongeLabel = $derived.by(() => {
    const raw = claimState.kun2000.spongeId;
    if (!raw || raw === "HARMOS-W6144-v1") return kunRef.spongeId;
    return raw;
  });

  const classicalBits = $derived(claimState.publishedClassicalBits ?? leg.publishedClassicalBits);
  const classicalLive = $derived(claimState.publishedClassicalBits !== null);
  const classicalLabel = $derived(
    classicalLive
      ? classicalBits.toFixed(1) + "b CLASSICAL"
      : classicalBits.toFixed(1) + "b REF"
  );

  const rulerX = $derived.by(() => {
    const mapX = (bits: number) => 36 + Math.min(1, Math.max(0, bits / 2200)) * 688;
    const legacyQ = mapX(leg.quantumAccountingBits);
    const classical = mapX(claimState.publishedClassicalBits ?? leg.publishedClassicalBits);
    const floor2000 = mapX(2000);
    const kun2000 = mapX(
      claimState.kun2000.available && claimState.kun2000.quantumBits
        ? animatedQuantum
        : kunRef.quantumBits
    );
    // Keep at least 190px horizontal separation so upper labels never collide
    const kunLabelX = Math.max(legacyQ + 210, Math.min(734, kun2000));
    return { legacyQ, classical, floor2000, kun2000, kunLabelX };
  });

  function animateTo(target: number): () => void {
    const reduced =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduced) {
      animatedQuantum = target;
      return () => {};
    }
    const start = performance.now();
    const from = leg.quantumAccountingBits;
    const durationMs = 1100;
    let rafId = 0;
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / durationMs);
      const eased = 1 - Math.pow(1 - t, 3);
      animatedQuantum = Math.round(from + (target - from) * eased);
      if (t < 1) rafId = requestAnimationFrame(tick);
    };
    rafId = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(rafId);
  }

  function toggleMotion(): void {
    motionPaused = !motionPaused;
  }

  onMount(() => {
    let cancel = () => {};
    let alive = true;

    (async () => {
      try {
        const res = await gateway.kun.claimStatus();
        if (!alive) return;
        if (res && (res.ok !== false)) {
          const next = normalizeClaimStatus(res);
          claimState = next;
          provSource = "live";
          if (next.kun2000.available && next.kun2000.quantumBits !== null) {
            cancel = animateTo(next.kun2000.quantumBits);
          }
        } else {
          provSource = "error";
          errorDetail = typeof res?.error === "string" ? res.error : "claim-status unavailable";
        }
      } catch (e) {
        if (!alive) return;
        provSource = "error";
        errorDetail = e instanceof Error ? e.message : "gateway unreachable";
      }
    })();

    return () => {
      alive = false;
      cancel();
    };
  });
</script>

<section
  class="harmos-q-hero hud-panel proof glow-triad edge-hl"
  class:motion-paused={motionPaused}
  aria-label="Quantum accounting scale"
>
  <span class="eh-t" aria-hidden="true"></span>
  <span class="eh-b" aria-hidden="true"></span>
  <div class="qah-ambient" aria-hidden="true"></div>

  <div class="harmos-q-meta-row">
    <span class="harmos-q-pill mono">
      <ProvChip source={provSource} title={errorDetail || "GET /v1/kun/claim-status"} />
      <span>LIVE CONTRACT · GET /v1/kun/claim-status</span>
    </span>
    <div class="qah-right-meta mono">
      <span class="badge badge-proof">IN DEVELOPMENT</span>
      <span class="badge badge-amber">claimable: {String(claimState.kun2000.claimable)}</span>
      <span class="badge badge-amber">verifier_built: {String(claimState.kun2000.verifierBuilt)}</span>
      <span class="badge badge-intel">prototype: {String(claimState.kun2000.prototypeVerifier)}</span>
      <span class="badge badge-amber">benchmarks: {String(claimState.kun2000.benchmarksExist)}</span>
      <button type="button" class="qah-motion mono" onclick={toggleMotion} aria-pressed={motionPaused}>
        {motionPaused ? "RESUME MOTION" : "PAUSE MOTION"}
      </button>
    </div>
  </div>

  <div class="qah-ruler-box">
    <div class="qah-ruler-rail mono">
      <span>CALIBRATED CRYPTOGRAPHIC ACCOUNTING RULER (0 - 2200 BITS)</span>
      <span>IN DEVELOPMENT · CLAIMABLE: FALSE · {kunRef.spongeId} ({kunRef.laneCoverage} LANES)</span>
    </div>
    <svg viewBox="0 0 760 108" class="qah-ruler-svg" role="img" aria-labelledby="qah-ruler-title qah-ruler-desc">
      <title id="qah-ruler-title">Calibrated bit-security accounting scale</title>
      <desc id="qah-ruler-desc">Linear scale comparing {leg.quantumAccountingBits}-bit legacy conditional accounting and {classicalLabel} security with the non-claimable KUN-2000 development ledger.</desc>

      <line x1="36" y1="56" x2="724" y2="56" class="qah-axis" />
      {#each scaleTicks as tick}
        {@const x = 36 + (tick / 40) * 688}
        <line x1={x} y1={tick % 4 === 0 ? 44 : 50} x2={x} y2="56" class="qah-tick" class:major={tick % 4 === 0} />
      {/each}

      <defs>
        <linearGradient id="qah-ray-intel" x1="0" y1="1" x2="0" y2="0">
          <stop offset="0" stop-color="rgb(var(--pal-3df08a))" stop-opacity="0.45" />
          <stop offset="1" stop-color="rgb(var(--pal-3df08a))" stop-opacity="0" />
        </linearGradient>
        <linearGradient id="qah-ray-proof" x1="0" y1="1" x2="0" y2="0">
          <stop offset="0" stop-color="rgb(var(--pal-00e5ff))" stop-opacity="0.42" />
          <stop offset="1" stop-color="rgb(var(--pal-00e5ff))" stop-opacity="0" />
        </linearGradient>
        <filter id="qah-arc-glow" x="-15%" y="-80%" width="130%" height="260%">
          <feGaussianBlur stdDeviation="2.4" result="blur" />
          <feMerge><feMergeNode in="blur" /><feMergeNode in="SourceGraphic" /></feMerge>
        </filter>
      </defs>

      <!-- Vertical holographic quantum rays -->
      <polygon points="{rulerX.legacyQ - 12},56 {rulerX.legacyQ + 12},56 {rulerX.legacyQ + 3},12 {rulerX.legacyQ - 3},12" fill="url(#qah-ray-proof)" class="qah-quantum-ray" />
      <polygon points="{rulerX.classical - 16},56 {rulerX.classical + 16},56 {rulerX.classical + 4},10 {rulerX.classical - 4},10" fill="url(#qah-ray-intel)" class="qah-quantum-ray delayed" />

      <rect x={rulerX.legacyQ} y="53" width={Math.max(0, rulerX.kun2000 - rulerX.legacyQ)} height="6" rx="3" class="qah-span" />
      <!-- Holographic lightning plasma conduit across the security span -->
      <path
        d={`M ${rulerX.legacyQ} 56 L ${rulerX.legacyQ + 42} 51 L ${rulerX.legacyQ + 82} 60 L ${rulerX.classical - 26} 52 L ${rulerX.classical} 56 L ${rulerX.classical + 52} 50 L ${rulerX.classical + 104} 61 L ${rulerX.kun2000 - 38} 52 L ${rulerX.kun2000} 56`}
        class="qah-lightning-arc"
        filter="url(#qah-arc-glow)"
      />
      <rect x={rulerX.legacyQ} y="53" width="64" height="6" rx="3" class="qah-caliper-glint" />

      <!-- Conditional marker (upper-left lane) -->
      <line x1={rulerX.legacyQ} y1="24" x2={rulerX.legacyQ} y2="76" class="qah-mark proof" />
      <circle cx={rulerX.legacyQ} cy="56" r="4" class="qah-bit-node proof" />
      <text x={rulerX.legacyQ} y="17" text-anchor="middle" class="qah-label proof">{leg.quantumAccountingBits}b CONDITIONAL</text>

      <!-- Payload-driven Classical marker (lower-middle lane) -->
      <line x1={rulerX.classical} y1="30" x2={rulerX.classical} y2="82" class="qah-mark intel" />
      <circle cx={rulerX.classical} cy="56" r="5" class="qah-bit-node intel" />
      <text x={rulerX.classical} y="96" text-anchor="middle" class="qah-label intel glow-intel">{classicalLabel}</text>

      <!-- Floor 2000 marker (lower-right lane only so it never crosses upper 2004b cursor) -->
      <line x1={rulerX.floor2000} y1="56" x2={rulerX.floor2000} y2="84" class="qah-mark mute" />
      <text x={rulerX.floor2000 - 6} y="96" text-anchor="end" class="qah-label mute">FLOOR 2000b</text>

      <!-- KUN-2000 cursor & upper-right readout -->
      <g transform={"translate(" + rulerX.kun2000 + " 56)"}>
        <polygon points="0,-18 7,-7 -7,-7" class="qah-cursor" />
        <circle r="4" class="qah-cursor-dot" />
      </g>
      <text x={rulerX.kunLabelX} y="17" text-anchor="end" class="qah-label amber">
        {claimState.kun2000.available ? animatedQuantum + "b IN DEVELOPMENT (CLAIMABLE: FALSE)" : "2004b REF · LIVE API STANDBY"}
      </text>
    </svg>
  </div>

  <div class="harmos-q-grid">
    <div class="harmos-q-card">
      <div class="harmos-q-kicker mono">LEGACY PROFILE · {leg.id} ({leg.digestId} · {leg.cone})</div>
      <div class="harmos-q-sub">{leg.quantumAccountingDisplay}</div>
      <div class="harmos-q-num font-display">{leg.quantumAccountingBits} <span>quantum bits (conditional)</span></div>
      <div class="harmos-q-line mono">
        {#if claimState.mode === "live"}
          published classical figure {claimState.publishedClassicalBits !== null ? claimState.publishedClassicalBits.toFixed(1) : "NOT REPORTED"} bits · ledger prox {claimState.ledger.prox ?? "NOT REPORTED"} · fs {claimState.ledger.fs ?? "NOT REPORTED"} · commit {claimState.ledger.commit ?? "NOT REPORTED"} (binding: {claimState.ledger.bindingTerm || "NOT REPORTED"})
        {:else}
          Live claim-status unavailable ({errorDetail || "gateway offline"})
        {/if}
      </div>
      <div class="harmos-q-line mono">
        512-bit quantum claim <strong class="text-amber">{claimState.claim512Status}</strong> · obligations {obligationsText}
      </div>
      <i class="qah-scanline"></i>
    </div>

    <div class="harmos-q-card harmos-q-card-dev">
      <div class="harmos-q-kicker mono">{claimState.kun2000.profileId || kunRef.profileId} · {kunRef.digestStatus.toUpperCase()}</div>
      {#if claimState.kun2000.available}
        <div class="harmos-q-sub">
          floor {claimState.kun2000.floorQuantumBits} quantum bits - ledger {claimState.kun2000.quantumBits} (arithmetic, IN DEVELOPMENT, claimable: false, not a claim)
        </div>
        <div class="harmos-q-num harmos-q-num-dev font-display">{animatedQuantum} <span>quantum bits (IN DEVELOPMENT · claimable: false)</span></div>
        <div class="harmos-q-line mono">
          classical {claimState.kun2000.classicalBits} · degree {claimState.kun2000.degree} · {activeSpongeLabel} · {kunRef.laneCoverage} lanes · {claimState.kun2000.capacityBits ?? kunRef.capacityBits} cap · {claimState.kun2000.squeezes ?? kunRef.squeezes} squeezes ({kunRef.outputBits}b) · rounds {kunRef.rounds} · q {claimState.kun2000.q} · n0 {claimState.kun2000.n0}
        </div>
      {:else}
        <div class="harmos-q-sub">KUN-2000 block UNAVAILABLE from live API</div>
        <div class="harmos-q-num harmos-q-num-dev font-display">UNAVAILABLE</div>
        <div class="harmos-q-line mono">No fabricated payload rendered. Connect gateway to inspect live /v1/kun/claim-status.</div>
      {/if}
      <i class="qah-scanline amber"></i>
    </div>
  </div>
</section>

<style>
  .harmos-q-hero { position: relative; overflow: hidden; overflow: clip; padding: 1.15rem 1.3rem; font-variant-numeric: tabular-nums; display: flex; flex-direction: column; gap: 0.9rem; background-image: repeating-linear-gradient(0deg, transparent 0 3px, rgb(var(--pal-94a3b8) / 0.012) 3px 4px); isolation: isolate; }
  .harmos-q-hero > :not(.qah-ambient) { position: relative; z-index: 1; }
  .qah-ambient { position: absolute; inset: -35% -10% auto; height: 45%; pointer-events: none; background: radial-gradient(ellipse, rgb(var(--pal-f59e0b) / 0.065), transparent 68%); animation: qah-ambient-breathe 7.2s ease-in-out infinite; }
  .harmos-q-meta-row { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 0.6rem; }
  .qah-right-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 0.4rem; }
  .qah-motion { min-height: 30px; padding: 0.32rem 0.56rem; color: var(--ink-dim); background: rgb(var(--pal-05070c) / 0.72); border: 1px solid rgb(var(--pal-223048)); border-radius: 5px; cursor: pointer; font-size: 0.58rem; letter-spacing: 0.07em; }
  .qah-motion:hover { color: var(--ink); border-color: rgb(var(--pal-4aeff7) / 0.6); }
  .harmos-q-pill { display: inline-flex; align-items: center; gap: 0.5rem; font-size: 0.7rem; letter-spacing: 0.08em; color: var(--proof); }
  .qah-ruler-box { border: 1px solid rgb(var(--pal-223048)); border-radius: 6px; background: rgb(var(--pal-05070c) / 0.82); overflow: hidden; }
  .qah-ruler-rail { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 0.4rem; padding: 0.44rem 0.7rem; border-bottom: 1px solid rgb(var(--pal-223048)); font-size: 0.56rem; letter-spacing: 0.08em; color: var(--ink-faint); }
  .qah-ruler-svg { width: 100%; height: auto; display: block; }
  .qah-axis { stroke: rgb(var(--pal-3a4a62)); stroke-width: 1.2; }
  .qah-tick { stroke: rgb(var(--pal-94a3b8) / 0.3); stroke-width: 1; }
  .qah-tick.major { stroke: rgb(var(--pal-4aeff7) / 0.55); }
  .qah-span { fill: rgb(var(--pal-f59e0b) / 0.32); }
  .qah-caliper-glint { fill: rgb(var(--pal-4aeff7) / 0.6); animation: qah-caliper-drift 4.4s ease-in-out infinite; }
  .qah-mark { stroke-width: 1.2; stroke-dasharray: 3 3; }
  .qah-mark.proof { stroke: rgb(var(--pal-00e5ff)); }
  .qah-mark.intel { stroke: rgb(var(--pal-3df08a)); }
  .qah-mark.mute { stroke: rgb(var(--pal-94a3b8) / 0.65); }
  .qah-label { font-family: monospace; font-size: 7.5px; font-weight: 700; letter-spacing: 0.06em; }
  .qah-label.proof { fill: rgb(var(--pal-4aeff7)); }
  .qah-label.intel { fill: rgb(var(--pal-3df08a)); }
  .qah-label.amber { fill: rgb(var(--pal-f59e0b)); }
  .qah-label.mute { fill: rgb(var(--pal-94a3b8)); }
  .qah-cursor { fill: rgb(var(--pal-f59e0b)); }
  .qah-cursor-dot { fill: rgb(var(--pal-ffffff)); stroke: rgb(var(--pal-f59e0b)); stroke-width: 1.6; }
  .harmos-q-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); border: 1px solid rgb(var(--pal-223048)); border-radius: 6px; overflow: hidden; }
  .harmos-q-card { position: relative; padding: 0.95rem 1.05rem; border-right: 1px solid rgb(var(--pal-223048)); background: rgb(var(--pal-05070c) / 0.55); min-width: 0; }
  .harmos-q-card:last-child { border-right: 0; }
  .harmos-q-card-dev { background: rgb(var(--pal-f59e0b) / 0.035); }
  .harmos-q-kicker { font-size: 0.68rem; font-weight: 700; letter-spacing: 0.1em; color: var(--ink); overflow-wrap: anywhere; }
  .harmos-q-sub { font-size: 0.74rem; color: var(--proof); margin-top: 0.24rem; line-height: 1.45; }
  .harmos-q-num { margin-top: 0.42rem; font-size: clamp(1.45rem, 2.5vw, 2.15rem); font-weight: 800; line-height: 1.12; color: var(--proof); display: flex; flex-wrap: wrap; align-items: baseline; gap: 0.4rem; }
  .harmos-q-num-dev { color: var(--amber); }
  .harmos-q-num span { font-family: var(--font-mono); font-size: 0.7rem; font-weight: 600; opacity: 0.88; }
  .harmos-q-line { margin-top: 0.45rem; font-size: 0.7rem; line-height: 1.52; color: var(--ink-dim); overflow-wrap: anywhere; }
  .qah-scanline { position: absolute; left: 1rem; right: 1rem; bottom: 0; height: 1.5px; background: rgb(var(--pal-00e5ff) / 0.55); transform-origin: left; animation: qah-tick-scan 5.2s ease-in-out infinite; }
  .qah-scanline.amber { background: rgb(var(--pal-f59e0b) / 0.65); animation-delay: -2.6s; }
  .motion-paused *, .motion-paused *::before, .motion-paused *::after { animation-play-state: paused !important; }
  .qah-quantum-ray { transform-box: fill-box; transform-origin: bottom center; animation: qah-quantum-ray 2.8s ease-in-out infinite; pointer-events: none; }
  .qah-quantum-ray.delayed { animation-delay: -1.4s; }
  .qah-lightning-arc { fill: none; stroke: rgb(var(--pal-4aeff7)); stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; stroke-dasharray: 22 10; animation: qah-lightning-arc 1.8s linear infinite; pointer-events: none; }
  .qah-bit-node.proof { fill: rgb(var(--pal-00e5ff)); filter: drop-shadow(0 0 6px rgb(var(--pal-00e5ff))); }
  .qah-bit-node.intel { fill: rgb(var(--pal-3df08a)); filter: drop-shadow(0 0 8px rgb(var(--pal-3df08a))); }
  .qah-label.glow-intel { font-size: 8px; filter: drop-shadow(0 0 6px rgb(var(--pal-3df08a) / 0.8)); }
  @keyframes qah-lightning-arc { to { stroke-dashoffset: -64; } }
  @keyframes qah-quantum-ray { 0%, 100% { opacity: 0.32; transform: scaleY(0.86); } 50% { opacity: 0.9; transform: scaleY(1.06); } }
  @keyframes qah-caliper-drift { 0%, 100% { transform: translateX(0px); opacity: 0.35; } 50% { transform: translateX(380px); opacity: 0.85; } }
  @keyframes qah-tick-scan { 0%, 100% { transform: scaleX(0.12); opacity: 0.25; } 50% { transform: scaleX(1); opacity: 0.85; } }
  @keyframes qah-ambient-breathe { 0%, 100% { transform: translateX(-3%) scale(0.95); opacity: 0.5; } 50% { transform: translateX(3%) scale(1.06); opacity: 0.95; } }
  @media (max-width: 960px) {
    .harmos-q-grid { grid-template-columns: 1fr; }
    .harmos-q-card { border-right: 0; border-bottom: 1px solid rgb(var(--pal-223048)); }
    .harmos-q-card:last-child { border-bottom: 0; }
  }
  @media (prefers-reduced-motion: reduce) {
    .harmos-q-hero *, .harmos-q-hero *::before, .harmos-q-hero *::after { animation: none !important; transition-duration: 0.01ms !important; }
  }
</style>
