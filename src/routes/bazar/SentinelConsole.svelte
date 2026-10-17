<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // SentinelConsole — the sentinel plane (24/26 · #/bazar/sentinel)
  // ─────────────────────────────────────────────────────────────────────
  // Phase 20 rebuild — TWO changes, one doctrine:
  //
  //   1. OBSERVER MODE. The plane no longer bounces the unentered to the
  //      phone gate. The console frame renders for everyone — the ward
  //      constellation included — and only the sentinel's three live
  //      views (realms, treasury, ward reports) wait behind the veil.
  //
  //   2. THE VISIBLE WARD LAYER. The uplink panel was a bare key-value
  //      list; now the eight wards are drawn as the constellation they
  //      are (WardConstellation, anim 3/5 — the same instrument the
  //      Synod bench uses). Stars light only for wards that have
  //      genuinely reported to YOU — an idle constellation at 0/8 is the
  //      honest picture, never a pretend-green one.
  //
  // Three live views from the operator chair: all realms health-flagged,
  // the treasury projection, and the ward layer's uplink. Sentinel-gated
  // at the gateway — a non-sentinel herald gets the honest 403 and this
  // page shows exactly that.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bzToken, fmtMoney, errLine } from "../../lib/bazar.svelte";
  import ObserverVeil from "./ObserverVeil.svelte";
  import WardConstellation from "./w/WardConstellation.svelte";

  let realms = $state<Record<string, any>[]>([]);
  let treasury = $state<Record<string, any> | null>(null);
  let wards = $state<Record<string, any> | null>(null);
  let err = $state("");
  let denied = $state(false);
  let loading = $state(true);
  // OBSERVER SEAM: no token renders the plane instead of bouncing to the
  // enter gate. The three fetches below are skipped; veils fill them.
  const observer = !bzToken();

  // A ward "reporting" = its key is present and truthy in the uplink
  // payload. Gray until proven — the console never lights a ward that
  // has not spoken. The constellation has eight stars (the ward layer's
  // own count), so the lit count is capped at eight.
  const wardsReporting = $derived(
    wards ? Math.min(8, Object.values(wards).filter((v) => !!v).length) : 0);

  onMount(async () => {
    if (observer) { loading = false; return; }
    const t = bzToken()!;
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
    <button class="bz-btn ghost" data-nav onclick={() => go("/bazar")}>BACK TO THE SQUARE</button>
  </div>
{:else}
  <section class="bz-panel">
    <div class="bz-spread">
      <div>
        <h2 class="bz-title">THE SENTINEL PLANE</h2>
        <p class="bz-sub">The ward layer watches every realm: flags, treasury
          drift, deal anomalies. The chair sees all of it; the floor sees
          that the chair exists.</p>
      </div>
      <button class="bz-btn cyan" data-nav onclick={() => go("/bazar/sentinel/flags")}>THE FLAGS CABINET</button>
    </div>

    <!-- THE WARD CONSTELLATION — drawn for everyone, lit only by truth.
         Observer or quiet uplink: 0/8, honestly idle. -->
    <div class="sc-ward">
      <WardConstellation votes={wardsReporting} quorum={5} sealed={false} />
      <p class="sc-ward-caption">
        {#if observer}
          THE WARD LAYER, IDLE — eight wards watch the floor. An entered
          sentinel sees which of them are reporting right now.
        {:else if wardsReporting === 0}
          NO WARD HAS REPORTED TO YOU YET — the constellation stays gray
          on purpose. It never pretends a ward is watching when it is not.
        {:else}
          {wardsReporting} OF 8 WARDS REPORTING — lit only by live uplinks.
        {/if}
      </p>
    </div>
  </section>

  <div class="sc-grid bz-mt">
    <section class="bz-panel">
      <h3 class="bz-title" style="font-size:12px">REALMS — HEALTH-FLAGGED</h3>
      {#if observer}
        <ObserverVeil
          plane="REALM HEALTH"
          what="Every realm on the floor, flagged by open disputes and sentinel flags — the console's early-warning column."
          sees={[
            "Realms ranked by open flags and disputes, with member and deal counts",
            "One click into any realm's public page",
            "The flags cabinet — every flag the ward layer has raised",
          ]} />
      {:else if realms.length === 0}
        <div class="bz-empty">NO REALMS REPORTING — or the view is quiet tonight.</div>
      {:else}
        <div class="sc-realms bz-mt">
          {#each realms as r (r.realm_id ?? r.slug)}
            {@const heat = Math.min(1, ((r.open_flags ?? 0) + (r.open_disputes ?? 0)) / 5)}
            <button class="sc-realm" data-nav onclick={() => go(`/bazar/realm/${r.slug}`)}>
              <span class="sc-realm-name">{r.name ?? r.slug}</span>
              <span class="sc-realm-flags">
                {#if r.open_flags}<span class="bz-state-chip" style="color:var(--alert)">{r.open_flags} FLAGS</span>{/if}
                {#if r.open_disputes}<span class="bz-state-chip" style="color:var(--amber)">{r.open_disputes} DISPUTES</span>{/if}
              </span>
              <span class="sc-health" role="img"
                    aria-label={`health load ${Math.round(heat * 100)} percent`}>
                <span class="sc-health-fill"
                      style="width:{Math.max(4, heat * 100)}%; --hc:{heat > 0.5 ? 'var(--alert)' : heat > 0.2 ? 'var(--amber)' : 'var(--seal)'}"></span>
              </span>
              <span class="sc-realm-meta bz-dim">{r.member_count ?? "—"} members · {r.deal_count ?? "—"} deals</span>
            </button>
          {/each}
        </div>
      {/if}
    </section>

    <section class="bz-panel">
      <h3 class="bz-title" style="font-size:12px">TREASURY PROJECTION</h3>
      {#if observer}
        <ObserverVeil
          plane="THE TREASURY"
          what="Where the floor's tithes flow — the projection the sentinel watches for drift."
          sees={[
            "The live projection: tithes, fees, the floor's flow",
            "Drift named in numbers, not adjectives",
          ]} />
      {:else if treasury}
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
      {#if observer}
        <ObserverVeil
          plane="THE UPLINK"
          what="The ward layer's own heartbeat — which wards are watching, what they have caught."
          sees={[
            "Per-ward uplink state, live from the gateway",
            "A gray ward is an honest ward — absent, not hidden",
          ]} />
      {:else if wards}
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
  /* ── the ward constellation stage ──────────────────────────────────── */
  .sc-ward {
    margin: 4px 0 2px; padding: 10px 12px 12px;
    border: 1px dashed rgba(255, 255, 255, 0.09); border-radius: 10px;
    background: rgba(255, 255, 255, 0.015);
  }
  .sc-ward-caption {
    margin: 8px auto 0; max-width: 520px; text-align: center;
    font-size: 10.5px; letter-spacing: 0.4px; color: var(--dim); line-height: 1.6;
  }

  /* ── the three live panels ─────────────────────────────────────────── */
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
  .sc-health {
    display: block; height: 3px; border-radius: 2px;
    background: rgba(255, 255, 255, 0.06); overflow: hidden;
  }
  .sc-health-fill {
    display: block; height: 100%; border-radius: 2px;
    background: var(--hc, var(--seal)); transition: width 0.4s ease;
  }
  .sc-realm-meta { font-size: 10px; }
  .sc-honest { font-size: 10.5px; color: var(--dim); line-height: 1.6; margin: 12px 0 0; }
</style>
