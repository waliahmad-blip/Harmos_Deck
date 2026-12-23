<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // WardConstellation → THE EIGHT MASKS (W7 · batch 8 full replacement)
  // ─────────────────────────────────────────────────────────────────────
  // The Synod bench as eight blank theater masks standing on a bench
  // rail. A ballot LANDS = one mask turns toward the light (rotateY,
  // --silk-2) — the face stays BLANK, because the ballot is blind:
  // you see that a ward has spoken, never how. When all eight have
  // turned, the bench speaks the sealed outcome beneath the rail.
  //
  // No constellation, no stars, no ellipse — the old ward sky is
  // retired. Owns its own keyframes; touches nothing global.
  //
  // Props (unchanged):
  //   votes   — number of ballots landed (0..8)
  //   quorum  — ballots needed (5 in the pilot)
  //   sealed  — bench sealed: masks settle into the outcome color
  //   outcome — "uphold" | "overturn" | null (only meaningful sealed)
  // ═════════════════════════════════════════════════════════════════════
  let { votes = 0, quorum = 5, sealed = false, outcome = null as string | null }:
    { votes?: number; quorum?: number; sealed?: boolean; outcome?: string | null } = $props();

  const WARDS = [
    "WORKER", "RED TEAM", "COMPLIANCE", "REALITY",
    "ARBITER", "SCRIBE", "WITNESS", "WARDEN",
  ];

  const outcomeColor = $derived(
    !sealed ? "var(--harmos)"
    : outcome === "overturn" ? "var(--alert)"
    : outcome === "uphold" ? "var(--seal)" : "var(--amber)");
</script>

<div class="em" aria-label="Review Panel bench: the eight masks" title="See which safeguards are active on this account or group." data-plain-subtitle="1">
  <div class="em-bench" role="img"
       aria-label={`${votes} of ${WARDS.length} blind ballots landed, quorum ${quorum}`}>
    {#each WARDS as w, i (w)}
      <div class="em-seat">
        <!-- the mask turns toward the light when its ballot lands;
             the face stays blank — the vote is never shown -->
        <div class="em-mask" class:turned={i < votes}
             style="--mc:{sealed ? outcomeColor : 'var(--harmos)'}"
             title="{w} — ballot {i < votes ? 'landed' : 'awaited'} (blind)">
          <svg viewBox="0 0 40 52" width="34" height="44" aria-hidden="true">
            <!-- a blank theater face: smooth brow, closed eyes, sealed mouth —
                 deliberately featureless, because the ballot is blind -->
            <path class="em-face"
                  d="M20 3 C31 3 36 12 36 24 C36 39 29 49 20 49 C11 49 4 39 4 24 C4 12 9 3 20 3 Z"
                  fill="none" stroke-width="2"/>
            <path class="em-eye" d="M11 22 Q15 20 18 22" fill="none" stroke-width="1.6" stroke-linecap="round"/>
            <path class="em-eye" d="M22 22 Q25 20 29 22" fill="none" stroke-width="1.6" stroke-linecap="round"/>
            <path class="em-mouth" d="M15 37 Q20 38.5 25 37" fill="none" stroke-width="1.6" stroke-linecap="round"/>
          </svg>
        </div>
        <span class="em-name">{w}</span>
      </div>
    {/each}
    <div class="em-rail" aria-hidden="true"></div>
  </div>

  <div class="em-verdict" style="--mc:{outcomeColor}">
    {#if sealed}
      <span class="em-count">{WARDS.length}/{WARDS.length}</span>
      <span class="em-word">{outcome ? outcome.toUpperCase() : "UNREPORTED"}</span>
    {:else}
      <span class="em-count">{votes}/{WARDS.length}</span>
      <span class="em-word dim">QUORUM {quorum} · BALLOTS BLIND</span>
    {/if}
  </div>
</div>

<style>
  .em { width: 100%; display: flex; flex-direction: column; align-items: center; gap: 14px; }

  /* ── the bench rail ───────────────────────────────────────────────── */
  .em-bench {
    position: relative;
    display: flex; justify-content: center; gap: 14px; flex-wrap: wrap;
    padding: 10px 18px 16px;
    perspective: 700px;             /* the turn needs a stage */
  }
  .em-rail {
    position: absolute; left: 6px; right: 6px; bottom: 6px; height: 3px;
    border-radius: 2px;
    background: linear-gradient(90deg,
      transparent, var(--bz-gold-line, rgb(var(--pal-ffffff) / 0.32)) 12%,
      var(--bz-gold-line, rgb(var(--pal-ffffff) / 0.32)) 88%, transparent);
  }

  .em-seat {
    display: flex; flex-direction: column; align-items: center; gap: 6px;
    position: relative; z-index: 1;
  }
  .em-name { font-size: 8px; letter-spacing: 1.4px; color: var(--dim); }

  /* ── the mask: faces away (edge-on) until its ballot lands ────────── */
  .em-mask {
    transform: rotateY(72deg);       /* standing at profile, unreadable */
    transform-style: preserve-3d;
    transition: transform var(--silk-3, 560ms) var(--silk-out, ease-out);
    opacity: 0.45;
  }
  .em-mask.turned {
    transform: rotateY(0deg);        /* turned toward the light */
    opacity: 1;
  }
  .em-face { stroke: var(--dim); transition: stroke var(--silk-2, 320ms) var(--silk-out, ease-out); }
  .em-eye, .em-mouth { stroke: var(--dim); opacity: 0.6; transition: stroke var(--silk-2, 320ms) var(--silk-out, ease-out); }
  .em-mask.turned .em-face { stroke: var(--mc); }
  .em-mask.turned .em-eye, .em-mask.turned .em-mouth { stroke: var(--mc); opacity: 0.85; }

  /* ── the bench speaks ─────────────────────────────────────────────── */
  .em-verdict {
    display: flex; align-items: baseline; gap: 12px;
    font-family: var(--font-mono);
  }
  .em-count { font-size: 15px; font-weight: 600; color: var(--mc); font-variant-numeric: tabular-nums; }
  .em-word { font-size: 10px; letter-spacing: 2.4px; color: var(--mc); }
  .em-word.dim { color: var(--dim); }

  @media (prefers-reduced-motion: reduce) {
    .em-mask, .em-face, .em-eye, .em-mouth { transition: none; }
  }
</style>
