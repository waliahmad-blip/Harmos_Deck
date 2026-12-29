<script lang="ts">
  import { onMount } from "svelte";
  import { HARMOS_GUIDE_TOPICS, HARMOS_TOUR_STEPS, type GuideTopic } from "../lib/guideContent";

  let isOpen = $state(false);
  let tourActive = $state(false);
  let tourIndex = $state(0);
  let showMath = $state(false);
  let gazeEnabled = $state(true);
  let activeTopicId = $state<string>("soundness");
  let gazeHint = $state<string | null>(null);
  let dwellProgress = $state(0);

  const activeTopic = $derived<GuideTopic>(
    HARMOS_GUIDE_TOPICS.find((t) => t.id === activeTopicId) ?? HARMOS_GUIDE_TOPICS[0]
  );

  const currentStep = $derived(HARMOS_TOUR_STEPS[tourIndex] ?? HARMOS_TOUR_STEPS[0]);
  const tourPct = $derived(((tourIndex + 1) / HARMOS_TOUR_STEPS.length) * 100);

  function clearSpotlight() {
    if (typeof document === "undefined") return;
    document.querySelectorAll("[data-guide-active]").forEach((el) => {
      el.removeAttribute("data-guide-active");
    });
  }

  function highlightTopic(id: string, shouldScroll = false) {
    if (typeof document === "undefined") return;
    clearSpotlight();
    const target = document.querySelector(`[data-guide="${id}"]`) as HTMLElement | null;
    if (target) {
      target.setAttribute("data-guide-active", "true");
      if (shouldScroll) {
        target.scrollIntoView({ behavior: "smooth", block: "center" });
      }
    }
  }

  function openTopic(id: string, isTour = false) {
    activeTopicId = id;
    tourActive = isTour;
    isOpen = true;
    highlightTopic(id, isTour);
  }

  function startTour() {
    tourIndex = 0;
    showMath = false;
    activeTopicId = HARMOS_TOUR_STEPS[0].targetTopicId;
    tourActive = true;
    isOpen = true;
    highlightTopic(activeTopicId, true);
  }

  function nextTour() {
    if (tourIndex < HARMOS_TOUR_STEPS.length - 1) {
      tourIndex += 1;
      activeTopicId = HARMOS_TOUR_STEPS[tourIndex].targetTopicId;
      highlightTopic(activeTopicId, true);
    } else {
      closeGuide();
      try {
        localStorage.setItem("harmos_guide_seen", "1");
      } catch {}
    }
  }

  function prevTour() {
    if (tourIndex > 0) {
      tourIndex -= 1;
      activeTopicId = HARMOS_TOUR_STEPS[tourIndex].targetTopicId;
      highlightTopic(activeTopicId, true);
    }
  }

  function closeGuide() {
    isOpen = false;
    tourActive = false;
    clearSpotlight();
  }

  onMount(() => {
    let dwellTimer: ReturnType<typeof setTimeout> | null = null;
    let rafId: number | null = null;
    let lastTarget: string | null = null;

    const resetDwell = () => {
      if (dwellTimer) clearTimeout(dwellTimer);
      if (rafId) cancelAnimationFrame(rafId);
      dwellTimer = null;
      rafId = null;
      dwellProgress = 0;
    };

    const onPointerOver = (ev: PointerEvent) => {
      if (!gazeEnabled || tourActive || ev.pointerType !== "mouse") return;
      const el = (ev.target as HTMLElement | null)?.closest?.("[data-guide]");
      const id = el?.getAttribute("data-guide") ?? null;
      if (!id || id === lastTarget) return;
      lastTarget = id;
      resetDwell();

      const started = performance.now();
      const DURATION = 550;
      const tick = (now: number) => {
        const pct = Math.min(100, ((now - started) / DURATION) * 100);
        dwellProgress = pct;
        if (pct < 100) {
          rafId = requestAnimationFrame(tick);
        }
      };
      rafId = requestAnimationFrame(tick);

      dwellTimer = setTimeout(() => {
        const match = HARMOS_GUIDE_TOPICS.find((t) => t.id === id);
        if (match) {
          activeTopicId = match.id;
          gazeHint = match.title;
          dwellProgress = 100;
        }
      }, DURATION);
    };

    const onPointerOut = () => {
      resetDwell();
      lastTarget = null;
    };

    const onKeyDown = (ev: KeyboardEvent) => {
      const tag = (ev.target as HTMLElement | null)?.tagName?.toLowerCase();
      if (tag === "input" || tag === "textarea" || tag === "select") return;
      if (ev.key === "Escape" && isOpen) {
        closeGuide();
      } else if (ev.key.toLowerCase() === "g" && !ev.metaKey && !ev.ctrlKey && !ev.altKey) {
        if (isOpen) closeGuide();
        else openTopic(activeTopicId, false);
      } else if (tourActive && isOpen && ev.key === "ArrowRight") {
        nextTour();
      } else if (tourActive && isOpen && ev.key === "ArrowLeft") {
        prevTour();
      }
    };

    document.addEventListener("pointerover", onPointerOver, { passive: true });
    document.addEventListener("pointerout", onPointerOut, { passive: true });
    window.addEventListener("keydown", onKeyDown);

    return () => {
      resetDwell();
      clearSpotlight();
      document.removeEventListener("pointerover", onPointerOver);
      document.removeEventListener("pointerout", onPointerOut);
      window.removeEventListener("keydown", onKeyDown);
    };
  });
