<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // AnswerCard — the verdict card (Ask screen 1/6 · routes/ask/)
  // ─────────────────────────────────────────────────────────────────────
  // THE centerpiece of Lane 2. One card, verdict-first:
  //
  //   ┌───────────────────────────────────────────────┐
  //   │ VerdictStrip (the rail)                        │
  //   │ grade chips: trust · evidence · freshness      │
  //   │ ───────────────────────────────────────────── │
  //   │ the answer text (settled ink, not a stream)    │
  //   │ claim list — each with its support chip        │
  //   │ action rail: evidence · repair · watch · share │
  //   └───────────────────────────────────────────────┘
  //
  // DESIGN FAMILY: glass-2 panel on obsidian-sapphire, Space Grotesk
  // for prose, JetBrains Mono for everything that must be exact,
  // semantic tokens only.
  //
  // NEW MOTIF (deck-clean): INK SETTLE — the answer text does not
  // type or stream (a verified answer is a finished document, not a
  // chat bubble). It materializes as ink settling into paper: a soft
  // blur-to-focus rise, line by line, top to bottom, 40ms stagger.
  // No skeleton shimmer, no cursor blink, no typing dots.
  //
  // HONESTY CONTRACT: every element on this card traces to a field on
  // AskCard. No field → no element. The card NEVER renders content the
  // gateway did not serve.
  // ═════════════════════════════════════════════════════════════════════

  import { onMount } from "svelte";
  import { ASK_EVENTS, copyText, track, verifyLink }
    from "../../lib/ask.api";
  import type { AskCard } from "../../lib/ask.api";
  import {
    cardActions, closeAppealDraft, closeShare, createWatch,
    giveFeedback, markCardRendered, msLabel, openAppeal,
    openAppealDraft, openEvidence, openShare, overlays, publishReceipt,
    RISK_FACES, shortHash, stampUtc, SUPPORT_FACES, toggleRepair,
  } from "../../lib/ask.svelte";
  import VerdictStrip from "./VerdictStrip.svelte";
  import RepairBlock from "./RepairBlock.svelte";

  interface Props {
    card: AskCard;
    phase?: string;
    onOpenLegend?: () => void;
  }

  let { card, phase = "done", onOpenLegend }: Props = $props();

  // ── paint cascade: the card mounts, the ink settles, done ────────
  let settled = $state(false);

  onMount(() => {
    const t = setTimeout(() => {
      settled = true;
      markCardRendered();
    }, 60);
    return () => clearTimeout(t);
  });

  // ── derived faces ────────────────────────────────────────────────
  const verdict = $derived(card.verdict);
  const riskFace = $derived(
    RISK_FACES[card.risk] ?? RISK_FACES.medium);
  const hasEvidence = $derived(
    card.evidence_available && card.evidence.length > 0);
  const hasRepair = $derived(Boolean(card.repair?.offered));
  const showClaims = $derived(card.claims.length > 0);
  const latencyLabel = $derived(msLabel(card.latency_ms));
  const createdLabel = $derived(stampUtc(card.created_at));
  const myFeedback = $derived(cardActions.feedbackGiven[card.query_id]);

  // ── answer paragraphs — the ink-settle unit is the paragraph ──────
  const paragraphs = $derived(
    card.answer.split(/\n{2,}/).map((p) => p.trim()).filter(Boolean),
  );

  // ── grade chip label: "TRUST HIGH" — never a percentage ──────────
  function gradeChip(label: string, grade: string): string {
    return `${label} ${grade.toUpperCase()}`;
  }

  function gradeToken(grade: string): string {
    switch (grade) {
      case "high": return "intel";
      case "medium": return "proof";
      case "low": return "amber";
      default: return "ink-faint";
    }
  }

  // ── actions ───────────────────────────────────────────────────────
  let copying = $state(false);
  let appealText = $state("");
  let linkCopied = $state(false);

  async function copyAnswer(): Promise<void> {
    copying = true;
    const ok = await copyText(card.answer);
    copying = false;
    if (ok) track(ASK_EVENTS.COPY_ANSWER, { query_id: card.query_id });
  }

  async function copyVerifyLink(): Promise<void> {
    const ok = await copyText(verifyLink(card.receipt.receipt_id));
    if (ok) {
      linkCopied = true;
      setTimeout(() => (linkCopied = false), 2200);
    }
  }

  async function submitAppeal(): Promise<void> {
    await openAppeal(appealText);
    if (cardActions.appealed) {
      appealText = "";
      closeAppealDraft();
    }
  }

  function openVerify(): void {
    if (!card.receipt.receipt_id) return;
    const url = verifyLink(card.receipt.receipt_id);
    window.open(url, "_blank", "noopener");
  }
