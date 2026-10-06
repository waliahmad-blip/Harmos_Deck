<script lang="ts">
  import { onMount } from "svelte";
  let ready = $state(false);
  onMount(() => { ready = true; });
</script>

<div class="module-page" class:ready style="--m-accent:#00e5ff;--m-accent-rgb:0,229,255">
  <div class="m-glow" aria-hidden="true"></div>

  <header class="m-header">
    <div class="m-badge mono" style="border-color:#00e5ff;color:#00e5ff">ATTESTATION</div>
    <h1 class="m-title font-display" style="background:linear-gradient(90deg,#00e5ff,#c084fc 50%,#f59e0b);-webkit-background-clip:text;-webkit-text-fill-color:transparent;">STAMP</h1>
    <p class="m-desc">The notary engine. Applies post-quantum signatures, anchors receipts to the Merkle ledger, and maintains the immutable audit trail that makes every action independently verifiable.</p>
  </header>

  <section class="m-metrics">
    <div class="m-section-title mono">METRICS</div>
    <div class="m-metrics-grid">
      <div class="m-metric">
        <span class="mm-label mono">SEALS APPLIED</span>
        <span class="mm-value" style="color:#00e5ff">1,249,032</span>
        <span class="mm-sub mono">since genesis</span>
      </div>
      <div class="m-metric">
        <span class="mm-label mono">SIGNATURE TYPE</span>
        <span class="mm-value" style="color:#00e5ff">ML-DSA-87</span>
        <span class="mm-sub mono">NIST FIPS 204</span>
      </div>
      <div class="m-metric">
        <span class="mm-label mono">LEDGER ANCHORS</span>
        <span class="mm-value" style="color:#00e5ff">1,249,032</span>
        <span class="mm-sub mono">Merkle root valid</span>
      </div>
      <div class="m-metric">
        <span class="mm-label mono">VERIFY RATE</span>
        <span class="mm-value" style="color:#00e5ff">12,400/s</span>
        <span class="mm-sub mono">independent check</span>
      </div>
    </div>
  </section>

  <section class="m-wards">
    <div class="m-section-title mono">ACTIVE WARDS</div>
    <div class="m-wards-grid">
      <div class="m-ward">
        <div class="mw-top">
          <span class="mw-name mono">Hash</span>
          <span class="mw-action mono" style="color:#00e5ff">DIGEST</span>
        </div>
        <div class="mw-bar-track">
          <div class="mw-bar-fill" style="width:100%;background:#00e5ff"></div>
        </div>
        <span class="mw-status mono">SHA3-256</span>
      </div>
      <div class="m-ward">
        <div class="mw-top">
          <span class="mw-name mono">Sign</span>
          <span class="mw-action mono" style="color:#a855f7">SEAL</span>
        </div>
        <div class="mw-bar-track">
          <div class="mw-bar-fill" style="width:100%;background:#a855f7"></div>
        </div>
        <span class="mw-status mono">ML-DSA-87</span>
      </div>
      <div class="m-ward">
        <div class="mw-top">
          <span class="mw-name mono">Anchor</span>
          <span class="mw-action mono" style="color:#f59e0b">COMMIT</span>
        </div>
        <div class="mw-bar-track">
          <div class="mw-bar-fill" style="width:100%;background:#f59e0b"></div>
        </div>
        <span class="mw-status mono">Merkle root</span>
      </div>
      <div class="m-ward">
        <div class="mw-top">
          <span class="mw-name mono">Publish</span>
          <span class="mw-action mono" style="color:#00e5ff">BROADCAST</span>
        </div>
        <div class="mw-bar-track">
          <div class="mw-bar-fill" style="width:100%;background:#00e5ff"></div>
        </div>
        <span class="mw-status mono">receipt ready</span>
      </div>
    </div>
  </section>

  <section class="m-events">
    <div class="m-section-title mono">LIVE EVENT FEED</div>
    <div class="m-events-list">
      <div class="m-event">
        <span class="me-time mono">T+0.00s</span>
        <span class="me-dot" style="background:#00e5ff;box-shadow:0 0 4px #00e5ff"></span>
        <span class="me-txt mono">Payload hash: SHA3-256</span>
      </div>
      <div class="m-event">
        <span class="me-time mono">T+0.02s</span>
        <span class="me-dot" style="background:#a855f7;box-shadow:0 0 4px #a855f7"></span>
        <span class="me-txt mono">Signature: ML-DSA-87</span>
      </div>
      <div class="m-event">
        <span class="me-time mono">T+0.05s</span>
        <span class="me-dot" style="background:#f59e0b;box-shadow:0 0 4px #f59e0b"></span>
        <span class="me-txt mono">Merkle anchor computed</span>
      </div>
      <div class="m-event">
        <span class="me-time mono">T+0.09s</span>
        <span class="me-dot" style="background:#00e5ff;box-shadow:0 0 4px #00e5ff"></span>
        <span class="me-txt mono">Receipt published</span>
      </div>
      <div class="m-event">
        <span class="me-time mono">T+0.14s</span>
        <span class="me-dot" style="background:#a855f7;box-shadow:0 0 4px #a855f7"></span>
        <span class="me-txt mono">Independent verify: PASS</span>
      </div>
    </div>
  </section>

  <div class="m-footer mono">
    <span>STAMP v2.0.1</span><span class="m-sep">|</span><span>POST-QUANTUM VERIFIED</span>
  </div>
