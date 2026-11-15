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
  // NEW MOTIF (deck-clean): THE CONSTELLATION BRIEF — the checked
  // claims form a star map above the ledger. Each claim is a star:
  // its position is deterministic (derived from the claim's own id —
  // the same claim always lands in the same sky), its size follows
  // the number of sources bound to it, its color follows its support
  // posture. Consecutive SUPPORTED claims draw an edge — the
  // constellation is literally the support chain; unchecked stars
  // flicker; contradicted ones burn red. The answer text itself
  // arrives with a FOCUS PULL — a slight letter-spacing contraction
  // and settle, like a lens finding the brief — never a blur-settle,
  // never a stream. No element here is decorative: every star is a
  // claim, every edge is a support link.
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

  // ── answer paragraphs — the focus-pull unit is the paragraph ──────
  const paragraphs = $derived(
    card.answer.split(/\n{2,}/).map((p) => p.trim()).filter(Boolean),
  );

  // ── CONSTELLATION BRIEF — the claims as a star map ───────────────
  // Position is deterministic: the claim's own id seeds it, so the
  // same claim always lands in the same sky (no layout lottery
  // between renders). Size = sources bound; color = support token.
  interface StarPoint {
    x: number;
    y: number;
    r: number;
    token: string;
    support: string;
  }

  /** Deterministic sky position from the claim id's hex bytes. */
  function starPos(seed: string): { x: number; y: number } {
    const h = seed.replace(/[^0-9a-f]/gi, "").padEnd(8, "7");
    const nx = parseInt(h.slice(0, 4), 16) / 0xffff;
    const ny = parseInt(h.slice(4, 8), 16) / 0xffff;
    return {
      x: 22 + Math.round(nx * 256),
      y: 14 + Math.round(ny * 90),
    };
  }

  const constellationStars = $derived.by((): StarPoint[] => {
    return card.claims.map((c, i) => {
      const sf = SUPPORT_FACES[c.support] ?? SUPPORT_FACES.unknown;
      const bound = Math.min(c.source_urls.length, 4);
      return {
        ...starPos(c.claim_id || `claim-${i}`),
        r: 2.2 + bound * 0.9,
        token: sf.token,
        support: c.support,
      };
    });
  });

  /** The support chain — an edge between two consecutive claims ONLY
   *  when both are supported. The constellation cannot lie: a gap in
   *  support is a gap in the sky. */
  const constellationEdges = $derived.by(() => {
    const edges: { x1: number; y1: number; x2: number; y2: number;
                   i: number }[] = [];
    for (let i = 0; i + 1 < constellationStars.length; i++) {
      const a = constellationStars[i];
      const b = constellationStars[i + 1];
      if (a.support === "supported" && b.support === "supported") {
        edges.push({ x1: a.x, y1: a.y, x2: b.x, y2: b.y, i });
      }
    }
    return edges;
  });

  // ── receipt visibility — the three honest states ─────────────────
  // private  · only the herald; the link 404s for strangers
  // unlisted · anyone WITH the link verifies; no public surface
  // public   · eligible for public surfaces (the hall of receipts)
  const VIS_CYCLE = ["private", "unlisted", "public"] as const;

  const currentVisibility = $derived(
    card.receipt.visibility ||
      (card.receipt.is_public ? "public" : "private"),
  );

  const VIS_FACES: Record<string, { label: string; note: string }> = {
    private: {
      label: "PRIVATE",
      note: "Only you. The link 404s for everyone else.",
    },
    unlisted: {
      label: "UNLISTED",
      note: "Anyone WITH the link can verify. No public surface lists it.",
    },
    public: {
      label: "PUBLIC",
      note: "Verifiable by link AND eligible for public surfaces.",
    },
  };

  /** Cycle the seal footer's visibility chip: private → unlisted →
   *  public → private. Unlisted is the middle stop — the link works,
   *  the surface doesn't. */
  function cycleVisibility(): void {
    const i = VIS_CYCLE.indexOf(
      currentVisibility as (typeof VIS_CYCLE)[number]);
    const next = VIS_CYCLE[(i + 1) % VIS_CYCLE.length];
    void publishReceipt(next !== "private", next);
  }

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

  <!-- ── 3 · the answer — focus pull, paragraph by paragraph ──────── -->
  <div class="answer" aria-label="Answer">
    {#each paragraphs as para, i}
      <p class="brief-line" style="--settle-i: {i}">{para}</p>
    {/each}
    {#if verdict.escalation_note}
      <p class="escalation-note brief-line"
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

      <!-- the constellation — every star is a claim, every edge is a
           support link. Unchecked stars flicker; contradicted burn. -->
      <div class="star-map" aria-hidden="true">
        <svg class="star-map-svg" viewBox="0 0 300 120">
          {#each constellationEdges as e}
            <line
              class="star-edge"
              x1={e.x1} y1={e.y1} x2={e.x2} y2={e.y2}
              pathLength="100"
              style="--e-i: {e.i}"
            />
          {/each}
          {#each constellationStars as s, i}
            <circle
              class="star-halo"
              cx={s.x} cy={s.y} r={s.r + 3.5}
              style="--star-c: var(--{s.token}); --s-i: {i}"
            />
            <circle
              class="star"
              class:star-flicker={s.support === "unknown"}
              cx={s.x} cy={s.y} r={s.r}
              style="--star-c: var(--{s.token}); --s-i: {i}"
            />
          {/each}
        </svg>
      </div>

      <ul class="claim-list">
        {#each card.claims as claim, i}
          {@const sf = SUPPORT_FACES[claim.support] ??
            SUPPORT_FACES.unknown}
          <li class="claim brief-line" style="--settle-i: {i + 2}">
            <span class="claim-star" style="color: var(--{sf.token})"
                  aria-hidden="true">✦</span>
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
      <button class="act watch-act" onclick={() => void createWatch(24)}
              disabled={cardActions.busy === "watch" ||
                        Boolean(cardActions.watchCreated)}
              title="Save this question — we re-check it and tell you if the verdict moves">
        <span class="act-glyph" aria-hidden="true">◉</span>
        {cardActions.watchCreated
          ? "SAVED — RE-CHECK SET"
          : "SAVE FOR RE-CHECK"}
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
        class:live={currentVisibility !== "private"}
        data-vis={currentVisibility}
        onclick={cycleVisibility}
        disabled={cardActions.busy === "visibility"}
        title="{VIS_FACES[currentVisibility].note} — click to change"
      >
        {VIS_FACES[currentVisibility].label}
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
        {#if currentVisibility === "private"}
          The receipt is <strong>private</strong> right now — choose
          UNLISTED or PUBLIC below, or the link will 404 for strangers.
        {/if}
      </p>

      <!-- the visibility chooser — three honest states, each with its
           consequence written on the button -->
      <div class="vis-choices" role="group" aria-label="Receipt visibility">
        {#each VIS_CYCLE as vis}
          <button
            class="vis-opt"
            class:on={currentVisibility === vis}
            onclick={() => void publishReceipt(vis !== "private", vis)}
            disabled={cardActions.busy === "visibility" ||
                      currentVisibility === vis}
          >
            <span class="vis-opt-label">{VIS_FACES[vis].label}</span>
            <span class="vis-opt-note">{VIS_FACES[vis].note}</span>
          </button>
        {/each}
      </div>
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

  /* Focus pull: the brief arrives like a lens finding it — a slight
     letter-spacing contraction and a 5px settle, staggered by
     --settle-i. No blur, no stream: a verified answer is a finished
     document — it comes into focus, it does not type. */
  .brief-line {
    margin: 0;
    font-family: var(--font-body);
    font-size: 15px;
    line-height: 1.72;
    color: var(--ink);
    opacity: 0;
    letter-spacing: 0.045em;
    transform: translateY(5px);
    animation: brief-focus 0.65s cubic-bezier(0.22, 0.9, 0.3, 1) forwards;
    animation-delay: calc(var(--settle-i, 0) * 90ms + 150ms);
  }

  @keyframes brief-focus {
    100% {
      opacity: 1;
      letter-spacing: 0.005em;
      transform: translateY(0);
    }
  }

  /* ── the constellation star map ──────────────────────────────────── */
  .star-map {
    border: 1px solid var(--line-plain);
    border-radius: 12px;
    background:
      radial-gradient(
        140% 120% at 50% 0%,
        rgb(var(--pal-4aeff7) / 0.03),
        transparent 60%
      );
    overflow: hidden;
  }

  .star-map-svg {
    display: block;
    width: 100%;
    height: 110px;
  }

  /* an edge is a support link — it draws itself between its stars,
     staggered, so the constellation assembles in claim order */
  .star-edge {
    stroke: var(--intel);
    stroke-width: 0.8;
    opacity: 0.55;
    stroke-dasharray: 100;
    stroke-dashoffset: 100;
    animation: edge-draw 0.6s ease-out
      calc(0.5s + var(--e-i) * 0.3s) forwards;
  }

  @keyframes edge-draw {
    to { stroke-dashoffset: 0; }
  }

  .star {
    fill: var(--star-c);
    opacity: 0;
    animation: star-ignite 0.5s ease calc(var(--s-i) * 0.22s) forwards;
  }

  .star-halo {
    fill: none;
    stroke: var(--star-c);
    stroke-width: 0.6;
    opacity: 0;
    animation: halo-ignite 0.5s ease calc(var(--s-i) * 0.22s) forwards;
  }

  @keyframes star-ignite {
    0% { opacity: 0; transform: scale(0.4); transform-origin: center;
         transform-box: fill-box; }
    65% { opacity: 1; transform: scale(1.5); transform-origin: center;
          transform-box: fill-box; }
    100% { opacity: 1; transform: scale(1); transform-origin: center;
           transform-box: fill-box; }
  }

  @keyframes halo-ignite {
    0% { opacity: 0; }
    100% { opacity: 0.28; }
  }

  /* unchecked stars flicker — the map says "not verified" in light */
  .star.star-flicker {
    animation:
      star-ignite 0.5s ease calc(var(--s-i) * 0.22s) forwards,
      star-flicker 2.2s ease-in-out
        calc(0.6s + var(--s-i) * 0.22s) infinite;
  }

  @keyframes star-flicker {
    0%, 100% { opacity: 1; }
    45% { opacity: 0.35; }
    60% { opacity: 0.8; }
  }

  /* the star bullet — each ledger row carries its own star, matching
     the map above it */
  .claim-star {
    flex: none;
    font-size: 10px;
    line-height: 1.6;
    text-shadow: 0 0 6px currentColor;
  }

  /* ── the visibility chooser ──────────────────────────────────────── */
  .vis-choices {
    display: flex;
    flex-direction: column;
    gap: 8px;
    margin: 12px 0;
  }

  .vis-opt {
    display: flex;
    flex-direction: column;
    gap: 3px;
    text-align: left;
    padding: 9px 12px;
    border: 1px solid var(--line);
    border-radius: 10px;
    background: transparent;
    cursor: pointer;
    transition: border-color 0.25s ease, background 0.25s ease;
  }

  .vis-opt:hover:not(:disabled) {
    border-color: var(--line-strong);
  }

  .vis-opt.on {
    border-color: var(--proof);
    background: var(--proof-dim);
  }

  .vis-opt:disabled {
    cursor: default;
  }

  .vis-opt-label {
    font-family: var(--font-mono);
    font-size: 9.5px;
    font-weight: 700;
    letter-spacing: 0.18em;
    color: var(--ink);
  }

  .vis-opt.on .vis-opt-label {
    color: var(--proof);
    text-shadow: 0 0 8px var(--proof-glow);
  }

  .vis-opt-note {
    font-size: 11.5px;
    line-height: 1.45;
    color: var(--ink-dim);
  }

  /* the seal footer's 3-state visibility chip */
  .seal-link[data-vis="unlisted"] {
    color: var(--amber);
    border-bottom-color: rgb(var(--pal-ffb000) / 0.4);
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
    border: 1px solid rgb(var(--pal-ffb000) / 0.3);
    border-radius: 12px;
    background: var(--amber-dim);
    font-size: 13px;
    line-height: 1.55;
    color: color-mix(in oklch, var(--ink-dim) 80%, var(--ink));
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
    background: rgb(var(--pal-0d1520) / 0.45);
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
    border-color: rgb(var(--pal-4aeff7) / 0.45);
    box-shadow: 0 0 14px rgb(var(--pal-4aeff7) / 0.12);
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
    border-color: rgb(var(--pal-ffb000) / 0.3);
  }

  .appeal-act:hover:not(:disabled) {
    color: var(--amber);
    border-color: var(--amber);
    box-shadow: 0 0 14px rgb(var(--pal-ffb000) / 0.14);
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
    border: 1px solid rgb(var(--pal-4aeff7) / 0.35);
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
    border-color: rgb(var(--pal-3df08a) / 0.4);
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
    color: color-mix(in oklch, var(--alert) 85%, var(--ink));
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
    background: rgb(var(--pal-05070c) / 0.66);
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
    border: 1px solid rgb(var(--pal-4aeff7) / 0.4);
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
    border-color: rgb(var(--pal-ffb000) / 0.55);
    box-shadow: 0 0 0 3px rgb(var(--pal-ffb000) / 0.12);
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
    border-color: rgb(var(--pal-ffb000) / 0.45);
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

    .brief-line {
      font-size: 14.5px;
      line-height: 1.66;
    }

    .star-map-svg {
      height: 90px;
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

  /* ── reduced motion: the brief is simply there, the sky complete ─── */
  @media (prefers-reduced-motion: reduce) {
    .acard,
    .acard.settled {
      transition: none;
      opacity: 1;
      transform: none;
    }

    .brief-line {
      animation: none;
      opacity: 1;
      letter-spacing: 0.005em;
      transform: none;
    }

    .star,
    .star-halo {
      animation: none;
      opacity: 1;
    }

    .star-halo {
      opacity: 0.28;
    }

    .star-edge {
      animation: none;
      stroke-dashoffset: 0;
    }

    .dark-dot {
      animation: none;
    }
  }
</style>
