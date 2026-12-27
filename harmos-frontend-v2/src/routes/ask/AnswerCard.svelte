<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // AnswerCard - the verdict card (Ask screen 1/6 · routes/ask/)
  // ─────────────────────────────────────────────────────────────────────
  // THE centerpiece of Lane 2. One card, verdict-first:
  //
  //   ┌───────────────────────────────────────────────┐
  //   │ VerdictStrip (the rail)                        │
  //   │ grade chips: trust · evidence · freshness      │
  //   │ ───────────────────────────────────────────── │
  //   │ the answer text (settled ink, not a stream)    │
  //   │ claim list - each with its support chip        │
  //   │ action rail: evidence · repair · watch · share │
  //   └───────────────────────────────────────────────┘
  //
  // DESIGN FAMILY: glass-2 panel on obsidian-sapphire, Space Grotesk
  // for prose, JetBrains Mono for everything that must be exact,
  // semantic tokens only.
  //
  // NEW MOTIF (deck-clean): THE CONSTELLATION BRIEF - the checked
  // claims form a star map above the ledger. Each claim is a star:
  // its position is deterministic (derived from the claim's own id -
  // the same claim always lands in the same sky), its size follows
  // the number of sources bound to it, its color follows its support
  // posture. Consecutive SUPPORTED claims draw an edge - the
  // constellation is literally the support chain; unchecked stars
  // flicker; contradicted ones burn red. The answer text itself
  // arrives with a FOCUS PULL - a slight letter-spacing contraction
  // and settle, like a lens finding the brief - never a blur-settle,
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

  import { normalizeCard } from "../../lib/ask.api";

  interface Props {
    card?: AskCard;
    phase?: string;
    onOpenLegend?: () => void;
  }

  let { card = normalizeCard(null), phase = "done", onOpenLegend }: Props = $props();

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

  // ── answer paragraphs - the focus-pull unit is the paragraph ──────
  const paragraphs = $derived(
    card.answer.split(/\n{2,}/).map((p) => p.trim()).filter(Boolean),
  );

  // ── CONSTELLATION BRIEF - the claims as a star map ───────────────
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

  /** The support chain - an edge between two consecutive claims ONLY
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

  // ── receipt visibility - the three honest states ─────────────────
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
   *  public → private. Unlisted is the middle stop - the link works,
   *  the surface doesn't. */
  function cycleVisibility(): void {
    const i = VIS_CYCLE.indexOf(
      currentVisibility as (typeof VIS_CYCLE)[number]);
    const next = VIS_CYCLE[(i + 1) % VIS_CYCLE.length];
    void publishReceipt(next !== "private", next);
  }

  // ── grade chip label: "TRUST HIGH" - never a percentage ──────────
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

  <!-- ── 3 · the answer - focus pull, paragraph by paragraph ──────── -->
  <div class="answer" aria-label="Answer">
    {#each paragraphs as para, i}
      <p class="brief-line" style="--settle-i: {i}">{para}</p>
    {:else}
      <p class="eg-empty mono">No answer text was returned.</p>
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
        - the verdict says UNKNOWN, and that is the honest answer.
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
<p class="harmos-plain-sub harmos-plain-sub--compact" data-plain-subtitle="1">Clear summary paired with confidence level and source links.</p>


      <!-- the constellation - every star is a claim, every edge is a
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
        {:else}
          <p class="eg-empty mono">No claim was extracted from this answer.</p>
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
              title="Save this question: we re-check it and tell you if the verdict moves">
        <span class="act-glyph" aria-hidden="true">◉</span>
        {cardActions.watchCreated
          ? "SAVED - RE-CHECK SET"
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

  <!-- ── 8 · the seal footer - the receipt, made visible ──────────── -->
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
        title="{VIS_FACES[currentVisibility].note} - click to change"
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
        The verify link shows the sealed receipt - verdict, hashes,
        chain position. It never shows your identity.
        {#if currentVisibility === "private"}
          The receipt is <strong>private</strong> right now - choose
          UNLISTED or PUBLIC below, or the link will 404 for strangers.
        {/if}
      </p>

      <!-- the visibility chooser - three honest states, each with its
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
        receipt carries the reversal in the log - the chain keeps the record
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
  /* ═══ THE VERDICT MONUMENT - High-Craft Instrument Detailing ═══ */
  .acard {
    position: relative;
    border: 1px solid rgba(103, 232, 249, 0.26);
    border-radius: 22px;
    background:
      /* Viewfinder corner brackets */
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) 10px 10px / 10px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) 10px 10px / 1.5px 10px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) calc(100% - 10px) 10px / 10px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) calc(100% - 10px) 10px / 1.5px 10px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) 10px calc(100% - 10px) / 10px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) 10px calc(100% - 10px) / 1.5px 10px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) calc(100% - 10px) calc(100% - 10px) / 10px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) calc(100% - 10px) calc(100% - 10px) / 1.5px 10px no-repeat,
      radial-gradient(85% 45% at 50% 0%, rgba(0, 229, 255, 0.09), transparent 72%),
      linear-gradient(168deg, rgba(13, 21, 34, 0.9), rgba(5, 9, 15, 0.98));
    padding: 22px 24px;
    display: flex;
    flex-direction: column;
    gap: 18px;
    overflow: hidden;
    backdrop-filter: blur(18px);
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.12),
      inset 0 0 0 1px rgba(255, 255, 255, 0.025),
      inset 0 0 42px rgba(0, 0, 0, 0.4),
      0 24px 58px rgba(0, 0, 0, 0.56);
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
    background: linear-gradient(90deg, transparent, var(--harmos), var(--steel-violet), var(--aegis), transparent);
    opacity: 0.85;
  }

  .acard.settled {
    opacity: 1;
    transform: translateY(0);
  }

  /* ── anodized grade telemetry bar ── */
  .grades {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    padding-bottom: 14px;
    border-bottom: 1px solid rgba(122, 160, 210, 0.13);
  }

  .grade-chip {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-family: var(--font-mono);
    font-size: 8.5px;
    font-weight: 700;
    letter-spacing: 0.16em;
    padding: 5px 11px;
    border-radius: 999px;
    border: 1px solid color-mix(in srgb, var(--gc, var(--line)) 48%, transparent);
    color: var(--gc, var(--ink-dim));
    background: color-mix(in srgb, var(--gc, transparent) 10%, rgba(3, 6, 11, 0.78));
    white-space: nowrap;
    font-variant-numeric: tabular-nums;
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.06),
      0 0 14px color-mix(in srgb, var(--gc, transparent) 14%, transparent);
  }

  .grade-chip::before {
    content: "";
    width: 5px;
    height: 5px;
    border-radius: 50%;
    background: var(--gc, rgba(148, 182, 226, 0.6));
    box-shadow: 0 0 7px var(--gc, transparent);
    flex-shrink: 0;
  }

  .risk-chip {
    margin-left: auto;
  }

  .meta-chip {
    --gc: rgba(148, 182, 226, 0.68);
    border-style: solid;
    border-color: rgba(122, 160, 210, 0.2);
    background: rgba(3, 6, 11, 0.78);
    box-shadow: none;
  }

  .meta-chip::before {
    display: none;
  }

  .latency {
    font-weight: 400;
    opacity: 0.85;
  }

  /* ── primary verdict reading chamber (calm, zero-reflow settle) ── */
  .answer {
    position: relative;
    display: flex;
    flex-direction: column;
    gap: 13px;
    padding: 18px 20px;
    border-radius: 16px;
    background:
      linear-gradient(180deg, rgba(0, 229, 255, 0.03), transparent 45%),
      rgba(3, 6, 11, 0.74);
    border: 1px solid rgba(122, 160, 210, 0.14);
    border-left: 2.5px solid var(--harmos);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.04);
  }

  .brief-line {
    position: relative;
    margin: 0;
    padding-left: 12px;
    font-family: var(--font-body);
    font-size: 15.5px;
    line-height: 1.74;
    color: var(--ink-white);
    opacity: 0;
    transform: translateY(4px);
    animation: brief-settle 0.42s cubic-bezier(0.22, 1, 0.36, 1) forwards;
    animation-delay: calc(var(--settle-i, 0) * 65ms + 80ms);
  }

  .brief-line::before {
    content: "";
    position: absolute;
    left: 0;
    top: 0.68em;
    width: 4px;
    height: 1.5px;
    background: rgba(103, 232, 249, 0.45);
  }

  @keyframes brief-settle {
    to {
      opacity: 1;
      transform: translateY(0);
    }
  }

  .escalation-note {
    display: flex;
    flex-direction: column;
    gap: 4px;
    padding: 12px 15px;
    border: 1px solid rgba(245, 158, 11, 0.28);
    border-left: 2.5px solid var(--amber);
    background: rgba(245, 158, 11, 0.08);
    border-radius: 0 11px 11px 0;
    color: var(--warn-pale);
    font-size: 13px;
    line-height: 1.55;
  }

  .escalation-note::before {
    content: "⚠ ESCALATION NOTICE";
    font-family: var(--font-mono);
    font-size: 7.5px;
    font-weight: 700;
    letter-spacing: 0.2em;
    color: var(--warn-hi);
  }

  /* ── dark-seam banner ── */
  .dark-banner {
    display: flex;
    gap: 11px;
    align-items: flex-start;
    padding: 12px 15px;
    border: 1px solid rgba(245, 158, 11, 0.34);
    border-radius: 13px;
    background: rgba(245, 158, 11, 0.07);
    font-size: 12.5px;
    line-height: 1.58;
    color: var(--sc-azure-84);
  }

  .dark-banner em {
    color: rgba(148, 182, 226, 0.76);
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

  /* ── claims ledger + calibrated constellation viewport ── */
  .claims {
    border-top: 1px solid rgba(122, 160, 210, 0.13);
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
    color: rgba(148, 182, 226, 0.72);
  }

  .claims-count {
    font-family: var(--font-mono);
    font-size: 9px;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
    color: var(--bg-abyss);
    background: var(--acc-soft);
    border-radius: 999px;
    padding: 2px 9px;
    box-shadow: 0 0 10px rgba(103, 232, 249, 0.35);
  }

  .star-map {
    position: relative;
    border: 1px solid rgba(103, 232, 249, 0.18);
    border-radius: 14px;
    overflow: hidden;
    background:
      /* Central crosshair calibration axes */
      linear-gradient(rgba(103, 232, 249, 0.08), rgba(103, 232, 249, 0.08)) 50% 0 / 1px 100% no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.08), rgba(103, 232, 249, 0.08)) 0 50% / 100% 1px no-repeat,
      repeating-linear-gradient(90deg, rgba(103, 232, 249, 0.035) 0 1px, transparent 1px 44px),
      repeating-linear-gradient(0deg, rgba(103, 232, 249, 0.035) 0 1px, transparent 1px 28px),
      radial-gradient(110% 120% at 50% 0%, rgba(0, 229, 255, 0.08), transparent 60%),
      rgba(3, 6, 11, 0.82);
    box-shadow: inset 0 0 24px rgba(0, 0, 0, 0.45);
  }

  .star-map::before {
    content: "";
    position: absolute;
    inset: 6px;
    pointer-events: none;
    background:
      linear-gradient(rgba(103, 232, 249, 0.45), rgba(103, 232, 249, 0.45)) 0 0 / 7px 1px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.45), rgba(103, 232, 249, 0.45)) 0 0 / 1px 7px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.45), rgba(103, 232, 249, 0.45)) 100% 100% / 7px 1px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.45), rgba(103, 232, 249, 0.45)) 100% 100% / 1px 7px no-repeat;
  }

  .star-map::after {
    content: "CLAIM TOPOLOGY // CONSTELLATION";
    position: absolute;
    top: 7px;
    right: 10px;
    font-family: var(--font-mono);
    font-size: 6.5px;
    letter-spacing: 0.18em;
    color: rgba(148, 182, 226, 0.42);
    pointer-events: none;
  }

  .star-map-svg {
    display: block;
    width: 100%;
    height: 114px;
  }

  .star-edge {
    stroke: var(--acc-soft);
    stroke-width: 1;
    opacity: 0.45;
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

  .star.star-flicker {
    opacity: 0.78;
  }

  .claim-list {
    margin: 12px 0 0;
    padding: 0 4px 0 0;
    list-style: none;
    display: flex;
    flex-direction: column;
    gap: 8px;
    max-height: 290px;
    overflow-y: auto;
    scrollbar-width: thin;
    scrollbar-color: rgba(103, 232, 249, 0.28) transparent;
  }

  .claim-list::-webkit-scrollbar,
  .share-pop::-webkit-scrollbar,
  .appeal-pop::-webkit-scrollbar {
    width: 5px;
  }

  .claim-list::-webkit-scrollbar-thumb,
  .share-pop::-webkit-scrollbar-thumb,
  .appeal-pop::-webkit-scrollbar-thumb {
    background: rgba(103, 232, 249, 0.28);
    border-radius: 999px;
  }

  .claim {
    display: flex;
    align-items: flex-start;
    gap: 11px;
    padding: 11px 14px;
    border: 1px solid rgba(122, 160, 210, 0.14);
    border-left: 2.5px solid var(--cc, rgba(103, 232, 249, 0.45));
    border-radius: 12px;
    background:
      linear-gradient(95deg, color-mix(in srgb, var(--cc, transparent) 5%, rgba(5, 9, 16, 0.78)), rgba(5, 9, 16, 0.82));
    transition: border-color 0.2s ease, transform 0.2s ease, background 0.2s ease, box-shadow 0.2s ease;
  }

  .claim:hover {
    border-color: color-mix(in srgb, var(--cc, #67e8f9) 42%, rgba(122, 160, 210, 0.25));
    background:
      linear-gradient(95deg, color-mix(in srgb, var(--cc, transparent) 9%, rgba(8, 14, 24, 0.9)), rgba(8, 14, 24, 0.92));
    box-shadow: 0 6px 18px rgba(0, 0, 0, 0.32);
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
    color: var(--sc-azure-84);
  }

  .claim-chip {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    flex: none;
    font-family: var(--font-mono);
    font-size: 8px;
    font-weight: 700;
    letter-spacing: 0.13em;
    padding: 4px 9px;
    border-radius: 999px;
    border: 1px solid color-mix(in srgb, var(--cc) 50%, transparent);
    color: var(--cc);
    background: color-mix(in srgb, var(--cc) 9%, rgba(2, 4, 8, 0.75));
    margin-top: 1px;
    cursor: help;
    white-space: nowrap;
  }

  .claim-chip::before {
    content: "";
    width: 4.5px;
    height: 4.5px;
    border-radius: 50%;
    background: var(--cc);
    box-shadow: 0 0 6px var(--cc);
  }

  /* ── tactile mechanical action rail ── */
  .actions {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 10px;
    border-top: 1px solid rgba(122, 160, 210, 0.13);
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
    color: var(--sc-azure-77);
    background: rgba(4, 8, 14, 0.82);
    border: 1px solid rgba(122, 160, 210, 0.2);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.05);
    border-radius: 10px;
    padding: 9px 13px;
    cursor: pointer;
    transition: border-color 0.2s ease, color 0.2s ease, box-shadow 0.2s ease, transform 0.15s ease;
  }

  .act:hover:not(:disabled),
  .act:focus-visible:not(:disabled) {
    outline: none;
    color: var(--acc-soft);
    border-color: rgba(103, 232, 249, 0.55);
    box-shadow: 0 0 16px rgba(0, 229, 255, 0.16);
    transform: translateY(-1px);
  }

  .act:active:not(:disabled) {
    transform: translateY(1px) scale(0.985);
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
    color: var(--bg-abyss);
    background: var(--acc-soft);
    border-radius: 999px;
    padding: 1px 6px;
  }

  .watch-act:hover:not(:disabled),
  .watch-act:focus-visible:not(:disabled) {
    color: var(--ok-soft);
    border-color: rgba(34, 197, 94, 0.55);
    box-shadow: 0 0 16px rgba(34, 197, 94, 0.16);
  }

  .feedback-group {
    gap: 6px;
  }

  .thumb {
    width: 34px;
    height: 34px;
    border-radius: 10px;
    border: 1px solid rgba(122, 160, 210, 0.2);
    background: rgba(4, 8, 14, 0.82);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.05);
    color: var(--sc-slate-67);
    font-size: 14px;
    cursor: pointer;
    transition: border-color 0.2s ease, color 0.2s ease, transform 0.15s ease, box-shadow 0.2s ease;
  }

  .thumb:hover:not(:disabled),
  .thumb:focus-visible:not(:disabled) {
    outline: none;
    border-color: var(--ok-soft);
    color: var(--ok-soft);
    transform: translateY(-1px);
  }

  .thumb:active:not(:disabled) {
    transform: translateY(1px) scale(0.97);
  }

  .thumb.picked {
    border-color: var(--ok-soft);
    color: var(--ok-soft);
    background: rgba(34, 197, 94, 0.14);
    box-shadow: 0 0 14px rgba(34, 197, 94, 0.24);
  }

  .thumb:disabled {
    opacity: 0.45;
    cursor: default;
  }

  .appeal-act {
    color: var(--warn-hi);
    border-color: rgba(245, 158, 11, 0.36);
  }

  .appeal-act:hover:not(:disabled),
  .appeal-act:focus-visible:not(:disabled) {
    color: var(--warn-pale);
    border-color: var(--aegis);
    box-shadow: 0 0 16px rgba(245, 158, 11, 0.2);
  }

  /* ── security-patterned cryptographic notary seal plate ── */
  .seal {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
    padding: 12px 15px;
    border: 1px solid rgba(103, 232, 249, 0.2);
    border-radius: 14px;
    background:
      repeating-linear-gradient(
        -45deg,
        rgba(103, 232, 249, 0.025) 0 4px,
        transparent 4px 10px
      ),
      rgba(2, 4, 8, 0.86);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.04);
    font-family: var(--font-mono);
  }

  .seal-label {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 8.5px;
    font-weight: 700;
    letter-spacing: 0.24em;
    color: var(--ok-soft);
  }

  .seal-label::before {
    content: "";
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: var(--ok);
    box-shadow: 0 0 8px var(--ok);
  }

  .seal-hash {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 10.5px;
    color: var(--acc-soft);
    background: rgba(0, 229, 255, 0.08);
    border: 1px solid rgba(0, 229, 255, 0.22);
    padding: 4px 9px;
    border-radius: 7px;
    cursor: help;
    font-variant-numeric: tabular-nums;
  }

  .seal-hash::before {
    content: "ROOT";
    font-size: 7px;
    letter-spacing: 0.14em;
    color: rgba(148, 182, 226, 0.65);
    padding-right: 5px;
    border-right: 1px solid rgba(103, 232, 249, 0.22);
  }

  .seal-time {
    font-size: 9px;
    color: rgba(148, 182, 226, 0.58);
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
    color: var(--acc-soft);
    background: rgba(8, 14, 24, 0.86);
    border: 1px solid rgba(103, 232, 249, 0.38);
    border-radius: 8px;
    padding: 6px 11px;
    cursor: pointer;
    transition: border-color 0.2s ease, box-shadow 0.2s ease, transform 0.15s ease;
  }

  .seal-link:hover:not(:disabled),
  .seal-link:focus-visible:not(:disabled) {
    outline: none;
    box-shadow: 0 0 16px rgba(0, 229, 255, 0.24);
    border-color: var(--harmos);
    transform: translateY(-1px);
  }

  .seal-link.live {
    color: var(--ok-soft);
    border-color: rgba(34, 197, 94, 0.45);
  }

  .seal-link[data-vis="unlisted"] {
    color: var(--warn-hi);
    border-color: rgba(245, 158, 11, 0.45);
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
    color: var(--ok-soft);
    background: rgba(34, 197, 94, 0.1);
    border-color: rgba(34, 197, 94, 0.32);
  }

  .toast-line[data-tone="warn"] {
    color: var(--warn-hi);
    background: rgba(245, 158, 11, 0.1);
    border-color: rgba(245, 158, 11, 0.32);
  }

  .toast-line[data-tone="err"] {
    color: var(--bad-pale);
    background: rgba(239, 68, 68, 0.1);
    border-color: rgba(239, 68, 68, 0.34);
  }

  /* ── share & appeal overlays ── */
  .overlay-veil {
    position: fixed;
    inset: 0;
    background: rgba(2, 4, 7, 0.8);
    backdrop-filter: blur(8px);
    -webkit-backdrop-filter: blur(8px);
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
    scrollbar-width: thin;
    scrollbar-color: rgba(103, 232, 249, 0.28) transparent;
    background:
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) 10px 10px / 9px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) 10px 10px / 1.5px 9px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) calc(100% - 10px) 10px / 9px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) calc(100% - 10px) 10px / 1.5px 9px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) 10px calc(100% - 10px) / 9px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) 10px calc(100% - 10px) / 1.5px 9px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) calc(100% - 10px) calc(100% - 10px) / 9px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) calc(100% - 10px) calc(100% - 10px) / 1.5px 9px no-repeat,
      linear-gradient(168deg, rgba(13, 21, 34, 0.97), rgba(4, 8, 14, 0.99));
    border: 1px solid rgba(103, 232, 249, 0.32);
    border-radius: 20px;
    padding: 22px 24px;
    z-index: 41;
    display: flex;
    flex-direction: column;
    gap: 14px;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.14), 0 32px 84px rgba(0, 0, 0, 0.76);
  }

  .pop-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding-bottom: 10px;
    border-bottom: 1px solid rgba(122, 160, 210, 0.13);
  }

  .pop-head h3 {
    margin: 0;
    font-family: var(--font-mono);
    font-size: 10.5px;
    font-weight: 700;
    letter-spacing: 0.22em;
    color: var(--acc-soft);
  }

  .pop-close {
    width: 30px;
    height: 30px;
    display: grid;
    place-items: center;
    border-radius: 8px;
    border: 1px solid rgba(122, 160, 210, 0.22);
    background: rgba(6, 11, 18, 0.8);
    color: var(--sc-azure-68);
    font-size: 17px;
    line-height: 1;
    cursor: pointer;
    transition: color 0.2s ease, border-color 0.2s ease;
  }

  .pop-close:hover,
  .pop-close:focus-visible {
    outline: none;
    color: var(--bad-pale);
    border-color: rgba(239, 68, 68, 0.48);
  }

  .pop-note {
    margin: 0;
    font-size: 12.5px;
    line-height: 1.58;
    color: var(--sc-azure-77);
  }

  .pop-note strong {
    color: var(--warn-hi);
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
    background: rgba(4, 8, 14, 0.78);
    cursor: pointer;
    transition: border-color 0.2s ease, background 0.2s ease;
  }

  .vis-opt:hover:not(:disabled),
  .vis-opt:focus-visible:not(:disabled) {
    outline: none;
    border-color: rgba(103, 232, 249, 0.38);
  }

  .vis-opt.on {
    border-color: var(--harmos);
    background: rgba(0, 229, 255, 0.1);
  }

  .vis-opt:disabled {
    cursor: default;
  }

  .vis-opt-label {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    font-family: var(--font-mono);
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 0.18em;
    color: var(--ink-hi);
  }

  .vis-opt-label::before {
    content: "";
    width: 6px;
    height: 6px;
    border-radius: 50%;
    border: 1.5px solid rgba(122, 160, 210, 0.45);
    background: transparent;
  }

  .vis-opt.on .vis-opt-label {
    color: var(--acc-soft);
  }

  .vis-opt.on .vis-opt-label::before {
    border-color: var(--harmos);
    background: var(--harmos);
    box-shadow: 0 0 8px var(--harmos);
  }

  .vis-opt-note {
    font-size: 11.5px;
    line-height: 1.45;
    color: var(--sc-slate-65);
    padding-left: 13px;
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
    color: var(--acc-soft);
    background: rgba(2, 4, 8, 0.88);
    border: 1px solid rgba(122, 160, 210, 0.22);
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
    color: var(--bg-abyss);
    background: linear-gradient(90deg, var(--acc-soft), var(--harmos));
    border: none;
    border-radius: 10px;
    padding: 11px 15px;
    cursor: pointer;
    transition: transform 0.2s ease, box-shadow 0.2s ease;
  }

  .pop-act:hover:not(:disabled),
  .pop-act:focus-visible:not(:disabled) {
    outline: none;
    transform: translateY(-1px);
    box-shadow: 0 6px 20px rgba(0, 229, 255, 0.35);
  }

  .pop-act:disabled {
    opacity: 0.4;
    cursor: default;
  }

  .pop-act.ghost {
    color: var(--sc-slate-67);
    background: rgba(6, 11, 18, 0.8);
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
    color: var(--ink-white);
    background: rgba(2, 4, 8, 0.88);
    border: 1px solid rgba(122, 160, 210, 0.22);
    border-radius: 12px;
    padding: 12px 14px;
    outline: none;
    transition: border-color 0.2s, box-shadow 0.2s;
  }

  .appeal-input:focus {
    border-color: rgba(245, 158, 11, 0.62);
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
    color: var(--bg-abyss);
    background: linear-gradient(90deg, var(--warn-soft), var(--aegis));
  }

  .appeal-submit:hover:not(:disabled),
  .appeal-submit:focus-visible:not(:disabled) {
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

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  .eg-empty { margin: 8px 0; padding: 10px 12px; border-radius: 8px;
    border: 1px dashed var(--line); font-size: 9px; line-height: 1.55;
    color: var(--ink-faint); text-align: center; }
</style>
