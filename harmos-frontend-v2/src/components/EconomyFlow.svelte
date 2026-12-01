<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // EconomyFlow — CREDIT FLOW · 24H (right rail, bottom slot)
  // ─────────────────────────────────────────────────────────────────────
  // The ledger's heartbeat compressed into a rail card: credits in vs
  // credits out, staking epoch, settled orders, channel volume. Unique
  // to this surface — the SystemDeck LEDGER cell holds balances, this
  // holds FLOW (deltas, not states). A mini in/out bar gives the rail
  // its only proportional graphic; no chart is repeated from elsewhere.
  //
  // DATA SOURCES (pre-existing wrappers only)
  //   gateway.ledger.financialSummary() · gateway.ledger.creditsBalance()
  //   gateway.machina.trades()          → orders settled + volume
  //   15s cadence; honest SIM/MOCK fallback, chipped.
  //
  // SIZE CONTRACT
  //   rail-fill flex twin of VerdictFeed — right rail terminates flush
  //   with the left rail (deck law: equal rails).
  // USPTO Patent #63/915,788 · Three sovereigns. One quorum.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway, api } from "../lib/api";
  import RevenueSplitRing from "./RevenueSplitRing.svelte";
  import { link, setProvenance } from "../lib/live.svelte";
  import type { Stat } from "../lib/mock";
  import { go } from "../lib/router.svelte";


  function onCardKey(e: KeyboardEvent, route: string): void {
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); go(route); }
  }

  type Any = Record<string, unknown>;

  const FALLBACK: Stat[] = [];   // no invented financials: an unread ledger stays unread

  let stats = $state<Stat[]>([]);
  let inPct = $state(0); // in-share of the flow bar; never seeded with a made-up ratio
  let level = $state<"live" | "sim" | "mock">("mock");

  const shown = $derived(stats.length ? stats : FALLBACK);

  function fmt(n: unknown, prefix = "", suffix = ""): string | null {
    const v = Number(n);
    if (!Number.isFinite(v)) return null;
    return `${prefix}${v.toLocaleString("en-US")}${suffix}`;
  }

  async function pull(): Promise<void> {
    // Ledger endpoints are auth-required — logged-out operators get the
    // honest SIM state without firing doomed requests (silences 401 noise).
    if (!api.hasToken()) {
      stats = [];
      inPct = 0;
      level = link.gatewayUp ? "sim" : "mock";
      setProvenance("economy-flow", level);
      return;
    }
    try {
      const [fin, bal, trades] = await Promise.all([
        gateway.ledger.financialSummary().catch(() => null) as Promise<Any | null>,
        gateway.ledger.creditsBalance().catch(() => null) as Promise<Any | null>,
        gateway.machina.trades().catch(() => null) as Promise<Any[] | Any | null>,
      ]);
      if (!fin && !bal) throw new Error("ledger unreachable");
      const inV = Number(fin?.credits_in ?? fin?.inflow ?? fin?.revenue ?? NaN);
      const outV = Number(fin?.credits_out ?? fin?.outflow ?? fin?.spent ?? NaN);
      const tradeList = Array.isArray(trades) ? trades : Array.isArray((trades as Any)?.trades) ? (trades as Any).trades as Any[] : [];
      const next: Stat[] = [];
      const inS = fmt(fin?.credits_in ?? fin?.inflow ?? fin?.revenue, "+");
      const outS = fmt(fin?.credits_out ?? fin?.outflow ?? fin?.spent, "−");
      if (inS) next.push({ label: "CREDITS IN", value: inS, tone: "intel" });
      if (outS) next.push({ label: "CREDITS OUT", value: outS, tone: "amber" });
      const epoch = fmt(fin?.epoch ?? fin?.pool_epoch);
      if (epoch) next.push({ label: "POOL EPOCH", value: epoch, tone: "proof" });
      next.push({ label: "ORDERS SETTLED", value: fmt(tradeList.length) ?? "—", tone: "intel" });
      const vol = fmt(fin?.channel_volume ?? fin?.volume, "", " cr");
      if (vol) next.push({ label: "CHANNEL VOLUME", value: vol, tone: "proof" });
      if (bal) {
        const b = fmt(bal.balance ?? bal.credits ?? bal.remaining);
        if (b) next.push({ label: "BALANCE", value: `${b} cr`, tone: "proof" });
      }
      if (Number.isFinite(inV) && Number.isFinite(outV) && inV + outV > 0) {
        inPct = Math.round((inV / (inV + outV)) * 100);
      }
      stats = next.length >= 3 ? next : [];
      level = stats.length ? "live" : link.gatewayUp ? "sim" : "mock";
    } catch {
      stats = [];
      level = link.gatewayUp ? "sim" : "mock";
    }
    setProvenance("economy-flow", stats.length ? "live" : level);
  }

  onMount(() => {
    void pull();
    const t = setInterval(() => void pull(), 15_000);
    return () => clearInterval(t);
  });
</script>

