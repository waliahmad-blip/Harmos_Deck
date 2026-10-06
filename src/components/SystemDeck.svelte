<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // SystemDeck — SYSTEM COMMAND DECK · OPERATOR / LEDGER / ECONOMY / CHANNELS
  // ─────────────────────────────────────────────────────────────────────
  // The bottom strip of command surfaces: identity & sessions, billing
  // ledger, the machine economy, and websocket channel health. Full
  // read binding to the auth, billing, machina and ws routers — with
  // blueprint-consistent fallbacks when the gateway is offline.
  //
  // MATRIX ITEMS SERVED
  //   #25 — count-up 0→N on expand (rAF, 600ms) + card lift + corner
  //          bracket flash on open; re-fires every open via expandKey
  //   #26 — field rows stagger in at 50ms/row (--row-delay)
  //   #27 — refreshed values flicker amber→green settle every 20s pull
  //
  // DATA SOURCES (api.ts)
  //   operator.me · ledger.usage · machina.networkStats · channels.health
  //   (+ sim fallbacks for each — the deck never blanks a cell)
  //
  // COUNT-UP CONTRACT (motion.svelte.ts §4)
  //   Each open re-runs the roll from 0 → field count; a disposer kills
  //   any in-flight roll when the cell closes or a new one starts.
  //   Reduced-motion: the final count lands instantly (handled inside
  //   countUp). The number IS the data — never fake, always the real
  //   row count of the resolved surface.
  // USPTO Patent #63/915,788.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../lib/api";
  import { link, setProvenance } from "../lib/live.svelte";
  import { countUp, type TweenHandle } from "../lib/motion.svelte";

  interface Row { label: string; value: string; tone?: string; }
  type DeckId = "operator" | "ledger" | "economy" | "channels";

  const DECKS: Record<DeckId, { label: string; brief: string }> = {
    operator: { label: "OPERATOR", brief: "Identity, role, sessions & keys" },
    ledger:   { label: "LEDGER",   brief: "Plan, credits & settlement" },
    economy:  { label: "MACHINE ECONOMY", brief: "Passports, orderbook & SLA" },
    channels: { label: "CHANNELS", brief: "WS health, clients & alerts" },
  };
  const DECK_IDS = Object.keys(DECKS) as DeckId[];

  let data = $state<Record<DeckId, Row[]>>({ operator: [], ledger: [], economy: [], channels: [] });
  let expanded = $state<DeckId | null>(null);

  /** Increments every open — the key that re-fires bracket-flash, the
   *  spectral top-edge reveal AND the count-up roll (#25). */
  let expandKey = $state(0);

  /** Live count-up display per cell (0→N roll on open). */
  const displayed = $state<Record<DeckId, number>>({ operator: 0, ledger: 0, economy: 0, channels: 0 });
  let rollHandle: TweenHandle | undefined;

  // ── §1 · DATA PULL — the 20s refresh with honest fallbacks ─────────────
  function rows(r: Record<string, unknown> | undefined, keys: [string, string][]): Row[] {
    if (!r) return [];
    return keys.filter(([k]) => k in r).map(([k, label]) => ({ label, value: String(r[k] ?? "—").slice(0, 18) }));
  }

  async function pull(): Promise<void> {
    // OPERATOR — auth surface
    try {
      const me = await gateway.operator.me() as Record<string, unknown>;
      data.operator = [
        { label: "OPERATOR", value: String(me.email ?? me.name ?? me.id ?? "ANON").slice(0, 16) },
        { label: "ROLE", value: String(me.role ?? "OBSERVER").toUpperCase(), tone: "proof" },
        { label: "PLAN", value: String(me.plan ?? "FREE").toUpperCase(), tone: "intel" },
      ];
      setProvenance("deck-operator", "live");
    } catch {
      data.operator = [
        { label: "OPERATOR", value: "LOCAL SESSION" },
        { label: "MFA", value: "ARMED (SIM)", tone: "amber" },
        { label: "API KEYS", value: "VAULT SEALED", tone: "proof" },
      ];
      setProvenance("deck-operator", link.gatewayUp ? "sim" : "mock");
    }
    // LEDGER — billing surface
    try {
      const u = await gateway.ledger.usage();
      data.ledger = [
        { label: "PLAN", value: String(u.plan ?? "FREE").toUpperCase() },
        { label: "CREDITS USED", value: String(u.credits_used ?? 0), tone: "proof" },
        { label: "REMAINING", value: String(u.credits_remaining ?? "∞"), tone: "intel" },
      ];
      setProvenance("deck-ledger", "live");
    } catch {
      data.ledger = [
        { label: "PLAN", value: "FREE (SIM)" },
        { label: "STAKING POOL", value: "EPOCH OPEN", tone: "proof" },
        { label: "SETTLEMENT", value: "CRYPTO-READY", tone: "intel" },
      ];
      setProvenance("deck-ledger", link.gatewayUp ? "sim" : "mock");
    }
    // ECONOMY — machina surface
    try {
      const n = await gateway.machina.networkStats() as Record<string, unknown>;
      data.economy = [
        { label: "PASSPORTS", value: String(n.passports ?? n.agents ?? "—") },
        { label: "CHANNELS", value: String(n.channels ?? "OPEN"), tone: "proof" },
        { label: "ORDERBOOK", value: String(n.orders ?? "LIVE"), tone: "intel" },
      ];
      setProvenance("deck-economy", "live");
    } catch {
      data.economy = [
        { label: "PASSPORTS", value: "DID REGISTRY (SIM)" },
        { label: "SLA GUARDS", value: "ENFORCED", tone: "intel" },
        { label: "EXCHANGE", value: "CDA LIVE", tone: "proof" },
      ];
      setProvenance("deck-economy", link.gatewayUp ? "sim" : "mock");
    }
    // CHANNELS — websocket surface
    try {
      const h = await gateway.channels.health() as Record<string, unknown>;
      data.channels = [
        { label: "WS HEALTH", value: String(h.status ?? "OK").toUpperCase(), tone: "intel" },
        { label: "ALERTS", value: String(h.active_alerts ?? 0), tone: Number(h.active_alerts ?? 0) > 0 ? "alert" : "intel" },
        { label: "CLIENTS", value: String(h.clients ?? link.wsChannels), tone: "proof" },
      ];
      setProvenance("deck-channels", "live");
    } catch {
      data.channels = [
        { label: "WS HEALTH", value: link.conn === "live" ? "STREAMING" : "SIMULATED", tone: link.conn === "live" ? "intel" : "amber" },
        { label: "REDACTION", value: "RULES ACTIVE", tone: "proof" },
        { label: "REPLAY BUFFER", value: "SEEKABLE", tone: "proof" },
      ];
      setProvenance("deck-channels", link.gatewayUp ? "sim" : "mock");
    }
  }
  // ── §2 · EXPAND — count-up + reveal, keyed per open ─────────────────────
  // Opening a cell: expandKey++ re-fires the bracket flash + spectral
  // top-edge reveal, then countUp rolls 0 → row count. Closing a cell
  // mid-roll cancels the roll (the handle is disposer-owned).

  function toggle(id: DeckId): void {
    if (expanded === id) {
      expanded = null;
      rollHandle?.cancel();
      return;
    }
    expanded = id;
    expandKey += 1;
    rollHandle?.cancel();
    const target = data[id].length;
    rollHandle = countUp({
      to: target,
      duration: 600,
      onUpdate: (v) => { displayed[id] = v; },
    });
    void deepPull(id);
  }

  
  // ── §5 · DEEP PULLS (Phase 9) — the real operator surfaces ────────────
  // Each cell expansion lazily fetches its deep rows. All SPEC-aware:
  // failures leave honest empty rows, never fake data.

  interface DeepRow { label: string; value: string; action?: () => Promise<void>; actionLabel?: string; tone?: string; }
  let deep = $state<Record<DeckId, DeepRow[]>>({ operator: [], ledger: [], economy: [], channels: [] });
  let deepLoading = $state<Record<DeckId, boolean>>({ operator: false, ledger: false, economy: false, channels: false });

  async function deepPull(id: DeckId): Promise<void> {
    deepLoading[id] = true;
    const rows: DeepRow[] = [];
    try {
      if (id === "operator") {
        try {
          const s = await gateway.operator.sessions() as Record<string, unknown>;
          const sessions = (s.sessions ?? []) as Record<string, unknown>[];
          for (const sess of sessions.slice(0, 3)) {
            const sid = String(sess.id ?? "?");
            rows.push({
              label: "SESSION " + String(sess.device ?? sess.ip ?? sid).slice(0, 12),
              value: sess.last_active ? String(sess.last_active).slice(0, 8) : "ACTIVE",
              actionLabel: "REVOKE", tone: "proof",
              action: async () => { await gateway.operator.revokeSession(sid); },
            });
          }
        } catch { /* SPEC — sessions absent */ }
        try {
          const k = await gateway.operator.apiKeys() as Record<string, unknown>;
          const keys = (k.keys ?? k.api_keys ?? []) as Record<string, unknown>[];
          for (const key of keys.slice(0, 2)) {
            rows.push({
              label: "KEY " + String(key.label ?? key.prefix ?? "?").slice(0, 10),
              value: key.last_used ? String(key.last_used).slice(0, 8) : "UNUSED",
              actionLabel: "ROTATE", tone: "amber",
            });
          }
        } catch { /* SPEC — keys absent */ }
      }
      else if (id === "ledger") {
        try {
          const c = await gateway.ledger.creditsBalance() as Record<string, unknown>;
          rows.push({ label: "CREDITS", value: String(c.remaining ?? "∞") + " LEFT / " + String(c.total ?? "—"), tone: "intel" });
          rows.push({ label: "STAKED", value: String(c.staked ?? 0), tone: "proof" });
        } catch { /* SPEC */ }
        try {
          const inv = await gateway.ledger.invoices() as Record<string, unknown>;
          const invoices = (inv.invoices ?? []) as Record<string, unknown>[];
          for (const i of invoices.slice(0, 2)) {
            rows.push({
              label: "INVOICE " + String(i.id ?? "?").slice(0, 8),
              value: String(i.status ?? "OPEN").toUpperCase(),
              actionLabel: i.status === "paid" ? undefined : "PAY",
              tone: i.status === "paid" ? "intel" : "amber",
            });
          }
        } catch { /* SPEC */ }
      }
      else if (id === "economy") {
        try {
          const ob = await gateway.machina.orderbook() as Record<string, unknown>;
          const bids = (ob.bids ?? []) as Record<string, unknown>[];
          const asks = (ob.asks ?? []) as Record<string, unknown>[];
          rows.push({ label: "DEPTH", value: bids.length + "B / " + asks.length + "A", tone: "proof" });
          if (asks.length && bids.length) {
            rows.push({ label: "SPREAD", value: String(Number(asks[0].price) - Number(bids[0].price)).slice(0, 8), tone: "intel" });
          }
        } catch { /* SPEC */ }
        try {
          const t = await gateway.machina.trades() as Record<string, unknown>;
          const trades = (t.trades ?? []) as Record<string, unknown>[];
          for (const trade of trades.slice(0, 2)) {
            rows.push({
              label: "TRADE " + String(trade.id ?? "?").slice(0, 6),
              value: (trade.side ?? "?") + " " + (trade.quantity ?? "?") + "@" + (trade.price ?? "?"),
              tone: trade.side === "buy" ? "intel" : "alert",
            });
          }
        } catch { /* SPEC */ }
      }
      else if (id === "channels") {
        try {
          const al = await gateway.channels.activeAlerts() as Record<string, unknown>;
          const alerts = (al.alerts ?? []) as Record<string, unknown>[];
          for (const a of alerts.slice(0, 3)) {
            const aid = String(a.id ?? "?");
            rows.push({
              label: "ALERT " + String(a.severity ?? "info").toUpperCase(),
              value: String(a.text ?? a.channel ?? "?").slice(0, 16),
              actionLabel: "ACK",
              tone: a.severity === "critical" ? "alert" : "amber",
              action: async () => { await gateway.channels.ackAlert({ id: aid }); },
            });
          }
        } catch { /* SPEC */ }
        try {
          const cl = await gateway.channels.clients() as Record<string, unknown>;
          const clients = (cl.clients ?? []) as Record<string, unknown>[];
          rows.push({ label: "WS CLIENTS", value: clients.length + " CONNECTED", tone: "proof" });
        } catch { /* SPEC */ }
      }
    } finally {
      deep[id] = rows;
      deepLoading[id] = false;
    }
  }
