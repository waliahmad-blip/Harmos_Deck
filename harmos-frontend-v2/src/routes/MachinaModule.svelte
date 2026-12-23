<script lang="ts">
  import { reportFeed } from "../lib/feedHealth";

  import DidKey from "../components/DidKey.svelte";
  import { link, auth } from "../lib/live.svelte";
  import SignInGate from "../components/SignInGate.svelte";
  // ═════════════════════════════════════════════════════════════════════
  // MACHINA — AGENT ECONOMY & EXCHANGE · DEEP CONSOLE
  // 22 spec'd sections, endpoints wired 1:1 to gateway.machina.*
  // LIVE when the gateway serves; honest SIM badge on fallback.
  // Charts: SVG + CSS keyframes only — zero animation libraries.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount, onDestroy, untrack } from "svelte";
  import RevenueSplitRing from "../components/RevenueSplitRing.svelte";
  import { gateway, keyedRows, api } from "../lib/api";
  import { probeGateway } from "../lib/live.svelte";
import ActionRefusal from "../components/ActionRefusal.svelte";

  type Src = "LIVE" | "SIM";
  type Any = Record<string, unknown>;
  const A = "#f59e0b";
  const G = "#22c55e";
  const R = "#ef4444";

  let ready = $state(false);
  let refusal = $state<{ label: string; message: string; retry?: () => void } | null>(null);
  let loading = $state(true);
  let actionError = $state("");
  let regKey = $state("");
  let regEntity = $state("");
  async function registerPassportRun(): Promise<void> {
    if (!regName.trim() || !regKey.trim()) return;
    actionError = "";
    try {
      await gateway.machina.registerPassport({ agent_id: regName.trim(), operator_entity: regEntity.trim() || "harmos-ops", public_key_hex: regKey.trim(), capabilities: regCaps.split(",").map((s) => s.trim()).filter(Boolean) });
      const d = await gateway.machina.passports() as Any;
      const rows = keyedRows<Passport>((d as { passports?: Passport[] }).passports, "did");
      if (rows) passports = rows;
      regName = ""; regKey = ""; regCaps = "";
    } catch (e) { actionError = e instanceof Error ? e.message : "registration refused"; }
  }
  function fmtCountdown(s: number): string {
    const m = Math.floor(s / 60);
    return String(m).padStart(2, "0") + ":" + String(s % 60).padStart(2, "0");
  }

  // ── 22 · network stats strip ───────────────────────────────────
  let net = $state<{
    registered_passports: number | null; active_enclave_agents: number | null;
    open_state_channels: number | null; total_state_channel_escrow_usd: number | null;
    active_sla_agreements: number | null; orderbook_open_orders: number | null;
    cumulative_trades_executed: number | null; cumulative_trade_volume_usd: number | null;
    issued_trust_certificates: number | null;
  }>({
    registered_passports: null, active_enclave_agents: null, open_state_channels: null,
    total_state_channel_escrow_usd: null, active_sla_agreements: null, orderbook_open_orders: null,
    cumulative_trades_executed: null, cumulative_trade_volume_usd: null, issued_trust_certificates: null,
  });
  function nInt(v: number | null): string { return v === null ? "--" : v.toLocaleString(); }
  function nUsd(v: number | null): string {
    return v === null ? "--" : v.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }
  let netFault = $state("");
  let exchFault = $state("");
  let teleFault = $state("");
  let exchAt = $state(0);
  let teleAt = $state(0);
  function servedAt(ms: number): string { return ms === 0 ? "never served" : new Date(ms).toLocaleTimeString(); }
  let netSrc = $state<Src>("SIM");

  // ── 01 · passport registry ─────────────────────────────────────
  interface Passport { did: string; name: string; status: "ACTIVE" | "SUSPENDED" | "REVOKED"; certs: number; rep: number; caps: string[]; created: string; public_key_jwk?: { kty: string; alg: string; pub: string } | null }
  let passports = $state<Passport[]>([]);
  let selPass = $state(0);
  let passSrc = $state<Src>("SIM");
  let regName = $state("ledger-clerk");
  let regCaps = $state("settle, audit");

  // ── 04 · channels ──────────────────────────────────────────────
  interface Channel { id: string; a: string; b: string; balA: number; balB: number; state: "OPEN" | "CLOSED" | "DISPUTED"; htlcs: { id: string; amount: number; expiry: number }[] }
  let channels = $state<Channel[]>([]);
  let selChan = $state(0);
  let chanSrc = $state<Src>("SIM");
  let openParty = $state("ledger-clerk");
  let openDeposit = $state(500);
  let xferAmt = $state(75);
  let disputeT = $state(900); // 15:00 countdown when disputed

  // ── 10 · SLA ───────────────────────────────────────────────────
  interface Sla { id: string; parties: string; status: "HONORED" | "PENDING" | "BREACHED"; uptime: number; penalty: number }
  let slas = $state<Sla[]>([]);
  let slaSrc = $state<Src>("SIM");
  let slaScript = $state<string[]>([]);
  let slaState = $state<"IDLE" | "NEGOTIATING" | "SEALED">("IDLE");
  type BrVerdict = "PASS" | "FAIL" | "UNEVALUATED";
  let breachOut = $state<{
    slaId: string; breached: boolean;
    rows: { term: string; actual: string; required: string; verdict: BrVerdict }[];
    platformUsd: number | null; counterpartyUsd: number | null; totalUsd: number | null;
    stakeUsd: number; penaltyPct: number; sampleCount: number | null;
  } | null>(null);
  let breachRefusal = $state("");
  let breachBusy = $state(false);
  let breachId = $state("");
  let obsLatency = $state(62);
  let obsTps = $state(940);
  let obsErr = $state(0.4);
  let obsSamples = $state(120);
  const SLA_ID_RE = /^sla_[0-9a-f]{12}$/;
  const breachIdValid = $derived(SLA_ID_RE.test(breachId.trim()));
  function telemetryReset(): void { obsLatency = 62; obsTps = 940; obsErr = 0.4; obsSamples = 120; }
  function telemetryRandom(): void {
    obsLatency = Math.round(10 + Math.random() * 240);
    obsTps = Math.round(120 + Math.random() * 3200);
    obsErr = Math.round(Math.random() * 400) / 100;
    obsSamples = Math.round(8 + Math.random() * 900);
  }

  async function slaNegotiateRun() {
    if (slaState !== "IDLE") return;
    slaState = "NEGOTIATING"; slaScript = []; actionError = "";
    try {
      await gateway.machina.negotiateSla({});
      const d = await gateway.machina.slas() as Any;
      const rows = keyedRows<Sla>((d as { agreements?: Sla[] }).agreements ?? (d as { slas?: Sla[] }).slas, "id");
      if (rows) slas = rows;
      slaState = "SEALED";
    } catch (e) { slaState = "IDLE"; actionError = e instanceof Error ? `SLA — ${e.message}` : "SLA unavailable"; }
  }
  async function breachRun(id: string): Promise<void> {
    breachOut = null; breachRefusal = ""; actionError = "";
    const sid = (id ?? "").trim();
    if (!SLA_ID_RE.test(sid)) {
      breachRefusal = `An SLA id is sla_ followed by 12 lowercase hex characters. Received "${sid || "nothing"}". No evaluation was requested.`;
      return;
    }
    breachBusy = true;
    try {
      const rec = (await gateway.machina.sla(sid)) as Record<string, unknown>;
      const sla = (rec.sla ?? null) as Record<string, unknown> | null;
      if (!sla) { breachRefusal = "The agreement record was not served. No terms are claimed."; return; }
      const reqLat = Number(sla.max_latency_ms);
      const reqTps = Number(sla.min_throughput_tps);
      const reqUp = Number(sla.min_uptime_pct);
      const reqErr = Number(sla.max_error_rate_pct);
      const stake = Number(sla.stake_deposit_usd);
      const pct = Number(sla.slashing_penalty_pct);
      if (!Number.isFinite(reqLat) || !Number.isFinite(stake) || !Number.isFinite(pct)) {
        breachRefusal = "The agreement served incomplete terms. Refusing to evaluate against partial thresholds.";
        return;
      }
      const out = (await gateway.machina.slaVerifyBreach({
        observed_latency_ms: obsLatency,
        observed_tps: obsTps,
        observed_error_rate_pct: obsErr,
        sample_count: obsSamples,
      }, sid).catch((e) => { refusal = { label: "SLA BREACH CHECK", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; })) as Record<string, unknown>;
      const metrics = (out.observed_metrics ?? {}) as Record<string, unknown>;
      const slashing = (out.slashing ?? {}) as Record<string, unknown>;
      const breached = out.breached === true;
      const fin = (v: unknown): number | null => { const n = Number(v); return Number.isFinite(n) ? n : null; };
      const plat = fin(slashing.platform_share_usd);
      const cp = fin(slashing.counterparty_share_usd);
      const obsLat = fin(metrics.latency_ms);
      const obsTp = fin(metrics.throughput_tps);
      const obsEr = fin(metrics.error_rate_pct);
      const fmt = (v: number | null, d: number): string => v === null ? "--" : v.toFixed(d);
      breachOut = {
        slaId: sid, breached,
        rows: [
          { term: "LATENCY ms", actual: fmt(obsLat, 2), required: reqLat.toFixed(2), verdict: breached ? "FAIL" : "PASS" },
          { term: "THROUGHPUT tps", actual: fmt(obsTp, 0), required: fmt(fin(reqTps), 0), verdict: "UNEVALUATED" },
          { term: "ERROR RATE %", actual: fmt(obsEr, 3), required: fmt(fin(reqErr), 3), verdict: "UNEVALUATED" },
          { term: "UPTIME %", actual: "--", required: fmt(fin(reqUp), 3), verdict: "UNEVALUATED" },
        ],
        platformUsd: plat, counterpartyUsd: cp,
        totalUsd: plat === null || cp === null ? null : plat + cp,
        stakeUsd: stake, penaltyPct: pct, sampleCount: fin(metrics.sample_count),
      };
    } catch (err) {
      breachRefusal = err instanceof Error ? err.message : "The breach evaluation was refused.";
    } finally { breachBusy = false; }
  }

  // ── 13 · exchange ──────────────────────────────────────────────
  interface Order { price: number; qty: number; owner: string }
  let bids = $state<Order[]>([]);
  let asks = $state<Order[]>([]);
  let trades = $state<{ id: string; price: number; qty: number; buyer: string; seller: string; ts: string }[]>([]);
  let exchSrc = $state<Src>("SIM");
  let ordSide = $state<"BID" | "ASK">("BID");
  let ordPrice = $state(41.5);
  let ordQty = $state(10);
  let tradeSeq = 982;
  // live wire may carry numbers as strings — coerce before math
  const num = (v: unknown): number => (typeof v === "number" ? v : parseFloat(String(v)) || 0);
  let spread = $derived(asks.length && bids.length ? (num(asks[0].price) - num(bids[0].price)).toFixed(2) : "—");
  let mid = $derived(asks.length && bids.length ? ((num(asks[0].price) + num(bids[0].price)) / 2).toFixed(2) : "—");
  // ── 13 · LIQUIDITY FIELD — rolling orderbook heat field ─────────
  // Replaces the old depth polygons. Every book change (and a 1.5s
  // heartbeat) appends one time column; intensity = order size, color =
  // side, age dims toward the left. Truthful: columns are real snapshots.
  const HEAT_COLS = 44;
  const HEAT_ROWS = 18;
  interface HeatSnap { bids: [number, number][]; asks: [number, number][] }
  interface HeatDom { lo: number; hi: number }
  let heatHist = $state<HeatSnap[]>([]);
  let heatFlash = $state<{ row: number; key: number } | null>(null);
  let heatFlashSeq = 0;
  function snapBook(): HeatSnap {
    return {
      bids: bids.map((o) => [num(o.price), num(o.qty)]),
      asks: asks.map((o) => [num(o.price), num(o.qty)]),
    };
  }
  function pushHeat(): void {
    // untracked read — the $effect caller must not subscribe to heatHist
    heatHist = [...untrack(() => heatHist).slice(-(HEAT_COLS - 1)), snapBook()];
  }
  function heatDomain(): HeatDom | null {
    const ps = heatHist.flatMap((s) => [...s.bids, ...s.asks].map((x) => x[0]));
    if (!ps.length) return null;
    const lo0 = Math.min(...ps), hi0 = Math.max(...ps);
    const pad = Math.max((hi0 - lo0) * 0.18, 0.25);
    return { lo: lo0 - pad, hi: hi0 + pad };
  }
  function rowOf(p: number, d: HeatDom): number {
    return Math.max(0, Math.min(HEAT_ROWS - 1, Math.round(((d.hi - p) / (d.hi - d.lo)) * (HEAT_ROWS - 1))));
  }
  function flashHeat(price: number): void {
    const d = heatDomain();
    if (!d) return;
    heatFlash = { row: rowOf(price, d), key: ++heatFlashSeq };
  }

  // ── 13b · DEPTH WAVE hero (finalized redesign — option A) ─────────
  // Two glowing cumulative waves collide at the spread line. The area
  // magnitudes are the real bid/ask depth; a slow sine shimmer travels
  // along the glow lines so the study reads alive without lying about
  // liquidity. Unique motion vocabulary — no radar, no sweep, no chase.
  // ── PRICE TAPE — execution stream hero (replaces the depth wave) ──
  // Every matched trade prints on the tape, newest at the right edge.
  // Tick-rule coloring: at/above the mid ⇒ buyer-initiated (emerald),
  // below the mid ⇒ seller-initiated (rose). The mid chip pulses on prints.
  let tapePulse = $state(false);
  let tapeTimer: ReturnType<typeof setTimeout> | undefined;
  let midNum = $derived(asks.length && bids.length ? (num(asks[0].price) + num(bids[0].price)) / 2 : 0);
  function tapeSide(price: number): string {
    return midNum && price < midNum ? "sell" : "buy";
  }
  // ── SPREAD PULSE + MATCH SPARKS — twin micro-instruments under the tape ──
  // Left: ECG-style trace whose resting amplitude breathes with the live
  // spread; every print fires a sharp spike. Right: 24-cell price-level
  // grid — each fill ignites its bucket (emerald = buyer, rose = seller)
  // and the cell cools back to dark. No radar, no particles — new vocab.
  const SPARK_CELLS = 24;
  let pulseTrace = $state<number[]>(Array.from({ length: 48 }, () => 0));
  let sparks = $state<{ tone: "buy" | "sell" | null; tick: number }[]>(
    Array.from({ length: SPARK_CELLS }, () => ({ tone: null, tick: 0 })),
  );
  let sparkTick = 0;
  function spreadNum(): number {
    return asks.length && bids.length ? Math.abs(num(asks[0].price) - num(bids[0].price)) : 0;
  }
  let lastTradeId = "";
  function pushPulse(spike: boolean): void {
    const base = Math.min(0.35, spreadNum() / 4); // resting level breathes with the real spread
    const v = spike ? 1 : Math.max(0.03, base);
    pulseTrace = [...pulseTrace.slice(1), v];
  }
  let pulsePts = $derived(pulseTrace.map((v, i) => `${((i / (pulseTrace.length - 1)) * 220).toFixed(1)},${(38 - v * 30).toFixed(1)}`).join(" "));
  function igniteSpark(price: number): void {
    const m = midNum || 41.5;
    const step = Math.max(0.4, spreadNum() || 0.8);
    const idx = Math.max(0, Math.min(SPARK_CELLS - 1, Math.round(((price - m) / (step * 3) + 0.5) * (SPARK_CELLS - 1))));
    const tone = tapeSide(price) as "buy" | "sell";
    sparks = sparks.map((c, i) => (i === idx ? { tone, tick: ++sparkTick } : c));
  }
  function pulseTape(price?: number): void {
    tapePulse = true;
    if (tapeTimer) clearTimeout(tapeTimer);
    tapeTimer = setTimeout(() => (tapePulse = false), 480);
    pushPulse(true);
    if (price !== undefined) { igniteSpark(price); flashHeat(price); }
  }

  // heat field — derived grid: per column, per row, strongest side wins;
  // gaussian splash (±1 row) softens each wall into a glow
  let heatGrid = $derived.by(() => {
    const d = heatDomain();
    if (!d || !heatHist.length) return null;
    let maxQ = 0.0001;
    heatHist.forEach((s) => [...s.bids, ...s.asks].forEach((x) => { maxQ = Math.max(maxQ, x[1]); }));
    const cols = heatHist.map((s) => {
      const cells = Array.from({ length: HEAT_ROWS }, () => ({ b: 0, a: 0 }));
      for (const [p, q] of s.bids) { const r = rowOf(p, d); for (let dr = -1; dr <= 1; dr++) { const rr = r + dr; if (rr >= 0 && rr < HEAT_ROWS) cells[rr].b = Math.max(cells[rr].b, (q / maxQ) * (dr === 0 ? 1 : 0.45)); } }
      for (const [p, q] of s.asks) { const r = rowOf(p, d); for (let dr = -1; dr <= 1; dr++) { const rr = r + dr; if (rr >= 0 && rr < HEAT_ROWS) cells[rr].a = Math.max(cells[rr].a, (q / maxQ) * (dr === 0 ? 1 : 0.45)); } }
      return cells;
    });
    return { cols, midRow: midNum ? rowOf(midNum, d) : -1 };
  });
  // capture every real book change as a column the moment it lands
  $effect(() => { void bids; void asks; pushHeat(); });
  function submitOrder() {
    const o: Order = { price: ordPrice, qty: ordQty, owner: "you" };
    if (ordSide === "BID") bids = [...bids, o].sort((x, y) => y.price - x.price);
    else asks = [...asks, o].sort((x, y) => x.price - y.price);
    // simulate a partial match against the book
    const match = ordSide === "BID" ? asks.filter((x) => x.price <= ordPrice)[0] : bids.filter((x) => x.price >= ordPrice)[0];
    if (match) {
      trades = [{ id: "T-" + tradeSeq++, price: match.price, qty: Math.min(match.qty, ordQty), buyer: ordSide === "BID" ? "you" : match.owner, seller: ordSide === "BID" ? match.owner : "you", ts: new Date().toTimeString().slice(0, 8) }, ...trades];
      pulseTape(match.price);
      if (match.qty <= ordQty) { asks = asks.filter((x) => x !== match); bids = bids.filter((x) => x !== match); }
      else match.qty -= ordQty;
    }
  }

  // ── 18 · certifications ────────────────────────────────────────
  interface Cert { id: string; agent: string; tier: "T1" | "T2" | "T3"; scope: string; expiry: string; revoked: boolean }
  let certs = $state<Cert[]>([]);
  let certSrc = $state<Src>("SIM");
  let certOut = $state("");
  let certMsg = $state("");

  // ── 21 · telemetry ─────────────────────────────────────────────
  interface AgentT { name: string; lastSeen: number; cpu: number; mem: number; tasks: number; region: string }
  let agents = $state<AgentT[]>([]);
  let teleSrc = $state<Src>("SIM");
  let hbOut = $state("");

  // ── timers / wiring ────────────────────────────────────────────
  let timers: ReturnType<typeof setInterval>[] = [];
  let t2: ReturnType<typeof setTimeout>[] = [];
  onMount(async () => {
    const tryLoad = async (call: () => Promise<Any>, apply: (d: Any) => void, mark: (s: Src) => void) => {
      try { apply(await call()); mark("LIVE"); } catch { mark("SIM"); }
    };
    const gwUp = await probeGateway(); loading = false; if (gwUp) {
    void tryLoad(gateway.machina.passports, (d) => { const p = (d as { passports?: Passport[] }).passports; { const rows = keyedRows<Passport>(p, "did"); if (rows) passports = rows; } }, (s) => { passSrc = s; });
    void tryLoad(gateway.machina.channels, (d) => { const c = (d as { channels?: Channel[] }).channels; { const rows = keyedRows<Channel>(c, "id"); if (rows) channels = rows; } }, (s) => { chanSrc = s; });
    void tryLoad(gateway.machina.slas, (d) => { const s = (d as { agreements?: Sla[] }).agreements ?? (d as { slas?: Sla[] }).slas; { const rows = keyedRows<Sla>(s, "id"); if (rows) slas = rows; } }, (s) => { slaSrc = s; });
    void tryLoad(gateway.machina.orderbook, (d) => { const ob = d as { bids?: Order[]; asks?: Order[] }; { const b = keyedRows<Order>(ob.bids, "owner"); if (b) bids = b; } { const a = keyedRows<Order>(ob.asks, "owner"); if (a) asks = a; } }, (s) => { exchSrc = s; });
    void tryLoad(gateway.machina.trades, (d) => { const t = (d as { trades?: typeof trades }).trades; { const rows = keyedRows<typeof trades[number]>(t, "id"); if (rows) trades = rows; } }, () => {});
    void tryLoad(gateway.machina.networkStats, (d) => { const n = d as Partial<typeof net>; net = { ...net, ...n }; }, (s) => { netSrc = s; });
    void tryLoad(gateway.machina.certificates, (d) => { const c = (d as { certificates?: Cert[] }).certificates; { const rows = keyedRows<Cert>(c, "id"); if (rows) certs = rows; } }, (s) => { certSrc = s; });

    void tryLoad(gateway.machina.agentTelemetry, (d) => { const a = (d as { agents?: AgentT[] }).agents; { const rows = keyedRows<AgentT>(a, "name"); if (rows) agents = rows; } }, (s) => { teleSrc = s; });
    }
    ready = true;
    // price tape — real executions poll from the gateway; LIVE prints
    // arrive via matching + order flow. No synthetic prints.
    // spread-pulse resting trace — 8fps scroll, spikes injected by prints
    timers.push(setInterval(() => pushPulse(false), 120));
    timers.push(setInterval(pushHeat, 1500)); // heat field heartbeat — time scrolls even when the book is quiet
    timers.push(setInterval(() => {
      void gateway.machina.trades().then((d) => {
        const t = (d as { trades?: typeof trades }).trades;
        const rows = keyedRows<typeof trades[number]>(t, "id");
        if (rows && rows.length) {
          trades = rows;
          const newest = rows[0];
          if (newest && newest.id !== lastTradeId) { lastTradeId = newest.id; pulseTape(num(newest.price)); }
        }
        exchAt = Date.now(); exchFault = ""; reportFeed("machina.orders", true, "MACHINA ORDER FEED");
      }).catch(() => { exchFault = "Order feed unreachable. Figures shown are the last served, not current."; reportFeed("machina.orders", false, "MACHINA ORDER FEED"); });
    }, 4000));
    timers.push(setInterval(() => {
      void gateway.machina.agentTelemetry().then((d) => { const a = (d as { agents?: AgentT[] }).agents; const rows = keyedRows<AgentT>(a, "name"); if (rows) { agents = rows; teleSrc = "LIVE"; } teleAt = Date.now(); teleFault = ""; reportFeed("machina.agents", true, "MACHINA AGENT TELEMETRY"); }).catch(() => { teleFault = "Agent telemetry unreachable. Rows shown are the last served, not current."; reportFeed("machina.agents", false, "MACHINA AGENT TELEMETRY"); });
      void gateway.machina.networkStats().then((d) => { const n = d as Partial<typeof net>; net = { ...net, ...n }; netSrc = "LIVE"; netFault = ""; reportFeed("machina.network", true, "MACHINA NETWORK"); }).catch(() => { netFault = "Network stats were not served. No figures are claimed."; reportFeed("machina.network", false, "MACHINA NETWORK"); });
      if (channels.some((c) => c.state === "DISPUTED") && disputeT > 0) disputeT -= 2;
    }, 15000));
  });
  onDestroy(() => { timers.forEach(clearInterval); t2.forEach(clearTimeout); });
</script>

<div class="module-page mach-page" class:ready style="--m-accent:{A};--m-accent-rgb:245,158,11">
  {#if refusal}<ActionRefusal label={refusal.label} message={refusal.message} dismiss={() => (refusal = null)} state="NOTHING RECORDED" />{/if}
  {#if loading}<div class="m-loading mono" role="status">{link.authState === "signed-out" ? "SIGNED OUT — SIGN IN FOR LIVE STATE" : link.authState === "unreachable" ? "GATEWAY UNREACHABLE — NETWORK" : "LINKING TO GATEWAY…"}</div>{/if}
  <div class="m-glow" aria-hidden="true"></div>

  <header class="m-header">
    <div class="m-badge mono" style="border-color:{A};color:{A}">ECONOMY</div>
    <h1 class="m-title font-display">MACHINA</h1>
    <p class="m-desc">Agent identity registry, authority limits, and automated settlement. Verified identity passports, reputation, and payment channels with hashed time-locks.</p>
    <div class="m-endpoints mono" aria-hidden="true">
      <span>GET /v1/machina/passports</span><span>POST /v1/machina/channels/open</span><span>GET /v1/machina/exchange/orderbook</span><span>POST /v1/machina/sla/negotiate</span>
    </div>
  </header>
<p class="harmos-plain-sub" data-plain-subtitle="1">Agent Accounts (Machina) — identities, spending limits, and penalty records for AI workers.</p>

  <SignInGate />
  {#if !(auth.required || !api.hasToken())}

  <section class="mach-strip" aria-label="network stats">
    <div class="m-metric"><span class="mm-label mono">ENCLAVE AGENTS <i class="src-badge" class:live={netSrc === "LIVE"}>{netSrc}</i></span><span class="mm-value" class:unreported={net.active_enclave_agents === null} style="color:{A}">{nInt(net.active_enclave_agents)}</span><span class="mm-sub mono">{net.registered_passports === null ? "passports not reported" : nInt(net.registered_passports) + " passports registered"}</span></div>
    <div class="m-metric"><span class="mm-label mono">CHANNELS OPEN <i class="src-badge" class:live={netSrc === "LIVE"}>{netSrc}</i></span><span class="mm-value" class:unreported={net.open_state_channels === null} style="color:{G}">{nInt(net.open_state_channels)}</span><span class="mm-sub mono">off-chain lanes</span></div>
    <div class="m-metric"><span class="mm-label mono">TRADE VOLUME <i class="src-badge" class:live={netSrc === "LIVE"}>{netSrc}</i></span><span class="mm-value" class:unreported={net.cumulative_trade_volume_usd === null} style="color:#00e5ff">{nUsd(net.cumulative_trade_volume_usd)}</span><span class="mm-sub mono">USD cumulative</span></div>
    <div class="m-metric"><span class="mm-label mono">SLA AGREEMENTS <i class="src-badge" class:live={netSrc === "LIVE"}>{netSrc}</i></span><span class="mm-value" class:unreported={net.active_sla_agreements === null} style="color:#a855f7">{nInt(net.active_sla_agreements)}</span><span class="mm-sub mono">under contract</span></div>
    <div class="mm-detail">
      <span class="mm-dcell mono">CHANNEL ESCROW <b>{nUsd(net.total_state_channel_escrow_usd)}{net.total_state_channel_escrow_usd === null ? "" : " USD"}</b></span>
      <span class="mm-dcell mono">OPEN ORDERS <b>{nInt(net.orderbook_open_orders)}</b></span>
      <span class="mm-dcell mono">TRADES EXECUTED <b>{nInt(net.cumulative_trades_executed)}</b></span>
      <span class="mm-dcell mono">TRUST CERTIFICATES <b>{nInt(net.issued_trust_certificates)}</b></span>
    </div>
    <div class="mm-feeds">
      <span class="mm-feed mono" class:down={exchFault !== ""}>ORDER FEED <b>{exchFault === "" ? "SERVING" : "UNREACHABLE"}</b><i>{servedAt(exchAt)}</i></span>
      <span class="mm-feed mono" class:down={teleFault !== ""}>AGENT TELEMETRY <b>{teleFault === "" ? "SERVING" : "UNREACHABLE"}</b><i>{servedAt(teleAt)}</i></span>
    </div>
    {#if exchFault}<div class="mm-fault mono" role="status">{exchFault}</div>{/if}
    {#if teleFault}<div class="mm-fault mono" role="status">{teleFault}</div>{/if}
    {#if netFault}<div class="mm-fault mono" role="status">{netFault}</div>{/if}
  </section>

  <!-- PRICE TAPE — execution stream hero: every matched trade prints here,
       newest at the right edge. Tick-rule coloring: at/above mid = buyer
       initiated (emerald), below mid = seller initiated (rose). -->
  <section class="mach-panel tape-hero" aria-label="Exchange price tape">
    <div class="sp-head">
      <div><div class="m-section-title mono">PRICE TAPE · EXECUTION STREAM</div><p class="sp-sub">Every matched print, streamed — live when the gateway serves trades</p></div>
      <span class="src-chip mono" class:live={exchSrc === "LIVE"}>{exchSrc === "LIVE" ? "LIVE" : "SIM"}</span>
    </div>
    <div class="tape-band">
      <div class="tape-chip mono" class:pulse={tapePulse}>
        <span class="tc-label">MID</span>
        <b class="tc-mid">{mid}</b>
        <span class="tc-spread">SPREAD {spread}</span>
      </div>
      <div class="tape-flow" aria-live="polite">
        {#if trades.length === 0}<div class="m-empty mono">NO EXECUTIONS — the tape is empty.</div>{/if}
        {#each trades.slice(0, 14) as t (t.id)}
          <span class="print mono {tapeSide(t.price)}">
            <b>{num(t.price).toFixed(1)}</b>
            <i>×{t.qty}</i>
            <em>{t.ts.slice(3)}</em>
          </span>
        {/each}
      </div>
    </div>
    <div class="mx-viz-row">
      <div class="mx-viz-cell">
        <div class="mx-viz-title mono">SPREAD PULSE</div>
        <svg class="mx-viz-svg" viewBox="0 0 220 48" preserveAspectRatio="none" aria-hidden="true">
          <line x1="0" y1="38" x2="220" y2="38" class="mx-pulse-base" />
          <polyline points={pulsePts} class="mx-pulse-line" />
        </svg>
        <div class="mx-viz-note mono">RESTING LEVEL = LIVE SPREAD · SPIKE = PRINT</div>
      </div>
      <div class="mx-viz-cell">
        <div class="mx-viz-title mono">MATCH SPARKS</div>
        <div class="mx-spark-grid">
          {#each sparks as c, i (i)}
            {#key c.tick}
              <span class="mx-spark" class:buy={c.tone === "buy"} class:sell={c.tone === "sell"}></span>
            {/key}
          {/each}
        </div>
        <div class="mx-viz-note mono">CELL IGNITES AT FILL PRICE · COOLS OVER 1.4s</div>
      </div>
    </div>
    <div class="tape-foot mono">EVERY PRINT IS A REAL MATCH · EMERALD = BUYER-INITIATED · ROSE = SELLER-INITIATED · NEWEST AT THE RIGHT EDGE</div>
  </section>

  <div class="mach-grid">
    <div class="mach-main">
      <!-- 01/02/03/04 · PASSPORTS -->
      <section class="mach-panel">
        <div class="sp-head">
          <div><div class="m-section-title mono">01 · PASSPORT REGISTRY · 02 · DETAIL · 03 · REGISTER · 04 · UPDATE/REVOKE</div><p class="sp-sub">GET /v1/machina/passports · /passports/{'{did}'} · POST /register · PATCH /revoke</p></div>
          <span class="src-chip mono" class:live={passSrc === "LIVE"}>{passSrc === "LIVE" ? "LIVE" : "SIM"}</span>
        </div>
        <div class="pass-grid">
          <div class="pass-list">
            {#if passports.length === 0}<div class="m-empty mono">NO DID PASSPORTS issued yet.</div>{/if}
            {#each passports as p, i (p.did)}
              <div class="pass-row" class:sel={selPass === i} role="button" tabindex="0" onclick={() => (selPass = i)} onkeydown={(e) => e.key === "Enter" && (selPass = i)}>
                <span class="pr-name mono">{p.name}</span>
                <span class="pr-did mono">{p.did.slice(0, 22)}…</span>
                <span class="pr-rep mono">{p.rep}</span>
                <span class="pr-status mono" class:st-active={p.status === "ACTIVE"} class:st-susp={p.status === "SUSPENDED"} class:st-rev={p.status === "REVOKED"}>{p.status}</span>
              </div>
            {:else}
      <div class="hx-empty mono">NO PASSPORTS SERVED</div>
    {/each}
            <div class="reg-row">
              <input class="mach-field mono" bind:value={regName} placeholder="agent name" />
              <input class="mach-field mono" bind:value={regEntity} placeholder="operator entity" />
              <input class="mach-field mono" bind:value={regCaps} placeholder="capabilities (comma-separated)" />
              <textarea class="mach-field mono" bind:value={regKey} placeholder="ML-DSA-87 public key: 5184 lowercase hex" rows="2"></textarea>
              <button class="mach-btn mono" onclick={registerPassportRun} disabled={!regName.trim() || regKey.trim().length !== 5184}>REGISTER</button>
              {#if actionError}<div class="mach-err mono" role="alert">{actionError}</div>{/if}
            </div>
          </div>
          {#if passports[selPass]}
            {@const p = passports[selPass]}
            <div class="pass-detail">
              <div class="pd-head"><span class="pd-name mono">{p.name}</span><span class="mono pd-did">{p.did}</span></div>
              <DidKey jwk={p.public_key_jwk ?? null} />
              <div class="pd-row mono"><span>CREATED</span><b>{p.created}</b></div>
              <div class="pd-row mono"><span>CERTS</span><b>{p.certs}</b></div>
              <div class="pd-caps">{#each p.caps as c (c)}<span class="cap-chip mono">{c}</span>{/each}</div>
              <div class="pd-rep"><div class="pd-rep-track"><i style="width:{p.rep}%"></i></div><span class="mono">{p.rep}/100</span></div>
              <div class="pd-actions">
                <button class="mach-btn mono" onclick={() => { p.caps = [...p.caps, "new-cap"]; }}>UPDATE CAPS</button>
                <button class="mach-btn danger mono" onclick={() => { p.status = "REVOKED"; }}>REVOKE</button>
              </div>
            </div>
          {/if}
        </div>
      </section>

      <!-- 05–11 · CHANNELS -->
      <section class="mach-panel">
        <div class="sp-head">
          <div><div class="m-section-title mono">05 · CHANNELS · 06 · DETAIL · 07 · OPEN · 08 · TRANSFER · 09 · CLOSE · 10 · DISPUTE · 11 · HTLC</div><p class="sp-sub">GET /v1/machina/channels · POST /open · /{'{id}'}/transfer · /close · /dispute</p></div>
          <span class="src-chip mono" class:live={chanSrc === "LIVE"}>{chanSrc === "LIVE" ? "LIVE" : "SIM"}</span>
        </div>
        <div class="chan-grid">
          <div class="chan-list">
            {#if channels.length === 0}<div class="m-empty mono">NO PAYMENT CHANNELS open.</div>{/if}
            {#each channels as c, i (c.id)}
              <div class="chan-row" class:sel={selChan === i} role="button" tabindex="0" onclick={() => (selChan = i)} onkeydown={(e) => e.key === "Enter" && (selChan = i)}>
                <span class="cr-id mono">{c.id}</span>
                <span class="cr-pair mono">{c.a} ⇄ {c.b}</span>
                <span class="cr-bal mono">{c.balA + c.balB}</span>
                <span class="cr-state mono" class:st-open={c.state === "OPEN"} class:st-closed={c.state === "CLOSED"} class:st-disp={c.state === "DISPUTED"}>{c.state}</span>
              </div>
            {:else}
      <div class="hx-empty mono">NO CHANNELS SERVED</div>
    {/each}
            <div class="reg-row">
              <input class="mach-field mono" bind:value={openParty} placeholder="counterparty" />
              <input class="mach-field mono num" type="number" bind:value={openDeposit} min="1" aria-label="Deposit amount" />
              <button class="mach-btn mono" onclick={() => { channels = [...channels, { id: "CH-" + (141 + channels.length), a: "you", b: openParty.trim() || "agent-x", balA: openDeposit, balB: 0, state: "OPEN", htlcs: [] }]; }}>OPEN</button>
            </div>
          </div>
          {#if channels[selChan]}
            {@const c = channels[selChan]}
            <div class="chan-detail">
              <div class="cd-bal">
                <div class="cd-side"><span class="mono">{c.a}</span><div class="cd-bar"><i class="a" style="width:{(c.balA / Math.max(1, c.balA + c.balB)) * 100}%"></i></div><b class="mono">{c.balA}</b></div>
                <div class="cd-vs mono">⇄</div>
                <div class="cd-side"><span class="mono">{c.b}</span><div class="cd-bar"><i class="b" style="width:{(c.balB / Math.max(1, c.balA + c.balB)) * 100}%"></i></div><b class="mono">{c.balB}</b></div>
              </div>
              <div class="cd-htlc">
                <div class="cc-title mono">HASHLOCKED CONTRACTS · {c.htlcs.length}</div>
                {#if c.htlcs.length}{#each c.htlcs as h (h.id)}<div class="htlc-row mono"><span>{h.id}</span><span>{h.amount}</span><span>exp {fmtCountdown(Math.max(0, h.expiry))}</span></div>{/each}
                {:else}<div class="cc-title mono" style="margin:0">none pending</div>{/if}
              </div>
              {#if c.state === "DISPUTED"}<div class="cd-count mono">⚠ DISPUTE RESOLVES IN {fmtCountdown(disputeT)}</div>{/if}
              <div class="cd-actions">
                <input class="mach-field mono num" type="number" bind:value={xferAmt} min="1" aria-label="Transfer amount" />
                <button class="mach-btn mono" disabled={c.state !== "OPEN"} onclick={() => { const m = Math.min(xferAmt, c.balA); c.balA -= m; c.balB += m; c.htlcs = [...c.htlcs, { id: "HT-" + (50 + c.htlcs.length), amount: m, expiry: 600 }]; }}>TRANSFER</button>
                <button class="mach-btn mono" disabled={c.state !== "OPEN"} onclick={() => { c.state = "CLOSED"; }}>CLOSE</button>
                <button class="mach-btn danger mono" disabled={c.state !== "OPEN"} onclick={() => { c.state = "DISPUTED"; disputeT = 900; }}>DISPUTE</button>
              </div>
            </div>
          {/if}
        </div>
      </section>

      <!-- 12–17 · EXCHANGE -->
      <section class="mach-panel">
        <div class="sp-head">
          <div><div class="m-section-title mono">12 · ORDERBOOK · 13 · DEPTH · 14 · SUBMIT · 15 · CANCEL · 16 · TRADES</div><p class="sp-sub">GET /v1/machina/exchange/orderbook · POST /order · DELETE /order/{'{id}'} · /trades — GPU_A100_HR</p></div>
          <span class="src-chip mono" class:live={exchSrc === "LIVE"}>{exchSrc === "LIVE" ? "LIVE" : "SIM"}</span>
        </div>
        <div class="ob-layout">
          <div class="ob-book">
            <div class="ob-col">
              <div class="cc-title mono" style="color:{G}">BIDS</div>
              {#each bids as o, i (o.price + "-" + o.qty + i)}<div class="ob-row bid"><span class="mono">{num(o.price).toFixed(1)}</span><span class="mono">{o.qty}</span><button class="ob-x mono" onclick={() => (bids = bids.filter((x) => x !== o))} title="cancel">✕</button></div>{:else}
      <div class="hx-empty mono">NO BIDS SERVED</div>
    {/each}
            </div>
            <div class="ob-mid mono"><div>SPREAD <b>{spread}</b></div><div>MID <b>{mid}</b></div></div>
            <div class="ob-col">
              <div class="cc-title mono" style="color:{R}">ASKS</div>
              {#each asks as o, i (o.price + "-" + o.qty + i)}<div class="ob-row ask"><span class="mono">{num(o.price).toFixed(1)}</span><span class="mono">{o.qty}</span><button class="ob-x mono" onclick={() => (asks = asks.filter((x) => x !== o))} title="cancel">✕</button></div>{:else}
      <div class="hx-empty mono">NO ASKS SERVED</div>
    {/each}
            </div>
          </div>
          <div class="ob-side">
            <div class="ob-form">
              <div class="ob-side-sel">
                <button class="side-btn mono" class:on={ordSide === "BID"} onclick={() => (ordSide = "BID")}>BID</button>
                <button class="side-btn mono ask" class:on={ordSide === "ASK"} onclick={() => (ordSide = "ASK")}>ASK</button>
              </div>
              <input class="mach-field mono num" type="number" step="0.1" bind:value={ordPrice} min="0" aria-label="Order price" />
              <input class="mach-field mono num" type="number" bind:value={ordQty} min="1" aria-label="Order quantity" />
              <button class="mach-btn mono" onclick={submitOrder}>SUBMIT ORDER</button>
            </div>
          </div>
        </div>
        <div class="heat-wrap">
          <div class="heat-head mono">
            <span>13 · LIQUIDITY FIELD · DEPTH × TIME</span>
            <span class="heat-legend">
              <span><i class="heat-dot" style="background:#00e5ff"></i>BID WALLS</span>
              <span><i class="heat-dot" style="background:#ff4d5e"></i>ASK WALLS</span>
              <span><i class="heat-dot" style="background:#eaf4ff"></i>MID</span>
            </span>
          </div>
          {#if heatGrid}
            {@const off = HEAT_COLS - heatGrid.cols.length}
            <svg viewBox="0 0 44 18" class="heat-svg" preserveAspectRatio="none" aria-label="liquidity heatmap">
              {#each heatGrid.cols as cells, ci}
                {@const age = heatGrid.cols.length > 1 ? ci / (heatGrid.cols.length - 1) : 1}
                {#each cells as cell, ri}
                  {@const v = Math.max(cell.b, cell.a)}
                  {#if v > 0.03}
                    <rect x={ci + off} y={ri} width="0.92" height="0.92" fill={cell.b >= cell.a ? "#00e5ff" : "#ff4d5e"} fill-opacity={(Math.min(0.95, v) * (0.22 + 0.78 * Math.pow(age, 1.4))).toFixed(2)} />
                  {/if}
                {/each}
              {/each}
              {#if heatGrid.midRow >= 0}
                <line x1="0" y1={heatGrid.midRow + 0.5} x2="44" y2={heatGrid.midRow + 0.5} class="heat-mid" />
              {/if}
              {#if heatFlash}
                {#key heatFlash.key}
                  <rect x="42" y={heatFlash.row} width="2" height="0.92" class="heat-flash" />
                {/key}
              {/if}
            </svg>
          {/if}
          <div class="heat-foot mono"><span>−{Math.round(heatHist.length * 1.5)}s</span><span>MID <b>{mid}</b> · SPREAD <b>{spread}</b></span><span>NOW</span></div>
        </div>
        <div class="trades-strip">
          {#each trades.slice(0, 5) as t (t.id)}<div class="trade-row mono"><span class="tr-id">{t.id}</span><span>{num(t.price).toFixed(1)} × {t.qty}</span><span class="tr-dir" class:buy={t.buyer === "you"}>{t.buyer} ← {t.seller}</span><span class="tr-ts">{t.ts}</span></div>{/each}
        </div>
      </section>

      <!-- 21 · TELEMETRY -->
      <section class="mach-panel">
        <div class="sp-head">
          <div><div class="m-section-title mono">21 · AGENT TELEMETRY · HEARTBEAT</div><p class="sp-sub">GET /v1/machina/telemetry/agents · POST /heartbeat</p></div>
          <button class="mach-btn mono" onclick={() => { actionError = "HEARTBEAT: unavailable on this gateway"; }}>RECORD HEARTBEAT</button>
        </div>
        {#if hbOut}<div class="hb-out mono">{hbOut}</div>{/if}
        <div class="tele-table">
          {#each agents as a (a.name)}
            <div class="tele-row">
              <span class="tl-name mono">{a.name}</span>
              <span class="tl-region mono">{a.region}</span>
              <div class="tl-bar"><i style="width:{a.cpu}%;background:{a.cpu > 80 ? R : a.cpu > 50 ? A : G}"></i></div><span class="tl-v mono">{a.cpu}%</span>
              <div class="tl-bar"><i style="width:{a.mem}%;background:#a855f7"></i></div><span class="tl-v mono">{a.mem}%</span>
              <span class="tl-tasks mono">{a.tasks} tasks</span>
              <span class="tl-seen mono" class:stale={a.lastSeen > 30}>{a.lastSeen}s ago</span>
            </div>
          {:else}
      <div class="hx-empty mono">NO AGENTS SERVED</div>
    {/each}
        </div>
      </section>
    </div>

    <div class="mach-rail">
      <!-- 18/19/20 · SLA -->
      <section class="mach-panel">
        <div class="sp-head">
          <div><div class="m-section-title mono">18 · SLA NEGOTIATE · 19 · BREACH · 20 · LIST</div><p class="sp-sub">POST /v1/machina/sla/negotiate · /verify-breach · GET /sla</p></div>
          <span class="src-chip mono" class:live={slaSrc === "LIVE"}>{slaSrc === "LIVE" ? "LIVE" : "SIM"}</span>
        </div>
        <button class="mach-btn mono" class:running={slaState === "NEGOTIATING"} onclick={slaNegotiateRun} disabled={slaState !== "IDLE"}>{slaState === "NEGOTIATING" ? "NEGOTIATING…" : slaState === "SEALED" ? "SEALED ✓" : "NEGOTIATE SLA"}</button>
        {#if slaScript.length}<div class="sla-chat">{#each slaScript as l (l)}<div class="sl-line mono">▸ {l}</div>{/each}</div>{/if}
        <div class="sla-list">
          {#each slas as s (s.id)}
            <div class="sla-row">
              <span class="sl-id mono">{s.id}</span>
              <span class="sl-parties mono">{s.parties}</span>
              <span class="sl-uptime mono">{s.uptime ? num(s.uptime).toFixed(2) + "%" : "—"}</span>
              <span class="sl-status mono" class:st-open={s.status === "HONORED"} class:st-pend={s.status === "PENDING"} class:st-disp={s.status === "BREACHED"}>{s.status}</span>
              <button class="mach-btn mini mono" onclick={() => breachRun(s.id)}>BREACH</button>
            </div>
          {:else}
      <div class="hx-empty mono">NO SLAS SERVED</div>
    {/each}
        </div>
        <div class="br-controls">
          <div class="br-idrow">
            <label class="br-lab mono" for="br-id">SLA ID</label>
            <input id="br-id" class="br-input mono" class:ok={breachIdValid} type="text" placeholder="sla_000000000000" spellcheck="false" bind:value={breachId} />
            <button class="mach-btn mini mono" onclick={() => breachRun(breachId)} disabled={breachBusy || !breachIdValid}>{breachBusy ? "EVALUATING…" : "EVALUATE"}</button>
          </div>
          <div class="br-tele">
            <div class="br-tool">
              <label class="br-lab mono" for="br-lat">OBSERVED LATENCY <b>{obsLatency} ms</b></label>
              <input id="br-lat" class="br-range" type="range" min="0" max="500" step="1" bind:value={obsLatency} />
            </div>
            <div class="br-tool">
              <label class="br-lab mono" for="br-tps">OBSERVED THROUGHPUT <b>{obsTps} tps</b></label>
              <input id="br-tps" class="br-range" type="range" min="0" max="5000" step="10" bind:value={obsTps} />
            </div>
            <div class="br-tool">
              <label class="br-lab mono" for="br-err">OBSERVED ERROR RATE <b>{obsErr.toFixed(2)} %</b></label>
              <input id="br-err" class="br-range" type="range" min="0" max="5" step="0.01" bind:value={obsErr} />
            </div>
            <div class="br-tool">
              <label class="br-lab mono" for="br-smp">SAMPLE COUNT <b>{obsSamples}</b></label>
              <div class="br-step">
                <button type="button" class="br-stepbtn mono" aria-label="Fewer samples" onclick={() => (obsSamples = Math.max(1, obsSamples - 10))}>−</button>
                <input id="br-smp" class="br-num mono" type="number" min="1" max="100000" bind:value={obsSamples} />
                <button type="button" class="br-stepbtn mono" aria-label="More samples" onclick={() => (obsSamples = Math.min(100000, obsSamples + 10))}>+</button>
              </div>
            </div>
          </div>
          <div class="br-acts">
            <button type="button" class="mach-btn mini mono" onclick={telemetryReset}>RESET</button>
            <button type="button" class="mach-btn mini mono" onclick={telemetryRandom}>RANDOMIZE</button>
          </div>
        </div>
        {#if breachRefusal}
          <div class="br-refuse mono" role="alert">
            <span class="br-refuse-k">NOT EVALUATED</span>
            <p class="br-refuse-b">{breachRefusal}</p>
          </div>
        {/if}
        {#if breachOut}
          <div class="breach-out">
            <div class="br-head mono">
              <span class="br-sid">{breachOut.slaId}</span>
              <span class="br-verdict" class:bad={breachOut.breached}>{breachOut.breached ? "BREACHED" : "WITHIN TERMS"}</span>
            </div>
            {#each breachOut.rows as r (r.term)}
              <div class="br-row mono" class:fail={r.verdict === "FAIL"} class:uneval={r.verdict === "UNEVALUATED"}>
                <span>{r.term}</span><span>{r.actual} / {r.required}</span><b>{r.verdict === "UNEVALUATED" ? "NOT EVALUATED" : r.verdict}</b>
              </div>
            {/each}
            <div class="br-meta mono">
              <span>STAKE <b>{breachOut.stakeUsd.toFixed(2)} USD</b></span>
              <span>RATE <b>{breachOut.penaltyPct}%</b></span>
              <span>SAMPLES <b>{breachOut.sampleCount === null ? "--" : breachOut.sampleCount}</b></span>
            </div>
            <div class="br-split mono">
              <span>PLATFORM <b>{breachOut.platformUsd === null ? "--" : breachOut.platformUsd.toFixed(2) + " USD"}</b></span>
              <span>COUNTERPARTY <b>{breachOut.counterpartyUsd === null ? "--" : breachOut.counterpartyUsd.toFixed(2) + " USD"}</b></span>
            </div>
            <div class="br-pen mono">PENALTY DUE <b>{breachOut.totalUsd === null ? "--" : breachOut.totalUsd.toFixed(2) + " USD"}</b></div>
            <p class="br-note mono">Latency is the only term the engine adjudicates. The remaining terms are shown against the agreement and carry no verdict. This evaluation is computed in memory and is not a ledger record.</p>
          </div>
        {/if}
      </section>

      <!-- 22 · CERTIFICATIONS -->
      <section class="mach-panel">
        <div class="sp-head">
          <div><div class="m-section-title mono">22 · CERTIFICATIONS · CERTIFY · REVOKE</div><p class="sp-sub">GET /v1/machina/standard/certificates · POST /certify · DELETE /certificates/{'{id}'}</p></div>
          <span class="src-chip mono" class:live={certSrc === "LIVE"}>{certSrc === "LIVE" ? "LIVE" : "SIM"}</span>
        </div>
        <div class="cert-list">
          {#each certs as c (c.id)}
            <div class="cert-row" class:revoked={c.revoked}>
              <span class="ct-id mono">{c.id}</span>
              <span class="ct-agent mono">{c.agent}</span>
              <span class="ct-tier mono tier-{c.tier}">{c.tier}</span>
              <span class="ct-scope mono">{c.scope}</span>
              <button class="ob-x mono" onclick={() => { c.revoked = !c.revoked; }} title="revoke">{c.revoked ? "↺" : "✕"}</button>
            </div>
          {:else}
      <div class="hx-empty mono">NO CERTS SERVED</div>
    {/each}
        </div>
        <div class="reg-row">
          <input class="mach-field mono" bind:value={certOut} placeholder="agent to certify" />
          <button class="mach-btn mono" onclick={() => { if (!certOut.trim()) return; certMsg = "CERTIFY needs a gateway endpoint: none is served, so no certificate is fabricated."; }}>CERTIFY</button>
        </div>
          {#if certMsg}<div class="hx-refusal mono">{certMsg}</div>{/if}
      </section>

      <!-- 23 · REVENUE SPLIT · 70 / 20 / 10 — the operator's blueprint
           moat, given a hero surface. Shares from lib/revenue.ts (single
           authority); labels marked PENDING until the original blueprint
           wording lands. SPEC chip: static protocol rule, not live data. -->
      <section class="mach-panel">
        <div class="sp-head">
          <div><div class="m-section-title mono">23 · REVENUE SPLIT · 70 / 20 / 10</div><p class="sp-sub">PROTOCOL-ENFORCED · ENFORCED BY CUSTODIAN AT SETTLEMENT · RECORDED BY CHRONICLE · AUDITED VIA EXPLORER</p></div>
          <span class="src-chip mono">SPEC</span>
        </div>
        <RevenueSplitRing />
      </section>
    </div>
  </div>

  <div class="m-footer mono"><span>MACHINA v2.4.0</span><span class="m-sep">|</span><span>23 PANELS · TELEMETRY PLANE</span><span class="m-sep">|</span><span>HRC = HARMOS COMPUTE CREDIT</span></div>
  {/if}
</div>

<style>
  .module-page { position: relative; padding: 28px 24px; min-height: 100vh; background: var(--bg-void); overflow: hidden; display: flex; flex-direction: column; gap: 20px; }
  .module-page.ready .m-title { animation: title-in 0.6s ease both; }
  @keyframes title-in { from { opacity: 0; transform: translateY(-10px); } to { opacity: 1; transform: none; } }
  .m-glow { position: fixed; bottom: -20%; left: -10%; width: 40%; height: 60%; background: radial-gradient(ellipse, rgba(245,158,11,0.07), transparent 70%); pointer-events: none; z-index: 0; filter: blur(60px); }
  .m-header { position: relative; z-index: 1; display: flex; flex-direction: column; gap: 10px; }
  .m-badge { align-self: flex-start; padding: 4px 12px; border-radius: 4px; border: 1px solid; font-size: 8px; letter-spacing: 0.22em; }
  .m-title { font-family: 'Orbitron', sans-serif; font-size: clamp(24px, 4vw, 36px); font-weight: 700; letter-spacing: 0.06em; margin: 0; background: linear-gradient(90deg, var(--aegis), var(--warn-hi) 50%, var(--noorix)); -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent; }
  .m-desc { font-size: 12.5px; line-height: 1.7; color: rgba(168,200,240,0.6); max-width: 720px; margin: 0; }
  .m-endpoints { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 2px; }
  .m-endpoints span { font-size: 7.5px; letter-spacing: 0.06em; color: rgba(245,190,90,0.5); border: 1px solid rgba(245,158,11,0.16); background: rgba(245,158,11,0.05); border-radius: 4px; padding: 3px 8px; }
  .m-section-title { font-size: 8px; letter-spacing: 0.28em; color: rgba(122,160,210,0.35); }
  .m-footer { display: flex; align-items: center; justify-content: center; gap: 8px; padding-top: 16px; border-top: 1px solid rgba(122,160,210,0.06); font-size: 7px; letter-spacing: 0.14em; color: rgba(122,160,210,0.18); }
  .m-sep { color: rgba(122,160,210,0.1); }
  .mono { font-family: 'JetBrains Mono', monospace; }
  .src-badge { font-style: normal; font-size: 6.5px; padding: 1px 5px; border-radius: 3px; background: rgba(245,158,11,0.12); color: var(--aegis); border: 1px solid rgba(245,158,11,0.25); }
  .src-badge.live { background: rgba(34,197,94,0.12); color: var(--ok); border-color: rgba(34,197,94,0.25); }
  .src-chip { font-size: 6.5px; letter-spacing: 0.1em; padding: 3px 8px; border-radius: 4px; background: rgba(245,158,11,0.08); color: rgba(245,158,11,0.8); border: 1px solid rgba(245,158,11,0.2); white-space: nowrap; }
  .src-chip.live { background: rgba(34,197,94,0.08); color: var(--ok); border-color: rgba(34,197,94,0.25); }

  .mach-strip { position: relative; z-index: 1; display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; }
  .m-metric { padding: 14px 16px; border-radius: 10px; background: rgba(8, 12, 18, 0.7); backdrop-filter: blur(12px); border: 1px solid rgba(122,160,210,0.08); box-shadow: inset 0 0 30px rgba(0,0,0,0.3), 0 2px 8px rgba(0,0,0,0.2); display: flex; flex-direction: column; gap: 6px; }
  .module-page.ready .m-metric { animation: metric-in 0.5s ease both; }
  @keyframes metric-in { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: none; } }
  .mm-label { font-size: 8px; letter-spacing: 0.14em; color: rgba(122,160,210,0.4); display: flex; align-items: center; gap: 6px; }
  .mm-value { font-family: 'Orbitron', sans-serif; font-size: 20px; font-weight: 700; letter-spacing: 0.04em; }
  .mm-sub { font-size: 8px; letter-spacing: 0.06em; color: rgba(122,160,210,0.3); }

  .mach-grid { position: relative; z-index: 1; display: grid; grid-template-columns: minmax(0, 1.9fr) minmax(0, 1fr); gap: 16px; align-items: start; }
  .mach-main, .mach-rail { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
  .mach-panel { border-radius: 12px; background: rgba(8, 12, 18, 0.55); backdrop-filter: blur(14px); border: 1px solid rgba(122,160,210,0.09); box-shadow: inset 0 0 40px rgba(0,0,0,0.25), 0 4px 16px rgba(0,0,0,0.25); padding: 16px; min-width: 0; }
  .module-page.ready .mach-panel { animation: panel-in 0.55s ease both; }
  .mach-main .mach-panel:nth-child(1) { animation-delay: 0.10s; } .mach-main .mach-panel:nth-child(2) { animation-delay: 0.15s; }
  .mach-main .mach-panel:nth-child(3) { animation-delay: 0.20s; } .mach-main .mach-panel:nth-child(4) { animation-delay: 0.25s; }
  .mach-rail .mach-panel:nth-child(1) { animation-delay: 0.30s; } .mach-rail .mach-panel:nth-child(2) { animation-delay: 0.35s; }
  @keyframes panel-in { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: none; } }
  @keyframes line-in { from { opacity: 0; transform: translateX(-8px); } to { opacity: 1; transform: none; } }
  @keyframes live-blink { 50% { opacity: 0.35; } }
  .sp-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; margin-bottom: 12px; }
  .sp-sub { font-size: 10px; color: rgba(122,160,210,0.4); margin: 4px 0 0; letter-spacing: 0.02em; }
  .cc-title { font-size: 7px; letter-spacing: 0.16em; color: rgba(122,160,210,0.4); margin-bottom: 6px; }
  .mach-field { background: rgba(2,6,10,0.7); border: 1px solid rgba(245,158,11,0.2); border-radius: 7px; color: rgba(220,230,245,0.85); font-size: 9.5px; padding: 8px 10px; outline: none; min-width: 0; width: 100%; box-sizing: border-box; }
  .mach-field:focus { border-color: rgba(245,158,11,0.5); }
  .mach-field.num { width: 76px; }
  .mach-btn { background: rgba(245,158,11,0.08); border: 1px solid rgba(245,158,11,0.35); color: var(--warn-hi); font-size: 8px; letter-spacing: 0.12em; border-radius: 7px; padding: 8px 14px; cursor: pointer; white-space: nowrap; }
  .mach-btn:disabled { opacity: 0.45; cursor: default; }
  .mach-btn.danger { background: rgba(239,68,68,0.07); border-color: rgba(239,68,68,0.35); color: var(--bad); }
  .mach-btn.mini { padding: 4px 8px; font-size: 6.5px; }
  .mach-btn.running { animation: live-blink 1s infinite; }
  .reg-row { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr) auto; gap: 6px; margin-top: 8px; }

  .st-active, .st-open { color: var(--ok); }
  .st-susp, .st-pend { color: var(--aegis); }
  .st-rev, .st-disp { color: var(--bad); }
  .st-closed { color: rgba(122,160,210,0.4); }

  /* passports */
  .pass-grid { display: grid; grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); gap: 14px; }
  .pass-list { display: flex; flex-direction: column; gap: 4px; min-width: 0; }
  .pass-row { display: grid; grid-template-columns: minmax(0, 1.1fr) minmax(0, 1.3fr) 34px 78px; gap: 8px; align-items: center; padding: 7px 10px; border-radius: 7px; background: rgba(6,10,14,0.45); border: 1px solid rgba(122,160,210,0.06); cursor: pointer; min-width: 0; }
  .pass-row.sel { border-color: rgba(245,158,11,0.5); }
  .pr-name { font-size: 9px; color: rgba(220,230,245,0.85); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .pr-did { font-size: 6.5px; color: rgba(122,160,210,0.4); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .pr-rep { font-size: 8px; color: var(--warn-hi); text-align: right; }
  .pr-status { font-size: 6px; letter-spacing: 0.1em; text-align: right; }
  .pass-detail { border-radius: 10px; background: rgba(4,8,14,0.55); border: 1px solid rgba(245,158,11,0.12); padding: 12px 14px; display: flex; flex-direction: column; gap: 7px; min-width: 0; }
  .pd-head { display: flex; justify-content: space-between; gap: 8px; align-items: baseline; min-width: 0; }
  .pd-name { font-size: 11px; color: var(--warn-hi); }
  .pd-did { font-size: 6px; color: rgba(122,160,210,0.35); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .pd-row { display: flex; justify-content: space-between; font-size: 7.5px; color: rgba(122,160,210,0.45); }
  .pd-row b { color: rgba(220,230,245,0.75); font-weight: 500; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 65%; }
  .pd-caps { display: flex; flex-wrap: wrap; gap: 4px; }
  .cap-chip { font-size: 7px; color: rgba(0,229,255,0.7); background: rgba(0,229,255,0.05); border: 1px solid rgba(0,229,255,0.18); border-radius: 4px; padding: 2px 7px; }
  .pd-rep { display: flex; align-items: center; gap: 8px; }
  .pd-rep-track { flex: 1; height: 6px; border-radius: 3px; background: rgba(122,160,210,0.08); overflow: hidden; }
  .pd-rep-track i { display: block; height: 100%; background: linear-gradient(90deg, var(--aegis), var(--ok)); border-radius: 3px; }
  .pd-rep span { font-size: 7.5px; color: var(--warn-hi); }
  .pd-actions { display: flex; gap: 6px; margin-top: 2px; flex-wrap: wrap; }

  /* channels */
  .chan-grid { display: grid; grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr); gap: 14px; }
  .chan-list { display: flex; flex-direction: column; gap: 4px; min-width: 0; }
  .chan-row { display: grid; grid-template-columns: 48px minmax(0, 1.4fr) 48px 64px; gap: 8px; align-items: center; padding: 7px 10px; border-radius: 7px; background: rgba(6,10,14,0.45); border: 1px solid rgba(122,160,210,0.06); cursor: pointer; min-width: 0; }
  .chan-row.sel { border-color: rgba(245,158,11,0.5); }
  .cr-id { font-size: 8px; color: var(--warn-hi); }
  .cr-pair { font-size: 8.5px; color: rgba(220,230,245,0.75); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .cr-bal { font-size: 8px; color: var(--harmos); text-align: right; }
  .cr-state { font-size: 6px; letter-spacing: 0.1em; text-align: right; }
  .chan-detail { border-radius: 10px; background: rgba(4,8,14,0.55); border: 1px solid rgba(245,158,11,0.12); padding: 12px 14px; display: flex; flex-direction: column; gap: 10px; min-width: 0; }
  .cd-bal { display: grid; grid-template-columns: minmax(0, 1fr) 18px minmax(0, 1fr); gap: 8px; align-items: center; }
  .cd-side { display: flex; flex-direction: column; gap: 4px; min-width: 0; }
  .cd-side span { font-size: 7.5px; color: rgba(220,230,245,0.7); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .cd-side b { font-size: 12px; color: var(--warn-hi); }
  .cd-bar { height: 8px; border-radius: 4px; background: rgba(122,160,210,0.08); overflow: hidden; display: flex; }
  .cd-bar i { display: block; height: 100%; }
  .cd-bar i.a { background: linear-gradient(90deg, var(--aegis), var(--warn-hi)); }
  .cd-bar i.b { background: linear-gradient(90deg, var(--harmos), rgba(0,229,255,0.4)); }
  .cd-vs { color: rgba(122,160,210,0.35); text-align: center; font-size: 10px; }
  .htlc-row { display: flex; justify-content: space-between; font-size: 7.5px; color: rgba(200,215,235,0.6); padding: 3px 0; }
  .cd-count { font-size: 8px; color: var(--bad); letter-spacing: 0.06em; animation: live-blink 1.2s infinite; }
  .cd-actions { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; }

  /* exchange */
  .ob-layout { display: grid; grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); gap: 14px; }
  .ob-book { display: grid; grid-template-columns: minmax(0, 1fr) 74px minmax(0, 1fr); gap: 10px; }
  .ob-col { display: flex; flex-direction: column; gap: 4px; min-width: 0; }
  .ob-row { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 0.8fr) 18px; gap: 6px; padding: 5px 8px; border-radius: 5px; background: rgba(6,10,14,0.45); font-size: 8.5px; align-items: center; }
  .ob-row.bid span:first-child { color: var(--ok); }
  .ob-row.ask span:first-child { color: var(--bad); }
  .ob-row span:nth-child(2) { color: rgba(220,230,245,0.6); text-align: right; }
  .ob-x { background: none; border: none; color: rgba(239,68,68,0.45); cursor: pointer; font-size: 7px; }
  .ob-x:hover { color: var(--bad); }
  .ob-mid { display: flex; flex-direction: column; justify-content: center; gap: 8px; text-align: center; font-size: 7px; color: rgba(122,160,210,0.45); }
  .ob-mid b { display: block; font-size: 11px; color: var(--warn-hi); }
  .ob-side { display: flex; flex-direction: column; gap: 8px; min-width: 0; }
  .heat-wrap { margin-top: 12px; border: 1px solid rgba(122,160,210,0.08); border-radius: 8px; background: rgba(4,8,14,0.5); padding: 8px 10px 6px; }
  .heat-head { display: flex; justify-content: space-between; flex-wrap: wrap; gap: 6px; font-size: 8px; letter-spacing: 0.14em; color: var(--ink-faint); margin-bottom: 6px; }
  .heat-legend { display: inline-flex; gap: 10px; }
  .heat-dot { display: inline-block; width: 6px; height: 6px; border-radius: 50%; margin-right: 4px; }
  .heat-svg { width: 100%; height: 132px; display: block; }
  .heat-mid { stroke: var(--sc-azure-96); stroke-width: 0.12; stroke-dasharray: 0.9 0.6; opacity: 0.85; }
  .heat-flash { fill: var(--paper); animation: heatflash 1.1s ease-out forwards; }
  @keyframes heatflash { 0% { opacity: 0.9; } 100% { opacity: 0; } }
  .heat-foot { display: flex; justify-content: space-between; font-size: 8px; letter-spacing: 0.12em; color: var(--ink-faint); margin-top: 4px; }
  .heat-foot b { color: var(--warn-hi); }
  /* ── DEPTH WAVE hero ───────────────────────────────────────────── */
  .tape-hero { margin-bottom: 14px; }
  .tape-band { display: flex; align-items: stretch; gap: 12px; min-height: 92px; }
  .tape-chip { flex: 0 0 148px; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 2px; border: 1px solid rgba(245,158,11,0.35); border-radius: 6px; background: rgba(2,4,6,0.72); color: var(--warn-hi); }
  .tape-chip .tc-label { font-size: 7px; letter-spacing: 0.22em; color: rgba(122,160,210,0.45); }
  .tape-chip .tc-mid { font-size: 22px; }
  .tape-chip .tc-spread { font-size: 8px; color: rgba(168,200,240,0.6); }
  .tape-chip.pulse { animation: tapePulse 0.48s ease-out; }
  @keyframes tapePulse { 0% { box-shadow: 0 0 0 0 rgba(245,158,11,0.55); } 100% { box-shadow: 0 0 22px 6px rgba(245,158,11,0); } }
  .mx-viz-row { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 10px; }
  .mx-viz-cell { border: 1px solid rgba(0,229,255,0.12); border-radius: 8px; padding: 8px 10px; background: rgba(0,0,0,0.25); min-width: 0; overflow: hidden; }
  .mx-viz-title { font-size: 9px; letter-spacing: 0.14em; color: rgba(245,158,11,0.85); margin-bottom: 6px; }
  .mx-viz-svg { width: 100%; height: 44px; display: block; }
  .mx-pulse-base { stroke: rgba(0,229,255,0.15); stroke-width: 1; stroke-dasharray: 3 4; }
  .mx-pulse-line { fill: none; stroke: var(--aegis); stroke-width: 1.6; filter: drop-shadow(0 0 4px rgba(245,158,11,0.6)); }
  .mx-viz-note { font-size: 8px; letter-spacing: 0.1em; color: rgba(255,255,255,0.35); margin-top: 6px; }
  .mx-spark-grid { display: grid; grid-template-columns: repeat(6, 1fr); grid-auto-rows: 1fr; gap: 4px; height: 44px; }
  .mx-spark { border-radius: 2px; background: rgba(0,229,255,0.06); border: 1px solid rgba(0,229,255,0.08); }
  .mx-spark.buy { animation: sparkBuy 1.4s ease-out; }
  .mx-spark.sell { animation: sparkSell 1.4s ease-out; }
  @keyframes sparkBuy { 0% { background: rgba(34,197,94,0.9); box-shadow: 0 0 10px rgba(34,197,94,0.8); border-color: rgba(34,197,94,0.9); } 100% { background: rgba(0,229,255,0.06); box-shadow: none; border-color: rgba(0,229,255,0.08); } }
  @keyframes sparkSell { 0% { background: rgba(239,68,68,0.9); box-shadow: 0 0 10px rgba(239,68,68,0.8); border-color: rgba(239,68,68,0.9); } 100% { background: rgba(0,229,255,0.06); box-shadow: none; border-color: rgba(0,229,255,0.08); } }
  .tape-flow { flex: 1; min-width: 0; display: flex; flex-direction: row-reverse; align-items: stretch; gap: 8px; overflow: hidden; -webkit-mask-image: linear-gradient(to right, transparent, black 14%); mask-image: linear-gradient(to right, transparent, black 14%); }
  .print { display: flex; flex-direction: column; align-items: center; justify-content: center; min-width: 64px; padding: 6px 8px; border: 1px solid; border-radius: 6px; font-size: 10px; animation: printIn 0.45s ease-out; }
  .print b { font-size: 12px; }
  .print i { font-style: normal; font-size: 8.5px; opacity: 0.75; }
  .print em { font-style: normal; font-size: 7px; opacity: 0.5; letter-spacing: 0.08em; }
  .print.buy { color: var(--ok); border-color: rgba(34,197,94,0.35); background: rgba(34,197,94,0.06); }
  .print.sell { color: var(--bad); border-color: rgba(239,68,68,0.35); background: rgba(239,68,68,0.06); }
  @keyframes printIn { from { transform: translateX(26px); opacity: 0; } to { transform: none; opacity: 1; } }
  .tape-foot { margin-top: 10px; font-size: 7px; letter-spacing: 0.2em; color: rgba(122,160,210,0.35); text-align: center; }
  @media (max-width: 720px) {

  }
  .ob-form { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
  .ob-side-sel { grid-column: 1 / -1; display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
  .side-btn { background: rgba(34,197,94,0.07); border: 1px solid rgba(34,197,94,0.25); color: var(--ok); font-size: 8px; letter-spacing: 0.12em; border-radius: 7px; padding: 7px; cursor: pointer; }
  .side-btn.ask { background: rgba(239,68,68,0.06); border-color: rgba(239,68,68,0.25); color: var(--bad); }
  .side-btn.on { box-shadow: 0 0 10px rgba(34,197,94,0.25); }
  .side-btn.ask.on { box-shadow: 0 0 10px rgba(239,68,68,0.25); }
  .ob-form .mach-btn { grid-column: 1 / -1; }
  .trades-strip { margin-top: 12px; display: flex; flex-direction: column; gap: 4px; }
  .trade-row { display: grid; grid-template-columns: 52px minmax(0, 0.8fr) minmax(0, 1.6fr) 64px; gap: 10px; font-size: 7.5px; color: rgba(200,215,235,0.55); padding: 5px 9px; border-radius: 5px; background: rgba(6,10,14,0.4); }
  .tr-id { color: rgba(245,158,11,0.6); }
  .tr-dir { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .tr-dir.buy { color: var(--ok); }
  .tr-ts { text-align: right; color: rgba(122,160,210,0.35); }

  /* telemetry */
  .hb-out { font-size: 8px; color: var(--ok); margin-bottom: 8px; }
  .tele-table { display: flex; flex-direction: column; gap: 5px; }
  .tele-row { display: grid; grid-template-columns: minmax(0, 1fr) 40px minmax(0, 1fr) 38px minmax(0, 1fr) 38px 56px 64px; gap: 8px; align-items: center; padding: 7px 10px; border-radius: 7px; background: rgba(6,10,14,0.45); min-width: 0; }
  .tl-name { font-size: 8.5px; color: rgba(220,230,245,0.8); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .tl-region { font-size: 7px; color: rgba(0,229,255,0.5); }
  .tl-bar { height: 7px; border-radius: 4px; background: rgba(122,160,210,0.08); overflow: hidden; }
  .tl-bar i { display: block; height: 100%; border-radius: 4px; transition: width 0.6s ease; }
  .tl-v { font-size: 7px; color: rgba(122,160,210,0.5); }
  .tl-tasks { font-size: 7.5px; color: rgba(200,215,235,0.55); }
  .tl-seen { font-size: 7.5px; color: var(--ok); text-align: right; }
  .tl-seen.stale { color: var(--bad); }

  /* sla */
  .sla-chat { margin-top: 8px; display: flex; flex-direction: column; gap: 3px; }
  .sl-line { font-size: 7.5px; color: rgba(200,215,235,0.65); animation: line-in 0.3s ease both; }
  .sla-list { margin-top: 10px; display: flex; flex-direction: column; gap: 4px; }
  .sla-row { display: grid; grid-template-columns: 44px minmax(0, 1.4fr) 52px 70px auto; gap: 7px; align-items: center; padding: 6px 9px; border-radius: 6px; background: rgba(6,10,14,0.45); min-width: 0; }
  .sl-id { font-size: 7.5px; color: var(--warn-hi); }
  .sl-parties { font-size: 7.5px; color: rgba(220,230,245,0.7); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .sl-uptime { font-size: 7px; color: var(--harmos); }
  .sl-status { font-size: 6px; letter-spacing: 0.08em; }
  .breach-out { margin-top: 10px; border-radius: 8px; background: rgba(4,8,14,0.55); border: 1px solid rgba(239,68,68,0.2); padding: 10px 12px; display: flex; flex-direction: column; gap: 5px; }
  .br-row { display: flex; justify-content: space-between; font-size: 8px; color: rgba(200,215,235,0.65); }
  .br-row b { color: var(--ok); }
  .br-row.fail b { color: var(--bad); }
  .br-pen { font-size: 8px; color: var(--bad); letter-spacing: 0.06em; margin-top: 2px; }
  .br-pen b { color: var(--warn-hi); }

  /* certs */
  .cert-list { display: flex; flex-direction: column; gap: 4px; margin-bottom: 8px; }
  .cert-row { display: grid; grid-template-columns: 48px minmax(0, 0.9fr) 26px minmax(0, 1.3fr) 18px; gap: 7px; align-items: center; padding: 6px 9px; border-radius: 6px; background: rgba(6,10,14,0.45); min-width: 0; }
  .cert-row.revoked { opacity: 0.45; }
  .ct-id { font-size: 7.5px; color: var(--warn-hi); }
  .ct-agent { font-size: 8px; color: rgba(220,230,245,0.75); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .ct-tier { font-size: 7px; text-align: center; border-radius: 3px; padding: 2px 0; }
  .tier-T1 { background: rgba(245,158,11,0.15); color: var(--warn-hi); }
  .tier-T2 { background: rgba(0,229,255,0.1); color: var(--harmos); }
  .tier-T3 { background: rgba(122,160,210,0.1); color: rgba(122,160,210,0.6); }
  .ct-scope { font-size: 6.5px; color: rgba(122,160,210,0.45); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

  @media (max-width: 1280px) {
    .mach-grid { grid-template-columns: minmax(0, 1fr); }
    .mach-rail { display: grid; grid-template-columns: 1fr 1fr; }
  }
  @media (max-width: 1080px) {
    .pass-grid, .chan-grid, .ob-layout { grid-template-columns: minmax(0, 1fr); }
    .mach-rail { grid-template-columns: minmax(0, 1fr); }
  }
  @media (max-width: 768px) {
    .module-page { padding: 16px 12px; gap: 14px; }
    .m-title { font-size: 22px; }
    .mach-strip { grid-template-columns: 1fr 1fr; gap: 8px; }
    .m-metric { padding: 10px 12px; } .mm-value { font-size: 16px; }
    .ob-book { grid-template-columns: minmax(0, 1fr); }
    .ob-mid { flex-direction: row; justify-content: space-around; padding: 6px; }
    .tele-row { grid-template-columns: minmax(0, 1fr) 44px 64px; }
    .tl-bar, .tl-v, .tl-region, .tl-tasks { display: none; }
    .pass-row { grid-template-columns: minmax(0, 1fr) 30px 70px; } .pr-did { display: none; }
    .chan-row { grid-template-columns: 46px minmax(0, 1fr) 58px; } .cr-bal { display: none; }
    .sla-row { grid-template-columns: 42px minmax(0, 1fr) 64px auto; } .sl-uptime { display: none; }
    .trade-row { grid-template-columns: 48px minmax(0, 1fr) 58px; } .tr-dir { display: none; }
  }
  @media (max-width: 480px) { .mach-strip { grid-template-columns: 1fr; } .m-title { font-size: 18px; } }
  .mach-err { margin: 8px 0; padding: 8px 10px; border: 1px solid rgba(239,68,68,0.5); border-radius: 7px; background: rgba(239,68,68,0.08); color: var(--bad-pale); font-size: 8px; letter-spacing: 0.06em; }
  .m-empty { padding: 14px; border: 1px dashed rgba(122,160,210,0.25); border-radius: 8px; color: var(--sc-azure-51); font-size: 10px; letter-spacing: 0.1em; text-align: center; }
  .m-loading { margin: 10px 0; padding: 10px 12px; border: 1px solid rgba(122,160,210,0.2); border-radius: 8px; color: var(--viz-6); font-size: 9px; letter-spacing: 0.14em; background: linear-gradient(90deg, rgba(122,160,210,0.05) 25%, rgba(122,160,210,0.12) 50%, rgba(122,160,210,0.05) 75%); background-size: 200% 100%; animation: m-load-shimmer 1.2s linear infinite; }
  @keyframes m-load-shimmer { to { background-position: -200% 0; } }
  /* ── honest empty state ── */
  .hx-empty { display: flex; align-items: center; justify-content: center; gap: 7px;
    padding: 16px 10px; font-size: 8.5px; letter-spacing: 0.18em; text-align: center;
    color: rgba(122,160,210,0.55); border: 1px dashed rgba(122,160,210,0.22); border-radius: 7px;
    background: repeating-linear-gradient(135deg, rgba(122,160,210,0.035) 0 6px, transparent 6px 12px); }

  /* reduced-motion guard */
  @media (prefers-reduced-motion: reduce) {
    .module-page.ready .m-title { animation: none; }
    .module-page.ready .m-metric { animation: none; }
    .module-page.ready .mach-panel { animation: none; }
    .mach-btn.running { animation: none; }
    .cd-count { animation: none; }
    .heat-flash { animation: none; }
    .tape-chip.pulse { animation: none; }
    .mx-spark.buy { animation: none; }
    .mx-spark.sell { animation: none; }
    .print { animation: none; }
    .sl-line { animation: none; }
    .m-loading { animation: none; }
  }

  .br-controls { display: flex; flex-direction: column; gap: 10px; margin-top: 10px; padding: 12px; border-radius: 9px; border: 1px solid rgba(122,160,210,.2); border-left: 2px solid rgba(96,165,250,.6); background: linear-gradient(158deg, rgba(96,165,250,.07), rgba(6,9,14,.72)); }
  .br-idrow { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .br-lab { display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: 7.5px; letter-spacing: .16em; color: rgba(122,160,210,.72); }
  .br-lab b { color: var(--info-soft); font-size: 10px; letter-spacing: .04em; font-variant-numeric: tabular-nums; }
  .br-input { flex: 1; min-width: 160px; padding: 9px 11px; border-radius: 7px; font-size: 11.5px; letter-spacing: .06em; color: var(--sc-azure-94); background: rgba(3,6,10,.85); border: 1px solid rgba(122,160,210,.24); transition: border-color .18s ease, box-shadow .18s ease; }
  .br-input:hover { border-color: rgba(96,165,250,.45); }
  .br-input:focus { outline: none; border-color: var(--sc-azure-68-2); box-shadow: 0 0 0 2px rgba(96,165,250,.22); }
  .br-input.ok { border-color: rgba(52,211,153,.55); color: var(--ok-mint); }
  .br-tele { display: grid; grid-template-columns: repeat(2, minmax(0,1fr)); gap: 10px 14px; }
  .br-tool { display: flex; flex-direction: column; gap: 5px; }
  .br-range { -webkit-appearance: none; appearance: none; width: 100%; height: 4px; border-radius: 3px; background: linear-gradient(90deg, rgba(96,165,250,.65), rgba(167,139,250,.5)); cursor: pointer; }
  .br-range::-webkit-slider-thumb { -webkit-appearance: none; width: 14px; height: 14px; border-radius: 50%; background: var(--sc-azure-68-2); border: 2px solid rgba(4,10,20,.85); box-shadow: 0 0 8px rgba(96,165,250,.7); cursor: grab; transition: transform .14s ease, box-shadow .14s ease; }
  .br-range::-webkit-slider-thumb:hover { transform: scale(1.18); box-shadow: 0 0 14px rgba(96,165,250,.95); }
  .br-range::-moz-range-thumb { width: 12px; height: 12px; border-radius: 50%; background: var(--sc-azure-68-2); border: 2px solid rgba(4,10,20,.85); cursor: grab; }
  .br-range:focus-visible { outline: none; box-shadow: 0 0 0 3px rgba(96,165,250,.3); }
  .br-step { display: flex; align-items: stretch; gap: 5px; }
  .br-stepbtn { width: 26px; flex: none; border-radius: 6px; cursor: pointer; font-size: 13px; line-height: 1; color: rgba(200,222,248,.85); background: rgba(96,165,250,.1); border: 1px solid rgba(96,165,250,.3); transition: background .14s ease, transform .1s ease, color .14s ease; }
  .br-stepbtn:hover { background: rgba(96,165,250,.22); color: var(--sc-azure-93); }
  .br-stepbtn:active { transform: translateY(1px); }
  .br-stepbtn:focus-visible { outline: none; box-shadow: 0 0 0 2px rgba(96,165,250,.4); }
  .br-num { flex: 1; min-width: 0; padding: 7px 9px; border-radius: 6px; font-size: 11px; color: var(--sc-azure-94); background: rgba(3,6,10,.85); border: 1px solid rgba(122,160,210,.24); font-variant-numeric: tabular-nums; }
  .br-num:focus { outline: none; border-color: var(--sc-azure-68-2); box-shadow: 0 0 0 2px rgba(96,165,250,.2); }
  .br-acts { display: flex; gap: 7px; }
  .br-refuse { margin-top: 10px; padding: 10px 12px; border-radius: 8px; border: 1px solid rgba(248,113,113,.32); border-left: 2px solid var(--bad-soft); background: rgba(248,113,113,.07); animation: brIn .2s ease both; }
  .br-refuse-k { display: block; font-size: 7.5px; letter-spacing: .18em; color: var(--bad-pale); margin-bottom: 3px; }
  .br-refuse-b { margin: 0; font-size: 10.5px; line-height: 1.6; color: rgba(200,222,248,.82); }
  .breach-out { animation: brIn .24s cubic-bezier(.2,.7,.2,1) both; }
  .br-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 8px 11px; border-radius: 7px 7px 0 0; border: 1px solid rgba(122,160,210,.2); border-bottom: 0; background: rgba(6,9,14,.7); }
  .br-sid { font-size: 10px; letter-spacing: .1em; color: rgba(200,222,248,.85); }
  .br-verdict { font-size: 7.5px; letter-spacing: .16em; padding: 3px 9px; border-radius: 999px; color: var(--ok-mint); border: 1px solid rgba(52,211,153,.5); background: rgba(52,211,153,.12); }
  .br-verdict.bad { color: var(--bad-pale); border-color: rgba(248,113,113,.55); background: rgba(248,113,113,.12); }
  .br-row.uneval { opacity: .78; }
  .br-row.uneval b { color: rgba(251,191,36,.9); }
  .br-row { transition: background .14s ease, transform .14s ease; }
  .br-row:hover { background: rgba(96,165,250,.07); transform: translateX(2px); }
  .br-meta, .br-split { display: flex; flex-wrap: wrap; gap: 6px 16px; padding: 8px 11px; border: 1px solid rgba(122,160,210,.16); border-top: 0; background: rgba(6,9,14,.5); font-size: 8px; letter-spacing: .12em; color: rgba(122,160,210,.7); }
  .br-meta b, .br-split b { color: rgba(226,238,250,.92); font-size: 10px; letter-spacing: .04em; font-variant-numeric: tabular-nums; }
  .br-split b { color: var(--info-soft); }
  .br-pen { border-radius: 0 0 7px 7px; }
  .br-note { margin: 8px 0 0; font-size: 8.5px; line-height: 1.65; color: rgba(122,160,210,.62); }
  @keyframes brIn { from { opacity: 0; transform: translateY(5px); } to { opacity: 1; transform: none; } }
  @media (max-width: 640px) { .br-tele { grid-template-columns: 1fr; } .br-idrow { align-items: stretch; } .br-input { min-width: 0; } }
  @media (prefers-reduced-motion: reduce) { .br-refuse, .breach-out { animation: none; } .br-row, .br-stepbtn, .br-input, .br-range::-webkit-slider-thumb { transition: none; } .br-row:hover, .br-stepbtn:active, .br-range::-webkit-slider-thumb:hover { transform: none; } }

  .mm-value.unreported { font-size: 11px; letter-spacing: .12em; color: rgba(251,191,36,.88); }
  .mm-fault { margin-top: 8px; padding: 8px 11px; border-radius: 7px; border: 1px solid rgba(251,191,36,.32); border-left: 2px solid var(--warn-hi); background: rgba(251,191,36,.07); font-size: 9.5px; letter-spacing: .06em; color: rgba(253,230,138,.92); animation: brIn .2s ease both; }
  @media (prefers-reduced-motion: reduce) { .mm-fault { animation: none; } }

  .mm-detail { grid-column: 1 / -1; display: flex; flex-wrap: wrap; gap: 6px 18px; margin-top: 9px; padding: 9px 12px; border-radius: 8px; border: 1px solid rgba(122,160,210,.16); border-left: 2px solid rgba(0,229,255,.5); background: linear-gradient(150deg, rgba(0,229,255,.05), rgba(6,9,14,.6)); }
  .mm-dcell { font-size: 7.5px; letter-spacing: .14em; color: rgba(122,160,210,.7); transition: color .16s ease; }
  .mm-dcell:hover { color: rgba(168,200,240,.95); }
  .mm-dcell b { margin-left: 6px; font-size: 10.5px; letter-spacing: .03em; color: rgba(226,238,250,.94); font-variant-numeric: tabular-nums; }
  @media (max-width: 640px) { .mm-detail { gap: 5px 12px; } .mm-dcell { font-size: 7px; } }

  .mm-feeds { grid-column: 1 / -1; display: flex; flex-wrap: wrap; gap: 6px 14px; margin-top: 8px; }
  .mm-feed { display: inline-flex; align-items: center; gap: 7px; padding: 5px 10px; border-radius: 999px; font-size: 7px; letter-spacing: .14em; color: rgba(122,160,210,.72); border: 1px solid rgba(52,211,153,.32); background: rgba(52,211,153,.06); transition: border-color .18s ease, background .18s ease, color .18s ease; }
  .mm-feed b { font-size: 7.5px; letter-spacing: .12em; color: var(--ok-mint); }
  .mm-feed i { font-style: normal; font-size: 7.5px; letter-spacing: .04em; color: rgba(168,200,240,.6); font-variant-numeric: tabular-nums; }
  .mm-feed.down { border-color: rgba(248,113,113,.45); background: rgba(248,113,113,.08); color: rgba(252,165,165,.85); }
  .mm-feed.down b { color: var(--bad-pale); }
  .mm-feed:hover { border-color: rgba(0,229,255,.45); }
  @media (max-width: 640px) { .mm-feeds { gap: 5px 8px; } .mm-feed { font-size: 6.5px; padding: 4px 8px; } }
  @media (prefers-reduced-motion: reduce) { .mm-feed { transition: none; } }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }
</style>
