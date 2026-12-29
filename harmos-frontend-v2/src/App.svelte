<script lang="ts">
  import { onMount, type Component } from "svelte";
  import TopBar from "./components/TopBar.svelte";
  import ClearanceGate from "./components/ClearanceGate.svelte";
  import BackendSyncBanner from "./components/BackendSyncBanner.svelte";
  import FeedHealth from "./components/FeedHealth.svelte";
  import PrimeVectorButton from "./components/PrimeVectorButton.svelte";
  import HarmosGuide from "./components/HarmosGuide.svelte";
  import BootSequence from "./components/BootSequence.svelte";
  import SectorGateway from "./components/SectorGateway.svelte";
  import SectorLanding from "./components/SectorLanding.svelte";
  import Bastion from "./routes/Bastion.svelte";
  import Sandbox from "./routes/Sandbox.svelte";
  import { api } from "./lib/api";
  import { probeGateway } from "./lib/live.svelte";
  import { gate, startIdleWatchdog } from "./lib/gateState.svelte";
  import { consoleState } from "./lib/suiteState.svelte";
  import { route, go } from "./lib/router.svelte";
  import { isNotaryRoute } from "./lib/deepLink";
  import type { SectorProfileId } from "./lib/consoleRoutes";

  type Lazy = () => Promise<{ default: Component<any> }>;
  const SCREENS: Record<string, Lazy> = {
    witness: () => import("./routes/Witness.svelte"),
    intercept: () => import("./routes/Intercept.svelte"),
    mandate: () => import("./routes/Mandate.svelte"),
    notary: () => import("./routes/Notary.svelte"),
    audit: () => import("./routes/Audit.svelte"),
  };

  const loaded = new Map<string, Promise<{ default: Component<any> }>>();
  function screen(name: string): Promise<{ default: Component<any> }> {
    let p = loaded.get(name);
    if (!p) {
      p = SCREENS[name]();
      p.catch((err: unknown) => {
        loaded.delete(name);
        const msg = err instanceof Error ? err.message : String(err ?? "");
        if (
          typeof window !== "undefined" &&
          /Failed to fetch dynamically imported module|Importing a module script failed|error loading dynamically imported module/i.test(msg)
        ) {
          try {
            const key = "harmos_chunk_reload_at";
            const last = Number(sessionStorage.getItem(key) ?? "0");
            if (!Number.isFinite(last) || Date.now() - last > 15_000) {
              sessionStorage.setItem(key, String(Date.now()));
              window.location.reload();
            }
          } catch {
            // sessionStorage unavailable
          }
        }
      });
      loaded.set(name, p);
    }
    return p;
  }

  onMount(() => {
    const syncAuth = () => {
      gate.unlocked = api.hasToken();
    };
    syncAuth();
    // If user deep-linked straight to a console sub-route, enter console immediately
    if (route.path !== "/" && !isNotaryRoute(route.path)) {
      gate.stage = "console";
    }
    if (!isNotaryRoute(route.path)) {
      void probeGateway();
    }
    const stopWatchdog = startIdleWatchdog();
    const onAuth = () => syncAuth();
    window.addEventListener("harmos-auth-ok", onAuth);
    window.addEventListener("harmos-auth-required", onAuth);
    return () => {
      stopWatchdog();
      window.removeEventListener("harmos-auth-ok", onAuth);
      window.removeEventListener("harmos-auth-required", onAuth);
    };
  });

  const page = $derived.by(() => {
    if (isNotaryRoute(route.path)) return "notary";
    switch (route.path) {
      case "/witness":   return "witness";
      case "/intercept": return "intercept";
      case "/mandate":   return "mandate";
      case "/sandbox":   return "sandbox";
      case "/notary":    return "notary";
      case "/audit":     return "audit";
      default:           return "bastion";
    }
  });

  const notaryReceiptId = $derived(
    route.path.startsWith("/notary/")
      ? decodeURIComponent(route.path.split("/")[2] ?? "")
      : ""
  );

  const pageTitle = $derived(
    page === "notary"
      ? "Harmos AI | Notary Verifier"
      : gate.stage === "boot"
        ? "Harmos AI | Sovereign Initialization"
        : gate.stage === "gateway"
          ? "Harmos AI | Sovereign Domains"
          : gate.stage === "sector"
            ? "Harmos AI | Institutional Briefing"
            : page === "witness"
              ? "Harmos AI | Witness"
              : page === "intercept"
                ? "Harmos AI | Intercept"
                : page === "mandate"
                  ? "Harmos AI | Mandate"
                  : page === "sandbox"
                    ? "Harmos AI | Forensic Sandbox"
                    : page === "audit"
                      ? "Harmos AI | Audit Methodology"
                    : "Harmos AI | Bastion"
  );

  function selectSector(id: SectorProfileId): void {
    consoleState.setSector(id);
    gate.stage = "sector";
  }

  function enterConsole(): void {
    gate.stage = "console";
    go("/");
  }

  function openNotary(): void {
    gate.stage = "console";
    go("/notary");
  }

  function openSandbox(): void {
    gate.stage = "console";
    go("/sandbox");
  }
