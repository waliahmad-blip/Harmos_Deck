<script lang="ts">
  import { onMount } from "svelte";

  export interface PlaneNode {
    key: string;
    label: string;
    up: boolean;
    status: string;
    detail?: string;
    x: number;
    y: number;
  }

  let {
    planes = [],
    hoveredKey = $bindable<string | null>(null),
  }: {
    planes?: PlaneNode[];
    hoveredKey?: string | null;
  } = $props();

  let canvasEl = $state<HTMLCanvasElement | null>(null);
  let reducedMotion = $state(false);

  function readTokenRgb(name: string, fallback: string): string {
    if (typeof window === "undefined") return fallback;
    const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    return v ? v.replace(/\s+/g, ", ") : fallback;
  }

  interface FramePulse {
    lane: number;
    u: number;
    len: number;
    speed: number;
    dir: 1 | -1;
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
    let time = 0;
    let width = 380;
    let height = 274;

    const frames: FramePulse[] = [];
    for (let i = 0; i < 15; i++) {
      frames.push({
        lane: i % 5,
        u: (i * 0.31) % 1,
        len: 10 + (i % 3) * 8,
        speed: 0.0065 + (i % 4) * 0.0018,
        dir: i % 2 === 0 ? 1 : -1,
      });
    }

    function getLayout(w: number, h: number, count: number) {
      const top = 18;
      const bottom = h - 26;
      const usableH = Math.max(120, bottom - top);
      const gap = 7;
      const laneH = (usableH - gap * Math.max(0, count - 1)) / Math.max(1, count);
      const spineX = 14;
      const spineW = 36;
      const trackX = spineX + spineW + 10;
      const bladeW = 92;
      const bladeX = w - bladeW - 14;
      const trackEnd = bladeX - 8;
      return { top, bottom, gap, laneH, spineX, spineW, trackX, trackEnd, bladeX, bladeW };
    }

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

    function onPointerMove(e: PointerEvent) {
      const rect = canvas.getBoundingClientRect();
      const py = e.clientY - rect.top;
      const L = getLayout(width, height, planes.length);
      let found: string | null = null;
      for (let i = 0; i < planes.length; i++) {
        const ly = L.top + i * (L.laneH + L.gap);
        if (py >= ly && py <= ly + L.laneH) {
          found = planes[i].key;
          break;
        }
      }
      hoveredKey = found;
    }

    function onPointerLeave() {
      hoveredKey = null;
    }

    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(canvas);
    canvas.addEventListener("pointermove", onPointerMove);
    canvas.addEventListener("pointerleave", onPointerLeave);

    function render(step: boolean) {
      if (step) time += 0.032;

      const isLight = document.documentElement.getAttribute("data-theme") === "light";
      const cyan = readTokenRgb("--pal-00e5ff", "0, 229, 255");
      const emerald = readTokenRgb("--pal-3df08a", "61, 240, 138");
      const amber = readTokenRgb("--pal-f59e0b", "245, 158, 11");
      const slate = readTokenRgb("--pal-94a3b8", "148, 163, 184");
      const ink = isLight ? "15, 23, 42" : "232, 236, 241";
      const panel = isLight ? "241, 245, 249" : "10, 15, 24";

      ctx.clearRect(0, 0, width, height);

      const L = getLayout(width, height, planes.length);

      // Subtle architectural vertical grid ticks
      ctx.strokeStyle = `rgba(${slate}, ${isLight ? 0.14 : 0.08})`;
      ctx.lineWidth = 1;
      for (let gx = L.trackX; gx < L.trackEnd; gx += 28) {
        ctx.beginPath();
        ctx.moveTo(gx, L.top);
        ctx.lineTo(gx, L.bottom);
        ctx.stroke();
      }

      // Left vertical HARMOS CORE spine bus
      ctx.fillStyle = `rgba(${panel}, 0.96)`;
      ctx.beginPath();
      ctx.roundRect(L.spineX, L.top, L.spineW, L.bottom - L.top, 6);
      ctx.fill();
      ctx.strokeStyle = `rgba(${cyan}, 0.65)`;
      ctx.lineWidth = 1.4;
      ctx.stroke();

      // Animated spine load bars inside left bus
      const tickCount = 14;
      const tickStep = (L.bottom - L.top - 16) / tickCount;
      for (let k = 0; k < tickCount; k++) {
        const ty = L.top + 8 + k * tickStep;
        const wave = (Math.sin(time * 2.2 - k * 0.55) + 1) * 0.5;
        ctx.fillStyle = `rgba(${cyan}, ${0.18 + wave * 0.62})`;
        ctx.fillRect(L.spineX + 7, ty, L.spineW - 14, Math.max(2, tickStep * 0.45));
      }

      // Vertical spine label
      ctx.save();
      ctx.translate(L.spineX + L.spineW / 2 + 2.5, (L.top + L.bottom) / 2);
      ctx.rotate(-Math.PI / 2);
      ctx.textAlign = "center";
      ctx.font = "800 8px ui-monospace, SFMono-Regular, Menlo, monospace";
      ctx.fillStyle = `rgba(${ink}, 0.9)`;
      ctx.fillText("HARMOS CORE BUS", 0, 0);
      ctx.restore();

      // Update & draw 5 stacked horizontal fiber-optic lanes
      for (let i = 0; i < planes.length; i++) {
        const node = planes[i];
        const col = node.up ? emerald : amber;
        const ly = L.top + i * (L.laneH + L.gap);
        const cy = ly + L.laneH * 0.5;
        const isHovered = hoveredKey === node.key;
        const dimmed = hoveredKey !== null && !isHovered;

        // Lane housing backdrop
        ctx.fillStyle = `rgba(${panel}, ${isHovered ? 0.96 : dimmed ? 0.45 : 0.78})`;
        ctx.beginPath();
        ctx.roundRect(L.trackX - 4, ly, width - 14 - (L.trackX - 4), L.laneH, 6);
        ctx.fill();
        ctx.strokeStyle = `rgba(${isHovered ? cyan : col}, ${isHovered ? 0.85 : dimmed ? 0.14 : 0.3})`;
        ctx.lineWidth = isHovered ? 1.5 : 1;
        ctx.stroke();

        // Port connector stub from left CORE spine into lane
        ctx.fillStyle = `rgba(${col}, ${dimmed ? 0.25 : 0.9})`;
        ctx.fillRect(L.spineX + L.spineW, cy - 3, 6, 6);

        // Dual TX / RX fiber rails
        const txY = cy - 6.5;
        const rxY = cy + 6.5;
        const railW = Math.max(20, L.trackEnd - L.trackX);

        ctx.strokeStyle = `rgba(${slate}, ${isHovered ? 0.45 : 0.22})`;
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(L.trackX, txY);
        ctx.lineTo(L.trackEnd, txY);
        ctx.moveTo(L.trackX, rxY);
        ctx.lineTo(L.trackEnd, rxY);
        ctx.stroke();

        // Rolling inline health waveform between rails
        ctx.beginPath();
        for (let sx = 0; sx <= railW; sx += 3) {
          const u = sx / railW;
          const amp = node.up ? (isHovered ? 4.4 : 2.8) : 1.8;
          const freq = node.up ? 14 : 28;
          const phase = time * (node.up ? 3.2 : 1.2) + i * 1.4;
          const wy = cy + Math.sin(u * freq - phase) * Math.sin(u * Math.PI) * amp;
          if (sx === 0) ctx.moveTo(L.trackX + sx, wy);
          else ctx.lineTo(L.trackX + sx, wy);
        }
        ctx.strokeStyle = `rgba(${col}, ${isHovered ? 0.9 : dimmed ? 0.16 : 0.46})`;
        ctx.lineWidth = isHovered ? 1.5 : 1.1;
        ctx.stroke();

        // Rectangular data-frame light bars on TX/RX rails
        for (const f of frames) {
          if (f.lane !== i) continue;
          if (step) {
            const mult = node.up ? 1 : 0.35;
            f.u += f.speed * f.dir * mult;
            if (f.u > 1) f.u = 0;
            if (f.u < 0) f.u = 1;
          }
          const fx = L.trackX + f.u * Math.max(0, railW - f.len);
          const fy = f.dir === 1 ? txY - 2 : rxY - 2;
          ctx.fillStyle = `rgba(${col}, ${dimmed ? 0.18 : 0.96})`;
          if (!dimmed) {
            ctx.shadowColor = `rgba(${col}, 0.8)`;
            ctx.shadowBlur = 6;
          }
          ctx.fillRect(fx, fy, f.len, 4);
          ctx.shadowBlur = 0;
        }

        // Right-side blade module
        ctx.fillStyle = `rgba(${col}, ${isHovered ? 0.18 : 0.08})`;
        ctx.beginPath();
        ctx.roundRect(L.bladeX, ly + 4, L.bladeW - 4, L.laneH - 8, 5);
        ctx.fill();
        ctx.strokeStyle = `rgba(${col}, ${isHovered ? 0.95 : dimmed ? 0.25 : 0.58})`;
        ctx.lineWidth = isHovered ? 1.4 : 1;
        ctx.stroke();

        // Blade status bar on left edge
        ctx.fillStyle = `rgba(${col}, ${dimmed ? 0.3 : 1})`;
        ctx.fillRect(L.bladeX, ly + 4, 3.5, L.laneH - 8);

        // Blade label & state
        ctx.textAlign = "left";
        ctx.font = `800 ${isHovered ? 9 : 8.5}px ui-monospace, SFMono-Regular, Menlo, monospace`;
        ctx.fillStyle = `rgba(${ink}, ${dimmed ? 0.45 : 0.98})`;
        ctx.fillText(node.label, L.bladeX + 9, cy - 1);

        ctx.font = "700 7px ui-monospace, SFMono-Regular, Menlo, monospace";
        ctx.fillStyle = `rgba(${col}, ${dimmed ? 0.4 : 0.95})`;
        ctx.fillText(`0${i + 1} · ${node.status}`, L.bladeX + 9, cy + 9.5);
      }

      // Bottom footer readout
      const active = planes.find((p) => p.key === hoveredKey);
      ctx.textAlign = "left";
      ctx.font = "600 8px ui-monospace, SFMono-Regular, Menlo, monospace";
      if (active) {
        const col = active.up ? emerald : amber;
        ctx.fillStyle = `rgba(${col}, 0.95)`;
        ctx.fillText(
          `LANE ${active.label} · ${active.status}${active.detail ? " · " + active.detail.slice(0, 46) : ""}`,
          L.spineX,
          height - 8
        );
      } else {
        ctx.fillStyle = `rgba(${slate}, 0.8)`;
        ctx.fillText("TX/RX FIBER BUS · HOVER ANY BLADE FOR LANE TRACE", L.spineX, height - 8);
      }
    }

    function loop() {
      render(!reducedMotion);
      raf = requestAnimationFrame(loop);
    }

    render(false);
    raf = requestAnimationFrame(loop);

    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
      canvas.removeEventListener("pointermove", onPointerMove);
      canvas.removeEventListener("pointerleave", onPointerLeave);
      mq.removeEventListener("change", onMq);
    };
  });
</script>

<canvas
  bind:this={canvasEl}
  class="poc-canvas"
  aria-label="Five-lane horizontal fiber-optic patch-bay bus showing TX and RX telemetry between Harmos Core Bus and LEDGER, ASK, VIGIL, AUTHORITY, and NOTARY blades"
></canvas>

<style>
  .poc-canvas {
    width: 100%;
    height: 274px;
    display: block;
    border-radius: 10px;
    background: rgb(var(--pal-05070c) / 0.55);
    border: 1px solid rgb(var(--pal-00e5ff) / 0.16);
    cursor: crosshair;
  }

  :global([data-theme="light"]) .poc-canvas {
    background: rgb(var(--pal-ffffff) / 0.92);
    border-color: rgb(var(--pal-0f172a) / 0.12);
  }
</style>
