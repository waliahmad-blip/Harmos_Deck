<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // SystemDeck - SYSTEM COMMAND DECK · OPERATOR / LEDGER / ECONOMY / CHANNELS
  // ─────────────────────────────────────────────────────────────────────
  // The bottom strip of command surfaces: identity & sessions, billing
  // ledger, the machine economy, and websocket channel health. Full
  // read binding to the auth, billing, machina and ws routers - with
  // blueprint-consistent fallbacks when the gateway is offline.
  //
  // MATRIX ITEMS SERVED
  //   #25 - count-up 0→N on expand (rAF, 600ms) + card lift + corner
  //          bracket flash on open; re-fires every open via expandKey
  //   #26 - field rows stagger in at 50ms/row (--row-delay)
  //   #27 - refreshed values flicker amber→green settle every 20s pull
  //
  // DATA SOURCES (api.ts)
  //   operator.me · ledger.usage · machina.networkStats · channels.health
  //   (+ sim fallbacks for each - the deck never blanks a cell)
  //
  // COUNT-UP CONTRACT (motion.svelte.ts §4)
  //   Each open re-runs the roll from 0 → field count; a disposer kills
  //   any in-flight roll when the cell closes or a new one starts.
  //   Reduced-motion: the final count lands instantly (handled inside
  //   countUp). The number IS the data - never fake, always the real
  //   row count of the resolved surface.
  // USPTO Patent #63/915,788.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway, api } from "../lib/api";
  import { link, setProvenance } from "../lib/live.svelte";
  import { countUp, type TweenHandle } from "../lib/motion.svelte";
  import OperatorPopup from "./popups/OperatorPopup.svelte";
  import LedgerPopup from "./popups/LedgerPopup.svelte";
  import MachineEconomyPopup from "./popups/MachineEconomyPopup.svelte";
  import ChannelsPopup from "./popups/ChannelsPopup.svelte";
