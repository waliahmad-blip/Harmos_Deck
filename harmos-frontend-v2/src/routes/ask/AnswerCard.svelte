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
  /* ═══ THE VERDICT MONUMENT — Milled-Obsidian Instrument Stylesheet ═══ */
  .acard {
    position: relative;
    border: 1px solid rgba(103, 232, 249, 0.24);
    border-radius: 22px;
    background:
      /* Viewfinder corner brackets */
      linear-gradient(rgba(103, 232, 249, 0.55), rgba(103, 232, 249, 0.55)) 10px 10px / 10px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.55), rgba(103, 232, 249, 0.55)) 10px 10px / 1.5px 10px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.55), rgba(103, 232, 249, 0.55)) calc(100% - 10px) 10px / 10px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.55), rgba(103, 232, 249, 0.55)) calc(100% - 10px) 10px / 1.5px 10px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.55), rgba(103, 232, 249, 0.55)) 10px calc(100% - 10px) / 10px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.55), rgba(103, 232, 249, 0.55)) 10px calc(100% - 10px) / 1.5px 10px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.55), rgba(103, 232, 249, 0.55)) calc(100% - 10px) calc(100% - 10px) / 10px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.55), rgba(103, 232, 249, 0.55)) calc(100% - 10px) calc(100% - 10px) / 1.5px 10px no-repeat,
      radial-gradient(85% 45% at 50% 0%, rgba(0, 229, 255, 0.08), transparent 72%),
      linear-gradient(168deg, rgba(13, 21, 34, 0.88), rgba(5, 9, 15, 0.97));
    padding: 22px 24px;
    display: flex;
    flex-direction: column;
    gap: 18px;
    overflow: hidden;
    backdrop-filter: blur(16px);
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.11),
      inset 0 0 42px rgba(0, 0, 0, 0.38),
      0 22px 54px rgba(0, 0, 0, 0.52);
    opacity: 0;
    transform: translateY(8px);
    transition: opacity 0.45s cubic-bezier(0.22, 1, 0.36, 1), transform 0.45s cubic-bezier(0.22, 1, 0.36, 1);
  }

  .acard::before {
    content: "";
    position: absolute;
    top: 0;
    left: 24px;
    right: 24px;
    height: 1.5px;
    background: linear-gradient(90deg, transparent, #00e5ff, #a855f7, #f59e0b, transparent);
    opacity: 0.78;
  }

  .acard.settled {
    opacity: 1;
    transform: translateY(0);
  }

  /* ── grade telemetry bar ── */
  .grades {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    padding-bottom: 14px;
    border-bottom: 1px solid rgba(122, 160, 210, 0.12);
  }

  .grade-chip {
    font-family: var(--font-mono);
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 0.16em;
    padding: 5px 11px;
    border-radius: 999px;
    border: 1px solid color-mix(in srgb, var(--gc, var(--line)) 48%, transparent);
    color: var(--gc, var(--ink-dim));
    background: color-mix(in srgb, var(--gc, transparent) 10%, rgba(3, 6, 11, 0.7));
    white-space: nowrap;
    font-variant-numeric: tabular-nums;
    box-shadow: 0 0 14px color-mix(in srgb, var(--gc, transparent) 14%, transparent);
  }

  .risk-chip {
    margin-left: auto;
  }

  .meta-chip {
    --gc: rgba(148, 182, 226, 0.65);
    border-style: solid;
    border-color: rgba(122, 160, 210, 0.18);
    background: rgba(3, 6, 11, 0.72);
    box-shadow: none;
  }

  .latency {
    font-weight: 400;
    opacity: 0.85;
  }

  /* ── primary verdict reading chamber (calm, zero-reflow settle) ── */
  .answer {
    display: flex;
    flex-direction: column;
    gap: 12px;
    padding: 16px 18px;
    border-radius: 15px;
    background: rgba(3, 6, 11, 0.68);
    border: 1px solid rgba(122, 160, 210, 0.13);
    border-left: 2.5px solid #00e5ff;
  }

  .brief-line {
    margin: 0;
    font-family: var(--font-body);
    font-size: 15.5px;
    line-height: 1.74;
    color: #f1f5f9;
    opacity: 0;
    transform: translateY(4px);
    animation: brief-settle 0.42s cubic-bezier(0.22, 1, 0.36, 1) forwards;
    animation-delay: calc(var(--settle-i, 0) * 65ms + 80ms);
  }

  @keyframes brief-settle {
    to {
      opacity: 1;
      transform: translateY(0);
    }
  }

  .escalation-note {
    padding: 11px 14px;
    border-left: 2.5px solid var(--amber);
    background: rgba(245, 158, 11, 0.08);
    border-radius: 0 10px 10px 0;
    color: #fde68a;
    font-size: 13px;
    line-height: 1.55;
  }

  /* ── dark-seam banner ── */
  .dark-banner {
    display: flex;
    gap: 11px;
    align-items: flex-start;
    padding: 12px 15px;
    border: 1px solid rgba(245, 158, 11, 0.32);
    border-radius: 13px;
    background: rgba(245, 158, 11, 0.07);
    font-size: 12.5px;
    line-height: 1.58;
    color: #cbd5e1;
  }

  .dark-banner em {
    color: rgba(148, 182, 226, 0.72);
    font-style: normal;
    font-family: var(--font-mono);
    font-size: 10.5px;
  }

  .dark-dot {
    flex: none;
    width: 7px;
    height: 7px;
    margin-top: 6px;
    border-radius: 50%;
    background: var(--amber);
    box-shadow: 0 0 8px var(--amber-glow);
  }

  /* ── claims ledger + calibrated constellation chart ── */
  .claims {
    border-top: 1px solid rgba(122, 160, 210, 0.12);
    padding-top: 16px;
  }

  .claims-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    margin-bottom: 12px;
  }

  .claims-head h3 {
    margin: 0;
    font-family: var(--font-mono);
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 0.24em;
    color: rgba(148, 182, 226, 0.68);
  }

  .claims-count {
    font-family: var(--font-mono);
    font-size: 9px;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
    color: #031018;
    background: #67e8f9;
    border-radius: 999px;
    padding: 2px 9px;
  }

  .star-map {
    position: relative;
    border: 1px solid rgba(122, 160, 210, 0.15);
    border-radius: 14px;
    overflow: hidden;
    background:
      repeating-linear-gradient(90deg, rgba(103, 232, 249, 0.035) 0 1px, transparent 1px 44px),
      repeating-linear-gradient(0deg, rgba(103, 232, 249, 0.035) 0 1px, transparent 1px 28px),
      radial-gradient(110% 120% at 50% 0%, rgba(0, 229, 255, 0.07), transparent 60%),
      rgba(3, 6, 11, 0.78);
  }

  .star-map-svg {
    display: block;
    width: 100%;
    height: 112px;
  }

  .star-edge {
    stroke: #67e8f9;
    stroke-width: 1;
    opacity: 0.42;
    stroke-dasharray: 100;
    stroke-dashoffset: 100;
    animation: edge-draw 0.55s cubic-bezier(0.22, 1, 0.36, 1) calc(0.2s + var(--e-i) * 0.14s) forwards;
  }

  @keyframes edge-draw {
    to {
      stroke-dashoffset: 0;
    }
  }

  .star {
    fill: var(--star-c);
    opacity: 0;
    filter: drop-shadow(0 0 4px var(--star-c));
    animation: star-ignite 0.4s ease calc(var(--s-i) * 0.12s) forwards;
  }

  .star-halo {
    fill: none;
    stroke: var(--star-c);
    stroke-width: 0.8;
    opacity: 0;
    animation: halo-ignite 0.4s ease calc(var(--s-i) * 0.12s) forwards;
  }

  @keyframes star-ignite {
    from { opacity: 0; }
    to { opacity: 1; }
  }

  @keyframes halo-ignite {
    from { opacity: 0; }
    to { opacity: 0.34; }
  }

  /* Steady illumination — no jarring flicker */
  .star.star-flicker {
    opacity: 0.75;
  }

  .claim-list {
    margin: 12px 0 0;
    padding: 0;
    list-style: none;
    display: flex;
    flex-direction: column;
    gap: 8px;
    max-height: 290px;
    overflow-y: auto;
    scrollbar-width: thin;
    scrollbar-color: rgba(103, 232, 249, 0.25) transparent;
  }

  .claim {
    display: flex;
    align-items: flex-start;
    gap: 11px;
    padding: 11px 14px;
    border: 1px solid rgba(122, 160, 210, 0.13);
    border-left: 2px solid var(--cc, rgba(103, 232, 249, 0.45));
    border-radius: 12px;
    background: rgba(5, 9, 16, 0.74);
    transition: border-color 0.2s ease, transform 0.2s ease, background 0.2s ease;
  }

  .claim:hover {
    border-color: rgba(103, 232, 249, 0.32);
    background: rgba(8, 14, 24, 0.88);
    transform: translateX(2px);
  }

  .claim-star {
    flex: none;
    font-size: 11px;
    line-height: 1.6;
  }

  .claim-text {
    flex: 1;
    font-size: 13px;
    line-height: 1.58;
    color: #cbd5e1;
  }

  .claim-chip {
    flex: none;
    font-family: var(--font-mono);
    font-size: 8px;
    font-weight: 700;
    letter-spacing: 0.13em;
    padding: 4px 9px;
    border-radius: 999px;
    border: 1px solid color-mix(in srgb, var(--cc) 50%, transparent);
    color: var(--cc);
    background: color-mix(in srgb, var(--cc) 9%, rgba(2, 4, 8, 0.7));
    margin-top: 1px;
    cursor: help;
    white-space: nowrap;
  }

  /* ── tactile action rail ── */
  .actions {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 10px;
    border-top: 1px solid rgba(122, 160, 210, 0.12);
    padding-top: 16px;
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
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 0.15em;
    color: #b4c2d4;
    background: rgba(4, 8, 14, 0.78);
    border: 1px solid rgba(122, 160, 210, 0.18);
    border-radius: 10px;
    padding: 9px 13px;
    cursor: pointer;
    transition: border-color 0.2s ease, color 0.2s ease, box-shadow 0.2s ease, transform 0.2s ease;
  }

  .act:hover:not(:disabled) {
    color: #67e8f9;
    border-color: rgba(103, 232, 249, 0.52);
    box-shadow: 0 0 16px rgba(0, 229, 255, 0.15);
    transform: translateY(-1px);
  }

  .act:disabled {
    opacity: 0.42;
    cursor: default;
  }

  .act-glyph {
    font-size: 12px;
    line-height: 1;
  }

  .act-count {
    font-size: 8.5px;
    font-variant-numeric: tabular-nums;
    color: #031018;
    background: #67e8f9;
    border-radius: 999px;
    padding: 1px 6px;
  }

  .watch-act:hover:not(:disabled) {
    color: #4ade80;
    border-color: rgba(34, 197, 94, 0.52);
    box-shadow: 0 0 16px rgba(34, 197, 94, 0.15);
  }

  .feedback-group {
    gap: 6px;
  }

  .thumb {
    width: 34px;
    height: 34px;
    border-radius: 10px;
    border: 1px solid rgba(122, 160, 210, 0.18);
    background: rgba(4, 8, 14, 0.78);
    color: #9aa9bc;
    font-size: 14px;
    cursor: pointer;
    transition: border-color 0.2s ease, color 0.2s ease, transform 0.2s ease;
  }

  .thumb:hover:not(:disabled) {
    border-color: #4ade80;
    color: #4ade80;
    transform: translateY(-1px);
  }

  .thumb.picked {
    border-color: #4ade80;
    color: #4ade80;
    background: rgba(34, 197, 94, 0.12);
    box-shadow: 0 0 14px rgba(34, 197, 94, 0.22);
  }

  .thumb:disabled {
    opacity: 0.45;
    cursor: default;
  }

  .appeal-act {
    color: #fbbf24;
    border-color: rgba(245, 158, 11, 0.34);
  }

  .appeal-act:hover:not(:disabled) {
    color: #fde68a;
    border-color: #f59e0b;
    box-shadow: 0 0 16px rgba(245, 158, 11, 0.18);
  }

  /* ── engraved cryptographic seal plate ── */
  .seal {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
    padding: 12px 15px;
    border: 1px solid rgba(103, 232, 249, 0.18);
    border-radius: 14px;
    background: rgba(2, 4, 8, 0.82);
    font-family: var(--font-mono);
  }

  .seal-label {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 8.5px;
    font-weight: 700;
    letter-spacing: 0.24em;
    color: #4ade80;
  }

  .seal-label::before {
    content: "";
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: #22c55e;
    box-shadow: 0 0 8px #22c55e;
  }

  .seal-hash {
    font-size: 10.5px;
    color: #67e8f9;
    background: rgba(0, 229, 255, 0.08);
    border: 1px solid rgba(0, 229, 255, 0.2);
    padding: 4px 9px;
    border-radius: 7px;
    cursor: help;
    font-variant-numeric: tabular-nums;
  }

  .seal-time {
    font-size: 9px;
    color: rgba(148, 182, 226, 0.56);
    letter-spacing: 0.06em;
  }

  .seal-spacer {
    flex: 1;
  }

  .seal-link {
    font-family: var(--font-mono);
    font-size: 8.5px;
    font-weight: 700;
    letter-spacing: 0.15em;
    color: #67e8f9;
    background: rgba(8, 14, 24, 0.8);
    border: 1px solid rgba(103, 232, 249, 0.36);
    border-radius: 8px;
    padding: 6px 11px;
    cursor: pointer;
    transition: border-color 0.2s ease, box-shadow 0.2s ease;
  }

  .seal-link:hover:not(:disabled) {
    box-shadow: 0 0 16px rgba(0, 229, 255, 0.22);
    border-color: #00e5ff;
  }

  .seal-link.live {
    color: #4ade80;
    border-color: rgba(34, 197, 94, 0.42);
  }

  .seal-link[data-vis="unlisted"] {
    color: #fbbf24;
    border-color: rgba(245, 158, 11, 0.42);
  }

  .seal-link:disabled {
    opacity: 0.45;
    cursor: default;
  }

  /* ── toast ── */
  .toast-line {
    font-family: var(--font-mono);
    font-size: 10.5px;
    letter-spacing: 0.05em;
    padding: 10px 13px;
    border-radius: 10px;
    border: 1px solid transparent;
  }

  .toast-line[data-tone="ok"] {
    color: #4ade80;
    background: rgba(34, 197, 94, 0.1);
    border-color: rgba(34, 197, 94, 0.3);
  }

  .toast-line[data-tone="warn"] {
    color: #fbbf24;
    background: rgba(245, 158, 11, 0.1);
    border-color: rgba(245, 158, 11, 0.3);
  }

  .toast-line[data-tone="err"] {
    color: #fca5a5;
    background: rgba(239, 68, 68, 0.1);
    border-color: rgba(239, 68, 68, 0.32);
  }

  /* ── share & appeal overlays ── */
  .overlay-veil {
    position: fixed;
    inset: 0;
    background: rgba(2, 4, 7, 0.78);
    backdrop-filter: blur(7px);
    -webkit-backdrop-filter: blur(7px);
    z-index: 40;
  }

  .share-pop, .appeal-pop {
    position: fixed;
    left: 50%;
    top: 50%;
    transform: translate(-50%, -50%);
    width: min(470px, calc(100vw - 32px));
    max-height: 86vh;
    overflow-y: auto;
    background:
      linear-gradient(rgba(103, 232, 249, 0.55), rgba(103, 232, 249, 0.55)) 10px 10px / 9px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.55), rgba(103, 232, 249, 0.55)) 10px 10px / 1.5px 9px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.55), rgba(103, 232, 249, 0.55)) calc(100% - 10px) 10px / 9px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.55), rgba(103, 232, 249, 0.55)) calc(100% - 10px) 10px / 1.5px 9px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.55), rgba(103, 232, 249, 0.55)) 10px calc(100% - 10px) / 9px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.55), rgba(103, 232, 249, 0.55)) 10px calc(100% - 10px) / 1.5px 9px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.55), rgba(103, 232, 249, 0.55)) calc(100% - 10px) calc(100% - 10px) / 9px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.55), rgba(103, 232, 249, 0.55)) calc(100% - 10px) calc(100% - 10px) / 1.5px 9px no-repeat,
      linear-gradient(168deg, rgba(13, 21, 34, 0.96), rgba(4, 8, 14, 0.99));
    border: 1px solid rgba(103, 232, 249, 0.3);
    border-radius: 20px;
    padding: 22px 24px;
    z-index: 41;
    display: flex;
    flex-direction: column;
    gap: 14px;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.12), 0 30px 80px rgba(0, 0, 0, 0.72);
  }

  .pop-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding-bottom: 10px;
    border-bottom: 1px solid rgba(122, 160, 210, 0.12);
  }

  .pop-head h3 {
    margin: 0;
    font-family: var(--font-mono);
    font-size: 10.5px;
    font-weight: 700;
    letter-spacing: 0.22em;
    color: #67e8f9;
  }

  .pop-close {
    width: 30px;
    height: 30px;
    display: grid;
    place-items: center;
    border-radius: 8px;
    border: 1px solid rgba(122, 160, 210, 0.22);
    background: rgba(6, 11, 18, 0.78);
    color: #8aa8cf;
    font-size: 17px;
    line-height: 1;
    cursor: pointer;
    transition: color 0.2s ease, border-color 0.2s ease;
  }

  .pop-close:hover {
    color: #fca5a5;
    border-color: rgba(239, 68, 68, 0.45);
  }

  .pop-note {
    margin: 0;
    font-size: 12.5px;
    line-height: 1.58;
    color: #b4c2d4;
  }

  .pop-note strong {
    color: #fbbf24;
    font-weight: 600;
  }

  .vis-choices {
    display: flex;
    flex-direction: column;
    gap: 8px;
    margin: 2px 0;
  }

  .vis-opt {
    display: flex;
    flex-direction: column;
    gap: 3px;
    text-align: left;
    padding: 11px 13px;
    border: 1px solid rgba(122, 160, 210, 0.16);
    border-radius: 12px;
    background: rgba(4, 8, 14, 0.75);
    cursor: pointer;
    transition: border-color 0.2s ease, background 0.2s ease;
  }

  .vis-opt:hover:not(:disabled) {
    border-color: rgba(103, 232, 249, 0.36);
  }

  .vis-opt.on {
    border-color: #00e5ff;
    background: rgba(0, 229, 255, 0.09);
  }

  .vis-opt:disabled {
    cursor: default;
  }

  .vis-opt-label {
    font-family: var(--font-mono);
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 0.18em;
    color: #e8ecf1;
  }

  .vis-opt.on .vis-opt-label {
    color: #67e8f9;
  }

  .vis-opt-note {
    font-size: 11.5px;
    line-height: 1.45;
    color: #96a5b8;
  }

  .link-row {
    display: flex;
    gap: 8px;
    align-items: stretch;
  }

  .link-text {
    flex: 1;
    font-family: var(--font-mono);
    font-size: 10.5px;
    color: #67e8f9;
    background: rgba(2, 4, 8, 0.85);
    border: 1px solid rgba(122, 160, 210, 0.2);
    border-radius: 10px;
    padding: 10px 12px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    align-self: center;
  }

  .pop-act {
    font-family: var(--font-mono);
    font-size: 9.5px;
    font-weight: 700;
    letter-spacing: 0.16em;
    color: #031018;
    background: linear-gradient(90deg, #67e8f9, #00e5ff);
    border: none;
    border-radius: 10px;
    padding: 11px 15px;
    cursor: pointer;
    transition: transform 0.2s ease, box-shadow 0.2s ease;
  }

  .pop-act:hover:not(:disabled) {
    transform: translateY(-1px);
    box-shadow: 0 6px 20px rgba(0, 229, 255, 0.35);
  }

  .pop-act:disabled {
    opacity: 0.4;
    cursor: default;
  }

  .pop-act.ghost {
    color: #9aa9bc;
    background: rgba(6, 11, 18, 0.78);
    border: 1px solid rgba(122, 160, 210, 0.22);
    box-shadow: none;
  }

  .appeal-input {
    width: 100%;
    box-sizing: border-box;
    resize: vertical;
    min-height: 100px;
    font-family: var(--font-body);
    font-size: 14px;
    line-height: 1.58;
    color: #f1f5f9;
    background: rgba(2, 4, 8, 0.85);
    border: 1px solid rgba(122, 160, 210, 0.22);
    border-radius: 12px;
    padding: 12px 14px;
    outline: none;
    transition: border-color 0.2s, box-shadow 0.2s;
  }

  .appeal-input:focus {
    border-color: rgba(245, 158, 11, 0.6);
    box-shadow: 0 0 0 3px rgba(245, 158, 11, 0.12);
  }

  .appeal-input::placeholder {
    color: rgba(148, 182, 226, 0.38);
  }

  .appeal-foot {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
  }

  .appeal-count {
    font-family: var(--font-mono);
    font-size: 9.5px;
    font-variant-numeric: tabular-nums;
    color: rgba(148, 182, 226, 0.56);
  }

  .appeal-submit {
    color: #031018;
    background: linear-gradient(90deg, #fcd34d, #f59e0b);
  }

  .appeal-submit:hover:not(:disabled) {
    box-shadow: 0 6px 20px rgba(245, 158, 11, 0.35);
  }

  /* ── mobile ── */
  @media (max-width: 640px) {
    .acard { padding: 16px; border-radius: 18px; gap: 14px; }
    .brief-line { font-size: 14.5px; line-height: 1.68; }
    .star-map-svg { height: 92px; }
    .risk-chip { margin-left: 0; }
    .actions { flex-direction: column; align-items: stretch; }
    .action-group { justify-content: flex-start; }
    .act { flex: 1 1 auto; justify-content: center; }
    .feedback-group { justify-content: flex-end; }
    .seal { gap: 8px; }
  }

  /* ── reduced motion ── */
  @media (prefers-reduced-motion: reduce) {
    .acard, .acard.settled { transition: none; opacity: 1; transform: none; }
    .brief-line { animation: none; opacity: 1; transform: none; }
    .star, .star-halo { animation: none; opacity: 1; }
    .star-halo { opacity: 0.34; }
    .star-edge { animation: none; stroke-dashoffset: 0; }
  }
</style>
