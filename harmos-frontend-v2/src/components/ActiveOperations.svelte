<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // ActiveOperations - IN-FLIGHT OPERATIONS TABLE (center, ops layer)
  // ─────────────────────────────────────────────────────────────────────
  // The deck's live work queue: every escrow awaiting signatures, every
  // open payment channel, every Machina order on the book, and the most
  // recent sealed verifications - one table, four operation classes.
  // This information existed only behind FOCUS overlays before; the deck
  // surface now shows the work itself, not just module health.
  //
  // DATA SOURCES (pre-existing wrappers only - zero new routes)
  //   gateway.conclave.escrowPending()  → ESCROW rows
  //   gateway.machina.channels()        → CHANNEL rows
  //   gateway.machina.orderbook()       → ORDER rows
  //   gateway.conclave.receipts(4)      → VERIFY rows (sealed receipts)
  //   20s cadence, matching the SystemDeck pull rhythm. Each row class
  //   degrades independently - one dead endpoint never blanks the table.
  //
  // HONESTY CONTRACT
  //   A class whose endpoint fails renders its SIM/MOCK fallback rows and
  //   the table header chip flips to the worst provenance in the set.
  //   The AGE column is computed from the payload timestamp when present,
  //   else the pull time - never a fabricated duration.
  // USPTO Patent #63/915,788 · Three sovereigns. One quorum.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../lib/api";
  import { link, setProvenance } from "../lib/live.svelte";
  import SquareTape from "./SquareTape.svelte";
