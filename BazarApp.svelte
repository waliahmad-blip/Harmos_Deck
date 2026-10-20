<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // BazarApp — THE CURTAIN RISE · BAZAR SHELL v2 (family 1A)
  // ─────────────────────────────────────────────────────────────────────
  // One hash route (#/bazar/*), twenty-seven screens, one chrome.
  // Redesigned under the Sovereign Gold doctrine (bazar-gold.css):
  //
  //   · THE CARAVAN ARCH — the Bazar's brand mark. A gold archway with a
  //     single lantern hanging from the keystone, swaying on a silk-drift
  //     curve. Replaces the retired coin mark — the Bazar is a place you
  //     walk INTO, and the arch is that threshold.
  //
  //   · THE CURTAIN — entering the floor parts two pleated curtains,
  //     gold-hemmed, on --silk-in-out over --silk-4. It runs once per
  //     floor entry and never between screens; under reduced-motion it
  //     is skipped outright (no static curtain, no tease).
  //
  //   · THE TRAVELING THREAD — one gold underline that slides beneath
  //     the active plane (SQUARE / MY DESK / COURT / REALM / SENTINEL)
  //     on --silk-out. The thread is measured from the live buttons, so
  //     it never lies about position; if measurement is impossible the
  //     per-button state styling still carries the truth.
  //
  //   · STAGE RISE — every screen change lifts the incoming screen
  //     14px → 0 with a soft fade (--silk-out, --silk-2), keyed on the
  //     screen id so the animation restarts per navigation.
  //
  //   · THE GOLD FLOOR — the :global .bz-* vocabulary every screen draws
  //     with, re-tokened to Sovereign Gold + Sora. EVERY legacy class
  //     name is preserved (bz-panel, bz-btn, bz-input, bz-chip, bz-grid,
  //     bz-kv, bz-empty, bz-err, bz-ok, bz-state-chip, bz-hash, bz-row,
  //     bz-spread, bz-dim, bz-mt, bz-hr…) — screens old and new speak
  //     the same names; only the accent and the motion changed.
  //
  // The shell owns the sub-router (deep links land exactly), the chrome,
  // and the design floor. HONESTY LAW unchanged: no bazar mock layer —
  // every screen is LIVE against the gateway or says exactly why not.
  // USPTO Patent #63/915,788 · Three sovereigns. One quorum.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount, tick } from "svelte";
  import "../../styles/bazar-gold.css";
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
  // /bazar → square · /bazar/<seg>/<arg>/<seg2> → the twenty-six others.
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

  // THE FIVE PLANES — REALM joins the nav: the old header documented five
  // planes but shipped four. The tab lands on /bazar/found, which itself
  // routes existing owners onward — the nav now tells the truth.
  const NAV = [
    { id: "square", label: "SQUARE", to: "/bazar", match: ["square", "listing", "sell", "edit-listing"] },
    { id: "desk", label: "MY DESK", to: "/bazar/deals", match: ["me", "profile-edit", "settings", "deals", "deal"] },
    { id: "court", label: "COURT", to: "/bazar/court", match: ["court", "synod", "dispute", "appeal"] },
    { id: "realm", label: "REALM", to: "/bazar/found", match: ["found", "realm", "realm-console", "realm-roster", "realm-studio", "realm-disputes", "realm-widgets"] },
    { id: "sentinel", label: "SENTINEL", to: "/bazar/sentinel", match: ["sentinel", "flags", "flag-detail"] },
  ] as const;

  function navActive(m: readonly string[]): boolean {
    return m.includes(screen.id);
  }

  // ── THE CURTAIN — parts once per floor entry ───────────────────────
  // Reduced-motion operators get no curtain at all: the floor is simply
  // there, which is the most respectful entrance of all.
  let curtain = $state(false);
  function curtainDone(e: AnimationEvent): void {
    if (e.animationName === "curtain-part-r") curtain = false;
  }

  // ── THE TRAVELING THREAD ────────────────────────────────────────────
  // One gold underline, measured from the live buttons — never a guess.
  let navBtns: HTMLButtonElement[] = $state([]);
  let threadX = $state(0);
  let threadW = $state(0);
  let threadOn = $state(false);

  function measureThread(): void {
    const idx = NAV.findIndex((n) => navActive(n.match));
    const el = idx >= 0 ? navBtns[idx] : undefined;
    if (!el) { threadOn = false; return; }
    threadX = el.offsetLeft;
    threadW = el.offsetWidth;
    threadOn = true;
  }

  // ── GATEWAY TRUTH ON DIRECT ENTRY (phase 20): startLive() is only fired
  // by the Cockpit — a deep link or bookmark straight into #/bazar never
  // probes, so the chip lied OFFLINE over a live gateway and the Square
  // rendered its offline branch instead of the shelf. If nobody has probed
  // yet (lastProbe === 0), the floor probes for itself.
  onMount(() => {
    if (!link.lastProbe) void probeGateway();
    const reduced = typeof matchMedia !== "undefined"
      && matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (!reduced) { curtain = true; setTimeout(() => { curtain = false; }, 1800); }
    void tick().then(measureThread);
    const onResize = () => measureThread();
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  });

  // Re-measure the thread whenever the active plane changes (fonts swap,
  // label width differs per plane — measure after the DOM settles).
  $effect(() => {
    void screen.id;
    void tick().then(measureThread);
  });
