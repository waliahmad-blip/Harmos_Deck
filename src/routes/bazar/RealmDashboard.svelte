<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // RealmDashboard — the owner console (19/26 · #/bazar/realm/:slug/console)
  // The realm's numbers from the owner chair: members, sealed deals,
  // tithe flow, dispute pressure. Owner-only — the gateway enforces it,
  // this page relays the denial verbatim when it comes.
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
</script>

{#if loading}
  <div class="bz-empty">OPENING THE CONSOLE…</div>
{:else if observer}
  <section class="bz-panel">
    <span class="bz-state-chip" style="color:#f59e0b">OWNER CONSOLE</span>
    <h2 class="bz-title bz-mt" style="font-size:19px">THE REALM CONSOLE</h2>
    <ObserverVeil
      plane="THE REALM CONSOLE"
      what="The owner chair of a realm: members, deals, treasury, open disputes — the realm's pulse, with the doors to the studio, the roster, and the public page."
      sees={[
        "Live counts — members, deals, open disputes, the treasury line",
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
  <section class="bz-panel">
    <div class="bz-spread">
      <div>
        <span class="bz-state-chip" style="color:#f59e0b">OWNER CONSOLE</span>
        <h2 class="bz-title bz-mt" style="font-size:19px">{dash.name ?? slug}</h2>
      </div>
      <div class="bz-row">
        <button class="bz-btn cyan" data-nav onclick={() => go(`/bazar/realm/${slug}/studio`)}>STUDIO</button>
        <button class="bz-btn ghost" data-nav onclick={() => go(`/bazar/realm/${slug}`)}>PUBLIC PAGE</button>
      </div>
    </div>

    <div class="bz-grid four bz-mt">
      <div class="rd-stat"><span class="rd-num">{dash.active_members ?? dash.member_count ?? "—"}</span><span class="rd-cap">MEMBERS</span></div>
      <div class="rd-stat"><span class="rd-num">{dash.active_listings ?? "—"}</span><span class="rd-cap">LIVE LISTINGS</span></div>
      <div class="rd-stat"><span class="rd-num">{dash.deal_count ?? "—"}</span><span class="rd-cap">SEALED DEALS</span></div>
      <div class="rd-stat"><span class="rd-num">{fmtMoney(dash.fees_collected ?? dash.tithe_total, dash.currency)}</span><span class="rd-cap">TITHE FLOW</span></div>
    </div>

    <dl class="bz-mt">
      <div class="bz-kv"><dt>TITHE COVENANT</dt><dd>{dash.fee_pct != null ? `${dash.fee_pct}%` : "unarmed"}</dd></div>
      <div class="bz-kv"><dt>COVENANT ARMED</dt><dd>{dash.fee_covenant_armed ? "YES — SEALED" : "NOT YET"}</dd></div>
      <div class="bz-kv"><dt>OPEN DISPUTES</dt><dd>{dash.open_disputes ?? 0}</dd></div>
      <div class="bz-kv"><dt>APPEAL FLIP RATE (30D)</dt><dd>{dash.appeal_flip_rate_pct_30d != null ? `${dash.appeal_flip_rate_pct_30d}%` : "—"}</dd></div>
      <div class="bz-kv"><dt>FOUNDED</dt><dd>{fmtTs(dash.created_at)}</dd></div>
    </dl>
  </section>

  <div class="bz-grid two bz-mt">
    <button class="rd-door" data-nav onclick={() => go(`/bazar/realm/${slug}/roster`)}>
      <b>THE ROSTER</b><span>members · moderators · remove · reinstate · verify notes</span>
    </button>
    <button class="rd-door" data-nav onclick={() => go(`/bazar/realm/${slug}/disputes`)}>
      <b>DISPUTE MONITOR</b><span>every dispute touching your realm, watched</span>
    </button>
    <button class="rd-door" data-nav onclick={() => go(`/bazar/realm/${slug}/studio`)}>
      <b>REALM STUDIO</b><span>rules · branding · the tithe covenant</span>
    </button>
    <button class="rd-door" data-nav onclick={() => go(`/bazar/realm/${slug}/widgets`)}>
      <b>EMBED BADGES</b><span>carry the realm's trust to any site</span>
    </button>
  </div>
{/if}

<style>
  .rd-stat {
    display: flex; flex-direction: column; gap: 4px; align-items: center;
    border: 1px solid var(--line); border-radius: 10px; padding: 16px 10px;
    background: rgba(255, 255, 255, 0.02);
  }
  .rd-num { font-size: 20px; font-weight: 600; color: #f5c66b; font-variant-numeric: tabular-nums; }
  .rd-cap { font-size: 8.5px; letter-spacing: 1.8px; color: var(--dim); }
  .rd-door {
    display: flex; flex-direction: column; gap: 6px; text-align: left;
    background: rgba(255, 255, 255, 0.02); border: 1px solid var(--line);
    border-radius: 10px; padding: 16px; cursor: pointer; font-family: inherit;
    transition: border-color 0.2s, transform 0.15s;
  }
  .rd-door:hover { border-color: rgba(245, 158, 11, 0.4); transform: translateX(3px); }
  .rd-door b { color: var(--ink); font-size: 11px; letter-spacing: 2px; }
  .rd-door span { color: var(--dim); font-size: 10.5px; }
</style>
