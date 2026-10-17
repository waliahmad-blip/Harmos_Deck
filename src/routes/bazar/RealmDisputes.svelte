<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // RealmDisputes — the dispute monitor (22/26)
  // #/bazar/realm/:slug/disputes — every dispute touching this realm,
  // watched from the owner chair. Not yours to rule — the court rules;
  // yours to see, because pressure on your realm is your business.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bzToken, fmtMoney, fmtTs, errLine } from "../../lib/bazar.svelte";
  import ObserverVeil from "./ObserverVeil.svelte";

  let { slug }: { slug: string } = $props();

  let rows = $state<Record<string, any>[]>([]);
  let stats = $state<Record<string, any>>({});
  let err = $state("");
  let denied = $state(false);
  let loading = $state(true);
  // OBSERVER SEAM (phase 20): no token renders the plane behind the veil
  // instead of bouncing to the phone gate.
  const observer = !bzToken();

  onMount(async () => {
    const t = bzToken();
    if (!t) { loading = false; return; }  // observer: the veil stands in
    try {
      const res = await gateway.bazar.realmDisputes(t, slug);
      rows = (res.items ?? res.disputes ?? []) as Record<string, any>[];
      stats = res.stats ?? res;
    } catch (e) {
      err = errLine(e);
      denied = (e as { status?: number }).status === 403;
    } finally {
      loading = false;
    }
  });
</script>

{#if loading}
  <div class="bz-empty">WATCHING THE DOCKET…</div>
{:else if observer}
  <section class="bz-panel">
    <h2 class="bz-title">DISPUTE MONITOR</h2>
    <ObserverVeil
      plane="THE DISPUTE MONITOR"
      what="Pressure on the realm — seen, not ruled. The court rules; the owner watches and keeps the house honest."
      sees={[
        "Open and total dispute counts across the realm",
        "Every dispute file the realm's deals produce",
        "The direct door into each file",
      ]} />
    <button class="bz-btn ghost" data-nav onclick={() => go(`/bazar/realm/${slug}`)}>THE PUBLIC PAGE</button>
  </section>
{:else if err}
  <div class="bz-panel">
    <div class="bz-err">{#if denied}<b>OWNER CHAIR ONLY.</b> {/if}{err}</div>
    <button class="bz-btn ghost" data-nav onclick={() => go(`/bazar/realm/${slug}`)}>THE PUBLIC PAGE</button>
  </div>
{:else}
  <section class="bz-panel">
    <div class="bz-spread">
      <div>
        <h2 class="bz-title">DISPUTE MONITOR</h2>
        <p class="bz-sub">Pressure on <b style="color:#f5c66b">{slug}</b> — seen,
          not ruled. The court rules; you watch and keep your house honest.</p>
      </div>
      <button class="bz-btn ghost" data-nav onclick={() => go(`/bazar/realm/${slug}/console`)}>THE CONSOLE</button>
    </div>

    {#if stats.open !== undefined || stats.total !== undefined}
      <div class="bz-grid three bz-mt">
        <div class="rds-stat"><span class="rds-num">{stats.open ?? 0}</span><span class="rds-cap">OPEN</span></div>
        <div class="rds-stat"><span class="rds-num">{stats.ruled_30d ?? stats.ruled ?? "—"}</span><span class="rds-cap">RULED · 30D</span></div>
        <div class="rds-stat"><span class="rds-num">{stats.appeal_flip_rate_pct_30d != null ? `${stats.appeal_flip_rate_pct_30d}%` : "—"}</span><span class="rds-cap">APPEAL FLIPS · 30D</span></div>
      </div>
    {/if}

    {#if rows.length === 0}
      <div class="bz-empty bz-mt">NO DISPUTES TOUCH THIS REALM — a clean house, on the record.</div>
    {:else}
      <div class="rds-list bz-mt">
        {#each rows as d (d.dispute_id)}
          <button class="rds-row" data-nav onclick={() => go(`/bazar/dispute/${d.dispute_id}`)}>
            <span class="bz-state-chip" style="color:var(--alert)">{String(d.status ?? "open").toUpperCase()}</span>
            <span class="rds-title">{d.listing_title ?? `Dispute ${String(d.dispute_id).slice(0, 8)}`}</span>
            <span class="rds-price">{fmtMoney(d.price, d.currency)}</span>
            <span class="rds-when">{fmtTs(d.created_at ?? d.filed_at)}</span>
          </button>
        {/each}
      </div>
    {/if}
  </section>
{/if}

<style>
  .rds-stat {
    display: flex; flex-direction: column; gap: 4px; align-items: center;
    border: 1px solid var(--line); border-radius: 10px; padding: 14px 10px;
    background: rgba(255, 255, 255, 0.02);
  }
  .rds-num { font-size: 19px; font-weight: 600; color: var(--alert); font-variant-numeric: tabular-nums; }
  .rds-cap { font-size: 8.5px; letter-spacing: 1.8px; color: var(--dim); }
  .rds-list { display: flex; flex-direction: column; gap: 8px; }
  .rds-row {
    display: grid; grid-template-columns: 110px 1fr 110px 120px;
    gap: 12px; align-items: center; text-align: left;
    background: rgba(255, 255, 255, 0.02); border: 1px solid var(--line);
    border-radius: 9px; padding: 12px 14px; cursor: pointer;
    font-family: inherit; color: var(--ink); transition: border-color 0.2s;
  }
  .rds-row:hover { border-color: rgba(255, 92, 92, 0.4); }
  .rds-title { font-size: 12.5px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .rds-price { font-size: 12px; color: #f5c66b; text-align: right; }
  .rds-when { font-size: 10px; color: var(--dim); text-align: right; }
  @media (max-width: 640px) {
    .rds-row { grid-template-columns: 100px 1fr; }
    .rds-price, .rds-when { display: none; }
  }
</style>
