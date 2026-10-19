<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // ObserverVeil — THE PARTING VEIL (family 1A · observer-mode panel)
  // ─────────────────────────────────────────────────────────────────────
  // DECK DOCTRINE, APPLIED TO THE FLOOR: navigation is free, actions ask
  // who you are. The veil replaces the bounce: the screen renders, the
  // veil names the plane, says honestly what an entered herald sees
  // here, and offers the door.
  //
  // Curtain Rise redesign: the panel opens as two veil panes parting
  // from the center seam (silk-in-out, silk-3), revealing the plane's
  // vocabulary; the "entered heralds see" bullets rise with a silk
  // stagger behind it. The veiled-arch mark echoes the Caravan Arch —
  // the same door, seen through cloth. Under reduced motion the veil
  // simply is not drawn: the panel fades in whole, once.
  //
  // HONESTY LAW: the veil never fakes the plane's data. It shows the
  // frame and the vocabulary; the ledger behind the glass stays the
  // herald's own. No mock rows, no pretend numbers.
  //
  // Props (unchanged — every screen keeps its call site):
  //   plane — the plane's display name ("THE COURT DOCKET")
  //   what  — one honest line about what this plane does
  //   sees  — what an entered herald sees here (2–4 short bullets)
  // USPTO Patent #63/915,788 · Three sovereigns. One quorum.
  // ═════════════════════════════════════════════════════════════════════
  import { go } from "../../lib/router.svelte";

  let { plane = "THIS PLANE", what = "", sees = [] as string[] }:
    { plane?: string; what?: string; sees?: string[] } = $props();
</script>

