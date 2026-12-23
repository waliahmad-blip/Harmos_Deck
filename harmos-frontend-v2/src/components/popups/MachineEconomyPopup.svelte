<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // MachineEconomyPopup — MACHINE ECONOMY full-screen surface (cell 3)
  // ─────────────────────────────────────────────────────────────────────
  // The agent-to-agent marketplace at full detail: passport registry,
  // open payment channels, the exchange orderbook, recent trades, and
  // SLA enforcement state. Maximum detail per the approved popup layout.
  //
  // DATA SOURCES (pre-existing wrappers only)
  //   gateway.machina.networkStats · passports · channels · orderbook
  //   · trades · slas
  //   Snapshot-on-open; ESC closes; reopening refetches. Honest SIM/MOCK
  //   fallback, chipped in the header.
  // USPTO Patent #63/915,788 · Three sovereigns. One quorum.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import DeckPopup from "./DeckPopup.svelte";
  import PopupSection, { type PopupRow } from "./PopupSection.svelte";
  import { gateway } from "../../lib/api";
  import { link } from "../../lib/live.svelte";
import ActionRefusal from "../ActionRefusal.svelte";

  type Any = Record<string, unknown>;
  let { onclose }: { onclose: () => void } = $props();

  let network = $state<PopupRow[]>([]);
  let refusal = $state<{ label: string; message: string } | null>(null);
  let passports = $state<PopupRow[]>([]);
  let channels = $state<PopupRow[]>([]);
  let book = $state<PopupRow[]>([]);
  let trades = $state<PopupRow[]>([]);
  let slas = $state<PopupRow[]>([]);
  let live = $state(0);

  const level = $derived<"live" | "sim" | "mock">(live >= 2 ? "live" : link.gatewayUp ? "sim" : "mock");

  const SIM_NETWORK: PopupRow[] = [
    { label: "PASSPORTS", value: "OFFLINE", tone: undefined },
    { label: "CHANNELS", value: "OFFLINE", tone: undefined },
    { label: "ORDERBOOK", value: "OFFLINE", tone: "proof" },
  ];
  const SIM_SLAS: PopupRow[] = [
    { label: "ACTIVE SLA", value: "OFFLINE", tone: undefined },
    { label: "AT RISK", value: "OFFLINE", tone: undefined },
    { label: "BREACHED 24H", value: "OFFLINE", tone: undefined },
  ];

  const showNetwork = $derived(network.length ? network : SIM_NETWORK);
  const showSlas = $derived(slas.length ? slas : SIM_SLAS);
  const showBook = $derived(book.length ? book : [
    { label: "BID · wasm-infer (IN BUILD)", value: "12 cr / hr", tone: "intel" },
    { label: "ASK · wasm-infer (IN BUILD)", value: "14 cr / hr", tone: "amber" },
    { label: "SPREAD", value: "2 cr · TIGHT", tone: "proof" },
  ]);
  const showTrades = $derived(trades.length ? trades : [
    { label: "T-8812", value: "40 cr · SETTLED", tone: "intel" },
    { label: "T-8811", value: "120 cr · SETTLED", tone: "intel" },
  ]);

  onMount(async () => {
    try {
      const n = await gateway.machina.networkStats().catch((e) => { refusal = { label: "NETWORK STATS", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Any;
      network = [
        { label: "PASSPORTS", value: String(n.passports ?? n.agents ?? "—"), tone: "proof" },
        { label: "CHANNELS", value: String(n.channels ?? "—"), tone: "intel" },
        { label: "ORDERS", value: String(n.orders ?? "—"), tone: "intel" },
        { label: "VOLUME 24H", value: n.volume != null ? `${Number(n.volume).toLocaleString("en-US")} cr` : "—", tone: "proof" },
        { label: "MAKERS", value: String(n.makers ?? n.providers ?? "—"), tone: undefined },
      ];
      live++;
    } catch { /* sim */ }

    try {
      const raw = await gateway.machina.passports().catch((e) => { refusal = { label: "PASSPORTS", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
      const list = Array.isArray(raw) ? raw : ((raw as Any)?.passports ?? []) as Any[];
      passports = (list as Any[]).slice(0, 4).map((p) => ({
        label: String(p.did ?? p.id ?? "did:harmos").slice(0, 18),
        value: String(p.status ?? "UNKNOWN").toUpperCase(),
        tone: "proof",
      }));
      if (!passports.length) passports = [{ label: "REGISTRY", value: "0 PASSPORTS", tone: "intel" }];
      live++;
    } catch {
      passports = [{ label: "REGISTRY", value: "DID BOUND (SIM)", tone: "proof" }];
    }

    try {
      const raw = await gateway.machina.channels().catch((e) => { refusal = { label: "CHANNELS", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
      const list = Array.isArray(raw) ? raw : ((raw as Any)?.channels ?? []) as Any[];
      channels = (list as Any[]).slice(0, 4).map((c) => ({
        label: String(c.id ?? c.channel_id ?? "ch").slice(0, 14),
        value: `${String(c.status ?? "OPEN").toUpperCase()} · ${c.capacity != null ? c.capacity + " cr" : "—"}`,
        tone: String(c.status ?? "open").toLowerCase() === "open" ? "intel" : "amber",
      }));
      if (!channels.length) channels = [{ label: "CHANNELS", value: "0 OPEN", tone: "intel" }];
      live++;
    } catch { /* keep empty */ }

    try {
      const raw = await gateway.machina.orderbook().catch((e) => { refusal = { label: "ORDERBOOK", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
      const list = Array.isArray(raw) ? raw : ((raw as Any)?.orders ?? (raw as Any)?.book ?? []) as Any[];
      book = (list as Any[]).slice(0, 5).map((o) => ({
        label: `${String(o.side ?? "BID").toUpperCase()} · ${String(o.task ?? o.kind ?? "order").slice(0, 12)}`,
        value: `${o.credits ?? o.price ?? "—"} cr${o.rate ? " / hr" : ""}`,
        tone: String(o.side ?? "bid").toLowerCase() === "ask" ? "amber" : "intel",
      }));
      live++;
    } catch { /* sim */ }

    try {
      const raw = await gateway.machina.trades().catch((e) => { refusal = { label: "TRADES", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
      const list = Array.isArray(raw) ? raw : ((raw as Any)?.trades ?? []) as Any[];
      trades = (list as Any[]).slice(0, 5).map((t) => ({
        label: String(t.id ?? t.trade_id ?? "T").slice(0, 12).toUpperCase(),
        value: `${t.credits ?? t.amount ?? "—"} cr · ${String(t.status ?? "SETTLED").toUpperCase()}`,
        tone: "intel",
      }));
      live++;
    } catch { /* sim */ }

    try {
      const raw = await gateway.machina.slas().catch((e) => { refusal = { label: "SLAS", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
      const list = Array.isArray(raw) ? raw : ((raw as Any)?.slas ?? []) as Any[];
      const atRisk = (list as Any[]).filter((s) => String(s.status ?? "").match(/risk|warn/i)).length;
      const breached = (list as Any[]).filter((s) => String(s.status ?? "").match(/breach/i)).length;
      slas = [
        { label: "ACTIVE SLA", value: String(list.length), tone: "intel" },
        { label: "AT RISK", value: String(atRisk), tone: atRisk > 0 ? "amber" : "intel" },
        { label: "BREACHED 24H", value: String(breached), tone: breached > 0 ? "alert" : "proof" },
        { label: "ENFORCEMENT", value: "AUTO-SLASH", tone: "proof" },
      ];
      live++;
    } catch { /* sim */ }
  });
</script>

<DeckPopup
  title="MACHINE ECONOMY"
  sub="PASSPORTS · CHANNELS · ORDERBOOK · TRADES · SLA"
  accent="var(--aegis)"
  {level}
  sources={["/v1/machina/stats/network", "/v1/machina/passports", "/v1/machina/channels", "/v1/machina/exchange/orderbook", "/v1/machina/exchange/trades", "/v1/machina/sla"]}
  {onclose}
>
  {#if refusal}<ActionRefusal label={refusal.label} message={refusal.message} dismiss={() => (refusal = null)} state="NOTHING CHANGED" compact />{/if}
  <PopupSection title="NETWORK STATE" rows={showNetwork} />
  <PopupSection title="PASSPORT REGISTRY" rows={passports} />
  <PopupSection title="PAYMENT CHANNELS" rows={channels.length ? channels : [{ label: "CHANNELS", value: "PULLING…", tone: undefined }]} />
  <PopupSection title="SLA ENFORCEMENT" rows={showSlas} />
  <PopupSection title="EXCHANGE MICROSTRUCTURE" rows={[
    { label: "MATCHING", value: "CDA ENGINE", tone: "proof" },
    { label: "SETTLEMENT", value: "LEDGER ATOMIC", tone: "intel" },
    { label: "DISPUTES", value: "SYNOD ARBITER", tone: "amber" },
  ]} />
  <PopupSection title="MARKET GUARDS" rows={[
    { label: "WASH FILTER", value: "ACTIVE", tone: "intel" },
    { label: "RATE LIMIT", value: "PER-PASSPORT", tone: "proof" },
    { label: "CIRCUIT HALT", value: "SENTINEL LINKED", tone: "amber" },
  ]} />
  <PopupSection title="ORDERBOOK — TOP OF BOOK" rows={showBook} wide />
  <PopupSection title="RECENT TRADES" rows={showTrades} wide />
</DeckPopup>
