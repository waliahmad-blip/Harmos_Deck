<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // ModuleDock — ALL-FEATURE QUICK LAUNCH STRIP (replaces ModuleGrid)
  // ─────────────────────────────────────────────────────────────────────
  // The old ModuleGrid rendered 8 big cards whose names duplicated the
  // rail panels (SYNOD/ORACLE/GENESIS/CITADEL/CONDUIT/STAMP appear in
  // both places). The dock kills that repetition: every feature surface
  // appears exactly once as a card (rails), and exactly once as a slim
  // launch item here — icon, name, live status dot, nothing more.
  //
  // COVERAGE — ALL 12 MODULE SURFACES, NONE MISSING
  //   Routes (navigate):  SYNOD ORACLE GENESIS CITADEL CONDUIT MACHINA
  //                       STAMP FLEET SENTINEL  → go("/<id>")
  //   Rail-only (focus):  CORE · REALM          → focusModule(id)
  //   Rail panels stay the single detailed view; the dock is the single
  //   navigation strip. One feature = one card + one dock item, never
  //   two cards.
  //
  // STATUS DOT CONTRACT
  //   live  — the 15s moduleStats pull has landed for this module
  //   sim   — gateway reachable but this module returned SPEC
  //   mock  — gateway offline; blueprint fallback on the rail card
  //   Dot colors ride the existing app.css chip vocabulary (zero drift).
  //
  // ANIMATION NOTE
  //   No new keyframes: dots reuse the global `breathe`, items reuse the
  //   existing hover-lift vocabulary. The SovereignChamber above and every
  //   existing deck animation are untouched by this component.
  // USPTO Patent #63/915,788 · Three sovereigns. One quorum.
  // ═════════════════════════════════════════════════════════════════════
  import { MODULES, focusModule } from "../lib/cockpit.svelte";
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
  }

  /** Route-owning modules get their icon/role from the retired grid
   *  (identical accents, so muscle memory survives the swap). CORE and
   *  REALM are rail-only surfaces — they open the FocusOverlay instead. */
  const ITEMS: DockItem[] = [
    { id: "synod",     name: "SYNOD",     icon: "◈", accent: "var(--harmos)",  hasRoute: true },
    { id: "oracle",    name: "ORACLE",    icon: "◉", accent: "var(--noorix)",  hasRoute: true },
    { id: "genesis",   name: "GENESIS",   icon: "◆", accent: "var(--aegis)",   hasRoute: true },
    { id: "citadel",   name: "CITADEL",   icon: "▣", accent: "var(--harmos)",  hasRoute: true },
    { id: "core",      name: "CORE",      icon: "⬡", accent: "var(--intel)",   hasRoute: false },
    { id: "sentinel",  name: "SENTINEL",  icon: "◎", accent: "var(--alert)",   hasRoute: true },
    { id: "stamp",     name: "STAMP",     icon: "✦", accent: "var(--harmos)",  hasRoute: true },
    { id: "chronicle", name: "CHRONICLE", icon: "✧", accent: "var(--aegis)",   hasRoute: false },
    { id: "conduit",   name: "CONDUIT",   icon: "◊", accent: "var(--noorix)",  hasRoute: true },
    { id: "realm",     name: "REALM",     icon: "◍", accent: "var(--intel)",   hasRoute: false },
    { id: "machina",   name: "MACHINA",   icon: "⚙", accent: "var(--aegis)",   hasRoute: true },
    { id: "fleet",     name: "FLEET",     icon: "❖", accent: "var(--noorix)",  hasRoute: true },
    { id: "verdict",   name: "VERDICT",   icon: "⚖", accent: "var(--alert)",   hasRoute: true },
    { id: "custodian", name: "CUSTODIAN", icon: "⬡", accent: "var(--aegis)",   hasRoute: true },
    { id: "herald",    name: "HERALD",    icon: "⌁", accent: "var(--harmos)",  hasRoute: true },
    { id: "agora",     name: "AGORA",     icon: "⬢", accent: "var(--noorix)",  hasRoute: true },
  ];

  // CHRONICLE has no dedicated route page either — the FocusOverlay owns
  // its deep surface (DAG explorer), same as CORE and REALM.
  const ROUTE_SET = new Set(["synod", "oracle", "genesis", "citadel", "conduit", "machina", "stamp", "fleet", "sentinel", "verdict", "custodian", "herald", "agora"]);

  /** Honest per-item status: live pull landed / gateway up / offline. */
  function status(id: string): "live" | "sim" | "mock" {
    if (liveStats[id]) return "live";
    return link.gatewayUp ? "sim" : "mock";
  }

  function launch(item: DockItem): void {
    if (ROUTE_SET.has(item.id)) go("/" + item.id);
    else focusModule(item.id);
  }
</script>

<nav data-tour="dock" class="dock" aria-label="Module dock — all feature surfaces">
  <div class="dock-head mono">
    <span class="dh-label">MODULE DOCK · ALL FEATURES</span>
    <span class="dh-count">{ITEMS.length} SURFACES</span>
  </div>
  <div class="dock-strip hud-panel">
    {#each ITEMS as item (item.id)}
      {@const s = status(item.id)}
      <button
        type="button"
        class="dock-item"
        onclick={() => launch(item)}
        aria-label="{item.name} — {item.hasRoute ? 'open module page' : 'focus module surface'}"
        title="{item.name} · {item.hasRoute ? 'OPEN PAGE' : 'FOCUS OVERLAY'} · {s.toUpperCase()}"
      >
        <span class="di-icon" style="color:{item.accent}">{item.icon}</span>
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

  .di-icon { font-size: 12px; line-height: 1; filter: drop-shadow(0 0 5px currentColor); }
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
</style>
