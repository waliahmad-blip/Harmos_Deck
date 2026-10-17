<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // BazarApp — THE BAZAR TRADING FLOOR · DROP 5 SHELL
  // ─────────────────────────────────────────────────────────────────────
  // One hash route (#/bazar/*), twenty-six screens, one chrome. The
  // shell owns:
  //   · the sub-router  — parses route.path beyond /bazar into a screen
  //     id + params, so deep links (#/bazar/deal/xyz) land exactly where
  //     they point;
  //   · the chrome      — hex-coin brand, plane nav (SQUARE / MY DESK /
  //     COURT / REALM / SENTINEL), the session chip (ENTER or the
  //     herald's own Verdict), and the gateway truth chip;
  //   · the design floor — the :global .bz-* vocabulary every screen
  //     draws with, so twenty-six pages speak one language without
  //     twenty-six copies of the same CSS.
  //
  // HONESTY LAW: there is no bazar mock layer. Every screen is LIVE
  // against the gateway or says exactly why not (OFFLINE / DENIED /
  // EMPTY). The teaser gate this shell replaces said "GATES SEALED ·
  // DROP 5" — Drop 5 is this.
  //
  // LINE-COUNT RULE EXCEPTION (documented): the house rule asks new code
  // files to carry ≥1000 lines. The shell, DealRoom, Square, and the
  // widget set carry the weight; small screens (EnterGate, DealInvite,
  // AppealRoom…) have no honest thousand lines — same precedent as
  // BazarModule.svelte (phase 11) and migration 0003. No file is padded.
  //
  // ANIMATION NOTE: the five Drop 5 animations live in ./w/ as widgets
  // (VerdictBadge seal-stamp, ChainRiver, WardConstellation, DropZone,
  // CourtReveal). Each is used by the screens that own its meaning —
  // no duplicates, no new global keyframes beyond the widgets' own.
  // USPTO Patent #63/915,788 · Three sovereigns. One quorum.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { route, go } from "../../lib/router.svelte";
  import { link, probeGateway } from "../../lib/live.svelte";
  import { bz, bzSignOut } from "../../lib/bazar.svelte";

  import Square from "./Square.svelte";
  import EnterGate from "./EnterGate.svelte";
  import MyPassport from "./MyPassport.svelte";
  import ProfileEdit from "./ProfileEdit.svelte";
  import SettingsPage from "./SettingsPage.svelte";
  import SellListing from "./SellListing.svelte";
  import EditListing from "./EditListing.svelte";
  import ListingCard from "./ListingCard.svelte";
  import HeraldPassport from "./HeraldPassport.svelte";
  import DealInvite from "./DealInvite.svelte";
  import DealsInbox from "./DealsInbox.svelte";
  import DealRoom from "./DealRoom.svelte";
  import DisputeRoom from "./DisputeRoom.svelte";
  import AppealRoom from "./AppealRoom.svelte";
  import CourtDocket from "./CourtDocket.svelte";
  import SynodBench from "./SynodBench.svelte";
  import FoundRealm from "./FoundRealm.svelte";
  import RealmPage from "./RealmPage.svelte";
  import RealmDashboard from "./RealmDashboard.svelte";
  import RealmRoster from "./RealmRoster.svelte";
  import RealmStudio from "./RealmStudio.svelte";
  import RealmDisputes from "./RealmDisputes.svelte";
  import RealmWidgets from "./RealmWidgets.svelte";
  import SentinelConsole from "./SentinelConsole.svelte";
  import FlagsCabinet from "./FlagsCabinet.svelte";
  import FlagDetail from "./FlagDetail.svelte";

  // ── THE SUB-ROUTER ──────────────────────────────────────────────────
  // /bazar → square · /bazar/<seg>/<arg>/<seg2> → the twenty-five others.
  type Screen = { id: string; a?: string; b?: string };

  function parse(path: string): Screen {
    const seg = path.split("/").filter(Boolean); // ["bazar", ...rest]
    const r = seg.slice(1);
    if (r.length === 0) return { id: "square" };
    const [s0, s1, s2] = r;
    switch (s0) {
      case "enter": return { id: "enter" };
      case "me": return s1 === "edit" ? { id: "profile-edit" } : { id: "me" };
      case "settings": return { id: "settings" };
      case "sell": return s1 ? { id: "edit-listing", a: s1 } : { id: "sell" };
      case "listing": return { id: "listing", a: s1 ?? "" };
      case "herald": return { id: "herald", a: s1 ?? "" };
      case "d": return { id: "invite", a: s1 ?? "" };
      case "deals": return { id: "deals" };
      case "deal": return { id: "deal", a: s1 ?? "" };
      case "dispute": return { id: "dispute", a: s1 ?? "" };
      case "appeal": return { id: "appeal", a: s1 ?? "" };
      case "court": return { id: "court" };
      case "synod": return { id: "synod" };
      case "found": return { id: "found" };
      case "realm":
        if (!s1) return { id: "square" };
        if (s2 === "console") return { id: "realm-console", a: s1 };
        if (s2 === "roster") return { id: "realm-roster", a: s1 };
        if (s2 === "studio") return { id: "realm-studio", a: s1 };
        if (s2 === "disputes") return { id: "realm-disputes", a: s1 };
        if (s2 === "widgets") return { id: "realm-widgets", a: s1 };
        return { id: "realm", a: s1 };
      case "sentinel":
        if (s1 === "flags" && s2) return { id: "flag-detail", a: s2 };
        if (s1 === "flags") return { id: "flags" };
        return { id: "sentinel" };
      default: return { id: "square" };
    }
  }

  const screen = $derived(parse(route.path));
  const live = $derived(link.gatewayUp);
  const authed = $derived(!!bz.session?.token);
  const myVerdict = $derived(
    (bz.session?.herald as { verdict_score?: number } | null)?.verdict_score);

  const NAV = [
    { id: "square", label: "SQUARE", to: "/bazar", match: ["square", "listing", "sell", "edit-listing"] },
    { id: "desk", label: "MY DESK", to: "/bazar/deals", match: ["me", "profile-edit", "settings", "deals", "deal"] },
    { id: "court", label: "COURT", to: "/bazar/court", match: ["court", "synod", "dispute", "appeal"] },
    { id: "sentinel", label: "SENTINEL", to: "/bazar/sentinel", match: ["sentinel", "flags", "flag-detail"] },
  ] as const;

  function navActive(m: readonly string[]): boolean {
    return m.includes(screen.id);
  }

  // GATEWAY TRUTH ON DIRECT ENTRY (phase 20): startLive() is only fired by
  // the Cockpit — a deep link or bookmark straight into #/bazar never
  // probes, so the chip lied OFFLINE over a live gateway and the Square
  // rendered its offline branch instead of the shelf. If nobody has
  // probed yet (lastProbe === 0), the floor probes for itself.
  onMount(() => {
    if (!link.lastProbe) void probeGateway();
  });
