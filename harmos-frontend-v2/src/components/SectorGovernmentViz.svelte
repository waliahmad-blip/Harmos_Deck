<script lang="ts">
  import { onMount } from "svelte";

  let {
    motionPaused = false,
  }: {
    motionPaused?: boolean;
  } = $props();

  let canvasEl = $state<HTMLCanvasElement | null>(null);
  let reducedMotion = $state(false);
  let hoveredPillar = $state<number>(-1);
  let auditedCount = $state(68410);
  let interceptedCount = $state(28);

  const PILLARS = [
    { id: "PILLAR 01", title: "STATUTORY GATE", detail: "Jurisdictional & clearance enforcement before automated action" },
    { id: "PILLAR 02", title: "PQ CHRONICLE", detail: "Append-only cryptographic archive sealed for sovereign retention" },
    { id: "PILLAR 03", title: "ISOLATED NOTARY", detail: "Zero-telemetry offline receipt verification for oversight bodies" },
  ] as const;

  function readTokenRgb(name: string, fallback: string): string {
    if (typeof window === "undefined") return fallback;
    const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    return v ? v.replace(/\s+/g, ", ") : fallback;
  }

  interface Blip {
    angle: number; // -PI to 0 (upper semicircle)
    dist: number;  // 0.25..0.95 of radius
    drift: boolean;
    alpha: number;
    ping: number;
  }

  interface SealToken {
    x: number;
    progress: number;
    speed: number;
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
    let clock = 0;
    let sweepAngle = -Math.PI;
    let sweepDir = 1;
    let width = 520;
    let height = 268;

    const blips: Blip[] = [];
    const tokens: SealToken[] = [
      { x: 0, progress: 0.12, speed: 0.0055 },
      { x: 0, progress: 0.48, speed: 0.0055 },
      { x: 0, progress: 0.82, speed: 0.0055 },
    ];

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

    function pillarRects() {
      const padX = Math.max(16, width * 0.04);
      const gap = Math.max(14, width * 0.032);
      const pw = (width - padX * 2 - gap * 2) / 3;
      const ph = 54;
      const py = height - ph - 14;
      return [0, 1, 2].map((i) => ({
        x: padX + i * (pw + gap),
        y: py,
        w: pw,
        h: ph,
        cx: padX + i * (pw + gap) + pw * 0.5,
        cy: py + ph * 0.5,
      }));
    }

    function onPointerMove(e: PointerEvent) {
      const rect = canvas.getBoundingClientRect();
      const px = e.clientX - rect.left;
      const py = e.clientY - rect.top;
      const rects = pillarRects();
      let found = -1;
      for (let i = 0; i < rects.length; i++) {
        const r = rects[i];
        if (px >= r.x && px <= r.x + r.w && py >= r.y && py <= r.y + r.h) {
          found = i;
          break;
        }
      }
      hoveredPillar = found;
    }

    function onPointerLeave() {
      hoveredPillar = -1;
    }

    canvas.addEventListener("pointermove", onPointerMove);
    canvas.addEventListener("pointerleave", onPointerLeave);

    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(canvas);

    function spawnBlip() {
      const angle = -Math.PI + 0.16 + Math.random() * (Math.PI - 0.32);
      const drift = Math.random() < 0.24;
      blips.push({
        angle,
        dist: drift ? 0.62 + Math.random() * 0.3 : 0.28 + Math.random() * 0.52,
        drift,
        alpha: 0.95,
        ping: 0,
      });
    }

    for (let i = 0; i < 6; i++) spawnBlip();

    function drawRoundRect(x: number, y: number, w: number, h: number, r: number) {
      const rad = Math.min(r, w * 0.5, h * 0.5);
      ctx.beginPath();
      ctx.moveTo(x + rad, y);
      ctx.lineTo(x + w - rad, y);
      ctx.quadraticCurveTo(x + w, y, x + w, y + rad);
      ctx.lineTo(x + w, y + h - rad);
      ctx.quadraticCurveTo(x + w, y + h, x + w - rad, y + h);
      ctx.lineTo(x + rad, y + h);
      ctx.quadraticCurveTo(x, y + h, x, y + h - rad);
      ctx.lineTo(x, y + rad);
      ctx.quadraticCurveTo(x, y, x + rad, y);
      ctx.closePath();
    }

    function renderFrame(step: boolean) {
      if (step) {
        clock += 0.02;
        sweepAngle += 0.017 * sweepDir;
        if (sweepAngle >= -0.05) {
          sweepAngle = -0.05;
          sweepDir = -1;
        } else if (sweepAngle <= -Math.PI + 0.05) {
          sweepAngle = -Math.PI + 0.05;
          sweepDir = 1;
        }
        if (blips.length < 9 && Math.random() < 0.045) spawnBlip();
      }

      const isLight = document.documentElement.getAttribute("data-theme") === "light";
      const emerald = readTokenRgb("--pal-3df08a", "61, 240, 138");
      const cyan = readTokenRgb("--pal-00e5ff", "0, 229, 255");
      const amber = readTokenRgb("--pal-f59e0b", "245, 158, 11");
      const alert = readTokenRgb("--pal-ef4444", "239, 68, 68");
      const slate = readTokenRgb("--pal-94a3b8", "148, 163, 184");

      const cx = width * 0.5;
      const horizonY = height - 88;
      const rad = Math.min(width * 0.42, horizonY - 22);

      ctx.clearRect(0, 0, width, height);

      // Sovereign canopy radial glow
      const canopyGlow = ctx.createRadialGradient(cx, horizonY, 10, cx, horizonY, rad * 1.05);
      canopyGlow.addColorStop(0, `rgba(${emerald}, ${isLight ? 0.14 : 0.18})`);
      canopyGlow.addColorStop(0.65, `rgba(${cyan}, ${isLight ? 0.04 : 0.07})`);
      canopyGlow.addColorStop(1, `rgba(${emerald}, 0)`);
      ctx.fillStyle = canopyGlow;
      ctx.fillRect(0, 0, width, horizonY);

      // Concentric semicircular range rings
      for (let i = 1; i <= 3; i++) {
        ctx.beginPath();
        ctx.arc(cx, horizonY, (rad * i) / 3, Math.PI, 0);
        ctx.strokeStyle = `rgba(${i === 3 ? emerald : slate}, ${i === 3 ? 0.48 : isLight ? 0.18 : 0.14})`;
        ctx.setLineDash(i === 2 ? [4, 5] : []);
        ctx.lineWidth = i === 3 ? 1.5 : 1;
        ctx.stroke();
      }
      ctx.setLineDash([]);

      // Radial azimuth ticks
      for (let a = 1; a < 6; a++) {
        const ang = -Math.PI + (Math.PI * a) / 6;
        ctx.beginPath();
        ctx.moveTo(cx, horizonY);
        ctx.lineTo(cx + Math.cos(ang) * rad, horizonY + Math.sin(ang) * rad);
        ctx.strokeStyle = `rgba(${slate}, ${isLight ? 0.16 : 0.1})`;
        ctx.lineWidth = 1;
        ctx.stroke();
      }

      // Sweeping radar wedge
      const wedgeSpan = 0.28;
      const startA = sweepDir > 0 ? sweepAngle - wedgeSpan : sweepAngle;
      const endA = sweepDir > 0 ? sweepAngle : sweepAngle + wedgeSpan;
      ctx.beginPath();
      ctx.moveTo(cx, horizonY);
      ctx.arc(cx, horizonY, rad, startA, endA);
      ctx.closePath();
      ctx.fillStyle = `rgba(${emerald}, ${isLight ? 0.12 : 0.14})`;
      ctx.fill();

      // Primary sweep beam line
      ctx.beginPath();
      ctx.moveTo(cx, horizonY);
      ctx.lineTo(cx + Math.cos(sweepAngle) * rad, horizonY + Math.sin(sweepAngle) * rad);
      ctx.strokeStyle = `rgba(${emerald}, 0.9)`;
      ctx.lineWidth = 1.6;
      ctx.shadowColor = `rgba(${emerald}, 0.85)`;
      ctx.shadowBlur = 10;
      ctx.stroke();
      ctx.shadowBlur = 0;

      // Update & draw intercepted threat/directive blips inside the radar canopy
      for (let i = blips.length - 1; i >= 0; i--) {
        const b = blips[i];
        const bx = cx + Math.cos(b.angle) * (rad * b.dist);
        const by = horizonY + Math.sin(b.angle) * (rad * b.dist);

        if (step) {
          const hit = Math.abs(b.angle - sweepAngle) < 0.045;
          if (hit && b.ping <= 0) {
            b.ping = 1;
            if (b.drift) {
              interceptedCount += 1;
            } else {
              auditedCount += 1;
            }
          }
          if (b.ping > 0) {
            b.ping -= 0.028;
          }
          b.alpha -= 0.004;
          if (b.alpha <= 0) {
            blips.splice(i, 1);
            continue;
          }
        }

        const rgb = b.drift ? alert : cyan;
        if (b.ping > 0) {
          ctx.beginPath();
          ctx.arc(bx, by, 4 + (1 - b.ping) * 18, 0, Math.PI * 2);
          ctx.strokeStyle = `rgba(${rgb}, ${b.ping * 0.7})`;
          ctx.lineWidth = 1.2;
          ctx.stroke();
        }

        ctx.beginPath();
        ctx.arc(bx, by, b.drift ? 3.8 : 3, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(${rgb}, ${Math.min(1, b.alpha)})`;
        ctx.shadowColor = `rgba(${rgb}, 0.85)`;
        ctx.shadowBlur = 8;
        ctx.fill();
        ctx.shadowBlur = 0;
      }

      // Canopy header micro tag
      ctx.font = "700 8.5px ui-monospace, SFMono-Regular, Menlo, monospace";
      ctx.fillStyle = `rgba(${emerald}, 0.88)`;
      ctx.fillText("SOVEREIGN MANDATE RADAR", 14, 20);
      ctx.textAlign = "right";
      ctx.fillStyle = `rgba(${cyan}, 0.85)`;
      ctx.fillText("CONSTITUTIONAL BOUNDARY", width - 14, 20);
      ctx.textAlign = "left";

      // Horizontal Constitutional Mandate Boundary line
      ctx.beginPath();
      ctx.moveTo(14, horizonY);
      ctx.lineTo(width - 14, horizonY);
      ctx.strokeStyle = `rgba(${emerald}, 0.65)`;
      ctx.lineWidth = 1.4;
      ctx.stroke();

      // Pillar connectors & traveling verified audit tokens
      const rects = pillarRects();
      for (let i = 0; i < 2; i++) {
        const a = rects[i];
        const b = rects[i + 1];
        ctx.beginPath();
        ctx.moveTo(a.x + a.w, a.cy);
        ctx.lineTo(b.x, b.cy);
        ctx.strokeStyle = `rgba(${emerald}, 0.65)`;
        ctx.lineWidth = 1.6;
        ctx.stroke();
      }

      // Travel tokens horizontally across the 3-pillar oversight rail
      const startX = rects[0].cx;
      const endX = rects[2].cx;
      for (const tk of tokens) {
        if (step) {
          tk.progress += tk.speed;
          if (tk.progress > 1) tk.progress = 0;
        }
        const tx = startX + (endX - startX) * tk.progress;
        ctx.beginPath();
        ctx.arc(tx, rects[0].y - 8, 2.8, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(${emerald}, 0.95)`;
        ctx.shadowColor = `rgba(${emerald}, 0.85)`;
        ctx.shadowBlur = 7;
        ctx.fill();
        ctx.shadowBlur = 0;
      }

      // Draw subtle rail line right above the pillars
      ctx.beginPath();
      ctx.moveTo(startX, rects[0].y - 8);
      ctx.lineTo(endX, rects[0].y - 8);
      ctx.strokeStyle = `rgba(${emerald}, 0.28)`;
      ctx.lineWidth = 1;
      ctx.stroke();

      // Draw the 3 Sovereign Oversight Pillars
      rects.forEach((r, i) => {
        const isHov = hoveredPillar === i;
        const rgb = i === 1 ? cyan : emerald;

        drawRoundRect(r.x, r.y, r.w, r.h, 8);
        ctx.fillStyle = isLight
          ? `rgba(255, 255, 255, ${isHov ? 0.98 : 0.9})`
          : `rgba(5, 7, 12, ${isHov ? 0.96 : 0.9})`;
        ctx.fill();
        ctx.strokeStyle = `rgba(${rgb}, ${isHov ? 0.95 : 0.56})`;
        ctx.lineWidth = isHov ? 1.8 : 1.25;
        ctx.stroke();

        ctx.textAlign = "center";
        ctx.font = "700 8px ui-monospace, SFMono-Regular, Menlo, monospace";
        ctx.fillStyle = `rgba(${rgb}, 0.85)`;
        ctx.fillText(PILLARS[i].id, r.cx, r.y + 18);

        ctx.font = "700 9.5px ui-monospace, SFMono-Regular, Menlo, monospace";
        ctx.fillStyle = isLight ? "rgba(15, 23, 42, 0.95)" : "rgba(232, 236, 241, 0.94)";
        ctx.fillText(PILLARS[i].title, r.cx, r.y + 34);

        // Mini status indicator bar
        ctx.fillStyle = `rgba(${rgb}, ${0.55 + Math.sin(clock * 2.5 + i) * 0.3})`;
        ctx.fillRect(r.cx - 18, r.y + 42, 36, 2.5);
        ctx.textAlign = "left";
      });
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
      canvas.removeEventListener("pointermove", onPointerMove);
      canvas.removeEventListener("pointerleave", onPointerLeave);
      mq.removeEventListener("change", onMq);
    };
  });
