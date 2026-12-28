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

  // Subtle vertical quantum-number matrix columns (duplicated vertically for seamless scroll)
  const leftMatrixCols = [
    { stream: "01 10 00 11 01 11 10 00 01 10 11 00", dur: 22, delay: -2 },
    { stream: "F4 A9 2C 7E 0B 61 D3 8F 4A 9C 1E 50", dur: 28, delay: -9 },
    { stream: "00 01 11 10 01 00 10 11 01 10 00 11", dur: 19, delay: -5 },
    { stream: "λ0 q1 n0 Δ2 φ1 λ3 q2 n1 Δ0 φ2 λ1 q0", dur: 31, delay: -14 },
    { stream: "11 00 10 01 11 01 00 10 11 00 01 10", dur: 24, delay: -11 },
    { stream: "8C 3D 1A E7 42 B5 90 6F 2E 71 C8 04", dur: 26, delay: -3 },
    { stream: "01 11 00 10 01 10 11 00 10 01 11 00", dur: 21, delay: -16 },
    { stream: "10 01 11 00 10 11 01 00 11 10 00 01", dur: 29, delay: -7 },
  ];

  const rightMatrixCols = [
    { stream: "10 11 01 00 11 00 10 01 10 11 00 01", dur: 23, delay: -4 },
    { stream: "7A 0F C3 91 5E 2B D8 44 6C 19 A0 83", dur: 27, delay: -12 },
    { stream: "φ0 q2 n0 λ1 Δ0 φ2 q1 n2 λ0 Δ1 φ3 q0", dur: 30, delay: -6 },
    { stream: "01 00 11 10 00 11 01 10 01 00 10 11", dur: 20, delay: -15 },
    { stream: "E1 4B 82 5F 0C A7 39 6D 94 28 F0 16", dur: 25, delay: -8 },
    { stream: "11 10 00 01 10 01 11 00 01 10 11 00", dur: 22, delay: -1 },
    { stream: "00 10 01 11 01 00 11 10 00 01 10 11", dur: 28, delay: -13 },
    { stream: "9F 24 6A B1 0E 73 C5 38 D2 51 87 40", dur: 24, delay: -10 },
  ];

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
      <div class="qtw-matrix proof" aria-hidden="true">
        {#each leftMatrixCols as col}
          <div
            class="qtw-matrix-col mono"
            style={`animation-duration: ${col.dur}s; animation-delay: ${col.delay}s;`}
          >
            <span>{col.stream}</span>
            <span>{col.stream}</span>
          </div>
        {/each}
      </div>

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
      <div class="qtw-matrix amber" aria-hidden="true">
        {#each rightMatrixCols as col}
          <div
            class="qtw-matrix-col mono"
            style={`animation-duration: ${col.dur}s; animation-delay: ${col.delay}s;`}
          >
            <span>{col.stream}</span>
            <span>{col.stream}</span>
          </div>
        {/each}
      </div>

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
      rgb(var(--pal-4aeff7) / 0.45) 50%,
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

  /* Light, subtle drifting quantum-number matrix backdrop */
  .qtw-matrix {
    position: absolute;
    inset: 0;
    display: grid;
    grid-template-columns: repeat(8, minmax(0, 1fr));
    gap: 0.35rem;
    padding: 0 0.75rem;
    pointer-events: none;
    overflow: hidden;
    opacity: 0.16;
    -webkit-mask-image: linear-gradient(
      180deg,
      transparent 0%,
      rgb(var(--pal-000000)) 22%,
      rgb(var(--pal-000000)) 78%,
      transparent 100%
    );
    mask-image: linear-gradient(
      180deg,
      transparent 0%,
      rgb(var(--pal-000000)) 22%,
      rgb(var(--pal-000000)) 78%,
      transparent 100%
    );
  }

  .qtw-matrix.proof {
    color: var(--proof, rgb(var(--pal-00e5ff)));
  }

  .qtw-matrix.amber {
    color: var(--amber, rgb(var(--pal-f59e0b)));
  }

  .qtw-matrix-col {
    display: flex;
    flex-direction: column;
    align-items: center;
    font-size: 0.62rem;
    line-height: 1.55;
    letter-spacing: 0.08em;
    text-align: center;
    writing-mode: vertical-rl;
    text-orientation: upright;
    white-space: nowrap;
    will-change: transform;
    animation: qah-qmatrix-drift 22s linear infinite;
  }

  .qtw-matrix-col span {
    padding-bottom: 1.2rem;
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
    text-shadow: 0 0 24px rgb(var(--pal-00e5ff) / 0.28);
  }

  .qtw-hero-num.amber span {
    color: var(--amber);
    text-shadow: 0 0 24px rgb(var(--pal-f59e0b) / 0.28);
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

  @keyframes qah-qmatrix-drift {
    from { transform: translateY(-50%); }
    to { transform: translateY(0%); }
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
