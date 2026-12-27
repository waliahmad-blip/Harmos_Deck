<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // RepairBlock - the corrected-answer block (Ask screen 4/6)
  // ─────────────────────────────────────────────────────────────────────
  // When a verdict lands CHECK or DO_NOT_USE and the repair engine has
  // something honest to say, this block carries it: what was wrong,
  // the narrowed corrected answer, the next step, and - in high-risk
  // domains - the professional line, always.
  //
  // THE DOCTRINE, VISIBLE
  //   · The repair NEVER replaces the verdict. It sits under it,
  //     labeled as a repair, with its path (model / template) shown.
  //   · The issue line names the failed claim in quotes.
  //   · The repair hash is visible - the repair is sealed too.
  //   · Accepting a repair is feedback, not a verdict upgrade.
  //
  // NEW MOTIF (deck-clean): THE CORRECTION LOOM - the block's top
  // edge is a loom: 25 vertical warp threads waiting in violet half
  // -light. Opening the block sends ONE shuttle across, laying the
  // weft thread in the triad spectrum (harmos→witness→aegis); each
  // warp thread sways as the shuttle passes it. Inside, the wrong
  // line's jagged thread UNRAVELS - pulled out of the weave until
  // only its ghost remains - while the corrected answer weaves in
  // row by row, each paragraph revealed behind a shuttle's bright
  // leading edge. No stitchwork, no ink-settle: this block owns the
  // loom.
  //
  // COLLAPSE DOCTRINE
  //   Collapsed: issue line + idle loom + expand affordance.
  //   Expanded: corrected answer, next step, escalation, hash, accept.
  //   The collapsed state exists so a DO_NOT_USE card stays SHORT -
  //   the verdict is the headline, the repair is the appendix.
  //
  // THE SIX REPAIR LAWS (mirrored from the backend's _REPAIR_SYSTEM -
  // the UI assumes them and the parser enforces them)
  //   1. remove or qualify every failed claim
  //   2. add NO new claims
  //   3. plain language, no jargon
  //   4. under 180 words
  //   5. high-risk domains keep the professional line
  //   6. no scaffolding leaks ("as an AI", "the verification")
  //
  // THE TWO PATHS
  //   model    - a constrained rewrite, validated before paint
  //   template - fixed honest guidance; cannot invent a fact because
  //              it contains none
  // The path chip is always visible: the two are not equally strong
  // and the user is entitled to know which one they are reading.
  //
  // PARTS MAP (top to bottom)
  //   loom        - warp threads, shuttle pass, spectrum weft on open
  //   header      - title + path chip + chevron (the toggle)
  //   issue line  - what failed, in quotes, always visible
  //   tear        - the wrong line's thread; unravels when opened
  //   body        - corrected answer / next step / escalation
  //   actions     - accept, reject, hash copy
  //   provenance  - path + hash + seal note
  //   explainer   - "why didn't the verdict change?"
  //   refusal     - when the engine declined, and why
  // ═════════════════════════════════════════════════════════════════════

  import { ASK_EVENTS, track } from "../../lib/ask.api";
  import type { AskRepairCard } from "../../lib/ask.api";
  import { cardActions, giveFeedback, shortHash }
    from "../../lib/ask.svelte";

  const EMPTY_REPAIR: AskRepairCard = {
    offered: false,
    path: "",
    issue_line: "",
    corrected_answer: "",
    next_step: "",
    escalation_note: "",
    refusal_reason: "",
    repair_hash: "",
  };

  interface Props {
    repair?: AskRepairCard;
    queryId?: string;
    expanded?: boolean;
    onToggle?: () => void;
  }

  let {
    repair = EMPTY_REPAIR,
    queryId = "",
    expanded = false,
    onToggle = () => {},
  }: Props = $props();

  // ── derived ───────────────────────────────────────────────────────
  const offered = $derived(repair.offered);
  const pathLabel = $derived(
    repair.path === "model" ? "REWRITTEN BY MODEL"
    : repair.path === "template" ? "GUIDANCE TEMPLATE"
    : "REPAIR",
  );
  const hasCorrection = $derived(
    offered && repair.corrected_answer.length > 0,
  );
  const accepted = $derived(
    cardActions.feedbackGiven[queryId] === "repair_accepted",
  );
  const rejected = $derived(
    cardActions.feedbackGiven[queryId] === "repair_rejected",
  );

  // Corrected answer paragraphs - each one is a weft row, revealed
  // left to right behind a shuttle's leading edge (see .repair-ink).
  // Staggered by --settle-i so the correction weaves, not pops.
  const repairParagraphs = $derived(
    repair.corrected_answer
      .split(/\n{2,}/)
      .map((p) => p.trim())
      .filter(Boolean),
  );

  // ── actions ───────────────────────────────────────────────────────
  async function accept(): Promise<void> {
    await giveFeedback("repair_accepted");
  }

  async function reject(): Promise<void> {
    await giveFeedback("repair_rejected");
  }

  let hashCopied = $state(false);

  async function copyHash(): Promise<void> {
    if (!repair.repair_hash) return;
    try {
      await navigator.clipboard.writeText(repair.repair_hash);
      hashCopied = true;
      setTimeout(() => (hashCopied = false), 2000);
    } catch { /* clipboard unavailable */ }
  }

  function handleToggle(): void {
    onToggle();
    if (!expanded) {
      track(ASK_EVENTS.REPAIR_VIEWED, { query_id: queryId });
    }
  }

  // ── the honesty explainer - why the verdict didn't change ─────────
  // The single most-misread thing about a repair: users assume a
  // correction upgrades the verdict. It does not. This block says so
  // in one breath, on demand, never by default.
  let explainerOpen = $state(false);

  function toggleExplainer(): void {
    explainerOpen = !explainerOpen;
  }

  // ── the path explainer - model vs template, in one line each ──────
  const pathExplain = $derived(
    repair.path === "model"
      ? "A model rewrote the answer under six constraints: remove or " +
        "qualify failed claims, add no new claims, plain language, " +
        "under 180 words, the professional line stays, and no " +
        "scaffolding leaks. The draft was validated before it painted."
      : repair.path === "template"
        ? "No model was involved. This guidance is a fixed honest " +
          "template: it names the failed claim, points at the sources, " +
          "and stops. It cannot invent a fact because it contains none."
        : "",
  );
