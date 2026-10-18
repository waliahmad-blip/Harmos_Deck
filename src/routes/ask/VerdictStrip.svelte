<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // VerdictStrip — the verdict rail (Ask screen 2/6 · routes/ask/)
  // ─────────────────────────────────────────────────────────────────────
  // The four verdicts as a single calibrated rail: USE · CHECK ·
  // DO_NOT_USE · UNKNOWN. The active verdict's bead travels to its
  // station; the rail's tick marks read like an instrument, because a
  // verdict IS an instrument reading — never a decoration.
  //
  // DESIGN FAMILY: obsidian-sapphire canvas, glass-2 panel, Space
  // Grotesk / JetBrains Mono, semantic tokens only (var(--intel),
  // var(--amber), var(--alert), var(--proof)).
  //
  // NEW MOTIF (not used anywhere in the deck): CALIBRATION TICKS —
  // the rail is engraved with fine measurement ticks like a precision
  // instrument, and the verdict bead settles with a two-beat "land"
  // (approach, overshoot 2%, settle). No orbitals, no radar sweeps,
  // no rain — this rail owns its own physics.
  //
  // STATE × TOKEN × GLYPH — the rail's whole vocabulary:
  //   use         · var(--intel)  · ●  · "Looks good. You can use this."
  //   check       · var(--amber)  · ◐  · "Verify the details yourself."
  //   do_not_use  · var(--alert)  · ○  · "This one failed its checks."
  //   unknown     · var(--proof)  · ◌  · "We don't know — and say so."
  //
  // PROPS
  //   card     — the AskCard whose verdict is rendered (null = idle)
  //   phase    — the pipeline phase; drives the scan bead while awaiting
  //   compact  — rail + chip only (history rows, share previews)
  //
  // SUB-PARTS (top to bottom)
  //   rail        — bed, 41 calibration ticks, 4 station wells, bead
  //   readout     — state chip + plain-language line + flags
  //   reasons     — two human reasons, expandable to the full list
  //   explanation — the verdict's own paragraph
  //   ladder      — trust / evidence / freshness mini-gauges
  //   overturned  — the appeal-reversal banner (rendered only when set)
  // ═════════════════════════════════════════════════════════════════════

  import type { AskCard } from "../../lib/ask.api";
  import {
    PHASE_FACES, VERDICT_FACES,
  } from "../../lib/ask.svelte";
  import type { PipelinePhase } from "../../lib/ask.svelte";

  interface Props {
    card: AskCard | null;
    phase: PipelinePhase;
    onOpenLegend?: () => void;
    /** Compact mode: rail + chip only — for history rows, share
     *  previews, and the WhatsApp context card. No reasons, no
     *  ladder, no legend button. */
    compact?: boolean;
  }

  let { card, phase, onOpenLegend, compact = false }: Props = $props();

  // ── reasons expansion — the rail shows two; the rest are a tap ───
  let reasonsExpanded = $state(false);

  // ── station hover preview — touch a station, read its meaning ────
  // Hovering (or focusing) a station swaps the readout's plain line
  // for THAT station's meaning, so the rail is self-teaching. Leaving
  // restores the active verdict's line. This is the legend, inline.
  let hoveredState = $state<string | null>(null);

  const previewFace = $derived(
    hoveredState ? VERDICT_FACES[hoveredState] : null,
  );

  function hoverStation(state: string | null): void {
    hoveredState = state;
  }

  // ── the four stations, in rail order ─────────────────────────────
  const STATIONS = ["use", "check", "do_not_use", "unknown"] as const;

  const activeState = $derived(card?.verdict.state ?? null);
  const activeIndex = $derived(
    activeState ? STATIONS.indexOf(
      activeState as (typeof STATIONS)[number]) : -1,
  );
  const scanning = $derived(
    phase === "awaiting" || phase === "validating" ||
    phase === "rendering",
  );
  const face = $derived(
    activeState ? VERDICT_FACES[activeState] : null,
  );
  const phaseFace = $derived(PHASE_FACES[phase] ?? PHASE_FACES.idle);

  // Bead position as a percentage across the rail. Idle parks at -1
  // (off-rail, hidden); each station centers at (i + 0.5) / 4.
  const beadLeft = $derived(
    activeIndex < 0 ? -12 : ((activeIndex + 0.5) / STATIONS.length) * 100,
  );

  // The verdict reasons, capped at two lines on the rail — the full
  // list lives on the AnswerCard.
  const railReasons = $derived(
    reasonsExpanded
      ? (card?.verdict.reasons ?? [])
      : (card?.verdict.reasons ?? []).slice(0, 2),
  );
  const hiddenReasonCount = $derived(
    Math.max(0, (card?.verdict.reasons ?? []).length - 2),
  );

  const escalated = $derived(Boolean(card?.verdict.escalation_note));
  const abstained = $derived(Boolean(card?.verdict.abstained));

  /** Token var reference for a state: var(--intel) etc. */
  function tokenVar(token: string): string {
    return `var(--${token}, var(--proof))`;
  }

  // ── the grade ladder helpers ─────────────────────────────────────
  // Freshness is a state, not a grade — map it onto the ladder's
  // vocabulary so all three gauges speak the same language.
  function freshnessGrade(freshness: string): string {
    switch (freshness) {
      case "current": return "high";
      case "aging": return "medium";
      case "stale": return "low";
      default: return "unknown";
    }
  }

  /** Ladder position: unknown 0, low 1, medium 2, high 3. */
  function notchRank(grade: string): number {
    switch (grade) {
      case "high": return 3;
      case "medium": return 2;
      case "low": return 1;
      default: return 0;
    }
  }

  /** The ladder's ink: the grade's own semantic color. */
  function notchColor(grade: string): string {
    switch (grade) {
      case "high": return "var(--intel)";
      case "medium": return "var(--proof)";
      case "low": return "var(--amber)";
      default: return "var(--ink-faint)";
    }
  }
