<script lang="ts">
  import type { AssuranceGateResponse } from "../lib/api";
  import type { NormalizedClaimStatus } from "../lib/claimStatusNormalizer";
  import { KUN_20000_DEV_REFERENCE } from "../lib/kunNumbers";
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

  const rt = KUN_20000_DEV_REFERENCE.rtTelemetry;

  const tiers = [
    {
      label: "PROVEN (FRI Theorem 3.3)",
      badge: "PROVEN",
      bits: 1625.7,
      display: "1625.7 BITS",
      pct: 100,
      note: "Mathematically proven floor (ell=5001, rho=1/16, n=2^17). Primary verified figure.",
      tone: "proven",
    },
    {
      label: "CONJECTURED (Sponge Ceiling)",
      badge: "CONJECTURED",
      bits: 20053.33,
      display: "20053.33 BITS",
      pct: 92,
      note: "Generic min(n,r,c)/3 bound at 1880 lanes. No structured cryptanalysis yet.",
      tone: "conj",
    },
    {
      label: "ACCOUNTING (Challenge Space)",
      badge: "ACCOUNTING",
      bits: 20001.07,
      display: "20001.07 BITS",
      pct: 90,
      note: "Challenge bits halved for quantum accounting. FS alpha derivation is AUDIT PENDING.",
      tone: "acct",
    },
  ] as const;

  const speedCompare = [
    {
      label: "Legacy 948-lane baseline",
      seconds: rt.baselineSeconds,
      pct: 100,
      display: `${rt.baselineSeconds.toFixed(2)}s`,
      tone: "muted",
    },
    {
      label: "Active 1880-lane round trip",
      seconds: rt.latestSeconds,
      pct: Math.max(4, Math.round((rt.latestSeconds / rt.baselineSeconds) * 100)),
      display: `${rt.latestSeconds.toFixed(2)}s (${rt.speedupVsBaseline}x faster)`,
      tone: "proven",
    },
  ] as const;
</script>

