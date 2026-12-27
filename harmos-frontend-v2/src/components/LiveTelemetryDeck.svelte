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

  interface RttSample { ts: number; ms: number; ok: boolean; }
  interface ChartPoint { x: number; y: number; ms: number; ok: boolean; }

  let liveHealth = $state<SystemHealthResponse | null>(null);
  let livePipeline = $state<PipelineMetricsResponse | null>(null);
  let samples = $state<RttSample[]>([]);
  let prov = $state<"live" | "error" | "mock">("mock");
  let pollError = $state("");
  let lastSyncUtc = $state("");
  let tickingUptime = $state<number | null>(null);
  let motionPaused = $state(false);

  const effectiveHealth = $derived(liveHealth ?? initialHealth);
  const effectivePipeline = $derived(livePipeline ?? initialPipeline);

  const CORE_X = 170;
  const CORE_Y = 134;

  // All 5 nodes sit on r=80 orbit inside the r=118 dial ticks so zero ticks collide with nodes
  const PLANE_COORDS = [
    { key: "kun", label: "KUN", x: 170, y: 54 },
    { key: "ask", label: "ASK", x: 246, y: 109 },
    { key: "vigil", label: "VIGIL", x: 217, y: 199 },
    { key: "authority", label: "AUTHORITY", x: 123, y: 199 },
    { key: "notary", label: "NOTARY", x: 94, y: 109 },
  ] as const;

  const planeNodes = $derived.by(() => {
    const planes = (effectiveHealth?.planes ?? {}) as Record<string, { status?: string; detail?: string }>;
    return PLANE_COORDS.map((node) => {
      const entry = planes[node.key];
      const status = entry?.status ? String(entry.status).toUpperCase() : "PENDING";
      const dx = node.x - CORE_X;
      const dy = node.y - CORE_Y;
      const dist = Math.hypot(dx, dy) || 1;
      const ux = dx / dist;
      const uy = dy / dist;
      return {
        ...node,
        status,
        up: status === "UP",
        detail: entry?.detail ?? "awaiting probe",
        x1: Number((CORE_X + ux * 33).toFixed(1)),
        y1: Number((CORE_Y + uy * 33).toFixed(1)),
        x2: Number((CORE_X + ux * (dist - 24)).toFixed(1)),
        y2: Number((CORE_Y + uy * (dist - 24)).toFixed(1)),
      };
    });
  });

  const upPlaneCount = $derived(planeNodes.filter((node) => node.up).length);
  const dialTicks = Array.from({ length: 48 }, (_, index) => index);

  const rttStats = $derived.by(() => {
    if (samples.length === 0) return { latest: null, avg: null, min: null, max: null };
    const vals = samples.map((sample) => sample.ms);
    const sum = vals.reduce((total, value) => total + value, 0);
    return {
      latest: vals[vals.length - 1],
      avg: sum / vals.length,
      min: Math.min(...vals),
      max: Math.max(...vals),
    };
  });

  function makeSmoothPath(points: ChartPoint[]): string {
    if (points.length === 0) return "";
    if (points.length === 1) return "M " + points[0].x + " " + points[0].y;
    let path = "M " + points[0].x + " " + points[0].y;
    for (let i = 0; i < points.length - 1; i += 1) {
      const p0 = points[Math.max(0, i - 1)];
      const p1 = points[i];
      const p2 = points[i + 1];
      const p3 = points[Math.min(points.length - 1, i + 2)];
      const c1x = p1.x + (p2.x - p0.x) / 6;
      const c1y = p1.y + (p2.y - p0.y) / 6;
      const c2x = p2.x - (p3.x - p1.x) / 6;
      const c2y = p2.y - (p3.y - p1.y) / 6;
      path += " C " + c1x.toFixed(1) + " " + c1y.toFixed(1) + ", " + c2x.toFixed(1) + " " + c2y.toFixed(1) + ", " + p2.x + " " + p2.y;
    }
    return path;
  }

  const chartGeom = $derived.by(() => {
    const width = 560;
    const height = 196;
    const padX = 32;
    const topY = 28;
    const botY = 168;
    const plotH = botY - topY;
    if (samples.length === 0) {
      return {
        path: "",
        areaPath: "",
        lastX: width - padX,
        lastY: botY,
        ceilingMs: 50,
        averageY: topY + plotH / 2,
        meanBadgeY: topY + plotH / 2 - 14,
        points: [] as ChartPoint[],
      };
    }
    const maxObserved = Math.max(...samples.map((sample) => sample.ms), 5);
    const ceilingMs = Math.max(10, Math.ceil((maxObserved * 1.25) / 5) * 5);
    const span = Math.max(1, samples.length - 1);
    const points = samples.map((sample, index) => {
      const x = samples.length === 1 ? width - padX : padX + (index / span) * (width - padX * 2);
      const ratio = Math.min(1, sample.ms / ceilingMs);
      const y = botY - ratio * plotH;
      return { x: Number(x.toFixed(1)), y: Number(y.toFixed(1)), ms: sample.ms, ok: sample.ok };
    });
    const path = makeSmoothPath(points);
    const last = points[points.length - 1];
    const areaPath = path + " L " + last.x + " " + botY + " L " + points[0].x + " " + botY + " Z";
    const average = samples.reduce((total, sample) => total + sample.ms, 0) / samples.length;
    const averageY = Number((botY - Math.min(1, average / ceilingMs) * plotH).toFixed(1));
    const meanBadgeY = Math.max(31, Math.min(150, averageY - 15));
    return { path, areaPath, lastX: last.x, lastY: last.y, ceilingMs, averageY, meanBadgeY, points };
  });

  function formatUptime(sec: number | null): string {
    if (sec === null || !Number.isFinite(sec)) return "--:--:--";
    const total = Math.max(0, Math.floor(sec));
    const hours = Math.floor(total / 3600);
    const minutes = Math.floor((total % 3600) / 60);
    const seconds = total % 60;
    return String(hours).padStart(2, "0") + ":" + String(minutes).padStart(2, "0") + ":" + String(seconds).padStart(2, "0");
  }

  function toggleMotion(): void { motionPaused = !motionPaused; }

  onMount(() => {
    let alive = true;
    async function probe(): Promise<void> {
      const started = performance.now();
      try {
        const [healthResponse, pipelineResponse] = await Promise.all([
          contractV1.systemHealth(),
          contractV1.pipelineMetrics().catch(() => null),
        ]);
        const elapsed = Math.max(0.1, Number((performance.now() - started).toFixed(2)));
        if (!alive) return;
        const ok = Boolean(healthResponse && healthResponse.ok !== false);
        if (ok) {
          liveHealth = healthResponse;
          prov = "live";
          pollError = "";
          if (typeof healthResponse.uptime_s === "number") tickingUptime = healthResponse.uptime_s;
          lastSyncUtc = healthResponse.timestamp_utc || new Date().toISOString().slice(11, 19) + "Z";
        } else {
          prov = "error";
          pollError = "health probe non-ok";
        }
        if (pipelineResponse && pipelineResponse.ok !== false) livePipeline = pipelineResponse;
        samples = [...samples.slice(-23), { ts: Date.now(), ms: elapsed, ok }];
      } catch (error) {
        const elapsed = Math.max(0.1, Number((performance.now() - started).toFixed(2)));
        if (!alive) return;
        prov = "error";
        pollError = error instanceof Error ? error.message : "gateway probe failed";
        samples = [...samples.slice(-23), { ts: Date.now(), ms: elapsed, ok: false }];
      }
    }
    void probe();
    const pollId = setInterval(() => { void probe(); }, 4000);
    const tickId = setInterval(() => {
      if (tickingUptime !== null && prov === "live") tickingUptime += 1;
    }, 1000);
    return () => {
      alive = false;
      clearInterval(pollId);
      clearInterval(tickId);
    };
  });
