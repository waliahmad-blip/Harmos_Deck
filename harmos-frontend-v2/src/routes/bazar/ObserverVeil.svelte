<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // ObserverVeil — THE OBSERVER NOTICE (family 1A · observer-mode panel)
  // ─────────────────────────────────────────────────────────────────────
  // DECK DOCTRINE, APPLIED TO THE FLOOR: navigation is free, actions ask
  // who you are. The veil replaces the bounce: the screen renders, the
  // veil names the plane, says honestly what an entered herald sees
  // here, and offers the door.
  //
  // Ticker Exchange doctrine: a plain static notice. No shutter, no
  // parting, no staggered rise — the panel names the plane, states what
  // an entered herald sees, and offers the door. The mark is the
  // exchange's quote-bars glyph. Identical under reduced motion.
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

<div class="ov" role="note" aria-label={`${plane} — observer view`} title="Browse openly — sign in whenever you are ready to message or trade." data-plain-subtitle="1">
  <div class="ov-rail" aria-hidden="true"></div>
  <div class="ov-body">
    <div class="ov-head">
      <!-- the quote-bars mark, dimmed — the exchange behind glass -->
      <svg class="ov-mark" viewBox="0 0 64 64" width="34" height="34" aria-hidden="true">
        <line x1="10" y1="52" x2="54" y2="52" stroke="var(--bz-gold)" stroke-width="3"
              stroke-linecap="round" opacity="0.9"/>
        <rect x="16" y="34" width="6" height="12" fill="var(--bz-gold-lo)" opacity="0.8"/>
        <rect x="29" y="26" width="6" height="20" fill="var(--bz-gold)" opacity="0.8"/>
        <rect x="42" y="16" width="6" height="30" fill="var(--bz-gold-hi)" opacity="0.9"/>
        <circle cx="45" cy="16" r="2.4" fill="var(--seal)" opacity="0.85"/>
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
          {#each sees as s (s)}
            <li>{s}</li>
          {:else}
            <p class="eg-empty mono">Nothing is visible from this vantage point yet.</p>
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
</div>

<style>
  .ov {
    position: relative;
    display: flex;
    border: 1px solid var(--bz-gold-line);
    border-radius: 6px;
    background:
      linear-gradient(180deg, var(--bz-gold-faint), rgb(var(--pal-ffffff) / 0.02));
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
  }
  .ov-sees li::before {
    content: "◆"; position: absolute; left: 0; top: 4px;
    font-size: 7px; color: var(--bz-gold);
  }

  .ov-foot {
    display: flex; gap: 16px; align-items: center; flex-wrap: wrap;
    margin-top: 16px; padding-top: 14px;
    border-top: 1px dashed rgb(var(--pal-ffffff) / 0.18);
  }
  .ov-honest { font-size: 10px; color: var(--dim); line-height: 1.55; flex: 1; min-width: 220px; }


  @media (max-width: 640px) {
    .ov-body { padding: 14px 14px 12px; }
    .ov-plane { font-size: 12.5px; }
  }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  button:hover:not(:disabled) { filter: brightness(1.09); }
  button:active:not(:disabled) { filter: brightness(.96); }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  .eg-empty { margin: 8px 0; padding: 10px 12px; border-radius: 8px;
    border: 1px dashed var(--line); font-size: 9px; line-height: 1.55;
    color: var(--ink-faint); text-align: center; }
</style>