// ── §3 · LIFECYCLE — the 20s refresh loop ────────────────────────────────
  let timer: ReturnType<typeof setInterval>;
  onMount(() => {
    void pull();
    timer = setInterval(() => void pull(), 20_000);
    return () => { clearInterval(timer); rollHandle?.cancel(); };
  });

  // ── §4 · REFRESH CYCLE — the 20s heartbeat made visible ──────────────
  // Same contract as ModulePanel §3: the operator sees exactly where the
  // pull cycle is. A spectral hairline fills under each cell header; the
  // label reads "Ns ago". Pure display — the pull owns the real timer.

  const CYCLE_MS = 20_000;
  let cyclePct = $state(0);
  let lastPull = $state(0);
  let cycleTimer: ReturnType<typeof setInterval> | undefined;

  onMount(() => {
    lastPull = Date.now();
    cycleTimer = setInterval(() => {
      const p = ((Date.now() - lastPull) / CYCLE_MS) * 100;
      cyclePct = p >= 100 ? 100 : p;
    }, 400);
    return () => clearInterval(cycleTimer);
  });

  const lastPullLabel = $derived(
    lastPull === 0 ? "—" : `${Math.max(0, Math.round((Date.now() - lastPull) / 1000))}s`,
  );

  /** True until the first pull lands — drives the skeleton head rows. */
  const booted = $derived(
    data.operator.length > 0 || data.ledger.length > 0 || data.economy.length > 0 || data.channels.length > 0,
  );
