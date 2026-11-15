<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // VerdictStrip — THE RADAR VERDICT (Ask screen 2/6 · routes/ask/)
  // ─────────────────────────────────────────────────────────────────────
  // The four verdicts as a semicircular instrument dial: USE · CHECK ·
  // DO_NOT_USE · UNKNOWN, left to right as four 45° zones on the rim.
  // A verdict IS an instrument reading — never a decoration.
  //
  // DESIGN FAMILY: obsidian-sapphire canvas, glass-2 panel, Space
  // Grotesk / JetBrains Mono, semantic tokens only (var(--intel),
  // var(--amber), var(--alert), var(--proof)).
  //
  // NEW MOTIF (unique to this strip; replaces the calibration rail):
  // THE RADAR VERDICT — while the pipeline works, the needle sweeps
  // the whole dial and the four zones chase-glow around the rim. When
  // the card lands the needle swings in, HESITATES over the runner-up
  // zone — the hold length is driven by the trust grade, so a shaky
  // verdict visibly hesitates longer — overshoots 4°, then locks dead
  // center while ONE echo ring pulses out of the zone. No rail, no
  // bead, no sweep borrowed from anywhere else in the deck.
  //
  // STATE × TOKEN × GLYPH — the dial's whole vocabulary:
  //   use         · var(--intel)  · ●  · "Looks good. You can use this."
  //   check       · var(--amber)  · ◐  · "Verify the details yourself."
  //   do_not_use  · var(--alert)  · ○  · "This one failed its checks."
  //   unknown     · var(--proof)  · ◌  · "We don't know — and say so."
  //
  // PROPS
  //   card     — the AskCard whose verdict is rendered (null = idle)
  //   phase    — the pipeline phase; drives the needle sweep while busy
  //   compact  — dial + chip only (history rows, share previews)
  //
  // SUB-PARTS (top to bottom)
  //   dial        — rim, engraved ticks, 4 zone arcs, needle, echo ring
  //   stations    — 4 interactive chips under the dial (self-teaching)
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

  // ── RADAR VERDICT — the dial geometry ────────────────────────────
  // Semicircle, four 45° zones in rail order: USE at the far left
  // (180°) … UNKNOWN at the far right (0°). Angles are mathematical
  // (0° = east, counter-clockwise); the needle's CSS rotation is
  // clockwise-from-north, and needleRotate() keeps the two in
  // lockstep. Every arc is traced as a polyline — no SVG arc flags.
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

  /** Zone midpoint — where the echo ring and lock pip sit. */
  function zoneMid(i: number, r: number = DIAL_R): { x: number; y: number } {
    return polar(180 - (i + 0.5) * 45, r);
  }

  /** Needle rotation (CSS deg, clockwise from north) for zone i.
   *  Zone centers land at -67.5°, -22.5°, +22.5°, +67.5°. */
  function needleRotate(i: number): number {
    return (i + 0.5) * 45 - 90;
  }

  /** The hesitation point: the neighbouring zone on the sweep side.
   *  The needle pauses over the runner-up before committing — the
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
  <!-- ── the radar dial ──────────────────────────────────────────── -->
  <div class="dial" role="img"
       aria-label={face ? `Verdict: ${face.label}` : "No verdict yet"}>
    <svg class="dial-svg" viewBox="0 0 200 112" aria-hidden="true">
      <!-- dial bed: outer rim + inner hairline -->
      <path class="dial-rim" d={fullArc(99)} />
      <path class="dial-hairline" d={fullArc(76)} />

      <!-- engraved rim ticks — every 9°, majors at the zone seams -->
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

      <!-- the four verdict zones — 45° arcs on the rim -->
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

      <!-- the needle — keyed so every new verdict restarts the settle -->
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

    <!-- the four stations — interactive chips under the dial.
         Hover (or focus) one and the readout teaches its meaning. -->
    <div class="dial-stations">
      {#each STATIONS as state, i}
        {@const f = VERDICT_FACES[state]}
        <button
          type="button"
          class="station"
          aria-label="{f.label} — {f.simple}"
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
    border-color: rgb(var(--pal-4aeff7) / 0.35);
    box-shadow:
      var(--glass-inner-light),
      0 0 24px rgb(var(--pal-4aeff7) / 0.10),
      var(--shadow-1);
  }

  .vstrip.idle {
    opacity: 0.72;
  }

  /* ── the radar dial ──────────────────────────────────────────────── */
  .dial {
    position: relative;
    margin-bottom: 12px;
  }

  .dial-svg {
    display: block;
    width: min(330px, 92%);
    margin: 0 auto;
    overflow: visible;
  }

  .compact .dial-svg {
    width: 150px;
    margin: 0;
  }

  .dial-rim {
    fill: none;
    stroke: var(--line-strong);
    stroke-width: 1.2;
  }

  .dial-hairline {
    fill: none;
    stroke: var(--line);
    stroke-width: 0.6;
    opacity: 0.7;
  }

  .rim-tick {
    stroke: var(--line);
    stroke-width: 0.8;
  }

  .rim-tick.major {
    stroke: var(--ink-faint);
    stroke-width: 1.1;
  }

  /* ── the verdict zones ─────────────────────────────────────────── */
  .zone-arc {
    fill: none;
    stroke: var(--zone-c);
    stroke-width: 5;
    stroke-linecap: round;
    opacity: 0.26;
    transition: opacity 0.5s ease;
  }

  .zone-arc.lit {
    opacity: 1;
    filter: drop-shadow(0 0 6px var(--zone-c));
  }

  .zone-arc.dimmed {
    opacity: 0.1;
  }

  /* while the pipeline works the zones chase-glow around the rim —
     the dial is live and searching. A chase, not a spinner. */
  .scanning .zone-arc {
    animation: zone-chase 1.6s ease-in-out infinite;
    animation-delay: calc(var(--zone-i) * 0.2s);
  }

  @keyframes zone-chase {
    0%, 100% { opacity: 0.18; }
    50% { opacity: 0.8; }
  }

  /* ── echo ring + lock pip ──────────────────────────────────────── */
  .zone-echo {
    fill: none;
    stroke: var(--zone-c);
    stroke-width: 1;
    opacity: 0;
    transform-box: fill-box;
    transform-origin: center;
  }

  /* one echo, fired once as the needle locks — the dial's signature */
  .zone-echo.lit {
    animation: radar-echo 1.15s ease-out 0.55s both;
  }

  @keyframes radar-echo {
    0% { opacity: 0.9; transform: scale(0.4); }
    100% { opacity: 0; transform: scale(3.4); }
  }

  .zone-pip {
    fill: var(--zone-c);
    opacity: 0;
    transition: opacity 0.4s ease;
  }

  .zone-pip.lit {
    opacity: 1;
    animation: pip-pulse 2.8s ease-in-out 1.2s infinite;
  }

  @keyframes pip-pulse {
    0%, 100% { opacity: 1; }
    50% { opacity: 0.45; }
  }

  /* ── the needle ────────────────────────────────────────────────── */
  .needle {
    transform-box: view-box;
    transform-origin: 100px 104px;
  }

  .needle-line {
    stroke: var(--needle-c, var(--proof));
    stroke-width: 2;
    stroke-linecap: round;
    filter: drop-shadow(0 0 4px var(--needle-c, var(--proof)));
  }

  .needle-tip {
    fill: var(--needle-c, var(--proof));
  }

  .needle.parked {
    transform: rotate(-90deg);
    opacity: 0.35;
    transition: transform 0.6s ease, opacity 0.4s ease;
  }

  /* the sweep — side to side while the pipeline thinks */
  .needle.sweeping {
    animation: radar-sweep 1.6s cubic-bezier(0.45, 0, 0.55, 1)
      infinite alternate;
  }

  @keyframes radar-sweep {
    from { transform: rotate(-76deg); }
    to { transform: rotate(76deg); }
  }

  /* the settle — swing in from the sweep side, HESITATE over the
     runner-up zone (hold length = trust grade, set inline), tiny
     4° overshoot, then lock. The hesitation is the honest part. */
  .needle.settling {
    animation: radar-settle var(--settle-ms, 1200ms)
      cubic-bezier(0.33, 0.9, 0.35, 1) both;
  }

  @keyframes radar-settle {
    0% { transform: rotate(-76deg); }
    42% { transform: rotate(var(--hesitate)); }
    62% { transform: rotate(var(--hesitate)); }
    86% { transform: rotate(calc(var(--to) + 4deg)); }
    100% { transform: rotate(var(--to)); }
  }

  .needle-hub {
    fill: var(--ink-dim);
    stroke: var(--line-strong);
    stroke-width: 1;
  }

  /* ── the stations — chips under the dial ───────────────────────── */
  .dial-stations {
    display: flex;
    justify-content: space-between;
    margin-top: 4px;
    padding: 0 2px;
  }

  .station {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 3px;
    background: none;
    border: none;
    padding: 4px 6px;
    cursor: pointer;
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
    opacity: 0.4;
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
    border-color: rgb(var(--pal-4aeff7) / 0.4);
    color: var(--proof);
  }

  .escalate-flag {
    border-color: rgb(var(--pal-ffb000) / 0.45);
    color: var(--amber);
    animation: escalate-blink 2.4s ease-in-out infinite;
  }

  @keyframes escalate-blink {
    0%, 100% { opacity: 1; }
    50% { opacity: 0.55; }
  }

  .cache-flag {
    border-color: rgb(var(--pal-4aeff7) / 0.25);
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

    .needle-line {
      stroke: CanvasText;
      filter: none;
    }

    .needle-tip {
      fill: CanvasText;
    }

    .rim-tick,
    .rim-tick.major,
    .dial-rim {
      stroke: CanvasText;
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
    border-bottom: 1px dashed rgb(var(--pal-4aeff7) / 0.4);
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

  .vstrip.compact .dial {
    margin-bottom: 8px;
  }

  .vstrip.compact .dial-stations {
    display: none;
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
    border: 1px solid rgb(var(--pal-ff4d5e) / 0.45);
    border-radius: 10px;
    background: var(--alert-dim);
    color: color-mix(in oklch, var(--alert) 85%, var(--ink));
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

  /* ── print: the dial becomes a plain instrument reading ──────────── */
  @media print {
    .vstrip {
      border: 1px solid rgb(var(--pal-888888));
      background: none;
      box-shadow: none;
    }

    .needle {
      animation: none;
    }

    .needle-line {
      filter: none;
    }

    .zone-echo {
      display: none;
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
  /* ── mobile: tighter dial, condensed station labels ──────────────── */
  @media (max-width: 640px) {
    .vstrip {
      padding: 14px 12px 12px;
      border-radius: 14px;
    }

    .vstrip.compact {
      padding: 8px 10px;
    }

    .dial-svg {
      width: min(260px, 100%);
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
    .rim-tick:not(.major) {
      display: none;
    }

    .readout-chip {
      letter-spacing: 0.14em;
    }
  }

  /* ── reduced motion: the instrument goes still, stays readable ──────
     The needle JUMPS to its zone (no sweep, no hesitation theater),
     the echo never fires, the zones stop chasing. The verdict itself
     never hides — only the physics does. */
  @media (prefers-reduced-motion: reduce) {
    .needle {
      animation: none;
    }

    .needle.settling {
      transform: rotate(var(--to));
    }

    .needle.sweeping {
      animation: none;
      opacity: 0.5;
    }

    .zone-arc,
    .zone-echo,
    .zone-pip,
    .station.lit .station-glyph,
    .escalate-flag {
      animation: none;
    }

    .zone-pip.lit {
      opacity: 1;
    }
  }
</style>
