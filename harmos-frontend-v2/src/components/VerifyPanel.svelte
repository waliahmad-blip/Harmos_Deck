<!-- src/components/VerifyPanel.svelte -->
<script lang="ts">
  import {
    buildChain,
    interpolate,
    resolveAnchorState,
    verifyMerklePath,
    type AnchorState,
    type ChainInput,
    type ChainStep,
  } from '../lib/verifyProof';
  import {
    verifyPanelCopy,
    type PanelCopy,
    type ProofPayload,
  } from '../lib/verifyCopy';

  interface Props {
    loadProof: (receiptNumber: string) => Promise<ProofPayload>;
    copy?: PanelCopy;
  }

  let { loadProof, copy = verifyPanelCopy }: Props = $props();

  type Phase = 'empty' | 'loading' | 'unreachable' | 'checked';

  let receiptNumber = $state('');
  let phase = $state<Phase>('empty');
  let payload = $state<ProofPayload | null>(null);
  let pathChecked = $state<boolean | null>(null);

  async function runCheck(): Promise<void> {
    const requested = receiptNumber.trim();
    if (requested === '') {
      phase = 'empty';
      payload = null;
      pathChecked = null;
      return;
    }
    phase = 'loading';
    payload = null;
    pathChecked = null;

    let loaded: ProofPayload;
    try {
      loaded = await loadProof(requested);
    } catch {
      // The injected call did not answer. That is "could not check" —
      // never a verdict about the receipt.
      payload = null;
      pathChecked = null;
      phase = 'unreachable';
      return;
    }
    payload = loaded;

    // The Merkle path is the one part of the chain this browser can
    // re-compute itself; signature validity stays a server verdict.
    if (
      loaded.hasReceipt &&
      loaded.receiptDigestHex !== null &&
      loaded.pathHex !== null &&
      loaded.root !== null
    ) {
      try {
        pathChecked = await verifyMerklePath(
          loaded.receiptDigestHex,
          loaded.pathHex,
          loaded.root,
        );
      } catch {
        // verifyMerklePath is written not to throw; if it ever does, the
        // honest report is that the local re-computation could not run.
        pathChecked = null;
      }
    }
    phase = 'checked';
  }

  function handleSubmit(event: SubmitEvent): void {
    event.preventDefault();
    void runCheck();
  }

  let chainInput = $derived.by(
    (): ChainInput | null =>
      payload === null
        ? null
        : {
            digestAlgorithm: typeof payload?.digest_algorithm === 'string' ? payload.digest_algorithm : null,
      hasReceipt: payload.hasReceipt,
            signatureOk: payload.signatureOk,
            signatureHex: typeof payload.signatureHex === 'string' ? payload.signatureHex : null,
            publicKeyHex: typeof payload.publicKeyHex === 'string' ? payload.publicKeyHex : null,
            fingerprint: payload.fingerprint,
            pathChecked,
            root: payload.root,
            blockHeight: payload.blockHeight,
          },
  );

  let chain = $derived.by(
    (): ChainStep[] => (chainInput === null ? [] : buildChain(chainInput, copy)),
  );

  let anchor = $derived.by(
    (): AnchorState | null =>
      chainInput === null ? null : resolveAnchorState(chainInput, copy),
  );

  let statusMessage = $derived.by((): string => {
    if (phase === 'empty') {
      return copy.empty;
    }
    if (phase === 'loading') {
      return copy.checking;
    }
    if (phase === 'unreachable') {
      return copy.backendUnreachable;
    }
    if (anchor === null) {
      return copy.checking;
    }
    if (anchor.kind === 'valid') {
      return interpolate(copy.confirmedNotice, {
        blockHeight: String(anchor.blockHeight),
      });
    }
    if (anchor.kind === 'pending') {
      return copy.pendingNotice;
    }
    if (anchor.kind === 'invalid') {
      return interpolate(copy.invalidNotice, {
        step: copy.steps[anchor.failedStep].label,
      });
    }
    return anchor.reason;
  });
</script>

