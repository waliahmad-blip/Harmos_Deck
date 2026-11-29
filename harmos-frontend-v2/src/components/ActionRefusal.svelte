<script lang="ts">
  import { onMount, onDestroy } from "svelte";

  let {
    label,
    message,
    dismiss,
    retry,
    state: stateNote = "TRADE STATE UNCHANGED",
    compact = false,
    severity = "refusal",
    retryAfterS = 0,
  }: {
    label: string;
    message: string;
    dismiss: () => void;
    retry?: () => void;
    state?: string;
    compact?: boolean;
    severity?: "refusal" | "unconfirmed";
    retryAfterS?: number;
  } = $props();

  const CIRC = 56.55;
  const at = new Date().toLocaleTimeString([], { hour12: false });

  let total = $state(0);
  let left = $state(0);
  let copied = $state(false);
  let root = $state<HTMLDivElement | null>(null);
  let tick: ReturnType<typeof setInterval> | undefined;
  let copyTimer: ReturnType<typeof setTimeout> | undefined;

  onMount(() => {
    total = Math.max(0, Math.ceil(retryAfterS));
    left = total;
    root?.focus({ preventScroll: true });
    if (total > 0) {
      tick = setInterval(() => {
        left = left > 0 ? left - 1 : 0;
        if (left === 0 && tick) clearInterval(tick);
      }, 1000);
    }
  });
  onDestroy(() => {
    if (tick) clearInterval(tick);
    if (copyTimer) clearTimeout(copyTimer);
  });

  async function copyDetail() {
    try {
      await navigator.clipboard.writeText(label + " REFUSED — " + stateNote + "\n" + message);
      copied = true;
      copyTimer = setTimeout(() => (copied = false), 1600);
    } catch {
      copied = false;
    }
  }

  function onKey(e: KeyboardEvent) {
    if (e.key === "Escape") dismiss();
  }

  let dash = $derived(total > 0 ? CIRC * (left / total) : 0);
</script>

<svelte:window onkeydown={onKey} />

<div
  class="ar"
  class:ar-compact={compact}
  class:ar-warn={severity === "unconfirmed"}
  role="alert"
  tabindex="-1"
  bind:this={root}