<div data-nav class="hud-panel eflow sweep card-lift rail-fill" style="--sweep-delay:5s" role="button" tabindex="0" onclick={() => go("/custodian")} onkeydown={(e) => onCardKey(e, "/custodian")} aria-label="Economy flow: credits last 24 hours, open Custodian" title="Open Custodian">
  <header class="hud-head">
    <span class="dot breathe" style="background:var(--aegis); box-shadow:0 0 8px var(--aegis)"></span>
    <div class="titles">
      <h3 class="hud-title" style="color:var(--aegis)">ECONOMY FLOW</h3>
      <p class="hud-sub">Credit and settlement flow over the ledger</p>
      <span class="hud-sub">CREDITS · 24H DELTA</span>
    </div>
    <span class="chip chip-{level}" title="Data source: {level}">{level}</span>
  </header>

  <!-- in/out share bar — rendered only from a real ledger read. A 0/100
       split with no data is itself a fabricated ratio. -->
  {#if stats.length}
    <div class="flowbar" role="img" aria-label="Credit in/out share: {inPct}% in, {100 - inPct}% out">
      <span class="fb-in" style="width:{inPct}%"></span>
      <span class="fb-out" style="width:{100 - inPct}%"></span>
    </div>
    <div class="flowbar-key mono">
      <span class="fk-in">IN {inPct}%</span>
      <span class="fk-out">OUT {100 - inPct}%</span>
    </div>
  {:else}
    <div class="ef-none mono">
      <span class="ef-none-orb" aria-hidden="true"></span>
      CREDIT FLOW OFFLINE
    </div>
  {/if}

  <!-- the 70/20/10 echo — compact twin of the Machina §23 hero ring;
       shares come from lib/revenue.ts so both surfaces stay in lockstep -->
  <RevenueSplitRing compact />

  <ul class="stats mono">
    {#each shown as s (s.label)}
      <li>
        <span class="k">{s.label}</span>
        <span
          class="v settle"
          class:intel={s.tone === "intel"}
          class:amber={s.tone === "amber"}
          class:proof={s.tone === "proof"}
        >{s.value}</span>
      </li>
    {:else}
      <li class="ef-empty mono">NO LEDGER ROWS SERVED</li>
    {/each}
  </ul>

  <footer class="ef-foot mono">
    <span class="micro">LEDGER · MACHINA</span>
    <span class="micro">15s CYCLE</span>
  </footer>
</div>



<p class="a11y-status" role="status" aria-live="polite">Economy source: {level}.</p>
<style>
  .eflow { padding: 12px 14px; display: flex; flex-direction: column; }

  .flowbar { display: flex; height: 4px; border-radius: 2px; overflow: hidden; margin-bottom: 4px; background: rgba(122,160,210,0.06); }
  .fb-in  { background: linear-gradient(90deg, var(--intel), rgba(61,240,138,0.55)); transition: width 0.6s var(--ease-out); }
  .fb-out { background: linear-gradient(90deg, rgba(255,176,0,0.55), var(--amber)); transition: width 0.6s var(--ease-out); }
  .flowbar-key { display: flex; justify-content: space-between; font-size: 6.5px; letter-spacing: 0.14em; margin-bottom: 8px; }
  .fk-in { color: var(--intel); } .fk-out { color: var(--amber); }

  /* rail-fill twin of VerdictFeed: absorbed slack becomes breathing room
     between ledger lines, not a black void above the footer. */
  .stats { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 3px; flex: 1; justify-content: space-evenly; }
  .stats li { display: flex; justify-content: space-between; align-items: baseline; font-size: 9px; }
  .k { color: var(--ink-faint); letter-spacing: 0.08em; }
  .v { font-weight: 600; color: var(--ink); }
  .v.intel { color: var(--intel); } .v.amber { color: var(--amber); } .v.proof { color: var(--proof); }

  .ef-foot { margin-top: auto; padding-top: 8px; display: flex; justify-content: space-between; align-items: center; }
  .micro { font-size: 7px; letter-spacing: 0.14em; color: var(--ink-faint); }
  /* ── honest no-data states ── */
  .ef-none { display: flex; align-items: center; justify-content: center; gap: 8px;
    font-size: 8.5px; letter-spacing: 0.18em; color: rgba(122,160,210,0.6);
    border: 1px dashed rgba(122,160,210,0.28); border-radius: 6px; padding: 10px 8px; margin: 2px 0 6px; }
  .ef-none-orb { width: 12px; height: 12px; border-radius: 50%; border: 1px dashed rgba(122,160,210,0.45);
    background: radial-gradient(circle, rgba(122,160,210,0.16), transparent 70%);
    animation: ef-none-pulse 2.6s ease-in-out infinite; }
  @keyframes ef-none-pulse { 0%,100% { opacity: 0.45; transform: scale(0.9); } 50% { opacity: 1; transform: scale(1.1); } }
  .ef-empty { justify-content: center; font-size: 8.5px; letter-spacing: 0.16em; color: rgba(122,160,210,0.5); padding: 10px 0; }
  @media (prefers-reduced-motion: reduce) { .ef-none-orb { animation: none; } }
  [role="button"] { cursor: pointer; }
  .hud-sub { margin: 2px 0 0; font-family: 'JetBrains Mono', ui-monospace, monospace; font-size: 7px; letter-spacing: .13em; color: rgba(180, 196, 214, 0.66); }

  [role="button"]:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }


  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
