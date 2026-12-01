<script lang="ts">
  import { onMount } from "svelte";

  const KEY = "harmos.merkleTutorial.v1";
  const STEPS = [
    { tag: "CONCEPT", title: "What a Merkle tree is",
      lede: "A way to prove one receipt existed without revealing every other receipt.",
      body: "Each receipt is hashed into a leaf. Pairs of leaves are hashed together, level by level, until one root remains. To prove a leaf belongs you need only the sibling hashes along its path — never the other receipts." },
    { tag: "PURPOSE", title: "Why Harmos uses one",
      lede: "Every receipt is a leaf. The root is the day's proof. Bitcoin anchors the root.",
      body: "Harmos does not ask you to trust its database. It publishes a root, signs it, and anchors it to Bitcoin. Any receipt can then be checked against that root by anyone, independently." },
    { tag: "LEAF", title: "What each leaf represents",
      lede: "One receipt: one transaction, one verdict, one settlement.",
      body: "A leaf is the SHA-512 digest of a single receipt, domain-separated per RFC 6962. It commits to the receipt's content without displaying it." },
    { tag: "ROOT", title: "What the root represents",
      lede: "The day's cryptographic proof that all of its leaves existed.",
      body: "Change any leaf and the root changes. The root is signed and checkpointed, so one value commits to every receipt in that day." },
    { tag: "LOG", title: "What the checkpoint log shows",
      lede: "Signed roots over time. Each checkpoint is a moment in history.",
      body: "The log is append-only. A consistency proof between two sizes shows the later tree contains the earlier one unchanged — nothing rewritten, nothing removed." },
    { tag: "ANCHOR", title: "What the anchor shows",
      lede: "A Bitcoin timestamp: the root existed at a specific block height.",
      body: "The checkpoint root is anchored via OpenTimestamps. That is external, Bitcoin-anchored evidence — not a Harmos seal. It proves the root predates the block." },
    { tag: "VERIFY", title: "How to verify a leaf",
      lede: "Click a leaf. The inclusion path is fetched and checked in your browser.",
      body: "The path is walked locally with RFC 6962 hashing. If the computed root matches, the leaf is VERIFIED. If it does not, it is TAMPERED. Odd nodes are promoted, never duplicated." },
  ];

  let open = $state(false);
  let step = $state(0);
  let panelEl = $state<HTMLDivElement | null>(null);
  let triggerEl = $state<HTMLButtonElement | null>(null);

  function remember(): void { try { localStorage.setItem(KEY, "seen"); } catch { /* storage may be blocked */ } }
  function show(): void { step = 0; open = true; }
  function close(): void { open = false; remember(); triggerEl?.focus?.(); }
  function next(): void { if (step < STEPS.length - 1) step += 1; else close(); }
  function back(): void { if (step > 0) step -= 1; }

  onMount(() => {
    let seen = false;
    try { seen = localStorage.getItem(KEY) === "seen"; } catch { seen = false; }
    if (!seen) show();
  });

  $effect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") { e.preventDefault(); close(); }
      else if (e.key === "ArrowRight") { e.preventDefault(); next(); }
      else if (e.key === "ArrowLeft") { e.preventDefault(); back(); }
    };
    window.addEventListener("keydown", onKey);
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    panelEl?.focus?.();
    return () => { window.removeEventListener("keydown", onKey); document.body.style.overflow = prev; };
  });
</script>

<button class="mt-help mono" bind:this={triggerEl} onclick={show}
        aria-label="Open the Merkle tree tutorial" title="How this tree works">?</button>

