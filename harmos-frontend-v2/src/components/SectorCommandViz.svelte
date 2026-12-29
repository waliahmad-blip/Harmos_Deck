<script lang="ts">
  import { onMount } from "svelte";
  import bankingCfg from "../lib/sectors/banking.json";
  import enterpriseCfg from "../lib/sectors/enterprise.json";
  import governmentCfg from "../lib/sectors/government.json";
  import defenseCfg from "../lib/sectors/defense.json";

  type SectorId = "banking" | "enterprise" | "government" | "defense";
  type SectorConfig = {
    id: string;
    name: string;
    shortName: string;
    status: string;
    trigger: string | null;
    mode: string;
    paletteSlot: string;
    headline: string;
    summary: string;
    connector: string;
    metricsLabel: string[];
  };

  const REGISTRY: Record<SectorId, SectorConfig> = {
    banking: bankingCfg,
    enterprise: enterpriseCfg,
    government: governmentCfg,
    defense: defenseCfg,
  };

  let {
    sector = "banking",
    height = 360,
    compact = false,
  }: {
    sector?: SectorId;
    height?: number;
    compact?: boolean;
  } = $props();

  const cfg = $derived(REGISTRY[sector] ?? bankingCfg);
  const isPlanned = $derived(cfg.status === "PLANNED");

  let canvasEl: HTMLCanvasElement | null = null;
  let hostEl: HTMLDivElement | null = null;

  function readRgb(name: string, fallback: [number, number, number]): [number, number, number] {
    if (typeof window === "undefined") return fallback;
    const raw = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    if (!raw) return fallback;
    const parts = raw.split(/[\s,/]+/).map(Number).filter((n) => Number.isFinite(n));
    return parts.length >= 3 ? [parts[0], parts[1], parts[2]] : fallback;
  }

  function rgba(rgb: [number, number, number], a: number): string {
    return `rgba(${rgb[0]}, ${rgb[1]}, ${rgb[2]}, ${a})`;
  }

  onMount(() => {
    const canvas = canvasEl;
    const host = hostEl;
    if (!canvas || !host) return;
    const rawCtx = canvas.getContext("2d");
    if (!rawCtx) return;
    const ctx: CanvasRenderingContext2D = rawCtx;

    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    let reduced = mq.matches;
    let rafId = 0;
    let width = 640;
    let h = height;
    let t = 0;
    let mx = 0;
    let my = 0;
    let tx = 0;
    let ty = 0;
    let pulseT = 0;

    // Seeded deterministic particle streams for the Banking Settlement Manifold
    const streams = Array.from({ length: 46 }, (_, i) => ({
      phase: (i / 46) * Math.PI * 2,
      lane: ((i % 7) - 3) * 0.24,
      speed: 0.42 + (i % 5) * 0.11,
      progress: (i * 0.173) % 1,
      amp: 14 + (i % 4) * 9,
    }));

    const shocks: Array<{ r: number; a: number }> = [];

    const resize = () => {
      const rect = host.getBoundingClientRect();
      width = Math.max(260, Math.floor(rect.width));
      h = Math.max(220, Math.floor(height));
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(h * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };

    const onPointerMove = (e: PointerEvent) => {
      const r = host.getBoundingClientRect();
      tx = ((e.clientX - r.left) / Math.max(1, r.width) - 0.5) * 2;
      ty = ((e.clientY - r.top) / Math.max(1, r.height) - 0.5) * 2;
    };
    const onPointerLeave = () => {
      tx = 0;
      ty = 0;
    };
    const onMq = () => {
      reduced = mq.matches;
      if (reduced) {
        if (rafId) cancelAnimationFrame(rafId);
        rafId = 0;
        drawFrame(0);
      } else if (!rafId) {
        rafId = requestAnimationFrame(loop);
      }
    };

    function drawBackgroundGrid(
      ink: [number, number, number],
      primary: [number, number, number],
    ) {
      ctx.clearRect(0, 0, width, h);
      const cx = width * 0.5 + mx * 18;
      const cy = h * 0.5 + my * 12;

      // Deep volumetric radial bloom
      const grad = ctx.createRadialGradient(cx, cy, 12, cx, cy, Math.max(width, h) * 0.62);
      grad.addColorStop(0, rgba(primary, isPlanned ? 0.14 : 0.22));
      grad.addColorStop(0.45, rgba(primary, 0.05));
      grad.addColorStop(1, rgba(primary, 0));
      ctx.fillStyle = grad;
      ctx.fillRect(0, 0, width, h);

      // Subtle horizon reticle grid
      ctx.strokeStyle = rgba(ink, 0.055);
      ctx.lineWidth = 1;
      const step = 36;
      for (let x = ((mx * 10) % step); x < width; x += step) {
        ctx.beginPath();
        ctx.moveTo(x, 0);
        ctx.lineTo(x, h);
        ctx.stroke();
      }
      for (let y = ((my * 8) % step); y < h; y += step) {
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(width, y);
        ctx.stroke();
      }
    }

    function drawBankingManifold(
      primary: [number, number, number],
      ok: [number, number, number],
      ink: [number, number, number],
    ) {
      const cx = width * 0.5 + mx * 16;
      const cy = h * 0.52 + my * 10;

      // Flowing perspective filaments converging through the central prism gate
      for (let i = 0; i < streams.length; i++) {
        const s = streams[i];
        const p = reduced ? s.progress : (s.progress + t * s.speed * 0.28) % 1;
        const x = width * (0.04 + p * 0.92);
        const distFromGate = Math.abs(p - 0.5);
        const pinch = Math.max(0.16, Math.min(1, distFromGate * 2.2));
        const wave = Math.sin(p * Math.PI * 3 + t * 1.4 + s.phase) * s.amp * pinch;
        const y = cy + s.lane * h * 0.85 * pinch + wave;
        const tailX = x - 44;
        const tailDist = Math.abs(p - 0.05 - 0.5);
        const tailPinch = Math.max(0.16, Math.min(1, tailDist * 2.2));
        const tailY =
          cy +
          s.lane * h * 0.85 * tailPinch +
          Math.sin((p - 0.05) * Math.PI * 3 + t * 1.4 + s.phase) * s.amp * tailPinch;

        const isSealed = p >= 0.5;
        const color = isSealed ? ok : primary;
        const g = ctx.createLinearGradient(tailX, tailY, x, y);
        g.addColorStop(0, rgba(color, 0));
        g.addColorStop(1, rgba(color, 0.85));
        ctx.strokeStyle = g;
        ctx.lineWidth = isSealed ? 1.8 : 1.3;
        ctx.beginPath();
        ctx.moveTo(tailX, tailY);
        ctx.lineTo(x, y);
        ctx.stroke();

        // Luminous head packet
        ctx.fillStyle = rgba(color, 0.95);
        ctx.beginPath();
        ctx.arc(x, y, isSealed ? 2.4 : 1.8, 0, Math.PI * 2);
        ctx.fill();
      }

      // Central 3D holographic prism gate rings
      for (let k = 0; k < 3; k++) {
        const rx = 26 + k * 20;
        const ry = 76 + k * 26;
        const rot = t * (0.38 - k * 0.09) + k * 0.8;
        ctx.save();
        ctx.translate(cx, cy);
        ctx.rotate(Math.sin(rot) * 0.14 + mx * 0.08);
        ctx.strokeStyle = rgba(k === 0 ? ok : primary, 0.65 - k * 0.16);
        ctx.lineWidth = k === 0 ? 2 : 1.2;
        ctx.beginPath();
        ctx.ellipse(0, 0, rx, ry, 0, 0, Math.PI * 2);
        ctx.stroke();
        ctx.restore();
      }

      // Core optical diamond lens
      ctx.save();
      ctx.translate(cx, cy);
      const pulse = 1 + Math.sin(t * 2.6) * 0.08;
      ctx.scale(pulse, pulse);
      ctx.rotate(Math.PI / 4 + Math.sin(t * 0.7) * 0.06);
      ctx.strokeStyle = rgba(ok, 0.9);
      ctx.fillStyle = rgba(primary, 0.22);
      ctx.lineWidth = 1.6;
      ctx.beginPath();
      ctx.rect(-14, -14, 28, 28);
      ctx.fill();
      ctx.stroke();
      ctx.restore();

      // Specular seal shockwaves
      if (!reduced) {
        pulseT += 0.016;
        if (pulseT > 1.35) {
          pulseT = 0;
          shocks.push({ r: 16, a: 0.75 });
        }
      }
      for (let i = shocks.length - 1; i >= 0; i--) {
        const sh = shocks[i];
        sh.r += 2.2;
        sh.a -= 0.012;
        if (sh.a <= 0) {
          shocks.splice(i, 1);
          continue;
        }
        ctx.strokeStyle = rgba(ok, sh.a);
        ctx.lineWidth = 1.4;
        ctx.beginPath();
        ctx.ellipse(cx, cy, sh.r * 0.55, sh.r, 0, 0, Math.PI * 2);
        ctx.stroke();
      }

      // Crisp horizon anchor line
      ctx.strokeStyle = rgba(ink, 0.14);
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(width * 0.08, cy);
      ctx.lineTo(width * 0.92, cy);
      ctx.stroke();
    }

    function drawEnterpriseLattice(
      primary: [number, number, number],
      ink: [number, number, number],
    ) {
      const cols = 11;
      const rows = 5;
      const gapX = width / (cols + 1);
      const gapY = h / (rows + 1.4);
      for (let r = 0; r < rows; r++) {
        for (let c = 0; c < cols; c++) {
          const offset = r % 2 === 0 ? 0 : gapX * 0.5;
          const x = gapX * (c + 0.8) + offset + mx * (r - 2) * 3;
          const y = gapY * (r + 1.1) + my * (c - 5) * 1.4;
          const wave = Math.sin(t * 1.2 + c * 0.55 + r * 0.8);
          const alpha = 0.18 + Math.max(0, wave) * 0.45;
          ctx.strokeStyle = rgba(primary, alpha * 0.65);
          ctx.fillStyle = rgba(primary, alpha * 0.42);
          ctx.lineWidth = 1;
          ctx.beginPath();
          for (let k = 0; k < 6; k++) {
            const ang = (Math.PI / 3) * k + Math.PI / 6;
            const px = x + Math.cos(ang) * 13;
            const py = y + Math.sin(ang) * 13;
            if (k === 0) ctx.moveTo(px, py);
            else ctx.lineTo(px, py);
          }
          ctx.closePath();
          ctx.fill();
          ctx.stroke();

          if (c < cols - 1) {
            ctx.strokeStyle = rgba(ink, 0.08);
            ctx.beginPath();
            ctx.moveTo(x, y);
            ctx.lineTo(x + gapX, y);
            ctx.stroke();
          }
        }
      }
    }

    function drawGovernmentInterferometer(
      primary: [number, number, number],
      ok: [number, number, number],
    ) {
      const cy = h * 0.5 + my * 8;
      const offset = 68 + Math.sin(t * 0.55) * 6;
      const ax = width * 0.5 - offset + mx * 12;
      const bx = width * 0.5 + offset + mx * 12;
      for (let k = 1; k <= 5; k++) {
        const r = k * 24 + (reduced ? 0 : ((t * 18) % 24));
        const fade = Math.max(0, 1 - r / 145);
        ctx.strokeStyle = rgba(primary, fade * 0.65);
        ctx.lineWidth = 1.4;
        ctx.beginPath();
        ctx.arc(ax, cy, r, 0, Math.PI * 2);
        ctx.stroke();

        ctx.strokeStyle = rgba(ok, fade * 0.65);
        ctx.beginPath();
        ctx.arc(bx, cy, r, 0, Math.PI * 2);
        ctx.stroke();
      }
      // Two root nuclei
      for (const [x, col] of [
        [ax, primary],
        [bx, ok],
      ] as Array<[number, [number, number, number]]>) {
        ctx.fillStyle = rgba(col, 0.9);
        ctx.beginPath();
        ctx.arc(x, cy, 4.5, 0, Math.PI * 2);
        ctx.fill();
      }
    }

    function drawDefensePolyhedron(
      primary: [number, number, number],
      ink: [number, number, number],
    ) {
      const cx = width * 0.5 + mx * 14;
      const cy = h * 0.5 + my * 10;
      const rad = Math.min(width, h) * 0.31;
      const phi = t * 0.35 + mx * 0.5;
      const theta = t * 0.22 + my * 0.4;

      const pts: Array<[number, number, number]> = [];
      for (let i = 0; i < 12; i++) {
        const y = 1 - (i / 11) * 2;
        const rr = Math.sqrt(Math.max(0, 1 - y * y));
        const ang = i * 2.39996;
        pts.push([Math.cos(ang) * rr, y, Math.sin(ang) * rr]);
      }

      const proj = pts.map(([x, y, z]) => {
        const x1 = x * Math.cos(phi) - z * Math.sin(phi);
        const z1 = x * Math.sin(phi) + z * Math.cos(phi);
        const y2 = y * Math.cos(theta) - z1 * Math.sin(theta);
        const z2 = y * Math.sin(theta) + z1 * Math.cos(theta);
        const scale = 1.6 / (2.6 - z2);
        return { x: cx + x1 * rad * scale, y: cy + y2 * rad * scale, z: z2 };
      });

      for (let i = 0; i < proj.length; i++) {
        for (let j = i + 1; j < proj.length; j++) {
          const dx = proj[i].x - proj[j].x;
          const dy = proj[i].y - proj[j].y;
          const d = Math.hypot(dx, dy);
          if (d < rad * 1.15) {
            ctx.strokeStyle = rgba(primary, 0.22 + (1 - d / (rad * 1.15)) * 0.3);
            ctx.lineWidth = 1;
            ctx.beginPath();
            ctx.moveTo(proj[i].x, proj[i].y);
            ctx.lineTo(proj[j].x, proj[j].y);
            ctx.stroke();
          }
        }
      }

      for (const p of proj) {
        ctx.fillStyle = rgba(ink, 0.55 + p.z * 0.3);
        ctx.beginPath();
        ctx.arc(p.x, p.y, 2.4 + p.z * 0.8, 0, Math.PI * 2);
        ctx.fill();
      }
    }

    function drawFrame(dt: number) {
      t += dt;
      mx += (tx - mx) * 0.08;
      my += (ty - my) * 0.08;

      const ink = readRgb("--pal-ink", [226, 232, 240]);
      const ok = readRgb("--pal-ok", [52, 211, 153]);
      const accent = readRgb("--pal-accent", [56, 189, 248]);
      const amber = readRgb("--pal-amber", [245, 158, 11]);
      const info = readRgb("--pal-info", [129, 140, 248]);

      const primary =
        cfg.paletteSlot === "ok"
          ? ok
          : cfg.paletteSlot === "amber"
            ? amber
            : cfg.paletteSlot === "info"
              ? info
              : accent;

      drawBackgroundGrid(ink, primary);

      if (cfg.mode === "manifold") drawBankingManifold(primary, ok, ink);
      else if (cfg.mode === "lattice") drawEnterpriseLattice(primary, ink);
      else if (cfg.mode === "interferometer") drawGovernmentInterferometer(primary, ok);
      else drawDefensePolyhedron(primary, ink);
    }

    let last = performance.now();
    const loop = (now: number) => {
      const dt = Math.min(0.05, (now - last) / 1000);
      last = now;
      drawFrame(dt);
      rafId = requestAnimationFrame(loop);
    };

    const ro = new ResizeObserver(resize);
    ro.observe(host);
    host.addEventListener("pointermove", onPointerMove);
    host.addEventListener("pointerleave", onPointerLeave);
    mq.addEventListener?.("change", onMq);
    resize();

    if (reduced) drawFrame(0);
    else rafId = requestAnimationFrame(loop);

    return () => {
      if (rafId) cancelAnimationFrame(rafId);
      ro.disconnect();
      host.removeEventListener("pointermove", onPointerMove);
      host.removeEventListener("pointerleave", onPointerLeave);
      mq.removeEventListener?.("change", onMq);
    };
  });
</script>

<div class="scv-shell" class:planned={isPlanned} class:compact bind:this={hostEl} data-sector={cfg.id}>
  <canvas bind:this={canvasEl} class="scv-canvas" aria-label={cfg.headline}></canvas>

  <div class="scv-overlay">
    <div class="scv-top">
      <span class="scv-badge" class:active={!isPlanned}>
        {cfg.shortName} · {cfg.status}
      </span>
      <span class="scv-connector">{cfg.connector}</span>
    </div>

    <div class="scv-bottom">
      <h3 class="scv-title">{cfg.headline}</h3>
      {#if isPlanned && cfg.trigger}
        <p class="scv-trigger">Activation trigger: <strong>{cfg.trigger}</strong></p>
      {:else}
        <p class="scv-summary">{cfg.summary}</p>
      {/if}
      <div class="scv-rail">
        {#each cfg.metricsLabel as lbl}
          <span class="scv-rail-chip">{lbl}</span>
        {/each}
      </div>
    </div>
  </div>
</div>

<style>
  .scv-shell {
    position: relative;
    width: 100%;
    overflow: hidden;
    border-radius: 14px;
    border: 1px solid rgb(var(--pal-ink) / 0.14);
    background: rgb(var(--pal-bg) / 0.72);
    backdrop-filter: blur(12px);
  }
  .scv-shell.planned {
    border-style: dashed;
    border-color: rgb(var(--pal-ink) / 0.22);
  }
  .scv-canvas {
    display: block;
    width: 100%;
    height: auto;
  }
  .scv-overlay {
    position: absolute;
    inset: 0;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    padding: 16px 20px;
    pointer-events: none;
  }
  .scv-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    flex-wrap: wrap;
  }
  .scv-badge {
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.08em;
    padding: 4px 10px;
    border-radius: 999px;
    border: 1px solid rgb(var(--pal-ink) / 0.22);
    background: rgb(var(--pal-bg) / 0.72);
    color: rgb(var(--pal-ink) / 0.78);
  }
  .scv-badge.active {
    border-color: rgb(var(--pal-ok) / 0.55);
    color: rgb(var(--pal-ok));
  }
  .scv-connector {
    font-size: 11px;
    letter-spacing: 0.04em;
    color: rgb(var(--pal-ink) / 0.65);
  }
  .scv-title {
    margin: 0 0 4px;
    font-size: 18px;
    font-weight: 650;
    color: rgb(var(--pal-ink));
    text-wrap: balance;
  }
  .scv-summary,
  .scv-trigger {
    margin: 0 0 10px;
    max-width: 62ch;
    font-size: 13px;
    line-height: 1.45;
    color: rgb(var(--pal-ink) / 0.76);
  }
  .scv-rail {
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
  }
  .scv-rail-chip {
    font-size: 10px;
    letter-spacing: 0.1em;
    padding: 3px 8px;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-ink) / 0.14);
    background: rgb(var(--pal-bg) / 0.58);
    color: rgb(var(--pal-ink) / 0.72);
  }
</style>
