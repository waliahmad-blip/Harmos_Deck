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

  interface Packet {
    planeIdx: number;
    t: number;
    speed: number;
    inbound: boolean;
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
    let width = 360;
    let height = 278;

    const packets: Packet[] = [];
    for (let i = 0; i < 15; i++) {
      packets.push({
        planeIdx: i % 5,
        t: (i * 0.27) % 1,
        speed: 0.005 + (i % 3) * 0.0022,
        inbound: i % 2 === 0,
      });
    }

    function getNodePositions(w: number, h: number, count: number, tNow: number) {
      const cx = w * 0.5;
      const cy = h * 0.48;
      const rx = Math.min(w * 0.37, 134);
      const ry = Math.min(h * 0.34, 92);
      const list: { x: number; y: number; angle: number }[] = [];
      for (let i = 0; i < count; i++) {
        const baseAngle = -Math.PI / 2 + (i * Math.PI * 2) / Math.max(1, count);
        const drift = Math.sin(tNow * 0.55 + i * 1.3) * 0.035;
        const a = baseAngle + drift;
        list.push({
          x: cx + Math.cos(a) * rx,
          y: cy + Math.sin(a) * ry,
          angle: a,
        });
      }
      return { cx, cy, rx, ry, list };
    }

    function quadPoint(
      x0: number,
      y0: number,
      cx: number,
      cy: number,
      x1: number,
      y1: number,
      u: number
    ) {
      const inv = 1 - u;
      return {
        x: inv * inv * x0 + 2 * inv * u * cx + u * u * x1,
        y: inv * inv * y0 + 2 * inv * u * cy + u * u * y1,
      };
    }

    function drawHex(cx: number, cy: number, r: number, rot: number) {
      ctx.beginPath();
      for (let i = 0; i < 6; i++) {
        const a = rot + (i * Math.PI) / 3;
        const px = cx + Math.cos(a) * r;
        const py = cy + Math.sin(a) * r;
        if (i === 0) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
      }
      ctx.closePath();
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
      const px = e.clientX - rect.left;
      const py = e.clientY - rect.top;
      const { list } = getNodePositions(width, height, planes.length, time);
      let found: string | null = null;
      let best = 36;
      for (let i = 0; i < planes.length; i++) {
        const d = Math.hypot(px - list[i].x, py - list[i].y);
        if (d < best) {
          best = d;
          found = planes[i].key;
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
      if (step) time += 0.022;

      const isLight = document.documentElement.getAttribute("data-theme") === "light";
      const cyan = readTokenRgb("--pal-00e5ff", "0, 229, 255");
      const emerald = readTokenRgb("--pal-3df08a", "61, 240, 138");
      const amber = readTokenRgb("--pal-f59e0b", "245, 158, 11");
      const slate = readTokenRgb("--pal-94a3b8", "148, 163, 184");
      const ink = isLight ? "15, 23, 42" : "232, 236, 241";
      const surface = isLight ? "255, 255, 255" : "5, 7, 12";

      ctx.clearRect(0, 0, width, height);

      const { cx, cy, rx, ry, list } = getNodePositions(width, height, planes.length, time);

      // Ambient constellation aura
      const aura = ctx.createRadialGradient(cx, cy, 8, cx, cy, Math.max(rx, ry) * 1.18);
      aura.addColorStop(0, `rgba(${cyan}, ${isLight ? 0.12 : 0.2})`);
      aura.addColorStop(0.55, `rgba(${cyan}, ${isLight ? 0.03 : 0.05})`);
      aura.addColorStop(1, `rgba(${cyan}, 0)`);
      ctx.fillStyle = aura;
      ctx.fillRect(0, 0, width, height);

      // Tilted outer & inner elliptical orbital tracks
      ctx.save();
      ctx.strokeStyle = `rgba(${cyan}, ${isLight ? 0.22 : 0.18})`;
      ctx.lineWidth = 1;
      ctx.setLineDash([4, 6]);
      ctx.beginPath();
      ctx.ellipse(cx, cy, rx, ry, 0, 0, Math.PI * 2);
      ctx.stroke();
      ctx.setLineDash([]);

      ctx.strokeStyle = `rgba(${slate}, ${isLight ? 0.2 : 0.14})`;
      ctx.beginPath();
      ctx.ellipse(cx, cy, rx * 0.62, ry * 0.62, 0, 0, Math.PI * 2);
      ctx.stroke();

      // Rotating caliper tick ring
      const tickCount = 36;
      for (let i = 0; i < tickCount; i++) {
        const a = (i * Math.PI * 2) / tickCount + time * 0.14;
        const inner = i % 3 === 0 ? 0.94 : 0.975;
        ctx.beginPath();
        ctx.moveTo(cx + Math.cos(a) * (rx * inner), cy + Math.sin(a) * (ry * inner));
        ctx.lineTo(cx + Math.cos(a) * (rx * 1.02), cy + Math.sin(a) * (ry * 1.02));
        ctx.strokeStyle = `rgba(${cyan}, ${i % 3 === 0 ? 0.42 : 0.18})`;
        ctx.lineWidth = i % 3 === 0 ? 1.2 : 0.8;
        ctx.stroke();
      }
      ctx.restore();

      // Subtle radar arc sweep
      const sweepAngle = time * 0.72;
      ctx.save();
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.ellipse(cx, cy, rx * 1.02, ry * 1.02, 0, sweepAngle - 0.55, sweepAngle);
      ctx.closePath();
      ctx.fillStyle = `rgba(${cyan}, ${isLight ? 0.06 : 0.08})`;
      ctx.fill();
      ctx.restore();

      // Adjacent plane mesh cross-links
      for (let i = 0; i < list.length; i++) {
        const next = (i + 1) % list.length;
        const pA = planes[i];
        const pB = planes[next];
        const activeLink = hoveredKey === pA.key || hoveredKey === pB.key;
        ctx.beginPath();
        ctx.moveTo(list[i].x, list[i].y);
        ctx.lineTo(list[next].x, list[next].y);
        ctx.strokeStyle = activeLink
          ? `rgba(${cyan}, 0.55)`
          : `rgba(${slate}, ${isLight ? 0.2 : 0.12})`;
        ctx.lineWidth = activeLink ? 1.4 : 0.9;
        ctx.stroke();
      }

      // Compute curved conduit control points
      const controls = list.map((pt, i) => {
        const mx = (cx + pt.x) * 0.5;
        const my = (cy + pt.y) * 0.5;
        const dx = pt.x - cx;
        const dy = pt.y - cy;
        const len = Math.max(1, Math.hypot(dx, dy));
        const perp = (i % 2 === 0 ? 1 : -1) * 16;
        return {
          x: mx + (-dy / len) * perp,
          y: my + (dx / len) * perp,
        };
      });

      // Draw directional conduits
      for (let i = 0; i < planes.length; i++) {
        const node = planes[i];
        const pt = list[i];
        const cp = controls[i];
        const col = node.up ? emerald : amber;
        const isHovered = hoveredKey === node.key;
        const dimmed = hoveredKey !== null && !isHovered;

        ctx.beginPath();
        ctx.moveTo(cx, cy);
        ctx.quadraticCurveTo(cp.x, cp.y, pt.x, pt.y);
        ctx.strokeStyle = `rgba(${col}, ${isHovered ? 0.95 : dimmed ? 0.18 : 0.48})`;
        ctx.lineWidth = isHovered ? 2.4 : 1.4;
        if (!node.up) ctx.setLineDash([4, 4]);
        ctx.stroke();
        ctx.setLineDash([]);
      }

      // Update & draw traveling bidirectional telemetry packets
      for (const pkt of packets) {
        if (pkt.planeIdx >= planes.length) continue;
        const node = planes[pkt.planeIdx];
        const pt = list[pkt.planeIdx];
        const cp = controls[pkt.planeIdx];
        if (step) {
          pkt.t = (pkt.t + (node.up ? pkt.speed : pkt.speed * 0.45)) % 1;
        }
        const u = pkt.inbound ? 1 - pkt.t : pkt.t;
        const pos = quadPoint(cx, cy, cp.x, cp.y, pt.x, pt.y, u);
        const col = node.up ? emerald : amber;
        const dimmed = hoveredKey !== null && hoveredKey !== node.key;

        ctx.beginPath();
        ctx.arc(pos.x, pos.y, dimmed ? 1.8 : 2.6, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(${col}, ${dimmed ? 0.25 : 0.98})`;
        if (!dimmed) {
          ctx.shadowColor = `rgba(${col}, 0.9)`;
          ctx.shadowBlur = 7;
        }
        ctx.fill();
        ctx.shadowBlur = 0;
      }

      // Center Harmos Core (hexagonal sovereign vault)
      const pulse = 1 + Math.sin(time * 2.4) * 0.045;
      drawHex(cx, cy, 34 * pulse, time * 0.12);
      ctx.strokeStyle = `rgba(${cyan}, 0.55)`;
      ctx.lineWidth = 1.4;
      ctx.stroke();

      drawHex(cx, cy, 28, -time * 0.2);
      ctx.fillStyle = `rgba(${surface}, 0.94)`;
      ctx.fill();
      ctx.strokeStyle = `rgba(${cyan}, 0.92)`;
      ctx.lineWidth = 1.8;
      ctx.shadowColor = `rgba(${cyan}, 0.55)`;
      ctx.shadowBlur = 10;
      ctx.stroke();
      ctx.shadowBlur = 0;

      ctx.textAlign = "center";
      ctx.font = "800 8.5px ui-monospace, SFMono-Regular, Menlo, monospace";
      ctx.fillStyle = `rgba(${ink}, 0.96)`;
      ctx.fillText("HARMOS", cx, cy - 2);
      ctx.font = "700 7px ui-monospace, SFMono-Regular, Menlo, monospace";
      ctx.fillStyle = `rgba(${cyan}, 0.92)`;
      ctx.fillText("CORE", cx, cy + 8.5);

      // Satellite Plane Nodes
      for (let i = 0; i < planes.length; i++) {
        const node = planes[i];
        const pt = list[i];
        const col = node.up ? emerald : amber;
        const isHovered = hoveredKey === node.key;
        const dimmed = hoveredKey !== null && !isHovered;

        // Expanding heartbeat ping ring
        if (node.up) {
          const pingT = (time * 0.55 + i * 0.2) % 1;
          ctx.beginPath();
          ctx.arc(pt.x, pt.y, 16 + pingT * 18, 0, Math.PI * 2);
          ctx.strokeStyle = `rgba(${col}, ${(1 - pingT) * (isHovered ? 0.65 : 0.3)})`;
          ctx.lineWidth = 1.2;
          ctx.stroke();
        }

        // Targeting reticle on hover
        if (isHovered) {
          ctx.beginPath();
          ctx.arc(pt.x, pt.y, 26, 0, Math.PI * 2);
          ctx.strokeStyle = `rgba(${cyan}, 0.85)`;
          ctx.setLineDash([4, 4]);
          ctx.lineWidth = 1.4;
          ctx.stroke();
          ctx.setLineDash([]);
        }

        // Capsule node shell
        const nw = isHovered ? 70 : 62;
        const nh = isHovered ? 26 : 23;
        const nx = pt.x - nw / 2;
        const ny = pt.y - nh / 2;
        ctx.beginPath();
        ctx.roundRect(nx, ny, nw, nh, 11);
        ctx.fillStyle = `rgba(${surface}, ${dimmed ? 0.72 : 0.95})`;
        ctx.fill();
        ctx.strokeStyle = `rgba(${col}, ${isHovered ? 1 : dimmed ? 0.35 : 0.85})`;
        ctx.lineWidth = isHovered ? 2 : 1.3;
        ctx.stroke();

        // Status LED
        ctx.beginPath();
        ctx.arc(pt.x - nw / 2 + 10, pt.y, 2.6, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(${col}, ${dimmed ? 0.45 : 1})`;
        ctx.fill();

        // Label
        ctx.textAlign = "center";
        ctx.font = `700 ${isHovered ? 8.5 : 8}px ui-monospace, SFMono-Regular, Menlo, monospace`;
        ctx.fillStyle = `rgba(${ink}, ${dimmed ? 0.55 : 0.98})`;
        ctx.fillText(node.label, pt.x + 5, pt.y + 3);
      }

      // Bottom live hover telemetry bar
      const active = planes.find((p) => p.key === hoveredKey);
      ctx.textAlign = "left";
      ctx.font = "600 8px ui-monospace, SFMono-Regular, Menlo, monospace";
      if (active) {
        const col = active.up ? emerald : amber;
        ctx.fillStyle = `rgba(${col}, 0.95)`;
        ctx.fillText(
          `${active.label} · ${active.status}${active.detail ? " · " + active.detail.slice(0, 42) : ""}`,
          12,
          height - 8
        );
      } else {
        ctx.fillStyle = `rgba(${slate}, 0.78)`;
        ctx.fillText("HOVER ANY PLANE NODE FOR LIVE CONDUIT TRACE", 12, height - 8);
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
  aria-label="Interactive five-plane sovereign orbital telemetry network showing directional conduits between Harmos Core and LEDGER, ASK, VIGIL, AUTHORITY, and NOTARY planes"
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
