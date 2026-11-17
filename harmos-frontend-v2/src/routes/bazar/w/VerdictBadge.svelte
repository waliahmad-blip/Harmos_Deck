<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // VerdictBadge → THE EMBOSSER (W6 · batch 8 full replacement)
  // ─────────────────────────────────────────────────────────────────────
  // The verdict, pressed: a square brass blank that starts FLAT and
  // embosses RAISED — the face lifts out of the metal (shadow shifts
  // from inset to outset, the score counts up as it rises), then the
  // press settles: one small overshoot (scale 1.04 → 1, silk-spring).
  //
  // A raised seal you could feel with a thumb — not a stamped ring,
  // not a hex. The old slam-and-sweep vocabulary is retired.
  //
  // Used wherever trust is displayed — passports, listings, roster,
  // court. Owns its own keyframes; touches nothing global.
  // Props (unchanged): score, label, size, stamp.
  // ═════════════════════════════════════════════════════════════════════
  import { verdictColor } from "../../../lib/bazar.svelte";

  let { score = null as number | null, label = "", size = 84, stamp = true }:
    { score?: number | null; label?: string; size?: number; stamp?: boolean } = $props();

  const color = $derived(verdictColor(score));
  const shown = $state({ n: 0 });

  $effect(() => {
    const target = typeof score === "number" ? score : null;
    if (target === null) { shown.n = -1; return; }
    let raf = 0;
    const t0 = performance.now();
    const tick = (t: number) => {
      const p = Math.min(1, (t - t0) / 900);
      shown.n = Math.round(target * (1 - Math.pow(1 - p, 3)));
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  });
</script>

<div class="emb" class:stamp style="--vc:{color}; --vs:{size}px" role="img"
     aria-label={label || `Verdict ${score ?? "unknown"}`}>
  <!-- the blank: clipped corners like a cut brass plate -->
  <div class="emb-blank">
    <div class="emb-face">
      {#if shown.n >= 0}
        <span class="emb-num">{shown.n}</span>
      {:else}
        <span class="emb-num dim">?</span>
      {/if}
      {#if label}<span class="emb-label">{label}</span>{/if}
    </div>
    <!-- the raised rim the press leaves behind -->
    <div class="emb-rim" aria-hidden="true"></div>
  </div>
</div>

<style>
  .emb { position: relative; width: var(--vs); height: var(--vs); display: inline-block; }

  /* the blank: square with nicked corners — cut metal, not a polygon badge */
  .emb-blank {
    position: absolute; inset: 0;
    clip-path: polygon(0 10%, 10% 0, 90% 0, 100% 10%, 100% 90%, 90% 100%, 10% 100%, 0 90%);
    background:
      linear-gradient(160deg, rgb(var(--pal-ffffff) / 0.06), transparent 40%),
      color-mix(in srgb, var(--vc) 10%, rgb(var(--pal-0a0c10) / 0.9));
    display: flex; align-items: center; justify-content: center;
    /* flat at rest: inset shadow only — the press has not yet come down */
    box-shadow: inset 0 2px 8px rgb(var(--pal-000000) / 0.6);
    transition: box-shadow var(--silk-3, 560ms) var(--silk-out, ease-out);
  }
  /* after the press: the face stands RAISED — outset shadow arrives */
  .emb.stamp .emb-blank {
    box-shadow:
      inset 0 1px 0 rgb(var(--pal-ffffff) / 0.08),
      0 3px 0 color-mix(in srgb, var(--vc) 40%, rgb(var(--pal-000000) / 0.7)),
      0 8px 22px rgb(var(--pal-000000) / 0.55);
    animation: emb-settle var(--silk-2, 320ms) var(--silk-spring, ease) both;
  }
  /* the press settle: one small overshoot, never twice */
  @keyframes emb-settle {
    0% { transform: scale(1.04); }
    100% { transform: scale(1); }
  }

  /* the rim the press leaves: a hairline border in the verdict's color */
  .emb-rim {
    position: absolute; inset: 5px; pointer-events: none;
    clip-path: polygon(0 12%, 12% 0, 88% 0, 100% 12%, 100% 88%, 88% 100%, 12% 100%, 0 88%);
    border: 1.5px solid var(--vc);
    opacity: 0.55;
    transition: opacity var(--silk-2, 320ms) var(--silk-out, ease-out);
  }
  .emb.stamp .emb-rim { opacity: 0.95; }

  .emb-face {
    position: relative; z-index: 1;
    display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 2px;
  }
  .emb-num {
    font-family: var(--font-mono);
    font-size: calc(var(--vs) * 0.36); font-weight: 600;
    color: var(--vc); line-height: 1;
    /* incised at rest; the color deepens, never a glow halo */
    text-shadow: 0 1px 0 rgb(var(--pal-000000) / 0.65);
  }
  .emb-num.dim { color: var(--dim); }
  .emb-label {
    font-size: calc(var(--vs) * 0.085); letter-spacing: 1.8px;
    color: var(--dim); text-transform: uppercase;
  }

  @media (prefers-reduced-motion: reduce) {
    .emb.stamp .emb-blank { animation: none; }
    .emb-blank, .emb-rim { transition: none; }
  }
</style>
