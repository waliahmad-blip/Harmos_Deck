<script lang="ts">
  let { label, message, dismiss, retry, state = "TRADE STATE UNCHANGED" }:
    { label: string; message: string; dismiss: () => void; retry?: () => void; state?: string } = $props();
</script>

<div class="ar" role="alert">
  <span class="ar-mark mono" aria-hidden="true">!</span>
  <div class="ar-body">
    <span class="ar-title mono">{label} REFUSED — {state}</span>
    <span class="ar-msg">{message}</span>
  </div>
  {#if retry}
    <button type="button" class="ar-btn ar-retry mono" onclick={retry}>RETRY</button>
  {/if}
  <button type="button" class="ar-btn ar-dismiss mono" onclick={dismiss} aria-label="Dismiss refusal">DISMISS</button>
</div>

<style>
  .ar { display: flex; align-items: center; gap: 11px; flex-wrap: wrap; margin: 10px 0; padding: 11px 13px;
    border-radius: var(--r-md, 4px); border: 1px solid rgb(var(--pal-ef4444) / 0.48);
    background: linear-gradient(90deg, rgb(var(--pal-ef4444) / 0.15), rgb(var(--pal-ef4444) / 0.04));
    animation: ar-in .24s cubic-bezier(.2,.7,.2,1) both; }
  .ar-mark { flex: none; display: grid; place-items: center; width: 21px; height: 21px; border-radius: var(--r-full, 999px);
    font-size: 12px; font-weight: 800; color: rgb(var(--pal-ff4d5e)); border: 1px solid rgb(var(--pal-ef4444) / 0.6);
    background: rgb(var(--pal-ef4444) / 0.14); box-shadow: 0 0 10px rgb(var(--pal-ef4444) / 0.35);
    animation: ar-pulse 1.9s ease-in-out infinite; }
  .ar-body { flex: 1 1 240px; min-width: 0; display: flex; flex-direction: column; gap: 3px; }
  .ar-title { font-size: 10.5px; font-weight: 700; letter-spacing: .13em; color: rgb(var(--pal-ff4d5e)); }
  .ar-msg { font-size: 10.5px; line-height: 1.5; color: rgb(var(--pal-7aa0d2) / 0.94); word-break: break-word; }
  .ar-btn { flex: none; padding: 5px 11px; font-size: 10px; letter-spacing: .09em; cursor: pointer;
    border-radius: var(--r-sm, 3px); transition: background .14s ease, border-color .14s ease, color .14s ease, transform .12s ease; }
  .ar-retry { color: rgb(var(--pal-ffd977)); background: rgb(var(--pal-ef4444) / 0.2); border: 1px solid rgb(var(--pal-ef4444) / 0.62); }
  .ar-retry:hover { background: rgb(var(--pal-ef4444) / 0.34); transform: translateY(-1px); }
  .ar-dismiss { color: rgb(var(--pal-7aa0d2)); background: none; border: 1px solid rgb(var(--pal-7aa0d2) / 0.34); }
  .ar-dismiss:hover { color: rgb(var(--pal-ffffff)); border-color: rgb(var(--pal-ffffff) / 0.45); }
  .ar-btn:focus-visible { outline: 2px solid rgb(var(--pal-00e5ff)); outline-offset: 2px; }
  @keyframes ar-in { from { opacity: 0; transform: translateY(-5px); } to { opacity: 1; transform: none; } }
  @keyframes ar-pulse { 0%,100% { opacity: 1; } 50% { opacity: .42; } }
  @media (max-width: 620px) { .ar { padding: 9px 11px; gap: 9px; } .ar-title { font-size: 9.5px; letter-spacing: .1em; } .ar-msg { font-size: 10px; } }
  @media (prefers-reduced-motion: reduce) {
    .ar { animation-duration: .001ms; } .ar-mark { animation: none; } .ar-retry:hover { transform: none; }
  }
</style>
