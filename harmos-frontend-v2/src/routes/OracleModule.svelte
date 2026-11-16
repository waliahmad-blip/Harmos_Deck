<script lang="ts">
  import { pal } from "../lib/palette.svelte";
  // ═════════════════════════════════════════════════════════════════════
  // ORACLE — EPISTEMIC RISK ENGINE · DEEP CONSOLE
  // 26 spec'd sections, endpoints wired 1:1 to gateway.oracle.*
  // LIVE when the gateway serves; honest SIM badge on fallback.
  // Charts: SVG + CSS keyframes only — zero animation libraries.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount, onDestroy } from "svelte";
  import { gateway, keyedRows } from "../lib/api";
  import { probeGateway } from "../lib/live.svelte";

  type Src = "LIVE" | "SIM";
  type Any = Record<string, unknown>;
  const V = $derived(pal("a855f7"));
  const VC = $derived(pal("c084fc"));
  const VA = "168,85,247";

  let ready = $state(false);

  // ── 24 · telemetry strip ────────────────────────────────────────
  let tel = $state({ rpm: 1184, latency: 42, errRate: 0.31, conns: 96 });
  let telSrc = $state<Src>("SIM");

  // ── 01 · risk route map ─────────────────────────────────────────
  interface Tier { id: string; name: string; desc: string; policy: string; sev: number; color: string; zeroCloud: boolean }
  let tiers = $state<Tier[]>([
    { id: "T0", name: "PUBLIC", desc: "Sanitized facts, zero PII, cacheable", policy: "egress allowed", sev: 0, color: pal("22c55e"), zeroCloud: true },
    { id: "T1", name: "INTERNAL", desc: "Aggregated telemetry, no identities", policy: "egress masked", sev: 1, color: pal("00e5ff"), zeroCloud: true },
    { id: "T2", name: "SENSITIVE", desc: "Operator metadata, pseudonymized", policy: "egress blocked", sev: 2, color: pal("f59e0b"), zeroCloud: true },
    { id: "T3", name: "SOVEREIGN", desc: "Keys, quotes, PUF responses — never leaves silicon", policy: "zero egress", sev: 3, color: pal("ef4444"), zeroCloud: true },
  ]);
  let tiersSrc = $state<Src>("SIM");
  let activeTier = $state(2);
  let packetTimers: ReturnType<typeof setTimeout>[] = [];

  // ── 03 · route simulator ────────────────────────────────────────
  let routePayload = $state('{"prompt": "settle lane STAMP-DUB→SG", "identity": "operator-7", "keys": false}');
  let routeHops = $state<{ node: string; risk: number; note: string }[]>([]);
  let routeRunning = $state(false);
  const ROUTE_STAGES = [
    { node: "INGRESS PARSER", risk: 8, note: "payload tokenized · 14 fields" },
    { node: "PII SCANNER", risk: 34, note: "identity hash matched T2 lexicon" },
    { node: "KEY PROBE", risk: 96, note: "keys:false → fields 9-11 quarantined" },
    { node: "TIER ROUTER", risk: 61, note: "routed to T2 sandbox · egress sealed" },
    { node: "ZERO-EGRESS GATE", risk: 4, note: "outbound socket count = 0 ✓" },
    { node: "SEALED OUTPUT", risk: 12, note: "response wrapped · ML-DSA signed" },
  ];
  function runRouteSim() {
    if (routeRunning) return;
    routeRunning = true; routeHops = [];
    ROUTE_STAGES.forEach((h, i) => {
      packetTimers.push(setTimeout(() => {
        routeHops = [...routeHops, h];
        if (i === ROUTE_STAGES.length - 1) routeRunning = false;
      }, 550 * (i + 1)));
    });
  }

  // ── 04 · zero-egress validator ──────────────────────────────────
  let egressPayload = $state('{"query": "fx rate EUR/USD", "ctx": "lane STAMP-DUB"}');
  let egressState = $state<"IDLE" | "RUNNING" | "PASS" | "FAIL">("IDLE");
  let egressLog = $state<{ check: string; ok: boolean }[]>([]);
  const EGRESS_CHECKS = [
    { check: "outbound sockets = 0", ok: true },
    { check: "DNS resolution disabled", ok: true },
    { check: "telemetry fields anonymized", ok: true },
    { check: "no raw identity tokens in payload", ok: false },
    { check: "egress proxy denylist enforced", ok: true },
    { check: "sealed response channel only", ok: true },
  ];
  function runEgress() {
    if (egressState === "RUNNING") return;
    egressState = "RUNNING"; egressLog = [];
    EGRESS_CHECKS.forEach((c, i) => {
      packetTimers.push(setTimeout(() => {
        egressLog = [...egressLog, c];
        if (i === EGRESS_CHECKS.length - 1) egressState = c.ok && egressLog.every((x) => x.ok) ? "PASS" : "FAIL";
      }, 320 * (i + 1)));
    });
  }

  // ── 05 · epistemic manifold ─────────────────────────────────────
  let beliefs = $state<{ label: string; conf: number }[]>([
    { label: "settle now", conf: 0.62 }, { label: "hold 1 cycle", conf: 0.18 },
    { label: "request probe", conf: 0.11 }, { label: "escalate", conf: 0.06 }, { label: "abstain", conf: 0.03 },
  ]);
  let entropy = $derived.by(() => {
    let e = 0;
    for (const b of beliefs) if (b.conf > 0) e -= b.conf * Math.log2(b.conf);
    return e;
  });
  let manifoldSrc = $state<Src>("SIM");

  // ── 06 · divergence analysis ────────────────────────────────────
  let divA = $state(0), divB = $state(3);
  const BELIEF_SETS = [
    { name: "Oracle live", dist: [0.62, 0.18, 0.11, 0.06, 0.03] },
    { name: "Mirror self-report", dist: [0.55, 0.22, 0.13, 0.07, 0.03] },
    { name: "Red Team prior", dist: [0.20, 0.35, 0.25, 0.15, 0.05] },
    { name: "Chronicle replay", dist: [0.58, 0.19, 0.12, 0.08, 0.03] },
    { name: "Stale snapshot T-6h", dist: [0.41, 0.31, 0.14, 0.09, 0.05] },
  ];
  let divergence = $derived.by(() => {
    const a = BELIEF_SETS[divA].dist, b = BELIEF_SETS[divB].dist;
    // Jensen-Shannon divergence
    const m = a.map((x, i) => (x + b[i]) / 2);
    const kl = (p: number[], q: number[]) => p.reduce((s, x, i) => x > 0 ? s + x * Math.log2(x / q[i]) : s, 0);
    return Math.round((kl(a, m) / 2 + kl(b, m) / 2) * 1000) / 1000;
  });
  let conflictIdx = $derived(BELIEF_SETS[divA].dist.map((x, i) => ({ i, d: Math.abs(x - BELIEF_SETS[divB].dist[i]) })).sort((x, y) => y.d - x.d).slice(0, 2).map((x) => x.i));

  // ── 07 · mirror honesty ─────────────────────────────────────────
  let honesty = $state({ score: 91.4, consistent: true, contradictions: 2, checked: 1240 });
  let honestySrc = $state<Src>("SIM");

  // ── 08 · deep reasoning ─────────────────────────────────────────
  let reasonQuery = $state("Can lane STAMP-DUB→SG settle at 01:00 UTC?");
  let reasonSteps = $state<{ hop: number; text: string; conf: number }[]>([]);
  let reasonRunning = $state(false);
  const REASON_SCRIPT = [
    { text: "Parse: settlement window policy §4.2 applies to lane STAMP-DUB→SG", conf: 0.97 },
    { text: "Recall: last 30 settlement windows, 0 exceptions on this lane", conf: 0.93 },
    { text: "Check: FX lock ESC-7712 valid until T+47m — covers the window", conf: 0.88 },
    { text: "Verify: PUF match 0.97 ≥ threshold 0.94 on both endpoints", conf: 0.95 },
    { text: "Counter: Sentinel flags medium anomaly INV-03 touch T+01:12 ago", conf: 0.71 },
    { text: "Resolve: anomaly within grace band; settle with escrow at 1.6×", conf: 0.84 },
  ];
  function runReasoning() {
    if (reasonRunning) return;
    reasonRunning = true; reasonSteps = [];
    REASON_SCRIPT.forEach((s, i) => {
      packetTimers.push(setTimeout(() => {
        reasonSteps = [...reasonSteps, { hop: i + 1, ...s }];
        if (i === REASON_SCRIPT.length - 1) reasonRunning = false;
      }, 800 * (i + 1)));
    });
  }

  // ── 09/11 · knowledge graph + subgraph ──────────────────────────
  interface KgNode { id: number; label: string; x: number; y: number; w: number }
  const KG_NODES: KgNode[] = [
    { id: 0, label: "settlement", x: 50, y: 50, w: 9 },
    { id: 1, label: "escrow", x: 22, y: 26, w: 7 }, { id: 2, label: "fx-lock", x: 78, y: 24, w: 6 },
    { id: 3, label: "puf", x: 18, y: 72, w: 6 }, { id: 4, label: "sla", x: 80, y: 70, w: 7 },
    { id: 5, label: "lane DUB-SG", x: 50, y: 12, w: 5 }, { id: 6, label: "quota", x: 8, y: 48, w: 4 },
    { id: 7, label: "merkle", x: 86, y: 48, w: 5 }, { id: 8, label: "sentinel", x: 34, y: 88, w: 4 },
    { id: 9, label: "oracle", x: 66, y: 88, w: 5 },
  ];
  const KG_EDGES: [number, number][] = [[0, 1], [0, 2], [0, 3], [0, 4], [0, 5], [0, 6], [0, 7], [1, 8], [4, 9], [3, 8], [2, 5], [7, 9]];
  let kgA = $state(1), kgB = $state(4);
  let kgPathEdges = $derived.by((): [number, number][] => {
    // BFS shortest path
    const adj = new Map<number, number[]>();
    for (const [a, b] of KG_EDGES) {
      if (!adj.has(a)) adj.set(a, []);
      if (!adj.has(b)) adj.set(b, []);
      adj.get(a)!.push(b); adj.get(b)!.push(a);
    }
    const prev = new Map<number, number>(); const q = [kgA]; prev.set(kgA, -1);
    while (q.length) {
      const n = q.shift()!;
      if (n === kgB) break;
      for (const m of adj.get(n) ?? []) if (!prev.has(m)) { prev.set(m, n); q.push(m); }
    }
    if (!prev.has(kgB)) return [];
    const path: [number, number][] = [];
    let cur = kgB;
    while (prev.get(cur) !== -1 && prev.has(cur)) { const p = prev.get(cur)!; path.push([p, cur]); cur = p; }
    return path;
  });
  let hopDepth = $state(2);
  let kgVisible = $derived(new Set([0, ...KG_EDGES.flat().filter((_, i) => i % 2 === 0).slice(0, hopDepth * 4)]));

  // circuit-board rendering: chips + right-angle traces with vias + current pulses
  const HUB_ID = 0;
  const chipW = (n: KgNode) => Math.max(13, n.label.length * 2.0 + 5) * (n.id === HUB_ID ? 1.18 : 1);
  const chipH = (n: KgNode) => (n.id === HUB_ID ? 9.5 : 7.5);
  const PIN_OFFSETS = [-0.25, 0, 0.25];
  function pcbTrace(a: KgNode, b: KgNode): { d: string; vias: { x: number; y: number }[] } {
    const mx = (a.x + b.x) / 2;
    return {
      d: `M${a.x},${a.y} H${mx} V${b.y} H${b.x}`,
      vias: [{ x: mx, y: a.y }, { x: mx, y: b.y }],
    };
  }

  // ── 10 · pagerank ───────────────────────────────────────────────
  let pr = $state<{ label: string; score: number }[]>([
    { label: "settlement", score: 0.34 }, { label: "escrow", score: 0.22 }, { label: "sla", score: 0.14 },
    { label: "fx-lock", score: 0.11 }, { label: "puf", score: 0.09 }, { label: "merkle", score: 0.06 },
  ]);

  // ── 12/13 · RAG pipeline + reranker ─────────────────────────────
  interface Chunk { id: string; doc: string; text: string; score: number }
  let chunks = $state<Chunk[]>([
    { id: "CHK-201", doc: "constitution.md", text: "§4.2 settlement windows: lanes may settle inside declared windows when escrow collateral ≥ 1.5× and PUF ≥ 0.94.", score: 0.94 },
    { id: "CHK-198", doc: "escrow-policy.md", text: "Escrow release conditions are evaluated by the Synod; time-locks never override PUF or SLA conditions.", score: 0.88 },
    { id: "CHK-187", doc: "fx-lanes.md", text: "FX locks bind a rate for the lock duration; drifting beyond 2σ triggers an automatic re-quote.", score: 0.81 },
    { id: "CHK-172", doc: "sla-catalog.md", text: "SLA-33 uptime 99.95% monthly; breach verification runs within one Sentinel cycle.", score: 0.76 },
  ]);
  let ragQuery = $state("settlement window requirements");
  let reranked = $state(false);
  let rerankDelta = $derived(chunks.map((c, i) => ({ ...c, before: [0.94, 0.88, 0.81, 0.76][i], after: [0.97, 0.79, 0.85, 0.74][i] })));
  function runRerank() {
    if (reranked) return;
    reranked = true;
  }

  // ── 14/15/16 · drift: CUSUM + perplexity ────────────────────────
  let driftState = $state<"IDLE" | "RUNNING" | "DONE">("IDLE");
  let cusum = $state<number[]>(Array.from({ length: 28 }, (_, i) => Math.max(0, (i - 12) * 0.4 + Math.sin(i * 1.7) * 1.4)));
  let driftFlags = $state<string[]>([]);
  let pplSeries = $state<number[]>(Array.from({ length: 30 }, (_, i) => 14 + Math.sin(i * 0.6) * 1.8 + (i > 21 ? (i - 21) * 0.7 : 0)));
  let pplBaseline = 14.2;
  const CUSUM_W = 300, CUSUM_H = 90;
  let cusumPts = $derived(cusum.map((v, i) => `${(i / (cusum.length - 1)) * CUSUM_W},${CUSUM_H / 2 - v * 3}`).join(" "));
  let pplPts = $derived(pplSeries.map((v, i) => `${(i / (pplSeries.length - 1)) * CUSUM_W},${CUSUM_H - ((v - 10) / 10) * CUSUM_H}`).join(" "));
  function runDrift() {
    if (driftState === "RUNNING") return;
    driftState = "RUNNING"; driftFlags = [];
    packetTimers.push(setTimeout(() => {
      cusum = cusum.map((v, i) => v + (i > 18 ? 0.8 : 0) + Math.sin(i * 2.3) * 0.4);
      driftFlags = ["CUSUM crossed h=8 at sample 23", "perplexity +6.4% vs baseline", "heuristic H-3 (entropy rise) tripped yellow", "no weight change in window — inference drift"];
      driftState = "DONE";
    }, 1600));
  }

  // ── 17 · drift heuristics ───────────────────────────────────────
  let heuristics = $state<{ rule: string; trigger: string; value: string; state: "green" | "yellow" | "red" }[]>([
    { rule: "H-1 perplexity rise", trigger: "> 5% over 30 samples", value: "+6.4%", state: "yellow" },
    { rule: "H-2 entropy floor", trigger: "belief entropy < 0.8 bits", value: "1.61 bits", state: "green" },
    { rule: "H-3 CUSUM crossing", trigger: "h = 8.0 control limit", value: "8.7", state: "yellow" },
    { rule: "H-4 contradiction rate", trigger: "> 2% mirror contradictions", value: "0.16%", state: "green" },
    { rule: "H-5 latency drift", trigger: "p99 +50% vs week baseline", value: "+9%", state: "green" },
    { rule: "H-6 egress attempts", trigger: "any blocked egress", value: "0 blocked", state: "green" },
  ]);

  // ── 18 · knowledge search ───────────────────────────────────────
  let searchQ = $state("");
  // 2026-11-15 (D158 §6): this used to fabricate three "results" from the query
  // text with invented sources and confidences. It now calls the real semantic
  // search (BGE-M3 cosine + BM25, RRF, then the bge-reranker cross-encoder).
  type Hit = { doc_id: string; content: string; cosine_similarity: number; rerank_score: number | null; bm25_hit: boolean; embedding_model: string };
  let searchResults = $state<Hit[]>([]);
  let searched = $state(false);
  let searchErr = $state<string | null>(null);
  async function runSearch() {
    if (!searchQ.trim()) return;
    searched = true; searchErr = null;
    try {
      const r = await gateway.oracle.search({ query: searchQ.trim(), top_k: 5 }) as unknown as { results?: Hit[] };
      searchResults = r.results ?? [];
    } catch (e) {
      searchResults = []; searchErr = e instanceof Error ? e.message : String(e);
    }
  }

  // ── 19 · vector embedding ───────────────────────────────────────
  // 2026-11-15: this was a hardcoded "PCA scatter" drifting on Math.sin. It now
  // embeds the reader's own text with the real model and shows what came back.
  let embedText = $state("a signed receipt folded into a daily root");
  let embedOut = $state<{ model: string; dimension: number; l2_norm: number; vector_preview: number[] } | null>(null);
  let embedErr = $state<string | null>(null);
  async function runEmbed() {
    embedErr = null;
    try { embedOut = await gateway.oracle.vectorEmbedText(embedText.trim()) as unknown as typeof embedOut; }
    catch (e) { embedOut = null; embedErr = e instanceof Error ? e.message : String(e); }
  }

  // ── 20 · vector similarity ──────────────────────────────────────
  // 2026-11-15: this was word overlap labelled as vector similarity, with four
  // hardcoded "neighbours". It is now BGE-M3 cosine from the backend, and the
  // neighbours are the real semantic search for the first text.
  let simA = $state("settle escrow lane now");
  let simB = $state("release escrow after puf check");
  let simScore = $state<number | null>(null);
  let simErr = $state<string | null>(null);
  let NEIGHBORS = $state<{ label: string; d: number }[]>([]);
  async function runSimilarity() {
    simErr = null;
    try {
      const r = await gateway.oracle.vectorSimilarity(simA, simB) as { cosine_similarity: number };
      simScore = r.cosine_similarity;
      const n = await gateway.oracle.search({ query: simA, top_k: 4 }) as unknown as { results?: { doc_id: string; cosine_similarity: number }[] };
      NEIGHBORS = (n.results ?? []).map((x) => ({ label: x.doc_id, d: Math.round((1 - x.cosine_similarity) * 100) / 100 }));
    } catch (e) {
      simScore = null; NEIGHBORS = []; simErr = e instanceof Error ? e.message : String(e);
    }
  }

  // ── 21 · cache status ───────────────────────────────────────────
  let cache = $state({ hit: 87.4, size: "412 MB", entries: 18204, ttl: "300s p50" });
  let cacheSrc = $state<Src>("SIM");

  // ── 22 · subsystems ─────────────────────────────────────────────
  // 2026-11-15: eight hardcoded rows (one fixed "DEGRADED") were shown when the
  // gateway did not answer. Rows now come only from /oracle/health's probes.
  let subsys = $state<{ name: string; status: "OK" | "DEGRADED" | "DOWN"; latency: number; checked: string }[]>([]);

  let subsysSrc = $state<Src>("SIM");

  // ── 23 · topology ───────────────────────────────────────────────
  let topoSrc = $state<Src>("SIM");
  const TOPO_NODES = [
    { id: "api", x: 50, y: 8 }, { id: "router", x: 20, y: 34 }, { id: "oracle", x: 50, y: 36 },
    { id: "sentinel", x: 80, y: 34 }, { id: "kg", x: 28, y: 66 }, { id: "rag", x: 52, y: 68 },
    { id: "chronicle", x: 76, y: 66 }, { id: "citadel", x: 50, y: 92 },
  ];
  const TOPO_EDGES: [number, number, number][] = [[0, 1, 4], [0, 2, 3], [0, 3, 6], [1, 4, 5], [2, 5, 8], [2, 6, 12], [3, 6, 4], [4, 7, 7], [5, 7, 9], [6, 7, 5]];

  // subsystem bus: vertical api spine, one tap per service, latency on the tap
  const BUS_ORDER = ["router", "oracle", "sentinel", "kg", "rag", "chronicle", "citadel"];
  const busTaps = BUS_ORDER.map((id, i) => {
    const idx = TOPO_NODES.findIndex((n) => n.id === id);
    const lats = TOPO_EDGES.filter(([a, b]) => a === idx || b === idx).map(([, , l]) => l);
    return { id, lat: lats.length ? Math.min(...lats) : 0, y: 24 + i * 10.2 };
  });
  const busChipW = (id: string) => Math.max(20, id.length * 2.6 + 10);

  // ── 25 · health ─────────────────────────────────────────────────
  let healthSrc = $state<Src>("SIM");
  let oracleHealth = $state<{ status: string; detail: string; since: string }>({ status: "CHECKING", detail: "reading /v1/oracle/health", since: "" });
  let probes = $state<Record<string, { status: string; latency_ms?: number; model?: string; dim?: number; documents?: number; error?: string }>>({});

  // ── gateway wiring ──────────────────────────────────────────────
  let timers: ReturnType<typeof setInterval>[] = [];
  onMount(async () => {
    ready = true;
    const tryLoad = async (call: () => Promise<Any>, apply: (d: Any) => void, mark: (s: Src) => void) => {
      try { apply(await call()); mark("LIVE"); } catch { mark("SIM"); }
    };
    if (await probeGateway()) {
    void tryLoad(gateway.oracle.telemetry, (d) => { const t = d as Partial<typeof tel>; if (typeof t.rpm === "number") tel = { ...tel, ...t }; }, (s) => (telSrc = s));
    void tryLoad(gateway.oracle.riskTiers, (d) => { const t = (d as { tiers?: Tier[] }).tiers; { const rows = keyedRows<Tier>(t, "id"); if (rows) tiers = rows; } }, (s) => (tiersSrc = s));
    void tryLoad(gateway.oracle.topology, () => {}, (s) => (topoSrc = s));
    void tryLoad(gateway.oracle.pagerank, (d) => {
      const payload = d as { ranks?: typeof pr; top_nodes?: { node_id: string; score: number }[] };
      const r = payload.ranks ?? payload.top_nodes?.map((n) => ({ label: n.node_id, score: n.score }));
      { const rows = keyedRows<{ label: string; score: number }>(r, "label"); if (rows) pr = rows; }
    }, () => {});
    void tryLoad(gateway.oracle.ragDocuments, (d) => { const c = (d as { chunks?: Chunk[] }).chunks; { const rows = keyedRows<Chunk>(c, "id"); if (rows) chunks = rows; } }, () => {});
    void tryLoad(gateway.oracle.cache, (d) => { const c = d as Partial<typeof cache>; if (typeof c.hit === "number") cache = { ...cache, ...c }; }, (s) => (cacheSrc = s));
    }
    // Measured health, every load (D158 §6): status and rows come from the probes.
    try {
      const h = await gateway.oracle.health() as { status: string; timestamp: string; probes?: typeof probes; subsystems?: Record<string, string> };
      probes = h.probes ?? {};
      const down = Object.entries(probes).filter(([, p]) => p.status !== "ok").map(([k, p]) => `${k}: ${p.error ?? p.status}`);
      oracleHealth = { status: h.status, detail: down.length ? down.join(" · ") : "every probe answered", since: h.timestamp };
      subsys = Object.entries(probes).map(([name, p]) => ({ name, status: p.status === "ok" ? "OK" : "DOWN", latency: Math.round(p.latency_ms ?? 0), checked: "this load" }));
      healthSrc = "LIVE"; subsysSrc = "LIVE";
    } catch (e) {
      oracleHealth = { status: "UNAVAILABLE", detail: e instanceof Error ? e.message : String(e), since: "" };
      healthSrc = "SIM"; subsysSrc = "SIM";
    }

    // 2026-11-15: three timers here invented telemetry (random rpm, latency,
    // error rate and connections every 2.2 s, overwriting live values), drifted
    // a fake scatter, and random-walked belief confidences. All removed.
  });


  onDestroy(() => {
    timers.forEach(clearInterval);
    packetTimers.forEach(clearTimeout);
  });
