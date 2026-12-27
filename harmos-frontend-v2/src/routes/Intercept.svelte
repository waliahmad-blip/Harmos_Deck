<script lang="ts">
  import { onMount } from "svelte";
  import {
    askApi,
    normalizeCard,
    validateQuestionInput,
    validateAppealReason,
    type AskAppeal,
    type AskCard,
    type AskHistoryRow,
    type AskWatch,
  } from "../lib/ask.api";
  import { go } from "../lib/router.svelte";
  import ProvChip from "../components/ProvChip.svelte";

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

  let appealReason = $state("");
  let actionStatus = $state("");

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

<main class="ic-page">
  <header class="ic-head">
    <div>
      <div class="ic-kicker mono">INTERCEPT · INCOMING CHANNELS & VERIFICATION LOG</div>
      <h1 class="ic-title font-display">INSTRUCTION INTERCEPT & APPEALS</h1>
    </div>
    <ProvChip source={cardProv} title={submitErr || "POST /v1/ask/query"} />
  </header>

  <section class="ic-panel">
    <div class="ic-tabs" role="tablist">
      <button type="button" class="ic-tab mono" class:active={mode === "query"} onclick={() => (mode = "query")}>
        POST /v1/ask/query
      </button>
      <button type="button" class="ic-tab mono" class:active={mode === "check"} onclick={() => (mode = "check")}>
        POST /v1/ask/check-answer
      </button>
    </div>

    <form class="ic-form" onsubmit={onSubmit}>
      <label class="ic-label mono" for="ic-q">INCOMING INSTRUCTION OR CLAIM</label>
      <textarea id="ic-q" class="ic-textarea mono" rows="3" bind:value={questionInput} placeholder="Enter instruction or claim to evaluate before settlement"></textarea>

      {#if mode === "check"}
        <label class="ic-label mono" for="ic-a">PROPOSED ANSWER / EXECUTION OUTPUT TO CHECK</label>
        <textarea id="ic-a" class="ic-textarea mono" rows="3" bind:value={answerInput} placeholder="Paste candidate output to verify"></textarea>
      {/if}

      <div class="ic-actions">
        <button type="submit" class="ic-submit mono" disabled={submitting}>
          {submitting ? "EVALUATING..." : mode === "check" ? "CHECK ANSWER" : "RUN VERIFICATION"}
        </button>
        {#if submitErr}
          <span class="ic-err mono" role="alert">{submitErr}</span>
        {/if}
      </div>
    </form>

    {#if activeCard}
      <div class="ic-result">
        <div class="ic-res-top mono">
          <span>VERDICT: <strong>{activeCard.verdict.state.toUpperCase()}</strong></span>
          <span>TRUST: <strong>{activeCard.verdict.trust}</strong></span>
          <span>RISK: <strong>{activeCard.verdict.risk}</strong></span>
          {#if activeCard.receipt.receipt_id}
            <button type="button" class="ic-link mono" data-nav onclick={() => go(`/notary/${encodeURIComponent(activeCard!.receipt.receipt_id)}`)}>
              VERIFY RECEIPT IN NOTARY
            </button>
          {/if}
        </div>
        <p class="ic-answer">{activeCard.answer || activeCard.verdict.explanation || "No answer text returned."}</p>

        <div class="ic-controls mono">
          <button type="button" class="ic-mini" onclick={() => submitFeedback("thumb_up")}>CONFIRM</button>
          <button type="button" class="ic-mini" onclick={() => submitFeedback("thumb_down")}>FLAG</button>
          <button type="button" class="ic-mini" onclick={submitWatch}>WATCH</button>
          <input class="ic-inline" type="text" bind:value={appealReason} placeholder="Appeal reason (min 12 chars)" />
          <button type="button" class="ic-mini" onclick={submitAppeal}>FILE APPEAL</button>
        </div>
        {#if actionStatus}
          <p class="ic-status mono" role="status">{actionStatus}</p>
        {/if}
      </div>
    {/if}
  </section>

  <section class="ic-grid">
    <article class="ic-panel">
      <header class="ic-subhead">
        <h2 class="font-display">QUERY HISTORY</h2>
        <ProvChip source={historyProv} title={historyErr || "GET /v1/ask/history"} />
      </header>
      {#if historyRows.length > 0}
        <ul class="ic-list mono">
          {#each historyRows as row}
            <li>
              <div>
                <strong>{row.verdict_state.toUpperCase()}</strong>
                <span>{row.question}</span>
              </div>
              {#if row.receipt_id}
                <button type="button" class="ic-link" data-nav onclick={() => go(`/notary/${encodeURIComponent(row.receipt_id)}`)}>
                  NOTARY
                </button>
              {/if}
            </li>
          {/each}
        </ul>
      {:else}
        <p class="ic-empty mono">{historyErr || "No history rows returned (sign in via ClearanceGate for operator history)."}</p>
      {/if}
    </article>

    <article class="ic-panel">
      <h2 class="font-display">APPEALS & WATCHLIST</h2>
      <p class="ic-empty mono">
        Active watches: {watchRows.length} · Appeals: {appealRows.length}. Dedicated refusal stream (/v1/vigil/refusals) is not served by the backend yet.
      </p>
      {#if appealRows.length > 0}
        <ul class="ic-list mono">
          {#each appealRows as a}
            <li>
              <strong>{a.status.toUpperCase()}</strong>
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
    max-width: 1380px;
    margin: 0 auto;
    padding: 1.1rem;
    display: flex;
    flex-direction: column;
    gap: 1.1rem;
  }
  .ic-head, .ic-subhead {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 0.75rem;
  }
  .ic-kicker {
    font-size: 0.7rem;
    letter-spacing: 0.14em;
    color: rgb(var(--pal-4aeff7));
  }
  .ic-title {
    margin-top: 0.2rem;
    font-size: 1.35rem;
    letter-spacing: 0.1em;
    color: rgb(var(--pal-e8ecf1, 232 236 241));
  }
  .ic-panel {
    padding: 1rem 1.15rem;
    border-radius: 10px;
    border: 1px solid rgb(var(--pal-223048));
    background: rgb(var(--pal-080e16) / 0.92);
    display: flex;
    flex-direction: column;
    gap: 0.8rem;
  }
  .ic-panel h2 {
    font-size: 0.85rem;
    letter-spacing: 0.1em;
    color: rgb(var(--pal-e8ecf1, 232 236 241));
  }
  .ic-tabs {
    display: flex;
    gap: 0.45rem;
  }
  .ic-tab {
    cursor: pointer;
    padding: 0.42rem 0.78rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-3a4a62));
    background: rgb(var(--pal-05070c));
    color: rgb(var(--pal-94a3b8, 148 163 184));
    font-size: 0.72rem;
  }
  .ic-tab.active {
    border-color: rgb(var(--pal-00e5ff));
    color: rgb(var(--pal-00e5ff));
    background: rgb(var(--pal-00e5ff) / 0.12);
  }
  .ic-form {
    display: flex;
    flex-direction: column;
    gap: 0.5rem;
  }
  .ic-label {
    font-size: 0.68rem;
    color: rgb(var(--pal-94a3b8, 148 163 184));
  }
  .ic-textarea, .ic-inline {
    padding: 0.6rem 0.75rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-3a4a62));
    background: rgb(var(--pal-05070c));
    color: rgb(var(--pal-e8ecf1, 232 236 241));
    font-size: 0.8rem;
  }
  .ic-actions {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.75rem;
  }
  .ic-submit, .ic-mini, .ic-link {
    cursor: pointer;
    padding: 0.45rem 0.8rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-00e5ff) / 0.55);
    background: rgb(var(--pal-00e5ff) / 0.14);
    color: rgb(var(--pal-00e5ff));
    font-size: 0.72rem;
  }
  .ic-err {
    font-size: 0.75rem;
    color: rgb(var(--pal-f59e0b));
  }
  .ic-result {
    padding: 0.85rem;
    border-radius: 8px;
    border: 1px solid rgb(var(--pal-4aeff7) / 0.35);
    background: rgb(var(--pal-05070c));
    display: flex;
    flex-direction: column;
    gap: 0.65rem;
  }
  .ic-res-top {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.85rem;
    font-size: 0.75rem;
    color: rgb(var(--pal-94a3b8, 148 163 184));
  }
  .ic-res-top strong {
    color: rgb(var(--pal-e8ecf1, 232 236 241));
  }
  .ic-answer {
    font-size: 0.84rem;
    color: rgb(var(--pal-cbd5e1, 203 213 225));
  }
  .ic-controls {
    display: flex;
    flex-wrap: wrap;
    gap: 0.45rem;
    align-items: center;
  }
  .ic-inline {
    flex: 1 1 200px;
  }
  .ic-status, .ic-empty {
    font-size: 0.74rem;
    color: rgb(var(--pal-94a3b8, 148 163 184));
  }
  .ic-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(340px, 1fr));
    gap: 0.9rem;
  }
  .ic-list {
    list-style: none;
    display: flex;
    flex-direction: column;
    gap: 0.45rem;
    font-size: 0.74rem;
  }
  .ic-list li {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 0.75rem;
    padding: 0.5rem 0.65rem;
    border-radius: 6px;
    background: rgb(var(--pal-05070c));
    border: 1px solid rgb(var(--pal-223048));
  }
  .ic-list strong {
    color: rgb(var(--pal-4aeff7));
    margin-right: 0.5rem;
  }
</style>
