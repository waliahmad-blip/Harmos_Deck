<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // VerdictStrip - THE RADAR VERDICT (Ask screen 2/6 · routes/ask/)
  // ─────────────────────────────────────────────────────────────────────
  // The four verdicts as a semicircular instrument dial: USE · CHECK ·
  // DO_NOT_USE · UNKNOWN, left to right as four 45° zones on the rim.
  // A verdict IS an instrument reading - never a decoration.
  //
  // DESIGN FAMILY: obsidian-sapphire canvas, glass-2 panel, Space
  // Grotesk / JetBrains Mono, semantic tokens only (var(--intel),
  // var(--amber), var(--alert), var(--proof)).
  //
  // NEW MOTIF (unique to this strip; replaces the calibration rail):
  // THE RADAR VERDICT - while the pipeline works, the needle sweeps
  // the whole dial and the four zones chase-glow around the rim. When
  // the card lands the needle swings in, HESITATES over the runner-up
  // zone - the hold length is driven by the trust grade, so a shaky
  // verdict visibly hesitates longer - overshoots 4°, then locks dead
  // center while ONE echo ring pulses out of the zone. No rail, no
  // bead, no sweep borrowed from anywhere else in the deck.
  //
  // STATE × TOKEN × GLYPH - the dial's whole vocabulary:
  //   use         · var(--intel)  · ●  · "Looks good. You can use this."
  //   check       · var(--amber)  · ◐  · "Verify the details yourself."
  //   do_not_use  · var(--alert)  · ○  · "This one failed its checks."
  //   unknown     · var(--proof)  · ◌  · "We don't know - and say so."
  //
  // PROPS
  //   card     - the AskCard whose verdict is rendered (null = idle)
  //   phase    - the pipeline phase; drives the needle sweep while busy
  //   compact  - dial + chip only (history rows, share previews)
  //
  // SUB-PARTS (top to bottom)
  //   dial        - rim, engraved ticks, 4 zone arcs, needle, echo ring
  //   stations    - 4 interactive chips under the dial (self-teaching)
  //   readout     - state chip + plain-language line + flags
  //   reasons     - two human reasons, expandable to the full list
  //   explanation - the verdict's own paragraph
  //   ladder      - trust / evidence / freshness mini-gauges
  //   overturned  - the appeal-reversal banner (rendered only when set)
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
    /** Compact mode: rail + chip only - for history rows, share
     *  previews, and the WhatsApp context card. No reasons, no
     *  ladder, no legend button. */
    compact?: boolean;
  }

  let { card, phase, onOpenLegend, compact = false }: Props = $props();

  // ── reasons expansion - the rail shows two; the rest are a tap ───
  let reasonsExpanded = $state(false);

  // ── station hover preview - touch a station, read its meaning ────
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

  // ── RADAR VERDICT - the dial geometry ────────────────────────────
  // Semicircle, four 45° zones in rail order: USE at the far left
  // (180°) … UNKNOWN at the far right (0°). Angles are mathematical
  // (0° = east, counter-clockwise); the needle's CSS rotation is
  // clockwise-from-north, and needleRotate() keeps the two in
  // lockstep. Every arc is traced as a polyline - no SVG arc flags.
  const DIAL_CX = 100;
  const DIAL_CY = 104;
  const DIAL_R = 84;

  function polar(angleDeg: number, r: number): { x: number; y: number } {
    const a = (angleDeg * Math.PI) / 180;
    return {
      x: DIAL_CX + r * Math.cos(a),
      y: DIAL_CY - r * Math.sin(a),
    };
  }

  /** The full semicircle path at radius r (24 segments). */
  function fullArc(r: number): string {
    const pts: string[] = [];
    for (let k = 0; k <= 24; k++) {
      const p = polar(180 - (180 * k) / 24, r);
      pts.push(`${k === 0 ? "M" : "L"} ${p.x.toFixed(2)} ${p.y.toFixed(2)}`);
    }
    return pts.join(" ");
  }

  /** A zone's 45° arc, traced as 7 segments. */
  function zoneArc(i: number, r: number = DIAL_R): string {
    const a0 = 180 - i * 45;
    const pts: string[] = [];
    for (let k = 0; k <= 7; k++) {
      const p = polar(a0 - (45 * k) / 7, r);
      pts.push(`${k === 0 ? "M" : "L"} ${p.x.toFixed(2)} ${p.y.toFixed(2)}`);
    }
    return pts.join(" ");
  }

  /** Zone midpoint - where the echo ring and lock pip sit. */
  function zoneMid(i: number, r: number = DIAL_R): { x: number; y: number } {
    return polar(180 - (i + 0.5) * 45, r);
  }

  /** Needle rotation (CSS deg, clockwise from north) for zone i.
   *  Zone centers land at -67.5°, -22.5°, +22.5°, +67.5°. */
  function needleRotate(i: number): number {
    return (i + 0.5) * 45 - 90;
  }

  /** The hesitation point: the neighbouring zone on the sweep side.
   *  The needle pauses over the runner-up before committing - the
   *  dial admits the verdict was contested. */
  function hesitateRotate(i: number): number {
    return needleRotate(i > 0 ? i - 1 : 1);
  }

  /** The hesitation is honest: settle time follows the trust grade.
   *  A low-confidence verdict visibly hesitates longer; a high one
   *  snaps in. */
  function settleMsFor(grade: string): number {
    switch (grade) {
      case "high": return 950;
      case "medium": return 1450;
      case "low": return 2050;
      default: return 2350;
    }
  }

  const settleDuration = $derived(
    settleMsFor(card?.verdict.trust ?? "unknown"),
  );

  /** Rim ticks engraved every 9°; majors at the four zone seams. */
  const RIM_TICKS = Array.from({ length: 21 }, (_, i) => ({
    a: i * 9,
    major: i % 5 === 0,
  }));

  // The verdict reasons, capped at two lines on the rail - the full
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
  // Freshness is a state, not a grade - map it onto the ladder's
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
 title="At-a-glance status showing how strongly the evidence supports this claim." data-plain-subtitle="1">
  <!-- ── the radar dial ──────────────────────────────────────────── -->
  <div class="dial" role="img"
       aria-label={face ? `Verdict: ${face.label}` : "No verdict yet"}>
    <svg class="dial-svg" viewBox="0 0 200 112" aria-hidden="true">
      <!-- dial bed: outer rim + inner hairline -->
      <path class="dial-rim" d={fullArc(99)} />
      <path class="dial-hairline" d={fullArc(76)} />

      <!-- engraved rim ticks - every 9°, majors at the zone seams -->
      {#each RIM_TICKS as t}
        {@const p0 = polar(t.a, t.major ? 88 : 91)}
        {@const p1 = polar(t.a, t.major ? 98 : 95)}
        <line
          class="rim-tick"
          class:major={t.major}
          x1={p0.x.toFixed(2)} y1={p0.y.toFixed(2)}
          x2={p1.x.toFixed(2)} y2={p1.y.toFixed(2)}
        />
      {/each}

      <!-- the four verdict zones - 45° arcs on the rim -->
      {#each STATIONS as state, i}
        <path
          class="zone-arc"
          class:lit={i === activeIndex && !scanning}
          class:dimmed={activeIndex >= 0 && i !== activeIndex && !scanning}
          d={zoneArc(i)}
          style="--zone-c: {tokenVar(VERDICT_FACES[state].token)};
                 --zone-i: {i}"
        />
      {/each}

      <!-- echo ring + lock pip at each zone midpoint -->
      {#each STATIONS as state, i}
        {@const m = zoneMid(i)}
        <circle
          class="zone-echo"
          class:lit={i === activeIndex && !scanning}
          cx={m.x.toFixed(2)} cy={m.y.toFixed(2)} r="6"
          style="--zone-c: {tokenVar(VERDICT_FACES[state].token)}"
        />
        <circle
          class="zone-pip"
          class:lit={i === activeIndex && !scanning}
          cx={m.x.toFixed(2)} cy={m.y.toFixed(2)} r="3"
          style="--zone-c: {tokenVar(VERDICT_FACES[state].token)}"
        />
      {/each}

      <!-- the needle - keyed so every new verdict restarts the settle -->
      {#key `${activeState ?? "none"}-${card?.query_id ?? "idle"}-${scanning}`}
        <g
          class="needle"
          class:sweeping={scanning}
          class:settling={!scanning && activeIndex >= 0}
          class:parked={!scanning && activeIndex < 0}
          style={!scanning && activeIndex >= 0 && face
            ? `--to: ${needleRotate(activeIndex)}deg;
               --hesitate: ${hesitateRotate(activeIndex)}deg;
               --settle-ms: ${settleDuration}ms;
               --needle-c: ${tokenVar(face.token)}`
            : ""}
        >
          <line
            class="needle-line"
            x1={DIAL_CX} y1={DIAL_CY}
            x2={DIAL_CX} y2={DIAL_CY - DIAL_R + 10}
          />
          <circle
            class="needle-tip"
            cx={DIAL_CX} cy={DIAL_CY - DIAL_R + 10} r="2.4"
          />
        </g>
      {/key}
      <circle class="needle-hub" cx={DIAL_CX} cy={DIAL_CY} r="4" />
    </svg>

    <!-- the four stations - interactive chips under the dial.
         Hover (or focus) one and the readout teaches its meaning. -->
    <div class="dial-stations">
      {#each STATIONS as state, i}
        {@const f = VERDICT_FACES[state]}
        <button
          type="button"
          class="station"
          aria-label="{f.label} - {f.simple}"
          class:lit={i === activeIndex}
          class:dimmed={activeIndex >= 0 && i !== activeIndex}
          class:hovered={hoveredState === state}
          style="--station-c: {tokenVar(f.token)}"
          onmouseenter={() => hoverStation(state)}
          onmouseleave={() => hoverStation(null)}
          onfocus={() => hoverStation(state)}
          onblur={() => hoverStation(null)}
          onclick={onOpenLegend}
        >
          <span class="station-glyph">{f.glyph}</span>
          <span class="station-label">{f.label}</span>
        </button>
      {/each}
    </div>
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
          {previewFace.label} - {previewFace.simple}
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

  <!-- ── the explanation - the verdict's own paragraph ────────────── -->
  {#if card && !scanning && !compact && card.verdict.explanation}
    <p class="verdict-explanation">{card.verdict.explanation}</p>
  {/if}

  <!-- ── the grade ladder - three mini-gauges under the rail ───────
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

  <!-- ── screen-reader full reading - the whole verdict in words ── -->
  {#if card && face}
    <p class="sr-only">
      Verdict {face.label}. Trust grade {card.verdict.trust}. Evidence
      grade {card.verdict.evidence_strength}. Freshness
      {card.verdict.freshness}. Risk {card.risk}.
      {card.verdict.reasons.join(". ")}
    </p>
  {/if}

  <!-- ── overturned banner - an appeal reversed this verdict ─────── -->
  {#if card && (card as { overturned?: boolean }).overturned}
    <div class="overturned-banner" role="alert">
      OVERTURNED ON APPEAL - this verdict was reversed. Read the
      receipt for the resolution note.
    </div>
  {/if}
</section>

<style>
  /* ═══ THE VERDICT DIAL - High-Craft Optical Spectrometer Stylesheet ═══ */
  .vstrip {
    position: relative;
    border: 1px solid rgba(103, 232, 249, 0.26);
    border-radius: 22px;
    background:
      /* Viewfinder corner brackets */
      linear-gradient(rgba(103, 232, 249, 0.62), rgba(103, 232, 249, 0.62)) 10px 10px / 10px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.62), rgba(103, 232, 249, 0.62)) 10px 10px / 1.5px 10px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.62), rgba(103, 232, 249, 0.62)) calc(100% - 10px) 10px / 10px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.62), rgba(103, 232, 249, 0.62)) calc(100% - 10px) 10px / 1.5px 10px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.62), rgba(103, 232, 249, 0.62)) 10px calc(100% - 10px) / 10px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.62), rgba(103, 232, 249, 0.62)) 10px calc(100% - 10px) / 1.5px 10px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.62), rgba(103, 232, 249, 0.62)) calc(100% - 10px) calc(100% - 10px) / 10px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.62), rgba(103, 232, 249, 0.62)) calc(100% - 10px) calc(100% - 10px) / 1.5px 10px no-repeat,
      radial-gradient(85% 45% at 50% 0%, rgba(0, 229, 255, 0.09), transparent 72%),
      linear-gradient(168deg, rgba(13, 21, 34, 0.9), rgba(5, 9, 15, 0.98));
    padding: 20px 22px;
    display: flex;
    flex-direction: column;
    gap: 15px;
    overflow: hidden;
    backdrop-filter: blur(18px);
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.12),
      inset 0 0 0 1px rgba(255, 255, 255, 0.025),
      inset 0 0 42px rgba(0, 0, 0, 0.42),
      0 22px 54px rgba(0, 0, 0, 0.54);
    transition: border-color 0.35s ease, box-shadow 0.35s ease;
  }

  .vstrip::before {
    content: "";
    position: absolute;
    top: 0;
    left: 24px;
    right: 24px;
    height: 1.5px;
    background: linear-gradient(90deg, transparent, var(--harmos), var(--steel-violet), var(--aegis), transparent);
    opacity: 0.85;
  }

  .vstrip.scanning {
    border-color: rgba(0, 229, 255, 0.46);
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.16),
      inset 0 0 42px rgba(0, 229, 255, 0.08),
      0 22px 58px rgba(0, 229, 255, 0.14);
  }

  .vstrip.idle {
    opacity: 0.95;
  }

  .vstrip.compact {
    padding: 14px 16px;
    gap: 12px;
    border-radius: 18px;
  }

  /* ── recessed polar-calibrated radar dial chamber ── */
  .dial {
    position: relative;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 12px;
    padding: 18px 14px 14px;
    border-radius: 16px;
    border: 1px solid rgba(103, 232, 249, 0.18);
    background:
      /* Polar range rings anchored around the dial pivot */
      radial-gradient(circle at 50% 66%, transparent 46px, rgba(103, 232, 249, 0.07) 47px, transparent 48px),
      radial-gradient(circle at 50% 66%, transparent 92px, rgba(103, 232, 249, 0.06) 93px, transparent 94px),
      radial-gradient(circle at 50% 66%, transparent 138px, rgba(103, 232, 249, 0.05) 139px, transparent 140px),
      /* Central meridian axis */
      linear-gradient(rgba(103, 232, 249, 0.08), rgba(103, 232, 249, 0.08)) 50% 0 / 1px 100% no-repeat,
      repeating-linear-gradient(90deg, rgba(103, 232, 249, 0.03) 0 1px, transparent 1px 42px),
      repeating-linear-gradient(0deg, rgba(103, 232, 249, 0.03) 0 1px, transparent 1px 28px),
      radial-gradient(90% 100% at 50% 100%, rgba(0, 229, 255, 0.08), transparent 68%),
      rgba(3, 6, 11, 0.84);
    box-shadow: inset 0 0 28px rgba(0, 0, 0, 0.48);
  }

  .dial::before {
    content: "";
    position: absolute;
    inset: 7px;
    pointer-events: none;
    background:
      linear-gradient(rgba(103, 232, 249, 0.45), rgba(103, 232, 249, 0.45)) 0 0 / 7px 1px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.45), rgba(103, 232, 249, 0.45)) 0 0 / 1px 7px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.45), rgba(103, 232, 249, 0.45)) 100% 0 / 7px 1px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.45), rgba(103, 232, 249, 0.45)) 100% 0 / 1px 7px no-repeat;
  }

  .dial::after {
    content: "VERDICT TELEMETRY // 4-ZONE DIAL · ±76°";
    position: absolute;
    top: 8px;
    left: 18px;
    font-family: var(--font-mono);
    font-size: 6.5px;
    letter-spacing: 0.18em;
    color: rgba(148, 182, 226, 0.44);
    pointer-events: none;
  }

  .compact .dial::after {
    display: none;
  }

  .dial-svg {
    display: block;
    width: 100%;
    max-width: 344px;
    height: auto;
    overflow: visible;
  }

  .compact .dial-svg {
    max-width: 240px;
  }

  .dial-rim {
    fill: none;
    stroke: rgba(122, 160, 210, 0.3);
    stroke-width: 2;
  }

  .dial-hairline {
    fill: none;
    stroke: rgba(103, 232, 249, 0.16);
    stroke-width: 1;
  }

  .rim-tick {
    stroke: rgba(122, 160, 210, 0.25);
    stroke-width: 1;
  }

  .rim-tick.major {
    stroke: rgba(148, 182, 226, 0.62);
    stroke-width: 1.6;
  }

  .zone-arc {
    fill: none;
    stroke: var(--zone-c);
    stroke-width: 6;
    stroke-linecap: round;
    opacity: 0.22;
    transition: opacity 0.35s ease, stroke-width 0.35s ease;
  }

  .zone-arc.lit {
    opacity: 1;
    stroke-width: 7.2;
    filter: drop-shadow(0 0 9px var(--zone-c));
  }

  .zone-arc.dimmed {
    opacity: 0.1;
  }

  .scanning .zone-arc {
    animation: zone-chase 1.4s ease-in-out infinite;
    animation-delay: calc(var(--zone-i) * 0.18s);
  }

  @keyframes zone-chase {
    0%, 100% { opacity: 0.16; }
    40% { opacity: 0.88; }
  }

  .zone-echo {
    fill: none;
    stroke: var(--zone-c);
    stroke-width: 1;
    opacity: 0;
    transform-box: fill-box;
    transform-origin: center;
  }

  .zone-echo.lit {
    animation: radar-echo 2.2s ease-out infinite;
  }

  @keyframes radar-echo {
    0% { opacity: 0.55; transform: scale(0.65); }
    100% { opacity: 0; transform: scale(2.2); }
  }

  .zone-pip {
    fill: var(--zone-c);
    opacity: 0.32;
    transition: opacity 0.3s ease;
  }

  .zone-pip.lit {
    opacity: 1;
    filter: drop-shadow(0 0 6px var(--zone-c));
  }

  /* needle mechanics - preserved verbatim (geometry: center 100,104) */
  .needle {
    transform-box: view-box;
    transform-origin: 100px 104px;
  }

  .needle-line {
    stroke: var(--needle-c, var(--ink-dim));
    stroke-width: 2.1;
    stroke-linecap: round;
    filter: drop-shadow(0 0 6px var(--needle-c, transparent));
  }

  .needle-tip {
    fill: var(--needle-c, var(--ink-dim));
    filter: drop-shadow(0 0 6px var(--needle-c, transparent));
  }

  .needle.parked {
    transform: rotate(-90deg);
  }

  .needle.parked .needle-line {
    stroke: rgba(148, 182, 226, 0.42);
    filter: none;
  }

  .needle.parked .needle-tip {
    fill: rgba(148, 182, 226, 0.42);
    filter: none;
  }

  .needle.sweeping {
    animation: radar-sweep 1.6s cubic-bezier(0.45, 0, 0.55, 1) infinite alternate;
  }

  .needle.sweeping .needle-line {
    stroke: var(--proof);
    filter: drop-shadow(0 0 6px var(--proof-glow));
  }

  .needle.sweeping .needle-tip {
    fill: var(--proof);
  }

  @keyframes radar-sweep {
    from { transform: rotate(-76deg); }
    to { transform: rotate(76deg); }
  }

  .needle.settling {
    animation: radar-settle var(--settle-ms, 1200ms) cubic-bezier(0.34, 1.4, 0.5, 1) forwards;
  }

  @keyframes radar-settle {
    0% { transform: rotate(-76deg); }
    42% { transform: rotate(var(--hesitate)); }
    62% { transform: rotate(var(--hesitate)); }
    86% { transform: rotate(calc(var(--to) + 4deg)); }
    100% { transform: rotate(var(--to)); }
  }

  .needle-hub {
    fill: var(--sc-azure-98);
    stroke: rgba(0, 229, 255, 0.75);
    stroke-width: 1.5;
    filter: drop-shadow(0 0 6px rgba(0, 229, 255, 0.5));
  }

  /* ── keycap-beveled station selector keys ── */
  .dial-stations {
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
    justify-content: center;
    width: 100%;
    padding-top: 10px;
    border-top: 1px solid rgba(122, 160, 210, 0.11);
  }

  .station {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    font: inherit;
    padding: 7px 13px;
    border-radius: 999px;
    cursor: pointer;
    border: 1px solid color-mix(in srgb, var(--station-c) 36%, rgba(122, 160, 210, 0.18));
    background: color-mix(in srgb, var(--station-c) 7%, rgba(4, 8, 14, 0.88));
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.08),
      inset 0 -1px 0 rgba(0, 0, 0, 0.5);
    color: var(--station-c);
    transition: border-color 0.2s ease, background 0.2s ease, box-shadow 0.2s ease, transform 0.15s ease, opacity 0.2s ease;
  }

  .station.lit {
    border-color: var(--station-c);
    background: color-mix(in srgb, var(--station-c) 18%, rgba(4, 8, 14, 0.92));
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.16),
      0 0 20px color-mix(in srgb, var(--station-c) 36%, transparent);
  }

  .station.dimmed {
    opacity: 0.42;
  }

  .station.hovered,
  .station:hover,
  .station:focus-visible {
    outline: none;
    transform: translateY(-1.5px);
    border-color: var(--station-c);
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.14),
      0 6px 18px color-mix(in srgb, var(--station-c) 26%, transparent);
  }

  .station:active {
    transform: translateY(1px) scale(0.985);
  }

  .station-glyph {
    font-size: 13.5px;
    line-height: 1;
    filter: drop-shadow(0 0 5px currentColor);
  }

  .station-label {
    font-family: var(--font-mono);
    font-size: 8.5px;
    font-weight: 700;
    letter-spacing: 0.15em;
  }

  /* ── structured readout console ── */
  .readout {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
    padding: 11px 14px;
    border-radius: 13px;
    background: rgba(3, 6, 11, 0.74);
    border: 1px solid rgba(122, 160, 210, 0.14);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.04);
  }

  .readout-chip {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    font-family: var(--font-mono);
    font-size: 10.5px;
    font-weight: 700;
    letter-spacing: 0.16em;
    padding: 6px 13px;
    border-radius: 999px;
    color: var(--chip-c, #cbd5e1);
    border: 1px solid color-mix(in srgb, var(--chip-c, rgba(122, 160, 210, 0.3)) 56%, transparent);
    background: color-mix(in srgb, var(--chip-c, transparent) 12%, rgba(4, 8, 14, 0.88));
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.08),
      0 0 16px color-mix(in srgb, var(--chip-c, transparent) 22%, transparent);
    animation: chip-in 0.35s cubic-bezier(0.22, 1, 0.36, 1) both;
  }

  .readout-chip::before {
    content: "";
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: var(--chip-c, rgba(148, 182, 226, 0.5));
    box-shadow: 0 0 8px var(--chip-c, transparent);
  }

  .readout-chip.idle-chip {
    color: rgba(148, 182, 226, 0.64);
    border-color: rgba(122, 160, 210, 0.22);
    background: rgba(4, 8, 14, 0.74);
    box-shadow: none;
  }

  .readout-chip.idle-chip::before {
    box-shadow: none;
  }

  @keyframes chip-in {
    from { opacity: 0; transform: scale(0.94); }
    to { opacity: 1; transform: scale(1); }
  }

  .readout-sub {
    font-family: var(--font-mono);
    font-size: 10.5px;
    letter-spacing: 0.06em;
    color: var(--sc-slate-67);
  }

  .readout-simple {
    font-size: 13px;
    color: var(--sc-azure-84);
    line-height: 1.52;
  }

  .readout-simple.preview {
    animation: preview-in 0.25s ease both;
    font-weight: 600;
  }

  @keyframes preview-in {
    from { opacity: 0; transform: translateX(-4px); }
    to { opacity: 1; transform: none; }
  }

  .flag {
    font-family: var(--font-mono);
    font-size: 8px;
    font-weight: 700;
    letter-spacing: 0.14em;
    padding: 4px 9px;
    border-radius: 999px;
    cursor: help;
    white-space: nowrap;
  }

  .abstain-flag {
    color: var(--warn-hi);
    border: 1px solid rgba(245, 158, 11, 0.44);
    background: rgba(245, 158, 11, 0.1);
  }

  .escalate-flag {
    color: var(--bad-pale);
    border: 1px solid rgba(239, 68, 68, 0.48);
    background: rgba(239, 68, 68, 0.12);
    box-shadow: 0 0 12px rgba(239, 68, 68, 0.2);
  }

  .cache-flag {
    color: var(--ok-soft);
    border: 1px solid rgba(34, 197, 94, 0.44);
    background: rgba(34, 197, 94, 0.1);
  }

  .domain-line {
    font-family: var(--font-mono);
    font-size: 8px;
    letter-spacing: 0.15em;
    color: rgba(148, 182, 226, 0.72);
    padding: 3px 8px;
    border-radius: 6px;
    border: 1px solid rgba(122, 160, 210, 0.16);
    background: rgba(2, 4, 8, 0.68);
    margin-left: auto;
  }

  .legend-btn {
    width: 26px;
    height: 26px;
    border-radius: 50%;
    border: 1px solid rgba(103, 232, 249, 0.32);
    background: rgba(6, 11, 18, 0.88);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.08);
    color: var(--info-soft);
    font-family: var(--font-mono);
    font-size: 12px;
    font-weight: 700;
    cursor: pointer;
    transition: border-color 0.2s ease, color 0.2s ease, box-shadow 0.2s ease, transform 0.15s ease;
    flex: none;
  }

  .legend-btn:hover,
  .legend-btn:focus-visible {
    outline: none;
    color: var(--acc-soft);
    border-color: var(--harmos);
    box-shadow: 0 0 12px rgba(0, 229, 255, 0.28);
    transform: translateY(-1px);
  }

  /* ── bespoke reasons & engraved rationale callout ── */
  .rail-reasons {
    margin: 0;
    padding: 2px 0 0;
    list-style: none;
    display: flex;
    flex-direction: column;
    gap: 7px;
  }

  .rail-reasons li {
    position: relative;
    padding-left: 16px;
    font-size: 12.5px;
    line-height: 1.58;
    color: var(--sc-azure-78);
  }

  .rail-reasons li::before {
    content: "◈";
    position: absolute;
    left: 0;
    top: 0.1em;
    font-size: 9.5px;
    color: var(--acc-soft);
    opacity: 0.85;
  }

  .reasons-toggle {
    align-self: flex-start;
    font: inherit;
    font-family: var(--font-mono);
    font-size: 8.5px;
    font-weight: 700;
    letter-spacing: 0.15em;
    color: var(--acc-soft);
    background: rgba(6, 11, 18, 0.78);
    border: 1px solid rgba(103, 232, 249, 0.26);
    border-radius: 8px;
    cursor: pointer;
    padding: 5px 11px;
    transition: border-color 0.2s ease, color 0.2s ease, box-shadow 0.2s ease;
  }

  .reasons-toggle:hover,
  .reasons-toggle:focus-visible {
    outline: none;
    color: var(--sc-azure-82);
    border-color: var(--harmos);
    box-shadow: 0 0 12px rgba(0, 229, 255, 0.18);
  }

  .verdict-explanation {
    display: flex;
    flex-direction: column;
    gap: 5px;
    margin: 0;
    font-family: var(--font-body);
    font-size: 13.5px;
    line-height: 1.65;
    color: var(--sc-azure-91);
    padding: 13px 16px;
    border: 1px solid rgba(103, 232, 249, 0.2);
    border-left: 2.5px solid var(--harmos);
    background:
      linear-gradient(95deg, rgba(0, 229, 255, 0.08), rgba(0, 229, 255, 0.03) 65%, transparent),
      rgba(3, 6, 11, 0.72);
    border-radius: 0 12px 12px 0;
  }

  .verdict-explanation::before {
    content: "RATIONALE // VERDICT BASIS";
    font-family: var(--font-mono);
    font-size: 7.5px;
    font-weight: 700;
    letter-spacing: 0.2em;
    color: var(--acc-soft);
  }

  /* ── illuminated LED-segment grade ladder capsules ── */
  .ladder-row {
    display: flex;
    gap: 12px;
    flex-wrap: wrap;
    padding-top: 14px;
    border-top: 1px solid rgba(122, 160, 210, 0.13);
  }

  .ladder {
    display: inline-flex;
    align-items: center;
    gap: 9px;
    padding: 7px 12px;
    border-radius: 10px;
    background: rgba(3, 6, 11, 0.78);
    border: 1px solid rgba(122, 160, 210, 0.16);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.04);
    transition: border-color 0.2s ease;
  }

  .ladder:hover {
    border-color: rgba(103, 232, 249, 0.3);
  }

  .ladder-key {
    font-family: var(--font-mono);
    font-size: 8px;
    font-weight: 700;
    letter-spacing: 0.16em;
    color: rgba(148, 182, 226, 0.66);
  }

  .ladder-track {
    display: flex;
    gap: 3px;
  }

  .notch {
    width: 14px;
    height: 5.5px;
    border-radius: 2px;
    background: rgba(122, 160, 210, 0.16);
    transition: background 0.3s ease, box-shadow 0.3s ease;
  }

  .notch.filled {
    background: var(--nc);
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.35),
      0 0 9px color-mix(in srgb, var(--nc) 60%, transparent);
  }

  .ladder-val {
    font-family: var(--font-mono);
    font-size: 8.5px;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
    letter-spacing: 0.12em;
  }

  .sr-only {
    position: absolute;
    width: 1px;
    height: 1px;
    padding: 0;
    margin: -1px;
    overflow: hidden;
    clip: rect(0, 0, 0, 0);
    white-space: nowrap;
    border: 0;
  }

  /* ── security-hatched overturned banner ── */
  .overturned-banner {
    display: flex;
    flex-direction: column;
    gap: 4px;
    font-family: var(--font-mono);
    font-size: 10.5px;
    font-weight: 700;
    letter-spacing: 0.08em;
    line-height: 1.55;
    color: var(--bad-pale);
    padding: 13px 16px;
    border: 1px solid rgba(239, 68, 68, 0.46);
    border-left: 3px solid var(--bad);
    border-radius: 12px;
    background:
      repeating-linear-gradient(
        -45deg,
        rgba(239, 68, 68, 0.06) 0 4px,
        transparent 4px 10px
      ),
      rgba(239, 68, 68, 0.11);
    animation: overturn-in 0.35s ease both;
  }

  .overturned-banner::before {
    content: "⚠ APPEAL OVERRIDE";
    font-size: 7.5px;
    letter-spacing: 0.2em;
    color: var(--bad-soft);
  }

  @keyframes overturn-in {
    from { opacity: 0; transform: translateY(4px); }
    to { opacity: 1; transform: none; }
  }

  /* ── mobile ── */
  @media (max-width: 640px) {
    .vstrip { padding: 15px; border-radius: 18px; }
    .dial-svg { max-width: 280px; }
    .station-label { display: none; }
    .station { padding: 8px 10px; }
    .domain-line { margin-left: 0; }
    .ladder-row { gap: 8px; }
  }

  /* ── reduced motion: the needle jumps to its zone, no sweep theater ── */
  @media (prefers-reduced-motion: reduce) {
    .needle, .needle.sweeping, .needle.settling { animation: none; transform: rotate(var(--to, -90deg)); }
    .zone-arc, .zone-echo, .zone-pip, .readout-chip, .readout-simple.preview, .overturned-banner { animation: none; }
    .zone-echo { opacity: 0; }
  }

  /* reduced-motion guard */
  @media (prefers-reduced-motion: reduce) {
    .scanning .zone-arc { animation: none; }
    .zone-echo.lit { animation: none; }
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }
</style>
