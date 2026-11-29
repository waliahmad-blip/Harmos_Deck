<script lang="ts">
  // A signed quote. Every animation here carries information: the ring is the
  // quote's remaining life, the flash is the direction of the last move, the
  // ladder is the spread, the glyph is the signature's identity. Nothing moves
  // merely to be seen, and nothing moves at all under reduced motion.
  import { loadFxQuote, isReallySigned, FX_PAIRS, type FxQuote } from "../lib/fx";
  import type { Prov } from "../lib/provenance";

  let pair = $state<string>("EURUSD");
  let quote = $state<Prov<FxQuote> | null>(null);
  let busy = $state(false);
  let copied = $state(false);
  let announce = $state("");
  let now = $state(Date.now());
  let dir = $state<"up" | "down" | null>(null);
  let prevMid: number | null = null;
  let flashTimer: ReturnType<typeof setTimeout> | null = null;
  let copyTimer: ReturnType<typeof setTimeout> | null = null;

  const q = $derived(quote?.value ?? null);
  const signed = $derived(isReallySigned(q));
  const spread = $derived(q ? Math.abs(q.ask - q.bid) : 0);

  // Remaining life of the quote. An unparseable timestamp yields no ring rather
  // than a fabricated countdown.
  const expiry = $derived.by(() => {
    if (!q) return null;
    const t = Date.parse(q.quoted_at);
    return Number.isFinite(t) ? t + q.ttl_seconds * 1000 : null;
  });
  const remain = $derived(expiry === null ? null : Math.max(0, expiry - now));
  const frac = $derived(remain === null || !q ? 1 : Math.min(1, remain / (q.ttl_seconds * 1000)));
  const stale = $derived(remain !== null && remain <= 0);
  const ringLen = 2 * Math.PI * 9;

  // Where the mid sits inside the spread, as geometry.
  const midPos = $derived(q && spread > 0 ? Math.min(1, Math.max(0, (q.mid - q.bid) / spread)) : 0.5);

  // A deterministic glyph from the signature's leading bytes. Two different
  // signatures look different; it is an identity aid, not a verification.
  const glyph = $derived.by(() => {
    const s = String(q?.pqc_signature ?? "").replace(/[^0-9a-f]/gi, "");
    if (s.length < 8) return [] as boolean[];
    const out: boolean[] = [];
    for (let i = 0; i < 25; i++) {
      const nib = parseInt(s[i % s.length] ?? "0", 16);
      out.push(((nib >> (i % 4)) & 1) === 1);
    }
    return out;
  });

  async function fetchQuote(p: string): Promise<void> {
    busy = true; copied = false;
    const next = await loadFxQuote(p);
    const m = next.value?.mid ?? null;
    if (m !== null && prevMid !== null && m !== prevMid) {
      dir = m > prevMid ? "up" : "down";
      if (flashTimer) clearTimeout(flashTimer);
      flashTimer = setTimeout(() => { dir = null; }, 900);
    }
    prevMid = m;
    quote = next;
    busy = false;
    announce = next.source === "live"
      ? `${p} loaded, ${isReallySigned(next.value) ? "signed" : "unsigned"}.`
      : `${p}: ${next.reason ?? "no live quote"}.`;
  }

  async function copySig(): Promise<void> {
    if (!q?.pqc_signature) return;
    try {
      await navigator.clipboard.writeText(q.pqc_signature);
      copied = true; announce = "Full signature copied.";
      if (copyTimer) clearTimeout(copyTimer);
      copyTimer = setTimeout(() => { copied = false; }, 1800);
    } catch {
      announce = "Copy was blocked by the browser; select the signature text instead.";
    }
  }

  $effect(() => { void fetchQuote(pair); });

  // One second heartbeat, paused when the tab is hidden, always cleared.
  $effect(() => {
    const id = setInterval(() => { if (!document.hidden) now = Date.now(); }, 1000);
    return () => clearInterval(id);
  });
  $effect(() => () => {
    if (flashTimer) clearTimeout(flashTimer);
    if (copyTimer) clearTimeout(copyTimer);
  });
</script>

