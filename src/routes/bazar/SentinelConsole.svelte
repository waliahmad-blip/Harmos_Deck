<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // SentinelConsole — the sentinel plane (24/26 · #/bazar/sentinel)
  // Three live views from the operator chair: all realms health-flagged,
  // the treasury projection, and the ward layer's uplink. Sentinel-gated
  // at the gateway — a non-sentinel herald gets the honest 403 and this
  // page shows exactly that.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bzToken, fmtMoney, fmtTs, errLine } from "../../lib/bazar.svelte";

  let realms = $state<Record<string, any>[]>([]);
  let treasury = $state<Record<string, any> | null>(null);
  let wards = $state<Record<string, any> | null>(null);
  let err = $state("");
  let denied = $state(false);
  let loading = $state(true);

  onMount(async () => {
    const t = bzToken();
    if (!t) { go("/bazar/enter"); return; }
    try {
      const [r, ty, w] = await Promise.all([
        gateway.bazar.sentinelRealms(t).catch(() => null),
        gateway.bazar.sentinelTreasury(t).catch(() => null),
        gateway.bazar.sentinelWards(t).catch(() => null),
      ]);
      if (!r && !ty && !w) throw new Error("sentinel gate refused all three views");
      realms = (r?.items ?? r?.realms ?? []) as Record<string, any>[];
      treasury = ty;
      wards = w;
    } catch (e) {
      err = errLine(e);
      denied = (e as { status?: number }).status === 403;
    } finally {
      loading = false;
    }
  });
</script>

{#if loading}
  <div class="bz-empty">OPENING THE SENTINEL PLANE…</div>
{:else if err}
  <div class="bz-panel">
    <div class="bz-err">{#if denied}<b>THE SENTINEL CHAIR IS NOT YOURS.</b> {/if}{err}</div>
    <p class="bz-sub">The flags plane answers to the sentinel role. Everyone else
      sees the door, not the files — that is the plane working.</p>
    <button class="bz-btn ghost" onclick={() => go("/bazar")}>BACK TO THE SQUARE</button>
  </div>
{:else}
  <div class="sc-grid">
    <section class="bz-panel">
      <div class="bz-spread">
        <h3 class="bz-title" style="font-size:12px">REALMS — HEALTH-FLAGGED</h3>
        <button class="bz-btn cyan rr" onclick={() => go("/bazar/sentinel/flags")}>THE FLAGS CABINET</button>
      </div>
      {#if realms.length === 0}
        <div class="bz-empty">NO REALMS REPORTING — or the view is quiet tonight.</div>
      {:else}
        <div class="sc-realms bz-mt">
          {#each realms as r (r.realm_id ?? r.slug)}
            <button class="sc-realm" onclick={() => go(`/bazar/realm/${r.slug}`)}>
              <span class="sc-realm-name">{r.name ?? r.slug}</span>
              <span class="sc-realm-flags">
                {#if r.open_flags}<span class="bz-state-chip" style="color:var(--alert)">{r.open_flags} FLAGS</span>{/if}
                {#if r.open_disputes}<span class="bz-state-chip" style="color:var(--amber)">{r.open_disputes} DISPUTES</span>{/if}
              </span>
              <span class="sc-realm-meta bz-dim">{r.member_count ?? "—"} members · {r.deal_count ?? "—"} deals</span>
            </button>
          {/each}
        </div>
      {/if}
    </section>

    <section class="bz-panel">
      <h3 class="bz-title" style="font-size:12px">TREASURY PROJECTION</h3>
      {#if treasury}
        <dl class="bz-mt">
          {#each Object.entries(treasury) as [k, v] (k)}
            <div class="bz-kv">
              <dt>{k.toUpperCase().replace(/_/g, " ")}</dt>
              <dd>{typeof v === "number" && /amount|total|fee|gmv|tithe/i.test(k)
                    ? fmtMoney(v, (treasury as any).currency)
                    : typeof v === "object" ? JSON.stringify(v) : String(v)}</dd>
            </div>
          {/each}
        </dl>
      {:else}
        <div class="bz-empty">THE PROJECTION IS QUIET.</div>
      {/if}
    </section>

    <section class="bz-panel">
      <h3 class="bz-title" style="font-size:12px">WARD LAYER UPLINK</h3>
      {#if wards}
        <dl class="bz-mt">
          {#each Object.entries(wards) as [k, v] (k)}
            <div class="bz-kv">
              <dt>{k.toUpperCase().replace(/_/g, " ")}</dt>
              <dd>{typeof v === "object" ? JSON.stringify(v) : String(v)}</dd>
            </div>
          {/each}
        </dl>
        <p class="sc-honest">Where a ward has not reported yet the number reads gray
          on purpose — the console never pretends a ward is watching when it is not.</p>
      {:else}
        <div class="bz-empty">NO UPLINK — honest gray, not pretend green.</div>
      {/if}
    </section>
  </div>
{/if}

<style>
  .sc-grid { display: grid; grid-template-columns: 1.4fr 1fr 1fr; gap: 16px; }
  @media (max-width: 1000px) { .sc-grid { grid-template-columns: 1fr; } }
  .sc-realms { display: flex; flex-direction: column; gap: 8px; }
  .sc-realm {
    display: flex; flex-direction: column; gap: 6px; text-align: left;
    background: rgba(255, 255, 255, 0.02); border: 1px solid var(--line);
    border-radius: 9px; padding: 12px 14px; cursor: pointer;
    font-family: inherit; color: var(--ink); transition: border-color 0.2s;
  }
  .sc-realm:hover { border-color: rgba(245, 158, 11, 0.4); }
  .sc-realm-name { font-size: 12.5px; font-weight: 500; }
  .sc-realm-flags { display: flex; gap: 6px; flex-wrap: wrap; }
  .sc-realm-meta { font-size: 10px; }
  .sc-honest { font-size: 10.5px; color: var(--dim); line-height: 1.6; margin: 12px 0 0; }
  .rr { padding: 7px 12px; font-size: 9.5px; }
</style>