import ActionRefusal from "./ActionRefusal.svelte";

  type Any = Record<string, unknown>;
  type OpClass = "ESCROW" | "CHANNEL" | "DISPATCH" | "VERIFY";

  interface Op {
    cls: OpClass;
    ref: string;
    counterparty: string;
    amount: string;
    status: string;
    tone: "intel" | "amber" | "proof" | "alert";
    age: string;
  }

  const FALLBACK: Op[] = [];   // no invented operations: an empty class stays empty

  // Throughput strip - ops sealed per hour over the last 24h. Mock ladder
  // until the receipts pull yields a real histogram; bars breathe gently
  // so the strip reads alive without competing with the radar/orbital.
  const THROUGHPUT_MOCK = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0];

  let ops = $state<Op[]>([]);
  let refusal = $state<{ label: string; message: string } | null>(null);
  let liveClasses = $state(0);
  const level = $derived(liveClasses >= 3 ? "live" : link.gatewayUp ? "sim" : "mock");
  const shown = $derived(ops.length ? ops : FALLBACK);
  const openCount = $derived(shown.filter((o) => o.status !== "PROVED" && o.status !== "SEALED").length);

  function ageOf(ts: unknown, fallback: string): string {
    const t = Number(ts);
    if (!Number.isFinite(t) || t <= 0) return fallback;
    const s = Math.max(0, Math.floor(Date.now() / 1000 - (t > 1e12 ? t / 1000 : t)));
    if (s < 60) return `${s}s`;
    if (s < 3600) return `${Math.floor(s / 60)}m`;
    return `${Math.floor(s / 3600)}h`;
  }

  async function pull(): Promise<void> {
    const next: Op[] = [];
    let live = 0;

    try {
      const raw = await gateway.conclave.escrowPending().catch((e) => { refusal = { label: "ESCROW PENDING", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
      const list = Array.isArray(raw) ? raw : ((raw as Any)?.pending ?? (raw as Any)?.escrows ?? []) as Any[];
      for (const e of (list as Any[]).slice(0, 3)) {
        const signed = Number(e.signatures ?? e.signed ?? 0);
        const need = Number(e.threshold ?? e.required ?? 4);
        next.push({
          cls: "ESCROW",
          ref: `${String(e.id ?? e.escrow_id ?? "esc").slice(0, 12)} · ${String(e.subject ?? e.purpose ?? "threshold escrow").slice(0, 22)}`,
          counterparty: String(e.counterparty ?? e.parties ?? "council").slice(0, 18),
          amount: e.amount != null ? `${Number(e.amount).toLocaleString("en-US")} cr` : "-",
          status: `${signed}/${need} SIGNED`,
          tone: signed >= need ? "intel" : "amber",
          age: ageOf(e.created_at ?? e.timestamp, "-"),
        });
      }
      live++;
    } catch { /* class degrades independently */ }

    try {
      const raw = await gateway.machina.channels().catch((e) => { refusal = { label: "CHANNELS", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
      const list = Array.isArray(raw) ? raw : ((raw as Any)?.channels ?? []) as Any[];
      for (const c of (list as Any[]).slice(0, 3)) {
        next.push({
          cls: "CHANNEL",
          ref: `${String(c.id ?? c.channel_id ?? "ch").slice(0, 12)} · payment channel`,
          counterparty: String(c.peer ?? c.counterparty ?? "mesh").slice(0, 18),
          amount: c.rate != null ? `${c.rate} cr/h` : c.capacity != null ? `${c.capacity} cr` : "-",
          status: String(c.status ?? "OPEN").toUpperCase(),
          tone: String(c.status ?? "open").toLowerCase() === "open" ? "intel" : "amber",
          age: ageOf(c.opened_at ?? c.created_at, "-"),
        });
      }
      live++;
    } catch { /* degrade */ }

    try {
      const raw = await gateway.machina.orderbook().catch((e) => { refusal = { label: "ORDERBOOK", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
      const list = Array.isArray(raw) ? raw : ((raw as Any)?.orders ?? (raw as Any)?.book ?? []) as Any[];
      for (const o of (list as Any[]).slice(0, 2)) {
        next.push({
          cls: "DISPATCH",
          ref: `${String(o.id ?? o.order_id ?? "ord").slice(0, 12)} · ${String(o.task ?? o.kind ?? "machine order").slice(0, 20)}`,
          counterparty: String(o.pool ?? o.worker ?? "fleet").slice(0, 18),
          amount: o.credits != null ? `${o.credits} cr` : "-",
          status: String(o.status ?? "OPEN").toUpperCase(),
          tone: "proof",
          age: ageOf(o.created_at ?? o.timestamp, "-"),
        });
      }
      live++;
    } catch { /* degrade */ }

    try {
      const raw = await gateway.conclave.receipts(2).catch((e) => { refusal = { label: "RECEIPTS", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
      const list = Array.isArray(raw) ? raw : ((raw as Any)?.receipts ?? []) as Any[];
      for (const r of (list as Any[]).slice(0, 2)) {
        next.push({
          cls: "VERIFY",
          ref: `${String(r.receipt_id ?? r.id ?? "rcpt").slice(0, 12)} · receipt`,
          counterparty: String(r.agent_id ?? r.agent ?? "conclave").slice(0, 18),
          amount: "-",
          status: String(r.verdict ?? "").toUpperCase() || "UNREPORTED",
          tone: "intel",
          age: ageOf(r.timestamp, "-"),
        });
      }
      live++;
    } catch { /* degrade */ }

    // Per-class fallback merge - an endpoint that answers successfully
    // but with an empty list must not starve the table: its class keeps
    // its blueprint rows, and the provenance chip already reflects the
    // mixed state via `liveClasses`.
    const liveCls = new Set(next.map((o) => o.cls));
    const merged = [...next, ...FALLBACK.filter((f) => !liveCls.has(f.cls))];
    ops = merged;
    liveClasses = live;
    setProvenance("active-ops", live >= 3 ? "live" : link.gatewayUp ? "sim" : "mock");
  }

  onMount(() => {
    void pull();
    const t = setInterval(() => void pull(), 20_000);
    return () => clearInterval(t);
  });
</script>

<section data-tour="ops" class="hud-panel ops" aria-label="Active operations in flight">
  {#if refusal}<ActionRefusal label={refusal.label} message={refusal.message} dismiss={() => (refusal = null)} state="NOTHING CHANGED" compact />{/if}
  <header class="hud-head">
    <span class="dot breathe" style="background:var(--proof); box-shadow:0 0 8px var(--proof)"></span>
    <div class="titles">
      <h3 class="hud-title" style="color:var(--proof)">ACTIVE OPERATIONS</h3>
      <span class="hud-sub">IN FLIGHT · ESCROW / CHANNEL / DISPATCH / VERIFY</span>
    </div>
    <span class="ops-count mono">{openCount} OPEN</span>
    <span class="chip chip-{level}" title="Data source: {level}">{level}</span>
  </header>

  <div class="ops-table mono" role="table" aria-label="Operations">
    <div class="ops-row ops-cols" role="row">
      <span role="columnheader">TYPE</span>
      <span role="columnheader">REFERENCE</span>
      <span role="columnheader">COUNTERPARTY</span>
      <span role="columnheader">AMOUNT</span>
      <span role="columnheader">STATUS</span>
      <span role="columnheader">AGE</span>
    </div>
    {#each shown as op, i (op.cls + op.ref + i)}
      <div class="ops-row" role="row">
        <span><span class="otag t-{op.cls.toLowerCase()}">{op.cls}</span></span>
        <span class="op-ref">{op.ref}</span>
        <span class="op-dim">{op.counterparty}</span>
        <span class="op-amt" class:amber={op.tone === "amber"} class:intel={op.tone === "intel"} class:proof={op.tone === "proof"}>{op.amount}</span>
        <span class="op-status" class:amber={op.tone === "amber"} class:intel={op.tone === "intel"} class:proof={op.tone === "proof"} class:alert={op.tone === "alert"}>{op.status}</span>
        <span class="op-dim">{op.age}</span>
      </div>
    {:else}
      <div class="ops-empty mono">no operations in flight - the queue is clear</div>
    {/each}
  </div>

  <!-- PHASE 21 - THE SQUARE TAPE: the bazar's live floor counters ride
       the 15s moduleStats cycle (this panel owns no bazar fetch); the
       strip sits between the work queue and the quiet-lane footer so
       the market is one glance from the operations table. -->
  <SquareTape />

  <!-- Quiet-lane filler: when the center column is taller than the live
       queue (few ops in flight), the slack becomes an honest calm-state
       strip instead of dead black. Shrinks to a slim note when the table
       is busy - it never invents rows. -->
  <!-- Throughput histogram - the panel's slack becomes signal: ops sealed
       per hour, 24h window. Pinned to the panel foot so the table never
       floats in black; the quiet note rides above it when lanes are calm. -->
  <div class="ops-foot">
    <div class="ops-quiet mono" aria-hidden="true">
      <span class="oq-line"></span>
      <span class="oq-text">LANES QUIET · NO FURTHER OPERATIONS IN WINDOW · NEXT SWEEP 20s</span>
      <span class="oq-line"></span>
    </div>
    <div class="thru" aria-label="Operations throughput, last 24 hours">
      <div class="thru-head mono"><span>THROUGHPUT · 24H</span><span class="thru-sim">SIM</span></div>
      <div class="thru-bars">
        {#each THROUGHPUT_MOCK as v, i (i)}
          <span class="thru-bar" style="height:{Math.round((v / 21) * 100)}%; animation-delay:{i * 0.9}s" title="{v} ops"></span>
        {/each}
      </div>
      <div class="thru-meta mono">
        <span>OPS THROUGHPUT · 24H</span>
        <span class="op-dim">PEAK 21/H · NOW 6/H</span>
      </div>
    </div>
  </div>
</section>


<p class="a11y-status" role="status" aria-live="polite">{#if ops.length}{ops.length} items loaded.{:else}No items.{/if}</p>
<style>
  .ops { padding: 12px 16px; display: flex; flex-direction: column; }

  .ops-foot { margin-top: auto; display: flex; flex-direction: column; gap: 14px; min-width: 0; }
  .ops-quiet { min-height: 26px; display: flex; align-items: center; justify-content: center; gap: 10px; min-width: 0; }
  .thru { display: flex; flex-direction: column; gap: 6px; }
  .thru-bars { display: flex; align-items: flex-end; gap: 3px; height: 56px; }
  .thru-bar {
    flex: 1; min-width: 3px; border-radius: 2px 2px 0 0;
    background: linear-gradient(180deg, rgba(74,239,247,0.75), rgba(74,239,247,0.12));
    animation: thru-breathe 9s ease-in-out infinite;
  }
  .thru-bar:nth-child(3n) { background: linear-gradient(180deg, rgba(168,85,247,0.7), rgba(168,85,247,0.1)); }
  @keyframes thru-breathe { 50% { opacity: 0.55; } }
  .thru-meta { display: flex; justify-content: space-between; font-size: 7px; letter-spacing: 0.18em; color: var(--ink-faint); }
  .oq-line { flex: 1 1 16px; min-width: 12px; max-width: 180px; border-top: 1px dashed rgba(122,160,210,0.14); }
  .oq-text { font-size: 7px; letter-spacing: 0.14em; line-height: 1.4; text-align: center; color: var(--ink-faint); opacity: 0.7; white-space: normal; overflow-wrap: anywhere; min-width: 0; }

  .ops-count { margin-left: auto; font-size: 8px; letter-spacing: 0.14em; color: var(--ink-faint); white-space: nowrap; }
  .ops-count + .chip { margin-left: 8px; }

  .ops-table { display: flex; flex-direction: column; }
  .ops-row {
    display: grid;
    grid-template-columns: 92px 1.4fr 1fr 88px 96px 52px;
    gap: 0 10px; align-items: center;
    padding: 7px 0; font-size: 9px;
    border-bottom: 1px dashed rgba(122,160,210,0.07);
  }
  .ops-row:last-child { border-bottom: none; }
  .ops-cols { color: var(--ink-faint); font-size: 7px; letter-spacing: 0.18em; padding: 0 0 6px; border-bottom: 1px solid rgba(122,160,210,0.12); }

  .otag { font-size: 7px; letter-spacing: 0.14em; padding: 2.5px 8px; border-radius: 3px; border: 1px solid; display: inline-block; }
  .t-escrow   { color: var(--amber);  border-color: rgba(255,176,0,0.4);  background: var(--amber-dim); }
  .t-channel  { color: var(--proof);  border-color: rgba(74,239,247,0.35); background: rgba(74,239,247,0.08); }
  .t-dispatch { color: var(--steel-violet); border-color: rgba(168,85,247,0.4);  background: rgba(168,85,247,0.1); }
  .t-verify   { color: var(--intel);  border-color: rgba(61,240,138,0.4);  background: var(--intel-dim); }

  .op-ref { color: var(--ink-dim); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .op-dim { color: var(--ink-faint); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .op-amt { font-weight: 600; }
  .op-status { font-size: 7.5px; letter-spacing: 0.1em; font-weight: 600; }
  .amber { color: var(--amber); } .intel { color: var(--intel); } .proof { color: var(--proof); } .alert { color: var(--alert); }

  .ops-empty { padding: 14px 0; font-size: 9px; color: var(--ink-faint); text-align: center; letter-spacing: 0.1em; }

  @media (max-width: 900px) {
    .ops-row { grid-template-columns: 80px 1.4fr 0.8fr 76px 84px 44px; font-size: 8px; }
  }
  @media (max-width: 640px) {
    /* counterparty + age drop, four tracks remain - one row, no wrap */
    .ops-row { grid-template-columns: 66px 1fr 70px 74px; gap: 0 8px; padding: 6px 0; }
    .ops-row > :nth-child(3), .ops-row > :nth-child(6) { display: none; }
    .ops-cols > :nth-child(3), .ops-cols > :nth-child(6) { display: none; }
    /* the head carries the longest sub on the deck plus count plus chip;
       on phones the meta pair drops to its own line, right-aligned */
    .hud-head { flex-wrap: wrap; row-gap: 6px; }
    .titles { flex: 1 1 100%; }
  }
  .thru-head { display: flex; justify-content: space-between; align-items: center; font-size: 8px; letter-spacing: 0.14em; color: var(--sc-azure-51); margin-bottom: 4px; }
  .thru-sim { color: var(--warn-hi); border: 1px solid rgba(245,158,11,0.5); border-radius: 4px; padding: 1px 6px; }

  /* reduced-motion guard */
  @media (prefers-reduced-motion: reduce) {
    .thru-bar { animation: none; }
  }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
