<script lang="ts">
  let { label = "LOCAL HEURISTIC", detail = "Server simulate is unavailable — this is a client-side estimate, not the engine's ruling." }:
    { label?: string; detail?: string } = $props();
</script>

<div class="lf" role="status" aria-live="polite">
  <span class="lf-glyph mono" aria-hidden="true">≈</span>
  <div class="lf-txt">
    <span class="lf-title mono">{label}</span>
    <span class="lf-detail">{detail}</span>
  </div>
</div>

<style>
  .lf { display: flex; align-items: center; gap: 10px; margin: 8px 0; padding: 9px 12px;
    border-radius: var(--r-md, 4px); border: 1px solid rgb(var(--pal-f59e0b) / 0.42);
    background: linear-gradient(90deg, rgb(var(--pal-f59e0b) / 0.13), rgb(var(--pal-f59e0b) / 0.04));
    animation: lf-in .26s ease both; }
  .lf-glyph { flex: none; display: grid; place-items: center; width: 22px; height: 22px;
    border-radius: var(--r-full, 999px); font-size: 13px; font-weight: 700; color: rgb(var(--pal-ffb000));
    border: 1px solid rgb(var(--pal-f59e0b) / 0.5); background: rgb(var(--pal-f59e0b) / 0.12);
    box-shadow: 0 0 10px rgb(var(--pal-f59e0b) / 0.3); animation: lf-pulse 1.8s ease-in-out infinite; }
  .lf-txt { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
  .lf-title { font-size: 10px; font-weight: 700; letter-spacing: .14em; color: rgb(var(--pal-ffb000)); }
  .lf-detail { font-size: 10.5px; line-height: 1.45; color: rgb(var(--pal-7aa0d2) / 0.92); }
  @keyframes lf-in { from { opacity: 0; transform: translateY(-4px); } to { opacity: 1; transform: none; } }
  @keyframes lf-pulse { 0%,100% { opacity: 1; } 50% { opacity: .4; } }
  @media (max-width: 620px) { .lf { padding: 8px 10px; gap: 8px; } .lf-title { font-size: 9.5px; } .lf-detail { font-size: 10px; } }
  @media (prefers-reduced-motion: reduce) { .lf { animation-duration: .001ms; } .lf-glyph { animation: none; } }
</style>
