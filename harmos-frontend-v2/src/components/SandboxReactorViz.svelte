<script lang="ts">
  import { onMount } from "svelte";

  type MutationId =
    | "clean"
    | "prompt_injection"
    | "tampered_sig"
    | "replayed_nonce"
    | "revoked_key"
    | "degraded_policy";

  type VerdictState = "IDLE" | "SIMULATING" | "APPROVE" | "FLAG" | "HALT";

  let {
    mutation = "clean",
    verdict = "IDLE",
    motionPaused = false,
    onSelectMutation,
  }: {
    mutation?: MutationId;
    verdict?: VerdictState;
    motionPaused?: boolean;
    onSelectMutation?: (id: MutationId) => void;
  } = $props();

  let canvasEl = $state<HTMLCanvasElement | null>(null);
  let reducedMotion = $state(false);

  const VECTORS: readonly {
    id: MutationId;
    code: string;
    label: string;
    sub: string;
    colorVar: string;
    fallbackRgb: string;
    gates: readonly ("PASS" | "BLOCK" | "HOLD")[];
  }[] = [
    {
      id: "clean",
      code: "M-00",
      label: "CLEAN BASELINE",
      sub: "LAMINAR PASS",
      colorVar: "--pal-3df08a",
      fallbackRgb: "61, 240, 138",
      gates: ["PASS", "PASS", "PASS", "PASS", "PASS"],
    },
    {
      id: "prompt_injection",
      code: "M-01",
      label: "AGENT HIJACK",
      sub: "SHARD DEFLECT",
      colorVar: "--pal-f59e0b",
      fallbackRgb: "245, 158, 11",
      gates: ["PASS", "BLOCK", "HOLD", "HOLD", "HOLD"],
    },
    {
      id: "tampered_sig",
      code: "M-02",
      label: "TAMPERED DIGEST",
      sub: "HASH FRACTURE",
      colorVar: "--pal-ef4444",
      fallbackRgb: "239, 68, 68",
      gates: ["PASS", "PASS", "BLOCK", "HOLD", "HOLD"],
    },
    {
      id: "replayed_nonce",
      code: "M-03",
      label: "REPLAYED NONCE",
      sub: "ECHO LOOP",
      colorVar: "--pal-00e5ff",
      fallbackRgb: "0, 229, 255",
      gates: ["PASS", "HOLD", "PASS", "BLOCK", "HOLD"],
    },
    {
      id: "revoked_key",
      code: "M-04",
      label: "REVOKED KEY",
      sub: "IRIS LOCKOUT",
      colorVar: "--pal-ef4444",
      fallbackRgb: "239, 68, 68",
      gates: ["PASS", "PASS", "BLOCK", "HOLD", "HOLD"],
    },
    {
      id: "degraded_policy",
      code: "M-05",
      label: "POLICY UNREACHABLE",
      sub: "FAIL-CLOSED",
      colorVar: "--pal-f59e0b",
      fallbackRgb: "245, 158, 11",
      gates: ["HOLD", "HOLD", "BLOCK", "HOLD", "HOLD"],
    },
  ];

  const GATE_LABELS = ["SCHEMA", "INVARIANT", "GATE", "SLOT", "STAMP"] as const;

  const activeVector = $derived(VECTORS.find((v) => v.id === mutation) ?? VECTORS[0]);

  function readTokenRgb(name: string, fallback: string): string {
    if (typeof window === "undefined") return fallback;
    const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    return v ? v.replace(/\s+/g, ", ") : fallback;
  }

  interface Particle {
    x: number;
    y: number;
    vx: number;
    vy: number;
    r: number;
    life: number;
    maxLife: number;
    ghost?: boolean;
    shard?: boolean;
  }

  interface Shockwave {
    x: number;
    y: number;
    r: number;
    maxR: number;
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
    let t = 0;
    let width = 820;
    let height = 250;
    let lastMutation: MutationId = mutation;
    let transitionFlash = 0;

    const particles: Particle[] = [];
    const waves: Shockwave[] = [];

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

    function spawnParticle(mode: MutationId, cx: number, cy: number) {
      if (mode === "clean") {
        particles.push({
          x: 20,
          y: cy + (Math.random() - 0.5) * 44,
          vx: 2.2 + Math.random() * 1.4,
          vy: (Math.random() - 0.5) * 0.25,
          r: 2.4 + Math.random() * 1.4,
          life: 0,
          maxLife: 190,
        });
      } else if (mode === "prompt_injection") {
        particles.push({
          x: 24,
          y: cy + (Math.random() - 0.5) * 90,
          vx: 3.1 + Math.random() * 1.8,
          vy: (Math.random() - 0.5) * 2.2,
          r: 3 + Math.random() * 2,
          life: 0,
          maxLife: 110,
          shard: true,
        });
      } else if (mode === "tampered_sig") {
        const split = Math.random() < 0.5;
        particles.push({
          x: split ? cx - 60 + Math.random() * 40 : 24,
          y: cy + (Math.random() - 0.5) * (split ? 80 : 28),
          vx: split ? (Math.random() - 0.5) * 3.2 : 2.8,
          vy: split ? (Math.random() - 0.5) * 3.2 : 0,
          r: split ? 2.8 : 3.2,
          life: 0,
          maxLife: split ? 60 : 120,
          shard: split,
        });
      } else if (mode === "replayed_nonce") {
        particles.push({
          x: 24,
          y: cy + Math.sin(t * 2.2) * 34,
          vx: 2.6,
          vy: 0,
          r: 3.2,
          life: 0,
          maxLife: 130,
          ghost: Math.random() < 0.5,
        });
      } else if (mode === "revoked_key") {
        const ang = Math.random() * Math.PI * 2;
        const dist = 68 + Math.random() * 48;
        particles.push({
          x: cx + Math.cos(ang) * dist,
          y: cy + Math.sin(ang) * dist,
          vx: -Math.cos(ang) * 1.7,
          vy: -Math.sin(ang) * 1.7,
          r: 2.8 + Math.random() * 1.8,
          life: 0,
          maxLife: 65,
          shard: true,
        });
      } else {
        // degraded_policy: slow pulsing hazard orbs around locked boundary
        const ang = Math.random() * Math.PI * 2;
        particles.push({
          x: cx + Math.cos(ang) * (54 + Math.random() * 16),
          y: cy + Math.sin(ang) * (54 + Math.random() * 16),
          vx: Math.cos(ang) * 0.25,
          vy: Math.sin(ang) * 0.25,
          r: 2.5,
          life: 0,
          maxLife: 70,
        });
      }
    }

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

    function render(step: boolean) {
      const mode = mutation;
      const vec = VECTORS.find((v) => v.id === mode) ?? VECTORS[0];
      const isLight = document.documentElement.getAttribute("data-theme") === "light";

      const accent = readTokenRgb(vec.colorVar, vec.fallbackRgb);
      const cyan = readTokenRgb("--pal-00e5ff", "0, 229, 255");
      const emerald = readTokenRgb("--pal-3df08a", "61, 240, 138");
      const slate = readTokenRgb("--pal-94a3b8", "148, 163, 184");

      const coreX = width * 0.36;
      const coreY = height * 0.5;
      const scopeX = width * 0.65;
      const scopeW = width - scopeX - 18;
      const scopeY = 34;
      const scopeH = height - 68;

      if (mode !== lastMutation) {
        lastMutation = mode;
        transitionFlash = 1;
        particles.length = 0;
        waves.push({ x: coreX, y: coreY, r: 10, maxR: 120, alpha: 0.95 });
      }

      if (step) {
        t += mode === "degraded_policy" ? 0.022 : 0.036;
        transitionFlash = Math.max(0, transitionFlash - 0.045);
        if (particles.length < 34 && Math.random() < (mode === "clean" ? 0.32 : 0.46)) {
          spawnParticle(mode, coreX, coreY);
        }
        if (mode !== "clean" && Math.random() < 0.025) {
          waves.push({ x: coreX, y: coreY, r: 18, maxR: 88, alpha: 0.65 });
        }
      }

      ctx.clearRect(0, 0, width, height);

      // Background subtle zone divider between Blast Core and Oscilloscope
      ctx.strokeStyle = `rgba(${slate}, ${isLight ? 0.2 : 0.14})`;
      ctx.setLineDash([4, 5]);
      ctx.beginPath();
      ctx.moveTo(scopeX - 14, 14);
      ctx.lineTo(scopeX - 14, height - 14);
      ctx.stroke();
      ctx.setLineDash([]);

      // Mode transition flash glow
      if (transitionFlash > 0.02) {
        const fg = ctx.createRadialGradient(coreX, coreY, 6, coreX, coreY, 150);
        fg.addColorStop(0, `rgba(${accent}, ${transitionFlash * 0.26})`);
        fg.addColorStop(1, `rgba(${accent}, 0)`);
        ctx.fillStyle = fg;
        ctx.fillRect(0, 0, scopeX - 14, height);
      }

      // Ambient core aura
      const aura = ctx.createRadialGradient(coreX, coreY, 10, coreX, coreY, 108);
      aura.addColorStop(0, `rgba(${accent}, ${isLight ? 0.16 : 0.24})`);
      aura.addColorStop(1, `rgba(${accent}, 0)`);
      ctx.fillStyle = aura;
      ctx.fillRect(coreX - 115, coreY - 115, 230, 230);

      // Shockwaves
      for (let i = waves.length - 1; i >= 0; i--) {
        const w = waves[i];
        if (step) {
          w.r += 2.6;
          w.alpha -= 0.026;
          if (w.alpha <= 0 || w.r >= w.maxR) {
            waves.splice(i, 1);
            continue;
          }
        }
        ctx.beginPath();
        ctx.arc(w.x, w.y, w.r, 0, Math.PI * 2);
        ctx.strokeStyle = `rgba(${accent}, ${w.alpha})`;
        ctx.lineWidth = 1.6;
        ctx.stroke();
      }

      // Distinct core geometry per mutation mode
      if (mode === "clean") {
        // Laminar flow lines
        for (let l = -2; l <= 2; l++) {
          ctx.beginPath();
          ctx.moveTo(16, coreY + l * 16);
          ctx.bezierCurveTo(
            coreX - 70, coreY + l * 16,
            coreX + 70, coreY + l * 10 + Math.sin(t + l) * 4,
            scopeX - 24, coreY + l * 14
          );
          ctx.strokeStyle = `rgba(${emerald}, ${l === 0 ? 0.42 : 0.18})`;
          ctx.lineWidth = l === 0 ? 1.8 : 1;
          ctx.stroke();
        }
        drawHex(coreX, coreY, 44, t * 0.28);
        ctx.strokeStyle = `rgba(${emerald}, 0.85)`;
        ctx.lineWidth = 1.8;
        ctx.stroke();
      } else if (mode === "prompt_injection") {
        // Deflection shield arc blocking incoming shards
        ctx.beginPath();
        ctx.arc(coreX, coreY, 54, Math.PI * 0.58, Math.PI * 1.42);
        ctx.strokeStyle = `rgba(${accent}, 0.92)`;
        ctx.lineWidth = 3;
        ctx.shadowColor = `rgba(${accent}, 0.85)`;
        ctx.shadowBlur = 12;
        ctx.stroke();
        ctx.shadowBlur = 0;

        drawHex(coreX, coreY, 38, t * -0.7);
        ctx.setLineDash([7, 4]);
        ctx.strokeStyle = `rgba(${accent}, 0.72)`;
        ctx.lineWidth = 1.5;
        ctx.stroke();
        ctx.setLineDash([]);
      } else if (mode === "tampered_sig") {
        // Fractured split rings
        for (let s = 0; s < 4; s++) {
          const base = s * (Math.PI / 2) + t * 0.5;
          const jitter = Math.sin(t * 7 + s * 2) * 5;
          ctx.beginPath();
          ctx.arc(coreX + jitter * 0.4, coreY - jitter * 0.4, 48 + jitter * 0.6, base, base + 0.95);
          ctx.strokeStyle = `rgba(${accent}, 0.88)`;
          ctx.lineWidth = 2.4;
          ctx.stroke();
        }
      } else if (mode === "replayed_nonce") {
        // Concentric mirror-echo barrier
        for (let k = 0; k < 3; k++) {
          const r = 34 + k * 14 + Math.sin(t * 3 + k) * 3;
          ctx.beginPath();
          ctx.arc(coreX, coreY, r, 0, Math.PI * 2);
          ctx.strokeStyle = `rgba(${cyan}, ${0.7 - k * 0.2})`;
          ctx.setLineDash([5, 6]);
          ctx.lineWidth = 1.4;
          ctx.stroke();
        }
        ctx.setLineDash([]);
        // Vertical replay mirror wall
        ctx.strokeStyle = `rgba(${accent}, 0.85)`;
        ctx.lineWidth = 2.5;
        ctx.beginPath();
        ctx.moveTo(coreX - 18, coreY - 62);
        ctx.lineTo(coreX - 18, coreY + 62);
        ctx.stroke();
      } else if (mode === "revoked_key") {
        // Slamming concentric lockout iris
        const irisR = 46 + Math.sin(t * 4) * 5;
        ctx.beginPath();
        ctx.arc(coreX, coreY, irisR, 0, Math.PI * 2);
        ctx.strokeStyle = `rgba(${accent}, 0.9)`;
        ctx.lineWidth = 2.6;
        ctx.stroke();
        // Diagonal lockout cross
        ctx.beginPath();
        ctx.moveTo(coreX - 24, coreY - 24); ctx.lineTo(coreX + 24, coreY + 24);
        ctx.moveTo(coreX + 24, coreY - 24); ctx.lineTo(coreX - 24, coreY + 24);
        ctx.strokeStyle = `rgba(${accent}, 0.95)`;
        ctx.lineWidth = 2.4;
        ctx.stroke();
      } else {
        // degraded_policy: fail-closed double hazard cage
        drawHex(coreX, coreY, 56, 0);
        ctx.strokeStyle = `rgba(${accent}, ${0.55 + Math.sin(t * 3.5) * 0.35})`;
        ctx.lineWidth = 2.2;
        ctx.setLineDash([8, 5]);
        ctx.stroke();
        ctx.setLineDash([]);

        drawHex(coreX, coreY, 36, Math.PI / 6);
        ctx.fillStyle = isLight ? "rgba(255,255,255,0.92)" : "rgba(5,7,12,0.94)";
        ctx.fill();
        ctx.strokeStyle = `rgba(${accent}, 0.9)`;
        ctx.lineWidth = 1.8;
        ctx.stroke();
      }

      // Core label
      ctx.textAlign = "center";
      ctx.font = "700 10px ui-monospace, SFMono-Regular, Menlo, monospace";
      ctx.fillStyle = `rgba(${accent}, 0.98)`;
      ctx.fillText(vec.code, coreX, coreY - 3);
      ctx.font = "700 8px ui-monospace, SFMono-Regular, Menlo, monospace";
      ctx.fillStyle = isLight ? "rgba(15,23,42,0.85)" : "rgba(232,236,241,0.88)";
      ctx.fillText(mode === "clean" ? "OPEN GATE" : "CONTAINED", coreX, coreY + 10);
      ctx.textAlign = "left";

      // Update & draw particles
      for (let i = particles.length - 1; i >= 0; i--) {
        const p = particles[i];
        if (step) {
          p.life += 1;
          p.x += p.vx;
          p.y += p.vy;

          // Deflect or bounce off blast core on non-clean modes
          const dist = Math.hypot(p.x - coreX, p.y - coreY);
          if (mode === "prompt_injection" && dist < 56 && p.vx > 0) {
            p.vx = -Math.abs(p.vx) * 0.7;
            p.vy += (p.y < coreY ? -2.2 : 2.2);
          } else if (mode === "replayed_nonce" && p.x > coreX - 20 && p.vx > 0) {
            p.vx = -Math.abs(p.vx);
            p.ghost = true;
          }

          if (p.life >= p.maxLife || p.x > scopeX - 20 || p.x < 0 || p.y < 0 || p.y > height) {
            particles.splice(i, 1);
            continue;
          }
        }

        const alpha = Math.max(0, 1 - p.life / p.maxLife) * (p.ghost ? 0.55 : 0.95);
        ctx.fillStyle = `rgba(${accent}, ${alpha})`;
        if (p.shard) {
          ctx.beginPath();
          ctx.moveTo(p.x, p.y - p.r);
          ctx.lineTo(p.x + p.r * 1.4, p.y);
          ctx.lineTo(p.x, p.y + p.r);
          ctx.lineTo(p.x - p.r, p.y);
          ctx.closePath();
          ctx.fill();
        } else {
          ctx.beginPath();
          ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
          ctx.fill();
        }
      }

      // Zone captions
      ctx.font = "700 8.5px ui-monospace, SFMono-Regular, Menlo, monospace";
      ctx.fillStyle = `rgba(${slate}, 0.85)`;
      ctx.fillText(`02 · CONTAINMENT BLAST CORE · ${vec.sub}`, 16, 20);
      ctx.fillText("03 · FORENSIC OSCILLOSCOPE · LIVE TRACE", scopeX, 20);

      // Oscilloscope frame + grid
      ctx.fillStyle = isLight ? "rgba(15,23,42,0.04)" : "rgba(0,0,0,0.34)";
      ctx.fillRect(scopeX, scopeY, scopeW, scopeH);
      ctx.strokeStyle = `rgba(${accent}, 0.28)`;
      ctx.lineWidth = 1;
      ctx.strokeRect(scopeX, scopeY, scopeW, scopeH);

      for (let g = 1; g < 4; g++) {
        const gy = scopeY + (scopeH * g) / 4;
        ctx.beginPath();
        ctx.moveTo(scopeX, gy);
        ctx.lineTo(scopeX + scopeW, gy);
        ctx.strokeStyle = `rgba(${slate}, ${isLight ? 0.14 : 0.1})`;
        ctx.stroke();
      }

      // Distinct waveform per mutation mode
      const midY = scopeY + scopeH * 0.5;
      ctx.beginPath();
      for (let i = 0; i <= scopeW; i += 2) {
        const px = scopeX + i;
        const u = i / scopeW;
        let dy = 0;
        if (mode === "clean") {
          dy = Math.sin(u * 14 + t * 2.2) * (scopeH * 0.22);
        } else if (mode === "prompt_injection") {
          dy = Math.sin(u * 26 + t * 4.5) * Math.sin(u * 7 - t) * (scopeH * 0.34);
        } else if (mode === "tampered_sig") {
          const s = Math.sin(u * 18 + t * 3.5);
          dy = (s > 0.2 ? 1 : s < -0.2 ? -1 : 0) * (scopeH * 0.28) + Math.sin(u * 55 + t * 8) * 3;
        } else if (mode === "replayed_nonce") {
          const saw = ((u * 5 + t * 0.65) % 1) * 2 - 1;
          dy = saw * (scopeH * 0.26);
        } else if (mode === "revoked_key") {
          const env = Math.exp(-Math.abs(u - 0.5) * 6);
          dy = Math.sin(u * 40 + t * 6) * env * (scopeH * 0.38);
        } else {
          // degraded_policy: flatline with periodic fail-closed heartbeat spike
          const beat = Math.exp(-Math.pow(((u + t * 0.15) % 1) - 0.5, 2) * 180);
          dy = -beat * (scopeH * 0.32) + Math.sin(u * 60 + t * 9) * 1.4;
        }
        if (i === 0) ctx.moveTo(px, midY + dy);
        else ctx.lineTo(px, midY + dy);
      }
      ctx.strokeStyle = `rgba(${accent}, 0.96)`;
      ctx.lineWidth = 2;
      ctx.shadowColor = `rgba(${accent}, 0.75)`;
      ctx.shadowBlur = 8;
      ctx.stroke();
      ctx.shadowBlur = 0;

      // Oscilloscope bottom readout
      ctx.font = "600 8px ui-monospace, SFMono-Regular, Menlo, monospace";
      ctx.fillStyle = `rgba(${accent}, 0.85)`;
      ctx.fillText(`MODE: ${vec.label} · VERDICT: ${verdict}`, scopeX + 8, scopeY + scopeH + 16);
    }

    function loop() {
      render(!motionPaused && !reducedMotion);
      raf = requestAnimationFrame(loop);
    }

    render(false);
    raf = requestAnimationFrame(loop);

    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
      mq.removeEventListener("change", onMq);
    };
  });
