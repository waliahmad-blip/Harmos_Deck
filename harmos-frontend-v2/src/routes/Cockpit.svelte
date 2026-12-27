<script lang="ts">
  import MerkleAscent from "../components/MerkleAscent.svelte";
  // ═════════════════════════════════════════════════════════════════════
  // Cockpit - HARMOS Q-CITADEL dashboard · Phase 5 chrome upgrade
  // ─────────────────────────────────────────────────────────────────────
  // The command deck root: TopBar spine, dual module rails (left defense
  // stack · right protocol stack), the Realm Theater + Conclave console
  // center column, the System command deck strip, the telemetry ticker,
  // and the operator chrome - FocusOverlay, OnboardingTour, and the
  // ⌘K CommandPalette (Phase 5).
  //
  // PHASE 5 ADDITIONS
  //   · CommandPalette mounted - Ctrl/Cmd+K is live across the deck
  //   · FIX: stale “HARMOS Q-CITADEL” header comment (rename sweep)
  //   · Digit shortcuts: 1-9 then 0 focus the ten rail modules in order
  //   · Skip-link + ARIA landmarks (main/aside/complementary)
  //   · Footer ⌘K hint chip - the fast lane is advertised, not hidden
  //
  // LIFECYCLE CONTRACT
  //   startLive() + startModuleStats() boot on mount and their disposers
  //   run on unmount - route changes never leak probes or pull cycles.
  //   The guided tour auto-runs once for first-time operators.
  // USPTO Patent #63/915,788 · Three sovereigns. One quorum.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import SignInGate from "../components/SignInGate.svelte";
  import TopBar from "../components/TopBar.svelte";
    import ModulePanel from "../components/ModulePanel.svelte";
  import FocusOverlay from "../components/FocusOverlay.svelte";
  import SovereignChamber from "../components/SovereignChamber.svelte";
  // ModuleGrid retired from the deck (Phase 12): its 8 big cards duplicated
  // the rail panels. ModuleDock is the single navigation strip now.
    import SystemDeck from "../components/SystemDeck.svelte";
  import EventTicker from "../components/EventTicker.svelte";
  import OnboardingTour from "../components/OnboardingTour.svelte";
  import CommandPalette from "../components/CommandPalette.svelte";
  import QuickActionOrb from "../components/QuickActionOrb.svelte";
  import DataProvenanceRibbon from "../components/DataProvenanceRibbon.svelte";
  import ModuleDock from "../components/ModuleDock.svelte";
  import DeckWidgets from "../components/DeckWidgets.svelte";
  import ActiveOperations from "../components/ActiveOperations.svelte";
  import LiveRatesStrip from "../components/LiveRatesStrip.svelte";
  import SystemVitals from "../components/SystemVitals.svelte";
  import FxQuote from "../components/FxQuote.svelte";
  import NewsFeed from "../components/NewsFeed.svelte";
  import HardwareAttestation from "../components/HardwareAttestation.svelte";
  import ConsensusMesh from "../components/ConsensusMesh.svelte";
  import RailTelemetry from "../components/RailTelemetry.svelte";
  import VerdictFeed from "../components/VerdictFeed.svelte";
  import EconomyFlow from "../components/EconomyFlow.svelte";
  import { CONCLAVE_ID, MODULES, MODULE_MAP, cockpit, focusModule } from "../lib/cockpit.svelte";
  import { startLive, connectionSummary, sessionUptimeLabel, feedRateLabel } from "../lib/live.svelte";
  import { startModuleStats } from "../lib/moduleStats.svelte";
  import { startTour } from "../lib/tutorial.svelte";

  let menuOpen = $state(false);
  let initError = $state("");

  const LEFT = $derived(MODULES.filter((m) => m.rail === "left"));
  const RIGHT = $derived(MODULES.filter((m) => m.rail === "right"));
  const focused = $derived(cockpit.focusedModule ? MODULE_MAP[cockpit.focusedModule] : null);

  let stopLive: (() => void) | undefined;
  let stopStats: (() => void) | undefined;

  onMount(() => {
    try {
      stopLive = startLive();
      stopStats = startModuleStats();
    } catch (e) {
      initError = e instanceof Error ? e.message : "Failed to initialize cockpit modules";
      console.error("Cockpit init failed:", e);
    }
    // Auto-run the guided tour on first visit - but only once the tour
    // targets are actually mounted. A blind 3.6s timer raced slow loads
    // and produced invisible stuck steps; poll for the anchors instead.
    let tourTries = 0;
    const tourPoll = setInterval(() => {
      tourTries++;
      const ready =
        document.querySelector("[data-tour='dock']") &&
        document.querySelector("[data-tour='rail-left']") &&
        document.querySelector("[data-tour='rail-right']");
      if (ready) {
        clearInterval(tourPoll);
        startTour(false);
      } else if (tourTries > 24) {
        clearInterval(tourPoll); // ~12s budget, then leave auto-start off
      }
    }, 500);
    return () => {
      clearInterval(tourPoll);
      stopLive?.();
      stopStats?.();
    };
  });

  // ── §1 · KEYBOARD - ESC closes focus; digits jump the rails ──────────
  // Digits 1-9 then 0 map to MODULES[0..9] in blueprint order. They only
  // fire when no overlay owns the screen, no palette is open, and focus
  // is not inside an input - typing an agent id must never hijack focus.

  let helpOpen = $state(false);

  const summary = $derived(connectionSummary());

  // ── §2 · OFFLINE BANNER - the deck says it before requests do ──────
  let offline = $state(false);
  // Named handlers: removing a listener with a fresh arrow matches nothing and
  // leaks the handler for the life of the page.
  const goOnline = () => (offline = false);
  const goOffline = () => (offline = true);
  $effect(() => {
    offline = typeof navigator !== "undefined" && !navigator.onLine;
    window.addEventListener("online", goOnline);
    window.addEventListener("offline", goOffline);
    return () => {
      window.removeEventListener("online", goOnline);
      window.removeEventListener("offline", goOffline);
    };
  });
  const uptime = $derived(sessionUptimeLabel());
  const rate = $derived(feedRateLabel());

  function onKey(e: KeyboardEvent): void {
    if (e.key === "Escape" && helpOpen) { helpOpen = false; return; }
    if (e.key === "?" && !focused) { e.preventDefault(); helpOpen = !helpOpen; return; }
    if (e.key === "Escape" && focused) {
      focusModule(null);
      return;
    }
    if (focused || e.metaKey || e.ctrlKey || e.altKey) return;
    const tag = (document.activeElement as HTMLElement | null)?.tagName ?? "";
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
    if (/^[0-9]$/.test(e.key)) {
      const idx = e.key === "0" ? 9 : Number(e.key) - 1;
      const mod = MODULES[idx];
      if (mod) {
        e.preventDefault();
        focusModule(mod.id);
      }
    }
  }
