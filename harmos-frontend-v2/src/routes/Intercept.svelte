<script lang="ts">
  import { onMount } from "svelte";
  import {
    ASK_LIMITS,
    askApi,
    normalizeCard,
    validateQuestionInput,
    validateAppealReason,
    type AskAppeal,
    type AskCard,
    type AskHistoryRow,
    type AskWatch,
  } from "../lib/ask.api";
  import { contractV1, type VigilRefusalRow } from "../lib/api";
  import { go } from "../lib/router.svelte";
  import ProvChip from "../components/ProvChip.svelte";
  import InterceptGateViz from "../components/InterceptGateViz.svelte";

  let mode = $state<"query" | "check">("query");
  let questionInput = $state("");
  let answerInput = $state("");
  let submitting = $state(false);
  let submitErr = $state("");
  let activeCard = $state<AskCard | null>(null);
  let cardProv = $state<"live" | "error" | "mock">("mock");

  let historyRows = $state<AskHistoryRow[]>([]);
  let historyProv = $state<"live" | "error" | "mock">("mock");
  let historyErr = $state("");

  let watchRows = $state<AskWatch[]>([]);
  let appealRows = $state<AskAppeal[]>([]);
  let refusalRows = $state<VigilRefusalRow[]>([]);
  let refusalNotice = $state("Awaiting operator bearer token for GET /v1/vigil/refusals.");

  let appealReason = $state("");
  let actionStatus = $state("");

  const charPct = $derived(Math.min(100, Math.round((questionInput.length / ASK_LIMITS.QUESTION_MAX) * 100)));

  async function refreshLedgers(): Promise<void> {
    try {
      const h = await askApi.history(20, 0);
      historyRows = h.rows ?? [];
      historyProv = "live";
      historyErr = "";
    } catch (e) {
      historyProv = "error";
      historyErr = e instanceof Error ? e.message : "history unavailable";
    }

    try {
      const w = await askApi.watches();
      watchRows = w.rows ?? [];
    } catch {
      watchRows = [];
    }

    try {
      const r = await contractV1.vigilRefusals(50, 0);
      if (r && r.ok !== false) {
        refusalRows = r.rows ?? [];
        refusalNotice = r.detail || `Total refusals: ${r.total ?? 0}`;
      } else {
        refusalNotice = r?.detail || "Refusal log unavailable (401/503 without configured HARMOS_OPERATOR_TOKEN).";
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : "operator bearer required";
      refusalNotice = `Refusal log failed closed (401/503): ${msg}`;
    }

    try {
      const a = await askApi.appeals();
      appealRows = a.rows ?? [];
    } catch {
      appealRows = [];
    }
  }

  onMount(() => {
    void refreshLedgers();
  });

  async function onSubmit(e: SubmitEvent): Promise<void> {
    e.preventDefault();
    submitErr = "";
    actionStatus = "";
    const v = validateQuestionInput(questionInput);
    if (!v.ok) {
      submitErr = v.reason;
      return;
    }
    submitting = true;
    try {
      const raw =
        mode === "check"
          ? await askApi.checkAnswer({ question: questionInput.trim(), answer: answerInput.trim() })
          : await askApi.ask({ question: questionInput.trim(), channel: "web" });
      activeCard = normalizeCard(raw);
      cardProv = "live";
      void refreshLedgers();
    } catch (err) {
      cardProv = "error";
      submitErr = err instanceof Error ? err.message : "verification request failed";
    } finally {
      submitting = false;
    }
  }

  async function submitFeedback(kind: "thumb_up" | "thumb_down"): Promise<void> {
    if (!activeCard?.query_id) return;
    try {
      await askApi.feedback(activeCard.query_id, { kind });
      actionStatus = `Feedback recorded (${kind}).`;
    } catch (e) {
      actionStatus = e instanceof Error ? e.message : "feedback failed";
    }
  }

  async function submitWatch(): Promise<void> {
    if (!activeCard?.query_id) return;
    try {
      await askApi.watch(activeCard.query_id, { cadence_hours: 24 });
      actionStatus = "Watch registered.";
      void refreshLedgers();
    } catch (e) {
      actionStatus = e instanceof Error ? e.message : "watch failed";
    }
  }

  async function submitAppeal(): Promise<void> {
    if (!activeCard?.query_id) return;
    const v = validateAppealReason(appealReason);
    if (!v.ok) {
      actionStatus = v.reason;
      return;
    }
    try {
      await askApi.appeal(activeCard.query_id, { reason: appealReason.trim() });
      appealReason = "";
      actionStatus = "Appeal filed.";
      void refreshLedgers();
    } catch (e) {
      actionStatus = e instanceof Error ? e.message : "appeal failed";
    }
  }
</script>

<main class="ic-page" data-holo-route="intercept">
  <header class="ic-head hud-panel holo-card proof spectral-border">
    <div>
      <div class="micro">INTERCEPT · INCOMING CHANNELS & PRE-SETTLEMENT VERIFICATION</div>
      <h1 class="ic-title font-display spectral-text">INSTRUCTION INTERCEPT & APPEALS</h1>
    </div>
    <div class="ic-head-right">
      <span class="badge badge-proof mono">CHANNEL: WEB / API</span>
      <ProvChip source={cardProv} title={submitErr || "POST /v1/ask/query"} />
    </div>
  </header>

  <InterceptGateViz {submitting} {activeCard} {historyRows} {charPct} refusalCount={refusalRows.length} />

  <section class="ic-panel hud-panel glass-2 edge-hl">
    <span class="eh-t" aria-hidden="true"></span>
    <span class="eh-b" aria-hidden="true"></span>

    <div class="ic-tabs" role="tablist">
      <button type="button" class="btn-ghost btn-sm mono" class:active-tab={mode === "query"} onclick={() => (mode = "query")}>
        01 · POST /v1/ask/query
      </button>
      <button type="button" class="btn-ghost btn-sm mono" class:active-tab={mode === "check"} onclick={() => (mode = "check")}>
        02 · POST /v1/ask/check-answer
      </button>
    </div>

    <form class="ic-form" onsubmit={onSubmit}>
      <div class="ic-label-row mono">
        <label class="ic-label" for="ic-q">INCOMING INSTRUCTION OR CLAIM</label>
        <span>{questionInput.length} / {ASK_LIMITS.QUESTION_MAX}</span>
      </div>
      <textarea id="ic-q" class="field mono" rows="3" bind:value={questionInput} placeholder="Enter instruction or claim to evaluate before settlement"></textarea>
      <div class="ic-meter"><i style={`width: ${charPct}%`}></i></div>

      {#if mode === "check"}
        <label class="ic-label mono" for="ic-a">PROPOSED ANSWER / EXECUTION OUTPUT TO CHECK</label>
        <textarea id="ic-a" class="field mono" rows="3" bind:value={answerInput} placeholder="Paste candidate output to verify"></textarea>
      {/if}

      <div class="ic-actions">
        <button type="submit" class="btn-primary btn-sm mono" disabled={submitting}>
          {submitting ? "EVALUATING PIPELINE..." : mode === "check" ? "CHECK ANSWER" : "RUN VERIFICATION"}
        </button>
        {#if submitErr}
          <span class="ic-err mono" role="alert">{submitErr}</span>
        {/if}
      </div>
    </form>

    {#if activeCard}
      <div class="ic-result glass">
        <div class="ic-res-top mono">
          <span class="badge badge-proof">VERDICT: {activeCard.verdict.state.toUpperCase()}</span>
          <span class="badge badge-intel">TRUST: {activeCard.verdict.trust}</span>
          <span class="badge badge-amber">RISK: {activeCard.verdict.risk}</span>
          {#if activeCard.receipt.receipt_id}
            <button type="button" class="btn-ghost proof btn-sm mono" data-nav onclick={() => go(`/notary/${encodeURIComponent(activeCard!.receipt.receipt_id)}`)}>
              VERIFY RECEIPT IN NOTARY
            </button>
          {/if}
        </div>
        <p class="ic-answer">{activeCard.answer || activeCard.verdict.explanation || "No answer text returned."}</p>

        <div class="ic-controls mono">
          <button type="button" class="btn-ghost btn-sm mono" onclick={() => submitFeedback("thumb_up")}>CONFIRM</button>
          <button type="button" class="btn-ghost btn-sm mono" onclick={() => submitFeedback("thumb_down")}>FLAG</button>
          <button type="button" class="btn-ghost btn-sm mono" onclick={submitWatch}>WATCH</button>
          <input class="field ic-inline mono" type="text" bind:value={appealReason} placeholder="Appeal reason (min 12 chars)" />
          <button type="button" class="btn-ghost proof btn-sm mono" onclick={submitAppeal}>FILE APPEAL</button>
        </div>
        {#if actionStatus}
          <p class="ic-status mono" role="status">{actionStatus}</p>
        {/if}
      </div>
    {/if}
  </section>

  <section class="ic-grid">
    <article class="ic-panel hud-panel glass">
      <header class="hud-head">
        <div>
          <h2 class="hud-title font-display">QUERY HISTORY</h2>
          <div class="hud-sub mono">GET /v1/ask/history</div>
        </div>
        <ProvChip source={historyProv} title={historyErr || "GET /v1/ask/history"} />
      </header>
      <div class="hud-rule"></div>
      {#if historyRows.length > 0}
        <ul class="ic-list mono">
          {#each historyRows as row}
            <li class="glass">
              <div class="ic-row-copy">
                <span class="badge badge-proof">{row.verdict_state.toUpperCase()}</span>
                <span>{row.question}</span>
              </div>
              {#if row.receipt_id}
                <button type="button" class="btn-ghost proof btn-sm mono" data-nav onclick={() => go(`/notary/${encodeURIComponent(row.receipt_id)}`)}>
                  NOTARY
                </button>
              {/if}
            </li>
          {/each}
        </ul>
      {:else}
        <p class="ic-empty mono">{historyErr || "No history rows returned (activate operator session via ClearanceGate for history)."}</p>
      {/if}
    </article>

    <article class="ic-panel hud-panel amber glass">
      <header class="hud-head">
        <div>
          <h2 class="hud-title font-display">APPEALS, WATCHLIST & REFUSAL GAP</h2>
          <div class="hud-sub mono">WATCHES: {watchRows.length} · APPEALS: {appealRows.length}</div>
        </div>
      </header>
      <div class="hud-rule"></div>
      <div class="ic-gap glass mono">
        {refusalNotice} · rows: {refusalRows.length}
      </div>
      {#if appealRows.length > 0}
        <ul class="ic-list mono">
          {#each appealRows as a}
            <li class="glass">
              <span class="badge badge-amber">{a.status.toUpperCase()}</span>
              <span>{a.reason}</span>
            </li>
          {/each}
        </ul>
      {/if}
    </article>
  </section>
</main>

<style>
  .ic-page {
    max-width: 1400px;
    margin: 0 auto;
    padding: 1.25rem 1.25rem 6rem;
    display: flex;
    flex-direction: column;
    gap: 1.2rem;
  }
  .ic-head {
    padding: 1.2rem 1.4rem;
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 0.75rem;
  }
  .ic-head-right {
    display: flex;
    align-items: center;
    gap: 0.55rem;
  }
  .ic-title {
    margin-top: 0.25rem;
    font-size: clamp(1.25rem, 2.3vw, 1.75rem);
    letter-spacing: 0.12em;
  }
  .ic-panel {
    padding: 1.15rem 1.25rem;
    display: flex;
    flex-direction: column;
    gap: 0.85rem;
  }
  .ic-panel .hud-head {
    justify-content: space-between;
    align-items: flex-start;
    margin-bottom: 0;
  }
  .ic-tabs {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
  }
  .active-tab {
    border-color: var(--proof) !important;
    background: rgb(var(--pal-00e5ff) / 0.14) !important;
    color: var(--proof) !important;
  }
  .ic-form {
    display: flex;
    flex-direction: column;
    gap: 0.55rem;
  }
  .ic-label-row {
    display: flex;
    justify-content: space-between;
    font-size: 0.68rem;
    color: var(--ink-faint);
  }
  .ic-label {
    font-size: 0.68rem;
    letter-spacing: 0.08em;
    color: var(--ink-faint);
  }
  .ic-meter {
    height: 3px;
    border-radius: 999px;
    background: rgb(var(--pal-223048));
    overflow: hidden;
  }
  .ic-meter i {
    display: block;
    height: 100%;
    background: linear-gradient(90deg, var(--proof), var(--amber));
    transition: width 150ms ease;
  }
  .ic-actions {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.75rem;
  }
  .ic-err {
    font-size: 0.75rem;
    color: var(--amber);
  }
  .ic-result {
    padding: 1rem;
    border-radius: 8px;
    border: 1px solid rgb(var(--pal-4aeff7) / 0.35);
    display: flex;
    flex-direction: column;
    gap: 0.75rem;
    animation: hud-in 280ms ease-out both;
  }
  .ic-res-top {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.55rem;
  }
  .ic-answer {
    font-size: 0.85rem;
    line-height: 1.6;
    color: var(--ink);
  }
  .ic-controls {
    display: flex;
    flex-wrap: wrap;
    gap: 0.45rem;
    align-items: center;
  }
  .ic-inline {
    flex: 1 1 220px;
  }
  .ic-status, .ic-empty {
    font-size: 0.74rem;
    color: var(--ink-dim);
  }
  .ic-gap {
    padding: 0.7rem 0.85rem;
    border-radius: 6px;
    border: 1px dashed rgb(var(--pal-f59e0b) / 0.45);
    font-size: 0.74rem;
    color: var(--ink-dim);
  }
  .ic-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(310px, 1fr));
    gap: 1rem;
  }
  .ic-list {
    list-style: none;
    display: flex;
    flex-direction: column;
    gap: 0.5rem;
    font-size: 0.74rem;
  }
  .ic-list li {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 0.75rem;
    padding: 0.55rem 0.75rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-223048));
  }
  .ic-row-copy {
    display: flex;
    align-items: center;
    gap: 0.55rem;
    color: var(--ink-dim);
  }
</style>
