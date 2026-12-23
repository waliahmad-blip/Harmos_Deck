<script lang="ts">
  import CapabilityConsole from "../../components/CapabilityConsole.svelte";

  // ═════════════════════════════════════════════════════════════════════
  // RealmDashboard — 6.2A "The Survey Map" (19/26 · #/bazar/realm/:slug/console)
  // The owner console as a surveyed territory: contour lines underfoot,
  // each live count a survey stake planted with its numbered flag, and
  // the doors out (roster, monitor, studio, widgets) read as compass
  // bearings in the map legend.
  // Motifs unique to this screen: contour lines, survey stakes with
  // number flags, bearing entries. No radar sweep, no orbital rings —
  // this is land survey, not instruments.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bzToken, fmtMoney, fmtTs, errLine } from "../../lib/bazar.svelte";
  import ObserverVeil from "./ObserverVeil.svelte";

  let { slug }: { slug: string } = $props();

  let dash = $state<Record<string, any> | null>(null);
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
      dash = await gateway.bazar.realmDashboard(t, slug);
    } catch (e) {
      err = errLine(e);
      denied = (e as { status?: number }).status === 403;
    } finally {
      loading = false;
    }
  });

  const stakes = $derived.by(() => {
    if (!dash) return [] as { num: string; cap: string }[];
    return [
      { num: String(dash.active_members ?? dash.member_count ?? "—"), cap: "MEMBERS" },
      { num: String(dash.active_listings ?? "—"), cap: "LIVE LISTINGS" },
      { num: String(dash.deal_count ?? "—"), cap: "SEALED DEALS" },
      { num: fmtMoney(dash.fees_collected ?? dash.tithe_total, dash.currency), cap: "TITHE FLOW" },
    ];
  });

  // The legend: four doors, four fixed bearings off the owner's chair.
  const bearings = $derived([
    { deg: "040°", name: "THE ROSTER", hint: "members · moderators · remove · reinstate · verify notes",
      dest: `/bazar/realm/${slug}/roster` },
    { deg: "130°", name: "DISPUTE MONITOR", hint: "every dispute touching your realm, watched",
      dest: `/bazar/realm/${slug}/disputes` },
    { deg: "220°", name: "REALM STUDIO", hint: "rules · branding · the tithe covenant",
      dest: `/bazar/realm/${slug}/studio` },
    { deg: "310°", name: "EMBED BADGES", hint: "carry the realm's trust to any site",
      dest: `/bazar/realm/${slug}/widgets` },
  ]);
</script>

