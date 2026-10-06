<script lang="ts">
  import { onMount } from "svelte";
  let ready = $state(false);
  onMount(() => { ready = true; });
</script>

<div class="module-page" class:ready style="--m-accent:#a855f7;--m-accent-rgb:168,85,247">
  <div class="m-glow" aria-hidden="true"></div>

  <header class="m-header">
    <div class="m-badge mono" style="border-color:#a855f7;color:#a855f7">ORCHESTRATION</div>
    <h1 class="m-title font-display">FLEET</h1>
    <p class="m-desc">The node commander. Monitors all 25 operators across the realm, manages health checks, and coordinates failover.</p>
  </header>

  <section class="m-metrics">
    <div class="m-section-title mono">METRICS</div>
    <div class="m-metrics-grid">
      <div class="m-metric"><span class="mm-label mono">NODES ACTIVE</span><span class="mm-value" style="color:#a855f7">25/25</span><span class="mm-sub mono">100% fleet health</span></div>
      <div class="m-metric"><span class="mm-label mono">HEARTBEAT</span><span class="mm-value" style="color:#a855f7">1.2s</span><span class="mm-sub mono">avg response</span></div>
      <div class="m-metric"><span class="mm-label mono">FAILOVERS</span><span class="mm-value" style="color:#a855f7">0</span><span class="mm-sub mono">last 30 days</span></div>
      <div class="m-metric"><span class="mm-label mono">UPTIME</span><span class="mm-value" style="color:#a855f7">99.997%</span><span class="mm-sub mono">rolling 90 days</span></div>
    </div>
  </section>

  <section class="m-wards">
    <div class="m-section-title mono">ACTIVE WARDS</div>
    <div class="m-wards-grid">
      <div class="m-ward"><div class="mw-top"><span class="mw-name">Health</span><span class="mw-action" style="color:#a855f7">PING</span></div><div class="mw-bar-track"><div class="mw-bar-fill" style="width:100%;background:#a855f7"></div></div><span class="mw-status mono">25/25 ack</span></div>
      <div class="m-ward"><div class="mw-top"><span class="mw-name">Sync</span><span class="mw-action" style="color:#00e5ff">ALIGN</span></div><div class="mw-bar-track"><div class="mw-bar-fill" style="width:100%;background:#00e5ff"></div></div><span class="mw-status mono">clock drift &lt;1ms</span></div>
      <div class="m-ward"><div class="mw-top"><span class="mw-name">Failover</span><span class="mw-action" style="color:#f59e0b">STANDBY</span></div><div class="mw-bar-track"><div class="mw-bar-fill" style="width:100%;background:#f59e0b"></div></div><span class="mw-status mono">ready</span></div>
      <div class="m-ward"><div class="mw-top"><span class="mw-name">Scale</span><span class="mw-action" style="color:#a855f7">WATCH</span></div><div class="mw-bar-track"><div class="mw-bar-fill" style="width:100%;background:#a855f7"></div></div><span class="mw-status mono">capacity 60%</span></div>
    </div>
  </section>

  <div class="m-footer mono"><span>FLEET v2.0.1</span><span class="m-sep">|</span><span>POST-QUANTUM VERIFIED</span></div>
</div>

