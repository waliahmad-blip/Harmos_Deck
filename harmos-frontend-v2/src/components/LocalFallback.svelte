<script lang="ts">
  let {
    label = "LOCAL HEURISTIC",
    detail = "Server simulate is unavailable — this is a client-side estimate, not the engine's ruling.",
  }: { label?: string; detail?: string } = $props();
</script>

<div class="lf" role="status" aria-live="polite">
  <span class="lf-hatch" aria-hidden="true"></span>

  <span class="lf-medal" aria-hidden="true">
    <span class="lf-ring"></span>
    <span class="lf-glyph mono">≈</span>
  </span>

  <div class="lf-body">
    <div class="lf-head">
      <span class="lf-title mono">{label}</span>
      <span class="lf-pill mono">NOT THE ENGINE</span>
    </div>
    <p class="lf-detail">{detail}</p>
  </div>

  <span class="lf-rule" aria-hidden="true"></span>
</div>

<style>
  .lf {
    position: relative; display: flex; align-items: flex-start; gap: 11px; flex-wrap: wrap;
    margin: 9px 0; padding: 11px 13px; overflow: hidden;
    border-radius: var(--r-md, 4px);
    border: 1px solid rgb(var(--pal-f59e0b) / 0.42);
    border-left: 3px solid rgb(var(--pal-ffb000) / 0.85);
    background:
      radial-gradient(110% 130% at 0% 0%, rgb(var(--pal-f59e0b) / 0.14), transparent 62%),
      linear-gradient(90deg, rgb(var(--pal-f59e0b) / 0.06), rgb(var(--pal-000000) / 0.14));
    transition: border-color .18s ease, box-shadow .18s ease;
    animation: lf-in .28s cubic-bezier(.2,.7,.2,1) both;
  }
  .lf:hover { border-color: rgb(var(--pal-f59e0b) / 0.62); box-shadow: 0 6px 20px rgb(var(--pal-000000) / 0.26); }

  .lf-hatch { position: absolute; inset: 0; pointer-events: none; opacity: .55;
    background: repeating-linear-gradient(135deg, rgb(var(--pal-ffb000) / 0.055) 0 6px, transparent 6px 13px); }

  .lf-medal { position: relative; flex: none; display: grid; place-items: center;
    width: 26px; height: 26px; margin-top: 1px; }
  .lf-ring { position: absolute; inset: 0; border-radius: var(--r-full, 999px);
    border: 1px solid rgb(var(--pal-f59e0b) / 0.55); background: rgb(var(--pal-f59e0b) / 0.12);
    box-shadow: 0 0 11px rgb(var(--pal-f59e0b) / 0.3); animation: lf-breathe 2.4s ease-in-out infinite; }
  .lf-glyph { position: relative; font-size: 13px; font-weight: 800; color: rgb(var(--pal-ffb000)); line-height: 1; }

  .lf-body { position: relative; flex: 1 1 230px; min-width: 0; display: flex; flex-direction: column; gap: 4px; }
  .lf-head { display: flex; align-items: center; gap: 9px; flex-wrap: wrap; }
  .lf-title { font-size: 10.5px; font-weight: 700; letter-spacing: .15em; color: rgb(var(--pal-ffb000)); }
  .lf-pill { font-size: 8px; font-weight: 700; letter-spacing: .18em; padding: 2px 7px;
    border-radius: var(--r-full, 999px); color: rgb(var(--pal-ffd977) / 0.92);
    border: 1px solid rgb(var(--pal-f59e0b) / 0.4); background: rgb(var(--pal-000000) / 0.26); }
  .lf-detail { margin: 0; font-size: 10.5px; line-height: 1.55; color: rgb(var(--pal-7aa0d2) / 0.94); }

  .lf-rule { flex: 1 1 100%; height: 1px; margin-top: 2px;
    background: linear-gradient(90deg, rgb(var(--pal-ffb000) / 0.5), transparent); }

  @keyframes lf-in { from { opacity: 0; transform: translateY(-5px); } to { opacity: 1; transform: none; } }
  @keyframes lf-breathe { 0%,100% { opacity: 1; transform: scale(1); } 50% { opacity: .6; transform: scale(.92); } }

  @media (max-width: 620px) {
    .lf { padding: 9px 11px; gap: 9px; }
    .lf-title { font-size: 9.5px; letter-spacing: .11em; }
    .lf-detail { font-size: 10px; }
    .lf-medal { width: 22px; height: 22px; }
  }
  @media (prefers-reduced-motion: reduce) {
    .lf { animation-duration: .001ms; }
    .lf-ring { animation: none; }
  }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }
</style>
