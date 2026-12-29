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

  const activeTopic = $derived<GuideTopic>(
    HARMOS_GUIDE_TOPICS.find((t) => t.id === activeTopicId) ?? HARMOS_GUIDE_TOPICS[0]
  );

  const currentStep = $derived(HARMOS_TOUR_STEPS[tourIndex] ?? HARMOS_TOUR_STEPS[0]);

  function openTopic(id: string, isTour = false) {
    activeTopicId = id;
    tourActive = isTour;
    isOpen = true;
  }

  function startTour() {
    tourIndex = 0;
    showMath = false;
    activeTopicId = HARMOS_TOUR_STEPS[0].targetTopicId;
    tourActive = true;
    isOpen = true;
  }

  function nextTour() {
    if (tourIndex < HARMOS_TOUR_STEPS.length - 1) {
      tourIndex += 1;
      activeTopicId = HARMOS_TOUR_STEPS[tourIndex].targetTopicId;
    } else {
      tourActive = false;
      isOpen = false;
      try {
        localStorage.setItem("harmos_guide_seen", "1");
      } catch {}
    }
  }

  function prevTour() {
    if (tourIndex > 0) {
      tourIndex -= 1;
      activeTopicId = HARMOS_TOUR_STEPS[tourIndex].targetTopicId;
    }
  }

  function closeGuide() {
    isOpen = false;
    tourActive = false;
  }

  onMount(() => {
    let dwellTimer: ReturnType<typeof setTimeout> | null = null;
    let lastTarget: string | null = null;

    const onPointerOver = (ev: PointerEvent) => {
      if (!gazeEnabled || tourActive || ev.pointerType !== "mouse") return;
      const el = (ev.target as HTMLElement | null)?.closest?.("[data-guide]");
      const id = el?.getAttribute("data-guide") ?? null;
      if (!id || id === lastTarget) return;
      lastTarget = id;
      if (dwellTimer) clearTimeout(dwellTimer);
      dwellTimer = setTimeout(() => {
        const match = HARMOS_GUIDE_TOPICS.find((t) => t.id === id);
        if (match) {
          activeTopicId = match.id;
          gazeHint = match.title;
        }
      }, 550);
    };

    const onPointerOut = () => {
      if (dwellTimer) clearTimeout(dwellTimer);
      lastTarget = null;
    };

    const onKeyDown = (ev: KeyboardEvent) => {
      if (ev.key === "Escape" && isOpen) closeGuide();
    };

    document.addEventListener("pointerover", onPointerOver, { passive: true });
    document.addEventListener("pointerout", onPointerOut, { passive: true });
    window.addEventListener("keydown", onKeyDown);

    return () => {
      if (dwellTimer) clearTimeout(dwellTimer);
      document.removeEventListener("pointerover", onPointerOver);
      document.removeEventListener("pointerout", onPointerOut);
      window.removeEventListener("keydown", onKeyDown);
    };
  });
</script>

