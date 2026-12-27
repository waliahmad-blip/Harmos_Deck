<script lang="ts">
  import { onMount } from "svelte";
  import { askApi, normalizePublicReceipt, type PublicReceipt } from "../lib/ask.api";
  import { KUN_SPEC_PROVENANCE } from "../lib/kunNumbers";
  import ProvChip from "../components/ProvChip.svelte";

  let { receiptId = "" }: { receiptId?: string } = $props();

  let inputId = $state("");
  let loading = $state(false);
  let receipt = $state<PublicReceipt | null>(null);
  let provSource = $state<"live" | "error" | "mock">("mock");
  let errDetail = $state("");

  async function verify(id: string): Promise<void> {
    const clean = id.trim();
    if (!clean) {
      errDetail = "Enter a receipt identifier to verify against GET /v1/ask/verify/{receipt_id}.";
      return;
    }
    loading = true;
    errDetail = "";
    receipt = null;
    try {
      const raw = await askApi.verifyReceipt(clean);
      receipt = normalizePublicReceipt(raw);
      provSource = "live";
    } catch (e) {
      provSource = "error";
      errDetail = e instanceof Error ? e.message : "receipt verification failed";
    } finally {
      loading = false;
    }
  }

  onMount(() => {
    if (receiptId) {
      inputId = receiptId;
      void verify(receiptId);
    }
  });

  function onSubmit(e: SubmitEvent): void {
    e.preventDefault();
    void verify(inputId);
  }
</script>

<main class="notary-shell" aria-label="Isolated regulator receipt verifier">
  <header class="n-head">
    <div>
      <div class="n-kicker mono">NOTARY · ISOLATED REGULATOR VERIFIER · ZERO INTERNAL TELEMETRY</div>
      <h1 class="n-title font-display">RECEIPT VERIFICATION</h1>
    </div>
    <ProvChip source={provSource} title={errDetail || "GET /v1/ask/verify/{receipt_id}"} />
  </header>

  <p class="n-note mono">
    Standalone verification surface for {KUN_SPEC_PROVENANCE.projectName} ({KUN_SPEC_PROVENANCE.companyName}). Verifies what the API returns with zero internal database access, zero telemetry emission, and zero client-side Merkle root recomputation (Merkle domain tags use NUL-terminated strings such as harmos/merkle/leaf/v2-sha512, not RFC 6962 prefixes).
  </p>

  <form class="n-form" onsubmit={onSubmit}>
    <label class="n-label mono" for="notary-rid">RECEIPT IDENTIFIER</label>
    <div class="n-row">
      <input
        id="notary-rid"
        class="n-input mono"
        type="text"
        bind:value={inputId}
        placeholder="Paste receipt_id"
        autocomplete="off"
      />
      <button type="submit" class="n-btn mono" disabled={loading}>
        {loading ? "VERIFYING..." : "VERIFY RECEIPT"}
      </button>
    </div>
  </form>

  {#if errDetail}
    <div class="n-err mono" role="alert">{errDetail}</div>
  {/if}

  {#if receipt}
    <section class="n-result mono" aria-label="Verified receipt details">
      <div class="n-grid">
        <div><span>Receipt ID</span><strong>{receipt.receipt_id || "NOT REPORTED"}</strong></div>
        <div><span>Verdict State</span><strong>{receipt.verdict_state.toUpperCase()}</strong></div>
        <div><span>Signer / Algorithm</span><strong>{receipt.signer || "NOT REPORTED"}</strong></div>
        <div><span>Signature Valid</span><strong>{String(receipt.checks.signature_valid)}</strong></div>
        <div><span>Chain Link Valid</span><strong>{String(receipt.checks.chain_link_valid)}</strong></div>
        <div><span>Evidence Root Valid</span><strong>{String(receipt.checks.evidence_root_valid)}</strong></div>
        <div><span>Merkle Root</span><code>{receipt.merkle_root || "NOT REPORTED"}</code></div>
        <div><span>Evidence Root</span><code>{receipt.evidence_root || "NOT REPORTED"}</code></div>
        <div><span>Question Hash</span><code>{receipt.question_hash || "NOT REPORTED"}</code></div>
        <div><span>Answer Hash</span><code>{receipt.answer_hash || "NOT REPORTED"}</code></div>
      </div>
      {#if receipt.overturned}
        <div class="n-overturn">OVERTURNED ON APPEAL: {receipt.overturn_note || "See appeal ledger"}</div>
      {/if}
    </section>
  {/if}
</main>

<style>
  .notary-shell {
    max-width: 960px;
    margin: 2rem auto;
    padding: 1.4rem;
    border-radius: 12px;
    border: 1px solid rgb(var(--pal-10b981) / 0.4);
    background: rgb(var(--pal-080e16));
    display: flex;
    flex-direction: column;
    gap: 1rem;
  }
  .n-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 0.75rem;
  }
  .n-kicker {
    font-size: 0.68rem;
    letter-spacing: 0.14em;
    color: rgb(var(--pal-34d399));
  }
  .n-title {
    margin-top: 0.2rem;
    font-size: 1.35rem;
    letter-spacing: 0.12em;
    color: rgb(var(--pal-e8ecf1, 232 236 241));
  }
  .n-note {
    font-size: 0.74rem;
    line-height: 1.55;
    color: rgb(var(--pal-94a3b8, 148 163 184));
  }
  .n-form {
    display: flex;
    flex-direction: column;
    gap: 0.45rem;
  }
  .n-label {
    font-size: 0.68rem;
    color: rgb(var(--pal-94a3b8, 148 163 184));
  }
  .n-row {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
  }
  .n-input {
    flex: 1 1 280px;
    padding: 0.55rem 0.75rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-3a4a62));
    background: rgb(var(--pal-05070c));
    color: rgb(var(--pal-e8ecf1, 232 236 241));
    font-size: 0.82rem;
  }
  .n-btn {
    cursor: pointer;
    padding: 0.55rem 0.95rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-10b981) / 0.65);
    background: rgb(var(--pal-10b981) / 0.16);
    color: rgb(var(--pal-34d399));
    font-size: 0.74rem;
  }
  .n-err {
    padding: 0.65rem 0.8rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-f59e0b) / 0.5);
    background: rgb(var(--pal-05070c));
    color: rgb(var(--pal-f59e0b));
    font-size: 0.76rem;
  }
  .n-result {
    padding: 0.9rem;
    border-radius: 8px;
    background: rgb(var(--pal-05070c));
    border: 1px solid rgb(var(--pal-223048));
    display: flex;
    flex-direction: column;
    gap: 0.75rem;
  }
  .n-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 0.55rem;
  }
  .n-grid div {
    padding: 0.5rem 0.65rem;
    border-radius: 6px;
    background: rgb(var(--pal-080e16));
    border: 1px solid rgb(var(--pal-223048));
    display: flex;
    flex-direction: column;
    gap: 0.2rem;
  }
  .n-grid span {
    font-size: 0.64rem;
    color: rgb(var(--pal-94a3b8, 148 163 184));
    text-transform: uppercase;
  }
  .n-grid strong, .n-grid code {
    font-size: 0.74rem;
    color: rgb(var(--pal-e8ecf1, 232 236 241));
    overflow-wrap: anywhere;
  }
  .n-overturn {
    padding: 0.55rem 0.75rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-f59e0b) / 0.55);
    color: rgb(var(--pal-f59e0b));
    font-size: 0.75rem;
  }
</style>