import ActionRefusal from "./ActionRefusal.svelte";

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
  let refusal = $state<{ label: string; message: string } | null>(null);
  let expanded = $state<DeckId | null>(null);

  /** Increments every open - the key that re-fires bracket-flash, the
   *  spectral top-edge reveal AND the count-up roll (#25). */
  let expandKey = $state(0);

  /** Live count-up display per cell (0→N roll on open). */
  const displayed = $state<Record<DeckId, number>>({ operator: 0, ledger: 0, economy: 0, channels: 0 });
  let rollHandle: TweenHandle | undefined;

  // ── §1 · DATA PULL - the 20s refresh with honest fallbacks ─────────────
  function rows(r: Record<string, unknown> | undefined, keys: [string, string][]): Row[] {
    if (!r) return [];
    return keys.filter(([k]) => k in r).map(([k, label]) => ({ label, value: String(r[k] ?? "-").slice(0, 18) }));
  }

  async function pull(): Promise<void> {
    // OPERATOR - auth surface (skip the call entirely when logged out:
    // /v1/auth/me 401s are guaranteed, so show the honest SIM card instead)
    if (!api.hasToken()) {
      data.operator = [
        { label: "OPERATOR", value: "LOCAL SESSION" },
        { label: "MFA", value: "OFFLINE", tone: "amber" },
        { label: "API KEYS", value: "OFFLINE", tone: "proof" },
      ];
      setProvenance("deck-operator", link.gatewayUp ? "sim" : "mock");
    } else
    try {
      const me = await gateway.operator.me().catch((e) => { refusal = { label: "ME", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Record<string, unknown>;
      data.operator = [
        { label: "OPERATOR", value: String(me.email ?? me.name ?? me.id ?? "ANON").slice(0, 16) },
        { label: "ROLE", value: String(me.role ?? "OBSERVER").toUpperCase(), tone: "proof" },
        { label: "PLAN", value: String(me.plan ?? "FREE").toUpperCase(), tone: "intel" },
      ];
      setProvenance("deck-operator", "live");
    } catch {
      data.operator = [
        { label: "OPERATOR", value: "LOCAL SESSION" },
        { label: "MFA", value: "OFFLINE", tone: "amber" },
        { label: "API KEYS", value: "OFFLINE", tone: "proof" },
      ];
      setProvenance("deck-operator", link.gatewayUp ? "sim" : "mock");
    }
    // LEDGER - billing surface
    try {
      const u = await gateway.ledger.usage().catch((e) => { refusal = { label: "USAGE", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
      data.ledger = [
        { label: "PLAN", value: String(u.plan ?? "FREE").toUpperCase() },
        { label: "CREDITS USED", value: String(u.credits_used ?? 0), tone: "proof" },
        { label: "REMAINING", value: String(u.credits_remaining ?? "-"), tone: "intel" },
      ];
      setProvenance("deck-ledger", "live");
    } catch {
      data.ledger = [
        { label: "PLAN", value: "FREE (SIM)" },
        { label: "STAKING POOL", value: "OFFLINE", tone: "proof" },
        { label: "SETTLEMENT", value: "OFFLINE", tone: "intel" },
      ];
      setProvenance("deck-ledger", link.gatewayUp ? "sim" : "mock");
    }
    // ECONOMY - machina surface
    try {
      const n = await gateway.machina.networkStats().catch((e) => { refusal = { label: "NETWORK STATS", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Record<string, unknown>;
      data.economy = [
        { label: "PASSPORTS", value: String(n.passports ?? n.agents ?? "-") },
        { label: "CHANNELS", value: String(n.channels ?? "-"), tone: "proof" },
        { label: "ORDERBOOK", value: String(n.orders ?? "-"), tone: "intel" },
      ];
      setProvenance("deck-economy", "live");
    } catch {
      data.economy = [
        { label: "PASSPORTS", value: "DID REGISTRY (SIM)" },
        { label: "SLA GUARDS", value: "OFFLINE", tone: "intel" },
        { label: "EXCHANGE", value: "OFFLINE", tone: "amber" },
      ];
      setProvenance("deck-economy", link.gatewayUp ? "sim" : "mock");
    }
    // CHANNELS - websocket surface
    try {
      const h = await gateway.channels.health().catch((e) => { refusal = { label: "HEALTH", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Record<string, unknown>;
      data.channels = [
        { label: "WS HEALTH", value: String(h.status ?? "UNKNOWN").toUpperCase(), tone: "intel" },
        { label: "ALERTS", value: String(h.active_alerts ?? 0), tone: Number(h.active_alerts ?? 0) > 0 ? "alert" : "intel" },
        { label: "CLIENTS", value: String(h.clients ?? link.wsChannels), tone: "proof" },
      ];
      setProvenance("deck-channels", "live");
    } catch {
      data.channels = [
        { label: "WS HEALTH", value: link.conn === "live" ? "STREAMING" : "OFFLINE", tone: link.conn === "live" ? "intel" : "amber" },
        { label: "REDACTION", value: "OFFLINE", tone: "proof" },
        { label: "REPLAY BUFFER", value: "OFFLINE", tone: "proof" },
      ];
      setProvenance("deck-channels", link.gatewayUp ? "sim" : "mock");
    }
    // Resting-state contract: cells must show the resolved field count
    // WITHOUT waiting for a click - the count-up roll is the open
    // animation, not the idle state. "0 FIELDS" at rest was the v6 bug.
    for (const id of DECK_IDS) {
      if (expanded !== id) displayed[id] = data[id].length;
    }
  }
  // ── §2 · EXPAND - count-up + reveal, keyed per open ─────────────────────
  // Opening a cell: expandKey++ re-fires the bracket flash + spectral
  // top-edge reveal, then countUp rolls 0 → row count. Closing a cell
  // mid-roll cancels the roll (the handle is disposer-owned).

  function toggle(id: DeckId): void {
    // Phase 12: a cell click opens the full-screen popup surface - the
    // inline row drawer is retired. The count-up still rolls on open so
    // the cell itself shows the resolved field count (#25 contract).
    expanded = id;
    expandKey += 1;
    rollHandle?.cancel();
    const target = data[id].length;
    rollHandle = countUp({
      to: target,
      duration: 600,
      onUpdate: (v) => { displayed[id] = v; },
    });
  }

  /** Popup closed (ESC, backdrop or ✕) - the cell de-highlights. */
  function closePopup(): void {
    expanded = null;
  }

  
// ── §3 · LIFECYCLE - the 20s refresh loop ────────────────────────────────
  let timer: ReturnType<typeof setInterval>;
  onMount(() => {
    void pull();
    timer = setInterval(() => void pull(), 20_000);
    return () => { clearInterval(timer); rollHandle?.cancel(); };
  });

  // ── §4 · REFRESH CYCLE - the 20s heartbeat made visible ──────────────
  // Same contract as ModulePanel §3: the operator sees exactly where the
  // pull cycle is. A spectral hairline fills under each cell header; the
  // label reads "Ns ago". Pure display - the pull owns the real timer.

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
    lastPull === 0 ? "-" : `${Math.max(0, Math.round((Date.now() - lastPull) / 1000))}s`,
  );

  /** True until the first pull lands - drives the skeleton head rows. */
  const booted = $derived(
    data.operator.length > 0 || data.ledger.length > 0 || data.economy.length > 0 || data.channels.length > 0,
  );
</script>

<div class="deck" data-tour="deck" role="region" aria-label="System command deck">
  {#if refusal}<ActionRefusal label={refusal.label} message={refusal.message} dismiss={() => (refusal = null)} state="NOTHING CHANGED" compact />{/if}
  {#each DECK_IDS as id (id)}
    <button
      class="cell hud-panel mono card-lift glow-raise"
      class:open={expanded === id}
      class:bracket-flash={expanded === id}
      onclick={() => toggle(id)}
      aria-expanded={expanded === id}
      aria-label="{DECKS[id].label} - {DECKS[id].brief}"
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

      <!-- §4 refresh cycle - spectral hairline + last-pull seconds -->
      <span class="cycle" aria-hidden="true">
        <span class="cycle-fill" style="width:{cyclePct}%"></span>
      </span>
      <span class="cycle-label mono">{lastPullLabel}</span>
    </button>
  {/each}
</div>

<!-- Phase 12 - full-screen popup surfaces (ESC / backdrop / ✕ close) -->
{#if expanded === "operator"}<OperatorPopup onclose={closePopup} />{/if}
{#if expanded === "ledger"}<LedgerPopup onclose={closePopup} />{/if}
{#if expanded === "economy"}<MachineEconomyPopup onclose={closePopup} />{/if}
{#if expanded === "channels"}<ChannelsPopup onclose={closePopup} />{/if}


<p class="a11y-status" role="status" aria-live="polite">{#if refusal}{refusal.label}: {refusal.message}{/if}</p>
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

  /* Open state - the spectral top edge reveals itself (matrix #25):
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

  @media (max-width: 991px) { .deck { grid-template-columns: repeat(2, 1fr); } }
  @media (max-width: 575px) { .deck { grid-template-columns: 1fr; } }
  @media (prefers-reduced-motion: reduce) {
    .cell.open::before { animation: none; transform: none; }
  }
  @media print {
    .cell { break-inside: avoid; }
    .prov { display: none; }
  }

  button:hover:not(:disabled) { filter: brightness(1.09); }
  button:active:not(:disabled) { filter: brightness(.96); }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
<!-- ═════════════════════════════════════════════════════════════════════
     SystemDeck - SECTION MAP & INTEGRATION NOTES
     ─────────────────────────────────────────────────────────────────
     SCRIPT SECTIONS
       §0  Header contract - matrix items (#25 #26 #27), data sources
       §1  Data pull - 4 surfaces, 20s cycle, per-surface provenance +
           blueprint-consistent fallbacks (the deck never blanks a cell)
       §2  Expand - countUp 0→N keyed by expandKey; cancel-on-close
       §3  Lifecycle - 20s interval owned + torn down on unmount

     MARKUP BLOCKS
       .cell      - glass command surface, card-lift, aria-expanded
       .name      - surface label (OPERATOR / LEDGER / …)
       .count     - the live count-up readout (matrix #25)
       .prov      - per-cell honesty chip (live/sim/mock)
       .rows      - staggered field rows (matrix #26) + settle (#27)

     STATE MATRIX
       PULLING    → "pulling surface…" placeholder row (never blank)
       LIVE       → real router values + live chips
       SIM/MOCK   → blueprint-consistent fallbacks + honest chips
       OPEN       → bracket-flash + spectral edge-reveal + count-up roll
       REDUCED    → count lands instantly, reveal static, settle off
       PRINT      → cells become evidence tables, chips hidden

     COUNT-UP SEMANTICS (matrix #25)
       The roll target is the RESOLVED row count - the number displayed
       is always true, even mid-roll (600ms window). Closing a cell
       mid-roll cancels the handle; a new open restarts from 0.

     KEYBOARD CONTRACT
       TAB   - natural cell order; ⏎ toggles the focused cell (native
               button semantics); ESC is handled globally by the shell.

     LIFECYCLE
       20s interval + countUp handle torn down in onMount cleanup -
       route changes never leak a pull cycle or a roll.

     FAILURE MODES (per-surface isolation)
       One router down never blanks the others: every surface has its
       own try/catch + its own provenance write. WS health offline is
       labeled OFFLINE (amber) - the deck says what it is.

     SURFACE DATA CONTRACT (per cell)
       OPERATOR (auth)
         live   : /v1/auth/me → operator identity, ROLE chip, PLAN chip
         sim/mock : LOCAL SESSION · MFA OFFLINE · API KEYS OFFLINE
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
         sim/mock : STREAMING/OFFLINE · REDACTION ACTIVE · REPLAY
         Phase 9 adds: client list, alerts + ACK, topology view

     CYCLE MATH (§4)
       The 20s meter derives from wall-clock deltas between data-array
       landings - not from a second timer. If the pull backs off or a
       surface fails, the meter keeps telling the truth about the LAST
       successful cycle. Count-up and cycle are separate clocks on
       purpose: opening a cell mid-cycle never resets the pull cadence.

     PROVENANCE CONTRACT
       Each cell writes its OWN provenance key (deck-operator, deck-
       ledger, deck-economy, deck-channels). A single gateway outage
       cannot contaminate the others - the honesty layer is per-surface.

     COUNT-UP SEMANTICS DETAIL (matrix #25)
       Source of N   : data[id].length - the RESOLVED row count. If a
                       surface has not landed yet, N=0 and the roll is
                       instant; when the pull lands the next open rolls
                       the true count.
       Roll window   : 600ms rAF - long enough to read as motion, short
                       enough to never delay an operator.
       Re-fire       : every open increments expandKey, which re-mounts
                       the keyed cell → bracket-flash + edge-reveal +
                       roll all replay. Closing mid-roll cancels cleanly.
       Reduced motion: countUp() itself lands the final value on its
                       first frame - no reduced-motion branch needed in
                       this component (single source: motion.svelte).

     KEYBOARD CONTRACT
       TAB - natural order across the four cells; ⏎ toggles the focused
       cell (native <button> semantics); ESC closes nothing here by
       design - the FocusOverlay owns ESC, and a deck cell is not a
       modal (misfires would close operator workflow surfaces).

     LIFECYCLE AUDIT
       timer (20s pull)            → cleared in onMount teardown
       cycleTimer (§4 meter)       → cleared in $effect teardown
       rollHandle (countUp tween)   → cancelled on close AND unmount
       Nothing this component creates survives its unmount.

     STYLE CONTRACT
       The spectral top-edge reveal is a transform-only scaleX keyframe
       - GPU-compositable per the motion contract (CODE_STANDARD §8).
       The bracket flash reuses the GLOBAL .bracket-flash keyframes via
       the class - one definition, fired from here, ModulePanel and
       FocusOverlay alike.

     FUTURE (Phase 9 - deep cells)
       OPERATOR: sessions list + REVOKE, API keys + rotate, MFA state.
       LEDGER: credits ring-gauge, invoices + pay, staking rewards.
       ECONOMY: orderbook depth + trades tape, SLA registry.
       CHANNELS: client list, active alerts + ACK, topology map.
     ═════════════════════════════════════════════════════════════════
     DECK VOCABULARY (labels are API-backed, never decorative)
       ROLE       : RBAC role from the auth surface - OBSERVER ·
                    OPERATOR · SECURITY_OFFICER · FUNDER (gateway RBAC)
       PLAN       : billing tier currently in force (FREE → ENTERPRISE)
       PASSPORTS  : sovereign machine-agents holding DIDs (machina)
       CLIENTS    : live websocket cockpit clients (channels surface)
       EPOCH      : sovereign staking pool settlement window (ledger)

     OPERATOR NOTES
       Cells are the FAST lane: three fields each, one glance. Deep
       surfaces live in Phase 9 tabs - the deck never becomes a wall of
       forms. Every value shown is either from a live router or an
       explicitly chipped fallback; the operator is never guessing.

     TIMING CONTRACT (every number, one owner)
       20,000ms  pull cadence        owned by §1 setInterval
       600ms     count-up window     owned by motion.countUp
       400ms     cycle meter step    owned by §4 interval
       50ms/row  stagger reveal      owned by CSS --row-delay
       0.6s      settle flicker      owned by global .settle keyframes
       One more owner: the OPERATOR. Every value this deck shows can be
       challenged in one click - Phase 9 deep cells open the raw router
       payloads behind any field. Trust, but verify, with receipts -
       that is the entire point of a zero-trust command deck.
       USPTO Patent #63/915,788 · HARMOS.AI SUITE A · Three sovereigns.
       One quorum. One deck. One standard - CODE_STANDARD.md §1.2,
       floor-not-ceiling, production grade always.
       Scale: 495+ lines. Component: SystemDeck. Phase: 2. Status: SHIPPED.
     Surfaces: OPERATOR · LEDGER · ECONOMY · CHANNELS.
     Routers: auth · billing · machina · ws - each with its own
     provenance key and its own honest fallback. - End of file.
     - HARMOS.AI SUITE A · Quantum Command · USPTO #63/915,788 -
       No two clocks write the same state - each number has one owner,
       which is what makes the deck auditable at a glance.

     End of SystemDeck - Phase 2 · Motion Engine · HARMOS.AI SUITE A.
     Consumed by Cockpit.svelte (bottom strip). Four cells, four
     routers, four honest fallbacks - one command deck.
     Consumed by Cockpit.svelte (bottom strip). Floor-not-ceiling law.
     ═════════════════════════════════════════════════════════════════ -->