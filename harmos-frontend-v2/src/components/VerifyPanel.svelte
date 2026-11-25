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
      {/each}
    </ol>
  {/if}
</section>

<style>
  .verify-panel {
    display: grid;
    gap: 0.75rem;
  }

  .verify-panel form {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
    align-items: center;
  }

  .receipt-label {
    display: flex;
    gap: 0.375rem;
    align-items: center;
  }

  .status {
    margin: 0;
  }

  .chain {
    display: grid;
    gap: 0.5rem;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .step {
    padding: 0.5rem 0;
    border-bottom: 1px solid rgb(var(--pal-e3e8ee));
  }

  .step .state {
    font-weight: 600;
    margin-right: 0.5rem;
  }

  .step .name {
    font-weight: 600;
  }

  .step[data-state='done'] .state {
    color: rgb(var(--pal-1a7f37));
  }

  .step[data-state='failed'] .state {
    color: rgb(var(--pal-b42318));
  }

  .step[data-state='not-yet'] .state {
    color: rgb(var(--pal-5a6b7a));
  }

  .step .detail {
    display: block;
  }

  .step .provenance {
    display: block;
    color: rgb(var(--pal-5a6b7a));
    font-style: italic;
  }
</style>
