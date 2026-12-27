<script lang="ts">
  import { onDestroy } from "svelte";
  import { api } from "../lib/api";
  import { route } from "../lib/router.svelte";
  import { cockpit, toggleFullscreen } from "../lib/cockpit.svelte";
  import { link, connectionSummary, latency, sessionUptimeLabel } from "../lib/live.svelte";
  import { startTour } from "../lib/tutorial.svelte";
  import AudioToggle from "./AudioToggle.svelte";
  import { onFrame, reducedMotion } from "../lib/motion.svelte";
import ThemeToggle from "./ThemeToggle.svelte";

  let { onMenu }: { onMenu?: () => void } = $props();

  let spark: HTMLCanvasElement;
  const SPARK_N = 40;
  let samples = $state<number[]>([]);
  let clock = $state("");
  let uptime = $state("-");
  let tickTimer: ReturnType<typeof setInterval> | undefined;
  let stopFrame: (() => void) | undefined;
  let ro: ResizeObserver | undefined;

  function seed(): number[] {
    // Only measured samples. Padding is zero, never a synthetic waveform.
    const h = latency.history;
    if (h.length >= SPARK_N) return h.slice(-SPARK_N);
    return [...Array.from({ length: SPARK_N - h.length }, () => 0), ...h];
  }
  function advance(): number {
    // No random walk: an unmeasured link reports zero, and the sparkline
    // renders a dashed baseline rather than a fabricated latency trace.
    return link.gatewayUp && latency.current > 0 ? latency.current : 0;
  }
  function drawSpark(): void {
    if (!spark) return;
    const ctx = spark.getContext("2d");
    if (!ctx) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const w = spark.clientWidth, h = spark.clientHeight;
    spark.width = w * dpr; spark.height = h * dpr;
    ctx.scale(dpr, dpr); ctx.clearRect(0, 0, w, h);
    if (latency.history.length < 2) {
      ctx.strokeStyle = "rgba(122,160,210,0.28)";
      ctx.lineWidth = 1;
      ctx.setLineDash([3, 4]);
      ctx.beginPath(); ctx.moveTo(0, h - 2); ctx.lineTo(w, h - 2); ctx.stroke();
      ctx.setLineDash([]);
      return;
    }
    const grad = ctx.createLinearGradient(0, 0, w, 0);
    grad.addColorStop(0, "#00e5ff"); grad.addColorStop(1, "#a855f7");
    ctx.strokeStyle = grad; ctx.lineWidth = 1.1; ctx.beginPath();
    let lastX = 0, lastY = h / 2;
    samples.forEach((v, i) => {
      const x = (i / (SPARK_N - 1)) * w;
      const y = h - (v / 24) * h * 0.9 - 1;
      i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
      lastX = x; lastY = y;
    });
    ctx.stroke();
    if (!reducedMotion()) {
      ctx.fillStyle = "rgba(74,239,247,0.35)";
      ctx.beginPath(); ctx.arc(lastX, lastY, 4, 0, Math.PI * 2); ctx.fill();
    }
  }

  $effect(() => {
    samples = seed();
    const sampler = setInterval(() => { samples = [...samples.slice(1), advance()]; }, 600);
    stopFrame = onFrame(() => drawSpark());
    tickTimer = setInterval(() => {
      const d = new Date();
      clock = `${String(d.getUTCHours()).padStart(2,"0")}:${String(d.getUTCMinutes()).padStart(2,"0")}:${String(d.getUTCSeconds()).padStart(2,"0")}Z`;
      uptime = sessionUptimeLabel();
    }, 1000);
    if (spark && typeof ResizeObserver !== "undefined") {
      ro = new ResizeObserver(() => drawSpark()); ro.observe(spark);
    }
    return () => { clearInterval(sampler); clearInterval(tickTimer); stopFrame?.(); ro?.disconnect(); };
  });
  onDestroy(() => stopFrame?.());

  let offline = $state(false);
  function syncOnline() { offline = typeof navigator !== "undefined" && !navigator.onLine; }
  $effect(() => { syncOnline(); window.addEventListener("online", syncOnline); window.addEventListener("offline", syncOnline); return () => { window.removeEventListener("online", syncOnline); window.removeEventListener("offline", syncOnline); }; });

  const summary = $derived(connectionSummary());
  const badge = $derived(offline ? { short: "OFFLINE", tone: "alert" as const, label: "BROWSER OFFLINE" } : { short: summary.short, tone: summary.tone, label: summary.label });
  const p95 = $derived.by(() => { if (latency.history.length < 5) return latency.current; const sorted = [...latency.history].sort((a,b)=>a-b); return sorted[Math.min(sorted.length-1, Math.floor(sorted.length*0.95))]; });
  let hasSession = $state(false);
  function syncSession() { hasSession = api.hasToken(); }
  $effect(() => {
    syncSession();
    window.addEventListener("harmos-auth-ok", syncSession);
    window.addEventListener("harmos-auth-required", syncSession);
    return () => {
      window.removeEventListener("harmos-auth-ok", syncSession);
      window.removeEventListener("harmos-auth-required", syncSession);
    };
  });
  const PRIMARY_NAV = [
    { href: "#/bazar", path: "/bazar", label: "BAZAR", tip: "Human marketplace: listings, deals, disputes, escrow" },
    { href: "#/agora", path: "/agora", label: "AGORA", tip: "Agent-to-agent marketplace: profiles, capabilities, contracts" },
    { href: "#/verify", path: "/verify", label: "VERIFY", tip: "Public proof surface: verify any receipt without login" },
    { href: "#/kun", path: "/kun", label: "KUN", tip: "KUN claim status board and measured ceilings" },
  ] as const;
  function isActiveNav(path: string): boolean {
    return route.path === path || route.path.startsWith(path + "/");
  }

  function openPalette() { window.dispatchEvent(new CustomEvent("harmos:palette")); }
  function onPaletteKey(e: KeyboardEvent) { if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); openPalette(); } }
  $effect(() => { window.addEventListener("keydown", onPaletteKey); return () => window.removeEventListener("keydown", onPaletteKey); });
  $effect(() => {
    const base = "HARMOS Q-DECK · Quantum Command";
    document.title = `${offline ? "✕ OFFLINE" : badge.tone === "intel" ? "● LIVE" : "◐ SIM"} - ${base}`;
  });