</script>

<!-- Floating Guide Dock -->
<div class="hg-dock" role="region" aria-label="Harmos interactive guide">
  {#if gazeHint && !isOpen && gazeEnabled}
    <button
      type="button"
      class="hg-hint"
      onclick={() => openTopic(activeTopicId, false)}
    >
      <span class="hg-pulse" aria-hidden="true"></span>
      <span>Explain: <strong>{gazeHint}</strong></span>
      <span class="hg-key mono">G</span>
    </button>
  {/if}

  <button
    type="button"
    class="hg-fab"
    onclick={() => (isOpen ? closeGuide() : openTopic(activeTopicId, false))}
    aria-expanded={isOpen}
    aria-label="Open Harmos Guide (shortcut G)"
  >
    <span class="hg-orb-wrap" aria-hidden="true">
      <span class="hg-orb"></span>
      {#if dwellProgress > 0 && dwellProgress < 100}
        <svg class="hg-dwell-ring" viewBox="0 0 24 24">
          <circle
            cx="12"
            cy="12"
            r="10"
            fill="none"
            stroke-width="2"
            stroke-dasharray="62.8"
            stroke-dashoffset={62.8 - (62.8 * dwellProgress) / 100}
          />
        </svg>
      {/if}
    </span>
    <span class="hg-fab-label">{isOpen ? "Close" : "Guide"}</span>
  </button>
</div>

{#if isOpen}
  <div class="hg-backdrop" onclick={closeGuide} aria-hidden="true"></div>
  <aside class="hg-sheet" role="dialog" aria-modal="false" aria-label="Harmos interactive guide">
    {#if tourActive}
      <div class="hg-progress-rail" aria-hidden="true">
        <div class="hg-progress-fill" style={`width: ${tourPct}%`}></div>
      </div>
    {/if}

    <div class="hg-head">
      <div>
        <div class="hg-kicker mono">
          HARMOS GUIDE · {tourActive ? `TOUR ${currentStep.stepLabel}` : "REAL-WORLD VIEW"}
        </div>
        <h3 class="hg-title">{tourActive ? currentStep.title : activeTopic.title}</h3>
      </div>
      <button type="button" class="hg-close" onclick={closeGuide} aria-label="Close guide">x</button>
    </div>

    <div class="hg-tabs" role="tablist" aria-label="Guide topics">
      {#each HARMOS_GUIDE_TOPICS as topic}
        <button
          type="button"
          role="tab"
          class="hg-tab"
          class:active={topic.id === activeTopic.id}
          aria-selected={topic.id === activeTopic.id}
          onclick={() => {
            tourActive = false;
            activeTopicId = topic.id;
            highlightTopic(topic.id, true);
          }}
        >
          {topic.title}
        </button>
      {/each}
    </div>

    <div class="hg-analogy">{activeTopic.analogy}</div>
    <p class="hg-plain">{tourActive ? currentStep.body : activeTopic.plain}</p>

    <div class="hg-scenarios">
      <div class="hg-sub mono">REAL-WORLD USE CASES</div>
      {#each activeTopic.scenarios as item, idx}
        <article class="hg-scenario" style={`animation-delay: ${idx * 55}ms`}>
          <div class="hg-scenario-top">
            <strong>{item.sector}</strong>
            <span class="hg-outcome mono">{item.outcome}</span>
          </div>
          <p>{item.example}</p>
        </article>
      {/each}
    </div>

    <div class="hg-math-wrap">
      <button type="button" class="hg-math-btn" onclick={() => (showMath = !showMath)}>
        {showMath ? "Hide technical proof details" : "Show the math"}
      </button>
      {#if showMath}
        <p class="hg-math mono">{activeTopic.math}</p>
      {/if}
    </div>

    <div class="hg-foot">
      <label class="hg-toggle">
        <input type="checkbox" bind:checked={gazeEnabled} />
        <span>Gaze hints</span>
      </label>

      {#if tourActive}
        <div class="hg-tour-nav">
          <button type="button" class="hg-btn" onclick={prevTour} disabled={tourIndex === 0}>Back</button>
          <button type="button" class="hg-btn primary" onclick={nextTour}>
            {tourIndex < HARMOS_TOUR_STEPS.length - 1 ? "Next" : "Finish"}
          </button>
        </div>
      {:else}
        <button type="button" class="hg-btn primary" onclick={startTour}>Start 4-step tour</button>
      {/if}
    </div>
  </aside>
{/if}

<style>
  .hg-dock {
    position: fixed;
    right: max(16px, env(safe-area-inset-right));
    bottom: max(16px, env(safe-area-inset-bottom));
    z-index: 95;
    display: flex;
    align-items: center;
    gap: 10px;
  }

  .hg-hint {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    min-height: 42px;
    padding: 8px 12px 8px 14px;
    border-radius: 999px;
    border: 1px solid rgb(var(--pal-00e5ff) / 0.45);
    background: rgb(var(--pal-0a101d) / 0.94);
    color: rgb(var(--pal-e6edf4));
    font-size: 12px;
    cursor: pointer;
    box-shadow: 0 10px 28px rgb(var(--pal-000000) / 0.38);
    animation: hg-spring-in 0.32s cubic-bezier(0.22, 1, 0.36, 1);
  }

  .hg-key {
    font-size: 10px;
    padding: 2px 6px;
    border-radius: 4px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.35);
    opacity: 0.8;
  }

  .hg-fab {
    display: inline-flex;
    align-items: center;
    gap: 9px;
    min-height: 46px;
    padding: 10px 18px 10px 14px;
    border-radius: 999px;
    border: 1px solid rgb(var(--pal-00e5ff) / 0.55);
    background: rgb(var(--pal-0a101d) / 0.96);
    color: rgb(var(--pal-e6edf4));
    font-size: 13px;
    font-weight: 600;
    letter-spacing: 0.04em;
    cursor: pointer;
    box-shadow: 0 12px 32px rgb(var(--pal-000000) / 0.44);
    transition: transform 0.18s cubic-bezier(0.22, 1, 0.36, 1), border-color 0.18s ease;
  }

  .hg-fab:hover {
    transform: translateY(-2px) scale(1.02);
    border-color: rgb(var(--pal-00e5ff));
  }

  .hg-fab:active {
    transform: scale(0.97);
  }

  .hg-orb-wrap {
    position: relative;
    width: 18px;
    height: 18px;
    display: grid;
    place-items: center;
  }

  .hg-dwell-ring {
    position: absolute;
    inset: -3px;
    width: 24px;
    height: 24px;
    transform: rotate(-90deg);
  }

  .hg-dwell-ring circle {
    stroke: rgb(var(--pal-00e5ff));
  }

  .hg-orb,
  .hg-pulse {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: rgb(var(--pal-00e5ff));
    box-shadow: 0 0 12px rgb(var(--pal-00e5ff) / 0.8);
    animation: hg-breathe 2.4s ease-in-out infinite;
  }

  .hg-backdrop {
    position: fixed;
    inset: 0;
    z-index: 96;
    background: rgb(var(--pal-000000) / 0.38);
    backdrop-filter: blur(2px);
    animation: hg-fade 0.2s ease-out;
  }

  .hg-sheet {
    position: fixed;
    right: max(16px, env(safe-area-inset-right));
    bottom: calc(max(16px, env(safe-area-inset-bottom)) + 58px);
    z-index: 97;
    width: min(440px, calc(100vw - 32px));
    max-height: min(82vh, 690px);
    overflow-y: auto;
    padding: 18px;
    border-radius: 18px;
    border: 1px solid rgb(var(--pal-00e5ff) / 0.38);
    background: rgb(var(--pal-0a101d) / 0.98);
    color: rgb(var(--pal-e6edf4));
    box-shadow: 0 22px 54px rgb(var(--pal-000000) / 0.56);
    animation: hg-spring-in 0.28s cubic-bezier(0.22, 1, 0.36, 1);
  }

  :global([data-theme="light"]) .hg-sheet,
  :global([data-theme="light"]) .hg-fab,
  :global([data-theme="light"]) .hg-hint {
    background: rgb(var(--pal-ffffff) / 0.98);
    color: rgb(var(--pal-0f172a));
    border-color: rgb(var(--pal-0f172a) / 0.24);
    box-shadow: 0 14px 36px rgb(var(--pal-0f172a) / 0.16);
  }

  .hg-progress-rail {
    height: 3px;
    border-radius: 999px;
    background: rgb(var(--pal-94a3b8) / 0.22);
    margin: -4px 0 14px;
    overflow: hidden;
  }

  .hg-progress-fill {
    height: 100%;
    border-radius: 999px;
    background: rgb(var(--pal-00e5ff));
    transition: width 0.35s cubic-bezier(0.22, 1, 0.36, 1);
  }

  .hg-head {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 12px;
    margin-bottom: 12px;
  }

  .hg-kicker {
    font-size: 10px;
    letter-spacing: 0.14em;
    color: rgb(var(--pal-00e5ff));
    font-weight: 700;
  }

  :global([data-theme="light"]) .hg-kicker {
    color: rgb(var(--pal-0369a1));
  }

  .hg-title {
    margin: 4px 0 0;
    font-size: 19px;
    font-weight: 700;
  }

  .hg-close {
    min-width: 34px;
    min-height: 34px;
    border-radius: 8px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.3);
    background: transparent;
    color: inherit;
    cursor: pointer;
    font-size: 15px;
  }

  .hg-tabs {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin-bottom: 12px;
  }

  .hg-tab {
    padding: 5px 10px;
    border-radius: 999px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.28);
    background: transparent;
    color: inherit;
    font-size: 11px;
    cursor: pointer;
    opacity: 0.78;
    transition: opacity 0.15s ease, border-color 0.15s ease, background 0.15s ease;
  }

  .hg-tab.active {
    opacity: 1;
    border-color: rgb(var(--pal-00e5ff));
    background: rgb(var(--pal-00e5ff) / 0.14);
    font-weight: 600;
  }

  .hg-analogy {
    font-size: 12.5px;
    font-weight: 600;
    padding: 8px 11px;
    border-left: 3px solid rgb(var(--pal-00e5ff));
    background: rgb(var(--pal-00e5ff) / 0.08);
    border-radius: 0 8px 8px 0;
    margin-bottom: 10px;
  }

  .hg-plain {
    margin: 0 0 12px;
    font-size: 13.5px;
    line-height: 1.56;
  }

  .hg-scenarios {
    display: grid;
    gap: 8px;
    margin-bottom: 12px;
  }

  .hg-sub {
    font-size: 10px;
    letter-spacing: 0.14em;
    opacity: 0.72;
    font-weight: 700;
  }

  .hg-scenario {
    padding: 10px 12px;
    border-radius: 10px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.22);
    background: rgb(var(--pal-94a3b8) / 0.06);
    animation: hg-card-in 0.28s ease-out both;
  }

  .hg-scenario-top {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 8px;
    flex-wrap: wrap;
    margin-bottom: 3px;
    font-size: 12.5px;
  }

  .hg-outcome {
    font-size: 10px;
    opacity: 0.78;
    text-transform: uppercase;
    letter-spacing: 0.06em;
  }

  .hg-scenario p {
    margin: 0;
    font-size: 12px;
    line-height: 1.45;
    opacity: 0.9;
  }

  .hg-math-wrap {
    margin-bottom: 12px;
  }

  .hg-math-btn {
    padding: 6px 10px;
    border-radius: 8px;
    border: 1px dashed rgb(var(--pal-94a3b8) / 0.45);
    background: transparent;
    color: inherit;
    font-size: 12px;
    cursor: pointer;
  }

  .hg-math {
    margin: 8px 0 0;
    padding: 9px 11px;
    border-radius: 8px;
    background: rgb(var(--pal-94a3b8) / 0.09);
    font-size: 11.5px;
    line-height: 1.5;
  }

  .hg-foot {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    padding-top: 10px;
    border-top: 1px solid rgb(var(--pal-94a3b8) / 0.2);
  }

  .hg-toggle {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 12px;
    cursor: pointer;
  }

  .hg-tour-nav {
    display: flex;
    gap: 6px;
  }

  .hg-btn {
    min-height: 36px;
    padding: 6px 12px;
    border-radius: 8px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.35);
    background: transparent;
    color: inherit;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
  }

  .hg-btn.primary {
    border-color: rgb(var(--pal-00e5ff));
    background: rgb(var(--pal-00e5ff) / 0.16);
  }

  .hg-btn:disabled {
    opacity: 0.4;
    cursor: not-allowed;
  }

  @media (max-width: 768px) {
    .hg-sheet {
      left: 0;
      right: 0;
      bottom: 0;
      width: 100%;
      max-height: 78vh;
      border-radius: 20px 20px 0 0;
      padding-bottom: calc(20px + env(safe-area-inset-bottom));
    }

    .hg-hint {
      display: none;
    }
  }

  @keyframes hg-breathe {
    0%, 100% { transform: scale(1); opacity: 0.9; }
    50% { transform: scale(1.2); opacity: 1; }
  }

  @keyframes hg-spring-in {
    from { opacity: 0; transform: translateY(14px) scale(0.98); }
    to { opacity: 1; transform: translateY(0) scale(1); }
  }

  @keyframes hg-card-in {
    from { opacity: 0; transform: translateY(6px); }
    to { opacity: 1; transform: translateY(0); }
  }

  @keyframes hg-fade {
    from { opacity: 0; }
    to { opacity: 1; }
  }

  @media (prefers-reduced-motion: reduce) {
    .hg-orb, .hg-pulse, .hg-hint, .hg-sheet, .hg-scenario, .hg-backdrop { animation: none; }
  }
</style>