>
  <span class="ar-rail" aria-hidden="true"></span>

  <span class="ar-glyph" aria-hidden="true">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
      {#if severity === "unconfirmed"}
        <circle cx="12" cy="12" r="8.6" />
        <path d="M9.6 10.1a2.5 2.5 0 1 1 3.3 2.4c-.7.3-1 .8-1 1.6" />
        <circle cx="12" cy="16.7" r=".75" fill="currentColor" stroke="none" />
      {:else}
        <path d="M12 3.2l7 2.9v5.8c0 4.2-2.9 7.6-7 9-4.1-1.4-7-4.8-7-9V6.1z" />
        <path d="M9.4 12h5.2" />
      {/if}
    </svg>
  </span>

  <div class="ar-body">
    <div class="ar-head">
      <span class="ar-title mono">{label} REFUSED</span>
      <span class="ar-state mono">{stateNote}</span>
      {#if !compact}<span class="ar-at mono">{at}</span>{/if}
    </div>
    <p class="ar-msg" title={compact ? message : undefined}>{message}</p>
  </div>

  <div class="ar-ops">
    {#if !compact}
      <button type="button" class="ar-btn ar-copy mono" onclick={copyDetail} aria-label="Copy refusal detail">
        {copied ? "COPIED" : "COPY"}
      </button>
    {/if}
    {#if retry}
      <button type="button" class="ar-btn ar-retry mono" onclick={retry} disabled={left > 0}>
        {#if left > 0}
          <svg class="ar-ring" viewBox="0 0 24 24" aria-hidden="true">
            <circle cx="12" cy="12" r="9" class="ar-ring-bg" />
            <circle cx="12" cy="12" r="9" class="ar-ring-fg" style="stroke-dashoffset: {dash}" />
          </svg>
          <span>{left}s</span>
        {:else}
          <span>RETRY</span>
        {/if}
      </button>
    {/if}
    <button type="button" class="ar-btn ar-dismiss mono" onclick={dismiss} aria-label="Dismiss refusal">
      {compact ? "×" : "DISMISS"}
    </button>
  </div>
</div>


<p class="a11y-status" role="status" aria-live="polite">{#if copied}Root copied.{/if}{#if total}{total} actions refused.{/if}</p>
<style>
  .ar {
    --ar-a: var(--pal-ef4444);
    --ar-b: var(--pal-ff4d5e);
    position: relative; display: flex; align-items: flex-start; gap: 11px; flex-wrap: wrap;
    margin: 10px 0; padding: 12px 14px 12px 16px; overflow: hidden;
    border-radius: var(--r-md, 4px);
    border: 1px solid rgb(var(--ar-a) / 0.46);
    background:
      radial-gradient(120% 140% at 0% 0%, rgb(var(--ar-a) / 0.16), transparent 62%),
      linear-gradient(90deg, rgb(var(--ar-a) / 0.07), rgb(var(--pal-000000) / 0.14));
    box-shadow: 0 6px 22px rgb(var(--pal-000000) / 0.28);
    transition: box-shadow .18s ease, border-color .18s ease;
    animation: ar-in .26s cubic-bezier(.2,.7,.2,1) both;
  }
  .ar:hover { border-color: rgb(var(--ar-a) / 0.66); box-shadow: 0 10px 30px rgb(var(--pal-000000) / 0.36); }
  .ar:focus { outline: none; }
  .ar:focus-visible { outline: 2px solid rgb(var(--pal-00e5ff)); outline-offset: 2px; }
  .ar-warn { --ar-a: var(--pal-f59e0b); --ar-b: var(--pal-ffb000); }

  .ar-rail { position: absolute; inset: 0 auto 0 0; width: 3px; background: rgb(var(--ar-b)); opacity: .85; }
  .ar-rail::after { content: ""; position: absolute; inset: 0;
    background: linear-gradient(180deg, transparent, rgb(var(--pal-ffffff) / 0.55), transparent);
    animation: ar-sweep 2.6s ease-in-out infinite; }

  .ar-glyph { flex: none; display: grid; place-items: center; width: 26px; height: 26px; margin-top: 1px;
    color: rgb(var(--ar-b)); border-radius: var(--r-full, 999px);
    border: 1px solid rgb(var(--ar-a) / 0.55); background: rgb(var(--ar-a) / 0.13);
    box-shadow: 0 0 12px rgb(var(--ar-a) / 0.32); animation: ar-pop .34s cubic-bezier(.2,.8,.2,1) both; }
  .ar-glyph svg { width: 15px; height: 15px; }

  .ar-body { flex: 1 1 240px; min-width: 0; display: flex; flex-direction: column; gap: 4px; }
  .ar-head { display: flex; align-items: baseline; gap: 9px; flex-wrap: wrap; }
  .ar-title { font-size: 10.5px; font-weight: 700; letter-spacing: .14em; color: rgb(var(--ar-b)); }
  .ar-state { font-size: 8.5px; font-weight: 700; letter-spacing: .16em; padding: 2px 7px;
    border-radius: var(--r-full, 999px); color: rgb(var(--ar-b));
    border: 1px solid rgb(var(--ar-a) / 0.42); background: rgb(var(--ar-a) / 0.1); }
  .ar-at { font-size: 8.5px; letter-spacing: .12em; color: rgb(var(--pal-7aa0d2) / 0.7); margin-left: auto; }
  .ar-msg { margin: 0; max-height: 4.6em; overflow: auto; font-size: 10.5px; line-height: 1.55;
    color: rgb(var(--pal-7aa0d2) / 0.95); word-break: break-word; }
  .ar-msg::-webkit-scrollbar { width: 6px; }
  .ar-msg::-webkit-scrollbar-track { background: rgb(var(--pal-000000) / 0.25); }
  .ar-msg::-webkit-scrollbar-thumb { background: rgb(var(--ar-a) / 0.5); border-radius: 3px; }
  .ar-msg::-webkit-scrollbar-thumb:hover { background: rgb(var(--ar-b)); }

  .ar-ops { display: flex; align-items: center; gap: 7px; flex: none; margin-left: auto; }
  .ar-btn { display: inline-flex; align-items: center; gap: 5px; padding: 5px 11px; cursor: pointer;
    font-size: 9.5px; letter-spacing: .1em; border-radius: var(--r-sm, 3px);
    transition: background .15s ease, border-color .15s ease, color .15s ease, transform .12s ease; }
  .ar-btn:focus-visible { outline: 2px solid rgb(var(--pal-00e5ff)); outline-offset: 2px; }
  .ar-copy { color: rgb(var(--pal-7aa0d2)); background: none; border: 1px solid rgb(var(--pal-7aa0d2) / 0.32); }
  .ar-copy:hover { color: rgb(var(--pal-ffffff)); border-color: rgb(var(--pal-ffffff) / 0.45); }
  .ar-retry { color: rgb(var(--pal-ffd977)); background: rgb(var(--ar-a) / 0.2); border: 1px solid rgb(var(--ar-a) / 0.62); }
  .ar-retry:hover:not(:disabled) { background: rgb(var(--ar-a) / 0.34); transform: translateY(-1px); }
  .ar-retry:disabled { cursor: progress; opacity: .8; }
  .ar-dismiss { color: rgb(var(--pal-7aa0d2)); background: none; border: 1px solid rgb(var(--pal-7aa0d2) / 0.32); }
  .ar-dismiss:hover { color: rgb(var(--pal-ffffff)); border-color: rgb(var(--pal-ffffff) / 0.45); }

  .ar-ring { width: 13px; height: 13px; transform: rotate(-90deg); }
  .ar-ring-bg { fill: none; stroke: rgb(var(--ar-a) / 0.28); stroke-width: 3; }
  .ar-ring-fg { fill: none; stroke: rgb(var(--ar-b)); stroke-width: 3; stroke-linecap: round;
    stroke-dasharray: 56.55; transition: stroke-dashoffset .95s linear; }

  .ar-compact { align-items: center; gap: 8px; margin: 6px 0; padding: 7px 10px 7px 12px; }
  .ar-compact .ar-glyph { width: 19px; height: 19px; margin-top: 0; }
  .ar-compact .ar-glyph svg { width: 11px; height: 11px; }
  .ar-compact .ar-body { flex: 1 1 130px; gap: 2px; }
  .ar-compact .ar-title { font-size: 9px; letter-spacing: .1em; }
  .ar-compact .ar-state { font-size: 7.5px; padding: 1px 5px; }
  .ar-compact .ar-msg { max-height: none; font-size: 9.5px; line-height: 1.35;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .ar-compact .ar-btn { padding: 3px 8px; font-size: 9px; }
  .ar-compact .ar-dismiss { font-size: 13px; line-height: 1; padding: 1px 8px; }

  @keyframes ar-in { from { opacity: 0; transform: translateY(-6px); } to { opacity: 1; transform: none; } }
  @keyframes ar-pop { from { opacity: 0; transform: scale(.7); } to { opacity: 1; transform: none; } }
  @keyframes ar-sweep { 0%,100% { transform: translateY(-100%); } 50% { transform: translateY(100%); } }

  @media (max-width: 620px) {
    .ar { padding: 10px 11px 10px 13px; gap: 9px; }
    .ar-title { font-size: 9.5px; letter-spacing: .1em; }
    .ar-msg { font-size: 10px; }
    .ar-at { display: none; }
    .ar-ops { width: 100%; margin-left: 0; justify-content: flex-end; }
  }
  @media (prefers-reduced-motion: reduce) {
    .ar, .ar-glyph { animation-duration: .001ms; }
    .ar-rail::after { animation: none; }
    .ar-ring-fg { transition: none; }
    .ar-retry:hover:not(:disabled) { transform: none; }
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }

  /* A scroll container announces itself: thin themed rail, not a system bar. */
  .ar-msg {
    scrollbar-width: thin;
    scrollbar-color: color-mix(in oklch, var(--ink) 24%, transparent) transparent;
  }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
