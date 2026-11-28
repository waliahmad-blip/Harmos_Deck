<script lang="ts">
  // Theme control: System -> Light -> Dark (ledger D158 §8). The choice is
  // remembered per browser (palette.svelte.ts, storage failures tolerated);
  // "System" follows prefers-color-scheme live. The label always states the
  // current choice and what a press does, so it is not conveyed by icon alone.
  import { theme, cycleTheme } from "../lib/palette.svelte";

  const NEXT = { system: "light", light: "dark", dark: "system" } as const;
  const LABEL = { system: "SYSTEM", light: "LIGHT", dark: "DARK" } as const;
  let label = $derived(
    `Theme: ${LABEL[theme.choice]}${theme.choice === "system" ? ` (${theme.mode})` : ""}. ` +
      `Press for ${LABEL[NEXT[theme.choice]]}.`,
  );
</script>

<button class="ctl theme-toggle mono" type="button" onclick={cycleTheme} aria-label={label} title={label}>
  <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
    {#if theme.mode === "light"}
      <circle cx="12" cy="12" r="4" /><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
    {:else}
      <path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z" />
    {/if}
  </svg>
  <span>{LABEL[theme.choice]}</span>
</button>

<style>
  .theme-toggle { display: inline-flex; align-items: center; gap: 6px; }
  .theme-toggle span { font-size: 10px; letter-spacing: 0.12em; }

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
