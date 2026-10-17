<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // TrustTags — the trust chips (Phase 22 · bazar widget)
  // ─────────────────────────────────────────────────────────────────────
  // Renders the backend-computed trust block (services/bazar_trust.py)
  // as chips. The thresholds live on the server — this widget owns NO
  // trust logic, only the honest rendering of it:
  //
  //   SCAM ALERT        — ≥1 open sentinel flag (worst-first, always leads)
  //   HARMOS VERIFIED   — verdict ≥70 · ≥3 sealed deals · 0 losses · 0 flags
  //   VERIFY BEFORE PAY — young or middling passport, caution is honest
  //
  // HONESTY CONTRACT
  //   No trust block → nothing renders (the payload predates Phase 22 or
  //   the herald is gone — absence is information, never a fake chip).
  //   An empty tag list on a PRESENT block renders the quiet neutral
  //   chip LEDGER CLEAN — the between-the-rails state the rule defines.
  //
  // Mounted by: Square cards (compact) · ListingCard seller panel ·
  // HeraldPassport head · MyPassport head. Owns its own keyframes;
  // touches nothing global.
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

  interface TagMeta { label: string; cls: string; hint: string; }

  // Worst-first — mirrors TAG_ORDER on the backend exactly.
  const TAG_META: Record<string, TagMeta> = {
    scam_alert: {
      label: "SCAM ALERT",
      cls: "alert",
      hint: "An open sentinel file exists against this herald. The cabinet has not been cleared — walk away or deal only through a sealed room.",
    },
    harmos_verified: {
      label: "HARMOS VERIFIED",
      cls: "ok",
      hint: "Verdict 70+ with at least 3 sealed deals, zero lost disputes, zero open flags. Earned on the ledger — never granted.",
    },
    verify_before_pay: {
      label: "VERIFY BEFORE PAY",
      cls: "warn",
      hint: "This passport is young or middling. Keep the deal inside the sealed room — proof first, payment by the rails you both sealed.",
    },
  };

  const tags = $derived((trust?.tags ?? []) as string[]);
  const shown = $derived(
    tags.map((t) => ({ id: t, ...(TAG_META[t] ?? {
      label: t.replace(/_/g, " ").toUpperCase(), cls: "dim",
      hint: "A trust tag from the ledger.",
    }) })));

  function hintFor(t: { id: string; hint: string }): string {
    if (t.id === "scam_alert" && trust?.flags_open != null) {
      return `${t.hint} Open files: ${trust.flags_open}.`;
    }
    return t.hint;
  }
</script>

{#if trust}
  <span class="tt" class:tt-compact={compact} role="list"
        aria-label="Trust tags from the ledger">
    {#each shown as t (t.id)}
      <span class="tt-chip tt-{t.cls}" role="listitem" title={hintFor(t)}>
        {#if t.cls === "alert"}▲{:else if t.cls === "ok"}⬢{:else if t.cls === "warn"}◆{/if}
        {t.label}
      </span>
    {:else}
      <!-- between the rails: verdict 60-69, ≥3 deals, no losses, no
           flags — the ledger speaks well enough on its own -->
      <span class="tt-chip tt-dim" role="listitem"
            title="No caution and no verified seal: a clean, proven-quiet ledger.">
        ⬡ LEDGER CLEAN
      </span>
    {/each}
  </span>
{/if}

<style>
  .tt { display: inline-flex; flex-wrap: wrap; gap: 6px; align-items: center; }
  .tt-chip {
    font-size: 8.5px; letter-spacing: 1.6px; font-weight: 600;
    padding: 3px 9px; border-radius: 4px; border: 1px solid;
    white-space: nowrap; cursor: help; user-select: none;
    animation: tt-in 0.4s cubic-bezier(0.22, 1, 0.36, 1) both;
  }
  .tt-compact .tt-chip { font-size: 7.5px; letter-spacing: 1.2px; padding: 2px 7px; }

  .tt-ok {
    color: var(--seal); border-color: rgba(61, 240, 138, 0.45);
    background: rgba(61, 240, 138, 0.08);
    text-shadow: 0 0 10px rgba(61, 240, 138, 0.4);
  }
  .tt-warn {
    color: var(--amber); border-color: rgba(255, 176, 0, 0.4);
    background: var(--amber-dim);
  }
  .tt-alert {
    color: #ff2d55; border-color: rgba(255, 45, 85, 0.5);
    background: rgba(255, 45, 85, 0.09);
    animation: tt-in 0.4s cubic-bezier(0.22, 1, 0.36, 1) both,
               tt-blink 1.6s ease-in-out 0.5s infinite;
  }
  .tt-dim {
    color: var(--dim); border-color: var(--line);
    background: rgba(255, 255, 255, 0.02); font-weight: 400;
  }

  @keyframes tt-in {
    from { opacity: 0; transform: translateY(3px); }
    to { opacity: 1; transform: translateY(0); }
  }
  @keyframes tt-blink { 0%, 100% { opacity: 1; } 50% { opacity: 0.55; } }

  @media (prefers-reduced-motion: reduce) {
    .tt-chip, .tt-alert { animation: none; }
  }
</style>
