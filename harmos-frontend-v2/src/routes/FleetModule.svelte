<script lang="ts">
  import { pal } from "../lib/palette.svelte";
  // ═══════════════════════════════════════════════════════════════════════
  // FLEET MODULE — ORCHESTRATION CONSOLE
  // The fleet commander: agents across regions, task scheduling, canary
  // rollouts, autoscaling, health + circuit breakers, ops journal.
  // Self-contained SIM engine (honest SIM chips). Gateway contract for when
  // the FastAPI backend (:8002) lands — every action maps 1:1 to an endpoint:
  //   GET  /v1/fleet/agents            → agent roster + telemetry
  //   GET  /v1/fleet/agents/{id}       → agent detail + heartbeat trace
  //   POST /v1/fleet/tasks             → submit task {kind, payload, priority}
  //   GET  /v1/fleet/tasks/{id}        → task lifecycle trace
  //   POST /v1/fleet/rollouts          → start rollout {service, strategy, %}
  //   POST /v1/fleet/rollouts/{id}/advance → advance canary stage
  //   POST /v1/fleet/rollouts/{id}/rollback  → abort + rollback
  //   PATCH /v1/fleet/autoscaler       → {min, max, targetLoad}
  //   POST /v1/fleet/agents/{id}/drain → evacuate tasks, stop accepting
  //   POST /v1/fleet/agents/{id}/restart → recycle node
  // ═══════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { link, connectionSummary, deckClock, sessionUptimeLabel } from "../lib/live.svelte";

  // ── Types ────────────────────────────────────────────────────────────
  type AgentStatus = "online" | "degraded" | "draining" | "offline";
  type TaskKind = "inference" | "embedding" | "attest" | "route" | "index" | "relay";
  type TaskStatus = "queued" | "assigned" | "running" | "done" | "failed";
  type Priority = 0 | 1 | 2; // 0=critical 1=standard 2=batch

  interface Agent {
    id: string;
    role: string;
    region: string;
    x: number; y: number;          // position on the fleet map (0-100)
    status: AgentStatus;
    load: number;                  // 0-100
    tasksDone: number;
    tasksActive: number;
    heartbeatMs: number;
    attest: boolean;
    version: string;
    drain: boolean;
    spark: number[];               // load history
    cb: "closed" | "half-open" | "open"; // circuit breaker
    errRate: number;               // errors per 1k
  }

  interface Task {
    id: string;
    kind: TaskKind;
    payload: string;
    priority: Priority;
    status: TaskStatus;
    assignee: string | null;
    progress: number;
    createdAt: number;
    etaMs: number;
  }

  interface Rollout {
    id: string;
    service: string;
    strategy: "canary" | "bluegreen" | "rolling";
    stage: number;                 // 0..stages
    stages: number;
    perStage: number;              // % per stage
    state: "running" | "paused" | "rolled-back" | "complete";
    startedAt: number;
  }

  interface LogEntry {
    t: string;
    tone: "info" | "ok" | "warn" | "err";
    msg: string;
  }

  interface ScaleEvent {
    t: string;
    from: number;
    to: number;
    reason: string;
  }

  // ── Constants ────────────────────────────────────────────────────────
  const ACCENT = $derived(pal("22c55e"));
  const REGIONS = ["EU-NORTH", "EU-WEST", "US-EAST", "US-WEST", "AP-SOUTH", "AP-EAST"];
  const KINDS: TaskKind[] = ["inference", "embedding", "attest", "route", "index", "relay"];
  const PRIORITY_LABEL = ["CRITICAL", "STANDARD", "BATCH"];
  const PRIORITY_COLOR = $derived([pal("ef4444"), pal("f59e0b"), pal("22c55e")]);
  const STATUS_COLOR: Record<AgentStatus, string> = $derived({
    online: pal("22c55e"), degraded: pal("f59e0b"), draining: pal("a855f7"), offline: pal("ef4444"),
  });
  const CB_COLOR = $derived({ closed: pal("22c55e"), "half-open": pal("f59e0b"), open: pal("ef4444") } as const);
  const CB_LABEL = { closed: "CLOSED", "half-open": "HALF-OPEN", open: "OPEN" } as const;

  // ── Seed fleet ───────────────────────────────────────────────────────
  function seedAgents(): Agent[] {
    const defs: Array<[string, string, number, number, string]> = [
      ["AG-01", "inference",  24, 22, "EU-NORTH"],
      ["AG-02", "inference",  30, 30, "EU-WEST"],
      ["AG-03", "embedding",  47, 18, "US-EAST"],
      ["AG-04", "attest",     55, 26, "US-EAST"],
      ["AG-05", "route",      70, 20, "US-WEST"],
      ["AG-06", "inference",  78, 32, "US-WEST"],
      ["AG-07", "index",      60, 44, "AP-SOUTH"],
      ["AG-08", "relay",      70, 50, "AP-EAST"],
      ["AG-09", "embedding",  40, 42, "EU-WEST"],
      ["AG-10", "inference",  26, 48, "EU-NORTH"],
      ["AG-11", "attest",     50, 58, "AP-SOUTH"],
      ["AG-12", "route",      33, 60, "EU-NORTH"],
    ];
    return defs.map(([id, role, x, y, region], i) => ({
      id, role, region, x, y,
      status: i === 5 ? "degraded" : "online",
      load: 18 + Math.round(Math.random() * 55),
      tasksDone: 1200 + Math.round(Math.random() * 8800),
      tasksActive: Math.round(Math.random() * 4),
      heartbeatMs: 8 + Math.round(Math.random() * 22),
      attest: i !== 5,
      version: i === 5 ? "v2.3.0" : "v2.3.1",
      drain: false,
      spark: Array.from({ length: 18 }, () => 20 + Math.round(Math.random() * 60)),
      cb: i === 5 ? "half-open" : "closed",
      errRate: i === 5 ? 42 : Math.round(Math.random() * 6),
    }));
  }

  // ── State ────────────────────────────────────────────────────────────
  let agents = $state<Agent[]>(seedAgents());
  let tasks = $state<Task[]>([]);
  let rollouts = $state<Rollout[]>([
    {
      id: "RO-104", service: "harmos-router", strategy: "canary",
      stage: 2, stages: 5, perStage: 10, state: "running", startedAt: Date.now() - 4 * 60_000,
    },
  ]);
  let scaleEvents = $state<ScaleEvent[]>([
    { t: "T-14:02", from: 11, to: 12, reason: "target load 65% exceeded (71%)" },
    { t: "T-09:31", from: 12, to: 11, reason: "cooldown after burst" },
  ]);
  let journal = $state<LogEntry[]>([
    { t: "T+00:04", tone: "info", msg: "Fleet console attached — 12 agents discovered" },
    { t: "T+00:03", tone: "warn", msg: "AG-05 circuit breaker half-open after error burst" },
    { t: "T+00:02", tone: "ok",   msg: "Rollout RO-104 advanced to stage 2/5 (20% traffic)" },
  ]);

  // selection + filters
  let selectedId = $state<string | null>(null);
  let regionFilter = $state<string>("ALL");
  let statusFilter = $state<AgentStatus | "any">("any");
  let search = $state("");

  // throughput histogram (24 buckets, rotated every 2s)
  let throughput = $state<number[]>(Array(24).fill(0));
  let throughputTotal = $state(0);

  // scheduler form
  let taskKind = $state<TaskKind>("inference");
  let taskPayload = $state("classify inbound packets");
  let taskPriority = $state<Priority>(1);
  let taskFilter = $state<"all" | TaskStatus>("all");

  // rollout form
  let roService = $state("harmos-indexer");
  let roStrategy = $state<"canary" | "bluegreen" | "rolling">("canary");
  let roPerStage = $state(10);

  // autoscaler form
  let asMin = $state(8);
  let asMax = $state(20);
  let asTarget = $state(65);
  let autoscalerOn = $state(true);

  // counters
  let taskSeq = 100;
  let roSeq = 105;
  let tick = $state(0);

  // ── Live header telemetry (drifts like the rest of the fleet) ────────
  let headBlock = $state(1249120 + Math.round(Math.random() * 400));
  let headPeers = $state(120 + Math.round(Math.random() * 40));
  let headTps = $state(1400 + Math.round(Math.random() * 500));

  const summary = $derived(connectionSummary());

  // ── Derived stats ────────────────────────────────────────────────────
  const onlineCount = $derived(agents.filter((a) => a.status === "online").length);
  const activeTasks = $derived(tasks.filter((t) => t.status === "running" || t.status === "assigned").length);
  const queuedTasks = $derived(tasks.filter((t) => t.status === "queued").length);
  const avgLoad = $derived(Math.round(agents.reduce((s, a) => s + a.load, 0) / Math.max(1, agents.length)));
  const regionCover = $derived(new Set(agents.filter((a) => a.status !== "offline").map((a) => a.region)).size);
  const filteredAgents = $derived(agents.filter((a) => {
    const q = search.trim().toLowerCase();
    const matchQ = !q || a.id.toLowerCase().includes(q) || a.role.includes(q) || a.region.toLowerCase().includes(q);
    return matchQ &&
      (regionFilter === "ALL" || a.region === regionFilter) &&
      (statusFilter === "any" || a.status === statusFilter);
  }));
  const maxTp = $derived(Math.max(4, ...throughput));
  const regionRows = $derived(REGIONS.map((r) => {
    const inR = agents.filter((a) => a.region === r);
    const live = inR.filter((a) => a.status !== "offline");
    const avg = live.length ? Math.round(live.reduce((s, a) => s + a.load, 0) / live.length) : 0;
    return { region: r, total: inR.length, live: live.length, avg };
  }).filter((r) => r.total > 0));
  const selected = $derived(agents.find((a) => a.id === selectedId) ?? null);
  const doneCount = $derived(tasks.filter((t) => t.status === "done").length);
  const failedCount = $derived(tasks.filter((t) => t.status === "failed").length);
  const totalDone = $derived(agents.reduce((s, a) => s + a.tasksDone, 0));
  const filteredTasks = $derived(taskFilter === "all" ? tasks : tasks.filter((t) => t.status === taskFilter));
  const healthyCount = $derived(agents.filter((a) =>
    a.status === "online" && a.attest && a.cb === "closed" && !a.drain).length);
  const healthPct = $derived(Math.round((healthyCount / Math.max(1, agents.length)) * 100));

  // ── Journal ──────────────────────────────────────────────────────────
  function log(tone: LogEntry["tone"], msg: string) {
    const stamp = sessionUptimeLabel() || "T+00:00";
    journal = [{ t: stamp, tone, msg }, ...journal].slice(0, 40);
  }

  // ── Agent actions ────────────────────────────────────────────────────
  function selectAgent(id: string) { selectedId = selectedId === id ? null : id; }

  function drainAgent(id: string) {
    agents = agents.map((a) => {
      if (a.id !== id) return a;
      const nowDraining = !a.drain;
      log("warn", `${id} ${nowDraining ? "draining — evacuating tasks" : "back in service"}`);
      return { ...a, drain: nowDraining, status: nowDraining ? "draining" : "online" };
    });
    // evacuate its tasks back to the queue
    tasks = tasks.map((t) => (t.assignee === id && (t.status === "assigned" || t.status === "running"))
      ? { ...t, status: "queued", assignee: null, progress: 0 }
      : t);
  }

  function restartAgent(id: string) {
    agents = agents.map((a) => a.id === id
      ? { ...a, status: "online", load: 5, errRate: 0, cb: "closed", heartbeatMs: 8 + Math.round(Math.random() * 12) }
      : a);
    log("ok", `${id} recycled — attestation re-verified, breaker reset`);
  }

  // ── Fleet-wide commands ──────────────────────────────────────────────
  function restartDegraded() {
    const targets = agents.filter((a) => a.status === "degraded" || a.cb !== "closed");
    if (!targets.length) { log("info", "fleet command: no degraded agents — nothing to restart"); return; }
    for (const t of targets) restartAgent(t.id);
    log("ok", `fleet command: recycled ${targets.length} degraded node(s)`);
  }

  function drainHighLoad() {
    const targets = agents.filter((a) => a.status === "online" && !a.drain && a.load > 85);
    if (!targets.length) { log("info", "fleet command: no agent above 85% load"); return; }
    for (const t of targets) drainAgent(t.id);
  }

  function rebalance() {
    const live = agents.filter((a) => a.status === "online" && !a.drain);
    if (live.length < 2) { log("info", "rebalance skipped — fewer than 2 live agents"); return; }
    const mean = Math.round(live.reduce((s, a) => s + a.load, 0) / live.length);
    agents = agents.map((a) => (a.status === "online" && !a.drain)
      ? { ...a, load: Math.max(8, Math.min(96, mean + Math.round((Math.random() - 0.5) * 10))) }
      : a);
    log("ok", `fleet rebalanced around ${mean}% mean load`);
  }

  // ── Scheduler ────────────────────────────────────────────────────────
  function submitTask() {
    const payload = taskPayload.trim();
    if (!payload) { log("err", "task rejected — empty payload"); return; }
    taskSeq++;
    const t: Task = {
      id: `TS-${taskSeq}`, kind: taskKind, payload: payload.slice(0, 42),
      priority: taskPriority, status: "queued", assignee: null,
      progress: 0, createdAt: Date.now(), etaMs: 2200 + Math.round(Math.random() * 5000),
    };
    tasks = [t, ...tasks].slice(0, 24);
    log("info", `task ${t.id} queued (${t.kind} · ${PRIORITY_LABEL[t.priority]})`);
    taskPayload = "";
  }

  function assignQueued() {
    // pick candidate agents: online, not draining, lowest load
    for (const t of tasks) {
      if (t.status !== "queued") continue;
      const cands = agents
        .filter((a) => a.status === "online" && !a.drain && a.tasksActive < 5)
        .sort((p, q) => p.load - q.load);
      if (!cands.length) return;
      const pick = cands[0];
      agents = agents.map((a) => a.id === pick.id
        ? { ...a, tasksActive: a.tasksActive + 1, load: Math.min(100, a.load + 6) }
        : a);
      tasks = tasks.map((x) => x.id === t.id
        ? { ...x, status: "running", assignee: pick.id }
        : x);
      log("ok", `${t.id} assigned to ${pick.id} (${pick.region})`);
    }
  }

  // ── Rollouts ─────────────────────────────────────────────────────────
  function startRollout() {
    if (!roService.trim()) { log("err", "rollout rejected — no service name"); return; }
    roSeq++;
    const stages = roStrategy === "bluegreen" ? 2 : roStrategy === "rolling" ? 8 : Math.max(2, Math.round(50 / Math.max(5, roPerStage)));
    const r: Rollout = {
      id: `RO-${roSeq}`, service: roService.trim(), strategy: roStrategy,
      stage: 0, stages, perStage: roStrategy === "bluegreen" ? 50 : roPerStage,
      state: "running", startedAt: Date.now(),
    };
    rollouts = [r, ...rollouts].slice(0, 6);
    log("info", `rollout ${r.id} started — ${r.service} · ${r.strategy} · ${stages} stages`);
  }

  function advanceRollout(id: string) {
    rollouts = rollouts.map((r) => {
      if (r.id !== id || r.state !== "running") return r;
      const next = r.stage + 1;
      if (next >= r.stages) {
        log("ok", `rollout ${id} complete — ${r.service} fully deployed`);
        return { ...r, stage: r.stages, state: "complete" };
      }
      log("info", `rollout ${id} advanced to stage ${next}/${r.stages} (${next * r.perStage}% traffic)`);
      return { ...r, stage: next };
    });
  }

  function rollbackRollout(id: string) {
    rollouts = rollouts.map((r) => r.id === id ? { ...r, state: "rolled-back" } : r);
    log("err", `rollout ${id} ROLLED BACK — traffic reverted to stable`);
  }

  // ── Autoscaler ───────────────────────────────────────────────────────
  function applyAutoscaler() {
    if (asMin > asMax) { log("err", "autoscaler rejected — min > max"); return; }
    autoscalerOn = true;
    log("info", `autoscaler armed — min ${asMin} · max ${asMax} · target load ${asTarget}%`);
  }

  function maybeAutoscale() {
    if (!autoscalerOn) return;
    const online = agents.filter((a) => a.status === "online" || a.status === "degraded").length;
    if (avgLoad > asTarget && online < asMax) {
      // promote an offline/spare node — simulate by waking AG with lowest id offline, else spawn
      const spare = agents.find((a) => a.status === "offline");
      if (spare) {
        agents = agents.map((a) => a.id === spare.id
          ? { ...a, status: "online", load: 12, drain: false }
          : a);
        scaleEvents = [{ t: sessionUptimeLabel(), from: online, to: online + 1, reason: `target load ${asTarget}% exceeded (${avgLoad}%)` }, ...scaleEvents].slice(0, 12);
        log("ok", `autoscaler woke ${spare.id} — fleet ${online}→${online + 1}`);
      }
    } else if (avgLoad < asTarget - 30 && online > asMin) {
      const victim = [...agents].filter((a) => a.status === "online" && !a.drain && a.tasksActive === 0)
        .sort((p, q) => q.load - p.load)[0];
      if (victim) {
        agents = agents.map((a) => a.id === victim.id ? { ...a, status: "offline", load: 0 } : a);
        scaleEvents = [{ t: sessionUptimeLabel(), from: online, to: online - 1, reason: `load ${avgLoad}% under floor (${asTarget - 30}%)` }, ...scaleEvents].slice(0, 12);
        log("warn", `autoscaler parked ${victim.id} — fleet ${online}→${online - 1}`);
      }
    }
  }

  // ── Sim engine ───────────────────────────────────────────────────────
  onMount(() => {
    // load drift + sparklines
    const t1 = setInterval(() => {
      tick++;
      agents = agents.map((a) => {
        if (a.status === "offline") return { ...a, load: 0, spark: [...a.spark.slice(1), 0] };
        const drift = Math.round((Math.random() - 0.48) * 10);
        const load = Math.max(4, Math.min(98, a.load + drift));
        return { ...a, load, spark: [...a.spark.slice(1), load] };
      });
      assignQueued();
      maybeAutoscale();
    }, 1600);

    // task progress + completion
    const t2 = setInterval(() => {
      tasks = tasks.map((t) => {
        if (t.status !== "running") return t;
        const step = 8 + Math.round(Math.random() * 14);
        const progress = Math.min(100, t.progress + step);
        if (progress >= 100) {
          throughput = [...throughput.slice(0, 23), throughput[23] + 1];
          throughputTotal++;
          if (t.assignee) {
            agents = agents.map((a) => a.id === t.assignee
              ? { ...a, tasksActive: Math.max(0, a.tasksActive - 1), tasksDone: a.tasksDone + 1, load: Math.max(4, a.load - 5) }
              : a);
          }
          log("ok", `${t.id} completed${t.assignee ? ` on ${t.assignee}` : ""}`);
          return { ...t, progress: 100, status: "done" };
        }
        return { ...t, progress };
      });
    }, 900);

    // heartbeat + breaker jitter
    const t3 = setInterval(() => {
      agents = agents.map((a) => ({
        ...a,
        heartbeatMs: a.status === "offline" ? 0 : 6 + Math.round(Math.random() * 26),
        errRate: a.status === "offline" ? a.errRate : Math.max(0, a.errRate + (Math.random() > 0.6 ? Math.round((Math.random() - 0.5) * 6) : 0)),
      }));
    }, 1400);

    // circuit breaker evaluation
    const t4 = setInterval(() => {
      agents = agents.map((a) => {
        if (a.status === "offline") return a;
        const cb = a.errRate > 50 ? "open" : a.errRate > 15 ? "half-open" : "closed";
        if (cb !== a.cb) log(cb === "closed" ? "ok" : "warn", `${a.id} breaker → ${CB_LABEL[cb]} (err ${a.errRate}/1k)`);
        return { ...a, cb };
      });
    }, 3000);

    // rollout slow auto-advance
    const t5 = setInterval(() => {
      for (const r of rollouts) {
        if (r.state === "running" && Math.random() > 0.55) advanceRollout(r.id);
      }
    }, 7000);

    // rotate throughput buckets every 2s
    const t6 = setInterval(() => {
      throughput = [...throughput.slice(1), 0];
    }, 2000);

    // header telemetry drift
    const t7 = setInterval(() => {
      headBlock++;
      headPeers = 118 + Math.round(Math.random() * 44);
      headTps = 1350 + Math.round(Math.random() * 600);
    }, 2600);

    return () => { [t1, t2, t3, t4, t5, t6, t7].forEach(clearInterval); };
  });

  // ── Formatters ───────────────────────────────────────────────────────
  function fmt(n: number) { return n.toLocaleString("en-US"); }
  function sparkPts(s: number[]): string {
    const max = Math.max(20, ...s);
    return s.map((v, i) => `${(i / (s.length - 1)) * 100},${34 - (v / max) * 30}`).join(" ");
  }
