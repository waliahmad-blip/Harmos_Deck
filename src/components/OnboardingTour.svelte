<script lang="ts">
  // OnboardingTour — spotlight walkthrough overlay (blueprint-accurate copy)
  // USPTO Patent #63/915,788
  import { tutorial, TOUR_STEPS, nextStep, prevStep, endTour } from "../lib/tutorial.svelte";

  let rect = $state<{ top: number; left: number; width: number; height: number } | null>(null);
  let cardPos = $state<{ top: number; left: number }>({ top: 12, left: 12 });

  $effect(() => {
    if (!tutorial.active) { rect = null; return; }
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;

    const locate = (attempt: number) => {
      if (cancelled) return;
      const sel = TOUR_STEPS[tutorial.step].target;
      const el = document.querySelector(sel);
      if (!el) {
        rect = null;
        // Target not in the DOM yet (route transition, lazy mount). Retry
        // for ~3s, then stay in centered-fallback mode. The card renders
        // regardless — the tour can NEVER go invisible-stuck again.
        if (attempt < 12) timer = setTimeout(() => locate(attempt + 1), 250);
        return;
      }
      const r = el.getBoundingClientRect();
      rect = { top: r.top, left: r.left, width: r.width, height: r.height };

      // Smart flip: place below the target if there's room, above if not,
      // top-clamp if neither fits. Card estimated at ~200px tall.
      const CARD_EST = 200;
      const GAP = 14;
      const below = r.top + r.height + GAP;
      const above = r.top - CARD_EST - GAP;
      let top: number;
      if (below + CARD_EST < window.innerHeight) {
        top = below;             // fits below the target
      } else if (above > 0) {
        top = above;             // flip above the target
      } else {
        top = 12;                // clamp to viewport top
      }

      // Horizontal: center on the target, clamp to viewport edges
      const cardW = 360;
      let left = r.left + (r.width / 2) - (cardW / 2);
      left = Math.max(12, Math.min(left, window.innerWidth - cardW - 12));

      cardPos = { top, left };
    };

    locate(0);
    return () => { cancelled = true; if (timer) clearTimeout(timer); };
  });

  function onKey(e: KeyboardEvent) {
    if (!tutorial.active) return;
    if (e.key === "Escape") endTour();
    if (e.key === "ArrowRight" || e.key === "Enter") nextStep();
    if (e.key === "ArrowLeft") prevStep();
  }
</script>

<svelte:window onkeydown={onKey} />

{#if tutorial.active}
  <!-- dim — cutout ring only when the step target resolved -->
  <div class="dim" onclick={endTour} aria-hidden="true">
    {#if rect}
      <div class="cut" style="top:{rect.top - 6}px; left:{rect.left - 6}px; width:{rect.width + 12}px; height:{rect.height + 12}px"></div>
    {/if}
  </div>

  <!-- card — ALWAYS renders while the tour is active. No target rect
       (route transition / lazy mount) → centered fallback, never stuck. -->
  <div
    class="card hud-panel hud-in"
    class:centered={!rect}
    style={rect ? `top:${cardPos.top}px; left:${cardPos.left}px` : ""}
    role="dialog"
    aria-label="Tutorial"
  >
    <div class="hud-head">
      <span class="hud-title">{TOUR_STEPS[tutorial.step].title}</span>
      <span class="hud-rule"></span>
      <span class="badge badge-proof">{tutorial.step + 1}/{TOUR_STEPS.length}</span>
    </div>
    <p class="body">{TOUR_STEPS[tutorial.step].body}</p>
    <div class="row">
      <button class="btn-ghost btn-sm" onclick={endTour}>EXIT</button>
      <div class="grow"></div>
      <button class="btn-ghost btn-sm" disabled={tutorial.step === 0} onclick={prevStep}>◀ BACK</button>
      <button class="btn-primary btn-sm" onclick={nextStep}>
        {tutorial.step === TOUR_STEPS.length - 1 ? "FINISH" : "NEXT ▶"}
      </button>
    </div>
  </div>
{/if}

<style>
  .dim {
    position: fixed;
    inset: 0;
    z-index: 90;
    background: rgba(6, 10, 14, 0.82);
  }
  .cut {
    position: fixed;
    border-radius: 6px;
    box-shadow: 0 0 0 2px var(--intel), 0 0 40px rgba(98, 241, 102, 0.35);
    pointer-events: none;
  }
  .card {
    position: fixed;
    z-index: 95;
    width: min(360px, calc(100vw - 24px));
    max-height: calc(100vh - 40px);
    overflow-y: auto;
    font-family: var(--font-display);
  }
  .card p {
    font-size: 13px;
    line-height: 1.65;
    color: var(--ink-dim);
    margin: 0 0 14px;
  }
  .card.centered {
    top: 50%;
    left: 50%;
    transform: translate(-50%, -50%);
  }
  .grow { flex: 1; }
</style>
