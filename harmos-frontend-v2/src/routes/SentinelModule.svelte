<script lang="ts">
  // ═══════════════════════════════════════════════════════════════════════
  // SENTINEL MODULE — IMMUNE SYSTEM CONSOLE
  // The watcher that never sleeps: circuit breakers across every subsystem,
  // the dead man's switch, quarantine, anomaly matrix, watchdogs, slashing
  // and staking pool — the escalation ladder in one console.
  // Self-contained SIM engine (honest SIM chips). Gateway contract for when
  // the FastAPI backend (:8002) lands — every surface maps 1:1 to a frozen
  // wrapper in api.ts:
  //   GET  /v1/sentinel/status                    → posture overview
  //   GET  /v1/sentinel/metrics                   → immune metrics
  //   GET  /v1/sentinel/watchdog                  → watchdog roster
  //   GET  /v1/sentinel/circuit-breaker/status    → breaker board
  //   POST /v1/sentinel/circuit-breaker/trip      → {subsystem, reason}
  //   POST /v1/sentinel/circuit-breaker/reset     → {subsystem}
  //   GET  /v1/sentinel/dead-mans-switch          → DMS state
  //   POST /v1/sentinel/heartbeat                 → {agent_id}
  //   GET  /v1/sentinel/heartbeats                → liveness grid
  //   GET  /v1/sentinel/quarantine                → isolated entities
  //   GET  /v1/sentinel/anomalies/matrix          → anomaly heatmap
  //   GET  /v1/sentinel/slashing/certificates     → slashable certs
  //   GET  /v1/sentinel/staking/pool              → pool health
  // ═══════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../lib/api";
  import { link, connectionSummary, deckClock, sessionUptimeLabel } from "../lib/live.svelte";

  // ── Types ────────────────────────────────────────────────────────────
  type BreakerState = "closed" | "half-open" | "open";
  type Tone = "info" | "ok" | "warn" | "err";

  interface Breaker {
    id: string;
    subsystem: string;
    state: BreakerState;
    failRate: number;        // errors per 1k requests
    threshold: number;       // trip threshold (per 1k)
    volume: number;          // requests/min
    spark: number[];         // fail-rate history
    lastTrip: string | null;
    autoRetry: boolean;
  }

  interface Trustee {
    id: string;
    name: string;
    channel: "signal" | "matrix" | "email";
    delayMin: number;        // escalation delay after previous trustee
    notified: boolean;
  }

  interface QuarantineEntry {
    id: string;
    kind: "agent" | "certificate" | "session" | "payload";
    name: string;
    reason: string;
    since: string;
    risk: "low" | "medium" | "high" | "critical";
    autoRelease: string | null;
  }

  interface Watchdog {
    id: string;
    name: string;
    intervalMin: number;
    lastPat: number;         // ms timestamp
    patience: number;        // intervals missed before escalation
    escalateTo: string;
    fed: boolean;
  }

  interface SlashCert {
    id: string;
    agent: string;
    offense: string;
    evidence: string;
    stake: number;           // HOS tokens at risk
    status: "pending" | "slashed" | "jailed" | "acquitted";
    votes: { slash: number; spare: number };
  }

  interface AgentHB {
    id: string;
    region: string;
    latencyMs: number;
    misses: number;          // consecutive missed beats
    driftMs: number;
  }

  interface AnomalyRow {
    type: string;
    cells: number[];         // intensity 0-3 per subsystem
  }

  interface LogEntry { t: string; tone: Tone; msg: string; }

  // ── Constants ────────────────────────────────────────────────────────
  const ACCENT = "#ef4444";
  const SUBSYSTEMS = ["conclave", "synod", "oracle", "fleet", "citadel", "conduit"];
  const ANOMALY_TYPES = ["replay", "entropy", "egress", "timing", "consensus", "identity"];
  const BREAKER_COLOR: Record<BreakerState, string> = {
    closed: "#22c55e", "half-open": "#f59e0b", open: "#ef4444",
  };
  const RISK_COLOR = { low: "#22c55e", medium: "#f59e0b", high: "#f59e0b", critical: "#ef4444" } as const;
  const SLASH_COLOR = { pending: "#f59e0b", slashed: "#ef4444", jailed: "#a855f7", acquitted: "#22c55e" } as const;
  const DMS_WINDOW_MIN = 24 * 60;   // the switch arms after 24h silence

  const LADDER = [
    { id: "watch", label: "WATCH", desc: "passive telemetry across all subsystems" },
    { id: "flag", label: "FLAG", desc: "anomaly cell crosses suspect threshold" },
    { id: "contain", label: "CONTAIN", desc: "breaker trips · entity quarantined" },
    { id: "escalate", label: "ESCALATE", desc: "operator silence — trustee chain engaged" },
    { id: "adjudicate", label: "ADJUDICATE", desc: "slashing court convenes on evidence" },
    { id: "lockdown", label: "LOCKDOWN", desc: "sovereign halt — only the quorum can release" },
  ];

  const ISO_PRESETS: Array<{ kind: QuarantineEntry["kind"]; label: string; desc: string; name: string; reason: string; risk: QuarantineEntry["risk"]; icon: string }> = [
    { kind: "agent", label: "ISOLATE AGENT", desc: "cut an agent from the mesh on suspicion", name: "AG-XX · suspect node", reason: "manual isolation — operator suspicion", risk: "high", icon: "&#9632;" },
    { kind: "certificate", label: "ISOLATE CERT", desc: "suspend a certificate pending review", name: "CRT-XXX · under review", reason: "manual isolation — pending review", risk: "medium", icon: "&#9670;" },
    { kind: "session", label: "KILL SESSION", desc: "terminate a noise session instantly", name: "noise session sXX", reason: "manual kill — operator override", risk: "low", icon: "&#10005;" },
    { kind: "payload", label: "HOLD PAYLOAD", desc: "freeze a wasm blob before execution", name: "wasm blob pending", reason: "manual hold — pre-execution freeze", risk: "medium", icon: "&#9646;" },
  ];

  // ── Seed breakers ────────────────────────────────────────────────────
  function seedBreakers(): Breaker[] {
    const defs: Array<[string, number, number, number]> = [
      ["conclave", 4, 40, 1180], ["synod", 7, 55, 860], ["oracle", 12, 60, 2140],
      ["fleet", 2, 45, 3320], ["citadel", 1, 30, 640], ["conduit", 9, 50, 1490],
      ["stamp", 3, 35, 720], ["genesis", 5, 40, 980],
    ];
    return defs.map(([subsystem, failRate, threshold, volume], i) => ({
      id: `BRK-${String(i + 1).padStart(2, "0")}`,
      subsystem,
      state: i === 2 ? "half-open" : "closed",
      failRate,
      threshold,
      volume,
      spark: Array.from({ length: 16 }, () => Math.max(0, failRate + Math.round(Math.random() * 14 - 7))),
      lastTrip: i === 2 ? "T-00:41" : null,
      autoRetry: i !== 5,
    }));
  }

  function seedTrustees(): Trustee[] {
    return [
      { id: "TR-01", name: "OPERATOR PRIMARY", channel: "signal", delayMin: 0, notified: false },
      { id: "TR-02", name: "OPERATOR SECOND", channel: "matrix", delayMin: 30, notified: false },
      { id: "TR-03", name: "COLD STORAGE CUSTODIAN", channel: "email", delayMin: 240, notified: false },
    ];
  }

  function seedQuarantine(): QuarantineEntry[] {
    return [
      { id: "Q-201", kind: "agent", name: "AG-07 · index", reason: "heartbeat spoof signature", since: "T-02:14", risk: "high", autoRelease: null },
      { id: "Q-202", kind: "certificate", name: "CRT-176 · ledger-clerk", reason: "key compromise — revoked", since: "T-05:40", risk: "critical", autoRelease: null },
      { id: "Q-203", kind: "payload", name: "wasm blob 9f2a…", reason: "unmatched import syscall", since: "T-00:22", risk: "medium", autoRelease: "T+11:38" },
      { id: "Q-204", kind: "session", name: "noise session k41", reason: "replay counter regression", since: "T-01:03", risk: "low", autoRelease: "T+06:12" },
    ];
  }

  function seedWatchdogs(): Watchdog[] {
    const now = Date.now();
    return [
      { id: "WD-01", name: "CONCLAVE LATENCY", intervalMin: 2, lastPat: now - 40_000, patience: 2, escalateTo: "TR-01", fed: true },
      { id: "WD-02", name: "MERKLE ANCHOR DRIFT", intervalMin: 5, lastPat: now - 120_000, patience: 2, escalateTo: "TR-01", fed: true },
      { id: "WD-03", name: "QUORUM PRESENCE", intervalMin: 3, lastPat: now - 210_000, patience: 1, escalateTo: "TR-02", fed: true },
      { id: "WD-04", name: "ENTROPY FLOOR", intervalMin: 10, lastPat: now - 60_000, patience: 3, escalateTo: "TR-02", fed: true },
      { id: "WD-05", name: "EGRESS MIRROR", intervalMin: 30, lastPat: now - 900_000, patience: 1, escalateTo: "TR-03", fed: true },
      { id: "WD-06", name: "STAKE LOCK INTEGRITY", intervalMin: 15, lastPat: now - 300_000, patience: 2, escalateTo: "TR-01", fed: true },
    ];
  }

  function seedSlashCerts(): SlashCert[] {
    return [
      { id: "SC-31", agent: "AG-07 · index", offense: "attested to a block it never executed", evidence: "trace 4d8e… c2", stake: 4200, status: "jailed", votes: { slash: 2, spare: 1 } },
      { id: "SC-32", agent: "AG-15 · relay", offense: "double heartbeat from two regions", evidence: "sig mismatch 7b1f…", stake: 1800, status: "pending", votes: { slash: 1, spare: 1 } },
      { id: "SC-33", agent: "AG-03 · embedding", offense: "consensus equivocation (mild)", evidence: "vote log 91aa…", stake: 2600, status: "pending", votes: { slash: 0, spare: 2 } },
      { id: "SC-34", agent: "AG-22 · attest", offense: "withheld attestation under load", evidence: "gap window T-03:11", stake: 3100, status: "acquitted", votes: { slash: 0, spare: 3 } },
    ];
  }

  function seedAgents(): AgentHB[] {
    const regions = ["EU-NORTH", "EU-WEST", "US-EAST", "US-WEST", "AP-SOUTH", "AP-EAST"];
    return Array.from({ length: 12 }, (_, i) => ({
      id: `AG-${String(i + 1).padStart(2, "0")}`,
      region: regions[i % 6],
      latencyMs: 8 + Math.round(Math.random() * 30),
      misses: i === 6 ? 2 : 0,
      driftMs: Math.round(Math.random() * 40 - 20),
    }));
  }

  function seedAnomalies(): AnomalyRow[] {
    return ANOMALY_TYPES.map((type) => ({
      type,
      cells: SUBSYSTEMS.map(() => (Math.random() < 0.55 ? 0 : Math.random() < 0.6 ? 1 : Math.random() < 0.7 ? 2 : 3)),
    }));
  }

  // ── State ────────────────────────────────────────────────────────────
  let breakers = $state<Breaker[]>(seedBreakers());
  let trustees = $state<Trustee[]>(seedTrustees());
  let quarantine = $state<QuarantineEntry[]>(seedQuarantine());
  let watchdogs = $state<Watchdog[]>(seedWatchdogs());
  let slashCerts = $state<SlashCert[]>(seedSlashCerts());
  let agents = $state<AgentHB[]>(seedAgents());
  let anomalyRows = $state<AnomalyRow[]>(seedAnomalies());
  let metrics = $state<number[]>(Array.from({ length: 24 }, () => 20 + Math.round(Math.random() * 60)));
  let dmsLastCheckIn = $state(Date.now() - 3 * 3600_000);   // 3h ago
  let dmsArmed = $state(false);
  let dmsVerified = $state(false);
  let dmsStatus = $state("");   // raw API status, rendered verbatim
  let dmsBusy = $state(false);
  let armedTrustee = $state(-1);
  let selectedQ = $state<string | null>(null);
  let qFilter = $state<"all" | QuarantineEntry["kind"]>("all");
  let drillRunning = $state(false);
  let acked = $state(0);
  let journal = $state<LogEntry[]>([
    { t: "T+00:00", tone: "info", msg: "sentinel console online — 8 breakers watched" },
    { t: "T+00:02", tone: "warn", msg: "oracle breaker drifting — fail rate 11/1k" },
    { t: "T+00:05", tone: "ok", msg: "dead man's switch disarmed — operator check-in" },
    { t: "T+00:09", tone: "err", msg: "Q-201 isolated — heartbeat spoof signature" },
    { t: "T+00:12", tone: "info", msg: "staking pool sweep — 24,180 HOS bonded" },
    { t: "T+00:15", tone: "warn", msg: "AG-07 missed 2 consecutive heartbeats" },
  ]);
  let seq = 0;

  // ── Journal ──────────────────────────────────────────────────────────
  function log(tone: Tone, msg: string) {
    journal = [{ t: sessionUptimeLabel(), tone, msg }, ...journal].slice(0, 48);
  }

  // ── Derived (declared after dependencies) ────────────────────────────
  const summary = $derived(connectionSummary());
  const openBreakers = $derived(breakers.filter((b) => b.state === "open").length);
  const halfBreakers = $derived(breakers.filter((b) => b.state === "half-open").length);
  const filteredQ = $derived(qFilter === "all" ? quarantine : quarantine.filter((q) => q.kind === qFilter));
  const critQ = $derived(quarantine.filter((q) => q.risk === "critical" || q.risk === "high").length);
  const dmsElapsedMin = $derived((Date.now() - dmsLastCheckIn) / 60000);
  const dmsRemainingPct = $derived(Math.max(0, Math.min(100, 100 - (dmsElapsedMin / DMS_WINDOW_MIN) * 100)));
  const missedAgents = $derived(agents.filter((a) => a.misses > 0).length);
  const pendingSlash = $derived(slashCerts.filter((c) => c.status === "pending"));
  const stakedTotal = $derived(slashCerts.reduce((s, c) => s + c.stake, 0) + 14180);
  const slashedTotal = $derived(slashCerts.filter((c) => c.status === "slashed" || c.status === "jailed")
    .reduce((s, c) => s + c.stake, 0));
  const anomalyHot = $derived(anomalyRows.reduce((n, r) => n + r.cells.filter((c) => c >= 2).length, 0));
  const watchdogOverdue = $derived(watchdogs.filter((w) => {
    const due = (Date.now() - w.lastPat) / 60000 > w.intervalMin;
    return due;
  }).length);
  const dmsTripped = $derived(dmsStatus.toLowerCase() === "tripped");
  const dmsStateText = $derived(dmsStatus ? dmsStatus.toUpperCase() : (dmsArmed ? "ARMED" : "DISARMED"));
  // No watchdog process is deployed: nothing ticks this switch, so it guards
  // nothing while the server is silent. Report the API state, never a guarantee.
  const dmsLabel = $derived.by(() => {
    if (!dmsVerified) return "STATUS UNVERIFIED — awaiting backend confirmation · watchdog not deployed";
    if (dmsTripped) return "tripped — requires re-arm by a containment officer";
    return `${dmsStatus || (dmsArmed ? "armed" : "disarmed")} · watchdog not deployed`;
  });
  const posture = $derived.by(() => {
    if ((dmsVerified && dmsTripped) || openBreakers > 2) return { label: "THREATCON RED", color: "#ef4444" };
    if (openBreakers > 0 || critQ > 0 || anomalyHot > 2) return { label: "THREATCON AMBER", color: "#f59e0b" };
    return { label: "THREATCON GREEN", color: "#22c55e" };
  });
  const metricLabel = $derived(metrics[metrics.length - 1].toFixed(0));
  const ladderStage = $derived.by(() => {
    if (dmsVerified && dmsTripped) {
      return armedTrustee >= trustees.length - 1
        ? { idx: 5, label: "LOCKDOWN", color: "#ef4444" }
        : { idx: 3, label: "ESCALATE", color: "#ef4444" };
    }
    if (pendingSlash.length > 0) return { idx: 4, label: "ADJUDICATE", color: "#f59e0b" };
    if (openBreakers > 0 || quarantine.length > 0) return { idx: 2, label: "CONTAIN", color: "#f59e0b" };
    if (anomalyHot > 0) return { idx: 1, label: "FLAG", color: "#00e5ff" };
    return { idx: 0, label: "WATCH", color: "#22c55e" };
  });

  // ── Breaker actions ──────────────────────────────────────────────────
  function tripBreaker(b: Breaker, reason: string) {
    breakers = breakers.map((x) => x.id === b.id
      ? { ...x, state: "open", lastTrip: sessionUptimeLabel(), spark: [...x.spark.slice(1), x.failRate] }
      : x);
    log("err", `${b.subsystem} breaker TRIPPED — ${reason}`);
  }

  function resetBreaker(b: Breaker) {
    breakers = breakers.map((x) => x.id === b.id ? { ...x, state: "closed", failRate: 0 } : x);
    log("ok", `${b.subsystem} breaker reset — traffic resuming`);
  }

  function halfOpenBreaker(b: Breaker) {
    breakers = breakers.map((x) => x.id === b.id ? { ...x, state: "half-open" } : x);
    log("warn", `${b.subsystem} breaker half-open — probe requests only`);
  }

  // ── Dead man's switch ────────────────────────────────────────────────
  async function readDms(): Promise<void> {
    const d = (await gateway.sentinel.deadMansSwitch()) as Record<string, unknown>;
    const s = (d.dead_mans_switch ?? d) as Record<string, unknown>;
    if (typeof s.last_checkin === "number") dmsLastCheckIn = s.last_checkin * 1000;
    if (typeof s.armed === "boolean") dmsArmed = s.armed;
    dmsStatus = String(s.status ?? s.state ?? "");
    dmsVerified = true;
  }

  function dmsRefusal(e: unknown, what: string): void {
    const msg = e instanceof Error ? e.message : String(e);
    if (/403/.test(msg)) log("err", "Requires containment officer permission");
    else log("err", `${what} refused — ${msg}`);
  }

  // A ping is a check-in, never a trip clear: only re-arm clears a trip.
  async function checkIn(): Promise<void> {
    if (dmsBusy) return;
    dmsBusy = true;
    try {
      await gateway.sentinel.deadMansSwitchPing({});
      await readDms();
      log("ok", "check-in accepted by the gateway");
    } catch (e) { dmsRefusal(e, "check-in"); }
    finally { dmsBusy = false; }
  }

  // Re-arm is the only way out of a trip; containment_override required.
  async function armSwitch(): Promise<void> {
    if (dmsBusy) return;
    dmsBusy = true;
    try {
      await gateway.sentinel.deadMansSwitchRearm({});
      await readDms();
      log("ok", "re-arm accepted — trip cleared by a containment officer");
    } catch (e) { dmsRefusal(e, "re-arm"); }
    finally { dmsBusy = false; }
  }

  // ── Quarantine actions ───────────────────────────────────────────────
  function releaseEntry(q: QuarantineEntry) {
    quarantine = quarantine.filter((x) => x.id !== q.id);
    if (selectedQ === q.id) selectedQ = null;
    log("ok", `${q.id} released from quarantine — ${q.name} cleared`);
  }

  function isolate(kind: QuarantineEntry["kind"], name: string, reason: string, risk: QuarantineEntry["risk"]) {
    seq++;
    const id = `Q-${200 + quarantine.length + seq}`;
    quarantine = [{ id, kind, name, reason, since: sessionUptimeLabel(), risk, autoRelease: null }, ...quarantine];
    log("err", `${id} isolated — ${reason}`);
  }

  // ── Watchdog actions ─────────────────────────────────────────────────
  function petWatchdog(w: Watchdog) {
    watchdogs = watchdogs.map((x) => x.id === w.id ? { ...x, lastPat: Date.now(), fed: true } : x);
    log("info", `${w.name} fed — next due in ${w.intervalMin}m`);
  }

  // ── Slashing votes ───────────────────────────────────────────────────
  function voteSlash(c: SlashCert, spare: boolean) {
    slashCerts = slashCerts.map((x) => {
      if (x.id !== c.id) return x;
      const votes = spare ? { ...x.votes, spare: x.votes.spare + 1 } : { ...x.votes, slash: x.votes.slash + 1 };
      const majority = votes.slash >= 2 ? "slashed" : votes.spare >= 2 ? "acquitted" : x.status;
      return { ...x, votes, status: majority as SlashCert["status"] };
    });
    log(spare ? "info" : "err", `${c.id} vote cast — ${spare ? "SPARE" : "SLASH"} (${c.agent})`);
  }

  // ── Anomaly acknowledge + drill ──────────────────────────────────────
  function ackCell() {
    acked++;
    anomalyRows = anomalyRows.map((r) => ({
      ...r,
      cells: r.cells.map((c) => (c >= 2 && Math.random() < 0.6 ? Math.max(0, c - 1) : c)),
    }));
    log("info", `anomaly cell acknowledged — ${anomalyHot} hot cells remain`);
  }

  function runDrill() {
    if (drillRunning) return;
    drillRunning = true;
    log("warn", "fire drill initiated — sentinel will stage a fake incident");
    const victim = breakers[Math.floor(Math.random() * breakers.length)];
    setTimeout(() => tripBreaker(victim, "scheduled drill"), 900);
    setTimeout(() => {
      const q: QuarantineEntry = {
        id: `Q-DRILL`, kind: "payload", name: "drill artifact",
        reason: "fire drill — staged anomaly", since: sessionUptimeLabel(),
        risk: "medium", autoRelease: "T+00:05",
      };
      quarantine = [q, ...quarantine];
    }, 1600);
    setTimeout(() => {
      const victim2 = breakers.find((b) => b.state === "open");
      if (victim2) resetBreaker(victim2);
      drillRunning = false;
      log("ok", "fire drill complete — systems returned to baseline");
    }, 4200);
  }

  // ── Sim engine ───────────────────────────────────────────────────────
  let loading = $state(true);
  onMount(() => {
    const timers: ReturnType<typeof setInterval>[] = [];
    async function pollReal(): Promise<void> {
      try {
        const q = (await gateway.sentinel.quarantine()) as Record<string, unknown>;
        const qa = (q.quarantined_agents ?? []) as Record<string, unknown>[];
        quarantine = qa.map((a, i) => ({
          id: String(a.agent_id ?? a.id ?? `Q-${i}`), kind: "agent",
          name: String(a.agent_id ?? a.name ?? "agent"), reason: String(a.reason ?? "quarantined"),
          since: String(a.since ?? a.quarantined_at ?? "—"),
          risk: String(a.risk ?? a.severity ?? "medium").toLowerCase() as QuarantineEntry["risk"],
          autoRelease: (a.auto_release as string | null) ?? null,
        }));
      } catch { /* honest SIM seed when the gateway is down */ }
      try {
        const d = (await gateway.sentinel.deadMansSwitch()) as Record<string, unknown>;
        const dms = (d.dead_mans_switch ?? {}) as Record<string, unknown>;
        if (typeof dms.last_checkin === "number") dmsLastCheckIn = dms.last_checkin * 1000;
        if (typeof dms.armed === "boolean") dmsArmed = dms.armed;
        dmsStatus = String(dms.status ?? dms.state ?? "");
        dmsVerified = true;
      } catch { dmsVerified = false; }
    }
    void pollReal().finally(() => { loading = false; });
    timers.push(setInterval(() => { void pollReal(); }, 15000));
    // DMS state is backend-confirmed only (dmsVerified). The watchdog process
    // is not deployed, so no countdown or escalation is implied by this panel.
    return () => timers.forEach(clearInterval);
  });

  // ── Formatters ───────────────────────────────────────────────────────
  function fmt(n: number) { return n.toLocaleString("en-US"); }
  function sparkPts(s: number[]): string {
    const max = Math.max(10, ...s);
    return s.map((v, i) => `${(i / (s.length - 1)) * 100},${30 - (v / max) * 26}`).join(" ");
  }
  function sincePat(w: Watchdog): string {
    const s = Math.floor((Date.now() - w.lastPat) / 1000);
    return s < 60 ? `${s}s ago` : `${Math.floor(s / 60)}m ${s % 60}s ago`;
  }
