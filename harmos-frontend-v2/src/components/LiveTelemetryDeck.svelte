<script lang="ts">
  import { onMount } from "svelte";
  import { contractV1, type PipelineMetricsResponse, type SystemHealthResponse } from "../lib/api";
  import ProvChip from "./ProvChip.svelte";

  let {
    initialHealth = null,
    initialPipeline = null,
  }: {
    initialHealth?: SystemHealthResponse | null;
    initialPipeline?: PipelineMetricsResponse | null;
  } = $props();

  interface RttSample {
    ts: number;
    ms: number;
    ok: boolean;
  }

  let liveHealth = $state<SystemHealthResponse | null>(null);
  let livePipeline = $state<PipelineMetricsResponse | null>(null);
  let samples = $state<RttSample[]>([]);
  let prov = $state<"live" | "error" | "mock">("mock");
  let pollError = $state("");
  let lastSyncUtc = $state("");
  let tickingUptime = $state<number | null>(null);

  const effectiveHealth = $derived(liveHealth ?? initialHealth);
  const effectivePipeline = $derived(livePipeline ?? initialPipeline);

  const PLANE_COORDS = [
    { key: "kun", label: "KUN", x: 140, y: 34 },
    { key: "ask", label: "ASK", x: 236, y: 88 },
    { key: "vigil", label: "VIGIL", x: 204, y: 186 },
    { key: "authority", label: "AUTH", x: 76, y: 186 },
    { key: "notary", label: "NOTARY", x: 44, y: 88 },
  ] as const;

  const planeNodes = $derived.by(() => {
    const planes = (effectiveHealth?.planes ?? {}) as Record<string, { status?: string; detail?: string }>;
    return PLANE_COORDS.map((node) => {
      const entry = planes[node.key];
      const status = entry?.status ? String(entry.status).toUpperCase() : "PENDING";
      return {
        ...node,
        status,
        up: status === "UP",
        detail: entry?.detail ?? "awaiting probe",
      };
    });
  });

  const upPlaneCount = $derived(planeNodes.filter((n) => n.up).length);

  const rttStats = $derived.by(() => {
    if (samples.length === 0) return { latest: null, avg: null, min: null, max: null };
    const vals = samples.map((s) => s.ms);
    const sum = vals.reduce((a, b) => a + b, 0);
    return {
      latest: vals[vals.length - 1],
      avg: sum / vals.length,
      min: Math.min(...vals),
      max: Math.max(...vals),
    };
  });

  const chartGeom = $derived.by(() => {
    const W = 440;
    const H = 132;
    const padX = 14;
    const padY = 14;
    if (samples.length === 0) {
      return { line: "", area: "", lastX: padX, lastY: H - padY, ceilingMs: 50, points: [] as Array<{ x: number; y: number; ms: number; ok: boolean }> };
    }
    const maxObserved = Math.max(...samples.map((s) => s.ms), 5);
    const ceilingMs = Math.max(10, Math.ceil((maxObserved * 1.25) / 5) * 5);
    const span = Math.max(1, samples.length - 1);
    const pts = samples.map((s, i) => {
      const x = samples.length === 1 ? W - padX : padX + (i / span) * (W - padX * 2);
      const ratio = Math.min(1, s.ms / ceilingMs);
      const y = H - padY - ratio * (H - padY * 2);
      return { x: Number(x.toFixed(1)), y: Number(y.toFixed(1)), ms: s.ms, ok: s.ok };
    });
    const line = pts.map((p) => `${p.x},${p.y}`).join(" ");
    const first = pts[0];
    const last = pts[pts.length - 1];
    const area = `${first.x},${H - padY} ${line} ${last.x},${H - padY}`;
    return { line, area, lastX: last.x, lastY: last.y, ceilingMs, points: pts };
  });

  function formatUptime(sec: number | null): string {
    if (sec === null || !Number.isFinite(sec)) return "--:--:--";
    const s = Math.max(0, Math.floor(sec));
    const h = Math.floor(s / 3600);
    const m = Math.floor((s % 3600) / 60);
    const r = s % 60;
    return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}`;
  }

  onMount(() => {
    let alive = true;

    async function probe(): Promise<void> {
      const t0 = performance.now();
      try {
        const [hRes, pRes] = await Promise.all([
          contractV1.systemHealth(),
          contractV1.pipelineMetrics().catch(() => null),
        ]);
        const elapsed = Math.max(0.1, Number((performance.now() - t0).toFixed(2)));
        if (!alive) return;
        const ok = Boolean(hRes && hRes.ok !== false);
        if (ok) {
          liveHealth = hRes;
          prov = "live";
          pollError = "";
          if (typeof hRes.uptime_s === "number") {
            tickingUptime = hRes.uptime_s;
          }
          lastSyncUtc = hRes.timestamp_utc || new Date().toISOString().slice(11, 19) + "Z";
        } else {
          prov = "error";
          pollError = "health probe non-ok";
        }
        if (pRes && pRes.ok !== false) {
          livePipeline = pRes;
        }
        samples = [...samples.slice(-23), { ts: Date.now(), ms: elapsed, ok }];
      } catch (e) {
        const elapsed = Math.max(0.1, Number((performance.now() - t0).toFixed(2)));
        if (!alive) return;
        prov = "error";
        pollError = e instanceof Error ? e.message : "gateway probe failed";
        samples = [...samples.slice(-23), { ts: Date.now(), ms: elapsed, ok: false }];
      }
    }

    void probe();
    const pollId = setInterval(() => {
      void probe();
    }, 4000);
    const tickId = setInterval(() => {
      if (tickingUptime !== null && prov === "live") {
        tickingUptime += 1;
      }
    }, 1000);

    return () => {
      alive = false;
      clearInterval(pollId);
      clearInterval(tickId);
    };
  });
</script>

<section class="ltd-grid" aria-label="Real-time gateway telemetry graphics">
  <article class="ltd-card hud-panel holo-card proof glass-2 edge-hl">
    <span class="eh-t" aria-hidden="true"></span>
    <span class="eh-b" aria-hidden="true"></span>

    <header class="ltd-head">
      <div>
        <div class="micro">REAL-TIME GATEWAY PROBE · 4S CADENCE</div>
        <h2 class="hud-title font-display">LIVE RTT OSCILLOSCOPE</h2>
      </div>
      <div class="ltd-badges mono">
        <ProvChip source={prov} title={pollError || "Live GET /v1/system/health RTT"} />
        <span class="badge badge-intel">UPTIME {formatUptime(tickingUptime ?? effectiveHealth?.uptime_s ?? null)}</span>
      </div>
    </header>

    <div class="ltd-kpi-strip mono">
      <div class="ltd-kpi glass">
        <span>LATEST RTT</span>
        <strong class="text-proof">{rttStats.latest !== null ? `${rttStats.latest.toFixed(1)} ms` : "PROBING"}</strong>
      </div>
      <div class="ltd-kpi glass">
        <span>MEAN ({samples.length})</span>
        <strong>{rttStats.avg !== null ? `${rttStats.avg.toFixed(1)} ms` : "--"}</strong>
      </div>
      <div class="ltd-kpi glass">
        <span>MIN / MAX</span>
        <strong>{rttStats.min !== null && rttStats.max !== null ? `${rttStats.min.toFixed(1)} / ${rttStats.max.toFixed(1)} ms` : "--"}</strong>
      </div>
      <div class="ltd-kpi glass">
        <span>COMMIT</span>
        <strong class="text-intel">{effectiveHealth?.commit || "CONNECTING"}</strong>
      </div>
    </div>

    <div class="ltd-scope glass">
      <svg viewBox="0 0 440 132" class="ltd-svg" role="img" aria-label="Real-time measured gateway HTTP round-trip latency graph">
        <defs>
          <linearGradient id="ltd-area-grad" x1="0%" y1="0%" x2="0%" y2="100%">
            <stop offset="0%" stop-color="rgb(var(--pal-00e5ff))" stop-opacity="0.38" />
            <stop offset="100%" stop-color="rgb(var(--pal-00e5ff))" stop-opacity="0.02" />
          </linearGradient>
        </defs>

        <line x1="14" y1="24" x2="426" y2="24" stroke="rgb(var(--pal-223048))" stroke-dasharray="3 4" stroke-width="1" />
        <line x1="14" y1="68" x2="426" y2="68" stroke="rgb(var(--pal-223048))" stroke-dasharray="3 4" stroke-width="1" />
        <line x1="14" y1="118" x2="426" y2="118" stroke="rgb(var(--pal-3a4a62))" stroke-width="1" />

        <text x="18" y="21" fill="rgb(var(--pal-94a3b8))" font-size="8" font-family="monospace">{chartGeom.ceilingMs}ms</text>
        <text x="18" y="65" fill="rgb(var(--pal-94a3b8))" font-size="8" font-family="monospace">{Math.round(chartGeom.ceilingMs / 2)}ms</text>
        <text x="342" y="21" fill="rgb(var(--pal-4aeff7))" font-size="8" font-family="monospace">MEASURED HTTP RTT</text>

        {#if chartGeom.area}
          <polygon points={chartGeom.area} fill="url(#ltd-area-grad)" />
          <polyline
            points={chartGeom.line}
            fill="none"
            stroke="rgb(var(--pal-00e5ff))"
            stroke-width="2"
            stroke-linecap="round"
            stroke-linejoin="round"
          />
          {#each chartGeom.points as pt}
            <circle
              cx={pt.x}
              cy={pt.y}
              r="2.2"
              fill={pt.ok ? "rgb(var(--pal-3df08a))" : "rgb(var(--pal-ef4444))"}
            />
          {/each}
          <circle cx={chartGeom.lastX} cy={chartGeom.lastY} r="7" fill="rgb(var(--pal-00e5ff) / 0.28)" class="ltd-ping" />
          <circle cx={chartGeom.lastX} cy={chartGeom.lastY} r="3.4" fill="rgb(var(--pal-ffffff))" />
        {:else}
          <text x="220" y="72" text-anchor="middle" fill="rgb(var(--pal-94a3b8))" font-size="10" font-family="monospace">
            ACQUIRING LIVE RTT SAMPLES FROM /v1/system/health...
          </text>
        {/if}
      </svg>
    </div>

    <div class="ltd-foot mono">
      <span>PIPELINE WINDOW: {effectivePipeline?.window_s ?? "--"}s · EVALUATED: {effectivePipeline?.instructions_evaluated ?? 0} · SEALED: {effectivePipeline?.instructions_sealed ?? 0}</span>
      <span>SYNC {lastSyncUtc || "PENDING"}</span>
    </div>
  </article>

  <article class="ltd-card hud-panel holo-card glass-2 edge-hl">
    <span class="eh-t" aria-hidden="true"></span>
    <span class="eh-b" aria-hidden="true"></span>

    <header class="ltd-head">
      <div>
        <div class="micro">LIVE GATEWAY CONSTELLATION · 5 PLANES</div>
        <h2 class="hud-title font-display">PLANE ORBITAL RADAR</h2>
      </div>
      <span class="badge mono" class:badge-intel={upPlaneCount === 5} class:badge-amber={upPlaneCount < 5}>
        {upPlaneCount} / 5 PLANES UP
      </span>
    </header>

    <div class="ltd-radar-wrap">
      <svg viewBox="0 0 280 220" class="ltd-radar-svg" role="img" aria-label="Five-plane gateway constellation radar">
        <defs>
          <radialGradient id="ltd-core-glow" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stop-color="rgb(var(--pal-00e5ff))" stop-opacity="0.45" />
            <stop offset="100%" stop-color="rgb(var(--pal-00e5ff))" stop-opacity="0" />
          </radialGradient>
        </defs>

        <circle cx="140" cy="116" r="84" fill="none" stroke="rgb(var(--pal-223048))" stroke-dasharray="3 5" stroke-width="1" />
        <circle cx="140" cy="116" r="54" fill="none" stroke="rgb(var(--pal-223048))" stroke-width="1" />
        <circle cx="140" cy="116" r="24" fill="url(#ltd-core-glow)" stroke="rgb(var(--pal-00e5ff) / 0.55)" stroke-width="1.2" />

        <g class="ltd-sweep-group">
          <path d="M 140 116 L 140 32 A 84 84 0 0 1 212 74 Z" fill="rgb(var(--pal-00e5ff) / 0.14)" />
          <line x1="140" y1="116" x2="140" y2="32" stroke="rgb(var(--pal-4aeff7) / 0.7)" stroke-width="1.4" />
        </g>

        {#each planeNodes as node}
          <line
            x1="140"
            y1="116"
            x2={node.x}
            y2={node.y}
            stroke={node.up ? "rgb(var(--pal-3df08a) / 0.55)" : "rgb(var(--pal-f59e0b) / 0.45)"}
            stroke-width="1.3"
            stroke-dasharray="4 4"
            class="ltd-conduit"
          />
          <g transform={`translate(${node.x}, ${node.y})`}>
            <circle
              r="14"
              fill="rgb(var(--pal-05070c))"
              stroke={node.up ? "rgb(var(--pal-3df08a))" : "rgb(var(--pal-f59e0b))"}
              stroke-width="1.6"
            />
            {#if node.up}
              <circle r="18" fill="none" stroke="rgb(var(--pal-3df08a) / 0.35)" stroke-width="1" class="ltd-ping" />
            {/if}
            <text y="3" text-anchor="middle" fill="rgb(var(--pal-e8ecf1))" font-size="7.5" font-weight="700" font-family="monospace">
              {node.label}
            </text>
          </g>
        {/each}

        <text x="140" y="114" text-anchor="middle" fill="rgb(var(--pal-4aeff7))" font-size="8" font-weight="800" font-family="monospace">HARMOS</text>
        <text x="140" y="124" text-anchor="middle" fill="rgb(var(--pal-94a3b8))" font-size="6.5" font-family="monospace">CORE</text>
      </svg>

      <ul class="ltd-plane-list mono">
        {#each planeNodes as node}
          <li class="glass">
            <span class="ltd-p-dot" class:up={node.up}></span>
            <strong>{node.label}</strong>
            <span class="ltd-p-state" class:text-intel={node.up} class:text-amber={!node.up}>{node.status}</span>
          </li>
        {/each}
      </ul>
    </div>
  </article>
</section>

<style>
  .ltd-grid {
    display: grid;
    grid-template-columns: minmax(0, 1.35fr) minmax(0, 1fr);
    gap: 1rem;
  }
  .ltd-card {
    padding: 1.15rem 1.25rem;
    display: flex;
    flex-direction: column;
    gap: 0.8rem;
  }
  .ltd-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: flex-start;
    gap: 0.6rem;
  }
  .ltd-badges {
    display: flex;
    align-items: center;
    gap: 0.45rem;
    flex-wrap: wrap;
  }
  .ltd-kpi-strip {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 0.5rem;
  }
  .ltd-kpi {
    padding: 0.5rem 0.65rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-223048));
    display: flex;
    flex-direction: column;
    gap: 0.15rem;
  }
  .ltd-kpi span {
    font-size: 0.6rem;
    letter-spacing: 0.08em;
    color: var(--ink-faint);
  }
  .ltd-kpi strong {
    font-size: 0.78rem;
    color: var(--ink);
  }
  .ltd-scope {
    padding: 0.5rem;
    border-radius: 8px;
    border: 1px solid rgb(var(--pal-4aeff7) / 0.25);
    background: rgb(var(--pal-05070c) / 0.82);
  }
  .ltd-svg {
    width: 100%;
    height: auto;
    display: block;
  }
  .ltd-foot {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 0.5rem;
    font-size: 0.66rem;
    color: var(--ink-dim);
  }
  .ltd-radar-wrap {
    display: grid;
    grid-template-columns: minmax(0, 1.15fr) minmax(130px, 0.85fr);
    gap: 0.75rem;
    align-items: center;
  }
  .ltd-radar-svg {
    width: 100%;
    max-width: 280px;
    height: auto;
    margin: 0 auto;
    display: block;
  }
  .ltd-sweep-group {
    transform-origin: 140px 116px;
    animation: hv-radar-spin 6.5s linear infinite;
  }
  .ltd-ping {
    transform-box: fill-box;
    transform-origin: center;
    animation: hv-beacon-ping 2.4s ease-out infinite;
  }
  .ltd-conduit {
    animation: hv-packet-march 1.8s linear infinite;
  }
  .ltd-plane-list {
    list-style: none;
    display: flex;
    flex-direction: column;
    gap: 0.42rem;
    font-size: 0.7rem;
  }
  .ltd-plane-list li {
    display: grid;
    grid-template-columns: 8px 1fr auto;
    align-items: center;
    gap: 0.48rem;
    padding: 0.44rem 0.62rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-223048));
  }
  .ltd-p-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: rgb(var(--pal-f59e0b));
  }
  .ltd-p-dot.up {
    background: rgb(var(--pal-3df08a));
    box-shadow: 0 0 8px rgb(var(--pal-3df08a) / 0.8);
  }
  .ltd-p-state {
    font-size: 0.64rem;
    letter-spacing: 0.08em;
  }
  @keyframes hv-radar-spin {
    from { transform: rotate(0deg); }
    to { transform: rotate(360deg); }
  }
  @keyframes hv-beacon-ping {
    0% { transform: scale(0.82); opacity: 0.85; }
    100% { transform: scale(1.45); opacity: 0; }
  }
  @keyframes hv-packet-march {
    from { stroke-dashoffset: 16; }
    to { stroke-dashoffset: 0; }
  }
  @media (max-width: 1020px) {
    .ltd-grid { grid-template-columns: 1fr; }
    .ltd-kpi-strip { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .ltd-radar-wrap { grid-template-columns: 1fr; }
  }
  @media (prefers-reduced-motion: reduce) {
    .ltd-sweep-group, .ltd-ping, .ltd-conduit { animation: none !important; }
  }
</style>
