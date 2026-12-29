<script lang="ts">
  import { onMount } from "svelte";
  import type { AskCard, AskHistoryRow } from "../lib/ask.api";

  let {
    submitting = false,
    activeCard = null,
    historyRows = [],
    charPct = 0,
    refusalCount = 0,
  }: {
    submitting?: boolean;
    activeCard?: AskCard | null;
    historyRows?: AskHistoryRow[];
    charPct?: number;
    refusalCount?: number;
  } = $props();

  let motionPaused = $state(false);
  let canvasEl = $state<HTMLCanvasElement | null>(null);
  let reducedMotion = $state(false);

  const gateState = $derived.by(() => {
    if (submitting) return { label: "SCANNING INSTRUCTION", tone: "proof" as const };
    const state = activeCard?.verdict?.state?.toUpperCase() || "";
    if (!state) return { label: "GATE ARMED · STANDBY", tone: "proof" as const };
    if (state.includes("DO_NOT_USE") || state.includes("REFUSE") || state.includes("HALT")) {
      return { label: "HALTED · " + state, tone: "alert" as const };
    }
    if (state.includes("CHECK") || state.includes("CAUTION") || state.includes("ABSTAIN")) {
      return { label: "FLAGGED · " + state, tone: "amber" as const };
    }
    return { label: "VERIFIED · " + state, tone: "intel" as const };
  });

  const breakdown = $derived.by(() => {
    const counts = { clear: 0, caution: 0, halt: 0 };
    for (const row of historyRows) {
      const state = (row.verdict_state || "").toUpperCase();
      if (state.includes("DO_NOT_USE") || state.includes("REFUSE") || state.includes("HALT")) counts.halt += 1;
      else if (state.includes("CHECK") || state.includes("CAUTION") || state.includes("ABSTAIN")) counts.caution += 1;
      else counts.clear += 1;
    }
    const total = historyRows.length;
    const circumference = 2 * Math.PI * 34;
    if (total === 0) {
      return {
        total,
        counts,
        C: circumference,
        clearLen: 0,
        cautionLen: 0,
        haltLen: 0,
        clearPct: 0,
        cautionPct: 0,
        haltPct: 0,
      };
    }
    return {
      total,
      counts,
      C: circumference,
      clearLen: (counts.clear / total) * circumference,
      cautionLen: (counts.caution / total) * circumference,
      haltLen: (counts.halt / total) * circumference,
      clearPct: (counts.clear / total) * 100,
      cautionPct: (counts.caution / total) * 100,
      haltPct: (counts.halt / total) * 100,
    };
  });

  function toggleMotion(): void {
    motionPaused = !motionPaused;
  }

  type PacketKind = "clear" | "caution" | "halt";
  interface Packet {
    x: number;
    y: number;
    vx: number;
    vy: number;
    r: number;
    kind: PacketKind;
    phase: "in" | "pass" | "deflect";
    alpha: number;
    trail: { x: number; y: number }[];
  }
  interface Ripple {
    x: number;
    y: number;
    r: number;
    maxR: number;
    alpha: number;
    kind: PacketKind;
  }
  interface Spark {
    x: number;
    y: number;
    vx: number;
    vy: number;
    life: number;
    maxLife: number;
    kind: PacketKind;
  }

  function readTokenRgb(name: string, fallback: string): string {
    if (typeof window === "undefined") return fallback;
    const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    return v ? v.replace(/\s+/g, ", ") : fallback;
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
    let width = 600;
    let height = 250;
    let shieldPulse = 0;

    const packets: Packet[] = [];
    const ripples: Ripple[] = [];
    const sparks: Spark[] = [];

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

    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(canvas);

    function shieldXAt(y: number, time: number): number {
      const norm = (y - height * 0.5) / (height * 0.5);
      const curve = -28 * norm * norm + 14;
      const wave = Math.sin(y * 0.045 - time * 2.4) * (submitting ? 4.5 : 2.1);
      return width * 0.52 + curve + wave;
    }

    function pickKind(): PacketKind {
      const tone = gateState.tone;
      const r = Math.random();
      if (tone === "alert") {
        if (r < 0.62) return "halt";
        if (r < 0.84) return "caution";
        return "clear";
      }
      if (tone === "amber") {
        if (r < 0.25) return "halt";
        if (r < 0.76) return "caution";
        return "clear";
      }
      if (tone === "intel") {
        if (r < 0.08) return "halt";
        if (r < 0.22) return "caution";
        return "clear";
      }
      // Standby mixes proportionally from live refusal pressure
      const haltBias = Math.min(0.45, 0.16 + refusalCount * 0.03);
      if (r < haltBias) return "halt";
      if (r < haltBias + 0.24) return "caution";
      return "clear";
    }

    function spawnPacket(initialX?: number) {
      const kind = pickKind();
      const laneMargin = 26;
      const y = laneMargin + Math.random() * Math.max(40, height - laneMargin * 2);
      const speedBase = submitting ? 3.9 : 2.3;
      const speedBoost = Math.min(1.8, (charPct / 100) * 1.4);
      const vx = speedBase + speedBoost + Math.random() * 1.1;
      packets.push({
        x: initialX ?? -16,
        y,
        vx,
        vy: (Math.random() - 0.5) * 0.22,
        r: kind === "halt" ? 3.2 : kind === "caution" ? 2.7 : 2.4,
        kind,
        phase: "in",
        alpha: 0.92,
        trail: [],
      });
    }

    for (let i = 0; i < 20; i++) {
      spawnPacket(Math.random() * (width * 0.45));
    }

    function colorFor(kind: PacketKind, cyan: string, emerald: string, amber: string, alert: string): string {
      if (kind === "clear") return emerald;
      if (kind === "caution") return amber;
      return alert || amber;
    }

    function renderFrame(step: boolean) {
      const isLight = document.documentElement.getAttribute("data-theme") === "light";
      const cyan = readTokenRgb("--pal-00e5ff", "0, 229, 255");
      const emerald = readTokenRgb("--pal-3df08a", "61, 240, 138");
      const amber = readTokenRgb("--pal-f59e0b", "245, 158, 11");
      const alert = readTokenRgb("--pal-ef4444", "239, 68, 68");
      const slate = readTokenRgb("--pal-94a3b8", "148, 163, 184");

      const toneRgb =
        gateState.tone === "alert"
          ? alert
          : gateState.tone === "amber"
            ? amber
            : gateState.tone === "intel"
              ? emerald
              : cyan;

      ctx.clearRect(0, 0, width, height);

      // Subtle depth background grid
      ctx.strokeStyle = `rgba(${slate}, ${isLight ? 0.14 : 0.08})`;
      ctx.lineWidth = 1;
      for (let gx = 32; gx < width; gx += 44) {
        ctx.beginPath();
        ctx.moveTo(gx, 0);
        ctx.lineTo(gx, height);
        ctx.stroke();
      }
      for (let gy = 28; gy < height; gy += 36) {
        ctx.beginPath();
        ctx.moveTo(0, gy);
        ctx.lineTo(width, gy);
        ctx.stroke();
      }

      // Faint directional guide lines on ingress side
      ctx.strokeStyle = `rgba(${cyan}, ${isLight ? 0.18 : 0.1})`;
      ctx.lineWidth = 1;
      for (let i = 1; i <= 5; i++) {
        const y = (height / 6) * i;
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(shieldXAt(y, t) - 18, y);
        ctx.stroke();
      }

      // Curved ambient shield glow aura
      const auraX = width * 0.52;
      const grad = ctx.createRadialGradient(auraX, height * 0.5, 8, auraX, height * 0.5, height * 0.65);
      grad.addColorStop(0, `rgba(${toneRgb}, ${(isLight ? 0.16 : 0.22) + shieldPulse * 0.22})`);
      grad.addColorStop(1, `rgba(${toneRgb}, 0)`);
      ctx.fillStyle = grad;
      ctx.fillRect(auraX - height * 0.7, 0, height * 1.4, height);

      // Reactive shield ribbons (3 layered splines)
      const layers = [
        { off: -10, lw: 1.1, a: 0.28 },
        { off: 0, lw: 2.6, a: 0.92 },
        { off: 9, lw: 1.2, a: 0.36 },
      ];
      for (const layer of layers) {
        ctx.beginPath();
        for (let y = 0; y <= height; y += 6) {
          const sx = shieldXAt(y, t) + layer.off;
          if (y === 0) ctx.moveTo(sx, y);
          else ctx.lineTo(sx, y);
        }
        ctx.strokeStyle = `rgba(${toneRgb}, ${Math.min(1, layer.a + shieldPulse * 0.2)})`;
        ctx.lineWidth = layer.lw;
        ctx.shadowColor = `rgba(${toneRgb}, 0.7)`;
        ctx.shadowBlur = layer.off === 0 ? 14 : 4;
        ctx.stroke();
      }
      ctx.shadowBlur = 0;

      // Shield scan ticks
      ctx.strokeStyle = `rgba(${toneRgb}, 0.42)`;
      ctx.lineWidth = 1;
      for (let y = 14; y < height - 10; y += 16) {
        const sx = shieldXAt(y, t);
        const tickLen = 4 + Math.sin(y * 0.12 + t * 4) * 3;
        ctx.beginPath();
        ctx.moveTo(sx - tickLen, y);
        ctx.lineTo(sx + tickLen, y);
        ctx.stroke();
      }

      if (step) {
        t += 0.025;
        shieldPulse = Math.max(0, shieldPulse - 0.035);
        const spawnTarget = submitting ? 32 : 20 + Math.min(10, Math.round(charPct / 12));
        if (packets.length < spawnTarget && Math.random() < (submitting ? 0.55 : 0.32)) {
          spawnPacket();
        }
      }

      // Update & draw packets
      for (let i = packets.length - 1; i >= 0; i--) {
        const p = packets[i];
        const rgb =
          p.phase === "in"
            ? cyan
            : colorFor(p.kind, cyan, emerald, amber, alert);

        if (step) {
          p.trail.push({ x: p.x, y: p.y });
          if (p.trail.length > (submitting ? 11 : 8)) p.trail.shift();
          p.x += p.vx;
          p.y += p.vy;

          const sx = shieldXAt(p.y, t);
          if (p.phase === "in" && p.x >= sx - 2) {
            if (p.kind === "halt") {
              p.phase = "deflect";
              p.x = sx - 3;
              p.vx = -(1.9 + Math.random() * 1.9);
              p.vy = (Math.random() - 0.5) * 3.8;
              shieldPulse = Math.min(1, shieldPulse + 0.32);
              ripples.push({ x: sx, y: p.y, r: 3, maxR: 38, alpha: 0.9, kind: "halt" });
              for (let s = 0; s < 6; s++) {
                const ang = Math.PI + (Math.random() - 0.5) * 2.1;
                const spd = 1.6 + Math.random() * 2.8;
                sparks.push({
                  x: sx - 2,
                  y: p.y,
                  vx: Math.cos(ang) * spd,
                  vy: Math.sin(ang) * spd,
                  life: 0,
                  maxLife: 18 + Math.random() * 14,
                  kind: "halt",
                });
              }
            } else if (p.kind === "caution") {
              p.phase = "pass";
              p.vx *= 0.68;
              p.vy = (Math.random() - 0.5) * 0.9;
              ripples.push({ x: sx, y: p.y, r: 3, maxR: 22, alpha: 0.6, kind: "caution" });
            } else {
              p.phase = "pass";
              p.vx *= 1.18;
              p.vy *= 0.4;
              ripples.push({ x: sx, y: p.y, r: 2, maxR: 16, alpha: 0.45, kind: "clear" });
            }
          }

          if (p.phase === "deflect") {
            p.alpha -= 0.022;
            p.vx *= 0.97;
          }
          if (p.x > width + 24 || p.x < -30 || p.y < -20 || p.y > height + 20 || p.alpha <= 0) {
            packets.splice(i, 1);
            continue;
          }
        }

        // Draw trail
        if (p.trail.length > 1) {
          for (let j = 1; j < p.trail.length; j++) {
            const frac = j / p.trail.length;
            ctx.beginPath();
            ctx.moveTo(p.trail[j - 1].x, p.trail[j - 1].y);
            ctx.lineTo(p.trail[j].x, p.trail[j].y);
            ctx.strokeStyle = `rgba(${rgb}, ${frac * 0.55 * p.alpha})`;
            ctx.lineWidth = Math.max(0.8, p.r * frac * 1.1);
            ctx.stroke();
          }
        }

        // Draw core packet head
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(${rgb}, ${p.alpha})`;
        ctx.shadowColor = `rgba(${rgb}, 0.85)`;
        ctx.shadowBlur = 9;
        ctx.fill();
        ctx.shadowBlur = 0;
      }

      // Draw expanding shield impact ripples
      for (let i = ripples.length - 1; i >= 0; i--) {
        const rp = ripples[i];
        const rgb = colorFor(rp.kind, cyan, emerald, amber, alert);
        if (step) {
          rp.r += 1.35;
          rp.alpha -= 0.032;
          if (rp.alpha <= 0 || rp.r > rp.maxR) {
            ripples.splice(i, 1);
            continue;
          }
        }
        ctx.beginPath();
        ctx.arc(rp.x, rp.y, rp.r, 0, Math.PI * 2);
        ctx.strokeStyle = `rgba(${rgb}, ${rp.alpha})`;
        ctx.lineWidth = 1.4;
        ctx.stroke();
      }

      // Draw deflection sparks
      for (let i = sparks.length - 1; i >= 0; i--) {
        const sp = sparks[i];
        const rgb = colorFor(sp.kind, cyan, emerald, amber, alert);
        if (step) {
          sp.x += sp.vx;
          sp.y += sp.vy;
          sp.vx *= 0.94;
          sp.vy *= 0.94;
          sp.life += 1;
          if (sp.life >= sp.maxLife) {
            sparks.splice(i, 1);
            continue;
          }
        }
        const a = Math.max(0, 1 - sp.life / sp.maxLife);
        ctx.fillStyle = `rgba(${rgb}, ${a})`;
        ctx.fillRect(sp.x - 1, sp.y - 1, 2.2, 2.2);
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
      mq.removeEventListener("change", onMq);
    };
  });
</script>

<section class="igv-grid" class:motion-paused={motionPaused} aria-label="Pre-settlement particle deflection shield and verdict telemetry">
  <article class="igv-card hud-panel holo-card proof glass-2 edge-hl">
    <header class="igv-head">
      <div class="igv-heading">
        <div class="micro">PRE-SETTLEMENT APERTURE · LIVE DEFLECTION SHIELD</div>
        <h2 class="hud-title font-display">INTERCEPTION CONDUIT</h2>
        <p>Incoming instructions refract cleanly when verified, compress under caution, or shatter and deflect on halt.</p>
      </div>
      <div class="igv-actions">
        <span
          class="badge mono"
          class:badge-proof={gateState.tone === "proof"}
          class:badge-intel={gateState.tone === "intel"}
          class:badge-amber={gateState.tone === "amber" || gateState.tone === "alert"}
        >
          {gateState.label}
        </span>
        <button class="igv-motion mono" type="button" onclick={toggleMotion} aria-pressed={motionPaused}>
          {motionPaused ? "RESUME MOTION" : "PAUSE MOTION"}
        </button>
      </div>
    </header>

    <div class="igv-canvas-shell" data-tone={gateState.tone}>
      <div class="igv-rail mono">
        <span>INGRESS STREAM</span>
        <span>REACTIVE POLICY BARRIER</span>
        <span>RECEIPT EGRESS</span>
      </div>
      <canvas
        bind:this={canvasEl}
        class="igv-canvas"
        aria-label="Real-time particle deflection shield showing permitted, flagged, and halted instruction packets"
      ></canvas>
      <div class="igv-legend mono">
        <span class="leg clear"><i></i>PASS / REFRACT</span>
        <span class="leg caution"><i></i>FLAG / COMPRESS</span>
        <span class="leg halt"><i></i>HALT / DEFLECT</span>
        <span class="leg-stat">REFUSALS: {refusalCount}</span>
      </div>
    </div>
  </article>

  <aside class="igv-side hud-panel glass-2 edge-hl" aria-label="Verdict distribution telemetry">
    <div class="micro">LIVE VERDICT DISTRIBUTION</div>
    <div class="igv-donut-wrap">
      <svg viewBox="0 0 120 120" class="igv-donut" role="img" aria-label="Live verdict distribution ring">
        <circle cx="60" cy="60" r="34" class="igv-donut-track" />
        <circle
          cx="60"
          cy="60"
          r="34"
          class="igv-donut-seg clear"
          stroke-dasharray={`${breakdown.clearLen} ${breakdown.C}`}
          stroke-dashoffset="0"
        />
        <circle
          cx="60"
          cy="60"
          r="34"
          class="igv-donut-seg caution"
          stroke-dasharray={`${breakdown.cautionLen} ${breakdown.C}`}
          stroke-dashoffset={-breakdown.clearLen}
        />
        <circle
          cx="60"
          cy="60"
          r="34"
          class="igv-donut-seg halt"
          stroke-dasharray={`${breakdown.haltLen} ${breakdown.C}`}
          stroke-dashoffset={-(breakdown.clearLen + breakdown.cautionLen)}
        />
        <text x="60" y="57" text-anchor="middle" class="igv-donut-num mono">{breakdown.total}</text>
        <text x="60" y="72" text-anchor="middle" class="igv-donut-lbl mono">EVENTS</text>
      </svg>
    </div>

    <div class="igv-bars mono">
      <div class="igv-bar-row">
        <span>CLEAR</span>
        <strong>{breakdown.counts.clear}</strong>
      </div>
      <div class="igv-bar-track"><i class="clear" style={`width:${breakdown.clearPct}%`}></i></div>

      <div class="igv-bar-row">
        <span>FLAGGED</span>
        <strong>{breakdown.counts.caution}</strong>
      </div>
      <div class="igv-bar-track"><i class="caution" style={`width:${breakdown.cautionPct}%`}></i></div>

      <div class="igv-bar-row">
        <span>HALTED</span>
        <strong>{breakdown.counts.halt}</strong>
      </div>
      <div class="igv-bar-track"><i class="halt" style={`width:${breakdown.haltPct}%`}></i></div>
    </div>

    <div class="igv-meta mono">
      <span>PAYLOAD LOAD</span>
      <strong>{Math.round(charPct)}%</strong>
    </div>
  </aside>
</section>

<style>
  .igv-grid {
    display: grid;
    grid-template-columns: minmax(0, 1.85fr) minmax(240px, 0.85fr);
    gap: 14px;
    align-items: stretch;
  }

  .igv-card,
  .igv-side {
    position: relative;
    padding: 1.1rem 1.2rem;
    display: flex;
    flex-direction: column;
    gap: 0.9rem;
    min-width: 0;
  }

  .igv-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: flex-start;
    gap: 10px;
  }

  .igv-heading p {
    margin: 4px 0 0;
    font-size: 12.5px;
    opacity: 0.82;
    max-width: 56ch;
  }

  .igv-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
  }

  .igv-motion {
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

  :global([data-theme="light"]) .igv-motion {
    background: rgb(var(--pal-ffffff));
    color: rgb(var(--pal-0f172a));
  }

  .igv-canvas-shell {
    position: relative;
    display: grid;
    gap: 8px;
    padding: 10px 12px;
    border-radius: 12px;
    border: 1px solid rgb(var(--pal-00e5ff) / 0.3);
    background: rgb(var(--pal-05070c) / 0.88);
    overflow: hidden;
  }

  :global([data-theme="light"]) .igv-canvas-shell {
    background: rgb(var(--pal-ffffff) / 0.96);
    border-color: rgb(var(--pal-0f172a) / 0.16);
  }

  .igv-canvas-shell[data-tone="alert"] {
    border-color: rgb(var(--pal-ef4444) / 0.6);
  }

  .igv-canvas-shell[data-tone="amber"] {
    border-color: rgb(var(--pal-f59e0b) / 0.55);
  }

  .igv-rail {
    display: flex;
    justify-content: space-between;
    font-size: 9.5px;
    letter-spacing: 0.14em;
    opacity: 0.72;
  }

  .igv-canvas {
    width: 100%;
    height: 248px;
    display: block;
    border-radius: 8px;
  }

  .igv-legend {
    display: flex;
    flex-wrap: wrap;
    gap: 14px;
    align-items: center;
    font-size: 10px;
    letter-spacing: 0.08em;
    opacity: 0.85;
  }

  .leg {
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }

  .leg i {
    width: 8px;
    height: 8px;
    border-radius: 999px;
    display: inline-block;
  }

  .leg.clear i { background: rgb(var(--pal-3df08a)); }
  .leg.caution i { background: rgb(var(--pal-f59e0b)); }
  .leg.halt i { background: rgb(var(--pal-ef4444)); }
  .leg-stat { margin-left: auto; opacity: 0.78; }

  .igv-donut-wrap {
    display: grid;
    place-items: center;
  }

  .igv-donut {
    width: 126px;
    height: 126px;
    transform: rotate(-90deg);
  }

  .igv-donut-track {
    fill: none;
    stroke: rgb(var(--pal-94a3b8) / 0.18);
    stroke-width: 9;
  }

  .igv-donut-seg {
    fill: none;
    stroke-width: 9;
    transition: stroke-dasharray 400ms ease-out, stroke-dashoffset 400ms ease-out;
  }

  .igv-donut-seg.clear { stroke: rgb(var(--pal-3df08a)); }
  .igv-donut-seg.caution { stroke: rgb(var(--pal-f59e0b)); }
  .igv-donut-seg.halt { stroke: rgb(var(--pal-ef4444)); }

  .igv-donut-num,
  .igv-donut-lbl {
    transform: rotate(90deg);
    transform-origin: 60px 60px;
    fill: currentColor;
  }

  .igv-donut-num { font-size: 20px; font-weight: 700; }
  .igv-donut-lbl { font-size: 9px; opacity: 0.72; letter-spacing: 0.1em; }

  .igv-bars {
    display: grid;
    gap: 6px;
    font-size: 11px;
  }

  .igv-bar-row {
    display: flex;
    justify-content: space-between;
  }

  .igv-bar-track {
    height: 6px;
    border-radius: 999px;
    background: rgb(var(--pal-94a3b8) / 0.16);
    overflow: hidden;
    margin-bottom: 4px;
  }

  .igv-bar-track i {
    display: block;
    height: 100%;
    transition: width 360ms ease-out;
  }

  .igv-bar-track i.clear { background: rgb(var(--pal-3df08a)); }
  .igv-bar-track i.caution { background: rgb(var(--pal-f59e0b)); }
  .igv-bar-track i.halt { background: rgb(var(--pal-ef4444)); }

  .igv-meta {
    margin-top: auto;
    padding-top: 8px;
    border-top: 1px solid rgb(var(--pal-94a3b8) / 0.2);
    display: flex;
    justify-content: space-between;
    font-size: 11px;
  }

  @media (max-width: 900px) {
    .igv-grid { grid-template-columns: 1fr; }
    .leg-stat { margin-left: 0; }
  }
</style>
