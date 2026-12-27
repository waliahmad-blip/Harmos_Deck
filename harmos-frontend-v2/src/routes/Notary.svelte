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
  import { contractV1 } from "../lib/api";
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
  let bundleVerified = $state(false);

  const activeReceipt = $derived(activeMode === "live" ? receipt : offlineParsed);

  const sealPosture = $derived.by(() => {
    if (loading) return { label: "VERIFYING", tone: "proof", sub: "Querying anonymous receipt endpoint..." };
    if (errDetail && activeMode === "live") return { label: "VERIFICATION REFUSED", tone: "alert", sub: errDetail };
    if (activeMode === "offline" && offlineParsed) {
      return {
        label: "STRUCTURAL INSPECTION ONLY",
        tone: "amber",
        sub: "Parsed offline JSON bundle. Cryptographic signature verification requires live backend check.",
      };
    }
    if (!receipt) return { label: "AWAITING RECEIPT", tone: "mute", sub: "Enter a receipt_id or drop an exported receipt JSON bundle." };
    if (receipt.overturned) return { label: "OVERTURNED ON APPEAL", tone: "amber", sub: receipt.overturn_note || "Verdict was reversed on appeal." };
    const allOk = receipt.checks.signature_valid && receipt.checks.chain_link_valid && receipt.checks.evidence_root_valid;
    return allOk
      ? { label: "CRYPTOGRAPHICALLY VERIFIED", tone: "intel", sub: "Signature, chain linkage, and evidence root verified by gateway." }
      : { label: "INTEGRITY CHECK FAILED", tone: "alert", sub: "One or more server verification checks returned false." };
  });

  const pipelineStages = $derived.by(() => {
    const r = receipt;
    return [
      {
        step: "01",
        name: "API LOOKUP",
        state: loading ? "active" : r ? "pass" : errDetail ? "fail" : "idle",
        detail: r ? `Found ${r.receipt_id.slice(0, 14)}` : errDetail ? "Lookup failed" : "GET /v1/ask/verify/&lcub;id&rcub;",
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
      errDetail = "Enter a receipt identifier to verify against GET /v1/ask/verify/&lcub;receipt_id&rcub;.";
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
    const trimmed = offlineRaw.trim();
    if (!trimmed) {
      offlineErr = "Paste or drop an exported receipt JSON payload to inspect its fields.";
      return;
    }
    try {
      const parsed = JSON.parse(trimmed) as unknown;
      const norm = normalizePublicReceipt(parsed);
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
    verifyingBundle = true;
    bundleVerifyStatus = "verifying...";
    try {
      const res = await contractV1.verifyReceiptBundle(parsed as Record<string, unknown>);
      const tag = res.merkle_domain_tag || "harmos/merkle/leaf/v2-sha512";
      const okCount = [res.signature_valid, res.chain_link_valid, res.evidence_root_valid, res.domain_tag_valid].filter(Boolean).length;
      bundleVerifyStatus = `server verified (${okCount}/4 checks · tag ${tag}${res.overturned ? " · OVERTURNED" : ""})`;
      offlineParsed = normalizePublicReceipt({ ...(parsed as Record<string, unknown>), ...res });
    } catch (e) {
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

    contractV1.latestReceipts(20)
      .then((res) => {
        if (!alive) return;
        if (res) {
          latestStoreNotice = res.detail || (res.receipts?.length ? `${res.receipts.length} public receipts` : "no public receipt store initialized");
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
  <!-- Top Regulator Banner (Strictly Isolated: Zero Internal Nav) -->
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
        <ProvChip source={provSource} title={errDetail || "GET /v1/ask/verify/&lcub;receipt_id&rcub;"} />
      </div>
    </div>

    <!-- Reticle + 5-Stage Pipeline -->
    <div class="n-hero-grid">
      <div class="n-reticle-box glass" data-tone={sealPosture.tone}>
        <svg viewBox="0 0 120 120" class="n-reticle" aria-hidden="true">
          <circle cx="60" cy="60" r="52" fill="none" stroke="currentColor" stroke-width="1" stroke-dasharray="4 4" opacity="0.45" class="n-orbit-slow" />
          <circle cx="60" cy="60" r="40" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="18 8" opacity="0.8" class:n-orbit-fast={loading} />
          <polygon points="60,18 96,39 96,81 60,102 24,81 24,39" fill="none" stroke="currentColor" stroke-width="1.2" opacity="0.65" />
          <circle cx="60" cy="60" r="10" fill="currentColor" opacity="0.22" class="q-sync" />
          <circle cx="60" cy="60" r="4.5" fill="currentColor" />
        </svg>
        <div class="n-reticle-copy">
          <div class="n-posture font-display">{sealPosture.label}</div>
          <p class="mono">{sealPosture.sub}</p>
        </div>
      </div>

      <div class="n-pipeline" aria-label="Five-stage cryptographic verification pipeline">
        {#each pipelineStages as st}
          <div class="n-stage glass" data-state={st.state}>
            <div class="n-stage-top mono">
              <span class="n-step">{st.step}</span>
              <span class="pulse-dot" class:proof={st.state === "active"} class:amber={st.state === "warn"} class:alert={st.state === "fail"}></span>
            </div>
            <strong class="font-display">{st.name}</strong>
            <span class="n-stage-detail mono">{st.detail}</span>
          </div>
        {/each}
      </div>
    </div>
  </header>

  <!-- Dual Verification Modes -->
  <section class="n-work hud-panel glass-2">
    <div class="n-mode-bar" role="tablist" aria-label="Notary verification mode">
      <button type="button" class="btn-ghost btn-sm mono" class:active-tab={activeMode === "live"} onclick={() => (activeMode = "live")}>
        01 · LIVE GATEWAY LOOKUP (GET /v1/ask/verify/&lcub;id&rcub;)
      </button>
      <button type="button" class="btn-ghost btn-sm mono" class:active-tab={activeMode === "offline"} onclick={() => (activeMode = "offline")}>
        02 · OFFLINE RECEIPT JSON INSPECTOR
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
        class="n-drop glass"
        class:drag-on={dragActive}
        role="region"
        aria-label="Drop exported receipt JSON file"
        ondragover={(e) => { e.preventDefault(); dragActive = true; }}
        ondragleave={() => (dragActive = false)}
        ondrop={handleFileDrop}
      >
        <div class="n-drop-head mono">
          <span>Drop an exported Harmos receipt <code>.json</code> file here, choose a file, or paste JSON below.</span>
          <label class="btn-ghost btn-sm mono n-file-pick">
            LOAD JSON FILE
            <input type="file" accept=".json,application/json" onchange={handleFilePick} />
          </label>
        </div>
        <textarea class="field mono" rows="5" bind:value={offlineRaw} placeholder="Paste exported receipt JSON payload"></textarea>
        <div class="n-row">
          <button type="button" class="btn-primary btn-sm mono" onclick={inspectOfflineJson}>INSPECT RECEIPT STRUCTURE</button>
          <button type="button" class="btn-ghost proof btn-sm mono" onclick={verifyOfflineBundle} disabled={verifyingBundle}>
            {verifyingBundle ? "VERIFYING ON SERVER..." : "VERIFY BUNDLE ON SERVER"}
          </button>
          <span class="mono n-caveat">Offline mode inspects fields and submits bundles to POST /v1/receipts/verify ({bundleVerifyStatus || "ready"}). Latest store: {latestStoreNotice}.</span>
        </div>
        {#if offlineErr}
          <div class="n-err mono" role="alert">{offlineErr}</div>
        {/if}
      </div>
    {/if}

    {#if activeReceipt}
      <section class="n-result" aria-label="Verified receipt details">
        <div class="n-res-head">
          <h2 class="hud-title font-display">RECEIPT AUDIT RECORD</h2>
          <span class="badge mono" class:badge-intel={activeMode === "live"} class:badge-amber={activeMode === "offline"}>
            {activeMode === "live" ? "SERVER VERIFIED PAYLOAD" : "OFFLINE STRUCTURAL PARSE"}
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
          <div class="n-cell"><span>Merkle Domain Spec</span><strong>NUL-terminated (non-RFC-6962)</strong></div>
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

  <!-- Always-Populated Regulator Protocol & Live Verdict Legend -->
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
          <strong>AUTHORITATIVE SERVER VERIFICATION</strong>
          <span>This screen verifies what the backend API returns via <code>GET /v1/ask/verify/&lcub;receipt_id&rcub;</code> and never recomputes Merkle roots client-side.</span>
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
</main>

<style>
  .notary-shell {
    max-width: 1240px;
    margin: 0 auto;
    padding: 1.5rem 1.25rem 2.5rem;
    display: flex;
    flex-direction: column;
    gap: 1.25rem;
  }
  .n-banner {
    padding: 1.35rem 1.5rem;
    display: flex;
    flex-direction: column;
    gap: 1.1rem;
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
  }
  .n-logo {
    color: var(--intel, rgb(var(--pal-3df08a)));
    flex-shrink: 0;
  }
  .n-title {
    margin-top: 0.2rem;
    font-size: clamp(1.3rem, 2.4vw, 1.85rem);
    letter-spacing: 0.14em;
  }
  .n-status-pills {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.5rem;
  }
  .n-hero-grid {
    display: grid;
    grid-template-columns: minmax(260px, 340px) minmax(0, 1fr);
    gap: 1rem;
    align-items: stretch;
  }
  .n-reticle-box {
    padding: 1rem;
    border-radius: 8px;
    display: flex;
    align-items: center;
    gap: 1rem;
    border: 1px solid rgb(var(--pal-4aeff7) / 0.28);
    color: var(--proof);
  }
  .n-reticle-box[data-tone="intel"] { color: var(--intel); border-color: rgb(var(--pal-3df08a) / 0.5); }
  .n-reticle-box[data-tone="amber"] { color: var(--amber); border-color: rgb(var(--pal-f59e0b) / 0.5); }
  .n-reticle-box[data-tone="alert"] { color: var(--alert); border-color: rgb(var(--pal-f59e0b) / 0.65); }
  .n-reticle-box[data-tone="mute"] { color: var(--ink-dim); }
  .n-reticle {
    width: 82px;
    height: 82px;
    flex-shrink: 0;
  }
  .n-orbit-slow {
    transform-origin: 60px 60px;
    animation: spin 26s linear infinite;
  }
  .n-orbit-fast {
    transform-origin: 60px 60px;
    animation: spin 2.2s linear infinite;
  }
  .n-posture {
    font-size: 0.84rem;
    font-weight: 800;
    letter-spacing: 0.1em;
  }
  .n-reticle-copy p {
    margin-top: 0.28rem;
    font-size: 0.72rem;
    color: var(--ink-dim);
    line-height: 1.45;
  }
  .n-pipeline {
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 0.6rem;
  }
  .n-stage {
    padding: 0.75rem 0.7rem;
    border-radius: 8px;
    border: 1px solid rgb(var(--pal-223048));
    display: flex;
    flex-direction: column;
    gap: 0.32rem;
    animation: row-in 380ms ease-out both;
  }
  .n-stage[data-state="pass"] { border-color: rgb(var(--pal-3df08a) / 0.55); }
  .n-stage[data-state="fail"] { border-color: rgb(var(--pal-f59e0b) / 0.7); }
  .n-stage[data-state="warn"] { border-color: rgb(var(--pal-f59e0b) / 0.6); }
  .n-stage[data-state="active"] { border-color: var(--proof); }
  .n-stage-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 0.65rem;
    color: var(--ink-faint);
  }
  .n-stage strong {
    font-size: 0.74rem;
    letter-spacing: 0.08em;
    color: var(--ink);
  }
  .n-stage-detail {
    font-size: 0.66rem;
    color: var(--ink-dim);
    overflow-wrap: anywhere;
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
    font-size: 0.74rem;
    color: var(--ink-dim);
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
  }
  .n-err {
    padding: 0.7rem 0.9rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-f59e0b) / 0.55);
    background: rgb(var(--pal-05070c));
    color: var(--amber);
    font-size: 0.76rem;
  }
  .n-result {
    padding: 1.05rem;
    border-radius: 8px;
    background: rgb(var(--pal-05070c) / 0.9);
    border: 1px solid rgb(var(--pal-3df08a) / 0.35);
    display: flex;
    flex-direction: column;
    gap: 0.9rem;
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
    grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
    gap: 0.55rem;
  }
  .n-cell {
    padding: 0.6rem 0.75rem;
    border-radius: 6px;
    background: rgb(var(--pal-080e16));
    border: 1px solid rgb(var(--pal-223048));
    display: flex;
    flex-direction: column;
    gap: 0.22rem;
  }
  .n-cell span {
    font-size: 0.64rem;
    color: var(--ink-faint);
    text-transform: uppercase;
  }
  .n-cell strong {
    font-size: 0.78rem;
    color: var(--ink);
    overflow-wrap: anywhere;
  }
  .n-val-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 0.45rem;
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
    grid-template-columns: repeat(auto-fit, minmax(360px, 1fr));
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
    .n-hero-grid { grid-template-columns: 1fr; }
    .n-pipeline { grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); }
    .n-hash-row { grid-template-columns: 1fr; }
  }
  @media (prefers-reduced-motion: reduce) {
    .n-orbit-slow, .n-orbit-fast, .n-stage, .n-result { animation: none !important; }
  }
</style>
