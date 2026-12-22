<script lang="ts">
  // KUN claim status -- rendered VERBATIM from GET /v1/kun/claim-status.
  // This view never computes a verdict: it prints what the registry said.
  // All gateway traffic goes through the one fetch authority (api.ts).
  import { onMount } from "svelte";
  import { api } from "../lib/api";

  type Row = {
    profile: string;
    status: string;
    reason: string;
    allowlisted_statements: string[];
    allowlist_size: number;
    verifier_gate: string | null;
  };
  type KunStatus = {
    profiles: Row[];
    ceilings: Record<string, number>;
    q300_allowlist_blocker: string | null;
    labels: string[];
    disclaimer: string;
  };

  let data: KunStatus | null = null;
  let error: string | null = null;
  let loading = true;

  onMount(async () => {
    try {
      data = await api.request<KunStatus>("/v1/kun/claim-status");
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    } finally {
      loading = false;
    }
  });

  function tone(status: string): string {
    return status === "verified" ? "ok" : "nocert";
  }
</script>

<section class="kun-claims">
  <h2>KUN - claim status</h2>
  <p class="note">
    Rendered verbatim from <code>GET /v1/kun/claim-status</code>. If the registry
    does not say verified, this view does not show it.
  </p>

  {#if loading}<p>loading...</p>{/if}
  {#if error}<p class="err">{error}</p>{/if}

  {#if data}
    <table>
      <thead>
        <tr><th>profile</th><th>status</th><th>reason</th><th>verifier gate</th><th>allowlist</th></tr>
      </thead>
      <tbody>
        {#each data.profiles as row (row.profile)}
          <tr class={tone(row.status)}>
            <td><code>{row.profile}</code></td>
            <td>{row.status}</td>
            <td>{row.reason}</td>
            <td>{row.verifier_gate ?? "-"}</td>
            <td>{row.allowlist_size}</td>
          </tr>
        {/each}
      </tbody>
    </table>

    <h3>ceilings</h3>
    <ul>
      {#each Object.entries(data.ceilings) as [k, v] (k)}
        <li><code>{k}</code>: {v}</li>
      {/each}
    </ul>

    {#if data.q300_allowlist_blocker}
      <p class="err">Q300 allowlist blocker: {data.q300_allowlist_blocker}</p>
    {:else}
      <p class="ok">Q300 allowlist blocker: none</p>
    {/if}

    <p class="disc">{data.disclaimer}</p>
  {/if}
</section>

<style>
  .kun-claims { padding: 1rem; }
  .note { opacity: 0.8; font-size: 0.9rem; }
  table { width: 100%; border-collapse: collapse; margin-top: 0.75rem; }
  th, td { text-align: left; padding: 0.35rem 0.5rem; border-bottom: 1px solid rgba(127,127,127,0.25); }
  .ok { color: #16803c; }
  .nocert { color: #c53030; }
  .err { color: #c53030; }
  .disc { opacity: 0.75; font-size: 0.85rem; margin-top: 0.75rem; }
</style>
