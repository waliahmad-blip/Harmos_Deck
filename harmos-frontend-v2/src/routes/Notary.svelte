<script lang="ts">
  import { onMount } from "svelte";
  import {
    askApi,
    copyText,
    normalizePublicReceipt,
    verifyLink,
    type AskLegend,
    type PublicReceipt,
  } from "../lib/ask.api";
  import { KUN_SPEC_PROVENANCE } from "../lib/kunNumbers";
  import ProvChip from "../components/ProvChip.svelte";
  import {
    contractV1,
    unwrapReceiptBundlePayload,
    type VerifyReceiptBundleResponse,
  } from "../lib/api";
  import NotaryForensicStage from "../components/NotaryForensicStage.svelte";

  let { receiptId = "" }: { receiptId?: string } = $props();

  type VerifyMode = "live" | "offline";
  let activeMode = $state<VerifyMode>("live");
  let inputId = $state("");
  let loading = $state(false);
  let receipt = $state<PublicReceipt | null>(null);
  let provSource = $state<"live" | "error" | "mock">("mock");
  let errDetail = $state("");

  // Offline JSON inspector (structural parsing only; never performs client-side RFC 6962 recomputation)
  let offlineRaw = $state("");
  let batchRaw = $state("");
  let batchBusy = $state(false);
  let batchErr = $state("");
  let batchRes = $state<{
    total: number;
    verified_count: number;
    all_valid: boolean;
    results: Array<Record<string, unknown>>;
  } | null>(null);

  async function verifyBatchOnServer(): Promise<void> {
    batchErr = "";
    batchRes = null;
    const raw = batchRaw.trim();
    if (!raw) {
      batchErr = "Paste a JSON array of receipts or an object with a receipts array.";
      return;
    }
    let parsed: unknown;
    try {
      parsed = JSON.parse(raw);
    } catch {
      batchErr = "Invalid JSON payload. Provide a valid JSON array of receipt objects.";
      return;
    }
    const receipts = Array.isArray(parsed)
      ? parsed
      : parsed && typeof parsed === "object" && Array.isArray((parsed as Record<string, unknown>).receipts)
        ? ((parsed as Record<string, unknown>).receipts as unknown[])
        : null;
    if (!receipts || receipts.length === 0) {
      batchErr = "Batch verifier requires at least 1 receipt (min_length: 1).";
      return;
    }
    batchBusy = true;
    try {
      const res = await contractV1.batchVerifyReceipts(receipts);
      batchRes = res;
    } catch (err) {
      batchErr = err instanceof Error ? err.message : "Batch verification failed";
    } finally {
      batchBusy = false;
    }
  }
  let offlineParsed = $state<PublicReceipt | null>(null);
  let offlineErr = $state("");
  let dragActive = $state(false);

  // Anonymous live legend so Notary loads rich regulator doctrine immediately
  let legend = $state<AskLegend | null>(null);
  let legendProv = $state<"live" | "error" | "mock">("mock");
  let copiedField = $state("");
  let latestStoreNotice = $state("no public receipt store initialized");
  let bundleVerifyStatus = $state("");
  let verifyingBundle = $state(false);
  let bundleAttempted = $state(false);
  let serverBundleReport = $state<VerifyReceiptBundleResponse | null>(null);

  const activeReceipt = $derived(activeMode === "live" ? receipt : offlineParsed);

  // Strict 5-boolean gate for POST /v1/receipts/verify
  const bundleFiveFlagsPass = $derived.by(() => {
    const r = serverBundleReport;
    if (!r) return false;
    return (
      r.verified === true &&
      r.pqc_valid === true &&
      r.signature_valid === true &&
      r.chain_link_valid === true &&
      r.evidence_root_valid === true &&
      r.domain_tag_valid === true &&
      !r.overturned
    );
  });

  const bundleDetailsText = $derived.by(() => {
    const d = serverBundleReport?.details;
    if (!d) return "";
    return typeof d === "string" ? d : JSON.stringify(d);
  });

  const sealPosture = $derived.by(() => {
    if (loading || verifyingBundle) {
      return {
        label: "VERIFYING",
        tone: "proof",
        sub: verifyingBundle
          ? "Submitting { receipt } bundle to POST /v1/receipts/verify..."
          : "Querying anonymous receipt endpoint...",
      };
    }
    if (errDetail && activeMode === "live") {
      return { label: "VERIFICATION REFUSED", tone: "alert", sub: errDetail };
    }
    if (activeMode === "offline") {
      if (!offlineParsed && !bundleAttempted) {
        return {
          label: "AWAITING RECEIPT",
          tone: "mute",
          sub: "Enter a receipt_id or drop an exported receipt JSON bundle.",
        };
      }
      if (offlineParsed && !bundleAttempted) {
        return {
          label: "STRUCTURAL INSPECTION ONLY",
          tone: "amber",
          sub: "Parsed offline JSON structure. Click VERIFY BUNDLE ON SERVER for authoritative 5-flag verification.",
        };
      }
      if (serverBundleReport?.overturned) {
        return {
          label: "OVERTURNED ON APPEAL",
          tone: "amber",
          sub: serverBundleReport.overturn_note || "Verdict was reversed on appeal.",
        };
      }
      if (bundleFiveFlagsPass) {
        return {
          label: "CRYPTOGRAPHICALLY VERIFIED",
          tone: "intel",
          sub: "verified=true and all 5 server flags (pqc, signature, chain_link, evidence_root, domain_tag) passed.",
        };
      }
      return {
        label: "INTEGRITY CHECK FAILED",
        tone: "alert",
        sub: offlineErr || "Bundle failed the strict 5-boolean server verification gate.",
      };
    }

    if (!receipt) {
      return { label: "AWAITING RECEIPT", tone: "mute", sub: "Enter a receipt_id or drop an exported receipt JSON bundle." };
    }
    if (receipt.overturned) {
      return { label: "OVERTURNED ON APPEAL", tone: "amber", sub: receipt.overturn_note || "Verdict was reversed on appeal." };
    }
    const liveOk =
      receipt.checks.signature_valid &&
      receipt.checks.chain_link_valid &&
      receipt.checks.evidence_root_valid;
    return liveOk
      ? { label: "CRYPTOGRAPHICALLY VERIFIED", tone: "intel", sub: "Signature, chain linkage, and evidence root verified by gateway." }
      : { label: "INTEGRITY CHECK FAILED", tone: "alert", sub: "One or more server verification checks returned false." };
  });

  const pipelineStages = $derived.by(() => {
    const busyNow = loading || verifyingBundle;
    if (activeMode === "offline") {
      const rep = serverBundleReport;
      return [
        {
          step: "01",
          name: "PQC & ENVELOPE",
          state: busyNow ? "active" : !rep ? (offlineErr ? "fail" : "idle") : rep.verified && rep.pqc_valid ? "pass" : "fail",
          detail: rep ? `verified=${String(rep.verified)} · pqc=${String(Boolean(rep.pqc_valid))}` : "POST /v1/receipts/verify",
        },
        {
          step: "02",
          name: "SIGNATURE",
          state: !rep ? "idle" : rep.signature_valid === true ? "pass" : "fail",
          detail: rep ? `signature_valid=${String(Boolean(rep.signature_valid))}` : "Post-quantum signature",
        },
        {
          step: "03",
          name: "CHAIN LINK",
          state: !rep ? "idle" : rep.chain_link_valid === true ? "pass" : "fail",
          detail: rep ? `chain_link_valid=${String(Boolean(rep.chain_link_valid))}` : "Append-only chronicle",
        },
        {
          step: "04",
          name: "EVIDENCE & TAG",
          state: !rep ? "idle" : rep.evidence_root_valid === true && rep.domain_tag_valid === true ? "pass" : "fail",
          detail: rep ? (rep.merkle_domain_tag || "domain_tag checked") : "harmos/merkle/leaf/v2-sha512",
        },
        {
          step: "05",
          name: "REVOCATION & APPEAL",
          state: !rep ? "idle" : rep.overturned ? "warn" : rep.revocation_checked && rep.revocation_clear === false ? "fail" : "pass",
          detail: rep
            ? rep.overturned
              ? "Overturned on appeal"
              : `rev_clear=${String(rep.revocation_clear ?? "n/a")}`
            : "Revocation & appeal check",
        },
      ];
    }

    const r = receipt;
    return [
      {
        step: "01",
        name: "API LOOKUP",
        state: busyNow ? "active" : r ? "pass" : errDetail ? "fail" : "idle",
        detail: r
          ? "Found " + (r.receipt_id || "receipt").slice(0, 14)
          : errDetail
            ? "Lookup failed"
            : "GET /v1/ask/verify/{id}",
      },
      {
        step: "02",
        name: "SIGNATURE",
        state: !r ? "idle" : r.checks.signature_valid ? "pass" : "fail",
        detail: r ? r.signer || "Signer reported" : "Post-quantum signature",
      },
      {
        step: "03",
        name: "CHAIN LINK",
        state: !r ? "idle" : r.checks.chain_link_valid ? "pass" : "fail",
        detail: r ? (r.checks.chain_link_valid ? "Prev-hash intact" : "Link mismatch") : "Append-only chronicle",
      },
      {
        step: "04",
        name: "EVIDENCE ROOT",
        state: !r ? "idle" : r.checks.evidence_root_valid ? "pass" : "fail",
        detail: r ? "NUL-terminated domain tag" : "harmos/merkle/leaf/v2-sha512",
      },
      {
        step: "05",
        name: "APPEAL STATUS",
        state: !r ? "idle" : r.overturned ? "warn" : "pass",
        detail: r ? (r.overturned ? "Overturned" : "Standing verdict") : "Appeal docket check",
      },
    ];
  });

  async function verify(id: string): Promise<void> {
    const clean = id.trim();
    if (!clean) {
      errDetail = "Enter a receipt identifier to verify against GET /v1/ask/verify/{receipt_id}.";
      return;
    }
    activeMode = "live";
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

  function inspectOfflineJson(): void {
    offlineErr = "";
    offlineParsed = null;
    bundleAttempted = false;
    serverBundleReport = null;
    bundleVerifyStatus = "";
    const trimmed = offlineRaw.trim();
    if (!trimmed) {
      offlineErr = "Paste or drop an exported receipt JSON payload to inspect its fields.";
      return;
    }
    try {
      const parsed = JSON.parse(trimmed) as unknown;
      if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
        offlineErr = "Receipt payload must be a JSON object.";
        return;
      }
      const unwrapped = unwrapReceiptBundlePayload(parsed as Record<string, unknown>);
      const norm = normalizePublicReceipt(unwrapped);
      if (!norm.receipt_id && !norm.merkle_root && !norm.question_hash) {
        offlineErr = "JSON parsed, but no Harmos receipt fields (receipt_id, merkle_root, question_hash) were found.";
        return;
      }
      offlineParsed = norm;
    } catch {
      offlineErr = "Invalid JSON format. Provide a valid Harmos receipt JSON export.";
    }
  }

  async function verifyOfflineBundle(): Promise<void> {
    offlineErr = "";
    const trimmed = offlineRaw.trim();
    if (!trimmed) {
      offlineErr = "Paste or drop an exported receipt JSON bundle before submitting to POST /v1/receipts/verify.";
      return;
    }
    let parsed: unknown;
    try {
      parsed = JSON.parse(trimmed);
    } catch {
      offlineErr = "Invalid JSON format. Provide a valid Harmos receipt JSON export.";
      return;
    }
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      offlineErr = "Bundle payload must be a JSON object.";
      return;
    }
    const innerReceipt = unwrapReceiptBundlePayload(parsed as Record<string, unknown>);
    verifyingBundle = true;
    bundleAttempted = true;
    serverBundleReport = null;
    bundleVerifyStatus = "verifying...";
    try {
      const resRaw = await contractV1.verifyReceiptBundle(innerReceipt);
      const env = resRaw as unknown as Record<string, unknown>;
      const res = (
        env.data && typeof env.data === "object" && !Array.isArray(env.data)
          ? env.data
          : resRaw
      ) as VerifyReceiptBundleResponse;

      serverBundleReport = res;
      provSource = "live";

      const fiveBooleans = [
        res.pqc_valid === true,
        res.signature_valid === true,
        res.chain_link_valid === true,
        res.evidence_root_valid === true,
        res.domain_tag_valid === true,
      ];
      const okCount = fiveBooleans.filter(Boolean).length;
      const strictPass = res.verified === true && okCount === 5 && !res.overturned;
      const tag = res.merkle_domain_tag || "not reported";

      bundleVerifyStatus = strictPass
        ? `VERIFIED (5/5 flags · tag ${tag})`
        : `FAILED GATE (verified=${String(Boolean(res.verified))} · ${okCount}/5 flags${res.overturned ? " · OVERTURNED" : ""})`;

      offlineParsed = normalizePublicReceipt({
        ...innerReceipt,
        receipt_id: res.receipt_id ?? innerReceipt.receipt_id,
        merkle_root: res.merkle_root ?? innerReceipt.merkle_root,
        signer: res.signer ?? innerReceipt.signer,
        overturned: Boolean(res.overturned ?? innerReceipt.overturned),
        overturn_note: res.overturn_note ?? innerReceipt.overturn_note ?? "",
        checks: {
          signature_valid: res.signature_valid === true,
          chain_link_valid: res.chain_link_valid === true,
          evidence_root_valid: res.evidence_root_valid === true,
        },
      });
    } catch (e) {
      serverBundleReport = null;
      provSource = "error";
      const msg = e instanceof Error ? e.message : "server bundle verification failed";
      bundleVerifyStatus = `error: ${msg}`;
      offlineErr = msg;
    } finally {
      verifyingBundle = false;
    }
  }

  async function handleFileDrop(e: DragEvent): Promise<void> {
    e.preventDefault();
    dragActive = false;
    const file = e.dataTransfer?.files?.[0];
    if (!file) return;
    try {
      offlineRaw = await file.text();
      activeMode = "offline";
      inspectOfflineJson();
    } catch {
      offlineErr = "Unable to read dropped file.";
    }
  }

  async function handleFilePick(e: Event): Promise<void> {
    const input = e.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    if (!file) return;
    try {
      offlineRaw = await file.text();
      activeMode = "offline";
      inspectOfflineJson();
    } catch {
      offlineErr = "Unable to read selected file.";
    }
  }

  async function doCopy(label: string, val: string): Promise<void> {
    if (!val) return;
    const ok = await copyText(val);
    if (ok) {
      copiedField = label;
      setTimeout(() => {
        if (copiedField === label) copiedField = "";
      }, 1800);
    }
  }

  function printAuditSheet(): void {
    if (typeof window !== "undefined") window.print();
  }

  onMount(() => {
    let alive = true;
    askApi
      .legend()
      .then((d) => {
        if (!alive) return;
        legend = d;
        legendProv = "live";
      })
      .catch(() => {
        if (!alive) return;
        legendProv = "error";
      });

    contractV1
      .latestReceipts(20)
      .then((res) => {
        if (!alive) return;
        if (res) {
          latestStoreNotice =
            res.detail ||
            (res.receipts?.length
              ? `${res.receipts.length} public receipts`
              : "no public receipt store initialized");
        }
      })
      .catch(() => {});

    if (receiptId) {
      inputId = receiptId;
      void verify(receiptId);
    }
    return () => {
      alive = false;
    };
  });

  function onSubmit(e: SubmitEvent): void {
    e.preventDefault();
    void verify(inputId);
  }
