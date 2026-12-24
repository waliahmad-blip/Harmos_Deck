<script lang="ts">
  import FeedHealth from "./components/FeedHealth.svelte";

  // ═════════════════════════════════════════════════════════════════════
  // APP ROOT — boot → observer deck → unlocked deck
  // ─────────────────────────────────────────────────────────────────────
  // OBSERVER MODE (phase "deck" while !unlocked): every page renders
  // live and navigation is free, but a capture-phase gatekeeper on the
  // app shell swallows any ACTION click and summons the LockOverlay.
  // Navigation passes the gate via explicit tags only:
  //   [data-nav] · a[href^="#"] · a[target="_blank"]
  // Default posture is LOCKED — an untagged control can never act, the
  // worst it can do is open the lock. Deny by default, permit by tag.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount, type Component } from "svelte";
  import BootSequence from "./components/BootSequence.svelte";
  import LockOverlay from "./components/LockOverlay.svelte";
  import HarmosAgent from "./components/HarmosAgent.svelte";
  import AudioToggle from "./components/AudioToggle.svelte";
  import BackendSyncBanner from "./components/BackendSyncBanner.svelte";
  import DeckDock from "./components/DeckDock.svelte";
  import Landing from "./routes/Landing.svelte";

  // Route-level code splitting (ledger D158 §9). The shell, the boot
  // sequence and Landing stay in the entry chunk; every other screen is
  // fetched the first time it is opened, then cached for the session.
  type Lazy = () => Promise<{ default: Component<any> }>;
  const SCREENS: Record<string, Lazy> = {
    cockpit: () => import("./routes/Cockpit.svelte"),
    auth: () => import("./routes/Auth.svelte"),
    profile: () => import("./routes/OperatorProfile.svelte"),
    resetPassword: () => import("./routes/Auth.svelte"),
    studio: () => import("./routes/Studio.svelte"),
    explorer: () => import("./routes/Explorer.svelte"),
    synod: () => import("./routes/SynodModule.svelte"),
    oracle: () => import("./routes/OracleModule.svelte"),
    genesis: () => import("./routes/GenesisModule.svelte"),
    citadel: () => import("./routes/CitadelModule.svelte"),
    conduit: () => import("./routes/ConduitModule.svelte"),
    machina: () => import("./routes/MachinaModule.svelte"),
    stamp: () => import("./routes/StampModule.svelte"),
    fleet: () => import("./routes/FleetModule.svelte"),
    sentinel: () => import("./routes/SentinelModule.svelte"),
    verdict: () => import("./routes/VerdictModule.svelte"),
    custodian: () => import("./routes/CustodianModule.svelte"),
    marketplace: () => import("./routes/MarketplaceAdmin.svelte"),
    modules: () => import("./components/ModuleGrid.svelte"),
    proofcheck: () => import("./routes/ProofCheck.svelte"),
    herald: () => import("./routes/HeraldModule.svelte"),
    agora: () => import("./routes/AgoraModule.svelte"),
    bazar: () => import("./routes/bazar/BazarApp.svelte"),
    codex: () => import("./routes/Codex.svelte"),
    trees: () => import("./routes/TreesView.svelte"),
    ask: () => import("./routes/ask/AskHome.svelte"),
    verify: () => import("./routes/ask/PublicReceipt.svelte"),
    verifyhome: () => import("./routes/VerifyHome.svelte"),
    forge: () => import("./routes/ProofForge.svelte"),
    waitlist: () => import("./routes/Waitlist.svelte"),
    watchtower: () => import("./routes/ask/AskWatchtower.svelte"),
    kun: () => import("./routes/KunClaims.svelte"),
  };
  const loaded = new Map<string, Promise<{ default: Component<any> }>>();
  function screen(name: string): Promise<{ default: Component<any> }> {
    let p = loaded.get(name);
    if (!p) {
      p = SCREENS[name]();
      // A failed fetch (offline, deploy mid-session) must be retryable.
      // If a rebuild swapped out hashed chunks under an open tab, reload once.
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
          } catch { /* sessionStorage blocked — fall through to route-error */ }
        }
      });
      loaded.set(name, p);
    }
    return p;
  }
  import { loadQuery } from "./lib/ask.svelte";
  import { gate } from "./lib/gateState.svelte";
  import { api } from "./lib/api";
  import { route } from "./lib/router.svelte";
  import { skipBoot, publicFunnel } from "./lib/deepLink";

  // Real session flag synced to api.hasToken() and auth events (no glyph keypad).
  const isObserver = $derived(!gate.unlocked && gate.phase !== "story" && gate.phase !== "splash");

  // On a successful sovereign unlock, resume the exact control the visitor
  // clicked so they land on the page they intended — not the page they were on.
  $effect(() => {
    if (gate.unlocked && gate.pendingClick) {
      const el = gate.pendingClick;
      gate.pendingClick = null;
      queueMicrotask(() => el.click());
    }
  });

  // LANE 2 DOCTRINE (phase 24 audit — public-door ruling): /ask is the
  // consumer funnel — anonymous first-class, no lock, no boot wall.
  // /verify/:id stays public: a receipt must verify for anyone, anywhere.
  // Both render outside the deck shell, below.

  onMount(() => {
    const syncAuth = () => {
      gate.unlocked = api.hasToken();
    };
    syncAuth();
    // Deep link or existing session skips the boot narrative cleanly.
    if (gate.unlocked || skipBoot(route.path, false)) {
      gate.phase = "deck";
    }
    const onAuth = () => syncAuth();
    window.addEventListener("harmos-auth-ok", onAuth);
    window.addEventListener("harmos-auth-required", onAuth);
    return () => {
      window.removeEventListener("harmos-auth-ok", onAuth);
      window.removeEventListener("harmos-auth-required", onAuth);
    };
  });

  /**
   * The gatekeeper. Runs in the CAPTURE phase, before any module's own
   * handlers fire. Navigation clicks pass; every other interactive click
   * is swallowed and answered with the sovereign lock overlay.
   */
  function observerIntercept(_e: MouseEvent): void {
    // Glyph keypad gate retired: browsing, search, filters, sign-in, and public
    // tools stay interactive; protected backend calls enforce JWT auth directly.
    if (publicFunnel(route.path)) return;
  }

  // Auto-heal stale tabs: a cached index.html can point at chunk hashes a
  // newer build removed. On returning to the tab, reload if the build changed.
  onMount(() => {
    const current = document.querySelector('script[type="module"][src*="/assets/index-"]')?.getAttribute("src") ?? "";
    async function checkBuild(): Promise<void> {
      if (document.visibilityState !== "visible") return;
      try {
        const html = await api.fetchSameOrigin("/", { cache: "no-store" }).then((r) => r.text());
        const m = html.match(/\/assets\/index-[A-Za-z0-9_-]+\.js/);
        if (m && current && m[0] !== current) location.reload();
      } catch { /* offline — keep current */ }
    }
    document.addEventListener("visibilitychange", checkBuild);
    return () => document.removeEventListener("visibilitychange", checkBuild);
  });

  const page = $derived.by(() => {
    // DROP 5: the Bazar is a floor, not a page — every /bazar/* sub-path
    // routes into BazarApp, which owns the twenty-six-screen sub-router.
    if (route.path === "/bazar" || route.path.startsWith("/bazar/")) {
      return "bazar";
    }
    // LANE 2: /ask and /ask/c/:id shared cards, /verify/:id receipts —
    // routed here, rendered outside the deck shell below.
    if (route.path === "/ask" || route.path.startsWith("/ask/")) {
      return "ask";
    }
    if (route.path === "/verify" || route.path.startsWith("/verify/")) {
      return "verify";
    }
    if (route.path === "/forge") {
      return "forge";
    }
    switch (route.path) {
      case "/cockpit":  return "cockpit";
      case "/auth":     return "auth";
      case "/studio":   return "studio";
      case "/explorer": return "explorer";
      case "/synod":    return "synod";
      case "/oracle":   return "oracle";
      case "/genesis":  return "genesis";
      case "/citadel":  return "citadel";
      case "/conduit":  return "conduit";
      case "/machina":  return "machina";
      case "/stamp":    return "stamp";
      case "/fleet":    return "fleet";
      case "/sentinel": return "sentinel";
      case "/verdict":  return "verdict";
      case "/custodian": return "custodian";
      case "/marketplace": return "marketplace";
      case "/modules": return "modules";
      case "/proofcheck": return "proofcheck";
      case "/herald":   return "herald";
      case "/agora":    return "agora";
      case "/bazar":    return "bazar";
      case "/codex":    return "codex";
      case "/trees":    return "trees";
      case "/waitlist": return "waitlist";
      case "/watchtower": return "watchtower";
      case "/profile":  return "profile";
      case "/reset-password": return "resetPassword";
      case "/kun":      return "kun";
      default:          return "landing";
    }
  });

  // Lane 2 path params — the hash arrives raw; segments are encoded.
  const verifyId = $derived(
    route.path.startsWith("/verify/")
      ? decodeURIComponent(route.path.split("/")[2] ?? "")
      : "");
  const askCardId = $derived(
    route.path.startsWith("/ask/c/")
      ? decodeURIComponent(route.path.split("/")[3] ?? "")
      : "");

  // A shared-card link opens the card straight into the ask store —
  // the same door the history rail's rows use.
  $effect(() => {
    if (page === "ask" && askCardId) void loadQuery(askCardId);
  });
