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
  import { gateway, api } from "../lib/api";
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
  let dmsLastCheckIn = $state(0);   // unknown until the watchdog reports
  let dmsArmed = $state(false);
  let dmsVerified = $state(false);
  let dmsStatus = $state("");   // raw API status, rendered verbatim
  // Real payload fields: armed, tripped, last_pulse_timestamp,
  // silence_duration_seconds, timeout_threshold_seconds. The API reports no
  // watchdog-deployment flag, so liveness is derived from observed pulses only.
  let dmsTrippedRaw = $state<boolean | null>(null);
  let dmsSilence = $state<number | null>(null);
  let dmsThreshold = $state<number | null>(null);
  let dmsPulseSeen = $state(false);
  let dmsBusy = $state(false);
  // Watchdog process state — the only authority for the dead-man panel.
  // Any shape other than the documented one is treated as unreachable.
  interface WdState { tripped: boolean; last_seq: number; last_rearm_seq: number; seconds_since_pulse: number; timeout_s: number }
  let wd = $state<WdState | null>(null);
  let wdUnreachable = $state(true);
  let wdChecked = $state(false);
  async function pullWatchdog(): Promise<void> {
    try {
      const d = (await gateway.sentinel.deadMansSwitchWatchdog()) as Record<string, unknown>;
      const w = d.watchdog as Record<string, unknown> | undefined;
      if (!w || String(w.state ?? "") === "unreachable") { wd = null; wdUnreachable = true; return; }
      const sp = Number(w.seconds_since_pulse), to = Number(w.timeout_s);
      const ls = Number(w.last_seq), lr = Number(w.last_rearm_seq);
      if (typeof w.tripped !== "boolean" || !Number.isFinite(sp) || !Number.isFinite(to) || !Number.isFinite(ls) || !Number.isFinite(lr)) {
        wd = null; wdUnreachable = true; return;
      }
      wd = { tripped: w.tripped, last_seq: ls, last_rearm_seq: lr, seconds_since_pulse: sp, timeout_s: to };
      wdUnreachable = false;
    } catch { wd = null; wdUnreachable = true; }
    finally { wdChecked = true; }
  }
  onMount(() => {
    void pullWatchdog();
    const t = setInterval(() => void pullWatchdog(), 5000);
    return () => clearInterval(t);
  });
  // Dead-man controls require containment_override. Hidden when the signed-in
  // role lacks it; a 403 while visible is reported, never swallowed.
  let canContain = $state(false);
  let permsChecked = $state(false);
  let dmsTimeout = $state("60");
  let dmsAuthorizedBy = $state("");
  let dmsToken = $state("");      // sent once; never stored, logged or prefilled
  let dmsCfgBusy = $state(false);
  let dmsCfgMsg = $state("");
  let dmsCfgTone = $state<"ok" | "err" | "warn">("ok");
  const dmsTimeoutValid = $derived.by(() => {
    const n = Number(dmsTimeout);
    return Number.isFinite(n) && n >= 10 && n <= 3600;
  });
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
  // The watchdog process is the sole authority. The in-process switch's
  // "armed" flag proves nothing is protecting the node and is never rendered.
  const wdKnown = $derived(wdChecked && !wdUnreachable && wd !== null);
  const dmsTripped = $derived(wdKnown && wd!.tripped);
  const pulseStale = $derived(wdKnown && wd!.seconds_since_pulse > wd!.timeout_s);
  const pulseAge = $derived(wdKnown ? wd!.seconds_since_pulse : null);
  // A pulse proves the sender ran. It never proves the switch will act.
  const pulseLabel = $derived.by(() => {
    if (!wdKnown) return "WATCHDOG UNREACHABLE: state unknown";
    if (wd!.tripped) return "TRIPPED: requires officer re-arm";
    if (wd!.seconds_since_pulse > wd!.timeout_s) return "PULSE OVERDUE";
    return `PULSE SEEN · ${wd!.seconds_since_pulse.toFixed(1)} s ago`;
  });
  const pulseColor = $derived(!wdKnown ? "#7aa0d2" : wd!.tripped ? "#ef4444" : pulseStale ? "#f59e0b" : "#67e8f9");
  const pulseTone = $derived(!wdKnown ? "unknown" : wd!.tripped ? "tripped" : pulseStale ? "overdue" : "seen");
  const dmsSilencePct = $derived(
    wdKnown && wd!.timeout_s > 0
      ? Math.min(100, Math.max(0, (wd!.seconds_since_pulse / wd!.timeout_s) * 100))
      : null
  );
  const dmsStateText = $derived(!wdKnown ? "UNKNOWN" : wd!.tripped ? "TRIPPED" : pulseStale ? "OVERDUE" : "PULSE SEEN");
  const dmsLabel = $derived(pulseLabel);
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
  function applyDms(s: Record<string, unknown>): void {
    const pulse = Number(s.last_pulse_timestamp ?? s.last_checkin ?? 0);
    dmsPulseSeen = Number.isFinite(pulse) && pulse > 0;
    if (dmsPulseSeen) dmsLastCheckIn = pulse * 1000;
    if (typeof s.armed === "boolean") dmsArmed = s.armed;
    dmsTrippedRaw = typeof s.tripped === "boolean" ? s.tripped : null;
    const sil = Number(s.silence_duration_seconds);
    const thr = Number(s.timeout_threshold_seconds);
    dmsSilence = Number.isFinite(sil) ? sil : null;
    dmsThreshold = Number.isFinite(thr) ? thr : null;
    dmsStatus = String(s.status ?? s.state ?? "");
    dmsVerified = true;
  }

  async function readDms(): Promise<void> {
    const d = (await gateway.sentinel.deadMansSwitch()) as Record<string, unknown>;
    applyDms((d.dead_mans_switch ?? d) as Record<string, unknown>);
  }

  async function loadPermissions(): Promise<void> {
    try {
      const p = (await api.request<Record<string, unknown>>("/v1/auth/permissions")) as Record<string, unknown>;
      const list = (p.effective_permissions ?? []) as unknown[];
      canContain = Array.isArray(list) && list.includes("containment_override");
    } catch { canContain = false; }
    finally { permsChecked = true; }
  }

  onMount(() => { void loadPermissions(); });

  async function configureDms(): Promise<void> {
    if (!dmsTimeoutValid || dmsCfgBusy || !dmsToken || !dmsAuthorizedBy.trim()) return;
    dmsCfgBusy = true; dmsCfgMsg = "";
    const token = dmsToken;
    dmsToken = "";
    try {
      await gateway.sentinel.deadMansSwitchConfigure({
        timeout_seconds: Number(dmsTimeout),
        authorized_by: dmsAuthorizedBy.trim(),
        authorization_token: token,
      });
      dmsCfgTone = "ok"; dmsCfgMsg = "configuration accepted";
      await readDms();
    } catch (e) {
      const msg = e instanceof Error ? e.message : String(e);
      if (/403/.test(msg)) {
        dmsCfgTone = "err";
        dmsCfgMsg = canContain ? "invalid authorization token" : "Requires containment officer permission";
      } else if (/503/.test(msg)) {
        dmsCfgTone = "warn"; dmsCfgMsg = "reconfiguration disabled: secret not set";
      } else if (/422/.test(msg)) {
        dmsCfgTone = "err"; dmsCfgMsg = "timeout must be between 10 and 3600 seconds";
      } else { dmsCfgTone = "err"; dmsCfgMsg = msg; }
    } finally { dmsCfgBusy = false; }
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
        applyDms((d.dead_mans_switch ?? {}) as Record<string, unknown>);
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
      <button class="sn-btn mono" style="--bc:#22c55e" disabled={dmsBusy} onclick={checkIn} type="button">{dmsBusy ? "PINGING…" : "✓ I'M ALIVE"}</button>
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
          <span class="mono sn-dim" style="color:{pulseColor}">{pulseLabel} · WATCHDOG STATUS NOT REPORTED</span></div>
        <div class="sn-dms">
          <div class="sn-dms-ring-wrap">
            <svg viewBox="0 0 120 120" class="sn-dms-ring" aria-label="dead man switch telemetry dial">
              <line x1="60" y1="2" x2="60" y2="6" stroke="rgba(148,182,226,0.45)" stroke-width="1.2"/>
              <line x1="118" y1="60" x2="114" y2="60" stroke="rgba(148,182,226,0.45)" stroke-width="1.2"/>
              <line x1="60" y1="118" x2="60" y2="114" stroke="rgba(148,182,226,0.45)" stroke-width="1.2"/>
              <line x1="2" y1="60" x2="6" y2="60" stroke="rgba(148,182,226,0.45)" stroke-width="1.2"/>
              <circle cx="60" cy="60" r="52" fill="none" stroke="rgba(148,182,226,0.12)" stroke-width="6.5"/>
              <circle cx="60" cy="60" r="46" fill="none" stroke="rgba(148,182,226,0.08)" stroke-width="2.2"/>
              {#if dmsSilencePct !== null}
                <circle cx="60" cy="60" r="46" fill="none" stroke={pulseColor} stroke-width="2.2"
                        stroke-linecap="round"
                        stroke-dasharray="{`${(dmsSilencePct / 100) * 289.03} 289.03`}"
                        transform="rotate(-90 60 60)" opacity="0.85"/>
              {/if}
              <circle cx="60" cy="60" r="41" fill="rgba(3,6,11,0.82)" stroke="rgba(148,182,226,0.18)" stroke-width="1" stroke-dasharray="2 3.5"/>
              <circle cx="60" cy="60" r="52" fill="none" stroke={pulseColor}
                      stroke-width="6.5" stroke-linecap="round"
                      stroke-dasharray={!wdKnown ? "4 6" : dmsTripped ? "326.7 326.7" : pulseStale ? "10 5" : "18 6"} transform="rotate(-90 60 60)"
                      class:sn-armed={dmsTripped} class:sn-wd-overdue={pulseStale}/>
              <circle cx="60" cy="34" r="5.5" fill={pulseColor} opacity="0.2"/>
              <circle cx="60" cy="34" r="2.4" fill={pulseColor}/>
              <text x="60" y="56" text-anchor="middle" fill={!wdKnown ? "#9fb3c8" : dmsTripped ? "#ef4444" : "#f8fafc"} font-size="10.2" font-weight="700" letter-spacing="0.06em" font-family="Orbitron">{!wdKnown ? "UNKNOWN" : dmsTripped ? "TRIPPED" : dmsStateText}</text>
              <line x1="33" y1="61.5" x2="87" y2="61.5" stroke="rgba(148,182,226,0.18)" stroke-width="0.8"/>
              <text x="60" y="71" text-anchor="middle" fill={pulseColor} font-size="4.7" font-weight="700" letter-spacing="0.05em" font-family="JetBrains Mono">
                {pulseLabel}</text>
            </svg>
            {#if permsChecked && canContain}
              <button class="sn-btn mono sn-dms-checkin" style="--bc:#22c55e" disabled={dmsBusy} onclick={checkIn} type="button">{dmsBusy ? "PINGING…" : "✓ I'M ALIVE"}</button>
            {/if}
          </div>
          <div class="sn-dms-side">
            <div class="sn-dms-readout mono">
              <span class="sn-dim">PULSE AGE</span>
              <span class="sn-num">{wdKnown ? `${wd!.seconds_since_pulse.toFixed(1)}s` : "—"}</span>
              <span class="sn-dim">TIMEOUT</span>
              <span class="sn-num">{wdKnown ? `${wd!.timeout_s.toFixed(0)}s` : "—"}</span>
              <span class="sn-dim">HEADROOM</span>
              <span class="sn-num" class:sn-wd-neg={wdKnown && pulseStale}>{wdKnown ? `${(wd!.timeout_s - wd!.seconds_since_pulse).toFixed(1)}s` : "—"}</span>
              <span class="sn-dim">SILENCE RATIO</span>
              <span class="sn-dms-ratio">
                <span class="sn-dms-meter" aria-hidden="true"><span class="sn-dms-meter-fill" style="width:{dmsSilencePct ?? 0}%;background:{pulseColor}"></span></span>
                <span class="sn-num">{dmsSilencePct !== null ? `${dmsSilencePct.toFixed(0)}%` : "—"}</span>
              </span>
              <span class="sn-dim">SWITCH STATE</span>
              <span class="sn-wd-state" data-tone={pulseTone}>{pulseLabel}</span>
            </div>
            <div class="sn-wd-ledger mono" data-tone={pulseTone}>
              <span class="sn-wd-dot" aria-hidden="true"></span>
              <span class="sn-wd-cell"><span class="sn-dim">SEQ</span><span class="sn-num">{wdKnown ? wd!.last_seq : "—"}</span></span>
              <span class="sn-wd-sep" aria-hidden="true"></span>
              <span class="sn-wd-cell"><span class="sn-dim">RE-ARM SEQ</span><span class="sn-num">{wdKnown ? wd!.last_rearm_seq : "—"}</span></span>
              <span class="sn-wd-sep" aria-hidden="true"></span>
              <span class="sn-wd-cell"><span class="sn-dim">SOURCE</span><span class="sn-num">{wdKnown ? "watchdog" : "unreachable"}</span></span>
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
        {#if permsChecked && canContain}
          <div class="sn-dms-cfg">
            <div class="sn-dms-cfg-head mono">CONFIGURE · CONTAINMENT OFFICER</div>
            <div class="sn-dms-cfg-row">
              <label class="sn-dim mono" for="dms-timeout">TIMEOUT 10–3600s</label>
              <input id="dms-timeout" class="sn-input mono" type="number" min="10" max="3600" step="1"
                     bind:value={dmsTimeout} aria-label="timeout in seconds" />
              <label class="sn-dim mono" for="dms-by">AUTHORIZED BY</label>
              <input id="dms-by" class="sn-input mono" type="text" autocomplete="off"
                     bind:value={dmsAuthorizedBy} placeholder="operator id" aria-label="authorizing operator identity" />
              <label class="sn-dim mono" for="dms-token">AUTH TOKEN</label>
              <input id="dms-token" class="sn-input mono" type="password" autocomplete="off"
                     bind:value={dmsToken} placeholder="never stored" aria-label="authorization token" />
              <button class="sn-btn mono" style="--bc:#f59e0b" type="button"
                      disabled={!dmsTimeoutValid || dmsCfgBusy || !dmsToken || !dmsAuthorizedBy.trim()}
                      onclick={() => void configureDms()}>{dmsCfgBusy ? "SENDING…" : "CONFIGURE"}</button>
            </div>
            {#if !dmsTimeoutValid}
              <div class="sn-dms-cfg-msg mono" data-tone="err">timeout must be between 10 and 3600 seconds</div>
            {/if}
            {#if dmsCfgMsg}
              <div class="sn-dms-cfg-msg mono" data-tone={dmsCfgTone}>{dmsCfgMsg}</div>
            {/if}
            <div class="sn-dms-cfg-note mono sn-dim">A trip is cleared only by re-arm — a pulse never clears it. The token is sent once and never stored, logged or prefilled.</div>
          </div>
        {:else if permsChecked}
          <div class="sn-dms-cfg-note mono sn-dim">Dead-man controls require containment officer permission.</div>
        {/if}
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
  /* ═══ SENTINEL — Milled-Obsidian Tactical Containment Stylesheet ═══ */
  .sn-page {
    position: relative;
    width: 100%;
    max-width: 1560px;
    margin: 0 auto;
    padding: clamp(20px, 2.8vh, 30px) clamp(16px, 3vw, 32px) 68px;
    color: #e8ecf1;
    z-index: 0;
  }

  .sn-glow {
    position: fixed;
    top: -220px;
    right: -180px;
    width: 680px;
    height: 680px;
    border-radius: 50%;
    background:
      radial-gradient(circle, rgba(239, 68, 68, 0.085), rgba(168, 85, 247, 0.035) 45%, transparent 68%);
    pointer-events: none;
    z-index: -1;
  }

  /* ── tactical HUD header ── */
  .sn-header {
    position: relative;
    margin-bottom: 20px;
    padding: 22px 24px;
    border-radius: 22px;
    border: 1px solid rgba(239, 68, 68, 0.26);
    background:
      linear-gradient(rgba(239, 68, 68, 0.62), rgba(239, 68, 68, 0.62)) 10px 10px / 10px 1.5px no-repeat,
      linear-gradient(rgba(239, 68, 68, 0.62), rgba(239, 68, 68, 0.62)) 10px 10px / 1.5px 10px no-repeat,
      linear-gradient(rgba(239, 68, 68, 0.62), rgba(239, 68, 68, 0.62)) calc(100% - 10px) 10px / 10px 1.5px no-repeat,
      linear-gradient(rgba(239, 68, 68, 0.62), rgba(239, 68, 68, 0.62)) calc(100% - 10px) 10px / 1.5px 10px no-repeat,
      linear-gradient(rgba(239, 68, 68, 0.62), rgba(239, 68, 68, 0.62)) 10px calc(100% - 10px) / 10px 1.5px no-repeat,
      linear-gradient(rgba(239, 68, 68, 0.62), rgba(239, 68, 68, 0.62)) 10px calc(100% - 10px) / 1.5px 10px no-repeat,
      linear-gradient(rgba(239, 68, 68, 0.62), rgba(239, 68, 68, 0.62)) calc(100% - 10px) calc(100% - 10px) / 10px 1.5px no-repeat,
      linear-gradient(rgba(239, 68, 68, 0.62), rgba(239, 68, 68, 0.62)) calc(100% - 10px) calc(100% - 10px) / 1.5px 10px no-repeat,
      radial-gradient(60% 85% at 12% 0%, rgba(239, 68, 68, 0.11), transparent 72%),
      linear-gradient(168deg, rgba(18, 14, 24, 0.9), rgba(5, 8, 14, 0.98));
    backdrop-filter: blur(18px);
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.11),
      inset 0 0 42px rgba(0, 0, 0, 0.42),
      0 22px 54px rgba(0, 0, 0, 0.52);
  }

  .sn-header::before {
    content: "";
    position: absolute;
    top: 0;
    left: 24px;
    right: 24px;
    height: 1.5px;
    background: linear-gradient(90deg, transparent, #ef4444, #f59e0b, #00e5ff, transparent);
    opacity: 0.85;
  }

  .sn-badge-row {
    display: flex;
    gap: 8px;
    align-items: center;
    flex-wrap: wrap;
    margin-bottom: 14px;
  }

  .sn-badge {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 8.5px;
    font-weight: 700;
    letter-spacing: 0.24em;
    padding: 4.5px 11px;
    border: 1px solid;
    border-radius: 999px;
    background: rgba(239, 68, 68, 0.08);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.08);
  }

  .sn-badge::before {
    content: "";
    width: 5px;
    height: 5px;
    border-radius: 50%;
    background: currentColor;
    box-shadow: 0 0 7px currentColor;
  }

  .sn-chip {
    font-size: 8px;
    font-weight: 700;
    letter-spacing: 0.14em;
    padding: 4px 10px;
    border: 1px solid rgba(122, 160, 210, 0.24);
    border-radius: 999px;
    background: rgba(3, 6, 11, 0.78);
    color: rgba(232, 236, 241, 0.78);
    font-variant-numeric: tabular-nums;
  }

  .sn-chip[data-tone="live"] {
    color: #4ade80;
    border-color: rgba(34, 197, 94, 0.48);
    background: rgba(34, 197, 94, 0.09);
  }

  .sn-chip[data-tone="sim"] {
    color: #fbbf24;
    border-color: rgba(245, 158, 11, 0.48);
    background: rgba(245, 158, 11, 0.09);
  }

  .sn-chip[data-tone="intel"] {
    color: #67e8f9;
    border-color: rgba(0, 229, 255, 0.4);
    background: rgba(0, 229, 255, 0.07);
  }

  .sn-chip[data-tone="proof"] {
    color: #d8b4fe;
    border-color: rgba(168, 85, 247, 0.4);
    background: rgba(168, 85, 247, 0.08);
  }

  .sn-chip[data-tone="threat"] {
    border-width: 1px;
    background: rgba(4, 8, 14, 0.88);
  }

  .sn-title {
    font-size: clamp(34px, 5.2vw, 56px);
    font-weight: 800;
    letter-spacing: 0.08em;
    line-height: 1.04;
    background: linear-gradient(92deg, #fef2f2, #f87171 42%, #ef4444 75%, #fbbf24);
    -webkit-background-clip: text;
    background-clip: text;
    -webkit-text-fill-color: transparent;
    text-shadow: 0 0 34px rgba(239, 68, 68, 0.25);
    margin: 0 0 8px;
  }

  .sn-desc {
    max-width: 72ch;
    color: #9aa7b8;
    font-size: 12.5px;
    line-height: 1.6;
    margin: 0 0 14px;
  }

  .sn-endpoints {
    display: flex;
    gap: 7px;
    flex-wrap: wrap;
    margin-bottom: 16px;
  }

  .sn-endpoints span {
    font-size: 8px;
    letter-spacing: 0.08em;
    color: rgba(252, 165, 165, 0.82);
    border: 1px solid rgba(239, 68, 68, 0.22);
    padding: 3.5px 9px;
    border-radius: 6px;
    background: rgba(2, 4, 8, 0.72);
  }

  .sn-cmdbar {
    display: flex;
    gap: 9px;
    flex-wrap: wrap;
  }

  .sn-btn {
    font-size: 8.5px;
    font-weight: 700;
    letter-spacing: 0.15em;
    padding: 8px 15px;
    background: color-mix(in srgb, var(--bc, #ef4444) 8%, rgba(4, 8, 14, 0.88));
    cursor: pointer;
    border: 1px solid color-mix(in srgb, var(--bc, #ef4444) 55%, transparent);
    color: var(--bc, #ef4444);
    border-radius: 9px;
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.08),
      inset 0 -1px 0 rgba(0, 0, 0, 0.48);
    transition: border-color 0.18s ease, background 0.18s ease, color 0.18s ease, box-shadow 0.18s ease, transform 0.14s ease;
  }

  .sn-btn:hover:not(:disabled),
  .sn-btn:focus-visible:not(:disabled) {
    outline: none;
    background: var(--bc, #ef4444);
    border-color: var(--bc, #ef4444);
    color: #03060a;
    box-shadow: 0 0 18px color-mix(in srgb, var(--bc, #ef4444) 42%, transparent);
    transform: translateY(-1px);
  }

  .sn-btn:active:not(:disabled) {
    transform: translateY(1px) scale(0.985);
  }

  .sn-btn:disabled {
    opacity: 0.45;
    cursor: wait;
  }

  .sn-btn-sm {
    font-size: 7.5px;
    padding: 4.5px 10px;
    border-radius: 7px;
  }

  .sn-running {
    animation: sn-blink 0.7s step-end infinite;
  }

  @keyframes sn-blink {
    50% { opacity: 0.45; }
  }

  .sn-dim {
    color: rgba(148, 182, 226, 0.56);
  }

  /* ── telemetry stat strip ── */
  .sn-stats {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 12px;
    margin-bottom: 18px;
  }

  .sn-stat {
    position: relative;
    background:
      radial-gradient(85% 65% at 0% 0%, rgba(103, 232, 249, 0.05), transparent 70%),
      linear-gradient(168deg, rgba(13, 21, 34, 0.86), rgba(5, 9, 15, 0.96));
    border: 1px solid rgba(122, 160, 210, 0.16);
    border-radius: 15px;
    padding: 15px 18px;
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.08),
      0 12px 30px rgba(0, 0, 0, 0.38);
    transition: border-color 0.2s ease, transform 0.2s ease;
  }

  .sn-stat:hover {
    border-color: rgba(103, 232, 249, 0.34);
    transform: translateY(-1px);
  }

  .sn-stat-label {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 7.5px;
    font-weight: 700;
    letter-spacing: 0.22em;
    color: rgba(148, 182, 226, 0.62);
    margin-bottom: 7px;
  }

  .sn-stat-label::before {
    content: "◈";
    font-size: 8px;
    color: #67e8f9;
    opacity: 0.8;
  }

  .sn-stat-val {
    display: block;
    font-size: 26px;
    font-weight: 700;
    line-height: 1.05;
    font-variant-numeric: tabular-nums;
  }

  .sn-stat-val small {
    font-size: 11px;
    color: rgba(148, 182, 226, 0.52);
    margin-left: 2px;
  }

  .sn-stat-sub {
    display: block;
    font-size: 8px;
    letter-spacing: 0.06em;
    color: rgba(148, 182, 226, 0.56);
    margin-top: 6px;
  }

  /* ── two-column containment grid ── */
  .sn-grid {
    display: grid;
    grid-template-columns: 1.25fr 1fr;
    gap: 16px;
  }

  .sn-col {
    display: flex;
    flex-direction: column;
    gap: 16px;
    min-width: 0;
  }

  .sn-col-wide {
    grid-column: 1 / -1;
  }

  .sn-panel {
    position: relative;
    background:
      linear-gradient(rgba(103, 232, 249, 0.42), rgba(103, 232, 249, 0.42)) 8px 8px / 8px 1px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.42), rgba(103, 232, 249, 0.42)) 8px 8px / 1px 8px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.42), rgba(103, 232, 249, 0.42)) calc(100% - 8px) calc(100% - 8px) / 8px 1px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.42), rgba(103, 232, 249, 0.42)) calc(100% - 8px) calc(100% - 8px) / 1px 8px no-repeat,
      linear-gradient(168deg, rgba(13, 21, 34, 0.86), rgba(5, 9, 15, 0.96));
    border: 1px solid rgba(122, 160, 210, 0.16);
    border-radius: 18px;
    padding: 18px 20px;
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.08),
      inset 0 0 36px rgba(0, 0, 0, 0.34),
      0 16px 40px rgba(0, 0, 0, 0.42);
    backdrop-filter: blur(14px);
  }

  .sn-panel-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    font-size: 9.5px;
    font-weight: 700;
    letter-spacing: 0.2em;
    color: #f1f5f9;
    margin-bottom: 14px;
    padding-bottom: 10px;
    border-bottom: 1px solid rgba(122, 160, 210, 0.12);
  }

  .sn-panel-head > span:first-child {
    display: inline-flex;
    align-items: center;
    gap: 7px;
  }

  .sn-panel-head > span:first-child::before {
    content: "◈";
    font-size: 9px;
    color: #67e8f9;
  }

  .sn-panel-head .sn-dim {
    font-size: 7.5px;
    font-weight: 600;
    letter-spacing: 0.12em;
  }

  .sn-empty {
    font-size: 9.5px;
    letter-spacing: 0.1em;
    color: rgba(148, 182, 226, 0.52);
    padding: 18px 12px;
    border-radius: 10px;
    border: 1px dashed rgba(122, 160, 210, 0.18);
    background: rgba(2, 4, 8, 0.55);
    text-align: center;
  }

  /* ── circuit breaker board ── */
  .sn-breakers {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 10px;
  }

  .sn-breaker {
    border: 1px solid rgba(122, 160, 210, 0.15);
    border-left: 2.5px solid rgba(34, 197, 94, 0.48);
    border-radius: 12px;
    padding: 11px 13px;
    background: rgba(3, 6, 11, 0.76);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.04);
    transition: border-color 0.2s ease, box-shadow 0.2s ease;
  }

  .sn-breaker.sn-open {
    border-color: rgba(239, 68, 68, 0.48);
    border-left-color: #ef4444;
    background:
      repeating-linear-gradient(
        -45deg,
        rgba(239, 68, 68, 0.04) 0 4px,
        transparent 4px 10px
      ),
      rgba(24, 9, 13, 0.84);
    box-shadow: 0 0 18px rgba(239, 68, 68, 0.16);
  }

  .sn-brk-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 7px;
  }

  .sn-brk-name {
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 0.16em;
    color: #f1f5f9;
  }

  .sn-brk-state {
    font-size: 7.5px;
    font-weight: 700;
    letter-spacing: 0.15em;
    padding: 2px 7px;
    border-radius: 999px;
    border: 1px solid currentColor;
    background: rgba(2, 4, 8, 0.72);
  }

  .sn-brk-spark {
    width: 100%;
    height: 36px;
    display: block;
    border-radius: 7px;
    border: 1px solid rgba(122, 160, 210, 0.1);
    background:
      repeating-linear-gradient(0deg, rgba(103, 232, 249, 0.03) 0 1px, transparent 1px 12px),
      rgba(2, 4, 8, 0.75);
  }

  .sn-brk-meta {
    display: flex;
    gap: 10px;
    flex-wrap: wrap;
    font-size: 7.5px;
    font-variant-numeric: tabular-nums;
    margin-top: 6px;
  }

  .sn-brk-trip {
    font-size: 7.5px;
    color: #fca5a5;
    margin-top: 4px;
  }

  .sn-brk-actions {
    display: flex;
    gap: 6px;
    margin-top: 8px;
  }

  /* ── dead man's switch ── */
  .sn-dms {
    display: grid;
    grid-template-columns: 174px 1fr;
    gap: 16px;
    align-items: center;
  }

  .sn-dms-ring-wrap {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 10px;
    padding: 12px;
    border-radius: 14px;
    border: 1px solid rgba(122, 160, 210, 0.14);
    background: rgba(2, 4, 8, 0.75);
  }

  .sn-dms-ring {
    width: 148px;
    height: 148px;
  }

  .sn-dms-ring circle[class] {
    transition: stroke-dasharray 0.6s ease, stroke 0.35s ease;
  }

  .sn-armed {
    animation: sn-pulse 1.1s ease-in-out infinite;
  }

  @keyframes sn-pulse {
    50% { opacity: 0.52; }
  }

  .sn-dms-checkin {
    width: 100%;
    font-size: 9px;
    padding: 8px 14px;
  }

  .sn-dms-side {
    display: flex;
    flex-direction: column;
    gap: 12px;
    min-width: 0;
  }

  .sn-dms-readout {
    display: grid;
    grid-template-columns: auto 1fr;
    gap: 6px 14px;
    align-items: center;
    padding: 10px 12px;
    border-radius: 11px;
    border: 1px solid rgba(122, 160, 210, 0.14);
    background: rgba(2, 4, 8, 0.72);
    font-size: 8.5px;
    font-variant-numeric: tabular-nums;
  }

  .sn-trustees {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }

  .sn-trustee {
    display: flex;
    align-items: center;
    gap: 10px;
    border: 1px solid rgba(122, 160, 210, 0.14);
    border-left: 2.5px solid rgba(122, 160, 210, 0.28);
    border-radius: 10px;
    padding: 8px 11px;
    background: rgba(3, 6, 11, 0.72);
    transition: border-color 0.2s ease, background 0.2s ease;
  }

  .sn-trustee.sn-notified {
    border-color: rgba(239, 68, 68, 0.48);
    border-left-color: #ef4444;
    background: rgba(239, 68, 68, 0.08);
  }

  .sn-trustee-idx {
    width: 20px;
    height: 20px;
    display: grid;
    place-items: center;
    font-size: 8.5px;
    font-weight: 700;
    border: 1px solid rgba(103, 232, 249, 0.3);
    border-radius: 50%;
    color: #67e8f9;
    background: rgba(0, 229, 255, 0.07);
    flex-shrink: 0;
  }

  .sn-trustee-info {
    display: flex;
    flex-direction: column;
    flex: 1;
    min-width: 0;
  }

  .sn-trustee-info .mono:first-child {
    font-size: 9px;
    font-weight: 600;
    letter-spacing: 0.08em;
    color: #f1f5f9;
  }

  .sn-trustee-info .sn-dim {
    font-size: 7.5px;
  }

  .sn-trustee-state {
    font-size: 7.5px;
    font-weight: 700;
    letter-spacing: 0.15em;
  }

  /* ── heartbeat grid ── */
  .sn-hb-grid {
    display: grid;
    grid-template-columns: repeat(6, 1fr);
    gap: 7px;
  }

  .sn-hb {
    position: relative;
    display: flex;
    flex-direction: column;
    gap: 3px;
    border: 1px solid rgba(122, 160, 210, 0.14);
    border-radius: 9px;
    padding: 8px 9px;
    background: rgba(3, 6, 11, 0.76);
    font-variant-numeric: tabular-nums;
    transition: border-color 0.2s ease, transform 0.15s ease;
  }

  .sn-hb:hover {
    border-color: rgba(103, 232, 249, 0.38);
    transform: translateY(-1px);
  }

  .sn-hb.sn-missed {
    border-color: rgba(239, 68, 68, 0.52);
    background:
      repeating-linear-gradient(
        -45deg,
        rgba(239, 68, 68, 0.05) 0 3px,
        transparent 3px 8px
      ),
      rgba(28, 10, 14, 0.84);
  }

  .sn-hb-id {
    font-size: 8.5px;
    font-weight: 700;
    color: #f1f5f9;
  }

  .sn-hb-lat {
    font-size: 7.5px;
    color: rgba(148, 182, 226, 0.58);
  }

  .sn-hb.sn-missed .sn-hb-lat {
    color: #fca5a5;
  }

  .sn-hb-dot {
    position: absolute;
    top: 8px;
    right: 8px;
    width: 5.5px;
    height: 5.5px;
    border-radius: 50%;
    box-shadow: 0 0 7px currentColor;
  }

  .sn-hb-meta {
    font-size: 7.5px;
    margin-top: 9px;
  }

  /* ── anomaly matrix ── */
  .sn-matrix {
    display: grid;
    grid-template-columns: 64px repeat(6, 1fr);
    gap: 4px;
    padding: 10px;
    border-radius: 12px;
    border: 1px solid rgba(122, 160, 210, 0.13);
    background: rgba(2, 4, 8, 0.76);
  }

  .sn-mx-head {
    font-size: 7px;
    font-weight: 700;
    letter-spacing: 0.1em;
    color: rgba(148, 182, 226, 0.58);
    display: grid;
    place-items: center;
    padding: 4px 0;
  }

  .sn-mx-cell {
    aspect-ratio: 1.65;
    border-radius: 4px;
    border: 1px solid rgba(122, 160, 210, 0.1);
    cursor: pointer;
    transition: transform 0.12s ease, box-shadow 0.15s ease;
  }

  .sn-mx-cell:hover,
  .sn-mx-cell:focus-visible {
    outline: none;
    transform: scale(1.12);
    z-index: 1;
  }

  .sn-mx-cell[data-int="0"] {
    background: rgba(34, 197, 94, 0.06);
  }

  .sn-mx-cell[data-int="1"] {
    background: rgba(245, 158, 11, 0.16);
    border-color: rgba(245, 158, 11, 0.3);
  }

  .sn-mx-cell[data-int="2"] {
    background: rgba(245, 158, 11, 0.34);
    border-color: rgba(245, 158, 11, 0.52);
  }

  .sn-mx-cell[data-int="3"] {
    background: rgba(239, 68, 68, 0.5);
    border-color: rgba(239, 68, 68, 0.78);
    box-shadow: 0 0 10px rgba(239, 68, 68, 0.36);
  }

  .sn-mx-legend {
    display: flex;
    gap: 6px;
    align-items: center;
    font-size: 7.5px;
    margin-top: 9px;
  }

  .sn-mx-chip {
    width: 11px;
    height: 8px;
    border-radius: 2px;
    border: 1px solid rgba(122, 160, 210, 0.18);
    display: inline-block;
    margin-left: 8px;
  }

  .sn-mx-chip[data-int="0"] { background: rgba(34, 197, 94, 0.16); }
  .sn-mx-chip[data-int="1"] { background: rgba(245, 158, 11, 0.28); }
  .sn-mx-chip[data-int="2"] { background: rgba(245, 158, 11, 0.48); }
  .sn-mx-chip[data-int="3"] { background: rgba(239, 68, 68, 0.65); }

  /* ── quarantine zone ── */
  .sn-q-filters {
    display: flex;
    gap: 6px;
    align-items: center;
    flex-wrap: wrap;
    margin-bottom: 11px;
  }

  .sn-q-filter {
    font-size: 7.5px;
    font-weight: 700;
    letter-spacing: 0.13em;
    padding: 5px 10px;
    background: rgba(3, 6, 11, 0.78);
    cursor: pointer;
    border: 1px solid rgba(122, 160, 210, 0.2);
    color: rgba(148, 182, 226, 0.62);
    border-radius: 999px;
    transition: border-color 0.18s ease, color 0.18s ease, background 0.18s ease;
  }

  .sn-q-filter:hover,
  .sn-q-filter:focus-visible {
    outline: none;
    border-color: rgba(239, 68, 68, 0.45);
    color: #fca5a5;
  }

  .sn-q-filter.sn-on {
    border-color: #ef4444;
    color: #fca5a5;
    background: rgba(239, 68, 68, 0.12);
    box-shadow: 0 0 12px rgba(239, 68, 68, 0.18);
  }

  .sn-q-add {
    margin-left: auto;
  }

  .sn-q-list {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .sn-q-row {
    display: flex;
    gap: 11px;
    align-items: flex-start;
    border: 1px solid rgba(122, 160, 210, 0.14);
    border-radius: 11px;
    padding: 10px 12px;
    background: rgba(3, 6, 11, 0.78);
    cursor: pointer;
    transition: border-color 0.18s ease, transform 0.18s ease, background 0.18s ease;
  }

  .sn-q-row:hover,
  .sn-q-row:focus-visible,
  .sn-q-row.sn-sel {
    outline: none;
    border-color: rgba(239, 68, 68, 0.46);
    background: rgba(12, 10, 18, 0.88);
    transform: translateX(2px);
  }

  .sn-q-risk {
    width: 4px;
    align-self: stretch;
    border-radius: 2px;
    flex-shrink: 0;
  }

  .sn-q-info {
    display: flex;
    flex-direction: column;
    gap: 3px;
    flex: 1;
    min-width: 0;
  }

  .sn-q-info .mono:first-child {
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 0.05em;
    color: #f1f5f9;
  }

  .sn-q-info .sn-dim {
    font-size: 7.5px;
  }

  .sn-q-detail {
    font-size: 7.5px;
    color: #67e8f9;
    margin-top: 2px;
  }

  .sn-q-actions {
    display: flex;
    flex-direction: column;
    gap: 5px;
    align-items: flex-end;
  }

  .sn-q-kind {
    font-size: 7px;
    letter-spacing: 0.14em;
    color: rgba(148, 182, 226, 0.5);
  }

  /* ── watchdogs ── */
  .sn-wd-list {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .sn-wd {
    display: grid;
    grid-template-columns: 1fr 94px auto auto;
    gap: 10px;
    align-items: center;
    border: 1px solid rgba(122, 160, 210, 0.14);
    border-left: 2.5px solid rgba(34, 197, 94, 0.45);
    border-radius: 11px;
    padding: 9px 12px;
    background: rgba(3, 6, 11, 0.78);
    font-variant-numeric: tabular-nums;
  }

  .sn-wd.sn-wd-overdue {
    border-color: rgba(245, 158, 11, 0.46);
    border-left-color: #f59e0b;
    background: rgba(245, 158, 11, 0.06);
  }

  .sn-wd-info {
    display: flex;
    flex-direction: column;
    gap: 2px;
    min-width: 0;
  }

  .sn-wd-info .mono:first-child {
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 0.07em;
    color: #f1f5f9;
  }

  .sn-wd-info .sn-dim {
    font-size: 7.5px;
  }

  .sn-wd-bar {
    height: 5px;
    border-radius: 999px;
    background: rgba(122, 160, 210, 0.14);
    overflow: hidden;
  }

  .sn-wd-fill {
    height: 100%;
    background: linear-gradient(90deg, #22c55e, #f59e0b);
    transition: width 0.6s linear;
  }

  .sn-wd-last {
    font-size: 7.5px;
    color: rgba(148, 182, 226, 0.58);
  }

  /* ── slashing court + staking pool ── */
  .sn-slash-wrap {
    display: grid;
    grid-template-columns: 1.7fr 1fr;
    gap: 16px;
  }

  .sn-slash-list {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .sn-sc-row {
    display: flex;
    align-items: center;
    gap: 12px;
    flex-wrap: wrap;
    border: 1px solid rgba(122, 160, 210, 0.14);
    border-radius: 11px;
    padding: 10px 13px;
    background: rgba(3, 6, 11, 0.78);
    font-variant-numeric: tabular-nums;
  }

  .sn-sc-row.sn-sc-pending {
    border-color: rgba(245, 158, 11, 0.42);
    border-left: 2.5px solid #f59e0b;
  }

  .sn-sc-info {
    display: flex;
    flex-direction: column;
    gap: 2px;
    flex: 1;
    min-width: 200px;
  }

  .sn-sc-info .mono:first-child {
    font-size: 9px;
    font-weight: 700;
    color: #f1f5f9;
  }

  .sn-sc-info .sn-dim {
    font-size: 7.5px;
  }

  .sn-sc-stake {
    font-size: 9.5px;
    font-weight: 700;
    color: #d8b4fe;
    padding: 3px 8px;
    border-radius: 6px;
    border: 1px solid rgba(168, 85, 247, 0.3);
    background: rgba(168, 85, 247, 0.09);
  }

  .sn-sc-votes {
    display: flex;
    gap: 9px;
    font-size: 9px;
    font-weight: 700;
  }

  .sn-sc-status {
    font-size: 7.5px;
    font-weight: 700;
    letter-spacing: 0.15em;
  }

  .sn-sc-actions {
    display: flex;
    gap: 6px;
  }

  .sn-pool {
    display: flex;
    flex-direction: column;
    gap: 11px;
    border: 1px solid rgba(103, 232, 249, 0.18);
    border-radius: 13px;
    padding: 14px 16px;
    background: rgba(2, 4, 8, 0.8);
    font-variant-numeric: tabular-nums;
  }

  .sn-pool-stat {
    display: flex;
    flex-direction: column;
    gap: 2px;
  }

  .sn-pool-stat .sn-dim {
    font-size: 7.5px;
    letter-spacing: 0.16em;
  }

  .sn-pool-val {
    font-size: 21px;
    font-weight: 700;
    color: #f8fafc;
  }

  .sn-pool-spark {
    width: 100%;
    height: 40px;
    margin-top: auto;
    border-radius: 7px;
    border: 1px solid rgba(103, 232, 249, 0.14);
    background: rgba(3, 6, 11, 0.85);
  }

  /* ── escalation ladder ── */
  .sn-ladder {
    display: grid;
    grid-template-columns: repeat(6, 1fr);
    gap: 9px;
  }

  .sn-rung {
    position: relative;
    display: flex;
    flex-direction: column;
    gap: 7px;
    border: 1px solid rgba(122, 160, 210, 0.14);
    border-radius: 12px;
    padding: 11px 12px;
    background: rgba(3, 6, 11, 0.76);
  }

  .sn-rung-active {
    border-color: rgba(239, 68, 68, 0.58);
    box-shadow: 0 0 18px rgba(239, 68, 68, 0.18);
    background:
      repeating-linear-gradient(
        -45deg,
        rgba(239, 68, 68, 0.04) 0 4px,
        transparent 4px 10px
      ),
      rgba(28, 10, 14, 0.84);
  }

  .sn-rung-passed {
    opacity: 0.55;
  }

  .sn-rung-idx {
    width: 20px;
    height: 20px;
    display: grid;
    place-items: center;
    font-size: 8.5px;
    font-weight: 700;
    border: 1px solid rgba(103, 232, 249, 0.32);
    border-radius: 50%;
    color: #67e8f9;
    background: rgba(0, 229, 255, 0.08);
  }

  .sn-rung-active .sn-rung-idx {
    border-color: #ef4444;
    color: #fca5a5;
    background: rgba(239, 68, 68, 0.16);
  }

  .sn-rung-info {
    display: flex;
    flex-direction: column;
    gap: 3px;
  }

  .sn-rung-info .mono:first-child {
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 0.14em;
    color: #f1f5f9;
  }

  .sn-rung-info .sn-dim {
    font-size: 7px;
    line-height: 1.5;
  }

  .sn-rung-state {
    font-size: 7px;
    font-weight: 700;
    letter-spacing: 0.14em;
    margin-top: auto;
  }

  .sn-rung-link {
    position: absolute;
    right: -9px;
    top: 50%;
    width: 9px;
    height: 1px;
    background: rgba(103, 232, 249, 0.35);
  }

  /* ── isolation station ── */
  .sn-iso-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 10px;
  }

  .sn-iso {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: 6px;
    cursor: pointer;
    border: 1px solid rgba(239, 68, 68, 0.28);
    border-radius: 12px;
    padding: 12px 14px;
    background: rgba(3, 6, 11, 0.8);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.05);
    color: #f1f5f9;
    text-align: left;
    transition: border-color 0.18s ease, background 0.18s ease, box-shadow 0.18s ease, transform 0.14s ease;
  }

  .sn-iso:hover,
  .sn-iso:focus-visible {
    outline: none;
    border-color: #ef4444;
    background: rgba(239, 68, 68, 0.1);
    box-shadow: 0 0 18px rgba(239, 68, 68, 0.18);
    transform: translateY(-1.5px);
  }

  .sn-iso:active {
    transform: translateY(1px) scale(0.985);
  }

  .sn-iso-icon {
    font-size: 15px;
    color: #f87171;
    line-height: 1;
  }

  .sn-iso-label {
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 0.15em;
  }

  .sn-iso-desc {
    font-size: 7.5px;
    line-height: 1.5;
  }

  .sn-iso-note {
    font-size: 7.5px;
    margin-top: 11px;
    line-height: 1.6;
  }

  /* ── escalation journal ── */
  .sn-journal {
    display: flex;
    flex-direction: column;
    max-height: 230px;
    overflow-y: auto;
    padding: 6px 10px;
    border-radius: 11px;
    border: 1px solid rgba(122, 160, 210, 0.12);
    background: rgba(2, 4, 8, 0.76);
    font-variant-numeric: tabular-nums;
    scrollbar-width: thin;
    scrollbar-color: rgba(239, 68, 68, 0.35) transparent;
  }

  .sn-journal::-webkit-scrollbar {
    width: 5px;
  }

  .sn-journal::-webkit-scrollbar-thumb {
    background: rgba(239, 68, 68, 0.35);
    border-radius: 999px;
  }

  .sn-j-row {
    display: flex;
    gap: 10px;
    align-items: baseline;
    font-size: 8.5px;
    padding: 5px 2px;
    border-bottom: 1px dashed rgba(122, 160, 210, 0.08);
  }

  .sn-j-row:last-child {
    border-bottom: none;
  }

  .sn-j-t {
    color: rgba(148, 182, 226, 0.48);
    flex-shrink: 0;
    width: 54px;
  }

  .sn-j-dot {
    width: 5.5px;
    height: 5.5px;
    border-radius: 50%;
    flex-shrink: 0;
    position: relative;
    top: -1px;
  }

  .sn-j-row[data-tone="info"] .sn-j-dot { background: #67e8f9; box-shadow: 0 0 6px rgba(103, 232, 249, 0.5); }
  .sn-j-row[data-tone="ok"] .sn-j-dot { background: #22c55e; box-shadow: 0 0 6px rgba(34, 197, 94, 0.5); }
  .sn-j-row[data-tone="warn"] .sn-j-dot { background: #f59e0b; box-shadow: 0 0 6px rgba(245, 158, 11, 0.5); }
  .sn-j-row[data-tone="err"] .sn-j-dot { background: #ef4444; box-shadow: 0 0 7px rgba(239, 68, 68, 0.6); }

  .sn-j-msg {
    color: #cbd5e1;
  }

  .sn-j-row[data-tone="err"] .sn-j-msg {
    color: #fca5a5;
  }

  .m-loading {
    margin: 10px 0 14px;
    padding: 10px 14px;
    border: 1px solid rgba(103, 232, 249, 0.28);
    border-radius: 10px;
    color: #67e8f9;
    font-size: 9px;
    letter-spacing: 0.16em;
    background: linear-gradient(90deg, rgba(0, 229, 255, 0.06) 25%, rgba(0, 229, 255, 0.14) 50%, rgba(0, 229, 255, 0.06) 75%);
    background-size: 200% 100%;
    animation: m-load-shimmer 1.2s linear infinite;
  }

  @keyframes m-load-shimmer {
    to { background-position: -200% 0; }
  }

  /* ── responsive ── */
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
    .sn-running, .sn-armed, .m-loading { animation: none; }
    .sn-mx-cell:hover { transform: none; }
  }
  .sn-dms-readout .sn-num { font-variant-numeric: tabular-nums; color: #c4d0de; }

  /* ── micro-detailing v2: optical reticles, live beacons & silence-ratio meter ── */
  .sn-chip[data-tone="live"],
  .sn-chip[data-tone="sim"] {
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }

  .sn-chip[data-tone="live"]::before,
  .sn-chip[data-tone="sim"]::before {
    content: "";
    width: 5px;
    height: 5px;
    border-radius: 50%;
    background: currentColor;
    box-shadow: 0 0 7px currentColor;
  }

  .sn-stat::before {
    content: "";
    position: absolute;
    top: 0;
    left: 14px;
    right: 14px;
    height: 1px;
    background: linear-gradient(90deg, transparent, rgba(103, 232, 249, 0.42), transparent);
    pointer-events: none;
  }

  .sn-brk-state {
    display: inline-flex;
    align-items: center;
    gap: 5px;
  }

  .sn-brk-state::before {
    content: "";
    width: 4.5px;
    height: 4.5px;
    border-radius: 50%;
    background: currentColor;
    box-shadow: 0 0 6px currentColor;
  }

  .sn-dms-ring-wrap {
    position: relative;
    background:
      linear-gradient(rgba(103, 232, 249, 0.48), rgba(103, 232, 249, 0.48)) 7px 7px / 7px 1px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.48), rgba(103, 232, 249, 0.48)) 7px 7px / 1px 7px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.48), rgba(103, 232, 249, 0.48)) calc(100% - 7px) 7px / 7px 1px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.48), rgba(103, 232, 249, 0.48)) calc(100% - 7px) 7px / 1px 7px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.06), rgba(103, 232, 249, 0.06)) 50% 13px / 1px 148px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.06), rgba(103, 232, 249, 0.06)) 13px 87px / 150px 1px no-repeat,
      rgba(2, 4, 8, 0.84);
  }

  .sn-dms-ratio {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    justify-self: end;
    padding: 0 !important;
    border: none !important;
    background: transparent !important;
  }

  .sn-dms-meter {
    width: 68px;
    height: 5px;
    border-radius: 999px;
    background: rgba(122, 160, 210, 0.16);
    border: 1px solid rgba(122, 160, 210, 0.18);
    overflow: hidden;
    display: inline-block;
  }

  .sn-dms-meter-fill {
    display: block;
    height: 100%;
    border-radius: 999px;
    transition: width 0.4s ease, background 0.3s ease;
  }

  .sn-pool {
    position: relative;
    background:
      linear-gradient(rgba(103, 232, 249, 0.48), rgba(103, 232, 249, 0.48)) calc(100% - 7px) 7px / 7px 1px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.48), rgba(103, 232, 249, 0.48)) calc(100% - 7px) 7px / 1px 7px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.48), rgba(103, 232, 249, 0.48)) calc(100% - 7px) calc(100% - 7px) / 7px 1px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.48), rgba(103, 232, 249, 0.48)) calc(100% - 7px) calc(100% - 7px) / 1px 7px no-repeat,
      rgba(2, 4, 8, 0.86);
  }

  .sn-wd,
  .sn-sc-row {
    transition: border-color 0.18s ease, transform 0.16s ease, background 0.18s ease;
  }

  .sn-wd:hover,
  .sn-sc-row:hover {
    border-color: rgba(103, 232, 249, 0.34);
    transform: translateX(2px);
  }
  /* ── dead-man configure (containment officer only) ── */
  .sn-dms-cfg { margin-top: 14px; padding-top: 12px; border-top: 1px solid rgba(122,160,210,0.12); display: flex; flex-direction: column; gap: 9px; }
  .sn-dms-cfg-head { font-size: 8.5px; letter-spacing: 0.2em; color: #f59e0b; }
  .sn-dms-cfg-row { display: flex; gap: 9px; align-items: center; flex-wrap: wrap; }
  .sn-dms-cfg-row label { font-size: 7.5px; letter-spacing: 0.14em; }
  .sn-input { background: rgba(2,4,6,0.7); border: 1px solid rgba(122,160,210,0.25); border-radius: 5px;
    color: #e8ecf1; font-size: 10px; padding: 7px 10px; outline: none; min-width: 90px; caret-color: #f59e0b;
    transition: border-color 0.18s ease, box-shadow 0.18s ease; }
  .sn-input:hover:not(:focus) { border-color: rgba(122,160,210,0.42); }
  .sn-input:focus { border-color: rgba(245,158,11,0.6); box-shadow: 0 0 0 2px rgba(245,158,11,0.12); }
  .sn-dms-cfg-msg { font-size: 8.5px; letter-spacing: 0.08em; padding: 7px 10px; border-radius: 5px; border: 1px solid; }
  .sn-dms-cfg-msg[data-tone="ok"] { color: #22c55e; border-color: rgba(34,197,94,0.45); background: rgba(34,197,94,0.07); }
  .sn-dms-cfg-msg[data-tone="warn"] { color: #f59e0b; border-color: rgba(245,158,11,0.45); background: rgba(245,158,11,0.07); }
  .sn-dms-cfg-msg[data-tone="err"] { color: #fca5a5; border-color: rgba(239,68,68,0.45); background: rgba(239,68,68,0.07); }
  .sn-dms-cfg-note { font-size: 7.5px; line-height: 1.6; margin-top: 2px; }
  /* ── watchdog readout · micro-detail ───────────────────────────── */
  .sn-wd-state { font-size: 9.4px; letter-spacing: 0.04em; line-height: 1.35; }
  .sn-wd-state[data-tone="seen"] { color: #67e8f9; }
  .sn-wd-state[data-tone="overdue"] { color: #f59e0b; }
  .sn-wd-state[data-tone="tripped"] { color: #ef4444; font-weight: 700; }
  .sn-wd-state[data-tone="unknown"] { color: #7aa0d2; font-style: italic; }
  .sn-wd-neg { color: #f59e0b !important; }
  .sn-wd-overdue { animation: sn-wd-ring 1.9s ease-in-out infinite; }
  @keyframes sn-wd-ring { 0%,100% { opacity: 0.55; } 50% { opacity: 1; } }

  .sn-wd-ledger {
    display: flex; align-items: center; gap: 8px; margin-top: 7px;
    padding: 6px 9px; border-radius: 7px;
    background: linear-gradient(180deg, rgba(12,20,34,0.72), rgba(8,14,26,0.55));
    border: 1px solid rgba(122,160,210,0.16);
    border-left: 2px solid rgba(122,160,210,0.4);
    transition: border-color 220ms ease, box-shadow 220ms ease;
  }
  .sn-wd-ledger[data-tone="seen"] { border-left-color: #67e8f9; box-shadow: inset 0 0 14px rgba(103,232,249,0.06); }
  .sn-wd-ledger[data-tone="overdue"] { border-left-color: #f59e0b; box-shadow: inset 0 0 14px rgba(245,158,11,0.08); }
  .sn-wd-ledger[data-tone="tripped"] { border-left-color: #ef4444; box-shadow: inset 0 0 16px rgba(239,68,68,0.1); }
  .sn-wd-ledger[data-tone="unknown"] { border-left-color: rgba(122,160,210,0.4); border-style: dashed; }
  .sn-wd-ledger:hover { border-color: rgba(122,160,210,0.3); }

  .sn-wd-dot { width: 7px; height: 7px; border-radius: 50%; flex-shrink: 0; background: #7aa0d2; }
  .sn-wd-ledger[data-tone="seen"] .sn-wd-dot { background: #67e8f9; box-shadow: 0 0 7px rgba(103,232,249,0.75); animation: sn-wd-breathe 2.4s ease-in-out infinite; }
  .sn-wd-ledger[data-tone="overdue"] .sn-wd-dot { background: #f59e0b; box-shadow: 0 0 7px rgba(245,158,11,0.7); animation: sn-wd-blink 1.1s steps(1,end) infinite; }
  .sn-wd-ledger[data-tone="tripped"] .sn-wd-dot { background: #ef4444; box-shadow: 0 0 10px rgba(239,68,68,0.9); }
  .sn-wd-ledger[data-tone="unknown"] .sn-wd-dot { background: transparent; border: 1px dashed rgba(122,160,210,0.6); }
  @keyframes sn-wd-breathe { 0%,100% { opacity: 0.5; transform: scale(0.86); } 50% { opacity: 1; transform: scale(1.14); } }
  @keyframes sn-wd-blink { 0%,49% { opacity: 1; } 50%,100% { opacity: 0.25; } }

  .sn-wd-cell { display: flex; flex-direction: column; gap: 1px; min-width: 0; }
  .sn-wd-cell .sn-dim { font-size: 7px; letter-spacing: 0.16em; opacity: 0.75; }
  .sn-wd-cell .sn-num { font-size: 10px; font-variant-numeric: tabular-nums; color: #c4d0de; }
  .sn-wd-sep { width: 1px; height: 18px; background: linear-gradient(180deg, transparent, rgba(122,160,210,0.26), transparent); flex-shrink: 0; }
  @media (prefers-reduced-motion: reduce) {
    .sn-wd-overdue, .sn-wd-ledger[data-tone="seen"] .sn-wd-dot, .sn-wd-ledger[data-tone="overdue"] .sn-wd-dot { animation: none; }
  }
</style>