</script>


<div class="sn-page">
  {#if loading}<div class="m-loading mono" role="status">LINKING TO GATEWAY…</div>{/if}
  <div class="sn-glow" aria-hidden="true"></div>

  <!-- ══ HEADER ══ -->
  <header class="sn-header">
    <div class="sn-badge-row">
      <span class="sn-badge mono" style="border-color:{ACCENT};color:{ACCENT}">IMMUNE SYSTEM</span>
      <span class="sn-chip mono" data-tone={summary.tone}>{summary.isLive ? "LIVE" : "SIM"}</span>
      <span class="sn-chip mono" data-tone="intel">GW {link.gatewayUp ? "UP" : "DOWN"} · {link.latencyMs}ms</span>
      <span class="sn-chip mono" data-tone="proof">{sessionUptimeLabel()}</span>
      <span class="sn-chip mono" data-tone="threat" style="--tc:{posture.color};color:{posture.color};border-color:{posture.color}">{posture.label}</span>
    </div>
    <h1 class="sn-title font-display">SENTINEL</h1>
    <p class="sn-desc">The watcher that never sleeps. Circuit breakers on every subsystem, the dead man's
      switch with a trustee escalation chain, quarantine, anomaly heatmap, watchdogs and the slashing
      court — the escalation ladder from first blip to full lockdown in one console.</p>
    <div class="sn-endpoints mono">
      <span>GET /v1/sentinel/circuit-breaker/status</span><span>POST /v1/sentinel/circuit-breaker/trip</span>
      <span>GET /v1/sentinel/dead-mans-switch</span><span>GET /v1/sentinel/quarantine</span>
      <span>GET /v1/sentinel/anomalies/matrix</span>
    </div>
    <div class="sn-cmdbar">
      <button class="sn-btn mono" style="--bc:#22c55e" onclick={checkIn} type="button">✓ I'M ALIVE</button>
      <button class="sn-btn mono" style="--bc:{ACCENT}" onclick={armSwitch} type="button">⚠ ARM SWITCH</button>
      <button class="sn-btn mono" style="--bc:#f59e0b" class:sn-running={drillRunning} onclick={runDrill} type="button">⚡ FIRE DRILL</button>
      <button class="sn-btn mono" style="--bc:#00e5ff" onclick={ackCell} type="button">✓ ACK ANOMALY</button>
    </div>
  </header>

  <!-- ══ STAT STRIP ══ -->
  <section class="sn-stats">
    <div class="sn-stat"><span class="sn-stat-label mono">BREAKERS</span>
      <span class="sn-stat-val font-display" style="color:{openBreakers ? ACCENT : '#22c55e'}">{openBreakers}<small> OPEN</small></span>
      <span class="sn-stat-sub mono">{halfBreakers} half-open · {breakers.length} watched</span></div>
    <div class="sn-stat"><span class="sn-stat-label mono">QUARANTINED</span>
      <span class="sn-stat-val font-display" style="color:{critQ ? '#f59e0b' : ACCENT}">{quarantine.length}</span>
      <span class="sn-stat-sub mono">{critQ} high/critical risk</span></div>
    <div class="sn-stat"><span class="sn-stat-label mono">DEAD MAN'S SWITCH</span>
      <span class="sn-stat-val font-display" style="color:{!dmsVerified ? '#7aa0d2' : dmsTripped ? '#ef4444' : '#f59e0b'}">{!dmsVerified ? "UNVERIFIED" : dmsTripped ? "TRIPPED" : dmsStateText}</span>
      <span class="sn-stat-sub mono">{dmsLabel}</span></div>
    <div class="sn-stat"><span class="sn-stat-label mono">STAKE AT RISK</span>
      <span class="sn-stat-val font-display" style="color:#a855f7">{fmt(stakedTotal)} <small>HOS</small></span>
      <span class="sn-stat-sub mono">{fmt(slashedTotal)} slashed or jailed</span></div>
  </section>

  <div class="sn-grid">
    <!-- ══ LEFT COLUMN ══ -->
    <div class="sn-col">
      <!-- CIRCUIT BREAKER BOARD -->
      <section class="sn-panel">
        <div class="sn-panel-head"><span class="mono">CIRCUIT BREAKER BOARD</span>
          <span class="mono sn-dim">{breakers.length} SUBSYSTEMS · AUTO-RETRY ON</span></div>
        <div class="sn-breakers">
          {#each breakers as b (b.id)}
            <div class="sn-breaker" class:sn-open={b.state === "open"}>
              <div class="sn-brk-top">
                <span class="sn-brk-name mono">{b.subsystem.toUpperCase()}</span>
                <span class="sn-brk-state mono" style="color:{BREAKER_COLOR[b.state]}">{b.state.toUpperCase()}</span>
              </div>
              <svg viewBox="0 0 100 34" class="sn-brk-spark" aria-hidden="true">
                <line x1="0" y1={30 - (b.threshold / Math.max(10, ...b.spark, b.threshold)) * 26} x2="100"
                      y2={30 - (b.threshold / Math.max(10, ...b.spark, b.threshold)) * 26}
                      stroke="rgba(239,68,68,0.35)" stroke-width="0.6" stroke-dasharray="3 2"/>
                <polyline points={sparkPts(b.spark)} fill="none" stroke={BREAKER_COLOR[b.state]} stroke-width="1.1"/>
              </svg>
              <div class="sn-brk-meta mono">
                <span class="sn-dim">FAIL {b.failRate}/1k</span>
                <span class="sn-dim">TRIP @ {b.threshold}/1k</span>
                <span class="sn-dim">{fmt(b.volume)}/min</span>
              </div>
              {#if b.lastTrip}<div class="sn-brk-trip mono">last trip {b.lastTrip}</div>{/if}
              <div class="sn-brk-actions">
                {#if b.state === "closed"}
                  <button class="sn-btn mono sn-btn-sm" style="--bc:{ACCENT}" onclick={() => tripBreaker(b, "manual trip from console")} type="button">TRIP</button>
                {:else if b.state === "open"}
                  <button class="sn-btn mono sn-btn-sm" style="--bc:#f59e0b" onclick={() => halfOpenBreaker(b)} type="button">HALF-OPEN</button>
                  <button class="sn-btn mono sn-btn-sm" style="--bc:#22c55e" onclick={() => resetBreaker(b)} type="button">RESET</button>
                {:else}
                  <button class="sn-btn mono sn-btn-sm" style="--bc:#22c55e" onclick={() => resetBreaker(b)} type="button">RESET</button>
                {/if}
              </div>
            </div>
          {/each}
        </div>
      </section>

      <!-- DEAD MAN'S SWITCH -->
      <section class="sn-panel">
        <div class="sn-panel-head"><span class="mono">DEAD MAN'S SWITCH</span>
          <span class="mono sn-dim">ARMS AFTER 24H SILENCE</span></div>
        <div class="sn-dms">
          <div class="sn-dms-ring-wrap">
            <svg viewBox="0 0 120 120" class="sn-dms-ring" aria-label="silence budget">
              <circle cx="60" cy="60" r="52" fill="none" stroke="rgba(239,68,68,0.12)" stroke-width="7"/>
              <circle cx="60" cy="60" r="43" fill="rgba(4,8,14,0.65)" stroke="rgba(148,182,226,0.16)" stroke-width="1" stroke-dasharray="2 4"/>
              <circle cx="60" cy="60" r="52" fill="none" stroke={!dmsVerified ? "#7aa0d2" : dmsTripped ? "#ef4444" : "#f59e0b"}
                      stroke-width="6.5" stroke-linecap="round"
                      stroke-dasharray={!dmsVerified ? "4 6" : dmsTripped ? "326.7 326.7" : "18 6"} transform="rotate(-90 60 60)"
                      class:sn-armed={dmsTripped}/>
              <circle cx="60" cy="36" r="2.5" fill={!dmsVerified ? "#7aa0d2" : dmsTripped ? "#ef4444" : "#f59e0b"}/>
              <text x="60" y="57" text-anchor="middle" fill={!dmsVerified ? "#9fb3c8" : dmsTripped ? "#ef4444" : "#f8fafc"} font-size="10.5" font-weight="700" letter-spacing="0.06em" font-family="Orbitron">{!dmsVerified ? "UNVERIFIED" : dmsTripped ? "TRIPPED" : dmsStateText}</text>
              <text x="60" y="71" text-anchor="middle" fill="rgba(168,200,240,0.58)" font-size="4.8" letter-spacing="0.04em" font-family="JetBrains Mono">
                WATCHDOG NOT DEPLOYED</text>
            </svg>
            <button class="sn-btn mono sn-dms-checkin" style="--bc:#22c55e" onclick={checkIn} type="button">✓ I'M ALIVE</button>
          </div>
          <div class="sn-dms-side">
            <div class="sn-dms-readout mono">
              <span class="sn-dim">LAST CHECK-IN</span>
              <span>{sincePat({ id: "", name: "", intervalMin: 0, lastPat: dmsLastCheckIn, patience: 0, escalateTo: "", fed: true })}</span>
              <span class="sn-dim">SWITCH STATE</span>
              <span style="color:{dmsTripped ? '#ef4444' : '#f59e0b'}">{dmsTripped ? "TRIPPED — REQUIRES RE-ARM BY A CONTAINMENT OFFICER" : `${dmsStateText} · watchdog not deployed`}</span>
            </div>
            <div class="sn-trustees">
              {#each trustees as t, i (t.id)}
                <div class="sn-trustee" class:sn-notified={t.notified}>
                  <span class="sn-trustee-idx mono">{i + 1}</span>
                  <div class="sn-trustee-info">
                    <span class="mono">{t.name}</span>
                    <span class="sn-dim mono">{t.channel} · +{t.delayMin}m</span>
                  </div>
                  <span class="sn-trustee-state mono" style="color:{t.notified ? ACCENT : 'rgba(232,236,241,0.35)'}">
                    {t.notified ? "NOTIFIED" : "STANDBY"}</span>
                </div>
              {/each}
            </div>
          </div>
        </div>
      </section>

      <!-- HEARTBEAT GRID -->
      <section class="sn-panel">
        <div class="sn-panel-head"><span class="mono">HEARTBEAT GRID</span>
          <span class="mono sn-dim">{agents.length - missedAgents}/{agents.length} RESPONSIVE</span></div>
        <div class="sn-hb-grid">
          {#each agents as a (a.id)}
            <div class="sn-hb" class:sn-missed={a.misses > 0} title="{a.id} · {a.region}">
              <span class="sn-hb-id mono">{a.id}</span>
              <span class="sn-hb-lat mono">{a.misses > 0 ? `MISS ×${a.misses}` : `${a.latencyMs}ms`}</span>
              <span class="sn-hb-dot" style="background:{a.misses > 0 ? ACCENT : '#22c55e'}"></span>
            </div>
          {/each}
        </div>
        <div class="sn-hb-meta mono sn-dim">drift ±20ms tolerated · 3 consecutive misses → quarantine referral</div>
      </section>
    </div>

    <!-- ══ RIGHT COLUMN ══ -->
    <div class="sn-col">
      <!-- ANOMALY MATRIX -->
      <section class="sn-panel">
        <div class="sn-panel-head"><span class="mono">ANOMALY MATRIX</span>
          <span class="mono sn-dim" style="color:{anomalyHot ? '#f59e0b' : 'inherit'}">{anomalyHot} HOT CELLS · {acked} ACKED THIS SESSION</span></div>
        <div class="sn-matrix">
          <div class="sn-mx-corner"></div>
          {#each SUBSYSTEMS as s}<div class="sn-mx-head mono">{s.slice(0, 4).toUpperCase()}</div>{/each}
          {#each anomalyRows as row (row.type)}
            <div class="sn-mx-head mono">{row.type.toUpperCase()}</div>
            {#each row.cells as c, i (i)}
              <button class="sn-mx-cell" data-int={c} onclick={ackCell} type="button"
                      aria-label="{row.type} × {SUBSYSTEMS[i]} intensity {c}"></button>
            {/each}
          {/each}
        </div>
        <div class="sn-mx-legend mono sn-dim">
          <span class="sn-mx-chip" data-int="0"></span>clear
          <span class="sn-mx-chip" data-int="1"></span>noted
          <span class="sn-mx-chip" data-int="2"></span>suspect
          <span class="sn-mx-chip" data-int="3"></span>critical
        </div>
      </section>

      <!-- QUARANTINE -->
      <section class="sn-panel">
        <div class="sn-panel-head"><span class="mono">QUARANTINE ZONE</span>
          <span class="mono sn-dim">{quarantine.length} ISOLATED</span></div>
        <div class="sn-q-filters">
          {#each ["all", "agent", "certificate", "session", "payload"] as k}
            <button class="sn-q-filter mono" class:sn-on={qFilter === k} onclick={() => (qFilter = k as typeof qFilter)} type="button">{k.toUpperCase()}</button>
          {/each}
          <button class="sn-btn mono sn-btn-sm sn-q-add" style="--bc:{ACCENT}"
                  onclick={() => isolate("agent", `AG-${String(30 + seq).padStart(2, "0")} · probe`, "manual isolation from console", "medium")}
                  type="button">+ ISOLATE</button>
        </div>
        <div class="sn-q-list">
          {#each filteredQ as q (q.id)}
            <div class="sn-q-row" class:sn-sel={selectedQ === q.id} role="button" tabindex="0"
                 onclick={() => (selectedQ = selectedQ === q.id ? null : q.id)}
                 onkeydown={(e) => e.key === "Enter" && (selectedQ = q.id)}>
              <span class="sn-q-risk" style="background:{RISK_COLOR[q.risk]}"></span>
              <div class="sn-q-info">
                <span class="mono">{q.id} · {q.name}</span>
                <span class="sn-dim mono">{q.reason} — since {q.since}</span>
                {#if selectedQ === q.id}
                  <span class="sn-q-detail mono sn-dim">kind {q.kind} · risk {q.risk}{q.autoRelease ? ` · auto-release ${q.autoRelease}` : " · holds until manual release"}</span>
                {/if}
              </div>
              <div class="sn-q-actions">
                <span class="mono sn-q-kind">{q.kind.toUpperCase()}</span>
                <button class="sn-btn mono sn-btn-sm" style="--bc:#22c55e" onclick={(e) => { e.stopPropagation(); releaseEntry(q); }} type="button">RELEASE</button>
              </div>
            </div>
          {:else}
            <div class="sn-empty mono">zone is clear — nothing isolated.</div>
          {/each}
        </div>
      </section>

      <!-- WATCHDOGS -->
      <section class="sn-panel">
        <div class="sn-panel-head"><span class="mono">WATCHDOG CONSOLE</span>
          <span class="mono sn-dim" style="color:{watchdogOverdue ? '#f59e0b' : 'inherit'}">{watchdogOverdue} OVERDUE</span></div>
        <div class="sn-wd-list">
          {#each watchdogs as w (w.id)}
            {@const overdue = (Date.now() - w.lastPat) / 60000 > w.intervalMin}
            <div class="sn-wd" class:sn-wd-overdue={overdue}>
              <div class="sn-wd-info">
                <span class="mono">{w.name}</span>
                <span class="sn-dim mono">every {w.intervalMin}m · patience {w.patience} · escalates to {w.escalateTo}</span>
              </div>
              <div class="sn-wd-bar"><div class="sn-wd-fill" style="width:{Math.min(100, ((Date.now() - w.lastPat) / 60000 / w.intervalMin) * 100)}%"></div></div>
              <span class="sn-wd-last mono">{sincePat(w)}</span>
              <button class="sn-btn mono sn-btn-sm" style="--bc:{overdue ? '#f59e0b' : '#22c55e'}" onclick={() => petWatchdog(w)} type="button">PET</button>
            </div>
          {/each}
        </div>
      </section>
    </div>

    <!-- ══ FULL-WIDTH ROW ══ -->
    <div class="sn-col sn-col-wide">
      <!-- SLASHING COURT + STAKING -->
      <section class="sn-panel">
        <div class="sn-panel-head"><span class="mono">SLASHING COURT · STAKING POOL</span>
          <span class="mono sn-dim">MAJORITY OF 3 SOVEREIGNS · {fmt(stakedTotal)} HOS BONDED</span></div>
        <div class="sn-slash-wrap">
          <div class="sn-slash-list">
            {#each slashCerts as c (c.id)}
              <div class="sn-sc-row" class:sn-sc-pending={c.status === "pending"}>
                <div class="sn-sc-info">
                  <span class="mono">{c.id} · {c.agent}</span>
                  <span class="sn-dim mono">{c.offense} — evidence {c.evidence}</span>
                </div>
                <span class="mono sn-sc-stake">{fmt(c.stake)} HOS</span>
                <div class="sn-sc-votes mono">
                  <span style="color:{ACCENT}">✕ {c.votes.slash}</span>
                  <span style="color:#22c55e">✓ {c.votes.spare}</span>
                </div>
                <span class="mono sn-sc-status" style="color:{SLASH_COLOR[c.status]}">{c.status.toUpperCase()}</span>
                {#if c.status === "pending"}
                  <div class="sn-sc-actions">
                    <button class="sn-btn mono sn-btn-sm" style="--bc:{ACCENT}" onclick={() => voteSlash(c, false)} type="button">SLASH</button>
                    <button class="sn-btn mono sn-btn-sm" style="--bc:#22c55e" onclick={() => voteSlash(c, true)} type="button">SPARE</button>
                  </div>
                {/if}
              </div>
            {/each}
          </div>
          <div class="sn-pool">
            <div class="sn-pool-stat">
              <span class="sn-dim mono">BONDED</span>
              <span class="sn-pool-val font-display">{fmt(stakedTotal)}</span>
              <span class="sn-dim mono">HOS across {slashCerts.length} cases</span>
            </div>
            <div class="sn-pool-stat">
              <span class="sn-dim mono">SLASHED / JAILED</span>
              <span class="sn-pool-val font-display" style="color:{ACCENT}">{fmt(slashedTotal)}</span>
              <span class="sn-dim mono">{((slashedTotal / stakedTotal) * 100).toFixed(1)}% of pool</span>
            </div>
            <div class="sn-pool-stat">
              <span class="sn-dim mono">IMMUNE METRIC</span>
              <span class="sn-pool-val font-display" style="color:#00e5ff">{metricLabel}</span>
              <span class="sn-dim mono">composite threat index</span>
            </div>
            <svg viewBox="0 0 240 40" class="sn-pool-spark" aria-label="threat index history">
              <polyline points={sparkPts(metrics)} fill="none" stroke="#00e5ff" stroke-width="1.2"/>
            </svg>
          </div>
        </div>
      </section>

      <!-- ESCALATION LADDER -->
      <section class="sn-panel">
        <div class="sn-panel-head"><span class="mono">ESCALATION LADDER</span>
          <span class="mono sn-dim">CURRENT STAGE · {ladderStage.label}</span></div>
        <div class="sn-ladder">
          {#each LADDER as step, i (step.id)}
            <div class="sn-rung" class:sn-rung-active={i === ladderStage.idx} class:sn-rung-passed={i < ladderStage.idx}>
              <span class="sn-rung-idx mono">{i + 1}</span>
              <div class="sn-rung-info">
                <span class="mono">{step.label}</span>
                <span class="sn-dim mono">{step.desc}</span>
              </div>
              {#if i < ladderStage.idx}
                <span class="sn-rung-state mono" style="color:rgba(232,236,241,0.3)">PASSED</span>
              {:else if i === ladderStage.idx}
                <span class="sn-rung-state mono" style="color:{ladderStage.color}">● ACTIVE</span>
              {:else}
                <span class="sn-rung-state mono sn-dim">PENDING</span>
              {/if}
              {#if i < LADDER.length - 1}<span class="sn-rung-link" aria-hidden="true"></span>{/if}
            </div>
          {/each}
        </div>
      </section>

      <!-- ISOLATION STATION -->
      <section class="sn-panel">
        <div class="sn-panel-head"><span class="mono">ISOLATION STATION</span>
          <span class="mono sn-dim">ONE-CLICK CONTAINMENT</span></div>
        <div class="sn-iso-grid">
          {#each ISO_PRESETS as p (p.kind)}
            <button class="sn-iso mono" onclick={() => isolate(p.kind, p.name, p.reason, p.risk)} type="button">
              <span class="sn-iso-icon">{@html p.icon}</span>
              <span class="sn-iso-label">{p.label}</span>
              <span class="sn-iso-desc sn-dim">{p.desc}</span>
            </button>
          {/each}
        </div>
        <div class="sn-iso-note mono sn-dim">Isolation is immediate and revocable. Released entities re-enter through full attestation — nothing walks out of quarantine on its own word.</div>
      </section>

      <!-- ESCALATION JOURNAL -->
      <section class="sn-panel">
        <div class="sn-panel-head"><span class="mono">ESCALATION JOURNAL</span>
          <span class="mono sn-dim">{journal.length} EVENTS</span></div>
        <div class="sn-journal mono">
          {#each journal as e (e.t + e.msg)}
            <div class="sn-j-row" data-tone={e.tone}>
              <span class="sn-j-t">{e.t}</span>
              <span class="sn-j-dot"></span>
              <span class="sn-j-msg">{e.msg}</span>
            </div>
          {/each}
        </div>
      </section>
    </div>
  </div>
</div>

<style>
  .sn-page { position: relative; width: 100%; max-width: 1560px; margin: 0 auto; padding: 28px 24px 60px; }
  .sn-glow { position: fixed; top: -220px; right: -180px; width: 640px; height: 640px; border-radius: 50%;
    background: radial-gradient(circle, rgba(239,68,68,0.07), transparent 65%); pointer-events: none; }

  /* ── header ── */
  .sn-header { margin-bottom: 22px; }
  .sn-badge-row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; margin-bottom: 14px; }
  .sn-badge { font-size: 9px; letter-spacing: 0.24em; padding: 4px 10px; border: 1px solid; border-radius: 3px; }
  .sn-chip { font-size: 8.5px; letter-spacing: 0.12em; padding: 3px 9px; border: 1px solid rgba(122,160,210,0.25); border-radius: 20px; color: rgba(232,236,241,0.7); }
  .sn-chip[data-tone="live"] { color: #22c55e; border-color: rgba(34,197,94,0.5); }
  .sn-chip[data-tone="sim"] { color: #f59e0b; border-color: rgba(245,158,11,0.5); }
  .sn-chip[data-tone="intel"] { color: #00e5ff; border-color: rgba(0,229,255,0.4); }
  .sn-chip[data-tone="proof"] { color: #a855f7; border-color: rgba(168,85,247,0.4); }
  .sn-chip[data-tone="threat"] { border-width: 1px; }
  .sn-title { font-size: clamp(38px, 6vw, 62px); font-weight: 800; letter-spacing: 0.08em; color: #ef4444;
    text-shadow: 0 0 34px rgba(239,68,68,0.35); margin-bottom: 8px; }
  .sn-desc { max-width: 720px; color: rgba(232,236,241,0.6); font-size: 12px; margin-bottom: 12px; }
  .sn-endpoints { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 14px; }
  .sn-endpoints span { font-size: 8.5px; letter-spacing: 0.06em; color: rgba(239,68,68,0.75); border: 1px solid rgba(239,68,68,0.22);
    padding: 3px 8px; border-radius: 3px; background: rgba(239,68,68,0.04); }
  .sn-cmdbar { display: flex; gap: 8px; flex-wrap: wrap; }
  .sn-btn { font-size: 9px; letter-spacing: 0.14em; padding: 7px 14px; background: transparent; cursor: pointer;
    border: 1px solid var(--bc, #ef4444); color: var(--bc, #ef4444); border-radius: 4px; transition: all 0.18s ease; }
  .sn-btn:hover { background: var(--bc, #ef4444); color: #020406; box-shadow: 0 0 16px rgba(239,68,68,0.35); }
  .sn-btn-sm { font-size: 8px; padding: 4px 9px; }
  .sn-running { animation: sn-blink 0.7s step-end infinite; }
  @keyframes sn-blink { 50% { opacity: 0.45; } }
  .sn-dim { color: rgba(232,236,241,0.38); }

  /* ── stat strip ── */
  .sn-stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 18px; }
  .sn-stat { background: rgba(255,255,255,0.018); border: 1px solid rgba(122,160,210,0.1); border-radius: 8px; padding: 13px 16px; }
  .sn-stat-label { display: block; font-size: 8px; letter-spacing: 0.22em; color: rgba(232,236,241,0.4); margin-bottom: 5px; }
  .sn-stat-val { font-size: 27px; font-weight: 700; line-height: 1; }
  .sn-stat-val small { font-size: 12px; color: rgba(232,236,241,0.4); }
  .sn-stat-sub { display: block; font-size: 8.5px; color: rgba(232,236,241,0.38); margin-top: 5px; }

  /* ── grid ── */
  .sn-grid { display: grid; grid-template-columns: 1.25fr 1fr; gap: 14px; }
  .sn-col { display: flex; flex-direction: column; gap: 14px; min-width: 0; }
  .sn-col-wide { grid-column: 1 / -1; }
  .sn-panel { background: rgba(255,255,255,0.015); border: 1px solid rgba(122,160,210,0.1); border-radius: 8px; padding: 14px 16px; }
  .sn-panel-head { display: flex; justify-content: space-between; align-items: baseline; gap: 10px;
    font-size: 10px; letter-spacing: 0.18em; color: rgba(232,236,241,0.85); margin-bottom: 12px;
    padding-bottom: 9px; border-bottom: 1px solid rgba(122,160,210,0.1); }
  .sn-panel-head .sn-dim { font-size: 8px; letter-spacing: 0.1em; }
  .sn-empty { font-size: 9.5px; color: rgba(232,236,241,0.3); padding: 14px 0; text-align: center; }

  /* ── breakers ── */
  .sn-breakers { display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; }
  .sn-breaker { border: 1px solid rgba(122,160,210,0.1); border-radius: 6px; padding: 10px 12px; background: rgba(0,0,0,0.18); }
  .sn-breaker.sn-open { border-color: rgba(239,68,68,0.45); box-shadow: 0 0 14px rgba(239,68,68,0.12); }
  .sn-brk-top { display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 6px; }
  .sn-brk-name { font-size: 9.5px; letter-spacing: 0.16em; color: rgba(232,236,241,0.85); }
  .sn-brk-state { font-size: 8px; letter-spacing: 0.14em; }
  .sn-brk-spark { width: 100%; height: 34px; display: block; }
  .sn-brk-meta { display: flex; gap: 10px; flex-wrap: wrap; font-size: 7.5px; margin-top: 5px; }
  .sn-brk-trip { font-size: 7.5px; color: rgba(239,68,68,0.7); margin-top: 3px; }
  .sn-brk-actions { display: flex; gap: 6px; margin-top: 7px; }

  /* ── dead man's switch ── */
  .sn-dms { display: grid; grid-template-columns: 170px 1fr; gap: 16px; align-items: center; }
  .sn-dms-ring-wrap { display: flex; flex-direction: column; align-items: center; gap: 10px; }
  .sn-dms-ring { width: 150px; height: 150px; }
  .sn-dms-ring circle[class] { transition: stroke-dasharray 0.8s ease, stroke 0.4s ease; }
  .sn-armed { animation: sn-pulse 1.1s ease-in-out infinite; }
  @keyframes sn-pulse { 50% { opacity: 0.55; } }
  .sn-dms-checkin { font-size: 10px; padding: 9px 18px; }
  .sn-dms-side { display: flex; flex-direction: column; gap: 12px; min-width: 0; }
  .sn-dms-readout { display: grid; grid-template-columns: auto 1fr; gap: 4px 14px; font-size: 9px; }
  .sn-trustees { display: flex; flex-direction: column; gap: 6px; }
  .sn-trustee { display: flex; align-items: center; gap: 10px; border: 1px solid rgba(122,160,210,0.1);
    border-radius: 5px; padding: 7px 10px; background: rgba(0,0,0,0.15); }
  .sn-trustee.sn-notified { border-color: rgba(239,68,68,0.45); background: rgba(239,68,68,0.05); }
  .sn-trustee-idx { width: 18px; height: 18px; display: grid; place-items: center; font-size: 9px;
    border: 1px solid rgba(122,160,210,0.25); border-radius: 50%; color: rgba(232,236,241,0.6); }
  .sn-trustee-info { display: flex; flex-direction: column; flex: 1; min-width: 0; }
  .sn-trustee-info .mono:first-child { font-size: 9px; letter-spacing: 0.08em; }
  .sn-trustee-info .sn-dim { font-size: 7.5px; }
  .sn-trustee-state { font-size: 7.5px; letter-spacing: 0.14em; }

  /* ── heartbeat grid ── */
  .sn-hb-grid { display: grid; grid-template-columns: repeat(6, 1fr); gap: 7px; }
  .sn-hb { position: relative; display: flex; flex-direction: column; gap: 2px; border: 1px solid rgba(122,160,210,0.1);
    border-radius: 5px; padding: 7px 8px; background: rgba(0,0,0,0.15); }
  .sn-hb.sn-missed { border-color: rgba(239,68,68,0.5); background: rgba(239,68,68,0.05); }
  .sn-hb-id { font-size: 8.5px; color: rgba(232,236,241,0.8); }
  .sn-hb-lat { font-size: 7.5px; color: rgba(232,236,241,0.4); }
  .sn-hb-dot { position: absolute; top: 7px; right: 7px; width: 5px; height: 5px; border-radius: 50%; }
  .sn-hb-meta { font-size: 7.5px; margin-top: 8px; }

  /* ── anomaly matrix ── */
  .sn-matrix { display: grid; grid-template-columns: 62px repeat(6, 1fr); gap: 3px; }
  .sn-mx-head { font-size: 7.5px; letter-spacing: 0.08em; color: rgba(232,236,241,0.45);
    display: grid; place-items: center; padding: 4px 0; }
  .sn-mx-cell { aspect-ratio: 1.6; border-radius: 3px; border: 1px solid rgba(122,160,210,0.08); cursor: pointer; transition: transform 0.12s ease; }
  .sn-mx-cell:hover { transform: scale(1.12); }
  .sn-mx-cell[data-int="0"] { background: rgba(34,197,94,0.05); }
  .sn-mx-cell[data-int="1"] { background: rgba(245,158,11,0.14); border-color: rgba(245,158,11,0.25); }
  .sn-mx-cell[data-int="2"] { background: rgba(245,158,11,0.3); border-color: rgba(245,158,11,0.45); }
  .sn-mx-cell[data-int="3"] { background: rgba(239,68,68,0.45); border-color: rgba(239,68,68,0.7); box-shadow: 0 0 8px rgba(239,68,68,0.3); }
  .sn-mx-legend { display: flex; gap: 6px; align-items: center; font-size: 7.5px; margin-top: 9px; }
  .sn-mx-chip { width: 10px; height: 8px; border-radius: 2px; display: inline-block; margin-left: 8px; }
  .sn-mx-chip[data-int="0"] { background: rgba(34,197,94,0.15); }
  .sn-mx-chip[data-int="1"] { background: rgba(245,158,11,0.25); }
  .sn-mx-chip[data-int="2"] { background: rgba(245,158,11,0.45); }
  .sn-mx-chip[data-int="3"] { background: rgba(239,68,68,0.6); }

  /* ── quarantine ── */
  .sn-q-filters { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; margin-bottom: 10px; }
  .sn-q-filter { font-size: 8px; letter-spacing: 0.12em; padding: 4px 10px; background: transparent; cursor: pointer;
    border: 1px solid rgba(122,160,210,0.18); color: rgba(232,236,241,0.45); border-radius: 20px; }
  .sn-q-filter.sn-on { border-color: #ef4444; color: #ef4444; background: rgba(239,68,68,0.07); }
  .sn-q-add { margin-left: auto; }
  .sn-q-list { display: flex; flex-direction: column; gap: 7px; }
  .sn-q-row { display: flex; gap: 10px; align-items: flex-start; border: 1px solid rgba(122,160,210,0.1);
    border-radius: 6px; padding: 9px 11px; background: rgba(0,0,0,0.15); cursor: pointer; transition: border-color 0.15s ease; }
  .sn-q-row:hover, .sn-q-row.sn-sel { border-color: rgba(239,68,68,0.4); }
  .sn-q-risk { width: 4px; align-self: stretch; border-radius: 2px; }
  .sn-q-info { display: flex; flex-direction: column; gap: 2px; flex: 1; min-width: 0; }
  .sn-q-info .mono:first-child { font-size: 9px; letter-spacing: 0.04em; }
  .sn-q-info .sn-dim { font-size: 7.5px; }
  .sn-q-detail { font-size: 7.5px; }
  .sn-q-actions { display: flex; flex-direction: column; gap: 5px; align-items: flex-end; }
  .sn-q-kind { font-size: 7px; letter-spacing: 0.12em; color: rgba(232,236,241,0.35); }

  /* ── watchdogs ── */
  .sn-wd-list { display: flex; flex-direction: column; gap: 8px; }
  .sn-wd { display: grid; grid-template-columns: 1fr 90px auto auto; gap: 10px; align-items: center;
    border: 1px solid rgba(122,160,210,0.1); border-radius: 6px; padding: 8px 11px; background: rgba(0,0,0,0.15); }
  .sn-wd.sn-wd-overdue { border-color: rgba(245,158,11,0.4); }
  .sn-wd-info { display: flex; flex-direction: column; gap: 1px; min-width: 0; }
  .sn-wd-info .mono:first-child { font-size: 9px; letter-spacing: 0.06em; }
  .sn-wd-info .sn-dim { font-size: 7.5px; }
  .sn-wd-bar { height: 4px; border-radius: 2px; background: rgba(122,160,210,0.1); overflow: hidden; }
  .sn-wd-fill { height: 100%; background: linear-gradient(90deg, #22c55e, #f59e0b); transition: width 0.6s linear; }
  .sn-wd-last { font-size: 7.5px; color: rgba(232,236,241,0.4); }

  /* ── slashing + pool ── */
  .sn-slash-wrap { display: grid; grid-template-columns: 1.7fr 1fr; gap: 16px; }
  .sn-slash-list { display: flex; flex-direction: column; gap: 8px; }
  .sn-sc-row { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; border: 1px solid rgba(122,160,210,0.1);
    border-radius: 6px; padding: 9px 12px; background: rgba(0,0,0,0.15); }
  .sn-sc-row.sn-sc-pending { border-color: rgba(245,158,11,0.35); }
  .sn-sc-info { display: flex; flex-direction: column; gap: 2px; flex: 1; min-width: 200px; }
  .sn-sc-info .mono:first-child { font-size: 9px; }
  .sn-sc-info .sn-dim { font-size: 7.5px; }
  .sn-sc-stake { font-size: 9.5px; color: #a855f7; }
  .sn-sc-votes { display: flex; gap: 8px; font-size: 9px; }
  .sn-sc-status { font-size: 7.5px; letter-spacing: 0.14em; }
  .sn-sc-actions { display: flex; gap: 6px; }
  .sn-pool { display: flex; flex-direction: column; gap: 10px; border: 1px solid rgba(122,160,210,0.1);
    border-radius: 6px; padding: 12px; background: rgba(0,0,0,0.15); }
  .sn-pool-stat { display: flex; flex-direction: column; gap: 1px; }
  .sn-pool-stat .sn-dim { font-size: 7.5px; letter-spacing: 0.16em; }
  .sn-pool-val { font-size: 21px; font-weight: 700; color: #e8ecf1; }
  .sn-pool-spark { width: 100%; height: 40px; margin-top: auto; }

  /* ── escalation ladder ── */
  .sn-ladder { display: grid; grid-template-columns: repeat(6, 1fr); gap: 8px; }
  .sn-rung { position: relative; display: flex; flex-direction: column; gap: 6px; border: 1px solid rgba(122,160,210,0.12);
    border-radius: 6px; padding: 10px 11px; background: rgba(0,0,0,0.15); }
  .sn-rung-active { border-color: rgba(239,68,68,0.55); box-shadow: 0 0 14px rgba(239,68,68,0.14); background: rgba(239,68,68,0.05); }
  .sn-rung-passed { opacity: 0.55; }
  .sn-rung-idx { width: 18px; height: 18px; display: grid; place-items: center; font-size: 9px;
    border: 1px solid rgba(122,160,210,0.25); border-radius: 50%; color: rgba(232,236,241,0.6); }
  .sn-rung-info { display: flex; flex-direction: column; gap: 2px; }
  .sn-rung-info .mono:first-child { font-size: 9px; letter-spacing: 0.14em; color: rgba(232,236,241,0.85); }
  .sn-rung-info .sn-dim { font-size: 7px; line-height: 1.5; }
  .sn-rung-state { font-size: 7px; letter-spacing: 0.12em; }
  .sn-rung-link { position: absolute; right: -8px; top: 50%; width: 8px; height: 1px; background: rgba(122,160,210,0.25); }

  /* ── isolation station ── */
  .sn-iso-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; }
  .sn-iso { display: flex; flex-direction: column; align-items: flex-start; gap: 5px; cursor: pointer;
    border: 1px solid rgba(239,68,68,0.25); border-radius: 6px; padding: 11px 12px; background: rgba(0,0,0,0.15);
    color: rgba(232,236,241,0.8); text-align: left; transition: all 0.15s ease; }
  .sn-iso:hover { border-color: #ef4444; background: rgba(239,68,68,0.08); box-shadow: 0 0 14px rgba(239,68,68,0.15); }
  .sn-iso-icon { font-size: 14px; color: #ef4444; line-height: 1; }
  .sn-iso-label { font-size: 9px; letter-spacing: 0.14em; }
  .sn-iso-desc { font-size: 7.5px; line-height: 1.5; }
  .sn-iso-note { font-size: 7.5px; margin-top: 10px; line-height: 1.6; }

  /* ── journal ── */
  .sn-journal { display: flex; flex-direction: column; max-height: 220px; overflow-y: auto; }
  .sn-j-row { display: flex; gap: 9px; align-items: baseline; font-size: 8.5px; padding: 3.5px 0;
    border-bottom: 1px solid rgba(122,160,210,0.05); }
  .sn-j-t { color: rgba(232,236,241,0.3); flex-shrink: 0; width: 52px; }
  .sn-j-dot { width: 5px; height: 5px; border-radius: 50%; flex-shrink: 0; position: relative; top: -1px; }
  .sn-j-row[data-tone="info"] .sn-j-dot { background: rgba(0,229,255,0.6); }
  .sn-j-row[data-tone="ok"] .sn-j-dot { background: #22c55e; }
  .sn-j-row[data-tone="warn"] .sn-j-dot { background: #f59e0b; }
  .sn-j-row[data-tone="err"] .sn-j-dot { background: #ef4444; box-shadow: 0 0 6px rgba(239,68,68,0.5); }
  .sn-j-msg { color: rgba(232,236,241,0.65); }
  .sn-j-row[data-tone="err"] .sn-j-msg { color: rgba(252,165,165,0.9); }

  /* ── scrollbars / motion ── */
  .sn-journal::-webkit-scrollbar { width: 4px; }
  .sn-journal::-webkit-scrollbar-thumb { background: rgba(239,68,68,0.25); border-radius: 2px; }
  @media (max-width: 1100px) {
    .sn-grid { grid-template-columns: 1fr; }
    .sn-stats { grid-template-columns: repeat(2, 1fr); }
    .sn-slash-wrap { grid-template-columns: 1fr; }
    .sn-dms { grid-template-columns: 1fr; justify-items: center; }
    .sn-dms-side { width: 100%; }
    .sn-ladder { grid-template-columns: repeat(3, 1fr); }
    .sn-rung-link { display: none; }
  }
  @media (max-width: 640px) {
    .sn-breakers { grid-template-columns: 1fr; }
    .sn-hb-grid { grid-template-columns: repeat(3, 1fr); }
    .sn-stats { grid-template-columns: 1fr; }
    .sn-wd { grid-template-columns: 1fr; gap: 6px; }
    .sn-ladder { grid-template-columns: 1fr 1fr; }
    .sn-iso-grid { grid-template-columns: 1fr 1fr; }
  }
  @media (prefers-reduced-motion: reduce) {
    .sn-running, .sn-armed { animation: none; }
    .sn-mx-cell:hover { transform: none; }
  }
  .m-loading { margin: 10px 0; padding: 10px 12px; border: 1px solid rgba(122,160,210,0.2); border-radius: 8px; color: #7aa0d2; font-size: 9px; letter-spacing: 0.14em; background: linear-gradient(90deg, rgba(122,160,210,0.05) 25%, rgba(122,160,210,0.12) 50%, rgba(122,160,210,0.05) 75%); background-size: 200% 100%; animation: m-load-shimmer 1.2s linear infinite; }
  @keyframes m-load-shimmer { to { background-position: -200% 0; } }
</style>
