<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // DeckPopup — full-screen command surface shell (SystemDeck popups)
  // ─────────────────────────────────────────────────────────────────────
  // One shell for the four SystemDeck popup screens (OPERATOR / LEDGER /
  // MACHINE ECONOMY / CHANNELS). Full-viewport blurred backdrop, centered
  // 1060px glass modal, accent-threaded header with provenance chips,
  // ESC + backdrop + ✕ close (all three, always), and a footer that
  // names every gateway source the surface pulled — the operator can
  // audit where each number came from without opening devtools.
  //
  // KEYBOARD / FOCUS CONTRACT
  //   ESC closes (registered here, capture-phase, so it beats inner
  //   inputs). The deck-level ESC handler in Cockpit only manages the
  //   FocusOverlay; popups own themselves and never fight it.
  //   Body scroll is locked while open; restored on destroy.
  //
  // ANIMATION
  //   hud-in entrance (existing app.css keyframe) + accent hairline
  //   reveal — no new infinite loops, nothing repeated from other pages.
  // USPTO Patent #63/915,788 · Three sovereigns. One quorum.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount, type Snippet } from "svelte";

  let {
    title,
    sub,
    accent,
    level,
    sources,
    onclose,
    children,
  }: {
    title: string;
    sub: string;
    accent: string;
    level: "live" | "sim" | "mock";
    sources: string[];
    onclose: () => void;
    children: Snippet;
  } = $props();

  function onKey(e: KeyboardEvent): void {
    if (e.key === "Escape") {
      e.stopPropagation();
      onclose();
    }
  }

  onMount(() => {
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    window.addEventListener("keydown", onKey, true);
    return () => {
      document.body.style.overflow = prev;
      window.removeEventListener("keydown", onKey, true);
    };
  });
</script>

<div class="dp-backdrop" onclick={onclose} aria-hidden="true"></div>
<div
  class="dp-modal hud-panel"
  role="dialog"
  aria-modal="true"
  aria-label="{title} — {sub}"
  style="--dp-accent:{accent}"
>
  <span class="dp-hairline" aria-hidden="true"></span>

  <header class="dp-head">
    <span class="dot breathe" style="background:{accent}; box-shadow:0 0 10px {accent}"></span>
    <div class="titles">
      <h2 class="hud-title dp-title font-display" style="color:{accent}">{title}</h2>
      <span class="hud-sub">{sub}</span>
    </div>
    <span class="chip chip-{level}" title="Data source: {level}">{level}</span>
    <button type="button" class="dp-close mono" onclick={onclose} aria-label="Close {title}">ESC ✕</button>
  </header>

  <div class="dp-body">
    {@render children()}
  </div>

  <footer class="dp-foot mono">
    <span class="dp-src">SOURCES · {sources.join(" · ")}</span>
    <span class="dp-hint">ESC / BACKDROP CLOSES · USPTO #63/915,788</span>
  </footer>
</div>

<style>
  .dp-backdrop {
    position: fixed; inset: 0; z-index: 118;
    background: rgba(3, 5, 9, 0.72);
    backdrop-filter: blur(6px);
    -webkit-backdrop-filter: blur(6px);
    animation: dp-fade 0.22s var(--ease-out) both;
  }
  @keyframes dp-fade { from { opacity: 0; } }

  .dp-modal {
    position: fixed; z-index: 119;
    top: 50%; left: 50%; transform: translate(-50%, -50%);
    width: min(1060px, calc(100vw - 40px));
    max-height: min(640px, calc(100vh - 48px));
    display: flex; flex-direction: column;
    padding: 0; overflow: hidden;
    animation: dp-in 0.28s var(--ease-out) both;
  }
  @keyframes dp-in {
    from { opacity: 0; transform: translate(-50%, -48%) scale(0.985); }
    to   { opacity: 1; transform: translate(-50%, -50%) scale(1); }
  }

  .dp-hairline {
    position: absolute; top: 0; left: 0; right: 0; height: 2px;
    background: linear-gradient(90deg, transparent, var(--dp-accent), transparent);
    opacity: 0.7;
  }

  .dp-head {
    display: flex; align-items: center; gap: 12px;
    padding: 16px 20px 12px;
    border-bottom: 1px solid rgba(122,160,210,0.1);
  }
  .dp-title { font-size: 16px; letter-spacing: 0.16em; margin: 0; }
  .dp-head .chip { margin-left: auto; }
  .dp-close {
    padding: 5px 12px; font-size: 8px; letter-spacing: 0.14em;
    color: var(--ink-dim); background: transparent;
    border: 1px solid rgba(122,160,210,0.25); border-radius: var(--r-sm);
    cursor: pointer; transition: color 0.2s, border-color 0.2s;
  }
  .dp-close:hover { color: var(--ink); border-color: var(--dp-accent); }

  .dp-body {
    flex: 1; overflow-y: auto; scrollbar-width: thin;
    padding: 16px 20px;
    display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px;
    align-content: start;
  }

  .dp-foot {
    display: flex; justify-content: space-between; align-items: center; gap: 12px;
    padding: 10px 20px;
    border-top: 1px solid rgba(122,160,210,0.1);
  }
  .dp-src { font-size: 7px; letter-spacing: 0.12em; color: var(--ink-faint); }
  .dp-hint { font-size: 7px; letter-spacing: 0.12em; color: var(--ink-faint); }

  @media (max-width: 900px) { .dp-body { grid-template-columns: 1fr 1fr; } }
  @media (max-width: 620px) { .dp-body { grid-template-columns: 1fr; } }

  @media (prefers-reduced-motion: reduce) {
    .dp-backdrop, .dp-modal { animation: none; }
  }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }

  /* A scroll container announces itself: thin themed rail, not a system bar. */
  .dp-body {
    scrollbar-width: thin;
    scrollbar-color: color-mix(in oklch, var(--ink) 24%, transparent) transparent;
  }
</style>
