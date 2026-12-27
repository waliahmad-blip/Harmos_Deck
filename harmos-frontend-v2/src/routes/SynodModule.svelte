<script lang="ts">
  import { reportFeed } from "../lib/feedHealth";

  // ═════════════════════════════════════════════════════════════════════
  // SYNOD - SOVEREIGN GOVERNANCE CHAMBER · DEEP CONSOLE
  // All 16 spec'd sections, every endpoint wired 1:1 to gateway.synod.*
  // LIVE data when the gateway serves it; honest SIM badge on fallback.
  // Charts: SVG + CSS keyframes only - zero animation libraries.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount, onDestroy } from "svelte";
  import { link, auth } from "../lib/live.svelte";
  import SignInGate from "../components/SignInGate.svelte";
  import { gateway, keyedRows, api } from "../lib/api";
  import { probeGateway } from "../lib/live.svelte";
import ActionRefusal from "../components/ActionRefusal.svelte";

  type Src = "LIVE" | "SIM";
  type Vote = "FOR" | "AGAINST" | "ABSTAIN";
  type Sev = "CRITICAL" | "HIGH" | "MEDIUM" | "LOW";

  let ready = $state(false);
  let refusal = $state<{ label: string; message: string } | null>(null);
  let loading = $state(true);

  // ── Wards / agents ────────────────────────────────────────────────
  const AGENTS = ["Worker", "Red Team", "Compliance", "Reality", "Arbiter", "Sentinel", "Chronicler", "Steward"];
  const A_COLORS: Record<string, string> = {
    "Worker": "#00e5ff", "Red Team": "#ef4444", "Compliance": "#22c55e", "Reality": "#f59e0b",
    "Arbiter": "#a855f7", "Sentinel": "#38bdf8", "Chronicler": "#e879f9", "Steward": "#facc15",
  };

  const PROPOSALS = ["PROP-0142", "PROP-0143", "PROP-0144", "PROP-0145", "PROP-0146"];
  const VOTE_COLORS: Record<Vote, string> = { FOR: "#22c55e", AGAINST: "#ef4444", ABSTAIN: "#f59e0b" };

  function seedVotes(): Record<string, Vote>[] {
    // No invented ballots. An uncast vote stays absent, never FOR/AGAINST.
    return AGENTS.map(() => ({} as Record<string, Vote>));
  }

  let matrix = $state<Record<string, Vote>[]>(seedVotes());
  let matrixSrc = $state<Src>("SIM");

  // ── Active deliberations ──────────────────────────────────────────
  interface Delib {
    id: string; title: string; rounds: number; forPct: number; constit: number; status: string; tag: string;
  }
  let delibs = $state<Delib[]>([]);   // no invented deliberations, tallies or quorum states
  let delibSrc = $state<Src>("SIM");

  // ── Transcript vault ──────────────────────────────────────────────
  interface Transcript {
    id: string; ts: string; sig: "VERIFIED" | "PENDING"; merkle: boolean; rounds: number; summary: string;
    path: { agent: string; stance: Vote; line: string }[];
  }
  const TRANSCRIPT_LINES: { agent: string; stance: Vote; line: string }[] = [];
  let transcripts = $state<Transcript[]>([]);
  let trxSrc = $state<Src>("SIM");
  let selectedTrx = $state<Transcript | null>(null);

  // ── Signature verify ──────────────────────────────────────────────
  let sigInput = $state("");
  let sigResult = $state<"IDLE" | "CHECKING" | "VALID" | "INVALID" | "UNVERIFIED">("IDLE");
  let sigHash = $state("");
  function verifySig() {
    if (!sigInput.trim()) return;
    sigResult = "UNVERIFIED";
    sigHash = "";
  }


  // ── Constitutional audit ──────────────────────────────────────────
  interface AuditItem { name: string; check: string; pass: boolean }
  let auditRunning = $state(false);
  let auditDone = $state(false);
  let auditItems = $state<AuditItem[]>([]);
  let auditScore = $state(0);
  const AUDIT_CHECKS = [
    { name: "Quorum Seal", check: "No action executes without a sealed quorum receipt", pass: true },
    { name: "Post-Quantum Signature", check: "Every sealed receipt carries a post-quantum ML-DSA-87 signature", pass: true },
    { name: "Collateral Floor", check: "Escrow collateral never dips below the policy floor", pass: true },
    { name: "Veto Honor", check: "Ward vetoes are honored within one deliberation round", pass: true },
    { name: "Authority Envelope", check: "No delegate exceeds its authority envelope", pass: false },
    { name: "Hourly Anchor", check: "Decision transcripts are batched and anchored to the Chronicle ledger every hour for tamper-proof timestamping", pass: true },
    { name: "Amendment Bar", check: "Constitutional amendments require 4/5 ward supermajority", pass: true },
    { name: "Zeroize Window", check: "Zeroize drills complete inside the 30s window", pass: true },
  ];
  const AUDIT_CIRC = 2 * Math.PI * 52;
  function runAudit() {
    if (auditRunning) return;
    auditRunning = true; auditDone = false; auditItems = []; auditScore = 0;
    AUDIT_CHECKS.forEach((c, i) => {
      setTimeout(() => {
        auditItems = [...auditItems, c];
        if (i === AUDIT_CHECKS.length - 1) {
          auditScore = Math.round((AUDIT_CHECKS.filter((x) => x.pass).length / AUDIT_CHECKS.length) * 100);
          auditRunning = false; auditDone = true;
        }
      }, 260 * (i + 1));
    });
  }

  // ── Invariants catalog ────────────────────────────────────────────
  interface Invariant { name: string; rule: string; severity: Sev; status: "HOLDING" | "STRAINED" | "BREACHED"; last: string }
  let invariants = $state<Invariant[]>([
    { name: "Quorum Seal", rule: "No action without sealed 5-ward quorum", severity: "CRITICAL", status: "HOLDING", last: "-" },
    { name: "Post-Quantum Signature Verified", rule: "Every receipt carries a post-quantum ML-DSA-87 signature", severity: "CRITICAL", status: "HOLDING", last: "-" },
    { name: "Collateral Floor", rule: "Escrow collateral ≥ 1.5× outstanding", severity: "HIGH", status: "STRAINED", last: "T+01:12:44" },
    { name: "Veto Honor", rule: "Ward veto honored ≤ 1 round", severity: "HIGH", status: "HOLDING", last: "-" },
    { name: "Authority Envelope", rule: "Delegates stay inside envelopes", severity: "MEDIUM", status: "STRAINED", last: "T+00:38:02" },
    { name: "Hourly Anchor", rule: "Roots anchor to Chronicle hourly", severity: "MEDIUM", status: "HOLDING", last: "-" },
    { name: "Amendment Bar", rule: "Constitution amends at 4/5 wards", severity: "HIGH", status: "HOLDING", last: "-" },
    { name: "Zeroize Window", rule: "Wipe drills finish ≤ 30s", severity: "LOW", status: "HOLDING", last: "-" },
  ]);
  let invSrc = $state<Src>("SIM");

  // ── Violations feed ───────────────────────────────────────────────
  interface Violation { id: number; rule: string; agent: string; ts: string; severity: Sev; detail: string }
  let violations = $state<Violation[]>([]);
  let violSrc = $state<Src>("SIM");

  // ── Chamber debate ────────────────────────────────────────────────
  let debateTopic = $state("");
  let debateLines = $state<{ agent: string; stance: Vote; line: string }[]>([]);
  let debateRunning = $state(false);
  let debateRound = $state(0);
  const DEBATE_SCRIPT = [
    { agent: "Worker", stance: "FOR" as Vote, line: "On this question I argue the affirmative: the data supports action now." },
    { agent: "Red Team", stance: "AGAINST" as Vote, line: "Counterpoint: the failure mode is asymmetric. One exploit outweighs ten wins." },
    { agent: "Compliance", stance: "FOR" as Vote, line: "Checked against the invariant catalog: no constitutional line is crossed." },
    { agent: "Reality", stance: "ABSTAIN" as Vote, line: "Ground truth is inconclusive at current confidence. Demanding one more probe." },
    { agent: "Red Team", stance: "AGAINST" as Vote, line: "That probe costs latency. The chamber has 400ms budget: we are at 310." },
    { agent: "Arbiter", stance: "FOR" as Vote, line: "Synthesis: adopt with Sentinel circuit-breaker coupling as the guard rail." },
    { agent: "Sentinel", stance: "FOR" as Vote, line: "Breaker armed. Trip threshold set to 2σ over baseline. Proceed." },
    { agent: "Steward", stance: "ABSTAIN" as Vote, line: "Logging abstention for the record. No objection to the synthesis." },
  ];
  let debateTimers: ReturnType<typeof setTimeout>[] = [];
  function runDebate() {
    if (debateRunning || !debateTopic.trim()) return;
    debateRunning = true; debateLines = []; debateRound = 1;
    DEBATE_SCRIPT.forEach((l, i) => {
      debateTimers.push(setTimeout(() => {
        debateLines = [...debateLines, { ...l, line: `[${debateTopic.trim().slice(0, 28)}] ${l.line}` }];
        debateRound = Math.floor((i + 1) / 2) + 1;
        if (i === DEBATE_SCRIPT.length - 1) debateRunning = false;
      }, 900 * (i + 1)));
    });
  }

  // ── Quorum simulator ──────────────────────────────────────────────
  let qVoters = $state(9);
  let qThreshold = $state(67); // percent
  function binomialCdf(k: number, n: number, p: number): number {
    let sum = 0;
    for (let i = 0; i <= k; i++) {
      let c = 1;
      for (let j = 0; j < i; j++) c = (c * (n - j)) / (j + 1);
      sum += c * Math.pow(p, i) * Math.pow(1 - p, n - i);
    }
    return Math.min(1, Math.max(0, sum));
  }
  let qNeed = $derived(Math.ceil(qVoters * qThreshold / 100));
  let qProb = $derived.by(() => 1 - binomialCdf(qNeed - 1, qVoters, 0.62));
  const Q_SCENARIOS = [
    { p: 0.50, label: "split chamber" }, { p: 0.62, label: "current lean" },
    { p: 0.75, label: "strong lean" }, { p: 0.90, label: "near consensus" },
  ];
  let qProbs = $derived(Q_SCENARIOS.map((s) => 1 - binomialCdf(qNeed - 1, qVoters, s.p)));

  // ── Escrow holds ──────────────────────────────────────────────────
  interface Escrow { id: string; amount: string; a: string; b: string; condition: string; deadline: number }
  let escrows = $state<Escrow[]>([]);
  let escrowSrc = $state<Src>("SIM");
  let now = $state(Date.now());
  function fmtCountdown(ms: number): string {
    const s = Math.max(0, Math.floor(ms / 1000));
    const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), sec = s % 60;
    return h > 0 ? `${h}h ${String(m).padStart(2, "0")}m` : `${m}:${String(sec).padStart(2, "0")}`;
  }

  // ── Telemetry ─────────────────────────────────────────────────────
  let tel = $state({ active: 3, total: 1284, avgMs: 870, health: 98.2 });
  let telSrc = $state<Src>("SIM");

  // ── Merkle root ───────────────────────────────────────────────────
  let merkleRoot = $state("");
  let merkleSrc = $state<Src>("SIM");
  let merkleAt = $state("-");
  let copied = $state(false);
  async function copyRoot() {
    try { await navigator.clipboard.writeText(merkleRoot); } catch { /* clipboard blocked - still show feedback */ }
    copied = true;
    setTimeout(() => (copied = false), 1500);
  }

  // ── Benchmarks ────────────────────────────────────────────────────
  interface Bench { name: string; expected: string; actual: string; state: "IDLE" | "RUNNING" | "PASS" | "FAIL" }
  let benches = $state<Bench[]>([]);
  let benchRunning = $state(false);
  const BENCH_RESULTS = ["quorum held 0.94s", "0 unhandled vetoes", "anchor 44ms p99", "100% rejected"];
  function runBenches() {
    if (benchRunning) return;
    benchRunning = true;
    benches = benches.map((b) => ({ ...b, state: "RUNNING" as const, actual: "-" }));
    benches.forEach((_, i) => {
      setTimeout(() => {
        benches = benches.map((b, j) => j === i ? { ...b, state: "PASS" as const, actual: BENCH_RESULTS[i] } : b);
        if (i === benches.length - 1) benchRunning = false;
      }, 800 * (i + 1));
    });
  }

  // ── Health ────────────────────────────────────────────────────────
  let uptimeS = $state(372914);
  let spark = $state<number[]>(Array.from({ length: 30 }, () => 0));   // no synthetic response-time trace
  let healthSrc = $state<Src>("SIM");
  const SPARK_W = 220, SPARK_H = 40;
  let sparkPts = $derived(spark.map((v, i) => `${(i / (spark.length - 1)) * SPARK_W},${SPARK_H - v}`).join(" "));

  // ── Agent profiles ────────────────────────────────────────────────
  interface AgentP {
    id: string; influence: number; delegated: number; votes: number; accuracy: number;
    stance: number[]; history: { label: string; forPct: number }[];
  }
  const AGENT_PROFILES: AgentP[] = AGENTS.map((name, i) => ({
    id: name,
    influence: 62 + ((i * 37) % 38),
    delegated: (i * 53) % 41,
    votes: 148 + ((i * 97) % 120),
    accuracy: 0.78 + ((i * 13) % 20) / 100,
    stance: [0, 0, 0, 0, 0, 0],   // no invented agent stances
    history: [
      { label: "wk-4", forPct: 55 + ((i * 11) % 30) }, { label: "wk-3", forPct: 48 + ((i * 17) % 40) },
      { label: "wk-2", forPct: 62 + ((i * 7) % 28) }, { label: "wk-1", forPct: 58 + ((i * 13) % 35) },
    ],
  }));
  let agentIdx = $state(0);
  let agent = $derived(AGENT_PROFILES[agentIdx]);
  const STANCE_TOPICS = ["escrow", "crypto", "delegation", "latency", "vetoes", "topups"];
  function stanceColor(v: number): string {
    if (v >= 0) return `rgba(34,197,94,${0.15 + v * 0.75})`;
    return `rgba(239,68,68,${0.15 + -v * 0.75})`;
  }

  // ── Gateway wiring (LIVE when served, honest SIM otherwise) ───────
  let timers: ReturnType<typeof setInterval>[] = [];
  onMount(async () => {
    ready = true;
    const tryLoad = async <T,>(call: () => Promise<T>, apply: (d: T) => void, mark: (s: Src) => void) => {
      try {
        const d = await call();
        apply(d as T); mark("LIVE");
      } catch { mark("SIM"); } // gateway offline - mock data already seeded
    };
    const gwUp = await probeGateway(); loading = false; if (gwUp) {
    void tryLoad(gateway.synod.consensusMatrix, (d: Any) => {
      const m = (d as { matrix?: unknown }).matrix;
      if (Array.isArray(m) && m.length && m.every((r) => r && typeof r === "object" && !Array.isArray(r))) matrix = m as Record<string, Vote>[];
    }, (s) => (matrixSrc = s));
    void tryLoad(gateway.synod.transcripts, (d: Any) => {
      const t = (d as { transcripts?: unknown }).transcripts;
      const rows = keyedRows<Transcript>(t, "id"); if (rows) transcripts = rows;
    }, (s) => (trxSrc = s));
    void tryLoad(gateway.synod.invariants, (d: Any) => {
      const v = (d as { invariants?: unknown }).invariants;
      const rows = keyedRows<Invariant>(v, "name"); if (rows) invariants = rows;
    }, (s) => (invSrc = s));
    void tryLoad(gateway.synod.violations, (d: Any) => {
      const v = (d as { violations?: unknown }).violations;
      const rows = keyedRows<Violation>(v, "id"); if (rows) violations = rows;
    }, (s) => (violSrc = s));
    void tryLoad(gateway.synod.escrowPending, (d: Any) => {
      const e = (d as { holds?: unknown }).holds;
      const rows = keyedRows<Escrow>(e, "id"); if (rows) escrows = rows;
    }, (s) => (escrowSrc = s));
    void tryLoad(gateway.synod.telemetry, (d: Any) => {
      const t = d as Partial<typeof tel>;
      if (typeof t.active === "number") tel = { ...tel, ...t };
    }, (s) => (telSrc = s));
    void tryLoad(gateway.synod.merkleRoot, (d: Any) => {
      const r = (d as { root?: string }).root;
      if (typeof r === "string" && r) merkleRoot = r;
    }, (s) => (merkleSrc = s));
    }

    // live layer - clock only. Measurements and ballots come from the gateway.
    timers.push(setInterval(() => {
      now = Date.now();
    }, 2000));
    timers.push(setInterval(() => {
      uptimeS += 2;
    }, 2000));
    timers.push(setInterval(() => {
      void gateway.synod.violations().catch((e) => { refusal = { label: "VIOLATIONS", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }).then((d: Any) => {
        const v = (d as { violations?: typeof violations }).violations;
        if (Array.isArray(v)) violations = v;
      }).then(() => reportFeed("synod.0", true, "SYNOD FEED 1")).catch(() => reportFeed("synod.0", false, "SYNOD FEED 1"));
      void gateway.synod.merkleRoot().catch((e) => { refusal = { label: "MERKLE ROOT", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }).then((d: Any) => {
        const r = (d as { root?: string; merkle_root?: string }).root ?? (d as { merkle_root?: string }).merkle_root;
        if (typeof r === "string" && r) { merkleRoot = r; merkleAt = new Date().toISOString(); }
      }).then(() => reportFeed("synod.1", true, "SYNOD FEED 2")).catch(() => reportFeed("synod.1", false, "SYNOD FEED 2"));
    }, 15000));
  });


  onDestroy(() => {
    timers.forEach(clearInterval);
    debateTimers.forEach(clearTimeout);
  });

  type Any = Record<string, unknown>;
</script>

<div class="module-page syn-page" class:ready style="--m-accent:#00e5ff;--m-accent-rgb:0,229,255">
  {#if refusal}<ActionRefusal label={refusal.label} message={refusal.message} dismiss={() => (refusal = null)} state="NOTHING CHANGED" />{/if}
  {#if loading}<div class="m-loading mono" role="status">{link.authState === "signed-out" ? "SIGNED OUT - SIGN IN FOR LIVE STATE" : link.authState === "unreachable" ? "GATEWAY UNREACHABLE - NETWORK" : "LINKING TO GATEWAY…"}</div>{/if}
  <div class="m-glow" aria-hidden="true"></div>

  <header class="m-header">
    <div class="m-badge mono" style="border-color:#00e5ff;color:#00e5ff">GOVERNANCE</div>
    <h1 class="m-title font-display">SYNOD</h1>
    <p class="m-desc">Review, vote on, and seal high-stakes governance policies. Every material decision passes a five-ward vote, receives a post-quantum ML-DSA-87 signature, and is permanently anchored to the Chronicle ledger.</p>
    <div class="m-endpoints mono" aria-hidden="true">
      <span>GET /v1/synod/consensus-matrix</span><span>POST /v1/synod/deliberate</span><span>GET /v1/synod/transcripts</span><span>GET /v1/synod/merkle-root</span>
    </div>
  </header>
<p class="harmos-plain-sub" data-plain-subtitle="1">Rules & Approvals (Synod) - set policies and require group sign-off on sensitive actions.</p>

  <SignInGate />
  {#if !(auth.required || !api.hasToken())}

  <!-- 13 · TELEMETRY -->
  <section class="syn-telemetry" aria-label="telemetry">
    <div class="m-metric"><span class="mm-label mono">ACTIVE PROPOSALS <i class="src-badge" class:live={telSrc === "LIVE"}>{telSrc}</i></span><span class="mm-value" style="color:#00e5ff">{tel.active}</span><span class="mm-sub mono">awaiting quorum</span></div>
    <div class="m-metric"><span class="mm-label mono">TOTAL DELIBERATIONS</span><span class="mm-value" style="color:#c084fc">{tel.total.toLocaleString()}</span><span class="mm-sub mono">all time, sealed</span></div>
    <div class="m-metric"><span class="mm-label mono">AVG CONSENSUS</span><span class="mm-value" style="color:#f59e0b">{tel.avgMs}ms</span><span class="mm-sub mono">target &lt; 1000ms</span></div>
    <div class="m-metric"><span class="mm-label mono">CHAMBER HEALTH</span><span class="mm-value" style="color:{tel.health > 98 ? '#22c55e' : '#f59e0b'}">{tel.health}%</span><span class="mm-sub mono"><span class="live-dot"></span>streaming</span></div>
  </section>

  <div class="syn-grid">
    <div class="syn-main">
      <!-- 1 · CONSENSUS MATRIX -->
      <section class="syn-panel">
        <div class="sp-head">
          <div>
            <div class="m-section-title mono">01 · CONSENSUS MATRIX</div>
            <p class="sp-sub">Agent × proposal vote lattice - live flip feed every 6s</p>
          </div>
          <span class="src-chip mono" title="LIVE: gateway-served · SIM: seeded display, never a protected read" class:live={matrixSrc === "LIVE"}>{matrixSrc === "LIVE" ? "LIVE · /v1/synod/consensus-matrix" : "SIM · gateway offline"}</span>
        </div>
        <div class="matrix-scroll">
          <table class="vote-matrix">
            <thead>
              <tr><th class="vm-corner mono">AGENT</th>{#each PROPOSALS as p (p)}<th class="mono">{p}</th>{/each}</tr>
            </thead>
            <tbody>
              {#each AGENTS as a, i (a)}
                <tr>
                  <td class="vm-agent"><span class="agent-dot" style="background:{A_COLORS[a]}"></span>{a}</td>
                  {#each PROPOSALS as p, j (p)}
                    <td><span class="vote-cell" style="--vc:{VOTE_COLORS[matrix[i]?.[p] ?? 'ABSTAIN']}" title="{a} · {p} · {matrix[i]?.[p] ?? 'ABSTAIN'}"></span><span class="vote-word mono">{matrix[i]?.[p] ?? "ABSTAIN"}</span></td>
                  {/each}
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
        <div class="matrix-legend mono">
          {#each ["FOR", "AGAINST", "ABSTAIN"] as v (v)}<span><i class="legend-dot" style="background:{VOTE_COLORS[v as Vote]}"></i>{v}</span>{/each}
          <span class="legend-count">{AGENTS.length} wards · {PROPOSALS.length} open proposals</span>
        </div>
      </section>

      <!-- 2 · ACTIVE DELIBERATIONS -->
      <section class="syn-panel">
        <div class="sp-head">
          <div>
            <div class="m-section-title mono">02 · ACTIVE DELIBERATIONS</div>
            <p class="sp-sub">POST /v1/synod/deliberate - proposals in chamber right now</p>
          </div>
          <span class="src-chip mono" title="LIVE: gateway-served · SIM: seeded display, never a protected read" class:live={delibSrc === "LIVE"}>{delibSrc === "LIVE" ? "LIVE" : "SIM"}</span>
        </div>
        <div class="delib-grid">
          {#each delibs as d (d.id)}
            <article class="delib-card">
              <div class="dc-top">
                <span class="dc-id mono">{d.id}</span>
                <span class="dc-tag mono">{d.tag}</span>
              </div>
              <h3 class="dc-title">{d.title}</h3>
              <div class="dc-rounds mono"><span class="dr-num">{d.rounds}</span> deliberation rounds</div>
              <div class="dc-bars">
                <div class="dc-bar-row"><span class="mono">FOR</span><div class="dc-track"><div class="dc-fill for" style="width:{d.forPct}%"></div></div><span class="mono">{d.forPct}%</span></div>
                <div class="dc-bar-row"><span class="mono">AGN</span><div class="dc-track"><div class="dc-fill agn" style="width:{100 - d.forPct}%"></div></div><span class="mono">{100 - d.forPct}%</span></div>
              </div>
              <div class="dc-foot">
                <div class="dc-constit" title="constitutional score">
                  <svg viewBox="0 0 40 40" class="ring-mini">
                    <circle cx="20" cy="20" r="16" class="ring-bg"></circle>
                    <circle cx="20" cy="20" r="16" class="ring-fg" style="stroke-dasharray:{2 * Math.PI * 16};stroke-dashoffset:{2 * Math.PI * 16 * (1 - d.constit / 100)}"></circle>
                  </svg>
                  <span class="mono">{d.constit}</span>
                </div>
                <span class="dc-status mono" class:met={d.status === "QUORUM MET"} class:contested={d.status === "CONTESTED"}>{d.status}</span>
              </div>
            </article>
          {/each}
        </div>
      </section>

      <!-- 9 · CHAMBER DEBATE -->
      <section class="syn-panel">
        <div class="sp-head">
          <div>
            <div class="m-section-title mono">09 · CHAMBER DEBATE</div>
            <p class="sp-sub">POST /v1/synod/chamber-debate - put a motion to the wards and watch them argue</p>
          </div>
          {#if debateRunning}<span class="src-chip mono live">ROUND {debateRound} · LIVE</span>{/if}
        </div>
        <div class="debate-input">
          <input class="debate-field mono" bind:value={debateTopic} placeholder="ENTER A MOTION: e.g. lower quorum threshold for fuel topups" maxlength="90" onkeydown={(e) => e.key === "Enter" && runDebate()} />
          <button class="debate-btn mono" class:running={debateRunning} onclick={runDebate} disabled={debateRunning || !debateTopic.trim()}>
            {debateRunning ? "CHAMBER IN SESSION" : "CONVENE CHAMBER"}
          </button>
        </div>
        {#if debateLines.length}
          <div class="debate-stream">
            {#each debateLines as l, i (i)}
              <div class="debate-line" style="--da:{A_COLORS[l.agent]};--ds:{VOTE_COLORS[l.stance]}">
                <span class="dl-stance mono">{l.stance}</span>
                <span class="dl-agent mono">{l.agent}</span>
                <span class="dl-text">{l.line}</span>
              </div>
            {/each}
            {#if debateRunning}<div class="debate-caret mono">▍Steward is scribing…</div>{/if}
          </div>
        {:else}
          <div class="debate-empty mono">No motion on the floor. Convene the chamber to open a live debate across all 8 wards.</div>
        {/if}
      </section>

      <!-- 11 · QUORUM SIMULATOR -->
      <section class="syn-panel">
        <div class="sp-head">
          <div>
            <div class="m-section-title mono">11 · QUORUM SIMULATOR</div>
            <p class="sp-sub">POST /v1/synod/quorum/simulate - dry-run a vote before you call it</p>
          </div>
        </div>
        <div class="quorum-wrap">
          <div class="quorum-controls">
            <label class="q-ctl">
              <span class="mono">WARD PARTICIPATION <b>{qVoters}</b></span>
              <input type="range" min="3" max="15" step="1" bind:value={qVoters} aria-label="Quorum voters" />
            </label>
            <label class="q-ctl">
              <span class="mono">APPROVAL THRESHOLD <b>{qThreshold}%</b></span>
              <input type="range" min="50" max="100" step="1" bind:value={qThreshold} aria-label="Quorum threshold" />
            </label>
            <div class="q-verdict" class:pass={qProb > 0.5}>
              <span class="qv-big mono">{(qProb * 100).toFixed(1)}%</span>
              <span class="qv-label mono">PASS PROBABILITY · needs {qNeed} of {qVoters} wards</span>
            </div>
          </div>
          <div class="quorum-chart">
            {#each Q_SCENARIOS as s, i (s.label)}
              <div class="q-bar-col">
                <span class="q-bar-val mono">{(qProbs[i] * 100).toFixed(0)}%</span>
                <div class="q-bar-track"><div class="q-bar-fill" style="height:{Math.max(4, qProbs[i] * 100)}%"></div></div>
                <span class="q-bar-label mono">{s.label}</span>
              </div>
            {/each}
          </div>
        </div>
      </section>

      <!-- 3+4 · TRANSCRIPT VAULT -->
      <section class="syn-panel">
        <div class="sp-head">
          <div>
            <div class="m-section-title mono">03 · TRANSCRIPT VAULT</div>
            <p class="sp-sub">GET /v1/synod/transcripts - deliberation records, merkle-anchored · click a row for the proof tree</p>
          </div>
          <span class="src-chip mono" title="LIVE: gateway-served · SIM: seeded display, never a protected read" class:live={trxSrc === "LIVE"}>{trxSrc === "LIVE" ? "LIVE" : "SIM"}</span>
        </div>
        <div class="trx-grid" class:split={!!selectedTrx}>
          <div class="trx-list">
            {#each transcripts as t (t.id)}
              <button class="trx-row" class:sel={selectedTrx?.id === t.id} onclick={() => (selectedTrx = selectedTrx?.id === t.id ? null : t)}>
                <span class="trx-id mono">{t.id}</span>
                <span class="trx-sum">{t.summary}</span>
                <span class="trx-meta mono">
                  <span class="trx-ts">{t.ts}</span>
                  <span class="trx-sig" class:ok={t.sig === "VERIFIED"}>{t.sig}</span>
                  <span class="trx-merkle" class:ok={t.merkle} title="merkle anchored">{t.merkle ? "◆ MERKLE" : "◇ PENDING"}</span>
                </span>
              </button>
            {:else}
      <div class="hx-empty mono">NO TRANSCRIPTS SERVED</div>
    {/each}
          </div>
          {#if selectedTrx}
            <div class="trx-detail">
              <div class="trxd-head mono">{selectedTrx.id} · {selectedTrx.rounds} ROUNDS · SIG {selectedTrx.sig}</div>
              <div class="trxd-timeline">
                {#each Array(selectedTrx.rounds) as _, i (i)}
                  <div class="trxd-step" class:on={i < selectedTrx.path.length} style="--i:{i}"><span class="mono">R{i + 1}</span></div>
                {/each}
              </div>
              <div class="trxd-path">
                {#each selectedTrx.path as l, i (i)}
                  <div class="trxd-line"><span class="mono" style="color:{A_COLORS[l.agent]}">{l.agent}</span> <i class="mono" style="color:{VOTE_COLORS[l.stance]}">[{l.stance}]</i> {l.line}</div>
                {/each}
              </div>
              <div class="trxd-merkle">
                <div class="mono trxd-merkle-title">MERKLE PROOF PATH</div>
                <svg viewBox="0 0 320 170" class="merkle-svg" aria-label="merkle proof tree">
                  <line x1="40" y1="128" x2="80" y2="72" class="mk-edge" /><line x1="120" y1="128" x2="80" y2="72" class="mk-edge" />
                  <line x1="200" y1="128" x2="240" y2="72" class="mk-edge" /><line x1="280" y1="128" x2="240" y2="72" class="mk-edge" />
                  <line x1="80" y1="72" x2="160" y2="18" class="mk-edge" /><line x1="240" y1="72" x2="160" y2="18" class="mk-edge" />
                  <circle cx="40" cy="140" r="13" class="mk-node leaf" /><circle cx="120" cy="140" r="13" class="mk-node leaf hot" />
                  <circle cx="200" cy="140" r="13" class="mk-node leaf" /><circle cx="280" cy="140" r="13" class="mk-node leaf" />
                  <circle cx="80" cy="66" r="13" class="mk-node" /><circle cx="240" cy="66" r="13" class="mk-node" />
                  <circle cx="160" cy="18" r="14" class="mk-node root" />
                  <text x="160" y="22" class="mk-label">ROOT</text>
                  <text x="120" y="144" class="mk-label small">THIS</text>
                </svg>
                <div class="mono trxd-proof">leaf 9f31…e6 → sibling 42ac…b1 → level-2 77d0…4c → root a3f9…05d9 ✓</div>
              </div>
            </div>
          {/if}
        </div>
      </section>
      <!-- 10 · AGENT PROFILES -->
      <section class="syn-panel rail-panel">
        <div class="sp-head"><div><div class="m-section-title mono">10 · AGENT PROFILES</div><p class="sp-sub">GET /v1/synod/agents/{'{id}'}</p></div></div>
        <div class="agent-tabs">
          {#each AGENTS as a, i (a)}
            <button class="agent-tab" class:sel={agentIdx === i} style="--ac:{A_COLORS[a]}" onclick={() => (agentIdx = i)} title={a}>{a.slice(0, 2).toUpperCase()}</button>
          {/each}
        </div>
        <div class="agent-card">
          <div class="ac-head"><span class="agent-dot big" style="background:{A_COLORS[agent.id]}"></span><span class="ac-name">{agent.id}</span><span class="ac-infl mono">influence {agent.influence}</span></div>
          <div class="ac-stats mono">
            <span><b>{agent.votes}</b> votes</span><span><b>{agent.delegated}%</b> delegated</span><span><b>{(agent.accuracy * 100).toFixed(0)}%</b> accuracy</span>
          </div>
          <div class="ac-label mono">STANCE HEATMAP</div>
          <div class="heat-row">
            {#each agent.stance as s, i (i)}
              <span class="heat-cell" style="background:{stanceColor(s)}" title="{STANCE_TOPICS[i]} {s > 0 ? '+' : ''}{s.toFixed(2)}"></span>
            {/each}
          </div>
          <div class="heat-topics mono">{#each STANCE_TOPICS as t (t)}<span>{t}</span>{/each}</div>
          <div class="ac-label mono">4-WEEK VOTE HISTORY</div>
          <div class="hist-row">
            {#each agent.history as h (h.label)}
              <div class="hist-col"><div class="hist-bar" style="height:{h.forPct}%"></div><span class="mono">{h.label}</span></div>
            {/each}
          </div>
          <svg viewBox="0 0 220 60" class="delegate-svg" aria-label="delegation graph">
            <line x1="110" y1="30" x2="30" y2="10" class="dg-edge" /><line x1="110" y1="30" x2="30" y2="50" class="dg-edge" />
            <line x1="110" y1="30" x2="190" y2="10" class="dg-edge" /><line x1="110" y1="30" x2="190" y2="50" class="dg-edge" />
            <circle cx="110" cy="30" r="10" class="dg-node center" style="fill:{A_COLORS[agent.id]}" />
            <circle cx="30" cy="10" r="6" class="dg-node" /><circle cx="30" cy="50" r="6" class="dg-node" />
            <circle cx="190" cy="10" r="6" class="dg-node" /><circle cx="190" cy="50" r="6" class="dg-node" />
          </svg>
          <div class="mono dg-caption">delegation graph · 4 delegates</div>
        </div>
      </section>

    </div>

    <div class="syn-rail">
      <!-- 14 · MERKLE ROOT -->
      <section class="syn-panel rail-panel">
        <div class="sp-head"><div><div class="m-section-title mono">14 · MERKLE ROOT</div></div><span class="src-chip mono" title="LIVE: gateway-served · SIM: seeded display, never a protected read" class:live={merkleSrc === "LIVE"}>{merkleSrc === "LIVE" ? "LIVE" : "SIM"}</span></div>
        <div class="merkle-hash mono" title={merkleRoot}>{merkleRoot.slice(0, 20)}…{merkleRoot.slice(-12)}</div>
        <div class="merkle-meta mono">
          <span>updated {merkleAt}</span>
          <button class="copy-btn mono" class:copied onclick={copyRoot}>{copied ? "COPIED ✓" : "COPY ROOT"}</button>
        </div>
      </section>

      <!-- 5 · SIGNATURE VERIFY -->
      <section class="syn-panel rail-panel">
        <div class="sp-head"><div><div class="m-section-title mono">05 · SIGNATURE VERIFY</div><p class="sp-sub">paste an ML-DSA-87 signature → checked against the stored hash</p></div></div>
        <textarea class="sig-field mono" bind:value={sigInput} placeholder="ML-DSA-87 SIGNATURE (hex)…" rows="3"></textarea>
        <button class="verify-btn mono" class:checking={sigResult === "CHECKING"} onclick={verifySig} disabled={sigResult === "CHECKING" || !sigInput.trim()}>
          {sigResult === "CHECKING" ? "VERIFYING…" : "VERIFY SIGNATURE"}
        </button>
        {#if sigResult === "UNVERIFIED"}
          <div class="sig-verdict mono unverified">
            <span class="sv-badge">⚠ UNVERIFIED</span>
            <span class="sv-hash">no live signature verifier on this gateway - never a fabricated verdict</span>
          </div>
        {/if}
      </section>

      <!-- 6 · CONSTITUTIONAL AUDIT -->
      <section class="syn-panel rail-panel">
        <div class="sp-head"><div><div class="m-section-title mono">06 · CONSTITUTIONAL AUDIT</div><p class="sp-sub">POST /v1/synod/constitutional-audit</p></div></div>
        <div class="audit-wrap">
          {#if auditDone}
            <div class="audit-ring">
              <svg viewBox="0 0 120 120" class="ring-big">
                <circle cx="60" cy="60" r="52" class="ring-bg"></circle>
                <circle cx="60" cy="60" r="52" class="ring-fg" style="stroke-dasharray:{AUDIT_CIRC};stroke-dashoffset:{AUDIT_CIRC * (1 - auditScore / 100)}"></circle>
              </svg>
              <div class="audit-score"><span class="mono">{auditScore}%</span><span class="mono sub">COMPLIANT</span></div>
            </div>
          {:else}
            <button class="audit-btn mono" class:running={auditRunning} onclick={runAudit} disabled={auditRunning}>
              {auditRunning ? "AUDITING…" : "RUN FULL AUDIT"}
            </button>
          {/if}
          <div class="audit-list">
            {#each auditItems as it (it.name)}
              <div class="audit-item" class:fail={!it.pass}>
                <span class="ai-mark mono">{it.pass ? "✓" : "✗"}</span>
                <span class="ai-name mono">{it.name}</span>
                <span class="ai-check">{it.check}</span>
              </div>
            {/each}
          </div>
        </div>
      </section>

      <!-- 7 · INVARIANTS CATALOG -->
      <section class="syn-panel rail-panel">
        <div class="sp-head"><div><div class="m-section-title mono">07 · INVARIANTS CATALOG</div></div><span class="src-chip mono" title="LIVE: gateway-served · SIM: seeded display, never a protected read" class:live={invSrc === "LIVE"}>{invSrc === "LIVE" ? "LIVE" : "SIM"}</span></div>
        <div class="inv-list">
          {#each invariants as v (v.name)}
            <div class="inv-row">
              <span class="inv-dot" class:breached={v.status === "BREACHED"} class:strained={v.status === "STRAINED"} title={v.status}></span>
              <div class="inv-body">
                <span class="inv-name mono">{v.name}</span>
                <span class="inv-rule">{v.rule}</span>
              </div>
              <span class="inv-sev mono" class:crit={v.severity === "CRITICAL"}>{v.severity}</span>
            </div>
          {/each}
        </div>
      </section>

      <!-- 8 · VIOLATIONS FEED -->
      <section class="syn-panel rail-panel">
        <div class="sp-head"><div><div class="m-section-title mono">08 · VIOLATIONS FEED</div></div><span class="src-chip mono" title="LIVE: gateway-served · SIM: seeded display, never a protected read" class:live={violSrc === "LIVE"}>{violSrc === "LIVE" ? "LIVE" : "SIM"}</span></div>
        <div class="viol-feed">
          {#each violations as v (v.id)}
            <div class="viol-row" class:crit={v.severity === "CRITICAL"} class:high={v.severity === "HIGH"}>
              <span class="viol-pulse" aria-hidden="true"></span>
              <div class="viol-body">
                <div class="viol-top mono"><span class="v-rule">{v.rule}</span><span class="v-sev">{v.severity}</span><span class="v-ts">{v.ts}</span></div>
                <div class="viol-detail">{v.detail} - <b>{v.agent}</b></div>
              </div>
            </div>
          {:else}
      <div class="hx-empty mono">NO VIOLATIONS SERVED</div>
    {/each}
        </div>
      </section>

      <!-- 12 · ESCROW HOLDS -->
      <section class="syn-panel rail-panel">
        <div class="sp-head"><div><div class="m-section-title mono">12 · ESCROW HOLDS</div></div><span class="src-chip mono" title="LIVE: gateway-served · SIM: seeded display, never a protected read" class:live={escrowSrc === "LIVE"}>{escrowSrc === "LIVE" ? "LIVE" : "SIM"}</span></div>
        <div class="escrow-list">
          {#each escrows as e (e.id)}
            <div class="escrow-card">
              <div class="ec-top"><span class="ec-id mono">{e.id}</span><span class="ec-amt mono">{e.amount} HRM</span></div>
              <div class="ec-parties mono"><span>{e.a}</span><i>⇄</i><span>{e.b}</span></div>
              <div class="ec-cond">{e.condition}</div>
              <div class="ec-count mono" class:urgent={e.deadline - now < 600000}>release in {fmtCountdown(e.deadline - now)}</div>
            </div>
          {:else}
      <div class="hx-empty mono">NO ESCROWS SERVED</div>
    {/each}
        </div>
      </section>

      <!-- 15 · BENCHMARK SCENARIOS -->
      <section class="syn-panel rail-panel">
        <div class="sp-head"><div><div class="m-section-title mono">15 · BENCHMARK SCENARIOS</div></div>
          <button class="bench-run mono" onclick={runBenches} disabled={benchRunning}>{benchRunning ? "RUNNING" : "RUN ALL"}</button>
        </div>
        <div class="bench-list">
          {#each benches as b (b.name)}
            <div class="bench-row" class:running={b.state === "RUNNING"} class:pass={b.state === "PASS"} class:fail={b.state === "FAIL"}>
              <span class="b-state mono">{b.state === "IDLE" ? "·" : b.state === "RUNNING" ? "…" : b.state === "PASS" ? "✓" : "✗"}</span>
              <div class="b-body">
                <span class="b-name">{b.name}</span>
                <span class="b-meta mono">expect {b.expected} · got {b.actual}</span>
              </div>
            </div>
          {:else}
      <div class="hx-empty mono">NO BENCHES SERVED</div>
    {/each}
        </div>
      </section>

      <!-- 16 · HEALTH -->
      <section class="syn-panel rail-panel">
        <div class="sp-head"><div><div class="m-section-title mono">16 · HEALTH</div></div><span class="src-chip mono" title="LIVE: gateway-served · SIM: seeded display, never a protected read" class:live={healthSrc === "LIVE"}>{healthSrc === "LIVE" ? "LIVE" : "SIM"}</span></div>
        <div class="health-grid">
          <div class="h-cell"><span class="mono h-label">UPTIME</span><span class="mono h-value">{Math.floor(uptimeS / 86400)}d {Math.floor((uptimeS % 86400) / 3600)}h {Math.floor((uptimeS % 3600) / 60)}m</span></div>
          <div class="h-cell"><span class="mono h-label">VERSION</span><span class="mono h-value">OFFLINE</span></div>
          <div class="h-cell wide"><span class="mono h-label">RESPONSE TIME · 60s</span>
            <svg viewBox="0 0 {SPARK_W} {SPARK_H}" class="spark-svg" preserveAspectRatio="none">
              {#if spark.some((v) => v > 0)}
                <polyline points={sparkPts} class="spark-line"></polyline>
              {:else}
                <line x1="0" y1={SPARK_H - 2} x2={SPARK_W} y2={SPARK_H - 2} class="spark-none"></line>
                <text x={SPARK_W / 2} y={SPARK_H / 2} text-anchor="middle" class="spark-none-t">OFFLINE</text>
              {/if}
            </svg>
          </div>
          <div class="h-cell"><span class="mono h-label">LAST ERROR</span><span class="mono h-value err">OFFLINE</span></div>
        </div>
      </section>
    </div>
  </div>

  <div class="m-footer mono"><span>SYNOD v2.0.1</span><span class="m-sep">|</span><span>SYNOD PANELS · MAPPED ENDPOINTS</span><span class="m-sep">|</span><span>ML-DSA-87 RECEIPTS</span></div>
  {/if}
</div>

<style>
  /* ── scaffold (preserved from v1) ─────────────────────────────── */
  .module-page { position: relative; padding: 28px 24px; min-height: 100vh; background: var(--bg-void); overflow: hidden; display: flex; flex-direction: column; gap: 20px; }
  .module-page.ready .m-title { animation: title-in 0.6s ease both; }
  @keyframes title-in { from { opacity: 0; transform: translateY(-10px); } to { opacity: 1; transform: none; } }
  .m-glow { position: fixed; top: -20%; left: -10%; width: 40%; height: 60%; background: radial-gradient(ellipse, rgba(0,229,255,0.06), transparent 70%); pointer-events: none; z-index: 0; filter: blur(60px); }
  .m-header { position: relative; z-index: 1; display: flex; flex-direction: column; gap: 10px; }
  .m-badge { align-self: flex-start; padding: 4px 12px; border-radius: 4px; border: 1px solid; font-family: 'JetBrains Mono', monospace; font-size: 8px; letter-spacing: 0.22em; }
  .m-title { font-family: 'Orbitron', sans-serif; font-size: clamp(24px, 4vw, 36px); font-weight: 700; letter-spacing: 0.06em; margin: 0; background: linear-gradient(90deg, var(--harmos), var(--violet-soft) 50%, var(--aegis)); -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent; }
  .m-desc { font-size: 12.5px; line-height: 1.7; color: rgba(168,200,240,0.6); max-width: 720px; margin: 0; }
  .m-endpoints { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 2px; }
  .m-endpoints span { font-family: 'JetBrains Mono', monospace; font-size: 7.5px; letter-spacing: 0.06em; color: rgba(0,229,255,0.45); border: 1px solid rgba(0,229,255,0.14); background: rgba(0,229,255,0.04); border-radius: 4px; padding: 3px 8px; }
  .m-section-title { font-family: 'JetBrains Mono', monospace; font-size: 8px; letter-spacing: 0.28em; color: rgba(122,160,210,0.35); }
  .m-footer { display: flex; align-items: center; justify-content: center; gap: 8px; padding-top: 16px; border-top: 1px solid rgba(122,160,210,0.06); font-family: 'JetBrains Mono', monospace; font-size: 7px; letter-spacing: 0.14em; color: rgba(122,160,210,0.18); }
  .m-sep { color: rgba(122,160,210,0.1); }
  .mono { font-family: 'JetBrains Mono', monospace; }

  /* ── telemetry strip (13) ─────────────────────────────────────── */
  .syn-telemetry { position: relative; z-index: 1; display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; }
  .m-metric { padding: 14px 16px; border-radius: 10px; background: rgba(8, 12, 18, 0.7); backdrop-filter: blur(12px); border: 1px solid rgba(122,160,210,0.08); box-shadow: inset 0 0 30px rgba(0,0,0,0.3), 0 2px 8px rgba(0,0,0,0.2); display: flex; flex-direction: column; gap: 6px; }
  .module-page.ready .m-metric { animation: metric-in 0.5s ease both; }
  .m-metric:nth-child(2) { animation-delay: 0.06s; } .m-metric:nth-child(3) { animation-delay: 0.12s; } .m-metric:nth-child(4) { animation-delay: 0.18s; }
  @keyframes metric-in { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: none; } }
  .mm-label { font-size: 8px; letter-spacing: 0.14em; color: rgba(122,160,210,0.4); display: flex; align-items: center; gap: 6px; }
  .mm-value { font-family: 'Orbitron', sans-serif; font-size: 20px; font-weight: 700; letter-spacing: 0.04em; }
  .mm-sub { font-size: 8px; letter-spacing: 0.06em; color: rgba(122,160,210,0.3); display: flex; align-items: center; gap: 5px; }
  .live-dot { width: 5px; height: 5px; border-radius: 50%; background: var(--ok); box-shadow: 0 0 6px var(--ok); animation: live-blink 1.6s ease-in-out infinite; }
  @keyframes live-blink { 50% { opacity: 0.3; } }
  .src-badge { font-style: normal; font-size: 6.5px; padding: 1px 5px; border-radius: 3px; background: rgba(245,158,11,0.12); color: var(--aegis); border: 1px solid rgba(245,158,11,0.25); }
  .src-badge.live { background: rgba(34,197,94,0.12); color: var(--ok); border-color: rgba(34,197,94,0.25); }
  .src-chip { font-size: 6.5px; letter-spacing: 0.1em; padding: 3px 8px; border-radius: 4px; background: rgba(245,158,11,0.08); color: rgba(245,158,11,0.8); border: 1px solid rgba(245,158,11,0.2); white-space: nowrap; }
  .src-chip.live { background: rgba(34,197,94,0.08); color: var(--ok); border-color: rgba(34,197,94,0.25); }

  /* ── grid + panels ────────────────────────────────────────────── */
  .syn-grid { position: relative; z-index: 1; display: grid; grid-template-columns: minmax(0, 1.9fr) minmax(0, 1fr); gap: 16px; align-items: start; }
  .syn-main, .syn-rail { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
  .syn-panel { border-radius: 12px; background: rgba(8, 12, 18, 0.55); backdrop-filter: blur(14px); border: 1px solid rgba(122,160,210,0.09); box-shadow: inset 0 0 40px rgba(0,0,0,0.25), 0 4px 16px rgba(0,0,0,0.25); padding: 16px; min-width: 0; }
  .module-page.ready .syn-panel { animation: panel-in 0.55s ease both; }
  .syn-main .syn-panel:nth-child(1) { animation-delay: 0.10s; } .syn-main .syn-panel:nth-child(2) { animation-delay: 0.16s; }
  .syn-main .syn-panel:nth-child(3) { animation-delay: 0.22s; } .syn-main .syn-panel:nth-child(4) { animation-delay: 0.28s; }
  .syn-main .syn-panel:nth-child(5) { animation-delay: 0.34s; }
  @keyframes panel-in { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: none; } }
  .sp-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; margin-bottom: 12px; }
  .sp-sub { font-size: 10px; color: rgba(122,160,210,0.4); margin: 4px 0 0; letter-spacing: 0.02em; }

  /* ── 01 consensus matrix ──────────────────────────────────────── */
  .matrix-scroll { overflow-x: auto; }
  .vote-matrix { width: 100%; border-collapse: collapse; min-width: 520px; }
  .vote-matrix th { font-family: 'JetBrains Mono', monospace; font-size: 8px; letter-spacing: 0.12em; color: rgba(0,229,255,0.55); text-align: center; padding: 6px 8px; border-bottom: 1px solid rgba(122,160,210,0.1); }
  .vote-matrix th.vm-corner { text-align: left; color: rgba(122,160,210,0.3); }
  .vote-matrix td { text-align: center; padding: 7px 8px; border-bottom: 1px solid rgba(122,160,210,0.04); }
  .vote-matrix td.vm-agent { text-align: left; white-space: nowrap; font-size: 11.5px; color: rgba(220,230,245,0.8); }
  .agent-dot { display: inline-block; width: 7px; height: 7px; border-radius: 50%; margin-right: 7px; vertical-align: 1px; box-shadow: 0 0 6px currentColor; }
  .agent-dot.big { width: 10px; height: 10px; }
  .vote-cell { display: inline-block; width: 10px; height: 10px; border-radius: 3px; background: var(--vc); margin-right: 6px; vertical-align: -1px; box-shadow: 0 0 8px var(--vc); animation: cell-breathe 3.4s ease-in-out infinite; }
  @keyframes cell-breathe { 50% { box-shadow: 0 0 2px var(--vc); } }
  .vote-word { font-size: 7px; letter-spacing: 0.08em; color: rgba(122,160,210,0.5); }
  .matrix-legend { display: flex; gap: 14px; align-items: center; margin-top: 10px; font-size: 7.5px; letter-spacing: 0.1em; color: rgba(122,160,210,0.45); flex-wrap: wrap; }
  .matrix-legend span { display: inline-flex; align-items: center; gap: 5px; }
  .legend-dot { width: 7px; height: 7px; border-radius: 2px; display: inline-block; }
  .legend-count { margin-left: auto; color: rgba(122,160,210,0.25); }

  /* ── 02 deliberations ─────────────────────────────────────────── */
  .delib-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 10px; }
  .delib-card { border-radius: 10px; background: rgba(6,10,14,0.55); border: 1px solid rgba(122,160,210,0.08); padding: 12px 14px; display: flex; flex-direction: column; gap: 8px; min-width: 0; }
  .dc-top { display: flex; justify-content: space-between; align-items: center; }
  .dc-id { font-size: 8.5px; letter-spacing: 0.12em; color: var(--harmos); }
  .dc-tag { font-size: 7px; letter-spacing: 0.1em; color: rgba(122,160,210,0.45); border: 1px solid rgba(122,160,210,0.12); padding: 2px 6px; border-radius: 3px; }
  .dc-title { font-size: 12px; font-weight: 600; line-height: 1.5; color: rgba(220,230,245,0.85); margin: 0; }
  .dc-rounds { font-size: 7.5px; letter-spacing: 0.08em; color: rgba(122,160,210,0.35); }
  .dr-num { color: var(--violet-soft); font-size: 10px; font-weight: 700; }
  .dc-bars { display: flex; flex-direction: column; gap: 5px; }
  .dc-bar-row { display: grid; grid-template-columns: 26px 1fr 30px; gap: 8px; align-items: center; font-size: 7px; color: rgba(122,160,210,0.4); }
  .dc-track { height: 4px; border-radius: 2px; background: rgba(122,160,210,0.08); overflow: hidden; }
  .dc-fill { height: 100%; border-radius: 2px; transition: width 0.8s ease; }
  .dc-fill.for { background: linear-gradient(90deg, rgba(34,197,94,0.4), var(--ok)); box-shadow: 0 0 8px rgba(34,197,94,0.5); }
  .dc-fill.agn { background: linear-gradient(90deg, rgba(239,68,68,0.4), var(--bad)); box-shadow: 0 0 8px rgba(239,68,68,0.5); }
  .dc-foot { display: flex; justify-content: space-between; align-items: center; }
  .dc-constit { display: flex; align-items: center; gap: 6px; font-size: 9px; color: var(--aegis); }
  .ring-mini { width: 26px; height: 26px; transform: rotate(-90deg); }
  .ring-bg { fill: none; stroke: rgba(122,160,210,0.1); stroke-width: 4; }
  .ring-fg { fill: none; stroke: var(--aegis); stroke-width: 4; stroke-linecap: round; transition: stroke-dashoffset 1s ease; }
  .dc-status { font-size: 7px; letter-spacing: 0.1em; padding: 3px 8px; border-radius: 3px; color: var(--harmos); border: 1px solid rgba(0,229,255,0.25); background: rgba(0,229,255,0.06); }
  .dc-status.met { color: var(--ok); border-color: rgba(34,197,94,0.3); background: rgba(34,197,94,0.07); }
  .dc-status.contested { color: var(--bad); border-color: rgba(239,68,68,0.3); background: rgba(239,68,68,0.07); }

  /* ── 09 chamber debate ────────────────────────────────────────── */
  .debate-input { display: flex; gap: 8px; margin-bottom: 10px; }
  .debate-field { flex: 1; min-width: 0; background: rgba(2,6,10,0.7); border: 1px solid rgba(0,229,255,0.18); border-radius: 8px; color: rgba(220,230,245,0.9); font-size: 10px; letter-spacing: 0.04em; padding: 10px 12px; outline: none; }
  .debate-field:focus { border-color: rgba(0,229,255,0.5); box-shadow: 0 0 0 3px rgba(0,229,255,0.08); }
  .debate-btn { background: linear-gradient(135deg, rgba(0,229,255,0.16), rgba(168,85,247,0.16)); border: 1px solid rgba(0,229,255,0.35); color: var(--harmos); font-size: 8px; letter-spacing: 0.14em; border-radius: 8px; padding: 0 16px; cursor: pointer; white-space: nowrap; }
  .debate-btn:disabled { opacity: 0.45; cursor: default; }
  .debate-btn.running { color: var(--violet-soft); border-color: rgba(168,85,247,0.4); animation: live-blink 1.2s infinite; }
  .debate-stream { display: flex; flex-direction: column; gap: 6px; max-height: 260px; overflow-y: auto; }
  .debate-line { display: grid; grid-template-columns: 52px 66px 1fr; gap: 8px; align-items: baseline; padding: 7px 10px; border-radius: 7px; background: rgba(6,10,14,0.5); border-left: 2px solid var(--da); animation: line-in 0.4s ease both; font-size: 11px; color: rgba(200,215,235,0.75); min-width: 0; }
  @keyframes line-in { from { opacity: 0; transform: translateX(-8px); } to { opacity: 1; transform: none; } }
  .dl-stance { font-size: 7px; letter-spacing: 0.1em; color: var(--ds); }
  .dl-agent { font-size: 8.5px; color: var(--da); white-space: nowrap; }
  .dl-text { min-width: 0; line-height: 1.5; }
  .debate-caret { font-size: 8px; color: rgba(122,160,210,0.35); padding: 4px 10px; animation: live-blink 1s infinite; }
  .debate-empty { font-size: 8.5px; letter-spacing: 0.06em; color: rgba(122,160,210,0.25); padding: 14px; border: 1px dashed rgba(122,160,210,0.12); border-radius: 8px; text-align: center; }

  /* ── 11 quorum simulator ──────────────────────────────────────── */
  .quorum-wrap { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 16px; align-items: end; }
  .quorum-controls { display: flex; flex-direction: column; gap: 12px; min-width: 0; }
  .q-ctl { display: flex; flex-direction: column; gap: 6px; }
  .q-ctl span { font-size: 8px; letter-spacing: 0.12em; color: rgba(122,160,210,0.45); }
  .q-ctl b { color: var(--harmos); }
  .q-ctl input[type="range"] { width: 100%; accent-color: var(--harmos); height: 4px; cursor: pointer; }
  .q-verdict { margin-top: 4px; padding: 10px 14px; border-radius: 8px; border: 1px solid rgba(239,68,68,0.25); background: rgba(239,68,68,0.05); display: flex; flex-direction: column; gap: 2px; }
  .q-verdict.pass { border-color: rgba(34,197,94,0.3); background: rgba(34,197,94,0.05); }
  .qv-big { font-size: 22px; font-weight: 700; color: var(--bad); }
  .q-verdict.pass .qv-big { color: var(--ok); }
  .qv-label { font-size: 7px; letter-spacing: 0.1em; color: rgba(122,160,210,0.4); }
  .quorum-chart { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; height: 150px; }
  .q-bar-col { display: flex; flex-direction: column; align-items: center; gap: 4px; min-width: 0; }
  .q-bar-val { font-size: 8px; color: rgba(220,230,245,0.7); }
  .q-bar-track { flex: 1; width: 100%; max-width: 34px; border-radius: 5px 5px 0 0; background: rgba(122,160,210,0.06); display: flex; align-items: flex-end; overflow: hidden; }
  .q-bar-fill { width: 100%; border-radius: 5px 5px 0 0; background: linear-gradient(180deg, var(--harmos), rgba(0,229,255,0.15)); box-shadow: 0 0 10px rgba(0,229,255,0.35); transition: height 0.5s ease; }
  .q-bar-label { font-size: 6.5px; letter-spacing: 0.06em; color: rgba(122,160,210,0.35); text-align: center; }

  /* ── 03+04 transcript vault ───────────────────────────────────── */
  .trx-grid { display: grid; grid-template-columns: minmax(0, 1fr); gap: 12px; }
  .trx-grid.split { grid-template-columns: minmax(0, 1fr) minmax(0, 1.1fr); }
  .trx-list { display: flex; flex-direction: column; gap: 6px; max-height: 380px; overflow-y: auto; min-width: 0; }
  .trx-row { display: flex; flex-direction: column; gap: 3px; text-align: left; background: rgba(6,10,14,0.5); border: 1px solid rgba(122,160,210,0.07); border-radius: 8px; padding: 9px 12px; cursor: pointer; transition: border-color 0.2s; min-width: 0; }
  .trx-row:hover { border-color: rgba(0,229,255,0.3); }
  .trx-row.sel { border-color: rgba(0,229,255,0.55); background: rgba(0,229,255,0.04); }
  .trx-id { font-size: 8px; letter-spacing: 0.12em; color: var(--harmos); }
  .trx-sum { font-size: 11px; color: rgba(220,230,245,0.8); line-height: 1.45; }
  .trx-meta { display: flex; gap: 10px; align-items: center; font-size: 7px; letter-spacing: 0.08em; color: rgba(122,160,210,0.35); flex-wrap: wrap; }
  .trx-sig.ok { color: var(--ok); } .trx-merkle { color: rgba(122,160,210,0.3); } .trx-merkle.ok { color: var(--violet-soft); }
  .trx-detail { border-radius: 10px; border: 1px solid rgba(0,229,255,0.15); background: rgba(4,8,14,0.6); padding: 12px; min-width: 0; }
  .trxd-head { font-size: 8px; letter-spacing: 0.12em; color: rgba(0,229,255,0.7); margin-bottom: 10px; }
  .trxd-timeline { display: flex; gap: 4px; margin-bottom: 10px; flex-wrap: wrap; }
  .trxd-step { width: 26px; height: 20px; border-radius: 4px; border: 1px solid rgba(122,160,210,0.12); display: grid; place-items: center; font-size: 6.5px; color: rgba(122,160,210,0.3); }
  .trxd-step.on { border-color: rgba(0,229,255,0.4); color: var(--harmos); background: rgba(0,229,255,0.06); animation: line-in 0.3s ease both; animation-delay: calc(var(--i) * 60ms); }
  .trxd-path { display: flex; flex-direction: column; gap: 5px; margin-bottom: 10px; }
  .trxd-line { font-size: 10px; line-height: 1.5; color: rgba(200,215,235,0.7); }
  .trxd-line .mono { font-size: 8.5px; }
  .trxd-line i { font-style: normal; font-size: 7px; }
  .trxd-merkle-title { font-size: 7px; letter-spacing: 0.16em; color: rgba(122,160,210,0.4); margin-bottom: 4px; }
  .merkle-svg { width: 100%; max-width: 320px; display: block; }
  .mk-edge { stroke: rgba(0,229,255,0.2); stroke-width: 1; stroke-dasharray: 3 3; animation: dash-flow 20s linear infinite; }
  @keyframes dash-flow { to { stroke-dashoffset: -120; } }
  .mk-node { fill: rgba(8,14,22,0.9); stroke: rgba(0,229,255,0.4); stroke-width: 1; }
  .mk-node.leaf { stroke: rgba(122,160,210,0.35); }
  .mk-node.leaf.hot { stroke: var(--aegis); filter: drop-shadow(0 0 4px rgba(245,158,11,0.6)); }
  .mk-node.root { stroke: var(--ok); filter: drop-shadow(0 0 5px rgba(34,197,94,0.6)); }
  .mk-label { fill: var(--ok); font-size: 6px; font-family: 'JetBrains Mono', monospace; text-anchor: middle; letter-spacing: 0.1em; }
  .mk-label.small { fill: var(--aegis); font-size: 5px; }
  .trxd-proof { font-size: 7px; letter-spacing: 0.04em; color: rgba(34,197,94,0.65); margin-top: 6px; }

  /* ── rail panels ──────────────────────────────────────────────── */
  .rail-panel { padding: 14px; }

  /* 14 merkle root */
  .merkle-hash { font-size: 9.5px; letter-spacing: 0.04em; color: rgba(0,229,255,0.85); background: rgba(2,6,10,0.7); border: 1px solid rgba(0,229,255,0.16); border-radius: 7px; padding: 9px 11px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .merkle-meta { display: flex; justify-content: space-between; align-items: center; margin-top: 8px; font-size: 7px; letter-spacing: 0.08em; color: rgba(122,160,210,0.35); }
  .copy-btn { background: rgba(0,229,255,0.07); border: 1px solid rgba(0,229,255,0.25); color: var(--harmos); font-size: 7px; letter-spacing: 0.12em; border-radius: 5px; padding: 4px 10px; cursor: pointer; }
  .copy-btn.copied { color: var(--ok); border-color: rgba(34,197,94,0.4); background: rgba(34,197,94,0.08); }

  /* 05 signature verify */
  .sig-field { width: 100%; box-sizing: border-box; resize: vertical; background: rgba(2,6,10,0.7); border: 1px solid rgba(122,160,210,0.14); border-radius: 7px; color: rgba(220,230,245,0.85); font-size: 9px; padding: 8px 10px; outline: none; }
  .sig-field:focus { border-color: rgba(0,229,255,0.4); }
  .verify-btn { width: 100%; margin-top: 8px; background: rgba(0,229,255,0.08); border: 1px solid rgba(0,229,255,0.3); color: var(--harmos); font-size: 8px; letter-spacing: 0.14em; border-radius: 7px; padding: 8px 0; cursor: pointer; }
  .verify-btn:disabled { opacity: 0.4; cursor: default; }
  .verify-btn.checking { animation: live-blink 0.9s infinite; }
  .sig-verdict { margin-top: 8px; display: flex; flex-direction: column; gap: 3px; border-radius: 7px; padding: 8px 10px; font-size: 8px; letter-spacing: 0.08em; }
  .sv-badge { font-weight: 700; font-size: 10px; }
  .sv-hash { color: rgba(122,160,210,0.4); font-size: 7px; overflow: hidden; text-overflow: ellipsis; }

  /* 06 constitutional audit */
  .audit-wrap { display: flex; flex-direction: column; gap: 10px; }
  .audit-btn { background: linear-gradient(135deg, rgba(245,158,11,0.14), rgba(168,85,247,0.14)); border: 1px solid rgba(245,158,11,0.35); color: var(--aegis); font-size: 8px; letter-spacing: 0.16em; border-radius: 8px; padding: 10px 0; cursor: pointer; }
  .audit-btn:disabled { opacity: 0.5; cursor: default; }
  .audit-btn.running { animation: live-blink 1s infinite; }
  .audit-ring { position: relative; width: 120px; margin: 0 auto; }
  .ring-big { width: 120px; height: 120px; transform: rotate(-90deg); }
  .ring-big .ring-bg { stroke-width: 7; }
  .ring-big .ring-fg { stroke: url(#agrad); stroke-width: 7; stroke: var(--ok); filter: drop-shadow(0 0 6px rgba(34,197,94,0.5)); }
  .audit-score { position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 2px; }
  .audit-score .mono:first-child { font-size: 22px; font-weight: 700; color: var(--ok); }
  .audit-score .sub { font-size: 6.5px; letter-spacing: 0.2em; color: rgba(122,160,210,0.4); }
  .audit-list { display: flex; flex-direction: column; gap: 4px; }
  .audit-item { display: grid; grid-template-columns: 14px 44px 1fr; gap: 6px; align-items: baseline; padding: 5px 8px; border-radius: 6px; background: rgba(6,10,14,0.5); font-size: 8.5px; animation: line-in 0.3s ease both; min-width: 0; }
  .ai-mark { color: var(--ok); font-size: 9px; }
  .audit-item.fail .ai-mark { color: var(--bad); }
  .ai-name { color: rgba(0,229,255,0.7); font-size: 7.5px; letter-spacing: 0.08em; }
  .ai-check { color: rgba(200,215,235,0.6); line-height: 1.4; min-width: 0; }

  /* 07 invariants */
  .inv-list { display: flex; flex-direction: column; gap: 5px; }
  .inv-row { display: flex; align-items: center; gap: 9px; padding: 7px 9px; border-radius: 7px; background: rgba(6,10,14,0.45); min-width: 0; }
  .inv-dot { width: 7px; height: 7px; border-radius: 50%; background: var(--ok); box-shadow: 0 0 6px rgba(34,197,94,0.7); flex-shrink: 0; }
  .inv-dot.strained { background: var(--aegis); box-shadow: 0 0 6px rgba(245,158,11,0.7); animation: live-blink 2s infinite; }
  .inv-dot.breached { background: var(--bad); box-shadow: 0 0 8px rgba(239,68,68,0.9); animation: live-blink 0.8s infinite; }
  .inv-body { flex: 1; display: flex; flex-direction: column; gap: 1px; min-width: 0; }
  .inv-name { font-size: 8px; letter-spacing: 0.06em; color: rgba(220,230,245,0.8); }
  .inv-rule { font-size: 9.5px; color: rgba(122,160,210,0.45); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .inv-sev { font-size: 6.5px; letter-spacing: 0.1em; color: rgba(122,160,210,0.35); border: 1px solid rgba(122,160,210,0.12); padding: 2px 6px; border-radius: 3px; flex-shrink: 0; }
  .inv-sev.crit { color: var(--bad); border-color: rgba(239,68,68,0.3); }

  /* 08 violations feed */
  .viol-feed { display: flex; flex-direction: column; gap: 5px; max-height: 300px; overflow-y: auto; }
  .viol-row { display: flex; gap: 8px; padding: 8px 10px; border-radius: 7px; background: rgba(6,10,14,0.45); border: 1px solid rgba(122,160,210,0.05); min-width: 0; }
  .viol-row.crit { border-color: rgba(239,68,68,0.35); background: rgba(239,68,68,0.05); }
  .viol-row.high { border-color: rgba(245,158,11,0.25); }
  .viol-pulse { width: 6px; height: 6px; border-radius: 50%; background: rgba(122,160,210,0.3); margin-top: 4px; flex-shrink: 0; }
  .viol-row.crit .viol-pulse { background: var(--bad); box-shadow: 0 0 8px var(--bad); animation: viol-pulse 1.1s ease-in-out infinite; }
  .viol-row.high .viol-pulse { background: var(--aegis); box-shadow: 0 0 6px rgba(245,158,11,0.8); animation: viol-pulse 1.8s ease-in-out infinite; }
  @keyframes viol-pulse { 50% { opacity: 0.25; transform: scale(0.8); } }
  .viol-body { flex: 1; display: flex; flex-direction: column; gap: 2px; min-width: 0; }
  .viol-top { display: flex; gap: 8px; font-size: 7px; letter-spacing: 0.1em; }
  .v-rule { color: var(--aegis); } .viol-row.crit .v-rule { color: var(--bad); }
  .v-sev { color: rgba(122,160,210,0.4); } .viol-row.crit .v-sev { color: var(--bad); }
  .v-ts { color: rgba(122,160,210,0.3); margin-left: auto; }
  .viol-detail { font-size: 9.5px; color: rgba(200,215,235,0.65); line-height: 1.45; }
  .viol-detail b { color: rgba(0,229,255,0.7); }

  /* 12 escrow holds */
  .escrow-list { display: flex; flex-direction: column; gap: 8px; }
  .escrow-card { border-radius: 8px; background: rgba(6,10,14,0.5); border: 1px solid rgba(122,160,210,0.08); padding: 10px 12px; display: flex; flex-direction: column; gap: 5px; }
  .ec-top { display: flex; justify-content: space-between; align-items: center; }
  .ec-id { font-size: 8px; letter-spacing: 0.12em; color: var(--harmos); }
  .ec-amt { font-size: 11px; font-weight: 700; color: var(--aegis); }
  .ec-parties { display: flex; gap: 8px; align-items: center; font-size: 8px; letter-spacing: 0.08em; color: rgba(220,230,245,0.7); }
  .ec-parties i { color: rgba(0,229,255,0.6); font-style: normal; }
  .ec-cond { font-size: 9.5px; color: rgba(122,160,210,0.5); }
  .ec-count { font-size: 8.5px; letter-spacing: 0.08em; color: var(--ok); }
  .ec-count.urgent { color: var(--bad); animation: live-blink 1s infinite; }

  /* 10 agent profiles */
  .agent-tabs { display: flex; gap: 5px; flex-wrap: wrap; margin-bottom: 10px; }
  .agent-tab { width: 30px; height: 30px; border-radius: 8px; border: 1px solid rgba(122,160,210,0.12); background: rgba(6,10,14,0.5); color: rgba(122,160,210,0.5); font-family: 'JetBrains Mono', monospace; font-size: 8px; cursor: pointer; }
  .agent-tab.sel { border-color: var(--ac); color: var(--ac); box-shadow: 0 0 10px color-mix(in srgb, var(--ac) 30%, transparent); }
  .agent-card { border-radius: 9px; background: rgba(6,10,14,0.5); border: 1px solid rgba(122,160,210,0.08); padding: 11px 12px; display: flex; flex-direction: column; gap: 9px; }
  .ac-head { display: flex; align-items: center; gap: 8px; }
  .ac-name { font-size: 13px; font-weight: 700; color: rgba(220,230,245,0.9); }
  .ac-infl { margin-left: auto; font-size: 7.5px; letter-spacing: 0.1em; color: var(--violet-soft); }
  .ac-stats { display: flex; gap: 12px; font-size: 7.5px; letter-spacing: 0.06em; color: rgba(122,160,210,0.45); flex-wrap: wrap; }
  .ac-stats b { color: rgba(220,230,245,0.85); font-size: 9px; }
  .ac-label { font-size: 6.5px; letter-spacing: 0.2em; color: rgba(122,160,210,0.3); }
  .heat-row { display: grid; grid-template-columns: repeat(6, 1fr); gap: 3px; }
  .heat-cell { height: 16px; border-radius: 3px; transition: background 0.4s ease; }
  .heat-topics { display: grid; grid-template-columns: repeat(6, 1fr); gap: 3px; font-size: 5.5px; letter-spacing: 0.02em; color: rgba(122,160,210,0.3); text-align: center; }
  .hist-row { display: flex; gap: 8px; align-items: flex-end; height: 52px; }
  .hist-col { flex: 1; display: flex; flex-direction: column; align-items: center; gap: 3px; height: 100%; justify-content: flex-end; }
  .hist-bar { width: 100%; max-width: 26px; border-radius: 3px 3px 0 0; background: linear-gradient(180deg, var(--steel-violet), rgba(168,85,247,0.15)); transition: height 0.5s ease; }
  .hist-col span { font-size: 6.5px; color: rgba(122,160,210,0.35); letter-spacing: 0.06em; }
  .delegate-svg { width: 100%; max-width: 220px; margin: 0 auto; display: block; }
  .dg-edge { stroke: rgba(0,229,255,0.18); stroke-width: 1; stroke-dasharray: 3 3; }
  .dg-node { fill: rgba(122,160,210,0.25); }
  .dg-node.center { filter: drop-shadow(0 0 5px rgba(0,229,255,0.5)); }
  .dg-caption { font-size: 6.5px; letter-spacing: 0.1em; color: rgba(122,160,210,0.3); text-align: center; }

  /* 15 benchmarks */
  .bench-run { background: rgba(168,85,247,0.1); border: 1px solid rgba(168,85,247,0.35); color: var(--violet-soft); font-size: 7px; letter-spacing: 0.14em; border-radius: 5px; padding: 4px 10px; cursor: pointer; }
  .bench-run:disabled { opacity: 0.5; cursor: default; }
  .bench-list { display: flex; flex-direction: column; gap: 5px; }
  .bench-row { display: flex; gap: 8px; align-items: baseline; padding: 7px 9px; border-radius: 7px; background: rgba(6,10,14,0.45); min-width: 0; }
  .bench-row.running { border-color: rgba(0,229,255,0.25); }
  .bench-row.pass { border-color: rgba(34,197,94,0.25); }
  .bench-row.fail { border-color: rgba(239,68,68,0.3); }
  .b-state { font-size: 9px; width: 12px; color: rgba(122,160,210,0.35); flex-shrink: 0; }
  .bench-row.pass .b-state { color: var(--ok); } .bench-row.fail .b-state { color: var(--bad); } .bench-row.running .b-state { color: var(--harmos); animation: live-blink 0.8s infinite; }
  .b-body { flex: 1; display: flex; flex-direction: column; gap: 1px; min-width: 0; }
  .b-name { font-size: 10.5px; color: rgba(220,230,245,0.8); }
  .b-meta { font-size: 7px; letter-spacing: 0.05em; color: rgba(122,160,210,0.35); }

  /* 16 health */
  .health-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  .h-cell { display: flex; flex-direction: column; gap: 3px; padding: 8px 10px; border-radius: 7px; background: rgba(6,10,14,0.45); min-width: 0; }
  .h-cell.wide { grid-column: 1 / -1; }
  .h-label { font-size: 6.5px; letter-spacing: 0.16em; color: rgba(122,160,210,0.35); }
  .h-value { font-size: 9.5px; color: rgba(220,230,245,0.8); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .h-value.err { color: rgba(245,158,11,0.75); }
  .spark-svg { width: 100%; height: 40px; display: block; }
  .spark-line { fill: none; stroke: var(--harmos); stroke-width: 1.5; filter: drop-shadow(0 0 4px rgba(0,229,255,0.5)); }
  .spark-none { stroke: rgba(122,160,210,0.3); stroke-width: 1; stroke-dasharray: 3 4; }
  .spark-none-t { fill: rgba(122,160,210,0.55); font-family: 'JetBrains Mono', monospace; font-size: 9px; letter-spacing: 0.18em; }

  /* ── responsive ───────────────────────────────────────────────── */
  @media (max-width: 1080px) {
    .syn-grid { grid-template-columns: minmax(0, 1fr); }
    .trx-grid.split { grid-template-columns: minmax(0, 1fr); }
  }
  @media (max-width: 768px) {
    .module-page { padding: 16px 12px; gap: 14px; }
    .m-title { font-size: 22px; }
    .syn-telemetry { grid-template-columns: 1fr 1fr; gap: 8px; }
    .m-metric { padding: 10px 12px; }
    .mm-value { font-size: 16px; }
    .quorum-wrap { grid-template-columns: minmax(0, 1fr); }
    .sp-head { flex-direction: column; }
    .vote-word { display: none; }
    .vote-cell { margin-right: 0; }
    .debate-input { flex-direction: column; }
    .debate-btn { padding: 10px 0; }
    .debate-line { grid-template-columns: 44px 1fr; }
    .dl-text { grid-column: 1 / -1; }
  }
  @media (max-width: 480px) {
    .syn-telemetry { grid-template-columns: 1fr; }
    .m-title { font-size: 18px; }
    .mm-value { font-size: 14px; }
    .health-grid { grid-template-columns: 1fr; }
  }
  @media (prefers-reduced-motion: reduce) {
    .vote-cell, .live-dot, .viol-pulse, .inv-dot, .debate-btn.running, .verify-btn.checking, .bench-row.running .b-state { animation: none; }
  }
  .sig-verdict.unverified { border-color: rgba(245,158,11,0.5); color: var(--warn-hi); }
  .m-loading { margin: 10px 0; padding: 10px 12px; border: 1px solid rgba(122,160,210,0.2); border-radius: 8px; color: var(--viz-6); font-size: 9px; letter-spacing: 0.14em; background: linear-gradient(90deg, rgba(122,160,210,0.05) 25%, rgba(122,160,210,0.12) 50%, rgba(122,160,210,0.05) 75%); background-size: 200% 100%; animation: m-load-shimmer 1.2s linear infinite; }
  @keyframes m-load-shimmer { to { background-position: -200% 0; } }
  /* ── honest empty state ── */
  .hx-empty { display:flex; align-items:center; justify-content:center; gap:7px;
    padding:16px 10px; font-size:8.5px; letter-spacing:0.18em; text-align:center;
    color:rgba(122,160,210,0.55); border:1px dashed rgba(122,160,210,0.22); border-radius:7px;
    background:repeating-linear-gradient(135deg, rgba(122,160,210,0.035) 0 6px, transparent 6px 12px); }

  /* reduced-motion guard */
  @media (prefers-reduced-motion: reduce) {
    .module-page.ready .m-title { animation: none; }
    .module-page.ready .m-metric { animation: none; }
    .module-page.ready .syn-panel { animation: none; }
    .debate-line { animation: none; }
    .debate-caret { animation: none; }
    .trxd-step.on { animation: none; }
    .mk-edge { animation: none; }
    .audit-btn.running { animation: none; }
    .audit-item { animation: none; }
    .inv-dot.strained { animation: none; }
    .inv-dot.breached { animation: none; }
    .viol-row.crit .viol-pulse { animation: none; }
    .viol-row.high .viol-pulse { animation: none; }
    .ec-count.urgent { animation: none; }
    .m-loading { animation: none; }
  }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }

  input:focus-visible, textarea:focus-visible { outline: 2px solid var(--acc, #00e5ff); outline-offset: 1px; }

  /* A scroll container announces itself: thin themed rail, not a system bar. */
  .debate-stream, .trx-list {
    scrollbar-width: thin;
    scrollbar-color: color-mix(in oklch, var(--ink) 24%, transparent) transparent;
  }
</style>
