<script lang="ts">
  import { onMount } from "svelte";
  import { askApi } from "../lib/ask.api";
  import { contractV1, type AuthorityStateResponse } from "../lib/api";
  import ProfileScreen from "../components/ProfileScreen.svelte";
  import MandateVaultViz from "../components/MandateVaultViz.svelte";
  import ProvChip from "../components/ProvChip.svelte";

  let policy = $state<Record<string, unknown> | null>(null);
  let policyProv = $state<"live" | "error" | "mock">("mock");
  let policyErr = $state("");
  let authority = $state<AuthorityStateResponse | null>(null);
  let authorityErr = $state("");

  onMount(() => {
    let alive = true;
    askApi
      .policy()
      .then((d) => {
        if (!alive) return;
        policy = d;
        policyProv = "live";
      })
      .catch((e) => {
        if (!alive) return;
        policyProv = "error";
        policyErr = e instanceof Error ? e.message : "policy unavailable";
      });
    contractV1.authorityState()
      .then((res) => {
        if (!alive) return;
        if (res && res.ok !== false) authority = res;
        else authorityErr = "401/503: operator bearer required";
      })
      .catch((e) => { if (alive) authorityErr = e instanceof Error ? e.message : "authority unavailable"; });
    return () => {
      alive = false;
    };
  });
</script>

<main class="m-page" data-holo-route="mandate">
  <header class="m-head hud-panel holo-card proof spectral-border">
    <div>
      <div class="micro">MANDATE · AUTHORITY POLICIES, REVOCATION & OPERATOR PROFILE</div>
      <h1 class="m-title font-display spectral-text">AUTHORITY & CUSTODY MANDATE</h1>
    </div>
    <ProvChip source={policyProv} title={policyErr || "GET /v1/ask/meta/policy"} />
  </header>

  <MandateVaultViz {authority} {policy} />

  <section class="m-grid">
    <article class="m-panel hud-panel glass-2">
      <header class="hud-head">
        <div>
          <h2 class="hud-title font-display">SERVED POLICY CONTRACT</h2>
          <div class="hud-sub mono">GET /v1/ask/meta/policy</div>
        </div>
      </header>
      <div class="hud-rule"></div>
      {#if policy}
        <pre class="m-pre mono">{JSON.stringify(policy, null, 2)}</pre>
      {:else}
        <p class="m-empty mono">GET /v1/ask/meta/policy unavailable ({policyErr || "connecting"}).</p>
      {/if}
    </article>

    <article class="m-panel hud-panel amber glass-2">
      <header class="hud-head">
        <div>
          <h2 class="hud-title font-display">CUSTODY & HSM AUTHORITY STATE</h2>
          <div class="hud-sub mono">ENDPOINT READINESS MATRIX</div>
        </div>
        <span class="badge mono" class:badge-intel={authority?.status === "AVAILABLE"} class:badge-amber={authority?.status !== "AVAILABLE"}>{authority?.status || "FAIL-CLOSED"}</span>
      </header>
      <div class="hud-rule"></div>
      <p class="m-gap mono">
        {authority ? `Policy ${authority.policy_version} · ${authority.enforcement_mode} · ${authority.custody_backend} · revoked ${authority.revoked_count}` : (authorityErr || "Requires operator bearer token for GET /v1/authority/state.")}
      </p>
      <ul class="m-checklist mono">
        <li class="glass"><span>Policy Version & Enforcement Mode</span><span class="badge" class:badge-intel={Boolean(authority?.policy_version)} class:badge-amber={!authority?.policy_version}>{authority?.policy_version ? `${authority.policy_version} · ${authority.enforcement_mode}` : "LOCKED (401)"}</span></li>
        <li class="glass"><span>HSM / KMS Custody Posture</span><span class="badge" class:badge-intel={Boolean(authority?.custody_backend)} class:badge-amber={!authority?.custody_backend}>{authority?.custody_backend || "LOCKED (401)"}</span></li>
        <li class="glass"><span>Active Signing Key & Rotation Audit</span><span class="badge" class:badge-intel={authority?.status === "AVAILABLE"} class:badge-amber={authority?.status !== "AVAILABLE"}>{authority?.status || "LOCKED (401)"}</span></li>
        <li class="glass"><span>Revocation Registry</span><span class="badge" class:badge-intel={typeof authority?.revoked_count === "number"} class:badge-amber={typeof authority?.revoked_count !== "number"}>{typeof authority?.revoked_count === "number" ? `${authority.revoked_count} REVOKED` : "LOCKED (401)"}</span></li>
      </ul>
    </article>
  </section>

  <ProfileScreen />
</main>

<style>
  .m-page {
    max-width: 1400px;
    margin: 0 auto;
    padding: 1.25rem 1.25rem 6rem;
    display: flex;
    flex-direction: column;
    gap: 1.2rem;
  }
  .m-head {
    padding: 1.2rem 1.4rem;
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 0.75rem;
  }
  .m-title {
    margin-top: 0.25rem;
    font-size: clamp(1.25rem, 2.3vw, 1.75rem);
    letter-spacing: 0.12em;
  }
  .m-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(310px, 1fr));
    gap: 1rem;
  }
  .m-panel {
    padding: 1.15rem 1.25rem;
    display: flex;
    flex-direction: column;
    gap: 0.8rem;
  }
  .m-panel .hud-head {
    justify-content: space-between;
    align-items: flex-start;
    margin-bottom: 0;
  }
  .m-pre {
    max-height: 290px;
    overflow: auto;
    padding: 0.8rem;
    border-radius: 6px;
    background: rgb(var(--pal-05070c));
    border: 1px solid rgb(var(--pal-223048));
    font-size: 0.72rem;
    color: var(--ink-dim);
  }
  .m-empty, .m-gap {
    font-size: 0.76rem;
    color: var(--ink-dim);
    line-height: 1.55;
  }
  .m-checklist {
    list-style: none;
    display: flex;
    flex-direction: column;
    gap: 0.45rem;
    font-size: 0.73rem;
  }
  .m-checklist li {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 0.5rem 0.75rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-223048));
    color: var(--ink-dim);
  }
</style>
