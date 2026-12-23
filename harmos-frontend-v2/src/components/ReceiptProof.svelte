<script lang="ts">
  import ProvChip from "./ProvChip.svelte";
  // Prove this receipt is in the ledger, from the receipt itself. Both legs are
  // recomputed in this browser; a proof missing its audit path says INCOMPLETE.
  import { loadReceiptProof, verifyReceiptProof, type PartialProof } from "../lib/receiptProof";
  import { verdictFor, type LegFacts } from "../lib/proofVerdict";

  let { receiptId }: { receiptId: string } = $props();
  let proof = $state<PartialProof | null>(null);
  let live = $state(false);
  let why = $state("");
  let day = $state<LegFacts>({ present: false, ok: false, reason: "", size: 0, hops: 0 });
  let cp = $state<LegFacts>({ present: false, ok: false, reason: "", size: 0, hops: 0 });
  let leafOk = $state<boolean | null>(null);
  let anchor = $state("");
  let busy = $state(false);
  let ran = $state(false);
  let copied = $state(false);
  let announce = $state("");

  const verdict = $derived(verdictFor({ live, day, checkpoint: cp, leafOk, why }));

  async function run(): Promise<void> {
    if (busy) return;
    busy = true; ran = false; copied = false; why = "";
    try {
      const r = await loadReceiptProof(receiptId);
      live = r.source === "live"; why = r.reason ?? ""; proof = r.value;
      if (live) {
        const v = await verifyReceiptProof(r.value ?? {});
        day = v.day; cp = v.checkpoint; leafOk = v.leafOk; anchor = v.anchor;
      } else {
        day = { present: false, ok: false, reason: "", size: 0, hops: 0 };
        cp = { present: false, ok: false, reason: "", size: 0, hops: 0 };
        leafOk = null; anchor = "";
      }
    } catch (e) {
      live = false;
      proof = null;
      day = { present: false, ok: false, reason: "", size: 0, hops: 0 };
      cp = { present: false, ok: false, reason: "", size: 0, hops: 0 };
      leafOk = null; anchor = "";
      why = e instanceof Error ? e.message : "Could not check inclusion proof.";
    } finally {
      ran = true; busy = false;
    }
    announce = `${verdict.label}. ${verdict.detail}`;
  }

  async function copyRoot(): Promise<void> {
    const root = (proof?.checkpoint as { root?: string } | undefined)?.root ?? (proof?.day as { root?: string } | undefined)?.root;
    if (!root) return;
    try { await navigator.clipboard.writeText(root); copied = true; announce = "Root copied."; }
    catch { announce = "Copy was blocked by the browser."; }
  }
</script>