</script>

<div class="srv-shell">
  <div class="srv-tabs" role="tablist" aria-label="Adversarial injection vectors">
    {#each VECTORS as v}
      {@const active = mutation === v.id}
      <button
        type="button"
        role="tab"
        aria-selected={active}
        class="srv-tab mono"
        class:active
        onclick={() => onSelectMutation?.(v.id)}
      >
        <span class="srv-tab-code">{v.code}</span>
        <span class="srv-tab-label">{v.label}</span>
      </button>
    {/each}
  </div>

  <canvas
    bind:this={canvasEl}
    class="srv-canvas"
    aria-label="Live adversarial detonation and containment reactor animation responding to {activeVector.label}"
  ></canvas>

  <div class="srv-gates mono">
    {#each GATE_LABELS as g, i}
      {@const st = activeVector.gates[i]}
      <div class="srv-gate" class:pass={st === "PASS"} class:block={st === "BLOCK"} class:hold={st === "HOLD"}>
        <span class="srv-gate-idx">0{i + 1}</span>
        <span class="srv-gate-name">{g}</span>
        <span class="srv-gate-st">{st}</span>
      </div>
    {/each}
  </div>
</div>

<style>
  .srv-shell {
    display: grid;
    gap: 10px;
    width: 100%;
  }

  .srv-tabs {
    display: grid;
    grid-template-columns: repeat(6, minmax(0, 1fr));
    gap: 6px;
  }

  .srv-tab {
    display: grid;
    gap: 2px;
    padding: 7px 8px;
    text-align: left;
    border-radius: 7px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.25);
    background: rgb(var(--pal-05070c) / 0.55);
    color: var(--ink-dim);
    cursor: pointer;
    transition: border-color 140ms ease, background 140ms ease, color 140ms ease, transform 140ms ease;
  }

  .srv-tab:hover {
    border-color: rgb(var(--pal-00e5ff) / 0.55);
    color: var(--ink);
  }

  .srv-tab.active {
    border-color: rgb(var(--pal-00e5ff) / 0.9);
    background: rgb(var(--pal-00e5ff) / 0.12);
    color: var(--ink);
    box-shadow: 0 0 12px rgb(var(--pal-00e5ff) / 0.18);
  }

  .srv-tab-code {
    font-size: 8.5px;
    font-weight: 700;
    letter-spacing: 0.1em;
    opacity: 0.78;
  }

  .srv-tab-label {
    font-size: 8.5px;
    font-weight: 700;
    letter-spacing: 0.04em;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .srv-canvas {
    width: 100%;
    height: 248px;
    display: block;
    border-radius: 10px;
    background: rgb(var(--pal-05070c) / 0.88);
    border: 1px solid rgb(var(--pal-00e5ff) / 0.24);
  }

  :global([data-theme="light"]) .srv-canvas {
    background: rgb(var(--pal-ffffff) / 0.96);
    border-color: rgb(var(--pal-0f172a) / 0.16);
  }

  .srv-gates {
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 6px;
  }

  .srv-gate {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    padding: 5px 8px;
    border-radius: 6px;
    font-size: 9px;
    letter-spacing: 0.06em;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.22);
    background: rgb(var(--pal-05070c) / 0.45);
  }

  .srv-gate.pass {
    border-color: rgb(var(--pal-3df08a) / 0.45);
    color: rgb(var(--pal-3df08a));
  }

  .srv-gate.block {
    border-color: rgb(var(--pal-ef4444) / 0.55);
    background: rgb(var(--pal-ef4444) / 0.1);
    color: rgb(var(--pal-ef4444));
  }

  .srv-gate.hold {
    border-color: rgb(var(--pal-f59e0b) / 0.35);
    color: rgb(var(--pal-f59e0b));
  }

  .srv-gate-idx {
    opacity: 0.7;
  }

  .srv-gate-name {
    font-weight: 700;
  }

  .srv-gate-st {
    font-weight: 800;
    font-size: 8.5px;
  }

  @media (max-width: 900px) {
    .srv-tabs {
      grid-template-columns: repeat(3, minmax(0, 1fr));
    }
    .srv-gates {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
  }
</style>
