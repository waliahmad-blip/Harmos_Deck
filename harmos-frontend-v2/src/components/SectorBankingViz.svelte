<script lang="ts">
  import { onMount } from "svelte";

  let {
    motionPaused = false,
  }: {
    motionPaused?: boolean;
  } = $props();

  let canvasEl = $state<HTMLCanvasElement | null>(null);
  let reducedMotion = $state(false);
  let hoveredRail = $state<number>(-1);
  let clearedCount = $state(14820);
  let haltedCount = $state(37);

  const RAILS = [
    { name: "SWIFT / WIRE", tag: "MT103 · ISO20022", baseSpeed: 1.45 },
    { name: "FEDNOW / RTP", tag: "INSTANT · USD", baseSpeed: 2.05 },
    { name: "SEPA INSTANT", tag: "SCT-INST · EUR", baseSpeed: 1.75 },
    { name: "TREASURY API", tag: "AGENT · AUTO", baseSpeed: 2.35 },
  ] as const;

  function readTokenRgb(name: string, fallback: string): string {
    if (typeof window === "undefined") return fallback;
    const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    return v ? v.replace(/\s+/g, ", ") : fallback;
  }

  interface TxPacket {
    rail: number;
    x: number;
    y: number;
    targetY: number;
    vx: number;
    blocked: boolean;
    stage: "ingress" | "escrow" | "finality" | "quarantine";
    escrowTimer: number;
    alpha: number;
    sealed: boolean;
    width: number;
  }

  interface GatePulse {
    x: number;
    y: number;
    r: number;
    maxR: number;
    alpha: number;
    blocked: boolean;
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
    let width = 520;
    let height = 268;
    let shutterFlash = 0;
    let lastBlockedFlash = false;
    const sparkline: number[] = Array.from({ length: 28 }, (_, i) => 0.35 + Math.sin(i * 0.45) * 0.18);

    const packets: TxPacket[] = [];
    const pulses: GatePulse[] = [];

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

    function railY(idx: number): number {
      const top = height * 0.24;
      const span = height * 0.56;
      return top + (span * idx) / (RAILS.length - 1);
    }

    function onPointerMove(e: PointerEvent) {
      const rect = canvas.getBoundingClientRect();
      const py = e.clientY - rect.top;
      let best = -1;
      let bestDist = 24;
      for (let i = 0; i < RAILS.length; i++) {
        const d = Math.abs(py - railY(i));
        if (d < bestDist) {
          bestDist = d;
          best = i;
        }
      }
      hoveredRail = best;
    }

    function onPointerLeave() {
      hoveredRail = -1;
    }

    canvas.addEventListener("pointermove", onPointerMove);
    canvas.addEventListener("pointerleave", onPointerLeave);

    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(canvas);

    function spawnTx(initialX?: number) {
      const rail = Math.floor(Math.random() * RAILS.length);
      const blocked = Math.random() < (rail === 3 ? 0.26 : 0.12);
      const ry = railY(rail);
      packets.push({
        rail,
        x: initialX ?? width * 0.21,
        y: ry,
        targetY: ry,
        vx: RAILS[rail].baseSpeed * (0.9 + Math.random() * 0.28),
        blocked,
        stage: "ingress",
        escrowTimer: 0,
        alpha: 0.95,
        sealed: false,
        width: 14 + Math.random() * 8,
      });
    }

    for (let i = 0; i < 10; i++) {
      spawnTx(width * (0.22 + Math.random() * 0.24));
    }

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
        clock += 0.024;
        shutterFlash = Math.max(0, shutterFlash - 0.045);
        if (packets.length < 15 && Math.random() < 0.085) {
          spawnTx();
        }
      }

      const isLight = document.documentElement.getAttribute("data-theme") === "light";
      const cyan = readTokenRgb("--pal-00e5ff", "0, 229, 255");
      const emerald = readTokenRgb("--pal-3df08a", "61, 240, 138");
      const amber = readTokenRgb("--pal-f59e0b", "245, 158, 11");
      const alert = readTokenRgb("--pal-ef4444", "239, 68, 68");
      const slate = readTokenRgb("--pal-94a3b8", "148, 163, 184");

      const gateX = width * 0.56;
      const gateW = 54;
      const ledgerX = width * 0.84;
      const quarantineY = height * 0.1;

      ctx.clearRect(0, 0, width, height);

      // Subtle architectural ledger grid
      ctx.strokeStyle = `rgba(${slate}, ${isLight ? 0.14 : 0.08})`;
      ctx.lineWidth = 1;
      for (let gx = 28; gx < width; gx += 42) {
        ctx.beginPath();
        ctx.moveTo(gx, 0);
        ctx.lineTo(gx, height);
        ctx.stroke();
      }

      // Draw Quarantine Buffer rail along top-right of gate
      ctx.strokeStyle = `rgba(${amber}, ${isLight ? 0.45 : 0.36})`;
      ctx.setLineDash([4, 5]);
      ctx.lineWidth = 1.2;
      ctx.beginPath();
      ctx.moveTo(gateX + gateW * 0.5, height * 0.2);
      ctx.lineTo(gateX + gateW * 0.5, quarantineY);
      ctx.lineTo(width - 18, quarantineY);
      ctx.stroke();
      ctx.setLineDash([]);

      ctx.font = "700 8.5px ui-monospace, SFMono-Regular, Menlo, monospace";
      ctx.fillStyle = `rgba(${amber}, 0.85)`;
      ctx.fillText("QUARANTINE BUFFER (0 SETTLED)", gateX + gateW * 0.5 + 8, quarantineY - 5);

      // Draw 4 interbank ingress rails converging into the escrow gate & exiting to finality ledger
      for (let i = 0; i < RAILS.length; i++) {
        const y = railY(i);
        const isHov = hoveredRail === i;

        // Rail path into escrow gate
        ctx.beginPath();
        ctx.moveTo(width * 0.21, y);
        ctx.lineTo(gateX, y);
        ctx.strokeStyle = `rgba(${isHov ? cyan : slate}, ${isHov ? 0.8 : isLight ? 0.32 : 0.24})`;
        ctx.lineWidth = isHov ? 2.2 : 1.25;
        ctx.stroke();

        // Rail exit path from escrow gate to finality ledger
        ctx.beginPath();
        ctx.moveTo(gateX + gateW, y);
        ctx.lineTo(ledgerX, y);
        ctx.strokeStyle = `rgba(${emerald}, ${isHov ? 0.72 : isLight ? 0.36 : 0.26})`;
        ctx.lineWidth = isHov ? 2 : 1.15;
        ctx.stroke();

        // Rail label badge on the left
        drawRoundRect(8, y - 12, Math.max(88, width * 0.185), 24, 5);
        ctx.fillStyle = `rgba(${isHov ? cyan : slate}, ${isHov ? 0.14 : isLight ? 0.1 : 0.08})`;
        ctx.fill();
        ctx.strokeStyle = `rgba(${isHov ? cyan : slate}, ${isHov ? 0.72 : 0.28})`;
        ctx.lineWidth = 1;
        ctx.stroke();

        ctx.font = "700 9px ui-monospace, SFMono-Regular, Menlo, monospace";
        ctx.fillStyle = isLight ? `rgba(15, 23, 42, ${isHov ? 1 : 0.88})` : `rgba(232, 236, 241, ${isHov ? 1 : 0.86})`;
        ctx.fillText(RAILS[i].name, 14, y - 1);
        ctx.font = "500 7.5px ui-monospace, SFMono-Regular, Menlo, monospace";
        ctx.fillStyle = `rgba(${isHov ? cyan : slate}, 0.82)`;
        ctx.fillText(RAILS[i].tag, 14, y + 8);
      }

      // Central Pre-Settlement Escrow Gate housing
      const gateTop = height * 0.18;
      const gateH = height * 0.68;
      const flashRgb = lastBlockedFlash ? alert : emerald;
      const aura = ctx.createRadialGradient(
        gateX + gateW * 0.5,
        gateTop + gateH * 0.5,
        6,
        gateX + gateW * 0.5,
        gateTop + gateH * 0.5,
        gateH * 0.62
      );
      aura.addColorStop(0, `rgba(${cyan}, ${0.18 + shutterFlash * 0.16})`);
      aura.addColorStop(1, `rgba(${cyan}, 0)`);
      ctx.fillStyle = aura;
      ctx.fillRect(gateX - 50, gateTop - 20, gateW + 100, gateH + 40);

      drawRoundRect(gateX, gateTop, gateW, gateH, 9);
      ctx.fillStyle = isLight ? "rgba(255,255,255,0.92)" : "rgba(5,7,12,0.92)";
      ctx.fill();
      ctx.strokeStyle = `rgba(${shutterFlash > 0.1 ? flashRgb : cyan}, ${0.68 + shutterFlash * 0.3})`;
      ctx.lineWidth = 1.6;
      ctx.stroke();

      // Dual-check vertical scanner line inside gate
      const scanY = gateTop + 10 + ((Math.sin(clock * 1.9) + 1) * 0.5) * (gateH - 20);
      ctx.strokeStyle = `rgba(${cyan}, 0.58)`;
      ctx.lineWidth = 1.3;
      ctx.beginPath();
      ctx.moveTo(gateX + 5, scanY);
      ctx.lineTo(gateX + gateW - 5, scanY);
      ctx.stroke();

      ctx.font = "700 8px ui-monospace, SFMono-Regular, Menlo, monospace";
      ctx.fillStyle = `rgba(${cyan}, 0.9)`;
      ctx.textAlign = "center";
      ctx.fillText("HARMOS", gateX + gateW * 0.5, gateTop + 12);
      ctx.fillText("ESCROW", gateX + gateW * 0.5, gateTop + gateH - 6);
      ctx.textAlign = "left";

      // Finality Ledger pillar on the right
      const ledgerW = Math.max(58, width - ledgerX - 10);
      drawRoundRect(ledgerX, gateTop + 6, ledgerW, gateH - 12, 8);
      ctx.fillStyle = `rgba(${emerald}, ${isLight ? 0.08 : 0.06})`;
      ctx.fill();
      ctx.strokeStyle = `rgba(${emerald}, 0.48)`;
      ctx.lineWidth = 1.3;
      ctx.stroke();

      ctx.font = "700 8.5px ui-monospace, SFMono-Regular, Menlo, monospace";
      ctx.fillStyle = `rgba(${emerald}, 0.92)`;
      ctx.fillText("FINALITY", ledgerX + 8, gateTop + 22);
      ctx.fillText("LEDGER", ledgerX + 8, gateTop + 32);

      // Finality sparkline inside right ledger pillar
      const spX = ledgerX + 7;
      const spY = gateTop + gateH - 42;
      const spW = ledgerW - 14;
      const spH = 24;
      ctx.beginPath();
      for (let i = 0; i < sparkline.length; i++) {
        const px = spX + (i / (sparkline.length - 1)) * spW;
        const py = spY + spH - sparkline[i] * spH;
        if (i === 0) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
      }
      ctx.strokeStyle = `rgba(${emerald}, 0.85)`;
      ctx.lineWidth = 1.3;
      ctx.stroke();

      // Update & draw clearing-block transaction packets
      for (let i = packets.length - 1; i >= 0; i--) {
        const p = packets[i];
        if (step) {
          if (p.stage === "ingress") {
            p.x += p.vx;
            if (p.x >= gateX + 8) {
              p.stage = "escrow";
              p.escrowTimer = 0;
            }
          } else if (p.stage === "escrow") {
            p.x += p.vx * 0.25;
            p.escrowTimer += 1;
            if (p.escrowTimer >= 16) {
              if (p.blocked) {
                p.stage = "quarantine";
                lastBlockedFlash = true;
                shutterFlash = 1;
                haltedCount += 1;
                pulses.push({ x: gateX + gateW * 0.5, y: p.y, r: 4, maxR: 28, alpha: 0.9, blocked: true });
                sparkline.shift();
                sparkline.push(0.2);
              } else {
                p.stage = "finality";
                p.sealed = true;
                lastBlockedFlash = false;
                shutterFlash = 0.65;
                clearedCount += 1;
                pulses.push({ x: gateX + gateW, y: p.y, r: 3, maxR: 20, alpha: 0.72, blocked: false });
                sparkline.shift();
                sparkline.push(0.55 + Math.random() * 0.35);
              }
            }
          } else if (p.stage === "finality") {
            p.x += p.vx * 1.15;
            if (p.x > ledgerX - 4) {
              p.alpha -= 0.08;
            }
          } else if (p.stage === "quarantine") {
            if (p.y > quarantineY + 2) {
              p.y -= 2.3;
              p.x += (gateX + gateW * 0.5 - p.x) * 0.14;
            } else {
              p.x += 2.2;
              p.alpha -= 0.02;
            }
          }

          if (p.alpha <= 0 || p.x > width + 20) {
            packets.splice(i, 1);
            continue;
          }
        }

        const rgb = p.stage === "quarantine"
          ? alert
          : p.sealed
            ? emerald
            : p.stage === "escrow"
              ? amber
              : cyan;

        drawRoundRect(p.x - p.width * 0.5, p.y - 4.5, p.width, 9, 3);
        ctx.fillStyle = `rgba(${rgb}, ${p.alpha})`;
        ctx.shadowColor = `rgba(${rgb}, 0.85)`;
        ctx.shadowBlur = p.stage === "escrow" ? 12 : 7;
        ctx.fill();
        ctx.shadowBlur = 0;

        // Crisp center verification tick on sealed blocks
        if (p.sealed) {
          ctx.fillStyle = isLight ? "rgba(255,255,255,0.9)" : "rgba(5,7,12,0.9)";
          ctx.fillRect(p.x - 1.5, p.y - 1.5, 3, 3);
        }
      }

      // Draw expanding gate confirmation/freeze ripples
      for (let i = pulses.length - 1; i >= 0; i--) {
        const gp = pulses[i];
        if (step) {
          gp.r += 1.25;
          gp.alpha -= 0.036;
          if (gp.alpha <= 0 || gp.r >= gp.maxR) {
            pulses.splice(i, 1);
            continue;
          }
        }
        const rgb = gp.blocked ? alert : emerald;
        ctx.beginPath();
        ctx.arc(gp.x, gp.y, gp.r, 0, Math.PI * 2);
        ctx.strokeStyle = `rgba(${rgb}, ${gp.alpha})`;
        ctx.lineWidth = 1.4;
        ctx.stroke();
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
      canvas.removeEventListener("pointermove", onPointerMove);
      canvas.removeEventListener("pointerleave", onPointerLeave);
      mq.removeEventListener("change", onMq);
    };
  });
