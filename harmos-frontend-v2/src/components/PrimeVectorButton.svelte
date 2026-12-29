<script lang="ts">
  import { go } from "../lib/router.svelte";
  import { gate } from "../lib/gateState.svelte";

  let {
    currentPage = "bastion",
    isolated = false,
  }: {
    currentPage?: string;
    isolated?: boolean;
  } = $props();

  const onMain = $derived(currentPage === "bastion" && gate.stage === "console");
  const actionLabel = $derived(
    onMain
      ? "Scroll to top of Bastion main dashboard"
      : "Return to Bastion main command dashboard"
  );

  function engagePrimeVector(): void {
    if (!onMain) {
      gate.stage = "console";
      go("/");
    }
    if (typeof window !== "undefined") {
      const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      window.scrollTo({ top: 0, behavior: reduced ? "auto" : "smooth" });
    }
  }
</script>

<button
  type="button"
  class="pvb-dock"
  class:on-main={onMain}
  class:isolated={isolated}
  data-nav
  aria-label={actionLabel}
  onclick={engagePrimeVector}
>
  <span class="pvb-edge-beam" aria-hidden="true"></span>
  <span class="pvb-charge" aria-hidden="true"></span>
  <span class="pvb-spark-rail" aria-hidden="true"></span>

  <span class="pvb-copy">
    <span class="pvb-kicker mono">
      <i class="pvb-led"></i>
      {onMain ? "00 · ORIGIN LOCKED" : isolated ? "00 · EXIT ISOLATED VIEW" : "00 · RETURN TO BASTION"}
    </span>
    <span class="pvb-title font-display">PRIME VECTOR</span>
  </span>

  <span class="pvb-tail mono" aria-hidden="true">
    <span class="pvb-route">{onMain ? "TOP" : "BASTION"}</span>
    <svg viewBox="0 0 16 16" width="13" height="13" class="pvb-arrow-svg">
      {#if onMain}
        <path d="M 8 13 L 8 3 M 4 7 L 8 3 L 12 7" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" />
      {:else}
        <path d="M 13 8 L 3 8 M 7 4 L 3 8 L 7 12" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" />
      {/if}
    </svg>
  </span>

  <span class="pvb-emblem" aria-hidden="true">
    <svg viewBox="0 0 48 48" width="38" height="38" class="pvb-svg">
      <polygon points="24,3 42,13.5 42,34.5 24,45 6,34.5 6,13.5" class="pvb-hex-frame" />
      <g class="pvb-gimbal">
        <path d="M 15 8 A 19 19 0 0 1 33 8" class="pvb-gimbal-arc" />
        <path d="M 33 40 A 19 19 0 0 1 15 40" class="pvb-gimbal-arc" />
      </g>
      <circle cx="24" cy="24" r="13" class="pvb-pulse-ring" />
      <g class="pvb-chevrons">
        <polyline points="29,17 22,24 29,31" class="pvb-chev c1" />
        <polyline points="24,17 17,24 24,31" class="pvb-chev c2" />
        <polyline points="19,17 12,24 19,31" class="pvb-chev c3" />
      </g>
      <polygon points="34,21 37,24 34,27 31,24" class="pvb-origin-gem" />
    </svg>
  </span>

  <i class="pvb-rail-scan" aria-hidden="true"></i>
</button>

<style>
  .pvb-dock {
    position: fixed;
    left: 0;
    top: 50%;
    z-index: 95;
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    gap: 0.68rem;
    padding: 0.5rem 0.52rem 0.5rem 0.92rem;
    border-radius: 0 12px 12px 0;
    border: 1px solid rgb(var(--pal-00e5ff) / 0.62);
    border-left: 0;
    background: linear-gradient(
      135deg,
      rgb(var(--pal-05070c) / 0.96),
      rgb(var(--pal-080e16) / 0.94)
    );
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    color: var(--ink, rgb(var(--pal-e8ecf1)));
    box-shadow:
      0 12px 34px rgb(var(--pal-000000) / 0.66),
      0 0 26px rgb(var(--pal-00e5ff) / 0.34),
      inset 0 1px 0 rgb(var(--pal-4aeff7) / 0.28);
    overflow: hidden;
    isolation: isolate;
    transform: translate(calc(-100% + 54px), -50%);
    transition:
      transform 280ms cubic-bezier(0.22, 1, 0.36, 1),
      border-color 220ms ease-out,
      box-shadow 220ms ease-out;
  }

  .pvb-dock.isolated {
    border-color: rgb(var(--pal-3df08a) / 0.66);
    box-shadow:
      0 12px 34px rgb(var(--pal-000000) / 0.66),
      0 0 26px rgb(var(--pal-3df08a) / 0.34),
      inset 0 1px 0 rgb(var(--pal-3df08a) / 0.28);
  }

  .pvb-dock.on-main {
    border-color: rgb(var(--pal-4aeff7) / 0.52);
  }

  .pvb-dock:hover,
  .pvb-dock:focus-visible {
    transform: translate(0, -50%);
    border-color: rgb(var(--pal-00e5ff) / 0.96);
    box-shadow:
      0 18px 44px rgb(var(--pal-000000) / 0.74),
      0 0 36px rgb(var(--pal-00e5ff) / 0.48),
      inset 0 1px 0 rgb(var(--pal-4aeff7) / 0.48);
  }

  .pvb-dock.isolated:hover,
  .pvb-dock.isolated:focus-visible {
    border-color: rgb(var(--pal-3df08a) / 0.98);
    box-shadow:
      0 18px 44px rgb(var(--pal-000000) / 0.74),
      0 0 36px rgb(var(--pal-3df08a) / 0.48),
      inset 0 1px 0 rgb(var(--pal-3df08a) / 0.48);
  }

  .pvb-dock:active {
    transform: translate(0, -50%) scale(0.98);
  }

  .pvb-dock:focus-visible {
    outline: 2px solid rgb(var(--pal-00e5ff));
    outline-offset: 2px;
  }

  /* Sparking right-edge glow strip that stays visible while tucked */
  .pvb-spark-rail {
    position: absolute;
    top: 4px;
    right: 0;
    bottom: 4px;
    width: 3px;
    border-radius: 999px;
    background: linear-gradient(
      180deg,
      transparent 0%,
      rgb(var(--pal-00e5ff)) 32%,
      rgb(var(--pal-ffffff)) 50%,
      rgb(var(--pal-3df08a)) 68%,
      transparent 100%
    );
    box-shadow:
      0 0 10px rgb(var(--pal-00e5ff) / 0.95),
      0 0 20px rgb(var(--pal-3df08a) / 0.8);
    pointer-events: none;
    animation: pvb-spark-pulse 1.9s ease-in-out infinite;
  }

  .pvb-dock.isolated .pvb-spark-rail {
    background: linear-gradient(
      180deg,
      transparent 0%,
      rgb(var(--pal-3df08a)) 35%,
      rgb(var(--pal-ffffff)) 50%,
      rgb(var(--pal-00e5ff)) 65%,
      transparent 100%
    );
  }

  /* Continuous holographic edge sweep */
  .pvb-edge-beam {
    position: absolute;
    inset: 0;
    pointer-events: none;
    background: linear-gradient(
      110deg,
      transparent 34%,
      rgb(var(--pal-00e5ff) / 0.2) 49%,
      rgb(var(--pal-3df08a) / 0.28) 51%,
      transparent 66%
    );
    transform: translateX(-130%) skewX(-18deg);
    animation: pvb-edge-sweep 5.6s cubic-bezier(0.22, 1, 0.36, 1) infinite;
  }

  .pvb-charge {
    position: absolute;
    inset: 0;
    pointer-events: none;
    background: radial-gradient(
      circle at 86% 50%,
      rgb(var(--pal-00e5ff) / 0.18),
      transparent 58%
    );
    opacity: 0.78;
    transition: opacity 200ms ease;
  }

  .pvb-dock.isolated .pvb-charge {
    background: radial-gradient(
      circle at 86% 50%,
      rgb(var(--pal-3df08a) / 0.2),
      transparent 58%
    );
  }

  .pvb-dock:hover .pvb-charge,
  .pvb-dock:focus-visible .pvb-charge {
    opacity: 1;
  }

  .pvb-emblem,
  .pvb-copy,
  .pvb-tail {
    position: relative;
    z-index: 1;
  }

  .pvb-emblem {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    filter: drop-shadow(0 0 10px rgb(var(--pal-00e5ff) / 0.55));
  }

  .pvb-dock.isolated .pvb-emblem {
    filter: drop-shadow(0 0 10px rgb(var(--pal-3df08a) / 0.55));
  }

  .pvb-svg {
    display: block;
    overflow: visible;
  }

  .pvb-hex-frame {
    fill: rgb(var(--pal-05070c) / 0.94);
    stroke: rgb(var(--pal-00e5ff) / 0.75);
    stroke-width: 1.4;
  }

  .pvb-dock.isolated .pvb-hex-frame {
    stroke: rgb(var(--pal-3df08a) / 0.8);
  }

  .pvb-gimbal {
    transform-origin: 24px 24px;
    animation: pvb-gimbal-orbit 11s linear infinite;
  }

  .pvb-dock:hover .pvb-gimbal {
    animation-duration: 3.2s;
  }

  .pvb-gimbal-arc {
    fill: none;
    stroke: rgb(var(--pal-4aeff7));
    stroke-width: 1.6;
    stroke-linecap: round;
  }

  .pvb-dock.isolated .pvb-gimbal-arc {
    stroke: rgb(var(--pal-3df08a));
  }

  .pvb-pulse-ring {
    fill: none;
    stroke: rgb(var(--pal-00e5ff) / 0.65);
    stroke-width: 1.1;
    transform-box: fill-box;
    transform-origin: center;
    animation: pvb-origin-pulse 2.6s ease-out infinite;
  }

  .pvb-dock.isolated .pvb-pulse-ring {
    stroke: rgb(var(--pal-3df08a) / 0.7);
  }

  .pvb-chev {
    fill: none;
    stroke: rgb(var(--pal-4aeff7));
    stroke-width: 1.8;
    stroke-linecap: round;
    stroke-linejoin: round;
    animation: pvb-chevron-wave 1.8s ease-in-out infinite;
  }

  .pvb-dock.isolated .pvb-chev {
    stroke: rgb(var(--pal-3df08a));
  }

  .pvb-chev.c1 { animation-delay: 0ms; }
  .pvb-chev.c2 { animation-delay: 240ms; }
  .pvb-chev.c3 { animation-delay: 480ms; }

  .pvb-origin-gem {
    fill: rgb(var(--pal-3df08a));
  }

  .pvb-dock.isolated .pvb-origin-gem {
    fill: rgb(var(--pal-00e5ff));
  }

  .pvb-copy {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: 0.14rem;
    text-align: left;
  }

  .pvb-kicker {
    display: inline-flex;
    align-items: center;
    gap: 0.38rem;
    font-size: 0.54rem;
    letter-spacing: 0.11em;
    color: var(--ink-dim, rgb(var(--pal-94a3b8)));
  }

  .pvb-led {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: rgb(var(--pal-00e5ff));
    box-shadow: 0 0 8px rgb(var(--pal-00e5ff) / 0.85);
  }

  .pvb-dock.isolated .pvb-led {
    background: rgb(var(--pal-3df08a));
    box-shadow: 0 0 8px rgb(var(--pal-3df08a) / 0.85);
  }

  .pvb-title {
    font-size: 0.78rem;
    font-weight: 800;
    letter-spacing: 0.16em;
    color: var(--ink, rgb(var(--pal-e8ecf1)));
    line-height: 1.1;
  }

  .pvb-tail {
    display: inline-flex;
    align-items: center;
    gap: 0.34rem;
    padding: 0.28rem 0.5rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-00e5ff) / 0.38);
    background: rgb(var(--pal-00e5ff) / 0.12);
    color: rgb(var(--pal-4aeff7));
    font-size: 0.58rem;
    font-weight: 700;
    letter-spacing: 0.09em;
    transition: transform 180ms ease-out, background 180ms ease-out;
  }

  .pvb-dock.isolated .pvb-tail {
    border-color: rgb(var(--pal-3df08a) / 0.45);
    background: rgb(var(--pal-3df08a) / 0.12);
    color: rgb(var(--pal-3df08a));
  }

  .pvb-dock:hover .pvb-tail {
    transform: translateX(-2px);
    background: rgb(var(--pal-00e5ff) / 0.22);
  }

  .pvb-dock.isolated:hover .pvb-tail {
    background: rgb(var(--pal-3df08a) / 0.22);
  }

  .pvb-rail-scan {
    position: absolute;
    left: 12px;
    right: 12px;
    bottom: 0;
    height: 1.5px;
    background: linear-gradient(
      90deg,
      rgb(var(--pal-00e5ff)),
      rgb(var(--pal-3df08a))
    );
    transform-origin: left;
    pointer-events: none;
    animation: pvb-rail-scan 4.2s ease-in-out infinite;
  }

  @keyframes pvb-spark-pulse {
    0%, 100% { opacity: 0.42; transform: scaleY(0.86); }
    50% { opacity: 1; transform: scaleY(1.04); }
  }

  @keyframes pvb-edge-sweep {
    0%, 70% { transform: translateX(-130%) skewX(-18deg); opacity: 0; }
    78% { opacity: 0.95; }
    100% { transform: translateX(145%) skewX(-18deg); opacity: 0; }
  }

  @keyframes pvb-gimbal-orbit {
    to { transform: rotate(360deg); }
  }

  @keyframes pvb-origin-pulse {
    from { transform: scale(0.75); opacity: 0.85; }
    to { transform: scale(1.42); opacity: 0; }
  }

  @keyframes pvb-chevron-wave {
    0%, 100% { opacity: 0.28; transform: translateX(1.5px); }
    50% { opacity: 1; transform: translateX(-1.5px); }
  }

  @keyframes pvb-rail-scan {
    0%, 100% { transform: scaleX(0.14); opacity: 0.3; }
    50% { transform: scaleX(1); opacity: 0.95; }
  }

  @media (max-width: 640px) {
    .pvb-dock {
      padding: 0.44rem 0.48rem 0.44rem 0.72rem;
      gap: 0.52rem;
      transform: translate(calc(-100% + 48px), -50%);
    }
    .pvb-tail {
      display: none;
    }
  }

  @media print {
    .pvb-dock {
      display: none !important;
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .pvb-dock,
    .pvb-dock *,
    .pvb-dock *::before,
    .pvb-dock *::after {
      animation: none !important;
      transition-duration: 0.01ms !important;
    }
  }
</style>