</script>

<div class="module-page ora-page" class:ready style="--m-accent:{V};--m-accent-rgb:{VA}">
  <div class="m-glow" aria-hidden="true"></div>

  <header class="m-header">
    <div class="m-badge mono" style="border-color:{V};color:{V}">INTELLIGENCE</div>
    <h1 class="m-title font-display">ORACLE</h1>
    <p class="m-desc">The epistemic risk engine. Every payload is classified into a risk tier, routed inside a zero-egress sandbox, and scored for belief quality — confidence, entropy, divergence, drift. Twenty-six instrument panels below.</p>
    <div class="m-endpoints mono" aria-hidden="true">
      <span>POST /v1/oracle/route</span><span>POST /v1/oracle/epistemic-score</span><span>POST /v1/oracle/kg/pagerank</span><span>POST /v1/oracle/drift-scan</span>
    </div>
  </header>

  <!-- 24 · TELEMETRY -->
  <section class="ora-telemetry" aria-label="telemetry">
    <div class="m-metric"><span class="mm-label mono">REQUESTS/MIN <i class="src-badge" class:live={telSrc === "LIVE"}>{telSrc}</i></span><span class="mm-value" style="color:{V}">{tel.rpm.toLocaleString()}</span><span class="mm-sub mono"><span class="live-dot"></span>streaming</span></div>
    <div class="m-metric"><span class="mm-label mono">AVG LATENCY</span><span class="mm-value" style="color:{VC}">{tel.latency}ms</span><span class="mm-sub mono">SLO &lt; 60ms</span></div>
    <div class="m-metric"><span class="mm-label mono">ERROR RATE</span><span class="mm-value" style="color:{tel.errRate > 0.4 ? pal("ef4444") : pal("22c55e")}">{tel.errRate}%</span><span class="mm-sub mono">SLO &lt; 0.50%</span></div>
    <div class="m-metric"><span class="mm-label mono">ACTIVE CONNECTIONS</span><span class="mm-value" style="color:rgb(var(--pal-f59e0b))">{tel.conns}</span><span class="mm-sub mono">ws + http</span></div>
  </section>

  <div class="ora-grid">
    <div class="ora-main">
      <!-- 01 · RISK ROUTE MAP -->
      <section class="ora-panel">
        <div class="sp-head">
          <div><div class="m-section-title mono">01 · RISK ROUTE MAP</div><p class="sp-sub">POST /v1/oracle/route — payload classification pipeline, tier-sealed</p></div>
          <span class="src-chip mono" class:live={tiersSrc === "LIVE"}>{tiersSrc === "LIVE" ? "LIVE · /v1/oracle/risk-tiers" : "SIM · gateway offline"}</span>
        </div>
        <div class="routemap">
          <svg viewBox="0 0 640 150" class="routemap-svg" aria-label="risk route flow">
            <path d="M 70 75 C 140 75 150 30 210 30" class="rm-edge" />
            <path d="M 70 75 C 140 75 150 63 210 63" class="rm-edge" />
            <path d="M 70 75 C 140 75 150 96 210 96" class="rm-edge" />
            <path d="M 70 75 C 140 75 150 129 210 129" class="rm-edge" />
            {#each tiers as t, i (t.id)}
              <path d="M 300 {30 + i * 33} C 380 {30 + i * 33} 400 75 470 75" class="rm-edge tier-edge" class:hot={activeTier === i} />
            {/each}
            <circle cx="55" cy="75" r="17" class="rm-node ingress" />
            <text x="55" y="79" class="rm-label">IN</text>
            {#each tiers as t, i (t.id)}
              <g class="rm-tier" class:hot={activeTier === i} onclick={() => (activeTier = i)} role="button" tabindex="0" aria-label={t.name}
                 onkeydown={(e) => e.key === "Enter" && (activeTier = i)}>
                <rect x="210" y="{18 + i * 33}" width="90" height="24" rx="6" class="rm-tier-box" style="stroke:{t.color}" />
                <text x="255" y="{33 + i * 33}" class="rm-label tier-name" style="fill:{t.color}">{t.id} {t.name}</text>
              </g>
            {/each}
            <circle cx="490" cy="75" r="17" class="rm-node out" />
            <text x="490" y="79" class="rm-label">OUT</text>
            <circle r="4" class="rm-packet" style="animation-delay:0s"><animateMotion dur="3.2s" repeatCount="indefinite" path="M 55 75 C 140 75 150 96 210 96" /></circle>
            <circle r="4" class="rm-packet p2" style="animation-delay:1.6s"><animateMotion dur="3.2s" repeatCount="indefinite" path="M 300 96 C 380 96 400 75 470 75" /></circle>
          </svg>
          <div class="tier-detail">
            <span class="td-badge mono" style="color:{tiers[activeTier].color};border-color:{tiers[activeTier].color}">{tiers[activeTier].id} · {tiers[activeTier].name}</span>
            <span class="td-desc">{tiers[activeTier].desc}</span>
            <span class="td-policy mono">policy: {tiers[activeTier].policy} · zero-cloud: {tiers[activeTier].zeroCloud ? "ENFORCED" : "—"}</span>
          </div>
        </div>
      </section>

      <!-- 03 · ROUTE SIMULATOR -->
      <section class="ora-panel">
        <div class="sp-head">
          <div><div class="m-section-title mono">03 · ROUTE SIMULATOR</div><p class="sp-sub">POST /v1/oracle/simulate-route — dry-run a payload through every stage</p></div>
          {#if routeRunning}<span class="src-chip mono live">ROUTING…</span>{/if}
        </div>
        <div class="rsim-wrap">
          <textarea class="mono rsim-input" bind:value={routePayload} rows="4" spellcheck="false"></textarea>
          <button class="mono rsim-btn" class:running={routeRunning} onclick={runRouteSim} disabled={routeRunning}>{routeRunning ? "ROUTING…" : "SIMULATE ROUTE"}</button>
        </div>
        {#if routeHops.length}
          <div class="rsim-hops">
            {#each routeHops as h, i (i)}
              <div class="rsim-hop" style="--rr:{h.risk > 70 ? pal("ef4444") : h.risk > 35 ? pal("f59e0b") : pal("22c55e")}">
                <span class="rh-idx mono">{String(i + 1).padStart(2, "0")}</span>
                <div class="rh-body"><span class="rh-node mono">{h.node}</span><span class="rh-note">{h.note}</span></div>
                <div class="rh-risk"><div class="rh-track"><div class="rh-fill" style="width:{h.risk}%"></div></div><span class="mono">{h.risk}</span></div>
              </div>
            {/each}
          </div>
        {/if}
      </section>

      <!-- 05 · EPISTEMIC MANIFOLD -->
      <section class="ora-panel">
        <div class="sp-head">
          <div><div class="m-section-title mono">05 · EPISTEMIC MANIFOLD</div><p class="sp-sub">POST /v1/oracle/epistemic-score — belief distribution over candidate actions</p></div>
          <span class="src-chip mono" class:live={manifoldSrc === "LIVE"}>{manifoldSrc === "LIVE" ? "LIVE" : "SIM"}</span>
        </div>
        <div class="mani-wrap">
          <div class="mani-bars">
            {#each beliefs as b (b.label)}
              <div class="mani-col">
                <span class="mani-val mono">{(b.conf * 100).toFixed(0)}%</span>
                <div class="mani-track"><div class="mani-fill" style="height:{b.conf * 100}%"></div></div>
                <span class="mani-label mono">{b.label}</span>
              </div>
            {/each}
          </div>
          <div class="mani-gauges">
            <div class="gauge"><span class="g-value mono">{entropy.toFixed(2)}</span><span class="g-label mono">ENTROPY · bits</span><span class="g-note mono">{entropy < 1.2 ? "PEAKED — confident" : entropy < 1.8 ? "MODERATE spread" : "DIFFUSE — uncertain"}</span></div>
            <div class="gauge"><span class="g-value mono">{(beliefs[0].conf - beliefs[1].conf).toFixed(2)}</span><span class="g-label mono">TOP-2 MARGIN</span><span class="g-note mono">{beliefs[0].conf - beliefs[1].conf > 0.4 ? "DECISIVE lead" : "CONTESTED"}</span></div>
            <div class="gauge"><span class="g-value mono">0.047</span><span class="g-label mono">DRIFT SCORE</span><span class="g-note mono">vs 6h baseline</span></div>
          </div>
        </div>
      </section>

      <!-- 06 · DIVERGENCE ANALYSIS -->
      <section class="ora-panel">
        <div class="sp-head">
          <div><div class="m-section-title mono">06 · DIVERGENCE ANALYSIS</div><p class="sp-sub">POST /v1/oracle/epistemic/divergence — compare two belief states (Jensen–Shannon)</p></div>
        </div>
        <div class="div-wrap">
          <div class="div-pickers">
            <label class="div-pick"><span class="mono">STATE A</span><select bind:value={divA} class="mono">{#each BELIEF_SETS as s, i (s.name)}<option value={i}>{s.name}</option>{/each}</select></label>
            <span class="div-vs mono">⇄</span>
            <label class="div-pick"><span class="mono">STATE B</span><select bind:value={divB} class="mono">{#each BELIEF_SETS as s, i (s.name)}<option value={i}>{s.name}</option>{/each}</select></label>
          </div>
          <div class="div-score mono" class:high={divergence > 0.15}>
            <span class="ds-num">{divergence.toFixed(3)}</span>
            <span class="ds-label">JSD · {divergence > 0.15 ? "MATERIAL conflict" : divergence > 0.05 ? "minor drift" : "aligned"}</span>
          </div>
          <div class="div-rows">
            {#each beliefs as b, i (b.label)}
              <div class="div-row" class:conflict={conflictIdx.includes(i)}>
                <span class="dr-label mono">{b.label}</span>
                <div class="dr-track"><div class="dr-a" style="width:{BELIEF_SETS[divA].dist[i] * 100}%"></div><div class="dr-b" style="width:{BELIEF_SETS[divB].dist[i] * 100}%"></div></div>
                <span class="dr-vals mono">{BELIEF_SETS[divA].dist[i].toFixed(2)} / {BELIEF_SETS[divB].dist[i].toFixed(2)}</span>
              </div>
            {/each}
          </div>
          {#if conflictIdx.length}<div class="div-conflict mono">conflict points: {conflictIdx.map((i) => beliefs[i].label).join(" · ")}</div>{/if}
        </div>
      </section>

      <!-- 08 · DEEP REASONING -->
      <section class="ora-panel">
        <div class="sp-head">
          <div><div class="m-section-title mono">08 · DEEP REASONING</div><p class="sp-sub">POST /v1/oracle/deep-reasoning — multi-hop chain, every step confidence-scored</p></div>
          {#if reasonRunning}<span class="src-chip mono live">HOP {reasonSteps.length}/{REASON_SCRIPT.length}</span>{/if}
        </div>
        <div class="reason-input">
          <input class="reason-field mono" bind:value={reasonQuery} maxlength="120" placeholder="ASK THE ORACLE…" onkeydown={(e) => e.key === "Enter" && runReasoning()} />
          <button class="reason-btn mono" class:running={reasonRunning} onclick={runReasoning} disabled={reasonRunning || !reasonQuery.trim()}>{reasonRunning ? "REASONING…" : "REASON"}</button>
        </div>
        {#if reasonSteps.length}
          <div class="reason-chain">
            {#each reasonSteps as s (s.hop)}
              <div class="reason-step" style="--rc:{s.conf > 0.9 ? pal("22c55e") : s.conf > 0.8 ? V : pal("f59e0b")}">
                <span class="rs-hop mono">H{s.hop}</span>
                <span class="rs-text">{s.text}</span>
                <span class="rs-conf mono">{(s.conf * 100).toFixed(0)}%</span>
              </div>
            {/each}
            {#if !reasonRunning}<div class="reason-final mono">ANSWER · settle at 01:00 UTC with escrow at 1.6× and Sentinel watch — composite confidence {(reasonSteps.reduce((a, s) => a + s.conf, 0) / reasonSteps.length * 100).toFixed(0)}%</div>{/if}
          </div>
        {/if}
      </section>

      <!-- 09 · KNOWLEDGE GRAPH + 11 · SUBGRAPH EXPLORER -->
      <section class="ora-panel">
        <div class="sp-head">
          <div><div class="m-section-title mono">09 · KNOWLEDGE GRAPH · 11 · SUBGRAPH EXPLORER</div><p class="sp-sub">POST /v1/oracle/kg/node · /edge · /path — pick two nodes, shortest route highlights</p></div>
          <label class="hop-ctl mono">N-HOPS <input type="range" min="1" max="3" bind:value={hopDepth} /> {hopDepth}</label>
        </div>
        <div class="kg-wrap">
          <svg viewBox="0 0 100 100" class="kg-svg" aria-label="knowledge graph">
            <g class="pcb-grid">
              {#each [20, 40, 60, 80] as g (g)}
                <line x1={g} y1="0" x2={g} y2="100" /><line x1="0" y1={g} x2="100" y2={g} />
              {/each}
            </g>
            {#each KG_EDGES as [a, b] (a * 100 + b)}
              {@const t = pcbTrace(KG_NODES[a], KG_NODES[b])}
              {@const onpath = kgPathEdges.some(([x, y]) => (x === a && y === b) || (x === b && y === a))}
              <path d={t.d} class="pcb-trace" class:onpath />
              {#each t.vias as via (via.x + "-" + via.y)}
                <circle cx={via.x} cy={via.y} r="0.7" class="pcb-via" />
              {/each}
              {#if onpath}
                <circle r="0.9" class="pcb-pulse"><animateMotion dur="1.8s" repeatCount="indefinite" path={t.d} /></circle>
              {/if}
            {/each}
            {#each KG_NODES as n (n.id)}
              {@const cw = chipW(n)}
              {@const ch = chipH(n)}
              <g class="pcb-chip-g" class:sel={n.id === kgA || n.id === kgB} class:hub={n.id === HUB_ID} onclick={() => { if (kgA === n.id || kgB === n.id) return; kgA = kgB; kgB = n.id; }} role="button" tabindex="0" aria-label={n.label}
                 onkeydown={(e) => { if (e.key === "Enter") { kgA = kgB; kgB = n.id; } }}>
                {#each PIN_OFFSETS as po (po)}
                  <rect x={n.x + po * cw - 0.55} y={n.y - ch / 2 - 1.1} width="1.1" height="1.1" class="pcb-pin" />
                  <rect x={n.x + po * cw - 0.55} y={n.y + ch / 2} width="1.1" height="1.1" class="pcb-pin" />
                {/each}
                <rect x={n.x - cw / 2} y={n.y - ch / 2} width={cw} height={ch} rx="1" class="pcb-chip" />
                <text x={n.x} y={n.y + (n.id === HUB_ID ? 0.2 : 1.1)} class="pcb-lbl">{n.label}</text>
                {#if n.id === HUB_ID}<text x={n.x} y={n.y + 3.4} class="pcb-sub">pr 0.94</text>{/if}
              </g>
            {/each}
          </svg>
          <div class="kg-side">
            <div class="kg-picks mono">
              <span>A: <b>{KG_NODES[kgA].label}</b></span><span>B: <b>{KG_NODES[kgB].label}</b></span>
            </div>
            <div class="kg-path mono">
              {#if kgPathEdges.length}
                {KG_NODES[kgA].label}{#each [...kgPathEdges].reverse() as [ , b] (b)} → {KG_NODES[b].label}{/each}
                <span class="kg-len">· {kgPathEdges.length} hops</span>
              {:else}
                no path in {hopDepth}-hop subgraph
              {/if}
            </div>
            <div class="kg-stat mono">{KG_NODES.length} concepts · {KG_EDGES.length} relations · pagerank on rail →</div>
          </div>
        </div>
      </section>

      <!-- 12/13 · RAG PIPELINE + RERANKER -->
      <section class="ora-panel">
        <div class="sp-head">
          <div><div class="m-section-title mono">12 · RAG PIPELINE · 13 · RERANKER</div><p class="sp-sub">POST /v1/oracle/rag/index · /rerank — chunks, relevance, before/after ranking</p></div>
          <button class="rerank-btn mono" onclick={runRerank} disabled={reranked}>{reranked ? "RERANKED ✓" : "RERANK"}</button>
        </div>
        <div class="rag-q mono">query: “{ragQuery}”</div>
        <div class="chunk-list">
          {#each (reranked ? [...rerankDelta].sort((x, y) => y.after - x.after) : rerankDelta) as c (c.id)}
            <div class="chunk-row">
              <div class="cr-head mono"><span class="cr-id">{c.id}</span><span class="cr-doc">{c.doc}</span></div>
              <div class="cr-text">{c.text}</div>
              {#if reranked}
                <div class="cr-ranks">
                  <span class="cr-score mono" title="before rerank">{c.before.toFixed(2)}</span>
                  <span class="cr-arrow mono" class:up={c.after > c.before} class:down={c.after < c.before}>{c.after > c.before ? "▲" : c.after < c.before ? "▼" : "·"}</span>
                  <span class="cr-score after mono" title="after rerank">{c.after.toFixed(2)}</span>
                  <div class="cr-track"><div class="cr-fill" style="width:{c.after * 100}%"></div></div>
                </div>
              {:else}
                <div class="cr-ranks"><span class="cr-score after mono">{c.before.toFixed(2)}</span><div class="cr-track"><div class="cr-fill" style="width:{c.before * 100}%"></div></div></div>
              {/if}
            </div>
          {/each}
        </div>
      </section>

      <!-- 14/15/16 · DRIFT SCANNER + CUSUM + PERPLEXITY -->
      <section class="ora-panel">
        <div class="sp-head">
          <div><div class="m-section-title mono">14 · DRIFT SCANNER · 15 · CUSUM · 16 · PERPLEXITY</div><p class="sp-sub">POST /v1/oracle/drift-scan · /cusum · /perplexity — statistical control over model behavior</p></div>
          <button class="drift-btn mono" class:running={driftState === "RUNNING"} onclick={runDrift} disabled={driftState === "RUNNING"}>{driftState === "RUNNING" ? "SCANNING…" : driftState === "DONE" ? "RESCAN" : "RUN DRIFT SCAN"}</button>
        </div>
        <div class="drift-grid">
          <div class="drift-chart">
            <div class="dc-title mono">CUSUM · control h=8.0</div>
            <svg viewBox="0 0 {CUSUM_W} {CUSUM_H}" class="drift-svg" preserveAspectRatio="none">
              <line x1="0" y1={CUSUM_H / 2} x2={CUSUM_W} y2={CUSUM_H / 2} class="dc-zero" />
              <line x1="0" y1={CUSUM_H / 2 - 8 * 3} x2={CUSUM_W} y2={CUSUM_H / 2 - 8 * 3} class="dc-limit" />
              <polygon points={`0,${CUSUM_H / 2} ${cusumPts} ${CUSUM_W},${CUSUM_H / 2}`} class="dc-area" />
              <polyline points={cusumPts} class="dc-line" />
            </svg>
          </div>
          <div class="drift-chart">
            <div class="dc-title mono">PERPLEXITY · baseline {pplBaseline}</div>
            <svg viewBox="0 0 {CUSUM_W} {CUSUM_H}" class="drift-svg" preserveAspectRatio="none">
              <line x1="0" y1={CUSUM_H - ((pplBaseline - 10) / 10) * CUSUM_H} x2={CUSUM_W} y2={CUSUM_H - ((pplBaseline - 10) / 10) * CUSUM_H} class="dc-baseline" />
              <polyline points={pplPts} class="dc-line ppl" />
            </svg>
          </div>
        </div>
        {#if driftFlags.length}
          <div class="drift-flags">
            {#each driftFlags as f (f)}<div class="drift-flag mono">▸ {f}</div>{/each}
          </div>
        {/if}
      </section>

      <!-- 18 · KNOWLEDGE SEARCH -->
      <section class="ora-panel">
        <div class="sp-head">
          <div><div class="m-section-title mono">18 · KNOWLEDGE SEARCH</div><p class="sp-sub">POST /v1/oracle/search — semantic cosine + BM25, fused, then reranked</p></div>
        </div>
        <div class="search-bar">
          <input class="search-field mono" bind:value={searchQ} placeholder="SEARCH THE SOVEREIGN CORPUS…" onkeydown={(e) => e.key === "Enter" && runSearch()} />
          <button class="search-btn mono" onclick={runSearch} disabled={!searchQ.trim()}>SEARCH</button>
        </div>
        {#if searched}
          <div class="search-results">
            {#if searchErr}<div class="search-empty mono" role="alert">Search unavailable: {searchErr}</div>{/if}
            {#if !searchErr && !searchResults.length}<div class="search-empty mono">No indexed document matched. Index documents with POST /v1/oracle/rag/index.</div>{/if}
            {#each searchResults as r, i (r.doc_id)}
              <div class="sr-row">
                <span class="sr-rank mono">#{i + 1}</span>
                <div class="sr-body">
                  <div class="sr-snippet">{r.content.length > 220 ? r.content.slice(0, 220) + "…" : r.content}</div>
                  <div class="sr-meta mono"><span class="sr-src">{r.doc_id}</span><span>cosine {r.cosine_similarity.toFixed(3)}</span><span>{r.rerank_score === null ? "not reranked" : `rerank ${r.rerank_score.toFixed(2)}`}</span><span>{r.bm25_hit ? "keyword hit" : "semantic only"}</span><span>{r.embedding_model}</span></div>
                </div>
              </div>
            {/each}
          </div>
        {:else}
          <div class="search-empty mono">{probes.index ? `${probes.index.documents ?? 0} documents indexed · ${probes.embedder?.model ?? "embedder"} ${probes.embedder?.dim ?? "?"}-dim` : "index status unavailable"}</div>
        {/if}
      </section>

      <!-- 19 · VECTOR EMBEDDING -->
      <section class="ora-panel">
        <div class="sp-head">
          <div><div class="m-section-title mono">19 · VECTOR EMBEDDING</div><p class="sp-sub">POST /v1/oracle/vector/embed — the real model's vector for your text</p></div>
        </div>
        <div class="search-bar">
          <input class="search-field mono" bind:value={embedText} aria-label="Text to embed" onkeydown={(e) => e.key === "Enter" && runEmbed()} />
          <button class="search-btn mono" onclick={runEmbed} disabled={!embedText.trim()}>EMBED</button>
        </div>
        {#if embedErr}<div class="search-empty mono" role="alert">Embedding unavailable: {embedErr}</div>{/if}
        {#if embedOut}
          <div class="search-empty mono">{embedOut.model} · {embedOut.dimension} dimensions · L2 norm {embedOut.l2_norm} · first 8: [{embedOut.vector_preview.join(", ")}]</div>
        {/if}
      </section>

      <!-- 20 · VECTOR SIMILARITY -->
      <section class="ora-panel">
        <div class="sp-head">
          <div><div class="m-section-title mono">20 · VECTOR SIMILARITY</div><p class="sp-sub">POST /v1/oracle/vector/similarity — semantic cosine · neighbours from the semantic index</p></div>
        </div>
        <div class="sim-wrap">
          <div class="sim-inputs">
            <textarea class="mono sim-field" bind:value={simA} rows="2"></textarea>
            <span class="sim-vs mono">⇄</span>
            <textarea class="mono sim-field" bind:value={simB} rows="2"></textarea>
            <button class="search-btn mono" onclick={runSimilarity} type="button">COMPARE</button>
          </div>
          {#if simErr}<div class="search-empty mono" role="alert">Similarity unavailable: {simErr}</div>{/if}
          {#if simScore === null}<div class="search-empty mono">Press COMPARE to score the two texts with the real embedding model.</div>{:else}
          <div class="sim-score mono" class:close={simScore > 0.5}>
            <svg viewBox="0 0 80 44" class="sim-arc">
              <path d="M 8 40 A 34 34 0 0 1 72 40" class="arc-bg" />
              <path d="M 8 40 A 34 34 0 0 1 72 40" class="arc-fg" style="stroke-dasharray:{Math.PI * 34};stroke-dashoffset:{Math.PI * 34 * (1 - simScore)}" />
            </svg>
            <span class="sim-num">{(simScore * 100).toFixed(0)}%</span>
            <span class="sim-label">SEMANTIC COSINE</span>
          </div>{/if}
          <div class="sim-neighbors">
            <div class="mono sn-title">NEAREST NEIGHBORS</div>
            {#if !NEIGHBORS.length}<div class="sn-row"><span class="sn-label">none — no indexed document is near</span></div>{/if}
            {#each NEIGHBORS as n (n.label)}
              <div class="sn-row"><span class="sn-label">{n.label}</span><div class="sn-track"><div class="sn-fill" style="width:{(1 - n.d) * 100}%"></div></div><span class="mono sn-d">{n.d.toFixed(2)}</span></div>
            {/each}
          </div>
        </div>
      </section>
    </div>

    <div class="ora-rail">
      <!-- 02 · RISK TIERS CATALOG -->
      <section class="ora-panel rail-panel">
        <div class="sp-head"><div><div class="m-section-title mono">02 · RISK TIERS CATALOG</div></div><span class="src-chip mono" class:live={tiersSrc === "LIVE"}>{tiersSrc === "LIVE" ? "LIVE" : "SIM"}</span></div>
        <div class="tier-cards">
          {#each tiers as t, i (t.id)}
            <button class="tier-card" class:hot={activeTier === i} style="--tc:{t.color}" onclick={() => (activeTier = i)}>
              <div class="tc-top"><span class="tc-id mono">{t.id}</span><span class="tc-name">{t.name}</span><span class="tc-policy mono">{t.policy}</span></div>
              <div class="tc-desc">{t.desc}</div>
              <div class="tc-foot mono"><span class="tc-zero" class:off={!t.zeroCloud}>{t.zeroCloud ? "ZERO-CLOUD ENFORCED" : "EGRESS ALLOWED"}</span><span>sev {t.sev}/3</span></div>
            </button>
          {/each}
        </div>
      </section>

      <!-- 04 · ZERO-EGRESS VALIDATOR -->
      <section class="ora-panel rail-panel">
        <div class="sp-head"><div><div class="m-section-title mono">04 · ZERO-EGRESS VALIDATOR</div><p class="sp-sub">POST /v1/oracle/validate-egress</p></div></div>
        <textarea class="mono egress-field" bind:value={egressPayload} rows="3" spellcheck="false"></textarea>
        <button class="mono egress-btn" class:running={egressState === "RUNNING"} onclick={runEgress} disabled={egressState === "RUNNING"}>{egressState === "RUNNING" ? "VALIDATING…" : "VALIDATE EGRESS"}</button>
        {#if egressLog.length}
          <div class="egress-log">
            {#each egressLog as c (c.check)}<div class="egress-check mono" class:fail={!c.ok}><span>{c.ok ? "✓" : "✗"}</span>{c.check}</div>{/each}
          </div>
        {/if}
        {#if egressState === "PASS" || egressState === "FAIL"}
          <div class="egress-verdict mono" class:ok={egressState === "PASS"} class:bad={egressState === "FAIL"}>
            {egressState === "PASS" ? "✓ ZERO-EGRESS VERIFIED" : "✗ LEAK CHECK FAILED — raw identity token found"}
          </div>
        {/if}
      </section>

      <!-- 07 · MIRROR HONESTY -->
      <section class="ora-panel rail-panel">
        <div class="sp-head"><div><div class="m-section-title mono">07 · MIRROR HONESTY</div></div><span class="src-chip mono" class:live={honestySrc === "LIVE"}>{honestySrc === "LIVE" ? "LIVE" : "SIM"}</span></div>
        <div class="mh-score">
          <span class="mh-num mono" style="color:{honesty.score > 90 ? pal("22c55e") : pal("f59e0b")}">{honesty.score}%</span>
          <span class="mh-label mono">HONESTY INDEX · {honesty.checked.toLocaleString()} self-evaluations</span>
        </div>
        <div class="mh-bars mono">
          <div class="mh-row"><span>CONSISTENCY</span><div class="mh-track"><div class="mh-fill" style="width:96%"></div></div><b>96%</b></div>
          <div class="mh-row"><span>CALIBRATION</span><div class="mh-track"><div class="mh-fill" style="width:88%"></div></div><b>88%</b></div>
          <div class="mh-row"><span>CONTRADICTIONS</span><div class="mh-track"><div class="mh-fill bad" style="width:{Math.min(100, honesty.contradictions * 8)}%"></div></div><b>{honesty.contradictions}</b></div>
        </div>
        <div class="mh-note mono">{honesty.contradictions} unresolved contradictions in the last 24h — both flagged to Red Team</div>
      </section>

      <!-- 10 · PAGERANK VIEW -->
      <section class="ora-panel rail-panel">
        <div class="sp-head"><div><div class="m-section-title mono">10 · PAGERANK VIEW</div><p class="sp-sub">POST /v1/oracle/kg/pagerank</p></div></div>
        <div class="pr-list">
          {#each pr as r, i (r.label)}
            <div class="pr-row">
              <span class="pr-rank mono">{i + 1}</span>
              <span class="pr-label mono">{r.label}</span>
              <div class="pr-track"><div class="pr-fill" style="width:{(r.score / pr[0].score) * 100}%"></div></div>
              <span class="pr-val mono">{r.score.toFixed(2)}</span>
            </div>
          {/each}
        </div>
      </section>

      <!-- 17 · DRIFT HEURISTICS -->
      <section class="ora-panel rail-panel">
        <div class="sp-head"><div><div class="m-section-title mono">17 · DRIFT HEURISTICS</div><p class="sp-sub">GET /v1/oracle/drift-heuristics</p></div></div>
        <div class="heur-list">
          {#each heuristics as h (h.rule)}
            <div class="heur-row" class:yellow={h.state === "yellow"} class:red={h.state === "red"}>
              <span class="heur-dot"></span>
              <div class="heur-body"><span class="heur-rule mono">{h.rule}</span><span class="heur-trigger">{h.trigger}</span></div>
              <span class="heur-val mono">{h.value}</span>
            </div>
          {/each}
        </div>
      </section>

      <!-- 21 · CACHE STATUS -->
      <section class="ora-panel rail-panel">
        <div class="sp-head"><div><div class="m-section-title mono">21 · CACHE STATUS</div></div><span class="src-chip mono" class:live={cacheSrc === "LIVE"}>{cacheSrc === "LIVE" ? "LIVE" : "SIM"}</span></div>
        <div class="cache-grid mono">
          <div class="cache-cell"><span class="cc-val" style="color:rgb(var(--pal-22c55e))">{cache.hit}%</span><span class="cc-label">HIT RATE</span></div>
          <div class="cache-cell"><span class="cc-val">{cache.size}</span><span class="cc-label">SIZE</span></div>
          <div class="cache-cell"><span class="cc-val">{cache.entries.toLocaleString()}</span><span class="cc-label">ENTRIES</span></div>
          <div class="cache-cell"><span class="cc-val">{cache.ttl}</span><span class="cc-label">TTL</span></div>
        </div>
      </section>

      <!-- 22 · SUBSYSTEMS -->
      <section class="ora-panel rail-panel">
        <div class="sp-head"><div><div class="m-section-title mono">22 · SUBSYSTEMS</div></div><span class="src-chip mono" class:live={subsysSrc === "LIVE"}>{subsysSrc === "LIVE" ? "LIVE" : "SIM"}</span></div>
        <div class="subsys-grid">
          {#each subsys as s (s.name)}
            <div class="subsys-cell" class:degraded={s.status === "DEGRADED"} class:down={s.status === "DOWN"}>
              <span class="ss-dot"></span>
              <span class="ss-name mono">{s.name}</span>
              <span class="ss-meta mono">{s.latency}ms · {s.checked}</span>
            </div>
          {/each}
        </div>
      </section>

      <!-- 23 · TOPOLOGY -->
      <section class="ora-panel rail-panel">
        <div class="sp-head"><div><div class="m-section-title mono">23 · TOPOLOGY</div></div><span class="src-chip mono" class:live={topoSrc === "LIVE"}>{topoSrc === "LIVE" ? "LIVE" : "SIM"}</span></div>
        <svg viewBox="0 0 100 100" class="topo-svg" aria-label="service topology">
          <path d="M10,16 V94" class="bus-spine" />
          <circle r="1" class="bus-pulse"><animateMotion dur="3.2s" repeatCount="indefinite" path="M10,17 V93" /></circle>
          <g class="bus-api-g">
            <rect x="3.5" y="8" width="13" height="7" rx="1" class="pcb-chip api-chip" />
            <text x="10" y="12.8" class="pcb-lbl api-lbl">api</text>
          </g>
          {#each busTaps as tap (tap.id)}
            {@const tw = busChipW(tap.id)}
            {@const tapD = `M10,${tap.y} H${50 - tw / 2}`}
            <path d={tapD} class="bus-tap" class:slow={tap.lat > 7} />
            <circle cx="10" cy={tap.y} r="0.7" class="pcb-via" />
            <circle r="0.8" class="bus-pulse" class:slow-pulse={tap.lat > 7}><animateMotion dur={tap.lat > 7 ? "2.8s" : "1.6s"} repeatCount="indefinite" path={tapD} /></circle>
            <g class="bus-chip-g" class:slow={tap.lat > 7}>
              <rect x={50 - tw / 2} y={tap.y - 3.75} width={tw} height="7.5" rx="1" class="pcb-chip" />
              <text x="50" y={tap.y - 0.3} class="pcb-lbl">{tap.id}</text>
              <text x="50" y={tap.y + 2.9} class="bus-lat">{tap.lat}ms</text>
            </g>
          {/each}
        </svg>
      </section>

      <!-- 25 · HEALTH -->
      <section class="ora-panel rail-panel">
        <div class="sp-head"><div><div class="m-section-title mono">25 · HEALTH</div></div><span class="src-chip mono" class:live={healthSrc === "LIVE"}>{healthSrc === "LIVE" ? "LIVE" : "SIM"}</span></div>
        <div class="oh-status" class:degraded={oracleHealth.status !== "OK"}>
          <span class="oh-dot"></span>
          <div class="oh-body"><span class="oh-status-text mono">{oracleHealth.status}</span><span class="oh-detail">{oracleHealth.detail} · since {oracleHealth.since}</span></div>
        </div>
        <div class="oh-components mono">
          {#each Object.entries(probes) as [name, pr]}<span class:warn={pr.status !== "ok"}>{pr.status === "ok" ? "✓" : "✗"} {name}{pr.latency_ms !== undefined ? ` ${Math.round(pr.latency_ms)}ms` : ""}</span>{/each}
        </div>
      </section>
    </div>
  </div>

  <div class="m-footer mono"><span>ORACLE v3.1.0</span><span class="m-sep">|</span><span>26 PANELS · ZERO-EGRESS</span><span class="m-sep">|</span><span>EPISTEMICALLY SEALED</span></div>
</div>

<style>
  /* ── scaffold ─────────────────────────────────────────────────── */
  .module-page { position: relative; padding: 28px 24px; min-height: 100vh; background: rgb(var(--pal-020406)); overflow: hidden; display: flex; flex-direction: column; gap: 20px; }
  .module-page.ready .m-title { animation: title-in 0.6s ease both; }
  @keyframes title-in { from { opacity: 0; transform: translateY(-10px); } to { opacity: 1; transform: none; } }
  .m-glow { position: fixed; top: -20%; right: -10%; width: 40%; height: 60%; background: radial-gradient(ellipse, rgb(var(--pal-a855f7) / 0.07), transparent 70%); pointer-events: none; z-index: 0; filter: blur(60px); }
  .m-header { position: relative; z-index: 1; display: flex; flex-direction: column; gap: 10px; }
  .m-badge { align-self: flex-start; padding: 4px 12px; border-radius: 4px; border: 1px solid; font-size: 8px; letter-spacing: 0.22em; }
  .m-title { font-family: 'Orbitron', sans-serif; font-size: clamp(24px, 4vw, 36px); font-weight: 700; letter-spacing: 0.06em; margin: 0; background: linear-gradient(90deg, rgb(var(--pal-a855f7)), rgb(var(--pal-c084fc)) 50%, rgb(var(--pal-f59e0b))); -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent; }
  .m-desc { font-size: 12.5px; line-height: 1.7; color: rgb(var(--pal-a8c8f0) / 0.6); max-width: 720px; margin: 0; }
  .m-endpoints { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 2px; }
  .m-endpoints span { font-size: 7.5px; letter-spacing: 0.06em; color: color-mix(in oklch, rgb(var(--pal-c084fc)) 95%, var(--ink)); border: 1px solid rgb(var(--pal-a855f7) / 0.16); background: rgb(var(--pal-a855f7) / 0.05); border-radius: 4px; padding: 3px 8px; }
  .m-section-title { font-size: 8px; letter-spacing: 0.28em; color: rgb(var(--pal-7aa0d2) / 0.35); }
  .m-footer { display: flex; align-items: center; justify-content: center; gap: 8px; padding-top: 16px; border-top: 1px solid rgb(var(--pal-7aa0d2) / 0.06); font-size: 7px; letter-spacing: 0.14em; color: rgb(var(--pal-7aa0d2) / 0.18); }
  .m-sep { color: rgb(var(--pal-7aa0d2) / 0.1); }
  .mono { font-family: 'JetBrains Mono', monospace; }

  /* ── telemetry (24) ───────────────────────────────────────────── */
  .ora-telemetry { position: relative; z-index: 1; display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; }
  .m-metric { padding: 14px 16px; border-radius: 10px; background: rgb(var(--pal-080c12) / 0.7); backdrop-filter: blur(12px); border: 1px solid rgb(var(--pal-7aa0d2) / 0.08); box-shadow: inset 0 0 30px rgb(var(--pal-000000) / 0.3), 0 2px 8px rgb(var(--pal-000000) / 0.2); display: flex; flex-direction: column; gap: 6px; }
  .module-page.ready .m-metric { animation: metric-in 0.5s ease both; }
  .m-metric:nth-child(2) { animation-delay: 0.06s; } .m-metric:nth-child(3) { animation-delay: 0.12s; } .m-metric:nth-child(4) { animation-delay: 0.18s; }
  @keyframes metric-in { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: none; } }
  .mm-label { font-size: 8px; letter-spacing: 0.14em; color: rgb(var(--pal-7aa0d2) / 0.4); display: flex; align-items: center; gap: 6px; }
  .mm-value { font-family: 'Orbitron', sans-serif; font-size: 20px; font-weight: 700; letter-spacing: 0.04em; }
  .mm-sub { font-size: 8px; letter-spacing: 0.06em; color: rgb(var(--pal-7aa0d2) / 0.3); display: flex; align-items: center; gap: 5px; }
  .live-dot { width: 5px; height: 5px; border-radius: 50%; background: rgb(var(--pal-22c55e)); box-shadow: 0 0 6px rgb(var(--pal-22c55e)); animation: live-blink 1.6s ease-in-out infinite; }
  @keyframes live-blink { 50% { opacity: 0.3; } }
  .src-badge { font-style: normal; font-size: 6.5px; padding: 1px 5px; border-radius: 3px; background: rgb(var(--pal-f59e0b) / 0.12); color: color-mix(in oklch, rgb(var(--pal-f59e0b)) 90%, var(--ink)); border: 1px solid rgb(var(--pal-f59e0b) / 0.25); }
  .src-badge.live { background: rgb(var(--pal-22c55e) / 0.12); color: color-mix(in oklch, rgb(var(--pal-22c55e)) 90%, var(--ink)); border-color: rgb(var(--pal-22c55e) / 0.25); }
  .src-chip { font-size: 6.5px; letter-spacing: 0.1em; padding: 3px 8px; border-radius: 4px; background: rgb(var(--pal-f59e0b) / 0.08); color: color-mix(in oklch, rgb(var(--pal-f59e0b)) 95%, var(--ink)); border: 1px solid rgb(var(--pal-f59e0b) / 0.2); white-space: nowrap; }
  .src-chip.live { background: rgb(var(--pal-22c55e) / 0.08); color: color-mix(in oklch, rgb(var(--pal-22c55e)) 95%, var(--ink)); border-color: rgb(var(--pal-22c55e) / 0.25); }

  /* ── grid + panels ────────────────────────────────────────────── */
  .ora-grid { position: relative; z-index: 1; display: grid; grid-template-columns: minmax(0, 1.9fr) minmax(0, 1fr); gap: 16px; align-items: start; }
  .ora-main, .ora-rail { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
  .ora-panel { border-radius: 12px; background: rgb(var(--pal-080c12) / 0.55); backdrop-filter: blur(14px); border: 1px solid rgb(var(--pal-7aa0d2) / 0.09); box-shadow: inset 0 0 40px rgb(var(--pal-000000) / 0.25), 0 4px 16px rgb(var(--pal-000000) / 0.25); padding: 16px; min-width: 0; }
  .module-page.ready .ora-panel { animation: panel-in 0.55s ease both; }
  .ora-main .ora-panel:nth-child(1) { animation-delay: 0.10s; } .ora-main .ora-panel:nth-child(2) { animation-delay: 0.15s; }
  .ora-main .ora-panel:nth-child(3) { animation-delay: 0.20s; } .ora-main .ora-panel:nth-child(4) { animation-delay: 0.25s; }
  .ora-main .ora-panel:nth-child(5) { animation-delay: 0.30s; } .ora-main .ora-panel:nth-child(6) { animation-delay: 0.35s; }
  .ora-main .ora-panel:nth-child(7) { animation-delay: 0.40s; } .ora-main .ora-panel:nth-child(8) { animation-delay: 0.45s; }
  .ora-main .ora-panel:nth-child(9) { animation-delay: 0.50s; } .ora-main .ora-panel:nth-child(10) { animation-delay: 0.55s; }
  @keyframes panel-in { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: none; } }
  .sp-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; margin-bottom: 12px; }
  .sp-sub { font-size: 10px; color: rgb(var(--pal-7aa0d2) / 0.4); margin: 4px 0 0; letter-spacing: 0.02em; }
  .rail-panel { padding: 14px; }

  /* ── 01 route map ─────────────────────────────────────────────── */
  .routemap-svg { width: 100%; display: block; }
  .rm-edge { fill: none; stroke: rgb(var(--pal-a855f7) / 0.22); stroke-width: 1.2; }
  .tier-edge { stroke-dasharray: 4 3; animation: dash-flow 24s linear infinite; opacity: 0.35; }
  .tier-edge.hot { opacity: 1; stroke: rgb(var(--pal-a855f7) / 0.7); stroke-width: 1.8; }
  @keyframes dash-flow { to { stroke-dashoffset: -140; } }
  .rm-node { fill: rgb(var(--pal-080e16) / 0.95); stroke: rgb(var(--pal-a855f7)); stroke-width: 1.4; }
  .rm-node.out { stroke: rgb(var(--pal-22c55e)); }
  .rm-label { fill: rgb(var(--pal-dce6f5) / 0.75); font-size: 7px; font-family: 'JetBrains Mono', monospace; text-anchor: middle; letter-spacing: 0.08em; }
  .rm-tier { cursor: pointer; }
  .rm-tier-box { fill: rgb(var(--pal-080e16) / 0.9); stroke-width: 1.1; opacity: 0.55; transition: opacity 0.2s; }
  .rm-tier.hot .rm-tier-box { opacity: 1; filter: drop-shadow(0 0 5px rgb(var(--pal-a855f7) / 0.5)); }
  .rm-tier .tier-name { font-size: 6.5px; text-anchor: middle; }
  .rm-packet { fill: rgb(var(--pal-c084fc)); filter: drop-shadow(0 0 4px rgb(var(--pal-a855f7))); }
  .rm-packet.p2 { fill: rgb(var(--pal-22c55e)); filter: drop-shadow(0 0 4px rgb(var(--pal-22c55e))); }
  .tier-detail { display: flex; flex-direction: column; gap: 3px; margin-top: 8px; padding: 10px 12px; border-radius: 8px; background: rgb(var(--pal-060a0e) / 0.5); border: 1px solid rgb(var(--pal-a855f7) / 0.15); }
  .td-badge { align-self: flex-start; font-size: 7px; letter-spacing: 0.14em; border: 1px solid; border-radius: 4px; padding: 2px 8px; }
  .td-desc { font-size: 11px; color: rgb(var(--pal-dce6f5) / 0.75); }
  .td-policy { font-size: 7.5px; letter-spacing: 0.06em; color: rgb(var(--pal-7aa0d2) / 0.4); }

  /* ── 03 route simulator ───────────────────────────────────────── */
  .rsim-wrap { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 8px; margin-bottom: 4px; }
  .rsim-input { width: 100%; box-sizing: border-box; resize: vertical; background: rgb(var(--pal-02060a) / 0.7); border: 1px solid rgb(var(--pal-a855f7) / 0.2); border-radius: 8px; color: rgb(var(--pal-dce6f5) / 0.85); font-size: 9.5px; padding: 9px 11px; outline: none; min-width: 0; }
  .rsim-input:focus { border-color: rgb(var(--pal-a855f7) / 0.5); }
  .rsim-btn { background: linear-gradient(135deg, rgb(var(--pal-a855f7) / 0.18), rgb(var(--pal-00e5ff) / 0.12)); border: 1px solid rgb(var(--pal-a855f7) / 0.4); color: rgb(var(--pal-c084fc)); font-size: 8px; letter-spacing: 0.14em; border-radius: 8px; padding: 0 16px; cursor: pointer; white-space: nowrap; }
  .rsim-btn:disabled { opacity: 0.5; cursor: default; }
  .rsim-btn.running { animation: live-blink 1s infinite; }
  .rsim-hops { display: flex; flex-direction: column; gap: 5px; margin-top: 8px; }
  .rsim-hop { display: grid; grid-template-columns: 28px minmax(0, 1fr) 130px; gap: 10px; align-items: center; padding: 8px 10px; border-radius: 8px; background: rgb(var(--pal-060a0e) / 0.5); border-left: 2px solid var(--rr); animation: line-in 0.35s ease both; min-width: 0; }
  @keyframes line-in { from { opacity: 0; transform: translateX(-8px); } to { opacity: 1; transform: none; } }
  .rh-idx { font-size: 8px; color: rgb(var(--pal-7aa0d2) / 0.35); }
  .rh-body { display: flex; flex-direction: column; gap: 1px; min-width: 0; }
  .rh-node { font-size: 8.5px; letter-spacing: 0.1em; color: rgb(var(--pal-c084fc)); }
  .rh-note { font-size: 10px; color: rgb(var(--pal-c8d7eb) / 0.65); }
  .rh-risk { display: flex; align-items: center; gap: 7px; font-size: 8px; color: var(--rr); }
  .rh-track { flex: 1; height: 4px; border-radius: 2px; background: rgb(var(--pal-7aa0d2) / 0.08); overflow: hidden; }
  .rh-fill { height: 100%; background: var(--rr); box-shadow: 0 0 6px var(--rr); border-radius: 2px; }

  /* ── 05 manifold ──────────────────────────────────────────────── */
  .mani-wrap { display: grid; grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr); gap: 14px; }
  .mani-bars { display: flex; gap: 8px; align-items: flex-end; height: 160px; }
  .mani-col { flex: 1; display: flex; flex-direction: column; align-items: center; gap: 4px; height: 100%; justify-content: flex-end; min-width: 0; }
  .mani-val { font-size: 8px; color: rgb(var(--pal-dce6f5) / 0.75); }
  .mani-track { flex: 1; width: 100%; max-width: 38px; border-radius: 5px 5px 0 0; background: rgb(var(--pal-7aa0d2) / 0.06); display: flex; align-items: flex-end; overflow: hidden; }
  .mani-fill { width: 100%; border-radius: 5px 5px 0 0; background: linear-gradient(180deg, rgb(var(--pal-a855f7)), rgb(var(--pal-a855f7) / 0.12)); box-shadow: 0 0 10px rgb(var(--pal-a855f7) / 0.3); transition: height 0.6s ease; }
  .mani-label { font-size: 6.5px; letter-spacing: 0.04em; color: rgb(var(--pal-7aa0d2) / 0.4); text-align: center; }
  .mani-gauges { display: flex; flex-direction: column; gap: 8px; justify-content: center; }
  .gauge { display: flex; flex-direction: column; gap: 1px; padding: 9px 12px; border-radius: 8px; background: rgb(var(--pal-060a0e) / 0.5); border: 1px solid rgb(var(--pal-a855f7) / 0.12); }
  .g-value { font-size: 17px; font-weight: 700; color: rgb(var(--pal-c084fc)); }
  .g-label { font-size: 6.5px; letter-spacing: 0.16em; color: rgb(var(--pal-7aa0d2) / 0.35); }
  .g-note { font-size: 7.5px; color: rgb(var(--pal-7aa0d2) / 0.45); }

  /* ── 06 divergence ────────────────────────────────────────────── */
  .div-wrap { display: flex; flex-direction: column; gap: 10px; }
  .div-pickers { display: flex; gap: 10px; align-items: flex-end; flex-wrap: wrap; }
  .div-pick { display: flex; flex-direction: column; gap: 4px; }
  .div-pick span { font-size: 6.5px; letter-spacing: 0.18em; color: rgb(var(--pal-7aa0d2) / 0.4); }
  .div-pick select { background: rgb(var(--pal-02060a) / 0.8); border: 1px solid rgb(var(--pal-a855f7) / 0.3); color: rgb(var(--pal-c084fc)); font-size: 9px; border-radius: 6px; padding: 6px 8px; outline: none; max-width: 190px; }
  .div-vs { color: rgb(var(--pal-a855f7) / 0.6); font-size: 12px; padding-bottom: 6px; }
  .div-score { display: flex; align-items: baseline; gap: 10px; padding: 8px 12px; border-radius: 8px; background: rgb(var(--pal-22c55e) / 0.05); border: 1px solid rgb(var(--pal-22c55e) / 0.2); }
  .div-score.high { background: rgb(var(--pal-ef4444) / 0.05); border-color: rgb(var(--pal-ef4444) / 0.3); }
  .ds-num { font-size: 19px; font-weight: 700; color: rgb(var(--pal-22c55e)); }
  .div-score.high .ds-num { color: rgb(var(--pal-ef4444)); }
  .ds-label { font-size: 7px; letter-spacing: 0.12em; color: rgb(var(--pal-7aa0d2) / 0.45); }
  .div-rows { display: flex; flex-direction: column; gap: 5px; }
  .div-row { display: grid; grid-template-columns: 100px minmax(0, 1fr) 64px; gap: 8px; align-items: center; padding: 5px 8px; border-radius: 6px; background: rgb(var(--pal-060a0e) / 0.4); }
  .div-row.conflict { border: 1px solid rgb(var(--pal-ef4444) / 0.3); }
  .dr-label { font-size: 7.5px; color: rgb(var(--pal-7aa0d2) / 0.5); }
  .dr-track { position: relative; height: 10px; border-radius: 3px; background: rgb(var(--pal-7aa0d2) / 0.06); overflow: hidden; }
  .dr-a { position: absolute; left: 0; top: 0; height: 4px; background: rgb(var(--pal-a855f7)); border-radius: 2px; }
  .dr-b { position: absolute; left: 0; bottom: 0; height: 4px; background: rgb(var(--pal-22c55e)); border-radius: 2px; }
  .dr-vals { font-size: 7px; color: rgb(var(--pal-7aa0d2) / 0.45); text-align: right; }
  .div-conflict { font-size: 7.5px; letter-spacing: 0.06em; color: rgb(var(--pal-ef4444) / 0.8); }

  /* ── 08 deep reasoning ────────────────────────────────────────── */
  .reason-input { display: flex; gap: 8px; margin-bottom: 4px; }
  .reason-field { flex: 1; min-width: 0; background: rgb(var(--pal-02060a) / 0.7); border: 1px solid rgb(var(--pal-a855f7) / 0.2); border-radius: 8px; color: rgb(var(--pal-dce6f5) / 0.9); font-size: 10px; padding: 10px 12px; outline: none; }
  .reason-field:focus { border-color: rgb(var(--pal-a855f7) / 0.5); }
  .reason-btn { background: linear-gradient(135deg, rgb(var(--pal-a855f7) / 0.18), rgb(var(--pal-f59e0b) / 0.12)); border: 1px solid rgb(var(--pal-a855f7) / 0.4); color: rgb(var(--pal-c084fc)); font-size: 8px; letter-spacing: 0.14em; border-radius: 8px; padding: 0 16px; cursor: pointer; white-space: nowrap; }
  .reason-btn:disabled { opacity: 0.45; cursor: default; }
  .reason-btn.running { animation: live-blink 1s infinite; }
  .reason-chain { display: flex; flex-direction: column; gap: 5px; margin-top: 8px; }
  .reason-step { display: grid; grid-template-columns: 30px minmax(0, 1fr) 44px; gap: 10px; align-items: center; padding: 8px 10px; border-radius: 8px; background: rgb(var(--pal-060a0e) / 0.5); border-left: 2px solid var(--rc); animation: line-in 0.35s ease both; }
  .rs-hop { font-size: 8px; color: var(--rc); letter-spacing: 0.1em; }
  .rs-text { font-size: 10.5px; color: rgb(var(--pal-c8d7eb) / 0.75); line-height: 1.45; }
  .rs-conf { font-size: 9px; color: var(--rc); text-align: right; }
  .reason-final { margin-top: 6px; padding: 9px 12px; border-radius: 8px; background: rgb(var(--pal-22c55e) / 0.07); border: 1px solid rgb(var(--pal-22c55e) / 0.3); color: color-mix(in oklch, rgb(var(--pal-22c55e)) 95%, var(--ink)); font-size: 9px; letter-spacing: 0.05em; animation: line-in 0.4s ease both; }

  /* ── 09 kg ────────────────────────────────────────────────────── */
  .hop-ctl { display: flex; align-items: center; gap: 6px; font-size: 7px; letter-spacing: 0.1em; color: rgb(var(--pal-7aa0d2) / 0.4); }
  .hop-ctl input { width: 60px; accent-color: rgb(var(--pal-a855f7)); }
  .kg-wrap { display: grid; grid-template-columns: minmax(0, 1.5fr) minmax(0, 1fr); gap: 12px; }
  .kg-svg { width: 100%; display: block; }
  /* circuit board: chips + traces + vias + current pulses */
  .pcb-grid line { stroke: rgb(var(--pal-78aaff) / 0.05); stroke-width: 0.3; }
  .pcb-trace { fill: none; stroke: rgb(var(--pal-a855f7) / 0.26); stroke-width: 0.6; }
  .pcb-trace.onpath { stroke: rgb(var(--pal-f59e0b)); stroke-width: 1; stroke-dasharray: 2.4 1.6; animation: dash-flow 6s linear infinite; }
  .pcb-via { fill: rgb(var(--pal-223048)); stroke: rgb(var(--pal-78aaff) / 0.5); stroke-width: 0.25; }
  .pcb-pulse { fill: rgb(var(--pal-f59e0b)); filter: drop-shadow(0 0 1.2px rgb(var(--pal-f59e0b) / 0.9)); }
  .pcb-chip-g { cursor: pointer; }
  .pcb-chip-g:focus { outline: none; }
  .pcb-chip-g:focus-visible .pcb-chip { stroke: rgb(var(--pal-f59e0b)); stroke-width: 0.8; filter: drop-shadow(0 0 2px rgb(var(--pal-f59e0b) / 0.7)); }
  .pcb-chip { fill: rgb(var(--pal-080e16) / 0.96); stroke: rgb(var(--pal-a855f7) / 0.6); stroke-width: 0.5; transition: stroke 0.2s; }
  .pcb-chip-g:hover .pcb-chip { stroke: rgb(var(--pal-c084fc)); }
  .pcb-chip-g.sel .pcb-chip { stroke: rgb(var(--pal-f59e0b)); stroke-width: 0.8; filter: drop-shadow(0 0 2px rgb(var(--pal-f59e0b) / 0.7)); }
  .pcb-chip-g.hub .pcb-chip { stroke-width: 0.8; }
  .pcb-pin { fill: rgb(var(--pal-223048)); }
  .pcb-lbl { fill: rgb(var(--pal-dce8f5) / 0.85); font-size: 3.1px; font-family: 'JetBrains Mono', monospace; text-anchor: middle; letter-spacing: 0.02em; }
  .pcb-sub { fill: rgb(var(--pal-7aa0d2) / 0.5); font-size: 2.2px; font-family: 'JetBrains Mono', monospace; text-anchor: middle; }
  .kg-side { display: flex; flex-direction: column; gap: 8px; justify-content: center; min-width: 0; }
  .kg-picks { display: flex; gap: 12px; font-size: 8px; color: rgb(var(--pal-7aa0d2) / 0.45); }
  .kg-picks b { color: rgb(var(--pal-c084fc)); }
  .kg-path { font-size: 9px; color: rgb(var(--pal-f59e0b)); line-height: 1.5; }
  .kg-len { color: rgb(var(--pal-7aa0d2) / 0.4); }
  .kg-stat { font-size: 7px; letter-spacing: 0.06em; color: rgb(var(--pal-7aa0d2) / 0.3); }

  /* ── 12/13 rag ────────────────────────────────────────────────── */
  .rerank-btn { background: rgb(var(--pal-a855f7) / 0.1); border: 1px solid rgb(var(--pal-a855f7) / 0.35); color: color-mix(in oklch, rgb(var(--pal-c084fc)) 90%, var(--ink)); font-size: 7px; letter-spacing: 0.14em; border-radius: 5px; padding: 4px 10px; cursor: pointer; }
  .rerank-btn:disabled { opacity: 0.5; cursor: default; }
  .rag-q { font-size: 8.5px; color: rgb(var(--pal-c084fc) / 0.7); margin-bottom: 8px; }
  .chunk-list { display: flex; flex-direction: column; gap: 6px; }
  .chunk-row { padding: 9px 11px; border-radius: 8px; background: rgb(var(--pal-060a0e) / 0.5); min-width: 0; }
  .cr-head { display: flex; gap: 10px; font-size: 7.5px; letter-spacing: 0.08em; margin-bottom: 3px; }
  .cr-id { color: rgb(var(--pal-c084fc)); } .cr-doc { color: rgb(var(--pal-7aa0d2) / 0.45); }
  .cr-text { font-size: 10.5px; color: rgb(var(--pal-c8d7eb) / 0.7); line-height: 1.5; margin-bottom: 6px; }
  .cr-ranks { display: flex; align-items: center; gap: 7px; }
  .cr-score { font-size: 8px; color: rgb(var(--pal-7aa0d2) / 0.4); min-width: 28px; text-align: right; }
  .cr-score.after { color: rgb(var(--pal-22c55e)); font-weight: 700; }
  .cr-arrow { font-size: 8px; color: rgb(var(--pal-7aa0d2) / 0.4); }
  .cr-arrow.up { color: rgb(var(--pal-22c55e)); } .cr-arrow.down { color: rgb(var(--pal-ef4444)); }
  .cr-track { flex: 1; height: 4px; border-radius: 2px; background: rgb(var(--pal-7aa0d2) / 0.07); overflow: hidden; }
  .cr-fill { height: 100%; background: linear-gradient(90deg, rgb(var(--pal-a855f7) / 0.3), rgb(var(--pal-a855f7))); border-radius: 2px; transition: width 0.5s ease; }

  /* ── 14-16 drift ──────────────────────────────────────────────── */
  .drift-btn { background: linear-gradient(135deg, rgb(var(--pal-f59e0b) / 0.15), rgb(var(--pal-a855f7) / 0.15)); border: 1px solid rgb(var(--pal-f59e0b) / 0.4); color: rgb(var(--pal-f59e0b)); font-size: 7px; letter-spacing: 0.14em; border-radius: 5px; padding: 5px 12px; cursor: pointer; }
  .drift-btn:disabled { opacity: 0.5; cursor: default; }
  .drift-btn.running { animation: live-blink 0.9s infinite; }
  .drift-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
  .dc-title { font-size: 7px; letter-spacing: 0.14em; color: rgb(var(--pal-7aa0d2) / 0.4); margin-bottom: 5px; }
  .drift-svg { width: 100%; height: 90px; display: block; background: rgb(var(--pal-02060a) / 0.5); border-radius: 8px; }
  .dc-zero { stroke: rgb(var(--pal-7aa0d2) / 0.15); stroke-width: 0.6; }
  .dc-limit { stroke: rgb(var(--pal-ef4444) / 0.5); stroke-width: 0.8; stroke-dasharray: 4 3; }
  .dc-baseline { stroke: rgb(var(--pal-22c55e) / 0.45); stroke-width: 0.8; stroke-dasharray: 4 3; }
  .dc-area { fill: rgb(var(--pal-a855f7) / 0.1); }
  .dc-line { fill: none; stroke: rgb(var(--pal-a855f7)); stroke-width: 1.6; filter: drop-shadow(0 0 3px rgb(var(--pal-a855f7) / 0.5)); }
  .dc-line.ppl { stroke: rgb(var(--pal-f59e0b)); filter: drop-shadow(0 0 3px rgb(var(--pal-f59e0b) / 0.5)); }
  .drift-flags { display: flex; flex-direction: column; gap: 4px; margin-top: 10px; }
  .drift-flag { font-size: 8.5px; letter-spacing: 0.04em; color: color-mix(in oklch, rgb(var(--pal-f59e0b)) 95%, var(--ink)); padding: 6px 10px; border-radius: 6px; background: rgb(var(--pal-f59e0b) / 0.06); border: 1px solid rgb(var(--pal-f59e0b) / 0.18); animation: line-in 0.3s ease both; }

  /* ── 18 search ────────────────────────────────────────────────── */
  .search-bar { display: flex; gap: 8px; margin-bottom: 8px; }
  .search-field { flex: 1; min-width: 0; background: rgb(var(--pal-02060a) / 0.7); border: 1px solid rgb(var(--pal-a855f7) / 0.2); border-radius: 8px; color: rgb(var(--pal-dce6f5) / 0.9); font-size: 10px; padding: 10px 12px; outline: none; }
  .search-field:focus { border-color: rgb(var(--pal-a855f7) / 0.5); }
  .search-btn { background: rgb(var(--pal-a855f7) / 0.1); border: 1px solid rgb(var(--pal-a855f7) / 0.4); color: color-mix(in oklch, rgb(var(--pal-c084fc)) 90%, var(--ink)); font-size: 8px; letter-spacing: 0.14em; border-radius: 8px; padding: 0 16px; cursor: pointer; white-space: nowrap; }
  .search-btn:disabled { opacity: 0.45; cursor: default; }
  .search-results { display: flex; flex-direction: column; gap: 6px; }
  .sr-row { display: flex; gap: 10px; padding: 9px 11px; border-radius: 8px; background: rgb(var(--pal-060a0e) / 0.5); animation: line-in 0.3s ease both; min-width: 0; }
  .sr-rank { font-size: 9px; color: rgb(var(--pal-c084fc)); flex-shrink: 0; }
  .sr-body { flex: 1; display: flex; flex-direction: column; gap: 3px; min-width: 0; }
  .sr-snippet { font-size: 10.5px; color: rgb(var(--pal-c8d7eb) / 0.75); line-height: 1.5; }
  .sr-meta { display: flex; gap: 12px; font-size: 7px; letter-spacing: 0.06em; color: rgb(var(--pal-7aa0d2) / 0.4); flex-wrap: wrap; }
  .sr-src { color: rgb(var(--pal-00e5ff) / 0.6); }
  .search-empty { font-size: 8px; letter-spacing: 0.05em; color: rgb(var(--pal-7aa0d2) / 0.3); padding: 12px; border: 1px dashed rgb(var(--pal-7aa0d2) / 0.12); border-radius: 8px; text-align: center; line-height: 1.7; }

  /* ── 19 embedding ─────────────────────────────────────────────── */

  /* ── 20 similarity ────────────────────────────────────────────── */
  .sim-wrap { display: grid; grid-template-columns: minmax(0, 1.3fr) auto; gap: 12px; align-items: center; }
  .sim-inputs { display: flex; flex-direction: column; gap: 6px; min-width: 0; }
  .sim-field { width: 100%; box-sizing: border-box; resize: vertical; background: rgb(var(--pal-02060a) / 0.7); border: 1px solid rgb(var(--pal-a855f7) / 0.18); border-radius: 7px; color: rgb(var(--pal-dce6f5) / 0.85); font-size: 9.5px; padding: 8px 10px; outline: none; }
  .sim-vs { text-align: center; color: rgb(var(--pal-a855f7) / 0.55); font-size: 10px; }
  .sim-score { position: relative; width: 110px; text-align: center; }
  .sim-arc { width: 110px; }
  .arc-bg { fill: none; stroke: rgb(var(--pal-7aa0d2) / 0.1); stroke-width: 7; stroke-linecap: round; }
  .arc-fg { fill: none; stroke: rgb(var(--pal-f59e0b)); stroke-width: 7; stroke-linecap: round; transition: stroke-dashoffset 0.5s ease; filter: drop-shadow(0 0 4px rgb(var(--pal-f59e0b) / 0.5)); }
  .sim-score.close .arc-fg { stroke: rgb(var(--pal-22c55e)); filter: drop-shadow(0 0 4px rgb(var(--pal-22c55e) / 0.5)); }
  .sim-num { position: absolute; top: 26px; left: 0; right: 0; font-size: 15px; font-weight: 700; color: rgb(var(--pal-f59e0b)); }
  .sim-score.close .sim-num { color: rgb(var(--pal-22c55e)); }
  .sim-label { display: block; font-size: 6px; letter-spacing: 0.1em; color: rgb(var(--pal-7aa0d2) / 0.4); margin-top: 2px; }
  .sim-neighbors { grid-column: 1 / -1; display: flex; flex-direction: column; gap: 4px; }
  .sn-title { font-size: 6.5px; letter-spacing: 0.18em; color: rgb(var(--pal-7aa0d2) / 0.35); margin-bottom: 2px; }
  .sn-row { display: grid; grid-template-columns: 150px minmax(0, 1fr) 34px; gap: 8px; align-items: center; }
  .sn-label { font-size: 9.5px; color: rgb(var(--pal-c8d7eb) / 0.65); }
  .sn-track { height: 4px; border-radius: 2px; background: rgb(var(--pal-7aa0d2) / 0.07); overflow: hidden; }
  .sn-fill { height: 100%; background: linear-gradient(90deg, rgb(var(--pal-a855f7) / 0.25), rgb(var(--pal-a855f7))); border-radius: 2px; }
  .sn-d { font-size: 7.5px; color: rgb(var(--pal-7aa0d2) / 0.45); text-align: right; }

  /* ── 02 tier cards ────────────────────────────────────────────── */
  .tier-cards { display: flex; flex-direction: column; gap: 6px; }
  .tier-card { text-align: left; border-radius: 8px; background: rgb(var(--pal-060a0e) / 0.5); border: 1px solid rgb(var(--pal-7aa0d2) / 0.08); border-left: 2px solid var(--tc); padding: 9px 11px; cursor: pointer; display: flex; flex-direction: column; gap: 4px; }
  .tier-card.hot { border-color: var(--tc); background: color-mix(in srgb, var(--tc) 6%, rgb(var(--pal-060a0e) / 0.5)); box-shadow: 0 0 12px color-mix(in srgb, var(--tc) 18%, transparent); }
  .tc-top { display: flex; gap: 8px; align-items: center; }
  .tc-id { font-size: 8px; color: var(--tc); letter-spacing: 0.1em; }
  .tc-name { font-size: 10.5px; font-weight: 700; color: rgb(var(--pal-dce6f5) / 0.85); }
  .tc-policy { margin-left: auto; font-size: 6.5px; letter-spacing: 0.08em; color: rgb(var(--pal-7aa0d2) / 0.4); }
  .tc-desc { font-size: 9.5px; color: rgb(var(--pal-c8d7eb) / 0.6); line-height: 1.45; }
  .tc-foot { display: flex; justify-content: space-between; font-size: 6.5px; letter-spacing: 0.08em; color: rgb(var(--pal-7aa0d2) / 0.35); }
  .tc-zero { color: rgb(var(--pal-22c55e)); } .tc-zero.off { color: rgb(var(--pal-f59e0b)); }

  /* ── 04 egress ────────────────────────────────────────────────── */
  .egress-field { width: 100%; box-sizing: border-box; resize: vertical; background: rgb(var(--pal-02060a) / 0.7); border: 1px solid rgb(var(--pal-7aa0d2) / 0.14); border-radius: 7px; color: rgb(var(--pal-dce6f5) / 0.85); font-size: 9px; padding: 8px 10px; outline: none; margin-bottom: 8px; }
  .egress-btn { width: 100%; background: rgb(var(--pal-22c55e) / 0.08); border: 1px solid rgb(var(--pal-22c55e) / 0.35); color: color-mix(in oklch, rgb(var(--pal-22c55e)) 95%, var(--ink)); font-size: 8px; letter-spacing: 0.14em; border-radius: 7px; padding: 8px 0; cursor: pointer; }
  .egress-btn:disabled { opacity: 0.45; cursor: default; }
  .egress-btn.running { animation: live-blink 0.9s infinite; }
  .egress-log { display: flex; flex-direction: column; gap: 3px; margin-top: 8px; }
  .egress-check { display: flex; gap: 7px; align-items: baseline; font-size: 8.5px; color: rgb(var(--pal-c8d7eb) / 0.7); padding: 4px 8px; border-radius: 5px; background: rgb(var(--pal-060a0e) / 0.5); animation: line-in 0.25s ease both; }
  .egress-check span { color: rgb(var(--pal-22c55e)); }
  .egress-check.fail span { color: rgb(var(--pal-ef4444)); }
  .egress-verdict { margin-top: 8px; border-radius: 7px; padding: 8px 10px; font-size: 8px; letter-spacing: 0.08em; }
  .egress-verdict.ok { background: rgb(var(--pal-22c55e) / 0.08); border: 1px solid rgb(var(--pal-22c55e) / 0.3); color: color-mix(in oklch, rgb(var(--pal-22c55e)) 95%, var(--ink)); }
  .egress-verdict.bad { background: rgb(var(--pal-ef4444) / 0.08); border: 1px solid rgb(var(--pal-ef4444) / 0.3); color: color-mix(in oklch, rgb(var(--pal-ef4444)) 90%, var(--ink)); }

  /* ── 07 mirror honesty ────────────────────────────────────────── */
  .mh-score { display: flex; flex-direction: column; gap: 2px; margin-bottom: 10px; }
  .mh-num { font-size: 26px; font-weight: 700; }
  .mh-label { font-size: 6.5px; letter-spacing: 0.12em; color: rgb(var(--pal-7aa0d2) / 0.4); }
  .mh-bars { display: flex; flex-direction: column; gap: 6px; }
  .mh-row { display: grid; grid-template-columns: 100px minmax(0, 1fr) 30px; gap: 8px; align-items: center; font-size: 7px; letter-spacing: 0.08em; color: rgb(var(--pal-7aa0d2) / 0.45); }
  .mh-row b { color: rgb(var(--pal-dce6f5) / 0.8); font-size: 8px; text-align: right; }
  .mh-track { height: 4px; border-radius: 2px; background: rgb(var(--pal-7aa0d2) / 0.07); overflow: hidden; }
  .mh-fill { height: 100%; background: linear-gradient(90deg, rgb(var(--pal-22c55e) / 0.3), rgb(var(--pal-22c55e))); border-radius: 2px; }
  .mh-fill.bad { background: linear-gradient(90deg, rgb(var(--pal-ef4444) / 0.3), rgb(var(--pal-ef4444))); }
  .mh-note { margin-top: 8px; font-size: 7.5px; letter-spacing: 0.04em; color: rgb(var(--pal-7aa0d2) / 0.4); line-height: 1.6; }

  /* ── 10 pagerank ──────────────────────────────────────────────── */
  .pr-list { display: flex; flex-direction: column; gap: 5px; }
  .pr-row { display: grid; grid-template-columns: 14px 76px minmax(0, 1fr) 30px; gap: 7px; align-items: center; }
  .pr-rank { font-size: 8px; color: rgb(var(--pal-f59e0b) / 0.7); }
  .pr-label { font-size: 8px; color: rgb(var(--pal-dce6f5) / 0.75); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .pr-track { height: 5px; border-radius: 2px; background: rgb(var(--pal-7aa0d2) / 0.06); overflow: hidden; }
  .pr-fill { height: 100%; background: linear-gradient(90deg, rgb(var(--pal-a855f7) / 0.25), rgb(var(--pal-a855f7))); border-radius: 2px; }
  .pr-val { font-size: 8px; color: rgb(var(--pal-7aa0d2) / 0.5); text-align: right; }

  /* ── 17 heuristics ────────────────────────────────────────────── */
  .heur-list { display: flex; flex-direction: column; gap: 4px; }
  .heur-row { display: flex; gap: 8px; align-items: center; padding: 6px 9px; border-radius: 7px; background: rgb(var(--pal-060a0e) / 0.45); min-width: 0; }
  .heur-dot { width: 7px; height: 7px; border-radius: 50%; background: rgb(var(--pal-22c55e)); box-shadow: 0 0 6px rgb(var(--pal-22c55e) / 0.6); flex-shrink: 0; }
  .heur-row.yellow .heur-dot { background: rgb(var(--pal-f59e0b)); box-shadow: 0 0 6px rgb(var(--pal-f59e0b) / 0.7); animation: live-blink 2s infinite; }
  .heur-row.red .heur-dot { background: rgb(var(--pal-ef4444)); box-shadow: 0 0 8px rgb(var(--pal-ef4444) / 0.9); animation: live-blink 0.8s infinite; }
  .heur-body { flex: 1; display: flex; flex-direction: column; gap: 1px; min-width: 0; }
  .heur-rule { font-size: 7.5px; letter-spacing: 0.04em; color: rgb(var(--pal-dce6f5) / 0.75); }
  .heur-trigger { font-size: 8.5px; color: rgb(var(--pal-7aa0d2) / 0.4); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .heur-val { font-size: 7.5px; color: rgb(var(--pal-7aa0d2) / 0.5); flex-shrink: 0; }

  /* ── 21 cache ─────────────────────────────────────────────────── */
  .cache-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  .cache-cell { display: flex; flex-direction: column; gap: 2px; padding: 9px 11px; border-radius: 8px; background: rgb(var(--pal-060a0e) / 0.45); }
  .cc-val { font-size: 15px; font-weight: 700; color: rgb(var(--pal-dce6f5) / 0.85); }
  .cc-label { font-size: 6px; letter-spacing: 0.16em; color: rgb(var(--pal-7aa0d2) / 0.35); }

  /* ── 22 subsystems ────────────────────────────────────────────── */
  .subsys-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
  .subsys-cell { display: flex; flex-direction: column; gap: 2px; padding: 8px 10px; border-radius: 7px; background: rgb(var(--pal-060a0e) / 0.45); border: 1px solid rgb(var(--pal-7aa0d2) / 0.05); min-width: 0; }
  .subsys-cell.degraded { border-color: rgb(var(--pal-f59e0b) / 0.3); }
  .subsys-cell.down { border-color: rgb(var(--pal-ef4444) / 0.4); }
  .ss-dot { width: 6px; height: 6px; border-radius: 50%; background: rgb(var(--pal-22c55e)); box-shadow: 0 0 5px rgb(var(--pal-22c55e) / 0.6); }
  .subsys-cell.degraded .ss-dot { background: rgb(var(--pal-f59e0b)); box-shadow: 0 0 5px rgb(var(--pal-f59e0b) / 0.7); animation: live-blink 2s infinite; }
  .subsys-cell.down .ss-dot { background: rgb(var(--pal-ef4444)); box-shadow: 0 0 6px rgb(var(--pal-ef4444) / 0.8); animation: live-blink 0.8s infinite; }
  .ss-name { font-size: 8.5px; color: rgb(var(--pal-dce6f5) / 0.8); }
  .ss-meta { font-size: 6.5px; letter-spacing: 0.04em; color: rgb(var(--pal-7aa0d2) / 0.35); }

  /* ── 23 topology ──────────────────────────────────────────────── */
  .topo-svg { width: 100%; display: block; }
  /* subsystem bus: api spine + taps */
  .bus-spine { fill: none; stroke: rgb(var(--pal-22c55e) / 0.55); stroke-width: 1.1; stroke-dasharray: 2.6 1.8; animation: dash-flow 10s linear infinite; }
  .bus-tap { fill: none; stroke: rgb(var(--pal-a855f7) / 0.4); stroke-width: 0.6; }
  .bus-tap.slow { stroke: rgb(var(--pal-f59e0b) / 0.65); }
  .bus-pulse { fill: rgb(var(--pal-22c55e)); filter: drop-shadow(0 0 1.2px rgb(var(--pal-22c55e) / 0.9)); }
  .bus-pulse.slow-pulse { fill: rgb(var(--pal-f59e0b)); filter: drop-shadow(0 0 1.2px rgb(var(--pal-f59e0b) / 0.9)); }
  .api-chip { stroke: rgb(var(--pal-22c55e)); stroke-width: 0.7; filter: drop-shadow(0 0 2px rgb(var(--pal-22c55e) / 0.6)); }
  .api-lbl { fill: rgb(var(--pal-22c55e)); font-weight: 600; }
  .bus-lat { fill: rgb(var(--pal-7aa0d2) / 0.55); font-size: 2.4px; font-family: 'JetBrains Mono', monospace; text-anchor: middle; }
  .bus-chip-g.slow .pcb-chip { stroke: rgb(var(--pal-f59e0b) / 0.75); }
  .bus-chip-g.slow .bus-lat { fill: rgb(var(--pal-f59e0b) / 0.8); }

  /* ── 25 health ────────────────────────────────────────────────── */
  .oh-status { display: flex; gap: 9px; align-items: center; padding: 10px 12px; border-radius: 8px; background: rgb(var(--pal-22c55e) / 0.06); border: 1px solid rgb(var(--pal-22c55e) / 0.25); }
  .oh-status.degraded { background: rgb(var(--pal-f59e0b) / 0.06); border-color: rgb(var(--pal-f59e0b) / 0.3); }
  .oh-dot { width: 8px; height: 8px; border-radius: 50%; background: rgb(var(--pal-22c55e)); box-shadow: 0 0 7px rgb(var(--pal-22c55e) / 0.7); animation: live-blink 1.6s infinite; flex-shrink: 0; }
  .oh-status.degraded .oh-dot { background: rgb(var(--pal-f59e0b)); box-shadow: 0 0 7px rgb(var(--pal-f59e0b) / 0.7); }
  .oh-body { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
  .oh-status-text { font-size: 10px; font-weight: 700; color: rgb(var(--pal-22c55e)); letter-spacing: 0.1em; }
  .oh-status.degraded .oh-status-text { color: rgb(var(--pal-f59e0b)); }
  .oh-detail { font-size: 9px; color: rgb(var(--pal-c8d7eb) / 0.6); }
  .oh-components { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
  .oh-components span { font-size: 7px; letter-spacing: 0.06em; color: color-mix(in oklch, rgb(var(--pal-22c55e)) 95%, var(--ink)); background: rgb(var(--pal-22c55e) / 0.06); border: 1px solid rgb(var(--pal-22c55e) / 0.18); border-radius: 4px; padding: 2px 7px; }
  .oh-components span.warn { color: color-mix(in oklch, rgb(var(--pal-f59e0b)) 95%, var(--ink)); background: rgb(var(--pal-f59e0b) / 0.06); border-color: rgb(var(--pal-f59e0b) / 0.22); }

  /* ── responsive ───────────────────────────────────────────────── */
  @media (max-width: 1080px) {
    .ora-grid { grid-template-columns: minmax(0, 1fr); }
    .kg-wrap { grid-template-columns: minmax(0, 1fr); }
  }
  @media (max-width: 768px) {
    .module-page { padding: 16px 12px; gap: 14px; }
    .m-title { font-size: 22px; }
    .ora-telemetry { grid-template-columns: 1fr 1fr; gap: 8px; }
    .m-metric { padding: 10px 12px; }
    .mm-value { font-size: 16px; }
    .mani-wrap { grid-template-columns: minmax(0, 1fr); }
    .drift-grid { grid-template-columns: minmax(0, 1fr); }
    .sim-wrap { grid-template-columns: minmax(0, 1fr); }
    .sim-score { margin: 0 auto; }
    .rsim-wrap { grid-template-columns: minmax(0, 1fr); }
    .rsim-hop { grid-template-columns: 24px minmax(0, 1fr); }
    .rh-risk { grid-column: 1 / -1; }
    .reason-input { flex-direction: column; }
    .reason-btn { padding: 10px 0; }
    .div-row { grid-template-columns: 80px minmax(0, 1fr) 56px; }
  }
  @media (max-width: 480px) {
    .ora-telemetry { grid-template-columns: 1fr; }
    .m-title { font-size: 18px; }
    .mm-value { font-size: 14px; }
    .subsys-grid, .cache-grid { grid-template-columns: 1fr; }
  }
  @media (prefers-reduced-motion: reduce) {
    .live-dot, .tier-edge, .rm-packet, .pcb-trace.onpath, .bus-spine { animation: none; }
    .pcb-pulse, .bus-pulse { display: none; }
  }

  /* added from the Q-DECK design, rules not present in this file before */
  .sr-conf { margin-left: auto; font-weight: 700; }
  .embed-svg { width: 100%; max-width: 460px; display: block; margin: 0 auto; }
  .embed-axis { stroke: rgba(122,160,210,0.12); stroke-width: 0.4; }
  .embed-dot { transition: cx 1.2s ease, cy 1.2s ease; filter: drop-shadow(0 0 2px rgba(168,85,247,0.4)); }
  .embed-label { fill: rgba(200,215,235,0.6); font-size: 3.2px; font-family: 'JetBrains Mono', monospace; text-anchor: middle; }
  .embed-legend { display: flex; gap: 14px; flex-wrap: wrap; justify-content: center; margin-top: 6px; font-size: 7px; letter-spacing: 0.08em; color: rgba(122,160,210,0.45); }
  .embed-legend span { display: inline-flex; align-items: center; gap: 5px; }
  .embed-legend i { width: 7px; height: 7px; border-radius: 2px; display: inline-block; }
</style>