<div class="ov" role="note" aria-label={`${plane} — observer view`}>
  <div class="ov-rail" aria-hidden="true"></div>
  <div class="ov-body">
    <div class="ov-head">
      <!-- the veiled arch — the Caravan Arch behind gauze -->
      <svg class="ov-mark" viewBox="0 0 64 64" width="34" height="34" aria-hidden="true">
        <path d="M14 54 L14 32 Q14 14 32 14 Q50 14 50 32 L50 54"
              fill="none" stroke="var(--bz-gold)" stroke-width="3" stroke-linecap="round"
              opacity="0.9"/>
        <path d="M14 40 Q32 30 50 40" fill="none" stroke="var(--bz-gold-hi)"
              stroke-width="1.2" opacity="0.5"/>
        <path d="M14 46 Q32 36 50 46" fill="none" stroke="var(--bz-gold-hi)"
              stroke-width="1" opacity="0.3"/>
        <circle cx="32" cy="28" r="2.4" fill="var(--harmos)" opacity="0.85"/>
      </svg>
      <div>
        <div class="ov-chip">OBSERVER VIEW</div>
        <div class="ov-plane">{plane}</div>
      </div>
    </div>

    {#if what}<p class="ov-what">{what}</p>{/if}

    {#if sees.length > 0}
      <div class="ov-sees">
        <div class="ov-sees-title">ENTERED HERALDS SEE</div>
        <ul>
          {#each sees as s, i (s)}
            <li style="--rise-i: {i}">{s}</li>
          {/each}
        </ul>
      </div>
    {/if}

    <div class="ov-foot">
      <button class="bz-btn" data-nav onclick={() => go("/bazar/enter")}>
        ENTER THE BAZAR
      </button>
      <span class="ov-honest">Navigation is free. The ledger asks who you are —
        one phone number, thirty days, no password.</span>
    </div>
  </div>
  <!-- the two veil panes — they part once, then leave the flow -->
  <div class="ov-veil left" aria-hidden="true"></div>
  <div class="ov-veil right" aria-hidden="true"></div>
</div>

<style>
  .ov {
    position: relative;
    display: flex;
    border: 1px solid var(--bz-gold-line);
    border-radius: 12px;
    background:
      linear-gradient(180deg, var(--bz-gold-faint), rgba(240, 180, 41, 0.02));
    overflow: hidden; margin: 14px 0;
    box-shadow: var(--bz-shadow-1);
  }
  .ov-rail {
    flex: 0 0 3px;
    background: linear-gradient(180deg,
      var(--bz-gold-hi), var(--bz-gold) 40%, var(--bz-gold-lo));
  }
  .ov-body { padding: 18px 20px 16px; flex: 1; min-width: 0; }
  .ov-head { display: flex; gap: 14px; align-items: center; }
  .ov-mark { flex: 0 0 auto; }
  .ov-chip {
    display: inline-block; font-size: 8.5px; letter-spacing: 2.4px;
    font-family: var(--font-display); font-weight: 600;
    color: var(--bz-gold-ink); border: 1px solid var(--bz-gold-line-hi);
    border-radius: 4px; padding: 2px 7px; margin-bottom: 5px;
    background: var(--bz-gold-faint);
  }
  .ov-plane {
    font-family: var(--font-display);
    font-size: 14px; font-weight: 600; letter-spacing: 1.6px; color: var(--ink);
  }
  .ov-what { font-size: 12px; color: var(--dim); line-height: 1.65; margin: 12px 0 0; }

  .ov-sees { margin: 14px 0 0; }
  .ov-sees-title {
    font-size: 9px; letter-spacing: 2px; color: var(--bz-gold-ink);
    margin-bottom: 7px; font-weight: 500;
  }
  .ov-sees ul { margin: 0; padding: 0 0 0 2px; list-style: none; }
  .ov-sees li {
    font-size: 11.5px; color: var(--ink); line-height: 1.6;
    padding: 3px 0 3px 16px; position: relative;
    animation: ov-rise var(--silk-2) var(--silk-out) both;
    animation-delay: calc(var(--rise-i) * var(--silk-stagger) + 260ms);
  }
  .ov-sees li::before {
    content: "◆"; position: absolute; left: 0; top: 4px;
    font-size: 7px; color: var(--bz-gold);
  }
  @keyframes ov-rise {
    0% { opacity: 0; transform: translateY(8px); }
    100% { opacity: 1; transform: translateY(0); }
  }

  .ov-foot {
    display: flex; gap: 16px; align-items: center; flex-wrap: wrap;
    margin-top: 16px; padding-top: 14px;
    border-top: 1px dashed rgba(240, 180, 41, 0.18);
  }
  .ov-honest { font-size: 10px; color: var(--dim); line-height: 1.55; flex: 1; min-width: 220px; }

  /* ── THE VEIL PANES — sheer gold gauze parting from the seam ─────── */
  .ov-veil {
    position: absolute; top: 0; bottom: 0; width: 50.5%;
    pointer-events: none;
    background:
      repeating-linear-gradient(90deg,
        rgba(240, 180, 41, 0.10) 0 6px,
        rgba(240, 180, 41, 0.045) 6px 12px),
      rgba(10, 8, 4, 0.55);
    backdrop-filter: blur(1.5px);
  }
  .ov-veil.left {
    left: 0; border-right: 1px solid var(--bz-gold-line);
    animation: veil-part-l var(--silk-3) var(--silk-in-out) 140ms forwards;
  }
  .ov-veil.right {
    right: 0; border-left: 1px solid var(--bz-gold-line);
    animation: veil-part-r var(--silk-3) var(--silk-in-out) 140ms forwards;
  }
  @keyframes veil-part-l {
    0% { transform: translateX(0); opacity: 1; }
    70% { opacity: 1; }
    100% { transform: translateX(-104%); opacity: 0; }
  }
  @keyframes veil-part-r {
    0% { transform: translateX(0); opacity: 1; }
    70% { opacity: 1; }
    100% { transform: translateX(104%); opacity: 0; }
  }

  @media (prefers-reduced-motion: reduce) {
    .ov-veil { display: none; }
    .ov-sees li { animation-duration: var(--silk-1); animation-delay: 0ms; }
  }
  @media (forced-colors: active) {
    .ov-veil { display: none; }
  }
  @media (max-width: 640px) {
    .ov-body { padding: 14px 14px 12px; }
    .ov-plane { font-size: 12.5px; }
  }
</style>