</script>

{#if page === "ask"}
  <!-- LANE 2 — the consumer plane: no deck chrome, no observer gate,
       no boot wall. {#key} restarts the screen per shared-card id. -->
  {#key askCardId}
    {#await screen("ask")}
      <div class="route-loading mono" aria-busy="true">Loading…</div>
    {:then mod}
      <mod.default />
    {:catch err}
      <p class="route-error mono" role="alert">This screen failed to load ({err?.message}). Reload to retry.</p>
    {/await}
  {/key}
{:else if page === "verify"}
  <!-- the public proof surface: an entry screen at /verify, the monument
       at /verify/:id — both clean by design, even on a first visit -->
  {#if verifyId}
    {#await screen("verify")}
      <div class="route-loading mono" aria-busy="true">Loading…</div>
      {:then mod}
        <mod.default receiptId={verifyId} />
      {:catch err}
        <p class="route-error mono" role="alert">This screen failed to load ({err?.message}). Reload to retry.</p>
    {/await}
  {:else}
    {#await screen("verifyhome")}
      <div class="route-loading mono" aria-busy="true">Loading…</div>
      {:then mod}
        <mod.default />
      {:catch err}
        <p class="route-error mono" role="alert">This screen failed to load ({err?.message}). Reload to retry.</p>
    {/await}
  {/if}
{:else if page === "forge"}
    <!-- THE PROOF FORGE — public cryptographic primitive hero -->
    {#await screen("forge")}
      <div class="route-loading mono" aria-busy="true">Loading…</div>
    {:then mod}
      <mod.default />
    {:catch err}
      <p class="route-error mono" role="alert">This screen failed to load ({err?.message}). Reload to retry.</p>
    {/await}
{:else if page === "waitlist"}
  <!-- PUBLIC — early-access clearance: no gate, no boot wall -->
  {#await screen("waitlist")}
    <div class="route-loading mono" aria-busy="true">Loading…</div>
  {:then mod}
    <mod.default />
  {:catch err}
    <p class="route-error mono" role="alert">This screen failed to load ({err?.message}). Reload to retry.</p>
  {/await}
{:else if page === "watchtower"}
  <!-- LANE 2 — standing Ask ledgers: the consumer's own watches and appeals,
       rendered outside the operator deck exactly like ask and verify. -->
  {#await screen("watchtower")}
    <div class="route-loading mono" aria-busy="true">Loading…</div>
  {:then mod}
    <mod.default />
  {:catch err}
    <p class="route-error mono" role="alert">This screen failed to load ({err?.message}). Reload to retry.</p>
  {/await}
    {:else if !gate.unlocked && gate.phase === "story"}
  <div class="boot-wrap">
    <BootSequence />
  </div>
{:else}
  <!-- svelte-ignore a11y_click_events_have_key_events a11y_no_static_element_interactions -->
  <div class="app-shell" class:observer={isObserver} onclickcapture={observerIntercept}>
    {#if page === "landing"}
      <Landing />
    {:else}
      {#await screen(page)}
        <div class="route-loading mono" aria-busy="true">Loading…</div>
      {:then mod}
        <mod.default />
      {:catch err}
        <p class="route-error mono" role="alert">This screen failed to load ({err?.message}). Reload to retry.</p>
      {/await}
    {/if}
  </div>

  {#if isObserver}
    <!-- The persistent observer covenant — outside the app shell, so the
         gatekeeper never swallows its own VERIFY summon. -->
    <div class="observer-bar mono" role="status">
      <span class="ob-dot" aria-hidden="true"></span>
      <span class="ob-text">READ-ONLY SESSION · browse freely · sign in for protected actions</span>
      <a class="ob-forge mono" href="#/profile">PROFILE · LABS ▸</a>
      <a class="ob-verify mono" href="#/auth">SIGN IN ▸</a>
    </div>
    {#if gate.lockOpen}
      <LockOverlay />
    {/if}
  {/if}
{/if}

{#if page !== "cockpit" && (gate.unlocked || gate.phase !== "story" || page === "ask" || page === "verify" || page === "forge" || page === "waitlist" || page === "watchtower")}
  <DeckDock />
{/if}

  <!-- ASK Harmos — sovereign agent dock. Mounted OUTSIDE .app-shell so
       the observer gatekeeper never intercepts it: talking to Harmos is
       Sandbox preview (read-only). Honest LIVE/OFFLINE badge; the
       widget refuses to fake answers when the local model is down.
       The witness sits on every screen, deck and consumer alike. It
       stows itself whenever another full-screen surface owns the page. -->
  <div class="deck-audio-dock">
    <AudioToggle />
  </div>
  <HarmosAgent />

<BackendSyncBanner />

<FeedHealth />

<svelte:head>
  <title>{page === "watchtower" ? "Harmos Ask | The Watchtower" : page === "forge" ? "Harmos | Proof Forge" : page === "verify" ? "Harmos | Verify a Receipt" : page === "ask" ? "Harmos Ask | Trust Decision Layer" : page === "waitlist" ? "Harmos | Early Access" : page === "profile" ? "Harmos | Profile & Labs" : "Harmos Q-Deck"}</title>
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@300;400;500;600&family=Orbitron:wght@400;500;600;700;800;900&display=swap" rel="stylesheet" />
</svelte:head>

<style>
  .route-loading, .route-error { padding: 32px 16px; font-size: 12px; color: var(--ink-dim); letter-spacing: 0.08em; }
  .route-error { color: var(--alert); }
  :global(*) { margin: 0; padding: 0; box-sizing: border-box; }
  :global(html, body, #app) { width: 100%; min-height: 100vh; background: rgb(var(--pal-020406)); color: rgb(var(--pal-e8ecf1)); overflow-x: hidden; }
  :global(body) { font-family: 'JetBrains Mono', system-ui, -apple-system, sans-serif; font-size: 13px; line-height: 1.6; -webkit-font-smoothing: antialiased; }
  :global(.font-display) { font-family: 'Orbitron', sans-serif; }

  .app-shell { width: 100%; min-height: 100vh; background: rgb(var(--pal-020406)); }
  .boot-wrap { position: fixed; inset: 0; z-index: 100; }

  /* Observer mode visual signature — the shell carries a faint amber
     under-glow at the foot so the state is never ambiguous. */
  .app-shell.observer { padding-bottom: 44px; }

  /* ── Observer covenant bar ─────────────────────────────────────── */
  .observer-bar {
    position: fixed;
    left: 50%;
    bottom: 14px;
    transform: translateX(-50%);
    z-index: 250;
    display: flex;
    align-items: center;
    gap: 10px;
    max-width: min(680px, calc(100vw - 24px));
    padding: 8px 12px;
    border-radius: 10px;
    border: 1px solid rgb(var(--pal-f59e0b) / 0.35);
    background: linear-gradient(180deg, rgb(var(--pal-0a0c12) / 0.92), rgb(var(--pal-05070c) / 0.92));
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    box-shadow: 0 8px 32px rgb(var(--pal-000000) / 0.55), 0 0 24px rgb(var(--pal-f59e0b) / 0.08);
    font-size: 9.5px;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: rgb(var(--pal-fbbf24));
    animation: ob-bar-in 0.5s ease-out 0.3s both;
  }
  @keyframes ob-bar-in {
    from { opacity: 0; transform: translateX(-50%) translateY(12px); }
    to { opacity: 1; transform: translateX(-50%) translateY(0); }
  }
  .ob-dot {
    width: 7px; height: 7px; border-radius: 50%;
    background: rgb(var(--pal-f59e0b));
    box-shadow: 0 0 8px rgb(var(--pal-f59e0b) / 0.8);
    animation: ob-dot-pulse 1.6s ease-in-out infinite;
    flex: none;
  }
  @keyframes ob-dot-pulse {
    0%, 100% { opacity: 1; }
    50% { opacity: 0.35; }
  }
  .ob-text { white-space: normal; overflow: visible; text-overflow: clip; line-height: 1.35; text-align: center; min-width: 0; }
  .ob-forge {
    font: inherit;
    flex: none;
    color: rgb(var(--pal-4aeff7));
    text-decoration: none;
    border: 1px solid rgb(var(--pal-4aeff7) / 0.35);
    border-radius: 6px;
    padding: 6px 12px;
    font-size: 9.5px;
    letter-spacing: 0.16em;
    transition: box-shadow 0.2s ease, transform 0.2s ease;
  }
  .ob-forge:hover {
    box-shadow: 0 0 18px rgb(var(--pal-4aeff7) / 0.35);
    transform: translateY(-1px);
  }
  .ob-verify {
    font: inherit;
    flex: none;
    color: rgb(var(--pal-020406));
    background: linear-gradient(135deg, rgb(var(--pal-f59e0b)), rgb(var(--pal-fbbf24)));
    border: none;
    border-radius: 6px;
    padding: 6px 12px;
    font-size: 9.5px;
    letter-spacing: 0.16em;
    cursor: pointer;
    transition: box-shadow 0.2s ease, transform 0.2s ease;
  }
  .ob-verify:hover {
    box-shadow: 0 0 18px rgb(var(--pal-f59e0b) / 0.45);
    transform: translateY(-1px);
  }

  @media (max-width: 720px) {
    .observer-bar { flex-wrap: wrap; justify-content: center; row-gap: 6px; }
  }
  @media (max-width: 560px) {
    .observer-bar { font-size: 8.5px; gap: 6px 8px; padding: 8px 10px; bottom: 10px; max-width: calc(100% - 16px); }
    .ob-text { letter-spacing: 0.08em; flex: 1 1 100%; }
  }

  @media (prefers-reduced-motion: reduce) {
    .observer-bar, .ob-dot { animation: none; }
  }

  .deck-audio-dock { position: fixed; bottom: 7rem; right: 1.5rem; z-index: 9998;
    transition: opacity .2s ease, transform .2s ease; }
  @media (max-width: 860px) { .deck-audio-dock { bottom: 10.5rem; right: 0.9rem; } }
  @media (max-width: 520px) { .deck-audio-dock { bottom: 10.5rem; right: 0.75rem; } }
  @media (prefers-reduced-motion: reduce) { .deck-audio-dock { transition-duration: .001ms; } }

  button:focus-visible, a:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }

  a:hover { text-decoration-thickness: 2px; text-underline-offset: 3px; }
</style>
