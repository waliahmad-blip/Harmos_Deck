<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // PopupSection — one detail block inside a DeckPopup body
  // ─────────────────────────────────────────────────────────────────────
  // The atomic section of every SystemDeck popup: a titled block with
  // label/value rows or free-form chip/list content. Rows stagger in
  // with the existing row-in vocabulary (50ms per row, --row-delay),
  // matching the SystemDeck settle rhythm the operator already knows.
  // USPTO Patent #63/915,788 · Three sovereigns. One quorum.
  // ═════════════════════════════════════════════════════════════════════
  import type { Snippet } from "svelte";

  export interface PopupRow { label: string; value: string; tone?: string; }

  let {
    title,
    rows = [],
    wide = false,
    children,
  }: {
    title: string;
    rows?: PopupRow[];
    /** Span all three popup columns (tables, logs) */
    wide?: boolean;
    children?: Snippet;
  } = $props();
</script>

<section class="ps" class:ps-wide={wide} aria-label={title}>
  <h4 class="ps-title mono">{title}</h4>
  {#if rows.length}
    <ul class="ps-rows mono">
      {#each rows as r, i (r.label + i)}
        <li class="row-in" style="--row-delay:{i * 0.05}s">
          <span class="k">{r.label}</span>
          <span class="v settle {r.tone ?? ''}">{r.value}</span>
        </li>
      {:else}
        <p class="eg-empty mono">Nothing to show in this section.</p>
      {/each}
    </ul>
  {/if}
  {#if children}
    <div class="ps-body">{@render children()}</div>
  {/if}
</section>

<style>
  .ps {
    padding: 12px 14px;
    border: 1px solid rgba(122,160,210,0.09);
    border-radius: var(--r-sm);
    background: rgba(8, 12, 18, 0.45);
    display: flex; flex-direction: column; gap: 8px;
    min-width: 0;
  }
  .ps-wide { grid-column: 1 / -1; }

  .ps-title {
    margin: 0; font-size: 8px; font-weight: 600;
    letter-spacing: 0.22em; color: var(--ink-faint);
    border-bottom: 1px dashed rgba(122,160,210,0.12);
    padding-bottom: 6px;
  }

  .ps-rows { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 5px; }
  .ps-rows li { display: flex; justify-content: space-between; align-items: baseline; gap: 10px; font-size: 9px; }
  .ps-rows .k { color: var(--ink-faint); letter-spacing: 0.06em; flex-shrink: 0; }
  .ps-rows .v { color: var(--ink); font-weight: 600; text-align: right; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .v.intel { color: var(--intel); } .v.amber { color: var(--amber); }
  .v.proof { color: var(--proof); } .v.alert { color: var(--alert); }

  .ps-body { display: flex; flex-direction: column; gap: 6px; min-height: 0; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }

  .eg-empty { margin: 8px 0; padding: 10px 12px; border-radius: 8px;
    border: 1px dashed var(--line); font-size: 9px; line-height: 1.55;
    color: var(--ink-faint); text-align: center; }
</style>
