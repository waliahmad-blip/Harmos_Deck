<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // RealmDisputes — 7.4A "Border Fires" (22/26 · #/bazar/realm/:slug/disputes)
  // Every dispute touching this realm is a signal fire lit along the
  // border, watched from the owner chair: open fires burn, ruled fires
  // are cold ash. Not yours to rule — the court rules; yours to see,
  // because pressure on your realm is your business.
  // Motifs unique to this screen: the border line, lit fires vs cold
  // ash. No embers drifting — a fire either burns or it does not.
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

  const isBurning = (d: Record<string, any>): boolean =>
    String(d.status ?? "open").toLowerCase() === "open";
</script>

{#if loading}
  <div class="bz-empty">WATCHING THE BORDER…</div>
{:else if observer}
  <section class="bz-panel">
    <h2 class="bz-title">BORDER FIRES</h2>
<p class="harmos-plain-sub" data-plain-subtitle="1">Open issues needing resolution inside this community group.</p>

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
        <h2 class="bz-title">BORDER FIRES</h2>
        <p class="bz-sub">Pressure on <b class="bz-gold-text">{slug}</b> — seen,
          not ruled. The court rules; you watch and keep your house honest.</p>
      </div>
      <button class="bz-btn ghost" data-nav onclick={() => go(`/bazar/realm/${slug}/console`)}>THE CONSOLE</button>
    </div>

    {#if stats.open !== undefined || stats.total !== undefined}
      <!-- the watch count: burning / put out / overturned -->
      <div class="bz-grid three bz-mt">
        <div class="bf-beacon">
          <span class="bf-num" class:bf-num-hot={(stats.open ?? 0) > 0}>{stats.open ?? 0}</span>
          <span class="bf-cap">BURNING NOW</span>
        </div>
        <div class="bf-beacon">
          <span class="bf-num">{stats.ruled_30d ?? stats.ruled ?? "—"}</span>
          <span class="bf-cap">RULED · 30D</span>
        </div>
        <div class="bf-beacon">
          <span class="bf-num">{stats.appeal_flip_rate_pct_30d != null ? `${stats.appeal_flip_rate_pct_30d}%` : "—"}</span>
          <span class="bf-cap">APPEAL FLIPS · 30D</span>
        </div>
      </div>
    {/if}

    {#if rows.length === 0}
      <div class="bz-empty bz-mt">NO FIRES ON THE BORDER — a clean house, on the record.</div>
    {:else}
      <!-- the border line: every fire, burning or cold -->
      <div class="bf-border bz-mt">
        {#each rows as d, i (d.dispute_id)}
          <button class="bf-fire" data-nav style="--i:{i}"
                  onclick={() => go(`/bazar/dispute/${d.dispute_id}`)}>
            {#if isBurning(d)}
              <svg class="bf-flame" viewBox="0 0 20 24" aria-hidden="true">
                <path class="bf-flame-body"
                      d="M10 1 C 13 6, 17 8, 17 14 A 7 7 0 0 1 3 14 C 3 8, 7 6, 10 1 Z" />
                <path class="bf-flame-core"
                      d="M10 9 C 12 11.5, 14 12.5, 14 15.5 A 4 4 0 0 1 6 15.5 C 6 12.5, 8 11.5, 10 9 Z" />
              </svg>
            {:else}
              <svg class="bf-ash" viewBox="0 0 20 24" aria-hidden="true">
                <path d="M4 19 Q 10 13, 16 19 Z" />
                <line x1="3" y1="21" x2="17" y2="21" />
              </svg>
            {/if}
            <span class="bf-status bz-state-chip"
                  style="color:{isBurning(d) ? 'var(--alert)' : 'var(--dim)'}">
              {String(d.status ?? "open").toUpperCase()}
            </span>
            <span class="bf-title">{d.listing_title ?? `Dispute ${String(d.dispute_id).slice(0, 8)}`}</span>
            <span class="bf-price">{fmtMoney(d.price, d.currency)}</span>
            <span class="bf-when">{fmtTs(d.created_at ?? d.filed_at)}</span>
          </button>
        {/each}
      </div>
    {/if}
  </section>
{/if}


<p class="a11y-status" role="status" aria-live="polite">{#if err}err{/if}</p>
<style>
  /* ── the watch beacons ───────────────────────────────────────────── */
  .bf-beacon {
    display: flex; flex-direction: column; gap: 4px; align-items: center;
    border: 1px solid var(--line); border-radius: 10px; padding: 14px 10px;
    background: rgb(var(--pal-ffffff) / 0.02);
  }
  .bf-num { font-size: 19px; font-weight: 600; color: var(--dim); font-variant-numeric: tabular-nums; }
  .bf-num-hot { color: var(--alert); }
  .bf-cap { font-size: 8.5px; letter-spacing: 1.8px; color: var(--dim); }

  /* ── the border line ─────────────────────────────────────────────── */
  .bf-border { display: flex; flex-direction: column; gap: 8px; }
  .bf-fire { opacity: 1; transform: translateY(0); 
    display: grid; grid-template-columns: 28px 96px 1fr 110px 120px;
    gap: 12px; align-items: center; text-align: left;
    background: rgb(var(--pal-ffffff) / 0.02); border: 1px solid var(--line);
    border-left: 2px solid var(--line);
    border-radius: 9px; padding: 11px 14px; cursor: pointer;
    font-family: inherit; color: var(--ink);
    
    
    transition: border-color var(--silk-2) var(--silk-out);
  }
  .bf-fire:hover { border-color: rgb(var(--pal-ff5c5c) / 0.4); border-left-color: var(--alert); }

  .bf-flame { width: 20px; height: 24px; }
  .bf-flame-body {
    fill: var(--alert); opacity: 0.85;
    transform-origin: 50% 90%;
    
  }
  .bf-flame-core {
    fill: var(--bz-gold-hi);
    transform-origin: 50% 92%;
    
  }
  .bf-ash { width: 20px; height: 24px; }
  .bf-ash path { fill: rgb(var(--pal-94a3b8) / 0.35); }
  .bf-ash line { stroke: rgb(var(--pal-94a3b8) / 0.3); stroke-width: 1.4; }

  .bf-title { font-size: 12.5px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .bf-price { font-size: 12px; color: var(--bz-gold-ink); text-align: right; }
  .bf-when { font-size: 10px; color: var(--dim); text-align: right; }
  @media (max-width: 640px) {
    .bf-fire { grid-template-columns: 28px 88px 1fr; }
    .bf-price, .bf-when { display: none; }
  }

  @media (prefers-reduced-motion: reduce) {
  }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); clip-path: inset(50%); white-space: nowrap; }
</style>