</script>

<article
  class="acard glass-2"
  class:settled
  aria-label="Verified answer card"
>
  <!-- ── 1 · the verdict rail ─────────────────────────────────────── -->
  <VerdictStrip {card} phase={phase as never} {onOpenLegend} />

  <!-- ── 2 · the grade chips row ──────────────────────────────────── -->
  <div class="grades" role="list" aria-label="Grades">
    <span class="grade-chip" role="listitem"
          style="--gc: var(--{gradeToken(verdict.trust)})">
      {gradeChip("TRUST", verdict.trust)}
    </span>
    <span class="grade-chip" role="listitem"
          style="--gc: var(--{gradeToken(verdict.evidence_strength)})">
      {gradeChip("EVIDENCE", verdict.evidence_strength)}
    </span>
    <span class="grade-chip" role="listitem"
          style="--gc: var(--{gradeToken(
            verdict.freshness === 'current' ? 'high'
            : verdict.freshness === 'aging' ? 'medium' : 'low')})">
      FRESHNESS {verdict.freshness.toUpperCase()}
    </span>
    <span class="grade-chip risk-chip" role="listitem"
          style="--gc: var(--{riskFace.token})">
      {riskFace.label}
    </span>
    <span class="grade-chip meta-chip" role="listitem">
      {card.domain.toUpperCase()} · {card.level.toUpperCase()}
    </span>
    <span class="grade-chip meta-chip latency" role="listitem"
          title="Pipeline wall time">
      {latencyLabel}
    </span>
  </div>

  <!-- ── 3 · the answer — ink settle, paragraph by paragraph ──────── -->
  <div class="answer" aria-label="Answer">
    {#each paragraphs as para, i}
      <p class="ink-line" style="--settle-i: {i}">{para}</p>
    {/each}
    {#if verdict.escalation_note}
      <p class="escalation-note ink-line"
         style="--settle-i: {paragraphs.length}">
        {verdict.escalation_note}
      </p>
    {/if}
  </div>

  <!-- ── 4 · the dark-seam banner ─────────────────────────────────── -->
  {#if !card.evidence_available}
    <div class="dark-banner" role="note">
      <span class="dark-dot" aria-hidden="true"></span>
      <span>
        This answer could not be checked against independent sources
        {#if card.evidence_unavailable_reason}
          <em>({card.evidence_unavailable_reason.replace(/_/g, " ")})</em>
        {/if}
        — the verdict says UNKNOWN, and that is the honest answer.
      </span>
    </div>
  {/if}

  <!-- ── 5 · the claims ledger ────────────────────────────────────── -->
  {#if showClaims}
    <section class="claims" aria-label="Checked claims">
      <header class="claims-head">
        <h3>CHECKED CLAIMS</h3>
        <span class="claims-count">{card.claims.length}</span>
      </header>
      <ul class="claim-list">
        {#each card.claims as claim, i}
          {@const sf = SUPPORT_FACES[claim.support] ??
            SUPPORT_FACES.unknown}
          <li class="claim ink-line" style="--settle-i: {i + 2}">
            <span class="claim-text">{claim.text}</span>
            <span class="claim-chip" style="--cc: var(--{sf.token})"
                  title="{claim.source_urls.length} source(s) bound">
              {sf.label}
            </span>
          </li>
        {/each}
      </ul>
    </section>
  {/if}

  <!-- ── 6 · the repair block (own component, own motif) ──────────── -->
  {#if card.repair}
    <RepairBlock repair={card.repair} queryId={card.query_id}
                 expanded={overlays.repairExpanded}
                 onToggle={toggleRepair} />
  {/if}

  <!-- ── 7 · the action rail ──────────────────────────────────────── -->
  <footer class="actions">
    <div class="action-group">
      {#if hasEvidence}
        <button class="act" onclick={openEvidence}>
          <span class="act-glyph" aria-hidden="true">▤</span>
          EVIDENCE
          <span class="act-count">{card.evidence.length}</span>
        </button>
      {/if}
      {#if hasRepair}
        <button class="act" onclick={toggleRepair}>
          <span class="act-glyph" aria-hidden="true">✚</span>
          REPAIR
        </button>
      {/if}
      <button class="act" onclick={() => void createWatch(24)}
              disabled={cardActions.busy === "watch" ||
                        Boolean(cardActions.watchCreated)}>
        <span class="act-glyph" aria-hidden="true">◉</span>
        {cardActions.watchCreated ? "WATCHING" : "WATCH"}
      </button>
      <button class="act" onclick={openShare}>
        <span class="act-glyph" aria-hidden="true">⧉</span>
        SHARE
      </button>
      <button class="act" onclick={() => void copyAnswer()}
              disabled={copying}>
        <span class="act-glyph" aria-hidden="true">⎘</span>
        COPY
      </button>
    </div>

    <div class="action-group feedback-group">
      <button
        class="thumb"
        class:picked={myFeedback === "thumb_up"}
        aria-label="Good verdict"
        onclick={() => void giveFeedback("thumb_up")}
        disabled={Boolean(myFeedback)}
      >↑</button>
      <button
        class="thumb"
        class:picked={myFeedback === "thumb_down"}
        aria-label="Bad verdict"
        onclick={() => void giveFeedback("thumb_down")}
        disabled={Boolean(myFeedback)}
      >↓</button>
      <button class="act appeal-act" onclick={openAppealDraft}
              disabled={cardActions.appealed}>
        {cardActions.appealed ? "APPEALED" : "APPEAL"}
      </button>
    </div>
  </footer>

  <!-- ── 8 · the seal footer — the receipt, made visible ──────────── -->
  <div class="seal">
    <span class="seal-label">SEALED</span>
    <code class="seal-hash" title={card.receipt.merkle_root}>
      {shortHash(card.receipt.merkle_root)}
    </code>
    <span class="seal-time">{createdLabel}</span>
    <span class="seal-spacer"></span>
    {#if card.receipt.receipt_id}
      <button class="seal-link" onclick={openVerify}>
        VERIFY ↗
      </button>
      <button
        class="seal-link"
        class:live={card.receipt.is_public}
        onclick={() => void publishReceipt(!card.receipt.is_public)}
        disabled={cardActions.busy === "visibility"}
        title={card.receipt.is_public
          ? "Anyone with the link can verify — click to make private"
          : "Private — click to publish the receipt"}
      >
        {card.receipt.is_public ? "PUBLIC" : "PRIVATE"}
      </button>
    {/if}
  </div>

  <!-- ── 9 · the toast line ───────────────────────────────────────── -->
  {#if cardActions.toast}
    <div class="toast-line" data-tone={cardActions.toastTone}
         role="status">
      {cardActions.toast}
    </div>
  {/if}

  <!-- ── 10 · the share popover ───────────────────────────────────── -->
  {#if overlays.shareOpen}
    <div class="overlay-veil" onclick={closeShare} role="presentation">
    </div>
    <div class="share-pop glass-3" role="dialog" aria-label="Share">
      <header class="pop-head">
        <h3>SHARE THIS ANSWER</h3>
        <button class="pop-close" onclick={closeShare}
                aria-label="Close">×</button>
      </header>
      <p class="pop-note">
        The verify link shows the sealed receipt — verdict, hashes,
        chain position. It never shows your identity.
        {#if !card.receipt.is_public}
          The receipt is <strong>private</strong> right now — publish
          it before sharing, or the link will 404 for strangers.
        {/if}
      </p>
      {#if !card.receipt.is_public}
        <button class="pop-act publish-act"
                onclick={() => void publishReceipt(true)}
                disabled={cardActions.busy === "visibility"}>
          PUBLISH RECEIPT
        </button>
      {/if}
      <div class="link-row">
        <code class="link-text">
          {verifyLink(card.receipt.receipt_id)}
        </code>
        <button class="pop-act" onclick={() => void copyVerifyLink()}>
          {linkCopied ? "COPIED ✓" : "COPY LINK"}
        </button>
      </div>
      <button class="pop-act ghost" onclick={openVerify}>
        OPEN VERIFY PAGE ↗
      </button>
    </div>
  {/if}

  <!-- ── 11 · the appeal draft ────────────────────────────────────── -->
  {#if overlays.appealDraftOpen}
    <div class="overlay-veil" onclick={closeAppealDraft}
         role="presentation"></div>
    <div class="appeal-pop glass-3" role="dialog" aria-label="Appeal">
      <header class="pop-head">
        <h3>APPEAL THIS VERDICT</h3>
        <button class="pop-close" onclick={closeAppealDraft}
                aria-label="Close">×</button>
      </header>
      <p class="pop-note">
        Appeals go to a real docket. If the verdict is overturned, the
        receipt carries the reversal forever — the chain never forgets
        a correction.
      </p>
      <textarea
        class="appeal-input"
        bind:value={appealText}
        rows="4"
        maxlength="2000"
        placeholder="Why is this verdict wrong? Point at the claim."
        aria-label="Appeal reason"
      ></textarea>
      <div class="appeal-foot">
        <span class="appeal-count">{appealText.length}/2000</span>
        <button
          class="pop-act appeal-submit"
          onclick={() => void submitAppeal()}
          disabled={appealText.trim().length < 12 ||
                    cardActions.busy === "appeal"}
        >
          {cardActions.busy === "appeal" ? "FILING…" : "FILE APPEAL"}
        </button>
      </div>
    </div>
  {/if}
</article>

<style>
  /* ── the card shell ──────────────────────────────────────────────── */
  .acard {
    border: 1px solid var(--line);
    border-radius: 20px;
    background: var(--glass-bg);
    padding: 20px;
    display: flex;
    flex-direction: column;
    gap: 18px;
    opacity: 0;
    transform: translateY(10px);
    transition: opacity 0.5s ease, transform 0.5s ease;
  }

  .acard.settled {
    opacity: 1;
    transform: translateY(0);
  }

  /* ── grade chips ─────────────────────────────────────────────────── */
  .grades {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }

  .grade-chip {
    font-family: var(--font-mono);
    font-size: 9.5px;
    font-weight: 700;
    letter-spacing: 0.16em;
    padding: 5px 10px;
    border-radius: 7px;
    border: 1px solid color-mix(in srgb, var(--gc, var(--line)) 45%, transparent);
    color: var(--gc, var(--ink-dim));
    background: color-mix(in srgb, var(--gc, transparent) 7%, transparent);
    white-space: nowrap;
  }

  .risk-chip {
    margin-left: auto;
  }

  .meta-chip {
    --gc: var(--ink-faint);
    border-style: dashed;
  }

  .latency {
    font-weight: 400;
  }

  /* ── the answer — INK SETTLE ─────────────────────────────────────── */
  .answer {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  /* Ink settle: blur-to-focus rise, staggered by --settle-i. A verified
     answer is a finished document — it materializes, it does not type. */
  .ink-line {
    margin: 0;
    font-family: var(--font-body);
    font-size: 15px;
    line-height: 1.72;
    color: var(--ink);
    letter-spacing: 0.005em;
    opacity: 0;
    filter: blur(5px);
    transform: translateY(7px);
    animation: ink-settle 0.7s cubic-bezier(0.22, 0.9, 0.3, 1) forwards;
    animation-delay: calc(var(--settle-i, 0) * 90ms + 150ms);
  }

  @keyframes ink-settle {
    60% { filter: blur(1px); }
    100% {
      opacity: 1;
      filter: blur(0);
      transform: translateY(0);
    }
  }

  .escalation-note {
    padding: 10px 14px;
    border-left: 3px solid var(--amber);
    background: var(--amber-dim);
    border-radius: 0 10px 10px 0;
    color: var(--ink);
    font-size: 13.5px;
  }

  /* ── the dark-seam banner ────────────────────────────────────────── */
  .dark-banner {
    display: flex;
    gap: 10px;
    align-items: flex-start;
    padding: 12px 14px;
    border: 1px solid rgba(255, 176, 0, 0.3);
    border-radius: 12px;
    background: var(--amber-dim);
    font-size: 13px;
    line-height: 1.55;
    color: var(--ink-dim);
  }

  .dark-banner em {
    color: var(--ink-faint);
    font-style: normal;
    font-family: var(--font-mono);
    font-size: 11px;
  }

  .dark-dot {
    flex: none;
    width: 8px;
    height: 8px;
    margin-top: 5px;
    border-radius: 50%;
    background: var(--amber);
    box-shadow: 0 0 8px var(--amber-glow);
    animation: dark-breathe 2.8s ease-in-out infinite;
  }

  @keyframes dark-breathe {
    0%, 100% { opacity: 0.5; }
    50% { opacity: 1; }
  }

  /* ── the claims ledger ───────────────────────────────────────────── */
  .claims {
    border-top: 1px solid var(--line-plain);
    padding-top: 14px;
  }

  .claims-head {
    display: flex;
    align-items: baseline;
    gap: 10px;
    margin-bottom: 10px;
  }

  .claims-head h3 {
    margin: 0;
    font-family: var(--font-mono);
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.22em;
    color: var(--ink-faint);
  }

  .claims-count {
    font-family: var(--font-mono);
    font-size: 10px;
    color: var(--proof);
  }

  .claim-list {
    margin: 0;
    padding: 0;
    list-style: none;
    display: flex;
    flex-direction: column;
    gap: 8px;
    max-height: 260px;
    overflow-y: auto;
    scrollbar-width: thin;
    scrollbar-color: var(--line-strong) transparent;
  }

  .claim {
    display: flex;
    align-items: flex-start;
    gap: 10px;
    padding: 9px 12px;
    border: 1px solid var(--line);
    border-radius: 10px;
    background: rgba(13, 21, 32, 0.45);
  }

  .claim-text {
    flex: 1;
    font-size: 13px;
    line-height: 1.55;
    color: var(--ink-dim);
  }

  .claim-chip {
    flex: none;
    font-family: var(--font-mono);
    font-size: 8.5px;
    font-weight: 700;
    letter-spacing: 0.12em;
    padding: 3px 8px;
    border-radius: 6px;
    border: 1px solid color-mix(in srgb, var(--cc) 50%, transparent);
    color: var(--cc);
    margin-top: 1px;
    cursor: help;
  }

  /* ── the action rail ─────────────────────────────────────────────── */
  .actions {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 10px;
    border-top: 1px solid var(--line-plain);
    padding-top: 14px;
  }

  .action-group {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }

  .act {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    font-family: var(--font-mono);
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.14em;
    color: var(--ink-dim);
    background: transparent;
    border: 1px solid var(--line);
    border-radius: 9px;
    padding: 8px 12px;
    cursor: pointer;
    transition: all 0.22s ease;
  }

  .act:hover:not(:disabled) {
    color: var(--proof);
    border-color: rgba(74, 239, 247, 0.45);
    box-shadow: 0 0 14px rgba(74, 239, 247, 0.12);
  }

  .act:disabled {
    opacity: 0.45;
    cursor: default;
  }

  .act-glyph {
    font-size: 12px;
    line-height: 1;
  }

  .act-count {
    font-size: 9px;
    color: var(--proof);
    background: var(--proof-dim);
    border-radius: 5px;
    padding: 1px 5px;
  }

  .feedback-group {
    gap: 6px;
  }

  .thumb {
    width: 34px;
    height: 34px;
    border-radius: 9px;
    border: 1px solid var(--line);
    background: transparent;
    color: var(--ink-dim);
    font-size: 15px;
    cursor: pointer;
    transition: all 0.22s ease;
  }

  .thumb:hover:not(:disabled) {
    border-color: var(--intel);
    color: var(--intel);
  }

  .thumb.picked {
    border-color: var(--intel);
    color: var(--intel);
    background: var(--intel-dim);
  }

  .thumb:disabled {
    opacity: 0.5;
    cursor: default;
  }

  .appeal-act {
    color: var(--amber);
    border-color: rgba(255, 176, 0, 0.3);
  }

  .appeal-act:hover:not(:disabled) {
    color: var(--amber);
    border-color: var(--amber);
    box-shadow: 0 0 14px rgba(255, 176, 0, 0.14);
  }

  /* ── the seal footer ─────────────────────────────────────────────── */
  .seal {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
    padding-top: 12px;
    border-top: 1px dashed var(--line-plain);
    font-family: var(--font-mono);
  }

  .seal-label {
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 0.24em;
    color: var(--intel);
    text-shadow: 0 0 8px var(--intel-glow);
  }

  .seal-hash {
    font-size: 11px;
    color: var(--proof);
    background: var(--proof-dim);
    padding: 3px 8px;
    border-radius: 6px;
    cursor: help;
  }

  .seal-time {
    font-size: 9.5px;
    color: var(--ink-faint);
    letter-spacing: 0.06em;
  }

  .seal-spacer {
    flex: 1;
  }

  .seal-link {
    font-family: var(--font-mono);
    font-size: 9.5px;
    font-weight: 700;
    letter-spacing: 0.14em;
    color: var(--proof);
    background: transparent;
    border: 1px solid rgba(74, 239, 247, 0.35);
    border-radius: 7px;
    padding: 5px 10px;
    cursor: pointer;
    transition: all 0.22s ease;
  }

  .seal-link:hover:not(:disabled) {
    box-shadow: 0 0 14px var(--proof-glow);
    border-color: var(--proof);
  }

  .seal-link.live {
    color: var(--intel);
    border-color: rgba(61, 240, 138, 0.4);
  }

  .seal-link:disabled {
    opacity: 0.5;
    cursor: default;
  }

  /* ── the toast line ──────────────────────────────────────────────── */
  .toast-line {
    font-family: var(--font-mono);
    font-size: 11px;
    letter-spacing: 0.04em;
    padding: 9px 12px;
    border-radius: 9px;
    animation: toast-in 0.3s ease both;
  }

  .toast-line[data-tone="ok"] {
    color: var(--intel);
    background: var(--intel-dim);
  }

  .toast-line[data-tone="warn"] {
    color: var(--amber);
    background: var(--amber-dim);
  }

  .toast-line[data-tone="err"] {
    color: var(--alert);
    background: var(--alert-dim);
  }

  @keyframes toast-in {
    from { opacity: 0; transform: translateY(4px); }
    to { opacity: 1; transform: translateY(0); }
  }

  /* ── the overlays — share popover + appeal draft ─────────────────── */
  .overlay-veil {
    position: fixed;
    inset: 0;
    background: rgba(5, 7, 12, 0.66);
    backdrop-filter: blur(3px);
    -webkit-backdrop-filter: blur(3px);
    z-index: 40;
    animation: veil-in 0.22s ease both;
  }

  @keyframes veil-in {
    from { opacity: 0; }
    to { opacity: 1; }
  }

  .share-pop,
  .appeal-pop {
    position: fixed;
    left: 50%;
    top: 50%;
    transform: translate(-50%, -50%);
    width: min(440px, calc(100vw - 32px));
    border: 1px solid var(--line-strong);
    border-radius: 18px;
    padding: 20px;
    z-index: 41;
    display: flex;
    flex-direction: column;
    gap: 14px;
    animation: pop-in 0.32s cubic-bezier(0.3, 1.2, 0.5, 1) both;
  }

  @keyframes pop-in {
    from {
      opacity: 0;
      transform: translate(-50%, -48%) scale(0.96);
    }
    to {
      opacity: 1;
      transform: translate(-50%, -50%) scale(1);
    }
  }

  .pop-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
  }

  .pop-head h3 {
    margin: 0;
    font-family: var(--font-mono);
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.22em;
    color: var(--ink);
  }

  .pop-close {
    width: 30px;
    height: 30px;
    border-radius: 8px;
    border: 1px solid var(--line);
    background: transparent;
    color: var(--ink-dim);
    font-size: 16px;
    line-height: 1;
    cursor: pointer;
    transition: all 0.2s ease;
  }

  .pop-close:hover {
    color: var(--alert);
    border-color: var(--alert);
  }

  .pop-note {
    margin: 0;
    font-size: 13px;
    line-height: 1.6;
    color: var(--ink-dim);
  }

  .pop-note strong {
    color: var(--amber);
    font-weight: 600;
  }

  .pop-act {
    font-family: var(--font-mono);
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.16em;
    color: var(--proof);
    background: transparent;
    border: 1px solid rgba(74, 239, 247, 0.4);
    border-radius: 9px;
    padding: 10px 14px;
    cursor: pointer;
    transition: all 0.22s ease;
  }

  .pop-act:hover:not(:disabled) {
    box-shadow: 0 0 16px var(--proof-glow);
    border-color: var(--proof);
  }

  .pop-act:disabled {
    opacity: 0.45;
    cursor: default;
  }

  .pop-act.ghost {
    color: var(--ink-dim);
    border-color: var(--line);
  }

  .publish-act {
    color: var(--intel);
    border-color: rgba(61, 240, 138, 0.4);
  }

  .publish-act:hover:not(:disabled) {
    box-shadow: 0 0 16px var(--intel-glow);
    border-color: var(--intel);
  }

  .link-row {
    display: flex;
    gap: 8px;
    align-items: stretch;
  }

  .link-text {
    flex: 1;
    font-family: var(--font-mono);
    font-size: 11px;
    color: var(--proof);
    background: var(--bg-raise);
    border: 1px solid var(--line);
    border-radius: 9px;
    padding: 10px 12px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    align-self: center;
  }

  .appeal-input {
    width: 100%;
    resize: vertical;
    min-height: 96px;
    font-family: var(--font-body);
    font-size: 14px;
    line-height: 1.6;
    color: var(--ink);
    background: var(--bg-raise);
    border: 1px solid var(--line);
    border-radius: 12px;
    padding: 12px 14px;
    outline: none;
    transition: border-color 0.2s ease, box-shadow 0.2s ease;
  }

  .appeal-input:focus {
    border-color: rgba(255, 176, 0, 0.55);
    box-shadow: 0 0 0 3px rgba(255, 176, 0, 0.12);
  }

  .appeal-input::placeholder {
    color: var(--ink-faint);
  }

  .appeal-foot {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
  }

  .appeal-count {
    font-family: var(--font-mono);
    font-size: 10px;
    color: var(--ink-faint);
  }

  .appeal-submit {
    color: var(--amber);
    border-color: rgba(255, 176, 0, 0.45);
  }

  .appeal-submit:hover:not(:disabled) {
    box-shadow: 0 0 16px var(--amber-glow);
    border-color: var(--amber);
  }

  /* ── mobile ──────────────────────────────────────────────────────── */
  @media (max-width: 640px) {
    .acard {
      padding: 14px;
      border-radius: 16px;
      gap: 14px;
    }

    .ink-line {
      font-size: 14.5px;
      line-height: 1.66;
    }

    .risk-chip {
      margin-left: 0;
    }

    .actions {
      flex-direction: column;
      align-items: stretch;
    }

    .action-group {
      justify-content: flex-start;
    }

    .act {
      flex: 1 1 auto;
      justify-content: center;
    }

    .feedback-group {
      justify-content: flex-end;
    }
  }

  /* ── reduced motion: the ink is simply there ─────────────────────── */
  @media (prefers-reduced-motion: reduce) {
    .acard,
    .acard.settled {
      transition: none;
      opacity: 1;
      transform: none;
    }

    .ink-line {
      animation: none;
      opacity: 1;
      filter: none;
      transform: none;
    }

    .dark-dot {
      animation: none;
    }
  }
</style>
