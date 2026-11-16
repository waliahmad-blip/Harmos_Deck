<script lang="ts">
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
  import GateLock from "./components/GateLock.svelte";
  import LockOverlay from "./components/LockOverlay.svelte";
  import HarmosAgent from "./components/HarmosAgent.svelte";
  import DeckDock from "./components/DeckDock.svelte";
  import Landing from "./routes/Landing.svelte";

  // Route-level code splitting (ledger D158 §9). The shell, the boot
  // sequence and Landing stay in the entry chunk; every other screen is
  // fetched the first time it is opened, then cached for the session.
  type Lazy = () => Promise<{ default: Component<any> }>;
  const SCREENS: Record<string, Lazy> = {
    "qdeck-landing": () => import("./qdeck/routes/Landing.svelte"),
    "qdeck-auth": () => import("./qdeck/routes/Auth.svelte"),
    "qdeck-cockpit": () => import("./qdeck/routes/Cockpit.svelte"),
    "qdeck-studio": () => import("./qdeck/routes/Studio.svelte"),
    "qdeck-explorer": () => import("./qdeck/routes/Explorer.svelte"),
    "qdeck-synod": () => import("./qdeck/routes/SynodModule.svelte"),
    "qdeck-oracle": () => import("./qdeck/routes/OracleModule.svelte"),
    "qdeck-genesis": () => import("./qdeck/routes/GenesisModule.svelte"),
    "qdeck-citadel": () => import("./qdeck/routes/CitadelModule.svelte"),
    "qdeck-conduit": () => import("./qdeck/routes/ConduitModule.svelte"),
    "qdeck-machina": () => import("./qdeck/routes/MachinaModule.svelte"),
    "qdeck-stamp": () => import("./qdeck/routes/StampModule.svelte"),
    "qdeck-fleet": () => import("./qdeck/routes/FleetModule.svelte"),
    "qdeck-sentinel": () => import("./qdeck/routes/SentinelModule.svelte"),
    "qdeck-verdict": () => import("./qdeck/routes/VerdictModule.svelte"),
    "qdeck-custodian": () => import("./qdeck/routes/CustodianModule.svelte"),
    "qdeck-herald": () => import("./qdeck/routes/HeraldModule.svelte"),
    "qdeck-agora": () => import("./qdeck/routes/AgoraModule.svelte"),
    "qdeck-codex": () => import("./qdeck/routes/Codex.svelte"),
    "qdeck-bazar": () => import("./qdeck/routes/bazar/BazarApp.svelte"),
    "qdeck-ask": () => import("./qdeck/routes/ask/AskHome.svelte"),
    "qdeck-verify": () => import("./qdeck/routes/ask/PublicReceipt.svelte"),
    cockpit: () => import("./routes/Cockpit.svelte"),
    auth: () => import("./routes/Auth.svelte"),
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
    herald: () => import("./routes/HeraldModule.svelte"),
    agora: () => import("./routes/AgoraModule.svelte"),
    bazar: () => import("./routes/bazar/BazarApp.svelte"),
    codex: () => import("./routes/Codex.svelte"),
    trees: () => import("./routes/TreesView.svelte"),
    ask: () => import("./routes/ask/AskHome.svelte"),
    verify: () => import("./routes/ask/PublicReceipt.svelte"),
  };
  const loaded = new Map<string, Promise<{ default: Component<any> }>>();
  function screen(name: string): Promise<{ default: Component<any> }> {
    let p = loaded.get(name);
    if (!p) {
      p = SCREENS[name]();
      // A failed fetch (offline, deploy mid-session) must be retryable.
      p.catch(() => loaded.delete(name));
      loaded.set(name, p);
    }
    return p;
  }
  import { loadQuery } from "./lib/ask.svelte";
  import { gate } from "./lib/gateState.svelte";
  import { route } from "./lib/router.svelte";
  import { readTrust } from "./lib/trustGate";

  // Observer mode = the deck is open to the eyes, closed to the hands.
  // Fails safe: ANY non-story phase while locked resolves to observer,
  // never to open access.
  const isObserver = $derived(!gate.unlocked && gate.phase !== "story");

  // LANE 2 DOCTRINE (phase 24 audit — public-door ruling): /ask is the
  // consumer funnel — anonymous first-class, no lock, no boot wall.
  // /verify/:id stays public: a receipt must verify for anyone, anywhere.
  // Both render outside the deck shell, below.

  onMount(() => {
    // Returning sovereign on a trusted device — skip story and observer
    // mode entirely; the deck opens directly, exactly as GateLock left it.
    if (readTrust()) {
      gate.unlocked = true;
      gate.phase = "deck";
    }
  });

  /**
   * The gatekeeper. Runs in the CAPTURE phase, before any module's own
   * handlers fire. Navigation clicks pass; every other interactive click
   * is swallowed and answered with the sovereign lock overlay.
   */
  function observerIntercept(e: MouseEvent): void {
    if (!isObserver) return;
    const t = e.target;
    if (!(t instanceof Element)) return;
    // [data-tour-ui] — the onboarding tour's own controls (NEXT/BACK/EXIT,
    // dim) pass so the tutorial can complete; every other interactive
    // element still summons the lock, during AND after the tour.
    if (t.closest('[data-nav], a[href^="#"], a[target="_blank"], [data-tour-ui]')) return;
    if (t.closest('button, a, input, select, textarea, summary, [role="button"]')) {
      e.preventDefault();
      e.stopPropagation();
      gate.lockOpen = true;
    }
  }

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
    if (route.path.startsWith("/verify/")) {
      return "verify";
    }
    if (route.path.startsWith("/qdeck/")) {
      const name = "qdeck-" + route.path.slice("/qdeck/".length);
      return name in SCREENS ? name : "landing";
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
      case "/herald":   return "herald";
      case "/agora":    return "agora";
      case "/bazar":    return "bazar";
      case "/codex":    return "codex";
      case "/trees":    return "trees";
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
  <!-- the public proof page — clean by design, even on a first visit -->
  {#await screen("verify")}
    <div class="route-loading mono" aria-busy="true">Loading…</div>
  {:then mod}
    <mod.default receiptId={verifyId} />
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
    <DeckDock />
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
      <span class="ob-text">OBSERVER MODE — tour freely · every action requires sovereign clearance</span>
      <button class="ob-verify mono" onclick={() => (gate.lockOpen = true)} type="button">VERIFY &#9656;</button>
    </div>
    {#if gate.lockOpen}
      <LockOverlay />
    {/if}
  {/if}
{/if}

  <!-- ASK HARMOS — sovereign agent dock. Mounted OUTSIDE .app-shell so
       the observer gatekeeper never intercepts it: talking to HARMOS is
       the demo, not a locked action. Honest LIVE/OFFLINE badge; the
       widget refuses to fake answers when the local model is down.
       Lane 2 pages are the consumer agent themselves — the deck dock
       does not follow the user there. -->
  {#if page !== "ask" && page !== "verify"}
    <HarmosAgent />
  {/if}

<svelte:head>
  <title>{page === "verify" ? "HARMOS — Verify a Receipt" : page === "ask" ? "HARMOS Ask — the Trust Decision Layer" : "HARMOS Q-Deck"}</title>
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
  .ob-text { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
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

  @media (max-width: 560px) {
    .observer-bar { font-size: 8.5px; gap: 8px; padding: 7px 10px; bottom: 10px; }
    .ob-text { letter-spacing: 0.1em; }
  }

  @media (prefers-reduced-motion: reduce) {
    .observer-bar, .ob-dot { animation: none; }
  }
</style>