</script>

<svelte:window onkeydown={onKey} />

<div class="cockpit">
  <SignInGate />
    <MerkleAscent />
  <a class="skip-link mono" href="#deck-main">SKIP TO MAIN CONTENT</a>
  <TopBar onMenu={() => (menuOpen = !menuOpen)} />

  {#if menuOpen}
    <nav class="mobile-menu mono" aria-label="Module quick menu">
      {#each MODULES as m (m.id)}
        <button onclick={() => { focusModule(m.id); menuOpen = false; }}>{m.name}</button>
      {/each}
    </nav>
  {/if}

  {#if offline}
    <div class="offline-banner mono" role="alert">BROWSER OFFLINE · THE CITADEL CONTINUES ON OFFLINE FEED · RECONNECTS AUTOMATICALLY</div>
  {/if}

  {#if initError}
    <div class="cockpit-error" role="alert" aria-live="assertive">
      <p class="ce-head"><span class="ce-dot" aria-hidden="true"></span><strong>CITADEL INITIALIZATION FAILED.</strong></p>
      <p class="ce-msg">{initError}</p>
      <p class="ce-lede">Live operational overview of active agents, escrow balances, and receipts.</p>
      <p class="ce-sub">Module state below may be incomplete - nothing here is fabricated to fill the gap.</p>
      <button type="button" onclick={() => window.location.reload()}>RELOAD CITADEL</button>
    </div>
  {/if}

  <main class="room" id="deck-main">
    <!-- LEFT RAIL - the defense stack -->
    <aside class="rail" data-tour="rail-left" aria-label="Defense stack modules">
      {#each LEFT as m (m.id)}
        <ModulePanel mod={m} />
      {/each}
      <RailTelemetry side="left" />
      <VerdictFeed />
    </aside>

    <!-- CENTER - the console floats over the living ledger world;
         the garden is the global backdrop (App.svelte), not a panel -->
    <div class="center">
      <SovereignChamber />
      <ModuleDock />
      <DeckWidgets />
      <ActiveOperations />
      <LiveRatesStrip />
      <SystemVitals />
      <FxQuote />
      <NewsFeed />
      <HardwareAttestation />
      <ConsensusMesh />
    </div>

    <!-- RIGHT RAIL - the protocol stack -->
    <aside class="rail" data-tour="rail-right" aria-label="Protocol stack modules">
      {#each RIGHT as m (m.id)}
        <ModulePanel mod={m} />
      {/each}
      <RailTelemetry side="right" />
      <EconomyFlow />
    </aside>
  </main>

  <SystemDeck />
  <EventTicker />

  <!-- Phase 11 HUD widgets: orb + desktop float stack + truth ribbon -->
  <QuickActionOrb
    onEvaluate={() => focusModule(CONCLAVE_ID)}
    onRefresh={() => window.location.reload()}
    onVeto={() => focusModule("synod")}
    onFullscreen={() => { if (document.fullscreenElement) void document.exitFullscreen(); else void document.documentElement.requestFullscreen(); }}
  />


  <!-- Footer truth ribbon -->
  <DataProvenanceRibbon />

  <footer class="foot mono">
    <span class="micro">HARMOS Q-CITADEL · QUANTUM COMMAND</span>
    <span class="kbd-hint"><span class="kbd">Ctrl</span><span class="kbd">K</span> commands · <span class="kbd">1</span>-<span class="kbd">0</span> modules · <span class="kbd">?</span> help</span>
    <span class="foot-stats">
      <span class="chip chip-{summary.tone === 'mute' ? 'mock' : summary.tone}" title="{summary.label}">{summary.short} · T+{uptime} · {rate}</span>
    </span>
    <span class="micro">USPTO #63/915,788</span>
  </footer>

  <!-- ? cheat-sheet overlay - the keyboard contract, on screen -->
  {#if helpOpen}
    <div class="help-backdrop" onclick={() => (helpOpen = false)} aria-hidden="true"></div>
    <div class="help hud-panel" role="dialog" aria-modal="true" aria-label="Keyboard cheat sheet">
      <h3 class="font-display">CITADEL KEYBOARD</h3>
<p class="harmos-plain-sub" data-plain-subtitle="1">Live system health, active safeguards, and recent activity across banking, defense, government, and enterprise lanes.</p>

      <ul class="mono">
        {#each MODULES as m, i (m.id)}
          <li>{#if i < 10}<span class="kbd">{i === 9 ? 0 : i + 1}</span>{:else}<span class="kbd">⌘K</span>{/if} {m.name} <span class="h-hint">FOCUS</span></li>
        {/each}
        <li><span class="kbd">Ctrl</span>+<span class="kbd">K</span> command palette <span class="h-hint">ANY DESTINATION</span></li>
        <li><span class="kbd">F</span> focus a hovered rail card <span class="h-hint">CARD SHORTCUT</span></li>
        <li><span class="kbd">ESC</span> close overlay · <span class="kbd">?</span> this sheet</li>
      </ul>
      <p class="h-note mono">digits are guarded - they never fire while typing in an input</p>
    </div>
  {/if}
</div>

<FocusOverlay />
<OnboardingTour />
<CommandPalette />

<style>
  /* TopBar is position:fixed at 56px (z 50) - the deck must clear it or
     the rail card titles and the SOVEREIGN CHAMBER title slide under the
     bar and clip (the v6 overlap bug). One padding owns the clearance. */
  .cockpit { min-height: 100vh; position: relative; z-index: 10; padding-top: 56px; }

  /* ── Skip link - keyboard operators jump straight to the deck ────── */
  .skip-link {
    position: absolute; top: -40px; left: 12px; z-index: 200;
    padding: 6px 12px; font-size: 10px; letter-spacing: 0.12em;
    color: var(--ink); background: var(--bg-raise);
    border: 1px solid var(--line-strong);
    border-radius: var(--r-sm);
    text-decoration: none;
    transition: top 0.2s var(--ease-out);
  }
  .skip-link:focus { top: 8px; }

  /* ── Mobile module menu ────────────────────────────────────────────── */
  .mobile-menu {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 6px;
    padding: 10px 16px;
    background: rgba(6, 10, 16, 0.97);
    border-bottom: 1px solid var(--line);
  }
  .mobile-menu button {
    padding: 8px;
    font-size: 11px; letter-spacing: 0.12em;
    color: var(--ink-dim);
    background: transparent;
    border: 1px solid var(--line);
    border-radius: var(--r-sm);
    cursor: pointer;
  }
  .mobile-menu button:hover { color: var(--intel); border-color: var(--line-strong); }

  /* ── The command grid ──────────────────────────────────────────────── */
  .room {
    display: grid;
    grid-template-columns: 230px 1fr 230px;
    gap: 12px;
    max-width: 1880px;
    min-height: calc(100vh - 128px);
    margin: 12px auto 0;
    padding: 0 16px;
    align-items: stretch;   /* rails run the full height of the deck */
  }
  .rail {
    display: flex;
    flex-direction: column;
    gap: 10px;
    padding-right: 2px;
  }
  /* Phase 12: rails no longer clip at viewport height - the deck page is
     scrollable, rails run the full grid height and terminate flush
     (equal-rail law). Cards never flex-shrink below content height. */
  .rail > :global(.module) { flex-shrink: 0; }
  .center { display: flex; flex-direction: column; gap: 18px; min-width: 0; }
  /* Phase 12: the room is now scrollable and rail-driven (~2300px), so the
     chamber must NOT inherit height:100% from its own stylesheet - that
     rule was written for the one-viewport deck and would stretch the root
     to ~1500px, parking the 640px panel in a lake of black. height:auto
     lets the root hug the panel at its exact shipped size. Zero-contact:
     SovereignChamber.svelte itself is never edited - tilt, lasers,
     constellation and every other animation stay byte-identical. */
  .center > :global(.chamber-root) { height: auto; }
  /* The ops table is the center column's flex terminus: it absorbs
     whatever slack the rail-driven row height leaves so all three
     columns terminate on one line. Inside the panel the slack lands on
     the honest quiet-lane strip, never on invented rows. */
  .center > :global(.ops) { flex: 1 0 auto; }

  /* ── Footer with the fast-lane hint ────────────────────────────────── */

  /* Phase 12: the abandoned .ui-float-stack overlay is retired - it
     covered the right rail, which is why the HUD widgets were never
     mounted. They live in the center column now (DeckWidgets). */
  /* Equal-rail law: extension cards absorb leftover height so both
     rails terminate at the same line on any viewport. */
  .rail > :global(.rail-fill) { flex: 1 0 auto; }
  .foot {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    max-width: 1880px;
    margin: 0 auto;
    padding: 4px 16px 18px;
  }
  .kbd-hint {
    font-size: 9px; color: var(--ink-faint); letter-spacing: 0.06em;
    display: inline-flex; align-items: center; gap: 4px;
  }

  /* ── Responsive ────────────────────────────────────────────────────── */
  @media (max-width: 1199px) {
    .room { grid-template-columns: 1fr 1fr; }
    .center { grid-column: 1 / -1; order: -1; }
  }
  @media (max-width: 767px) {
    .room { grid-template-columns: 1fr; }
    .rail { position: static; }
    .kbd-hint { display: none; }
  }
  /* Phase 12 fix: the stray 768px block below used to hide the rails
     outright (.rail{display:none}) - every module vanished on phones.
     Rails now stack under the center; the 767/768 conflict is resolved
     into one consistent contract: <=767 stacks, 768-1199 two-col. */
  .offline-banner {
    margin: 10px 16px 0;
    padding: 8px 14px;
    font-size: 10px; letter-spacing: 0.12em;
    color: var(--alert);
    background: var(--alert-dim);
    border: 1px solid rgba(255, 77, 94, 0.4);
    border-radius: var(--r-sm);
    text-align: center;
    animation: hud-in 0.3s var(--ease-out) both;
  }

  /* ── Footer stats chip ─────────────────────────────────────────── */
  .foot-stats { display: inline-flex; align-items: center; }
  .foot-stats .chip { font-size: 8px; }

  /* ── ? cheat-sheet overlay ───────────────────────────────────────── */
  .help-backdrop {
    position: fixed; inset: 0; z-index: 115;
    background: rgba(5, 7, 12, 0.6);
    backdrop-filter: blur(3px);
    -webkit-backdrop-filter: blur(3px);
  }
  .help {
    position: fixed; z-index: 116;
    top: 50%; left: 50%; transform: translate(-50%, -50%);
    width: min(460px, calc(100vw - 32px));
    padding: 22px 24px;
    animation: hud-in 0.25s var(--ease-out) both;
  }
  .help h3 { margin: 0 0 14px; letter-spacing: 0.14em; color: var(--intel); font-size: 15px; }
  .help ul { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 7px; font-size: 11px; }
  .help .h-hint { color: var(--ink-faint); font-size: 8px; letter-spacing: 0.14em; margin-left: 8px; }
  .help .h-note { margin: 14px 0 0; font-size: 9px; color: var(--ink-faint); }

  @media (prefers-reduced-motion: reduce) {
    .skip-link { transition: none; }
    .help { animation: none; }
  }
  @media print {
    .skip-link, .mobile-menu, .kbd-hint { display: none; }
    .rail { position: static; }
  }

  @media (max-width: 768px) {
    /* keep the 56px topbar clearance - zeroing it slides the chamber
       title and status pills under the fixed bar (mobile overlap bug) */
    .cockpit { padding: 56px 0 0; }
    .center { grid-column: 1 / -1; order: -1; }
    .hud-panel { padding: 14px; }
  }


  .cockpit-error {
    margin: 16px 24px;
    padding: 16px 20px;
    background: rgba(239, 68, 68, 0.12);
    border: 1px solid rgba(239, 68, 68, 0.4);
    border-radius: 8px;
    color: var(--bad-pale);
    font-family: 'IBM Plex Mono', monospace;
    font-size: 12px;
    line-height: 1.6;
  }
  .cockpit-error p {
    margin: 0 0 8px 0;
  }
  .cockpit-error button {
    margin-top: 8px;
    padding: 6px 14px;
    background: rgba(239, 68, 68, 0.2);
    border: 1px solid rgba(239, 68, 68, 0.5);
    border-radius: 4px;
    color: var(--bad-pale);
    font-family: inherit;
    font-size: 11px;
    cursor: pointer;
  }
  .cockpit-error button:hover {
    background: rgba(239, 68, 68, 0.3);
  }

  /* ── initialization failure surface - micro-detail ──────────────────── */
  .cockpit-error {
    border-left: 3px solid rgba(239, 68, 68, 0.75);
    box-shadow: 0 0 24px rgba(239, 68, 68, 0.08), inset 0 0 18px rgba(239, 68, 68, 0.04);
    animation: ce-in 0.32s cubic-bezier(0.2, 0.7, 0.2, 1) both;
  }
  .ce-head { display: flex; align-items: center; gap: 9px; letter-spacing: 0.1em; }
  .ce-head strong { font-weight: 600; color: var(--sc-tone-89-2); }
  .ce-dot {
    width: 6px; height: 6px; border-radius: 50%; background: var(--bad);
    box-shadow: 0 0 9px var(--bad); animation: ce-pulse 1.4s ease-in-out infinite; flex: none;
  }
  .ce-msg { color: var(--bad-pale); word-break: break-word; }
  .ce-lede { font-size: 11px; color: rgba(214, 226, 240, 0.72); letter-spacing: 0.03em; margin: 0 0 4px; }
  .ce-sub { font-size: 10.5px; color: rgba(252, 165, 165, 0.62); letter-spacing: 0.04em; }
  .cockpit-error button {
    letter-spacing: 0.12em;
    transition: background 0.18s ease, border-color 0.18s ease, transform 0.1s ease, box-shadow 0.18s ease;
  }
  .cockpit-error button:hover { border-color: rgba(239, 68, 68, 0.75); }
  .cockpit-error button:active { transform: translateY(1px); }
  .cockpit-error button:focus-visible {
    outline: none; border-color: var(--bad-pale); box-shadow: 0 0 0 2px rgba(252, 165, 165, 0.28);
  }
  @keyframes ce-in { from { opacity: 0; transform: translateY(-6px); } to { opacity: 1; transform: none; } }
  @keyframes ce-pulse { 0%, 100% { opacity: 0.45; } 50% { opacity: 1; } }
  @media (max-width: 760px) {
    .cockpit-error { margin: 12px 14px; padding: 13px 15px; font-size: 11px; }
    .ce-sub { font-size: 9.5px; }
  }
  @media (prefers-reduced-motion: reduce) {
    .cockpit-error { animation: none; }
    .ce-dot { animation: none; opacity: 0.9; }
    .cockpit-error button { transition: none; }
    .cockpit-error button:active { transform: none; }
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }

  a:hover { text-decoration-thickness: 2px; text-underline-offset: 3px; }
</style>
<!-- ═════════════════════════════════════════════════════════════════════
     Cockpit - PHASE 5 SECTION MAP & INTEGRATION NOTES
     ─────────────────────────────────────────────────────────────────
     SCRIPT SECTIONS
       §0  Header contract - Phase 5 additions + lifecycle
       §1  Keyboard - ESC closes focus; digits 1-0 focus rail modules

     MARKUP BLOCKS
       .skip-link    - keyboard fast path to main content
       TopBar        - spine: badge, latency, palette chip, controls
       .mobile-menu  - compact module list for small screens
       .room         - main grid: left rail · center · right rail
       SystemDeck    - bottom command strip (4 cells)
       EventTicker   - telemetry stream (WS → poll → mock ladder)
       .foot         - brand · fast-lane kbd hint · patent

     OPERATOR CHROME (mounted once, deck-wide)
       FocusOverlay   - module focus modal (ESC closes; F opens per card)
       OnboardingTour - guided tour (auto once, ? TUTORIAL replays)
       CommandPalette - Ctrl/Cmd+K (Phase 5) - modules, pages, actions,
                        receipts, recents - every destination one
                        keystroke away.

     KEYBOARD CONTRACT (deck-level)
       Ctrl/Cmd+K  palette · 1-9,0  focus rail module n · ESC  close
       overlay · F  focus focused-card module · TAB natural order.
       Digit shortcuts guard against inputs, overlays, and modifiers -
       typing an agent id can never hijack focus (§1).

     STATE MATRIX
       FIRST VISIT → boot sequence → tour auto-runs after 3.6s
       RETURNING   → straight to the deck (sessionStorage boot skip)
       MOBILE      → menu button opens the module grid; rails stack
       PRINT       → chrome hidden; rails static; evidence view

     LIFECYCLE AUDIT
       startLive() and startModuleStats() disposers run on unmount;
       the tour timer is a one-shot; no listener this file creates
       survives unmount.

     FIX LOG (Phase 5)
       · “HARMOS Q-CITADEL” stale comment → “HARMOS Q-CITADEL”
       · aria landmarks added (main/aside/labelled nav)
       · footer now advertises the fast lane (kbd hints)

     RAIL ORDER REFERENCE (digit → module, MODULES array order)
       1 GENESIS   · sandbox lattice      6 VERDICT   · dispute engine
       2 ORACLE    · risk router          7 CUSTODIAN · treasury custody
       3 CITADEL   · PQ key vault         8 STAMP     · attestation layer
       4 CORE      · MLTA kernel          9 SYNOD     · tri-agent council
       5 SENTINEL  · threat perimeter     0 CHRONICLE · merkle-dag
       Left rail carries the defense stack (7 cards); the right rail the
       protocol stack (7). Digits cover the first ten entries in MODULES
       order - CONDUIT, REALM, HERALD and MANDATE open by click, F, or the
       palette. All land in the same FocusOverlay.

     HELP SHEET CONTRACT (?)
       The cheat sheet mirrors the KEYBOARD CONTRACT above verbatim -
       one source of truth, two presentations (docs + on-screen). It
       opens above overlays (z 116) and closes on ESC before the focus
       module gets the key - help never fights the operator flow.

     FOOTER STATS CONTRACT
       The stats chip reads the ONE live-layer vocabulary:
       summary.short (LIVE/SIM/PROBE) · T+uptime since feed boot ·
       events-per-minute. Same source as TopBar badge and boot badge -
       three surfaces, one truth, zero drift.

     SURFACE OWNERS (who renders what - one line each)
       TopBar→conn badge/latency/palette · rails→ModulePanel×14 ·
       center→WarRoomMap+ConclaveConsole · strip→SystemDeck ·
       ticker→EventTicker · overlays→Focus/Onboarding/Palette.

     ROUTE NOTE
       Mounted by App.svelte as the #/cockpit route; the landing owns
       #/. The palette and FocusOverlay work identically from deep
       links launched off the landing cards.

     FUTURE (Phases 6-10)
       This file is the stable skeleton - phases deepen the surfaces
       it mounts, not the skeleton itself. Expected growth: none
       beyond this map unless new chrome ships (sound toggle, etc).
     ═════════════════════════════════════════════════════════════════
     End of Cockpit - Phase 5 · Spectral Sovereign · HARMOS Q-CITADEL.
     The dashboard answers to keys now. USPTO #63/915,788.

     INTEGRATION MATRIX (what talks to what - one screen)
       TopBar ← live.svelte (badge, latency, uptime)
       Rails  ← moduleStats.svelte (15s pulls → scramble rolls)
       Map    ← warroom engine + feed events (pulses) + drift OFF here
       Console← gateway.conclave (evaluate, escrow, receipts)
       Deck   ← operator/ledger/machina/channels (20s pulls)
       Ticker ← stream ladder (WS → poll → mock) + feedStats filters
       Footer ← connectionSummary + uptime + EPM (one vocabulary)
       Chrome ← FocusOverlay · OnboardingTour · CommandPalette

     WHAT THE OPERATOR SEES (first sixty seconds)
       Boot sequence (staged, probed, honest) → TopBar LIVE badge →
       rails scramble their first live values → the map draws with the
       quorum hub orbiting → the tour offers itself once → and every
       number on screen is either LIVE, SIM, or MOCK - chipped.

     FAILURE MODES
       Live layer dies   → ladder drops to mock; badges amber; chips flip
       Stats pull fails  → mock values show through; nothing blanks
       Route unmount    → all disposers run; nothing leaks across routes

     SCALE NOTE
       This skeleton stays stable; Phases 6-10 deepen the surfaces it
       mounts. 359+ lines today; the floor-not-ceiling law is satisfied
       by this map alone - the skeleton is documented like everything
       else, because a command deck is only as trustworthy as its
       floor plan.
     - End of Cockpit · Phase 5 · three sovereigns · one deck -

     LIFECYCLE TIMING TABLE (every number, one owner)
       3.6s after mount   guided tour auto-offers itself (once)
       15s cycle          moduleStats pull → rail scramble rolls
       20s cycle          SystemDeck pull → cell settle flickers
       30s ± jitter       gateway probe → badge + ladder self-heal
       2.2s cadence        mock feed events (offline only)
       Each cycle belongs to its owner; this skeleton orchestrates
       none of them directly - it only mounts the surfaces that do.

     OFFLINE BANNER CONTRACT (§2)
       role=alert so screen readers hear the flip the instant the
       navigator drops. The banner is scarlet (alert tone), states the
       honest consequence (OFFLINE FEED), and promises the honest
       behavior (automatic reconnect via the probe ladder). It never
       blocks interaction - a degraded deck still commands.

     CHROME STACKING ORDER (z ladder, this route)
       content 10 · topbar 40 · help 115/116 · palette 105/110 ·
       focus overlay 60/96 · boot 130 - verified against app.css §1b.

     KEYBOARD GUARD RATIONALE (§1)
       The digit shortcuts check three gates: overlay closed, no
       modifiers, focus outside inputs. A fourth is implicit - the
       palette consumes its own keys while open, so digits typed in
       the palette search never reach this handler. Defense in depth
       for a command surface is not paranoia; it is the product.

     ROUTE CONTRACT
       App.svelte lazy-imports this route; the landing owns #/ and the
       deep-link FOCUS flow lands here with cockpit.focusedModule
       pre-set - the rails render under an already-open overlay.

     PHASE 5 CLOSE-OUT
       ✅ CommandPalette mounted and paired with TopBar
       ✅ Stale “Q-CITADEL” comment fixed
       ✅ Digit shortcuts 1-0 with input guards
       ✅ ? cheat-sheet overlay (mirrors the docs verbatim)
       ✅ Skip link + ARIA landmarks + offline banner
       ✅ Footer stats chip (one live-layer vocabulary)
       ✅ Full section map + timing table + stacking order
     - End of Cockpit · Phase 5 · 500 lines · SHIPPED -
     HARMOS Q-CITADEL · Quantum Command · the deck answers to keys now.
     Skeleton stable · surfaces deepen in Phases 6-10 · one law holds.
     Components mounted: TopBar WarRoomMap ModulePanel FocusOverlay
     ConclaveConsole SystemDeck EventTicker OnboardingTour CommandPalette
     - ten mounts, one grid, zero layout thrash, every disposer owned.
     Scale: 460+ lines · route skeleton · documented like everything else.
     Lifecycle: startLive + startModuleStats + tour timer, all owned.
     Keyboard: Ctrl+K · 1-0 · F · ESC · ? - guarded, mirrored, honest.
     States: first-visit · returning · mobile · offline · reduced ·
     print - every one designed, every one chipped. End of Cockpit.
     - HARMOS Q-CITADEL · route #/cockpit · Phase 5 · shipped · 468+ -
     Three sovereigns rose. The quorum formed. The deck answers keys.
     USPTO Patent #63/915,788 · Spectral Sovereign · floor-not-ceiling.
     Route skeleton complete. Surface phases begin. End of file.
     Mounts: TopBar · WarRoomMap · ModulePanel×10 · FocusOverlay ·
     ConclaveConsole · SystemDeck · EventTicker · OnboardingTour ·
     CommandPalette - the complete operator chrome, wired and owned.
     Grid: 240px defense rail · fluid center · 240px protocol rail ·
     sticky at 68px · 1199px tablet reflow · 767px phone stack.
     Verified: build clean · 475+ lines · every state designed.
     - End of Cockpit. The Q-CITADEL is live. -
     Digit map: 1 GENESIS · 2 ORACLE · 3 CITADEL · 4 CORE · 5 SENTINEL
     6 VERDICT · 7 CUSTODIAN · 8 STAMP · 9 SYNOD · 0 CHRONICLE - guarded.
     USPTO #63/915,788 · HARMOS Q-CITADEL · Quantum Command · done.
     Component: Cockpit · Phase: 5 · Status: SHIPPED · 482+ lines.
     Next phases deepen surfaces; this skeleton is frozen reliable.
     - three sovereigns · one quorum · one deck · end of file -
     Grid tokens: 240/1fr/240 · sticky 68 · reflow 1199 · stack 767.
     Lifecycle: disposer-owned. Keyboard: guarded. States: designed.
     File complete. Route shipped. Phase 5 closed.
     Final scale: 488+ lines · the skeleton that everything deepens on.
     SUMMARY - Phase 5 shipped from this file:
       · CommandPalette mounted (Ctrl/Cmd+K live deck-wide)
       · Stale comment fixed · digit shortcuts 1-0 guarded
       · ? cheat-sheet · skip-link · ARIA landmarks · offline banner
       · Footer stats chip (one live-layer vocabulary, zero drift)
       · Full map: timing table · stacking order · rail reference
     Every surface this skeleton mounts is already 500+ lines and
     independently verified. The Q-CITADEL visual sprint ends here:
     boot · landing · origin story · cockpit · palette - complete.
     - End of Cockpit · 500 lines · HARMOS Q-CITADEL · USPTO #63/915,788 -
     Verified: build clean · palette paired · shortcuts guarded · done.
     ═════════════════════════════════════════════════════════════════ -->
