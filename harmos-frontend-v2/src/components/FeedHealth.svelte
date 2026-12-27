<script lang="ts">
  import { onMount, onDestroy } from "svelte";
  import {
    subscribeFeeds, resetFeedCounters, feedReport, type FeedRecord,
  } from "../lib/feedHealth";

  type Filter = "ALL" | "FAILING" | "NEVER";
  type Sort = "LABEL" | "STATE" | "OLDEST";
  type Tone = "ok" | "stale" | "down" | "virgin";

  let rows = $state<FeedRecord[]>([]);
  let open = $state(false);
  let filter = $state<Filter>("ALL");
  let sort = $state<Sort>("STATE");
  let compact = $state(false);
  let frozen = $state(false);
  let staleAfter = $state(20);
  let now = $state(Date.now());
  let flash = $state("");
  let unsub: (() => void) | undefined;
  let ticker: ReturnType<typeof setInterval> | undefined;
  let flashTimer: ReturnType<typeof setTimeout> | undefined;
  let panelEl = $state<HTMLDivElement | null>(null);

  function toneOf(r: FeedRecord): Tone {
    if (!r.everServed) return "virgin";
    if (!r.ok) return "down";
    if (now - r.lastServedAt > staleAfter * 1000) return "stale";
    return "ok";
  }

  const TONE_LABEL: Record<Tone, string> = {
    ok: "SERVING", stale: "STALE", down: "UNREACHABLE", virgin: "NEVER SERVED",
  };

  const counted = $derived(() => {
    const c = { ok: 0, stale: 0, down: 0, virgin: 0 };
    for (const r of rows) c[toneOf(r)]++;
    return c;
  });

  const tally = $derived(counted());

  const worst = $derived<Tone>(
    tally.down > 0 ? "down" : tally.stale > 0 ? "stale" : tally.virgin > 0 ? "virgin" : "ok",
  );

  const visible = $derived(() => {
    let out = rows;
    if (filter === "FAILING") out = out.filter((r) => toneOf(r) === "down" || toneOf(r) === "stale");
    if (filter === "NEVER") out = out.filter((r) => !r.everServed);
    const rank: Record<Tone, number> = { down: 0, stale: 1, virgin: 2, ok: 3 };
    if (sort === "LABEL") out = [...out].sort((a, b) => a.label.localeCompare(b.label));
    if (sort === "STATE") out = [...out].sort((a, b) => rank[toneOf(a)] - rank[toneOf(b)] || a.label.localeCompare(b.label));
    if (sort === "OLDEST") out = [...out].sort((a, b) => (a.lastServedAt || 0) - (b.lastServedAt || 0));
    return out;
  });

  const shown = $derived(visible());

  function age(ms: number): string {
    if (ms === 0) return "never";
    const s = Math.max(0, Math.round((now - ms) / 1000));
    if (s < 60) return `${s}s ago`;
    const m = Math.floor(s / 60);
    if (m < 60) return `${m}m ${s % 60}s ago`;
    return `${Math.floor(m / 60)}h ${m % 60}m ago`;
  }

  function clock(ms: number): string {
    return ms === 0 ? "-" : new Date(ms).toLocaleTimeString();
  }

  function say(msg: string): void {
    flash = msg;
    if (flashTimer) clearTimeout(flashTimer);
    flashTimer = setTimeout(() => (flash = ""), 2400);
  }

  async function copyReport(): Promise<void> {
    const text = feedReport();
    try {
      await navigator.clipboard.writeText(text);
      say("Report copied to clipboard.");
    } catch {
      say("Clipboard unavailable: use export instead.");
    }
  }

  function exportReport(): void {
    const payload = JSON.stringify({ generated_at: new Date().toISOString(), stale_after_s: staleAfter, feeds: rows }, null, 2);
    const url = URL.createObjectURL(new Blob([payload], { type: "application/json" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = `harmos-feed-health-${Date.now()}.json`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    say("Report exported.");
  }

  function resetCounters(): void {
    resetFeedCounters();
    say("Success and failure counters cleared.");
  }

  function scrimClose(node: HTMLElement) {
    const onDown = (e: PointerEvent) => {
      if (e.target === node) open = false;
    };
    node.addEventListener("click", onDown);
    return { destroy() { node.removeEventListener("click", onDown); } };
  }

  function onKey(e: KeyboardEvent): void {
    if (e.key === "Escape" && open) open = false;
  }

  $effect(() => {
    if (open && panelEl) queueMicrotask(() => panelEl?.focus());
  });

  onMount(() => {
    unsub = subscribeFeeds((r) => (rows = r));
    ticker = setInterval(() => { if (!frozen) now = Date.now(); }, 1000);
    window.addEventListener("keydown", onKey);
  });

  onDestroy(() => {
    if (unsub) unsub();
    if (ticker) clearInterval(ticker);
    if (flashTimer) clearTimeout(flashTimer);
    window.removeEventListener("keydown", onKey);
  });
</script>

<button
  type="button"
  class="fh-chip fh-{worst}"
  class:hidden={open}
  onclick={() => (open = true)}
  aria-label="Open feed health"
>
  <span class="fh-chip-dot" aria-hidden="true"></span>
  <span class="fh-chip-txt">FEEDS</span>
  <span class="fh-chip-n">{rows.length}</span>
  {#if tally.down > 0}<span class="fh-chip-bad">{tally.down} DOWN</span>{/if}
  {#if tally.down === 0 && tally.stale > 0}<span class="fh-chip-warn">{tally.stale} STALE</span>{/if}
</button>

{#if open}
  <div class="fh-scrim" role="presentation" use:scrimClose>
    <div class="fh-panel" role="dialog" aria-modal="true" aria-label="Feed health" tabindex="-1" bind:this={panelEl}>
      <span class="fh-tick fh-tl" aria-hidden="true"></span>
      <span class="fh-tick fh-tr" aria-hidden="true"></span>
      <span class="fh-tick fh-bl" aria-hidden="true"></span>
      <span class="fh-tick fh-br" aria-hidden="true"></span>

      <header class="fh-head">
        <div class="fh-head-l">
          <span class="fh-eyebrow"><span class="fh-pulse" aria-hidden="true"></span>HARMOS · LIVE STREAM INTEGRITY</span>
          <h2 class="fh-title">Feed Health</h2>
        </div>
        <button type="button" class="fh-x" onclick={() => (open = false)} aria-label="Close feed health"><span aria-hidden="true">&#10005;</span></button>
      </header>

      <div class="fh-tally">
        <div class="fh-tcell fh-ok"><b>{tally.ok}</b><span>SERVING</span></div>
        <div class="fh-tcell fh-stale"><b>{tally.stale}</b><span>STALE</span></div>
        <div class="fh-tcell fh-down"><b>{tally.down}</b><span>UNREACHABLE</span></div>
        <div class="fh-tcell fh-virgin"><b>{tally.virgin}</b><span>NEVER SERVED</span></div>
      </div>

      <div class="fh-controls">
        <div class="fh-ctl">
          <label class="fh-lab" for="fh-filter">FILTER</label>
          <div class="fh-selwrap">
            <select id="fh-filter" class="fh-sel" bind:value={filter}>
              <option value="ALL">All feeds</option>
              <option value="FAILING">Failing or stale</option>
              <option value="NEVER">Never served</option>
            </select>
            <span class="fh-caret" aria-hidden="true"></span>
          </div>
        </div>
        <div class="fh-ctl">
          <label class="fh-lab" for="fh-sort">SORT</label>
          <div class="fh-selwrap">
            <select id="fh-sort" class="fh-sel" bind:value={sort}>
              <option value="STATE">Worst first</option>
              <option value="LABEL">Name</option>
              <option value="OLDEST">Oldest served</option>
            </select>
            <span class="fh-caret" aria-hidden="true"></span>
          </div>
        </div>
        <div class="fh-ctl fh-wide">
          <label class="fh-lab" for="fh-stale">STALE AFTER <b>{staleAfter}s</b></label>
          <input id="fh-stale" class="fh-range" type="range" min="5" max="180" step="5" bind:value={staleAfter} />
        </div>
        <div class="fh-ctl fh-toggles">
          <button type="button" class="fh-tog" class:on={compact} onclick={() => (compact = !compact)} aria-pressed={compact}>COMPACT</button>
          <button type="button" class="fh-tog" class:on={frozen} onclick={() => (frozen = !frozen)} aria-pressed={frozen}>{frozen ? "FROZEN" : "LIVE AGE"}</button>
        </div>
        <div class="fh-acts">
          <button type="button" class="fh-act" onclick={copyReport}>COPY</button>
          <button type="button" class="fh-act" onclick={exportReport}>EXPORT</button>
          <button type="button" class="fh-act fh-danger" onclick={resetCounters}>RESET COUNTS</button>
        </div>
      </div>

      {#if flash}<div class="fh-flash" role="status">{flash}</div>{/if}

      <div class="fh-list" class:compact>
        {#each shown as r (r.key)}
          {@const tn = toneOf(r)}
          <article class="fh-row fh-{tn}">
            <span class="fh-row-dot" aria-hidden="true"></span>
            <div class="fh-row-main">
              <span class="fh-row-name">{r.label}</span>
              <span class="fh-row-sub">last served {clock(r.lastServedAt)} · {age(r.lastServedAt)}</span>
            </div>
            <div class="fh-row-meta">
              <span class="fh-row-count fh-good">{r.successes}</span>
              <span class="fh-row-sep" aria-hidden="true">/</span>
              <span class="fh-row-count fh-bad">{r.failures}</span>
            </div>
            <span class="fh-row-pill">{TONE_LABEL[tn]}</span>
          </article>
        {:else}
          <div class="fh-empty">
            <span class="fh-empty-k">NO FEEDS MATCH</span>
            <p class="fh-empty-b">
              {rows.length === 0
                ? "No stream has reported yet. Feeds appear here the moment a module polls its endpoint."
                : "Every feed clears the current filter. Widen it to see the rest."}
            </p>
          </div>
        {/each}
      </div>

      <footer class="fh-foot">
        <span>A feed is STALE when its last successful response is older than {staleAfter}s, even if the last attempt succeeded.</span>
      </footer>
    </div>
  </div>
{/if}

<style>
  .fh-chip {
    position: fixed; left: 20px; bottom: 20px; z-index: 58;
    display: inline-flex; align-items: center; gap: 8px;
    padding: 9px 14px; border-radius: 999px; cursor: pointer;
    font-family: 'JetBrains Mono', ui-monospace, monospace; font-size: 9px; letter-spacing: .16em;
    color: rgba(226,238,250,.92);
    background: linear-gradient(140deg, rgba(10,16,26,.96), rgba(4,8,14,.98));
    border: 1px solid rgba(0,229,255,.4);
    box-shadow: 0 10px 28px rgba(0,0,0,.55), inset 0 1px 0 rgba(0,229,255,.14);
    transition: transform .2s cubic-bezier(.2,.7,.2,1), box-shadow .2s ease, border-color .2s ease, opacity .2s ease;
  }
  .fh-chip:hover { transform: translateY(-2px); border-color: rgba(0,229,255,.75); box-shadow: 0 16px 38px rgba(0,0,0,.65), 0 0 20px rgba(0,229,255,.18); }
  .fh-chip:active { transform: translateY(0); }
  .fh-chip:focus-visible { outline: none; box-shadow: 0 0 0 3px rgba(0,229,255,.3), 0 10px 28px rgba(0,0,0,.55); }
  .fh-chip.hidden { opacity: 0; pointer-events: none; transform: translateY(8px); }
  .fh-chip-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--ok-emerald); box-shadow: 0 0 9px rgba(52,211,153,.95); animation: fh-breathe 2.3s ease-in-out infinite; }
  .fh-chip-n { padding: 1px 7px; border-radius: 999px; font-size: 9px; background: rgba(0,229,255,.14); border: 1px solid rgba(0,229,255,.3); color: var(--acc-soft); font-variant-numeric: tabular-nums; }
  .fh-chip-bad { color: var(--bad-pale); font-size: 8px; letter-spacing: .12em; }
  .fh-chip-warn { color: var(--warn-soft); font-size: 8px; letter-spacing: .12em; }
  .fh-chip.fh-down { border-color: rgba(248,113,113,.6); }
  .fh-chip.fh-down .fh-chip-dot { background: var(--bad-soft); box-shadow: 0 0 9px rgba(248,113,113,.95); }
  .fh-chip.fh-stale { border-color: rgba(251,191,36,.6); }
  .fh-chip.fh-stale .fh-chip-dot { background: var(--warn-hi); box-shadow: 0 0 9px rgba(251,191,36,.95); }
  .fh-chip.fh-virgin .fh-chip-dot { background: var(--violet-mid); box-shadow: 0 0 9px rgba(167,139,250,.9); }

  .fh-scrim {
    position: fixed; inset: 0; z-index: 92; display: grid; place-items: center; padding: 24px;
    background: radial-gradient(120% 90% at 30% 0%, rgba(4,22,34,.76) 0%, rgba(2,5,9,.92) 60%, rgba(1,2,4,.97) 100%);
    backdrop-filter: blur(7px); animation: fh-fade .22s ease both; overflow-y: auto;
    scrollbar-width: thin; scrollbar-color: rgba(0,229,255,.45) rgba(6,11,18,.7);
  }
  .fh-scrim::-webkit-scrollbar { width: 10px; }
  .fh-scrim::-webkit-scrollbar-track { background: rgba(6,11,18,.7); }
  .fh-scrim::-webkit-scrollbar-thumb { background: rgba(0,229,255,.4); border-radius: 6px; border: 2px solid rgba(6,11,18,.7); }
  .fh-scrim::-webkit-scrollbar-thumb:hover { background: rgba(0,229,255,.7); }

  .fh-panel {
    position: relative; width: min(660px, 100%); max-height: calc(100vh - 48px); display: flex; flex-direction: column;
    border-radius: 14px; border: 1px solid rgba(0,229,255,.26); border-left: 2px solid rgba(0,229,255,.72);
    background: linear-gradient(166deg, rgba(7,16,24,.99) 0%, rgba(5,9,15,.99) 50%, rgba(3,6,10,.99) 100%);
    box-shadow: 0 32px 96px rgba(0,0,0,.75), inset 0 1px 0 rgba(0,229,255,.1);
    animation: fh-rise .3s cubic-bezier(.2,.7,.2,1) both; overflow: hidden;
  }
  .fh-panel:focus, .fh-panel:focus-visible { outline: none; }
  .fh-tick { position: absolute; width: 11px; height: 11px; border: 1px solid rgba(0,229,255,.5); pointer-events: none; }
  .fh-tl { top: 8px; left: 8px; border-right: 0; border-bottom: 0; }
  .fh-tr { top: 8px; right: 8px; border-left: 0; border-bottom: 0; }
  .fh-bl { bottom: 8px; left: 8px; border-right: 0; border-top: 0; }
  .fh-br { bottom: 8px; right: 8px; border-left: 0; border-top: 0; }

  .fh-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; padding: 18px 20px 12px; }
  .fh-head-l { display: flex; flex-direction: column; gap: 5px; }
  .fh-eyebrow { display: inline-flex; align-items: center; gap: 8px; font-family: 'JetBrains Mono', monospace; font-size: 7.5px; letter-spacing: .2em; color: rgba(103,232,249,.85); }
  .fh-pulse { width: 5px; height: 5px; border-radius: 50%; background: var(--harmos); box-shadow: 0 0 8px rgba(0,229,255,.95); animation: fh-breathe 2s ease-in-out infinite; }
  .fh-title { margin: 0; font-size: 20px; font-weight: 600; letter-spacing: -.01em; color: var(--sc-azure-97-5); }
  .fh-x { width: 26px; height: 26px; flex: none; display: grid; place-items: center; border-radius: 6px; cursor: pointer; font-size: 11px; color: rgba(200,222,248,.6); background: none; border: 1px solid rgba(122,160,210,.22); transition: color .16s ease, border-color .16s ease, background .16s ease, transform .12s ease; }
  .fh-x:hover { color: var(--bad-pale); border-color: rgba(248,113,113,.5); background: rgba(248,113,113,.08); }
  .fh-x:active { transform: translateY(1px); }
  .fh-x:focus-visible { outline: none; box-shadow: 0 0 0 2px rgba(0,229,255,.35); }

  .fh-tally { display: grid; grid-template-columns: repeat(4, 1fr); gap: 7px; padding: 0 20px 12px; }
  .fh-tcell { display: flex; flex-direction: column; align-items: center; gap: 2px; padding: 9px 4px; border-radius: 8px; border: 1px solid rgba(122,160,210,.16); background: rgba(6,11,18,.6); transition: transform .18s ease, border-color .18s ease; }
  .fh-tcell:hover { transform: translateY(-1px); }
  .fh-tcell b { font-family: 'JetBrains Mono', monospace; font-size: 17px; font-variant-numeric: tabular-nums; line-height: 1; }
  .fh-tcell span { font-family: 'JetBrains Mono', monospace; font-size: 6px; letter-spacing: .13em; color: rgba(122,160,210,.66); text-align: center; }
  .fh-tcell.fh-ok { border-color: rgba(52,211,153,.34); } .fh-tcell.fh-ok b { color: var(--ok-mint); }
  .fh-tcell.fh-stale { border-color: rgba(251,191,36,.34); } .fh-tcell.fh-stale b { color: var(--warn-soft); }
  .fh-tcell.fh-down { border-color: rgba(248,113,113,.36); } .fh-tcell.fh-down b { color: var(--bad-pale); }
  .fh-tcell.fh-virgin { border-color: rgba(167,139,250,.34); } .fh-tcell.fh-virgin b { color: var(--sc-violet-85-2); }

  .fh-controls { display: grid; grid-template-columns: 1fr 1fr; gap: 10px 12px; padding: 12px 20px; margin: 0 20px; border-radius: 10px; border: 1px solid rgba(0,229,255,.2); border-left: 2px solid rgba(0,229,255,.55); background: linear-gradient(152deg, rgba(0,229,255,.06), rgba(6,11,18,.7)); }
  .fh-ctl { display: flex; flex-direction: column; gap: 5px; min-width: 0; }
  .fh-wide { grid-column: 1 / -1; }
  .fh-lab { display: flex; align-items: center; justify-content: space-between; gap: 8px; font-family: 'JetBrains Mono', monospace; font-size: 7px; letter-spacing: .17em; color: rgba(122,160,210,.72); }
  .fh-lab b { color: var(--acc-soft); font-size: 10px; letter-spacing: .03em; font-variant-numeric: tabular-nums; }
  .fh-selwrap { position: relative; }
  .fh-sel { width: 100%; appearance: none; padding: 9px 30px 9px 11px; border-radius: 7px; cursor: pointer; font-family: inherit; font-size: 11.5px; color: var(--sc-azure-94); background: rgba(3,6,10,.88); border: 1px solid rgba(122,160,210,.24); transition: border-color .18s ease, box-shadow .18s ease; }
  .fh-sel:hover { border-color: rgba(0,229,255,.45); }
  .fh-sel:focus-visible { outline: none; border-color: var(--harmos); box-shadow: 0 0 0 2px rgba(0,229,255,.22); }
  .fh-caret { position: absolute; right: 12px; top: 50%; transform: translateY(-30%); width: 0; height: 0; border-left: 4px solid transparent; border-right: 4px solid transparent; border-top: 5px solid rgba(0,229,255,.75); pointer-events: none; }
  .fh-range { -webkit-appearance: none; appearance: none; width: 100%; height: 4px; border-radius: 3px; background: linear-gradient(90deg, var(--ok-emerald) 0%, var(--warn-hi) 55%, var(--bad-soft) 100%); cursor: pointer; }
  .fh-range::-webkit-slider-thumb { -webkit-appearance: none; width: 14px; height: 14px; border-radius: 50%; background: var(--harmos); border: 2px solid rgba(2,8,14,.9); box-shadow: 0 0 9px rgba(0,229,255,.8); cursor: grab; transition: transform .14s ease, box-shadow .14s ease; }
  .fh-range::-webkit-slider-thumb:hover { transform: scale(1.18); box-shadow: 0 0 15px rgba(0,229,255,1); }
  .fh-range::-moz-range-thumb { width: 12px; height: 12px; border-radius: 50%; background: var(--harmos); border: 2px solid rgba(2,8,14,.9); cursor: grab; }
  .fh-range:focus-visible { outline: none; box-shadow: 0 0 0 3px rgba(0,229,255,.28); }
  .fh-toggles { flex-direction: row; gap: 7px; align-items: flex-end; }
  .fh-tog { flex: 1; padding: 9px 8px; border-radius: 7px; cursor: pointer; font-family: 'JetBrains Mono', monospace; font-size: 7.5px; letter-spacing: .13em; color: rgba(168,200,240,.8); background: rgba(3,6,10,.7); border: 1px solid rgba(122,160,210,.24); transition: color .16s ease, border-color .16s ease, background .16s ease, transform .12s ease; }
  .fh-tog:hover { color: var(--acc-soft); border-color: rgba(0,229,255,.5); }
  .fh-tog:active { transform: translateY(1px); }
  .fh-tog:focus-visible { outline: none; box-shadow: 0 0 0 2px rgba(0,229,255,.32); }
  .fh-tog.on { color: var(--sc-azure-6); background: linear-gradient(135deg, var(--acc-soft), var(--harmos)); border-color: rgba(103,232,249,.8); font-weight: 600; }
  .fh-acts { grid-column: 1 / -1; display: flex; gap: 7px; }
  .fh-act { flex: 1; padding: 9px 8px; border-radius: 7px; cursor: pointer; font-family: 'JetBrains Mono', monospace; font-size: 7.5px; letter-spacing: .14em; color: rgba(226,238,250,.9); background: rgba(0,229,255,.1); border: 1px solid rgba(0,229,255,.34); transition: background .16s ease, border-color .16s ease, transform .12s ease, color .16s ease; }
  .fh-act:hover { background: rgba(0,229,255,.2); border-color: rgba(0,229,255,.65); color: var(--sc-azure-94-2); }
  .fh-act:active { transform: translateY(1px); }
  .fh-act:focus-visible { outline: none; box-shadow: 0 0 0 2px rgba(0,229,255,.35); }
  .fh-danger { background: rgba(248,113,113,.1); border-color: rgba(248,113,113,.36); color: rgba(252,165,165,.92); }
  .fh-danger:hover { background: rgba(248,113,113,.2); border-color: rgba(248,113,113,.7); color: var(--sc-tone-89-2); }

  .fh-flash { margin: 10px 20px 0; padding: 8px 11px; border-radius: 7px; border-left: 2px solid var(--ok-emerald); background: rgba(52,211,153,.09); font-family: 'JetBrains Mono', monospace; font-size: 9px; letter-spacing: .06em; color: rgba(167,243,208,.95); animation: fh-slide .2s ease both; }

  .fh-list { flex: 1; min-height: 90px; overflow-y: auto; display: flex; flex-direction: column; gap: 6px; padding: 12px 20px 4px; scrollbar-width: thin; scrollbar-color: rgba(0,229,255,.42) transparent; }
  .fh-list::-webkit-scrollbar { width: 9px; }
  .fh-list::-webkit-scrollbar-track { background: rgba(6,11,18,.5); border-radius: 5px; }
  .fh-list::-webkit-scrollbar-thumb { background: rgba(0,229,255,.36); border-radius: 5px; }
  .fh-list::-webkit-scrollbar-thumb:hover { background: rgba(0,229,255,.66); }
  .fh-row { display: flex; align-items: center; gap: 11px; padding: 10px 12px; border-radius: 8px; border: 1px solid rgba(122,160,210,.16); border-left-width: 2px; background: rgba(6,11,18,.58); transition: transform .16s ease, border-color .16s ease, background .16s ease; animation: fh-slide .2s ease both; }
  .fh-row:hover { transform: translateX(3px); background: rgba(0,229,255,.06); }
  .fh-list.compact .fh-row { padding: 6px 10px; gap: 9px; }
  .fh-list.compact .fh-row-sub { display: none; }
  .fh-row-dot { width: 7px; height: 7px; flex: none; border-radius: 50%; }
  .fh-row-main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
  .fh-row-name { font-family: 'JetBrains Mono', monospace; font-size: 10px; letter-spacing: .1em; color: rgba(232,240,250,.95); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .fh-row-sub { font-size: 9px; color: rgba(122,160,210,.68); font-variant-numeric: tabular-nums; }
  .fh-row-meta { display: inline-flex; align-items: center; gap: 4px; flex: none; font-family: 'JetBrains Mono', monospace; font-size: 10px; font-variant-numeric: tabular-nums; }
  .fh-row-count.fh-good { color: var(--ok-mint); }
  .fh-row-count.fh-bad { color: var(--bad-pale); }
  .fh-row-sep { color: rgba(122,160,210,.4); }
  .fh-row-pill { flex: none; padding: 3px 9px; border-radius: 999px; font-family: 'JetBrains Mono', monospace; font-size: 6.5px; letter-spacing: .13em; border: 1px solid; }
  .fh-row.fh-ok { border-left-color: var(--ok-emerald); }
  .fh-row.fh-ok .fh-row-dot { background: var(--ok-emerald); box-shadow: 0 0 8px rgba(52,211,153,.85); }
  .fh-row.fh-ok .fh-row-pill { color: var(--ok-mint); border-color: rgba(52,211,153,.5); background: rgba(52,211,153,.1); }
  .fh-row.fh-stale { border-left-color: var(--warn-hi); }
  .fh-row.fh-stale .fh-row-dot { background: var(--warn-hi); box-shadow: 0 0 8px rgba(251,191,36,.85); }
  .fh-row.fh-stale .fh-row-pill { color: var(--warn-soft); border-color: rgba(251,191,36,.5); background: rgba(251,191,36,.1); }
  .fh-row.fh-down { border-left-color: var(--bad-soft); }
  .fh-row.fh-down .fh-row-dot { background: var(--bad-soft); box-shadow: 0 0 8px rgba(248,113,113,.9); animation: fh-breathe 1.5s ease-in-out infinite; }
  .fh-row.fh-down .fh-row-pill { color: var(--bad-pale); border-color: rgba(248,113,113,.55); background: rgba(248,113,113,.12); }
  .fh-row.fh-virgin { border-left-color: var(--violet-mid); }
  .fh-row.fh-virgin .fh-row-dot { background: var(--violet-mid); box-shadow: 0 0 8px rgba(167,139,250,.85); }
  .fh-row.fh-virgin .fh-row-pill { color: var(--sc-violet-85-2); border-color: rgba(167,139,250,.5); background: rgba(167,139,250,.1); }

  .fh-empty { padding: 22px 14px; text-align: center; border-radius: 9px; border: 1px dashed rgba(0,229,255,.28); background: rgba(0,229,255,.04); }
  .fh-empty-k { display: block; font-family: 'JetBrains Mono', monospace; font-size: 8px; letter-spacing: .2em; color: rgba(103,232,249,.85); margin-bottom: 6px; }
  .fh-empty-b { margin: 0 auto; max-width: 380px; font-size: 10.5px; line-height: 1.65; color: rgba(168,200,240,.72); }

  .fh-foot { padding: 10px 20px 16px; font-size: 8.5px; line-height: 1.6; color: rgba(122,160,210,.6); border-top: 1px solid rgba(122,160,210,.12); margin-top: 8px; }

  @keyframes fh-breathe { 0%,100% { opacity: .45; } 50% { opacity: 1; } }
  @keyframes fh-fade { from { opacity: 0; } to { opacity: 1; } }
  @keyframes fh-rise { from { opacity: 0; transform: translateY(14px) scale(.985); } to { opacity: 1; transform: none; } }
  @keyframes fh-slide { from { opacity: 0; transform: translateY(5px); } to { opacity: 1; transform: none; } }

  @media (max-width: 640px) {
    .fh-chip { left: 12px; bottom: 12px; padding: 8px 11px; font-size: 8px; }
    .fh-scrim { padding: 12px; }
    .fh-panel { max-height: calc(100vh - 24px); }
    .fh-head, .fh-tally, .fh-list, .fh-foot { padding-left: 14px; padding-right: 14px; }
    .fh-controls { margin: 0 14px; padding: 10px 12px; grid-template-columns: 1fr; }
    .fh-flash { margin-left: 14px; margin-right: 14px; }
    .fh-title { font-size: 17px; }
    .fh-tally { grid-template-columns: repeat(2, 1fr); }
    .fh-row-meta { display: none; }
  }

  @media (prefers-reduced-motion: reduce) {
    .fh-chip-dot, .fh-pulse, .fh-row.fh-down .fh-row-dot { animation: none; opacity: .95; }
    .fh-scrim, .fh-panel, .fh-row, .fh-flash { animation: none; }
    .fh-chip, .fh-row, .fh-tcell, .fh-tog, .fh-act, .fh-x, .fh-sel, .fh-range::-webkit-slider-thumb { transition: none; }
    .fh-chip:hover, .fh-row:hover, .fh-tcell:hover, .fh-tog:active, .fh-act:active, .fh-x:active, .fh-range::-webkit-slider-thumb:hover { transform: none; }
  }

  /* Clear the notary mobile mini bar (.sl-mini, fixed bottom 10px, <=900px). */
  @media (max-width: 900px) { .fh-chip { bottom: 62px; } }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  input:focus-visible, select:focus-visible { outline: 2px solid var(--acc, #00e5ff); outline-offset: 1px; }
</style>