{#if loading}
  <div class="bz-empty">OPENING THE CONSOLE…</div>
{:else if observer}
  <section class="bz-panel">
    <span class="bz-state-chip" style="color:var(--bz-gold)">OWNER CONSOLE</span>
    <h2 class="bz-title bz-mt" style="font-size:19px">THE REALM CONSOLE</h2>
<p class="harmos-plain-sub" data-plain-subtitle="1">Latest listings, active deals, and member highlights.</p>

    <ObserverVeil
      plane="THE REALM CONSOLE"
      what="The owner chair of a realm: members, deals, treasury, open disputes: the realm's pulse, with the doors to the studio, the roster, and the public page."
      sees={[
        "Live counts: members, deals, open disputes, the treasury line",
        "The doors to the studio, the roster, the widgets, the monitor",
        "Health flags the ward layer raises on your realm",
      ]} />
    <button class="bz-btn ghost" data-nav onclick={() => go(`/bazar/realm/${slug}`)}>THE PUBLIC PAGE</button>
  </section>
{:else if err}
  <div class="bz-panel">
    <div class="bz-err">
      {#if denied}<b>OWNER CHAIR ONLY.</b> {/if}{err}
    </div>
    <button class="bz-btn ghost" data-nav onclick={() => go(`/bazar/realm/${slug}`)}>THE PUBLIC PAGE</button>
  </div>
{:else if dash}
  <section class="bz-panel sv-map">
    <!-- surveyed ground: contour lines, ambience only -->
    <svg class="sv-contours" viewBox="0 0 600 300" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      <path d="M -20 240 C 120 190, 200 260, 330 210 S 520 250, 640 200" />
      <path d="M -20 200 C 110 150, 210 220, 340 170 S 530 210, 640 160" />
      <path d="M -20 160 C 100 110, 220 180, 350 130 S 540 170, 640 120" />
      <path d="M -20 120 C 90 70, 230 140, 360 90 S 550 130, 640 80" />
      <path d="M 60 320 C 140 250, 260 300, 380 250 S 540 290, 640 240" />
    </svg>

    <div class="bz-spread" style="position:relative">
      <div>
        <span class="bz-state-chip" style="color:var(--bz-gold)">OWNER CONSOLE</span>
        <h2 class="bz-title bz-mt" style="font-size:19px">{dash.name ?? slug}</h2>
      </div>
      <div class="bz-row">
        <button class="bz-btn cyan" data-nav onclick={() => go(`/bazar/realm/${slug}/studio`)}>STUDIO</button>
        <button class="bz-btn ghost" data-nav onclick={() => go(`/bazar/realm/${slug}`)}>PUBLIC PAGE</button>
      </div>
    </div>

    <!-- the stakes: each live count planted on the map -->
    <div class="sv-field">
      {#each stakes as st, i (st.cap)}
        <div class="sv-stake" style="--i:{i}">
          <span class="sv-flag"><i>{st.num}</i></span>
          <span class="sv-pole" aria-hidden="true"></span>
          <span class="sv-cap">{st.cap}</span>
        </div>
      {:else}
        <p class="eg-empty mono">No stake is recorded for this realm yet.</p>
      {/each}
    </div>

    <dl class="bz-mt" style="position:relative">
      <div class="bz-kv"><dt>TITHE COVENANT</dt><dd>{dash.fee_pct != null ? `${dash.fee_pct}%` : "unarmed"}</dd></div>
      <div class="bz-kv"><dt>COVENANT ARMED</dt><dd>{dash.fee_covenant_armed ? "YES — SEALED" : "NOT YET"}</dd></div>
      <div class="bz-kv"><dt>OPEN DISPUTES</dt><dd>{dash.open_disputes ?? 0}</dd></div>
      <div class="bz-kv"><dt>APPEAL FLIP RATE (30D)</dt><dd>{dash.appeal_flip_rate_pct_30d != null ? `${dash.appeal_flip_rate_pct_30d}%` : "—"}</dd></div>
      <div class="bz-kv"><dt>FOUNDED</dt><dd>{fmtTs(dash.created_at)}</dd></div>
    </dl>
  </section>

  <!-- the legend: four bearings off the owner's chair -->
  <section class="bz-panel bz-mt">
    <h3 class="bz-title" style="font-size:12px">THE LEGEND — BEARINGS FROM THIS CHAIR</h3>
    <div class="sv-legend bz-mt">
      {#each bearings as b (b.dest)}
        <button class="sv-bearing" data-nav onclick={() => go(b.dest)}>
          <svg class="sv-needle" viewBox="0 0 24 24" style="transform:rotate({b.deg})" aria-hidden="true">
            <path d="M12 3 L15 13 L12 11 L9 13 Z" />
          </svg>
          <span class="sv-deg">{b.deg}</span>
          <span class="sv-bbody"><b>{b.name}</b><span>{b.hint}</span></span>
        </button>
      {/each}
    </div>
  </section>
{/if}

<CapabilityConsole />


<p class="a11y-status" role="status" aria-live="polite">{#if err}err{/if}</p>
<style>
  .sv-map { position: relative; overflow: hidden; }
  .sv-contours {
    position: absolute; inset: 0; width: 100%; height: 100%;
    pointer-events: none;
  }
  .sv-contours path {
    fill: none; stroke: var(--bz-gold-ghost); stroke-width: 1;
    stroke-dasharray: 1 6; stroke-linecap: round;
  }

  /* ── survey stakes ───────────────────────────────────────────────── */
  .sv-field {
    position: relative; display: grid; grid-template-columns: repeat(4, 1fr);
    gap: 12px; margin-top: 20px;
  }
  @media (max-width: 720px) { .sv-field { grid-template-columns: repeat(2, 1fr); } }
  .sv-stake { transform: translateY(0);    opacity: 1; 
    display: flex; flex-direction: column; align-items: center; gap: 0;
    
    
  }
  .sv-flag {
    display: grid; place-items: center; min-width: 64px; padding: 8px 10px;
    background: linear-gradient(135deg, rgb(var(--pal-ffffff) / 0.16), rgb(var(--pal-ffffff) / 0.05));
    border: 1px solid var(--bz-gold-line);
    clip-path: polygon(0 0, 100% 0, 100% 70%, 88% 100%, 0 100%);
    border-radius: 4px;
  }
  .sv-flag i {
    font-style: normal; font-family: var(--font-mono);
    font-size: 16px; font-weight: 700; color: var(--bz-gold-ink);
    font-variant-numeric: tabular-nums;
  }
  .sv-pole { width: 1.5px; height: 22px; background: var(--bz-gold-line); }
  .sv-cap { font-size: 8px; letter-spacing: 1.8px; color: var(--dim); margin-top: 6px; }

  /* ── the legend bearings ─────────────────────────────────────────── */
  .sv-legend { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  @media (max-width: 720px) { .sv-legend { grid-template-columns: 1fr; } }
  .sv-bearing {
    display: flex; align-items: center; gap: 12px; text-align: left;
    background: rgb(var(--pal-ffffff) / 0.02); border: 1px solid var(--line);
    border-radius: 10px; padding: 13px 16px; cursor: pointer;
    font-family: inherit;
    transition: border-color var(--silk-2) var(--silk-out),
                transform var(--silk-2) var(--silk-out);
  }
  .sv-bearing:hover { border-color: var(--bz-gold-line); transform: translateX(3px); }
  .sv-needle { width: 20px; height: 20px; flex: none; }
  .sv-needle path { fill: var(--bz-gold); }
  .sv-deg {
    font-family: var(--font-mono); font-size: 10px; color: var(--bz-gold-lo);
    letter-spacing: 1px; flex: none; width: 34px;
  }
  .sv-bbody { display: flex; flex-direction: column; gap: 3px; }
  .sv-bbody b { color: var(--ink); font-size: 10.5px; letter-spacing: 2px; }
  .sv-bbody span { color: var(--dim); font-size: 10px; }

  @media (prefers-reduced-motion: reduce) {
    .sv-bearing { transition: none; }
  }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); clip-path: inset(50%); white-space: nowrap; }

  .eg-empty { margin: 8px 0; padding: 10px 12px; border-radius: 8px;
    border: 1px dashed var(--line); font-size: 9px; line-height: 1.55;
    color: var(--ink-faint); text-align: center; }
</style>