<section class="verify-panel">
  <h2>{copy.heading}</h2>
  <p class="intro">{copy.intro}</p>

  <form onsubmit={handleSubmit}>
    <label class="receipt-label">
      {copy.inputLabel}
      <input type="text" bind:value={receiptNumber} autocomplete="off" aria-label="Receipt number" />
    </label>
    <button type="submit" disabled={phase === 'loading'}>{copy.checkButton}</button>
  </form>

  <p class="status" role="status" aria-live="polite">{statusMessage}</p>

  {#if chain.length > 0}
    <ol class="chain">
      {#each chain as step (step.id)}
        <li class="step" data-state={step.state} data-provenance={step.provenance}>
          <span class="state">{copy.stateLabel[step.state]}</span>
          <span class="name">{copy.steps[step.id].label}</span>
          <span class="detail">{step.detail}</span>
          <span class="provenance">{copy.provenanceLabel[step.provenance]}</span>
        </li>
      {:else}
        <p class="eg-empty mono">No verification chain yet. Run a check to build it.</p>
      {/each}
    </ol>
  {/if}
</section>

<style>
  .verify-panel {
    display: grid; gap: 14px;
    animation: vp-in .32s cubic-bezier(.2,.7,.2,1) both;
  }
  .verify-panel h2 {
    margin: 0; font-family: var(--font-mono); font-size: 12px; font-weight: 700;
    letter-spacing: .18em; text-transform: uppercase; color: rgb(var(--pal-00e5ff));
  }
  .intro { margin: 0; max-width: 64ch; font-size: 12px; line-height: 1.6; color: rgb(var(--pal-7aa0d2) / 0.92); }

  .verify-panel form {
    display: flex; flex-wrap: wrap; gap: 9px; align-items: center;
    padding: 12px; border-radius: var(--r-md, 4px);
    border: 1px solid rgb(var(--pal-ffffff) / 0.09);
    background: linear-gradient(180deg, rgb(var(--pal-ffffff) / 0.03), rgb(var(--pal-000000) / 0.14));
  }
  .receipt-label {
    display: flex; gap: 8px; align-items: center; flex: 1 1 260px; min-width: 0;
    font-family: var(--font-mono); font-size: 9.5px; letter-spacing: .16em;
    text-transform: uppercase; color: rgb(var(--pal-7aa0d2) / 0.9);
  }
  .verify-panel input {
    flex: 1; min-width: 0; box-sizing: border-box; padding: 9px 11px;
    font-family: var(--font-mono); font-size: 12px; color: rgb(var(--pal-ffffff) / 0.95);
    background: rgb(var(--pal-000000) / 0.3); border: 1px solid rgb(var(--pal-ffffff) / 0.14);
    border-radius: var(--r-sm, 3px); transition: border-color .16s ease, box-shadow .16s ease;
  }
  .verify-panel input:hover { border-color: rgb(var(--pal-ffffff) / 0.26); }
  .verify-panel input:focus-visible {
    outline: none; border-color: rgb(var(--pal-00e5ff));
    box-shadow: 0 0 0 3px rgb(var(--pal-00e5ff) / 0.24);
  }
  .verify-panel button {
    padding: 9px 18px; cursor: pointer; font-family: var(--font-mono);
    font-size: 10.5px; font-weight: 700; letter-spacing: .14em; text-transform: uppercase;
    color: var(--sc-azure-6-2); background: linear-gradient(92deg, rgb(var(--pal-00e5ff)), rgb(var(--pal-7aa0d2)));
    border: none; border-radius: var(--r-sm, 3px);
    transition: transform .12s ease, filter .16s ease, box-shadow .16s ease;
    box-shadow: 0 6px 18px rgb(var(--pal-00e5ff) / 0.26);
  }
  .verify-panel button:hover:not(:disabled) { transform: translateY(-1px); filter: brightness(1.08); }
  .verify-panel button:active:not(:disabled) { transform: none; }
  .verify-panel button:focus-visible { outline: 2px solid rgb(var(--pal-ffffff)); outline-offset: 2px; }
  .verify-panel button:disabled { opacity: .45; cursor: progress; box-shadow: none; }

  .status {
    margin: 0; padding: 9px 12px; border-radius: var(--r-md, 4px);
    font-size: 11px; line-height: 1.55; color: rgb(var(--pal-7aa0d2) / 0.95);
    border: 1px solid rgb(var(--pal-ffffff) / 0.09);
    border-left: 3px solid rgb(var(--pal-7aa0d2) / 0.6);
    background: rgb(var(--pal-000000) / 0.18);
  }

  .chain { display: grid; gap: 0; margin: 0; padding: 0 0 0 26px; list-style: none; counter-reset: vp; }
  .step {
    position: relative; counter-increment: vp;
    display: grid; gap: 3px; padding: 11px 0 13px;
    border-bottom: 1px solid rgb(var(--pal-ffffff) / 0.06);
    animation: vp-step .3s ease both;
  }
  .step:last-child { border-bottom: none; }
  .step::before {
    content: counter(vp); position: absolute; left: -26px; top: 11px;
    width: 18px; height: 18px; display: grid; place-items: center;
    font-family: var(--font-mono); font-size: 9px; font-weight: 700;
    border-radius: var(--r-full, 999px); color: rgb(var(--pal-7aa0d2));
    border: 1px solid rgb(var(--pal-ffffff) / 0.16); background: rgb(var(--pal-000000) / 0.35);
  }
  .step::after {
    content: ""; position: absolute; left: -17px; top: 31px; bottom: -1px; width: 1px;
    background: rgb(var(--pal-ffffff) / 0.1);
  }
  .step:last-child::after { display: none; }

  .step .state {
    font-family: var(--font-mono); font-size: 8.5px; font-weight: 700; letter-spacing: .16em;
    text-transform: uppercase; justify-self: start; padding: 2px 7px;
    border-radius: var(--r-full, 999px); border: 1px solid currentColor;
  }
  .step .name { font-size: 12px; font-weight: 700; color: rgb(var(--pal-ffffff) / 0.93); }
  .step .detail { display: block; font-size: 11px; line-height: 1.55; color: rgb(var(--pal-7aa0d2) / 0.92); }
  .step .provenance {
    display: inline-block; justify-self: start; margin-top: 2px;
    font-family: var(--font-mono); font-size: 8px; letter-spacing: .16em; text-transform: uppercase;
    padding: 1px 6px; border-radius: var(--r-full, 999px); font-style: normal;
    border: 1px solid rgb(var(--pal-ffffff) / 0.14); color: rgb(var(--pal-7aa0d2) / 0.85);
  }
  .step[data-provenance='local'] .provenance {
    color: rgb(var(--pal-00e5ff)); border-color: rgb(var(--pal-00e5ff) / 0.45);
    background: rgb(var(--pal-00e5ff) / 0.08);
  }
  .step[data-provenance='server'] .provenance {
    color: rgb(var(--pal-ffb000)); border-color: rgb(var(--pal-f59e0b) / 0.45);
    background: rgb(var(--pal-f59e0b) / 0.08);
  }
  .step[data-state='done'] .state { color: rgb(var(--pal-22c55e)); background: rgb(var(--pal-00bb7f) / 0.1); }
  .step[data-state='done']::before { color: rgb(var(--pal-22c55e)); border-color: rgb(var(--pal-00bb7f) / 0.5); }
  .step[data-state='failed'] .state { color: rgb(var(--pal-ff4d5e)); background: rgb(var(--pal-ef4444) / 0.1); }
  .step[data-state='failed']::before { color: rgb(var(--pal-ff4d5e)); border-color: rgb(var(--pal-ef4444) / 0.55); }
  .step[data-state='not-yet'] .state { color: rgb(var(--pal-7aa0d2)); }

  @keyframes vp-in { from { opacity: 0; transform: translateY(7px); } to { opacity: 1; transform: none; } }
  @keyframes vp-step { from { opacity: 0; transform: translateX(-5px); } to { opacity: 1; transform: none; } }
  @media (max-width: 620px) {
    .verify-panel form { padding: 10px; }
    .receipt-label { flex: 1 1 100%; }
    .verify-panel button { width: 100%; }
    .chain { padding-left: 22px; }
    .step::before { left: -22px; }
    .step::after { left: -13px; }
  }
  @media (prefers-reduced-motion: reduce) {
    .verify-panel, .step { animation-duration: .001ms; }
    .verify-panel button:hover:not(:disabled) { transform: none; }
  }

  .eg-empty { margin: 8px 0; padding: 10px 12px; border-radius: 8px;
    border: 1px dashed var(--line); font-size: 9px; line-height: 1.55;
    color: var(--ink-faint); text-align: center; }
</style>
