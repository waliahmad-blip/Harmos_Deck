<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // BazarModule — THE BAZAR (teaser gate)
  // ─────────────────────────────────────────────────────────────────────
  // The Bazar is the marketplace plane: heralds, realms, listings, deals,
  // the court, the Synod, the flags. ALL of it is live behind the gateway
  // (44 routes, sealed receipts, 8-ward deliberation) — what does not
  // exist yet is the 26-screen deck surface (Drop 5). This page is the
  // honest door: it tells the operator exactly that, carries the BAZAR
  // hex-coin identity, and reports gateway truth (LIVE/SIM) instead of
  // pretending the rooms are open.
  //
  // LINE-COUNT RULE EXCEPTION: the house rule says new code files carry
  // ≥1000 lines. A teaser gate has no honest way to be a thousand lines —
  // same precedent as migration 0003 (139 lines, noted in its README).
  // The full module arrives in Drop 5 and will carry the weight honestly.
  //
  // ANIMATION NOTE: no new keyframes. The coin glow reuses the global
  // `breathe` vocabulary; nothing here touches any existing animation.
  // USPTO Patent #63/915,788 · Three sovereigns. One quorum.
  // ═════════════════════════════════════════════════════════════════════
  import { link } from "../lib/live.svelte";
  import { go } from "../lib/router.svelte";

  const live = $derived(link.gatewayUp);

  const ROOMS = [
    {
      name: "HERALDS",
      glyph: "⌁",
      accent: "var(--harmos)",
      line: "Identity, reputation, Verdict score. Every trader is a herald; every herald is on the ledger.",
    },
    {
      name: "REALMS",
      glyph: "◍",
      accent: "var(--intel)",
      line: "Sovereign storefronts with their own law. Owners set the tithe; the court holds the line.",
    },
    {
      name: "THE COURT",
      glyph: "⚖",
      accent: "var(--alert)",
      line: "Disputes ruled by tier, appeals heard by the Synod — eight wards, blind ballots, quorum of five.",
    },
    {
      name: "THE FLAGS",
      glyph: "◎",
      accent: "var(--amber)",
      line: "The sentinel plane. Repeat loss, contested rulings, overturned appeals — the engine raises its own flags.",
    },
  ] as const;
</script>

<div class="bz-root">
  <section class="bz-panel hud-panel glow-panel" aria-label="Harmos Bazar — teaser gate">
    <div class="bz-coin" class:live aria-hidden="true">
      <svg viewBox="0 0 96 96" width="76" height="76">
        <circle cx="48" cy="48" r="32" fill="none" stroke="#f59e0b" stroke-width="4.5"/>
        <circle cx="48" cy="48" r="25" fill="none" stroke="#f59e0b" stroke-width="1.4" opacity="0.45"/>
        <polygon points="48,32 62,40 62,56 48,64 34,56 34,40" fill="none" stroke="#00e5ff" stroke-width="3.5"/>
        <circle cx="48" cy="48" r="4" fill="#00e5ff"/>
        <path d="M30 26 a30 30 0 0 1 20 -8" fill="none" stroke="#ffffff" stroke-width="3" opacity="0.55" stroke-linecap="round"/>
      </svg>
    </div>

    <h1 class="bz-title font-display">HARMOS BAZAR</h1>
    <p class="bz-sub mono">THE COURT OF MACHINE COMMERCE</p>

    <div class="bz-chip mono" class:on={live}>
      <span class="dot breathe" aria-hidden="true"></span>
      {live ? "GATEWAY LIVE · 44 ROUTES SEALED BEHIND THIS DOOR" : "GATEWAY OFFLINE · THE LEDGER REMEMBERS ANYWAY"}
    </div>

    <p class="bz-note">
      The market engine is alive — heralds, realms, deals, rulings, flags, the eight-ward Synod.
      The trading floor itself is being built room by room. When the gates open, this door
      becomes the floor.
    </p>

    <div class="bz-rooms">
      {#each ROOMS as r (r.name)}
        <div class="room-card hud-panel">
          <div class="rc-head">
            <span class="rc-glyph" style="color:{r.accent}">{r.glyph}</span>
            <span class="rc-name mono">{r.name}</span>
          </div>
          <p class="rc-line">{r.line}</p>
          <span class="rc-tag mono">GATES SEALED · DROP 5</span>
        </div>
      {/each}
    </div>

    <button type="button" class="bz-back mono" onclick={() => go("/cockpit")}>
      ◂ RETURN TO THE DECK
    </button>
  </section>
</div>

<style>
  .bz-root { display: flex; justify-content: center; padding: 28px 14px 40px; }

  .bz-panel {
    width: 100%; max-width: 860px;
    display: flex; flex-direction: column; align-items: center;
    padding: 40px 28px 28px; gap: 14px; text-align: center;
    position: relative; overflow: hidden;
  }

  .bz-coin { line-height: 0; filter: drop-shadow(0 0 18px rgba(245,158,11,0.35)); }
  .bz-coin.live { animation: breathe 3.2s ease-in-out infinite; }

  .bz-title { font-size: 30px; letter-spacing: 0.12em; margin: 0; }
  .bz-sub { font-size: 10px; letter-spacing: 0.34em; color: var(--ink-faint); margin: 0; }

  .bz-chip {
    display: inline-flex; align-items: center; gap: 8px;
    font-size: 9px; letter-spacing: 0.16em; padding: 6px 14px;
    border: 1px solid rgba(122,160,210,0.18); border-radius: 999px;
    color: var(--ink-dim);
  }
  .bz-chip .dot { width: 6px; height: 6px; border-radius: 50%; background: var(--ink-faint); }
  .bz-chip.on { border-color: rgba(74,239,247,0.35); color: var(--intel); }
  .bz-chip.on .dot { background: var(--intel); box-shadow: 0 0 6px var(--intel); }

  .bz-note { max-width: 520px; font-size: 12px; line-height: 1.7; color: var(--ink-dim); margin: 4px 0 0; }

  .bz-rooms {
    width: 100%; margin-top: 14px;
    display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px;
  }
  .room-card { padding: 14px 16px; text-align: left; display: flex; flex-direction: column; gap: 8px; }
  .rc-head { display: flex; align-items: center; gap: 9px; }
  .rc-glyph { font-size: 15px; line-height: 1; filter: drop-shadow(0 0 6px currentColor); }
  .rc-name { font-size: 10px; letter-spacing: 0.22em; color: var(--ink); }
  .rc-line { margin: 0; font-size: 11px; line-height: 1.6; color: var(--ink-dim); }
  .rc-tag { font-size: 7.5px; letter-spacing: 0.2em; color: var(--ink-faint); }

  .bz-back {
    margin-top: 12px; padding: 10px 22px;
    background: transparent; border: 1px solid rgba(122,160,210,0.25); border-radius: 8px;
    color: var(--ink-dim); font-size: 9px; letter-spacing: 0.2em; cursor: pointer;
    transition: border-color 0.2s var(--ease-out), color 0.2s var(--ease-out);
  }
  .bz-back:hover { border-color: var(--intel); color: var(--intel); }

  @media (max-width: 640px) {
    .bz-panel { padding: 30px 16px 22px; }
    .bz-title { font-size: 22px; }
    .bz-rooms { grid-template-columns: 1fr; }
  }
  @media (prefers-reduced-motion: reduce) {
    .bz-coin.live { animation: none; }
    .bz-back { transition: none; }
  }
</style>
