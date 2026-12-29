<script lang="ts">
  import { onMount } from "svelte";

  let {
    motionPaused = false,
  }: {
    motionPaused?: boolean;
  } = $props();

  let canvasEl = $state<HTMLCanvasElement | null>(null);
  let reducedMotion = $state(false);
  let hoveredNode = $state<number>(-1);
  let gatedCount = $state(92418);
  let breakerCount = $state(19);

  const NODES = [
    { name: "ERP / SAP", role: "LEDGER MUTATIONS", angle: -Math.PI * 0.5 },
    { name: "PROCUREMENT", role: "PO AUTO-APPROVE", angle: -Math.PI / 6 },
    { name: "CLOUD INFRA", role: "IAC & IAM DEPLOY", angle: Math.PI / 6 },
    { name: "CRM / OPS", role: "CUSTOMER ACTIONS", angle: Math.PI * 0.5 },
    { name: "FINOPS API", role: "BUDGET REALLOC", angle: (5 * Math.PI) / 6 },
    { name: "AI COPILOTS", role: "MULTI-AGENT BUS", angle: -(5 * Math.PI) / 6 },
  ] as const;

  function readTokenRgb(name: string, fallback: string): string {
    if (typeof window === "undefined") return fallback;
    const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    return v ? v.replace(/\s+/g, ", ") : fallback;
  }

  interface AgentPulse {
    nodeIdx: number;
    targetIdx: number;
    t: number;
    speed: number;
    stage: "toCore" | "toTarget" | "tripped";
    anomalous: boolean;
    alpha: number;
  }

  interface BreakerArc {
    angle: number;
    life: number;
    maxLife: number;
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
    let coreFlash = 0;
    let lastTrip = false;

    const pulses: AgentPulse[] = [];
    const breakers: BreakerArc[] = [];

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

    function nodePos(idx: number) {
      const cx = width * 0.5;
      const cy = height * 0.5;
      const rx = Math.min(width * 0.36, 195);
      const ry = Math.min(height * 0.38, 102);
      const a = NODES[idx].angle;
      return { x: cx + Math.cos(a) * rx, y: cy + Math.sin(a) * ry };
    }

    function onPointerMove(e: PointerEvent) {
      const rect = canvas.getBoundingClientRect();
      const px = e.clientX - rect.left;
      const py = e.clientY - rect.top;
      let best = -1;
      let bestDist = 42;
      for (let i = 0; i < NODES.length; i++) {
        const p = nodePos(i);
        const d = Math.hypot(px - p.x, py - p.y);
        if (d < bestDist) {
          bestDist = d;
          best = i;
        }
      }
      hoveredNode = best;
    }

    function onPointerLeave() {
      hoveredNode = -1;
    }

    canvas.addEventListener("pointermove", onPointerMove);
    canvas.addEventListener("pointerleave", onPointerLeave);

    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(canvas);

    function spawnPulse() {
      const nodeIdx = Math.floor(Math.random() * NODES.length);
      let targetIdx = Math.floor(Math.random() * NODES.length);
      if (targetIdx === nodeIdx) targetIdx = (targetIdx + 1) % NODES.length;
      const anomalous = Math.random() < (nodeIdx === 5 ? 0.24 : 0.11);
      pulses.push({
        nodeIdx,
        targetIdx,
        t: 0,
        speed: 0.014 + Math.random() * 0.012,
        stage: "toCore",
        anomalous,
        alpha: 0.96,
      });
    }

    for (let i = 0; i < 8; i++) spawnPulse();

    function drawHex(cx: number, cy: number, r: number, rot: number) {
      ctx.beginPath();
      for (let i = 0; i < 6; i++) {
        const a = rot + (i * Math.PI) / 3;
        const x = cx + Math.cos(a) * r;
        const y = cy + Math.sin(a) * r;
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.closePath();
    }

    function renderFrame(step: boolean) {
      if (step) {
        clock += 0.02;
        coreFlash = Math.max(0, coreFlash - 0.04);
        if (pulses.length < 13 && Math.random() < 0.075) spawnPulse();
      }

      const isLight = document.documentElement.getAttribute("data-theme") === "light";
      const cyan = readTokenRgb("--pal-00e5ff", "0, 229, 255");
      const emerald = readTokenRgb("--pal-3df08a", "61, 240, 138");
      const amber = readTokenRgb("--pal-f59e0b", "245, 158, 11");
      const alert = readTokenRgb("--pal-ef4444", "239, 68, 68");
      const slate = readTokenRgb("--pal-94a3b8", "148, 163, 184");

      const cx = width * 0.5;
      const cy = height * 0.5;

      ctx.clearRect(0, 0, width, height);

      // Subtle concentric radar/envelope ellipses
      for (let r = 1; r <= 2; r++) {
        ctx.beginPath();
        ctx.ellipse(cx, cy, Math.min(width * 0.36, 195) * (r * 0.5), Math.min(height * 0.38, 102) * (r * 0.5), 0, 0, Math.PI * 2);
        ctx.strokeStyle = `rgba(${slate}, ${isLight ? 0.16 : 0.09})`;
        ctx.setLineDash([3, 6]);
        ctx.lineWidth = 1;
        ctx.stroke();
      }
      ctx.setLineDash([]);

      // Draw outer mesh ring between adjacent enterprise nodes
      ctx.beginPath();
      for (let i = 0; i < NODES.length; i++) {
        const p = nodePos(i);
        if (i === 0) ctx.moveTo(p.x, p.y);
        else ctx.lineTo(p.x, p.y);
      }
      ctx.closePath();
      ctx.strokeStyle = `rgba(${slate}, ${isLight ? 0.2 : 0.14})`;
      ctx.lineWidth = 1;
      ctx.stroke();

      // Draw spoke filaments from each node to central policy envelope
      for (let i = 0; i < NODES.length; i++) {
        const p = nodePos(i);
        const isHov = hoveredNode === i;
        ctx.beginPath();
        ctx.moveTo(p.x, p.y);
        ctx.lineTo(cx, cy);
        ctx.strokeStyle = `rgba(${isHov ? cyan : slate}, ${isHov ? 0.78 : isLight ? 0.28 : 0.2})`;
        ctx.lineWidth = isHov ? 2 : 1.1;
        ctx.stroke();
      }

      // Central policy envelope glow
      const coreRgb = coreFlash > 0.15 && lastTrip ? alert : cyan;
      const aura = ctx.createRadialGradient(cx, cy, 4, cx, cy, 68);
      aura.addColorStop(0, `rgba(${coreRgb}, ${(isLight ? 0.16 : 0.24) + coreFlash * 0.2})`);
      aura.addColorStop(1, `rgba(${coreRgb}, 0)`);
      ctx.fillStyle = aura;
      ctx.fillRect(cx - 72, cy - 72, 144, 144);

      // Rotating outer dashed policy ring
      ctx.save();
      ctx.translate(cx, cy);
      ctx.rotate(clock * 0.35);
      ctx.beginPath();
      ctx.arc(0, 0, 38, 0, Math.PI * 2);
      ctx.strokeStyle = `rgba(${cyan}, 0.42)`;
      ctx.setLineDash([8, 6]);
      ctx.lineWidth = 1.25;
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.restore();

      // Active circuit-breaker arcs when anomalous agent calls are halted
      for (let i = breakers.length - 1; i >= 0; i--) {
        const b = breakers[i];
        if (step) {
          b.life += 1;
          if (b.life >= b.maxLife) {
            breakers.splice(i, 1);
            continue;
          }
        }
        const a = Math.max(0, 1 - b.life / b.maxLife);
        ctx.beginPath();
        ctx.arc(cx, cy, 41 + (b.life / b.maxLife) * 8, b.angle - 0.55, b.angle + 0.55);
        ctx.strokeStyle = `rgba(${alert}, ${a})`;
        ctx.lineWidth = 2.6;
        ctx.shadowColor = `rgba(${alert}, 0.85)`;
        ctx.shadowBlur = 10;
        ctx.stroke();
        ctx.shadowBlur = 0;
      }

      // Central Harmos Policy Hex
      drawHex(cx, cy, 29, clock * -0.18);
      ctx.fillStyle = isLight ? "rgba(255,255,255,0.95)" : "rgba(5,7,12,0.94)";
      ctx.fill();
      ctx.strokeStyle = `rgba(${coreRgb}, 0.88)`;
      ctx.lineWidth = 1.7;
      ctx.stroke();

      ctx.font = "700 8px ui-monospace, SFMono-Regular, Menlo, monospace";
      ctx.fillStyle = `rgba(${coreRgb}, 0.95)`;
      ctx.textAlign = "center";
      ctx.fillText("POLICY", cx, cy - 1);
      ctx.fillText("GATE", cx, cy + 9);
      ctx.textAlign = "left";

      // Update & draw agent API pulses
      for (let i = pulses.length - 1; i >= 0; i--) {
        const ap = pulses[i];
        const src = nodePos(ap.nodeIdx);
        const dst = nodePos(ap.targetIdx);

        if (step) {
          ap.t += ap.speed;
          if (ap.stage === "toCore" && ap.t >= 0.82) {
            if (ap.anomalous) {
              ap.stage = "tripped";
              ap.t = 0.82;
              breakerCount += 1;
              lastTrip = true;
              coreFlash = 1;
              breakers.push({
                angle: Math.atan2(src.y - cy, src.x - cx),
                life: 0,
                maxLife: 28,
              });
            } else if (ap.t >= 1) {
              ap.stage = "toTarget";
              ap.t = 0;
              gatedCount += 1;
              lastTrip = false;
              coreFlash = Math.max(coreFlash, 0.35);
            }
          } else if (ap.stage === "toTarget" && ap.t >= 1) {
            pulses.splice(i, 1);
            continue;
          } else if (ap.stage === "tripped") {
            ap.alpha -= 0.045;
            if (ap.alpha <= 0) {
              pulses.splice(i, 1);
              continue;
            }
          }
        }

        let px = cx;
        let py = cy;
        if (ap.stage === "toCore" || ap.stage === "tripped") {
          px = src.x + (cx - src.x) * ap.t;
          py = src.y + (cy - src.y) * ap.t;
        } else {
          px = cx + (dst.x - cx) * ap.t;
          py = cy + (dst.y - cy) * ap.t;
        }

        const rgb = ap.stage === "tripped" ? alert : ap.stage === "toTarget" ? emerald : cyan;
        ctx.beginPath();
        ctx.arc(px, py, ap.stage === "tripped" ? 4 : 3.2, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(${rgb}, ${ap.alpha})`;
        ctx.shadowColor = `rgba(${rgb}, 0.85)`;
        ctx.shadowBlur = 9;
        ctx.fill();
        ctx.shadowBlur = 0;
      }

      // Draw 6 Enterprise Nodes
      for (let i = 0; i < NODES.length; i++) {
        const p = nodePos(i);
        const isHov = hoveredNode === i;
        const isAgent = i === 5;
        const rgb = isHov ? cyan : isAgent ? amber : emerald;

        ctx.beginPath();
        ctx.arc(p.x, p.y, isHov ? 11 : 8, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(${rgb}, ${isHov ? 0.24 : 0.12})`;
        ctx.fill();
        ctx.strokeStyle = `rgba(${rgb}, ${isHov ? 0.95 : 0.68})`;
        ctx.lineWidth = isHov ? 1.8 : 1.25;
        ctx.stroke();

        ctx.beginPath();
        ctx.arc(p.x, p.y, 2.8, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(${rgb}, 0.98)`;
        ctx.fill();

        const labelY = p.y < cy ? p.y - 16 : p.y + 20;
        ctx.textAlign = "center";
        ctx.font = "700 8.5px ui-monospace, SFMono-Regular, Menlo, monospace";
        ctx.fillStyle = isLight ? `rgba(15, 23, 42, ${isHov ? 1 : 0.88})` : `rgba(232, 236, 241, ${isHov ? 1 : 0.86})`;
        ctx.fillText(NODES[i].name, p.x, labelY);
        ctx.textAlign = "left";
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

<div class="sev-wrap">
  <canvas
    bind:this={canvasEl}
    class="sev-canvas"
    aria-label="Live Fortune 500 autonomous AI and API command mesh showing six enterprise systems routed through the Harmos policy gate with active circuit breakers"
  ></canvas>
  <div class="sev-footer mono">
    <span class="sev-pill ok">GATED CALLS · {gatedCount.toLocaleString()}</span>
    <span class="sev-pill trip">BREAKERS TRIPPED · {breakerCount.toLocaleString()}</span>
    <span class="sev-note">
      {hoveredNode >= 0 ? `NODE: ${NODES[hoveredNode].name} (${NODES[hoveredNode].role})` : "HOVER ANY NODE TO INSPECT"}
    </span>
  </div>
</div>

<style>
  .sev-wrap {
    display: grid;
    gap: 8px;
    width: 100%;
  }

  .sev-canvas {
    width: 100%;
    height: 268px;
    display: block;
    border-radius: 10px;
    background: rgb(var(--pal-05070c) / 0.86);
    border: 1px solid rgb(var(--pal-00e5ff) / 0.24);
    cursor: crosshair;
  }

  :global([data-theme="light"]) .sev-canvas {
    background: rgb(var(--pal-ffffff) / 0.96);
    border-color: rgb(var(--pal-0f172a) / 0.14);
  }

  .sev-footer {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    font-size: 9.5px;
    letter-spacing: 0.08em;
  }

  .sev-pill {
    padding: 3px 8px;
    border-radius: 999px;
    font-weight: 700;
    border: 1px solid transparent;
  }

  .sev-pill.ok {
    color: rgb(var(--pal-3df08a));
    border-color: rgb(var(--pal-3df08a) / 0.45);
    background: rgb(var(--pal-3df08a) / 0.08);
  }

  .sev-pill.trip {
    color: rgb(var(--pal-f59e0b));
    border-color: rgb(var(--pal-f59e0b) / 0.45);
    background: rgb(var(--pal-f59e0b) / 0.08);
  }

  .sev-note {
    margin-left: auto;
    opacity: 0.72;
  }

  @media (max-width: 640px) {
    .sev-note {
      margin-left: 0;
    }
  }
</style>
