<script lang="ts">
  // DeckDock - "RETURN TO CITADEL" edge-rail tab (V5)
  // Fused to the left screen edge on every page except the Q-Deck itself.
  //
  // OVERLAP RULE: module pages render text from x=24px outward, so the resting
  // state is a 20px-wide rail handle at the extreme left edge (x 0–20) - left
  // of every text column, over bare page background only. The full label
  // expands only while the operator is actively hovering (explicit intent).
  // Hidden on boot, lock and the deck itself.
  import { route, go } from "../lib/router.svelte";

  let active = $state(false);

  function home() {
    active = true;
    go("/cockpit");
  }
</script>

{#if route.path !== "/cockpit"}
  <button
    class="deck-dock"
    class:active
    data-nav
    onclick={home}
    type="button"
    aria-label="Return to Q-Deck"
    title="Return to Q-Deck"
  >
    <svg class="dock-chev" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
      <path d="M15 5l-7 7 7 7"/>
    </svg>
    <span class="dock-label mono">RETURN TO CITADEL</span>
    <span class="dock-scan" aria-hidden="true"></span>
  </button>
{/if}

<style>
  .deck-dock {
    position: fixed;
    left: 0;
    top: calc(50% - 28px);
    transform: none;
    z-index: 160;
    pointer-events: auto;
    display: inline-flex;
    align-items: center;
    gap: 0;
    height: 56px;
    padding: 0 4px;
    border-radius: 0 10px 10px 0;
    border: 1px solid rgba(168, 85, 247, 0.4);
    border-left: none;
    background: linear-gradient(90deg, rgba(168, 85, 247, 0.18), rgba(168, 85, 247, 0.06));
    color: var(--sc-violet-92);
    font-family: 'JetBrains Mono', monospace;
    font-size: 9.5px;
    letter-spacing: 0.24em;
    cursor: pointer;
    overflow: hidden;
    white-space: nowrap;
    backdrop-filter: blur(10px);
    -webkit-backdrop-filter: blur(10px);
    box-shadow: 4px 0 18px rgba(168, 85, 247, 0.18);
    transition: background 180ms cubic-bezier(0.2, 0.8, 0.2, 1), box-shadow 180ms cubic-bezier(0.2, 0.8, 0.2, 1), border-color 180ms cubic-bezier(0.2, 0.8, 0.2, 1), transform 120ms cubic-bezier(0.2, 0.8, 0.2, 1);
  }
  .deck-dock:hover,
  .deck-dock:focus-visible {
    background: linear-gradient(90deg, rgba(168, 85, 247, 0.32), rgba(168, 85, 247, 0.08));
    box-shadow: 4px 0 26px rgba(168, 85, 247, 0.35), inset 0 0 14px rgba(168, 85, 247, 0.1);
    border-color: rgba(168, 85, 247, 0.75);
    outline: none;
  }
  button.deck-dock:active {
    transform: scale(0.98);
  }

  .dock-chev {
    width: 11px;
    height: 11px;
    flex-shrink: 0;
    color: var(--violet-soft);
    filter: drop-shadow(0 0 5px rgba(168, 85, 247, 0.7));
    transition: transform 0.25s ease;
  }
  .deck-dock:hover .dock-chev,
  .deck-dock:focus-visible .dock-chev { transform: translateX(-2px); }

  /* label hidden at rest - expands only on hover/focus, so the resting tab
     stays inside the left margin gutter and never covers page content */
  .dock-label {
    max-width: 0;
    opacity: 0;
    margin-left: 0;
    overflow: hidden;
    text-shadow: 0 0 8px rgba(168, 85, 247, 0.4);
    transition: max-width 0.3s ease, opacity 0.25s ease, margin-left 0.3s ease;
  }
  .deck-dock:hover .dock-label,
  .deck-dock:focus-visible .dock-label { max-width: 160px; opacity: 1; margin-left: 8px; }

  /* slow scan shimmer across the tab */
  .dock-scan {
    position: absolute;
    top: 0;
    bottom: 0;
    width: 40%;
    left: -50%;
    background: linear-gradient(90deg, transparent, rgba(233, 213, 255, 0.12), transparent);
    animation: dock-scan 4.5s ease-in-out infinite;
    pointer-events: none;
  }
  @keyframes dock-scan { 0%, 60% { left: -50%; } 100% { left: 120%; } }

  /* departure flash when clicked */
  .deck-dock.active {
    background: linear-gradient(90deg, rgba(168, 85, 247, 0.5), rgba(0, 229, 255, 0.15));
    box-shadow: 4px 0 34px rgba(168, 85, 247, 0.6);
  }

  @media (prefers-reduced-motion: reduce) {
    .dock-scan { animation: none; }
    .deck-dock, .dock-chev, .dock-label { transition: none; }
  }
  :global(:root[data-reduced-motion="true"]) .dock-scan { animation: none; }
  :global(:root[data-reduced-motion="true"]) .deck-dock,
  :global(:root[data-reduced-motion="true"]) .dock-chev,
  :global(:root[data-reduced-motion="true"]) .dock-label { transition: none; }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }
</style>
