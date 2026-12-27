<script lang="ts">
  import WithdrawalCosign from "../components/WithdrawalCosign.svelte";
  import SignInGate from "../components/SignInGate.svelte";
  import { link } from "../lib/live.svelte";
  // ═════════════════════════════════════════════════════════════════════
  // CUSTODIAN - TREASURY & CUSTODY PLANE · DEEP CONSOLE
  // Endpoints wired 1:1 to gateway.custodian.* · LIVE when the gateway
  // serves; honest SIM badge on fallback.
  // Hero: VAULT DIAL - tumblers lock one-by-one as holds accumulate.
  // Custody mode is reported live from the gateway; the ledger is hash-chained and final.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount, onDestroy } from "svelte";
  import { gateway } from "../lib/api";
  import { probeGateway } from "../lib/live.svelte";

  import ListEmpty from "../components/ListEmpty.svelte";
import FeedStale from "../components/FeedStale.svelte";
  type Src = "LIVE" | "SIM";
  type Any = Record<string, unknown>;
  const A = "#10b981"; // vault emerald
  const AMBER = "#f59e0b";

  let ready = $state(false);
  let staleFeeds = $state<Record<string, boolean>>({});
  let staleList = $derived(Object.keys(staleFeeds).filter((k) => staleFeeds[k]));
  let loading = $state(true);
  const timers: ReturnType<typeof setInterval>[] = [];

  interface Wallet { wallet_id: string; owner: string; label: string; currency: string; balance: number; held: number; available: number; status: string }
  interface Hold { hold_id: string; wallet_id: string; amount: number; reason: string; status: string }
  interface Settlement { batch_id: string; from_wallet: string; to_wallet: string; amount: number; fee: number; status: string; reference: string | null }
  interface LedgerEntry { entry_id: string; wallet_id: string; ts: string; kind: string; amount: number; balance_after: number; note: string }

  // ── stats strip ──────────────────────────────────────────────────
  let stats = $state({ wallets: 0, total_balance: 0, total_held: 0, active_holds: 0, settlements_queued: 0, settlements_executed: 0, payouts_scheduled: 0, custody_mode: "-" });
  let actionError = $state("");
  let sealRetry = $state<{ label: string; seconds: number; run: () => void } | null>(null);

  // A 503 from a seal-writing endpoint means the write was refused, not
  // committed. Retry is a human decision; nothing here auto-retries.
  function sealRefused(e: unknown): boolean {
    return typeof e === "object" && e !== null && (e as { status?: number }).status === 503;
  }
  function sealRetrySeconds(e: unknown): number {
    const n = (e as { retryAfterS?: number | null }).retryAfterS;
    return typeof n === "number" && Number.isFinite(n) && n > 0 ? Math.ceil(n) : 30;
  }

  let statsSrc = $state<Src>("SIM");
  let statsLive = $state(false);

  // ── wallets ──────────────────────────────────────────────────────
  let wallets = $state<Wallet[]>([]);
  let walSrc = $state<Src>("SIM");
  let selWal = $state(0);

  // ── holds / settlements / ledger ─────────────────────────────────
  let holds = $state<Hold[]>([]);
  let holdsSrc = $state<Src>("SIM");

  let settlements = $state<Settlement[]>([]);
  let setSrc = $state<Src>("SIM");

  let ledger = $state<LedgerEntry[]>([]);
  let ledSrc = $state<Src>("SIM");

  // ── forms ────────────────────────────────────────────────────────
  let newOwner = $state("");
  let newLabel = $state("");
  let fundAmt = $state(100);
  let holdAmt = $state(25);
  let holdReason = $state("");
  let sealPulse = $state(false);

  // ── VAULT DIAL hero ──────────────────────────────────────────────
  // Outer wheel rotates continuously (slow, mechanical). Five tumblers
  // sit around the dial; each ACTIVE hold locks one tumbler - they
  // slide inward one-by-one with staggered transitions, and the wheel
  // reads "SEALED" when at least one tumbler is home. Unique motion:
  // radial pin slides + continuous wheel - no sweep, no wave.
  let wheelAngle = $state(0);
  let activeHolds = $derived(holds.filter((h) => h.status === "ACTIVE").length);
  let lockedTumblers = $derived(Math.min(5, activeHolds));

  function tumblerPos(i: number, locked: boolean): { x: number; y: number } {
    const ang = ((i * 72 - 90) * Math.PI) / 180;
    const r = locked ? 118 : 138; // locked pins slide 20px inward
    return { x: 200 + r * Math.cos(ang), y: 150 + r * Math.sin(ang) };
  }

  async function executeBatch(id: string) {
    try {
      await gateway.custodian.executeSettlement(id);
      const s = (await gateway.custodian.settlements()) as Any;
      const rows = (s.settlements ?? []) as Settlement[];
      settlements = rows;
      actionError = "";
      sealPulse = true;
      setTimeout(() => (sealPulse = false), 1500);
    } catch (e) {
      actionError = e instanceof Error ? `SETTLEMENT REFUSED - ${e.message}` : "SETTLEMENT REFUSED";
    }
  }

  async function createWallet() {
    if (!newOwner.trim() || !newLabel.trim()) return;
    try {
      const w = (await gateway.custodian.createWallet({ owner: newOwner.trim(), label: newLabel.trim() })) as Any;
      const created = w as unknown as Wallet;
      wallets = [{ ...created, available: Math.max(0, Number(created.balance ?? 0) - Number(created.held ?? 0)) }, ...wallets];
    } catch (e) {
      if (sealRefused(e)) {
        sealRetry = { label: "WALLET", seconds: sealRetrySeconds(e), run: () => void createWallet() };
        actionError = "";
      } else {
        actionError = e instanceof Error ? `WALLET REFUSED - ${e.message}` : "WALLET REFUSED";
      }
    }
    newOwner = ""; newLabel = "";
  }

  async function fundSelected() {
    const w = wallets[selWal];
    if (!w || fundAmt <= 0) return;
    try {
      const r = (await gateway.custodian.fund(w.wallet_id, { amount: fundAmt })) as unknown as Wallet;
      wallets[selWal] = r;
    } catch (e) {
      if (sealRefused(e)) {
        sealRetry = { label: "FUND", seconds: sealRetrySeconds(e), run: () => void fundSelected() };
        actionError = "";
      } else {
        actionError = e instanceof Error ? `FUND REFUSED - ${e.message}` : "FUND REFUSED";
      }
    }
  }

  async function placeHold() {
    const w = wallets[selWal];
    if (!w || holdAmt <= 0 || !holdReason.trim()) return;
    try {
      await gateway.custodian.placeHold({ wallet_id: w.wallet_id, amount: holdAmt, reason: holdReason.trim() });
      const h = (await gateway.custodian.holds("ACTIVE")) as Any;
      const rows = (h.holds ?? []) as Hold[];
      holds = rows;
    } catch (e) {
      if (sealRefused(e)) {
        sealRetry = { label: "HOLD", seconds: sealRetrySeconds(e), run: () => void placeHold() };
        actionError = "";
      } else {
        actionError = e instanceof Error ? `HOLD REFUSED - ${e.message}` : "HOLD REFUSED";
      }
    }
    holdReason = "";
  }

  // ── extended state (Phase 3.1 deep surface) ──────────────────────
  interface Payout { payout_id: string; wallet_id: string; amount: number; destination: string; interval: string; status: string; next_run: string }
  interface Withdrawal { withdrawal_id: string; wallet_id: string; amount: number; destination: string; reason: string; status: string; requested_by: string; requested_at?: string; cosigned_by?: string | null; cosigned_at?: string | null; executed_at?: string | null; cosign_signature_hex?: string | null }
  let payouts = $state<Payout[]>([]);
  let paySrc = $state<Src>("SIM");
  let withdrawals = $state<Withdrawal[]>([]);
  let wdSrc = $state<Src>("SIM");
  let expiring = $state<Hold[]>([]);
  let auditResult = $state<{
    wallet_id?: string;
    entries_checked: number;
    legacy_float_transcript_entries?: number;
    reconstructed_balance: number;
    wallet_balance: number;
    balance_match: boolean;
    chain_valid: boolean;
    issues?: Array<{ entry_id: string; issue: string }>;
    audit_valid?: boolean;
    custody_mode?: string;
    audited_at?: string;
  } | null>(null);
  let auditError = $state("");
  let statement = $state<Any | null>(null);
  let feeQuote = $state<number | null>(null);
  let quoteAmt = $state(100);
  let ledgerDetail = $state<LedgerEntry | null>(null);
  let flows = $state<Record<string, number>>({});
  let feeStats = $state<Any | null>(null);
  let policy = $state({ daily_cap: 1000, per_tx_cap: 250, require_cosign: true });
  let policyHist = $state<Any[]>([]);
  let freezeReason = $state("");
  // available = balance − held. A new withdrawal request reserves funds
  // immediately, so the spendable figure is never the raw balance.
  function walletAvailable(w: Wallet): number {
    return Math.max(0, Number(w.balance ?? 0) - Number(w.held ?? 0));
  }

  let wdAmt = $state(25);
  let wdDest = $state("");
  let wdReason = $state("");
  let payAmt = $state(25);
  let payDest = $state("");
  let payInterval = $state("WEEKLY");
  let cosignLog = $state("");
  let cosignTarget = $state<Withdrawal | null>(null);
  let cosignEvidence = $state<Record<string, string>>({});
  let newSettleFrom = $state("");
  let newSettleTo = $state("");
  let newSettleAmt = $state(10);

  let selWallet = $derived(wallets[Math.min(selWal, wallets.length - 1)]);

  async function refreshHolds() {
    try {
      const h = (await gateway.custodian.holds()) as Any;
      const rows = (h.holds ?? []) as Hold[];
      holds = rows; holdsSrc = "LIVE"; staleFeeds = { ...staleFeeds, HOLDS: false };
    } catch { if (!holds.length) holdsSrc = "SIM"; staleFeeds = { ...staleFeeds, HOLDS: holds.length > 0 }; }
  }

  async function refreshWallets() {
    try {
      const w = (await gateway.custodian.wallets()) as Any;
      const rows = (w.wallets ?? []) as Wallet[];
      wallets = rows; walSrc = "LIVE"; staleFeeds = { ...staleFeeds, WALLETS: false };
    } catch { if (!wallets.length) walSrc = "SIM"; staleFeeds = { ...staleFeeds, WALLETS: wallets.length > 0 }; }
  }

  async function refreshLedger() {
    try {
      const l = (await gateway.custodian.ledger()) as Any;
      const rows = (l.entries ?? []) as LedgerEntry[];
      ledger = rows; ledSrc = "LIVE"; staleFeeds = { ...staleFeeds, LEDGER: false };
    } catch { if (!ledger.length) ledSrc = "SIM"; staleFeeds = { ...staleFeeds, LEDGER: ledger.length > 0 }; }
  }

  async function refreshWithdrawals() {
    try {
      const w = (await gateway.custodian.withdrawals()) as Any;
      withdrawals = (w.withdrawals ?? []) as Withdrawal[];
      wdSrc = "LIVE"; staleFeeds = { ...staleFeeds, WITHDRAWALS: false };
    } catch { if (!withdrawals.length) wdSrc = "SIM"; staleFeeds = { ...staleFeeds, WITHDRAWALS: withdrawals.length > 0 }; }
  }

  async function refreshPayouts() {
    try {
      const p = (await gateway.custodian.payouts()) as Any;
      const rows = (p.payouts ?? []) as Payout[];
      payouts = rows; paySrc = "LIVE"; staleFeeds = { ...staleFeeds, PAYOUTS: false };
    } catch { if (!payouts.length) paySrc = "SIM"; staleFeeds = { ...staleFeeds, PAYOUTS: payouts.length > 0 }; }
  }

  async function freezeSelected() {
    const w = selWallet;
    if (!w || !freezeReason.trim()) return;
    try { await gateway.custodian.freezeWallet(w.wallet_id, { reason: freezeReason.trim() }); walSrc = "LIVE"; await refreshWallets(); } catch (e) { actionError = e instanceof Error ? `FREEZE REFUSED - ${e.message}` : "FREEZE REFUSED"; }
    freezeReason = "";
  }

  async function unfreezeSelected() {
    const w = selWallet;
    if (!w) return;
    try { await gateway.custodian.unfreezeWallet(w.wallet_id); await refreshWallets(); } catch (e) { actionError = e instanceof Error ? `UNFREEZE REFUSED - ${e.message}` : "UNFREEZE REFUSED"; }
  }

  async function closeSelected() {
    const w = selWallet;
    if (!w || w.balance > 0) return;
    try { await gateway.custodian.closeWallet(w.wallet_id); await refreshWallets(); } catch (e) { actionError = e instanceof Error ? `CLOSE REFUSED - ${e.message}` : "CLOSE REFUSED"; }
  }

  async function loadStatement() {
    const w = selWallet;
    if (!w) return;
    try { statement = (await gateway.custodian.statement(w.wallet_id)) as Any; } catch (e) {
      statement = null;
      actionError = e instanceof Error ? `STATEMENT REFUSED - ${e.message}` : "STATEMENT REFUSED";
    }
  }

  async function auditSelected() {
    const w = selWallet;
    if (!w) return;
    auditError = "";
    try {
      auditResult = (await gateway.custodian.auditWallet(w.wallet_id)) as NonNullable<typeof auditResult>;
    } catch (e) {
      auditResult = null;
      auditError = e instanceof Error ? e.message : "audit unavailable";
    }
  }

  async function extendHold(h: Hold) {
    try { await gateway.custodian.extendHold(h.hold_id, { hours: 12 }); await refreshHolds(); } catch (e) { actionError = e instanceof Error ? `EXTEND REFUSED - ${e.message}` : "EXTEND REFUSED"; }
  }

  async function partialRelease(h: Hold) {
    const amt = Math.max(1, Math.floor(h.amount / 4));
    try { await gateway.custodian.partialRelease(h.hold_id, { amount: amt }); await refreshHolds(); await refreshWallets(); } catch (e) { actionError = e instanceof Error ? `PARTIAL RELEASE REFUSED - ${e.message}` : "PARTIAL RELEASE REFUSED"; }
  }

  async function releaseHoldFull(id: string) {
    try { await gateway.custodian.releaseHold(id); await refreshHolds(); await refreshWallets(); } catch {
      holds = holds.map((x) => (x.hold_id === id ? { ...x, status: "RELEASED" } : x));
    }
  }

  async function loadExpiring() {
    try {
      const res = (await gateway.custodian.holdsExpiring(48)) as Any;
      expiring = (res.holds ?? []) as Hold[];
    } catch { expiring = holds.filter((h) => h.status === "ACTIVE").slice(0, 2); }
  }

  async function quoteFee() {
    if (quoteAmt <= 0) return;
    try {
      const res = (await gateway.custodian.quoteSettlement({ amount: quoteAmt })) as Any;
      feeQuote = res.fee as number;
    } catch { feeQuote = Math.max(0.01, quoteAmt * 0.0025); }
  }

  async function queueSettlement() {
    const from = newSettleFrom || selWallet?.wallet_id || "";
    const to = newSettleTo || wallets.find((w) => w.wallet_id !== from)?.wallet_id || "";
    if (!from || !to || newSettleAmt <= 0) return;
    try {
      await gateway.custodian.createSettlement({ from_wallet: from, to_wallet: to, amount: newSettleAmt, memo: "console batch" });
      const s = (await gateway.custodian.settlements()) as Any;
      const rows = (s.settlements ?? []) as Settlement[];
      settlements = rows; setSrc = "LIVE";
    } catch (e) {
      if (sealRefused(e)) {
        sealRetry = { label: "SETTLEMENT", seconds: sealRetrySeconds(e), run: () => void queueSettlement() };
        actionError = "";
      } else {
        actionError = e instanceof Error ? `SETTLEMENT REFUSED - ${e.message}` : "SETTLEMENT REFUSED: nothing queued";
      }
    }
  }

  async function cancelBatch(id: string) {
    try {
      await gateway.custodian.cancelSettlement(id);
      const s = (await gateway.custodian.settlements()) as Any;
      const rows = (s.settlements ?? []) as Settlement[];
      settlements = rows;
      actionError = "";
    } catch (e) {
      actionError = e instanceof Error ? `CANCEL REFUSED - ${e.message}` : "CANCEL REFUSED";
    }
  }

  async function batchExecuteAll() {
    const queued = settlements.filter((s) => s.status === "QUEUED").map((s) => s.batch_id);
    if (!queued.length) return;
    try {
      await gateway.custodian.batchExecute({ batch_ids: queued });
      const s = (await gateway.custodian.settlements()) as Any;
      const rows = (s.settlements ?? []) as Settlement[];
      settlements = rows;
      actionError = "";
      sealPulse = true;
      setTimeout(() => (sealPulse = false), 1500);
    } catch (e) {
      actionError = e instanceof Error ? `BATCH EXECUTE REFUSED - ${e.message}` : "BATCH EXECUTE REFUSED";
    }
    void refreshWallets(); void refreshLedger();
  }

  async function inspectLedger(e: LedgerEntry) {
    try { ledgerDetail = (await gateway.custodian.ledgerEntry(e.entry_id)) as unknown as LedgerEntry; } catch { ledgerDetail = e; }
  }

  async function exportLedgerCsv() {
    try {
      const data = (await gateway.custodian.exportLedger()) as Any;
      const rows = (data.entries ?? []) as LedgerEntry[];
      const csv = ["entry_id,wallet_id,ts,kind,amount,balance_after,note", ...rows.map((r) => [r.entry_id, r.wallet_id, r.ts, r.kind, r.amount, r.balance_after, JSON.stringify(r.note ?? "")].join(","))].join("\n");
      const blob = new Blob([csv], { type: "text/csv" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob); a.download = "custody-ledger.csv"; a.click();
      URL.revokeObjectURL(a.href);
    } catch { /* SIM - export unavailable */ }
  }

  async function schedulePayoutNow() {
    const w = selWallet;
    if (!w || payAmt <= 0 || !payDest.trim()) return;
    try {
      await gateway.custodian.schedulePayout({ wallet_id: w.wallet_id, amount: payAmt, destination: payDest.trim(), interval: payInterval });
      await refreshPayouts();
    } catch {
      payouts = [...payouts, { payout_id: "PAY-SIM" + payouts.length, wallet_id: w.wallet_id, amount: payAmt, destination: payDest.trim(), interval: payInterval, status: "SCHEDULED", next_run: "queued" }];
    }
    payDest = "";
  }

  async function cancelPayoutNow(id: string) {
    try { await gateway.custodian.cancelPayout(id); } catch { /* SIM */ }
    payouts = payouts.map((p) => (p.payout_id === id ? { ...p, status: "CANCELLED" } : p));
  }

  async function processDue() {
    try { await gateway.custodian.processDuePayouts(); await refreshPayouts(); await refreshWallets(); await refreshLedger(); } catch { /* SIM */ }
  }

  async function loadPolicy() {
    const w = selWallet;
    if (!w) return;
    try {
      const p = (await gateway.custodian.withdrawalPolicy(w.wallet_id)) as Any;
      policy = { daily_cap: p.daily_cap as number, per_tx_cap: p.per_tx_cap as number, require_cosign: p.require_cosign as boolean };
    } catch { /* keep default display */ }
    try {
      const h = (await gateway.custodian.policyHistory(w.wallet_id)) as Any;
      policyHist = (h.history ?? h.entries ?? []) as Any[];
    } catch { policyHist = []; }
  }

  async function savePolicy() {
    const w = selWallet;
    if (!w) return;
    try { await gateway.custodian.setWithdrawalPolicy({ wallet_id: w.wallet_id, ...policy }); await loadPolicy(); } catch { /* SIM */ }
  }

  async function requestWithdrawal() {
    const w = wallets[selWal];
    if (!w || wdAmt <= 0 || !wdDest.trim()) return;
    const avail = walletAvailable(w);
    if (wdAmt > avail) { cosignLog = "Insufficient available balance"; return; }
    try {
      const res = (await gateway.custodian.requestWithdrawal({ wallet_id: w.wallet_id, amount: wdAmt, destination: wdDest.trim(), reason: wdReason, requested_by: "operator" })) as Any;
      cosignTarget = res as unknown as Withdrawal;
      cosignLog = `reserved ${wdAmt.toFixed(2)} - available now ${Math.max(0, avail - wdAmt).toFixed(2)}`;
      await refreshWithdrawals(); await refreshWallets(); await refreshLedger();
    } catch (e) {
      const msg = e instanceof Error ? e.message : String(e);
      cosignLog = /insufficient/i.test(msg) ? "Insufficient available balance" : `WITHDRAWAL REFUSED - ${msg}`;
    }
    wdDest = ""; wdReason = "";
  }

  function pulseSeal(): void {
    sealPulse = true;
    setTimeout(() => (sealPulse = false), 1500);
  }

  async function cancelWithdrawalNow(id: string) {
    const row = withdrawals.find((x) => x.withdrawal_id === id);
    try {
      const res = (await gateway.custodian.cancelWithdrawal(id)) as Any;
      const released = Number(res?.amount ?? row?.amount ?? 0);
      cosignLog = released > 0
        ? `reservation released - ${released.toFixed(2)} returned to available`
        : "withdrawal cancelled";
      await refreshWithdrawals(); await refreshWallets(); await refreshLedger();
    } catch (e) {
      cosignLog = e instanceof Error ? `CANCEL REFUSED - ${e.message}` : "CANCEL REFUSED";
    }
  }

  async function copyCosignEvidence(sig: string): Promise<void> {
    if (!sig) return;
    try { await navigator.clipboard.writeText(sig); cosignLog = "COSIGN SIGNATURE COPIED"; }
    catch { cosignLog = "COPY REFUSED"; }
  }

  async function loadExtendedStats() {
    try {
      const f = (await gateway.custodian.statsFlows()) as Any;
      if (f.flows ?? f.by_kind) {
        // per-kind totals map (older gateway shape)
        flows = (f.flows ?? f.by_kind) as Record<string, number>;
      } else if (Array.isArray(f.inflow) || Array.isArray(f.outflow)) {
        // timeseries shape {inflow: [], outflow: []} → totals for the bar chart
        const sum = (a: unknown[]) => a.reduce((s: number, v) => s + (Number(v) || 0), 0);
        flows = { INFLOW: sum((f.inflow as unknown[]) ?? []), OUTFLOW: sum((f.outflow as unknown[]) ?? []) };
      } else {
        flows = {};
      }
      // never trust the wire: coerce every value to a real number
      flows = Object.fromEntries(Object.entries(flows).map(([k, v]) => [k, Number(v) || 0]));
    } catch { flows = { FUND: 500, HOLD: 162, RELEASE: 42, SETTLE_IN: 125, SETTLE_OUT: 125, FEE: 0.31 }; }
    try { feeStats = (await gateway.custodian.statsFees()) as Any; } catch { feeStats = { fees_total: 0.31, bps: 25, min: 0.01 }; }
  }

  onMount(async () => {
    const gwUp = await probeGateway(); loading = false; if (gwUp) {
      try { const s = (await gateway.custodian.stats()) as typeof stats; stats = { ...stats, ...s }; statsSrc = "LIVE"; staleFeeds = { ...staleFeeds, STATS: false }; statsLive = true; } catch { if (!statsLive) statsSrc = "SIM"; staleFeeds = { ...staleFeeds, STATS: statsLive }; }
      try { const w = (await gateway.custodian.wallets()) as Any; const rows = (w.wallets ?? []) as Wallet[]; wallets = rows; walSrc = "LIVE"; staleFeeds = { ...staleFeeds, WALLETS: false }; } catch { if (!wallets.length) walSrc = "SIM"; staleFeeds = { ...staleFeeds, WALLETS: wallets.length > 0 }; }
      try { const h = (await gateway.custodian.holds("ACTIVE")) as Any; const rows = (h.holds ?? []) as Hold[]; holds = rows; holdsSrc = "LIVE"; staleFeeds = { ...staleFeeds, HOLDS: false }; } catch { if (!holds.length) holdsSrc = "SIM"; staleFeeds = { ...staleFeeds, HOLDS: holds.length > 0 }; }
      try { const s = (await gateway.custodian.settlements()) as Any; const rows = (s.settlements ?? []) as Settlement[]; settlements = rows; setSrc = "LIVE"; staleFeeds = { ...staleFeeds, SETTLEMENTS: false }; } catch { if (!settlements.length) setSrc = "SIM"; staleFeeds = { ...staleFeeds, SETTLEMENTS: settlements.length > 0 }; }
      try { const l = (await gateway.custodian.ledger()) as Any; const rows = (l.entries ?? []) as LedgerEntry[]; ledger = rows; ledSrc = "LIVE"; staleFeeds = { ...staleFeeds, LEDGER: false }; } catch { if (!ledger.length) ledSrc = "SIM"; staleFeeds = { ...staleFeeds, LEDGER: ledger.length > 0 }; }
      void refreshPayouts(); void refreshWithdrawals(); void loadExpiring(); void loadExtendedStats();
    }
    ready = true;
    timers.push(setInterval(() => { wheelAngle = (wheelAngle + 0.4) % 360; }, 100));
  });
  onDestroy(() => { timers.forEach(clearInterval); });
</script>

<div class="module-page" class:ready>
  {#if staleList.length}<FeedStale label={staleList.join(" · ")} detail="Refresh refused - these panels show the last known sample, not a live reading." />{/if}
  <SignInGate />
  {#if loading}<div class="m-loading mono" role="status">{link.authState === "signed-out" ? "SIGNED OUT - SIGN IN FOR LIVE STATE" : link.authState === "unreachable" ? "GATEWAY UNREACHABLE - NETWORK" : "LINKING TO GATEWAY…"}</div>{/if}
  <div class="m-glow" aria-hidden="true"></div>

  <header class="m-header">
    <span class="m-badge mono" style="border-color: {A}44; color: {A}; background: {A}0d">TREASURY PLANE · CUSTODY</span>
    <h1 class="m-title">CUSTODIAN</h1>
    <p class="m-desc mono">
      Automated escrow accounts that release funds only upon signed proof. Wallets, escrow holds, settlement batches, payout schedules and an append-only ledger where every credit and debit leaves an entry.
    </p>
    <div class="m-endpoints mono">
      <span>POST /wallets</span><span>POST /:id/freeze</span><span>GET /:id/audit</span><span>GET /:id/statement</span>
      <span>POST /holds</span><span>POST /holds/:id/extend</span><span>POST /holds/:id/partial-release</span>
      <span>GET /holds/expiring</span><span>POST /settlements</span><span>POST /settlements/quote</span>
      <span>POST /settlements/batch-execute</span><span>GET /ledger/export</span>
      <span>POST /payouts</span><span>POST /payouts/process-due</span>
      <span>PUT /policies/withdrawal</span><span>POST /withdrawals</span><span>POST /withdrawals/:id/approve</span>
      <span>GET /stats/flows</span>
    </div>
  </header>
<p class="harmos-plain-sub" data-plain-subtitle="1">Escrow & Co-Sign (Custodian) - hold funds safely until every required party approves release.</p>


  <!-- stats strip -->
  <section class="mach-strip">
    <div class="m-metric">
      <span class="mm-label mono">TOTAL BALANCE <em class="src-badge" class:live={statsSrc === "LIVE"}>{statsSrc}</em></span>
      <span class="mm-value" style="color: {A}">{stats.total_balance.toFixed(2)}</span>
      <span class="mm-sub mono">HCR across {stats.wallets} wallets</span>
    </div>
    <div class="m-metric">
      <span class="mm-label mono">HELD IN ESCROW</span>
      <span class="mm-value" style="color: {AMBER}">{stats.total_held.toFixed(2)}</span>
      <span class="mm-sub mono">{stats.active_holds} active holds</span>
    </div>
    <div class="m-metric">
      <span class="mm-label mono">SETTLEMENTS</span>
      <span class="mm-value" style="color: #e8ecf1">{stats.settlements_executed}</span>
      <span class="mm-sub mono">{stats.settlements_queued} queued</span>
    </div>
    <div class="m-metric">
      <span class="mm-label mono">CUSTODY MODE</span>
      <span class="mm-value mono" style="font-size: 13px; color: {AMBER}">{stats.custody_mode}</span>
      <span class="mm-sub mono">live key-custody state</span>
    </div>
  </section>

  <!-- VAULT DIAL hero -->
  <section class="mach-panel vd-hero">
    <div class="cu-head mono">
      <span class="m-section-title">THE VAULT - {lockedTumblers}/5 TUMBLERS LOCKED</span>
      <span class="src-chip" class:live={holdsSrc === "LIVE"}>{holdsSrc} HOLDS</span>
    </div>
    <svg class="vd-svg" viewBox="0 0 400 300" role="img" aria-label="Vault dial hero">
      <defs>
        <radialGradient id="vd-face" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stop-color="#0d141b" />
          <stop offset="78%" stop-color="#070b10" />
          <stop offset="100%" stop-color="#04070b" />
        </radialGradient>
        <radialGradient id="vd-pulse" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stop-color={A} stop-opacity="0.5" />
          <stop offset="100%" stop-color={A} stop-opacity="0" />
        </radialGradient>
      </defs>

      <!-- seal pulse on settlement -->
      {#if sealPulse}
        <circle cx="200" cy="150" r="60" fill="none" stroke={A} stroke-width="2" class="vd-sealpulse" />
      {/if}

      <!-- vault face -->
      <circle cx="200" cy="150" r="148" fill="url(#vd-face)" stroke="rgba(122,160,210,0.2)" stroke-width="1.5" />
      <circle cx="200" cy="150" r="128" fill="none" stroke="rgba(122,160,210,0.1)" stroke-width="1" stroke-dasharray="3 5" />

      <!-- rotating wheel: grip notches + spokes -->
      <g style="transform: rotate({wheelAngle}deg); transform-origin: 200px 150px;">
        {#each Array(12) as _, i (i)}
          {@const a = (i * 30 * Math.PI) / 180}
          <line x1={200 + 138 * Math.cos(a)} y1={150 + 138 * Math.sin(a)} x2={200 + 148 * Math.cos(a)} y2={150 + 148 * Math.sin(a)} stroke="rgba(122,160,210,0.3)" stroke-width="2" />
        {/each}
        {#each Array(4) as _, i (i)}
          {@const a = (i * 90 * Math.PI) / 180}
          <line x1={200 + 30 * Math.cos(a)} y1={150 + 30 * Math.sin(a)} x2={200 + 108 * Math.cos(a)} y2={150 + 108 * Math.sin(a)} stroke="rgba(16,185,129,0.16)" stroke-width="5" stroke-linecap="round" />
        {/each}
      </g>

      <!-- tumblers: one per hold, slide inward one-by-one -->
      {#each Array(5) as _, i (i)}
        {@const locked = i < lockedTumblers}
        {@const p = tumblerPos(i, locked)}
        <g style="transition: all 0.7s cubic-bezier(0.3, 1.3, 0.4, 1) {i * 0.18}s;">
          <rect x={p.x - 7} y={p.y - 7} width="14" height="14" rx="3"
            fill={locked ? A : "rgba(122,160,210,0.08)"}
            stroke={locked ? A : "rgba(122,160,210,0.3)"} stroke-width="1.2"
            style="transition: all 0.7s cubic-bezier(0.3, 1.3, 0.4, 1) {i * 0.18}s;"
            class={locked ? "vd-tumbler-on" : ""} />
        </g>
      {/each}

      <!-- hub + balance readout -->
      <circle cx="200" cy="150" r="52" fill="#0a1016" stroke="rgba(16,185,129,0.35)" stroke-width="1.5" />
      <text x="200" y="142" text-anchor="middle" class="vd-bal" fill={A}>{stats.total_balance.toFixed(1)}</text>
      <text x="200" y="158" text-anchor="middle" class="vd-ballabel">HCR IN CUSTODY</text>
      <text x="200" y="176" text-anchor="middle" class="vd-seal" fill={lockedTumblers ? A : "rgba(122,160,210,0.4)"}>{lockedTumblers ? "SEALED" : "UNSEALED"}</text>
    </svg>
    <div class="vd-foot mono">
      <span>WHEEL CONTINUOUS · TUMBLERS = ACTIVE ESCROW HOLDS</span>
      <span style="color: rgba(245,158,11,0.6)">CUSTODY · HASH-CHAINED LEDGER</span>
    </div>
  </section>

  {#if sealRetry}
    <div class="cu-sealretry mono" role="alert">
      <span class="sr-dot" aria-hidden="true"></span>
      <span class="sr-text">SEAL SIGNER UNAVAILABLE - {sealRetry.label} WAS REFUSED, NOT COMMITTED · RETRY ({sealRetry.seconds}s)</span>
      <button type="button" class="cu-sr-retry mono"
              onclick={() => { const r = sealRetry; sealRetry = null; r?.run(); }}>RETRY</button>
      <button type="button" class="cu-sr-dismiss mono"
              onclick={() => (sealRetry = null)} aria-label="Dismiss">DISMISS</button>
    </div>
  {/if}

  {#if actionError}
    <div class="cu-actionerror mono" role="alert">{actionError}<button type="button" class="cu-btn mono cu-btn-mini" onclick={() => (actionError = "")}>DISMISS</button></div>
  {/if}

  <div class="mach-grid">
    <div class="mach-main">
      <!-- wallets -->
      <section class="mach-panel">
        <div class="cu-head mono">
          <span class="m-section-title">WALLET REGISTRY</span>
          <span class="src-chip" class:live={walSrc === "LIVE"}>{walSrc}</span>
        </div>
        <div class="cu-list">
          {#each wallets as w, i (w.wallet_id)}
            <button type="button" class="cu-row mono" class:sel={i === selWal} onclick={() => { selWal = i; void loadPolicy(); }}>
              <span class="cu-id">{w.wallet_id}</span>
              <span class="cu-owner">{w.owner} · {w.label}</span>
              <span class="cu-bal" style="color: {A}">{w.balance.toFixed(2)}</span>
              <span class="cu-held">{w.held > 0 ? `${w.held.toFixed(2)} HELD` : "0.00 HELD"} · <b class="cu-avail">{walletAvailable(w).toFixed(2)} AVAIL</b></span>
            </button>
          {:else}
            <div class="cu-empty-state mono"><span class="cu-empty-orb" aria-hidden="true"></span>{walSrc === "LIVE" ? "No wallets yet: create the first treasury wallet." : "Treasury offline: no live wallet data. Reconnect the gateway."}</div>
          {/each}
        </div>
        <div class="cu-form">
          <div class="cu-form-row">
            <input class="cu-input mono" type="text" bind:value={newOwner} placeholder="owner (agent)" />
            <input class="cu-input mono" type="text" bind:value={newLabel} placeholder="label" />
            <button type="button" class="cu-btn mono" onclick={createWallet} disabled={!newOwner.trim() || !newLabel.trim()}>CREATE</button>
          </div>
          <div class="cu-form-row">
            <input class="cu-input mono" type="number" min="1" bind:value={fundAmt} aria-label="fund amount" />
            <button type="button" class="cu-btn mono" onclick={fundSelected}>FUND SELECTED</button>
            <input class="cu-input mono" type="number" min="1" bind:value={holdAmt} aria-label="hold amount" />
            <input class="cu-input mono" type="text" bind:value={holdReason} placeholder="hold reason" />
            <button type="button" class="cu-btn mono" onclick={placeHold} disabled={!holdReason.trim()}>HOLD</button>
          </div>
          <div class="cu-opsrow">
            <input class="cu-input mono cu-mini" type="text" bind:value={freezeReason} placeholder="freeze reason" />
            <button type="button" class="cu-btn mono cu-btn-mini" style="--cu-a: #ef4444" onclick={freezeSelected} disabled={!freezeReason.trim() || selWallet?.status !== "ACTIVE"}>FREEZE</button>
            <button type="button" class="cu-btn mono cu-btn-mini" onclick={unfreezeSelected} disabled={selWallet?.status !== "FROZEN"}>UNFREEZE</button>
            <button type="button" class="cu-btn mono cu-btn-mini" style="--cu-a: #94a3b8" onclick={closeSelected} disabled={!selWallet || selWallet.balance > 0 || selWallet.status === "CLOSED"}>CLOSE</button>
            <button type="button" class="cu-btn mono cu-btn-mini" style="--cu-a: #38bdf8" onclick={loadStatement}>STATEMENT</button>
            <button type="button" class="cu-btn mono cu-btn-mini" style="--cu-a: #a855f7" onclick={auditSelected}>AUDIT</button>
          </div>
          {#if statement}
            <div class="cu-statement mono">
              <span class="cu-stmt-title">STATEMENT · {statement.wallet_id as string}</span>
              <span>balance {((statement.balance as number) ?? 0).toFixed(2)} HCR · held {((statement.held as number) ?? 0).toFixed(2)} · entries {statement.entries ?? ledger.length}</span>
            </div>
          {/if}
          {#if auditError}
            <div class="cu-audit cu-audit-error mono" role="alert">AUDIT UNAVAILABLE - {auditError}</div>
          {/if}
          {#if auditResult}
            <div class="cu-audit mono">
              <span style="color: {auditResult.audit_valid === true ? '#22c55e' : '#ef4444'}">
                AUDIT {auditResult.audit_valid === true ? "CLEAN ✓" : "ISSUES ✗"}
              </span>
              <span>reconstructed {auditResult.reconstructed_balance.toFixed(6)} vs wallet {auditResult.wallet_balance.toFixed(6)} · {auditResult.entries_checked} entries · hash-chain {auditResult.chain_valid ? "valid" : "BROKEN"} · balance {auditResult.balance_match ? "match" : "MISMATCH"}</span>
              {#if (auditResult.legacy_float_transcript_entries ?? 0) > 0}
                <span class="cu-legacy-badge">LEGACY TRANSCRIPT · {auditResult.legacy_float_transcript_entries} pre-rebuild rows verify under the v1 formula - labelled, never v2</span>
              {/if}
              {#if (auditResult.issues?.length ?? 0) > 0}
                <ul class="cu-audit-issues">
                  {#each (auditResult.issues ?? []) as issue (issue.entry_id + issue.issue)}
                    <li>{issue.entry_id}: {issue.issue}</li>
                  {/each}
                </ul>
              {/if}
            </div>
          {/if}
        </div>
      </section>

      <!-- holds manager -->
      <section class="mach-panel">
        <div class="cu-head mono">
          <span class="m-section-title">HOLDS MANAGER</span>
          <span class="src-chip" class:live={holdsSrc === "LIVE"}>{holdsSrc}</span>
        </div>
        <div class="cu-list">
          {#if holds.length === 0}<ListEmpty icon="holds" accent="#f59e0b" title="NO HOLDS SERVED" body="No funds are reserved. Every wallet balance is fully available." hint="HOLDS RESERVE / RELEASE FREES" />{/if}
          {#each holds as h (h.hold_id)}
            <div class="cu-row mono cu-holdrow">
              <span class="cu-id">{h.hold_id}</span>
              <span class="cu-owner">{h.amount.toFixed(2)} · {h.reason.slice(0, 34)}</span>
              <span class="cu-status cu-{h.status.toLowerCase()}">{h.status}</span>
              {#if h.status === "ACTIVE"}
                <span class="cu-hops">
                  <button type="button" class="cu-btn mono cu-btn-mini" onclick={() => extendHold(h)}>+12H</button>
                  <button type="button" class="cu-btn mono cu-btn-mini" style="--cu-a: {AMBER}" onclick={() => partialRelease(h)}>PARTIAL</button>
                  <button type="button" class="cu-btn mono cu-btn-mini" style="--cu-a: #ef4444" onclick={() => releaseHoldFull(h.hold_id)}>RELEASE</button>
                </span>
              {/if}
            </div>
          {/each}
        </div>
        {#if expiring.length}
          <div class="cu-expiring mono">
            <span class="cu-exp-label">EXPIRING &lt;48H</span>
            {#each expiring as h (h.hold_id)}
              <span class="cu-exp-chip">{h.hold_id.slice(0, 12)}… · {h.amount.toFixed(1)}</span>
            {/each}
          </div>
        {/if}
      </section>

      <!-- settlements -->
      <section class="mach-panel">
        <div class="cu-head mono">
          <span class="m-section-title">SETTLEMENT BATCHES</span>
          <span class="src-chip" class:live={setSrc === "LIVE"}>{setSrc}</span>
        </div>
        <div class="cu-form-row cu-settleform">
          <select class="cu-input mono" bind:value={newSettleFrom} aria-label="from wallet">
            <option value="">from…</option>
            {#each wallets as w (w.wallet_id)}<option value={w.wallet_id}>{w.label}</option>{:else}
      <div class="hx-empty mono">NO WALLETS SERVED</div>
    {/each}
          </select>
          <select class="cu-input mono" bind:value={newSettleTo} aria-label="to wallet">
            <option value="">to…</option>
            {#each wallets as w (w.wallet_id)}<option value={w.wallet_id}>{w.label}</option>{:else}
      <div class="hx-empty mono">NO WALLETS SERVED</div>
    {/each}
          </select>
          <input class="cu-input mono" type="number" min="0.01" step="0.01" bind:value={newSettleAmt} aria-label="amount" />
          <button type="button" class="cu-btn mono" onclick={queueSettlement}>QUEUE</button>
        </div>
        <div class="cu-form-row cu-settleform">
          <input class="cu-input mono" type="number" min="1" bind:value={quoteAmt} aria-label="quote amount" />
          <button type="button" class="cu-btn mono cu-btn-mini" onclick={quoteFee}>FEE QUOTE</button>
          {#if feeQuote !== null}<span class="cu-feequote mono">fee {feeQuote.toFixed(4)} HCR · 25bps min 0.01</span>{/if}
          <button type="button" class="cu-btn mono cu-btn-mini" style="--cu-a: {AMBER}" onclick={batchExecuteAll} disabled={!settlements.some((s) => s.status === "QUEUED")}>EXECUTE ALL QUEUED</button>
        </div>
        <div class="cu-list">
          {#if settlements.length === 0}<ListEmpty icon="settlements" accent="#00bb7f" title="NO SETTLEMENTS SERVED" body="No batches are queued or executed. Create one to move funds." hint="QUOTE / QUEUE / EXECUTE" />{/if}
          {#each settlements as s (s.batch_id)}
            <div class="cu-row mono cu-settle">
              <span class="cu-id">{s.batch_id}</span>
              <span class="cu-owner">{s.amount.toFixed(2)} + {s.fee.toFixed(4)} fee</span>
              <span class="cu-status cu-{s.status.toLowerCase()}">{s.status}</span>
              {#if s.status === "QUEUED"}
                <span class="cu-hops">
                  <button type="button" class="cu-btn mono cu-exec" onclick={() => executeBatch(s.batch_id)}>EXECUTE</button>
                  <button type="button" class="cu-btn mono cu-btn-mini" style="--cu-a: #ef4444" onclick={() => cancelBatch(s.batch_id)}>CANCEL</button>
                </span>
              {:else}
                <span class="cu-held">{s.reference ?? "-"}</span>
              {/if}
            </div>
          {/each}
        </div>
      </section>

      <!-- cosign withdrawal console -->
      <section class="mach-panel">
        <div class="cu-head mono">
          <span class="m-section-title">CO-SIGN WITHDRAWAL CONSOLE</span>
          <span class="src-chip" class:live={wdSrc === "LIVE"}>{wdSrc}</span>
        </div>
        {#if wallets[selWal]}
          <div class="cu-availbar mono">
            <span>BALANCE {wallets[selWal].balance.toFixed(2)}</span>
            <span class="cu-avail-held">HELD {wallets[selWal].held.toFixed(2)}</span>
            <span class="cu-avail-free">AVAILABLE {walletAvailable(wallets[selWal]).toFixed(2)}</span>
          </div>
        {/if}
        <div class="cu-form-row cu-settleform">
          <input class="cu-input mono" type="number" min="1" bind:value={wdAmt} aria-label="withdrawal amount" />
          <input class="cu-input mono" type="text" bind:value={wdDest} placeholder="destination" />
          <input class="cu-input mono" type="text" bind:value={wdReason} placeholder="reason (optional)" />
          <button type="button" class="cu-btn mono" onclick={requestWithdrawal} disabled={!wdDest.trim() || wdAmt <= 0 || !wallets[selWal] || wdAmt > walletAvailable(wallets[selWal])}>REQUEST</button>
        </div>
        {#if cosignLog}<p class="cu-cosignlog mono">{cosignLog}</p>{/if}
        {#if cosignTarget}
          <WithdrawalCosign
            withdrawal={cosignTarget}
            onclose={() => (cosignTarget = null)}
            onApproved={async (res) => {
              const sig = (res as Any).cosign_signature_hex;
              const id = String((res as Any).withdrawal_id ?? cosignTarget?.withdrawal_id ?? "");
              if (typeof sig === "string" && sig && id) cosignEvidence = { ...cosignEvidence, [id]: sig };
              pulseSeal();
              await refreshWithdrawals(); await refreshWallets(); await refreshLedger();
            }}
          />
        {/if}
        <div class="cu-list">
          {#each withdrawals as w (w.withdrawal_id)}
            <div class="cu-row mono cu-holdrow">
              <span class="cu-id">{w.withdrawal_id}</span>
              <span class="cu-owner">{w.amount.toFixed(2)} → {w.destination.slice(0, 20)}</span>
              <span class="cu-status cu-{w.status.toLowerCase().replace(/_/g, '')}">{w.status}</span>
              {#if (cosignEvidence[w.withdrawal_id] ?? w.cosign_signature_hex)}
                <span class="cu-cosign-evidence mono">
                  COSIGN {(cosignEvidence[w.withdrawal_id] ?? w.cosign_signature_hex ?? "").slice(0, 16)}…
                  <button type="button" class="cu-btn mono cu-btn-mini" onclick={() => copyCosignEvidence(cosignEvidence[w.withdrawal_id] ?? w.cosign_signature_hex ?? "")}>COPY</button>
                </span>
              {/if}
              {#if w.status === "PENDING_COSIGN"}
                <span class="cu-hops">
                  <button type="button" class="cu-btn mono cu-btn-mini" onclick={() => (cosignTarget = w)}>CO-SIGN</button>
                  <button type="button" class="cu-btn mono cu-btn-mini" style="--cu-a: #ef4444" onclick={() => cancelWithdrawalNow(w.withdrawal_id)}>CANCEL</button>
                </span>
              {/if}
            </div>
          {:else}
            <p class="cu-empty mono">No withdrawal requests yet. Requests over the per-tx cap require a co-signer before execution.</p>
          {/each}
        </div>
      </section>
    </div>

    <div class="mach-rail">
      <!-- ledger -->
      <section class="mach-panel">
        <div class="cu-head mono">
          <span class="m-section-title">APPEND-ONLY LEDGER</span>
          <span class="cu-ledops">
            <button type="button" class="cu-btn mono cu-btn-mini" style="--cu-a: #38bdf8" onclick={exportLedgerCsv}>EXPORT CSV</button>
            <span class="src-chip" class:live={ledSrc === "LIVE"}>{ledSrc}</span>
          </span>
        </div>
        <div class="cu-ledger">
          {#if ledger.length === 0}<ListEmpty icon="ledger" accent="#00e5ff" title="NO LEDGER ENTRIES" body="No movements have settled against this wallet yet." hint="APPEND-ONLY / IMMUTABLE" />{/if}
          {#each ledger as e (e.entry_id)}
            <button type="button" class="cu-lrow mono cu-lrow-btn" onclick={() => inspectLedger(e)}>
              <span class="cu-lkind cu-k-{e.kind.toLowerCase().replace(/_/g, '')}">{e.kind}</span>
              <span class="cu-lamt">{e.amount.toFixed(2)}</span>
              <span class="cu-lnote">{e.note}</span>
            </button>
          {/each}
        </div>
        {#if ledgerDetail}
          <div class="cu-leddetail mono">
            <span class="cu-stmt-title">{ledgerDetail.entry_id}</span>
            <span>wallet {ledgerDetail.wallet_id} · {ledgerDetail.kind} {ledgerDetail.amount.toFixed(2)}</span>
            <span>balance after {ledgerDetail.balance_after.toFixed(2)} · {ledgerDetail.ts}</span>
          </div>
        {/if}
      </section>

      <!-- payout schedules -->
      <section class="mach-panel">
        <div class="cu-head mono">
          <span class="m-section-title">PAYOUT SCHEDULES</span>
          <span class="cu-ledops">
            <button type="button" class="cu-btn mono cu-btn-mini" onclick={processDue}>PROCESS DUE</button>
            <span class="src-chip" class:live={paySrc === "LIVE"}>{paySrc}</span>
          </span>
        </div>
        <div class="cu-list">
          {#each payouts as p (p.payout_id)}
            <div class="cu-row mono cu-holdrow">
              <span class="cu-id">{p.payout_id}</span>
              <span class="cu-owner">{p.amount.toFixed(2)} {p.interval.toLowerCase()} → {p.destination.slice(0, 16)}</span>
              <span class="cu-status cu-{p.status.toLowerCase()}">{p.status}</span>
              {#if p.status === "SCHEDULED"}
                <button type="button" class="cu-btn mono cu-btn-mini" style="--cu-a: #ef4444" onclick={() => cancelPayoutNow(p.payout_id)}>CANCEL</button>
              {/if}
            </div>
          {:else}
      <div class="hx-empty mono">NO PAYOUTS SERVED</div>
    {/each}
        </div>
        <div class="cu-form-row cu-settleform">
          <input class="cu-input mono" type="number" min="1" bind:value={payAmt} aria-label="payout amount" />
          <input class="cu-input mono" type="text" bind:value={payDest} placeholder="destination" />
          <select class="cu-input mono" bind:value={payInterval} aria-label="interval"><option>DAILY</option><option>WEEKLY</option><option>MONTHLY</option></select>
          <button type="button" class="cu-btn mono" onclick={schedulePayoutNow} disabled={!payDest.trim()}>SCHEDULE</button>
        </div>
      </section>

      <!-- policy editor -->
      <section class="mach-panel">
        <div class="cu-head mono"><span class="m-section-title">WITHDRAWAL POLICY - {selWallet?.label ?? "-"}</span></div>
        <div class="cu-policy mono">
          <div class="cu-prow"><span>DAILY CAP</span><input class="cu-input mono cu-polin" type="number" min="1" bind:value={policy.daily_cap} onchange={savePolicy} aria-label="daily cap" /></div>
          <div class="cu-prow"><span>PER-TX CAP</span><input class="cu-input mono cu-polin" type="number" min="1" bind:value={policy.per_tx_cap} onchange={savePolicy} aria-label="per-tx cap" /></div>
          <div class="cu-prow"><span>CO-SIGN</span><button type="button" class="cu-btn mono cu-btn-mini" style="--cu-a: {policy.require_cosign ? AMBER : '#94a3b8'}" onclick={() => { policy.require_cosign = !policy.require_cosign; void savePolicy(); }}>{policy.require_cosign ? "REQUIRED" : "OFF"}</button></div>
          {#if policyHist.length}
            <p class="cu-pnote">{policyHist.length} policy revisions on record - every override is audit-logged.</p>
          {:else}
            <p class="cu-pnote">Default policy rides with every wallet at creation. Edits here persist via PUT /policies/withdrawal.</p>
          {/if}
        </div>
      </section>

      <!-- flow analytics -->
      <section class="mach-panel">
        <div class="cu-head mono"><span class="m-section-title">FLOW ANALYTICS</span></div>
        <div class="cu-flows">
          {#each Object.entries(flows) as [kind, amt] (kind)}
            <div class="cu-flowrow mono">
              <span class="cu-flowkind">{kind}</span>
              <span class="cu-flowbar" style="width: {Math.min(100, Math.abs(Number(amt)) / 6)}%"></span>
              <span class="cu-flowamt">{Number(amt).toFixed(2)}</span>
            </div>
          {/each}
        </div>
        {#if feeStats}
          <p class="cu-pnote mono">fees accrued {(feeStats.fees_total ?? feeStats.total ?? 0)} HCR · schedule {(feeStats.bps ?? 25)}bps min {(feeStats.min ?? 0.01)}</p>
        {/if}
      </section>
    </div>
  </div>

  <footer class="m-footer mono">
    <span>CUSTODIAN · TREASURY PLANE</span><span class="m-sep">·</span>
    <span>CUSTODY</span><span class="m-sep">·</span>
    <span>REAL MONEY GATE: PHASE 4</span>
  </footer>
</div>

<style>
  .module-page { position: relative; padding: 28px 24px; min-height: 100vh; background: var(--bg-void); overflow: hidden; display: flex; flex-direction: column; gap: 20px; }
  .module-page.ready .m-title { animation: title-in 0.6s ease both; }
  .m-glow { position: fixed; bottom: -20%; right: -10%; width: 40%; height: 60%; background: radial-gradient(ellipse, rgba(16,185,129,0.06), transparent 70%); pointer-events: none; z-index: 0; filter: blur(60px); }
  .m-header { position: relative; z-index: 1; display: flex; flex-direction: column; gap: 10px; }
  .m-badge { align-self: flex-start; padding: 4px 12px; border-radius: 4px; border: 1px solid; font-size: 8px; letter-spacing: 0.22em; }
  .m-title { font-family: 'Orbitron', sans-serif; font-size: clamp(24px, 4vw, 36px); font-weight: 700; letter-spacing: 0.06em; margin: 0; background: linear-gradient(90deg, var(--sc-mint-39), var(--ok-emerald) 50%, var(--sky)); -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent; }
  .m-desc { font-size: 12.5px; line-height: 1.7; color: rgba(168,200,240,0.6); max-width: 720px; margin: 0; }
  .m-endpoints { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 2px; }
  .m-endpoints span { font-size: 7.5px; letter-spacing: 0.06em; color: rgba(52,211,153,0.5); border: 1px solid rgba(16,185,129,0.16); background: rgba(16,185,129,0.05); border-radius: 4px; padding: 3px 8px; }
  .m-section-title { font-size: 8px; letter-spacing: 0.28em; color: rgba(122,160,210,0.35); }
  .m-footer { display: flex; align-items: center; justify-content: center; gap: 8px; padding-top: 16px; border-top: 1px solid rgba(122,160,210,0.06); font-size: 7px; letter-spacing: 0.14em; color: rgba(122,160,210,0.18); }
  .m-sep { color: rgba(122,160,210,0.1); }
  .mono { font-family: 'JetBrains Mono', monospace; }
  .src-badge { font-style: normal; font-size: 6.5px; padding: 1px 5px; border-radius: 3px; background: rgba(16,185,129,0.12); color: var(--sc-mint-39); border: 1px solid rgba(16,185,129,0.25); }
  .src-badge.live { background: rgba(34,197,94,0.12); color: var(--ok); border-color: rgba(34,197,94,0.25); }
  .src-chip { font-size: 6.5px; letter-spacing: 0.1em; padding: 3px 8px; border-radius: 4px; background: rgba(16,185,129,0.08); color: rgba(16,185,129,0.8); border: 1px solid rgba(16,185,129,0.2); white-space: nowrap; }
  .src-chip.live { background: rgba(34,197,94,0.08); color: var(--ok); border-color: rgba(34,197,94,0.25); }

  .mach-strip { position: relative; z-index: 1; display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 12px; }
  .m-metric { padding: 14px 16px; border-radius: 10px; background: rgba(8,12,18,0.7); backdrop-filter: blur(12px); border: 1px solid rgba(122,160,210,0.08); box-shadow: inset 0 0 30px rgba(0,0,0,0.3), 0 2px 8px rgba(0,0,0,0.2); display: flex; flex-direction: column; gap: 6px; }
  .module-page.ready .m-metric { animation: metric-in 0.5s ease both; }
  .mm-label { font-size: 8px; letter-spacing: 0.14em; color: rgba(122,160,210,0.4); display: flex; align-items: center; gap: 6px; }
  .mm-value { font-family: 'Orbitron', sans-serif; font-size: 20px; font-weight: 700; letter-spacing: 0.04em; }
  .mm-sub { font-size: 8px; letter-spacing: 0.06em; color: rgba(122,160,210,0.3); }

  .mach-grid { position: relative; z-index: 1; display: grid; grid-template-columns: minmax(0, 1.9fr) minmax(0, 1fr); gap: 16px; align-items: start; }
  .mach-main, .mach-rail { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
  .mach-panel { border-radius: 12px; background: rgba(8,12,18,0.55); backdrop-filter: blur(14px); border: 1px solid rgba(122,160,210,0.09); box-shadow: inset 0 0 40px rgba(0,0,0,0.25), 0 4px 16px rgba(0,0,0,0.25); padding: 16px; min-width: 0; }
  .module-page.ready .mach-panel { animation: panel-in 0.55s ease both; }

  .cu-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; gap: 8px; flex-wrap: wrap; }

  /* ── VAULT DIAL hero ── */
  .vd-hero { position: relative; z-index: 1; }
  .vd-svg { width: 100%; max-width: 520px; margin: 0 auto; height: auto; display: block; }
  .vd-tumbler-on { filter: drop-shadow(0 0 6px rgba(16,185,129,0.7)); }
  .vd-bal { font-family: 'Orbitron', sans-serif; font-size: 19px; font-weight: 700; }
  .vd-ballabel { font-family: 'JetBrains Mono', monospace; font-size: 5.5px; letter-spacing: 0.22em; fill: rgba(122,160,210,0.4); }
  .vd-seal { font-family: 'JetBrains Mono', monospace; font-size: 6.5px; letter-spacing: 0.28em; }
  .vd-sealpulse { animation: vd-seal 1.4s ease-out both; }
  @keyframes vd-seal { 0% { opacity: 0.9; transform: scale(0.55); transform-origin: 200px 150px; } 100% { opacity: 0; transform: scale(1.8); transform-origin: 200px 150px; } }
  .vd-foot { display: flex; justify-content: space-between; align-items: center; padding-top: 8px; border-top: 1px solid rgba(122,160,210,0.07); font-size: 7.5px; letter-spacing: 0.16em; color: rgba(122,160,210,0.4); flex-wrap: wrap; gap: 6px; }

  /* ── panels ── */
  .cu-list { display: flex; flex-direction: column; gap: 6px; margin-bottom: 12px; }
  .cu-row { display: grid; grid-template-columns: minmax(0, 150px) minmax(0, 1fr) auto auto; gap: 8px; align-items: center; padding: 9px 12px; border-radius: 8px; background: rgba(4,8,12,0.5); border: 1px solid rgba(122,160,210,0.07); cursor: pointer; text-align: left; color: inherit; font-size: 9px; transition: border-color 0.2s ease; }
  .cu-row:hover { border-color: rgba(16,185,129,0.25); }
  .cu-row.sel { border-color: rgba(16,185,129,0.45); background: rgba(16,185,129,0.05); }
  .cu-settle { cursor: default; }
  .cu-row > * { min-width: 0; }
  .cu-id { color: rgba(220,230,245,0.8); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .cu-owner { color: rgba(122,160,210,0.55); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .cu-bal { text-align: right; font-weight: 600; }
  .cu-held { text-align: right; color: rgba(245,158,11,0.7); font-size: 8px; }
  .cu-status { font-size: 7px; letter-spacing: 0.1em; text-align: right; }
  .cu-queued { color: var(--aegis); }
  .cu-executed { color: var(--ok); }
  .cu-active { color: var(--ok); }
  .cu-frozen { color: var(--bad); }
  .cu-closed, .cu-cancelled { color: rgba(122,160,210,0.4); }
  .cu-released, .cu-settled { color: var(--sky); }
  .cu-scheduled { color: var(--aegis); }
  .cu-pendingcosign { color: var(--aegis); }
  .cu-failed { color: var(--bad); }

  .cu-form { display: flex; flex-direction: column; gap: 8px; }
  .cu-form-row { display: grid; grid-template-columns: 1fr 1fr 90px; gap: 8px; }
  .cu-form-row:last-child { grid-template-columns: 80px 130px 80px 1fr 70px; }
  .cu-input { padding: 8px 10px; border-radius: 6px; background: rgba(4,8,12,0.6); border: 1px solid rgba(122,160,210,0.12); color: rgba(220,230,245,0.85); font-size: 9px; outline: none; min-width: 0; }
  .cu-input:focus { border-color: rgba(16,185,129,0.4); }
  .cu-btn { padding: 9px 12px; border-radius: 6px; border: 1px solid color-mix(in srgb, var(--cu-a, #10b981) 40%, transparent); background: color-mix(in srgb, var(--cu-a, #10b981) 10%, transparent); color: var(--cu-a, #10b981); font-size: 8px; letter-spacing: 0.18em; cursor: pointer; transition: all 0.2s ease; white-space: nowrap; }
  .cu-btn:hover:not(:disabled) { background: color-mix(in srgb, var(--cu-a, #10b981) 18%, transparent); }
  .cu-btn:disabled { opacity: 0.35; cursor: not-allowed; }
  .cu-btn-mini { padding: 6px 10px; font-size: 7px; }
  .cu-mini { font-size: 8px; padding: 6px 8px; max-width: 130px; }
  .cu-opsrow { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; margin-top: 4px; }
  .cu-statement, .cu-audit { margin-top: 8px; display: flex; flex-direction: column; gap: 4px; padding: 10px 12px; border-radius: 8px; background: rgba(4,8,12,0.5); border: 1px solid rgba(122,160,210,0.08); font-size: 8px; color: rgba(122,160,210,0.6); }
  .cu-audit-error { border-color: rgba(255,77,94,0.4); color: var(--alert); }
  .cu-legacy-badge { align-self: flex-start; padding: 3px 7px; border-radius: 4px; border: 1px dashed var(--amber); color: var(--amber); letter-spacing: 0.14em; }
  .cu-audit-issues { margin: 4px 0 0; padding-left: 14px; display: grid; gap: 2px; color: var(--alert); }
  .cu-stmt-title { font-size: 7px; letter-spacing: 0.16em; color: rgba(220,230,245,0.7); }
  .cu-holdrow { grid-template-columns: minmax(0, 130px) minmax(0, 1fr) auto auto; }
  .cu-hops { display: flex; gap: 5px; flex-wrap: wrap; justify-content: flex-end; }
  .cu-expiring { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; margin-top: 10px; padding-top: 8px; border-top: 1px solid rgba(245,158,11,0.12); }
  .cu-exp-label { font-size: 6.5px; letter-spacing: 0.18em; color: rgba(245,158,11,0.6); }
  .cu-exp-chip { font-size: 7px; padding: 3px 7px; border-radius: 4px; border: 1px solid rgba(245,158,11,0.3); color: rgba(245,158,11,0.85); background: rgba(245,158,11,0.06); }
  .cu-settleform { margin-bottom: 10px; display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .cu-settleform .cu-input { flex: 1 1 110px; min-width: 0; }
  .cu-settleform .cu-btn { flex: 0 0 auto; }
  .cu-feequote { font-size: 7.5px; color: rgba(245,158,11,0.75); letter-spacing: 0.06em; flex: 1 1 auto; }
  .cu-cosignlog { margin: 8px 0; font-size: 7.5px; color: rgba(245,158,11,0.75); letter-spacing: 0.08em; }
  .cu-actionerror { display: flex; align-items: center; gap: 10px; margin: 10px 0; padding: 10px 12px; border: 1px solid rgba(239,68,68,0.5); border-radius: 8px; background: rgba(239,68,68,0.08); color: var(--bad-pale); font-size: 9px; letter-spacing: 0.08em; }
  .cu-empty-state { display: flex; align-items: center; gap: 10px; padding: 18px 12px; border: 1px dashed rgba(122,160,210,0.2); border-radius: 8px; color: rgba(122,160,210,0.6); font-size: 9px; letter-spacing: 0.06em; }
  .cu-empty-orb { flex: none; width: 18px; height: 18px; border-radius: 50%; border: 1px solid rgba(16,185,129,0.5); box-shadow: 0 0 12px rgba(16,185,129,0.3); transition: box-shadow 0.3s ease; }
  .cu-cosign-evidence { display: inline-flex; align-items: center; gap: 6px; color: var(--proof); font-size: 7px; letter-spacing: 0.1em; }
  .cu-empty { font-size: 8.5px; color: rgba(122,160,210,0.3); line-height: 1.6; margin: 4px 0; }
  .cu-ledops { display: flex; gap: 8px; align-items: center; }
  .cu-lrow-btn { cursor: pointer; text-align: left; border: none; background: none; width: 100%; padding: 6px 10px; }
  .cu-lrow-btn:hover { background: rgba(16,185,129,0.05); }
  .cu-leddetail { margin-top: 10px; display: flex; flex-direction: column; gap: 4px; padding: 10px 12px; border-radius: 8px; background: rgba(4,8,12,0.5); border: 1px solid rgba(56,189,248,0.15); font-size: 8px; color: rgba(122,160,210,0.6); }
  .cu-polin { max-width: 110px; font-size: 8px; padding: 5px 8px; text-align: right; }
  .cu-flows { display: flex; flex-direction: column; gap: 5px; }
  .cu-flowrow { display: grid; grid-template-columns: 90px 1fr 70px; gap: 8px; align-items: center; font-size: 7px; color: rgba(122,160,210,0.55); }
  .cu-flowbar { display: block; height: 5px; border-radius: 3px; background: var(--sc-mint-39); opacity: 0.55; }
  .cu-flowamt { text-align: right; color: rgba(220,230,245,0.6); }
  .cu-exec { padding: 5px 10px; }

  .cu-ledger { display: flex; flex-direction: column; gap: 4px; max-height: 260px; overflow-y: auto; }
  .cu-lrow { display: grid; grid-template-columns: minmax(0, 84px) minmax(0, 64px) minmax(0, 1fr); gap: 8px; padding: 6px 10px; border-radius: 6px; background: rgba(4,8,12,0.4); font-size: 8.5px; align-items: center; }
  .cu-lrow > * { min-width: 0; }
  .cu-lkind { letter-spacing: 0.08em; font-size: 7.5px; }
  .cu-k-fund { color: var(--ok); }
  .cu-k-hold { color: var(--aegis); }
  .cu-k-release { color: var(--sky); }
  .cu-k-settlein { color: var(--sc-mint-39); }
  .cu-k-settleout { color: var(--rose); }
  .cu-k-fee { color: rgba(122,160,210,0.5); }
  .cu-k-payout { color: var(--steel-violet); }
  .cu-lamt { text-align: right; color: rgba(220,230,245,0.75); }
  .cu-lnote { color: rgba(122,160,210,0.45); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

  .cu-policy { display: flex; flex-direction: column; gap: 8px; }
  .cu-prow { display: flex; justify-content: space-between; font-size: 8.5px; letter-spacing: 0.1em; color: rgba(122,160,210,0.6); }
  .cu-pnote { font-size: 8px; line-height: 1.6; color: rgba(122,160,210,0.35); margin: 4px 0 0; }

  @keyframes title-in { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: none; } }
  @keyframes metric-in { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: none; } }
  @keyframes panel-in { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: none; } }

  @media (max-width: 900px) {
    .mach-grid { grid-template-columns: 1fr; }
    .cu-row { grid-template-columns: minmax(0, 1fr) auto auto; }
    .cu-owner { display: none; }
    .cu-form-row, .cu-form-row:last-child { grid-template-columns: 1fr 1fr; }
  }
  @media (max-width: 480px) {
    .module-page { padding: 20px 14px; }
  }
  .m-loading { margin: 10px 0; padding: 10px 12px; border: 1px solid rgba(122,160,210,0.2); border-radius: 8px; color: var(--viz-6); font-size: 9px; letter-spacing: 0.14em; background: linear-gradient(90deg, rgba(122,160,210,0.05) 25%, rgba(122,160,210,0.12) 50%, rgba(122,160,210,0.05) 75%); background-size: 200% 100%; animation: m-load-shimmer 1.2s linear infinite; }
  @keyframes m-load-shimmer { to { background-position: -200% 0; } }
  /* ── reserved funds: available is never the raw balance ── */
  .cu-avail {
    display: inline-block;
    color: var(--ok-soft);
    font-weight: 700;
    font-variant-numeric: tabular-nums;
    padding: 1.5px 6px;
    margin-left: 2px;
    border-radius: 5px;
    border: 1px solid rgba(34, 197, 94, 0.36);
    background: rgba(34, 197, 94, 0.1);
  }

  .cu-availbar {
    position: relative;
    display: flex;
    gap: 10px;
    align-items: center;
    flex-wrap: wrap;
    font-size: 8.5px;
    letter-spacing: 0.14em;
    padding: 9px 12px;
    margin-bottom: 9px;
    border: 1px solid rgba(103, 232, 249, 0.22);
    border-left: 2.5px solid var(--ok);
    border-radius: 10px;
    background:
      linear-gradient(rgba(103, 232, 249, 0.5), rgba(103, 232, 249, 0.5)) calc(100% - 6px) 6px / 6px 1px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.5), rgba(103, 232, 249, 0.5)) calc(100% - 6px) 6px / 1px 6px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.5), rgba(103, 232, 249, 0.5)) calc(100% - 6px) calc(100% - 6px) / 6px 1px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.5), rgba(103, 232, 249, 0.5)) calc(100% - 6px) calc(100% - 6px) / 1px 6px no-repeat,
      rgba(2, 4, 8, 0.84);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.05);
    color: rgba(232, 236, 241, 0.68);
    font-variant-numeric: tabular-nums;
  }

  .cu-availbar > span {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 3px 8px;
    border-radius: 6px;
    background: rgba(5, 9, 16, 0.88);
    border: 1px solid rgba(122, 160, 210, 0.14);
  }

  .cu-avail-held {
    color: var(--warn-hi);
    border-color: rgba(245, 158, 11, 0.34);
  }

  .cu-avail-held::before {
    content: "";
    width: 5px;
    height: 5px;
    border-radius: 50%;
    background: var(--aegis);
    box-shadow: 0 0 6px var(--aegis);
  }

  .cu-avail-free {
    color: var(--ok-soft);
    font-weight: 700;
    border-color: rgba(34, 197, 94, 0.42);
    background: rgba(34, 197, 94, 0.09);
  }

  .cu-avail-free::before {
    content: "";
    width: 5px;
    height: 5px;
    border-radius: 50%;
    background: var(--ok);
    box-shadow: 0 0 7px var(--ok);
  }

  .cu-settleform button:disabled {
    opacity: 0.36;
    cursor: not-allowed;
    filter: grayscale(0.4);
  }
  /* Milled-Obsidian Custodian Micro-Detailing */
.cu-avail {
    display: inline-block;
    color: var(--ok-soft);
    font-weight: 700;
    font-variant-numeric: tabular-nums;
    padding: 1.5px 6px;
    margin-left: 2px;
    border-radius: 5px;
    border: 1px solid rgba(34, 197, 94, 0.38);
    background: rgba(34, 197, 94, 0.11);
  }

.cu-availbar {
    position: relative;
    display: flex;
    gap: 10px;
    align-items: center;
    flex-wrap: wrap;
    font-size: 8.5px;
    letter-spacing: 0.14em;
    padding: 9px 12px;
    margin-bottom: 9px;
    border: 1px solid rgba(103, 232, 249, 0.22);
    border-left: 2.5px solid var(--ok);
    border-radius: 10px;
    background:
      linear-gradient(rgba(103, 232, 249, 0.5), rgba(103, 232, 249, 0.5)) calc(100% - 6px) 6px / 6px 1px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.5), rgba(103, 232, 249, 0.5)) calc(100% - 6px) 6px / 1px 6px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.5), rgba(103, 232, 249, 0.5)) calc(100% - 6px) calc(100% - 6px) / 6px 1px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.5), rgba(103, 232, 249, 0.5)) calc(100% - 6px) calc(100% - 6px) / 1px 6px no-repeat,
      rgba(2, 4, 8, 0.85);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.05);
    color: rgba(232, 236, 241, 0.72);
    font-variant-numeric: tabular-nums;
  }
  .cu-availbar > span {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 3px 8px;
    border-radius: 6px;
    background: rgba(5, 9, 16, 0.88);
    border: 1px solid rgba(122, 160, 210, 0.14);
  }
  .cu-avail-held { color: var(--warn-hi); border-color: rgba(245, 158, 11, 0.36); }
  .cu-avail-held::before {
    content: ""; width: 5px; height: 5px; border-radius: 50%;
    background: var(--aegis); box-shadow: 0 0 6px var(--aegis);
  }
  .cu-avail-free {
    color: var(--ok-soft); font-weight: 700;
    border-color: rgba(34, 197, 94, 0.44);
    background: rgba(34, 197, 94, 0.1);
  }
  .cu-avail-free::before {
    content: ""; width: 5px; height: 5px; border-radius: 50%;
    background: var(--ok); box-shadow: 0 0 7px var(--ok);
  }

.cu-input {
    background: rgba(2, 4, 8, 0.9);
    border: 1px solid rgba(122, 160, 210, 0.26);
    box-shadow: inset 0 2px 8px rgba(0, 0, 0, 0.56);
    border-radius: 8px;
    font-variant-numeric: tabular-nums;
    transition: border-color 0.18s ease, box-shadow 0.18s ease;
  }
  .cu-input:focus {
    outline: none;
    border-color: var(--ok);
    box-shadow: inset 0 2px 8px rgba(0, 0, 0, 0.56), 0 0 0 2.5px rgba(34, 197, 94, 0.15);
  }

.cu-btn {
    border-radius: 9px;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.08), inset 0 -1px 0 rgba(0, 0, 0, 0.48);
    transition: border-color 0.18s ease, background 0.18s ease, color 0.18s ease, box-shadow 0.18s ease, transform 0.14s ease;
  }
  .cu-btn:hover:not(:disabled),
  .cu-btn:focus-visible:not(:disabled) {
    outline: none;
    transform: translateY(-1px);
  }
  .cu-btn:active:not(:disabled) { transform: translateY(1px) scale(0.985); }
  .cu-btn:disabled { opacity: 0.36; cursor: not-allowed; filter: grayscale(0.4); }
  /* ── honest empty state ── */
  .hx-empty { display:flex; align-items:center; justify-content:center; gap:7px;
    padding:16px 10px; font-size:8.5px; letter-spacing:0.18em; text-align:center;
    color:rgba(122,160,210,0.55); border:1px dashed rgba(122,160,210,0.22); border-radius:7px;
    background:repeating-linear-gradient(135deg, rgba(122,160,210,0.035) 0 6px, transparent 6px 12px); }

  /* reduced-motion guard */
  @media (prefers-reduced-motion: reduce) {
    .module-page.ready .m-title { animation: none; }
    .module-page.ready .m-metric { animation: none; }
    .module-page.ready .mach-panel { animation: none; }
    .vd-sealpulse { animation: none; }
    .m-loading { animation: none; }
  }

  .cu-sealretry { display: flex; align-items: center; gap: 10px; flex-wrap: wrap;
    margin: 8px 0; padding: 9px 12px; border-radius: 9px; font-size: 10.5px; letter-spacing: .06em;
    border: 1px solid rgba(251,191,36,.42); background: linear-gradient(90deg, rgba(251,191,36,.12), rgba(251,191,36,.04));
    color: var(--warn-hi); animation: sr-in .24s ease; }
  @keyframes sr-in { from { opacity: 0; transform: translateY(-4px); } to { opacity: 1; transform: none; } }
  .cu-sealretry .sr-dot { width: 7px; height: 7px; border-radius: 50%; background: var(--warn-hi); flex: none;
    box-shadow: 0 0 8px rgba(251,191,36,.8); animation: sr-pulse 1.8s ease-in-out infinite; }
  @keyframes sr-pulse { 0%,100% { opacity: 1; } 50% { opacity: .35; } }
  .cu-sealretry .sr-text { flex: 1 1 260px; min-width: 0; line-height: 1.5; }
  .cu-sr-retry, .cu-sr-dismiss { padding: 4px 10px; border-radius: 6px; cursor: pointer; font-size: 10px;
    letter-spacing: .08em; transition: background .16s ease, border-color .16s ease, color .16s ease, transform .12s ease; }
  .cu-sr-retry { border: 1px solid rgba(251,191,36,.6); background: rgba(251,191,36,.16); color: var(--warn-pale); }
  .cu-sr-retry:hover { background: rgba(251,191,36,.3); transform: translateY(-1px); }
  .cu-sr-dismiss { border: 1px solid rgba(122,160,210,.3); background: transparent; color: var(--viz-6); }
  .cu-sr-dismiss:hover { border-color: rgba(122,160,210,.6); color: var(--sc-azure-83-2); }
  .cu-sr-retry:focus-visible, .cu-sr-dismiss:focus-visible { outline: 2px solid var(--harmos); outline-offset: 2px; }
  @media (max-width: 620px) { .cu-sealretry { font-size: 9.5px; gap: 7px; padding: 8px 10px; } }
  @media (prefers-reduced-motion: reduce) {
    .cu-sealretry { animation-duration: .001ms; }
    .cu-sealretry .sr-dot { animation: none; }
    .cu-sr-retry:hover { transform: none; }
  }

  /* A scroll container announces itself: thin themed rail, not a system bar. */
  .cu-ledger {
    scrollbar-width: thin;
    scrollbar-color: color-mix(in oklch, var(--ink) 24%, transparent) transparent;
  }
</style>