</script>

<section class="ltd-grid" class:motion-paused={motionPaused} aria-label="Real-time gateway telemetry graphics">
  <article class="ltd-card hud-panel holo-card proof glass-2 edge-hl">
    <span class="eh-t" aria-hidden="true"></span><span class="eh-b" aria-hidden="true"></span>
    <div class="ltd-ambient" aria-hidden="true"></div>
    <header class="ltd-head">
      <div class="ltd-heading">
        <div class="micro">REAL-TIME GATEWAY PROBE · FOUR-SECOND CADENCE</div>
        <h2 class="hud-title font-display">LIVE ROUND-TRIP OSCILLOSCOPE</h2>
        <p>Measured gateway response time, rendered as a calibrated signal trace.</p>
      </div>
      <div class="ltd-badges mono">
        <ProvChip source={prov} title={pollError || "Live GET /v1/system/health round-trip time"} />
        <span class="badge badge-intel">UPTIME {formatUptime(tickingUptime ?? effectiveHealth?.uptime_s ?? null)}</span>
        <button class="ltd-motion mono" type="button" onclick={toggleMotion} aria-pressed={motionPaused}>
          <span class:paused={motionPaused} aria-hidden="true"></span>{motionPaused ? "RESUME MOTION" : "PAUSE MOTION"}
        </button>
      </div>
    </header>

    <div class="ltd-kpi-strip mono">
      <div class="ltd-kpi"><span>LATEST ROUND-TRIP TIME</span><strong class="text-proof">{rttStats.latest !== null ? rttStats.latest.toFixed(1) + " ms" : "PROBING"}</strong><i class="ltd-kpi-line"></i></div>
      <div class="ltd-kpi"><span>MEAN ACROSS {samples.length} SAMPLES</span><strong>{rttStats.avg !== null ? rttStats.avg.toFixed(1) + " ms" : "--"}</strong><i class="ltd-kpi-line"></i></div>
      <div class="ltd-kpi"><span>MINIMUM / MAXIMUM</span><strong>{rttStats.min !== null && rttStats.max !== null ? rttStats.min.toFixed(1) + " / " + rttStats.max.toFixed(1) + " ms" : "--"}</strong><i class="ltd-kpi-line"></i></div>
      <div class="ltd-kpi"><span>COMMIT IDENTIFIER</span><strong class="text-intel">{effectiveHealth?.commit || "CONNECTING"}</strong><i class="ltd-kpi-line"></i></div>
    </div>

    <div class="ltd-scope">
      <div class="ltd-scope-rail mono"><span>GATEWAY RESPONSE CHANNEL</span><span>CEILING {chartGeom.ceilingMs} MS · WINDOW {samples.length} / 24 SAMPLES</span></div>
      <svg viewBox="0 0 560 196" class="ltd-svg" role="img" aria-labelledby="ltd-chart-title ltd-chart-desc">
        <title id="ltd-chart-title">Measured gateway round-trip latency</title>
        <desc id="ltd-chart-desc">A live trace of the last twenty-four health probe responses with mean and extrema.</desc>
        <defs>
          <linearGradient id="ltd-area-grad" x1="0%" y1="0%" x2="0%" y2="100%">
            <stop offset="0%" stop-color="rgb(var(--pal-00e5ff))" stop-opacity="0.34" />
            <stop offset="100%" stop-color="rgb(var(--pal-00e5ff))" stop-opacity="0.01" />
          </linearGradient>
          <filter id="ltd-line-glow" x="-30%" y="-30%" width="160%" height="160%">
            <feGaussianBlur stdDeviation="3" result="blur" /><feMerge><feMergeNode in="blur" /><feMergeNode in="SourceGraphic" /></feMerge>
          </filter>
          <clipPath id="ltd-chart-clip"><rect x="32" y="28" width="496" height="140" rx="3" /></clipPath>
        </defs>

        {#each [0, 1, 2, 3, 4] as row}
          <line x1="32" y1={28 + row * 35} x2="528" y2={28 + row * 35} class="ltd-grid-line" />
        {/each}
        {#each [0, 1, 2, 3, 4, 5, 6] as column}
          <line x1={32 + column * 82.66} y1="28" x2={32 + column * 82.66} y2="168" class="ltd-grid-line minor" />
        {/each}
        <text x="34" y="19" class="ltd-axis-text">SCALE 0 - {chartGeom.ceilingMs} MS</text>
        <text x="34" y="186" class="ltd-axis-text">OLDEST SAMPLE</text>
        <text x="526" y="186" text-anchor="end" class="ltd-axis-text">LATEST SAMPLE</text>

        {#if chartGeom.path}
          <g clip-path="url(#ltd-chart-clip)">
            <line x1="32" y1={chartGeom.averageY} x2="528" y2={chartGeom.averageY} class="ltd-average-line" />
            {#each chartGeom.points as point}
              <line x1={point.x} y1={point.y} x2={point.x} y2="168" class="ltd-sample-stem" class:failed={!point.ok} />
            {/each}
            <path d={chartGeom.areaPath} fill="url(#ltd-area-grad)" />
            <path d={chartGeom.path} class="ltd-trace-halo" />
            <path d={chartGeom.path} class="ltd-trace" filter="url(#ltd-line-glow)" />
            {#each chartGeom.points as point}
              <circle cx={point.x} cy={point.y} r="2.4" class="ltd-sample-point" class:failed={!point.ok} />
            {/each}
            <line x1={chartGeom.lastX} y1="28" x2={chartGeom.lastX} y2="168" class="ltd-cursor-line" />
            <g transform={"translate(38 " + chartGeom.meanBadgeY + ")"}>
              <rect width="74" height="13" rx="3" class="ltd-mean-pill" />
              <text x="37" y="9.5" text-anchor="middle" class="ltd-average-text">MEAN TRACE</text>
            </g>
          </g>
          <g transform={"translate(" + chartGeom.lastX + " " + chartGeom.lastY + ")"} class="ltd-live-beacon">
            <circle r="12" class="ltd-beacon-ring outer" /><circle r="6.5" class="ltd-beacon-ring" /><circle r="3" class="ltd-beacon-core" />
          </g>
        {:else}
          <g class="ltd-acquiring">
            <circle cx="280" cy="94" r="24" /><circle cx="280" cy="94" r="14" />
            <text x="280" y="136" text-anchor="middle">ACQUIRING LIVE SAMPLES FROM /v1/system/health</text>
          </g>
        {/if}
      </svg>
    </div>

    <div class="ltd-foot mono">
      <span>PIPELINE WINDOW: {effectivePipeline?.window_s ?? "--"} SECONDS · EVALUATED: {effectivePipeline?.instructions_evaluated ?? 0} · SEALED: {effectivePipeline?.instructions_sealed ?? 0}</span>
      <span>LAST SYNCHRONIZATION {lastSyncUtc || "PENDING"}</span>
    </div>
  </article>

  <article class="ltd-card hud-panel holo-card glass-2 edge-hl ltd-network-card">
    <span class="eh-t" aria-hidden="true"></span><span class="eh-b" aria-hidden="true"></span>
    <div class="ltd-ambient secondary" aria-hidden="true"></div>
    <header class="ltd-head">
      <div class="ltd-heading">
        <div class="micro">LIVE GATEWAY CONSTELLATION · FIVE PLANES</div>
        <h2 class="hud-title font-display">PLANE ORBITAL NETWORK</h2>
        <p>Directional health conduits between the Harmos core and every gateway plane.</p>
      </div>
      <span class="badge mono ltd-plane-badge" class:badge-intel={upPlaneCount === 5} class:badge-amber={upPlaneCount < 5}>{upPlaneCount} / 5 PLANES UP</span>
    </header>

    <div class="ltd-radar-wrap">
      <svg viewBox="0 0 340 268" class="ltd-radar-svg" role="img" aria-labelledby="ltd-radar-title ltd-radar-desc">
        <title id="ltd-radar-title">Five-plane directional gateway network</title>
        <desc id="ltd-radar-desc">Harmos gateway core connected via directional health conduits to KUN, ASK, VIGIL, AUTHORITY, and NOTARY planes.</desc>
        <defs>
          <radialGradient id="ltd-core-glow" cx="50%" cy="50%" r="50%"><stop offset="0%" stop-color="rgb(var(--pal-00e5ff))" stop-opacity="0.42" /><stop offset="100%" stop-color="rgb(var(--pal-00e5ff))" stop-opacity="0" /></radialGradient>
          <marker id="ltd-arrow-up" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="5" markerHeight="5" orient="auto"><path d="M 0 0 L 8 4 L 0 8 Z" fill="rgb(var(--pal-3df08a))" /></marker>
          <marker id="ltd-arrow-pending" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="5" markerHeight="5" orient="auto"><path d="M 0 0 L 8 4 L 0 8 Z" fill="rgb(var(--pal-f59e0b))" /></marker>
          <filter id="ltd-node-glow" x="-100%" y="-100%" width="300%" height="300%"><feGaussianBlur stdDeviation="2.2" result="blur" /><feMerge><feMergeNode in="blur" /><feMergeNode in="SourceGraphic" /></feMerge></filter>
        </defs>

        <circle cx="170" cy="134" r="118" class="ltd-orbit-line outer" />
        <circle cx="170" cy="134" r="80" class="ltd-orbit-line" />
        <circle cx="170" cy="134" r="46" fill="url(#ltd-core-glow)" class="ltd-orbit-line core" />

        <g class="ltd-dial">
          {#each dialTicks as tick}
            <line x1="170" y1="14" x2="170" y2={tick % 4 === 0 ? 21 : 17.5} transform={"rotate(" + tick * 7.5 + " 170 134)"} class="ltd-dial-tick" />
          {/each}
        </g>

        <g class="ltd-sweep-group">
          <path d="M 170 134 L 170 18 A 116 116 0 0 1 264 66 Z" class="ltd-sweep-wedge" />
          <line x1="170" y1="134" x2="170" y2="18" class="ltd-sweep-line" />
        </g>

        {#each planeNodes as node, index}
          {@const next = planeNodes[(index + 1) % planeNodes.length]}
          <line x1={node.x} y1={node.y} x2={next.x} y2={next.y} class="ltd-neighbor-link" />
          <line x1={node.x1} y1={node.y1} x2={node.x2} y2={node.y2} class="ltd-conduit" class:pending={!node.up} marker-end={node.up ? "url(#ltd-arrow-up)" : "url(#ltd-arrow-pending)"} />
        {/each}

        <g class="ltd-core">
          <circle cx="170" cy="134" r="30" class="ltd-core-shell" />
          <circle cx="170" cy="134" r="23" class="ltd-core-inner" />
          <text x="170" y="131" text-anchor="middle" class="ltd-core-title">HARMOS</text>
          <text x="170" y="141" text-anchor="middle" class="ltd-core-subtitle">CORE</text>
        </g>

        {#each planeNodes as node}
          <g transform={"translate(" + node.x + " " + node.y + ")"} class="ltd-plane-node" class:pending={!node.up}>
            <title>{node.label + ": " + node.status + " - " + node.detail}</title>
            {#if node.up}<circle r="24" class="ltd-node-pulse" />{/if}
            <rect x="-26" y="-13" width="52" height="26" rx="13" class="ltd-node-shell" filter="url(#ltd-node-glow)" />
            <rect x="-22" y="-9.5" width="44" height="19" rx="9.5" class="ltd-node-inner" />
            <circle cy="-4.5" r="1.9" class="ltd-node-light" />
            <text y="5" text-anchor="middle" class="ltd-node-label">{node.label}</text>
          </g>
        {/each}
      </svg>

      <ul class="ltd-plane-list mono">
        {#each planeNodes as node, index}
          <li>
            <span class="ltd-p-index">{String(index + 1).padStart(2, "0")}</span>
            <span class="ltd-p-dot" class:up={node.up}></span>
            <strong>{node.label}</strong>
            <span class="ltd-p-state" class:text-intel={node.up} class:text-amber={!node.up}>{node.status}</span>
          </li>
        {/each}
        <li class="ltd-network-summary"><span>NETWORK POSTURE</span><strong class:text-intel={upPlaneCount === 5} class:text-amber={upPlaneCount < 5}>{upPlaneCount === 5 ? "ALL PLANES RESPONDING" : "DEGRADED VISIBILITY"}</strong></li>
      </ul>
    </div>
  </article>
</section>

<style>
  .ltd-grid { display: grid; grid-template-columns: minmax(0, 1.4fr) minmax(350px, 0.94fr); gap: 1rem; isolation: isolate; }
  .ltd-card { position: relative; overflow: hidden; overflow: clip; padding: 1.2rem 1.3rem; display: flex; flex-direction: column; gap: 0.95rem; background-image: linear-gradient(145deg, rgb(var(--pal-4aeff7) / 0.035), transparent 42%), repeating-linear-gradient(0deg, transparent 0 3px, rgb(var(--pal-94a3b8) / 0.012) 3px 4px); transition: transform 180ms ease-out, border-color 180ms ease-out; min-width: 0; }
  .ltd-card:hover { transform: translateY(-2px); border-color: rgb(var(--pal-4aeff7) / 0.38); }
  .ltd-card > :not(.ltd-ambient) { position: relative; z-index: 1; }
  .ltd-ambient { position: absolute; inset: -30% -10% auto; height: 45%; pointer-events: none; background: radial-gradient(ellipse, rgb(var(--pal-00e5ff) / 0.09), transparent 68%); animation: ltd-ambient-breathe 6s ease-in-out infinite; }
  .ltd-ambient.secondary { background: radial-gradient(ellipse, rgb(var(--pal-3df08a) / 0.065), transparent 68%); animation-delay: -3s; }
  .ltd-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-start; gap: 0.75rem; }
  .ltd-heading { display: flex; flex-direction: column; gap: 0.28rem; min-width: 0; }
  .ltd-heading p { margin: 0; color: var(--ink-dim); font-size: 0.78rem; line-height: 1.5; max-width: 62ch; }
  .ltd-badges { display: flex; align-items: center; justify-content: flex-end; gap: 0.45rem; flex-wrap: wrap; }
  .ltd-motion { min-height: 32px; display: inline-flex; align-items: center; gap: 0.42rem; padding: 0.38rem 0.58rem; color: var(--ink-dim); background: rgb(var(--pal-05070c) / 0.62); border: 1px solid rgb(var(--pal-223048)); border-radius: 5px; cursor: pointer; font-size: 0.6rem; letter-spacing: 0.07em; transition: color 160ms ease-out, border-color 160ms ease-out, transform 160ms ease-out; }
  .ltd-motion:hover { color: var(--ink); border-color: rgb(var(--pal-4aeff7) / 0.6); }
  .ltd-motion:active { transform: scale(0.97); }
  .ltd-motion:focus-visible { outline: 2px solid rgb(var(--pal-00e5ff)); outline-offset: 3px; }
  .ltd-motion > span { width: 7px; height: 7px; border-radius: 50%; background: rgb(var(--pal-3df08a)); box-shadow: 0 0 8px rgb(var(--pal-3df08a) / 0.65); animation: ltd-status-pulse 1.8s ease-in-out infinite; }
  .ltd-motion > span.paused { background: rgb(var(--pal-f59e0b)); box-shadow: none; animation: none; }
  .ltd-kpi-strip { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); border-block: 1px solid rgb(var(--pal-223048)); }
  .ltd-kpi { position: relative; min-width: 0; padding: 0.7rem 0.75rem; display: flex; flex-direction: column; gap: 0.28rem; border-right: 1px solid rgb(var(--pal-223048)); }
  .ltd-kpi:last-child { border-right: 0; }
  .ltd-kpi span { font-size: 0.57rem; letter-spacing: 0.08em; color: var(--ink-faint); white-space: normal; }
  .ltd-kpi strong { font-size: 0.78rem; color: var(--ink); overflow: hidden; text-overflow: ellipsis; }
  .ltd-kpi-line { position: absolute; left: 0.75rem; right: 0.75rem; bottom: -1px; height: 1px; background: rgb(var(--pal-00e5ff) / 0.55); transform-origin: left; animation: ltd-kpi-scan 4.8s ease-in-out infinite; }
  .ltd-kpi:nth-child(2) .ltd-kpi-line { animation-delay: -1.2s; }
  .ltd-kpi:nth-child(3) .ltd-kpi-line { animation-delay: -2.4s; }
  .ltd-kpi:nth-child(4) .ltd-kpi-line { animation-delay: -3.6s; }
  .ltd-scope { overflow: hidden; border: 1px solid rgb(var(--pal-4aeff7) / 0.24); border-radius: 8px; background: rgb(var(--pal-05070c) / 0.84); box-shadow: inset 0 0 28px rgb(var(--pal-00e5ff) / 0.025); }
  .ltd-scope-rail { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 0.5rem; padding: 0.48rem 0.65rem; border-bottom: 1px solid rgb(var(--pal-223048)); color: var(--ink-faint); font-size: 0.57rem; letter-spacing: 0.09em; }
  .ltd-svg { width: 100%; height: auto; display: block; }
  .ltd-grid-line { stroke: rgb(var(--pal-223048)); stroke-width: 0.8; stroke-dasharray: 2 5; }
  .ltd-grid-line.minor { opacity: 0.5; }
  .ltd-axis-text { fill: rgb(var(--pal-94a3b8)); font-family: monospace; font-size: 6.8px; letter-spacing: 0.06em; }
  .ltd-average-line { stroke: rgb(var(--pal-f59e0b) / 0.55); stroke-width: 1; stroke-dasharray: 7 5; }
  .ltd-mean-pill { fill: rgb(var(--pal-05070c) / 0.92); stroke: rgb(var(--pal-f59e0b) / 0.55); stroke-width: 0.8; }
  .ltd-average-text { fill: rgb(var(--pal-f59e0b)); font-family: monospace; font-size: 6.5px; font-weight: 700; letter-spacing: 0.06em; }
  .ltd-sample-stem { stroke: rgb(var(--pal-00e5ff) / 0.11); stroke-width: 4; }
  .ltd-sample-stem.failed { stroke: rgb(var(--pal-ef4444) / 0.2); }
  .ltd-trace-halo { fill: none; stroke: rgb(var(--pal-00e5ff) / 0.16); stroke-width: 7; }
  .ltd-trace { fill: none; stroke: rgb(var(--pal-00e5ff)); stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; stroke-dasharray: 1200; animation: ltd-trace-arrive 1.1s ease-out both; }
  .ltd-sample-point { fill: rgb(var(--pal-3df08a)); stroke: rgb(var(--pal-05070c)); stroke-width: 1; }
  .ltd-sample-point.failed { fill: rgb(var(--pal-ef4444)); }
  .ltd-cursor-line { stroke: rgb(var(--pal-4aeff7) / 0.32); stroke-width: 1; stroke-dasharray: 2 3; }
  .ltd-beacon-ring { fill: none; stroke: rgb(var(--pal-00e5ff) / 0.72); stroke-width: 1; transform-box: fill-box; transform-origin: center; animation: ltd-beacon-expand 2.2s ease-out infinite; }
  .ltd-beacon-ring.outer { animation-delay: -1.1s; }
  .ltd-beacon-core { fill: rgb(var(--pal-ffffff)); filter: drop-shadow(0 0 5px rgb(var(--pal-00e5ff))); }
  .ltd-acquiring circle { fill: none; stroke: rgb(var(--pal-00e5ff) / 0.55); stroke-dasharray: 5 4; transform-origin: 280px 94px; animation: ltd-radar-spin 5s linear infinite; }
  .ltd-acquiring circle + circle { animation-direction: reverse; animation-duration: 3s; }
  .ltd-acquiring text { fill: rgb(var(--pal-94a3b8)); font-family: monospace; font-size: 8px; letter-spacing: 0.05em; }
  .ltd-foot { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 0.5rem; font-size: 0.61rem; line-height: 1.5; color: var(--ink-dim); }

  .ltd-radar-wrap { display: grid; grid-template-columns: minmax(220px, 1.15fr) minmax(150px, 0.85fr); gap: 0.85rem; align-items: center; flex: 1; }
  .ltd-radar-svg { width: 100%; max-width: 340px; height: auto; margin: 0 auto; display: block; }
  .ltd-orbit-line { fill: none; stroke: rgb(var(--pal-223048)); stroke-width: 0.85; stroke-dasharray: 2 5; }
  .ltd-orbit-line.outer { stroke: rgb(var(--pal-4aeff7) / 0.22); stroke-dasharray: 1 7; }
  .ltd-orbit-line.core { stroke: rgb(var(--pal-00e5ff) / 0.45); stroke-dasharray: none; }
  .ltd-dial { transform-origin: 170px 134px; animation: ltd-radar-spin 36s linear infinite; }
  .ltd-dial-tick { stroke: rgb(var(--pal-4aeff7) / 0.42); stroke-width: 1; }
  .ltd-sweep-group { transform-origin: 170px 134px; animation: ltd-radar-spin 7s linear infinite; }
  .ltd-sweep-wedge { fill: rgb(var(--pal-00e5ff) / 0.085); }
  .ltd-sweep-line { stroke: rgb(var(--pal-4aeff7) / 0.6); stroke-width: 1; }
  .ltd-neighbor-link { stroke: rgb(var(--pal-223048) / 0.75); stroke-width: 1; stroke-dasharray: 3 5; }
  .ltd-conduit { stroke: rgb(var(--pal-3df08a) / 0.72); stroke-width: 1.3; stroke-dasharray: 5 5; animation: ltd-packet-flow 1.8s linear infinite; }
  .ltd-conduit.pending { stroke: rgb(var(--pal-f59e0b) / 0.65); }
  .ltd-core-shell { fill: rgb(var(--pal-05070c)); stroke: rgb(var(--pal-00e5ff) / 0.8); stroke-width: 1.4; stroke-dasharray: 4 3; transform-origin: 170px 134px; animation: ltd-radar-spin 12s linear infinite; }
  .ltd-core-inner { fill: rgb(var(--pal-00e5ff) / 0.08); stroke: rgb(var(--pal-4aeff7) / 0.42); }
  .ltd-core-title { fill: rgb(var(--pal-4aeff7)); font-family: monospace; font-size: 7.5px; font-weight: 800; letter-spacing: 0.06em; }
  .ltd-core-subtitle { fill: rgb(var(--pal-94a3b8)); font-family: monospace; font-size: 5.8px; letter-spacing: 0.08em; }
  .ltd-node-shell { fill: rgb(var(--pal-05070c)); stroke: rgb(var(--pal-3df08a)); stroke-width: 1.25; }
  .ltd-node-inner { fill: rgb(var(--pal-3df08a) / 0.07); stroke: rgb(var(--pal-3df08a) / 0.25); stroke-width: 0.8; }
  .ltd-node-light { fill: rgb(var(--pal-3df08a)); }
  .ltd-node-label { fill: rgb(var(--pal-e8ecf1)); font-family: monospace; font-size: 5.8px; font-weight: 700; letter-spacing: 0.04em; }
  .ltd-node-pulse { fill: none; stroke: rgb(var(--pal-3df08a) / 0.45); transform-box: fill-box; transform-origin: center; animation: ltd-node-expand 2.6s ease-out infinite; }
  .ltd-plane-node.pending .ltd-node-shell { stroke: rgb(var(--pal-f59e0b)); }
  .ltd-plane-node.pending .ltd-node-inner { fill: rgb(var(--pal-f59e0b) / 0.07); stroke: rgb(var(--pal-f59e0b) / 0.28); }
  .ltd-plane-node.pending .ltd-node-light { fill: rgb(var(--pal-f59e0b)); }

  .ltd-plane-list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; font-size: 0.64rem; min-width: 0; }
  .ltd-plane-list li { display: grid; grid-template-columns: 18px 8px minmax(0, 1fr) auto; align-items: center; gap: 0.42rem; min-height: 38px; padding: 0.42rem 0; border-bottom: 1px solid rgb(var(--pal-223048)); }
  .ltd-p-index { color: var(--ink-faint); font-size: 0.54rem; }
  .ltd-p-dot { width: 6px; height: 6px; border-radius: 50%; background: rgb(var(--pal-f59e0b)); }
  .ltd-p-dot.up { background: rgb(var(--pal-3df08a)); box-shadow: 0 0 8px rgb(var(--pal-3df08a) / 0.75); animation: ltd-status-pulse 2.2s ease-in-out infinite; }
  .ltd-p-state { font-size: 0.58rem; letter-spacing: 0.06em; }
  .ltd-plane-list .ltd-network-summary { grid-template-columns: 1fr; gap: 0.22rem; margin-top: 0.45rem; padding: 0.65rem; border: 1px dashed rgb(var(--pal-223048)); }
  .ltd-network-summary span { color: var(--ink-faint); font-size: 0.54rem; letter-spacing: 0.1em; }
  .ltd-network-summary strong { font-size: 0.64rem; }

  .motion-paused *, .motion-paused *::before, .motion-paused *::after { animation-play-state: paused !important; }
  @keyframes ltd-radar-spin { to { transform: rotate(360deg); } }
  @keyframes ltd-beacon-expand { from { transform: scale(0.45); opacity: 0.9; } to { transform: scale(1.45); opacity: 0; } }
  @keyframes ltd-node-expand { from { transform: scale(0.65); opacity: 0.8; } to { transform: scale(1.35); opacity: 0; } }
  @keyframes ltd-packet-flow { to { stroke-dashoffset: -20; } }
  @keyframes ltd-status-pulse { 0%, 100% { opacity: 0.55; } 50% { opacity: 1; } }
  @keyframes ltd-ambient-breathe { 0%, 100% { transform: translateX(-3%) scale(0.94); opacity: 0.55; } 50% { transform: translateX(3%) scale(1.06); opacity: 1; } }
  @keyframes ltd-kpi-scan { 0%, 100% { transform: scaleX(0.08); opacity: 0.2; } 50% { transform: scaleX(1); opacity: 0.8; } }
  @keyframes ltd-trace-arrive { from { stroke-dashoffset: 1200; opacity: 0.3; } to { stroke-dashoffset: 0; opacity: 1; } }
  @media (max-width: 1120px) { .ltd-grid { grid-template-columns: 1fr; } .ltd-radar-wrap { grid-template-columns: minmax(250px, 1fr) minmax(190px, 0.7fr); } }
  @media (max-width: 680px) { .ltd-card { padding: 1rem; } .ltd-kpi-strip { grid-template-columns: repeat(2, minmax(0, 1fr)); } .ltd-kpi:nth-child(2) { border-right: 0; } .ltd-kpi:nth-child(-n+2) { border-bottom: 1px solid rgb(var(--pal-223048)); } .ltd-radar-wrap { grid-template-columns: 1fr; } .ltd-motion { min-height: 44px; } .ltd-scope-rail { flex-direction: column; } .ltd-heading p { font-size: 0.875rem; } }
  @media (prefers-reduced-motion: reduce) { .ltd-grid *, .ltd-grid *::before, .ltd-grid *::after { animation: none !important; transition-duration: 0.01ms !important; } .ltd-trace { stroke-dasharray: none; } .ltd-card:hover { transform: none; } }
</style>
