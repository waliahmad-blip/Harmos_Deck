<script lang="ts">
  import { CONSOLE_ROUTES, type ConsoleDepthRole } from "../lib/consoleRoutes";
  import { consoleState } from "../lib/suiteState.svelte";
  import { route, go } from "../lib/router.svelte";
  import { gate, zeroizeOperatorSession } from "../lib/gateState.svelte";
  import { link } from "../lib/live.svelte";
  import ThemeToggle from "./ThemeToggle.svelte";

  const activePath = $derived(route.path);

  function openClearance(): void {
    gate.lockOpen = true;
  }

  function openDomains(): void {
    gate.stage = "gateway";
  }

  function lockNow(): void {
    zeroizeOperatorSession();
  }

  function onRole(r: ConsoleDepthRole): void {
    consoleState.setDepthRole(r);
  }
</script>

<header class="topbar glass-2" aria-label="Harmos AI console navigation">
  <div class="tb-brand">
    <a class="tb-emblem brand-logo" href="#/" data-nav aria-label="Harmos AI Bastion Home">
      <svg viewBox="0 0 36 36" width="30" height="30" aria-hidden="true">
        <polygon points="18,2 33,10.5 33,25.5 18,34 3,25.5 3,10.5" fill="none" stroke="currentColor" stroke-width="1.5" opacity="0.65" />
        <path d="M11 10 L15 10 L15 16.5 L21 16.5 L21 10 L25 10 L25 26 L21 26 L21 19.5 L15 19.5 L15 26 L11 26 Z" fill="currentColor" />
      </svg>
    </a>
    <div class="tb-wordmark">
      <a class="tb-logo font-display spectral-text" href="#/" data-nav>HARMOS AI</a>
      <span class="tb-sub mono">
        <span class="pulse-dot q-sync" class:proof={link.gatewayUp} class:amber={!link.gatewayUp}></span>
        <span>{link.gatewayUp ? "GATEWAY LIVE" : "GATEWAY STANDBY"} · PRE-SETTLEMENT CONSOLE</span>
      </span>
    </div>
  </div>

  <nav class="tb-nav" aria-label="Primary routes">
    {#each CONSOLE_ROUTES as item, idx}
      {@const current = item.path === "/" ? activePath === "/" : activePath === item.path || activePath.startsWith(`${item.path}/`)}
      <button
        type="button"
        class="tb-link btn-ghost mono"
        class:active={current}
        class:notary-link={item.isolatedVerifierView}
        data-nav
        onclick={() => go(item.path)}
      >
        <span class="tb-idx">0{idx + 1}</span>
        <span>{item.name}</span>
      </button>
    {/each}
  </nav>

  <div class="tb-controls">
    <button type="button" class="tb-domain btn-ghost mono" onclick={openDomains} title="Switch sovereign domain portal">
      DOMAINS
    </button>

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

    <ThemeToggle />

    <button type="button" class="tb-gate btn-ghost mono" class:unlocked={gate.unlocked} data-nav onclick={openClearance} title={gate.unlocked ? `RAM-only operator vault verified at ${gate.verifiedAtUtc || "live"} (15m idle auto-lock)` : "Open ClearanceGate to authenticate"}>
      <span class="pulse-dot" class:amber={!gate.unlocked}></span>
      <span>{gate.unlocked ? `VAULT ${gate.sessionFingerprint || "LIVE"}` : "CLEARANCE GATE"}</span>
    </button>

    {#if gate.unlocked}
      <button type="button" class="tb-lock btn-ghost mono" onclick={lockNow} title="Zeroize operator token from RAM immediately">
        LOCK
      </button>
    {/if}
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
    padding: 0.7rem 1.25rem;
    border-bottom: 1px solid rgb(var(--pal-4aeff7) / 0.24);
    box-shadow: 0 10px 34px rgb(var(--pal-000000) / 0.25);
  }
  .tb-brand {
    display: flex;
    align-items: center;
    gap: 0.75rem;
  }
  .tb-emblem {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    color: var(--proof, rgb(var(--pal-00e5ff)));
    text-decoration: none;
  }
  .tb-wordmark {
    display: flex;
    flex-direction: column;
    gap: 0.1rem;
  }
  .tb-logo {
    font-size: 1rem;
    font-weight: 800;
    letter-spacing: 0.18em;
    text-decoration: none;
  }
  .tb-sub {
    display: inline-flex;
    align-items: center;
    gap: 0.42rem;
    font-size: 0.62rem;
    letter-spacing: 0.14em;
    color: var(--ink-dim);
  }
  .tb-nav {
    display: flex;
    flex-wrap: wrap;
    gap: 0.4rem;
  }
  .tb-link {
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    gap: 0.42rem;
    padding: 0.44rem 0.8rem;
    border-radius: 6px;
    font-size: 0.72rem;
    letter-spacing: 0.1em;
    text-transform: uppercase;
  }
  .tb-idx {
    font-size: 0.62rem;
    color: var(--ink-faint);
  }
  .tb-link:focus-visible {
    outline: 1px solid var(--proof, rgb(var(--pal-00e5ff)));
    outline-offset: 2px;
  }
  .tb-link.active {
    border-color: var(--proof, rgb(var(--pal-00e5ff)));
    background: rgb(var(--pal-00e5ff) / 0.14);
    color: var(--proof, rgb(var(--pal-00e5ff)));
    box-shadow: 0 0 18px rgb(var(--pal-00e5ff) / 0.2);
  }
  .tb-link.active .tb-idx {
    color: var(--proof, rgb(var(--pal-00e5ff)));
  }
  .tb-link.notary-link {
    border-color: rgb(var(--pal-10b981) / 0.45);
    color: var(--intel, rgb(var(--pal-3df08a)));
  }
  .tb-controls {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.48rem;
  }
  .tb-domain, .tb-lock {
    padding: 0.4rem 0.68rem;
    font-size: 0.66rem;
    letter-spacing: 0.1em;
    border-radius: 6px;
  }
  .tb-lock {
    border-color: rgb(var(--pal-ef4444) / 0.5);
    color: var(--alert, rgb(var(--pal-ef4444)));
  }
  .tb-role {
    display: inline-flex;
    border-radius: 6px;
    overflow: hidden;
    border: 1px solid rgb(var(--pal-3a4a62) / 0.7);
  }
  .tb-pill {
    cursor: pointer;
    border: none;
    padding: 0.4rem 0.62rem;
    font-size: 0.66rem;
    letter-spacing: 0.08em;
    background: rgb(var(--pal-080e16));
    color: var(--ink-dim);
    transition: background 180ms ease, color 180ms ease;
  }
  .tb-pill.active {
    background: rgb(var(--pal-00e5ff) / 0.18);
    color: var(--proof, rgb(var(--pal-00e5ff)));
  }
  .tb-gate {
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
    padding: 0.42rem 0.78rem;
    border-color: rgb(var(--pal-f59e0b) / 0.55);
    background: rgb(var(--pal-f59e0b) / 0.12);
    color: var(--amber, rgb(var(--pal-f59e0b)));
    font-size: 0.68rem;
    letter-spacing: 0.1em;
  }
  .tb-gate.unlocked {
    border-color: rgb(var(--pal-3df08a) / 0.55);
    background: rgb(var(--pal-3df08a) / 0.12);
    color: var(--intel, rgb(var(--pal-3df08a)));
  }
</style>
