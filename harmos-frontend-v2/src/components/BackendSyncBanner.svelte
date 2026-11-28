<script lang="ts">
  import { onMount, onDestroy } from "svelte";
  import { apiEvents } from "../lib/api";

  interface RateDetail { path: string; message: string; retryAfterS: number | null; }
  interface CorruptDetail { path: string; }
  interface ConfigDetail { path: string; message: string; }

  let rate = $state<{ path: string; message: string; seconds: number | null } | null>(null);
  let corrupt = $state<string[]>([]);
  let config = $state<{ path: string; message: string } | null>(null);
  let timer: ReturnType<typeof setInterval> | undefined;

  function stopTimer(): void {
    if (timer) clearInterval(timer);
    timer = undefined;
  }

  function onRate(e: Event): void {
    const d = (e as CustomEvent<RateDetail>).detail;
    stopTimer();
    rate = { path: d.path, message: d.message, seconds: d.retryAfterS };
    if (d.retryAfterS !== null && d.retryAfterS > 0) {
      timer = setInterval(() => {
        if (!rate || rate.seconds === null) { stopTimer(); return; }
        const next = rate.seconds - 1;
        rate = next <= 0 ? null : { ...rate, seconds: next };
        if (next <= 0) stopTimer();
      }, 1000);
    }
  }

  function onCorrupt(e: Event): void {
    const d = (e as CustomEvent<CorruptDetail>).detail;
    corrupt = corrupt.includes(d.path) ? corrupt : [...corrupt, d.path].slice(-5);
  }

  function onConfig(e: Event): void {
    config = (e as CustomEvent<ConfigDetail>).detail;
  }

  onMount(() => {
    apiEvents.addEventListener("harmos-rate-limit", onRate);
    apiEvents.addEventListener("harmos-content-corrupt", onCorrupt);
    apiEvents.addEventListener("harmos-config-error", onConfig);
  });

  onDestroy(() => {
    apiEvents.removeEventListener("harmos-rate-limit", onRate);
    apiEvents.removeEventListener("harmos-content-corrupt", onCorrupt);
    apiEvents.removeEventListener("harmos-config-error", onConfig);
    stopTimer();
  });
</script>

{#if rate || config || corrupt.length > 0}
  <aside class="sync-banner mono" role="status" aria-live="polite">
    {#if rate}
      <div class="sb-row rate">
        <span class="sb-title">RATE LIMITED</span>
        <span class="sb-msg">{rate.message}</span>
        {#if rate.seconds !== null}
          <span class="sb-count">retry in {rate.seconds}s</span>
        {:else}
          <span class="sb-count">retry_after_s not supplied</span>
        {/if}
        <button class="sb-x" type="button" aria-label="Dismiss rate limit" onclick={() => { rate = null; stopTimer(); }}>✕</button>
      </div>
    {/if}
    {#if config}
      <div class="sb-row config">
        <span class="sb-title">GATEWAY CONFIG / SERVER ERROR</span>
        <span class="sb-msg">{config.path} — {config.message}</span>
        <button class="sb-x" type="button" aria-label="Dismiss config error" onclick={() => (config = null)}>✕</button>
      </div>
    {/if}
    {#if corrupt.length > 0}
      <div class="sb-row corrupt">
        <span class="sb-title">CONTENT CORRUPT — FLAGGED</span>
        <span class="sb-msg">{corrupt.join(" · ")}</span>
        <button class="sb-x" type="button" aria-label="Dismiss corrupt content flag" onclick={() => (corrupt = [])}>✕</button>
      </div>
    {/if}
  </aside>
{/if}

<style>
  .sync-banner {
    position: fixed;
    top: 12px;
    left: 50%;
    transform: translateX(-50%);
    z-index: 10001;
    display: grid;
    gap: 8px;
    width: min(720px, calc(100vw - 24px));
    font-size: 9px;
    letter-spacing: 0.12em;
    text-transform: uppercase;
  }
  .sb-row {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 9px 12px;
    border-radius: 10px;
    border: 1px solid var(--line-strong);
    background: var(--bg-card);
    box-shadow: 0 10px 30px rgb(var(--pal-000000) / 0.45);
    opacity: 0;
    transform: translateY(-6px);
    animation: none;
    transition: opacity 0.25s ease, transform 0.25s ease;
  }
  .sb-row { opacity: 1; transform: none; }
  .sb-row.rate { border-color: var(--amber); color: var(--amber); }
  .sb-row.config { border-color: var(--alert); color: var(--alert); }
  .sb-row.corrupt { border-color: var(--alert); color: var(--alert); }
  .sb-title { font-weight: 700; flex: none; }
  .sb-msg { color: var(--ink-dim); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .sb-count { flex: none; color: var(--ink); border: 1px solid currentColor; border-radius: 999px; padding: 2px 7px; }
  .sb-x { flex: none; font: inherit; color: inherit; background: transparent; border: 1px solid currentColor; border-radius: 6px; width: 22px; height: 22px; cursor: pointer; }
  @media (max-width: 560px) { .sb-row { flex-wrap: wrap; } .sb-msg { white-space: normal; } }
  @media (prefers-reduced-motion: reduce) { .sb-row { transition: none; } }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  button:hover:not(:disabled) { filter: brightness(1.09); }
  button:active:not(:disabled) { filter: brightness(.96); }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }
</style>
