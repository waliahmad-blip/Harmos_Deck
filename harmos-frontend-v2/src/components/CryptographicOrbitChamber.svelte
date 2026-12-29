<script lang="ts">
  import { onMount, onDestroy } from "svelte";

  interface RungSpec {
    id: string;
    label: string;
    hashId: string;
    lanes: string;
    capacity: string;
    output: string;
    squeezes: string;
    degree: string;
    poly: string;
    avalanche: string;
    strides: number[];
    nodeCount: number;
    quantumLabel: string;
    grade: "PROVEN" | "CONJECTURED" | "IN DEVELOPMENT";
    tone: "proof" | "conj" | "acct";
    speed: number;
    queries: string;
    status: string;
  }

  const RUNGS: RungSpec[] = [
    {
      id: "2000",
      label: "HARMOS-2000",
      hashId: "HARMOS-W6144-v2",
      lanes: "104/104",
      capacity: "6,144 bits",
      output: "768 B",
      squeezes: "12 squeezes",
      degree: "x^128",
      poly: "x^128 + 1630978588*x + 241093507",
      avalanche: "50.1%",
      strides: [1, 2, 4, 8, 16, 32, 64],
      nodeCount: 28,
      quantumLabel: "Floor 2000 / Ledger 2004 (unclaimable)",
      grade: "IN DEVELOPMENT",
      tone: "acct",
      speed: 0.42,
      queries: "501 / 512",
      status: "claimable: false · CPU-only",
    },
    {
      id: "4000",
      label: "HARMOS-4000",
      hashId: "HARMOS-W12032-v2",
      lanes: "196/196",
      capacity: "12,032 bits",
      output: "1,536 B",
      squeezes: "24 squeezes",
      degree: "x^256",
      poly: "12 rounds · shift 11 / rot 17",
      avalanche: "50.1%",
      strides: [1, 2, 4, 8, 16, 32, 64, 128],
      nodeCount: 36,
      quantumLabel: "Intermediate wide-digest record",
      grade: "IN DEVELOPMENT",
      tone: "conj",
      speed: 0.34,
      queries: "Round 1 full-state cone",
      status: "claimable: false · regenerated v2",
    },
    {
      id: "10000",
      label: "HARMOS-10000",
      hashId: "HARMOS-W30208-v2",
      lanes: "480/480",
      capacity: "30,208 bits",
      output: "3,776 B",
      squeezes: "59 squeezes",
      degree: "x^768",
      poly: "x^768 + 3221225468",
      avalanche: "50.0%",
      strides: [1, 2, 4, 8, 16, 32, 64, 128, 256],
      nodeCount: 48,
      quantumLabel: "Floor 10000 / Ledger 10004 (unclaimable)",
      grade: "PROVEN",
      tone: "proof",
      speed: 0.28,
      queries: "2501 / 4096",
      status: "BUILT · differential 10/10 · KAT green",
    },
    {
      id: "20000",
      label: "HARMOS-20000",
      hashId: "HARMOS-W120320-v3",
      lanes: "1880 lanes",
      capacity: "60,160 bits",
      output: "7,520 B",
      squeezes: "1 squeeze",
      degree: "F(FP^1536)",
      poly: "FRI Thm 3.3 · ell=5001 · eta=1 · rho=1/16",
      avalanche: "Measured",
      strides: [1, 2, 4, 8, 16, 32, 64, 128, 256, 512],
      nodeCount: 64,
      quantumLabel: "1625.7 PROVEN · 20053.33 CONJECTURED · 20001.07 ACCOUNTING",
      grade: "PROVEN",
      tone: "proof",
      speed: 0.22,
      queries: "79.00s RT · 4/4 tamper green",
      status: "BUILT · GPU parity 3.78-3.97x",
    },
  ];

  const PIPELINE_MODULES = [
    { name: "ext_field768", role: "Field" },
    { name: "wide_digest30208", role: "Sponge" },
    { name: "challenge_sites768", role: "FS Sites" },
    { name: "fold768", role: "FRI Fold" },
    { name: "merkle30208", role: "Tree" },
    { name: "fri10000", role: "Verifier" },
    { name: "compact_rust", role: "Rust Core" },
  ] as const;

  let selectedId = $state<string>("20000");
  let paused = $state(false);
  let canvasEl = $state<HTMLCanvasElement | null>(null);
  let rafId = 0;
  let angle = 0;
  let activePipeIdx = $state(0);
  let pipeTimer: ReturnType<typeof setInterval> | null = null;
  let copied = $state(false);

  const active = $derived(RUNGS.find((r) => r.id === selectedId) ?? RUNGS[3]);

  function getCssRgb(varName: string, fallback: string): string {
    if (typeof window === "undefined") return fallback;
    const raw = getComputedStyle(document.documentElement).getPropertyValue(varName).trim();
    return raw ? raw.split(/\s+/).join(",") : fallback;
  }

  function copyPoly() {
    if (typeof navigator === "undefined" || !navigator.clipboard) return;
    navigator.clipboard.writeText(active.poly).then(() => {
      copied = true;
      setTimeout(() => (copied = false), 1400);
    }).catch(() => {});
  }

  function draw() {
    if (!canvasEl) return;
    const ctx = canvasEl.getContext("2d");
    if (!ctx) return;

    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const rect = canvasEl.getBoundingClientRect();
    const w = Math.max(260, rect.width);
    const h = Math.max(260, rect.height);
    if (canvasEl.width !== Math.round(w * dpr) || canvasEl.height !== Math.round(h * dpr)) {
      canvasEl.width = Math.round(w * dpr);
      canvasEl.height = Math.round(h * dpr);
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);

    const cx = w / 2;
    const cy = h / 2;
    const maxR = Math.min(w, h) * 0.41;

    const isLight = document.documentElement.getAttribute("data-theme") === "light";
    const accentVar =
      active.tone === "proof" ? "--pal-3df08a" :
      active.tone === "conj" ? "--pal-f59e0b" : "--pal-00e5ff";
    const accentRgb = getCssRgb(accentVar, isLight ? "0,109,56" : "0,229,255");
    const cyanRgb = getCssRgb("--pal-00e5ff", isLight ? "0,80,120" : "0,229,255");
    const dimRgb = getCssRgb("--pal-94a3b8", "148,163,184");

    // Concentric orbital rings representing ladder strides
    active.strides.forEach((stride, idx) => {
      const t = (idx + 1) / active.strides.length;
      const r = maxR * (0.28 + 0.72 * t);
      ctx.beginPath();
      ctx.arc(cx, cy, r, 0, Math.PI * 2);
      ctx.strokeStyle = `rgba(${dimRgb}, ${isLight ? 0.22 : 0.14})`;
      ctx.lineWidth = idx === active.strides.length - 1 ? 1.4 : 0.9;
      ctx.setLineDash(idx % 2 === 0 ? [3, 6] : []);
      ctx.stroke();
    });
    ctx.setLineDash([]);

    // Compute toroidal / elliptical lattice nodes
    const n = active.nodeCount;
    const pts: Array<{ x: number; y: number; z: number }> = [];
    for (let i = 0; i < n; i++) {
      const theta = (i / n) * Math.PI * 2 + angle * (active.speed * 0.9);
      const tilt = Math.sin(theta * 3 + angle * 1.1) * 0.18;
      const r = maxR * (0.88 + tilt * 0.25);
      const x = cx + Math.cos(theta) * r;
      const y = cy + Math.sin(theta) * r * (0.78 + 0.16 * Math.cos(angle * 0.6 + i * 0.2));
      const z = Math.sin(theta + angle * 0.5);
      pts.push({ x, y, z });
    }

    // Power-of-two stride chords (visualizing Round 1 full-state mixing)
    ctx.lineWidth = 1;
    for (let i = 0; i < n; i++) {
      for (const s of active.strides) {
        if (s > n / 2) continue;
        const j = (i + s) % n;
        const p1 = pts[i];
        const p2 = pts[j];
        const pulse = 0.5 + 0.5 * Math.sin(angle * 3.2 - i * 0.28 + s * 0.1);
        const alpha = (0.04 + pulse * 0.16) * (isLight ? 1.1 : 1);
        ctx.beginPath();
        ctx.moveTo(p1.x, p1.y);
        ctx.quadraticCurveTo(cx, cy, p2.x, p2.y);
        ctx.strokeStyle = s >= 16 ? `rgba(${accentRgb}, ${alpha})` : `rgba(${cyanRgb}, ${alpha * 0.7})`;
        ctx.stroke();
      }
    }

    // Traveling signal packet orbiting the outer lattice
    const headIdx = Math.floor(((angle * 4.5) % n + n) % n);
    for (let i = 0; i < n; i++) {
      const p = pts[i];
      const dist = Math.min(Math.abs(i - headIdx), n - Math.abs(i - headIdx));
      const glow = dist < 3 ? 1 - dist / 3 : 0;
      const rad = 2.0 + glow * 3.2 + (p.z + 1) * 0.55;
      ctx.beginPath();
      ctx.arc(p.x, p.y, rad, 0, Math.PI * 2);
      ctx.fillStyle = glow > 0.2
        ? `rgba(${accentRgb}, ${0.85})`
        : `rgba(${dimRgb}, ${isLight ? 0.58 : 0.48})`;
      ctx.fill();
    }

    // Inner core halo
    const grad = ctx.createRadialGradient(cx, cy, 4, cx, cy, maxR * 0.34);
    grad.addColorStop(0, `rgba(${accentRgb}, ${isLight ? 0.24 : 0.28})`);
    grad.addColorStop(1, `rgba(${accentRgb}, 0)`);
    ctx.beginPath();
    ctx.arc(cx, cy, maxR * 0.34, 0, Math.PI * 2);
    ctx.fillStyle = grad;
    ctx.fill();

    // Rotating core diamond
    ctx.save();
    ctx.translate(cx, cy);
    ctx.rotate(angle * 0.65);
    const d = 16 + Math.sin(angle * 2.4) * 3;
    ctx.beginPath();
    ctx.moveTo(0, -d);
    ctx.lineTo(d, 0);
    ctx.lineTo(0, d);
    ctx.lineTo(-d, 0);
    ctx.closePath();
    ctx.strokeStyle = `rgba(${accentRgb}, 0.9)`;
    ctx.lineWidth = 1.6;
    ctx.stroke();
    ctx.restore();

    if (!paused) {
      angle += 0.009;
    }
    rafId = requestAnimationFrame(draw);
  }

  onMount(() => {
    const reduced = typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    if (reduced) paused = true;
    rafId = requestAnimationFrame(draw);
    pipeTimer = setInterval(() => {
      if (!paused) activePipeIdx = (activePipeIdx + 1) % PIPELINE_MODULES.length;
    }, 950);
  });

  onDestroy(() => {
    cancelAnimationFrame(rafId);
    if (pipeTimer) clearInterval(pipeTimer);
  });
