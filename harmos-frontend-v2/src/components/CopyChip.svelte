<script lang="ts">
  import { onDestroy } from "svelte";

  interface Props {
    value: string;
    label?: string;
    ariaLabel?: string;
    variant?: "chip" | "inline" | "icon";
    accent?: boolean;
    disabled?: boolean;
  }

  let {
    value,
    label = "",
    ariaLabel = "Copy to clipboard",
    variant = "chip",
    accent = false,
    disabled = false,
  }: Props = $props();

  let copied = $state(false);
  let busy = $state(false);
  let failed = $state(false);
  let resetTimer: ReturnType<typeof setTimeout> | undefined;

  async function doCopy(): Promise<void> {
    if (disabled || busy || !value) return;
    busy = true;
    failed = false;
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(value);
      } else {
        const ta = document.createElement("textarea");
        ta.value = value;
        ta.setAttribute("readonly", "");
        ta.style.position = "fixed";
        ta.style.opacity = "0";
        document.body.appendChild(ta);
        ta.select();
        document.execCommand("copy");
        document.body.removeChild(ta);
      }
      copied = true;
    } catch {
      failed = true;
      copied = false;
    } finally {
      busy = false;
      if (resetTimer) clearTimeout(resetTimer);
      resetTimer = setTimeout(() => {
        copied = false;
        failed = false;
      }, 1200);
    }
  }

  onDestroy(() => {
    if (resetTimer) clearTimeout(resetTimer);
  });
</script>

<button
  type="button"
  class="cc mono"
  class:is-inline={variant === "inline"}
  class:is-icon={variant === "icon"}
  class:is-accent={accent}
  class:is-copied={copied}
  class:is-failed={failed}
  aria-label={copied ? "Copied" : failed ? "Copy failed" : ariaLabel}
  aria-busy={busy}
  title={copied ? "Copied" : failed ? "Clipboard blocked" : ariaLabel}
  {disabled}
  onclick={() => void doCopy()}
>
  {#if label && variant !== "icon"}
    <span class="cc-lbl">{label}</span>
  {/if}
  <span class="cc-glyph" aria-hidden="true">
    <svg class="cc-svg cc-copy" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
      <rect x="5" y="5" width="8.5" height="8.5" rx="1.5" />
      <path d="M3 10.5H2.5a1 1 0 0 1-1-1V2.5a1 1 0 0 1 1-1h7a1 1 0 0 1 1 1V3" />
    </svg>
    <svg class="cc-svg cc-check" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <path d="M3.2 8.4l3 3.1 6.6-6.8" />
    </svg>
  </span>
  {#if variant === "icon" && copied}
    <span class="sr-only">Copied</span>
  {/if}
</button>

<style>
  .cc {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 3px 8px;
    border-radius: 999px;
    border: 1px solid rgba(122, 160, 210, 0.24);
    background: rgba(122, 160, 210, 0.05);
    color: var(--ink-dim);
    font-size: 9.5px;
    line-height: 1.25;
    cursor: pointer;
    min-width: 0;
    transition: opacity 150ms cubic-bezier(0.2, 0.8, 0.2, 1), transform 150ms cubic-bezier(0.2, 0.8, 0.2, 1);
  }
  .cc.is-inline {
    padding: 1px 6px;
    border-radius: 5px;
    border-color: transparent;
    background: transparent;
    color: var(--ink);
  }
  .cc.is-icon {
    padding: 4px;
    border-radius: 6px;
  }
  .cc.is-accent {
    color: var(--acc-soft, var(--intel));
    border-color: rgba(103, 232, 249, 0.34);
  }
  .cc.is-copied {
    color: var(--ok);
    border-color: rgba(34, 197, 94, 0.45);
  }
  .cc.is-failed {
    color: var(--alert);
    border-color: rgba(255, 77, 94, 0.45);
  }
  .cc:hover:not(:disabled) { opacity: 0.92; transform: translateY(-0.5px); border-color: var(--acc); color: var(--ink-hi, var(--ink)); }
  .cc.is-copied:hover:not(:disabled) { color: var(--ok); border-color: var(--ok); }
  .cc:active:not(:disabled) { transform: scale(0.96); opacity: 0.82; }
  .cc:focus-visible { outline: 2px solid var(--proof, var(--acc)); outline-offset: 2px; }
  .cc:disabled { opacity: 0.42; cursor: not-allowed; }
  .cc[aria-busy="true"] { opacity: 0.65; cursor: wait; }

  .cc-lbl { min-width: 0; overflow-wrap: anywhere; }
  .cc-glyph { position: relative; width: 12px; height: 12px; flex-shrink: 0; display: inline-block; }
  .cc-svg {
    position: absolute;
    inset: 0;
    width: 12px;
    height: 12px;
    transition: transform 180ms cubic-bezier(0.2, 0.8, 0.2, 1), opacity 180ms cubic-bezier(0.2, 0.8, 0.2, 1);
  }
  .cc-copy { opacity: 1; transform: scale(1); }
  .cc-check { opacity: 0; transform: scale(0.55); }
  .cc.is-copied .cc-copy { opacity: 0; transform: scale(0.55); }
  .cc.is-copied .cc-check {
    opacity: 1;
    transform: scale(1);
    animation: pf-copy-morph 180ms cubic-bezier(0.2, 0.8, 0.2, 1) both;
  }

  .sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }

  @keyframes pf-copy-morph {
    from { opacity: 0; transform: scale(0.6); }
    to { opacity: 1; transform: scale(1); }
  }

  @media (prefers-reduced-motion: reduce) {
    .cc, .cc-svg { transition: none; }
    .cc.is-copied .cc-check { animation: none; transform: none; }
  }
  :global(:root[data-reduced-motion="true"]) .cc,
  :global(:root[data-reduced-motion="true"]) .cc-svg { transition: none; }
  :global(:root[data-reduced-motion="true"]) .cc.is-copied .cc-check { animation: none; transform: none; }
</style>
