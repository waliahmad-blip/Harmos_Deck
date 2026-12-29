<script lang="ts">
  import { onMount } from "svelte";

  export interface NotarySealPosture {
    label: string;
    tone: string;
    sub: string;
  }

  export interface NotaryPipelineStage {
    step: string;
    name: string;
    state: string;
    detail: string;
  }

  let {
    sealPosture,
    pipelineStages,
    busy = false,
    activeMode = "live",
    latestStoreNotice = "no public receipt store initialized",
    bundleVerifyStatus = "",
  }: {
    sealPosture: NotarySealPosture;
    pipelineStages: readonly NotaryPipelineStage[];
    busy?: boolean;
    activeMode?: "live" | "offline";
    latestStoreNotice?: string;
    bundleVerifyStatus?: string;
  } = $props();

  let motionPaused = $state(false);
  let reducedMotion = $state(false);
  let canvasEl = $state<HTMLCanvasElement | null>(null);

  const passedCount = $derived(pipelineStages.filter((s) => s.state === "pass").length);
  const hasFailure = $derived(pipelineStages.some((s) => s.state === "fail"));
  const hasWarn = $derived(pipelineStages.some((s) => s.state === "warn"));
  const allPassed = $derived(pipelineStages.length > 0 && passedCount === pipelineStages.length && !hasFailure);

  function toggleMotion(): void {
    motionPaused = !motionPaused;
  }

  function readTokenRgb(name: string, fallback: string): string {
    if (typeof window === "undefined") return fallback;
    const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    return v ? v.replace(/\s+/g, ", ") : fallback;
  }

  interface NodePos {
    x: number;
    y: number;
  }

  interface Pulse {
    edgeIdx: number;
    t: number;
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
    let width = 420;
    let height = 270;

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

    // 4-tier binary Merkle tree (8 leaves -> 4 -> 2 -> 1 root apex)
    const pulses: Pulse[] = [];
    const totalEdges = 14; // 8 + 4 + 2
    for (let i = 0; i < 12; i++) {
      pulses.push({
        edgeIdx: i % totalEdges,
        t: Math.random(),
        speed: 0.008 + Math.random() * 0.008,
      });
    }

    function buildTree() {
      const padX = Math.max(28, width * 0.08);
      const span = Math.max(120, width - padX * 2);
      const yLevels = [
        height * 0.86, // 8 leaves
        height * 0.62, // 4 internal
        height * 0.39, // 2 sub-roots
        height * 0.18, // 1 root seal
      ];

      const row = (count: number, y: number): NodePos[] => {
        if (count === 1) return [{ x: width * 0.5, y }];
        return Array.from({ length: count }, (_, i) => ({
          x: padX + (span * (i + 0.5)) / count,
          y,
        }));
      };

      const l0 = row(8, yLevels[0]);
      const l1 = row(4, yLevels[1]);
      const l2 = row(2, yLevels[2]);
      const l3 = row(1, yLevels[3]);

      const edges: { from: NodePos; to: NodePos; tier: number; idx: number }[] = [];
      l0.forEach((n, i) => edges.push({ from: n, to: l1[Math.floor(i / 2)], tier: 0, idx: i }));
      l1.forEach((n, i) => edges.push({ from: n, to: l2[Math.floor(i / 2)], tier: 1, idx: i }));
      l2.forEach((n, i) => edges.push({ from: n, to: l3[0], tier: 2, idx: i }));

      return { l0, l1, l2, root: l3[0], edges };
    }

    function drawDiamond(x: number, y: number, r: number, rot: number, stroke: string, fill: string, lw: number) {
      ctx.save();
      ctx.translate(x, y);
      ctx.rotate(rot);
      ctx.beginPath();
      ctx.moveTo(0, -r);
      ctx.lineTo(r * 0.86, 0);
      ctx.lineTo(0, r);
      ctx.lineTo(-r * 0.86, 0);
      ctx.closePath();
      if (fill) {
        ctx.fillStyle = fill;
        ctx.fill();
      }
      ctx.strokeStyle = stroke;
      ctx.lineWidth = lw;
      ctx.stroke();
      ctx.restore();
    }

    function renderFrame(step: boolean) {
      if (step) {
        clock += busy ? 0.045 : 0.018;
      }

      const isLight = document.documentElement.getAttribute("data-theme") === "light";
      const cyan = readTokenRgb("--pal-00e5ff", "0, 229, 255");
      const emerald = readTokenRgb("--pal-3df08a", "61, 240, 138");
      const amber = readTokenRgb("--pal-f59e0b", "245, 158, 11");
      const alert = readTokenRgb("--pal-ef4444", "239, 68, 68");
      const slate = readTokenRgb("--pal-94a3b8", "148, 163, 184");

      const primaryRgb = hasFailure
        ? alert
        : allPassed
          ? emerald
          : hasWarn || activeMode === "offline"
            ? amber
            : cyan;
      const secondaryRgb = allPassed ? cyan : primaryRgb;

      ctx.clearRect(0, 0, width, height);

      // Horizontal forensic calibration lines
      ctx.strokeStyle = `rgba(${slate}, ${isLight ? 0.14 : 0.08})`;
      ctx.lineWidth = 1;
      for (let gy = 20; gy < height; gy += 30) {
        ctx.beginPath();
        ctx.moveTo(0, gy);
        ctx.lineTo(width, gy);
        ctx.stroke();
      }

      const { l0, l1, l2, root, edges } = buildTree();

      // Atmospheric prism aura behind the Merkle root apex
      const aura = ctx.createRadialGradient(root.x, root.y, 4, root.x, root.y, height * 0.55);
      aura.addColorStop(0, `rgba(${primaryRgb}, ${isLight ? 0.2 : 0.26})`);
      aura.addColorStop(0.5, `rgba(${secondaryRgb}, ${isLight ? 0.06 : 0.09})`);
      aura.addColorStop(1, `rgba(${primaryRgb}, 0)`);
      ctx.fillStyle = aura;
      ctx.fillRect(0, 0, width, height);

      // Subtle vertical laser alignment guide down center
      ctx.beginPath();
      ctx.setLineDash([4, 6]);
      ctx.moveTo(root.x, 0);
      ctx.lineTo(root.x, height);
      ctx.strokeStyle = `rgba(${secondaryRgb}, ${isLight ? 0.22 : 0.16})`;
      ctx.lineWidth = 1;
      ctx.stroke();
      ctx.setLineDash([]);

      // Draw tree convergence edges
      edges.forEach((e, idx) => {
        const activeTier = busy || passedCount > e.tier;
        const rgb = hasFailure && idx === edges.length - 1 ? alert : activeTier ? primaryRgb : slate;
        const alpha = activeTier ? (isLight ? 0.65 : 0.58) : isLight ? 0.28 : 0.2;

        ctx.beginPath();
        ctx.moveTo(e.from.x, e.from.y);
        const midY = (e.from.y + e.to.y) * 0.5;
        ctx.bezierCurveTo(e.from.x, midY, e.to.x, midY, e.to.x, e.to.y);
        ctx.strokeStyle = `rgba(${rgb}, ${alpha})`;
        ctx.lineWidth = e.tier === 2 ? 1.9 : e.tier === 1 ? 1.5 : 1.15;
        ctx.stroke();
      });

      // Update & draw traveling proof pulses
      for (const pulse of pulses) {
        if (step) {
          pulse.t += pulse.speed * (busy ? 2.1 : 1);
          if (pulse.t >= 1) {
            pulse.t = 0;
            pulse.edgeIdx = (pulse.edgeIdx + 1) % edges.length;
          }
        }
        const e = edges[pulse.edgeIdx];
        const u = pulse.t;
        const inv = 1 - u;
        const midY = (e.from.y + e.to.y) * 0.5;
        const px =
          inv * inv * inv * e.from.x +
          3 * inv * inv * u * e.from.x +
          3 * inv * u * u * e.to.x +
          u * u * u * e.to.x;
        const py =
          inv * inv * inv * e.from.y +
          3 * inv * inv * u * midY +
          3 * inv * u * u * midY +
          u * u * u * e.to.y;

        ctx.beginPath();
        ctx.arc(px, py, 2.7, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(${primaryRgb}, 0.96)`;
        ctx.shadowColor = `rgba(${primaryRgb}, 0.85)`;
        ctx.shadowBlur = 10;
        ctx.fill();
        ctx.shadowBlur = 0;
      }

      // Draw leaf nodes (tier 0)
      l0.forEach((n, i) => {
        const beat = 0.72 + Math.sin(clock * 2.2 + i * 0.8) * 0.28;
        ctx.beginPath();
        ctx.arc(n.x, n.y, 3.6, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(${secondaryRgb}, ${beat})`;
        ctx.fill();
        ctx.beginPath();
        ctx.arc(n.x, n.y, 7, 0, Math.PI * 2);
        ctx.strokeStyle = `rgba(${secondaryRgb}, ${beat * 0.35})`;
        ctx.lineWidth = 1;
        ctx.stroke();
      });

      // Draw internal prism junction nodes (tier 1 & 2)
      [...l1, ...l2].forEach((n, i) => {
        const active = busy || passedCount >= (i < 4 ? 2 : 3);
        const rgb = active ? primaryRgb : slate;
        drawDiamond(
          n.x,
          n.y,
          i < 4 ? 7 : 9,
          active ? Math.sin(clock * 0.7 + i) * 0.08 : 0,
          `rgba(${rgb}, ${active ? 0.9 : 0.45})`,
          `rgba(${rgb}, ${active ? 0.2 : 0.06})`,
          1.35
        );
      });

      // Draw expanding verification ring at root apex
      const ringProgress = (clock * 0.45) % 1;
      const ringR = 14 + ringProgress * 36;
      const ringAlpha = (1 - ringProgress) * 0.55;
      ctx.beginPath();
      ctx.arc(root.x, root.y, ringR, 0, Math.PI * 2);
      ctx.strokeStyle = `rgba(${primaryRgb}, ${ringAlpha})`;
      ctx.lineWidth = 1.25;
      ctx.stroke();

      // Draw rotating crystalline root seal
      const spin = hasFailure ? Math.sin(clock * 6) * 0.14 : clock * 0.55;
      ctx.shadowColor = `rgba(${primaryRgb}, 0.85)`;
      ctx.shadowBlur = 16;
      drawDiamond(root.x, root.y, 20, spin, `rgba(${primaryRgb}, 0.95)`, `rgba(${primaryRgb}, 0.2)`, 1.9);
      drawDiamond(root.x, root.y, 13, -spin * 1.4, `rgba(${secondaryRgb}, 0.92)`, `rgba(${secondaryRgb}, 0.26)`, 1.5);
      ctx.shadowBlur = 0;

      // Root core dot
      ctx.beginPath();
      ctx.arc(root.x, root.y, 4.2, 0, Math.PI * 2);
      ctx.fillStyle = `rgba(${primaryRgb}, 1)`;
      ctx.fill();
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

<section
  class="nfs-wrap"
  class:motion-paused={motionPaused}
  data-tone={sealPosture.tone}
  data-busy={busy ? "1" : "0"}
  aria-label="Deterministic Merkle convergence verification stage"
>
  <div class="nfs-top-rail mono">
    <div class="nfs-rail-meta">
      <span
        class="nfs-led"
        class:live={allPassed}
        class:warn={hasWarn || activeMode === "offline"}
        class:fail={hasFailure}
      ></span>
      <span>FORENSIC BENCH · {activeMode === "live" ? "LIVE GATEWAY LOOKUP" : "OFFLINE BUNDLE INSPECTOR"}</span>
      <span class="nfs-sep">|</span>
      <span>DOMAIN TAG: harmos/merkle/leaf/v2-sha512</span>
    </div>
    <button class="nfs-motion mono" type="button" onclick={toggleMotion} aria-pressed={motionPaused}>
      <span class:paused={motionPaused} aria-hidden="true"></span>
      {motionPaused ? "RESUME MOTION" : "PAUSE MOTION"}
    </button>
  </div>

  <div class="nfs-main-grid">
    <div class="nfs-chamber-panel">
      <canvas
        bind:this={canvasEl}
        class="nfs-canvas"
        aria-label="Deterministic Merkle convergence tree uniting leaf proofs into a cryptographic root seal"
      ></canvas>
      <div class="nfs-seal-plate mono">
        <strong class:live={allPassed} class:warn={hasWarn || activeMode === "offline"} class:fail={hasFailure}>
          {sealPosture.label}
        </strong>
        <span>{sealPosture.sub}</span>
      </div>
    </div>

    <div class="nfs-pipeline">
      <div class="nfs-pipe-head mono">
        <span>VERIFICATION PIPELINE</span>
        <span>{passedCount}/{pipelineStages.length} PASSED</span>
      </div>
      <div class="nfs-stages">
        {#each pipelineStages as st}
          <article class="nfs-stage mono" class:pass={st.state === "pass"} class:warn={st.state === "warn"} class:fail={st.state === "fail"}>
            <span class="nfs-step">{st.step}</span>
            <div class="nfs-stage-copy">
              <strong>{st.name}</strong>
              <small>{st.detail}</small>
            </div>
            <span class="nfs-state-pill">{st.state.toUpperCase()}</span>
          </article>
        {/each}
      </div>
    </div>
  </div>

  <footer class="nfs-foot mono">
    <span>STORE: {latestStoreNotice}</span>
    {#if bundleVerifyStatus}
      <span class="nfs-bundle">BUNDLE: {bundleVerifyStatus}</span>
    {/if}
  </footer>
</section>

<style>
  .nfs-wrap {
    display: grid;
    gap: 12px;
    padding: 14px 16px;
    border-radius: 14px;
    border: 1px solid rgb(var(--pal-00e5ff) / 0.28);
    background: rgb(var(--pal-0a101d) / 0.8);
    color: rgb(var(--pal-e6edf4));
  }

  :global([data-theme="light"]) .nfs-wrap {
    background: rgb(var(--pal-ffffff) / 0.96);
    border-color: rgb(var(--pal-0f172a) / 0.16);
    color: rgb(var(--pal-0f172a));
  }

  .nfs-top-rail {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    font-size: 10.5px;
    letter-spacing: 0.08em;
    opacity: 0.86;
  }

  .nfs-rail-meta {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
  }

  .nfs-led {
    width: 8px;
    height: 8px;
    border-radius: 999px;
    background: rgb(var(--pal-00e5ff));
    box-shadow: 0 0 8px rgb(var(--pal-00e5ff) / 0.75);
  }

  .nfs-led.live { background: rgb(var(--pal-3df08a)); box-shadow: 0 0 8px rgb(var(--pal-3df08a) / 0.8); }
  .nfs-led.warn { background: rgb(var(--pal-f59e0b)); box-shadow: 0 0 8px rgb(var(--pal-f59e0b) / 0.8); }
  .nfs-led.fail { background: rgb(var(--pal-ef4444)); box-shadow: 0 0 8px rgb(var(--pal-ef4444) / 0.8); }

  .nfs-sep { opacity: 0.4; }

  .nfs-motion {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    min-height: 30px;
    padding: 4px 10px;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.32);
    background: transparent;
    color: inherit;
    font-size: 10px;
    letter-spacing: 0.08em;
    cursor: pointer;
  }

  .nfs-motion > span {
    width: 6px;
    height: 6px;
    border-radius: 999px;
    background: rgb(var(--pal-3df08a));
  }

  .nfs-motion > span.paused {
    background: rgb(var(--pal-f59e0b));
  }

  .nfs-main-grid {
    display: grid;
    grid-template-columns: minmax(280px, 1.2fr) minmax(250px, 1fr);
    gap: 14px;
    align-items: stretch;
  }

  .nfs-chamber-panel {
    display: grid;
    gap: 8px;
    padding: 10px;
    border-radius: 12px;
    border: 1px solid rgb(var(--pal-00e5ff) / 0.28);
    background: rgb(var(--pal-05070c) / 0.9);
    overflow: hidden;
  }

  :global([data-theme="light"]) .nfs-chamber-panel {
    background: rgb(var(--pal-ffffff));
    border-color: rgb(var(--pal-0f172a) / 0.14);
  }

  .nfs-canvas {
    width: 100%;
    height: 266px;
    display: block;
  }

  .nfs-seal-plate {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    padding: 7px 10px;
    border-radius: 7px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.22);
    font-size: 10.5px;
    letter-spacing: 0.07em;
  }

  .nfs-seal-plate strong { color: rgb(var(--pal-00e5ff)); }
  .nfs-seal-plate strong.live { color: rgb(var(--pal-3df08a)); }
  .nfs-seal-plate strong.warn { color: rgb(var(--pal-f59e0b)); }
  .nfs-seal-plate strong.fail { color: rgb(var(--pal-ef4444)); }
  .nfs-seal-plate span { opacity: 0.78; font-size: 9.5px; }

  .nfs-pipeline {
    display: flex;
    flex-direction: column;
    gap: 8px;
    justify-content: center;
  }

  .nfs-pipe-head {
    display: flex;
    justify-content: space-between;
    font-size: 10px;
    letter-spacing: 0.1em;
    opacity: 0.76;
  }

  .nfs-stages {
    display: grid;
    gap: 7px;
  }

  .nfs-stage {
    display: grid;
    grid-template-columns: auto 1fr auto;
    align-items: center;
    gap: 10px;
    padding: 9px 11px;
    border-radius: 9px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.22);
    background: rgb(var(--pal-94a3b8) / 0.04);
  }

  .nfs-stage.pass { border-color: rgb(var(--pal-3df08a) / 0.48); background: rgb(var(--pal-3df08a) / 0.05); }
  .nfs-stage.warn { border-color: rgb(var(--pal-f59e0b) / 0.48); background: rgb(var(--pal-f59e0b) / 0.05); }
  .nfs-stage.fail { border-color: rgb(var(--pal-ef4444) / 0.55); background: rgb(var(--pal-ef4444) / 0.07); }

  .nfs-step { font-size: 10px; opacity: 0.6; font-weight: 700; }
  .nfs-stage-copy { display: grid; gap: 2px; }
  .nfs-stage-copy strong { font-size: 11px; letter-spacing: 0.05em; }
  .nfs-stage-copy small { font-size: 10px; opacity: 0.78; }

  .nfs-state-pill {
    font-size: 9.5px;
    padding: 2px 6px;
    border-radius: 4px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.35);
    font-weight: 700;
  }

  .nfs-stage.pass .nfs-state-pill { border-color: rgb(var(--pal-3df08a) / 0.68); color: rgb(var(--pal-3df08a)); }
  .nfs-stage.warn .nfs-state-pill { border-color: rgb(var(--pal-f59e0b) / 0.68); color: rgb(var(--pal-f59e0b)); }
  .nfs-stage.fail .nfs-state-pill { border-color: rgb(var(--pal-ef4444) / 0.72); color: rgb(var(--pal-ef4444)); }

  .nfs-foot {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 8px;
    padding-top: 8px;
    border-top: 1px solid rgb(var(--pal-94a3b8) / 0.18);
    font-size: 10px;
    opacity: 0.76;
  }

  @media (max-width: 860px) {
    .nfs-main-grid { grid-template-columns: 1fr; }
  }
</style>
