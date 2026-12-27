<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // ModuleDock - ALL-FEATURE QUICK LAUNCH STRIP (replaces ModuleGrid)
  // ─────────────────────────────────────────────────────────────────────
  // The old ModuleGrid rendered 8 big cards whose names duplicated the
  // rail panels (SYNOD/ORACLE/GENESIS/CITADEL/CONDUIT/STAMP appear in
  // both places). The dock kills that repetition: every feature surface
  // appears exactly once as a card (rails), and exactly once as a slim
  // launch item here - icon, name, live status dot, nothing more.
  //
  // COVERAGE - ALL 12 MODULE SURFACES, NONE MISSING
  //   Routes (navigate):  SYNOD ORACLE GENESIS CITADEL CONDUIT MACHINA
  //                       STAMP FLEET SENTINEL  → go("/<id>")
  //   Rail-only (focus):  CORE · REALM          → focusModule(id)
  //   Rail panels stay the single detailed view; the dock is the single
  //   navigation strip. One feature = one card + one dock item, never
  //   two cards.
  //
  // STATUS DOT CONTRACT
  //   live  - the 15s moduleStats pull has landed for this module
  //   sim   - gateway reachable but this module returned SPEC
  //   mock  - gateway offline; blueprint fallback on the rail card
  //   Dot colors ride the existing app.css chip vocabulary (zero drift).
  //
  // ANIMATION NOTE
  //   No new keyframes: dots reuse the global `breathe`, items reuse the
  //   existing hover-lift vocabulary. The SovereignChamber above and every
  //   existing deck animation are untouched by this component.
  // USPTO Patent #63/915,788 · Three sovereigns. One quorum.
  // ═════════════════════════════════════════════════════════════════════
  import { liveStats } from "../lib/moduleStats.svelte";
  import { link } from "../lib/live.svelte";
  import { go } from "../lib/router.svelte";

  interface DockItem {
    id: string;
    name: string;
    icon: string;
    /** CSS color token for the icon + status accent */
    accent: string;
    /** True when a dedicated full page exists at #/<id> */
    hasRoute: boolean;
    /** True when the icon is the inline hex-coin SVG instead of a glyph */
    svg?: boolean;
    /** True when the icon renders larger than the 12px glyph standard */
    big?: boolean;
  }

  /** Route-owning modules get their icon/role from the retired grid
   *  (identical accents, so muscle memory survives the swap). CORE and
   *  REALM are rail-only surfaces - they open the FocusOverlay instead. */
  const PRIMARY_ITEMS: DockItem[] = [
    { id: "bazar",  name: "BAZAR",  icon: "⬡", accent: "var(--aegis)",  hasRoute: true, svg: true, big: true },
    { id: "agora",  name: "AGORA",  icon: "⬢", accent: "var(--steel-violet)", hasRoute: true },
    { id: "verify", name: "VERIFY", icon: "◈", accent: "var(--intel)",  hasRoute: true },
    { id: "kun",    name: "KUN",    icon: "⟁", accent: "var(--alert)",  hasRoute: true },
  ];

  const PROFILE_ENTRY: DockItem = {
    id: "profile",
    name: "PROFILE · LABS",
    icon: "◉",
    accent: "var(--harmos)",
    hasRoute: true,
  };

  function status(id: string): "live" | "sim" | "mock" {
    if ((liveStats as Record<string, unknown>)[id]) return "live";
    return link.gatewayUp ? "sim" : "mock";
  }

  function launch(item: DockItem): void {
    go("/" + item.id);
  }
</script>

