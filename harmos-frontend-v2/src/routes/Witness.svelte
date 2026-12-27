<script lang="ts">
  import { onMount } from "svelte";
  import { gateway } from "../lib/api";
  import { askApi } from "../lib/ask.api";
  import { KUN_SPEC_PROVENANCE } from "../lib/kunNumbers";
  import { normalizeClaimStatus, type NormalizedClaimStatus } from "../lib/claimStatusNormalizer";
  import KunSpecPanel from "../components/KunSpecPanel.svelte";
  import ProvChip from "../components/ProvChip.svelte";

  const leg = KUN_SPEC_PROVENANCE.legacyProfileReference;

  let claim = $state<NormalizedClaimStatus>(normalizeClaimStatus(null));
  let claimProv = $state<"live" | "error" | "mock">("mock");
  let claimErr = $state("");

  let schemaReport = $state<Record<string, unknown> | null>(null);
  let schemaProv = $state<"live" | "error" | "mock">("mock");
  let schemaErr = $state("");

  let policy = $state<Record<string, unknown> | null>(null);
  let policyProv = $state<"live" | "error" | "mock">("mock");

  onMount(() => {
    let alive = true;

    gateway.kun
      .claimStatus()
      .then((res) => {
        if (!alive) return;
        if (res.ok && res.data) {
          claim = normalizeClaimStatus(res.data);
          claimProv = "live";
        } else {
          claimProv = "error";
          claimErr = res.error ?? "claim-status unavailable";
        }
      })
      .catch((e) => {
        if (!alive) return;
        claimProv = "error";
        claimErr = e instanceof Error ? e.message : "gateway unreachable";
      });

    askApi
      .schemaReport()
      .then((d) => {
        if (!alive) return;
        schemaReport = d;
        schemaProv = "live";
      })
      .catch((e) => {
        if (!alive) return;
        schemaProv = "error";
        schemaErr = e instanceof Error ? e.message : "schema-report unavailable";
      });

    askApi
      .policy()
      .then((d) => {
        if (!alive) return;
        policy = d;
        policyProv = "live";
      })
      .catch(() => {
        if (!alive) return;
        policyProv = "error";
      });

    return () => {
      alive = false;
    };
  });
</script>

