<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // SentinelConsole - 7.1A "The Warden's Desk" (24/26 · #/bazar/sentinel)
  // ─────────────────────────────────────────────────────────────────────
  // The sentinel plane as the warden's desk at night: three drawers -
  // realm health, the treasury, the ward uplink - each sliding open
  // under its pull handle, and the eight masks (W7) standing on the
  // desktop, lit only by wards that have genuinely reported to YOU.
  //
  // OBSERVER MODE kept: the frame renders for everyone; the three live
  // views wait behind the veil. An idle desk at 0/8 is the honest
  // picture, never a pretend-green one.
  //
  // Motifs unique to this screen: desk drawers with pull handles. No
  // lamps, no lanterns - the warden works by the masks' light.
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
  // payload. Gray until proven - the console never lights a ward that
  // has not spoken.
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
      sees the door, not the files - that is the plane working.</p>
    <button class="bz-btn ghost" data-nav onclick={() => go("/bazar")}>BACK TO THE SQUARE</button>
  </div>
{:else}
  <section class="bz-panel">
    <div class="bz-spread">
      <div>
        <h2 class="bz-title">THE WARDEN'S DESK</h2>
<p class="harmos-plain-sub" data-plain-subtitle="1">Scam alerts, flagged activity, and account protections for Notary.</p>

        <p class="bz-sub">The ward layer watches every realm: flags, treasury
          drift, deal anomalies. The chair sees all of it; the floor sees
          that the chair exists.</p>
      </div>
      <button class="bz-btn cyan" data-nav onclick={() => go("/bazar/sentinel/flags")}>THE FLAGS CABINET</button>
    </div>

    <!-- THE EIGHT MASKS on the desktop - drawn for everyone, lit only
         by truth. Observer or quiet uplink: 0/8, honestly idle. -->
    <div class="wd-masks">
      <WardConstellation votes={wardsReporting} quorum={5} sealed={false} />
      <p class="wd-masks-caption">
        {#if observer}
          THE WARD LAYER, IDLE - eight masks watch the floor. An entered
          sentinel sees which of them are reporting right now.
        {:else if wardsReporting === 0}
          NO WARD HAS REPORTED TO YOU YET - the masks stay gray
          on purpose. They never pretend a ward is watching when it is not.
        {:else}
          {wardsReporting} OF 8 WARDS REPORTING - lit only by live uplinks.
        {/if}
      </p>
    </div>
  </section>

  <div class="wd-grid bz-mt">
    <section class="bz-panel wd-drawer" style="--i:0">
      <div class="wd-pull" aria-hidden="true"><span></span></div>
      <h3 class="bz-title" style="font-size:12px">REALMS - HEALTH-FLAGGED</h3>
      {#if observer}
        <ObserverVeil
          plane="REALM HEALTH"
          what="Every realm on the floor, flagged by open disputes and sentinel flags: the console's early-warning column."
          sees={[
            "Realms ranked by open flags and disputes, with member and deal counts",
            "One click into any realm's public page",
            "The flags cabinet: every flag the ward layer has raised",
          ]} />
      {:else if realms.length === 0}
        <div class="bz-empty">NO REALMS REPORTING - or the view is quiet tonight.</div>
      {:else}
        <div class="wd-realms bz-mt">
          {#each realms as r (r.realm_id ?? r.slug)}
            {@const heat = Math.min(1, ((r.open_flags ?? 0) + (r.open_disputes ?? 0)) / 5)}
            <button class="wd-realm" data-nav onclick={() => go(`/bazar/realm/${r.slug}`)}>
              <span class="wd-realm-name">{r.name ?? r.slug}</span>
              <span class="wd-realm-flags">
                {#if r.open_flags}<span class="bz-state-chip" style="color:var(--alert)">{r.open_flags} FLAGS</span>{/if}
                {#if r.open_disputes}<span class="bz-state-chip" style="color:var(--amber)">{r.open_disputes} DISPUTES</span>{/if}
              </span>
              <span class="wd-health" role="img"
                    aria-label={`health load ${Math.round(heat * 100)} percent`}>
                <span class="wd-health-fill"
                      style="width:{Math.max(4, heat * 100)}%; --hc:{heat > 0.5 ? 'var(--alert)' : heat > 0.2 ? 'var(--amber)' : 'var(--seal)'}"></span>
              </span>
              <span class="wd-realm-meta bz-dim">{r.member_count ?? "-"} members · {r.deal_count ?? "-"} deals</span>
            </button>
          {:else}
      <div class="hx-empty mono">NO REALMS SERVED</div>
    {/each}
        </div>
      {/if}
    </section>

    <section class="bz-panel wd-drawer" style="--i:1">
      <div class="wd-pull" aria-hidden="true"><span></span></div>
      <h3 class="bz-title" style="font-size:12px">TREASURY PROJECTION</h3>
      {#if observer}
        <ObserverVeil
          plane="THE TREASURY"
          what="Where the floor's tithes flow: the projection the sentinel watches for drift."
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

    <section class="bz-panel wd-drawer" style="--i:2">
      <div class="wd-pull" aria-hidden="true"><span></span></div>
      <h3 class="bz-title" style="font-size:12px">WARD LAYER UPLINK</h3>
      {#if observer}
        <ObserverVeil
          plane="THE UPLINK"
          what="The ward layer's own heartbeat: which wards are watching, what they have caught."
          sees={[
            "Per-ward uplink state, live from the gateway",
            "A gray ward is an honest ward: absent, not hidden",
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
        <p class="wd-honest">Where a ward has not reported yet the number reads gray
          on purpose - the console never pretends a ward is watching when it is not.</p>
      {:else}
        <div class="bz-empty">NO UPLINK - honest gray, not pretend green.</div>
      {/if}
    </section>
  </div>
{/if}


<p class="a11y-status" role="status" aria-live="polite">{#if err}err{/if}</p>
<style>
  /* ── the masks on the desktop ────────────────────────────────────── */
  .wd-masks {
    margin: 4px 0 2px; padding: 10px 12px 12px;
    border: 1px dashed rgb(var(--pal-ffffff) / 0.09); border-radius: 10px;
    background: rgb(var(--pal-ffffff) / 0.015);
  }
  .wd-masks-caption {
    margin: 8px 0 0; text-align: center;
    font-size: 10.5px; letter-spacing: 0.4px; color: var(--dim); line-height: 1.6;
  }

  /* ── the three drawers ───────────────────────────────────────────── */
  .wd-grid { display: grid; grid-template-columns: 1.4fr 1fr 1fr; gap: 16px; }
  @media (max-width: 1000px) { .wd-grid { grid-template-columns: 1fr; } }
  .wd-drawer { transform: translateY(0);    opacity: 1; 
    
    
  }
  .wd-pull {
    display: flex; justify-content: center; margin: -4px 0 10px;
  }
  .wd-pull span {
    width: 52px; height: 7px; border-radius: 4px;
    border: 1px solid var(--bz-gold-faint);
    background: rgb(var(--pal-ffffff) / 0.05);
    box-shadow: 0 2px 4px rgb(var(--pal-000000) / 0.5);
  }

  /* ── realm watch rows ────────────────────────────────────────────── */
  .wd-realms { display: flex; flex-direction: column; gap: 8px; }
  .wd-realm {
    display: flex; flex-direction: column; gap: 6px; text-align: left;
    background: rgb(var(--pal-ffffff) / 0.02); border: 1px solid var(--line);
    border-radius: 9px; padding: 12px 14px; cursor: pointer;
    font-family: inherit; color: var(--ink);
    transition: border-color var(--silk-2) var(--silk-out);
  }
  .wd-realm:hover { border-color: var(--bz-gold-line); }
  .wd-realm-name { font-size: 12.5px; font-weight: 500; }
  .wd-realm-flags { display: flex; gap: 6px; flex-wrap: wrap; }
  .wd-health {
    display: block; height: 3px; border-radius: 2px;
    background: rgb(var(--pal-ffffff) / 0.06); overflow: hidden;
  }
  .wd-health-fill {
    display: block; height: 100%; border-radius: 2px;
    background: var(--hc, var(--seal));
    transition: width var(--silk-3) var(--silk-out);
  }
  .wd-realm-meta { font-size: 10px; }
  .wd-honest { font-size: 10.5px; color: var(--dim); line-height: 1.6; margin: 12px 0 0; }

  @media (prefers-reduced-motion: reduce) {
    .wd-realm, .wd-health-fill { transition: none; }
  }
  /* ── honest empty state ── */
  .hx-empty { display:flex; align-items:center; justify-content:center; gap:7px;
    padding:16px 10px; font-size:8.5px; letter-spacing:0.18em; text-align:center;
    color:rgba(122,160,210,0.55); border:1px dashed rgba(122,160,210,0.22); border-radius:7px;
    background:repeating-linear-gradient(135deg, rgba(122,160,210,0.035) 0 6px, transparent 6px 12px); }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); clip-path: inset(50%); white-space: nowrap; }
</style>
