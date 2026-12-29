<script lang="ts">
  import { onMount } from "svelte";
  import type { AuthorityStateResponse } from "../lib/api";
  import { SECTOR_PROFILES } from "../lib/consoleRoutes";
  import { consoleState } from "../lib/suiteState.svelte";

  let {
    authority = null,
    policy = null,
  }: {
    authority?: AuthorityStateResponse | null;
    policy?: Record<string, unknown> | null;
  } = $props();

  let motionPaused = $state(false);
  let reducedMotion = $state(false);
  let canvasEl = $state<HTMLCanvasElement | null>(null);

  const unlocked = $derived(authority?.status === "AVAILABLE");
  const activeSector = $derived(
    SECTOR_PROFILES.find((sector) => sector.id === consoleState.sector) ?? SECTOR_PROFILES[0]
  );
  const policyKeyCount = $derived(policy ? Object.keys(policy).length : 0);

  const custodyPath = $derived.by(() => [
    { label: "AUTHORITY GATE", value: authority?.status || "LOCKED", active: unlocked },
    { label: "POLICY RECORD", value: policyKeyCount > 0 ? policyKeyCount + " LIVE FIELDS" : "PENDING", active: policyKeyCount > 0 },
    { label: "CUSTODY BACKEND", value: authority?.custody_backend || "LOCKED", active: Boolean(authority?.custody_backend) },
    { label: "ENFORCEMENT MODE", value: authority?.enforcement_mode || "BEARER REQUIRED", active: Boolean(authority?.enforcement_mode) },
  ]);

  function toggleMotion(): void {
    motionPaused = !motionPaused;
  }

  function readTokenRgb(name: string, fallback: string): string {
    if (typeof window === "undefined") return fallback;
    const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    return v ? v.replace(/\s+/g, ", ") : fallback;
  }

  interface Vec3 {
    x: number;
    y: number;
    z: number;
  }

  function rotX(v: Vec3, a: number): Vec3 {
    const c = Math.cos(a);
    const s = Math.sin(a);
    return { x: v.x, y: v.y * c - v.z * s, z: v.y * s + v.z * c };
  }

  function rotY(v: Vec3, a: number): Vec3 {
    const c = Math.cos(a);
    const s = Math.sin(a);
    return { x: v.x * c + v.z * s, y: v.y, z: -v.x * s + v.z * c };
  }

  function rotZ(v: Vec3, a: number): Vec3 {
    const c = Math.cos(a);
    const s = Math.sin(a);
    return { x: v.x * c - v.y * s, y: v.x * s + v.y * c, z: v.z };
  }

  onMount(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    reducedMotion = mq.matches;
    const onMq = (e: MediaQueryListEvent) => {
      reducedMotion = e.matches;
    };
    mq.addEventListener("change", onMq);

    const canvasRaw = canvasEl;
    if (!canvasRaw) return () => mq.removeEventListener("change", onMq);
    const ctxRaw = canvasRaw.getContext("2d");
    if (!ctxRaw) return () => mq.removeEventListener("change", onMq);
    const canvas: HTMLCanvasElement = canvasRaw;
    const ctx: CanvasRenderingContext2D = ctxRaw;

    let raf = 0;
    let t = 0;
    let width = 340;
    let height = 300;
    let pointerX = 0;
    let pointerY = 0;
    let targetPX = 0;
    let targetPY = 0;

    function resize() {
      const rect = canvas.getBoundingClientRect();
      if (!rect.width || !rect.height) return;
      width = rect.width;
      height = rect.height;
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.round(width * dpr);
      canvas.height = Math.round(height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }

    function onMove(e: PointerEvent) {
      const rect = canvas.getBoundingClientRect();
      targetPX = ((e.clientX - rect.left) / Math.max(1, rect.width) - 0.5) * 0.45;
      targetPY = ((e.clientY - rect.top) / Math.max(1, rect.height) - 0.5) * 0.35;
    }

    function onLeave() {
      targetPX = 0;
      targetPY = 0;
    }

    canvas.addEventListener("pointermove", onMove);
    canvas.addEventListener("pointerleave", onLeave);

    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(canvas);

    function project(v: Vec3, fov = 420) {
      const scale = fov / (fov + v.z + 180);
      return {
        x: width * 0.5 + v.x * scale,
        y: height * 0.5 + v.y * scale,
        scale,
        z: v.z,
      };
    }

    // Core octahedron vertices & edges
    const octVerts: Vec3[] = [
      { x: 0, y: -36, z: 0 },
      { x: 32, y: 0, z: 0 },
      { x: 0, y: 0, z: 32 },
      { x: -32, y: 0, z: 0 },
      { x: 0, y: 0, z: -32 },
      { x: 0, y: 36, z: 0 },
    ];
    const octEdges: [number, number][] = [
      [0, 1], [0, 2], [0, 3], [0, 4],
      [5, 1], [5, 2], [5, 3], [5, 4],
      [1, 2], [2, 3], [3, 4], [4, 1],
    ];

    function renderFrame(step: boolean) {
      if (step) {
        t += 0.012;
      }
      pointerX += (targetPX - pointerX) * 0.08;
      pointerY += (targetPY - pointerY) * 0.08;

      const isLight = document.documentElement.getAttribute("data-theme") === "light";
      const emerald = readTokenRgb("--pal-3df08a", "61, 240, 138");
      const amber = readTokenRgb("--pal-f59e0b", "245, 158, 11");
      const cyan = readTokenRgb("--pal-00e5ff", "0, 229, 255");
      const slate = readTokenRgb("--pal-94a3b8", "148, 163, 184");

      const coreRgb = unlocked ? emerald : amber;
      const accentRgb = unlocked ? cyan : amber;

      ctx.clearRect(0, 0, width, height);

      const cx = width * 0.5;
      const cy = height * 0.5;
      const baseR = Math.min(width, height) * 0.37;

      // Atmospheric radial halo
      const halo = ctx.createRadialGradient(cx, cy, 4, cx, cy, baseR * 1.4);
      halo.addColorStop(0, `rgba(${coreRgb}, ${isLight ? 0.2 : 0.26})`);
      halo.addColorStop(0.55, `rgba(${accentRgb}, ${isLight ? 0.05 : 0.08})`);
      halo.addColorStop(1, `rgba(${coreRgb}, 0)`);
      ctx.fillStyle = halo;
      ctx.fillRect(0, 0, width, height);

      // Subtle architectural crosshairs
      ctx.strokeStyle = `rgba(${slate}, ${isLight ? 0.14 : 0.09})`;
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(cx - baseR * 1.25, cy);
      ctx.lineTo(cx + baseR * 1.25, cy);
      ctx.moveTo(cx, cy - baseR * 1.15);
      ctx.lineTo(cx, cy + baseR * 1.15);
      ctx.stroke();

      // 3 tilted 3D gyroscope rings
      const rings = [
        { r: baseR * 1.0, tiltX: 0.92 + pointerY, tiltY: t * 0.48 + pointerX, tiltZ: 0.15, lw: 1.5, a: 0.62, rgb: accentRgb },
        { r: baseR * 0.84, tiltX: -0.58 + pointerY, tiltY: -t * 0.34 + pointerX, tiltZ: 0.72, lw: 1.25, a: 0.52, rgb: coreRgb },
        { r: baseR * 0.68, tiltX: 0.28 + pointerY, tiltY: t * 0.62 + pointerX, tiltZ: -0.95, lw: 1.1, a: 0.42, rgb: accentRgb },
      ];

      const quorumNodes: { x: number; y: number; z: number; scale: number; ringIdx: number }[] = [];

      rings.forEach((ring, rIdx) => {
        const segs = 72;
        for (let i = 0; i < segs; i++) {
          const a0 = (i / segs) * Math.PI * 2;
          const a1 = ((i + 1) / segs) * Math.PI * 2;
          let p0: Vec3 = { x: Math.cos(a0) * ring.r, y: Math.sin(a0) * ring.r, z: 0 };
          let p1: Vec3 = { x: Math.cos(a1) * ring.r, y: Math.sin(a1) * ring.r, z: 0 };

          p0 = rotZ(rotY(rotX(p0, ring.tiltX), ring.tiltY), ring.tiltZ);
          p1 = rotZ(rotY(rotX(p1, ring.tiltX), ring.tiltY), ring.tiltZ);

          const pr0 = project(p0);
          const pr1 = project(p1);
          const depthAlpha = Math.max(0.14, Math.min(1, 0.55 - (pr0.z + pr1.z) / (baseR * 3.8)));

          ctx.beginPath();
          ctx.moveTo(pr0.x, pr0.y);
          ctx.lineTo(pr1.x, pr1.y);
          ctx.strokeStyle = `rgba(${ring.rgb}, ${depthAlpha * ring.a})`;
          ctx.lineWidth = ring.lw * (0.7 + pr0.scale * 0.45);
          ctx.stroke();
        }

        // 2 orbiting quorum nodes per ring
        for (let n = 0; n < 2; n++) {
          const ang = t * (rIdx % 2 === 0 ? 1.1 : -0.85) + n * Math.PI + rIdx * 1.05;
          let np: Vec3 = { x: Math.cos(ang) * ring.r, y: Math.sin(ang) * ring.r, z: 0 };
          np = rotZ(rotY(rotX(np, ring.tiltX), ring.tiltY), ring.tiltZ);
          const pr = project(np);
          quorumNodes.push({ ...pr, ringIdx: rIdx });
        }
      });

      // Lattice filaments connecting quorum nodes to each other & core
      for (let i = 0; i < quorumNodes.length; i++) {
        const a = quorumNodes[i];
        const b = quorumNodes[(i + 1) % quorumNodes.length];
        ctx.beginPath();
        ctx.moveTo(a.x, a.y);
        ctx.lineTo(b.x, b.y);
        ctx.strokeStyle = `rgba(${coreRgb}, ${isLight ? 0.24 : 0.18})`;
        ctx.lineWidth = 1;
        ctx.stroke();

        // Tether from node to central core
        ctx.beginPath();
        ctx.moveTo(a.x, a.y);
        ctx.lineTo(cx, cy);
        ctx.strokeStyle = `rgba(${accentRgb}, ${isLight ? 0.22 : 0.16})`;
        ctx.lineWidth = 0.9;
        ctx.stroke();
      }

      // Draw central 3D rotating octahedron seal
      const pulse = 1 + Math.sin(t * 2.8) * 0.055;
      const coreProj = octVerts.map((v) => {
        const scaled = { x: v.x * pulse, y: v.y * pulse, z: v.z * pulse };
        return project(rotX(rotY(scaled, t * 0.95 + pointerX * 1.6), 0.35 + pointerY * 1.4));
      });

      ctx.shadowColor = `rgba(${coreRgb}, 0.8)`;
      ctx.shadowBlur = 12;
      for (const [i0, i1] of octEdges) {
        const p0 = coreProj[i0];
        const p1 = coreProj[i1];
        const depth = Math.max(0.28, Math.min(1, 0.72 - (p0.z + p1.z) / 140));
        ctx.beginPath();
        ctx.moveTo(p0.x, p0.y);
        ctx.lineTo(p1.x, p1.y);
        ctx.strokeStyle = `rgba(${coreRgb}, ${depth})`;
        ctx.lineWidth = 1.6;
        ctx.stroke();
      }
      ctx.shadowBlur = 0;

      // Inner luminous singularity point
      ctx.beginPath();
      ctx.arc(cx, cy, unlocked ? 6.5 : 5.5, 0, Math.PI * 2);
      ctx.fillStyle = `rgba(${coreRgb}, 0.95)`;
      ctx.shadowColor = `rgba(${coreRgb}, 0.9)`;
      ctx.shadowBlur = 16;
      ctx.fill();
      ctx.shadowBlur = 0;

      // Draw quorum nodes sorted by depth
      quorumNodes.sort((a, b) => b.z - a.z);
      for (const n of quorumNodes) {
        const r = Math.max(2.6, 4.4 * n.scale);
        ctx.beginPath();
        ctx.arc(n.x, n.y, r + 3, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(${coreRgb}, 0.16)`;
        ctx.fill();

        ctx.beginPath();
        ctx.arc(n.x, n.y, r, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(${n.ringIdx === 1 ? coreRgb : accentRgb}, 0.95)`;
        ctx.shadowColor = `rgba(${coreRgb}, 0.75)`;
        ctx.shadowBlur = 8;
        ctx.fill();
        ctx.shadowBlur = 0;
      }
    }

    function loop() {
      const shouldStep = !motionPaused && !reducedMotion;
      renderFrame(shouldStep);
      raf = requestAnimationFrame(loop);
    }

    renderFrame(false);
    raf = requestAnimationFrame(loop);

    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
      canvas.removeEventListener("pointermove", onMove);
      canvas.removeEventListener("pointerleave", onLeave);
      mq.removeEventListener("change", onMq);
    };
  });
