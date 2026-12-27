<script lang="ts">
  import { onMount } from "svelte";
  import { askApi } from "../lib/ask.api";
  import ProfileScreen from "../components/ProfileScreen.svelte";
  import ProvChip from "../components/ProvChip.svelte";

  let policy = $state<Record<string, unknown> | null>(null);
  let policyProv = $state<"live" | "error" | "mock">("mock");
  let policyErr = $state("");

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
    return () => {
      alive = false;
    };
  });
</script>

<main class="m-page">
  <header class="m-head">
    <div>
      <div class="m-kicker mono">MANDATE · AUTHORITY POLICIES, REVOCATION & OPERATOR PROFILE</div>
      <h1 class="m-title font-display">AUTHORITY & CUSTODY MANDATE</h1>
    </div>
    <ProvChip source={policyProv} title={policyErr || "GET /v1/ask/meta/policy"} />
  </header>

  <section class="m-grid">
    <article class="m-panel">
      <h2 class="font-display">SERVED POLICY CONTRACT</h2>
      {#if policy}
        <pre class="m-pre mono">{JSON.stringify(policy, null, 2)}</pre>
      {:else}
        <p class="m-empty mono">GET /v1/ask/meta/policy unavailable ({policyErr || "connecting"}).</p>
      {/if}
    </article>

    <article class="m-panel">
      <h2 class="font-display">CUSTODY & HSM AUTHORITY STATE</h2>
      <p class="m-gap mono">
        Backend endpoint /v1/authority/state is not served yet (see FRONTEND_API_GAPS.md). No HSM key rotation status, ceiling counters, or revocation counts are fabricated on this surface.
      </p>
    </article>
  </section>

  <ProfileScreen />
</main>

<style>
  .m-page {
    max-width: 1380px;
    margin: 0 auto;
    padding: 1.1rem;
    display: flex;
    flex-direction: column;
    gap: 1.1rem;
  }
  .m-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 0.75rem;
  }
  .m-kicker {
    font-size: 0.7rem;
    letter-spacing: 0.14em;
    color: rgb(var(--pal-4aeff7));
  }
  .m-title {
    margin-top: 0.2rem;
    font-size: 1.35rem;
    letter-spacing: 0.1em;
    color: rgb(var(--pal-e8ecf1, 232 236 241));
  }
  .m-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(340px, 1fr));
    gap: 0.9rem;
  }
  .m-panel {
    padding: 1rem 1.15rem;
    border-radius: 10px;
    border: 1px solid rgb(var(--pal-223048));
    background: rgb(var(--pal-080e16) / 0.92);
    display: flex;
    flex-direction: column;
    gap: 0.75rem;
  }
  .m-panel h2 {
    font-size: 0.85rem;
    letter-spacing: 0.1em;
    color: rgb(var(--pal-e8ecf1, 232 236 241));
  }
  .m-pre {
    max-height: 300px;
    overflow: auto;
    padding: 0.75rem;
    border-radius: 6px;
    background: rgb(var(--pal-05070c));
    border: 1px solid rgb(var(--pal-223048));
    font-size: 0.72rem;
    color: rgb(var(--pal-cbd5e1, 203 213 225));
  }
  .m-empty, .m-gap {
    font-size: 0.76rem;
    color: rgb(var(--pal-94a3b8, 148 163 184));
    line-height: 1.55;
  }
</style>
