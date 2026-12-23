<script lang="ts">
  import { onMount } from "svelte";
  import ProvChip from "../components/ProvChip.svelte";
  import VerifyPanel from "../components/VerifyPanel.svelte";
  import { gateway } from "../lib/api";
  import { loadProof as loadReceiptProof } from "../lib/trees";
  import type { ProofPayload } from "../lib/verifyCopy";

  let checkSource = $state<"live" | "sim" | "mock" | undefined>(undefined);
  let checkBusy = $state(false);
  let checkErr = $state("");
  let revLine = $state("");

  onMount(() => {
    void (async () => {
      try {
        await gateway.verify.revocationStatus();
        revLine = "Revocation status reachable.";
      } catch {
        revLine = "Revocation status unavailable.";
      }
    })();
  });

  async function loadProof(receiptNumber: string): Promise<ProofPayload> {
    checkBusy = true;
    checkErr = "";
    checkSource = "sim";
    try {
      const prov = await loadReceiptProof(receiptNumber);
      const p = prov.value;
      // Sample data must never reach the chain: anything not live is "could not check".
      if (!p || prov.source !== "live") {
        checkSource = "mock";
        checkErr = prov.reason || "The proof service did not answer.";
        throw new Error(checkErr);
      }
      checkSource = "live";
      return {
        hasReceipt: true,
        digest_algorithm: null,
        signatureHex: null,
        publicKeyHex: null,
        signatureOk: null,
        fingerprint: null,
        receiptDigestHex: p.leaf?.digest ?? null,
        pathHex: p.day?.path ?? null,
        root: p.day?.root ?? null,
        blockHeight: p.anchor?.block_height ?? null,
      };
    } catch (e) {
      checkSource = "mock";
      checkErr = e instanceof Error ? e.message : "Could not check this receipt.";
      throw e;
    } finally {
      checkBusy = false;
    }
  }
</script>

<section class="pc">
  <header class="pc-head">
    <span class="pc-eyebrow mono">CHECK A RECEIPT <ProvChip source={checkSource} title={checkErr || revLine || undefined} /></span>
    <h1 class="pc-title">Receipt proof</h1>
    <p class="pc-lede">
      Your browser recomputes the inclusion path itself. Steps this endpoint cannot supply stay
      unestablished — they are never reported as passed.
    </p>
  </header>
<p class="harmos-plain-sub" data-plain-subtitle="1">Instant signature and timestamp verification for a single receipt.</p>


  {#if checkBusy}<p class="pc-status mono" role="status">Fetching live proof…</p>{:else if checkErr}<p class="pc-status pc-err mono" role="alert">{checkErr}</p>{:else if revLine}<p class="pc-status mono">{revLine}</p>{/if}

  <div class="pc-panel">
    <VerifyPanel {loadProof} />
  </div>

  <p class="pc-src mono">SOURCE · GET /v1/trees/proof/&#123;receipt_id&#125; · Empty input shows no verdict; failed calls report an error.</p>
</section>

<style>
  .pc { max-width: 880px; margin: 0 auto; padding: 28px 20px 56px; }
  .pc-head { margin-bottom: 18px; animation: pc-in .34s cubic-bezier(.2,.7,.2,1) both; }
  .pc-eyebrow { font-size: 9.5px; letter-spacing: .26em; color: rgb(var(--pal-00e5ff)); }
  .pc-title { margin: 6px 0 8px; font-size: 26px; font-weight: 800; letter-spacing: -.01em; color: rgb(var(--pal-ffffff) / 0.94); }
  .pc-lede { margin: 0; max-width: 62ch; font-size: 12.5px; line-height: 1.6; color: rgb(var(--pal-7aa0d2) / 0.92); }
  .pc-panel { padding: 18px 20px; border-radius: var(--r-xl, 14px);
    border: 1px solid rgb(var(--pal-ffffff) / 0.09);
    background: linear-gradient(180deg, rgb(var(--pal-ffffff) / 0.035), rgb(var(--pal-000000) / 0.16));
    box-shadow: 0 16px 44px rgb(var(--pal-000000) / 0.32);
    animation: pc-in .4s cubic-bezier(.2,.7,.2,1) both .06s; }
  .pc-src { margin: 14px 0 0; font-size: 9px; letter-spacing: .16em; color: rgb(var(--pal-7aa0d2) / 0.6); }
  @keyframes pc-in { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: none; } }
  @media (max-width: 620px) {
    .pc { padding: 20px 14px 40px; }
    .pc-title { font-size: 21px; }
    .pc-panel { padding: 14px; }
  }
  @media (prefers-reduced-motion: reduce) { .pc-head, .pc-panel { animation-duration: .001ms; } }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }
  .pc-status { margin: 0 0 10px; font-size: 10px; letter-spacing: 0.08em; color: rgb(var(--pal-7aa0d2) / 0.85); }
  .pc-err { color: var(--amber); }
</style>
