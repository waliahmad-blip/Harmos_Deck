<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // TrustTags → THE HALLMARKS (W5 · batch 8 full replacement)
  // ─────────────────────────────────────────────────────────────────────
  // Trust chips re-struck as assay punches: small SQUARE marks in
  // brushed metal, the tag glyph punched into the face, the category
  // tint living in the metal itself. A hallmark is how a silversmith
  // says "tested, and here is the proof mark" — exactly what the
  // backend trust block is.
  //
  //   SCAM ALERT        — ≥1 open sentinel flag (worst-first, always leads)
  //   HARMOS VERIFIED   — verdict ≥70 · ≥3 sealed deals · 0 losses · 0 flags
  //   VERIFY BEFORE PAY — young or middling passport, caution is honest
  //
  // HONESTY CONTRACT (unchanged)
  //   No trust block → nothing renders. An empty tag list on a PRESENT
  //   block renders the quiet neutral mark LEDGER CLEAN.
  //
  // Mounted by: Square cards (compact) · ListingCard seller panel ·
  // HeraldPassport head · MyPassport head. Owns its own keyframes;
  // touches nothing global. The old pill-chip language is retired.
  // ═════════════════════════════════════════════════════════════════════

  interface TrustBlock {
    verdict?: number;
    sealed_deals?: number;
    disputes_lost?: number;
    kept_word_pct?: number;
    flags_open?: number;
    verified?: boolean;
    tags?: string[];
  }

  let { trust = null as TrustBlock | null, compact = false }:
    { trust?: TrustBlock | null; compact?: boolean } = $props();

  interface TagMeta { label: string; cls: string; hint: string; glyph: string; }

  // Worst-first — mirrors TAG_ORDER on the backend exactly.
  const TAG_META: Record<string, TagMeta> = {
    scam_alert: {
      label: "SCAM ALERT",
      cls: "alert",
      glyph: "!",
      hint: "An open sentinel file exists against this herald. The cabinet has not been cleared — walk away or deal only through a sealed room.",
    },
    harmos_verified: {
      label: "HARMOS VERIFIED",
      cls: "ok",
      glyph: "✓",
      hint: "Verdict 70+ with at least 3 sealed deals, zero lost disputes, zero open flags. Earned on the ledger — never granted.",
    },
    verify_before_pay: {
      label: "VERIFY BEFORE PAY",
      cls: "warn",
      glyph: "?",
      hint: "This passport is young or middling. Keep the deal inside the sealed room — proof first, payment by the rails you both sealed.",
    },
  };

  const tags = $derived((trust?.tags ?? []) as string[]);
  const shown = $derived(
    tags.map((t) => ({ id: t, ...(TAG_META[t] ?? {
      label: t.replace(/_/g, " ").toUpperCase(), cls: "dim",
      glyph: "·", hint: "A trust tag from the ledger.",
    }) })));

  function hintFor(t: { id: string; hint: string }): string {
    if (t.id === "scam_alert" && trust?.flags_open != null) {
      return `${t.hint} Open files: ${trust.flags_open}.`;
    }
    return t.hint;
  }
</script>

{#if trust}
  <span class="hm" class:hm-compact={compact} role="list"
        aria-label="Trust hallmarks from the ledger">
    {#each shown as t (t.id)}
      <span class="hm-mark hm-{t.cls}" role="listitem" title={hintFor(t)}>
        <span class="hm-punch" aria-hidden="true">{t.glyph}</span>
        {t.label}
      </span>
    {:else}
      <!-- between the rails: verdict 60-69, ≥3 deals, no losses, no
           flags — the ledger speaks well enough on its own -->
      <span class="hm-mark hm-dim" role="listitem"
            title="No caution and no verified seal: a clean, proven-quiet ledger.">
        <span class="hm-punch" aria-hidden="true">—</span>
        LEDGER CLEAN
      </span>
    {/each}
  </span>
{/if}

<style>
  .hm { display: inline-flex; flex-wrap: wrap; gap: 7px; align-items: center; }

  /* the hallmark: a square assay punch — chamfered corners, metal tint */
  .hm-mark {
    display: inline-flex; align-items: center; gap: 6px;
    font-size: 8.5px; letter-spacing: 1.6px; font-weight: 600;
    padding: 3px 10px 3px 4px; border: 1px solid; border-radius: 2px;
    /* the chamfer — one corner nicked like a struck hallmark */
    clip-path: polygon(0 0, calc(100% - 5px) 0, 100% 5px, 100% 100%, 5px 100%, 0 calc(100% - 5px));
    white-space: nowrap; cursor: help; user-select: none;
    animation: hm-strike var(--silk-2, 320ms) var(--silk-spring, ease) both;
  }
  .hm-compact .hm-mark { font-size: 7.5px; letter-spacing: 1.2px; padding: 2px 8px 2px 3px; }

  /* the punched glyph face — incised, never glowing */
  .hm-punch {
    display: inline-flex; align-items: center; justify-content: center;
    width: 15px; height: 15px; flex: none;
    border: 1px solid currentColor; border-radius: 1px;
    font-size: 9px; font-weight: 700;
    text-shadow: 0 1px 0 rgb(var(--pal-000000) / 0.55);
    box-shadow: inset 0 1px 2px rgb(var(--pal-000000) / 0.45);
  }
  .hm-compact .hm-punch { width: 12px; height: 12px; font-size: 8px; }

  /* the tint lives in the metal */
  .hm-ok {
    color: var(--seal); border-color: rgb(var(--pal-00bb7f) / 0.45);
    background: linear-gradient(180deg, rgb(var(--pal-00bb7f) / 0.12), rgb(var(--pal-00bb7f) / 0.04));
  }
  .hm-warn {
    color: var(--amber); border-color: rgb(var(--pal-e5e5e5) / 0.42);
    background: linear-gradient(180deg, rgb(var(--pal-e5e5e5) / 0.11), rgb(var(--pal-e5e5e5) / 0.035));
  }
  .hm-alert {
    color: rgb(var(--pal-fb2c36)); border-color: rgb(var(--pal-fb2c36) / 0.5);
    background: linear-gradient(180deg, rgb(var(--pal-fb2c36) / 0.13), rgb(var(--pal-fb2c36) / 0.045));
  }
  .hm-dim {
    color: var(--dim); border-color: var(--line);
    background: rgb(var(--pal-ffffff) / 0.02); font-weight: 400;
  }

  /* the strike: the punch comes down once and settles — no blinking */
  @keyframes hm-strike {
    0% { opacity: 0; transform: translateY(-4px) scale(1.06); }
    60% { opacity: 1; transform: translateY(0.5px) scale(0.99); }
    100% { opacity: 1; transform: translateY(0) scale(1); }
  }

  @media (prefers-reduced-motion: reduce) {
    .hm-mark { animation: none; }
  }
</style>
