<script lang="ts">
  import { onMount, onDestroy } from "svelte";

  interface Props {
    checked: boolean;
    clear: boolean;
    reason: string;
  }

  let { checked, clear, reason }: Props = $props();

  const status = $derived(!checked ? "unchecked" : clear ? "clear" : "refused");
  const headline = $derived.by(() => {
    if (status === "unchecked") return "REVOCATION UNCHECKED";
    if (status === "clear") return "REVOCATION CLEAR";
    return "REVOCATION REFUSED";
  });
  const detail = $derived.by(() => {
    if (status === "unchecked") {
      return "The signed revocation list was not checked. Verification is incomplete; this receipt cannot be treated as fully verified.";
    }
    if (status === "clear") {
      return "The signer was checked against the signed revocation list and is not revoked.";
    }
    return reason || "The signer is revoked or the revocation check failed. This receipt refuses.";
  });

  let armed = $state(false);
  let timer: ReturnType<typeof setTimeout> | undefined;
  onMount(() => { timer = setTimeout(() => (armed = true), 60); });
  onDestroy(() => { if (timer) clearTimeout(timer); });
</script>

<section class="revocation-gate" data-status={status} class:armed role="status" aria-live="polite">
  <div class="rg-seal" aria-hidden="true">
    <span class="rg-ring"></span>
    <span class="rg-scan"></span>
    <span class="rg-core">{status === "clear" ? "✓" : status === "refused" ? "✕" : "?"}</span>
  </div>
  <div class="rg-copy">
    <h3 class="mono">{headline}</h3>
    <p class="rg-detail">{detail}</p>
    {#if reason && status === "refused"}
      <p class="rg-reason mono">{reason}</p>
    {/if}
    <div class="rg-facts mono">
      <span data-ok={checked}>revocation_checked: {checked ? "true" : "false"}</span>
      <span data-ok={clear}>revocation_clear: {clear ? "true" : "false"}</span>
    </div>
  </div>
</section>

<style>
  .revocation-gate {
    display: flex;
    gap: 16px;
    align-items: flex-start;
    border: 1px solid var(--line);
    border-radius: 12px;
    padding: 16px;
    margin: 18px 0;
    background: var(--bg-card);
    opacity: 0;
    transform: translateY(8px);
    transition: opacity 0.4s ease, transform 0.4s ease, border-color 0.3s ease, box-shadow 0.3s ease;
  }
  .revocation-gate.armed { opacity: 1; transform: none; }
  .revocation-gate[data-status="unchecked"] { border-color: var(--amber); }
  .revocation-gate[data-status="clear"] { border-color: var(--proof); box-shadow: 0 0 18px var(--proof-glow); }
  .revocation-gate[data-status="refused"] { border-color: var(--alert); box-shadow: 0 0 18px var(--alert-dim); }
  .rg-seal { position: relative; flex: none; width: 54px; height: 54px; display: grid; place-items: center; }
  .revocation-gate[data-status="unchecked"] .rg-seal { color: var(--amber); }
  .revocation-gate[data-status="clear"] .rg-seal { color: var(--proof); }
  .revocation-gate[data-status="refused"] .rg-seal { color: var(--alert); }
  .rg-ring { position: absolute; inset: 0; border-radius: 50%; border: 1px solid currentColor; opacity: 0.45; transition: box-shadow 0.3s ease, opacity 0.3s ease; }
  .armed .rg-ring { opacity: 1; box-shadow: 0 0 16px currentColor; }
  .rg-scan { position: absolute; left: 0; top: 50%; width: 100%; height: 1px; background: currentColor; opacity: 0.65; transform: translateX(-100%); transition: transform 0.8s ease; }
  .armed .rg-scan { transform: translateX(100%); }
  .rg-core { font-size: 22px; font-weight: 700; text-shadow: 0 0 12px currentColor; transition: color 0.3s ease; }
  .rg-copy { min-width: 0; }
  h3 { margin: 0 0 6px; font-size: 10px; letter-spacing: 0.2em; color: var(--ink); }
  .rg-detail { margin: 0; color: var(--ink-dim); font-size: 12px; line-height: 1.6; }
  .rg-reason { margin: 8px 0 0; color: var(--alert); font-size: 10px; word-break: break-word; }
  .rg-facts { display: flex; gap: 12px; flex-wrap: wrap; margin-top: 10px; font-size: 9px; letter-spacing: 0.1em; color: var(--ink-faint); }
  .rg-facts span[data-ok="true"] { color: var(--intel); }
  .rg-facts span[data-ok="false"] { color: var(--amber); }
  @media (max-width: 560px) { .revocation-gate { flex-direction: column; } }
  @media (prefers-reduced-motion: reduce) { .revocation-gate, .rg-ring, .rg-scan, .rg-core { transition: none; } }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }
</style>