</script>

<div class="sgv-wrap">
  <canvas
    bind:this={canvasEl}
    class="sgv-canvas"
    aria-label="Live sovereign mandate radar canopy over the three-pillar oversight rail: Statutory Gate, PQ Chronicle, and Isolated Notary"
  ></canvas>
  <div class="sgv-footer mono">
    <span class="sgv-pill ok">DIRECTIVES AUDITED · {auditedCount.toLocaleString()}</span>
    <span class="sgv-pill alert">DRIFT INTERCEPTED · {interceptedCount.toLocaleString()}</span>
    <span class="sgv-note">
      {hoveredPillar >= 0 ? `${PILLARS[hoveredPillar].id}: ${PILLARS[hoveredPillar].detail}` : "HOVER ANY PILLAR TO INSPECT"}
    </span>
  </div>
</div>

<style>
  .sgv-wrap {
    display: grid;
    gap: 8px;
    width: 100%;
  }

  .sgv-canvas {
    width: 100%;
    height: 268px;
    display: block;
    border-radius: 10px;
    background: rgb(var(--pal-05070c) / 0.88);
    border: 1px solid rgb(var(--pal-3df08a) / 0.3);
    cursor: crosshair;
  }

  :global([data-theme="light"]) .sgv-canvas {
    background: rgb(var(--pal-ffffff) / 0.96);
    border-color: rgb(var(--pal-0f172a) / 0.16);
  }

  .sgv-footer {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    font-size: 9.5px;
    letter-spacing: 0.08em;
  }

  .sgv-pill {
    padding: 3px 8px;
    border-radius: 999px;
    font-weight: 700;
    border: 1px solid transparent;
  }

  .sgv-pill.ok {
    color: rgb(var(--pal-3df08a));
    border-color: rgb(var(--pal-3df08a) / 0.45);
    background: rgb(var(--pal-3df08a) / 0.08);
  }

  .sgv-pill.alert {
    color: rgb(var(--pal-ef4444));
    border-color: rgb(var(--pal-ef4444) / 0.45);
    background: rgb(var(--pal-ef4444) / 0.08);
  }

  .sgv-note {
    margin-left: auto;
    opacity: 0.75;
  }

  @media (max-width: 640px) {
    .sgv-note {
      margin-left: 0;
    }
  }
</style>
