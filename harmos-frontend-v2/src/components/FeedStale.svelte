<script lang="ts">
  let { label, detail = "Showing the last known sample — not a live reading." }:
    { label: string; detail?: string } = $props();
</script>

<div class="fs" role="status" aria-live="polite">
  <span class="fs-dot" aria-hidden="true"></span>
  <div class="fs-txt">
    <span class="fs-title mono">{label} UNAVAILABLE</span>
    <span class="fs-detail">{detail}</span>
  </div>
</div>

<style>
  .fs { display: flex; align-items: center; gap: 10px; margin: 8px 0; padding: 9px 12px;
    border-radius: var(--r-md, 4px); border: 1px solid rgb(var(--pal-f59e0b) / 0.42);
    background: linear-gradient(90deg, rgb(var(--pal-f59e0b) / 0.13), rgb(var(--pal-f59e0b) / 0.04));
    animation: fs-in .26s ease both; }
  .fs-dot { flex: none; width: 7px; height: 7px; border-radius: 50%; background: rgb(var(--pal-ffb000));
    box-shadow: 0 0 8px rgb(var(--pal-ffb000) / 0.8); animation: fs-pulse 1.8s ease-in-out infinite; }
  .fs-txt { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
  .fs-title { font-size: 10px; font-weight: 700; letter-spacing: .14em; color: rgb(var(--pal-ffb000)); }
  .fs-detail { font-size: 10.5px; line-height: 1.45; color: rgb(var(--pal-7aa0d2) / 0.92); }
  @keyframes fs-in { from { opacity: 0; transform: translateY(-4px); } to { opacity: 1; transform: none; } }
  @keyframes fs-pulse { 0%,100% { opacity: 1; } 50% { opacity: .35; } }
  @media (max-width: 620px) { .fs { padding: 8px 10px; gap: 8px; } .fs-title { font-size: 9.5px; } .fs-detail { font-size: 10px; } }
  @media (prefers-reduced-motion: reduce) { .fs { animation-duration: .001ms; } .fs-dot { animation: none; } }
</style>