<nav data-tour="dock" class="dock" aria-label="Primary deck navigation">
  <div class="dock-head mono">
    <span class="dh-label">PRIMARY NAVIGATION</span>
    <span class="dh-count">OPERATOR MODULES MOVED TO PROFILE → LABS</span>
  </div>
  <div class="dock-strip hud-panel">
    {#each PRIMARY_ITEMS as item (item.id)}
      {@const s = status(item.id)}
      <button
        type="button"
        data-nav
        class="dock-item"
        onclick={() => launch(item)}
        aria-label="{item.name} - open primary surface"
        title="{item.name} · {s.toUpperCase()}"
      >
        <span class="di-icon" class:big={item.big} style="color:{item.accent}">
          {#if item.svg}
            <svg viewBox="0 0 96 96" width="18" height="18" aria-hidden="true">
              <circle cx="48" cy="48" r="32" fill="none" stroke="currentColor" stroke-width="5"/>
              <circle cx="48" cy="48" r="25" fill="none" stroke="currentColor" stroke-width="1.8" opacity="0.45"/>
              <polygon points="48,32 62,40 62,56 48,64 34,56 34,40" fill="none" stroke="var(--intel)" stroke-width="4.5"/>
              <circle cx="48" cy="48" r="4.5" fill="var(--intel)"/>
              <path class="coin-shine" d="M30 26 a30 30 0 0 1 20 -8" fill="none" stroke="var(--ink-hi, var(--ink))" stroke-width="4" opacity="0.6" stroke-linecap="round"/>
            </svg>
          {:else}
            {item.icon}
          {/if}
        </span>
        <span class="di-name mono">{item.name}</span>
        <span
          class="di-dot breathe"
          class:live={s === "live"}
          class:sim={s === "sim"}
          class:mock={s === "mock"}
          aria-hidden="true"
        ></span>
      </button>
    {/each}
    <span class="dock-sep" aria-hidden="true"></span>
    <button
      type="button"
      data-nav
      class="dock-item dock-profile"
      onclick={() => launch(PROFILE_ENTRY)}
      aria-label="Profile account menu and Labs console"
      title="Identity, Security, Activity, Reputation, Preferences & Labs"
    >
      <span class="di-icon" style="color:{PROFILE_ENTRY.accent}">{PROFILE_ENTRY.icon}</span>
      <span class="di-name mono">{PROFILE_ENTRY.name}</span>
    </button>
  </div>
</nav>

<style>
  .dock { width: 100%; display: flex; flex-direction: column; gap: 6px; }

  .dock-head { display: flex; justify-content: space-between; align-items: center; padding: 0 4px; }
  .dh-label { font-size: 8px; letter-spacing: 0.28em; color: rgba(122,160,210,0.35); }
  .dh-count { font-size: 8px; letter-spacing: 0.14em; color: rgba(122,160,210,0.25); }

  .dock-strip {
    display: flex; flex-wrap: wrap; align-items: center; justify-content: center;
    gap: 4px 6px; padding: 8px 10px;
  }

  .dock-item {
    display: inline-flex; align-items: center; gap: 7px;
    padding: 6px 11px; border-radius: 6px;
    background: transparent; border: 1px solid transparent;
    cursor: pointer;
    transition: background 0.2s var(--ease-out), border-color 0.2s var(--ease-out), transform 0.2s var(--ease-out);
  }
  .dock-item:hover {
    background: rgba(122,160,210,0.07);
    border-color: rgba(122,160,210,0.16);
    transform: translateY(-1px);
  }
  .dock-item:active { transform: scale(0.97); }
  .dock-item:focus-visible { outline: 2px solid var(--proof); outline-offset: 1px; }

  .di-icon { font-size: 12px; line-height: 1; filter: drop-shadow(0 0 5px currentColor); display: inline-flex; align-items: center; }
  /* BAZAR hex-coin: 18px against the 12px glyph standard - visibly larger,
     on purpose. The gold ring glows a touch wider too. */
  .di-icon.big svg { width: 18px; height: 18px; display: block; filter: drop-shadow(0 0 7px currentColor); }

  /* Phase 20b: flagship motion - the coin's shine arc orbits on a slow
     nine-second sweep, so the marketplace mark reads alive in the strip
     it leads. Component-scoped keyframes only; the no-global-keyframes
     law stands, and reduced motion leaves the coin perfectly still. */
  .coin-shine {
    transform-box: view-box;
    transform-origin: 48px 48px;
    animation: dockcoin-sweep 9s linear infinite;
  }
  @keyframes dockcoin-sweep { to { transform: rotate(360deg); } }
  @media (prefers-reduced-motion: reduce) { .coin-shine { animation: none; } }
  .di-name { font-size: 8.5px; letter-spacing: 0.12em; color: var(--ink-dim); }
  .dock-item:hover .di-name { color: var(--ink); }

  .di-dot { width: 5px; height: 5px; border-radius: 50%; flex-shrink: 0; }
  .di-dot.live { background: var(--intel); box-shadow: 0 0 5px var(--intel); }
  .di-dot.sim  { background: var(--amber); box-shadow: 0 0 5px var(--amber); }
  .di-dot.mock { background: var(--ink-faint); box-shadow: none; }

  @media (max-width: 768px) {
    .dock-strip { gap: 3px 4px; padding: 7px 8px; }
    .dock-item { padding: 5px 8px; }
    .di-name { font-size: 7.5px; }
  }
  @media (prefers-reduced-motion: reduce) {
    .dock-item { transition: none; }
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }

  .dock-sep {
    width: 1px;
    align-self: stretch;
    margin: 4px 6px;
    background: var(--line);
    flex-shrink: 0;
  }
  .dock-profile {
    border-color: var(--line-strong, var(--line));
  }
</style>
