<script lang="ts">
  import type { ReferenceStatus } from "../lib/evidence";

  interface Props {
    source: string;
    asOf: string;
    cadence: string;
    status: ReferenceStatus;
  }

  let { source, asOf, cadence, status }: Props = $props();
</script>

<span class="reference-chip" data-status={status} role="note" aria-label="Reference feed {source}, as of {asOf}, {cadence}, {status}">
  <span class="feed-icon" aria-hidden="true">≋</span>
  <span class="ref-source">{source}</span>
  <span class="ref-asof">as-of {asOf}</span>
  <span class="ref-cadence">{cadence}</span>
  <span class="ref-status">{status}</span>
</span>

<style>
  .reference-chip {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    padding: 4px 8px;
    border-radius: 999px;
    border: 1px solid var(--line-strong);
    background: transparent;
    font-family: var(--font-mono);
    font-size: 9px;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--ink-dim);
    transition: border-color 0.2s ease, color 0.2s ease, opacity 0.2s ease;
  }
  .feed-icon { color: var(--proof); }
  .ref-source { color: var(--ink); font-weight: 600; }
  .ref-status { padding: 1px 5px; border-radius: 999px; border: 1px solid var(--line); }
  .reference-chip[data-status="fresh"] { border-color: var(--proof); }
  .reference-chip[data-status="fresh"] .ref-status { color: var(--proof); border-color: var(--proof); }
  .reference-chip[data-status="stale"] { border-color: var(--amber); }
  .reference-chip[data-status="stale"] .ref-status { color: var(--amber); border-color: var(--amber); }
  .reference-chip[data-status="unavailable"] { opacity: 0.6; border-color: var(--line); }
  .reference-chip[data-status="unavailable"] .ref-status { color: var(--ink-faint); }

  /* Reduced motion: durations collapse rather than vanish, so animationend
     still fires and nothing that waits on it hangs. */
  @media (prefers-reduced-motion: reduce) {
    *, *::before, *::after {
      animation-duration: .001ms !important;
      animation-iteration-count: 1 !important;
      transition-duration: .001ms !important;
      scroll-behavior: auto !important;
    }
  }
</style>