</script>

<section
  class="mvv-card hud-panel holo-card glass-2 edge-hl"
  class:proof={unlocked}
  class:amber={!unlocked}
  class:motion-paused={motionPaused}
  aria-label="Institutional custody lattice visualization"
>
  <header class="mvv-head">
    <div class="mvv-heading">
      <div class="micro">ACTIVE CUSTODY &amp; GOVERNANCE TOPOLOGY</div>
      <h2 class="hud-title font-display">{activeSector.label.toUpperCase()}</h2>
      <p class="mvv-scope">{activeSector.scope}</p>
    </div>
    <div class="mvv-actions">
      <span class="badge mono" class:badge-intel={unlocked} class:badge-amber={!unlocked}>
        {unlocked ? "AUTHORITY LIVE" : "FAIL-CLOSED CUSTODY"}
      </span>
      <button class="mvv-motion mono" type="button" onclick={toggleMotion} aria-pressed={motionPaused}>
        {motionPaused ? "RESUME MOTION" : "PAUSE MOTION"}
      </button>
    </div>
  </header>

  <div class="mvv-layout">
    <div class="mvv-orrery-shell" data-unlocked={unlocked ? "1" : "0"}>
      <canvas
        bind:this={canvasEl}
        class="mvv-canvas"
        aria-label="3D sovereign authority lattice showing rotating custody rings and quorum nodes"
      ></canvas>
      <div class="mvv-plate mono">
        <strong class:live={unlocked}>{unlocked ? "UNLOCKED" : "SEALED"}</strong>
        <span>{unlocked ? "QUORUM VERIFIED · LIVE" : "FAIL-CLOSED · BEARER REQUIRED"}</span>
      </div>
    </div>

    <div class="mvv-path" aria-label="Live governance custody path">
      <div class="micro">CUSTODY VERIFICATION PATH</div>
      <div class="mvv-steps">
        {#each custodyPath as step, idx}
          <article class="mvv-step mono" class:active={step.active}>
            <span class="mvv-step-idx">0{idx + 1}</span>
            <div class="mvv-step-copy">
              <strong>{step.label}</strong>
              <small>{step.value}</small>
            </div>
            <i class="mvv-dot" class:on={step.active} aria-hidden="true"></i>
          </article>
        {/each}
      </div>
    </div>
  </div>
</section>

<style>
  .mvv-card {
    position: relative;
    padding: 1.15rem 1.25rem;
    display: flex;
    flex-direction: column;
    gap: 1rem;
    min-width: 0;
  }

  .mvv-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: flex-start;
    gap: 10px;
  }

  .mvv-scope {
    margin: 4px 0 0;
    font-size: 12.5px;
    opacity: 0.82;
    max-width: 58ch;
  }

  .mvv-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
  }

  .mvv-motion {
    min-height: 32px;
    padding: 0.36rem 0.65rem;
    color: var(--ink-dim);
    background: rgb(var(--pal-05070c) / 0.62);
    border: 1px solid rgb(var(--pal-94a3b8) / 0.32);
    border-radius: 6px;
    cursor: pointer;
    font-size: 10px;
    letter-spacing: 0.08em;
  }

  :global([data-theme="light"]) .mvv-motion {
    background: rgb(var(--pal-ffffff));
    color: rgb(var(--pal-0f172a));
  }

  .mvv-layout {
    display: grid;
    grid-template-columns: minmax(260px, 1.15fr) minmax(240px, 1fr);
    gap: 14px;
    align-items: stretch;
  }

  .mvv-orrery-shell {
    position: relative;
    display: grid;
    gap: 8px;
    padding: 10px;
    border-radius: 12px;
    border: 1px solid rgb(var(--pal-f59e0b) / 0.35);
    background: rgb(var(--pal-05070c) / 0.88);
    overflow: hidden;
  }

  .mvv-orrery-shell[data-unlocked="1"] {
    border-color: rgb(var(--pal-3df08a) / 0.42);
  }

  :global([data-theme="light"]) .mvv-orrery-shell {
    background: rgb(var(--pal-ffffff) / 0.96);
    border-color: rgb(var(--pal-0f172a) / 0.16);
  }

  .mvv-canvas {
    width: 100%;
    height: 270px;
    display: block;
    cursor: crosshair;
  }

  .mvv-plate {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 7px 10px;
    border-radius: 7px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.24);
    font-size: 10.5px;
    letter-spacing: 0.08em;
  }

  .mvv-plate strong {
    color: rgb(var(--pal-f59e0b));
  }

  .mvv-plate strong.live {
    color: rgb(var(--pal-3df08a));
  }

  .mvv-plate span {
    opacity: 0.78;
    font-size: 9.5px;
  }

  .mvv-path {
    display: flex;
    flex-direction: column;
    gap: 10px;
    justify-content: center;
  }

  .mvv-steps {
    display: grid;
    gap: 9px;
  }

  .mvv-step {
    display: grid;
    grid-template-columns: auto 1fr auto;
    align-items: center;
    gap: 12px;
    padding: 11px 13px;
    border-radius: 10px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.22);
    background: rgb(var(--pal-94a3b8) / 0.04);
  }

  .mvv-step.active {
    border-color: rgb(var(--pal-3df08a) / 0.45);
    background: rgb(var(--pal-3df08a) / 0.06);
  }

  .mvv-step-idx {
    font-size: 10px;
    opacity: 0.6;
    font-weight: 700;
  }

  .mvv-step-copy {
    display: grid;
    gap: 2px;
  }

  .mvv-step-copy strong {
    font-size: 11px;
    letter-spacing: 0.06em;
  }

  .mvv-step-copy small {
    font-size: 10.5px;
    opacity: 0.78;
  }

  .mvv-dot {
    width: 8px;
    height: 8px;
    border-radius: 999px;
    background: rgb(var(--pal-f59e0b) / 0.65);
  }

  .mvv-dot.on {
    background: rgb(var(--pal-3df08a));
    box-shadow: 0 0 8px rgb(var(--pal-3df08a) / 0.8);
  }

  @media (max-width: 860px) {
    .mvv-layout {
      grid-template-columns: 1fr;
    }
  }
</style>
