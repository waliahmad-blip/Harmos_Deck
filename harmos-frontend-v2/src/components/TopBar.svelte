<script lang="ts">
  import { CONSOLE_ROUTES, type ConsoleDepthRole } from "../lib/consoleRoutes";
  import { consoleState } from "../lib/suiteState.svelte";
  import { route, go } from "../lib/router.svelte";
  import { gate, zeroizeOperatorSession } from "../lib/gateState.svelte";
  import { link } from "../lib/live.svelte";
  import ThemeToggle from "./ThemeToggle.svelte";

  const activePath = $derived(route.path);
  const onSandbox = $derived(activePath === "/sandbox" || activePath.startsWith("/sandbox/"));
  const onAudit = $derived(activePath === "/audit" || activePath.startsWith("/audit/"));

  function navigate(path: string): void {
    gate.stage = "console";
    go(path);
    if (typeof window !== "undefined") {
      window.scrollTo({ top: 0, behavior: "auto" });
    }
  }

  function goHome(event: MouseEvent): void {
    event.preventDefault();
    navigate("/");
  }

  function openClearance(): void {
    gate.lockOpen = true;
  }

  function openDomains(): void {
    gate.stage = "gateway";
    if (activePath === "/notary" || activePath.startsWith("/notary/")) {
      go("/");
    }
    if (typeof window !== "undefined") {
      window.scrollTo({ top: 0, behavior: "auto" });
    }
  }

  function lockNow(): void {
    zeroizeOperatorSession();
  }

  function onRole(r: ConsoleDepthRole): void {
    consoleState.setDepthRole(r);
  }
</script>

