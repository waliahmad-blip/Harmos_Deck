<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // ChannelsPopup - CHANNELS full-screen surface (SystemDeck cell 4)
  // ─────────────────────────────────────────────────────────────────────
  // Websocket channel health at full detail: connected clients, per-
  // channel fan-out stats, the cockpit topology map in words, active
  // alerts with ack state, and the feed ladder (WS → poll → mock) that
  // keeps the deck alive when links drop.
  //
  // DATA SOURCES (pre-existing wrappers only)
  //   gateway.channels.health · clients · stats · topology · activeAlerts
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

  let health = $state<PopupRow[]>([]);
  let refusal = $state<{ label: string; message: string } | null>(null);
  let clients = $state<PopupRow[]>([]);
  let chanStats = $state<PopupRow[]>([]);
  let topology = $state<PopupRow[]>([]);
  let alerts = $state<PopupRow[]>([]);
  let live = $state(0);

  const level = $derived<"live" | "sim" | "mock">(live >= 2 ? "live" : link.gatewayUp ? "sim" : "mock");

  const SIM_HEALTH: PopupRow[] = [
    { label: "WS HEALTH", value: "OFFLINE", tone: undefined },
    { label: "ALERTS", value: "OFFLINE", tone: undefined },
    { label: "CLIENTS", value: "OFFLINE", tone: undefined },
  ];
  const SIM_LADDER: PopupRow[] = [
    { label: "TIER 1", value: "WEBSOCKET", tone: link.wsChannels > 0 ? "intel" : undefined },
    { label: "TIER 2", value: "POLL 15s", tone: "amber" },
    { label: "TIER 3", value: "MOCK FEED", tone: "proof" },
  ];

  const showHealth = $derived(health.length ? health : SIM_HEALTH);
  const showClients = $derived(clients.length ? clients : [
    { label: "OPERATOR DECK", value: "THIS SESSION", tone: "intel" },
    { label: "AGENTS", value: "AUTOSCALE (SIM)", tone: "proof" },
  ]);
  const showStats = $derived(chanStats.length ? chanStats : [
    { label: "FEED EVENTS", value: "212 / MIN", tone: "proof" },
    { label: "FAN-OUT", value: "6 CHANNELS", tone: "intel" },
    { label: "DROPPED", value: "0", tone: "intel" },
  ]);
  const showTopology = $derived(topology.length ? topology : [
    { label: "HUB", value: "COCKPIT", tone: "proof" },
    { label: "SPOKES", value: "CORE MODULES", tone: "intel" },
    { label: "MESH", value: "CONDUIT LINKED", tone: "proof" },
  ]);
  const showAlerts = $derived(alerts.length ? alerts : [
    { label: "LATENCY SPIKE", value: "P95 820ms · WATCH", tone: "amber" },
  ]);

  onMount(async () => {
    try {
      const h = await gateway.channels.health().catch((e) => { refusal = { label: "HEALTH", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Any;
      health = [
        { label: "WS HEALTH", value: String(h.status ?? "UNKNOWN").toUpperCase(), tone: "intel" },
        { label: "ALERTS", value: String(h.active_alerts ?? 0), tone: Number(h.active_alerts ?? 0) > 0 ? "alert" : "intel" },
        { label: "CLIENTS", value: String(h.clients ?? link.wsChannels), tone: "proof" },
        { label: "UPTIME", value: String(h.uptime ?? "-"), tone: undefined },
      ];
      live++;
    } catch { /* sim */ }

    try {
      const raw = await gateway.channels.clients().catch((e) => { refusal = { label: "CLIENTS", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
      const list = Array.isArray(raw) ? raw : ((raw as Any)?.clients ?? []) as Any[];
      clients = (list as Any[]).slice(0, 5).map((c) => ({
        label: String(c.name ?? c.id ?? c.kind ?? "client").slice(0, 16).toUpperCase(),
        value: `${String(c.state ?? "CONNECTED").toUpperCase()} · ${c.channels ?? "-"} CH`,
        tone: "intel",
      }));
      if (!clients.length) clients = [{ label: "CLIENTS", value: "0 CONNECTED", tone: "intel" }];
      live++;
    } catch { /* sim */ }

    try {
      const raw = await gateway.channels.stats().catch((e) => { refusal = { label: "STATS", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
      const s = (Array.isArray(raw) ? raw[0] : raw) as Any;
      chanStats = [
        { label: "FEED EVENTS", value: `${s.events_per_min ?? s.epm ?? "-"} / MIN`, tone: "proof" },
        { label: "FAN-OUT", value: `${s.channels ?? s.fanout ?? "-"} CHANNELS`, tone: "intel" },
        { label: "DROPPED", value: String(s.dropped ?? 0), tone: Number(s.dropped ?? 0) > 0 ? "amber" : "intel" },
        { label: "BACKPRESSURE", value: String(s.backpressure ?? "NONE").toUpperCase(), tone: undefined },
      ];
      live++;
    } catch { /* sim */ }

    try {
      const raw = await gateway.channels.topology().catch((e) => { refusal = { label: "TOPOLOGY", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Any;
      topology = [
        { label: "HUB", value: String(raw.hub ?? "COCKPIT").toUpperCase(), tone: "proof" },
        { label: "SPOKES", value: String(raw.spokes ?? raw.modules ?? "10") + " MODULES", tone: "intel" },
        { label: "MESH", value: String(raw.mesh ?? "CONDUIT LINKED").toUpperCase(), tone: "proof" },
        { label: "EDGES", value: String(raw.edges ?? "-"), tone: undefined },
      ];
      live++;
    } catch { /* sim */ }

    try {
      const raw = await gateway.channels.activeAlerts().catch((e) => { refusal = { label: "ACTIVE ALERTS", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
      const list = Array.isArray(raw) ? raw : ((raw as Any)?.alerts ?? []) as Any[];
      alerts = (list as Any[]).slice(0, 5).map((a) => ({
        label: String(a.title ?? a.kind ?? a.id ?? "ALERT").slice(0, 20).toUpperCase(),
        value: String(a.severity ?? a.state ?? "UNKNOWN").toUpperCase(),
        tone: String(a.severity ?? "").match(/crit|high/i) ? "alert" : "amber",
      }));
      if (!alerts.length) alerts = [{ label: "ALERTS", value: "NONE ACTIVE", tone: "intel" }];
      live++;
    } catch { /* sim */ }
  });
</script>

<DeckPopup
  title="CHANNELS"
  sub="WS HEALTH · CLIENTS · FAN-OUT · ALERTS · LADDER"
  accent="var(--steel-violet)"
  {level}
  sources={["/v1/ws/health/overview", "/v1/ws/clients", "/v1/ws/stats/channels", "/v1/ws/topology/cockpit", "/v1/ws/alerts/active"]}
  {onclose}
>
  {#if refusal}<ActionRefusal label={refusal.label} message={refusal.message} dismiss={() => (refusal = null)} state="NOTHING CHANGED" compact />{/if}
  <PopupSection title="HEALTH OVERVIEW" rows={showHealth} />
  <PopupSection title="CONNECTED CLIENTS" rows={showClients} />
  <PopupSection title="CHANNEL STATS" rows={showStats} />
  <PopupSection title="COCKPIT TOPOLOGY" rows={showTopology} />
  <PopupSection title="FEED LADDER STATE" rows={SIM_LADDER} />
  <PopupSection title="DELIVERY GUARDS" rows={[
    { label: "ORDERING", value: "MERKLE SEQUENCED", tone: "proof" },
    { label: "REPLAY", value: "CHRONICLE BACKED", tone: "intel" },
    { label: "BACKOFF", value: "JITTERED · 2.5s BUDGET", tone: "amber" },
  ]} />
  <PopupSection title="ACTIVE ALERTS" rows={showAlerts} wide />
</DeckPopup>