</script>

{#if curtain}
  <div class="curtain-veil" aria-hidden="true">
    <div class="curtain-half left"></div>
    <div class="curtain-half right" onanimationend={curtainDone}></div>
  </div>
{/if}

<div class="bz-floor">
  <header class="bz-top">
    <button class="bz-brand" data-nav onclick={() => go("/bazar")} aria-label="Bazar square">
      <!-- THE CARAVAN ARCH — the threshold mark. Gold arch, cyan lantern
           swaying from the keystone on a silk-drift curve. -->
      <svg class="arch" viewBox="0 0 64 64" width="30" height="30" aria-hidden="true">
        <defs>
          <linearGradient id="archGold" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stop-color="#ffd977"/>
            <stop offset="0.5" stop-color="#f0b429"/>
            <stop offset="1" stop-color="#9a6a0a"/>
          </linearGradient>
        </defs>
        <path class="arch-frame" d="M10 56 L10 30 Q10 10 32 10 Q54 10 54 30 L54 56"
              fill="none" stroke="url(#archGold)" stroke-width="4" stroke-linecap="round"/>
        <path class="arch-inner" d="M18 56 L18 32 Q18 18 32 18 Q46 18 46 32 L46 56"
              fill="none" stroke="url(#archGold)" stroke-width="1.4" opacity="0.5"/>
        <line x1="4" y1="56" x2="60" y2="56" stroke="url(#archGold)" stroke-width="3"
              stroke-linecap="round" opacity="0.9"/>
        <g class="lantern">
          <line x1="32" y1="10" x2="32" y2="20" stroke="#f0b429" stroke-width="1.2" opacity="0.8"/>
          <circle cx="32" cy="24" r="4" fill="none" stroke="#00e5ff" stroke-width="1.6"/>
          <circle class="lantern-core" cx="32" cy="24" r="1.8" fill="#00e5ff"/>
        </g>
      </svg>
      <span class="bz-brand-name">HARMOS <b>BAZAR</b></span>
    </button>

    <nav class="bz-nav" aria-label="Bazar planes">
      {#each NAV as n, i (n.id)}
        <button class="bz-nav-btn" data-nav class:on={navActive(n.match)}
                bind:this={navBtns[i]} onclick={() => go(n.to)}>
          {n.label}
        </button>
      {/each}
      <span class="nav-thread" class:on={threadOn}
            style="--tx: {threadX}px; --tw: {threadW}px" aria-hidden="true"></span>
    </nav>

    <div class="bz-top-right">
      <span class="bz-chip" class:live class:off={!live}>
        <span class="chip-dot" aria-hidden="true"></span>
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
    {#key screen.id + ":" + (screen.a ?? "")}
      <div class="stage-rise">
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
      </div>
    {/key}
  </main>

  <footer class="bz-foot">
    <span class="foot-rule" aria-hidden="true"></span>
    <span>Machines act. Harmos proves it.</span>
    <span class="bz-foot-dim">Every deal, ruling, and flag seals onto the chain — nothing here is a claim, everything is a receipt.</span>
  </footer>
</div>

<style>
  /* ── THE FLOOR CANVAS ─────────────────────────────────────────────── */
  .bz-floor {
    min-height: 100vh;
    display: flex;
    flex-direction: column;
    background:
      radial-gradient(1200px 500px at 50% -10%, var(--bz-gold-faint), transparent 60%),
      var(--bg);
  }

  /* ── THE CURTAIN — two pleated halves, gold-hemmed, parting once ──── */
  .curtain-veil {
    position: fixed; inset: 0; z-index: 90;
    pointer-events: none;
    display: flex;
  }
  .curtain-half {
    flex: 1;
    background:
      repeating-linear-gradient(90deg,
        rgba(20, 14, 6, 0.55) 0 14px,
        rgba(8, 6, 3, 0.72) 14px 28px),
      linear-gradient(180deg, #171106 0%, #0c0904 70%, #070503 100%);
    box-shadow: 0 0 60px rgba(0, 0, 0, 0.8);
    position: relative;
  }
  /* the gold hem on the inner edge of each half */
  .curtain-half::after {
    content: "";
    position: absolute; top: 0; bottom: 0; width: 3px;
    background: linear-gradient(180deg,
      var(--bz-gold-hi), var(--bz-gold) 40%, var(--bz-gold-lo));
    opacity: 0.9;
  }
  .curtain-half.left::after { right: 0; }
  .curtain-half.right::after { left: 0; }
  .curtain-half.left {
    animation: curtain-part-l var(--silk-4, .9s) var(--silk-in-out, cubic-bezier(.83, 0, .17, 1)) 120ms forwards;
  }
  .curtain-half.right {
    animation: curtain-part-r var(--silk-4, .9s) var(--silk-in-out, cubic-bezier(.83, 0, .17, 1)) 120ms forwards;
  }
  @keyframes curtain-part-l {
    0% { transform: translateX(0); }
    100% { transform: translateX(-103%); }
  }
  @keyframes curtain-part-r {
    0% { transform: translateX(0); }
    100% { transform: translateX(103%); }
  }

  /* ── TOP CHROME ───────────────────────────────────────────────────── */
  .bz-top {
    display: flex; align-items: center; gap: 18px;
    padding: 12px 22px;
    border-bottom: 1px solid var(--line);
    background: rgba(9, 8, 5, 0.78);
    backdrop-filter: blur(12px);
    position: sticky; top: 0; z-index: 40;
    flex-wrap: wrap;
  }
  .bz-brand {
    display: flex; align-items: center; gap: 10px;
    background: none; border: none; cursor: pointer;
    color: var(--ink); font-family: inherit;
    padding: 2px 4px; border-radius: 8px;
    transition: background var(--silk-1) var(--silk-out);
  }
  .bz-brand:hover { background: var(--bz-gold-faint); }
  .bz-brand-name {
    font-family: var(--font-display);
    font-size: 13px; letter-spacing: 2.5px; font-weight: 300;
  }
  .bz-brand-name b {
    font-weight: 700;
    background: var(--bz-gold-sheen);
    -webkit-background-clip: text;
    background-clip: text;
    -webkit-text-fill-color: transparent;
    color: var(--bz-gold); /* fallback when clip unsupported */
  }

  /* THE CARAVAN ARCH — lantern sway (silk-drift, ±3°, gentle) */
  .arch { display: block; }
  .lantern {
    transform-box: fill-box;
    transform-origin: 50% 0%;
    animation: lantern-sway 5.2s var(--silk-drift) infinite;
  }
  .lantern-core {
    animation: lantern-glow 2.6s var(--silk-in-out) infinite;
  }
  @keyframes lantern-sway {
    0%, 100% { transform: rotate(-3deg); }
    50% { transform: rotate(3deg); }
  }
  @keyframes lantern-glow {
    0%, 100% { opacity: 0.65; }
    50% { opacity: 1; }
  }

  /* ── PLANE NAV + THE TRAVELING THREAD ─────────────────────────────── */
  .bz-nav {
    display: flex; gap: 4px; flex: 1; flex-wrap: wrap;
    position: relative;
  }
  .bz-nav-btn {
    background: none; border: 1px solid transparent; cursor: pointer;
    color: var(--dim); font-family: var(--font-display); font-size: 10.5px;
    letter-spacing: 2px; padding: 7px 13px 9px; border-radius: 6px;
    transition: color var(--silk-1) var(--silk-out),
                background var(--silk-1) var(--silk-out);
  }
  .bz-nav-btn:hover { color: var(--ink); background: var(--bz-gold-ghost); }
  .bz-nav-btn.on { color: var(--bz-gold-ink); }
  .nav-thread {
    position: absolute; bottom: -13px; left: 0;
    width: var(--tw); height: 2px;
    transform: translateX(var(--tx));
    background: linear-gradient(90deg,
      transparent, var(--bz-gold) 18%, var(--bz-gold-hi) 50%,
      var(--bz-gold) 82%, transparent);
    box-shadow: 0 0 10px var(--bz-gold-glow);
    opacity: 0;
    transition: transform var(--silk-2) var(--silk-out),
                width var(--silk-2) var(--silk-out),
                opacity var(--silk-1) var(--silk-out);
    pointer-events: none;
  }
  .nav-thread.on { opacity: 1; }

  .bz-top-right { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }

  /* the gateway chip's heartbeat dot */
  .chip-dot {
    width: 6px; height: 6px; border-radius: 50%;
    background: currentColor;
    animation: chip-breathe 2.4s var(--silk-in-out) infinite;
  }
  @keyframes chip-breathe {
    0%, 100% { opacity: 0.45; transform: scale(0.85); }
    50% { opacity: 1; transform: scale(1); }
  }

  /* ── THE STAGE — keyed rise per screen ────────────────────────────── */
  .bz-stage { flex: 1; width: 100%; max-width: 1180px; margin: 0 auto; padding: 26px 22px 40px; }
  .stage-rise {
    animation: stage-rise var(--silk-2) var(--silk-out) both;
  }
  @keyframes stage-rise {
    0% { opacity: 0; transform: translateY(14px); }
    100% { opacity: 1; transform: translateY(0); }
  }

  /* ── FOOTER ───────────────────────────────────────────────────────── */
  .bz-foot {
    display: flex; justify-content: space-between; gap: 14px; flex-wrap: wrap;
    padding: 14px 22px 16px; border-top: 1px solid var(--line);
    font-size: 10px; letter-spacing: 1.5px; color: var(--dim);
    position: relative;
  }
  .foot-rule {
    position: absolute; top: -1px; left: 0; right: 0; height: 1px;
    background: var(--bz-gold-edge);
    opacity: 0.6;
  }
  .bz-foot-dim { opacity: 0.6; letter-spacing: 0.8px; }

  /* ══════════════════════════════════════════════════════════════════
     THE GOLD FLOOR — :global .bz-* vocabulary, re-tokened.
     EVERY legacy class name preserved; only accent + motion changed.
     ══════════════════════════════════════════════════════════════════ */
  :global(.bz-chip) {
    display: inline-flex; align-items: center; gap: 7px;
    font-size: 9.5px; letter-spacing: 1.8px; font-weight: 500;
    padding: 5px 11px; border-radius: 999px;
    border: 1px solid var(--line); color: var(--dim);
    background: rgba(255, 255, 255, 0.02);
    font-family: inherit; cursor: default;
    transition: color var(--silk-1) var(--silk-out),
                border-color var(--silk-1) var(--silk-out),
                background var(--silk-1) var(--silk-out);
  }
  :global(button.bz-chip) { cursor: pointer; }
  :global(.bz-chip.live) { color: var(--harmos); border-color: rgba(0, 229, 255, 0.35); }
  :global(.bz-chip.off) { color: var(--bz-gold-ink); border-color: var(--bz-gold-line); }
  :global(.bz-chip.enter) {
    color: var(--bz-gold-ink); border-color: var(--bz-gold-line-hi);
    background: var(--bz-gold-faint);
  }
  :global(.bz-chip.enter:hover) {
    background: var(--bz-gold-glow);
    box-shadow: var(--bz-shadow-gold);
  }
  :global(.bz-chip.me) { color: var(--seal); border-color: rgba(74, 239, 247, 0.35); }
  :global(.bz-chip.ghost:hover) { color: var(--ink); border-color: var(--dim); }
  :global(.bz-chip.denied) { color: var(--alert); border-color: rgba(255, 92, 92, 0.4); }

  :global(.bz-panel) {
    border: 1px solid var(--line); border-radius: 12px;
    background:
      linear-gradient(180deg, rgba(255, 255, 255, 0.025), rgba(255, 255, 255, 0.008)),
      linear-gradient(180deg, var(--bz-gold-ghost), transparent 30%);
    padding: 20px;
    box-shadow: var(--bz-shadow-1);
  }
  :global(.bz-title) {
    font-family: var(--font-display);
    font-size: 15px; letter-spacing: 3px; font-weight: 600;
    color: var(--ink); margin: 0 0 4px;
  }
  :global(.bz-sub) { font-size: 11.5px; color: var(--dim); margin: 0 0 16px; line-height: 1.6; }
  :global(.bz-label) {
    display: block; font-size: 9.5px; letter-spacing: 2px;
    color: var(--bz-gold-ink); margin: 14px 0 6px;
    font-weight: 500;
  }
  :global(.bz-input), :global(.bz-select), :global(.bz-textarea) {
    width: 100%; box-sizing: border-box;
    background: rgba(255, 255, 255, 0.03);
    border: 1px solid var(--line); border-radius: 8px;
    color: var(--ink); font-family: inherit; font-size: 13px;
    padding: 10px 12px; outline: none;
    transition: border-color var(--silk-1) var(--silk-out),
                box-shadow var(--silk-1) var(--silk-out);
  }
  :global(.bz-input:focus), :global(.bz-select:focus), :global(.bz-textarea:focus) {
    border-color: var(--bz-gold-line-hi);
    box-shadow: 0 0 0 3px var(--bz-gold-faint);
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
    background: rgba(240, 180, 41, 0.22);
    color: var(--bz-gold-ink);
  }
  :global(.bz-select optgroup) {
    background: #0a0f16;
    color: var(--bz-gold-ink);
    font-style: normal;
    font-weight: 600;
    letter-spacing: 1px;
  }
  :global(.bz-textarea) { min-height: 88px; resize: vertical; }
  :global(.bz-btn) {
    display: inline-flex; align-items: center; justify-content: center; gap: 8px;
    font-family: var(--font-display); font-size: 11px; letter-spacing: 2px; font-weight: 600;
    padding: 11px 20px; border-radius: 8px; cursor: pointer;
    border: 1px solid var(--bz-gold-line-hi);
    background: linear-gradient(180deg, rgba(240, 180, 41, 0.16), rgba(240, 180, 41, 0.06));
    color: var(--bz-gold-ink);
    transition: transform var(--silk-1) var(--silk-out),
                box-shadow var(--silk-1) var(--silk-out),
                opacity var(--silk-1) var(--silk-out);
  }
  :global(.bz-btn:hover:not(:disabled)) {
    transform: translateY(-1px);
    box-shadow: var(--bz-shadow-gold-hi);
  }
  :global(.bz-btn:active:not(:disabled)) { transform: translateY(0); }
  :global(.bz-btn:disabled) { opacity: 0.4; cursor: not-allowed; }
  :global(.bz-btn.cyan) {
    border-color: rgba(0, 229, 255, 0.45); color: var(--harmos);
    background: linear-gradient(180deg, rgba(0, 229, 255, 0.12), rgba(0, 229, 255, 0.04));
  }
  :global(.bz-btn.cyan:hover:not(:disabled)) { box-shadow: 0 4px 22px rgba(0, 229, 255, 0.16); }
  :global(.bz-btn.danger) {
    border-color: rgba(255, 92, 92, 0.45); color: var(--alert);
    background: linear-gradient(180deg, rgba(255, 92, 92, 0.1), rgba(255, 92, 92, 0.03));
  }
  :global(.bz-btn.danger:hover:not(:disabled)) { box-shadow: 0 4px 22px rgba(255, 92, 92, 0.14); }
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
    .bz-top { gap: 10px; padding: 10px 14px; }
    .bz-brand-name { font-size: 11px; letter-spacing: 2px; }
  }
  :global(.bz-kv) { display: flex; justify-content: space-between; gap: 12px; padding: 7px 0; border-bottom: 1px dashed rgba(255, 255, 255, 0.05); font-size: 12px; }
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
  :global(.bz-hash) { font-family: var(--font-mono); font-size: 11px; color: var(--dim); }
  :global(.bz-row) { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; }
  :global(.bz-spread) { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; }
  :global(.bz-dim) { color: var(--dim); }
  :global(.bz-mt) { margin-top: 18px; }
  :global(.bz-hr) { border: none; border-top: 1px solid var(--line); margin: 18px 0; }

  /* ── NEW FLOOR MEMBERS (additive — nothing above renamed) ─────────── */
  /* gold-ink headline text, sheen-filled where the clip is supported */
  :global(.bz-gold-text) {
    color: var(--bz-gold);
    background: var(--bz-gold-sheen);
    -webkit-background-clip: text;
    background-clip: text;
    -webkit-text-fill-color: transparent;
  }
  /* a panel whose top edge carries the sovereign hem */
  :global(.bz-panel.gold) {
    border-color: var(--bz-gold-line);
    position: relative;
  }
  :global(.bz-panel.gold)::before {
    content: "";
    position: absolute; top: -1px; left: 12px; right: 12px; height: 1px;
    background: var(--bz-gold-edge);
  }
  /* the honest-state chips (OFFLINE / DENIED / EMPTY) get a silk settle */
  :global(.bz-state-chip) { transition: color var(--silk-1) var(--silk-out); }

  /* ── REDUCED MOTION GATE (this component's own, per house rule) ───── */
  @media (prefers-reduced-motion: reduce) {
    .curtain-veil { display: none; }
    .lantern, .lantern-core, .chip-dot { animation: none; }
    .stage-rise { animation-duration: var(--silk-1); animation-timing-function: ease-out; }
    .nav-thread { transition: opacity var(--silk-1) ease-out; }
    .curtain-half.left, .curtain-half.right { animation: none; }
  }

  /* ── FORCED COLORS / PRINT — keep the truth readable ──────────────── */
  @media (forced-colors: active) {
    .nav-thread { background: CanvasText; box-shadow: none; }
    .curtain-veil { display: none; }
    .bz-brand-name b { -webkit-text-fill-color: currentColor; color: currentColor; }
  }
  @media print {
    .curtain-veil, .nav-thread, .chip-dot { display: none; }
    .bz-top { position: static; }
  }
</style>