<main class="witness-page">
  <header class="w-head">
    <div>
      <div class="w-kicker mono">WITNESS · SOUNDNESS LEDGER & CRYPTANALYSIS PROVENANCE</div>
      <h1 class="w-title font-display">SOUNDNESS & KUN-2000 SPECIFICATION</h1>
    </div>
    <ProvChip source={claimProv} title={claimErr || "GET /v1/kun/claim-status"} />
  </header>

  <section class="w-grid">
    <article class="w-panel">
      <h2 class="font-display">LEGACY SOUNDNESS LEDGER ({leg.id})</h2>
      <p class="w-highlight mono">{leg.quantumAccountingDisplay}</p>
      <div class="w-kv mono">
        <div><span>Published Classical Figure</span><strong>{claim.publishedClassicalBits !== null ? `${claim.publishedClassicalBits.toFixed(1)} bits` : "UNAVAILABLE"}</strong></div>
        <div><span>512-Bit Quantum Claim</span><strong class="w-warn">{claim.claim512Status}</strong></div>
        <div><span>Binding Ledger Term</span><strong>{claim.ledger.bindingTerm || "UNAVAILABLE"}</strong></div>
        <div><span>Commit Term</span><strong>{claim.ledger.commit ?? "UNAVAILABLE"}</strong></div>
        <div><span>Fiat-Shamir Term (fs)</span><strong>{claim.ledger.fs ?? "UNAVAILABLE"}</strong></div>
        <div><span>Proximity Term (non-binding, superseded)</span><strong>{claim.ledger.prox ?? "UNAVAILABLE"}</strong></div>
        <div><span>v4 Quantum Ceiling (conditional)</span><strong>{claim.ceilings.v4QuantumCeilingBits ?? "UNAVAILABLE"}</strong></div>
      </div>
    </article>

    <article class="w-panel">
      <h2 class="font-display">FOUR PROOF OBLIGATIONS</h2>
      {#if claim.obligations.length > 0}
        <ul class="w-obs mono">
          {#each claim.obligations as ob}
            <li>
              <strong>{ob.id}</strong>
              <span class:closed={ob.status === "CLOSED_IN_CODE"}>{ob.status}</span>
            </li>
          {/each}
        </ul>
      {:else}
        <p class="w-empty mono">Obligations not reported ({claimErr || "awaiting live /v1/kun/claim-status"}).</p>
      {/if}
      <p class="w-note mono">
        Assurance gate API (/v1/assurance/gate) is not exposed by the backend yet. No gate pass counts are fabricated here.
      </p>
    </article>
  </section>

  <KunSpecPanel kun={claim.kun2000} provSource={claimProv} errorDetail={claimErr} />

  <section class="w-grid">
    <article class="w-panel">
      <header class="w-subhead">
        <h2 class="font-display">SCHEMA REPORT</h2>
        <ProvChip source={schemaProv} title={schemaErr || "GET /v1/ask/meta/schema-report"} />
      </header>
      {#if schemaReport}
        <pre class="w-pre mono">{JSON.stringify(schemaReport, null, 2)}</pre>
      {:else}
        <p class="w-empty mono">GET /v1/ask/meta/schema-report unavailable ({schemaErr || "connecting"}).</p>
      {/if}
    </article>

    <article class="w-panel">
      <header class="w-subhead">
        <h2 class="font-display">ACTIVE ASK POLICY</h2>
        <ProvChip source={policyProv} title="GET /v1/ask/meta/policy" />
      </header>
      {#if policy}
        <pre class="w-pre mono">{JSON.stringify(policy, null, 2)}</pre>
      {:else}
        <p class="w-empty mono">GET /v1/ask/meta/policy unavailable.</p>
      {/if}
    </article>
  </section>
</main>

<style>
  .witness-page {
    max-width: 1380px;
    margin: 0 auto;
    padding: 1.1rem;
    display: flex;
    flex-direction: column;
    gap: 1.1rem;
  }
  .w-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 0.75rem;
  }
  .w-kicker {
    font-size: 0.7rem;
    letter-spacing: 0.14em;
    color: rgb(var(--pal-4aeff7));
  }
  .w-title {
    margin-top: 0.2rem;
    font-size: 1.35rem;
    letter-spacing: 0.1em;
    color: rgb(var(--pal-e8ecf1, 232 236 241));
  }
  .w-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(340px, 1fr));
    gap: 0.9rem;
  }
  .w-panel {
    padding: 1rem 1.15rem;
    border-radius: 10px;
    border: 1px solid rgb(var(--pal-223048));
    background: rgb(var(--pal-080e16) / 0.92);
    display: flex;
    flex-direction: column;
    gap: 0.75rem;
  }
  .w-panel h2 {
    font-size: 0.85rem;
    letter-spacing: 0.1em;
    color: rgb(var(--pal-e8ecf1, 232 236 241));
  }
  .w-subhead {
    display: flex;
    justify-content: space-between;
    align-items: center;
  }
  .w-highlight {
    padding: 0.55rem 0.75rem;
    border-radius: 6px;
    background: rgb(var(--pal-05070c));
    border: 1px solid rgb(var(--pal-4aeff7) / 0.35);
    color: rgb(var(--pal-4aeff7));
    font-size: 0.78rem;
  }
  .w-kv {
    display: flex;
    flex-direction: column;
    gap: 0.4rem;
    font-size: 0.76rem;
  }
  .w-kv div {
    display: flex;
    justify-content: space-between;
    gap: 0.75rem;
    padding: 0.42rem 0.6rem;
    border-radius: 6px;
    background: rgb(var(--pal-05070c));
  }
  .w-kv span {
    color: rgb(var(--pal-94a3b8, 148 163 184));
  }
  .w-kv strong {
    color: rgb(var(--pal-e8ecf1, 232 236 241));
  }
  .w-warn {
    color: rgb(var(--pal-f59e0b)) !important;
  }
  .w-obs {
    list-style: none;
    display: flex;
    flex-direction: column;
    gap: 0.45rem;
    font-size: 0.78rem;
  }
  .w-obs li {
    display: flex;
    justify-content: space-between;
    padding: 0.5rem 0.7rem;
    border-radius: 6px;
    background: rgb(var(--pal-05070c));
    border: 1px solid rgb(var(--pal-223048));
  }
  .w-obs span {
    color: rgb(var(--pal-f59e0b));
  }
  .w-obs span.closed {
    color: rgb(var(--pal-34d399));
  }
  .w-note, .w-empty {
    font-size: 0.74rem;
    color: rgb(var(--pal-94a3b8, 148 163 184));
  }
  .w-pre {
    max-height: 280px;
    overflow: auto;
    padding: 0.75rem;
    border-radius: 6px;
    background: rgb(var(--pal-05070c));
    border: 1px solid rgb(var(--pal-223048));
    font-size: 0.72rem;
    color: rgb(var(--pal-cbd5e1, 203 213 225));
  }
</style>
