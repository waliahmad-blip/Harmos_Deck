<script lang="ts">
  import { onMount } from "svelte";

  let {
    motionPaused = false,
  }: {
    motionPaused?: boolean;
  } = $props();

  let canvasEl = $state<HTMLCanvasElement | null>(null);
  let reducedMotion = $state(false);
  let hoveredChamber = $state<number>(-1);
  let sealedCount = $state(41092);
  let blockedCount = $state(64);

  const CHAMBERS = [
    { id: "01", title: "CUSTODY", sub: "HSM / KMS · RAM-ONLY", detail: "Hardware-backed signing posture with zero persistent browser credentials" },
    { id: "02", title: "INTERCEPT", sub: "REVOCATION CHECK", detail: "Deterministic command-and-control gating before autonomous actuation" },
    { id: "03", title: "PQ RECEIPT", sub: "5-FLAG SEAL GATE", detail: "Post-quantum execution receipt locked against future cryptanalysis" },
  ] as const;

  function readTokenRgb(name: string, fallback: string): string {
    if (typeof window === "undefined") return fallback;
    const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    return v ? v.replace(/\s+/g, ", ") : fallback;
  }

  interface CmdPulse {
    x: number;
    y: number;
    stage: 0 | 1 | 2 | 3; // 0: 1->2, 1: inside 2, 2: 2->3, 3: done/tampered
    tampered: boolean;
    timer: number;
    alpha: number;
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
    let lockFlash = 0;
    let sealedFlags = 5;
    let flagCycleTimer = 0;

    const pulses: CmdPulse[] = [];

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

    function chamberRects() {
      const padX = Math.max(18, width * 0.045);
      const gap = Math.max(18, width * 0.045);
      const usableW = width - padX * 2 - gap * 2;
      const cw = usableW / 3;
      const ch = Math.min(148, height * 0.56);
      const y = (height - ch) * 0.5 + 8;
      return [0, 1, 2].map((i) => ({
        x: padX + i * (cw + gap),
        y,
        w: cw,
        h: ch,
        cx: padX + i * (cw + gap) + cw * 0.5,
        cy: y + ch * 0.5,
      }));
    }

    function onPointerMove(e: PointerEvent) {
      const rect = canvas.getBoundingClientRect();
      const px = e.clientX - rect.left;
      const py = e.clientY - rect.top;
      const rects = chamberRects();
      let found = -1;
      for (let i = 0; i < rects.length; i++) {
        const r = rects[i];
        if (px >= r.x && px <= r.x + r.w && py >= r.y && py <= r.y + r.h) {
          found = i;
          break;
        }
      }
      hoveredChamber = found;
    }

    function onPointerLeave() {
      hoveredChamber = -1;
    }

    canvas.addEventListener("pointermove", onPointerMove);
    canvas.addEventListener("pointerleave", onPointerLeave);

    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(canvas);

    function spawnCmd() {
      const rects = chamberRects();
      const tampered = Math.random() < 0.2;
      pulses.push({
        x: rects[0].cx + 20,
        y: rects[0].cy,
        stage: 0,
        tampered,
        timer: 0,
        alpha: 1,
      });
    }

    spawnCmd();

    function drawChamferRect(x: number, y: number, w: number, h: number, c: number) {
      ctx.beginPath();
      ctx.moveTo(x + c, y);
      ctx.lineTo(x + w - c, y);
      ctx.lineTo(x + w, y + c);
      ctx.lineTo(x + w, y + h - c);
      ctx.lineTo(x + w - c, y + h);
      ctx.lineTo(x + c, y + h);
      ctx.lineTo(x, y + h - c);
      ctx.lineTo(x, y + c);
      ctx.closePath();
    }

    function drawCornerBrackets(x: number, y: number, w: number, h: number, len: number, color: string) {
      ctx.strokeStyle = color;
      ctx.lineWidth = 2;
      ctx.beginPath();
      // TL
      ctx.moveTo(x, y + len); ctx.lineTo(x, y); ctx.lineTo(x + len, y);
      // TR
      ctx.moveTo(x + w - len, y); ctx.lineTo(x + w, y); ctx.lineTo(x + w, y + len);
      // BR
      ctx.moveTo(x + w, y + h - len); ctx.lineTo(x + w, y + h); ctx.lineTo(x + w - len, y + h);
      // BL
      ctx.moveTo(x + len, y + h); ctx.lineTo(x, y + h); ctx.lineTo(x, y + h - len);
      ctx.stroke();
    }

    function renderFrame(step: boolean) {
      if (step) {
        clock += 0.024;
        lockFlash = Math.max(0, lockFlash - 0.045);
        flagCycleTimer += 1;
        if (flagCycleTimer > 120 && pulses.length < 3) {
          flagCycleTimer = 0;
          spawnCmd();
        }
      }

      const isLight = document.documentElement.getAttribute("data-theme") === "light";
      const amber = readTokenRgb("--pal-f59e0b", "245, 158, 11");
      const cyan = readTokenRgb("--pal-00e5ff", "0, 229, 255");
      const emerald = readTokenRgb("--pal-3df08a", "61, 240, 138");
      const alert = readTokenRgb("--pal-ef4444", "239, 68, 68");
      const slate = readTokenRgb("--pal-94a3b8", "148, 163, 184");

      ctx.clearRect(0, 0, width, height);

      // Enclave outer perimeter frame
      const outerPad = 8;
      drawChamferRect(outerPad, outerPad, width - outerPad * 2, height - outerPad * 2, 12);
      ctx.fillStyle = `rgba(${amber}, ${isLight ? 0.035 : 0.04})`;
      ctx.fill();
      ctx.strokeStyle = `rgba(${amber}, ${isLight ? 0.36 : 0.3})`;
      ctx.setLineDash([7, 5]);
      ctx.lineWidth = 1.2;
      ctx.stroke();
      ctx.setLineDash([]);

      drawCornerBrackets(outerPad, outerPad, width - outerPad * 2, height - outerPad * 2, 14, `rgba(${amber}, 0.85)`);

      // Subtle vertical integrity sweep inside enclave
      const sweepX = outerPad + 12 + (((clock * 22) % Math.max(60, width - outerPad * 2 - 24)));
      const sweepGrad = ctx.createLinearGradient(sweepX - 28, 0, sweepX + 2, 0);
      sweepGrad.addColorStop(0, `rgba(${amber}, 0)`);
      sweepGrad.addColorStop(1, `rgba(${amber}, ${isLight ? 0.1 : 0.12})`);
      ctx.fillStyle = sweepGrad;
      ctx.fillRect(sweepX - 28, outerPad + 4, 30, height - outerPad * 2 - 8);

      // Enclave header micro label
      ctx.font = "700 8.5px ui-monospace, SFMono-Regular, Menlo, monospace";
      ctx.fillStyle = `rgba(${amber}, 0.9)`;
      ctx.fillText("HARDENED AIR-GAP ENCLAVE · FAIL-CLOSED PERIMETER", 22, 26);

      ctx.textAlign = "right";
      ctx.fillStyle = `rgba(${emerald}, 0.88)`;
      ctx.fillText("ZERO BACKFLOW", width - 22, 26);
      ctx.textAlign = "left";

      const rects = chamberRects();

      // Draw one-way optical diode conduits between chambers
      for (let i = 0; i < 2; i++) {
        const a = rects[i];
        const b = rects[i + 1];
        const yMid = a.cy;
        const rgb = i === 0 ? amber : emerald;

        ctx.beginPath();
        ctx.moveTo(a.x + a.w, yMid);
        ctx.lineTo(b.x, yMid);
        ctx.strokeStyle = `rgba(${rgb}, 0.55)`;
        ctx.lineWidth = 2;
        ctx.stroke();

        // Animated chevron arrow pointing strictly right (optical diode)
        const midX = (a.x + a.w + b.x) * 0.5 + Math.sin(clock * 2.5 + i) * 3;
        ctx.beginPath();
        ctx.moveTo(midX - 4, yMid - 5);
        ctx.lineTo(midX + 2, yMid);
        ctx.lineTo(midX - 4, yMid + 5);
        ctx.strokeStyle = `rgba(${rgb}, 0.92)`;
        ctx.lineWidth = 1.6;
        ctx.stroke();
      }

      // Draw 3 bulkhead chambers
      rects.forEach((r, idx) => {
        const isHov = hoveredChamber === idx;
        const rgb = idx === 0 ? amber : idx === 1 ? (lockFlash > 0.2 ? alert : cyan) : emerald;

        drawChamferRect(r.x, r.y, r.w, r.h, 8);
        ctx.fillStyle = isLight
          ? `rgba(255, 255, 255, ${isHov ? 0.98 : 0.9})`
          : `rgba(5, 7, 12, ${isHov ? 0.96 : 0.88})`;
        ctx.fill();
        ctx.strokeStyle = `rgba(${rgb}, ${isHov ? 0.95 : 0.55})`;
        ctx.lineWidth = isHov ? 1.8 : 1.3;
        ctx.stroke();

        // Chamber ID + title
        ctx.textAlign = "center";
        ctx.font = "700 8px ui-monospace, SFMono-Regular, Menlo, monospace";
        ctx.fillStyle = `rgba(${rgb}, 0.82)`;
        ctx.fillText(`${CHAMBERS[idx].id} · ${CHAMBERS[idx].title}`, r.cx, r.y + 18);

        // Unique live mechanism inside each bulkhead
        if (idx === 0) {
          // 01 CUSTODY: Rotating hexagonal HSM key core
          ctx.save();
          ctx.translate(r.cx, r.cy - 2);
          ctx.rotate(clock * 0.4);
          ctx.beginPath();
          for (let k = 0; k < 6; k++) {
            const ang = (k * Math.PI) / 3;
            const px = Math.cos(ang) * 24;
            const py = Math.sin(ang) * 24;
            if (k === 0) ctx.moveTo(px, py);
            else ctx.lineTo(px, py);
          }
          ctx.closePath();
          ctx.strokeStyle = `rgba(${amber}, 0.85)`;
          ctx.lineWidth = 1.5;
          ctx.stroke();
          ctx.restore();

          ctx.beginPath();
          ctx.arc(r.cx, r.cy - 2, 11, 0, Math.PI * 2);
          ctx.fillStyle = `rgba(${amber}, ${0.22 + Math.sin(clock * 3) * 0.1})`;
          ctx.fill();
          ctx.strokeStyle = `rgba(${amber}, 0.95)`;
          ctx.lineWidth = 1.4;
          ctx.stroke();

          ctx.beginPath();
          ctx.arc(r.cx, r.cy - 2, 3.5, 0, Math.PI * 2);
          ctx.fillStyle = `rgba(${amber}, 1)`;
          ctx.fill();
        } else if (idx === 1) {
          // 02 INTERCEPT: Tactical revocation reticle
          const retR = 23;
          ctx.beginPath();
          ctx.arc(r.cx, r.cy - 2, retR, 0, Math.PI * 2);
          ctx.strokeStyle = `rgba(${rgb}, 0.65)`;
          ctx.setLineDash([5, 4]);
          ctx.lineWidth = 1.3;
          ctx.stroke();
          ctx.setLineDash([]);

          ctx.save();
          ctx.translate(r.cx, r.cy - 2);
          ctx.rotate(-clock * 0.55);
          ctx.strokeStyle = `rgba(${rgb}, 0.9)`;
          ctx.lineWidth = 1.3;
          ctx.beginPath();
          ctx.moveTo(-16, 0); ctx.lineTo(-6, 0);
          ctx.moveTo(6, 0); ctx.lineTo(16, 0);
          ctx.moveTo(0, -16); ctx.lineTo(0, -6);
          ctx.moveTo(0, 6); ctx.lineTo(0, 16);
          ctx.stroke();
          ctx.restore();

          ctx.beginPath();
          ctx.arc(r.cx, r.cy - 2, 4, 0, Math.PI * 2);
          ctx.fillStyle = `rgba(${rgb}, 0.95)`;
          ctx.fill();
        } else {
          // 03 PQ RECEIPT: 5-flag seal matrix bars
          const barW = 7;
          const barGap = 5;
          const totalW = 5 * barW + 4 * barGap;
          const startX = r.cx - totalW * 0.5;
          for (let b = 0; b < 5; b++) {
            const hMax = 28 + (b === 2 ? 10 : b === 1 || b === 3 ? 5 : 0);
            const lit = b < sealedFlags;
            const pulseH = hMax * (0.82 + Math.sin(clock * 2.2 + b * 0.6) * 0.14);
            ctx.fillStyle = lit ? `rgba(${emerald}, 0.88)` : `rgba(${slate}, 0.25)`;
            ctx.fillRect(startX + b * (barW + barGap), r.cy + 16 - pulseH, barW, pulseH);
          }
        }

        // Sub-caption
        ctx.font = "600 7.5px ui-monospace, SFMono-Regular, Menlo, monospace";
        ctx.fillStyle = `rgba(${slate}, 0.88)`;
        ctx.fillText(CHAMBERS[idx].sub, r.cx, r.y + r.h - 12);
        ctx.textAlign = "left";
      });

      // Update & draw command integrity pulses through the 3 bulkheads
      for (let i = pulses.length - 1; i >= 0; i--) {
        const p = pulses[i];
        if (step) {
          if (p.stage === 0) {
            p.x += 2.3;
            if (p.x >= rects[1].cx) {
              p.stage = 1;
              p.timer = 0;
            }
          } else if (p.stage === 1) {
            p.timer += 1;
            if (p.timer >= 20) {
              if (p.tampered) {
                p.stage = 3;
                lockFlash = 1;
                blockedCount += 1;
                sealedFlags = Math.max(2, sealedFlags - 1);
              } else {
                p.stage = 2;
                sealedFlags = 5;
              }
            }
          } else if (p.stage === 2) {
            p.x += 2.6;
            if (p.x >= rects[2].cx) {
              p.stage = 3;
              sealedCount += 1;
              p.alpha = 0.9;
            }
          } else {
            p.alpha -= 0.05;
            if (p.alpha <= 0) {
              pulses.splice(i, 1);
              continue;
            }
          }
        }

        const prgb = p.tampered && p.stage >= 1 ? alert : p.stage === 2 ? emerald : amber;
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.stage === 1 ? 5.5 : 4, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(${prgb}, ${p.alpha})`;
        ctx.shadowColor = `rgba(${prgb}, 0.9)`;
        ctx.shadowBlur = 11;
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
      canvas.removeEventListener("pointermove", onPointerMove);
      canvas.removeEventListener("pointerleave", onPointerLeave);
      mq.removeEventListener("change", onMq);
    };
  });
</script>

<div class="sdv-wrap">
  <canvas
    bind:this={canvasEl}
    class="sdv-canvas"
    aria-label="Hardened post-quantum air-gap enclave showing HSM custody, revocation intercept, and 5-flag PQ receipt sealing"
  ></canvas>
  <div class="sdv-footer mono">
    <span class="sdv-pill ok">ENCLAVE SEALED · {sealedCount.toLocaleString()}</span>
    <span class="sdv-pill warn">TAMPER BLOCKED · {blockedCount.toLocaleString()}</span>
    <span class="sdv-note">
      {hoveredChamber >= 0 ? `${CHAMBERS[hoveredChamber].id} ${CHAMBERS[hoveredChamber].title}: ${CHAMBERS[hoveredChamber].detail}` : "HOVER ANY BULKHEAD TO INSPECT"}
    </span>
  </div>
</div>

<style>
  .sdv-wrap {
    display: grid;
    gap: 8px;
    width: 100%;
  }

  .sdv-canvas {
    width: 100%;
    height: 268px;
    display: block;
    border-radius: 10px;
    background: rgb(var(--pal-05070c) / 0.88);
    border: 1px solid rgb(var(--pal-f59e0b) / 0.34);
    cursor: crosshair;
  }

  :global([data-theme="light"]) .sdv-canvas {
    background: rgb(var(--pal-ffffff) / 0.96);
    border-color: rgb(var(--pal-0f172a) / 0.16);
  }

  .sdv-footer {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    font-size: 9.5px;
    letter-spacing: 0.08em;
  }

  .sdv-pill {
    padding: 3px 8px;
    border-radius: 999px;
    font-weight: 700;
    border: 1px solid transparent;
  }

  .sdv-pill.ok {
    color: rgb(var(--pal-3df08a));
    border-color: rgb(var(--pal-3df08a) / 0.45);
    background: rgb(var(--pal-3df08a) / 0.08);
  }

  .sdv-pill.warn {
    color: rgb(var(--pal-f59e0b));
    border-color: rgb(var(--pal-f59e0b) / 0.45);
    background: rgb(var(--pal-f59e0b) / 0.08);
  }

  .sdv-note {
    margin-left: auto;
    opacity: 0.75;
  }

  @media (max-width: 640px) {
    .sdv-note {
      margin-left: 0;
    }
  }
</style>
