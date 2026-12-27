<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // VerdictFeed - LATEST SYNOD RULINGS (left rail, bottom slot)
  // ─────────────────────────────────────────────────────────────────────
  // Streams the council's most recent rulings into the rail: each row is
  // one deliberation - reference, subject, and the verdict chip (AFFIRM /
  // HELD / VETOED). This surface exists nowhere else on the deck; the
  // chamber shows the console, this shows the outcomes.
  //
  // DATA SOURCE
  //   gateway.synod.transcripts() → /v1/synod/transcripts (pre-existing
  //   wrapper). 15s cadence, aligned with moduleStats. Honest fallback
  //   rows carry the SIM/MOCK chip - the rail never blanks.
  //
  // SIZE CONTRACT
  //   Shares the rail-fill flex rule with RailTelemetry so the left rail
  //   terminates flush with the right rail (deck law: equal rails).
  // USPTO Patent #63/915,788 · Three sovereigns. One quorum.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../lib/api";
  import { link, setProvenance } from "../lib/live.svelte";
  import { go } from "../lib/router.svelte";
import ActionRefusal from "./ActionRefusal.svelte";


  function onCardKey(e: KeyboardEvent, route: string): void {
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); go(route); }
  }

  type Any = Record<string, unknown>;

  interface Verdict {
    ref: string;
    subject: string;
    ruling: "AFFIRM" | "HELD" | "VETOED";
  }

  /** Blueprint-consistent offline rulings - the council's own history. */
  const FALLBACK: Verdict[] = [];   // no invented rulings: a council decision is a record

  let rows = $state<Verdict[]>([]);
  let refusal = $state<{ label: string; message: string } | null>(null);
  let level = $state<"live" | "sim" | "mock">("mock");
  const shown = $derived(rows.length ? rows : FALLBACK);

  function rulingOf(t: Any): Verdict["ruling"] {
    const v = String(t.verdict ?? t.ruling ?? t.outcome ?? "").toUpperCase();
    if (v.includes("VETO") || v.includes("REJECT") || v.includes("DENY")) return "VETOED";
    if (v.includes("HOLD") || v.includes("HELD") || v.includes("PEND") || v.includes("ABSTAIN")) return "HELD";
    return "AFFIRM";
  }

  async function pull(): Promise<void> {
    try {
      const raw = await gateway.synod.transcripts().catch((e) => { refusal = { label: "TRANSCRIPTS", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
      const list = Array.isArray(raw) ? raw : Array.isArray((raw as Any)?.transcripts) ? (raw as Any).transcripts as Any[] : [];
      if (!Array.isArray(list) || list.length === 0) throw new Error("empty");
      rows = (list as Any[]).slice(-5).reverse().map((t, i) => ({
        ref: String(t.id ?? t.ref ?? `#${1184 - i}`).slice(0, 10).toUpperCase(),
        subject: String(t.subject ?? t.title ?? t.topic ?? "deliberation").slice(0, 34),
        ruling: rulingOf(t),
      }));
      level = "live";
    } catch {
      rows = [];
      level = link.gatewayUp ? "sim" : "mock";
    }
    setProvenance("verdict-feed", rows.length ? "live" : level);
  }

  onMount(() => {
    void pull();
    const t = setInterval(() => void pull(), 15_000);
    return () => clearInterval(t);
  });
</script>

<div data-nav class="hud-panel vfeed sweep card-lift rail-fill" style="--sweep-delay:3s" role="button" tabindex="0" onclick={() => go("/synod")} onkeydown={(e) => onCardKey(e, "/synod")} aria-label="Verdict feed: latest Synod rulings, open Synod" title="Open Synod">
  {#if refusal}<ActionRefusal label={refusal.label} message={refusal.message} dismiss={() => (refusal = null)} state="NOTHING CHANGED" compact />{/if}
  <header class="hud-head">
    <span class="dot breathe" style="background:var(--steel-violet); box-shadow:0 0 8px var(--steel-violet)"></span>
    <div class="titles">
      <h3 class="hud-title" style="color:var(--steel-violet)">VERDICT FEED</h3>
      <span class="hud-sub">LATEST SYNOD RULINGS</span>
    </div>
    <span class="chip chip-{level}" title="Data source: {level}">{level}</span>
  </header>

  <ul class="vf-list mono">
    {#each shown as v (v.ref)}
      <li class="vf-row">
        <span class="vf-ref">{v.ref}</span>
        <span class="vf-sub">{v.subject}</span>
        <span
          class="vf-chip"
          class:affirm={v.ruling === "AFFIRM"}
          class:held={v.ruling === "HELD"}
          class:vetoed={v.ruling === "VETOED"}
        >{v.ruling}</span>
      </li>
    {:else}
      <div class="vf-empty">
        <span class="vf-empty-orb" aria-hidden="true"></span>
        <span class="vf-empty-t mono">NO RULINGS SERVED</span>
        <span class="vf-empty-s mono">the gateway returned no verdict records</span>
      </div>
    {/each}
  </ul>

  <footer class="vf-foot mono">
    <span class="micro">SYNOD · 2-OF-3 QUORUM</span>
    <span class="micro">AEGIS VETO ARMED</span>
  </footer>
</div>


<p class="a11y-status" role="status" aria-live="polite">{#if rows.length}{rows.length} items loaded.{:else}No items.{/if}</p>
<style>
  .vfeed { padding: 12px 14px; display: flex; flex-direction: column; }

  /* rail-fill twin: when the card absorbs leftover rail height the rows
     spread like a calm ledger instead of leaving a dead lake above the
     footer. space-evenly keeps the dashed separators evenly weighted. */
  .vf-list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; flex: 1; justify-content: space-evenly; }
  .vf-row {
    display: flex; align-items: baseline; gap: 8px;
    padding: 5px 0; font-size: 9px;
    border-bottom: 1px dashed rgba(122,160,210,0.08);
  }
  .vf-row:last-child { border-bottom: none; }
  .vf-ref { color: var(--ink-faint); flex-shrink: 0; min-width: 38px; }
  .vf-sub { color: var(--ink-dim); flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .vf-chip { font-size: 7px; letter-spacing: 0.12em; padding: 1.5px 7px; border-radius: 3px; border: 1px solid; flex-shrink: 0; }
  .vf-chip.affirm { color: var(--intel); border-color: rgba(61,240,138,0.4); background: var(--intel-dim); }
  .vf-chip.held   { color: var(--amber); border-color: rgba(255,176,0,0.4); background: var(--amber-dim); }
  .vf-chip.vetoed { color: var(--alert); border-color: rgba(255,77,94,0.45); background: var(--alert-dim); }

  .vf-foot { margin-top: auto; padding-top: 8px; display: flex; justify-content: space-between; align-items: center; }
  .micro { font-size: 7px; letter-spacing: 0.14em; color: var(--ink-faint); }
  /* ── honest empty state ── */
  .vf-empty { display: flex; flex-direction: column; align-items: center; gap: 6px; padding: 24px 10px; text-align: center; }
  .vf-empty-orb { width: 24px; height: 24px; border-radius: 50%; border: 1px dashed rgba(122,160,210,0.4);
    background: radial-gradient(circle, rgba(122,160,210,0.14), transparent 70%);
    animation: vf-empty-pulse 2.6s ease-in-out infinite; }
  @keyframes vf-empty-pulse { 0%,100% { opacity: 0.5; transform: scale(0.94); } 50% { opacity: 1; transform: scale(1.06); } }
  .vf-empty-t { font-size: 9px; letter-spacing: 0.2em; color: rgba(232,236,241,0.6); }
  .vf-empty-s { font-size: 8px; letter-spacing: 0.08em; color: rgba(122,160,210,0.5); }
  @media (prefers-reduced-motion: reduce) { .vf-empty-orb { animation: none; } }
  [role="button"] { cursor: pointer; }

  [role="button"]:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