</div>

<style>
  .module-page { position: relative; padding: 28px 24px; min-height: 100vh;
    background: #020406; overflow: hidden;
    display: flex; flex-direction: column; gap: 20px; }
  .module-page.ready .m-title { animation: title-in 0.6s ease both; }
  .module-page.ready .m-metric { animation: metric-in 0.5s ease both; }
  .module-page.ready .m-ward { animation: ward-in 0.5s ease both; }
  .module-page.ready .m-event { animation: event-in 0.4s ease both; }

  @keyframes title-in { from { opacity: 0; transform: translateY(-10px); } to { opacity: 1; transform: none; } }
  @keyframes metric-in { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: none; } }
  @keyframes ward-in { from { opacity: 0; transform: scale(0.97); } to { opacity: 1; transform: none; } }
  @keyframes event-in { from { opacity: 0; transform: translateX(-8px); } to { opacity: 1; transform: none; } }

  .m-glow { position: fixed; top: -20%; left: -10%; width: 40%; height: 60%;
    background: radial-gradient(ellipse, rgba(var(--m-accent-rgb),0.06), transparent 70%);
    pointer-events: none; z-index: 0; filter: blur(60px); }

  .m-header { position: relative; z-index: 1; display: flex; flex-direction: column; gap: 10px; }
  .m-badge { align-self: flex-start; padding: 4px 12px; border-radius: 4px; border: 1px solid;
    font-family: 'JetBrains Mono', monospace; font-size: 8px; letter-spacing: 0.22em; }
  .m-title { font-family: 'Orbitron', sans-serif; font-size: clamp(24px, 4vw, 36px); font-weight: 700; letter-spacing: 0.06em; margin: 0; }
  .m-desc { font-size: 12.5px; line-height: 1.7; color: rgba(168,200,240,0.6); max-width: 640px; margin: 0; }

  .m-section-title { font-family: 'JetBrains Mono', monospace; font-size: 8px; letter-spacing: 0.28em; color: rgba(122,160,210,0.35); margin-bottom: 10px; }

  .m-metrics { position: relative; z-index: 1; }
  .m-metrics-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 12px; }
  .m-metric { padding: 14px 16px; border-radius: 10px;
    background: rgba(8, 12, 18, 0.7); backdrop-filter: blur(12px);
    border: 1px solid rgba(122,160,210,0.08);
    box-shadow: inset 0 0 30px rgba(0,0,0,0.3), 0 2px 8px rgba(0,0,0,0.2);
    display: flex; flex-direction: column; gap: 6px; }
  .m-metric:nth-child(1) { animation-delay: 0.05s; }
  .m-metric:nth-child(2) { animation-delay: 0.1s; }
  .m-metric:nth-child(3) { animation-delay: 0.15s; }
  .m-metric:nth-child(4) { animation-delay: 0.2s; }
  .mm-label { font-family: 'JetBrains Mono', monospace; font-size: 8px; letter-spacing: 0.14em; color: rgba(122,160,210,0.4); }
  .mm-value { font-family: 'Orbitron', sans-serif; font-size: 20px; font-weight: 700; letter-spacing: 0.04em; }
  .mm-sub { font-family: 'JetBrains Mono', monospace; font-size: 8px; letter-spacing: 0.06em; color: rgba(122,160,210,0.3); }

  .m-wards { position: relative; z-index: 1; }
  .m-wards-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 10px; }
  .m-ward { padding: 12px 14px; border-radius: 8px;
    background: rgba(6,10,14,0.5); border: 1px solid rgba(122,160,210,0.06);
    display: flex; flex-direction: column; gap: 6px; }
  .m-ward:nth-child(1) { animation-delay: 0.1s; }
  .m-ward:nth-child(2) { animation-delay: 0.18s; }
  .m-ward:nth-child(3) { animation-delay: 0.26s; }
  .m-ward:nth-child(4) { animation-delay: 0.34s; }
  .m-ward:nth-child(5) { animation-delay: 0.42s; }
  .mw-top { display: flex; justify-content: space-between; align-items: center; }
  .mw-name { font-family: 'Orbitron', sans-serif; font-size: 12px; font-weight: 600; color: rgba(220,230,245,0.85); letter-spacing: 0.04em; }
  .mw-action { font-family: 'JetBrains Mono', monospace; font-size: 7.5px; letter-spacing: 0.1em; }
  .mw-bar-track { height: 3px; border-radius: 2px; background: rgba(122,160,210,0.08); overflow: hidden; }
  .mw-bar-fill { height: 100%; border-radius: 2px; animation: bar-shimmer 3s ease-in-out infinite; }
  @keyframes bar-shimmer { 50% { opacity: 0.6; } }
  .mw-status { font-family: 'JetBrains Mono', monospace; font-size: 7.5px; color: rgba(122,160,210,0.35); letter-spacing: 0.04em; }

  .m-events { position: relative; z-index: 1; }
  .m-events-list { display: flex; flex-direction: column; gap: 3px; }
  .m-event { display: flex; align-items: center; gap: 8px; padding: 5px 10px; border-radius: 5px;
    background: rgba(6,10,14,0.4); border: 1px solid rgba(122,160,210,0.04); }
  .m-event:nth-child(1) { animation-delay: 0.08s; }
  .m-event:nth-child(2) { animation-delay: 0.14s; }
  .m-event:nth-child(3) { animation-delay: 0.2s; }
  .m-event:nth-child(4) { animation-delay: 0.26s; }
  .m-event:nth-child(5) { animation-delay: 0.32s; }
  .m-event:nth-child(6) { animation-delay: 0.38s; }
  .m-event:nth-child(7) { animation-delay: 0.44s; }
  .me-time { font-family: 'JetBrains Mono', monospace; font-size: 7px; color: rgba(122,160,210,0.25); min-width: 40px; }
  .me-dot { width: 4px; height: 4px; border-radius: 50%; flex-shrink: 0; }
  .me-txt { font-family: 'JetBrains Mono', monospace; font-size: 8.5px; color: rgba(168,200,240,0.55); }

  .m-footer { display: flex; align-items: center; justify-content: center; gap: 8px;
    padding-top: 16px; border-top: 1px solid rgba(122,160,210,0.06);
    font-family: 'JetBrains Mono', monospace; font-size: 7px; letter-spacing: 0.14em; color: rgba(122,160,210,0.18); }
  .m-sep { color: rgba(122,160,210,0.1); }

  @media (max-width: 640px) {
    .module-page { padding: 18px 14px; }
    .m-metrics-grid { grid-template-columns: 1fr 1fr; }
    .m-wards-grid { grid-template-columns: 1fr; }
    .m-title { font-size: 22px; }
  }

  @media (max-width: 768px) {
    .module-page { padding: 16px 12px; gap: 14px; }
    .m-title { font-size: 22px; }
    .m-desc { font-size: 11px; line-height: 1.6; }
    .m-metrics-grid { grid-template-columns: 1fr 1fr; gap: 8px; }
    .m-metric { padding: 10px 12px; }
    .mm-value { font-size: 16px; }
    .m-wards-grid { grid-template-columns: 1fr; gap: 8px; }
    .m-ward { padding: 10px 12px; }
    .mw-name { font-size: 11px; }
    .m-event { padding: 4px 8px; }
    .me-txt { font-size: 8px; }
    .m-section-title { font-size: 7px; margin-bottom: 8px; }
  }
  @media (max-width: 480px) {
    .m-metrics-grid { grid-template-columns: 1fr; }
    .m-title { font-size: 18px; }
    .mm-value { font-size: 14px; }
  }

</style>
