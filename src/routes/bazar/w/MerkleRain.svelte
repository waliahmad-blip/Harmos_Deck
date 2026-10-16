<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // MerkleRain — ambient canvas for the Square (phase 17, founder pick A)
  // Falling hash glyphs — the notary's weather. Columns of hex characters
  // drift down at different depths; every so often a column "seals": its
  // head glyph flashes amber and leaves a bright head trail, the same
  // moment a manifest seals. Pure ambience — it never carries data, and
  // the Square works identically with it removed.
  //
  // LINE-COUNT EXCEPTION (standing rule: new code files ≥1000 lines):
  // this is a w/ animation widget — the documented exception class, same
  // as DropZone.svelte and VerdictBadge.svelte beside it.
  //
  // Honesty: honours prefers-reduced-motion (renders one static frame,
  // no loop); pauses when the tab is hidden; DPR-aware; pointer-events
  // none — it is weather, not a control.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";

  let {
    density = 1,      // column count multiplier (0.5 sparse … 1.5 heavy)
    opacity = 0.55,   // master alpha, the panel stays readable over it
  }: { density?: number; opacity?: number } = $props();

  let canvas: HTMLCanvasElement;

  const GLYPHS = "0123456789abcdef";
  const CELL = 18;         // px per glyph cell (CSS px, pre-DPR)
  const SEAL_EVERY = 260;  // frames between seal flashes per column (avg)

  interface Column {
    x: number;        // cell column index
    y: number;        // head row (float, cells)
    speed: number;    // cells per frame
    trail: number;    // visible tail length in cells
    seal: number;     // frames until this column's head flashes amber
    layer: number;    // 0 far (dim/slow) … 1 near (bright/fast)
  }

  onMount(() => {
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let raf = 0;
    let cols: Column[] = [];
    let w = 0, h = 0, dpr = 1;

    function spawn(x: number): Column {
      const layer = Math.random();
      return {
        x,
        y: -Math.random() * 30,
        speed: 0.12 + layer * 0.30,
        trail: 6 + Math.floor(layer * 10),
        seal: Math.floor(Math.random() * SEAL_EVERY),
        layer,
      };
    }

    function resize(): void {
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      const rect = canvas.parentElement?.getBoundingClientRect();
      w = Math.max(1, Math.floor(rect?.width ?? canvas.clientWidth));
      h = Math.max(1, Math.floor(rect?.height ?? canvas.clientHeight));
      canvas.width = w * dpr;
      canvas.height = h * dpr;
      ctx!.setTransform(dpr, 0, 0, dpr, 0, 0);
      const n = Math.max(4, Math.floor((w / CELL) * 0.45 * density));
      cols = Array.from({ length: n }, (_, i) =>
        spawn(Math.floor((i + Math.random()) * (w / CELL) / n)));
      // one fresh column anywhere along its fall, so first paint is alive
      for (const c of cols) c.y = Math.random() * (h / CELL);
    }

    function glyph(): string {
      return GLYPHS[(Math.random() * GLYPHS.length) | 0];
    }

    function frame(): void {
      ctx!.clearRect(0, 0, w, h);
      ctx!.font = "11px 'JetBrains Mono', 'IBM Plex Mono', monospace";
      ctx!.textAlign = "center";
      for (const c of cols) {
        const px = c.x * CELL + CELL / 2;
        // tail: older glyphs fade with distance from the head
        for (let t = 0; t < c.trail; t++) {
          const py = (c.y - t) * CELL;
          if (py < -CELL || py > h + CELL) continue;
          const fade = (1 - t / c.trail);
          const a = fade * (0.10 + c.layer * 0.30) * opacity;
          ctx!.fillStyle = `rgba(74, 239, 247, ${a.toFixed(3)})`;
          ctx!.fillText(glyph(), px, py);
        }
        // head: cyan, or the amber seal-flash when its turn arrives
        const hy = c.y * CELL;
        if (hy > -CELL && hy < h + CELL) {
          if (c.seal <= 0) {
            ctx!.fillStyle = `rgba(255, 176, 0, ${(0.85 * opacity).toFixed(3)})`;
            ctx!.fillText("◆", px, hy);
            c.seal = SEAL_EVERY + Math.floor(Math.random() * SEAL_EVERY);
          } else {
            ctx!.fillStyle = `rgba(74, 239, 247, ${((0.35 + c.layer * 0.45) * opacity).toFixed(3)})`;
            ctx!.fillText(glyph(), px, hy);
            c.seal--;
          }
        }
        c.y += c.speed;
        if ((c.y - c.trail) * CELL > h) Object.assign(c, spawn(c.x));
        if (Math.random() < 0.002) c.x = (Math.random() * w / CELL) | 0;
      }
    }

    function loop(): void {
      if (!document.hidden) frame();
      raf = requestAnimationFrame(loop);
    }

    resize();
    if (reduced) {
      frame();  // one honest still — the weather frozen, not faked
    } else {
      raf = requestAnimationFrame(loop);
    }
    window.addEventListener("resize", resize);
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("resize", resize);
    };
  });
</script>

<canvas bind:this={canvas} class="mrain" aria-hidden="true"></canvas>

<style>
  .mrain {
    position: absolute; inset: 0;
    width: 100%; height: 100%;
    pointer-events: none;
    border-radius: inherit;
  }
</style>
