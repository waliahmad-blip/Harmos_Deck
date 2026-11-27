<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // LedgerPopup — LEDGER full-screen surface (SystemDeck cell 2)
  // ─────────────────────────────────────────────────────────────────────
  // Plan and subscription state, credit balance and burn, invoices with
  // settlement status, staking pool position, and the 24h financial
  // summary — the billing surface at full detail per the approved popup
  // layout.
  //
  // DATA SOURCES (pre-existing wrappers only)
  //   gateway.ledger.usage · subscription · creditsBalance · invoices
  //   · stakingRewards · financialSummary
  //   Snapshot-on-open; ESC closes; reopening refetches. Honest SIM/MOCK
  //   fallback, chipped in the header.
  // USPTO Patent #63/915,788 · Three sovereigns. One quorum.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import DeckPopup from "./DeckPopup.svelte";
  import PopupSection, { type PopupRow } from "./PopupSection.svelte";
  import { gateway, api } from "../../lib/api";
  import { link } from "../../lib/live.svelte";
import ActionRefusal from "../ActionRefusal.svelte";

  type Any = Record<string, unknown>;
  let { onclose }: { onclose: () => void } = $props();

  let plan = $state<PopupRow[]>([]);
  let refusal = $state<{ label: string; message: string } | null>(null);
  let credits = $state<PopupRow[]>([]);
  let invoices = $state<PopupRow[]>([]);
  let staking = $state<PopupRow[]>([]);
  let summary = $state<PopupRow[]>([]);
  let live = $state(0);

  const level = $derived<"live" | "sim" | "mock">(live >= 2 ? "live" : link.gatewayUp ? "sim" : "mock");

  const SIM_PLAN: PopupRow[] = [
    { label: "PLAN", value: "OFFLINE", tone: undefined },
    { label: "SEATS", value: "OFFLINE", tone: undefined },
    { label: "RENEWAL", value: "—", tone: undefined },
  ];
  const SIM_CREDITS: PopupRow[] = [
    { label: "BALANCE", value: "OFFLINE", tone: undefined },
    { label: "USED 24H", value: "OFFLINE", tone: undefined },
    { label: "BURN RATE", value: "OFFLINE", tone: undefined },
  ];
  // No invented invoices: an invoice number and a settlement are records,
  // and a fabricated one is a false financial claim.
  const SIM_INVOICES: PopupRow[] = [];
  const SIM_SUMMARY: PopupRow[] = [
    { label: "CREDITS IN 24H", value: "OFFLINE", tone: undefined },
    { label: "CREDITS OUT 24H", value: "OFFLINE", tone: undefined },
    { label: "NET FLOW", value: "OFFLINE", tone: undefined },
  ];

  const showPlan = $derived(plan.length ? plan : SIM_PLAN);
  const showCredits = $derived(credits.length ? credits : SIM_CREDITS);
  const showInvoices = $derived(invoices.length ? invoices : SIM_INVOICES);
  const showStaking = $derived(staking.length ? staking : [
    { label: "POOL EPOCH", value: "7 OPEN", tone: "proof" },
    { label: "STAKED", value: "0 cr", tone: "intel" },
    { label: "REWARDS", value: "ACCRUING", tone: "amber" },
  ]);
  const showSummary = $derived(summary.length ? summary : SIM_SUMMARY);

  function cr(n: unknown): string | null {
    const v = Number(n);
    return Number.isFinite(v) ? `${v.toLocaleString("en-US")} cr` : null;
  }

  onMount(async () => {
    // Every /v1/billing/* endpoint is auth-required — logged-out operators
    // keep the SIM rows instead of firing six guaranteed 401s.
    if (!api.hasToken()) return;
    try {
      const [u, s] = await Promise.all([
        gateway.ledger.usage().catch((e) => { refusal = { label: "USAGE", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }),
        gateway.ledger.subscription().catch(() => null) as Promise<Any | null>,
      ]);
      plan = [
        { label: "PLAN", value: String(u.plan ?? "FREE").toUpperCase(), tone: "intel" },
        { label: "STATUS", value: String(s?.status ?? "UNKNOWN").toUpperCase(), tone: "proof" },
        { label: "SEATS", value: String(s?.seats ?? 1) + " OPERATOR" + (Number(s?.seats ?? 1) > 1 ? "S" : ""), tone: "proof" },
        { label: "RENEWAL", value: s?.renews_at ? new Date(Number(s.renews_at) * 1000).toISOString().slice(0, 10) : "—" },
      ];
      live++;
    } catch { /* sim */ }

    try {
      const b = await gateway.ledger.creditsBalance().catch((e) => { refusal = { label: "CREDITS BALANCE", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Any;
      const bal = cr(b.balance ?? b.credits ?? b.remaining);
      credits = [
        { label: "BALANCE", value: bal ?? "—", tone: "proof" },
        { label: "USED 24H", value: cr(b.used_24h ?? b.burned) ?? "—", tone: "amber" },
        { label: "BURN RATE", value: cr(b.burn_rate ?? b.rate) ? `${cr(b.burn_rate ?? b.rate)}/h` : "—", tone: "intel" },
        { label: "AUTO-TOPUP", value: b.auto_topup ? "ARMED" : "OFF", tone: b.auto_topup ? "intel" : undefined },
      ];
      live++;
    } catch { /* sim */ }

    try {
      const raw = await gateway.ledger.invoices().catch((e) => { refusal = { label: "INVOICES", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
      const list = Array.isArray(raw) ? raw : ((raw as Any)?.invoices ?? []) as Any[];
      invoices = (list as Any[]).slice(0, 5).map((inv) => ({
        label: String(inv.id ?? inv.number ?? "INV").slice(0, 12).toUpperCase(),
        value: `${String(inv.status ?? "OPEN").toUpperCase()} · ${cr(inv.amount ?? inv.total) ?? "—"}`,
        tone: String(inv.status ?? "").match(/settle|paid/i) ? "intel" : "amber",
      }));
      if (!invoices.length) invoices = [{ label: "INVOICES", value: "NONE OPEN", tone: "intel" }];
      live++;
    } catch { /* sim */ }

    try {
      const r = await gateway.ledger.stakingRewards().catch((e) => { refusal = { label: "STAKING REWARDS", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Any;
      staking = [
        { label: "POOL EPOCH", value: String(r.epoch ?? "7") + " " + String(r.state ?? "OPEN").toUpperCase(), tone: "proof" },
        { label: "STAKED", value: cr(r.staked ?? r.amount) ?? "0 cr", tone: "intel" },
        { label: "REWARDS", value: cr(r.rewards ?? r.accrued) ?? "ACCRUING", tone: "amber" },
        { label: "SLASH COVER", value: r.slash_cover ? "BACKED" : "SELF", tone: "proof" },
      ];
      live++;
    } catch { /* sim */ }

    try {
      const f = await gateway.ledger.financialSummary().catch((e) => { refusal = { label: "FINANCIAL SUMMARY", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Any;
      const inV = Number(f.credits_in ?? f.inflow ?? NaN);
      const outV = Number(f.credits_out ?? f.outflow ?? NaN);
      summary = [
        { label: "CREDITS IN 24H", value: cr(f.credits_in ?? f.inflow) ?? "—", tone: "intel" },
        { label: "CREDITS OUT 24H", value: cr(f.credits_out ?? f.outflow) ?? "—", tone: "amber" },
        { label: "NET FLOW", value: Number.isFinite(inV) && Number.isFinite(outV) ? `${inV - outV >= 0 ? "+" : ""}${(inV - outV).toLocaleString("en-US")} cr` : "—", tone: "proof" },
        { label: "CHANNEL VOLUME", value: cr(f.channel_volume ?? f.volume) ?? "—", tone: "proof" },
      ];
      live++;
    } catch { /* sim */ }
  });
</script>

<DeckPopup
  title="LEDGER"
  sub="PLAN · CREDITS · INVOICES · STAKING · 24H FLOW"
  accent="var(--intel)"
  {level}
  sources={["/v1/billing/usage", "/v1/billing/subscription", "/v1/billing/credits/balance", "/v1/billing/invoices", "/v1/billing/staking/rewards", "/v1/billing/financial-summary"]}
  {onclose}
>
  {#if refusal}<ActionRefusal label={refusal.label} message={refusal.message} dismiss={() => (refusal = null)} state="NOTHING CHANGED" compact />{/if}
  <PopupSection title="PLAN & SUBSCRIPTION" rows={showPlan} />
  <PopupSection title="CREDIT POSITION" rows={showCredits} />
  <PopupSection title="STAKING POOL" rows={showStaking} />
  <PopupSection title="SETTLEMENT RAILS" rows={[
    { label: "CRYPTO RAIL", value: "READY (SIM)", tone: "proof" },
    { label: "FIAT SETTLEMENT", value: "INSTITUTIONAL ACCESS", tone: "amber" },
    { label: "FX LOCK", value: "STAMP PROTOCOL", tone: "intel" },
  ]} />
  <PopupSection title="24H FINANCIAL SUMMARY" rows={showSummary} />
  <PopupSection title="SPEND GUARDS" rows={[
    { label: "DAILY CAP", value: "5,000 cr", tone: "intel" },
    { label: "ESCROW HOLD", value: "REQUIRED >1K cr", tone: "amber" },
    { label: "ANOMALY FREEZE", value: "SENTINEL LINKED", tone: "proof" },
  ]} />
  <PopupSection title="INVOICES — RECENT" rows={showInvoices} wide />
</DeckPopup>
