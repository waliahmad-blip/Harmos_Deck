<script lang="ts">
  // One sealed transition. The source line is the point: an event seen at the
  // ceremony is not the same evidence as an event read back from the ledger.
  import { eventTone, eventMeaning, shortId, sealAge, type SealEvent } from "../lib/sealEvents";

  let { event, now = Date.now() }: { event: SealEvent; now?: number } = $props();
  let copied = $state("");
  let announce = $state("");

  const tone = $derived(eventTone(event.event_type));
  const meaning = $derived(eventMeaning(event.event_type));
  const age = $derived(sealAge(event.occurred_at, now));

  async function copy(v: string): Promise<void> {
    try { await navigator.clipboard.writeText(v); copied = v; announce = "Identifier copied."; }
    catch { announce = "Copy was blocked by the browser."; }
  }
</script>

<article class="se {tone}" aria-label="Seal event {event.event_type}">
  <header class="se-head">
    <span class="se-dot" aria-hidden="true"></span>
    <h4 class="se-type mono">{event.event_type.replace(/_/g, " ")}</h4>
    {#if age}<span class="se-age mono">{age}</span>{/if}
  </header>

  <p class="se-meaning">{meaning}</p>

  <div class="se-ids">
    {#if event.credential_id}
      <button type="button" class="se-id mono" onclick={() => copy(event.credential_id ?? "")}
        title="Copy credential id">
        <span class="se-k">CRED</span>{shortId(event.credential_id)}{copied === event.credential_id ? " ✓" : ""}
      </button>
    {/if}
    {#if event.principal_id}
      <button type="button" class="se-id mono" onclick={() => copy(event.principal_id ?? "")}
        title="Copy principal id">
        <span class="se-k">PRIN</span>{shortId(event.principal_id)}{copied === event.principal_id ? " ✓" : ""}
      </button>
    {/if}
    {#if event.actor_id}<span class="se-actor mono">by {event.actor_id}</span>{/if}
  </div>

  {#if event.prev_hash || event.payload_hash}
    <div class="se-chain mono" aria-label="Seal chain link">
      <span>{shortId(event.prev_hash, 10) || "genesis"}</span>
      <i aria-hidden="true">→</i>
      <span class="se-now">{shortId(event.payload_hash, 10)}</span>
    </div>
  {/if}

  <p class="se-source">
    {#if event.source === "ceremony"}
      Observed at the ceremony. The service appends this event to its seal chain; no read endpoint
      exposes that chain yet, so it is not shown here as a ledger entry.
    {:else}
      Read back from the seal ledger.
    {/if}
  </p>
  <p class="sr-only" role="status" aria-live="polite">{announce}</p>
</article>

<style>
  .se { border: 1px solid var(--line); border-left-width: 2px; border-radius: 9px; padding: 10px 12px;
    background: color-mix(in oklch, var(--ink) 4%, transparent); animation: se-in .34s cubic-bezier(.2,1,.4,1) both; }
  .se.good { border-left-color: var(--ok); }
  .se.info { border-left-color: var(--acc-soft); }
  .se.warn { border-left-color: var(--warn-hi); }
  .se.bad { border-left-color: var(--bad); }
  .se-head { display: flex; align-items: center; gap: 8px; margin-bottom: 6px; }
  .se-dot { width: 6px; height: 6px; border-radius: 50%; flex: none; animation: se-pulse 2.4s ease-in-out infinite; }
  .se.good .se-dot { background: var(--ok); box-shadow: 0 0 8px color-mix(in oklch, var(--ok) 65%, transparent); }
  .se.info .se-dot { background: var(--acc-soft); box-shadow: 0 0 8px color-mix(in oklch, var(--acc-soft) 65%, transparent); }
  .se.warn .se-dot { background: var(--warn-hi); }
  .se.bad .se-dot { background: var(--bad); }
  .se-type { margin: 0; flex: 1; font: 700 9px/1 var(--mono, monospace); letter-spacing: .18em; color: var(--ink); }
  .se-age { font-size: 8px; color: var(--ink-faint); }
  .se-meaning { margin: 0 0 8px; font-size: 9.5px; line-height: 1.55; color: var(--ink-dim); }
  .se-ids { display: flex; gap: 7px; flex-wrap: wrap; align-items: center; margin-bottom: 7px; }
  .se-id { display: inline-flex; gap: 6px; align-items: center; padding: 4px 8px; border-radius: 6px;
    cursor: pointer; font-size: 9px; color: var(--ink); background: color-mix(in oklch, var(--ink) 6%, transparent);
    border: 1px solid var(--line); transition: border-color .16s ease, color .16s ease; }
  .se-id:hover { border-color: color-mix(in oklch, var(--acc-soft) 50%, transparent); color: var(--acc-soft); }
  .se-id:focus-visible { outline: 2px solid var(--acc-soft); outline-offset: 2px; }
  .se-k { font-size: 7px; letter-spacing: .14em; color: var(--ink-faint); }
  .se-actor { font-size: 8px; color: var(--ink-faint); }
  .se-chain { display: flex; gap: 7px; align-items: center; font-size: 8.5px; color: var(--ink-faint); margin-bottom: 7px; }
  .se-chain i { font-style: normal; color: var(--acc-soft); }
  .se-chain .se-now { color: var(--ink-dim); }
  .se-source { margin: 0; font-size: 8px; line-height: 1.5; color: var(--ink-faint); }
  .sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
  @keyframes se-in { from { opacity: 0; transform: translateY(5px); } to { opacity: 1; transform: translateY(0); } }
  @keyframes se-pulse { 0%,100% { opacity: 1; } 50% { opacity: .45; } }
  @media (prefers-reduced-motion: reduce) {
    .se, .se-dot { animation: none; }
    .se-id { transition: none; }
  }
</style>
