<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // ObserverVeil — the bazar's observer-mode panel (phase 20)
  // ─────────────────────────────────────────────────────────────────────
  // DECK DOCTRINE, APPLIED TO THE FLOOR: navigation is free, actions ask
  // who you are. Before phase 20, twenty-three screens answered an
  // observer's click with a silent redirect to the phone gate — the
  // planes looked dead when they were only locked. The veil replaces the
  // bounce: the screen renders, the veil names the plane, says honestly
  // what an entered herald sees here, and offers the door.
  //
  // HONESTY LAW: the veil never fakes the plane's data. It shows the
  // frame and the vocabulary; the ledger behind the glass stays the
  // herald's own. No mock rows, no pretend numbers — the same law the
  // Square's offline branch and the Sentinel's gray wards already keep.
  //
  // Props:
  //   plane — the plane's display name ("THE COURT DOCKET")
  //   what  — one honest line about what this plane does
  //   sees  — what an entered herald sees here (2–4 short bullets)
  // ═════════════════════════════════════════════════════════════════════
  import { go } from "../../lib/router.svelte";

  let { plane = "THIS PLANE", what = "", sees = [] as string[] }:
    { plane?: string; what?: string; sees?: string[] } = $props();
</script>

<div class="ov" role="note" aria-label={`${plane} — observer view`}>
  <div class="ov-rail" aria-hidden="true"></div>
  <div class="ov-body">
    <div class="ov-head">
      <svg viewBox="0 0 96 96" width="34" height="34" aria-hidden="true">
        <circle cx="48" cy="48" r="34" fill="none" stroke="var(--amber)"
                stroke-width="2.5" opacity="0.85"/>
        <circle cx="48" cy="48" r="26" fill="none" stroke="var(--amber)"
                stroke-width="1" opacity="0.35"/>
        <polygon points="48,30 63,39 63,57 48,66 33,57 33,39" fill="none"
                 stroke="var(--seal)" stroke-width="2.5"/>
        <circle cx="48" cy="48" r="3" fill="var(--ink)"/>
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
          {#each sees as s (s)}<li>{s}</li>{/each}
        </ul>
      </div>
    {/if}

    <div class="ov-foot">
      <button class="bz-btn cyan" data-nav onclick={() => go("/bazar/enter")}>
        ENTER THE BAZAR
      </button>
      <span class="ov-honest">Navigation is free. The ledger asks who you are —
        one phone number, thirty days, no password.</span>
    </div>
  </div>
</div>

<style>
  .ov {
    display: flex; border: 1px solid rgba(245, 158, 11, 0.28);
    border-radius: 12px; background: rgba(245, 158, 11, 0.04);
    overflow: hidden; margin: 14px 0;
  }
  .ov-rail {
    flex: 0 0 3px;
    background: linear-gradient(180deg, var(--amber), rgba(245, 158, 11, 0.15));
  }
  .ov-body { padding: 18px 20px 16px; flex: 1; min-width: 0; }
  .ov-head { display: flex; gap: 14px; align-items: center; }
  .ov-chip {
    display: inline-block; font-size: 8.5px; letter-spacing: 2.4px;
    color: var(--amber); border: 1px solid rgba(245, 158, 11, 0.4);
    border-radius: 4px; padding: 2px 7px; margin-bottom: 5px;
  }
  .ov-plane { font-size: 14px; font-weight: 600; letter-spacing: 1.6px; color: var(--ink); }
  .ov-what { font-size: 12px; color: var(--dim); line-height: 1.65; margin: 12px 0 0; }
  .ov-sees { margin: 14px 0 0; }
  .ov-sees-title { font-size: 9px; letter-spacing: 2px; color: var(--dim); margin-bottom: 7px; }
  .ov-sees ul { margin: 0; padding: 0 0 0 2px; list-style: none; }
  .ov-sees li {
    font-size: 11.5px; color: var(--ink); line-height: 1.6;
    padding: 3px 0 3px 16px; position: relative;
  }
  .ov-sees li::before {
    content: "◆"; position: absolute; left: 0; top: 4px;
    font-size: 7px; color: var(--seal);
  }
  .ov-foot {
    display: flex; gap: 16px; align-items: center; flex-wrap: wrap;
    margin-top: 16px; padding-top: 14px;
    border-top: 1px dashed rgba(255, 255, 255, 0.08);
  }
  .ov-honest { font-size: 10px; color: var(--dim); line-height: 1.55; flex: 1; min-width: 220px; }
  @media (max-width: 640px) {
    .ov-body { padding: 14px 14px 12px; }
    .ov-plane { font-size: 12.5px; }
  }
</style>
