<script lang="ts">
  import { onMount, type Component } from "svelte";
  import TopBar from "./components/TopBar.svelte";
  import ClearanceGate from "./components/ClearanceGate.svelte";
  import BackendSyncBanner from "./components/BackendSyncBanner.svelte";
  import FeedHealth from "./components/FeedHealth.svelte";
  import Bastion from "./routes/Bastion.svelte";
  import { api } from "./lib/api";
  import { gate } from "./lib/gateState.svelte";
  import { route } from "./lib/router.svelte";
  import { isNotaryRoute } from "./lib/deepLink";

  type Lazy = () => Promise<{ default: Component<any> }>;
  const SCREENS: Record<string, Lazy> = {
    witness: () => import("./routes/Witness.svelte"),
    intercept: () => import("./routes/Intercept.svelte"),
    mandate: () => import("./routes/Mandate.svelte"),
    notary: () => import("./routes/Notary.svelte"),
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
    const onAuth = () => syncAuth();
    window.addEventListener("harmos-auth-ok", onAuth);
    window.addEventListener("harmos-auth-required", onAuth);
    return () => {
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
      case "/notary":    return "notary";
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
      : page === "witness"
        ? "Harmos AI | Witness"
        : page === "intercept"
          ? "Harmos AI | Intercept"
          : page === "mandate"
            ? "Harmos AI | Mandate"
            : "Harmos AI | Bastion"
  );
</script>

{#if page === "notary"}
  <!-- Isolated regulator verifier: zero TopBar, zero ClearanceGate, zero internal telemetry -->
  {#key notaryReceiptId}
    {#await screen("notary")}
      <div class="route-loading mono" aria-busy="true">Loading Notary verifier...</div>
    {:then mod}
      <mod.default receiptId={notaryReceiptId} />
    {:catch err}
      <p class="route-error mono" role="alert">Notary failed to load ({err?.message}). Reload to retry.</p>
    {/await}
  {/key}
{:else}
  <div class="app-shell">
    <TopBar />
    {#if page === "bastion"}
      <Bastion />
    {:else}
      {#await screen(page)}
        <div class="route-loading mono" aria-busy="true">Loading...</div>
      {:then mod}
        <mod.default />
      {:catch err}
        <p class="route-error mono" role="alert">Screen failed to load ({err?.message}). Reload to retry.</p>
      {/await}
    {/if}
  </div>

  {#if gate.lockOpen}
    <ClearanceGate />
  {/if}

  <BackendSyncBanner />
  <FeedHealth />
{/if}

<svelte:head>
  <title>{pageTitle}</title>
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=5.0" />
</svelte:head>

<style>
  .route-loading, .route-error { padding: 32px 16px; font-size: 12px; color: var(--ink-dim); letter-spacing: 0.08em; }
  .route-error { color: var(--alert); }
  :global(*) { margin: 0; padding: 0; box-sizing: border-box; }
  :global(html, body, #app) { width: 100%; min-height: 100vh; background: rgb(var(--pal-020406)); color: rgb(var(--pal-e8ecf1, 232 236 241)); overflow-x: hidden; }
  :global(body) { font-family: 'JetBrains Mono', system-ui, -apple-system, sans-serif; font-size: 13px; line-height: 1.6; -webkit-font-smoothing: antialiased; }
  :global(.font-display) { font-family: 'Orbitron', sans-serif; }
  .app-shell { width: 100%; min-height: 100vh; background: rgb(var(--pal-020406)); }
  .mono { font-variant-numeric: tabular-nums; }
</style>
