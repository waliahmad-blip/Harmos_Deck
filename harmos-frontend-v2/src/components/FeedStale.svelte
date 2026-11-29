<script lang="ts">
  import { onMount, onDestroy } from "svelte";

  let {
    label,
    detail = "Showing the last known sample — not a live reading.",
    onRetry,
  }: { label: string; detail?: string; onRetry?: () => void } = $props();

  let feeds = $derived(label.split(" · ").map((s) => s.trim()).filter(Boolean));
  let secs = $state(0);
  let timer: ReturnType<typeof setInterval> | undefined;

  onMount(() => {
    timer = setInterval(() => { secs += 1; }, 1000);
  });
  onDestroy(() => { if (timer) clearInterval(timer); });

  let clock = $derived(
    String(Math.floor(secs / 60)).padStart(2, "0") + ":" + String(secs % 60).padStart(2, "0")
  );
  let deep = $derived(secs >= 120);
</script>

<div class="fs" class:fs-deep={deep} role="status" aria-live="polite">
  <span class="fs-hatch" aria-hidden="true"></span>

  <span class="fs-beacon" aria-hidden="true">
    <span class="fs-core"></span>
    <span class="fs-halo"></span>
  </span>

  <div class="fs-body">
    <div class="fs-head">
      <span class="fs-eyebrow mono">PROVENANCE</span>
      <span class="fs-title mono">SHOWING LAST KNOWN SAMPLE</span>
      <span class="fs-age mono" class:fs-age-deep={deep} title="Time since the refresh was refused">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true">
          <circle cx="12" cy="12" r="8.5" /><path d="M12 7.6V12l2.9 1.8" />
        </svg>
        {clock}
      </span>
    </div>

    {#if feeds.length}
      <div class="fs-chips">
        {#each feeds as f (f)}
          <span class="fs-chip mono">{f}</span>
        {:else}
          <p class="eg-empty mono">No feed is being watched.</p>
        {/each}
      </div>
    {/if}

    <p class="fs-detail">{detail}</p>
  </div>

  {#if onRetry}
    <button type="button" class="fs-retry mono" onclick={onRetry}>RE-READ</button>
  {/if}
</div>

<style>
  .fs {
    --fs-a: var(--pal-f59e0b);
    --fs-b: var(--pal-ffb000);
    position: relative; display: flex; align-items: flex-start; gap: 11px; flex-wrap: wrap;
    margin: 8px 0; padding: 10px 13px; overflow: hidden;
    border-radius: var(--r-md, 4px);
    border: 1px solid rgb(var(--fs-a) / 0.4);
    border-left: 3px solid rgb(var(--fs-b) / 0.85);
    background:
      radial-gradient(110% 130% at 0% 0%, rgb(var(--fs-a) / 0.13), transparent 60%),
      linear-gradient(90deg, rgb(var(--fs-a) / 0.06), rgb(var(--pal-000000) / 0.12));
    transition: border-color .2s ease, box-shadow .2s ease;
    animation: fs-in .28s cubic-bezier(.2,.7,.2,1) both;
  }
  .fs:hover { border-color: rgb(var(--fs-a) / 0.6); box-shadow: 0 6px 20px rgb(var(--pal-000000) / 0.26); }
  .fs-deep { --fs-a: var(--pal-ef4444); --fs-b: var(--pal-ff4d5e); }

  .fs-hatch { position: absolute; inset: 0; pointer-events: none; opacity: .5;
    background: repeating-linear-gradient(135deg, rgb(var(--fs-b) / 0.05) 0 6px, transparent 6px 13px); }

  .fs-beacon { position: relative; flex: none; width: 18px; height: 18px; margin-top: 2px; display: grid; place-items: center; }
  .fs-core { position: absolute; width: 7px; height: 7px; border-radius: 50%; background: rgb(var(--fs-b));
    box-shadow: 0 0 9px rgb(var(--fs-b) / 0.85); }
  .fs-halo { position: absolute; inset: 0; border-radius: 50%; border: 1px solid rgb(var(--fs-b) / 0.55);
    animation: fs-halo 2.1s ease-out infinite; }

  .fs-body { position: relative; flex: 1 1 220px; min-width: 0; display: flex; flex-direction: column; gap: 5px; }
  .fs-head { display: flex; align-items: center; gap: 9px; flex-wrap: wrap; }
  .fs-eyebrow { font-size: 8px; font-weight: 700; letter-spacing: .22em; color: rgb(var(--fs-b) / 0.75); }
  .fs-title { font-size: 10px; font-weight: 700; letter-spacing: .14em; color: rgb(var(--fs-b)); }
  .fs-age { display: inline-flex; align-items: center; gap: 4px; margin-left: auto;
    font-size: 9px; letter-spacing: .1em; padding: 2px 7px; border-radius: var(--r-full, 999px);
    color: rgb(var(--fs-b)); border: 1px solid rgb(var(--fs-a) / 0.42); background: rgb(var(--fs-a) / 0.1);
    font-variant-numeric: tabular-nums; transition: color .2s ease, border-color .2s ease; }
  .fs-age svg { width: 10px; height: 10px; }
  .fs-age-deep { animation: fs-throb 1.6s ease-in-out infinite; }

  .fs-chips { display: flex; flex-wrap: wrap; gap: 5px; }
  .fs-chip { font-size: 8.5px; font-weight: 700; letter-spacing: .13em; padding: 2px 8px;
    border-radius: var(--r-full, 999px); color: rgb(var(--pal-ffd977) / 0.92);
    border: 1px solid rgb(var(--fs-a) / 0.34); background: rgb(var(--pal-000000) / 0.24);
    animation: fs-chip-in .3s ease both; }

  .fs-detail { position: relative; margin: 0; font-size: 10.5px; line-height: 1.5;
    color: rgb(var(--pal-7aa0d2) / 0.92); }

  .fs-retry { flex: none; align-self: center; padding: 5px 11px; cursor: pointer;
    font-size: 9.5px; letter-spacing: .1em; color: rgb(var(--pal-ffd977));
    background: rgb(var(--fs-a) / 0.18); border: 1px solid rgb(var(--fs-a) / 0.6);
    border-radius: var(--r-sm, 3px); transition: background .15s ease, transform .12s ease; }
  .fs-retry:hover { background: rgb(var(--fs-a) / 0.32); transform: translateY(-1px); }
  .fs-retry:focus-visible { outline: 2px solid rgb(var(--pal-00e5ff)); outline-offset: 2px; }

  @keyframes fs-in { from { opacity: 0; transform: translateY(-5px); } to { opacity: 1; transform: none; } }
  @keyframes fs-halo { 0% { transform: scale(.55); opacity: .9; } 100% { transform: scale(1.25); opacity: 0; } }
  @keyframes fs-chip-in { from { opacity: 0; transform: translateY(3px); } to { opacity: 1; transform: none; } }
  @keyframes fs-throb { 0%,100% { opacity: 1; } 50% { opacity: .55; } }

  @media (max-width: 620px) {
    .fs { padding: 9px 10px; gap: 9px; }
    .fs-title { font-size: 9px; letter-spacing: .1em; }
    .fs-eyebrow { display: none; }
    .fs-detail { font-size: 10px; }
    .fs-age { margin-left: 0; }
  }
  @media (prefers-reduced-motion: reduce) {
    .fs, .fs-chip { animation-duration: .001ms; }
    .fs-halo, .fs-age-deep { animation: none; }
    .fs-retry:hover { transform: none; }
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  .eg-empty { margin: 8px 0; padding: 10px 12px; border-radius: 8px;
    border: 1px dashed var(--line); font-size: 9px; line-height: 1.55;
    color: var(--ink-faint); text-align: center; }
</style>