</script>


<div class="fleet-page">
  <div class="f-glow" aria-hidden="true"></div>

  <!-- ══ HEADER ══ -->
  <header class="f-header">
    <div class="f-badge-row">
      <span class="f-badge mono" style="border-color:{ACCENT};color:{ACCENT}">ORCHESTRATION</span>
      <span class="f-chip mono" data-tone={summary.tone}>{summary.isLive ? "LIVE" : "SIM"}</span>
      <span class="f-chip mono" data-tone="intel">GW {link.gatewayUp ? "UP" : "DOWN"} · {link.latencyMs}ms</span>
      <span class="f-chip mono" data-tone="proof">{sessionUptimeLabel()}</span>
    </div>
    <h1 class="f-title font-display">FLEET</h1>
    <p class="f-desc">The orchestration layer. Twelve sovereign agents across six regions — task scheduling,
      canary rollouts, autoscaling, circuit breakers and an ops journal, all from one console.</p>
    <div class="f-endpoints mono">
      <span>GET /v1/fleet/agents</span><span>POST /v1/fleet/tasks</span>
      <span>POST /v1/fleet/rollouts</span><span>PATCH /v1/fleet/autoscaler</span>
    </div>
    <div class="f-headstats mono">
      <span class="f-dim">BLOCK</span><span class="f-hs-val">#{fmt(headBlock)}</span>
      <span class="f-dim">PEERS</span><span class="f-hs-val">{headPeers}</span>
      <span class="f-dim">TPS</span><span class="f-hs-val" style="color:rgb(var(--pal-00e5ff))">{fmt(headTps)}</span>
    </div>
    <div class="f-cmdbar">
      <button class="f-btn mono" style="--bc:rgb(var(--pal-f59e0b))" onclick={restartDegraded} type="button">↻ RESTART DEGRADED</button>
      <button class="f-btn mono" style="--bc:rgb(var(--pal-a855f7))" onclick={drainHighLoad} type="button">⇩ DRAIN &gt;85% LOAD</button>
      <button class="f-btn mono" style="--bc:rgb(var(--pal-00e5ff))" onclick={rebalance} type="button">⇄ REBALANCE FLEET</button>
    </div>
  </header>

  <!-- ══ STAT STRIP ══ -->
  <section class="f-stats">
    <div class="f-stat"><span class="f-stat-label mono">AGENTS ONLINE</span>
      <span class="f-stat-val font-display" style="color:{ACCENT}">{onlineCount}<small>/{agents.length}</small></span>
      <span class="f-stat-sub mono">across {regionCover} regions</span></div>
    <div class="f-stat"><span class="f-stat-label mono">TASKS ACTIVE</span>
      <span class="f-stat-val font-display" style="color:rgb(var(--pal-00e5ff))">{activeTasks}</span>
      <span class="f-stat-sub mono">{queuedTasks} queued · {doneCount} done · {failedCount} failed</span></div>
    <div class="f-stat"><span class="f-stat-label mono">FLEET LOAD</span>
      <span class="f-stat-val font-display" style="color:{avgLoad>80?pal("ef4444"):avgLoad>60?pal("f59e0b"):pal("22c55e")}">{avgLoad}%</span>
      <span class="f-stat-sub mono">autoscaler target {asTarget}%</span></div>
    <div class="f-stat"><span class="f-stat-label mono">WORK COMPLETED</span>
      <span class="f-stat-val font-display" style="color:rgb(var(--pal-a855f7))">{fmt(totalDone)}</span>
      <span class="f-stat-sub mono">tasks since genesis</span></div>
  </section>

  <div class="f-grid">
    <!-- ══ LEFT COLUMN ══ -->
    <div class="f-col">
      <!-- FLEET MAP -->
      <section class="f-panel">
        <div class="f-panel-head"><span class="mono">FLEET MAP</span><span class="mono f-dim">12 NODES · 6 REGIONS</span></div>
        <div class="f-map">
          <svg viewBox="0 0 100 62" class="f-map-svg" aria-hidden="true">
            <defs>
              <radialGradient id="fm-glow" cx="50%" cy="50%" r="50%">
                <stop offset="0%" stop-color={`${pal("22c55e", 0.18)}`}/><stop offset="100%" stop-color="transparent"/>
              </radialGradient>
            </defs>
            <rect x="0" y="0" width="100" height="62" fill={`${pal("000000", 0.15)}`} rx="3"/>
            <!-- graticule -->
            {#each [12, 24, 36, 48] as gy}<line x1="0" y1={gy} x2="100" y2={gy} stroke={`${pal("7aa0d2", 0.05)}`}/>{/each}
            {#each [20, 40, 60, 80] as gx}<line x1={gx} y1="0" x2={gx} y2="62" stroke={`${pal("7aa0d2", 0.05)}`}/>{/each}
            <!-- region links -->
            <polyline points="24,22 30,30 40,42 26,48" fill="none" stroke={`${pal("22c55e", 0.25)}`} stroke-width="0.4" stroke-dasharray="1.5 1.5"/>
            <polyline points="47,18 55,26 60,44 50,58" fill="none" stroke={`${pal("00e5ff", 0.22)}`} stroke-width="0.4" stroke-dasharray="1.5 1.5"/>
            <polyline points="70,20 78,32 70,50" fill="none" stroke={`${pal("a855f7", 0.25)}`} stroke-width="0.4" stroke-dasharray="1.5 1.5"/>
            <!-- nodes -->
            {#each agents as a (a.id)}
              <g class="f-node" class:sel={selectedId === a.id} role="button" tabindex="0"
                 aria-label="Select {a.id}" onclick={() => selectAgent(a.id)}
                 onkeydown={(e) => e.key === "Enter" && selectAgent(a.id)}>
                {#if a.status !== "offline"}
                  <circle cx={a.x} cy={a.y} r="4.5" fill="url(#fm-glow)">
                    <animate attributeName="r" values="3.5;6;3.5" dur="2.4s" repeatCount="indefinite"/>
                  </circle>
                {/if}
                <circle cx={a.x} cy={a.y} r="1.4" fill={STATUS_COLOR[a.status]}
                        stroke={`${pal("020406")}`} stroke-width="0.3" style="cursor:pointer">
                  <title>{a.id} · {a.role} · {a.region} · {a.status}</title>
                </circle>
              </g>
            {/each}
          </svg>
          <div class="f-map-legend mono">
            {#each (Object.keys(STATUS_COLOR) as AgentStatus[]) as s}
              <span><i style="background:{STATUS_COLOR[s]}"></i>{s.toUpperCase()}</span>
            {/each}
          </div>
        </div>
      </section>

      <!-- SCHEDULER -->
      <section class="f-panel">
        <div class="f-panel-head"><span class="mono">TASK SCHEDULER</span><span class="mono f-dim">{queuedTasks} QUEUED</span></div>
        <div class="f-form">
          <div class="f-form-row">
            <label class="mono f-lbl" for="fk">KIND</label>
            <select id="fk" class="f-input mono" bind:value={taskKind}>
              {#each KINDS as k}<option value={k}>{k.toUpperCase()}</option>{/each}
            </select>
            <label class="mono f-lbl" for="fp">PRIORITY</label>
            <select id="fp" class="f-input mono" bind:value={taskPriority}>
              {#each PRIORITY_LABEL as p, i}<option value={i}>{p}</option>{/each}
            </select>
          </div>
          <div class="f-form-row">
            <input id="ft" class="f-input mono f-grow" placeholder="task payload — e.g. reindex knowledge graph"
                   bind:value={taskPayload} onkeydown={(e) => e.key === "Enter" && submitTask()}/>
            <button class="f-btn mono" style="--bc:{ACCENT}" onclick={submitTask} type="button">SUBMIT</button>
          </div>
        </div>
        <div class="f-task-tabs mono">
          {#each [["all", "ALL"], ["queued", "QUEUED"], ["running", "RUNNING"], ["done", "DONE"], ["failed", "FAILED"]] as [v, lbl]}
            <button class="f-task-tab" class:on={taskFilter === v} onclick={() => (taskFilter = v as typeof taskFilter)} type="button">{lbl}</button>
          {/each}
        </div>
        <div class="f-tasklist">
          {#each filteredTasks as t (t.id)}
            <div class="f-task" class:run={t.status === "running"}>
              <div class="f-task-top mono">
                <span class="f-task-id">{t.id}</span>
                <span class="f-task-kind">{t.kind.toUpperCase()}</span>
                <span style="color:{PRIORITY_COLOR[t.priority]}">{PRIORITY_LABEL[t.priority]}</span>
                <span class="f-task-status" data-s={t.status}>{t.status.toUpperCase()}</span>
              </div>
              <div class="f-task-payload mono">{t.payload}</div>
              <div class="f-task-bar"><div class="f-task-fill" data-s={t.status} style="width:{t.progress}%"></div></div>
              {#if t.assignee}<span class="f-task-assignee mono">→ {t.assignee}</span>{/if}
            </div>
          {:else}
            <div class="f-empty mono">
              {tasks.length ? "Nothing in this state — pick another tab." : "No tasks yet — submit one above."}
            </div>
          {/each}
        </div>
      </section>

      <!-- AUTOSCALER -->
      <section class="f-panel">
        <div class="f-panel-head"><span class="mono">AUTOSCALER</span>
          <button class="f-toggle mono" class:on={autoscalerOn} onclick={() => { autoscalerOn = !autoscalerOn; log("info", `autoscaler ${autoscalerOn ? "armed" : "disarmed"}`); }} type="button"
                  role="switch" aria-checked={autoscalerOn}>{autoscalerOn ? "ARMED" : "DISARMED"}</button></div>
        <div class="f-form-row">
          <label class="mono f-lbl" for="amin">MIN</label>
          <input id="amin" type="number" class="f-input mono f-num" min="1" max="24" bind:value={asMin}/>
          <label class="mono f-lbl" for="amax">MAX</label>
          <input id="amax" type="number" class="f-input mono f-num" min="1" max="24" bind:value={asMax}/>
          <label class="mono f-lbl" for="atgt">TARGET %</label>
          <input id="atgt" type="number" class="f-input mono f-num" min="20" max="95" bind:value={asTarget}/>
          <button class="f-btn mono" style="--bc:rgb(var(--pal-00e5ff))" onclick={applyAutoscaler} type="button">APPLY</button>
        </div>
        <div class="f-scale-events">
          {#each scaleEvents as e (e.t + e.to)}
            <div class="f-scale-row mono"><span class="f-dim">{e.t}</span>
              <span class="f-scale-n">{e.from}→{e.to}</span><span class="f-dim">{e.reason}</span></div>
          {/each}
        </div>
      </section>

      <!-- THROUGHPUT -->
      <section class="f-panel">
        <div class="f-panel-head"><span class="mono">TASK THROUGHPUT</span>
          <span class="mono f-dim">{throughputTotal} COMPLETED THIS SESSION</span></div>
        <div class="f-tp">
          {#each throughput as v, i (i)}
            <div class="f-tp-bar" class:hot={v > 0} style="height:{Math.max(6, (v / maxTp) * 100)}%"
                 title="bucket {i + 1}: {v}"></div>
          {/each}
        </div>
        <div class="f-tp-axis mono"><span>-48s</span><span>-24s</span><span>NOW</span></div>
      </section>

      <!-- REGION DISTRIBUTION -->
      <section class="f-panel">
        <div class="f-panel-head"><span class="mono">REGION DISTRIBUTION</span><span class="mono f-dim">AVG LOAD / REGION</span></div>
        <div class="f-regions">
          {#each regionRows as r (r.region)}
            <div class="f-region-row">
              <span class="mono f-region-name">{r.region}</span>
              <div class="f-region-bar"><div class="f-region-fill" style="width:{r.avg}%;background:{r.avg > 80 ? pal("ef4444") : r.avg > 60 ? pal("f59e0b") : pal("22c55e")}"></div></div>
              <span class="mono f-region-nums">{r.live}/{r.total} · {r.avg}%</span>
            </div>
          {/each}
        </div>
      </section>
    </div>

    <!-- ══ RIGHT COLUMN ══ -->
    <div class="f-col">
      <!-- AGENT ROSTER -->
      <section class="f-panel f-grow">
        <div class="f-panel-head"><span class="mono">AGENT ROSTER</span>
          <div class="f-filters">
            <input class="f-input mono f-search" placeholder="SEARCH" bind:value={search} aria-label="Search agents"/>
            <select class="f-input mono f-sel" bind:value={regionFilter} aria-label="Filter by region">
              <option value="ALL">ALL REGIONS</option>
              {#each REGIONS as r}<option value={r}>{r}</option>{/each}
            </select>
            <select class="f-input mono f-sel" bind:value={statusFilter} aria-label="Filter by status">
              <option value="any">ANY STATUS</option>
              {#each (Object.keys(STATUS_COLOR) as AgentStatus[]) as s}<option value={s}>{s.toUpperCase()}</option>{/each}
            </select>
          </div></div>
        <div class="f-roster">
          {#each filteredAgents as a (a.id)}
            <div class="f-agent" class:sel={selectedId === a.id} class:off={a.status === "offline"}
                 role="button" tabindex="0" aria-label="Select {a.id}"
                 onclick={() => selectAgent(a.id)} onkeydown={(e) => e.key === "Enter" && selectAgent(a.id)}>
              <div class="f-agent-row1 mono">
                <span class="f-agent-id">{a.id}</span>
                <span class="f-agent-role">{a.role}</span>
                <span class="f-agent-dot" style="background:{STATUS_COLOR[a.status]};box-shadow:0 0 6px {STATUS_COLOR[a.status]}"></span>
              </div>
              <div class="f-agent-row2 mono">
                <span class="f-dim">{a.region}</span>
                <span class="f-dim">hb {a.heartbeatMs ? a.heartbeatMs + "ms" : "—"}</span>
                <span style="color:{a.load > 80 ? pal("ef4444") : a.load > 60 ? pal("f59e0b") : pal("22c55e")}">{a.load}%</span>
                <span class="f-dim">active {a.tasksActive}</span>
              </div>
              <svg viewBox="0 0 100 34" class="f-agent-spark" preserveAspectRatio="none" aria-hidden="true">
                <polyline points={sparkPts(a.spark)} fill="none" stroke={STATUS_COLOR[a.status]} stroke-width="1.2" opacity="0.7"/>
              </svg>
            </div>
          {:else}
            <div class="f-empty mono">No agents match the filters.</div>
          {/each}
        </div>

        <!-- DETAIL DRAWER -->
        {#if selected}
          <div class="f-detail">
            <div class="f-detail-head mono">
              <span style="color:{STATUS_COLOR[selected.status]}">{selected.id}</span>
              <span class="f-dim">{selected.role} · {selected.region}</span>
              <span class="f-detail-close" role="button" tabindex="0" aria-label="Close detail"
                    onclick={() => (selectedId = null)} onkeydown={(e) => e.key === "Enter" && (selectedId = null)}>✕</span>
            </div>
            <div class="f-detail-grid mono">
              <span class="f-dim">VERSION</span><span>{selected.version}</span>
              <span class="f-dim">ATTESTATION</span><span style="color:{selected.attest ? pal("22c55e") : pal("ef4444")}">{selected.attest ? "TEE VALID" : "STALE"}</span>
              <span class="f-dim">TASKS DONE</span><span>{fmt(selected.tasksDone)}</span>
              <span class="f-dim">ERROR RATE</span><span style="color:{selected.errRate > 15 ? pal("ef4444") : pal("22c55e")}">{selected.errRate}/1k</span>
              <span class="f-dim">BREAKER</span>
              <span style="color:{CB_COLOR[selected.cb]}">{CB_LABEL[selected.cb]}</span>
            </div>
            <div class="f-detail-actions">
              <button class="f-btn mono" style="--bc:rgb(var(--pal-a855f7))" onclick={() => drainAgent(selected.id)} type="button">
                {selected.drain ? "RETURN TO SERVICE" : "DRAIN"}</button>
              <button class="f-btn mono" style="--bc:rgb(var(--pal-00e5ff))" onclick={() => restartAgent(selected.id)} type="button">RESTART</button>
            </div>
          </div>
        {/if}
      </section>

      <!-- ROLLOUTS -->
      <section class="f-panel">
        <div class="f-panel-head"><span class="mono">DEPLOY · ROLLOUTS</span><span class="mono f-dim">{rollouts.filter(r => r.state === "running").length} RUNNING</span></div>
        <div class="f-form-row">
          <input class="f-input mono f-grow" placeholder="service — e.g. harmos-indexer" bind:value={roService}/>
          <select class="f-input mono" bind:value={roStrategy} aria-label="Strategy">
            <option value="canary">CANARY</option><option value="bluegreen">BLUE/GREEN</option><option value="rolling">ROLLING</option>
          </select>
          <input type="number" class="f-input mono f-num" min="5" max="50" step="5" bind:value={roPerStage} aria-label="Percent per stage"/>
          <button class="f-btn mono" style="--bc:{ACCENT}" onclick={startRollout} type="button">DEPLOY</button>
        </div>
        <div class="f-rollouts">
          {#each rollouts as r (r.id)}
            <div class="f-rollout" data-state={r.state}>
              <div class="f-ro-top mono">
                <span class="f-task-id">{r.id}</span><span>{r.service}</span>
                <span class="f-dim">{r.strategy.toUpperCase()}</span>
                <span class="f-ro-state" data-state={r.state}>{r.state.toUpperCase().replace("-", " ")}</span>
              </div>
              <div class="f-ro-stages">
                {#each Array(r.stages) as _, i}
                  <div class="f-ro-stage" class:on={i < r.stage} class:cur={i === r.stage && r.state === "running"}></div>
                {/each}
                <span class="mono f-ro-pct">{Math.min(100, r.stage * r.perStage)}%</span>
              </div>
              {#if r.state === "running"}
                <div class="f-ro-actions">
                  <button class="f-btn mono f-btn-sm" style="--bc:rgb(var(--pal-22c55e))" onclick={() => advanceRollout(r.id)} type="button">ADVANCE</button>
                  <button class="f-btn mono f-btn-sm" style="--bc:rgb(var(--pal-ef4444))" onclick={() => rollbackRollout(r.id)} type="button">ROLLBACK</button>
                </div>
              {/if}
            </div>
          {/each}
        </div>
      </section>

      <!-- FLEET HEALTH -->
      <section class="f-panel">
        <div class="f-panel-head"><span class="mono">FLEET HEALTH · ATTESTATION</span>
          <span class="mono" style="color:{healthPct > 80 ? pal("22c55e") : healthPct > 50 ? pal("f59e0b") : pal("ef4444")}">{healthPct}% HEALTHY</span></div>
        <div class="f-health">
          <svg viewBox="0 0 60 60" class="f-health-donut" aria-hidden="true">
            <circle cx="30" cy="30" r="24" fill="none" stroke={`${pal("7aa0d2", 0.1)}`} stroke-width="5"/>
            <circle cx="30" cy="30" r="24" fill="none"
                    stroke={healthPct > 80 ? pal("22c55e") : healthPct > 50 ? pal("f59e0b") : pal("ef4444")}
                    stroke-width="5" stroke-linecap="round"
                    stroke-dasharray="150.8" stroke-dashoffset={150.8 - (150.8 * healthPct) / 100}
                    transform="rotate(-90 30 30)" style="transition:stroke-dashoffset 0.8s ease"/>
            <text x="30" y="28" text-anchor="middle" fill={`${pal("e8ecf1")}`} font-size="11" font-family="Orbitron">{healthPct}%</text>
            <text x="30" y="37" text-anchor="middle" fill={`${pal("7aa0d2", 0.4)}`} font-size="4.5" font-family="JetBrains Mono">HEALTHY</text>
          </svg>
          <div class="f-att-grid">
            {#each agents as a (a.id)}
              <div class="f-att mono" class:bad={!a.attest || a.status === "offline"}
                   role="button" tabindex="0" aria-label="Select {a.id}"
                   onclick={() => selectAgent(a.id)} onkeydown={(e) => e.key === "Enter" && selectAgent(a.id)}>
                <span class="f-att-id">{a.id.slice(3)}</span>
                <span class="f-att-dot" style="background:{a.attest && a.status !== 'offline' ? pal("22c55e") : pal("ef4444")};box-shadow:0 0 5px {a.attest && a.status !== 'offline' ? pal("22c55e", 0.5) : pal("ef4444", 0.5)}"></span>
                <span class="f-att-lbl">{a.attest && a.status !== "offline" ? "TEE" : "STALE"}</span>
              </div>
            {/each}
          </div>
        </div>
      </section>

      <!-- CIRCUIT BREAKER BOARD -->
      <section class="f-panel">
        <div class="f-panel-head"><span class="mono">CIRCUIT BREAKER BOARD</span>
          <span class="mono f-dim">{agents.filter((a) => a.cb !== "closed").length} TRIPPED</span></div>
        <div class="f-cb-grid">
          {#each agents as a (a.id)}
            <div class="f-cb" class:tripped={a.cb !== "closed"} role="button" tabindex="0"
                 aria-label="Select {a.id}" onclick={() => selectAgent(a.id)}
                 onkeydown={(e) => e.key === "Enter" && selectAgent(a.id)}>
              <svg viewBox="0 0 40 40" class="f-cb-ring" aria-hidden="true">
                <circle cx="20" cy="20" r="15" fill="none" stroke={`${pal("7aa0d2", 0.1)}`} stroke-width="3.5"/>
                <circle cx="20" cy="20" r="15" fill="none" stroke={CB_COLOR[a.cb]} stroke-width="3.5"
                        stroke-dasharray="94.2" stroke-dashoffset={94.2 - (94.2 * Math.min(100, a.errRate * 2) / 100)}
                        stroke-linecap="round" transform="rotate(-90 20 20)" style="transition:stroke-dashoffset 0.6s"/>
                <text x="20" y="18" text-anchor="middle" fill={CB_COLOR[a.cb]} font-size="7" font-family="JetBrains Mono">{a.id.slice(3)}</text>
                <text x="20" y="26" text-anchor="middle" fill={`${pal("7aa0d2", 0.45)}`} font-size="4.5" font-family="JetBrains Mono">{a.errRate}/1k</text>
              </svg>
              <span class="mono f-cb-lbl" style="color:{CB_COLOR[a.cb]}">{CB_LABEL[a.cb]}</span>
            </div>
          {/each}
        </div>
      </section>

      <!-- OPS JOURNAL -->
      <section class="f-panel">
        <div class="f-panel-head"><span class="mono">OPS JOURNAL</span><span class="mono f-dim">{journal.length} EVENTS</span></div>
        <div class="f-journal mono">
          {#each journal as e (e.t + e.msg)}
            <div class="f-j-line" data-tone={e.tone}><span class="f-dim">{e.t}</span><span>{e.msg}</span></div>
          {/each}
        </div>
        <div class="f-journal-foot mono">
          <span class="f-dim">journal retains last 40 events · newest first · cleared on reload</span>
        </div>
      </section>
    </div>
  </div>
</div>

<style>
  .fleet-page { min-height: 100vh; background: rgb(var(--pal-020406)); color: rgb(var(--pal-e8ecf1)); padding: 24px; position: relative; overflow-x: hidden; }
  .f-glow { position: fixed; top: -20%; left: 30%; width: 60%; height: 60%; pointer-events: none; z-index: 0;
    background: radial-gradient(ellipse, rgb(var(--pal-22c55e) / 0.05), transparent 70%); filter: blur(80px); }
  .fleet-page > * { position: relative; z-index: 1; }

  /* header */
  .f-header { margin-bottom: 18px; }
  .f-badge-row { display: flex; gap: 8px; align-items: center; margin-bottom: 10px; flex-wrap: wrap; }
  .f-badge { font-size: 9px; letter-spacing: 0.22em; border: 1px solid; border-radius: 4px; padding: 3px 10px; }
  .f-chip { font-size: 8px; letter-spacing: 0.14em; padding: 3px 9px; border-radius: 999px; border: 1px solid rgb(var(--pal-7aa0d2) / 0.2); color: rgb(var(--pal-a8c8f0) / 0.55); }
  .f-chip[data-tone="intel"] { color: rgb(var(--pal-00e5ff)); border-color: rgb(var(--pal-00e5ff) / 0.35); }
  .f-chip[data-tone="amber"] { color: rgb(var(--pal-f59e0b)); border-color: rgb(var(--pal-f59e0b) / 0.35); }
  .f-chip[data-tone="proof"] { color: rgb(var(--pal-a855f7)); border-color: rgb(var(--pal-a855f7) / 0.35); }
  .f-title { font-size: clamp(28px, 4vw, 44px); letter-spacing: 0.06em; margin: 0 0 6px;
    background: linear-gradient(120deg, rgb(var(--pal-22c55e)), rgb(var(--pal-00e5ff)) 60%, rgb(var(--pal-a855f7))); -webkit-background-clip: text; background-clip: text; color: transparent; }
  .f-desc { max-width: 640px; font-size: 11.5px; color: rgb(var(--pal-a8c8f0) / 0.5); line-height: 1.7; margin: 0 0 10px; }
  .f-endpoints { display: flex; gap: 8px; flex-wrap: wrap; }
  .f-endpoints span { font-size: 8.5px; letter-spacing: 0.06em; color: rgb(var(--pal-22c55e) / 0.7); border: 1px solid rgb(var(--pal-22c55e) / 0.2); border-radius: 4px; padding: 3px 8px; }
  .f-cmdbar { display: flex; gap: 8px; margin-top: 12px; flex-wrap: wrap; }
  .f-headstats { display: flex; gap: 8px; align-items: center; margin-top: 10px; font-size: 8.5px; letter-spacing: 0.1em; flex-wrap: wrap; }
  .f-hs-val { color: rgb(var(--pal-c8e6ff) / 0.85); font-weight: 600; margin-right: 10px; }

  /* fleet health */
  .f-health { display: flex; gap: 14px; align-items: center; }
  .f-health-donut { width: 86px; flex-shrink: 0; }
  .f-att-grid { display: grid; grid-template-columns: repeat(6, 1fr); gap: 6px; flex: 1; }
  .f-att { display: flex; flex-direction: column; align-items: center; gap: 2px; cursor: pointer; padding: 5px 2px; border-radius: 6px; border: 1px solid rgb(var(--pal-7aa0d2) / 0.07); transition: border-color 0.2s; }
  .f-att:hover { border-color: rgb(var(--pal-22c55e) / 0.3); }
  .f-att.bad { border-color: rgb(var(--pal-ef4444) / 0.25); }
  .f-att-id { font-size: 7.5px; color: rgb(var(--pal-a8c8f0) / 0.6); }
  .f-att-dot { width: 6px; height: 6px; border-radius: 50%; }
  .f-att-lbl { font-size: 5.5px; letter-spacing: 0.1em; color: rgb(var(--pal-7aa0d2) / 0.35); }

  /* circuit breaker board */
  .f-cb-grid { display: grid; grid-template-columns: repeat(6, 1fr); gap: 8px; }
  .f-cb { display: flex; flex-direction: column; align-items: center; gap: 3px; cursor: pointer; padding: 4px 2px; border-radius: 8px; border: 1px solid transparent; transition: all 0.2s; }
  .f-cb:hover { border-color: rgb(var(--pal-7aa0d2) / 0.15); background: rgb(var(--pal-ffffff) / 0.02); }
  .f-cb.tripped { animation: f-cb-blink 2s ease-in-out infinite; }
  @keyframes f-cb-blink { 0%,100% { background: rgb(var(--pal-ef4444) / 0.03); } 50% { background: rgb(var(--pal-ef4444) / 0.1); } }
  .f-cb-ring { width: 100%; max-width: 46px; display: block; }
  .f-cb-lbl { font-size: 6px; letter-spacing: 0.14em; }

  /* stat strip */
  .f-stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin-bottom: 14px; }
  .f-stat { background: rgb(var(--pal-080c12) / 0.6); border: 1px solid rgb(var(--pal-7aa0d2) / 0.1); border-radius: 10px; padding: 12px 14px; display: flex; flex-direction: column; gap: 3px; }
  .f-stat-label { font-size: 8px; letter-spacing: 0.2em; color: rgb(var(--pal-7aa0d2) / 0.4); }
  .f-stat-val { font-size: 24px; font-weight: 700; }
  .f-stat-val small { font-size: 12px; color: rgb(var(--pal-7aa0d2) / 0.35); }
  .f-stat-sub { font-size: 8px; color: rgb(var(--pal-7aa0d2) / 0.35); }

  /* grid + panels */
  .f-grid { display: grid; grid-template-columns: minmax(0, 5fr) minmax(0, 7fr); gap: 12px; align-items: start; }
  .f-col { display: flex; flex-direction: column; gap: 12px; min-width: 0; }
  .f-panel { background: rgb(var(--pal-080c12) / 0.55); border: 1px solid rgb(var(--pal-7aa0d2) / 0.1); border-radius: 12px; padding: 12px 14px; backdrop-filter: blur(10px); }
  .f-panel-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; font-size: 9px; letter-spacing: 0.2em; color: rgb(var(--pal-a8c8f0) / 0.6); }
  .f-dim { color: rgb(var(--pal-7aa0d2) / 0.35); }
  .f-empty { font-size: 9px; color: rgb(var(--pal-7aa0d2) / 0.3); padding: 10px 2px; }

  /* map */
  .f-map-svg { width: 100%; display: block; border-radius: 6px; }
  .f-node:focus { outline: none; }
  .f-node.sel circle:last-child { stroke: rgb(var(--pal-ffffff)); stroke-width: 0.6; }
  .f-map-legend { display: flex; gap: 12px; margin-top: 8px; font-size: 7.5px; letter-spacing: 0.12em; color: rgb(var(--pal-7aa0d2) / 0.4); flex-wrap: wrap; }
  .f-map-legend i { display: inline-block; width: 6px; height: 6px; border-radius: 50%; margin-right: 4px; }

  /* forms */
  .f-form { display: flex; flex-direction: column; gap: 8px; margin-bottom: 10px; }
  .f-form-row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
  .f-lbl { font-size: 7.5px; letter-spacing: 0.14em; color: rgb(var(--pal-7aa0d2) / 0.4); }
  .f-input { background: rgb(var(--pal-000000) / 0.3); border: 1px solid rgb(var(--pal-7aa0d2) / 0.15); border-radius: 6px; color: rgb(var(--pal-d7e6f5)); font-size: 10px; padding: 7px 10px; outline: none; transition: border-color 0.2s; }
  .f-input:focus { border-color: rgb(var(--pal-22c55e) / 0.5); }
  .f-grow { flex: 1; min-width: 140px; }
  .f-num { width: 62px; }
  .f-sel { font-size: 8.5px; padding: 5px 8px; }
  .f-search { font-size: 8.5px; padding: 5px 8px; width: 84px; }

  /* throughput */
  .f-tp { display: flex; align-items: flex-end; gap: 3px; height: 72px; padding-top: 4px; }
  .f-tp-bar { flex: 1; min-height: 6px; border-radius: 2px 2px 0 0; background: rgb(var(--pal-7aa0d2) / 0.08); transition: height 0.5s ease, background 0.4s; }
  .f-tp-bar.hot { background: linear-gradient(180deg, rgb(var(--pal-22c55e)), rgb(var(--pal-22c55e) / 0.25)); box-shadow: 0 0 8px rgb(var(--pal-22c55e) / 0.25); }
  .f-tp-axis { display: flex; justify-content: space-between; font-size: 7px; letter-spacing: 0.12em; color: rgb(var(--pal-7aa0d2) / 0.3); margin-top: 4px; }

  /* region distribution */
  .f-regions { display: flex; flex-direction: column; gap: 7px; }
  .f-region-row { display: flex; align-items: center; gap: 10px; }
  .f-region-name { font-size: 8px; letter-spacing: 0.12em; color: rgb(var(--pal-a8c8f0) / 0.6); width: 76px; flex-shrink: 0; }
  .f-region-bar { flex: 1; height: 5px; border-radius: 3px; background: rgb(var(--pal-7aa0d2) / 0.08); overflow: hidden; }
  .f-region-fill { height: 100%; border-radius: 3px; transition: width 0.6s ease; }
  .f-region-nums { font-size: 7.5px; color: rgb(var(--pal-7aa0d2) / 0.4); width: 70px; text-align: right; flex-shrink: 0; }
  .f-btn { background: rgb(var(--pal-000000) / 0.25); border: 1px solid var(--bc, rgb(var(--pal-22c55e))); color: var(--bc, rgb(var(--pal-22c55e))); border-radius: 6px; padding: 7px 14px; font-size: 9px; letter-spacing: 0.16em; cursor: pointer; transition: all 0.2s; }
  .f-btn:hover { background: color-mix(in srgb, var(--bc, rgb(var(--pal-22c55e))) 14%, transparent); box-shadow: 0 0 14px color-mix(in srgb, var(--bc, rgb(var(--pal-22c55e))) 30%, transparent); }
  .f-btn-sm { padding: 4px 10px; font-size: 8px; }
  .f-toggle { background: rgb(var(--pal-000000) / 0.25); border: 1px solid rgb(var(--pal-7aa0d2) / 0.25); color: rgb(var(--pal-7aa0d2) / 0.95); border-radius: 999px; padding: 3px 10px; font-size: 7.5px; letter-spacing: 0.16em; cursor: pointer; transition: all 0.25s; }
  .f-toggle.on { border-color: rgb(var(--pal-22c55e)); color: rgb(var(--pal-22c55e)); box-shadow: 0 0 10px rgb(var(--pal-22c55e) / 0.25); }

  /* tasks */
  .f-task-tabs { display: flex; gap: 4px; margin-bottom: 8px; flex-wrap: wrap; }
  .f-task-tab { background: rgb(var(--pal-000000) / 0.25); border: 1px solid rgb(var(--pal-7aa0d2) / 0.12); color: rgb(var(--pal-7aa0d2) / 0.95); border-radius: 999px; padding: 3px 10px; font-size: 7.5px; letter-spacing: 0.14em; cursor: pointer; transition: all 0.2s; font-family: 'JetBrains Mono', monospace; }
  .f-task-tab:hover { border-color: rgb(var(--pal-7aa0d2) / 0.3); color: rgb(var(--pal-c8e6ff) / 0.7); }
  .f-task-tab.on { border-color: rgb(var(--pal-22c55e)); color: rgb(var(--pal-22c55e)); box-shadow: 0 0 8px rgb(var(--pal-22c55e) / 0.2); }
  .f-tasklist { display: flex; flex-direction: column; gap: 6px; max-height: 300px; overflow-y: auto; }
  .f-tasklist::-webkit-scrollbar { width: 3px; } .f-tasklist::-webkit-scrollbar-thumb { background: rgb(var(--pal-7aa0d2) / 0.12); }
  .f-task { background: rgb(var(--pal-000000) / 0.22); border: 1px solid rgb(var(--pal-7aa0d2) / 0.07); border-radius: 8px; padding: 7px 10px; }
  .f-task.run { border-color: rgb(var(--pal-00e5ff) / 0.18); }
  .f-task-top { display: flex; gap: 10px; font-size: 8px; letter-spacing: 0.1em; align-items: center; }
  .f-task-id { color: rgb(var(--pal-00e5ff)); }
  .f-task-kind { color: rgb(var(--pal-a8c8f0) / 0.55); }
  .f-task-status { margin-left: auto; }
  .f-task-status[data-s="queued"] { color: rgb(var(--pal-f59e0b)); } .f-task-status[data-s="running"] { color: rgb(var(--pal-00e5ff)); }
  .f-task-status[data-s="done"] { color: rgb(var(--pal-22c55e)); } .f-task-status[data-s="failed"] { color: rgb(var(--pal-ef4444)); }
  .f-task-payload { font-size: 8.5px; color: rgb(var(--pal-a8c8f0) / 0.45); margin: 3px 0 5px; }
  .f-task-bar { height: 3px; background: rgb(var(--pal-7aa0d2) / 0.08); border-radius: 2px; overflow: hidden; }
  .f-task-fill { height: 100%; border-radius: 2px; transition: width 0.4s ease; }
  .f-task-fill[data-s="running"] { background: linear-gradient(90deg, rgb(var(--pal-00e5ff)), rgb(var(--pal-22c55e))); }
  .f-task-fill[data-s="done"] { background: rgb(var(--pal-22c55e)); } .f-task-fill[data-s="failed"] { background: rgb(var(--pal-ef4444)); }
  .f-task-fill[data-s="queued"] { background: rgb(var(--pal-f59e0b)); }
  .f-task-assignee { font-size: 7.5px; color: rgb(var(--pal-a855f7) / 0.8); }

  /* scale events */
  .f-scale-events { display: flex; flex-direction: column; gap: 4px; margin-top: 8px; max-height: 120px; overflow-y: auto; }
  .f-scale-row { display: flex; gap: 10px; font-size: 8px; padding: 3px 0; border-bottom: 1px solid rgb(var(--pal-7aa0d2) / 0.05); }
  .f-scale-n { color: rgb(var(--pal-00e5ff)); flex-shrink: 0; }

  /* roster */
  .f-filters { display: flex; gap: 6px; }
  .f-roster { display: grid; grid-template-columns: repeat(auto-fill, minmax(158px, 1fr)); gap: 8px; max-height: 380px; overflow-y: auto; padding-right: 2px; }
  .f-roster::-webkit-scrollbar { width: 3px; } .f-roster::-webkit-scrollbar-thumb { background: rgb(var(--pal-7aa0d2) / 0.12); }
  .f-agent { background: rgb(var(--pal-000000) / 0.22); border: 1px solid rgb(var(--pal-7aa0d2) / 0.08); border-radius: 8px; padding: 8px 10px; cursor: pointer; transition: all 0.2s; }
  .f-agent:hover { border-color: rgb(var(--pal-22c55e) / 0.35); transform: translateY(-1px); }
  .f-agent.sel { border-color: rgb(var(--pal-22c55e)); box-shadow: 0 0 14px rgb(var(--pal-22c55e) / 0.15); }
  .f-agent.off { opacity: 0.45; }
  .f-agent-row1 { display: flex; gap: 8px; font-size: 9px; align-items: center; }
  .f-agent-id { color: rgb(var(--pal-22c55e)); font-weight: 600; }
  .f-agent-role { color: rgb(var(--pal-a8c8f0) / 0.55); font-size: 8px; }
  .f-agent-dot { width: 6px; height: 6px; border-radius: 50%; margin-left: auto; }
  .f-agent-row2 { display: flex; gap: 8px; font-size: 7.5px; margin: 3px 0; }
  .f-agent-spark { width: 100%; height: 22px; display: block; }

  /* detail drawer */
  .f-detail { margin-top: 10px; border: 1px solid rgb(var(--pal-22c55e) / 0.3); border-radius: 10px; padding: 10px 12px; background: rgb(var(--pal-22c55e) / 0.04); animation: f-in 0.25s ease; }
  @keyframes f-in { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: none; } }
  .f-detail-head { display: flex; gap: 10px; font-size: 10px; align-items: center; margin-bottom: 8px; }
  .f-detail-close { margin-left: auto; cursor: pointer; color: rgb(var(--pal-7aa0d2) / 0.4); padding: 0 4px; }
  .f-detail-close:hover { color: rgb(var(--pal-ef4444)); }
  .f-detail-grid { display: grid; grid-template-columns: auto 1fr auto 1fr; gap: 4px 12px; font-size: 8.5px; margin-bottom: 10px; }
  .f-detail-actions { display: flex; gap: 8px; }

  /* rollouts */
  .f-rollouts { display: flex; flex-direction: column; gap: 8px; }
  .f-rollout { background: rgb(var(--pal-000000) / 0.22); border: 1px solid rgb(var(--pal-7aa0d2) / 0.08); border-radius: 8px; padding: 8px 10px; }
  .f-rollout[data-state="rolled-back"] { border-color: rgb(var(--pal-ef4444) / 0.35); }
  .f-rollout[data-state="complete"] { border-color: rgb(var(--pal-22c55e) / 0.35); }
  .f-ro-top { display: flex; gap: 10px; font-size: 8.5px; align-items: center; margin-bottom: 6px; }
  .f-ro-state { margin-left: auto; }
  .f-ro-state[data-state="running"] { color: rgb(var(--pal-00e5ff)); } .f-ro-state[data-state="complete"] { color: rgb(var(--pal-22c55e)); }
  .f-ro-state[data-state="rolled-back"] { color: rgb(var(--pal-ef4444)); } .f-ro-state[data-state="paused"] { color: rgb(var(--pal-f59e0b)); }
  .f-ro-stages { display: flex; gap: 3px; align-items: center; }
  .f-ro-stage { flex: 1; height: 4px; border-radius: 2px; background: rgb(var(--pal-7aa0d2) / 0.1); transition: background 0.4s; }
  .f-ro-stage.on { background: rgb(var(--pal-22c55e)); box-shadow: 0 0 6px rgb(var(--pal-22c55e) / 0.4); }
  .f-ro-stage.cur { background: rgb(var(--pal-00e5ff)); animation: f-pulse 1.2s ease-in-out infinite; }
  @keyframes f-pulse { 0%,100% { opacity: 1; } 50% { opacity: 0.4; } }
  .f-ro-pct { font-size: 8px; color: rgb(var(--pal-a8c8f0) / 0.6); margin-left: 8px; min-width: 34px; text-align: right; }
  .f-ro-actions { display: flex; gap: 6px; margin-top: 7px; }

  /* journal */
  .f-journal { display: flex; flex-direction: column; gap: 3px; max-height: 190px; overflow-y: auto; font-size: 8.5px; }
  .f-journal::-webkit-scrollbar { width: 3px; } .f-journal::-webkit-scrollbar-thumb { background: rgb(var(--pal-7aa0d2) / 0.12); }
  .f-j-line { display: flex; gap: 10px; padding: 2px 0; border-bottom: 1px solid rgb(var(--pal-7aa0d2) / 0.04); }
  .f-j-line span:last-child { color: rgb(var(--pal-c8e1f5) / 0.65); }
  .f-j-line[data-tone="ok"] span:last-child { color: rgb(var(--pal-22c55e)); }
  .f-j-line[data-tone="warn"] span:last-child { color: rgb(var(--pal-f59e0b)); }
  .f-j-line[data-tone="err"] span:last-child { color: rgb(var(--pal-ef4444)); }
  .f-journal-foot { margin-top: 6px; padding-top: 6px; border-top: 1px solid rgb(var(--pal-7aa0d2) / 0.06); font-size: 7px; letter-spacing: 0.08em; }

  @media (max-width: 1080px) {
    .f-grid { grid-template-columns: 1fr; }
    .f-stats { grid-template-columns: repeat(2, 1fr); }
    .f-cb-grid { grid-template-columns: repeat(4, 1fr); }
  }
  @media (max-width: 620px) {
    .fleet-page { padding: 14px; }
    .f-stats { grid-template-columns: 1fr 1fr; }
    .f-detail-grid { grid-template-columns: auto 1fr; }
    .f-roster { grid-template-columns: 1fr 1fr; }
    .f-cb-grid { grid-template-columns: repeat(3, 1fr); }
    .f-att-grid { grid-template-columns: repeat(4, 1fr); }
    .f-health { flex-direction: column; }
  }
  @media (prefers-reduced-motion: reduce) {
    .f-detail { animation: none; }
    .f-ro-stage.cur { animation: none; }
    * { transition: none !important; }
  }
</style>
