<script lang="ts">
  import { CONSOLE_ROUTES, SECTOR_PROFILES, type ConsoleDepthRole, type SectorProfileId } from "../lib/consoleRoutes";
  import { consoleState } from "../lib/suiteState.svelte";
  import { route, go } from "../lib/router.svelte";
  import { gate } from "../lib/gateState.svelte";
  import ThemeToggle from "./ThemeToggle.svelte";

  const activePath = $derived(route.path);

  function openClearance(): void {
    gate.lockOpen = true;
  }

  function onRole(r: ConsoleDepthRole): void {
    consoleState.setDepthRole(r);
  }

  function onSector(e: Event): void {
    const val = (e.currentTarget as HTMLSelectElement).value as SectorProfileId;
    consoleState.setSector(val);
  }
</script>

<header class="topbar" aria-label="Harmos AI console navigation">
  <div class="tb-brand">
    <a class="tb-logo font-display" href="#/" data-nav>HARMOS AI</a>
    <span class="tb-sub mono">PRE-SETTLEMENT SECURITY CONSOLE</span>
  </div>

  <nav class="tb-nav" aria-label="Primary routes">
    {#each CONSOLE_ROUTES as item}
      {@const current = item.path === "/" ? activePath === "/" : activePath === item.path || activePath.startsWith(`${item.path}/`)}
      <button
        type="button"
        class="tb-link mono"
        class:active={current}
        data-nav
        onclick={() => go(item.path)}
      >
        {item.name}
      </button>
    {/each}
  </nav>

  <div class="tb-controls">
    <div class="tb-role" role="group" aria-label="Console depth">
      <button
        type="button"
        class="tb-pill mono"
        class:active={consoleState.depthRole === "OPERATOR"}
        data-nav
        onclick={() => onRole("OPERATOR")}
      >OPERATOR</button>
      <button
        type="button"
        class="tb-pill mono"
        class:active={consoleState.depthRole === "AUDITOR"}
        data-nav
        onclick={() => onRole("AUDITOR")}
      >AUDITOR</button>
    </div>

    <select class="tb-select mono" aria-label="Institutional sector profile" value={consoleState.sector} onchange={onSector}>
      {#each SECTOR_PROFILES as s}
        <option value={s.id}>{s.label}</option>
      {/each}
    </select>

    <ThemeToggle />

    <button type="button" class="tb-gate mono" data-nav onclick={openClearance}>
      {gate.unlocked ? "CLEARANCE: ACTIVE" : "CLEARANCE GATE"}
    </button>
  </div>
</header>

<style>
  .topbar {
    position: sticky;
    top: 0;
    z-index: 90;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
    padding: 0.7rem 1.1rem;
    background: rgb(var(--pal-05070c) / 0.92);
    border-bottom: 1px solid rgb(var(--pal-4aeff7) / 0.22);
    backdrop-filter: blur(12px);
  }
  .tb-brand {
    display: flex;
    flex-direction: column;
    gap: 0.1rem;
  }
  .tb-logo {
    font-size: 0.98rem;
    font-weight: 800;
    letter-spacing: 0.14em;
    color: rgb(var(--pal-00e5ff));
    text-decoration: none;
  }
  .tb-sub {
    font-size: 0.64rem;
    letter-spacing: 0.14em;
    color: rgb(var(--pal-94a3b8, 148 163 184));
  }
  .tb-nav {
    display: flex;
    flex-wrap: wrap;
    gap: 0.4rem;
  }
  .tb-link {
    cursor: pointer;
    padding: 0.42rem 0.78rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-3a4a62) / 0.65);
    background: rgb(var(--pal-080e16) / 0.85);
    color: rgb(var(--pal-e8ecf1, 232 236 241));
    font-size: 0.74rem;
    letter-spacing: 0.08em;
    text-transform: uppercase;
  }
  .tb-link.active {
    border-color: rgb(var(--pal-00e5ff));
    background: rgb(var(--pal-00e5ff) / 0.14);
    color: rgb(var(--pal-00e5ff));
  }
  .tb-controls {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.5rem;
  }
  .tb-role {
    display: inline-flex;
    border-radius: 6px;
    overflow: hidden;
    border: 1px solid rgb(var(--pal-3a4a62) / 0.65);
  }
  .tb-pill {
    cursor: pointer;
    border: none;
    padding: 0.36rem 0.58rem;
    font-size: 0.68rem;
    background: rgb(var(--pal-080e16));
    color: rgb(var(--pal-94a3b8, 148 163 184));
  }
  .tb-pill.active {
    background: rgb(var(--pal-00e5ff) / 0.2);
    color: rgb(var(--pal-00e5ff));
  }
  .tb-select {
    padding: 0.36rem 0.55rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-3a4a62) / 0.65);
    background: rgb(var(--pal-080e16));
    color: rgb(var(--pal-e8ecf1, 232 236 241));
    font-size: 0.7rem;
  }
  .tb-gate {
    cursor: pointer;
    padding: 0.4rem 0.72rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-f59e0b) / 0.55);
    background: rgb(var(--pal-f59e0b) / 0.14);
    color: rgb(var(--pal-f59e0b));
    font-size: 0.7rem;
    letter-spacing: 0.08em;
  }
</style>
