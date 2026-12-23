<script lang="ts">
  import { onMount, onDestroy } from "svelte";
  import { gateway } from "../lib/api";
  import { HarmosApiError } from "../lib/apiError.js";
  import { isMldsaSignatureHex } from "../lib/mldsaKey.js";

  type Any = Record<string, unknown>;
  interface Cosigner { signer_id: string; status: string; key_fingerprint: string; algorithm?: string; }
  interface Withdrawal {
    withdrawal_id: string; wallet_id: string; amount: number; destination: string;
    reason: string; status: string; requested_by: string; requested_at?: string;
    cosigned_by?: string | null; cosigned_at?: string | null; executed_at?: string | null;
    cosign_signature_hex?: string | null;
  }
  interface Transcript { withdrawal_id: string; context: string; transcript_hex: string; signature_scheme: string; }
  interface Props {
    withdrawal: Withdrawal;
    onclose: () => void;
    onApproved: (result: Any) => Promise<void> | void;
  }
  let { withdrawal, onclose, onApproved }: Props = $props();

  let cosigners = $state<Cosigner[]>([]);
  let registryLoading = $state(true);
  let registryError = $state("");
  let selected = $state("");
  let transcript = $state<Transcript | null>(null);
  let transcriptLoading = $state(false);
  let transcriptError = $state("");
  let signatureHex = $state("");
  let submitting = $state(false);
  let submitError = $state("");
  let approved = $state<Any | null>(null);
  let copied = $state("");
  let copyTimer: ReturnType<typeof setTimeout> | undefined;
  let alive = true;
  let transcriptReq = 0;

  const eligible = $derived(cosigners.filter((c) =>
    c.status === "ACTIVE" && c.signer_id !== withdrawal.requested_by && c.algorithm === "ML-DSA-87"
  ));
  const signatureValid = $derived(isMldsaSignatureHex(signatureHex.trim()));
  const approvedSig = $derived.by(() => {
    const s = approved?.cosign_signature_hex;
    return typeof s === "string" ? s : "";
  });

  async function loadRegistry(): Promise<void> {
    registryLoading = true; registryError = "";
    try {
      const res = await gateway.custodian.cosigners() as Any;
      if (!alive) return;
      cosigners = Array.isArray(res.cosigners) ? (res.cosigners as Cosigner[]) : [];
    } catch (e) {
      if (!alive) return;
      registryError = e instanceof Error ? e.message : "cosigner registry unavailable";
    } finally {
      if (alive) registryLoading = false;
    }
  }

  async function loadTranscript(signerId: string): Promise<void> {
    const req = ++transcriptReq;
    transcriptLoading = true; transcriptError = ""; transcript = null;
    try {
      const res = await gateway.custodian.withdrawalCosignTranscript(withdrawal.withdrawal_id, signerId) as Any;
      if (!alive || req !== transcriptReq) return;
      const context = res.context;
      const transcriptHex = res.transcript_hex;
      if (typeof context !== "string" || typeof transcriptHex !== "string" ||
          context.length % 2 !== 0 || transcriptHex.length % 2 !== 0 ||
          !/^[0-9a-fA-F]+$/.test(context) || !/^[0-9a-fA-F]+$/.test(transcriptHex)) {
        throw new Error("backend transcript missing valid context/transcript_hex");
      }
      transcript = {
        withdrawal_id: String(res.withdrawal_id ?? withdrawal.withdrawal_id),
        context,
        transcript_hex: transcriptHex,
        signature_scheme: String(res.signature_scheme ?? "OFFLINE"),
      };
    } catch (e) {
      if (!alive || req !== transcriptReq) return;
      transcriptError = e instanceof Error ? e.message : "transcript unavailable";
    } finally {
      if (alive && req === transcriptReq) transcriptLoading = false;
    }
  }

  function chooseSigner(id: string): void {
    selected = id;
    transcript = null;
    transcriptError = "";
    submitError = "";
    if (id) void loadTranscript(id);
  }

  async function copy(value: string, label: string): Promise<void> {
    if (!value) return;
    try {
      await navigator.clipboard.writeText(value);
      copied = label;
      if (copyTimer) clearTimeout(copyTimer);
      copyTimer = setTimeout(() => (copied = ""), 1600);
    } catch {
      copied = "";
      submitError = "clipboard refused";
    }
  }

  async function submit(): Promise<void> {
    submitError = "";
    if (!selected) { submitError = "select a registered cosigner"; return; }
    if (selected === withdrawal.requested_by) { submitError = "Cosigner must differ from requester (four-eyes rule)"; return; }
    if (!transcript) { submitError = "fetch the backend transcript first"; return; }
    const sig = signatureHex.trim();
    if (!isMldsaSignatureHex(sig)) { submitError = "signature_hex must be exactly 9254 lowercase hex"; return; }
    submitting = true;
    try {
      const res = await gateway.custodian.approveWithdrawal(withdrawal.withdrawal_id, {
        cosigned_by: selected,
        signature_hex: sig,
      }) as Any;
      if (!alive) return;
      approved = res;
      try { await onApproved(res); } catch (e) {
        submitError = e instanceof Error ? `approved, refresh failed: ${e.message}` : "approved, refresh failed";
      }
    } catch (e) {
      if (!alive) return;
      const raw = e instanceof HarmosApiError ? `${e.status} — ${e.message}` : e instanceof Error ? e.message : "approval refused";
      // A request created before reservations existed cannot be approved:
      // the accounting drift is an operator decision, not a generic failure.
      submitError = /drift|reservation|reserved/i.test(raw)
        ? "requires operator review: this request predates fund reservation"
        : raw;
    } finally {
      if (alive) submitting = false;
    }
  }

  onMount(() => {
    alive = true;
    void loadRegistry();
    return () => { alive = false; };
  });
  onDestroy(() => { if (copyTimer) clearTimeout(copyTimer); });
