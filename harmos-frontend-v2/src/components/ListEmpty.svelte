<script lang="ts">
  type Icon = "evidence" | "holds" | "ledger" | "settlements" | "deliveries" | "templates" | "webhooks";
  let { icon, title, body, accent = "#00e5ff", hint = "" }:
    { icon: Icon; title: string; body: string; accent?: string; hint?: string } = $props();
</script>

<div class="le" style="--le-accent: {accent}" role="status" aria-live="polite">
  <div class="le-aura" aria-hidden="true"></div>
  <div class="le-medal" aria-hidden="true">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
      {#if icon === "evidence"}
        <path d="M7 3h7l4 4v14H7z" /><path d="M14 3v4h4" /><path d="M9.5 12h6M9.5 15.5h4" /><circle cx="12" cy="9" r="0.6" fill="currentColor" />
      {:else if icon === "holds"}
        <rect x="5" y="10" width="14" height="10" rx="2" /><path d="M8 10V7a4 4 0 0 1 8 0v3" /><path d="M12 14v2.5" />
      {:else if icon === "ledger"}
        <path d="M5 4h11a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3z" /><path d="M8.5 8.5h7M8.5 12h7M8.5 15.5h4" />
      {:else if icon === "settlements"}
        <path d="M4 8h13l-3-3M20 16H7l3 3" />
      {:else if icon === "deliveries"}
        <path d="M21 3 10.5 13.5" /><path d="M21 3l-6.8 18-3.7-7.5L3 9.8z" />
      {:else if icon === "templates"}
        <rect x="4" y="4" width="16" height="16" rx="2" /><path d="M4 9.5h16M9.5 9.5V20" />
      {:else}
        <path d="M9 15a3.5 3.5 0 0 0 5 0l3-3a3.5 3.5 0 0 0-5-5l-1.2 1.2" /><path d="M15 9a3.5 3.5 0 0 0-5 0l-3 3a3.5 3.5 0 0 0 5 5l1.2-1.2" />
      {/if}
    </svg>
  </div>
  <div class="le-title mono">{title}</div>
  <div class="le-body">{body}</div>
  {#if hint}<div class="le-hint mono">{hint}</div>{/if}
  <div class="le-rule" aria-hidden="true"></div>
</div>

<style>
  .le { position: relative; display: flex; flex-direction: column; align-items: center; gap: 7px;
    margin: 10px 0; padding: 22px 18px 18px; text-align: center; overflow: hidden;
    border-radius: var(--r-lg, 8px);
    border: 1px solid color-mix(in srgb, var(--le-accent) 26%, transparent);
    background:
      radial-gradient(120% 90% at 50% -10%, color-mix(in srgb, var(--le-accent) 12%, transparent), transparent 60%),
      linear-gradient(180deg, rgb(var(--pal-ffffff) / 0.02), rgb(var(--pal-000000) / 0.10));
    animation: le-in .34s cubic-bezier(.2,.7,.2,1) both; }
  .le-aura { position: absolute; inset: -40% -20% auto; height: 120px; pointer-events: none;
    background: radial-gradient(50% 60% at 50% 40%, color-mix(in srgb, var(--le-accent) 20%, transparent), transparent 70%);
    filter: blur(6px); opacity: .7; }
  .le-medal { position: relative; display: grid; place-items: center; width: 46px; height: 46px;
    color: var(--le-accent); border-radius: var(--r-full, 999px);
    border: 1px solid color-mix(in srgb, var(--le-accent) 42%, transparent);
    background: color-mix(in srgb, var(--le-accent) 10%, transparent);
    box-shadow: 0 0 18px color-mix(in srgb, var(--le-accent) 30%, transparent), inset 0 0 10px color-mix(in srgb, var(--le-accent) 14%, transparent);
    animation: le-float 4.5s ease-in-out infinite; }
  .le-medal svg { width: 23px; height: 23px; }
  .le-title { font-size: 11px; font-weight: 700; letter-spacing: .16em; color: rgb(var(--pal-ffffff) / 0.92); }
  .le-body { max-width: 46ch; font-size: 11px; line-height: 1.55; color: rgb(var(--pal-7aa0d2) / 0.9); }
  .le-hint { font-size: 9px; letter-spacing: .12em; color: color-mix(in srgb, var(--le-accent) 80%, rgb(var(--pal-ffffff))); opacity: .85; }
  .le-rule { width: 54px; height: 2px; margin-top: 3px; border-radius: 2px;
    background: linear-gradient(90deg, transparent, var(--le-accent), transparent); opacity: .6; }
  @keyframes le-in { from { opacity: 0; transform: translateY(7px); } to { opacity: 1; transform: none; } }
  @keyframes le-float { 0%,100% { transform: translateY(0); } 50% { transform: translateY(-3px); } }
  @media (max-width: 620px) {
    .le { padding: 16px 12px 14px; gap: 6px; }
    .le-medal { width: 40px; height: 40px; }
    .le-medal svg { width: 20px; height: 20px; }
    .le-title { font-size: 10px; letter-spacing: .13em; }
    .le-body { font-size: 10.5px; }
  }
  @media (prefers-reduced-motion: reduce) {
    .le { animation-duration: .001ms; }
    .le-medal { animation: none; }
  }
</style>
