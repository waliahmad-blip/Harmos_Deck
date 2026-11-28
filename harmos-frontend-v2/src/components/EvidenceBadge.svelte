<script lang="ts">
  import type { EvidenceLabel, RecordClass, KeyClass, VerificationState } from "../lib/evidence";

  interface Props {
    label: EvidenceLabel;
    recordClass: RecordClass;
    keyClass: KeyClass;
    verification: VerificationState;
  }

  let { label, recordClass, keyClass, verification }: Props = $props();

  const invalid = $derived(recordClass === "DEMONSTRATION" && keyClass !== "DEV");
  const glyph = $derived.by(() => {
    switch (label) {
      case "MLDSA87": return "◈";
      case "SHARED_SECRET_MAC": return "⚿";
      case "EXTERNAL_RECORDED": return "↧";
      case "NONE": return "∅";
      case "PROTOCOL_MANDATED": return "⌘";
    }
  });
</script>

<span
  class="evidence-seal"
  data-label={label}
  data-record={recordClass}
  data-key={keyClass}
  data-verification={verification}
  class:invalid
  role="status"
  aria-label="{label} evidence, {recordClass} record, {keyClass} key, {verification}"
>
  {#if invalid}
    <span class="seal-glyph" aria-hidden="true">!</span>
    <span class="seal-label">REFUSED</span>
    <span class="seal-sub">SANDBOX PROOF (NON-PRODUCTION KEY)</span>
  {:else}
    <span class="seal-glyph" aria-hidden="true">{glyph}</span>
    <span class="seal-label">{label}</span>
    <span class="seal-record">{recordClass}</span>
    <span class="seal-key" class:dev={keyClass === "DEV"} class:undeclared={keyClass === "UNDECLARED"}>{keyClass}</span>
    <span class="seal-verify">{verification}</span>
  {/if}
</span>

<style>
  .evidence-seal {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    padding: 5px 9px;
    border-radius: 7px;
    border: 1px solid var(--line-strong);
    background: var(--bg-card);
    font-family: var(--font-mono);
    font-size: 9px;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--ink-dim);
    transition: border-color 0.2s ease, box-shadow 0.2s ease, color 0.2s ease;
  }
  .seal-glyph { font-size: 12px; line-height: 1; }
  .seal-label { font-weight: 600; color: var(--ink); }
  .seal-record, .seal-key, .seal-verify { padding: 2px 5px; border-radius: 4px; border: 1px solid var(--line); }
  .seal-key.dev { color: var(--amber); border-color: var(--amber); box-shadow: 0 0 10px var(--amber-glow); font-weight: 700; }
  .seal-key.undeclared {
    color: var(--ink-faint); border-style: dashed; border-color: var(--line-strong);
    letter-spacing: 0.14em; font-style: italic;
    background: repeating-linear-gradient(135deg, rgba(148,182,226,0.05) 0 4px, transparent 4px 8px);
  }
  .evidence-seal[data-key="UNDECLARED"][data-verification="verified"] { border-color: var(--amber); box-shadow: 0 0 12px var(--amber-glow); }
  .evidence-seal[data-record="DEMONSTRATION"] { border-style: dashed; border-color: var(--amber); }
  .evidence-seal[data-label="MLDSA87"] .seal-glyph { color: var(--proof); }
  .evidence-seal[data-label="EXTERNAL_RECORDED"] .seal-glyph { color: var(--ink-dim); }
  .evidence-seal[data-label="NONE"] .seal-glyph { color: var(--ink-faint); }
  .evidence-seal[data-label="PROTOCOL_MANDATED"] .seal-glyph { color: var(--ink-dim); }
  .evidence-seal[data-verification="verified"] { border-color: var(--proof); box-shadow: 0 0 14px var(--proof-glow); }
  .evidence-seal[data-verification="verified"] .seal-verify { color: var(--proof); border-color: var(--proof); }
  .evidence-seal[data-verification="failed"] { border-color: var(--alert); }
  .evidence-seal[data-verification="failed"] .seal-verify { color: var(--alert); border-color: var(--alert); }
  .evidence-seal[data-verification="unverified"] .seal-verify { color: var(--ink-faint); }
  .evidence-seal.invalid { border-color: var(--alert); color: var(--alert); }
  .seal-sub { color: var(--alert); }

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