</script>

<main class="notary-shell" data-holo-route="notary" aria-label="Isolated regulator receipt verifier">
  <header class="n-banner hud-panel holo-card proof spectral-border edge-hl">
    <span class="eh-t" aria-hidden="true"></span>
    <span class="eh-b" aria-hidden="true"></span>

    <div class="n-banner-top">
      <div class="n-brand">
        <svg viewBox="0 0 36 36" width="32" height="32" class="n-logo" aria-hidden="true">
          <polygon points="18,2 33,10.5 33,25.5 18,34 3,25.5 3,10.5" fill="none" stroke="currentColor" stroke-width="1.5" />
          <path d="M12 18 L16.5 22.5 L25 13.5" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" />
        </svg>
        <div>
          <div class="micro">NOTARY · ISOLATED REGULATOR VERIFICATION WORKSTATION</div>
          <h1 class="n-title font-display spectral-text">RECEIPT NOTARY VERIFIER</h1>
        </div>
      </div>

      <div class="n-status-pills">
        <span class="badge badge-intel mono">ZERO INTERNAL DB ACCESS</span>
        <span class="badge badge-proof mono">ANONYMOUS MODE</span>
        <ProvChip source={provSource} title={errDetail || "POST /v1/receipts/verify"} />
      </div>
    </div>
  </header>

  <NotaryForensicStage
    {sealPosture}
    {pipelineStages}
    busy={loading || verifyingBundle}
    {activeMode}
    {latestStoreNotice}
    {bundleVerifyStatus}
  />

  <section class="n-work hud-panel glass-2">
    <div class="n-mode-bar" role="tablist" aria-label="Notary verification mode">
      <button type="button" class="btn-ghost btn-sm mono" class:active-tab={activeMode === "live"} onclick={() => (activeMode = "live")}>
        01 · LIVE GATEWAY LOOKUP (GET /v1/ask/verify/&lcub;id&rcub;)
      </button>
      <button type="button" class="btn-ghost btn-sm mono" class:active-tab={activeMode === "offline"} onclick={() => (activeMode = "offline")}>
        02 · OFFLINE RECEIPT BUNDLE VERIFIER (POST /v1/receipts/verify)
      </button>
    </div>

    {#if activeMode === "live"}
      <form class="n-form" onsubmit={onSubmit}>
        <label class="n-label mono" for="notary-rid">RECEIPT IDENTIFIER (ANONYMOUS LOOKUP, ZERO AUTH REQUIRED)</label>
        <div class="n-row">
          <input
            id="notary-rid"
            class="field mono"
            type="text"
            bind:value={inputId}
            placeholder="Paste receipt_id (e.g. rcpt_...)"
            autocomplete="off"
          />
          <button type="submit" class="btn-primary btn-sm mono" disabled={loading}>
            {loading ? "VERIFYING..." : "VERIFY RECEIPT"}
          </button>
          {#if receipt?.receipt_id}
            <button type="button" class="btn-ghost proof btn-sm mono" onclick={() => doCopy("link", verifyLink(receipt!.receipt_id))}>
              {copiedField === "link" ? "LINK COPIED" : "COPY VERIFY LINK"}
            </button>
            <button type="button" class="btn-ghost btn-sm mono" onclick={printAuditSheet}>PRINT AUDIT SHEET</button>
          {/if}
        </div>
      </form>

      {#if errDetail}
        <div class="n-err mono" role="alert">{errDetail}</div>
      {/if}
    {:else}
      <div
        class="n-drop"
        class:drag-on={dragActive}
        role="region"
        aria-label="Drop exported receipt JSON file"
        ondragover={(e) => { e.preventDefault(); dragActive = true; }}
        ondragleave={() => (dragActive = false)}
        ondrop={handleFileDrop}
      >
        <div class="n-drop-head mono">
          <span>Drop an exported Harmos receipt <code>.json</code> file here, load a file, or paste JSON below. Sent as <code>&lcub; "receipt": &lcub; ... &rcub; &rcub;</code>.</span>
          <label class="btn-ghost btn-sm mono n-file-pick">
            LOAD JSON FILE
            <input type="file" accept=".json,application/json" onchange={handleFilePick} />
          </label>
        </div>
        <textarea class="field mono" rows="5" bind:value={offlineRaw} placeholder="Paste exported receipt JSON payload (direct receipt object or receipt wrapper)"></textarea>
        <div class="n-row">
          <button type="button" class="btn-ghost btn-sm mono" onclick={inspectOfflineJson}>INSPECT STRUCTURE</button>
          <button type="button" class="btn-primary btn-sm mono" onclick={verifyOfflineBundle} disabled={verifyingBundle}>
            {verifyingBundle ? "VERIFYING ON SERVER..." : "VERIFY BUNDLE ON SERVER"}
          </button>
          {#if activeReceipt}
            <button type="button" class="btn-ghost btn-sm mono" onclick={printAuditSheet}>PRINT AUDIT SHEET</button>
          {/if}
        </div>
        <div class="mono n-caveat">
          Contract: <code>POST /v1/receipts/verify</code> ({bundleVerifyStatus || "ready"}) · Latest public store: {latestStoreNotice}.
        </div>
        {#if offlineErr}
          <div class="n-err mono" role="alert">{offlineErr}</div>
        {/if}
      </div>
    {/if}

    {#if activeMode === "offline" && serverBundleReport}
      <section class="n-server-gate mono" class:gate-pass={bundleFiveFlagsPass} aria-label="Server 5-boolean verification gate">
        <div class="n-res-head">
          <h2 class="hud-title font-display">SERVER 5-BOOLEAN VERIFICATION GATE</h2>
          <span class="badge" class:badge-intel={bundleFiveFlagsPass} class:badge-amber={!bundleFiveFlagsPass}>
            {bundleFiveFlagsPass ? "ALL 5 FLAGS VERIFIED" : "GATE NOT SATISFIED"}
          </span>
        </div>

        <div class="n-flag-grid">
          <div class="n-cell">
            <span>verified (envelope)</span>
            <strong class:text-intel={serverBundleReport.verified === true} class:text-alert={serverBundleReport.verified !== true}>{String(Boolean(serverBundleReport.verified))}</strong>
          </div>
          <div class="n-cell">
            <span>1 · pqc_valid</span>
            <strong class:text-intel={serverBundleReport.pqc_valid === true} class:text-alert={serverBundleReport.pqc_valid !== true}>{String(Boolean(serverBundleReport.pqc_valid))}</strong>
          </div>
          <div class="n-cell">
            <span>2 · signature_valid</span>
            <strong class:text-intel={serverBundleReport.signature_valid === true} class:text-alert={serverBundleReport.signature_valid !== true}>{String(Boolean(serverBundleReport.signature_valid))}</strong>
          </div>
          <div class="n-cell">
            <span>3 · chain_link_valid</span>
            <strong class:text-intel={serverBundleReport.chain_link_valid === true} class:text-alert={serverBundleReport.chain_link_valid !== true}>{String(Boolean(serverBundleReport.chain_link_valid))}</strong>
          </div>
          <div class="n-cell">
            <span>4 · evidence_root_valid</span>
            <strong class:text-intel={serverBundleReport.evidence_root_valid === true} class:text-alert={serverBundleReport.evidence_root_valid !== true}>{String(Boolean(serverBundleReport.evidence_root_valid))}</strong>
          </div>
          <div class="n-cell">
            <span>5 · domain_tag_valid</span>
            <strong class:text-intel={serverBundleReport.domain_tag_valid === true} class:text-alert={serverBundleReport.domain_tag_valid !== true}>{String(Boolean(serverBundleReport.domain_tag_valid))}</strong>
          </div>
          <div class="n-cell">
            <span>revocation_checked</span>
            <strong>{String(Boolean(serverBundleReport.revocation_checked))}</strong>
          </div>
          <div class="n-cell">
            <span>revocation_clear</span>
            <strong class:text-intel={serverBundleReport.revocation_clear === true} class:text-amber={serverBundleReport.revocation_clear !== true}>{serverBundleReport.revocation_clear === undefined ? "NOT REPORTED" : String(serverBundleReport.revocation_clear)}</strong>
          </div>
          <div class="n-cell">
            <span>revocation_reason</span>
            <strong>{serverBundleReport.revocation_reason || "NONE"}</strong>
          </div>
          <div class="n-cell">
            <span>merkle_domain_tag</span>
            <strong class="text-proof">{serverBundleReport.merkle_domain_tag || "NOT REPORTED"}</strong>
          </div>
          <div class="n-cell">
            <span>overturned</span>
            <strong class:text-amber={Boolean(serverBundleReport.overturned)} class:text-intel={!serverBundleReport.overturned}>{String(Boolean(serverBundleReport.overturned))}</strong>
          </div>
          <div class="n-cell">
            <span>overturn_note</span>
            <strong>{serverBundleReport.overturn_note || "NONE"}</strong>
          </div>
        </div>

        {#if bundleDetailsText}
          <div class="n-details-line">
            <span>SERVER DETAILS:</span>
            <code>{bundleDetailsText}</code>
          </div>
        {/if}
      </section>
    {/if}

    {#if activeReceipt}
      <section class="n-result" aria-label="Verified receipt details">
        <div class="n-res-head">
          <h2 class="hud-title font-display">RECEIPT AUDIT RECORD</h2>
          <span
            class="badge mono"
            class:badge-intel={activeMode === "live" || bundleFiveFlagsPass}
            class:badge-amber={activeMode === "offline" && !bundleFiveFlagsPass}
          >
            {activeMode === "live"
              ? "SERVER VERIFIED PAYLOAD"
              : bundleFiveFlagsPass
                ? "SERVER 5-FLAG VERIFIED BUNDLE"
                : bundleAttempted
                  ? "UNVERIFIED / FAILED BUNDLE"
                  : "OFFLINE STRUCTURAL PARSE"}
          </span>
        </div>

        <div class="n-grid mono">
          <div class="n-cell">
            <span>Receipt ID</span>
            <div class="n-val-row">
              <strong>{activeReceipt.receipt_id || "NOT REPORTED"}</strong>
              {#if activeReceipt.receipt_id}
                <button type="button" class="n-copy" onclick={() => doCopy("rid", activeReceipt!.receipt_id)}>
                  {copiedField === "rid" ? "OK" : "COPY"}
                </button>
              {/if}
            </div>
          </div>
          <div class="n-cell"><span>Verdict State</span><strong class="text-proof">{activeReceipt.verdict_state.toUpperCase()}</strong></div>
          <div class="n-cell"><span>Domain</span><strong>{activeReceipt.domain}</strong></div>
          <div class="n-cell"><span>Signer / Algorithm</span><strong>{activeReceipt.signer || "NOT REPORTED"}</strong></div>
          <div class="n-cell"><span>Signature Valid</span><strong class:text-intel={activeReceipt.checks.signature_valid} class:text-alert={!activeReceipt.checks.signature_valid}>{String(activeReceipt.checks.signature_valid)}</strong></div>
          <div class="n-cell"><span>Chain Link Valid</span><strong class:text-intel={activeReceipt.checks.chain_link_valid} class:text-alert={!activeReceipt.checks.chain_link_valid}>{String(activeReceipt.checks.chain_link_valid)}</strong></div>
          <div class="n-cell"><span>Evidence Root Valid</span><strong class:text-intel={activeReceipt.checks.evidence_root_valid} class:text-alert={!activeReceipt.checks.evidence_root_valid}>{String(activeReceipt.checks.evidence_root_valid)}</strong></div>
          <div class="n-cell"><span>Merkle Domain Spec</span><strong>{serverBundleReport?.merkle_domain_tag || "NUL-terminated (non-RFC-6962)"}</strong></div>
        </div>

        <div class="n-hashes mono">
          {#each [
            { k: "merkle_root", label: "Merkle Root", val: activeReceipt.merkle_root },
            { k: "evidence_root", label: "Evidence Root", val: activeReceipt.evidence_root },
            { k: "question_hash", label: "Question Hash", val: activeReceipt.question_hash },
            { k: "answer_hash", label: "Answer Hash", val: activeReceipt.answer_hash },
            { k: "prev_hash", label: "Previous Chain Hash", val: activeReceipt.prev_hash },
          ] as h}
            <div class="n-hash-row">
              <span class="n-hash-label">{h.label}</span>
              <code>{h.val || "NOT REPORTED"}</code>
              {#if h.val}
                <button type="button" class="n-copy" onclick={() => doCopy(h.k, h.val)}>
                  {copiedField === h.k ? "COPIED" : "COPY"}
                </button>
              {/if}
            </div>
          {/each}
        </div>

        {#if activeReceipt.overturned}
          <div class="n-overturn mono">OVERTURNED ON APPEAL: {activeReceipt.overturn_note || "See appeal docket"}</div>
        {/if}
      </section>
    {/if}
  </section>

  <section class="n-bottom-grid">
    <article class="hud-panel glass">
      <header class="hud-head">
        <div>
          <h2 class="hud-title font-display">REGULATOR VERIFICATION PROTOCOL</h2>
          <div class="hud-sub mono">CRYPTOGRAPHIC & ISOLATION GUARANTEES</div>
        </div>
      </header>
      <div class="hud-rule"></div>
      <ul class="n-proto-list mono">
        <li>
          <strong>STRICT SURFACE ISOLATION</strong>
          <span>Notary mounts outside the internal console shell with zero database sessions, zero operator bearer leakage, and zero analytics emission.</span>
        </li>
        <li>
          <strong>HARMOS MERKLE DOMAIN TAGS</strong>
          <span>All Merkle hashes use NUL-terminated domain separators (<code>harmos/merkle/leaf/v2-sha512</code>) - never RFC 6962 <code>0x00</code>/<code>0x01</code> prefixes.</span>
        </li>
        <li>
          <strong>STRICT 5-BOOLEAN SERVER GATE</strong>
          <span>Offline bundles post <code>&lcub; "receipt": &lcub; ... &rcub; &rcub;</code> to <code>POST /v1/receipts/verify</code> and require <code>verified</code> plus all 5 cryptographic flags and non-overturned status.</span>
        </li>
      </ul>
    </article>

    <article class="hud-panel proof glass">
      <header class="hud-head">
        <div>
          <h2 class="hud-title font-display">REGULATOR VERDICT LEGEND</h2>
          <div class="hud-sub mono">LIVE ANONYMOUS · GET /v1/ask/meta/verdict-legend</div>
        </div>
        <ProvChip source={legendProv} title="GET /v1/ask/meta/verdict-legend" />
      </header>
      <div class="hud-rule"></div>
      {#if legend && legend.verdicts}
        <ul class="n-legend-list mono">
          {#each Object.entries(legend.verdicts) as [code, entry]}
            <li>
              <span class="badge badge-proof">{entry.label || code}</span>
              <div>
                <strong>{entry.headline || entry.role}</strong>
                <p>{entry.detail || entry.simple}</p>
              </div>
            </li>
          {/each}
        </ul>
      {:else}
        <p class="n-proto-empty mono">Connect gateway to stream live regulator verdict definitions from GET /v1/ask/meta/verdict-legend.</p>
      {/if}
    </article>
  </section>

  <footer class="n-foot glass mono">
    <span>{KUN_SPEC_PROVENANCE.projectName} · {KUN_SPEC_PROVENANCE.companyName} ({KUN_SPEC_PROVENANCE.companyJurisdiction})</span>
    <span>Code: {KUN_SPEC_PROVENANCE.codeLicence} · Whitepaper: {KUN_SPEC_PROVENANCE.whitepaperId} ({KUN_SPEC_PROVENANCE.whitepaperLicence})</span>
  </footer>

  <section class="n-card hud-panel glass-2" aria-label="Batch receipt bundle verifier">
    <div class="n-card-head">
      <div>
        <div class="micro">03 · BATCH RECEIPT VERIFIER · POST /v1/receipts/batch-verify</div>
        <h2 class="hud-title font-display">MULTI-RECEIPT SERVER GATE</h2>
      </div>
      {#if batchRes}
        <span class="badge mono" class:badge-intel={batchRes.all_valid} class:badge-amber={!batchRes.all_valid}>
          {batchRes.all_valid ? "ALL VALID" : `${batchRes.verified_count} / ${batchRes.total} VERIFIED`}
        </span>
      {/if}
    </div>
    <p class="n-copy">
      Paste a JSON array of receipt objects (or a wrapper object containing a receipts array) to verify multiple receipts in one call against the live server gate.
    </p>
    <textarea
      class="field mono"
      rows="4"
      bind:value={batchRaw}
      placeholder="Paste JSON array of receipt objects for batch verification"
    ></textarea>
    <div class="n-row">
      <button type="button" class="btn-primary btn-sm mono" onclick={verifyBatchOnServer} disabled={batchBusy}>
        {batchBusy ? "VERIFYING BATCH..." : "VERIFY BATCH ON SERVER"}
      </button>
      {#if batchRaw || batchRes}
        <button type="button" class="btn-ghost btn-sm mono" onclick={() => { batchRaw = ""; batchRes = null; batchErr = ""; }}>
          CLEAR
        </button>
      {/if}
    </div>
    {#if batchErr}
      <p class="n-err mono" role="alert">{batchErr}</p>
    {/if}
    {#if batchRes}
      <div class="n-batch-summary mono">
        <span>TOTAL: <strong>{batchRes.total}</strong></span>
        <span>VERIFIED: <strong class="text-intel">{batchRes.verified_count}</strong></span>
        <span>ALL_VALID: <strong class:text-intel={batchRes.all_valid} class:text-amber={!batchRes.all_valid}>{String(batchRes.all_valid)}</strong></span>
      </div>
      {#if batchRes.results?.length}
        <div class="n-batch-list mono">
          {#each batchRes.results as item, idx}
            {@const ok = Boolean(item.verified ?? item.valid ?? item.pqc_valid)}
            <div class="n-batch-row">
              <span>#{idx + 1} · {String(item.receipt_id ?? item.id ?? "receipt")}</span>
              <strong class:text-intel={ok} class:text-amber={!ok}>{ok ? "VERIFIED" : String(item.revocation_reason ?? item.reason ?? "REJECTED")}</strong>
            </div>
          {/each}
        </div>
      {/if}
    {/if}
  </section>
</main>

<style>
  .notary-shell {
    max-width: 1280px;
    margin: 0 auto;
    padding: 1.5rem 1.25rem 6rem;
    display: flex;
    flex-direction: column;
    gap: 1.15rem;
  }
  .n-banner {
    padding: 1.2rem 1.45rem;
  }
  .n-banner-top {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 0.9rem;
  }
  .n-brand {
    display: flex;
    align-items: center;
    gap: 0.85rem;
    min-width: 0;
  }
  .n-logo {
    color: var(--intel, rgb(var(--pal-3df08a)));
    flex-shrink: 0;
  }
  .n-title {
    margin-top: 0.2rem;
    font-size: clamp(1.25rem, 2.3vw, 1.8rem);
    letter-spacing: 0.13em;
  }
  .n-status-pills {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.5rem;
  }
  .n-work {
    padding: 1.25rem 1.35rem;
    display: flex;
    flex-direction: column;
    gap: 1rem;
  }
  .n-mode-bar {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
  }
  .active-tab {
    border-color: var(--proof) !important;
    background: rgb(var(--pal-00e5ff) / 0.14) !important;
    color: var(--proof) !important;
  }
  .n-form, .n-drop {
    display: flex;
    flex-direction: column;
    gap: 0.6rem;
  }
  .n-drop {
    padding: 1rem;
    border-radius: 8px;
    background: rgb(var(--pal-05070c) / 0.55);
    border: 1px dashed rgb(var(--pal-4aeff7) / 0.35);
    transition: border-color 180ms ease, background 180ms ease;
  }
  .n-drop.drag-on {
    border-color: var(--intel);
    background: rgb(var(--pal-3df08a) / 0.08);
  }
  .n-drop-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 0.65rem;
    font-size: 0.73rem;
    color: var(--ink-dim);
  }
  .n-drop-head code, .n-caveat code {
    color: var(--proof);
  }
  .n-file-pick {
    cursor: pointer;
    position: relative;
  }
  .n-file-pick input {
    display: none;
  }
  .n-label {
    font-size: 0.68rem;
    letter-spacing: 0.1em;
    color: var(--ink-faint);
  }
  .n-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.55rem;
  }
  .n-row .field {
    flex: 1 1 280px;
  }
  .n-caveat {
    font-size: 0.7rem;
    color: var(--ink-faint);
    line-height: 1.5;
    overflow-wrap: anywhere;
  }
  .n-err {
    padding: 0.7rem 0.9rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-f59e0b) / 0.55);
    background: rgb(var(--pal-05070c));
    color: var(--amber);
    font-size: 0.76rem;
    overflow-wrap: anywhere;
  }
  .n-server-gate {
    padding: 1rem;
    border-radius: 8px;
    background: rgb(var(--pal-05070c) / 0.78);
    border: 1px solid rgb(var(--pal-f59e0b) / 0.45);
    display: flex;
    flex-direction: column;
    gap: 0.75rem;
  }
  .n-server-gate.gate-pass {
    border-color: rgb(var(--pal-3df08a) / 0.55);
  }
  .n-flag-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(185px, 1fr));
    gap: 0.5rem;
  }
  .n-details-line {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
    align-items: baseline;
    padding: 0.55rem 0.75rem;
    border-radius: 6px;
    background: rgb(var(--pal-080e16));
    border: 1px solid rgb(var(--pal-223048));
    font-size: 0.71rem;
    color: var(--ink-faint);
  }
  .n-details-line code {
    color: var(--ink);
    overflow-wrap: anywhere;
  }
  .n-result {
    padding: 1rem;
    border-radius: 8px;
    background: rgb(var(--pal-05070c) / 0.78);
    border: 1px solid rgb(var(--pal-4aeff7) / 0.3);
    display: flex;
    flex-direction: column;
    gap: 0.85rem;
    animation: hud-in 300ms ease-out both;
  }
  .n-res-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 0.5rem;
  }
  .n-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: 0.55rem;
  }
  .n-cell {
    padding: 0.58rem 0.72rem;
    border-radius: 6px;
    background: rgb(var(--pal-080e16));
    border: 1px solid rgb(var(--pal-223048));
    display: flex;
    flex-direction: column;
    gap: 0.22rem;
    min-width: 0;
  }
  .n-cell span {
    font-size: 0.62rem;
    color: var(--ink-faint);
    text-transform: uppercase;
    letter-spacing: 0.05em;
  }
  .n-cell strong {
    font-size: 0.76rem;
    color: var(--ink);
    overflow-wrap: anywhere;
  }
  .n-val-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 0.45rem;
    min-width: 0;
  }
  .n-hashes {
    display: flex;
    flex-direction: column;
    gap: 0.42rem;
  }
  .n-hash-row {
    display: grid;
    grid-template-columns: 165px minmax(0, 1fr) auto;
    gap: 0.65rem;
    align-items: center;
    padding: 0.48rem 0.7rem;
    border-radius: 6px;
    background: rgb(var(--pal-080e16));
    border: 1px solid rgb(var(--pal-223048));
    font-size: 0.72rem;
  }
  .n-hash-label { color: var(--ink-faint); }
  .n-hash-row code { color: var(--proof); overflow-wrap: anywhere; }
  .n-copy {
    cursor: pointer;
    padding: 0.22rem 0.5rem;
    border-radius: 4px;
    border: 1px solid rgb(var(--pal-4aeff7) / 0.4);
    background: rgb(var(--pal-4aeff7) / 0.1);
    color: var(--proof);
    font-family: var(--font-mono);
    font-size: 0.64rem;
    flex-shrink: 0;
  }
  .n-copy:active { transform: scale(0.96); }
  .n-copy:focus-visible { outline: 1px solid var(--proof); outline-offset: 2px; }
  .n-overturn {
    padding: 0.65rem 0.85rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-f59e0b) / 0.6);
    color: var(--amber);
    font-size: 0.76rem;
  }
  .n-bottom-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
    gap: 1rem;
  }
  .n-bottom-grid article {
    padding: 1.15rem 1.25rem;
    display: flex;
    flex-direction: column;
    gap: 0.75rem;
  }
  .n-bottom-grid .hud-head {
    justify-content: space-between;
    align-items: flex-start;
    margin-bottom: 0;
  }
  .n-proto-list, .n-legend-list {
    list-style: none;
    display: flex;
    flex-direction: column;
    gap: 0.6rem;
    font-size: 0.74rem;
  }
  .n-proto-list li {
    display: flex;
    flex-direction: column;
    gap: 0.22rem;
    padding: 0.6rem 0.75rem;
    border-radius: 6px;
    background: rgb(var(--pal-05070c) / 0.85);
    border: 1px solid rgb(var(--pal-223048));
  }
  .n-proto-list strong { color: var(--intel); letter-spacing: 0.06em; }
  .n-proto-list span { color: var(--ink-dim); line-height: 1.5; }
  .n-proto-list code { color: var(--proof); }
  .n-legend-list li {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr);
    gap: 0.75rem;
    align-items: start;
    padding: 0.6rem 0.75rem;
    border-radius: 6px;
    background: rgb(var(--pal-05070c) / 0.85);
    border: 1px solid rgb(var(--pal-223048));
  }
  .n-legend-list strong { color: var(--ink); display: block; margin-bottom: 0.15rem; }
  .n-legend-list p { color: var(--ink-dim); line-height: 1.45; }
  .n-proto-empty { font-size: 0.74rem; color: var(--ink-dim); }
  .n-foot {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 0.75rem;
    padding: 0.85rem 1.1rem;
    border-radius: 8px;
    font-size: 0.7rem;
    color: var(--ink-dim);
  }
  @media (max-width: 960px) {
    .n-hash-row { grid-template-columns: 1fr; }
  }
  @media print {
    .notary-shell { padding: 0.5rem; max-width: 100%; }
    .n-mode-bar, .n-drop, .n-form button { display: none !important; }
  }
  @media (prefers-reduced-motion: reduce) {
    .n-result { animation: none !important; }
  }
  .n-batch-summary { display: flex; flex-wrap: wrap; gap: 1rem; padding: 0.6rem 0.75rem; border-radius: 6px; border: 1px solid rgb(var(--pal-223048)); background: rgb(var(--pal-05070c) / 0.72); font-size: 0.72rem; color: var(--ink-dim); }
  .n-batch-list { display: flex; flex-direction: column; gap: 0.4rem; }
  .n-batch-row { display: flex; justify-content: space-between; gap: 0.75rem; padding: 0.48rem 0.7rem; border-radius: 5px; border: 1px solid rgb(var(--pal-223048)); background: rgb(var(--pal-080e16) / 0.8); font-size: 0.68rem; color: var(--ink); }
</style>