</script>

<svelte:window onkeydown={(e) => { if (e.key === "Escape") onclose(); }} />

<div class="wc-overlay">
  <button class="wc-backdrop" type="button" aria-label="Close co-sign dialog" onclick={onclose}></button>
  <div class="wc-card" role="dialog" aria-modal="true" aria-label="Co-sign withdrawal">
    <header class="wc-head">
      <div>
        <span class="wc-kicker mono">FOUR-EYES · ML-DSA-87 · FIPS 204</span>
        <h3 class="font-display">CO-SIGN WITHDRAWAL</h3>
        <p class="wc-sub mono">{withdrawal.withdrawal_id} · {withdrawal.amount.toFixed(2)} → {withdrawal.destination} · requested by {withdrawal.requested_by}</p>
      </div>
      <button class="wc-x" type="button" aria-label="Close co-sign dialog" onclick={onclose}>✕</button>
    </header>

    {#if approved}
      <div class="wc-success">
        <span class="wc-seal" aria-hidden="true">✓</span>
        <h4 class="mono">CO-SIGNED</h4>
        <p class="mono">{String(approved.status ?? "EXECUTED")}</p>
        {#if approvedSig}
          <div class="wc-evidence">
            <span class="mono">COSIGN SIGNATURE · AUDIT EVIDENCE</span>
            <code class="mono" title={approvedSig}>{approvedSig.slice(0, 24)}…{approvedSig.slice(-12)}</code>
            <button class="wc-btn" type="button" onclick={() => copy(approvedSig, "sig")}>{copied === "sig" ? "COPIED ✓" : "COPY FULL 9254-HEX"}</button>
          </div>
        {:else}
          <p class="wc-warn mono">Backend did not return cosign_signature_hex.</p>
        {/if}
        <button class="wc-btn primary" type="button" onclick={onclose}>DONE</button>
      </div>
    {:else}
      {#if registryLoading}
        <p class="wc-state mono" aria-busy="true">Loading registered cosigners…</p>
      {:else if registryError}
        <p class="wc-state error mono" role="alert">REGISTRY UNAVAILABLE — {registryError}</p>
      {:else if cosigners.length === 0}
        <p class="wc-state warn mono">no registered cosign key</p>
      {:else if eligible.length === 0}
        <p class="wc-state warn mono">no registered cosign key distinct from requester</p>
      {:else}
        <label class="wc-label mono" for="wc-signer">REGISTERED CO-SIGNER</label>
        <select id="wc-signer" class="wc-select mono" bind:value={selected} onchange={() => chooseSigner(selected)}>
          <option value="">select signer</option>
          {#each eligible as c (c.signer_id)}
            <option value={c.signer_id} title={c.key_fingerprint}>{c.signer_id} · {c.key_fingerprint.slice(0, 16)}… · {c.algorithm}</option>
          {/each}
        </select>

        {#if selected}
          {#if transcriptLoading}
            <p class="wc-state mono" aria-busy="true">Fetching backend transcript…</p>
          {:else if transcriptError}
            <p class="wc-state error mono" role="alert">TRANSCRIPT REFUSED — {transcriptError}</p>
          {:else if transcript}
            <div class="wc-transcript">
              <div class="wc-trow">
                <span class="mono">CONTEXT</span>
                <code class="mono">{transcript.context}</code>
                <button class="wc-btn mini" type="button" onclick={() => copy(transcript?.context ?? "", "ctx")}>{copied === "ctx" ? "COPIED" : "COPY"}</button>
              </div>
              <div class="wc-trow">
                <span class="mono">TRANSCRIPT</span>
                <code class="mono" title={transcript.transcript_hex}>{transcript.transcript_hex.slice(0, 32)}…</code>
                <button class="wc-btn mini" type="button" onclick={() => copy(transcript?.transcript_hex ?? "", "tx")}>{copied === "tx" ? "COPIED" : "COPY"}</button>
              </div>
              <details class="wc-details">
                <summary class="mono">full transcript_hex</summary>
                <code class="wc-full mono">{transcript.transcript_hex}</code>
              </details>
              <p class="wc-hint">Sign these exact bytes with the selected cosigner key using {transcript.signature_scheme} and the context bytes from hex(context). Paste the signature below. The server looks up the public key; never send a key.</p>
            </div>
          {/if}
        {/if}

        <label class="wc-label mono" for="wc-sig">SIGNATURE_HEX</label>
        <textarea id="wc-sig" class="wc-sig mono" class:invalid={signatureHex.length > 0 && !signatureValid} bind:value={signatureHex} placeholder="9254 lowercase hex ML-DSA-87 signature"></textarea>
        <div class="wc-meta mono">{signatureHex.trim().length}/9254 · {signatureValid ? "VALID" : "lowercase hex required"}</div>

        {#if submitError}<p class="wc-state error mono" role="alert">{submitError}</p>{/if}
        <button class="wc-btn primary" type="button" onclick={submit} disabled={submitting || !selected || !transcript || !signatureValid}>
          {submitting ? "VERIFYING…" : "CO-SIGN + EXECUTE"}
        </button>
      {/if}
    {/if}
  </div>
</div>


<p class="a11y-status" role="status" aria-live="polite">{#if cosigners.length}{cosigners.length} items loaded.{:else}No items.{/if}</p>
<style>
  .wc-overlay { position: fixed; inset: 0; z-index: 10002; display: grid; place-items: center; padding: 18px; }
  .wc-backdrop { position: absolute; inset: 0; border: none; background: rgb(var(--pal-000000) / 0.62); backdrop-filter: blur(6px); cursor: default; }
  .wc-card { position: relative; width: min(680px, 100%); max-height: calc(100vh - 36px); overflow: auto; background: var(--glass-bg); border: 1px solid var(--amber); border-radius: 16px; padding: 20px; box-shadow: 0 24px 64px rgb(var(--pal-000000) / 0.6), 0 0 28px var(--amber-glow); display: grid; gap: 14px; opacity: 0; transform: translateY(8px); transition: opacity 0.25s ease, transform 0.25s ease; }
  .wc-card { opacity: 1; transform: none; }
  .wc-head { display: flex; justify-content: space-between; gap: 12px; align-items: flex-start; }
  .wc-kicker { font-size: 8px; letter-spacing: 0.2em; color: var(--amber); }
  h3 { font-size: 18px; letter-spacing: 0.08em; margin-top: 4px; }
  .wc-sub { font-size: 9px; color: var(--ink-dim); margin-top: 6px; word-break: break-word; }
  .wc-x { font: inherit; color: var(--ink-dim); background: transparent; border: 1px solid var(--line-strong); border-radius: 8px; width: 28px; height: 28px; cursor: pointer; }
  .wc-label { font-size: 8px; letter-spacing: 0.18em; color: var(--ink-faint); }
  .wc-select, .wc-sig { width: 100%; background: var(--bg-raise); border: 1px solid var(--line); border-radius: 9px; color: var(--ink); padding: 10px 12px; font-size: 11px; transition: border-color 0.2s, box-shadow 0.2s; }
  .wc-select:focus, .wc-sig:focus { outline: none; border-color: var(--proof); box-shadow: 0 0 0 1px var(--proof); }
  .wc-sig { min-height: 96px; resize: vertical; word-break: break-all; }
  .wc-sig.invalid { border-color: var(--alert); }
  .wc-meta { font-size: 8px; letter-spacing: 0.12em; color: var(--ink-faint); }
  .wc-state { font-size: 9px; letter-spacing: 0.12em; color: var(--ink-dim); }
  .wc-state.error { color: var(--alert); }
  .wc-state.warn { color: var(--amber); }
  .wc-transcript { display: grid; gap: 8px; border: 1px solid var(--line); border-radius: 10px; padding: 12px; background: var(--bg-card); }
  .wc-trow { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; gap: 8px; align-items: center; font-size: 8px; color: var(--ink-faint); }
  .wc-trow code { color: var(--ink); word-break: break-all; }
  .wc-details summary { cursor: pointer; font-size: 8px; letter-spacing: 0.14em; color: var(--proof); }
  .wc-full { display: block; margin-top: 6px; font-size: 8px; word-break: break-all; color: var(--ink-dim); }
  .wc-hint { font-size: 10px; color: var(--ink-dim); line-height: 1.6; }
  .wc-btn { font: inherit; font-size: 8px; letter-spacing: 0.14em; color: var(--ink-dim); background: var(--bg-raise); border: 1px solid var(--line-strong); border-radius: 8px; padding: 8px 11px; cursor: pointer; transition: color 0.2s, border-color 0.2s, box-shadow 0.2s; }
  .wc-btn:hover:not(:disabled) { color: var(--proof); border-color: var(--proof); box-shadow: 0 0 12px var(--proof-glow); }
  .wc-btn:disabled { opacity: 0.5; cursor: not-allowed; }
  .wc-btn.mini { padding: 4px 7px; font-size: 7px; }
  .wc-btn.primary { color: var(--bg-deep); background: linear-gradient(135deg, var(--amber), rgb(var(--pal-fbbf24))); border-color: transparent; font-weight: 700; }
  .wc-success { display: grid; gap: 12px; place-items: center; text-align: center; padding: 12px 0; }
  .wc-seal { width: 54px; height: 54px; border-radius: 50%; display: grid; place-items: center; border: 1px solid var(--intel); color: var(--intel); font-size: 24px; box-shadow: 0 0 22px var(--intel-glow); }
  .wc-evidence { display: grid; gap: 8px; width: 100%; border: 1px solid var(--proof); border-radius: 10px; padding: 12px; background: var(--proof-dim); }
  .wc-evidence span { font-size: 8px; letter-spacing: 0.16em; color: var(--proof); }
  .wc-evidence code { font-size: 9px; word-break: break-all; color: var(--ink); }
  .wc-warn { color: var(--amber); font-size: 9px; }
  @media (max-width: 560px) { .wc-trow { grid-template-columns: 1fr; } .wc-card { padding: 16px; } }
  @media (prefers-reduced-motion: reduce) { .wc-card, .wc-btn, .wc-select, .wc-sig { transition: none; } }
  /* Milled-Obsidian Cosign Micro-Detailing */
.wc-card {
    border-radius: 20px;
    border: 1px solid rgba(103, 232, 249, 0.3);
    background:
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) 10px 10px / 9px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) 10px 10px / 1.5px 9px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) calc(100% - 10px) 10px / 9px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) calc(100% - 10px) 10px / 1.5px 9px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) 10px calc(100% - 10px) / 9px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) 10px calc(100% - 10px) / 1.5px 9px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) calc(100% - 10px) calc(100% - 10px) / 9px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) calc(100% - 10px) calc(100% - 10px) / 1.5px 9px no-repeat,
      linear-gradient(168deg, rgba(13, 21, 34, 0.96), rgba(4, 8, 14, 0.99));
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.12), 0 28px 80px rgba(0, 0, 0, 0.72);
  }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  code, .mono { font-variant-numeric: tabular-nums; }

  /* A scroll container announces itself: thin themed rail, not a system bar. */
  .wc-card {
    scrollbar-width: thin;
    scrollbar-color: color-mix(in oklch, var(--ink) 24%, transparent) transparent;
  }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