</script>

<div class="sbv-wrap">
  <canvas
    bind:this={canvasEl}
    class="sbv-canvas"
    aria-label="Live pre-settlement banking corridor showing SWIFT, FedNow, SEPA, and Treasury API instructions passing through Harmos escrow or diverting to quarantine"
  ></canvas>
  <div class="sbv-footer mono">
    <span class="sbv-pill ok">CLEARED · {clearedCount.toLocaleString()}</span>
    <span class="sbv-pill halt">QUARANTINED · {haltedCount.toLocaleString()}</span>
    <span class="sbv-note">
      {hoveredRail >= 0 ? `RAIL FOCUS: ${RAILS[hoveredRail].name} (${RAILS[hoveredRail].tag})` : "HOVER ANY RAIL TO INSPECT"}
    </span>
  </div>
</div>

<style>
  .sbv-wrap {
    display: grid;
    gap: 8px;
    width: 100%;
  }

  .sbv-canvas {
    width: 100%;
    height: 268px;
    display: block;
    border-radius: 10px;
    background: rgb(var(--pal-05070c) / 0.86);
    border: 1px solid rgb(var(--pal-00e5ff) / 0.24);
    cursor: crosshair;
  }

  :global([data-theme="light"]) .sbv-canvas {
    background: rgb(var(--pal-ffffff) / 0.96);
    border-color: rgb(var(--pal-0f172a) / 0.14);
  }

  .sbv-footer {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    font-size: 9.5px;
    letter-spacing: 0.08em;
  }

  .sbv-pill {
    padding: 3px 8px;
    border-radius: 999px;
    font-weight: 700;
    border: 1px solid transparent;
  }

  .sbv-pill.ok {
    color: rgb(var(--pal-3df08a));
    border-color: rgb(var(--pal-3df08a) / 0.45);
    background: rgb(var(--pal-3df08a) / 0.08);
  }

  .sbv-pill.halt {
    color: rgb(var(--pal-f59e0b));
    border-color: rgb(var(--pal-f59e0b) / 0.45);
    background: rgb(var(--pal-f59e0b) / 0.08);
  }

  .sbv-note {
    margin-left: auto;
    opacity: 0.72;
  }

  @media (max-width: 640px) {
    .sbv-note {
      margin-left: 0;
    }
  }
</style>