<style>
  .module-page { position: relative; padding: 28px 24px; min-height: 100vh; background: #020406; overflow: hidden; display: flex; flex-direction: column; gap: 20px; }
  .module-page.ready .m-title { animation: title-in 0.6s ease both; }
  .module-page.ready .m-metric { animation: metric-in 0.5s ease both; }
  .module-page.ready .m-ward { animation: ward-in 0.5s ease both; }
  @keyframes title-in { from { opacity: 0; transform: translateY(-10px); } to { opacity: 1; transform: none; } }
  @keyframes metric-in { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: none; } }
  @keyframes ward-in { from { opacity: 0; transform: scale(0.97); } to { opacity: 1; transform: none; } }
  .m-glow { position: fixed; top: -20%; left: -10%; width: 40%; height: 60%; background: radial-gradient(ellipse, rgba(168,85,247,0.06), transparent 70%); pointer-events: none; z-index: 0; filter: blur(60px); }
  .m-header { position: relative; z-index: 1; display: flex; flex-direction: column; gap: 10px; }
  .m-badge { align-self: flex-start; padding: 4px 12px; border-radius: 4px; border: 1px solid; font-family: 'JetBrains Mono', monospace; font-size: 8px; letter-spacing: 0.22em; }
  .m-title { font-family: 'Orbitron', sans-serif; font-size: clamp(24px, 4vw, 36px); font-weight: 700; letter-spacing: 0.06em; margin: 0; background: linear-gradient(90deg, #a855f7, #c084fc 50%, #f59e0b); -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent; }
  .m-desc { font-size: 12.5px; line-height: 1.7; color: rgba(168,200,240,0.6); max-width: 640px; margin: 0; }
  .m-section-title { font-family: 'JetBrains Mono', monospace; font-size: 8px; letter-spacing: 0.28em; color: rgba(122,160,210,0.35); margin-bottom: 10px; }
  .m-metrics { position: relative; z-index: 1; }
  .m-metrics-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 12px; }
  .m-metric { padding: 14px 16px; border-radius: 10px; background: rgba(8, 12, 18, 0.7); backdrop-filter: blur(12px); border: 1px solid rgba(122,160,210,0.08); box-shadow: inset 0 0 30px rgba(0,0,0,0.3), 0 2px 8px rgba(0,0,0,0.2); display: flex; flex-direction: column; gap: 6px; }
  .m-metric:nth-child(1) { animation-delay: 0.05s; }
  .m-metric:nth-child(2) { animation-delay: 0.1s; }
  .m-metric:nth-child(3) { animation-delay: 0.15s; }
  .m-metric:nth-child(4) { animation-delay: 0.2s; }
  .mm-label { font-family: 'JetBrains Mono', monospace; font-size: 8px; letter-spacing: 0.14em; color: rgba(122,160,210,0.4); }
  .mm-value { font-family: 'Orbitron', sans-serif; font-size: 20px; font-weight: 700; letter-spacing: 0.04em; }
  .mm-sub { font-family: 'JetBrains Mono', monospace; font-size: 8px; letter-spacing: 0.06em; color: rgba(122,160,210,0.3); }
  .m-wards { position: relative; z-index: 1; }
  .m-wards-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 10px; }
  .m-ward { padding: 12px 14px; border-radius: 8px; background: rgba(6,10,14,0.5); border: 1px solid rgba(122,160,210,0.06); display: flex; flex-direction: column; gap: 6px; }
  .m-ward:nth-child(1) { animation-delay: 0.1s; }
  .m-ward:nth-child(2) { animation-delay: 0.18s; }
  .m-ward:nth-child(3) { animation-delay: 0.26s; }
  .m-ward:nth-child(4) { animation-delay: 0.34s; }
  .mw-top { display: flex; justify-content: space-between; align-items: center; }
  .mw-name { font-family: 'Orbitron', sans-serif; font-size: 12px; font-weight: 600; color: rgba(220,230,245,0.85); letter-spacing: 0.04em; }
  .mw-action { font-family: 'JetBrains Mono', monospace; font-size: 7.5px; letter-spacing: 0.1em; }
  .mw-bar-track { height: 3px; border-radius: 2px; background: rgba(122,160,210,0.08); overflow: hidden; }
  .mw-bar-fill { height: 100%; border-radius: 2px; animation: bar-shimmer 3s ease-in-out infinite; }
  @keyframes bar-shimmer { 50% { opacity: 0.6; } }
  .mw-status { font-family: 'JetBrains Mono', monospace; font-size: 7.5px; color: rgba(122,160,210,0.35); letter-spacing: 0.04em; }
  .m-footer { display: flex; align-items: center; justify-content: center; gap: 8px; padding-top: 16px; border-top: 1px solid rgba(122,160,210,0.06); font-family: 'JetBrains Mono', monospace; font-size: 7px; letter-spacing: 0.14em; color: rgba(122,160,210,0.18); }
  .m-sep { color: rgba(122,160,210,0.1); }
  @media (max-width: 768px) { .module-page { padding: 16px 12px; gap: 14px; } .m-title { font-size: 22px; } .m-metrics-grid { grid-template-columns: 1fr 1fr; gap: 8px; } .m-metric { padding: 10px 12px; } .mm-value { font-size: 16px; } .m-wards-grid { grid-template-columns: 1fr; gap: 8px; } .mw-name { font-size: 11px; } }
  @media (max-width: 480px) { .m-metrics-grid { grid-template-columns: 1fr; } .m-title { font-size: 18px; } .mm-value { font-size: 14px; } }
</style>
