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
    const durationMs = 1050;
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
          errorDetail = res.error ?? "claim-status unavailable";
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

<section class="harmos-q-hero" aria-label="Quantum accounting progression">
  <div class="harmos-q-meta-row">
    <span class="harmos-q-pill">
      <ProvChip source={provSource} title={errorDetail || "GET /v1/kun/claim-status"} />
      <span>GET /v1/kun/claim-status</span>
    </span>
    <span class="harmos-q-pill harmos-q-pill-warn">
      claimable: {String(claimState.kun2000.claimable)} · verifier_built: {String(claimState.kun2000.verifierBuilt)} · prototype_verifier: {String(claimState.kun2000.prototypeVerifier)} · benchmarks_exist: {String(claimState.kun2000.benchmarksExist)}
    </span>
  </div>

  <div class="harmos-q-grid">
    <div class="harmos-q-card">
      <div class="harmos-q-kicker">LEGACY PROFILE ({leg.id})</div>
      <div class="harmos-q-sub">{leg.quantumAccountingDisplay}</div>
      <div class="harmos-q-num">{leg.quantumAccountingBits} <span>quantum bits (conditional)</span></div>
      <div class="harmos-q-line">
        {#if claimState.mode === "live"}
          published classical figure {claimState.publishedClassicalBits !== null ? claimState.publishedClassicalBits.toFixed(1) : "NOT REPORTED"} bits · ledger prox {claimState.ledger.prox ?? "NOT REPORTED"} · fs {claimState.ledger.fs ?? "NOT REPORTED"} · commit {claimState.ledger.commit ?? "NOT REPORTED"} (binding: {claimState.ledger.bindingTerm || "NOT REPORTED"})
        {:else}
          Live claim-status unavailable ({errorDetail || "gateway offline"})
        {/if}
      </div>
      <div class="harmos-q-line">
        512-bit quantum claim {claimState.claim512Status} · obligations {obligationsText}
      </div>
    </div>

    <div class="harmos-q-bridge" aria-hidden="true">
      <span class="harmos-q-delta">
        {claimState.kun2000.available && claimState.kun2000.quantumBits !== null ? `${leg.quantumAccountingBits} -> ${animatedQuantum}` : "UNAVAILABLE"}
      </span>
      <span class="harmos-q-track"><i class="harmos-q-runner"></i></span>
    </div>

    <div class="harmos-q-card harmos-q-card-dev">
      <div class="harmos-q-kicker">{claimState.kun2000.profileId || kunRef.profileId} ({claimState.kun2000.status})</div>
      {#if claimState.kun2000.available}
        <div class="harmos-q-sub">
          floor {claimState.kun2000.floorQuantumBits} quantum bits - ledger {claimState.kun2000.quantumBits} (arithmetic, IN DEVELOPMENT, not a claim)
        </div>
        <div class="harmos-q-num harmos-q-num-dev">{animatedQuantum} <span>quantum bits (IN DEVELOPMENT)</span></div>
        <div class="harmos-q-line">
          classical {claimState.kun2000.classicalBits} · degree {claimState.kun2000.degree} · {claimState.kun2000.spongeId} · {claimState.kun2000.lanes} lanes · {claimState.kun2000.capacityBits} cap · {claimState.kun2000.squeezes} squeezes · {claimState.kun2000.outputBytes} B · q {claimState.kun2000.q} · n0 {claimState.kun2000.n0}
        </div>
      {:else}
        <div class="harmos-q-sub">KUN-2000 block UNAVAILABLE from live API</div>
        <div class="harmos-q-num harmos-q-num-dev">UNAVAILABLE</div>
        <div class="harmos-q-line">No fabricated payload rendered. Connect gateway to inspect live /v1/kun/claim-status.</div>
      {/if}
    </div>
  </div>
</section>

<style>
  .harmos-q-hero {
    position: relative;
    margin: 0.75rem auto;
    max-width: 1380px;
    padding: 0.9rem 1.1rem;
    border-radius: 10px;
    border: 1px solid rgb(var(--pal-4aeff7) / 0.35);
    background: var(--bg-card, rgb(var(--pal-0d1520)));
    box-shadow: 0 0 24px rgb(var(--pal-4aeff7) / 0.12);
    overflow: hidden;
    font-variant-numeric: tabular-nums;
  }
  .harmos-q-meta-row {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 0.5rem;
    margin-bottom: 0.65rem;
  }
  .harmos-q-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
    font-size: 0.72rem;
    padding: 0.2rem 0.55rem;
    border-radius: 999px;
    border: 1px solid rgb(var(--pal-4aeff7) / 0.35);
    color: var(--acc-soft, var(--acc, currentColor));
    background: rgb(var(--pal-4aeff7) / 0.08);
  }
  .harmos-q-pill-warn {
    border-color: rgb(var(--pal-f59e0b) / 0.55);
    color: var(--warn, currentColor);
    background: rgb(var(--pal-f59e0b) / 0.12);
  }
  .harmos-q-grid {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto minmax(0, 1.25fr);
    gap: 0.9rem;
    align-items: center;
  }
  .harmos-q-card {
    padding: 0.75rem 0.9rem;
    border-radius: 8px;
    border: 1px solid rgb(var(--pal-ffffff, 255 255 255) / 0.12);
    background: rgb(var(--pal-060a10) / 0.65);
  }
  .harmos-q-card-dev {
    border-style: dashed;
    border-color: rgb(var(--pal-f59e0b) / 0.55);
  }
  .harmos-q-kicker {
    font-size: 0.75rem;
    font-weight: 700;
    letter-spacing: 0.05em;
    color: var(--text, currentColor);
  }
  .harmos-q-sub {
    font-size: 0.74rem;
    color: var(--acc-soft, var(--acc, currentColor));
    margin-top: 0.15rem;
  }
  .harmos-q-num {
    margin-top: 0.35rem;
    font-size: clamp(1.5rem, 3.2vw, 2.4rem);
    font-weight: 800;
    line-height: 1.05;
    color: var(--viz-6, var(--text, currentColor));
    animation: harmosPulse 2.8s ease-in-out infinite;
  }
  .harmos-q-num-dev {
    color: var(--warn, currentColor);
  }
  .harmos-q-num span {
    font-size: 0.8rem;
    font-weight: 600;
    opacity: 0.85;
  }
  .harmos-q-bridge {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 0.35rem;
    min-width: 112px;
  }
  .harmos-q-delta {
    font-size: 0.88rem;
    font-weight: 800;
    color: var(--acc, currentColor);
  }
  .harmos-q-track {
    display: block;
    width: 100%;
    height: 6px;
    border-radius: 999px;
    background: rgb(var(--pal-ffffff, 255 255 255) / 0.12);
    overflow: hidden;
  }
  .harmos-q-runner {
    display: block;
    width: 100%;
    height: 100%;
    background: linear-gradient(90deg, var(--viz-6, var(--acc, currentColor)), var(--acc, currentColor), var(--warn, currentColor));
    animation: harmosFlow 1.9s linear infinite;
  }
  .harmos-q-line {
    margin-top: 0.35rem;
    font-size: 0.72rem;
    color: var(--muted, currentColor);
    overflow-wrap: anywhere;
  }
  @keyframes harmosPulse {
    0%, 100% { transform: scale(1); }
    50% { transform: scale(1.015); }
  }
  @keyframes harmosFlow {
    0% { transform: translateX(-100%); }
    100% { transform: translateX(100%); }
  }
  @media (max-width: 980px) {
    .harmos-q-grid { grid-template-columns: 1fr; }
    .harmos-q-bridge { flex-direction: row; }
  }
  @media (prefers-reduced-motion: reduce) {
    .harmos-q-num, .harmos-q-runner { animation: none !important; }
  }
</style>