</script>

<section
  class="repair glass-2"
  class:expanded
  class:offered
  aria-label="Repair"
 title="Flagged issue with a recommended update or re-check." data-plain-subtitle="1">
  <!-- ── the correction loom - warp, shuttle, weft ────────────────── -->
  <div class="loom" aria-hidden="true">
    <svg class="loom-svg" viewBox="0 0 600 26"
         preserveAspectRatio="none" role="presentation">
      <defs>
        <linearGradient id="loom-spectrum" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stop-color="var(--harmos)" />
          <stop offset="0.48" stop-color="var(--steel-violet)" />
          <stop offset="1" stop-color="var(--aegis)" />
        </linearGradient>
      </defs>
      <!-- the warp - 25 threads standing in violet half-light -->
      {#each Array(25) as _, i}
        <line
          class="warp-thread"
          x1={12 + i * 24} y1="3"
          x2={12 + i * 24} y2="23"
          style="--w: {i}"
        />
      {/each}
      <!-- the weft - woven across only while the repair is open -->
      <line
        class="weft-thread"
        class:woven={expanded}
        x1="4" y1="13" x2="596" y2="13"
        stroke="url(#loom-spectrum)"
        stroke-width="2"
        stroke-linecap="round"
        pathLength="100"
      />
      <!-- the shuttle - one pass per opening, leading the weft -->
      {#if expanded}
        <g class="shuttle">
          <path d="M0 13 L8 9.5 L16 13 L8 16.5 Z" fill="var(--steel-violet)" />
        </g>
      {/if}
    </svg>
  </div>

  <!-- ── the header row - always visible ───────────────────────────── -->
  <button class="repair-head" onclick={handleToggle}
          aria-expanded={expanded}>
    <span class="repair-mark" aria-hidden="true">✚</span>
    <span class="repair-title">
      {#if offered}
        SOMETHING WAS WRONG - HERE IS THE REPAIR
      {:else}
        REPAIR NOT AVAILABLE
      {/if}
    </span>
    <span class="path-chip" title="How this repair was produced">
      {pathLabel}
    </span>
    <span class="repair-chevron" class:turned={expanded}
          aria-hidden="true">▾</span>
  </button>

  <!-- ── the issue line - what was wrong, in quotes ────────────────── -->
  {#if repair.issue_line}
    <p class="issue-line">
      {repair.issue_line}
    </p>
    <!-- the wrong line's thread - a jagged amber thread under the
         issue line. While the block is closed it lies intact; when
         the loom opens, the thread is PULLED OUT of the weave -
         it unravels rightward until only its ghost remains. -->
    <svg class="tear" viewBox="0 0 600 8" preserveAspectRatio="none"
         aria-hidden="true">
      <polyline
        class="tear-line"
        class:unraveled={expanded}
        points="0,4 30,2 62,6 95,3 128,5 160,1 195,6 228,3 262,5
                296,2 330,6 364,3 398,5 432,2 466,6 500,3 534,5
                568,2 600,4"
        fill="none"
        stroke="var(--amber)"
        stroke-width="1.2"
        stroke-linejoin="round"
        pathLength="100"
      />
    </svg>
  {/if}

  <!-- ── the expanded body ─────────────────────────────────────────── -->
  {#if expanded}
    <div class="repair-body">
      {#if offered}
        {#if hasCorrection}
          <div class="corrected" aria-label="Corrected answer"
           aria-live="polite">
            {#each repairParagraphs as para, i}
              <p class="repair-ink" style="--settle-i: {i}">{para}</p>
            {/each}
          </div>
        {/if}

        {#if repair.next_step}
          <div class="next-step">
            <span class="step-label">NEXT STEP</span>
            <p class="step-text">{repair.next_step}</p>
          </div>
        {/if}

        {#if repair.escalation_note}
          <div class="repair-escalation" role="note">
            <span class="esc-glyph" aria-hidden="true">⚕</span>
            <p>{repair.escalation_note}</p>
          </div>
        {/if}

        <!-- the accept / reject rail - feedback, not a verdict vote -->
        <div class="repair-actions">
          <span class="actions-prompt">Did the repair help?</span>
          <button
            class="repair-act accept"
            class:picked={accepted}
            onclick={() => void accept()}
            disabled={accepted || rejected ||
                      cardActions.busy === "feedback"}
          >
            {accepted ? "ACCEPTED ✓" : "YES - USE THE REPAIR"}
          </button>
          <button
            class="repair-act reject"
            class:picked={rejected}
            onclick={() => void reject()}
            disabled={accepted || rejected ||
                      cardActions.busy === "feedback"}
          >
            {rejected ? "NOTED" : "NO"}
          </button>
          {#if repair.repair_hash}
            <button class="hash-chip" onclick={() => void copyHash()}
                    title={repair.repair_hash}>
              ⌗ {shortHash(repair.repair_hash)}
              {hashCopied ? "· COPIED" : ""}
            </button>
          {/if}
        </div>

        <!-- the provenance row - the repair is sealed too ─────────── -->
        <div class="provenance">
          <span class="prov-item">
            PATH <strong>{pathLabel}</strong>
          </span>
          {#if repair.repair_hash}
            <span class="prov-item">
              HASH
              <code class="prov-hash" title={repair.repair_hash}>
                {shortHash(repair.repair_hash, 10, 6)}
              </code>
            </span>
          {/if}
          <span class="prov-item prov-note">
            Sealed with the verdict - expires with it, never outlives
            it. A cached verdict serves this repair with its hash
            intact; a tampered repair fails the hash and is refused
            before it ever paints.
          </span>
        </div>

        <!-- the honesty explainer - one breath, on demand ─────────── -->
        <button class="explainer-toggle" onclick={toggleExplainer}
                aria-expanded={explainerOpen}>
          {explainerOpen
            ? "HIDE - WHY THE VERDICT DIDN'T CHANGE"
            : "WHY DIDN'T THE VERDICT CHANGE?"}
        </button>
        {#if explainerOpen}
          <div class="explainer">
            <p>
              The verdict judges the ORIGINAL answer against the
              evidence. The repair is a courtesy copy - narrowed,
              qualified, safer to read - but the sources didn't move,
              so the verdict doesn't either. If the evidence changes,
              the verification monitor sweeps and the verdict moves with it.
              That is the difference between a correction and a
              costume.
            </p>
            {#if pathExplain}
              <p class="path-explain">{pathExplain}</p>
            {/if}
          </div>
        {/if}
      {:else}
        <!-- the honest refusal - repair was gated OFF, and we say why -->
        <div class="refusal">
          <p class="refusal-line">
            {repair.refusal_reason ||
              "The repair engine declined to rewrite this answer."}
          </p>
          <p class="refusal-note">
            A repair that cannot narrow the answer honestly is worse
            than no repair. The verdict above stands on its own.
          </p>
        </div>
      {/if}
    </div>
  {/if}
</section>

<style>
  /* ── the block shell ─────────────────────────────────────────────── */
  /* The repair block is the card's appendix, tinted toward witness -
     the Intelligence owns rewrites in the triad's mythology, and the
     purple edge marks this as a REASONING artifact, not a proof one
     (proof stays cyan on the seal footer; caution stays amber on the
     issue line). One block, three inks, each doing its own job. */
  .repair {
    position: relative;
    border: 1px solid rgba(168, 85, 247, 0.28);
    border-radius: 14px;
    background: linear-gradient(
      165deg,
      rgba(24, 18, 38, 0.55),
      rgba(10, 9, 18, 0.75)
    );
    padding: 4px 16px 14px;
    display: flex;
    flex-direction: column;
    gap: 10px;
    transition: border-color 0.3s ease, box-shadow 0.3s ease;
  }

  .repair.expanded {
    border-color: rgba(168, 85, 247, 0.45);
    box-shadow:
      var(--glass-inner-light),
      0 0 22px rgba(168, 85, 247, 0.10);
  }

  /* ── the correction loom ─────────────────────────────────────────── */
  /* Geometry: the SVG is a 600×26 viewBox stretched to the block's
     full width (preserveAspectRatio="none") - the warp spacing is
     exact on desktop and softens slightly on mobile, which reads as
     hand-woven rather than machined. The loom is decorative-semantic,
     not a measurement (the dial owns measurement; the loom owns the
     metaphor). */
  .loom {
    height: 26px;
    margin: 0 -16px;
    padding: 0 4px;
  }

  .loom-svg {
    width: 100%;
    height: 26px;
    display: block;
  }

  /* the warp - violet half-light while waiting, brightening as the
     shuttle works; each thread sways once, the moment the shuttle
     passes it (delay = thread index × 44ms ≈ the pass duration) */
  .warp-thread {
    stroke: rgba(168, 85, 247, 0.2);
    stroke-width: 0.8;
    transition: stroke 0.5s ease;
  }

  .repair.expanded .warp-thread {
    stroke: rgba(168, 85, 247, 0.42);
    animation: warp-sway 0.5s ease calc(var(--w) * 44ms);
  }

  @keyframes warp-sway {
    0%, 100% { transform: translateX(0); }
    40% { transform: translateX(1.4px); }
    70% { transform: translateX(-1px); }
  }

  /* the weft - drawn across by dashoffset as the shuttle passes.
     Collapsed, the weft is unwoven: offset 100, invisible. */
  .weft-thread {
    stroke-dasharray: 100;
    stroke-dashoffset: 100;
    opacity: 0.55;
    transition: stroke-dashoffset 1.15s cubic-bezier(0.3, 0.7, 0.3, 1),
                opacity 0.5s ease;
  }

  .weft-thread.woven {
    stroke-dashoffset: 0;
    opacity: 1;
    filter: drop-shadow(0 0 4px rgba(168, 85, 247, 0.5));
  }

  /* the shuttle - one pass per opening, 1.15s, exactly the weft's
     draw time: the weft is never ahead of its shuttle. */
  .shuttle {
    animation: shuttle-pass 1.15s cubic-bezier(0.3, 0.7, 0.3, 1) both;
    filter: drop-shadow(0 0 6px var(--steel-violet));
  }

  @keyframes shuttle-pass {
    0% { transform: translateX(-14px); opacity: 0; }
    8% { opacity: 1; }
    92% { opacity: 1; }
    100% { transform: translateX(590px); opacity: 0; }
  }

  /* ── the header row ──────────────────────────────────────────────── */
  /* The whole row is the toggle - one large tap target, header text
     left, path chip center-right, chevron at the edge. aria-expanded
     rides the button so the state is announced without a live
     region of its own. */
  .repair-head {
    display: flex;
    align-items: center;
    gap: 10px;
    width: 100%;
    padding: 8px 0 2px;
    background: none;
    border: none;
    cursor: pointer;
    text-align: left;
    min-height: 38px;   /* tap-target floor on touch screens */
  }

  .repair-mark {
    flex: none;
    width: 22px;
    height: 22px;
    display: grid;
    place-items: center;
    border-radius: 7px;
    border: 1px solid rgba(168, 85, 247, 0.5);
    color: var(--steel-violet);
    font-size: 12px;
    text-shadow: 0 0 8px rgba(168, 85, 247, 0.6);
  }

  .repair-title {
    flex: 1;
    font-family: var(--font-mono);
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.18em;
    color: var(--ink);
  }

  .path-chip {
    flex: none;
    font-family: var(--font-mono);
    font-size: 8px;
    font-weight: 700;
    letter-spacing: 0.12em;
    color: var(--ink-dim);
    border: 1px dashed var(--line-strong);
    border-radius: 6px;
    padding: 3px 7px;
    cursor: help;
  }

  .repair-chevron {
    flex: none;
    color: var(--ink-faint);
    font-size: 12px;
    transition: transform 0.3s ease;
  }

  .repair-chevron.turned {
    transform: rotate(180deg);
    color: var(--steel-violet);
  }

  /* ── the issue line ──────────────────────────────────────────────── */
  /* Amber, left-railed, quoted: the issue line is the moment the card
     says "here is exactly where the answer failed". It is always
     visible - collapsed or expanded - because a repair that hides
     its reason is a press release, not a repair. */
  .issue-line {
    margin: 0;
    font-size: 13px;
    line-height: 1.6;
    color: var(--amber);
    padding: 8px 12px;
    border-left: 3px solid var(--amber);
    background: var(--amber-dim);
    border-radius: 0 8px 8px 0;
  }

  /* ── the expanded body ───────────────────────────────────────────── */
  /* The body opens as one piece (body-open) and its paragraphs settle
     individually (weave-in + row-shuttle). Two nested time scales, one
     reading rhythm: the container arrives, then the words land. */
  .repair-body {
    display: flex;
    flex-direction: column;
    gap: 14px;
    animation: body-open 0.4s ease both;
  }

  @keyframes body-open {
    from { opacity: 0; transform: translateY(-6px); }
    to { opacity: 1; transform: translateY(0); }
  }

  .corrected {
    display: flex;
    flex-direction: column;
    gap: 10px;
    padding: 4px 2px;
  }

  /* The correction weaves in: each paragraph is a weft row, revealed
     left → right by a clip sweep - never a blur, never a pop. A
     repair is WOVEN: the user watches the corrected words get laid
     down, row by row, behind the shuttle's leading edge. */
  .repair-ink {
    position: relative;
    margin: 0;
    font-size: 14.5px;
    line-height: 1.7;
    color: var(--ink);
    clip-path: inset(-2px 100% -2px 0);
    animation: weave-in 0.7s cubic-bezier(0.3, 0.75, 0.3, 1) forwards;
    animation-delay: calc(var(--settle-i, 0) * 160ms + 300ms);
  }

  @keyframes weave-in {
    to { clip-path: inset(-2px 0 -2px 0); }
  }

  /* the row shuttle - the bright leading edge of each woven row */
  .repair-ink::before {
    content: "";
    position: absolute;
    top: 1px;
    bottom: 1px;
    left: 0;
    width: 3px;
    border-radius: 2px;
    background: var(--steel-violet);
    box-shadow: 0 0 8px var(--steel-violet);
    opacity: 0;
    pointer-events: none;
    animation: row-shuttle 0.7s cubic-bezier(0.3, 0.75, 0.3, 1) forwards;
    animation-delay: calc(var(--settle-i, 0) * 160ms + 300ms);
  }

  @keyframes row-shuttle {
    0% { left: 0; opacity: 0.95; }
    88% { opacity: 0.95; }
    100% { left: calc(100% - 3px); opacity: 0; }
  }

  /* ── the next step ───────────────────────────────────────────────── */
  /* Proof-cyan, because the next step is a VERIFIABLE action - check
     the primary source, ask the professional, run the search again
     tomorrow. It is the one place the repair points forward, and the
     ink says so. */
  .next-step {
    display: flex;
    flex-direction: column;
    gap: 6px;
    padding: 10px 14px;
    border: 1px solid rgba(74, 239, 247, 0.25);
    border-radius: 10px;
    background: var(--proof-dim);
  }

  .step-label {
    font-family: var(--font-mono);
    font-size: 8.5px;
    font-weight: 700;
    letter-spacing: 0.24em;
    color: var(--proof);
  }

  .step-text {
    margin: 0;
    font-size: 13.5px;
    line-height: 1.6;
    color: var(--ink);
  }

  /* ── the escalation note - always loud in high-risk domains ──────── */
  .repair-escalation {
    display: flex;
    gap: 10px;
    align-items: flex-start;
    padding: 11px 14px;
    border: 1px solid rgba(255, 176, 0, 0.4);
    border-radius: 10px;
    background: var(--amber-dim);
  }

  .esc-glyph {
    flex: none;
    color: var(--amber);
    font-size: 15px;
    text-shadow: 0 0 10px var(--amber-glow);
    animation: esc-breathe 2.6s ease-in-out infinite;
  }

  @keyframes esc-breathe {
    0%, 100% { opacity: 0.7; }
    50% { opacity: 1; }
  }

  .repair-escalation p {
    margin: 0;
    font-size: 13px;
    line-height: 1.6;
    color: var(--ink);
  }

  /* ── the accept / reject rail ────────────────────────────────────── */
  /* Accepting a repair writes a `repair_accepted` feedback event -
     it feeds the repair-quality metric (Phase 28 dashboard) and the
     calibration sweep, nothing else. It does not annotate the card,
     it does not lift the verdict, and the receipt does not change.
     The disabled-after-pick rule makes the choice one-way per card,
     which keeps the metric clean: one user, one card, one answer. */
  .repair-actions {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
    padding-top: 4px;
    border-top: 1px dashed var(--line-plain);
  }

  .actions-prompt {
    font-size: 12px;
    color: var(--ink-dim);
    margin-right: auto;
  }

  .repair-act {
    font-family: var(--font-mono);
    font-size: 9.5px;
    font-weight: 700;
    letter-spacing: 0.12em;
    padding: 8px 12px;
    border-radius: 8px;
    cursor: pointer;
    transition: all 0.22s ease;
    background: transparent;
  }

  .repair-act.accept {
    color: var(--intel);
    border: 1px solid rgba(61, 240, 138, 0.4);
  }

  .repair-act.accept:hover:not(:disabled) {
    box-shadow: 0 0 14px var(--intel-glow);
  }

  .repair-act.accept.picked {
    background: var(--intel-dim);
  }

  .repair-act.reject {
    color: var(--ink-dim);
    border: 1px solid var(--line);
  }

  .repair-act.reject.picked {
    color: var(--amber);
    border-color: rgba(255, 176, 0, 0.4);
    background: var(--amber-dim);
  }

  .repair-act:disabled {
    opacity: 0.55;
    cursor: default;
  }

  .hash-chip {
    font-family: var(--font-mono);
    font-size: 9.5px;
    color: var(--proof);
    background: var(--proof-dim);
    border: 1px solid rgba(74, 239, 247, 0.3);
    border-radius: 7px;
    padding: 6px 10px;
    cursor: pointer;
    transition: all 0.2s ease;
  }

  .hash-chip:hover {
    box-shadow: 0 0 12px var(--proof-glow);
  }

  /* ── the refusal-state shell - cooler, quieter ───────────────────── */
  .repair:not(.offered) {
    border-color: var(--line);
    background: linear-gradient(
      165deg,
      rgba(18, 22, 32, 0.5),
      rgba(8, 10, 16, 0.7)
    );
  }

  .repair:not(.offered) .repair-mark {
    border-color: var(--line-strong);
    color: var(--ink-faint);
    text-shadow: none;
  }

  /* ── the wrong line's thread under the issue line ────────────────── */
  .tear {
    width: 100%;
    height: 8px;
    display: block;
    margin-top: -6px;
  }

  /* pathLength=100 normalizes the jagged polyline to 100 units, so
     dasharray 100 = fully threaded. Open the block and the thread is
     pulled OUT: offset sweeps to -100 (the thread exits rightward)
     and only its ghost stays - the wrong line has been unraveled. */
  .tear-line {
    stroke-dasharray: 100;
    stroke-dashoffset: 0;
    opacity: 0.5;
    transition: stroke-dashoffset 1s cubic-bezier(0.5, 0, 0.7, 0.4) 0.15s,
                opacity 0.6s ease 0.85s;
  }

  .tear-line.unraveled {
    stroke-dashoffset: -100;
    opacity: 0.08;
  }

  /* ── the provenance row ──────────────────────────────────────────── */
  .provenance {
    display: flex;
    align-items: center;
    gap: 14px;
    flex-wrap: wrap;
    padding: 10px 12px;
    border: 1px dashed var(--line-plain);
    border-radius: 9px;
    font-family: var(--font-mono);
    font-size: 8.5px;
    letter-spacing: 0.1em;
    color: var(--ink-faint);
  }

  .prov-item strong {
    color: var(--ink-dim);
    font-weight: 700;
  }

  .prov-hash {
    color: var(--proof);
    background: var(--proof-dim);
    padding: 2px 6px;
    border-radius: 5px;
    font-size: 9px;
    cursor: help;
  }

  .prov-note {
    flex-basis: 100%;
    letter-spacing: 0.04em;
    font-size: 8px;
  }

  /* ── the honesty explainer ───────────────────────────────────────── */
  /* Closed by default, one tap to open, one breath to read. It exists
     because "the fix didn't fix the score" is the repair's most
     misread surface - the toggle's label asks the question the user
     is already asking, verbatim. */
  .explainer-toggle {
    align-self: flex-start;
    font-family: var(--font-mono);
    font-size: 8.5px;
    font-weight: 700;
    letter-spacing: 0.14em;
    color: var(--ink-dim);
    background: none;
    border: none;
    padding: 4px 0;
    cursor: pointer;
    border-bottom: 1px dashed var(--line-strong);
    transition: color 0.2s ease;
  }

  .explainer-toggle:hover {
    color: var(--proof);
  }

  .explainer {
    padding: 12px 14px;
    border: 1px solid var(--line);
    border-radius: 10px;
    background: rgba(13, 21, 32, 0.5);
    animation: body-open 0.3s ease both;
  }

  .explainer p {
    margin: 0;
    font-size: 12.5px;
    line-height: 1.7;
    color: var(--ink-dim);
  }

  .explainer p + p {
    margin-top: 10px;
  }

  .path-explain {
    padding-top: 10px;
    border-top: 1px dashed var(--line-plain);
    font-style: italic;
  }

  /* ── the refusal ─────────────────────────────────────────────────── */
  /* A refused repair is a first-class outcome, not an error: the gate
     (should_repair) said this verdict doesn't get a rewrite - a USE
     needs none, an UNKNOWN cannot have one (there is nothing to
     narrow), and a CHECK without failed claims defers to a deeper
     check. The refusal text comes from the backend verbatim. */
  .refusal {
    display: flex;
    flex-direction: column;
    gap: 8px;
    padding: 4px 2px;
  }

  .refusal-line {
    margin: 0;
    font-size: 13.5px;
    line-height: 1.6;
    color: var(--ink);
  }

  .refusal-note {
    margin: 0;
    font-size: 12.5px;
    line-height: 1.6;
    color: var(--ink-dim);
  }

  /* ── focus visibility ────────────────────────────────────────────── */
  .repair-head:focus-visible,
  .repair-act:focus-visible,
  .hash-chip:focus-visible,
  .explainer-toggle:focus-visible {
    outline: 2px solid var(--steel-violet);
    outline-offset: 2px;
    border-radius: 8px;
  }

  /* ── mobile ──────────────────────────────────────────────────────── */
  /* The block goes full-width, the path chip hides (it rides the
     header's title attribute instead), and the action rail stacks
     vertically - thumbs are the constraint, and 44px tap targets are
     the floor. The loom stays: it is the block's signature and it
     costs nothing on a small screen. */
  @media (max-width: 640px) {
    .repair {
      padding: 4px 12px 12px;
      border-radius: 12px;
    }

    .loom {
      margin: 0 -12px;
    }

    .repair-title {
      font-size: 8.5px;
      letter-spacing: 0.1em;
    }

    .path-chip {
      display: none;   /* the path rides the title tooltip on mobile */
    }

    .repair-ink {
      font-size: 14px;
    }

    .repair-actions {
      flex-direction: column;
      align-items: stretch;
    }

    .actions-prompt {
      margin-right: 0;
    }

    .repair-act {
      text-align: center;
    }
  }

  /* ── reduced motion: the weft rests woven, the words are present ─── */
  @media (prefers-reduced-motion: reduce) {
    .weft-thread,
    .weft-thread.woven {
      transition: none;
      stroke-dashoffset: 0;
      opacity: 1;
    }

    .warp-thread,
    .repair.expanded .warp-thread {
      animation: none;
    }

    .shuttle {
      display: none;
    }

    .tear-line,
    .tear-line.unraveled {
      transition: none;
      stroke-dashoffset: 0;
      opacity: 0.5;
    }

    .esc-glyph {
      animation: none;
    }

    .repair-body,
    .repair-ink,
    .explainer {
      animation: none;
      opacity: 1;
      filter: none;
      transform: none;
      clip-path: none;
    }

    .repair-ink::before {
      display: none;
    }
  }

  /* ── narrowest phones: the actions stack, the loom stays ────────── */
  @media (max-width: 380px) {
    .repair-head {
      gap: 8px;
    }

    .repair-mark {
      width: 20px;
      height: 20px;
      font-size: 11px;
    }

    .provenance {
      gap: 8px;
    }

    .repair-actions {
      gap: 8px;
    }

    .hash-chip {
      align-self: flex-start;
    }
  }

  /* ── forced colors: the loom and thread flatten to plain lines ───── */
  @media (forced-colors: active) {
    .loom-svg,
    .tear {
      display: none;
    }

    .repair {
      border: 1px solid CanvasText;
    }

    .issue-line,
    .repair-escalation,
    .next-step {
      border: 1px solid CanvasText;
      background: none;
    }

    .repair-act,
    .hash-chip {
      box-shadow: none;
      text-shadow: none;
    }
  }

  /* ── wide desktop: the body breathes ─────────────────────────────── */
  @media (min-width: 1100px) {
    .repair {
      padding: 4px 22px 18px;
    }

    .loom {
      margin: 0 -22px;
    }

    .repair-ink {
      font-size: 15px;
    }

    .provenance {
      gap: 20px;
    }
  }

  /* ── print: expanded, plain, complete ────────────────────────────── */
  @media print {
    .repair {
      border: 1px solid #888;
      background: none;
    }

    .repair-body {
      display: flex !important;
    }

    .repair-chevron,
    .repair-actions {
      display: none;
    }

    .loom-svg {
      display: none;
    }

    .repair-ink {
      clip-path: none;
      animation: none;
    }

    .repair-ink::before {
      display: none;
    }
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  code { font-variant-numeric: tabular-nums; }
</style>
