<script lang="ts">
  interface Blip { angle: number; dist: number; tone: "intel" | "amber" | "alert"; label: string; }

  let { blips = [] as Blip[], level }: { blips?: Blip[]; level?: "live" | "sim" | "mock" } = $props();

  // No invented threats. An empty anomaly feed means nothing was served —
  // it must never render as PORT SCAN / CERT EXPIRY / HONEYPOT detections.
  const all = $derived(blips);
  const shown = $derived(level ?? (all.length ? "live" : "mock"));
</script>

<div class="threat-radar hud-panel" role="img" aria-label="Threat radar sweep">
  <header class="hud-head">
    <span class="hud-title">THREAT RADAR</span>
      <span class="hud-sub">Anomaly detection across subsystems</span>
    <span class="chip chip-{shown}" title="Data source: {shown}">{shown}</span>
    <div class="hud-rule"></div>
  </header>

  <div class="sweep-stage" aria-hidden="true">
    <div class="ring r-1"></div>
    <div class="ring r-2"></div>
    <div class="ring r-3"></div>
    <div class="axis a-x"></div>
    <div class="axis a-y"></div>

    {#each all as b, i (i)}
      <span class="blip b-{b.tone}" style="--a:{b.angle}deg;--d:{b.dist}"></span>
    {/each}

    <div class="sweep-wedge"></div>
    <div class="sweep-dot"></div>
  </div>

  <ul class="blip-list mono">
    {#each all as b, i (i)}
      <li><span class="b-mark b-{b.tone}"></span><span class="b-label">{b.label}</span></li>
    {:else}
      <li class="b-none"><span class="b-none-orb" aria-hidden="true"></span>NO ANOMALY ROWS SERVED</li>
    {/each}
  </ul>
</div>

<style>
  .threat-radar { width: 100%; padding: 14px; display: flex; flex-direction: column; gap: 10px; }
  .sweep-stage { position: relative; width: 180px; height: 180px; margin: 0 auto; border-radius: 50%; border: 1px solid rgba(122,160,210,0.14); background: radial-gradient(circle, rgba(0,229,255,0.03) 0%, transparent 70%); }
  .ring { position: absolute; left: 50%; top: 50%; transform: translate(-50%,-50%); border-radius: 50%; border: 1px dashed rgba(122,160,210,0.12); }
  .r-1 { width: 33%; height: 33%; }
  .r-2 { width: 66%; height: 66%; }
  .r-3 { width: 100%; height: 100%; border-style: solid; border-color: rgba(122,160,210,0.18); }
  .axis { position: absolute; background: rgba(122,160,210,0.08); }
  .a-x { left: 0; right: 0; top: 50%; height: 1px; }
  .a-y { top: 0; bottom: 0; left: 50%; width: 1px; }

  .blip { position: absolute; left: 50%; top: 50%; width: 8px; height: 8px; margin: -4px 0 0 -4px; border-radius: 50%; transform: rotate(var(--a)) translateX(calc(var(--d) * 85px)) rotate(calc(var(--a) * -1)); animation: blip-ping 2.4s ease-in-out infinite; opacity: 0.85; }
  .blip.b-intel { background: var(--intel); box-shadow: 0 0 8px var(--intel); }
  .blip.b-amber { background: var(--amber); box-shadow: 0 0 8px var(--amber); }
  .blip.b-alert { background: var(--alert); box-shadow: 0 0 8px var(--alert); }

  .sweep-wedge { position: absolute; inset: -1px; border-radius: 50%; background: conic-gradient(from 0deg, transparent 320deg, rgba(0,229,255,0.18) 360deg); animation: radar-sweep 3s linear infinite; }
  @keyframes radar-sweep { to { transform: rotate(360deg); } }
  @keyframes blip-ping { 0%,100% { opacity: 0.6; transform: rotate(var(--a)) translateX(calc(var(--d) * 85px)) rotate(calc(var(--a) * -1)) scale(1); } 50% { opacity: 1; transform: rotate(var(--a)) translateX(calc(var(--d) * 85px)) rotate(calc(var(--a) * -1)) scale(1.25); } }

  .sweep-dot { position: absolute; left: 50%; top: 50%; width: 4px; height: 4px; margin: -2px 0 0 -2px; border-radius: 50%; background: var(--proof); box-shadow: 0 0 10px var(--proof); }

  .blip-list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 4px; font-size: 10px; }
  .blip-list li { display: flex; align-items: center; gap: 8px; }
  .b-mark { width: 6px; height: 6px; border-radius: 50%; flex-shrink: 0; }
  .b-mark.b-intel { background: var(--intel); box-shadow: 0 0 4px var(--intel); }
  .b-mark.b-amber { background: var(--amber); box-shadow: 0 0 4px var(--amber); }
  .b-mark.b-alert { background: var(--alert); box-shadow: 0 0 4px var(--alert); }
  .b-label { color: var(--ink-dim); }

  @media (prefers-reduced-motion: reduce) { .sweep-wedge { animation: none; } .blip { animation: none; opacity: 0.85; } }
  /* ── provenance + empty state micro-detail ── */
  .chip { font-family: 'JetBrains Mono', monospace; font-size: 7px; font-weight: 700; letter-spacing: 0.16em;
    padding: 2px 7px; border-radius: 999px; text-transform: uppercase; }
  .chip-live { color: var(--ok-soft); border: 1px solid rgba(34,197,94,0.5); background: rgba(34,197,94,0.10); }
  .chip-sim { color: var(--warn-hi); border: 1px solid rgba(245,158,11,0.5); background: rgba(245,158,11,0.10); }
  .chip-mock { color: var(--sc-azure-70); border: 1px solid rgba(122,160,210,0.35); background: rgba(122,160,210,0.08); }
  .blip-list li { transition: transform 0.16s ease, opacity 0.16s ease; }
  .blip-list li:hover { transform: translateX(-2px); }
  .b-none { display: flex; align-items: center; gap: 8px; font-size: 8px; letter-spacing: 0.16em;
    color: rgba(122,160,210,0.55); padding: 6px 0; }
  .b-none-orb { width: 12px; height: 12px; border-radius: 50%; border: 1px dashed rgba(122,160,210,0.45);
    background: radial-gradient(circle, rgba(122,160,210,0.16), transparent 70%);
    animation: b-none-pulse 2.6s ease-in-out infinite; }
  @keyframes b-none-pulse { 0%,100% { opacity: 0.45; transform: scale(0.9); } 50% { opacity: 1; transform: scale(1.1); } }
  @media (prefers-reduced-motion: reduce) { .b-none-orb { animation: none; } .blip-list li:hover { transform: none; } }
  .hud-sub { display: block; margin-top: 2px; font-family: 'JetBrains Mono', ui-monospace, monospace; font-size: 7px; letter-spacing: .13em; color: rgba(180, 196, 214, 0.66); }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }
</style>