</script>

{#if page === "notary"}
  <!-- Isolated regulator verifier: zero TopBar, zero ClearanceGate, zero internal telemetry -->
  <div class="notary-viewport">
    <div class="quantum-bg" aria-hidden="true"></div>
    <div class="quantum-grid" aria-hidden="true"></div>
    <TopBar />
    <div class="stage-layer">
      {#key notaryReceiptId}
        {#await screen("notary")}
          <div class="route-loading mono" aria-busy="true">Initializing isolated Notary verifier...</div>
        {:then mod}
          <mod.default receiptId={notaryReceiptId} />
        {:catch err}
          <p class="route-error mono" role="alert">Notary failed to load ({err?.message}). Reload to retry.</p>
        {/await}
      {/key}
    </div>
    <PrimeVectorButton currentPage="notary" isolated={true} />
<HarmosGuide />
  </div>
{:else}
  <div class="app-shell">
    <div class="pl-mesh" aria-hidden="true"></div>
    <div class="quantum-bg" aria-hidden="true"></div>
    <div class="quantum-grid" aria-hidden="true"></div>
    <div class="stage-layer">
      {#if gate.stage !== "boot"}
      <TopBar />
    {/if}
    {#if gate.stage === "boot"}
        <BootSequence
          onComplete={enterConsole}
          onOpenNotary={openNotary}
        />
      {:else if gate.stage === "gateway"}
        <SectorGateway
          onSelectSector={selectSector}
          onEnterConsole={enterConsole}
          onOpenNotary={openNotary}
          onReplayBoot={() => (gate.stage = "boot")}
        />
      {:else if gate.stage === "sector"}
        <SectorLanding
          sectorId={consoleState.sector}
          onSwitchSector={(id) => consoleState.setSector(id)}
          onBackToGateway={() => (gate.stage = "gateway")}
          onOpenClearance={() => (gate.lockOpen = true)}
          onEnterReadOnly={enterConsole}
          onOpenNotary={openNotary}
          onOpenSandbox={openSandbox}
        />
      {:else}

        {#key page}
          <div class="route-stage">
            {#if page === "bastion"}
              <Bastion />
            {:else if page === "sandbox"}
              <Sandbox
                initialSector={consoleState.sector}
                onOpenNotary={openNotary}
                onBack={enterConsole}
              />
            {:else}
              {#await screen(page)}
                <div class="route-loading mono" aria-busy="true">Loading surface...</div>
              {:then mod}
                <mod.default />
              {:catch err}
                <p class="route-error mono" role="alert">Screen failed to load ({err?.message}). Reload to retry.</p>
              {/await}
            {/if}
          </div>
        {/key}
      {/if}
    </div>
  </div>

  {#if gate.lockOpen}
    <ClearanceGate />
  {/if}

  {#if gate.stage === "console"}
    <BackendSyncBanner />
    <FeedHealth />
  {/if}
  {#if gate.stage !== "boot"}
    <PrimeVectorButton currentPage={page} />
  {/if}
{/if}

<svelte:head>
  <title>{pageTitle}</title>
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=5.0" />
</svelte:head>

<style>
  .app-shell, .notary-viewport {
    position: relative;
    width: 100%;
    min-height: 100vh;
    background: var(--bg-0, rgb(var(--pal-020406)));
    overflow-x: hidden;
  }
  .stage-layer {
    position: relative;
    z-index: 2;
    pointer-events: auto;
    min-height: 100vh;
    display: flex;
    flex-direction: column;
  }
  .route-stage {
    flex: 1;
    animation: hud-in 360ms cubic-bezier(0.22, 1, 0.36, 1) both;
  }
  .route-loading, .route-error {
    max-width: 1380px;
    margin: 2rem auto;
    padding: 24px 20px;
    font-size: 12px;
    color: var(--ink-dim);
    letter-spacing: 0.1em;
  }
  .route-error { color: var(--alert); }
  :global(*) { margin: 0; padding: 0; box-sizing: border-box; }
  :global(html, body, #app) {
    width: 100%;
    min-height: 100vh;
    background: var(--bg-0, rgb(var(--pal-020406)));
    color: var(--ink, rgb(var(--pal-e8ecf1, 232 236 241)));
    overflow-x: hidden;
  }
  :global(body) {
    font-family: var(--font-mono, 'JetBrains Mono', system-ui, sans-serif);
    font-size: 13px;
    line-height: 1.6;
    -webkit-font-smoothing: antialiased;
  }
  :global(.font-display) { font-family: var(--font-display, 'Orbitron', sans-serif); }
  @media (prefers-reduced-motion: reduce) {
    .route-stage { animation: none; }
  }
</style>