<section class="wsv-wrap" data-guide="soundness">
  <div class="wsv-head">
    <div>
      <div class="wsv-kicker mono">HARMOS SOUNDNESS LEDGER · ACTIVE Q=20000 TARGET</div>
      <h2 class="wsv-title">Proven Security Floor First, Measured Speed Alongside</h2>
    </div>
    <div class="wsv-badges">
      <span class="badge badge-proof mono">PROVEN: 1625.7 BITS</span>
      <span class="badge badge-amber mono">FS ALPHA: AUDIT PENDING</span>
      <ProvChip source={assuranceProv} />
    </div>
  </div>

  <!-- Three strictly separated soundness tiers -->
  <div class="wsv-tiers">
    {#each tiers as tier}
      <article class="wsv-tier wsv-tier-{tier.tone}">
        <div class="wsv-tier-top">
          <span class="wsv-badge mono">{tier.badge}</span>
          <strong class="wsv-bits mono">{tier.display}</strong>
        </div>
        <div class="wsv-label">{tier.label}</div>
        <div class="wsv-track" aria-hidden="true">
          <div class="wsv-fill wsv-fill-{tier.tone}" style={`width: ${tier.pct}%`}></div>
        </div>
        <p class="wsv-note">{tier.note}</p>
      </article>
    {/each}
  </div>

  <!-- Measured Round-Trip Velocity -->
  <div class="wsv-speed" data-guide="speed">
    <div class="wsv-speed-head">
      <div class="wsv-kicker mono">MEASURED ROUND-TRIP VELOCITY · {rt.testsPassed}/{rt.testsPassed + rt.testsFailed} TESTS GREEN</div>
      <strong class="wsv-speedup mono">{rt.speedupVsBaseline}x SPEEDUP</strong>
    </div>

    {#each speedCompare as row}
      <div class="wsv-speed-row">
        <div class="wsv-speed-meta">
          <span>{row.label}</span>
          <strong class="mono">{row.display}</strong>
        </div>
        <div class="wsv-track" aria-hidden="true">
          <div class="wsv-fill wsv-fill-{row.tone}" style={`width: ${row.pct}%`}></div>
        </div>
      </div>
    {/each}
  </div>

  <!-- Subtle assurance context -->
  <div class="wsv-foot mono">
    <span>Sponge: {KUN_20000_DEV_REFERENCE.spongeId} ({KUN_20000_DEV_REFERENCE.lanes} lanes · {KUN_20000_DEV_REFERENCE.outputBytes} B · {KUN_20000_DEV_REFERENCE.squeezes} squeeze)</span>
    <span>Assurance gate: {assurance?.status ?? "STANDBY"} · Classical ref: {claim.publishedClassicalBits !== null ? claim.publishedClassicalBits.toFixed(1) + " bits" : "Active"}</span>
  </div>
</section>

<style>
  .wsv-wrap {
    display: grid;
    gap: 16px;
    padding: 18px;
    border-radius: 14px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.22);
    background: rgb(var(--pal-0a101d) / 0.72);
    color: rgb(var(--pal-e6edf4));
  }

  :global([data-theme="light"]) .wsv-wrap {
    background: rgb(var(--pal-ffffff) / 0.96);
    color: rgb(var(--pal-0f172a));
    border-color: rgb(var(--pal-0f172a) / 0.16);
  }

  .wsv-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: flex-start;
    gap: 12px;
  }

  .wsv-kicker {
    font-size: 10.5px;
    letter-spacing: 0.14em;
    opacity: 0.78;
    font-weight: 600;
  }

  .wsv-title {
    margin: 4px 0 0;
    font-size: clamp(17px, 2.2vw, 22px);
    font-weight: 700;
  }

  .wsv-badges {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
  }

  .wsv-tiers {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 12px;
  }

  @media (max-width: 860px) {
    .wsv-tiers {
      grid-template-columns: 1fr;
    }
  }

  .wsv-tier {
    display: grid;
    gap: 8px;
    padding: 14px;
    border-radius: 12px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.24);
    background: rgb(var(--pal-94a3b8) / 0.05);
  }

  .wsv-tier-proven {
    border-color: rgb(var(--pal-3df08a) / 0.55);
  }

  .wsv-tier-conj {
    border-color: rgb(var(--pal-f59e0b) / 0.45);
  }

  .wsv-tier-acct {
    border-color: rgb(var(--pal-00e5ff) / 0.45);
  }

  .wsv-tier-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }

  .wsv-badge {
    font-size: 10px;
    letter-spacing: 0.12em;
    font-weight: 700;
    padding: 2px 7px;
    border-radius: 4px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.35);
  }

  .wsv-bits {
    font-size: 16px;
    font-weight: 700;
  }

  .wsv-label {
    font-size: 12.5px;
    font-weight: 600;
  }

  .wsv-track {
    height: 8px;
    border-radius: 999px;
    background: rgb(var(--pal-94a3b8) / 0.2);
    overflow: hidden;
  }

  .wsv-fill {
    height: 100%;
    border-radius: 999px;
    transition: width 0.5s ease;
  }

  .wsv-fill-proven { background: rgb(var(--pal-3df08a)); }
  .wsv-fill-conj { background: rgb(var(--pal-f59e0b)); }
  .wsv-fill-acct { background: rgb(var(--pal-00e5ff)); }
  .wsv-fill-muted { background: rgb(var(--pal-94a3b8) / 0.7); }

  .wsv-note {
    margin: 0;
    font-size: 12px;
    line-height: 1.45;
    opacity: 0.85;
  }

  .wsv-speed {
    display: grid;
    gap: 10px;
    padding: 14px;
    border-radius: 12px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.22);
    background: rgb(var(--pal-94a3b8) / 0.04);
  }

  .wsv-speed-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px;
  }

  .wsv-speedup {
    font-size: 14px;
    color: rgb(var(--pal-3df08a));
  }

  :global([data-theme="light"]) .wsv-speedup {
    color: rgb(var(--pal-15803d));
  }

  .wsv-speed-row {
    display: grid;
    gap: 5px;
  }

  .wsv-speed-meta {
    display: flex;
    justify-content: space-between;
    font-size: 12.5px;
    gap: 8px;
  }

  .wsv-foot {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 8px;
    font-size: 11px;
    opacity: 0.75;
    padding-top: 8px;
    border-top: 1px solid rgb(var(--pal-94a3b8) / 0.18);
  }
</style>