<section class="fx" aria-label="Signed foreign exchange quote">
  <header class="fx-head">
    <h3 class="fx-title">FX · ATTESTED</h3>
    {#if q}
      <span class="fx-badge" class:ok={signed} class:warn={!signed}>
        {signed ? "SIGNED" : "UNSIGNED"}
      </span>
    {/if}
    {#if quote && quote.source !== "live"}<span class="fx-src">{quote.source}</span>{/if}
    <span class="fx-spacer"></span>
    {#if remain !== null}
      <span class="fx-life" class:low={frac < 0.2 && !stale} class:stale>
        <svg viewBox="0 0 22 22" class="fx-ring" aria-hidden="true">
          <circle cx="11" cy="11" r="9" class="fx-ring-bg" />
          <circle cx="11" cy="11" r="9" class="fx-ring-fg"
            stroke-dasharray={ringLen} stroke-dashoffset={ringLen * (1 - frac)} />
        </svg>
        <span class="mono">{stale ? "STALE" : `${Math.ceil(remain / 1000)}s`}</span>
      </span>
    {/if}
  </header>

  <div class="fx-pairs" role="group" aria-label="Currency pair">
    {#each FX_PAIRS as p (p)}
      <button type="button" class="fx-pair" class:on={pair === p} onclick={() => { pair = p; }}
        aria-pressed={pair === p} disabled={busy}>{p}</button>
    {/each}
  </div>

  {#if busy && !q}
    <div class="fx-grid" aria-hidden="true">
      {#each Array(6) as _, i (i)}
        <div class="fx-cell"><span class="fx-sk sk-k" style="--d:{i * 60}ms"></span>
          <span class="fx-sk sk-v" style="--d:{i * 60 + 90}ms"></span></div>
      {/each}
    </div>
  {:else if quote && quote.source !== "live"}
    <p class="fx-note">{quote.reason ?? "No live quote."}</p>
  {:else if q}
    <div class="fx-grid" class:tick={dir !== null} data-dir={dir}>
      <div class="fx-cell"><span class="fx-k">PAIR</span><span class="fx-v mono">{q.pair}</span></div>
      <div class="fx-cell hero">
        <span class="fx-k">MID</span>
        <span class="fx-v mono big" class:up={dir === "up"} class:down={dir === "down"}>
          {q.mid.toFixed(5)}
          {#if dir}<i class="fx-arrow" aria-hidden="true">{dir === "up" ? "▲" : "▼"}</i>{/if}
        </span>
      </div>
      <div class="fx-cell"><span class="fx-k">BID</span><span class="fx-v mono">{q.bid.toFixed(5)}</span></div>
      <div class="fx-cell"><span class="fx-k">ASK</span><span class="fx-v mono">{q.ask.toFixed(5)}</span></div>
      <div class="fx-cell"><span class="fx-k">SPREAD</span><span class="fx-v mono">{spread.toFixed(5)}</span></div>
      <div class="fx-cell"><span class="fx-k">TTL</span><span class="fx-v mono">{q.ttl_seconds}s</span></div>
    </div>

    <div class="fx-ladder" role="img"
      aria-label={`Bid ${q.bid.toFixed(5)}, ask ${q.ask.toFixed(5)}, mid sits at ${Math.round(midPos * 100)} percent of the spread`}>
      <span class="fx-rail"></span>
      <span class="fx-mark" style="left:{midPos * 100}%"></span>
      <span class="fx-end left mono">{q.bid.toFixed(5)}</span>
      <span class="fx-end right mono">{q.ask.toFixed(5)}</span>
    </div>

    <p class="fx-claim">
      {#if signed}
        ML-DSA-87 signature present ({q.pqc_signature.length.toLocaleString()} hex chars). Presence is
        checked here; cryptographic verification against the issuer key is not performed in this panel.
      {:else}
        No usable signature accompanies this quote. The rate is readable but <strong>not attested</strong>.
      {/if}
    </p>

    {#if q.pqc_signature}
      <div class="fx-sig" class:sealed={copied}>
        {#if glyph.length}
          <span class="fx-glyph" aria-hidden="true">
            {#each glyph as on, i (i)}<i class:on style="--i:{i}"></i>{/each}
          </span>
        {/if}
        <code class="fx-sig-text mono">{q.pqc_signature.slice(0, 48)}…</code>
        <button type="button" class="fx-copy" class:done={copied} onclick={copySig}
          aria-label="Copy the full signature">
          {copied ? "✓ COPIED" : "COPY"}
        </button>
      </div>
    {/if}
  {/if}
  <p class="sr-only" role="status" aria-live="polite">{announce}</p>
</section>

<style>
  .fx { border: 1px solid var(--line); border-radius: 12px; padding: 13px 15px;
    background: radial-gradient(130% 100% at 0% 0%, color-mix(in oklch, var(--acc, #00e5ff) 6%, transparent), transparent 62%),
      color-mix(in oklch, var(--ink) 3%, transparent); }
  .fx-head { display: flex; align-items: center; gap: 9px; margin-bottom: 11px; flex-wrap: wrap; }
  .fx-spacer { flex: 1; }
  .fx-title { margin: 0; font: 700 10.5px/1 var(--mono, monospace); letter-spacing: .24em; color: var(--ink); }
  .fx-badge { font: 700 8px/1 var(--mono, monospace); letter-spacing: .16em; padding: 4px 8px; border-radius: 999px;
    animation: fx-pop .34s cubic-bezier(.2,1.3,.4,1) both; }
  .fx-badge.ok { color: var(--ok, #3ddc97); background: color-mix(in oklch, var(--ok, #3ddc97) 12%, transparent);
    border: 1px solid color-mix(in oklch, var(--ok, #3ddc97) 50%, transparent); }
  .fx-badge.warn { color: var(--amber); background: color-mix(in oklch, var(--amber) 12%, transparent);
    border: 1px solid color-mix(in oklch, var(--amber) 50%, transparent);
    animation: fx-pop .34s cubic-bezier(.2,1.3,.4,1) both, fx-breathe 2.6s ease-in-out 1s infinite; }
  .fx-src { font: 700 7.5px/1 var(--mono, monospace); letter-spacing: .16em; color: var(--ink-dim); text-transform: uppercase; }

  .fx-life { display: inline-flex; align-items: center; gap: 5px; font-size: 8.5px; letter-spacing: .1em;
    color: var(--ink-dim); }
  .fx-ring { width: 17px; height: 17px; transform: rotate(-90deg); }
  .fx-ring-bg { fill: none; stroke: var(--line); stroke-width: 2.4; }
  .fx-ring-fg { fill: none; stroke: var(--acc, #00e5ff); stroke-width: 2.4; stroke-linecap: round;
    transition: stroke-dashoffset .95s linear, stroke .3s ease; }
  .fx-life.low { color: var(--amber); }
  .fx-life.low .fx-ring-fg { stroke: var(--amber); }
  .fx-life.stale { color: var(--bad, #ff5d6c); }
  .fx-life.stale .fx-ring-fg { stroke: var(--bad, #ff5d6c); }

  .fx-pairs { display: flex; gap: 5px; flex-wrap: wrap; margin-bottom: 11px; }
  .fx-pair { position: relative; font: 700 8px/1 var(--mono, monospace); letter-spacing: .1em; padding: 5px 8px;
    border-radius: 6px; cursor: pointer; color: var(--ink-dim); background: transparent; border: 1px solid var(--line);
    transition: color .16s ease, border-color .16s ease, background .16s ease, transform .16s ease; }
  .fx-pair:hover:not(:disabled) { color: var(--ink); transform: translateY(-1px); }
  .fx-pair:active:not(:disabled) { transform: translateY(0); }
  .fx-pair.on { color: var(--acc, #00e5ff); border-color: color-mix(in oklch, var(--acc, #00e5ff) 50%, transparent);
    background: color-mix(in oklch, var(--acc, #00e5ff) 10%, transparent); }
  .fx-pair:disabled { opacity: .45; cursor: not-allowed; }
  .fx-pair:focus-visible, .fx-copy:focus-visible { outline: 2px solid var(--acc, #00e5ff); outline-offset: 2px; }

  .fx-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(88px, 1fr)); gap: 9px; }
  .fx-cell { display: flex; flex-direction: column; gap: 3px; padding: 3px 4px; border-radius: 6px;
    transition: background .18s ease; }
  .fx-cell:hover { background: color-mix(in oklch, var(--ink) 5%, transparent); }
  .fx-cell:hover .fx-k { color: var(--ink); }
  .fx-k { font: 700 7.5px/1 var(--mono, monospace); letter-spacing: .18em; color: var(--ink-dim);
    transition: color .18s ease; }
  .fx-v { font-size: 12px; color: var(--ink); font-variant-numeric: tabular-nums; }
  .fx-v.big { font-size: 17px; color: var(--acc, #00e5ff); display: inline-flex; align-items: baseline; gap: 4px;
    transition: color .5s ease, text-shadow .5s ease; }
  .fx-v.big.up { color: var(--ok, #3ddc97); text-shadow: 0 0 12px color-mix(in oklch, var(--ok, #3ddc97) 60%, transparent); }
  .fx-v.big.down { color: var(--bad, #ff5d6c); text-shadow: 0 0 12px color-mix(in oklch, var(--bad, #ff5d6c) 60%, transparent); }
  .fx-arrow { font-size: 8px; font-style: normal; animation: fx-rise .5s ease both; }

  .fx-sk { display: block; border-radius: 4px; background:
    linear-gradient(90deg, color-mix(in oklch, var(--ink) 6%, transparent) 0%,
      color-mix(in oklch, var(--ink) 13%, transparent) 50%,
      color-mix(in oklch, var(--ink) 6%, transparent) 100%);
    background-size: 220% 100%; animation: fx-shimmer 1.25s ease-in-out var(--d, 0ms) infinite; }
  .sk-k { width: 60%; height: 7px; }
  .sk-v { width: 85%; height: 13px; }

  .fx-note { margin: 0; font-size: 10px; line-height: 1.55; color: var(--amber);
    border-left: 2px solid var(--amber); padding-left: 10px; }

  .fx-ladder { position: relative; height: 26px; margin: 12px 2px 2px; }
  .fx-rail { position: absolute; left: 0; right: 0; top: 9px; height: 2px; border-radius: 2px;
    background: linear-gradient(90deg, color-mix(in oklch, var(--bad, #ff5d6c) 45%, transparent),
      color-mix(in oklch, var(--ink-dim) 30%, transparent),
      color-mix(in oklch, var(--ok, #3ddc97) 45%, transparent)); }
  .fx-mark { position: absolute; top: 3px; width: 2px; height: 14px; border-radius: 2px;
    background: var(--acc, #00e5ff); box-shadow: 0 0 9px color-mix(in oklch, var(--acc, #00e5ff) 70%, transparent);
    transform: translateX(-1px); transition: left .55s cubic-bezier(.3,1,.4,1); }
  .fx-end { position: absolute; top: 15px; font-size: 8px; color: var(--ink-dim); }
  .fx-end.left { left: 0; } .fx-end.right { right: 0; }

  .fx-claim { margin: 11px 0 0; font-size: 9.5px; line-height: 1.55; color: var(--ink-dim); }
  .fx-sig { position: relative; display: flex; align-items: center; gap: 9px; margin-top: 9px; padding: 7px 9px;
    border-radius: 7px; border: 1px solid var(--line); overflow: hidden;
    background: color-mix(in oklch, var(--ink) 5%, transparent); transition: border-color .3s ease; }
  .fx-sig.sealed { border-color: color-mix(in oklch, var(--ok, #3ddc97) 55%, transparent); }
  .fx-sig.sealed::after { content: ""; position: absolute; inset: 0; pointer-events: none;
    background: linear-gradient(105deg, transparent 30%, color-mix(in oklch, var(--ok, #3ddc97) 22%, transparent) 50%, transparent 70%);
    animation: fx-sweep .7s ease-out both; }
  .fx-glyph { flex: none; display: grid; grid-template-columns: repeat(5, 3px); gap: 1px; }
  .fx-glyph i { width: 3px; height: 3px; border-radius: .5px; background: color-mix(in oklch, var(--ink-dim) 25%, transparent); }
  .fx-glyph i.on { background: var(--acc, #00e5ff);
    animation: fx-fade .4s ease calc(var(--i) * 12ms) both; }
  .fx-sig-text { flex: 1; min-width: 0; font-size: 9.5px; color: var(--ink-dim);
    overflow-wrap: anywhere; word-break: break-all; }
  .fx-copy { flex: none; font: 700 7.5px/1 var(--mono, monospace); letter-spacing: .14em; padding: 5px 8px;
    border-radius: 999px; cursor: pointer; color: var(--acc, #00e5ff); background: transparent;
    border: 1px solid color-mix(in oklch, var(--acc, #00e5ff) 45%, transparent);
    transition: background .18s ease, color .18s ease, border-color .18s ease; }
  .fx-copy:hover { background: color-mix(in oklch, var(--acc, #00e5ff) 12%, transparent); }
  .fx-copy.done { color: var(--ok, #3ddc97); border-color: color-mix(in oklch, var(--ok, #3ddc97) 55%, transparent); }
  .sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }

  @keyframes fx-pop { from { opacity: 0; transform: scale(.82); } to { opacity: 1; transform: scale(1); } }
  @keyframes fx-breathe { 0%,100% { opacity: 1; } 50% { opacity: .62; } }
  @keyframes fx-rise { from { opacity: 0; transform: translateY(3px); } to { opacity: 1; transform: translateY(0); } }
  @keyframes fx-shimmer { 0% { background-position: 120% 0; } 100% { background-position: -120% 0; } }
  @keyframes fx-sweep { from { transform: translateX(-100%); } to { transform: translateX(100%); } }
  @keyframes fx-fade { from { opacity: 0; } to { opacity: 1; } }

  @media (prefers-reduced-motion: reduce) {
    .fx-badge, .fx-badge.warn, .fx-arrow, .fx-sk, .fx-glyph i.on, .fx-sig.sealed::after { animation: none; }
    .fx-ring-fg, .fx-mark, .fx-v.big, .fx-pair, .fx-cell, .fx-k, .fx-copy, .fx-sig { transition: none; }
    .fx-pair:hover:not(:disabled) { transform: none; }
    .fx-v.big.up, .fx-v.big.down { text-shadow: none; }
  }
</style>
