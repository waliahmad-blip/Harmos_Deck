<script lang="ts">
  type Icon = "evidence" | "holds" | "ledger" | "settlements" | "deliveries" | "templates" | "webhooks";
  let { icon, title, body, accent = "#00e5ff", hint = "" }:
    { icon: Icon; title: string; body: string; accent?: string; hint?: string } = $props();
</script>

<div class="le" style="--le-accent: {accent}" role="status" aria-live="polite">
  <span class="le-aura" aria-hidden="true"></span>
  <span class="le-scan" aria-hidden="true"></span>
  <span class="le-frame le-frame-a" aria-hidden="true"></span>
  <span class="le-frame le-frame-b" aria-hidden="true"></span>

  <span class="le-medal" aria-hidden="true">
    <span class="le-orbit"></span>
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
  </span>

  <div class="le-title mono">{title}</div>
  <div class="le-body">{body}</div>
  {#if hint}<div class="le-hint mono">{hint}</div>{/if}
  <span class="le-rule" aria-hidden="true"></span>
</div>

<style>
  .le {
    position: relative; flex-shrink: 0; width: 100%; display: flex; flex-direction: column; align-items: center; gap: 8px;
    margin: 10px 0; padding: 24px 18px 19px; text-align: center; overflow: hidden;
    border-radius: var(--r-lg, 8px);
    border: 1px solid color-mix(in srgb, var(--le-accent) 24%, transparent);
    background:
      radial-gradient(120% 90% at 50% -10%, color-mix(in srgb, var(--le-accent) 13%, transparent), transparent 62%),
      linear-gradient(180deg, rgb(var(--pal-ffffff) / 0.025), rgb(var(--pal-000000) / 0.12));
    transition: border-color .2s ease, box-shadow .2s ease;
    animation: le-in .36s cubic-bezier(.2,.7,.2,1) both;
  }
  .le:hover { border-color: color-mix(in srgb, var(--le-accent) 44%, transparent);
    box-shadow: 0 8px 26px rgb(var(--pal-000000) / 0.28); }

  .le-aura { position: absolute; inset: 0; height: 100%; border-radius: inherit; pointer-events: none;
    background: radial-gradient(72% 68% at 50% 0%, color-mix(in srgb, var(--le-accent) 20%, transparent), transparent 70%);
    opacity: .8; transition: opacity .25s ease; }
  .le:hover .le-aura { opacity: 1; }

  .le-scan { position: absolute; left: 0; right: 0; top: 22%; height: 36%; pointer-events: none; opacity: .32;
    background: linear-gradient(180deg, transparent 0%, color-mix(in srgb, var(--le-accent) 16%, transparent) 48%, transparent 52%);
    animation: le-scan 7s ease-in-out infinite; }

  .le-frame { position: absolute; inset: 7px; pointer-events: none; }
  .le-frame::before, .le-frame::after { content: ""; position: absolute; width: 9px; height: 9px;
    border-color: color-mix(in srgb, var(--le-accent) 50%, transparent); border-style: solid; border-width: 0; }
  .le-frame-a::before { top: 0; left: 0; border-top-width: 1px; border-left-width: 1px; }
  .le-frame-a::after { bottom: 0; right: 0; border-bottom-width: 1px; border-right-width: 1px; }
  .le-frame-b::before { top: 0; right: 0; border-top-width: 1px; border-right-width: 1px; }
  .le-frame-b::after { bottom: 0; left: 0; border-bottom-width: 1px; border-left-width: 1px; }

  .le-medal { position: relative; display: grid; place-items: center; width: 48px; height: 48px;
    color: var(--le-accent); border-radius: var(--r-full, 999px);
    border: 1px solid color-mix(in srgb, var(--le-accent) 40%, transparent);
    background: color-mix(in srgb, var(--le-accent) 10%, transparent);
    box-shadow: 0 0 18px color-mix(in srgb, var(--le-accent) 28%, transparent), inset 0 0 10px color-mix(in srgb, var(--le-accent) 13%, transparent);
    transition: box-shadow .25s ease, transform .25s ease;
    animation: le-float 4.8s ease-in-out infinite, le-pop .4s cubic-bezier(.2,.8,.2,1) both; }
  .le:hover .le-medal { box-shadow: 0 0 26px color-mix(in srgb, var(--le-accent) 46%, transparent), inset 0 0 12px color-mix(in srgb, var(--le-accent) 20%, transparent); }
  .le-medal svg { width: 23px; height: 23px; position: relative; }
  .le-orbit { position: absolute; inset: -4px; border-radius: 50%;
    border: 1px dashed color-mix(in srgb, var(--le-accent) 34%, transparent);
    animation: le-orbit 14s linear infinite; }

  .le-title { font-size: 11px; font-weight: 700; letter-spacing: .16em; color: rgb(var(--pal-ffffff) / 0.93);
    animation: le-rise .34s ease both .08s; }
  .le-body { max-width: 46ch; font-size: 11px; line-height: 1.55; color: rgb(var(--pal-7aa0d2) / 0.9);
    animation: le-rise .34s ease both .14s; }
  .le-hint { font-size: 8.5px; font-weight: 700; letter-spacing: .15em; padding: 3px 10px;
    border-radius: var(--r-full, 999px); color: color-mix(in srgb, var(--le-accent) 82%, rgb(var(--pal-ffffff)));
    border: 1px solid color-mix(in srgb, var(--le-accent) 30%, transparent);
    background: rgb(var(--pal-000000) / 0.22); animation: le-rise .34s ease both .2s; }
  .le-rule { width: 56px; height: 2px; margin-top: 2px; border-radius: 2px;
    background: linear-gradient(90deg, transparent, var(--le-accent), transparent); opacity: .6;
    animation: le-rise .34s ease both .26s; }

  @keyframes le-in { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: none; } }
  @keyframes le-rise { from { opacity: 0; transform: translateY(5px); } to { opacity: 1; transform: none; } }
  @keyframes le-pop { from { opacity: 0; transform: scale(.78); } to { opacity: 1; transform: none; } }
  @keyframes le-float { 0%,100% { transform: translateY(0); } 50% { transform: translateY(-3px); } }
  @keyframes le-orbit { to { transform: rotate(360deg); } }
  @keyframes le-scan { 0%,100% { transform: translateY(-60%); } 50% { transform: translateY(60%); } }

  @media (max-width: 620px) {
    .le { padding: 17px 12px 15px; gap: 6px; }
    .le-medal { width: 41px; height: 41px; }
    .le-medal svg { width: 20px; height: 20px; }
    .le-title { font-size: 10px; letter-spacing: .13em; }
    .le-body { font-size: 10.5px; }
    .le-frame { inset: 5px; }
  }
  @media (prefers-reduced-motion: reduce) {
    .le, .le-medal, .le-title, .le-body, .le-hint, .le-rule { animation-duration: .001ms; animation-delay: 0s; }
    .le-orbit, .le-scan { animation: none; }
    .le-medal { animation: none; }
  }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }
</style>
