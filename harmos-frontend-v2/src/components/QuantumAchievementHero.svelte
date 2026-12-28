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

  // Subtle deterministic particle coordinates for each side's dark optical stage
  const leftDots = Array.from({ length: 18 }, (_, i) => ({
    x: 24 + ((i * 53) % 340),
    y: 16 + ((i * 37) % 132),
    r: (i % 3 === 0 ? 1.8 : 1.1),
    delay: (i % 6) * -0.7,
  }));

  const rightDots = Array.from({ length: 18 }, (_, i) => ({
    x: 24 + ((i * 61) % 340),
    y: 16 + ((i * 41) % 132),
    r: (i % 3 === 0 ? 1.8 : 1.1),
    delay: (i % 6) * -0.65,
  }));

  const rayAngles = [-42, -28, -14, 0, 14, 28, 42];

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

  const classicalDisplay = $derived(
    claimState.mode === "live" && claimState.publishedClassicalBits !== null
      ? claimState.publishedClassicalBits.toFixed(1)
      : "STANDBY"
  );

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
        if (res && res.ok !== false) {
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
  class="qtw-shell hud-panel proof glow-triad edge-hl"
  class:motion-paused={motionPaused}
  aria-label="Particle-field split telemetry wall"
>
  <span class="eh-t" aria-hidden="true"></span>
  <span class="eh-b" aria-hidden="true"></span>

  <header class="qtw-head">
    <span class="qtw-pill mono">
      <ProvChip source={provSource} title={errorDetail || "GET /v1/kun/claim-status"} />
      <span>LIVE CONTRACT · GET /v1/kun/claim-status</span>
    </span>
    <div class="qtw-badges mono">
      <span class="badge badge-proof">IN DEVELOPMENT</span>
      <span class="badge badge-amber">claimable: {String(claimState.kun2000.claimable)}</span>
      <span class="badge badge-amber">verifier_built: {String(claimState.kun2000.verifierBuilt)}</span>
      <span class="badge badge-amber">benchmarks: {String(claimState.kun2000.benchmarksExist)}</span>
      <button type="button" class="qtw-motion mono" onclick={toggleMotion} aria-pressed={motionPaused}>
        {motionPaused ? "RESUME MOTION" : "PAUSE MOTION"}
      </button>
    </div>
  </header>

  <div class="qtw-wall">
    <!-- LEFT STAGE: LEGACY W2304 -->
    <article class="qtw-stage left">
      <svg viewBox="0 0 380 164" class="qtw-backdrop" aria-hidden="true" preserveAspectRatio="none">
        <defs>
          <radialGradient id="qtw-glow-left" cx="50%" cy="62%" r="60%">
            <stop offset="0" stop-color="rgb(var(--pal-00e5ff))" stop-opacity="0.2" />
            <stop offset="1" stop-color="rgb(var(--pal-00e5ff))" stop-opacity="0" />
          </radialGradient>
        </defs>
        <rect width="380" height="164" fill="url(#qtw-glow-left)" />
        <g class="qtw-rays">
          {#each rayAngles as deg}
            <line
              x1="190"
              y1="158"
              x2={190 + Math.tan((deg * Math.PI) / 180) * 165}
              y2="0"
              class="qtw-ray-line proof"
            />
          {/each}
        </g>
        {#each leftDots as d}
          <circle
            cx={d.x}
            cy={d.y}
            r={d.r}
            class="qtw-dot proof"
            style={"animation-delay: " + d.delay + "s"}
          />
        {/each}
      </svg>
      <div class="qtw-scan proof" aria-hidden="true"></div>

      <div class="qtw-stage-inner">
        <div class="qtw-kicker mono">LEGACY PROFILE · {leg.id} ({leg.digestId} · {leg.cone})</div>
        <div class="qtw-hero-num font-display proof">
          <span>{classicalDisplay}</span>
          <small class="mono">
            {claimState.mode === "live" && claimState.publishedClassicalBits !== null ? "CLASSICAL BITS (LIVE)" : "AWAITING LIVE PAYLOAD"}
          </small>
        </div>
        <div class="qtw-subline mono">
          {leg.quantumAccountingBits} quantum bits (conditional, NOT a claim) · 512-bit claim <strong class="text-amber">{claimState.claim512Status}</strong>
        </div>
      </div>
    </article>

    <div class="qtw-divider" aria-hidden="true"></div>

    <!-- RIGHT STAGE: KUN-2000 IN DEVELOPMENT -->
    <article class="qtw-stage right">
      <svg viewBox="0 0 380 164" class="qtw-backdrop" aria-hidden="true" preserveAspectRatio="none">
        <defs>
          <radialGradient id="qtw-glow-right" cx="50%" cy="62%" r="60%">
            <stop offset="0" stop-color="rgb(var(--pal-f59e0b))" stop-opacity="0.2" />
            <stop offset="1" stop-color="rgb(var(--pal-f59e0b))" stop-opacity="0" />
          </radialGradient>
        </defs>
        <rect width="380" height="164" fill="url(#qtw-glow-right)" />
        <g class="qtw-rays delayed">
          {#each rayAngles as deg}
            <line
              x1="190"
              y1="158"
              x2={190 + Math.tan((deg * Math.PI) / 180) * 165}
              y2="0"
              class="qtw-ray-line amber"
            />
          {/each}
        </g>
        {#each rightDots as d}
          <circle
            cx={d.x}
            cy={d.y}
            r={d.r}
            class="qtw-dot amber"
            style={"animation-delay: " + d.delay + "s"}
          />
        {/each}
      </svg>
      <div class="qtw-scan amber" aria-hidden="true"></div>

      <div class="qtw-stage-inner">
        <div class="qtw-kicker mono">{claimState.kun2000.profileId || kunRef.profileId} · {kunRef.digestStatus.toUpperCase()}</div>
        {#if claimState.kun2000.available}
          <div class="qtw-hero-num font-display amber">
            <span>{animatedQuantum}</span>
            <small class="mono">QUANTUM BITS (IN DEVELOPMENT · claimable: false)</small>
          </div>
          <div class="qtw-subline mono">
            floor {claimState.kun2000.floorQuantumBits} · classical {claimState.kun2000.classicalBits} · {activeSpongeLabel} · {kunRef.laneCoverage} lanes
          </div>
        {:else}
          <div class="qtw-hero-num font-display amber">
            <span>UNAVAILABLE</span>
            <small class="mono">LIVE API STANDBY (NO FABRICATED PAYLOAD)</small>
          </div>
          <div class="qtw-subline mono">
            Connect gateway to inspect live /v1/kun/claim-status parameters.
          </div>
        {/if}
      </div>
    </article>
  </div>

  <footer class="qtw-strip mono">
    {#if claimState.mode === "live"}
      <span>W2304 DIGEST: <strong>{claimState.digestBytes !== null ? claimState.digestBytes + " BYTES" : "NOT REPORTED"}</strong></span>
      <span>PROX: <strong>{claimState.ledger.prox ?? "NOT REPORTED"}</strong></span>
      <span>FS: <strong>{claimState.ledger.fs ?? "NOT REPORTED"}</strong></span>
      <span>COMMIT: <strong>{claimState.ledger.commit ?? "NOT REPORTED"}</strong></span>
      <span>BINDING: <strong>{claimState.ledger.bindingTerm || "NOT REPORTED"}</strong></span>
      <span>OBLIGATIONS: <strong>{obligationsText}</strong></span>
    {:else}
      <span>LIVE TELEMETRY: <strong>{errorDetail || "gateway offline"}</strong></span>
      <span>OBLIGATIONS: <strong>{obligationsText}</strong></span>
    {/if}
  </footer>
</section>

<style>
  .qtw-shell {
    position: relative;
    overflow: hidden;
    overflow: clip;
    padding: 1.05rem 1.2rem;
    display: flex;
    flex-direction: column;
    gap: 0.85rem;
    font-variant-numeric: tabular-nums;
    isolation: isolate;
  }

  .qtw-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 0.6rem;
  }

  .qtw-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.5rem;
    font-size: 0.7rem;
    letter-spacing: 0.08em;
    color: var(--proof);
  }

  .qtw-badges {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.4rem;
  }

  .qtw-motion {
    min-height: 30px;
    padding: 0.3rem 0.56rem;
    color: var(--ink-dim);
    background: rgb(var(--pal-05070c) / 0.72);
    border: 1px solid rgb(var(--pal-223048));
    border-radius: 5px;
    cursor: pointer;
    font-size: 0.58rem;
    letter-spacing: 0.07em;
  }

  .qtw-motion:hover {
    color: var(--ink);
    border-color: rgb(var(--pal-4aeff7) / 0.6);
  }

  .qtw-wall {
    position: relative;
    display: grid;
    grid-template-columns: minmax(0, 1fr) 1px minmax(0, 1fr);
    border: 1px solid rgb(var(--pal-223048));
    border-radius: 8px;
    overflow: hidden;
    background: rgb(var(--pal-020406) / 0.92);
  }

  .qtw-divider {
    background: linear-gradient(
      180deg,
      transparent 0%,
      rgb(var(--pal-4aeff7) / 0.55) 50%,
      transparent 100%
    );
  }

  .qtw-stage {
    position: relative;
    min-height: 172px;
    display: flex;
    align-items: center;
    overflow: hidden;
    padding: 1.35rem 1.4rem;
  }

  .qtw-backdrop {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    pointer-events: none;
  }

  .qtw-rays {
    animation: qah-ray-fan 5.2s ease-in-out infinite;
    transform-origin: 190px 158px;
  }

  .qtw-rays.delayed {
    animation-delay: -2.6s;
  }

  .qtw-ray-line {
    stroke-width: 1;
  }

  .qtw-ray-line.proof {
    stroke: rgb(var(--pal-00e5ff) / 0.24);
  }

  .qtw-ray-line.amber {
    stroke: rgb(var(--pal-f59e0b) / 0.24);
  }

  .qtw-dot {
    animation: qah-node-drift 4.2s ease-in-out infinite;
  }

  .qtw-dot.proof {
    fill: rgb(var(--pal-4aeff7) / 0.72);
  }

  .qtw-dot.amber {
    fill: rgb(var(--pal-f59e0b) / 0.72);
  }

  .qtw-scan {
    position: absolute;
    left: 0;
    right: 0;
    height: 1.5px;
    top: 0;
    pointer-events: none;
    animation: qah-stage-scan 4.6s linear infinite;
  }

  .qtw-scan.proof {
    background: linear-gradient(90deg, transparent, rgb(var(--pal-00e5ff) / 0.75), transparent);
  }

  .qtw-scan.amber {
    background: linear-gradient(90deg, transparent, rgb(var(--pal-f59e0b) / 0.75), transparent);
    animation-delay: -2.3s;
  }

  .qtw-stage-inner {
    position: relative;
    z-index: 1;
    display: flex;
    flex-direction: column;
    gap: 0.45rem;
    min-width: 0;
  }

  .qtw-kicker {
    font-size: 0.66rem;
    font-weight: 700;
    letter-spacing: 0.12em;
    color: var(--ink-dim);
  }

  .qtw-hero-num {
    display: flex;
    flex-direction: column;
    gap: 0.22rem;
    line-height: 1.02;
  }

  .qtw-hero-num span {
    font-size: clamp(2.15rem, 4.2vw, 3.35rem);
    font-weight: 800;
    letter-spacing: 0.04em;
  }

  .qtw-hero-num.proof span {
    color: var(--proof);
    text-shadow: 0 0 26px rgb(var(--pal-00e5ff) / 0.35);
  }

  .qtw-hero-num.amber span {
    color: var(--amber);
    text-shadow: 0 0 26px rgb(var(--pal-f59e0b) / 0.35);
  }

  .qtw-hero-num small {
    font-size: 0.66rem;
    font-weight: 700;
    letter-spacing: 0.1em;
    color: var(--ink);
    opacity: 0.85;
  }

  .qtw-subline {
    font-size: 0.68rem;
    line-height: 1.48;
    color: var(--ink-dim);
    overflow-wrap: anywhere;
  }

  .qtw-strip {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 0.6rem 1.1rem;
    padding: 0.55rem 0.85rem;
    border: 1px solid rgb(var(--pal-223048));
    border-radius: 6px;
    background: rgb(var(--pal-05070c) / 0.72);
    font-size: 0.64rem;
    letter-spacing: 0.06em;
    color: var(--ink-dim);
  }

  .qtw-strip strong {
    color: var(--ink);
  }

  .motion-paused *,
  .motion-paused *::before,
  .motion-paused *::after {
    animation-play-state: paused !important;
  }

  @keyframes qah-ray-fan {
    0%, 100% { opacity: 0.5; transform: scaleY(0.95); }
    50% { opacity: 1; transform: scaleY(1.04); }
  }

  @keyframes qah-stage-scan {
    0% { transform: translateY(0); opacity: 0; }
    10% { opacity: 0.8; }
    90% { opacity: 0.8; }
    100% { transform: translateY(172px); opacity: 0; }
  }

  @keyframes qah-node-drift {
    0%, 100% { opacity: 0.25; }
    50% { opacity: 0.95; }
  }

  @media (max-width: 900px) {
    .qtw-wall {
      grid-template-columns: 1fr;
    }
    .qtw-divider {
      height: 1px;
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .qtw-shell *,
    .qtw-shell *::before,
    .qtw-shell *::after {
      animation: none !important;
      transition-duration: 0.01ms !important;
    }
  }
</style>