</script>

<section
  class="vstrip glass-2"
  class:scanning
  class:compact
  class:idle={activeIndex < 0 && !scanning}
  aria-label="Verdict"
  aria-live="polite"
>
  <!-- ── the rail itself ─────────────────────────────────────────── -->
  <div class="rail" role="img"
       aria-label={face ? `Verdict: ${face.label}` : "No verdict yet"}>
    <div class="rail-bed"></div>

    <!-- calibration ticks — the instrument engraving -->
    <div class="ticks" aria-hidden="true">
      {#each Array(41) as _, i}
        <span
          class="tick"
          class:major={i % 10 === 0}
          class:mid={i % 5 === 0 && i % 10 !== 0}
          style="left: {i * 2.5}%"
        ></span>
      {/each}
    </div>

    <!-- station wells -->
    {#each STATIONS as state, i}
      {@const f = VERDICT_FACES[state]}
      <div
        class="station"
        role="button"
        tabindex="0"
        aria-label="{f.label} — {f.simple}"
        class:lit={i === activeIndex}
        class:dimmed={activeIndex >= 0 && i !== activeIndex}
        class:hovered={hoveredState === state}
        style="left: {((i + 0.5) / STATIONS.length) * 100}%;
               --station-c: {tokenVar(f.token)}"
        onmouseenter={() => hoverStation(state)}
        onmouseleave={() => hoverStation(null)}
        onfocus={() => hoverStation(state)}
        onblur={() => hoverStation(null)}
        onclick={onOpenLegend}
        onkeydown={(e) => {
          if ((e.key === "Enter" || e.key === " ") && onOpenLegend) {
            e.preventDefault();
            onOpenLegend();
          }
        }}
      >
        <span class="station-glyph">{f.glyph}</span>
        <span class="station-label">{f.label}</span>
      </div>
    {/each}

    <!-- the bead: travels + settles, or sweeps while scanning -->
    {#if scanning}
      <div class="bead scan-bead" aria-hidden="true"></div>
    {:else if activeIndex >= 0 && face}
      <div
        class="bead verdict-bead"
        style="left: {beadLeft}%; --bead-c: {tokenVar(face.token)}"
        aria-hidden="true"
      ></div>
    {/if}
  </div>

  <!-- ── the readout row ─────────────────────────────────────────── -->
  <div class="readout">
    {#if scanning}
      <span class="readout-chip" style="--chip-c: var(--proof)">
        {phaseFace.chip}
      </span>
      <span class="readout-sub">checking the answer against sources</span>
    {:else if card && face}
      <span class="readout-chip" style="--chip-c: {tokenVar(face.token)}">
        {face.label}
      </span>
      {#if previewFace}
        <span class="readout-simple preview"
              style="color: {tokenVar(previewFace.token)}">
          {previewFace.label} — {previewFace.simple}
        </span>
      {:else}
        <span class="readout-simple">{face.simple}</span>
      {/if}
      {#if abstained}
        <span class="flag abstain-flag" title={card.verdict.abstain_reason}>
          ABSTAINED
        </span>
      {/if}
      {#if escalated}
        <span class="flag escalate-flag"
              title={card.verdict.escalation_note}>
          ASK A PROFESSIONAL
        </span>
      {/if}
      {#if card.cache.hit}
        <span class="flag cache-flag" title="Served from the verdict cache">
          {card.cache.age_label || "CACHED"}
        </span>
      {/if}
      {#if !compact}
        <span class="domain-line">
          {card.domain.toUpperCase()} · {card.risk.toUpperCase()} RISK
        </span>
      {/if}
    {:else}
      <span class="readout-chip idle-chip">NO VERDICT YET</span>
      <span class="readout-sub">ask something checkable</span>
    {/if}

    {#if onOpenLegend && !compact}
      <button class="legend-btn" onclick={onOpenLegend}
              aria-label="What the verdicts mean">
        ?
      </button>
    {/if}
  </div>

  <!-- ── rail reasons (two, expandable) ──────────────────────────── -->
  {#if railReasons.length > 0 && !scanning && !compact}
    <ul class="rail-reasons">
      {#each railReasons as reason}
        <li>{reason}</li>
      {/each}
    </ul>
    {#if hiddenReasonCount > 0}
      <button class="reasons-toggle"
              onclick={() => (reasonsExpanded = !reasonsExpanded)}>
        {reasonsExpanded
          ? "SHOW FEWER REASONS"
          : `${hiddenReasonCount} MORE REASON${hiddenReasonCount === 1 ? "" : "S"}`}
      </button>
    {/if}
  {/if}

  <!-- ── the explanation — the verdict's own paragraph ────────────── -->
  {#if card && !scanning && !compact && card.verdict.explanation}
    <p class="verdict-explanation">{card.verdict.explanation}</p>
  {/if}

  <!-- ── the grade ladder — three mini-gauges under the rail ───────
       trust · evidence · freshness as instrument needles. A grade is
       a position on a 4-notch ladder, never a fake percentage bar. -->
  {#if card && !scanning && !compact}
    <div class="ladder-row" role="group" aria-label="Grade detail">
      {#each [
        { key: "TRUST", grade: card.verdict.trust },
        { key: "EVIDENCE", grade: card.verdict.evidence_strength },
        { key: "FRESHNESS", grade: freshnessGrade(card.verdict.freshness) },
      ] as g}
        <div class="ladder">
          <span class="ladder-key">{g.key}</span>
          <div class="ladder-track" aria-hidden="true">
            {#each ["low", "medium", "high"] as notch, ni}
              <span
                class="notch"
                class:filled={notchRank(g.grade) > ni}
                style="--nc: {notchColor(g.grade)}"
              ></span>
            {/each}
          </div>
          <span class="ladder-val" style="color: {notchColor(g.grade)}">
            {g.grade.toUpperCase()}
          </span>
        </div>
      {/each}
    </div>
  {/if}

  <!-- ── screen-reader full reading — the whole verdict in words ── -->
  {#if card && face}
    <p class="sr-only">
      Verdict {face.label}. Trust grade {card.verdict.trust}. Evidence
      grade {card.verdict.evidence_strength}. Freshness
      {card.verdict.freshness}. Risk {card.risk}.
      {card.verdict.reasons.join(". ")}
    </p>
  {/if}

  <!-- ── overturned banner — an appeal reversed this verdict ─────── -->
  {#if card && (card as { overturned?: boolean }).overturned}
    <div class="overturned-banner" role="alert">
      OVERTURNED ON APPEAL — this verdict was reversed. Read the
      receipt for the resolution note.
    </div>
  {/if}
</section>

<style>
  /* ── the strip shell ─────────────────────────────────────────────── */
  .vstrip {
    position: relative;
    border: 1px solid var(--line);
    border-radius: 16px;
    padding: 18px 18px 14px;
    background: var(--glass-bg);
    overflow: hidden;
    transition: border-color 0.35s ease, box-shadow 0.35s ease;
  }

  .vstrip.scanning {
    border-color: rgba(74, 239, 247, 0.35);
    box-shadow:
      var(--glass-inner-light),
      0 0 24px rgba(74, 239, 247, 0.10),
      var(--shadow-1);
  }

  .vstrip.idle {
    opacity: 0.72;
  }

  /* ── the rail ────────────────────────────────────────────────────── */
  .rail {
    position: relative;
    height: 52px;
    margin-bottom: 14px;
  }

  .rail-bed {
    position: absolute;
    left: 0;
    right: 0;
    top: 26px;
    height: 2px;
    background: linear-gradient(
      90deg,
      transparent 0%,
      var(--line-strong) 4%,
      var(--line-strong) 96%,
      transparent 100%
    );
  }

  /* calibration ticks — the NEW motif: a precision-instrument rail.
     Fine vertical hairlines, majors at every 10th, mids at every 5th. */
  .ticks {
    position: absolute;
    inset: 0;
  }

  .tick {
    position: absolute;
    top: 22px;
    width: 1px;
    height: 6px;
    background: var(--line);
    transform: translateX(-0.5px);
  }

  .tick.mid {
    top: 20px;
    height: 10px;
    background: var(--line-strong);
  }

  .tick.major {
    top: 18px;
    height: 14px;
    background: var(--ink-faint);
  }

  /* ── the stations ────────────────────────────────────────────────── */
  .station {
    position: absolute;
    top: 0;
    transform: translateX(-50%);
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 4px;
    transition: opacity 0.4s ease;
  }

  .station-glyph {
    font-family: var(--font-mono);
    font-size: 13px;
    line-height: 1;
    color: var(--station-c);
    text-shadow: 0 0 10px var(--station-c);
    opacity: 0.85;
  }

  .station-label {
    position: absolute;
    top: 38px;
    font-family: var(--font-mono);
    font-size: 8.5px;
    letter-spacing: 0.14em;
    color: var(--ink-faint);
    white-space: nowrap;
    transition: color 0.4s ease, text-shadow 0.4s ease;
  }

  .station.lit .station-label {
    color: var(--station-c);
    text-shadow: 0 0 8px var(--station-c);
  }

  .station.lit .station-glyph {
    animation: station-breathe 2.6s ease-in-out infinite;
  }

  .station.dimmed {
    opacity: 0.28;
  }

  .station.hovered {
    opacity: 1;
  }

  .station.hovered .station-label {
    color: var(--station-c);
  }

  /* the preview line — a hovered station's meaning, in its own ink */
  .readout-simple.preview {
    animation: preview-in 0.18s ease both;
  }

  @keyframes preview-in {
    from { opacity: 0.2; }
    to { opacity: 1; }
  }

  @keyframes station-breathe {
    0%, 100% { opacity: 0.85; }
    50% { opacity: 1; }
  }

  /* ── the beads ───────────────────────────────────────────────────── */
  .bead {
    position: absolute;
    top: 22px;
    width: 10px;
    height: 10px;
    border-radius: 50%;
    transform: translate(-50%, 0);
    pointer-events: none;
  }

  /* the scan bead: a proof-cyan dot sweeping the rail while the
     pipeline thinks. A sweep, not a spinner — this rail is an
     instrument being read. */
  .scan-bead {
    background: var(--proof);
    box-shadow: 0 0 12px var(--proof-glow), 0 0 4px var(--proof);
    animation: rail-sweep 1.7s cubic-bezier(0.45, 0, 0.55, 1) infinite;
  }

  @keyframes rail-sweep {
    0% { left: 2%; opacity: 0; }
    8% { opacity: 1; }
    48% { left: 96%; }
    52% { left: 96%; }
    92% { opacity: 1; }
    100% { left: 2%; opacity: 0; }
  }

  /* the verdict bead: travels to its station and LANDS — the two-beat
     settle (approach, 2% overshoot, rest) is the signature. */
  .verdict-bead {
    background: var(--bead-c);
    box-shadow:
      0 0 16px var(--bead-c),
      0 0 5px var(--bead-c),
      inset 0 0 3px rgba(255, 255, 255, 0.65);
    transition: left 0.9s cubic-bezier(0.34, 1.3, 0.5, 1);
    animation: bead-land 0.9s cubic-bezier(0.34, 1.3, 0.5, 1) both,
               bead-pulse 3.2s ease-in-out 0.9s infinite;
  }

  @keyframes bead-land {
    0% { transform: translate(-50%, 0) scale(0.4); opacity: 0; }
    55% { transform: translate(-50%, 0) scale(1.25); opacity: 1; }
    75% { transform: translate(-50%, 0) scale(0.94); }
    100% { transform: translate(-50%, 0) scale(1); opacity: 1; }
  }

  @keyframes bead-pulse {
    0%, 100% {
      box-shadow:
        0 0 16px var(--bead-c),
        0 0 5px var(--bead-c),
        inset 0 0 3px rgba(255, 255, 255, 0.65);
    }
    50% {
      box-shadow:
        0 0 26px var(--bead-c),
        0 0 9px var(--bead-c),
        inset 0 0 4px rgba(255, 255, 255, 0.8);
    }
  }

  /* ── the readout row ─────────────────────────────────────────────── */
  .readout {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 10px;
    min-height: 30px;
  }

  .readout-chip {
    font-family: var(--font-mono);
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0.2em;
    color: var(--chip-c, var(--ink-faint));
    padding: 5px 12px;
    border: 1px solid var(--chip-c, var(--line-strong));
    border-radius: 999px;
    text-shadow: 0 0 10px var(--chip-c, transparent);
    background: color-mix(in srgb, var(--chip-c, transparent) 8%, transparent);
    animation: chip-in 0.45s ease both;
  }

  .idle-chip {
    text-shadow: none;
  }

  @keyframes chip-in {
    from { opacity: 0; transform: translateY(4px); }
    to { opacity: 1; transform: translateY(0); }
  }

  .readout-simple {
    font-family: var(--font-body);
    font-size: 14px;
    color: var(--ink);
    letter-spacing: 0.01em;
  }

  .readout-sub {
    font-family: var(--font-body);
    font-size: 12.5px;
    color: var(--ink-dim);
  }

  /* ── the flags ───────────────────────────────────────────────────── */
  .flag {
    font-family: var(--font-mono);
    font-size: 9px;
    letter-spacing: 0.14em;
    padding: 3px 8px;
    border-radius: 6px;
    border: 1px solid var(--line);
    color: var(--ink-dim);
    cursor: help;
  }

  .abstain-flag {
    border-color: rgba(74, 239, 247, 0.4);
    color: var(--proof);
  }

  .escalate-flag {
    border-color: rgba(255, 176, 0, 0.45);
    color: var(--amber);
    animation: escalate-blink 2.4s ease-in-out infinite;
  }

  @keyframes escalate-blink {
    0%, 100% { opacity: 1; }
    50% { opacity: 0.55; }
  }

  .cache-flag {
    border-color: rgba(74, 239, 247, 0.25);
    color: var(--ink-dim);
  }

  /* ── the legend button ───────────────────────────────────────────── */
  .legend-btn {
    margin-left: auto;
    width: 28px;
    height: 28px;
    border-radius: 50%;
    border: 1px solid var(--line-strong);
    background: transparent;
    color: var(--ink-dim);
    font-family: var(--font-mono);
    font-size: 13px;
    cursor: pointer;
    transition: all 0.25s ease;
  }

  .legend-btn:hover {
    color: var(--proof);
    border-color: var(--proof);
    box-shadow: 0 0 12px var(--proof-glow);
  }

  /* ── the rail reasons ────────────────────────────────────────────── */
  .rail-reasons {
    margin: 12px 0 0;
    padding: 10px 0 0 18px;
    border-top: 1px solid var(--line-plain);
    display: flex;
    flex-direction: column;
    gap: 6px;
  }

  .rail-reasons li {
    font-family: var(--font-body);
    font-size: 12.5px;
    line-height: 1.5;
    color: var(--ink-dim);
    list-style: none;
    position: relative;
  }

  .rail-reasons li::before {
    content: "—";
    position: absolute;
    left: -18px;
    color: var(--ink-faint);
  }

  /* ── the domain context line ─────────────────────────────────────── */
  .domain-line {
    margin-left: auto;
    font-family: var(--font-mono);
    font-size: 8.5px;
    letter-spacing: 0.2em;
    color: var(--ink-faint);
  }

  /* When the legend button is present it owns the right edge. */
  .domain-line:last-child {
    margin-left: auto;
  }

  /* ── screen-reader only ──────────────────────────────────────────── */
  .sr-only {
    position: absolute;
    width: 1px;
    height: 1px;
    padding: 0;
    margin: -1px;
    overflow: hidden;
    clip: rect(0 0 0 0);
    white-space: nowrap;
    border: 0;
  }

  /* ── the verdict explanation paragraph ───────────────────────────── */
  .verdict-explanation {
    margin: 12px 0 0;
    padding: 11px 14px;
    border-left: 2px solid var(--line-strong);
    font-family: var(--font-body);
    font-size: 13px;
    line-height: 1.65;
    color: var(--ink-dim);
  }

  /* ── focus visibility — keyboard users get the proof ring ────────── */
  .legend-btn:focus-visible,
  .reasons-toggle:focus-visible {
    outline: 2px solid var(--proof);
    outline-offset: 2px;
    border-radius: 6px;
  }

  /* ── forced colors (Windows high contrast): tokens step aside ────── */
  @media (forced-colors: active) {
    .readout-chip,
    .station-glyph,
    .ladder-val {
      text-shadow: none;
      box-shadow: none;
    }

    .bead {
      border: 1px solid CanvasText;
    }

    .tick,
    .rail-bed {
      background: CanvasText;
    }
  }

  /* ── reasons toggle ──────────────────────────────────────────────── */
  .reasons-toggle {
    margin-top: 8px;
    align-self: flex-start;
    font-family: var(--font-mono);
    font-size: 8.5px;
    font-weight: 700;
    letter-spacing: 0.16em;
    color: var(--proof);
    background: transparent;
    border: none;
    padding: 4px 0;
    cursor: pointer;
    border-bottom: 1px dashed rgba(74, 239, 247, 0.4);
    transition: color 0.2s ease;
  }

  .reasons-toggle:hover {
    color: var(--ink);
  }

  /* ── compact mode: history rows + share previews ─────────────────── */
  .vstrip.compact {
    padding: 10px 12px;
    border-radius: 12px;
  }

  .vstrip.compact .rail {
    height: 34px;
    margin-bottom: 8px;
  }

  .vstrip.compact .rail-bed {
    top: 17px;
  }

  .vstrip.compact .tick {
    top: 14px;
    height: 4px;
  }

  .vstrip.compact .tick.mid {
    top: 13px;
    height: 7px;
  }

  .vstrip.compact .tick.major {
    top: 11px;
    height: 10px;
  }

  .vstrip.compact .station-label {
    display: none;
  }

  .vstrip.compact .station-glyph {
    font-size: 10px;
    margin-top: 4px;
  }

  .vstrip.compact .bead {
    top: 13px;
    width: 8px;
    height: 8px;
  }

  .vstrip.compact .readout {
    min-height: 24px;
    gap: 8px;
  }

  .vstrip.compact .readout-chip {
    font-size: 10px;
    padding: 3px 9px;
  }

  .vstrip.compact .readout-simple,
  .vstrip.compact .readout-sub {
    font-size: 11.5px;
  }

  .vstrip.compact .flag {
    display: none;
  }

  /* ── the grade ladder — three mini-gauges ────────────────────────── */
  .ladder-row {
    display: flex;
    gap: 18px;
    flex-wrap: wrap;
    margin-top: 12px;
    padding-top: 12px;
    border-top: 1px solid var(--line-plain);
  }

  .ladder {
    display: flex;
    align-items: center;
    gap: 8px;
  }

  .ladder-key {
    font-family: var(--font-mono);
    font-size: 8px;
    font-weight: 700;
    letter-spacing: 0.2em;
    color: var(--ink-faint);
  }

  .ladder-track {
    display: flex;
    gap: 3px;
    align-items: flex-end;
    height: 14px;
  }

  /* The notches rise left to right like a signal meter, but the fill
     is discrete — three honest steps, never a smooth lie. */
  .notch {
    width: 5px;
    border-radius: 1.5px;
    background: var(--line);
    transition: background 0.4s ease, box-shadow 0.4s ease;
  }

  .notch:nth-child(1) { height: 5px; }
  .notch:nth-child(2) { height: 9px; }
  .notch:nth-child(3) { height: 13px; }

  .notch.filled {
    background: var(--nc);
    box-shadow: 0 0 6px var(--nc);
  }

  .ladder-val {
    font-family: var(--font-mono);
    font-size: 8.5px;
    font-weight: 700;
    letter-spacing: 0.12em;
  }

  /* ── the overturned banner ───────────────────────────────────────── */
  .overturned-banner {
    margin-top: 12px;
    padding: 10px 14px;
    border: 1px solid rgba(255, 77, 94, 0.45);
    border-radius: 10px;
    background: var(--alert-dim);
    color: var(--alert);
    font-family: var(--font-mono);
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.08em;
    line-height: 1.5;
    animation: overturn-in 0.5s ease both;
  }

  @keyframes overturn-in {
    from { opacity: 0; transform: translateY(-4px); }
    to { opacity: 1; transform: translateY(0); }
  }

  /* ── print: the rail becomes a plain instrument reading ──────────── */
  @media print {
    .vstrip {
      border: 1px solid #888;
      background: none;
      box-shadow: none;
    }

    .scan-bead,
    .verdict-bead {
      animation: none;
      box-shadow: none;
    }

    .legend-btn {
      display: none;
    }
  }

  /* ── wide desktop: the ladder tucks right, reasons widen ─────────── */
  @media (min-width: 1100px) {
    .vstrip {
      padding: 22px 24px 16px;
    }

    .ladder-row {
      justify-content: flex-start;
      gap: 32px;
    }
  }
  /* ── mobile: tighter rail, condensed station labels ──────────────── */
  @media (max-width: 640px) {
    .vstrip {
      padding: 14px 12px 12px;
      border-radius: 14px;
    }

    .vstrip.compact {
      padding: 8px 10px;
    }

    .rail {
      height: 46px;
    }

    .station-label {
      font-size: 7.5px;
      letter-spacing: 0.08em;
    }

    .readout {
      gap: 8px;
    }

    .readout-chip {
      font-size: 11px;
      padding: 4px 10px;
    }

    .readout-simple {
      font-size: 13px;
      flex-basis: 100%;
    }

    .domain-line {
      flex-basis: 100%;
      margin-left: 0;
      margin-top: 2px;
    }

    .legend-btn {
      width: 26px;
      height: 26px;
    }

    .ladder-row {
      gap: 12px;
    }

    .ladder-key {
      font-size: 7px;
    }

    .verdict-explanation {
      font-size: 12.5px;
      padding: 9px 12px;
    }

    .rail-reasons li {
      font-size: 12px;
    }
  }

  /* ── narrowest phones: thin the tick field, keep the instrument ──── */
  @media (max-width: 380px) {
    .tick:not(.major):not(.mid) {
      display: none;
    }

    .readout-chip {
      letter-spacing: 0.14em;
    }
  }

  /* ── reduced motion: the instrument goes still, stays readable ────── */
  @media (prefers-reduced-motion: reduce) {
    .scan-bead,
    .verdict-bead,
    .station.lit .station-glyph,
    .escalate-flag {
      animation: none;
    }

    .verdict-bead {
      transition: none;
    }
  }
</style>