{#if open}
  <div class="mt-veil" role="presentation" onclick={close}><div class="mt-grid" aria-hidden="true"></div></div>
  <div class="mt-panel" role="dialog" aria-modal="true" aria-labelledby="mt-title" aria-describedby="mt-lede"
       bind:this={panelEl} tabindex="-1">
    <span class="mt-rail" aria-hidden="true"></span>
    <header class="mt-head">
      <span class="mt-tag mono">{STEPS[step].tag}</span>
      <span class="mt-count mono">{String(step + 1).padStart(2, "0")} / {String(STEPS.length).padStart(2, "0")}</span>
      <button class="mt-x mono" onclick={close} aria-label="Close tutorial">✕</button>
    </header>

    <div class="mt-diagram" aria-hidden="true">
      <svg class="mt-svg" viewBox="0 0 220 112">
        {#if step === 0}
          <g class="ln"><path d="M30 92 L55 62" /><path d="M80 92 L55 62" /><path d="M140 92 L165 62" /><path d="M190 92 L165 62" /><path d="M55 62 L110 28" /><path d="M165 62 L110 28" /></g>
          <g class="lf"><circle cx="30" cy="92" r="6" /><circle cx="80" cy="92" r="6" /><circle cx="140" cy="92" r="6" /><circle cx="190" cy="92" r="6" /></g>
          <g class="nd"><circle cx="55" cy="62" r="5" /><circle cx="165" cy="62" r="5" /></g>
          <circle class="rt" cx="110" cy="28" r="8" />
        {:else if step === 1}
          <g class="lf"><circle cx="22" cy="86" r="5" /><circle cx="42" cy="86" r="5" /><circle cx="62" cy="86" r="5" /><circle cx="82" cy="86" r="5" /></g>
          <g class="ln"><path d="M22 86 L52 56" /><path d="M82 86 L52 56" /><path d="M52 56 L110 40" /></g>
          <circle class="rt" cx="110" cy="40" r="8" />
          <path class="ln dash" d="M120 40 H160" />
          <rect class="blk" x="162" y="26" width="42" height="28" rx="3" />
          <text class="tx" x="183" y="44">BTC</text>
        {:else if step === 2}
          <g class="lf dim"><circle cx="30" cy="80" r="6" /><circle cx="140" cy="80" r="6" /><circle cx="190" cy="80" r="6" /></g>
          <circle class="lf hot" cx="80" cy="80" r="8" />
          <circle class="halo" cx="80" cy="80" r="14" />
          <rect class="doc" x="66" y="24" width="28" height="34" rx="2" />
          <g class="ln"><path d="M72 34 H88" /><path d="M72 42 H88" /><path d="M72 50 H82" /></g>
          <path class="ln dash" d="M80 58 V70" />
        {:else if step === 3}
          <g class="lf dim"><circle cx="30" cy="92" r="5" /><circle cx="80" cy="92" r="5" /><circle cx="140" cy="92" r="5" /><circle cx="190" cy="92" r="5" /></g>
          <g class="ln"><path d="M30 92 L55 62" /><path d="M80 92 L55 62" /><path d="M140 92 L165 62" /><path d="M190 92 L165 62" /><path d="M55 62 L110 34" /><path d="M165 62 L110 34" /></g>
          <circle class="rt" cx="110" cy="34" r="10" />
          <circle class="halo" cx="110" cy="34" r="18" />
          <g class="ray"><path d="M110 12 V4" /><path d="M132 34 H140" /><path d="M88 34 H80" /></g>
        {:else if step === 4}
          <path class="ln" d="M16 78 H204" />
          {#each [0, 1, 2, 3, 4] as i (i)}
            <circle class="cp" class:on={i === 4} cx={24 + i * 44} cy="78" r="5" />
            <path class="ln" d={`M${24 + i * 44} 73 V${52 - i * 4}`} />
            <rect class="sig" x={24 + i * 44 - 9} y={40 - i * 4} width="18" height="11" rx="2" />
          {/each}
          <text class="tx" x="16" y="98">append-only</text>
        {:else if step === 5}
          <circle class="rt" cx="46" cy="56" r="9" />
          <text class="tx" x="46" y="82">root</text>
          <path class="ln dash" d="M58 56 H128" />
          <rect class="blk" x="130" y="34" width="60" height="44" rx="3" />
          <text class="tx big" x="160" y="54">BLOCK</text>
          <text class="tx" x="160" y="68">height</text>
        {:else}
          <g class="lf dim"><circle cx="80" cy="92" r="5" /><circle cx="140" cy="92" r="5" /><circle cx="190" cy="92" r="5" /></g>
          <circle class="lf hot" cx="30" cy="92" r="7" />
          <g class="ln"><path d="M80 92 L55 62" /><path d="M140 92 L165 62" /><path d="M190 92 L165 62" /><path d="M165 62 L110 28" /></g>
          <path class="ln hotpath" d="M30 92 L55 62 L110 28" />
          <circle class="rt" cx="110" cy="28" r="8" />
          <path class="tick" d="M150 26 l6 7 l12 -15" />
        {/if}
      </svg>
    </div>

    <h2 class="mt-title" id="mt-title">{STEPS[step].title}</h2>
    <p class="mt-lede" id="mt-lede">{STEPS[step].lede}</p>
    <p class="mt-body">{STEPS[step].body}</p>

    <footer class="mt-foot">
      <div class="mt-dots" role="tablist" aria-label="Tutorial steps">
        {#each STEPS as s, i (s.tag)}
          <button class="mt-dot" class:on={i === step} class:done={i < step} role="tab"
                  aria-selected={i === step} aria-label={`Step ${i + 1}: ${s.title}`} onclick={() => (step = i)}></button>
        {/each}
      </div>
      <div class="mt-acts">
        {#if step > 0}<button class="mt-back mono" onclick={back}>BACK</button>{/if}
        <button class="mt-skip mono" onclick={close}>SKIP</button>
        <button class="mt-next mono" onclick={next}>{step === STEPS.length - 1 ? "DONE" : "NEXT"}</button>
      </div>
    </footer>
  </div>
{/if}


<p class="a11y-status" role="status" aria-live="polite">{#if open}Tutorial step {step + 1}.{/if}</p>
<style>
  .mt-help { position: fixed; right: 16px; bottom: 16px; z-index: 60; width: 30px; height: 30px;
    border-radius: 50%; display: grid; place-items: center; font-size: 13px; font-weight: 700; cursor: pointer;
    color: var(--amber, #ffb020); background: color-mix(in oklch, var(--panel, #0b1016) 88%, transparent);
    border: 1px solid color-mix(in oklch, var(--amber, #ffb020) 45%, transparent);
    backdrop-filter: blur(6px); transition: transform .18s ease, box-shadow .18s ease; }
  .mt-help:hover { transform: translateY(-2px); box-shadow: 0 6px 18px var(--amber-glow, rgba(255,176,32,.28)); }
  .mt-help:focus-visible { outline: 2px solid var(--amber, #ffb020); outline-offset: 3px; }

  .mt-veil { position: fixed; inset: 0; z-index: 70; background: rgba(2,4,7,.82);
    backdrop-filter: blur(7px); animation: mt-fade .22s ease both; }
  .mt-grid { position: absolute; inset: 0; opacity: .35;
    background-image: linear-gradient(color-mix(in oklch, var(--acc, #00e5ff) 8%, transparent) 1px, transparent 1px),
      linear-gradient(90deg, color-mix(in oklch, var(--acc, #00e5ff) 8%, transparent) 1px, transparent 1px);
    background-size: 34px 34px; mask-image: radial-gradient(ellipse at 50% 45%, #000 20%, transparent 72%); }

  .mt-panel { position: fixed; z-index: 71; left: 50%; top: 50%; transform: translate(-50%, -50%);
    width: min(560px, calc(100vw - 32px)); max-height: calc(100vh - 40px); overflow-y: auto;
    padding: 20px 22px 18px; border-radius: 14px; outline: none;
    background: linear-gradient(180deg, var(--panel, #0b1016), color-mix(in oklch, var(--panel, #0b1016) 92%, #000));
    border: 1px solid color-mix(in oklch, var(--acc, #00e5ff) 22%, transparent);
    box-shadow: 0 28px 70px rgba(0,0,0,.6); animation: mt-rise .26s cubic-bezier(.2,.8,.2,1) both; }
  .mt-rail { position: absolute; left: 0; top: 14px; bottom: 14px; width: 2px; border-radius: 2px;
    background: linear-gradient(180deg, transparent, var(--amber, #ffb020), var(--acc, #00e5ff), transparent); }

  .mt-head { display: flex; align-items: center; gap: 10px; margin-bottom: 14px; }
  .mt-tag { font-size: 9px; font-weight: 700; letter-spacing: .2em; padding: 3px 8px; border-radius: 999px;
    color: var(--amber, #ffb020); border: 1px dashed color-mix(in oklch, var(--amber, #ffb020) 55%, transparent);
    background: color-mix(in oklch, var(--amber, #ffb020) 9%, transparent); }
  .mt-count { margin-left: auto; font-size: 10px; letter-spacing: .14em; color: var(--ink-dim, #8fa3b8); }
  .mt-x { width: 24px; height: 24px; border-radius: 6px; font-size: 11px; cursor: pointer;
    color: var(--ink-dim, #8fa3b8); background: transparent; border: 1px solid rgba(255,255,255,.1); }
  .mt-x:hover { color: var(--ink, #e8f0f8); border-color: rgba(255,255,255,.24); }

  .mt-diagram { border-radius: 10px; padding: 8px; margin-bottom: 14px;
    background: radial-gradient(ellipse at 50% 30%, color-mix(in oklch, var(--acc, #00e5ff) 7%, transparent), transparent 70%),
      color-mix(in oklch, #000 32%, transparent);
    border: 1px solid rgba(255,255,255,.06); }
  .mt-svg { width: 100%; height: auto; display: block; }
  .mt-svg .ln { stroke: color-mix(in oklch, var(--ink-dim, #8fa3b8) 55%, transparent); stroke-width: 1.2; fill: none; }
  .mt-svg .lf circle, .mt-svg .lf { fill: color-mix(in oklch, var(--acc, #00e5ff) 62%, transparent); stroke: none; }
  .mt-svg .dim { opacity: .3; }
  .mt-svg .hot { fill: var(--amber, #ffb020); }
  .mt-svg .nd circle { fill: color-mix(in oklch, var(--acc, #00e5ff) 34%, transparent); }
  .mt-svg .rt { fill: var(--amber, #ffb020); filter: drop-shadow(0 0 7px var(--amber-glow, rgba(255,176,32,.5))); }
  .mt-svg .halo { fill: none; stroke: var(--amber, #ffb020); stroke-width: 1; opacity: .5;
    transform-box: fill-box; transform-origin: center; animation: mt-halo 2.2s ease-out infinite; }
  .mt-svg .ray path { stroke: var(--amber, #ffb020); stroke-width: 1.2; opacity: .6; }
  .mt-svg .dash { stroke-dasharray: 4 4; animation: mt-dash 1.1s linear infinite; }
  .mt-svg .hotpath { stroke: var(--amber, #ffb020); stroke-width: 2; stroke-dasharray: 90; animation: mt-draw 1.4s ease both; }
  .mt-svg .blk { fill: color-mix(in oklch, var(--acc, #00e5ff) 14%, transparent);
    stroke: color-mix(in oklch, var(--acc, #00e5ff) 50%, transparent); stroke-width: 1; }
  .mt-svg .doc { fill: color-mix(in oklch, var(--ink, #e8f0f8) 8%, transparent);
    stroke: color-mix(in oklch, var(--ink-dim, #8fa3b8) 60%, transparent); stroke-width: 1; }
  .mt-svg .sig { fill: color-mix(in oklch, var(--amber, #ffb020) 16%, transparent);
    stroke: color-mix(in oklch, var(--amber, #ffb020) 55%, transparent); stroke-width: .9; }
  .mt-svg .cp { fill: color-mix(in oklch, var(--acc, #00e5ff) 55%, transparent); }
  .mt-svg .cp.on { fill: var(--amber, #ffb020); }
  .mt-svg .tick { fill: none; stroke: var(--ok, #3ddc97); stroke-width: 2.4; stroke-linecap: round;
    stroke-dasharray: 30; animation: mt-draw .7s .5s ease both; }
  .mt-svg .tx { fill: var(--ink-dim, #8fa3b8); font-size: 7px; text-anchor: middle; letter-spacing: .1em; }
  .mt-svg .tx.big { font-size: 8px; fill: var(--ink, #e8f0f8); }

  .mt-title { margin: 0 0 6px; font-size: 17px; line-height: 1.3; color: var(--ink, #e8f0f8);
    animation: mt-in .3s ease both; }
  .mt-lede { margin: 0 0 8px; font-size: 12.5px; line-height: 1.55; color: var(--amber, #ffb020);
    animation: mt-in .3s .05s ease both; }
  .mt-body { margin: 0 0 16px; font-size: 12px; line-height: 1.65; color: var(--ink-dim, #8fa3b8);
    animation: mt-in .3s .1s ease both; }

  .mt-foot { display: flex; align-items: center; gap: 12px; flex-wrap: wrap;
    padding-top: 12px; border-top: 1px solid rgba(255,255,255,.07); }
  .mt-dots { display: flex; gap: 6px; }
  .mt-dot { width: 8px; height: 8px; padding: 0; border-radius: 50%; cursor: pointer;
    background: rgba(255,255,255,.16); border: none; transition: transform .16s ease, background .16s ease; }
  .mt-dot.done { background: color-mix(in oklch, var(--acc, #00e5ff) 55%, transparent); }
  .mt-dot.on { background: var(--amber, #ffb020); transform: scale(1.45);
    box-shadow: 0 0 0 3px color-mix(in oklch, var(--amber, #ffb020) 22%, transparent); }
  .mt-dot:focus-visible { outline: 2px solid var(--amber, #ffb020); outline-offset: 2px; }
  .mt-acts { margin-left: auto; display: flex; gap: 8px; }
  .mt-back, .mt-skip, .mt-next { font-size: 10px; font-weight: 700; letter-spacing: .16em;
    padding: 8px 14px; border-radius: 8px; cursor: pointer; transition: transform .16s ease, box-shadow .16s ease; }
  .mt-back, .mt-skip { color: var(--ink-dim, #8fa3b8); background: transparent; border: 1px solid rgba(255,255,255,.12); }
  .mt-back:hover, .mt-skip:hover { color: var(--ink, #e8f0f8); border-color: rgba(255,255,255,.26); }
  .mt-next { color: var(--sc-azure-3-3); background: var(--amber, #ffb020); border: 1px solid transparent; }
  .mt-next:hover { transform: translateY(-1px); box-shadow: 0 6px 18px var(--amber-glow, rgba(255,176,32,.35)); }
  .mt-next:focus-visible, .mt-back:focus-visible, .mt-skip:focus-visible, .mt-x:focus-visible {
    outline: 2px solid var(--amber, #ffb020); outline-offset: 2px; }

  @keyframes mt-fade { from { opacity: 0; } to { opacity: 1; } }
  @keyframes mt-rise { from { opacity: 0; transform: translate(-50%, -46%) scale(.97); } to { opacity: 1; transform: translate(-50%, -50%) scale(1); } }
  @keyframes mt-in { from { opacity: 0; transform: translateY(5px); } to { opacity: 1; transform: none; } }
  @keyframes mt-halo { 0% { transform: scale(.7); opacity: .7; } 100% { transform: scale(1.3); opacity: 0; } }
  @keyframes mt-dash { to { stroke-dashoffset: -16; } }
  @keyframes mt-draw { from { stroke-dashoffset: 90; } to { stroke-dashoffset: 0; } }

  @media (max-width: 620px) {
    .mt-panel { padding: 16px 16px 14px; border-radius: 12px; }
    .mt-title { font-size: 15px; }
    .mt-lede, .mt-body { font-size: 11.5px; }
    .mt-acts { width: 100%; margin-left: 0; }
    .mt-next { flex: 1; }
    .mt-help { right: 12px; bottom: 12px; width: 27px; height: 27px; }
  }
  @media (prefers-reduced-motion: reduce) {
    .mt-veil, .mt-panel, .mt-title, .mt-lede, .mt-body { animation: none; }
    .mt-svg .halo, .mt-svg .dash, .mt-svg .hotpath, .mt-svg .tick { animation: none; }
    .mt-help:hover, .mt-next:hover { transform: none; }
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }

  /* A scroll container announces itself: thin themed rail, not a system bar. */
  .mt-panel {
    scrollbar-width: thin;
    scrollbar-color: color-mix(in oklch, var(--ink) 24%, transparent) transparent;
  }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