</script>

<section class="coc-wrap" aria-label="Cryptographic orbit chamber and pipeline trace">
  <header class="coc-head">
    <div>
      <div class="coc-kicker mono">HARMOS CRYPTOGRAPHIC LATTICE · INTERACTIVE TOPOLOGY</div>
      <h2 class="coc-title">Wide-Digest Diffusion Chamber</h2>
    </div>
    <div class="coc-controls">
      <button type="button" class="coc-btn mono" onclick={() => (paused = !paused)}>
        {paused ? "RESUME" : "PAUSE"}
      </button>
    </div>
  </header>

  <div class="coc-tabs mono" role="tablist" aria-label="Select sponge rung">
    {#each RUNGS as r}
      <button
        type="button"
        role="tab"
        class="coc-tab"
        class:active={selectedId === r.id}
        class:proof={r.tone === "proof" && selectedId === r.id}
        class:conj={r.tone === "conj" && selectedId === r.id}
        aria-selected={selectedId === r.id}
        onclick={() => (selectedId = r.id)}
      >
        {r.label}
      </button>
    {/each}
  </div>

  <div class="coc-stage">
    <div class="coc-canvas-box">
      <canvas bind:this={canvasEl} class="coc-canvas"></canvas>
      <div class="coc-center-readout mono">
        <span class="coc-badge coc-{active.tone}">{active.grade}</span>
        <strong>{active.degree}</strong>
        <small>{active.lanes}</small>
      </div>
    </div>

    <div class="coc-hud">
      <div class="coc-hud-id mono">
        <span class="coc-hash">{active.hashId}</span>
        <span class="coc-avalanche">Avalanche: <strong>{active.avalanche}</strong></span>
      </div>

      <div class="coc-metrics mono">
        <div><span>Capacity</span><strong>{active.capacity}</strong></div>
        <div><span>Output</span><strong>{active.output}</strong></div>
        <div><span>Squeezes</span><strong>{active.squeezes}</strong></div>
        <div><span>Queries / RT</span><strong>{active.queries}</strong></div>
      </div>

      <div class="coc-poly mono">
        <div>
          <span class="coc-poly-label">FIELD POLYNOMIAL / SOURCE</span>
          <code>{active.poly}</code>
        </div>
        <button type="button" class="coc-copy" onclick={copyPoly}>
          {copied ? "COPIED" : "COPY"}
        </button>
      </div>

      <div class="coc-status-bar mono">
        <span>{active.quantumLabel}</span>
        <small>{active.status}</small>
      </div>

      <div class="coc-strides mono">
        <span>LADDER STRIDES:</span>
        {#each active.strides as s}
          <span class="coc-stride-chip">{s}</span>
        {/each}
      </div>
    </div>
  </div>

  <!-- 7-Node Animated Silicon Pipeline Bus -->
  <div class="coc-pipe">
    <div class="coc-pipe-label mono">EXECUTED PIPELINE TRACE (TRANSCRIPT ORDER)</div>
    <div class="coc-pipe-track">
      {#each PIPELINE_MODULES as mod, i}
        <div class="coc-pipe-node mono" class:lit={i === activePipeIdx} class:done={i < activePipeIdx}>
          <span class="coc-pipe-dot"></span>
          <strong>{mod.name}</strong>
          <small>{mod.role}</small>
        </div>
      {/each}
    </div>
  </div>
</section>

<style>
  .coc-wrap {
    display: grid;
    gap: 16px;
    padding: 20px;
    border-radius: 18px;
    border: 1px solid rgb(var(--pal-00e5ff) / 0.28);
    background: rgb(var(--pal-0a101d) / 0.84);
    color: rgb(var(--pal-e6edf4));
    overflow: hidden;
  }

  :global([data-theme="light"]) .coc-wrap {
    background: rgb(var(--pal-ffffff) / 0.98);
    color: rgb(var(--pal-0f172a));
    border-color: rgb(var(--pal-0f172a) / 0.16);
  }

  .coc-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
  }

  .coc-kicker {
    font-size: 10.5px;
    letter-spacing: 0.14em;
    opacity: 0.78;
    font-weight: 700;
  }

  .coc-title {
    margin: 4px 0 0;
    font-size: clamp(18px, 2.3vw, 24px);
    font-weight: 700;
  }

  .coc-btn, .coc-copy {
    min-height: 34px;
    padding: 5px 12px;
    border-radius: 999px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.4);
    background: transparent;
    color: inherit;
    font-size: 11px;
    font-weight: 700;
    cursor: pointer;
  }

  .coc-tabs {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }

  .coc-tab {
    min-height: 36px;
    padding: 6px 14px;
    border-radius: 999px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.3);
    background: transparent;
    color: inherit;
    font-size: 11.5px;
    font-weight: 600;
    cursor: pointer;
    opacity: 0.76;
    transition: transform 0.15s ease, opacity 0.15s ease;
  }

  .coc-tab:hover, .coc-tab.active {
    opacity: 1;
    transform: translateY(-1px);
  }

  .coc-tab.active { border-color: rgb(var(--pal-00e5ff)); background: rgb(var(--pal-00e5ff) / 0.14); }
  .coc-tab.proof { border-color: rgb(var(--pal-3df08a)); background: rgb(var(--pal-3df08a) / 0.14); }
  .coc-tab.conj { border-color: rgb(var(--pal-f59e0b)); background: rgb(var(--pal-f59e0b) / 0.14); }

  .coc-stage {
    display: grid;
    grid-template-columns: minmax(260px, 1fr) minmax(280px, 1.15fr);
    gap: 18px;
    align-items: center;
  }

  @media (max-width: 860px) {
    .coc-stage {
      grid-template-columns: 1fr;
    }
  }

  .coc-canvas-box {
    position: relative;
    width: 100%;
    height: 310px;
    border-radius: 16px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.2);
    background: radial-gradient(circle at center, rgb(var(--pal-00e5ff) / 0.06), transparent 70%);
    overflow: hidden;
  }

  .coc-canvas {
    width: 100%;
    height: 100%;
    display: block;
  }

  .coc-center-readout {
    position: absolute;
    inset: 0;
    display: grid;
    place-content: center;
    justify-items: center;
    gap: 4px;
    pointer-events: none;
    text-align: center;
  }

  .coc-center-readout strong {
    font-size: 17px;
    font-weight: 700;
    text-shadow: 0 2px 12px rgb(var(--pal-000000) / 0.45);
  }

  .coc-center-readout small {
    font-size: 10.5px;
    opacity: 0.85;
  }

  .coc-badge {
    font-size: 9.5px;
    font-weight: 700;
    letter-spacing: 0.1em;
    padding: 2px 7px;
    border-radius: 999px;
    border: 1px solid currentColor;
  }

  .coc-proof { color: rgb(var(--pal-3df08a)); }
  .coc-conj { color: rgb(var(--pal-f59e0b)); }
  .coc-acct { color: rgb(var(--pal-00e5ff)); }

  :global([data-theme="light"]) .coc-proof { color: rgb(var(--pal-15803d)); }
  :global([data-theme="light"]) .coc-acct { color: rgb(var(--pal-0369a1)); }

  .coc-hud {
    display: grid;
    gap: 12px;
  }

  .coc-hud-id {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    font-size: 12px;
  }

  .coc-hash {
    font-weight: 700;
    letter-spacing: 0.08em;
  }

  .coc-metrics {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 10px;
  }

  .coc-metrics > div {
    display: grid;
    gap: 3px;
    padding: 10px 12px;
    border-radius: 10px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.22);
    background: rgb(var(--pal-94a3b8) / 0.05);
  }

  .coc-metrics span {
    font-size: 10px;
    letter-spacing: 0.08em;
    opacity: 0.72;
    text-transform: uppercase;
  }

  .coc-metrics strong {
    font-size: 14px;
    font-weight: 700;
  }

  .coc-poly {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    padding: 10px 12px;
    border-radius: 10px;
    border: 1px dashed rgb(var(--pal-94a3b8) / 0.35);
    font-size: 11px;
  }

  .coc-poly-label {
    display: block;
    font-size: 9.5px;
    opacity: 0.7;
    margin-bottom: 3px;
  }

  .coc-status-bar {
    display: grid;
    gap: 2px;
    padding: 9px 12px;
    border-radius: 10px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.22);
    font-size: 11.5px;
  }

  .coc-status-bar small {
    font-size: 10.5px;
    opacity: 0.75;
  }

  .coc-strides {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 5px;
    font-size: 10px;
    opacity: 0.85;
  }

  .coc-stride-chip {
    padding: 2px 6px;
    border-radius: 4px;
    border: 1px solid rgb(var(--pal-00e5ff) / 0.35);
    background: rgb(var(--pal-00e5ff) / 0.08);
  }

  /* 7-Node Silicon Pipeline Bus */
  .coc-pipe {
    display: grid;
    gap: 8px;
    padding-top: 8px;
    border-top: 1px solid rgb(var(--pal-94a3b8) / 0.18);
  }

  .coc-pipe-label {
    font-size: 10px;
    letter-spacing: 0.12em;
    opacity: 0.76;
    font-weight: 700;
  }

  .coc-pipe-track {
    display: grid;
    grid-template-columns: repeat(7, minmax(0, 1fr));
    gap: 8px;
  }

  @media (max-width: 960px) {
    .coc-pipe-track {
      grid-template-columns: repeat(auto-fit, minmax(115px, 1fr));
    }
  }

  .coc-pipe-node {
    display: grid;
    gap: 2px;
    padding: 8px 9px;
    border-radius: 9px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.22);
    background: rgb(var(--pal-94a3b8) / 0.04);
    font-size: 10px;
    opacity: 0.65;
    transition: opacity 0.25s ease, border-color 0.25s ease, transform 0.25s ease;
  }

  .coc-pipe-node.done {
    opacity: 0.88;
    border-color: rgb(var(--pal-3df08a) / 0.45);
  }

  .coc-pipe-node.lit {
    opacity: 1;
    transform: translateY(-2px);
    border-color: rgb(var(--pal-00e5ff));
    box-shadow: 0 0 18px rgb(var(--pal-00e5ff) / 0.25);
  }

  .coc-pipe-dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: rgb(var(--pal-94a3b8));
  }

  .coc-pipe-node.done .coc-pipe-dot { background: rgb(var(--pal-3df08a)); }
  .coc-pipe-node.lit .coc-pipe-dot { background: rgb(var(--pal-00e5ff)); }

  .coc-pipe-node strong {
    font-size: 10px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .coc-pipe-node small {
    font-size: 9px;
    opacity: 0.7;
  }
</style>
