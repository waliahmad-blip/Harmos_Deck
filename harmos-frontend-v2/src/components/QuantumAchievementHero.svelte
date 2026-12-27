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

  const obligationsText = $derived(
    claimState.obligations.length > 0
      ? claimState.obligations.map((o: NormalizedObligation) => `${o.id} ${o.status}`).join(" · ")
      : "NOT REPORTED"
  );

  const progressPct = $derived(
    claimState.kun2000.available && claimState.kun2000.quantumBits
      ? Math.min(100, Math.round((animatedQuantum / claimState.kun2000.quantumBits) * 100))
      : 26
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

  onMount(() => {
    let cancel = () => {};
    let alive = true;

    (async () => {
      try {
        const res = await gateway.kun.claimStatus();
        if (!alive) return;
        if (res.ok && res.data) {
          const next = normalizeClaimStatus(res.data);
          claimState = next;
          provSource = "live";
          if (next.kun2000.available && next.kun2000.quantumBits !== null) {
            cancel = animateTo(next.kun2000.quantumBits);
          }
        } else {
          provSource = "error";
          errorDetail = typeof res.error === "string" ? res.error : "claim-status unavailable";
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

<section class="harmos-q-hero hud-panel proof glow-triad edge-hl" aria-label="Quantum accounting progression">
  <span class="eh-t" aria-hidden="true"></span>
  <span class="eh-b" aria-hidden="true"></span>

  <div class="harmos-q-meta-row">
    <span class="harmos-q-pill mono">
      <ProvChip source={provSource} title={errorDetail || "GET /v1/kun/claim-status"} />
      <span>LIVE CONTRACT · GET /v1/kun/claim-status</span>
    </span>
    <span class="badge badge-amber mono">
      claimable: {String(claimState.kun2000.claimable)} · {kunRef.digestStatus} · verifier_built: {String(claimState.kun2000.verifierBuilt)} · prototype_verifier: {String(claimState.kun2000.prototypeVerifier)} · benchmarks_exist: {String(claimState.kun2000.benchmarksExist)}
    </span>
  </div>

  <div class="harmos-q-grid">
    <div class="harmos-q-card glass">
      <div class="harmos-q-kicker mono">LEGACY PROFILE · {leg.id}</div>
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
    </div>

    <div class="harmos-q-bridge" aria-hidden="true">
      <div class="harmos-q-delta font-display">
        {claimState.kun2000.available && claimState.kun2000.quantumBits !== null ? `${leg.quantumAccountingBits} -> ${animatedQuantum}` : "UNAVAILABLE"}
      </div>
      <span class="harmos-q-track">
        <i class="harmos-q-fill" style={`width: ${progressPct}%`}></i>
        <i class="harmos-q-runner"></i>
      </span>
      <span class="harmos-q-scale mono">QUANTUM FLOOR TARGET: 2000b</span>
    </div>

    <div class="harmos-q-card harmos-q-card-dev glass">
      <div class="harmos-q-kicker mono">{claimState.kun2000.profileId || kunRef.profileId} · {claimState.kun2000.status} · {kunRef.digestStatus.toUpperCase()}</div>
      {#if claimState.kun2000.available}
        <div class="harmos-q-sub">
          floor {claimState.kun2000.floorQuantumBits} quantum bits - ledger {claimState.kun2000.quantumBits} (arithmetic, IN DEVELOPMENT, {kunRef.digestStatus}, not a claim)
        </div>
        <div class="harmos-q-num harmos-q-num-dev font-display">{animatedQuantum} <span>quantum bits (IN DEVELOPMENT · {kunRef.digestStatus})</span></div>
        <div class="harmos-q-line mono">
          classical {claimState.kun2000.classicalBits} · degree {claimState.kun2000.degree} · {claimState.kun2000.spongeId} · {claimState.kun2000.lanes} lanes · {claimState.kun2000.capacityBits} cap · {claimState.kun2000.squeezes} squeezes · {claimState.kun2000.outputBytes} B · q {claimState.kun2000.q} · n0 {claimState.kun2000.n0}
        </div>
      {:else}
        <div class="harmos-q-sub">KUN-2000 block UNAVAILABLE from live API</div>
        <div class="harmos-q-num harmos-q-num-dev font-display">UNAVAILABLE</div>
        <div class="harmos-q-line mono">No fabricated payload rendered. Connect gateway to inspect live /v1/kun/claim-status.</div>
      {/if}
    </div>
  </div>
</section>

<style>
  .harmos-q-hero {
    padding: 1.1rem 1.25rem;
    font-variant-numeric: tabular-nums;
    animation: hud-in 420ms cubic-bezier(0.22, 1, 0.36, 1) both;
  }
  .harmos-q-meta-row {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 0.6rem;
    margin-bottom: 0.85rem;
  }
  .harmos-q-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.5rem;
    font-size: 0.7rem;
    letter-spacing: 0.08em;
    color: var(--proof);
  }
  .harmos-q-grid {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 168px minmax(0, 1.25fr);
    gap: 1rem;
    align-items: center;
  }
  .harmos-q-card {
    padding: 0.95rem 1.05rem;
    border-radius: 8px;
    border: 1px solid rgb(var(--pal-4aeff7) / 0.22);
    transition: border-color 220ms ease, transform 220ms ease;
  }
  .harmos-q-card:hover {
    border-color: rgb(var(--pal-4aeff7) / 0.5);
    transform: translateY(-2px);
  }
  .harmos-q-card-dev {
    border-style: dashed;
    border-color: rgb(var(--pal-f59e0b) / 0.55);
  }
  .harmos-q-kicker {
    font-size: 0.72rem;
    font-weight: 700;
    letter-spacing: 0.12em;
    color: var(--ink);
  }
  .harmos-q-sub {
    font-size: 0.76rem;
    color: var(--proof);
    margin-top: 0.22rem;
  }
  .harmos-q-num {
    margin-top: 0.45rem;
    font-size: clamp(1.6rem, 3vw, 2.5rem);
    font-weight: 800;
    line-height: 1.05;
    color: var(--proof);
    text-shadow: 0 0 22px rgb(var(--pal-4aeff7) / 0.35);
  }
  .harmos-q-num-dev {
    color: var(--amber);
    text-shadow: 0 0 22px rgb(var(--pal-f59e0b) / 0.35);
  }
  .harmos-q-num span {
    font-family: var(--font-mono);
    font-size: 0.76rem;
    font-weight: 600;
    opacity: 0.85;
  }
  .harmos-q-bridge {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 0.4rem;
  }
  .harmos-q-delta {
    font-size: 0.9rem;
    font-weight: 800;
    letter-spacing: 0.08em;
    color: var(--proof);
  }
  .harmos-q-track {
    position: relative;
    display: block;
    width: 100%;
    height: 7px;
    border-radius: 999px;
    background: rgb(var(--pal-223048) / 0.9);
    overflow: hidden;
  }
  .harmos-q-fill {
    position: absolute;
    inset: 0 auto 0 0;
    background: linear-gradient(90deg, var(--proof), var(--amber));
    transition: width 600ms cubic-bezier(0.22, 1, 0.36, 1);
  }
  .harmos-q-runner {
    position: absolute;
    inset: 0;
    background: linear-gradient(90deg, transparent, rgb(var(--pal-ffffff, 255 255 255) / 0.45), transparent);
    animation: shimmer-x 2.2s linear infinite;
  }
  .harmos-q-scale {
    font-size: 0.6rem;
    letter-spacing: 0.1em;
    color: var(--ink-faint);
    text-align: center;
  }
  .harmos-q-line {
    margin-top: 0.42rem;
    font-size: 0.72rem;
    color: var(--ink-dim);
    overflow-wrap: anywhere;
  }
  @media (max-width: 1020px) {
    .harmos-q-grid { grid-template-columns: 1fr; }
  }
  @media (prefers-reduced-motion: reduce) {
    .harmos-q-hero, .harmos-q-runner { animation: none !important; }
  }
</style>