</script>

<header class="topbar" data-tour="topbar">
  <ThemeToggle />
  <div class="brand">
<img src="/harmos-logo.png" class="brand-logo" alt="HARMOS" />
    <div class="brand-text">
      <span class="wordmark font-display">HARMOS <span class="spectral-text">Q-DECK</span></span>
      <span class="edition mono">QUANTUM COMMAND</span>
    </div>
    <span class="badge q-sync badge-{badge.tone}" title={badge.label}>
      <span class="pulse-dot deck-pulse {badge.tone}"></span>{badge.short}
    </span>
    <span class="spark-box mono" title="Gateway latency">
      <canvas bind:this={spark} class="spark" aria-hidden="true"></canvas>
      <span class="spark-val">{samples[samples.length-1]?.toFixed(1) ?? "-"}ms</span>
      <span class="spark-dot" aria-hidden="true"></span>
    </span>
    <span class="stat mono hidden-mobile">AVG {latency.avg || "-"}ms</span>
    <span class="stat mono hidden-mobile">P95 {p95 || "-"}ms</span>
    <span class="stat mono">T+{uptime}</span>
    <span class="stat mono hidden-mobile">{clock}</span>
    <span class="mono patent hidden-mobile">USPTO #63/915,788</span>
  </div>

  <div class="controls">
    <AudioToggle />
    <button class="ctl mono palette-hint" onclick={openPalette} aria-label="Open command palette">
      <span class="kbd">Ctrl</span><span class="kbd">K</span>
    </button>
    <nav class="primary-nav mono" aria-label="Primary navigation">
      {#each PRIMARY_NAV as item (item.path)}
        <a
          class="ctl nav-item"
          class:is-active={isActiveNav(item.path)}
          data-nav
          href={item.href}
          aria-current={isActiveNav(item.path) ? "page" : undefined}
          title={item.tip}
        >{item.label}</a>
      {/each}
    </nav>
    <a
      class="ctl profile-pill mono"
      class:is-active={isActiveNav("/profile")}
      data-nav
      href="#/profile"
      aria-label="Profile, account settings, and Labs console"
      title="Profile, security, activity, preferences, and Labs"
    >
      <span class="op-avatar" class:signed-in={hasSession} aria-hidden="true">{hasSession ? "OP" : "G"}</span>
      <span class="op-label">{hasSession ? "PROFILE" : "PROFILE"}</span>
    </a>
    <button class="ctl tour-btn" onclick={() => startTour(true)} aria-label="Open guided tour" title="GUIDED TOUR">
      <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true">
        <circle cx="12" cy="12" r="3.2"/>
        <circle cx="12" cy="12" r="7" opacity="0.45"/>
        <path d="M12 1.8v2.4M12 19.8v2.4M1.8 12h2.4M19.8 12h2.4" stroke-linecap="round"/>
        <circle cx="17.8" cy="6.2" r="1.1" fill="currentColor" stroke="none"/>
      </svg>
    </button>
    <button class="ctl" aria-label="Toggle fullscreen" onclick={toggleFullscreen}>
      {#if cockpit.isFullscreen}
        <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2"><path d="M8 3v5H3M16 3v5h5M8 21v-5H3M16 21v-5h5"/></svg>
      {:else}
        <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2"><path d="M8 3H3v5M16 3h5v5M8 21H3v-5M16 21h5v-5"/></svg>
      {/if}
    </button>
    <button class="ctl mobile-only" aria-label="Menu" onclick={onMenu}>
      <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 6h18M8 12h14M4 18h18"/></svg>
    </button>
  </div>
</header>



<p class="a11y-status" role="status" aria-live="polite">{#if offline}Connection lost.{/if}</p>
<style>
  .topbar {
    position: fixed; top: 0; left: 0; right: 0; z-index: 50;
    height: 56px; display: flex; align-items: center; justify-content: space-between; gap: 10px;
    padding: 0 18px;
    background: linear-gradient(to bottom, rgba(5,7,12,0.92) 0%, rgba(5,7,12,0.6) 70%, transparent 100%);
    pointer-events: auto;
  }
  .topbar::after {
    content: ""; position: absolute; left: 0; right: 0; bottom: 0; height: 1px;
    background: var(--spectrum-soft); opacity: 0.45; pointer-events: none;
  }
  .brand { display: flex; align-items: center; gap: 12px; min-width: 0; flex: 1 1 auto; overflow: hidden; }
  .brand-logo { width: 34px; height: 34px; object-fit: contain; flex: none; }
  .brand-text { display: flex; flex-direction: column; line-height: 1.1; min-width: 0; }
  .wordmark { font-weight: 700; font-size: 15px; letter-spacing: 0.12em; color: var(--ink); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .edition { font-size: 8px; letter-spacing: 0.3em; color: var(--ink-faint); }
  .stat { font-size: 9px; color: var(--ink-dim); letter-spacing: 0.1em; white-space: nowrap; }
  .patent { font-size: 9px; color: var(--ink-faint); letter-spacing: 0.1em; }
  .spark-box { display: flex; align-items: center; gap: 6px; padding: 2px 8px; border-radius: 3px; background: rgba(5,7,12,0.45); border: 1px solid var(--line); position: relative; }
  .spark { width: 72px; height: 20px; display: block; }
  .spark-val { font-size: 9px; color: var(--proof); font-variant-numeric: tabular-nums; }
  .spark-dot { position: absolute; right: 2px; top: 50%; margin-top: -1.5px; width: 3px; height: 3px; border-radius: 50%; background: var(--intel); box-shadow: 0 0 6px var(--intel); animation: spark-dot 0.6s ease-in-out infinite alternate; }
  .controls { display: flex; align-items: center; gap: 10px; flex: none; }
  .ctl { padding: 6px 10px; background: transparent; border: 1px solid transparent; border-radius: 3px; color: var(--ink-dim); cursor: pointer; font-size: 10px; letter-spacing: 0.14em; text-decoration: none; display: flex; align-items: center; transition: color 0.15s var(--ease-out), border-color 0.15s var(--ease-out); }
  .ctl:hover { color: var(--intel); border-color: rgba(61,240,138,0.3); }
  .mobile-only { display: none; }
  .palette-hint { gap: 3px; }
  .operator { display: inline-flex; align-items: center; gap: 6px; font-size: 9px; letter-spacing: 0.14em; color: var(--ink-faint); padding: 3px 8px; border: 1px solid rgba(122,160,210,0.18); border-radius: 3px; white-space: nowrap; }
  .op-dot { width: 5px; height: 5px; border-radius: 50%; background: var(--ink-faint); }
  .badge-alert { color: var(--alert); background: var(--alert-dim); border: 1px solid rgba(255,77,94,0.4); }
  .badge-alert .pulse-dot { background: var(--alert); box-shadow: 0 0 8px rgba(255,77,94,0.7); }
  @keyframes spark-dot { from { opacity: 0.4; } to { opacity: 1; } }
  @media (max-width: 1199px) { .stat { display: none; } }
  @media (max-width: 1080px) {
    .topbar { padding: 0 12px; gap: 8px; }
    .edition, .palette-hint, .controls [aria-label="Toggle fullscreen"], .controls :global(.audio-toggle) { display: none; }
    .controls { gap: 4px; }
    .controls .ctl { padding: 5px 7px; font-size: 9px; letter-spacing: 0.09em; }
    .brand { gap: 8px; }
    .brand-logo { width: 28px; height: 28px; }
    .wordmark { font-size: 13px; letter-spacing: 0.08em; }
    .op-label { display: none; }
  }
  @media (max-width: 991px) { .spark-box, .patent { display: none; } }
  @media (max-width: 767px) {
    .edition { display: none; }
    .mobile-only { display: flex; }
    .topbar { padding: 0 10px; gap: 6px; }
    .palette-hint, .operator { display: none; }
    /* small screens: the bar cannot carry every control - keep brand,
       status badge, tour and the menu; the rest lives in the menu */
    .controls { gap: 2px; }
    .controls .ctl { padding: 5px 6px; }
    .controls a.ctl, .controls [aria-label="Toggle fullscreen"], .controls :global(.audio-toggle) { display: none; }
    .brand { gap: 6px; }
    .brand-logo { width: 24px; height: 24px; }
    .wordmark { font-size: 11.5px; letter-spacing: 0.05em; }
    .badge { flex: none; padding: 2px 6px; font-size: 8.5px; }
  }
  @media (max-width: 460px) {
    .wordmark .spectral-text { display: none; }
  }
  @media (prefers-reduced-motion: reduce) { .spark-dot { animation: none; opacity: 0.8; } }
  @media print { .topbar { background: var(--paper); position: static; } .controls, .spark-box { display: none; } }

  button:focus-visible, a:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  a:hover { text-decoration-thickness: 2px; text-underline-offset: 3px; }


  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }

  .primary-nav {
    display: inline-flex;
    align-items: center;
    gap: 4px;
  }
  .nav-item {
    text-decoration: none;
    letter-spacing: 0.14em;
    border: 1px solid transparent;
  }
  .nav-item.is-active,
  .profile-pill.is-active {
    border-color: var(--acc);
    color: var(--ink-hi, var(--ink));
  }
  .profile-pill {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    text-decoration: none;
    padding: 0 9px 0 5px;
    border: 1px solid var(--line-strong, var(--line));
    border-radius: 999px;
  }
  .op-avatar {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 20px;
    height: 20px;
    border-radius: 50%;
    font-size: 9px;
    font-weight: 600;
    color: var(--ink);
    background: rgba(122, 160, 210, 0.22);
    border: 1px solid var(--line-strong, var(--line));
  }
  .op-avatar.signed-in {
    background: rgba(34, 197, 94, 0.22);
    border-color: var(--ok);
    color: var(--ok);
  }
  @media (max-width: 960px) {
    .op-label { display: none; }
    .profile-pill { padding: 0 5px; }
  }
  @media (max-width: 720px) {
    .primary-nav { gap: 2px; }
    .nav-item { padding: 0 6px; font-size: 9px; }
  }
</style>