<!-- Floating Guide Trigger (bottom-right safe-area aware) -->
<div class="hg-dock" role="region" aria-label="Harmos plain-English guide">
  {#if gazeHint && !isOpen && gazeEnabled}
    <button
      type="button"
      class="hg-hint"
      onclick={() => openTopic(activeTopicId, false)}
    >
      <span class="hg-pulse" aria-hidden="true"></span>
      <span>Explain: {gazeHint}</span>
    </button>
  {/if}

  <button
    type="button"
    class="hg-fab"
    onclick={() => (isOpen ? closeGuide() : openTopic(activeTopicId, false))}
    aria-expanded={isOpen}
    aria-label="Open Harmos Guide"
  >
    <span class="hg-orb" aria-hidden="true"></span>
    <span class="hg-fab-label">{isOpen ? "Close" : "Guide"}</span>
  </button>
</div>

{#if isOpen}
  <div class="hg-backdrop" onclick={closeGuide} aria-hidden="true"></div>
  <aside class="hg-sheet" role="dialog" aria-modal="false" aria-label="Harmos interactive guide">
    <div class="hg-head">
      <div>
        <div class="hg-kicker">HARMOS GUIDE · {tourActive ? currentStep.stepLabel : "REAL-WORLD VIEW"}</div>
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
          }}
        >
          {topic.title}
        </button>
      {/each}
    </div>

    <p class="hg-plain">{tourActive ? currentStep.body : activeTopic.plain}</p>

    <div class="hg-scenarios">
      <div class="hg-sub">REAL-WORLD USE</div>
      {#each activeTopic.scenarios as item}
        <div class="hg-scenario">
          <strong>{item.sector}</strong>
          <span>{item.example}</span>
        </div>
      {/each}
    </div>

    <div class="hg-math-wrap">
      <button type="button" class="hg-math-btn" onclick={() => (showMath = !showMath)}>
        {showMath ? "Hide technical details" : "Show the math"}
      </button>
      {#if showMath}
        <p class="hg-math mono">{activeTopic.math}</p>
      {/if}
    </div>

    <div class="hg-foot">
      <label class="hg-toggle">
        <input type="checkbox" bind:checked={gazeEnabled} />
        <span>Hover hints</span>
      </label>

      {#if tourActive}
        <div class="hg-tour-nav">
          <button type="button" class="hg-btn" onclick={prevTour} disabled={tourIndex === 0}>Back</button>
          <button type="button" class="hg-btn primary" onclick={nextTour}>
            {tourIndex < HARMOS_TOUR_STEPS.length - 1 ? "Next" : "Done"}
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
    min-height: 40px;
    padding: 8px 14px;
    border-radius: 999px;
    border: 1px solid rgb(var(--pal-00e5ff) / 0.45);
    background: rgb(var(--pal-0a101d) / 0.94);
    color: rgb(var(--pal-e6edf4));
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
    box-shadow: 0 8px 24px rgb(var(--pal-000000) / 0.35);
    animation: hg-slide-in 0.28s ease-out;
  }

  .hg-fab {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    min-height: 46px;
    padding: 10px 16px;
    border-radius: 999px;
    border: 1px solid rgb(var(--pal-00e5ff) / 0.55);
    background: rgb(var(--pal-0a101d) / 0.96);
    color: rgb(var(--pal-e6edf4));
    font-size: 13px;
    font-weight: 600;
    letter-spacing: 0.04em;
    cursor: pointer;
    box-shadow: 0 10px 28px rgb(var(--pal-000000) / 0.42);
    transition: transform 0.16s ease, border-color 0.16s ease;
  }

  .hg-fab:hover {
    transform: translateY(-2px);
    border-color: rgb(var(--pal-00e5ff));
  }

  .hg-orb,
  .hg-pulse {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: rgb(var(--pal-00e5ff));
    box-shadow: 0 0 10px rgb(var(--pal-00e5ff) / 0.75);
    animation: hg-breathe 2.4s ease-in-out infinite;
  }

  .hg-backdrop {
    position: fixed;
    inset: 0;
    z-index: 96;
    background: rgb(var(--pal-000000) / 0.4);
    backdrop-filter: blur(2px);
  }

  .hg-sheet {
    position: fixed;
    right: max(16px, env(safe-area-inset-right));
    bottom: calc(max(16px, env(safe-area-inset-bottom)) + 58px);
    z-index: 97;
    width: min(410px, calc(100vw - 32px));
    max-height: min(78vh, 620px);
    overflow-y: auto;
    padding: 18px;
    border-radius: 16px;
    border: 1px solid rgb(var(--pal-00e5ff) / 0.35);
    background: rgb(var(--pal-0a101d) / 0.98);
    color: rgb(var(--pal-e6edf4));
    box-shadow: 0 18px 48px rgb(var(--pal-000000) / 0.55);
    animation: hg-slide-in 0.24s ease-out;
  }

  :global([data-theme="light"]) .hg-sheet,
  :global([data-theme="light"]) .hg-fab,
  :global([data-theme="light"]) .hg-hint {
    background: rgb(var(--pal-ffffff) / 0.97);
    color: rgb(var(--pal-0f172a));
    border-color: rgb(var(--pal-0f172a) / 0.22);
    box-shadow: 0 12px 32px rgb(var(--pal-0f172a) / 0.16);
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
    font-size: 18px;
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
  }

  .hg-tab.active {
    opacity: 1;
    border-color: rgb(var(--pal-00e5ff));
    background: rgb(var(--pal-00e5ff) / 0.12);
    font-weight: 600;
  }

  .hg-plain {
    margin: 0 0 12px;
    font-size: 14px;
    line-height: 1.55;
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
    display: grid;
    gap: 2px;
    padding: 9px 11px;
    border-radius: 10px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.22);
    background: rgb(var(--pal-94a3b8) / 0.06);
    font-size: 12.5px;
    line-height: 1.45;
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
    background: rgb(var(--pal-94a3b8) / 0.08);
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
      max-height: 76vh;
      border-radius: 20px 20px 0 0;
      padding-bottom: calc(20px + env(safe-area-inset-bottom));
    }

    .hg-hint {
      display: none;
    }
  }

  @keyframes hg-breathe {
    0%, 100% { transform: scale(1); opacity: 0.9; }
    50% { transform: scale(1.22); opacity: 1; }
  }

  @keyframes hg-slide-in {
    from { opacity: 0; transform: translateY(10px); }
    to { opacity: 1; transform: translateY(0); }
  }

  @media (prefers-reduced-motion: reduce) {
    .hg-orb, .hg-pulse, .hg-hint, .hg-sheet { animation: none; }
  }
</style>