<section class="rp" aria-label="Inclusion proof for this receipt">
  <header class="rp-head">
    <h4 class="rp-title">INCLUSION PROOF</h4>
    <ProvChip source={busy ? "sim" : !ran ? undefined : live ? "live" : "mock"} title={why || undefined} />
    {#if ran}<span class="rp-pill {verdict.kind}">{verdict.label}</span>{/if}
    <span class="rp-gap"></span>
    <button type="button" class="rp-run" onclick={run} disabled={busy}>
      {busy ? "RECOMPUTING…" : ran ? "RE-VERIFY" : "PROVE INCLUSION"}
    </button>
  </header>

  {#if !ran}
    <p class="rp-hint">Recomputes the leaf hash and walks both audit paths in this browser. Nothing is trusted because the server said it.</p>
  {:else}
    <p class="rp-detail {verdict.kind}">{verdict.detail}</p>

    {#if live}
      <ul class="rp-legs">
        {#each [{ n: "DAY", l: day }, { n: "CHECKPOINT", l: cp }] as row, i (row.n)}
          <li style="--i:{i}">
            <span class="rp-legname mono">{row.n}</span>
            {#if row.l.present}
              <span class="rp-hops" aria-label="{row.l.hops} audit hops">
                {#each Array(Math.min(row.l.hops, 12)) as _, k (k)}<i style="--k:{k}"></i>{/each}
              </span>
              <span class="rp-legmeta mono">{row.l.size.toLocaleString()} leaves · {row.l.hops} hops</span>
              <span class="rp-legstate mono" class:ok={row.l.ok} class:bad={!row.l.ok}>{row.l.ok ? "MATCH" : "MISMATCH"}</span>
            {:else}
              <span class="rp-legmeta mono missing">missing {row.l.reason}</span>
            {/if}
          </li>
        {/each}
      </ul>

      <div class="rp-foot mono">
        {#if leafOk !== null}
          <span class="rp-leaf" class:ok={leafOk} class:bad={!leafOk}>leaf hash {leafOk ? "verified" : "mismatch"}</span>
        {/if}
        {#if anchor}<span class="rp-anchor">{anchor}</span>{/if}
        <button type="button" class="rp-copy" onclick={copyRoot}>{copied ? "ROOT COPIED ✓" : "COPY ROOT"}</button>
      </div>
    {/if}
  {/if}
  <p class="sr-only" role="status" aria-live="polite">{announce}</p>
</section>

<style>
  .rp { margin-top: 11px; border: 1px solid var(--line); border-radius: 10px; padding: 11px 13px;
    background: radial-gradient(120% 100% at 0% 0%, color-mix(in oklch, var(--ok) 5%, transparent), transparent 62%),
      color-mix(in oklch, var(--ink) 4%, transparent); }
  .rp-head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-bottom: 8px; }
  .rp-gap { flex: 1; }
  .rp-title { margin: 0; font: 700 9px/1 var(--mono, monospace); letter-spacing: .22em; color: var(--ink); }
  .rp-pill { font: 700 7.5px/1 var(--mono, monospace); letter-spacing: .14em; padding: 4px 8px; border-radius: 999px;
    animation: rp-pop .3s cubic-bezier(.2,1.3,.4,1) both; }
  .rp-pill.good { color: var(--ok); background: color-mix(in oklch, var(--ok) 13%, transparent); border: 1px solid color-mix(in oklch, var(--ok) 50%, transparent); }
  .rp-pill.warn { color: var(--warn-hi); background: color-mix(in oklch, var(--warn-hi) 13%, transparent); border: 1px solid color-mix(in oklch, var(--warn-hi) 50%, transparent); }
  .rp-pill.bad { color: var(--bad); background: color-mix(in oklch, var(--bad) 13%, transparent); border: 1px solid color-mix(in oklch, var(--bad) 50%, transparent); }
  .rp-pill.idle { color: var(--ink-dim); border: 1px solid var(--line); }
  .rp-run { font: 700 7.5px/1 var(--mono, monospace); letter-spacing: .16em; padding: 6px 11px; border-radius: 6px;
    cursor: pointer; color: var(--bg-void); background: var(--ok); border: 0;
    transition: transform .16s ease, filter .16s ease; }
  .rp-run:hover:not(:disabled) { transform: translateY(-1px); filter: brightness(1.08); }
  .rp-run:disabled { opacity: .5; cursor: not-allowed; }
  .rp-run:focus-visible, .rp-copy:focus-visible { outline: 2px solid var(--ok); outline-offset: 2px; }
  .rp-hint, .rp-detail { margin: 0; font-size: 9.5px; line-height: 1.55; color: var(--ink-dim); }
  .rp-detail { border-left: 2px solid var(--line); padding-left: 9px; }
  .rp-detail.good { border-left-color: var(--ok); color: var(--ok); }
  .rp-detail.warn { border-left-color: var(--warn-hi); color: var(--warn-hi); }
  .rp-detail.bad { border-left-color: var(--bad); color: var(--bad); }
  .rp-legs { list-style: none; margin: 10px 0 0; padding: 0; display: flex; flex-direction: column; gap: 6px; }
  .rp-legs li { display: flex; align-items: center; gap: 9px; flex-wrap: wrap;
    animation: rp-in .3s ease calc(var(--i) * 70ms) both; }
  .rp-legname { font-size: 7.5px; letter-spacing: .16em; color: var(--ink-dim); min-width: 74px; }
  .rp-hops { display: inline-flex; gap: 2px; align-items: center; }
  .rp-hops i { width: 3px; height: 9px; border-radius: 1px; background: var(--ok);
    animation: rp-hop .3s ease calc(var(--k) * 35ms) both; }
  .rp-legmeta { font-size: 8.5px; color: var(--ink-faint); }
  .rp-legmeta.missing { color: var(--warn-hi); }
  .rp-legstate { font-size: 7.5px; letter-spacing: .14em; padding: 2px 6px; border-radius: 999px; }
  .rp-legstate.ok { color: var(--ok); border: 1px solid color-mix(in oklch, var(--ok) 45%, transparent); }
  .rp-legstate.bad { color: var(--bad); border: 1px solid color-mix(in oklch, var(--bad) 45%, transparent); }
  .rp-foot { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; margin-top: 10px;
    padding-top: 8px; border-top: 1px dashed var(--line); font-size: 8px; color: var(--ink-faint); }
  .rp-leaf.ok { color: var(--ok); } .rp-leaf.bad { color: var(--bad); }
  .rp-copy { margin-left: auto; font: 700 7px/1 var(--mono, monospace); letter-spacing: .14em;
    padding: 5px 8px; border-radius: 999px; cursor: pointer; color: var(--acc-soft); background: transparent;
    border: 1px solid color-mix(in oklch, var(--acc-soft) 45%, transparent); transition: background .16s ease; }
  .rp-copy:hover { background: color-mix(in oklch, var(--acc-soft) 12%, transparent); }
  .sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
  @keyframes rp-pop { from { opacity: 0; transform: scale(.85); } to { opacity: 1; transform: scale(1); } }
  @keyframes rp-in { from { opacity: 0; transform: translateX(-4px); } to { opacity: 1; transform: translateX(0); } }
  @keyframes rp-hop { from { opacity: 0; transform: scaleY(.3); } to { opacity: 1; transform: scaleY(1); } }
  @media (prefers-reduced-motion: reduce) {
    .rp-pill, .rp-legs li, .rp-hops i { animation: none; }
    .rp-run, .rp-copy { transition: none; }
    .rp-run:hover:not(:disabled) { transform: none; }
  }
</style>