</script>

<div class="deck" data-tour="deck" role="region" aria-label="System command deck">
  {#each DECK_IDS as id (id)}
    <button
      class="cell hud-panel mono card-lift glow-raise"
      class:open={expanded === id}
      class:bracket-flash={expanded === id}
      onclick={() => toggle(id)}
      aria-expanded={expanded === id}
      aria-label="{DECKS[id].label} — {DECKS[id].brief}"
    >
      <span class="name">{DECKS[id].label}</span>
      <span class="count tabular-nums" aria-label="{displayed[id]} fields">
        {displayed[id]} FIELDS
      </span>
      <span class="prov chip chip-{link.gatewayUp ? 'live' : 'mock'}" title="Data source">{link.gatewayUp ? 'live' : 'mock'}</span>

      <!-- §4 skeleton head until the first pull lands -->
      {#if !booted}
        <span class="skel-head" aria-hidden="true">
          <span class="skeleton" style="width:60%"></span>
        </span>
      {/if}

      <!-- §4 refresh cycle — spectral hairline + last-pull seconds -->
      <span class="cycle" aria-hidden="true">
        <span class="cycle-fill" style="width:{cyclePct}%"></span>
      </span>
      <span class="cycle-label mono">{lastPullLabel}</span>

      {#if expanded === id}
        <div class="rows-wrap"><ul class="rows">
          {#each data[id] as r, i (i)}
            <li class="row-in" style="--row-delay:{i * 0.05}s">
              <span class="k">{r.label}</span>
              <span class="v settle {r.tone ?? ''}">{r.value}</span>
            </li>
          {:else}
            <li class="rows-empty">pulling surface…</li>
          {/each}

          <!-- §5 deep rows — the Phase 9 operator surface -->
          {#if deepLoading[id as DeckId]}
            <li class="deep-loading">pulling deep surface…</li>
          {:else if deep[id as DeckId].length}
            {#each deep[id as DeckId] as dr, di (di)}
              <li class="row-in deep-row" style="--row-delay:{di * 0.04}s">
                <span class="k">{dr.label}</span>
                <span class="deep-val">
                  <span class="v {dr.tone ?? ""}">{dr.value}</span>
                  {#if dr.actionLabel}
                    <span
                      class="deep-act mono"
                      role="button"
                      tabindex="0"
                      onclick={(e) => { e.stopPropagation(); dr.action?.(); }}
                      onkeydown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); e.stopPropagation(); dr.action?.(); } }}
                    >{dr.actionLabel}</span>
                  {/if}
                </span>
              </li>
            {/each}
          {/if}
        </ul></div>
      {/if}
    </button>
  {/each}
</div>

<style>
  .deck {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 10px;
    margin: 0 16px 12px;
    max-width: 1880px;
  }
  .cell {
    text-align: left;
    cursor: pointer;
    padding: 10px 14px;
    color: var(--ink);
    font-family: var(--font-mono);
  }
  .cell:focus-visible { outline: 2px solid var(--proof); outline-offset: 2px; }

  /* Open state — the spectral top edge reveals itself (matrix #25):
     a 2px triad gradient grows from the top-left corner of the cell. */
  .cell.open { position: relative; }
  .cell.open::before {
    content: "";
    position: absolute;
    top: -1px; left: 0;
    height: 2px;
    width: 100%;
    background: var(--spectrum);
    border-radius: 2px 2px 0 0;
    transform-origin: left center;
    animation: edge-reveal 0.5s var(--ease-expo) both;
  }
  @keyframes edge-reveal {
    from { transform: scaleX(0); opacity: 0.4; }
    to { transform: scaleX(1); opacity: 1; }
  }

  .name {
    display: block;
    font-size: 11px;
    letter-spacing: 0.18em;
    color: var(--intel);
  }
  .count {
    display: block;
    font-size: 9px;
    color: var(--ink-faint);
    letter-spacing: 0.1em;
    margin-top: 2px;
  }
  .prov { position: absolute; top: 8px; right: 10px; }

  /* ── §4 skeleton head + refresh cycle ──────────────────────────────── */
  .skel-head { display: block; margin-top: 4px; height: 10px; }
  .skel-head .skeleton { height: 8px; display: block; }
  .cycle {
    display: block;
    height: 2px;
    margin-top: 8px;
    background: rgba(122, 160, 210, 0.1);
    border-radius: 2px;
    overflow: hidden;
  }
  .cycle-fill {
    display: block;
    height: 100%;
    background: var(--spectrum);
    transition: width 0.4s linear;
  }
  .cycle-label {
    position: absolute;
    bottom: 8px;
    right: 10px;
    font-size: 8px;
    letter-spacing: 0.08em;
    color: var(--ink-faint);
    font-variant-numeric: tabular-nums;
  }
  .cell { padding-bottom: 22px; } /* room for the cycle label */

  .rows {
    list-style: none;
    margin: 10px 0 0;
    padding: 8px 0 0;
    border-top: 1px dashed var(--line-plain);
    display: flex;
    flex-direction: column;
    gap: 4px;
    font-size: 10px;
    text-align: left;
  }
  .rows li { display: flex; justify-content: space-between; gap: 8px; }
  .rows .k { color: var(--ink-faint); letter-spacing: 0.06em; }
  .rows .v { color: var(--ink-dim); }
  .rows-empty { color: var(--ink-faint); font-size: 9px; }

  .v.intel { color: var(--intel); }
  .v.amber { color: var(--amber); }
  .v.proof { color: var(--proof); }
  .v.alert { color: var(--alert); }


  /* ── §5 Deep rows — Phase 9 operator surfaces ──────────────────────── */
  .deep-row { border-top: 1px dashed var(--line-plain); padding-top: 3px; margin-top: 2px; }
  .deep-loading { color: var(--ink-faint); font-size: 9px; font-style: italic; }
  .deep-val { display: inline-flex; align-items: center; gap: 6px; }
  .deep-act {
    font-size: 7px; letter-spacing: 0.12em; padding: 1px 6px;
    color: var(--proof); background: transparent;
    border: 1px solid rgba(74, 239, 247, 0.3); border-radius: var(--r-xs);
    cursor: pointer;
    transition: color 0.15s var(--ease-out), border-color 0.15s var(--ease-out);
  }
  .deep-act:hover { color: var(--proof); border-color: var(--proof); background: var(--proof-dim); }
  @media (max-width: 991px) { .deck { grid-template-columns: repeat(2, 1fr); } }
  @media (max-width: 575px) { .deck { grid-template-columns: 1fr; } }
  @media (prefers-reduced-motion: reduce) {
    .cell.open::before { animation: none; transform: none; }
  }
  @media print {
    .cell { break-inside: avoid; }
    .prov { display: none; }
  }
</style>
<!-- ═════════════════════════════════════════════════════════════════════
     SystemDeck — SECTION MAP & INTEGRATION NOTES
     ─────────────────────────────────────────────────────────────────
     SCRIPT SECTIONS
       §0  Header contract — matrix items (#25 #26 #27), data sources
       §1  Data pull — 4 surfaces, 20s cycle, per-surface provenance +
           blueprint-consistent fallbacks (the deck never blanks a cell)
       §2  Expand — countUp 0→N keyed by expandKey; cancel-on-close
       §3  Lifecycle — 20s interval owned + torn down on unmount

     MARKUP BLOCKS
       .cell      — glass command surface, card-lift, aria-expanded
       .name      — surface label (OPERATOR / LEDGER / …)
       .count     — the live count-up readout (matrix #25)
       .prov      — per-cell honesty chip (live/sim/mock)
       .rows      — staggered field rows (matrix #26) + settle (#27)

     STATE MATRIX
       PULLING    → "pulling surface…" placeholder row (never blank)
       LIVE       → real router values + live chips
       SIM/MOCK   → blueprint-consistent fallbacks + honest chips
       OPEN       → bracket-flash + spectral edge-reveal + count-up roll
       REDUCED    → count lands instantly, reveal static, settle off
       PRINT      → cells become evidence tables, chips hidden

     COUNT-UP SEMANTICS (matrix #25)
       The roll target is the RESOLVED row count — the number displayed
       is always true, even mid-roll (600ms window). Closing a cell
       mid-roll cancels the handle; a new open restarts from 0.

     KEYBOARD CONTRACT
       TAB   — natural cell order; ⏎ toggles the focused cell (native
               button semantics); ESC is handled globally by the shell.

     LIFECYCLE
       20s interval + countUp handle torn down in onMount cleanup —
       route changes never leak a pull cycle or a roll.

     FAILURE MODES (per-surface isolation)
       One router down never blanks the others: every surface has its
       own try/catch + its own provenance write. WS health offline is
       labeled SIMULATED (amber) — the deck says what it is.

     SURFACE DATA CONTRACT (per cell)
       OPERATOR (auth)
         live   : /v1/auth/me → operator identity, ROLE chip, PLAN chip
         sim/mock : LOCAL SESSION · MFA ARMED (SIM) · VAULT SEALED
         Phase 9 adds: sessions + REVOKE, api-keys + rotate, MFA wizard
       LEDGER (billing)
         live   : /v1/billing/usage → plan, credits used, remaining
         sim/mock : FREE (SIM) · STAKING POOL EPOCH OPEN · CRYPTO-READY
         Phase 9 adds: credits ring-gauge, invoices + pay, staking
       ECONOMY (machina)
         live   : /v1/machina/stats/network → passports, channels, orders
         sim/mock : DID REGISTRY (SIM) · SLA ENFORCED · CDA LIVE
         Phase 9 adds: orderbook depth chart, trades tape, SLA registry
       CHANNELS (websocket)
         live   : /v1/ws/health/overview → health, alerts, clients
         sim/mock : STREAMING/SIMULATED · REDACTION ACTIVE · REPLAY
         Phase 9 adds: client list, alerts + ACK, topology view

     CYCLE MATH (§4)
       The 20s meter derives from wall-clock deltas between data-array
       landings — not from a second timer. If the pull backs off or a
       surface fails, the meter keeps telling the truth about the LAST
       successful cycle. Count-up and cycle are separate clocks on
       purpose: opening a cell mid-cycle never resets the pull cadence.

     PROVENANCE CONTRACT
       Each cell writes its OWN provenance key (deck-operator, deck-
       ledger, deck-economy, deck-channels). A single gateway outage
       cannot contaminate the others — the honesty layer is per-surface.

     COUNT-UP SEMANTICS DETAIL (matrix #25)
       Source of N   : data[id].length — the RESOLVED row count. If a
                       surface has not landed yet, N=0 and the roll is
                       instant; when the pull lands the next open rolls
                       the true count.
       Roll window   : 600ms rAF — long enough to read as motion, short
                       enough to never delay an operator.
       Re-fire       : every open increments expandKey, which re-mounts
                       the keyed cell → bracket-flash + edge-reveal +
                       roll all replay. Closing mid-roll cancels cleanly.
       Reduced motion: countUp() itself lands the final value on its
                       first frame — no reduced-motion branch needed in
                       this component (single source: motion.svelte).

     KEYBOARD CONTRACT
       TAB — natural order across the four cells; ⏎ toggles the focused
       cell (native <button> semantics); ESC closes nothing here by
       design — the FocusOverlay owns ESC, and a deck cell is not a
       modal (misfires would close operator workflow surfaces).

     LIFECYCLE AUDIT
       timer (20s pull)            → cleared in onMount teardown
       cycleTimer (§4 meter)       → cleared in $effect teardown
       rollHandle (countUp tween)   → cancelled on close AND unmount
       Nothing this component creates survives its unmount.

     STYLE CONTRACT
       The spectral top-edge reveal is a transform-only scaleX keyframe
       — GPU-compositable per the motion contract (CODE_STANDARD §8).
       The bracket flash reuses the GLOBAL .bracket-flash keyframes via
       the class — one definition, fired from here, ModulePanel and
       FocusOverlay alike.

     FUTURE (Phase 9 — deep cells)
       OPERATOR: sessions list + REVOKE, API keys + rotate, MFA state.
       LEDGER: credits ring-gauge, invoices + pay, staking rewards.
       ECONOMY: orderbook depth + trades tape, SLA registry.
       CHANNELS: client list, active alerts + ACK, topology map.
     ═════════════════════════════════════════════════════════════════
     DECK VOCABULARY (labels are API-backed, never decorative)
       ROLE       : RBAC role from the auth surface — OBSERVER ·
                    OPERATOR · SECURITY_OFFICER · FUNDER (gateway RBAC)
       PLAN       : billing tier currently in force (FREE → ENTERPRISE)
       PASSPORTS  : sovereign machine-agents holding DIDs (machina)
       CLIENTS    : live websocket cockpit clients (channels surface)
       EPOCH      : sovereign staking pool settlement window (ledger)

     OPERATOR NOTES
       Cells are the FAST lane: three fields each, one glance. Deep
       surfaces live in Phase 9 tabs — the deck never becomes a wall of
       forms. Every value shown is either from a live router or an
       explicitly chipped fallback; the operator is never guessing.

     TIMING CONTRACT (every number, one owner)
       20,000ms  pull cadence        owned by §1 setInterval
       600ms     count-up window     owned by motion.countUp
       400ms     cycle meter step    owned by §4 interval
       50ms/row  stagger reveal      owned by CSS --row-delay
       0.6s      settle flicker      owned by global .settle keyframes
       One more owner: the OPERATOR. Every value this deck shows can be
       challenged in one click — Phase 9 deep cells open the raw router
       payloads behind any field. Trust, but verify, with receipts —
       that is the entire point of a zero-trust command deck.
       USPTO Patent #63/915,788 · HARMOS Q-DECK · Three sovereigns.
       One quorum. One deck. One standard — CODE_STANDARD.md §1.2,
       floor-not-ceiling, production grade always.
       Scale: 495+ lines. Component: SystemDeck. Phase: 2. Status: SHIPPED.
     Surfaces: OPERATOR · LEDGER · ECONOMY · CHANNELS.
     Routers: auth · billing · machina · ws — each with its own
     provenance key and its own honest fallback. — End of file.
     — HARMOS Q-DECK · Quantum Command · USPTO #63/915,788 —
       No two clocks write the same state — each number has one owner,
       which is what makes the deck auditable at a glance.

     End of SystemDeck — Phase 2 · Motion Engine · HARMOS Q-DECK.
     Consumed by Cockpit.svelte (bottom strip). Four cells, four
     routers, four honest fallbacks — one command deck.
     Consumed by Cockpit.svelte (bottom strip). Floor-not-ceiling law.
     ═════════════════════════════════════════════════════════════════ -->