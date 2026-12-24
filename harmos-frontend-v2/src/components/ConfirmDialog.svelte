<script lang="ts">
  interface Props {
    open: boolean;
    title: string;
    description: string;
    confirmLabel?: string;
    cancelLabel?: string;
    tone?: "danger" | "default";
    busy?: boolean;
    onConfirm: () => void | Promise<void>;
    onCancel: () => void;
  }

  let {
    open,
    title,
    description,
    confirmLabel = "Confirm",
    cancelLabel = "Cancel",
    tone = "danger",
    busy = false,
    onConfirm,
    onCancel,
  }: Props = $props();

  let panelEl = $state<HTMLDivElement | null>(null);
  let cancelBtnEl = $state<HTMLButtonElement | null>(null);
  let previousFocus: HTMLElement | null = null;
  const titleId = "pf-dlg-title-" + Math.random().toString(36).slice(2, 7);
  const descId = "pf-dlg-desc-" + Math.random().toString(36).slice(2, 7);

  function focusables(): HTMLElement[] {
    if (!panelEl) return [];
    return Array.from(
      panelEl.querySelectorAll<HTMLElement>(
        'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
      ),
    ).filter((el) => el.offsetParent !== null);
  }

  function handleKeydown(e: KeyboardEvent): void {
    if (!open) return;
    if (e.key === "Escape") {
      if (!busy) {
        e.preventDefault();
        onCancel();
      }
      return;
    }
    if (e.key === "Tab") {
      const els = focusables();
      if (els.length === 0) {
        e.preventDefault();
        return;
      }
      const first = els[0];
      const last = els[els.length - 1];
      const active = document.activeElement as HTMLElement | null;
      if (e.shiftKey) {
        if (!active || active === first || !panelEl?.contains(active)) {
          e.preventDefault();
          last.focus();
        }
      } else if (!active || active === last || !panelEl?.contains(active)) {
        e.preventDefault();
        first.focus();
      }
    }
  }

  $effect(() => {
    if (open) {
      previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;
      window.addEventListener("keydown", handleKeydown, true);
      queueMicrotask(() => {
        cancelBtnEl?.focus();
      });
      return () => {
        window.removeEventListener("keydown", handleKeydown, true);
        const target = previousFocus;
        previousFocus = null;
        if (target && target.isConnected) {
          queueMicrotask(() => target.focus());
        }
      };
    }
    return undefined;
  });
</script>

{#if open}
  <!-- svelte-ignore a11y_click_events_have_key_events a11y_no_static_element_interactions -->
  <div
    class="dlg-scrim"
    role="presentation"
    onclick={(e) => {
      if (e.target === e.currentTarget && !busy) onCancel();
    }}
  >
    <div
      bind:this={panelEl}
      class="dlg-panel"
      class:is-danger={tone === "danger"}
      role="dialog"
      aria-modal="true"
      aria-labelledby={titleId}
      aria-describedby={descId}
      aria-busy={busy}
    >
      <div class="dlg-head">
        <span class="dlg-kicker mono">{tone === "danger" ? "CONFIRM ACTION" : "CONFIRM"}</span>
        <h3 id={titleId} class="dlg-title font-display">{title}</h3>
      </div>
      <p id={descId} class="dlg-desc">{description}</p>
      <div class="dlg-actions">
        <button
          bind:this={cancelBtnEl}
          type="button"
          class="dlg-btn is-cancel mono"
          disabled={busy}
          onclick={onCancel}
        >{cancelLabel}</button>
        <button
          type="button"
          class="dlg-btn mono"
          class:is-danger={tone === "danger"}
          class:is-loading={busy}
          disabled={busy}
          aria-busy={busy}
          onclick={() => void onConfirm()}
        >{busy ? "WORKING…" : confirmLabel}</button>
      </div>
    </div>
  </div>
{/if}

<style>
  .dlg-scrim {
    position: fixed;
    inset: 0;
    z-index: 420;
    display: grid;
    place-items: center;
    padding: 20px;
    background: rgba(2, 4, 8, 0.78);
    backdrop-filter: blur(8px);
    -webkit-backdrop-filter: blur(8px);
    animation: pf-dialog-in 220ms cubic-bezier(0.2, 0.8, 0.2, 1) both;
  }
  .dlg-panel {
    width: 100%;
    max-width: 440px;
    padding: 22px;
    border-radius: 12px;
    border: 1px solid rgba(103, 232, 249, 0.34);
    background: linear-gradient(180deg, rgba(14, 20, 34, 0.96), rgba(6, 9, 16, 0.98));
    box-shadow: 0 24px 60px rgba(0, 0, 0, 0.65);
    display: flex;
    flex-direction: column;
    gap: 14px;
    animation: pf-dialog-in 240ms cubic-bezier(0.2, 0.8, 0.2, 1) both;
  }
  .dlg-panel.is-danger {
    border-color: rgba(255, 77, 94, 0.48);
  }
  .dlg-head { display: flex; flex-direction: column; gap: 4px; }
  .dlg-kicker { font-size: 8.5px; letter-spacing: 0.2em; color: var(--ink-faint); }
  .dlg-panel.is-danger .dlg-kicker { color: var(--alert); }
  .dlg-title { margin: 0; font-size: 16px; letter-spacing: 0.06em; color: var(--ink-hi, var(--ink)); }
  .dlg-desc { margin: 0; font-size: 12.5px; line-height: 1.55; color: var(--ink-dim); }
  .dlg-actions { display: flex; justify-content: flex-end; flex-wrap: wrap; gap: 8px; padding-top: 4px; }
  .dlg-btn {
    padding: 8px 14px;
    border-radius: 999px;
    font-size: 9.5px;
    letter-spacing: 0.14em;
    border: 1px solid var(--acc);
    background: rgba(0, 229, 255, 0.16);
    color: var(--ink-hi, var(--ink));
    cursor: pointer;
    transition: opacity 150ms cubic-bezier(0.2, 0.8, 0.2, 1), transform 150ms cubic-bezier(0.2, 0.8, 0.2, 1);
  }
  .dlg-btn.is-cancel {
    border-color: rgba(122, 160, 210, 0.28);
    background: transparent;
    color: var(--ink-dim);
  }
  .dlg-btn.is-danger {
    border-color: var(--alert);
    background: var(--alert-dim, rgba(255, 77, 94, 0.16));
    color: var(--ink-hi, var(--ink));
  }
  .dlg-btn:hover:not(:disabled) { opacity: 0.9; transform: translateY(-1px); }
  .dlg-btn:active:not(:disabled) { transform: scale(0.97); opacity: 0.82; }
  .dlg-btn:focus-visible { outline: 2px solid var(--proof, var(--acc)); outline-offset: 2px; }
  .dlg-btn:disabled { opacity: 0.45; cursor: not-allowed; }
  .dlg-btn.is-loading { cursor: wait; opacity: 0.72; }

  @keyframes pf-dialog-in {
    from { opacity: 0; transform: translateY(8px) scale(0.985); }
    to { opacity: 1; transform: translateY(0) scale(1); }
  }

  @media (prefers-reduced-motion: reduce) {
    .dlg-scrim, .dlg-panel { animation-name: none; transform: none; transition: none; }
    .dlg-btn { transition: none; }
  }
  :global(:root[data-reduced-motion="true"]) .dlg-scrim,
  :global(:root[data-reduced-motion="true"]) .dlg-panel { animation: none; transform: none; }
  :global(:root[data-reduced-motion="true"]) .dlg-btn { transition: none; }
</style>