<header class="topbar glass-2" aria-label="Harmos AI console navigation">
  <span class="tb-laser-sheen" aria-hidden="true"></span>
  <span class="tb-laser-top" aria-hidden="true"></span>

  <div class="tb-brand">
    <a class="tb-emblem brand-logo" href="#/" data-nav aria-label="Harmos AI Bastion Home" onclick={goHome}>
      <svg viewBox="0 0 36 36" width="30" height="30" aria-hidden="true">
        <polygon points="18,2 33,10.5 33,25.5 18,34 3,25.5 3,10.5" fill="none" stroke="currentColor" stroke-width="1.5" opacity="0.65" />
        <path d="M11 10 L15 10 L15 16.5 L21 16.5 L21 10 L25 10 L25 26 L21 26 L21 19.5 L15 19.5 L15 26 L11 26 Z" fill="currentColor" />
      </svg>
    </a>
    <div class="tb-wordmark">
      <a class="tb-logo font-display spectral-text" href="#/" data-nav onclick={goHome}>HARMOS AI</a>
      <span class="tb-sub mono">
        <span class="pulse-dot q-sync" class:proof={link.gatewayUp} class:amber={!link.gatewayUp}></span>
        <span>{link.gatewayUp ? "GATEWAY LIVE" : "GATEWAY STANDBY"} · PRE-SETTLEMENT CONSOLE</span>
      </span>
    </div>
  </div>

  <nav class="tb-nav" aria-label="Primary routes">
    {#each CONSOLE_ROUTES as item, idx}
      {@const current = gate.stage === "console" && (item.path === "/" ? activePath === "/" : activePath === item.path || activePath.startsWith(`${item.path}/`))}
      <button
        type="button"
        class="tb-link btn-ghost mono"
        class:active={current}
        class:notary-link={item.isolatedVerifierView}
        data-nav
        onclick={() => navigate(item.path)}
      >
        <span class="tb-idx">0{idx + 1}</span>
        <span>{item.name}</span>
        {#if current}
          <i class="tb-active-laser" aria-hidden="true"></i>
        {/if}
      </button>
    {/each}

    <button
      type="button"
      class="tb-link tb-sandbox-link btn-ghost mono"
      class:active={onSandbox}
      data-nav
      onclick={() => navigate("/sandbox")}
      title="Non-settlement Forensic Sandbox & 16-row attack docket"
    >
      <span class="tb-sb-dot" aria-hidden="true"></span>
      <span class="tb-idx">06</span>
      <span>Sandbox</span>
      <span class="tb-sb-tag">SIM</span>
      {#if onSandbox}
        <i class="tb-active-laser" aria-hidden="true"></i>
      {/if}
    </button>
    <button
      type="button"
      class="tb-link tb-audit-link btn-ghost mono"
      class:active={onAudit}
      data-nav
      onclick={() => navigate("/audit")}
      title="Audit methodology and verification framework"
    >
      <span class="tb-sb-dot" aria-hidden="true"></span>
      <span class="tb-idx">07</span>
      <span>Audit</span>
      <span class="tb-sb-tag">DOC</span>
      {#if onAudit}
        <i class="tb-active-laser" aria-hidden="true"></i>
      {/if}
    </button>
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

    <button type="button" class="tb-gate btn-ghost mono" class:unlocked={gate.unlocked} data-nav onclick={openClearance} title={gate.unlocked ? `RAM-only operator vault verified at ${gate.verifiedAtUtc || "live"} (15m frontend idle watchdog)` : "Open ClearanceGate to authenticate"}>
      <span class="pulse-dot" class:amber={!gate.unlocked}></span>
      <span>{gate.unlocked ? `VAULT ${gate.sessionFingerprint || "LIVE"}` : "CLEARANCE GATE"}</span>
    </button>

    {#if gate.unlocked}
      <button type="button" class="tb-lock btn-ghost mono" onclick={lockNow} title="Zeroize operator token from RAM immediately">
        LOCK
      </button>
    {/if}
  </div>

  <div class="tb-laser-rail" aria-hidden="true">
    <span class="tb-laser-core"></span>
    <span class="tb-laser-counter"></span>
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
    padding: 0.74rem 1.25rem 0.82rem;
    border-bottom: 1px solid rgb(var(--pal-00e5ff) / 0.36);
    background: linear-gradient(
      180deg,
      rgb(var(--pal-05070c) / 0.94),
      rgb(var(--pal-080e16) / 0.88)
    );
    box-shadow:
      0 12px 38px rgb(var(--pal-000000) / 0.42),
      0 1px 22px rgb(var(--pal-00e5ff) / 0.14),
      inset 0 1px 0 rgb(var(--pal-4aeff7) / 0.22);
    overflow: hidden;
    isolation: isolate;
  }

  .tb-laser-sheen {
    position: absolute;
    inset: 0;
    pointer-events: none;
    background: linear-gradient(
      112deg,
      transparent 38%,
      rgb(var(--pal-00e5ff) / 0.09) 48%,
      rgb(var(--pal-3df08a) / 0.13) 50%,
      rgb(var(--pal-f59e0b) / 0.08) 52%,
      transparent 62%
    );
    transform: translateX(-135%) skewX(-20deg);
    animation: tb-laser-sheen 7.8s cubic-bezier(0.22, 1, 0.36, 1) infinite;
  }

  .tb-laser-top {
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 1px;
    pointer-events: none;
    background: linear-gradient(
      90deg,
      transparent 4%,
      rgb(var(--pal-00e5ff) / 0.55) 28%,
      rgb(var(--pal-3df08a) / 0.72) 50%,
      rgb(var(--pal-00e5ff) / 0.55) 72%,
      transparent 96%
    );
  }

  .tb-laser-rail {
    position: absolute;
    left: 0;
    right: 0;
    bottom: 0;
    height: 2.5px;
    pointer-events: none;
    background: rgb(var(--pal-00e5ff) / 0.14);
    overflow: hidden;
  }

  .tb-laser-core,
  .tb-laser-counter {
    position: absolute;
    top: 0;
    bottom: 0;
    width: 34%;
    border-radius: 999px;
    background: linear-gradient(
      90deg,
      transparent 0%,
      rgb(var(--pal-00e5ff) / 0.45) 25%,
      rgb(var(--pal-4aeff7)) 50%,
      rgb(var(--pal-3df08a)) 62%,
      transparent 100%
    );
    box-shadow:
      0 0 14px rgb(var(--pal-00e5ff) / 0.9),
      0 0 26px rgb(var(--pal-3df08a) / 0.65);
    animation: tb-laser-beam 4.4s linear infinite;
  }

  .tb-laser-counter {
    width: 22%;
    background: linear-gradient(
      90deg,
      transparent 0%,
      rgb(var(--pal-f59e0b) / 0.75) 48%,
      rgb(var(--pal-00e5ff)) 60%,
      transparent 100%
    );
    animation-duration: 6.2s;
    animation-direction: reverse;
    opacity: 0.78;
  }

  .tb-brand,
  .tb-nav,
  .tb-controls {
    position: relative;
    z-index: 1;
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
    filter: drop-shadow(0 0 8px rgb(var(--pal-00e5ff) / 0.35));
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
    gap: 0.42rem;
    padding: 0.22rem 0.3rem;
    border-radius: 9px;
    border: 1px solid rgb(var(--pal-223048) / 0.75);
    background: rgb(var(--pal-05070c) / 0.52);
  }
  .tb-link {
    position: relative;
    overflow: hidden;
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    gap: 0.42rem;
    padding: 0.44rem 0.8rem;
    border-radius: 6px;
    font-size: 0.72rem;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    transition:
      border-color 180ms ease,
      background 180ms ease,
      color 180ms ease,
      box-shadow 180ms ease,
      transform 180ms ease;
  }
  .tb-link:hover {
    transform: translateY(-1px);
    border-color: rgb(var(--pal-00e5ff) / 0.55);
    box-shadow: 0 0 14px rgb(var(--pal-00e5ff) / 0.18);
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
    background: rgb(var(--pal-00e5ff) / 0.16);
    color: var(--proof, rgb(var(--pal-00e5ff)));
    box-shadow:
      0 0 20px rgb(var(--pal-00e5ff) / 0.26),
      inset 0 1px 0 rgb(var(--pal-4aeff7) / 0.35);
  }
  .tb-link.active .tb-idx {
    color: var(--proof, rgb(var(--pal-00e5ff)));
  }
  .tb-active-laser {
    position: absolute;
    left: 8px;
    right: 8px;
    bottom: 0;
    height: 2px;
    border-radius: 999px;
    background: linear-gradient(
      90deg,
      rgb(var(--pal-00e5ff)),
      rgb(var(--pal-3df08a)),
      rgb(var(--pal-00e5ff))
    );
    box-shadow: 0 0 10px rgb(var(--pal-00e5ff) / 0.9);
  }
  .tb-link.notary-link {
    border-color: rgb(var(--pal-10b981) / 0.45);
    color: var(--intel, rgb(var(--pal-3df08a)));
  }
  .tb-sandbox-link {
    border-color: rgb(var(--pal-f59e0b) / 0.55);
    background: linear-gradient(
      135deg,
      rgb(var(--pal-f59e0b) / 0.12),
      rgb(var(--pal-00e5ff) / 0.1)
    );
    color: var(--amber, rgb(var(--pal-f59e0b)));
  }
  .tb-sandbox-link:hover,
  .tb-sandbox-link.active {
    border-color: rgb(var(--pal-f59e0b) / 0.92);
    background: linear-gradient(
      135deg,
      rgb(var(--pal-f59e0b) / 0.22),
      rgb(var(--pal-00e5ff) / 0.16)
    );
    color: var(--amber, rgb(var(--pal-f59e0b)));
    box-shadow:
      0 0 20px rgb(var(--pal-f59e0b) / 0.28),
      inset 0 1px 0 rgb(var(--pal-f59e0b) / 0.35);
  }
  .tb-sandbox-link.active .tb-idx {
    color: var(--amber, rgb(var(--pal-f59e0b)));
  }
  .tb-sb-dot {
    width: 6px;
    height: 6px;
    border-radius: 999px;
    background: rgb(var(--pal-f59e0b));
    box-shadow: 0 0 9px rgb(var(--pal-f59e0b) / 0.95);
    animation: tb-sandbox-beacon 2.4s ease-in-out infinite;
  }
  .tb-sb-tag {
    font-size: 0.54rem;
    padding: 0.08rem 0.34rem;
    border-radius: 4px;
    border: 1px solid rgb(var(--pal-f59e0b) / 0.5);
    background: rgb(var(--pal-05070c) / 0.65);
    letter-spacing: 0.08em;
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

  @keyframes tb-laser-beam {
    0% { transform: translateX(-115%); }
    100% { transform: translateX(395%); }
  }

  @keyframes tb-laser-sheen {
    0%, 62% { transform: translateX(-135%) skewX(-20deg); opacity: 0; }
    72% { opacity: 1; }
    100% { transform: translateX(155%) skewX(-20deg); opacity: 0; }
  }

  @keyframes tb-sandbox-beacon {
    0%, 100% { transform: scale(0.88); opacity: 0.6; }
    50% { transform: scale(1.22); opacity: 1; }
  }

  @media (prefers-reduced-motion: reduce) {
    .tb-laser-sheen,
    .tb-laser-core,
    .tb-laser-counter,
    .tb-sb-dot {
      animation: none !important;
    }
    .tb-link {
      transition: none !important;
    }
  }
</style>