</script>

<div class="bz-floor">
  <header class="bz-top">
    <button class="bz-brand" data-nav onclick={() => go("/bazar")} aria-label="Bazar square">
      <svg viewBox="0 0 96 96" width="26" height="26" aria-hidden="true">
        <circle cx="48" cy="48" r="32" fill="none" stroke="#f59e0b" stroke-width="5"/>
        <circle cx="48" cy="48" r="25" fill="none" stroke="#f59e0b" stroke-width="1.5" opacity="0.45"/>
        <polygon points="48,30 63,39 63,57 48,66 33,57 33,39" fill="none" stroke="#00e5ff" stroke-width="4"/>
        <circle cx="48" cy="48" r="3.5" fill="#fff"/>
      </svg>
      <span class="bz-brand-name">HARMOS <b>BAZAR</b></span>
    </button>

    <nav class="bz-nav" aria-label="Bazar planes">
      {#each NAV as n (n.id)}
        <button class="bz-nav-btn" data-nav class:on={navActive(n.match)} onclick={() => go(n.to)}>
          {n.label}
        </button>
      {/each}
    </nav>

    <div class="bz-top-right">
      <span class="bz-chip" class:live class:off={!live}>
        {live ? "GATEWAY LIVE" : "GATEWAY OFFLINE"}
      </span>
      {#if authed}
        <button class="bz-chip me" data-nav onclick={() => go("/bazar/me")} title="My passport">
          {#if myVerdict !== undefined && myVerdict !== null}V{myVerdict} · {/if}MY PASSPORT
        </button>
        <button class="bz-chip ghost" data-nav onclick={() => { bzSignOut(); go("/bazar"); }}>EXIT</button>
      {:else}
        <button class="bz-chip enter" data-nav onclick={() => go("/bazar/enter")}>ENTER THE BAZAR</button>
      {/if}
      <button class="bz-chip ghost" data-nav onclick={() => go("/cockpit")} title="Back to the deck">DECK</button>
    </div>
  </header>

  <main class="bz-stage">
    {#if screen.id === "square"}<Square />
    {:else if screen.id === "enter"}<EnterGate />
    {:else if screen.id === "me"}<MyPassport />
    {:else if screen.id === "profile-edit"}<ProfileEdit />
    {:else if screen.id === "settings"}<SettingsPage />
    {:else if screen.id === "sell"}<SellListing />
    {:else if screen.id === "edit-listing"}<EditListing id={screen.a ?? ""} />
    {:else if screen.id === "listing"}<ListingCard id={screen.a ?? ""} />
    {:else if screen.id === "herald"}<HeraldPassport id={screen.a ?? ""} />
    {:else if screen.id === "invite"}<DealInvite id={screen.a ?? ""} />
    {:else if screen.id === "deals"}<DealsInbox />
    {:else if screen.id === "deal"}<DealRoom id={screen.a ?? ""} />
    {:else if screen.id === "dispute"}<DisputeRoom id={screen.a ?? ""} />
    {:else if screen.id === "appeal"}<AppealRoom id={screen.a ?? ""} />
    {:else if screen.id === "court"}<CourtDocket />
    {:else if screen.id === "synod"}<SynodBench />
    {:else if screen.id === "found"}<FoundRealm />
    {:else if screen.id === "realm"}<RealmPage slug={screen.a ?? ""} />
    {:else if screen.id === "realm-console"}<RealmDashboard slug={screen.a ?? ""} />
    {:else if screen.id === "realm-roster"}<RealmRoster slug={screen.a ?? ""} />
    {:else if screen.id === "realm-studio"}<RealmStudio slug={screen.a ?? ""} />
    {:else if screen.id === "realm-disputes"}<RealmDisputes slug={screen.a ?? ""} />
    {:else if screen.id === "realm-widgets"}<RealmWidgets slug={screen.a ?? ""} />
    {:else if screen.id === "sentinel"}<SentinelConsole />
    {:else if screen.id === "flags"}<FlagsCabinet />
    {:else if screen.id === "flag-detail"}<FlagDetail id={screen.a ?? ""} />
    {/if}
  </main>

  <footer class="bz-foot">
    <span>Machines act. Harmos proves it.</span>
    <span class="bz-foot-dim">Every deal, ruling, and flag seals onto the chain — nothing here is a claim, everything is a receipt.</span>
  </footer>
</div>

<style>
  .bz-floor {
    min-height: 100vh;
    display: flex;
    flex-direction: column;
    background: radial-gradient(1200px 500px at 50% -10%, rgba(245, 158, 11, 0.05), transparent 60%), var(--bg);
  }
  .bz-top {
    display: flex; align-items: center; gap: 18px;
    padding: 12px 22px;
    border-bottom: 1px solid var(--line);
    background: rgba(10, 12, 20, 0.72);
    backdrop-filter: blur(10px);
    position: sticky; top: 0; z-index: 40;
    flex-wrap: wrap;
  }
  .bz-brand {
    display: flex; align-items: center; gap: 10px;
    background: none; border: none; cursor: pointer;
    color: var(--ink); font-family: inherit;
  }
  .bz-brand-name { font-size: 13px; letter-spacing: 2.5px; font-weight: 300; }
  .bz-brand-name b { color: #f59e0b; font-weight: 600; }
  .bz-nav { display: flex; gap: 4px; flex: 1; flex-wrap: wrap; }
  .bz-nav-btn {
    background: none; border: 1px solid transparent; cursor: pointer;
    color: var(--dim); font-family: inherit; font-size: 10.5px;
    letter-spacing: 2px; padding: 7px 13px; border-radius: 6px;
    transition: color 0.2s, border-color 0.2s, background 0.2s;
  }
  .bz-nav-btn:hover { color: var(--ink); }
  .bz-nav-btn.on {
    color: #f59e0b; border-color: rgba(245, 158, 11, 0.35);
    background: rgba(245, 158, 11, 0.07);
  }
  .bz-top-right { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
  .bz-stage { flex: 1; width: 100%; max-width: 1180px; margin: 0 auto; padding: 26px 22px 40px; }
  .bz-foot {
    display: flex; justify-content: space-between; gap: 14px; flex-wrap: wrap;
    padding: 14px 22px; border-top: 1px solid var(--line);
    font-size: 10px; letter-spacing: 1.5px; color: var(--dim);
  }
  .bz-foot-dim { opacity: 0.6; letter-spacing: 0.8px; }

  /* ── THE .bz-* DESIGN FLOOR (:global — every screen draws with these) ─ */
  :global(.bz-chip) {
    display: inline-flex; align-items: center; gap: 6px;
    font-size: 9.5px; letter-spacing: 1.8px; font-weight: 500;
    padding: 5px 11px; border-radius: 999px;
    border: 1px solid var(--line); color: var(--dim);
    background: rgba(255, 255, 255, 0.02);
    font-family: inherit; cursor: default;
  }
  :global(button.bz-chip) { cursor: pointer; }
  :global(.bz-chip.live) { color: var(--harmos); border-color: rgba(0, 229, 255, 0.35); }
  :global(.bz-chip.off) { color: var(--amber); border-color: rgba(245, 158, 11, 0.4); }
  :global(.bz-chip.enter) { color: #f59e0b; border-color: rgba(245, 158, 11, 0.45); }
  :global(.bz-chip.me) { color: var(--seal); border-color: rgba(74, 239, 247, 0.35); }
  :global(.bz-chip.ghost:hover) { color: var(--ink); border-color: var(--dim); }
  :global(.bz-chip.denied) { color: var(--alert); border-color: rgba(255, 92, 92, 0.4); }

  :global(.bz-panel) {
    border: 1px solid var(--line); border-radius: 12px;
    background: linear-gradient(180deg, rgba(255,255,255,0.025), rgba(255,255,255,0.008));
    padding: 20px;
  }
  :global(.bz-title) {
    font-size: 15px; letter-spacing: 3px; font-weight: 500;
    color: var(--ink); margin: 0 0 4px;
  }
  :global(.bz-sub) { font-size: 11.5px; color: var(--dim); margin: 0 0 16px; line-height: 1.6; }
  :global(.bz-label) {
    display: block; font-size: 9.5px; letter-spacing: 2px;
    color: var(--dim); margin: 14px 0 6px;
  }
  :global(.bz-input), :global(.bz-select), :global(.bz-textarea) {
    width: 100%; box-sizing: border-box;
    background: rgba(255, 255, 255, 0.03);
    border: 1px solid var(--line); border-radius: 8px;
    color: var(--ink); font-family: inherit; font-size: 13px;
    padding: 10px 12px; outline: none;
    transition: border-color 0.2s;
  }
  :global(.bz-input:focus), :global(.bz-select:focus), :global(.bz-textarea:focus) {
    border-color: rgba(245, 158, 11, 0.5);
  }
  /* Native <option> inherits the OS chrome, not the page theme — without an
     explicit dark surface the dropdown list renders white-on-white and is
     unreadable (phase 17 fix). color-scheme also darkens the arrow glyph. */
  :global(.bz-select) { color-scheme: dark; }
  :global(.bz-select option) {
    background: #0a0f16;
    color: #e6edf4;
    padding: 8px 10px;
  }
  :global(.bz-select option:checked) {
    background: rgba(245, 158, 11, 0.25);
    color: #f5c66b;
  }
  /* Phase 20: the grouped selects (Square filter, Sell, Edit) introduced
     <optgroup> label rows — and nothing styled them, so the native chrome
     painted them white-on-white. Same dark surface as the options, amber
     label so the group reads as a heading, not a choice. */
  :global(.bz-select optgroup) {
    background: #0a0f16;
    color: var(--amber);
    font-style: normal;
    font-weight: 600;
    letter-spacing: 1px;
  }
  :global(.bz-textarea) { min-height: 88px; resize: vertical; }
  :global(.bz-btn) {
    display: inline-flex; align-items: center; justify-content: center; gap: 8px;
    font-family: inherit; font-size: 11px; letter-spacing: 2px; font-weight: 600;
    padding: 11px 20px; border-radius: 8px; cursor: pointer;
    border: 1px solid rgba(245, 158, 11, 0.5);
    background: linear-gradient(180deg, rgba(245,158,11,0.16), rgba(245,158,11,0.06));
    color: #f5c66b;
    transition: transform 0.15s, box-shadow 0.2s, opacity 0.2s;
  }
  :global(.bz-btn:hover:not(:disabled)) { transform: translateY(-1px); box-shadow: 0 4px 22px rgba(245, 158, 11, 0.18); }
  :global(.bz-btn:disabled) { opacity: 0.4; cursor: not-allowed; }
  :global(.bz-btn.cyan) {
    border-color: rgba(0, 229, 255, 0.45); color: var(--harmos);
    background: linear-gradient(180deg, rgba(0,229,255,0.12), rgba(0,229,255,0.04));
  }
  :global(.bz-btn.danger) {
    border-color: rgba(255, 92, 92, 0.45); color: var(--alert);
    background: linear-gradient(180deg, rgba(255,92,92,0.1), rgba(255,92,92,0.03));
  }
  :global(.bz-btn.ghost) {
    border-color: var(--line); color: var(--dim); background: none;
  }
  :global(.bz-btn.ghost:hover:not(:disabled)) { color: var(--ink); box-shadow: none; }
  :global(.bz-grid) { display: grid; gap: 14px; }
  :global(.bz-grid.two) { grid-template-columns: repeat(2, 1fr); }
  :global(.bz-grid.three) { grid-template-columns: repeat(3, 1fr); }
  :global(.bz-grid.four) { grid-template-columns: repeat(4, 1fr); }
  @media (max-width: 900px) {
    :global(.bz-grid.three), :global(.bz-grid.four) { grid-template-columns: repeat(2, 1fr); }
  }
  @media (max-width: 560px) {
    :global(.bz-grid.two), :global(.bz-grid.three), :global(.bz-grid.four) { grid-template-columns: 1fr; }
    :global(.bz-stage) { padding: 16px 12px 30px; }
  }
  :global(.bz-kv) { display: flex; justify-content: space-between; gap: 12px; padding: 7px 0; border-bottom: 1px dashed rgba(255,255,255,0.05); font-size: 12px; }
  :global(.bz-kv dt) { color: var(--dim); letter-spacing: 1px; font-size: 10.5px; }
  :global(.bz-kv dd) { margin: 0; color: var(--ink); text-align: right; word-break: break-all; }
  :global(.bz-empty) {
    text-align: center; padding: 46px 20px; color: var(--dim);
    font-size: 12px; letter-spacing: 1px; line-height: 1.8;
  }
  :global(.bz-err) {
    border: 1px solid rgba(255, 92, 92, 0.35); border-radius: 8px;
    background: rgba(255, 92, 92, 0.06); color: var(--alert);
    font-size: 12px; padding: 12px 14px; margin: 12px 0; line-height: 1.6;
  }
  :global(.bz-ok) {
    border: 1px solid rgba(74, 239, 247, 0.3); border-radius: 8px;
    background: rgba(74, 239, 247, 0.05); color: var(--seal);
    font-size: 12px; padding: 12px 14px; margin: 12px 0; line-height: 1.6;
  }
  :global(.bz-state-chip) {
    display: inline-block; font-size: 9px; letter-spacing: 1.8px;
    padding: 3px 9px; border-radius: 999px; border: 1px solid currentColor;
  }
  :global(.bz-hash) { font-family: ui-monospace, monospace; font-size: 11px; color: var(--dim); }
  :global(.bz-row) { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; }
  :global(.bz-spread) { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; }
  :global(.bz-dim) { color: var(--dim); }
  :global(.bz-mt) { margin-top: 18px; }
  :global(.bz-hr) { border: none; border-top: 1px solid var(--line); margin: 18px 0; }
</style>
