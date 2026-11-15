<script lang="ts">
  import { pal } from "../../../lib/palette.svelte";
  // ═════════════════════════════════════════════════════════════════════
  // MerkleRain → THE LEDGER SNOW (W4 · batch 8 full replacement)
  // ─────────────────────────────────────────────────────────────────────
  // Ambient canvas for the Square: tiny page-corner flakes — little
  // dog-eared paper corners — fall slowly and STACK into a faint strata
  // along the bottom edge. The square's memory, accumulating: every
  // sealed thing leaves a page, and the pages settle.
  //
  // Not falling glyphs, not drifting motes — the retired MerkleRain
  // weather is gone; this snow has weight and a floor.
  //
  // Honesty + mercy:
  //   · 20 flakes in flight at most; strata capped and fading with age.
  //   · prefers-reduced-motion → one static frame, no loop.
  //   · pauses when the tab is hidden; DPR-aware; pointer-events none.
  //   · pure ambience — the Square works identically with it removed.
  //
  // Props: density (0.5–1.5), opacity (master alpha).
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";

  let {
    density = 1,      // flake count multiplier (0.5 sparse … 1.5 heavy)
    opacity = 0.55,   // master alpha, the panel stays readable over it
  }: { density?: number; opacity?: number } = $props();

  let canvas: HTMLCanvasElement;

  const MAX_FLIGHT = 20;         // flakes in the air, hard cap
  const MAX_STRATA = 260;        // settled corners, hard cap (oldest fade out)

  interface Flake {
    x: number; y: number;        // px position (CSS px, pre-DPR)
    vy: number;                  // fall speed px/frame
    sway: number;                // horizontal sway amplitude
    phase: number;               // sway phase
    size: number;                // corner size px
    rot: number;                 // base rotation rad
    spin: number;                // slow rotation speed
  }
  interface Settled {
    x: number; y: number; size: number; rot: number; born: number;
  }

  onMount(() => {
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let raf = 0;
    let flakes: Flake[] = [];
    let strata: Settled[] = [];
    let w = 0, h = 0, dpr = 1, frameNo = 0;

    function spawn(anywhere = false): Flake {
      const size = 3.5 + Math.random() * 3.5;
      return {
        x: Math.random() * w,
        y: anywhere ? Math.random() * h : -10 - Math.random() * 30,
        vy: 0.25 + Math.random() * 0.45,
        sway: 4 + Math.random() * 10,
        phase: Math.random() * Math.PI * 2,
        size,
        rot: Math.random() * Math.PI * 2,
        spin: (Math.random() - 0.5) * 0.008,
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
      const n = Math.max(4, Math.min(MAX_FLIGHT, Math.round(MAX_FLIGHT * density)));
      flakes = Array.from({ length: n }, () => spawn(true));
      strata = [];
    }

    /** A dog-eared page corner: a square with the top-right folded. */
    function drawCorner(x: number, y: number, s: number, rot: number, a: number): void {
      ctx!.save();
      ctx!.translate(x, y);
      ctx!.rotate(rot);
      ctx!.strokeStyle = pal("ffffff", Number(a.toFixed(3)));
      ctx!.lineWidth = 1;
      ctx!.beginPath();
      ctx!.moveTo(-s / 2, -s / 2);
      ctx!.lineTo(s / 2 - s * 0.32, -s / 2);
      ctx!.lineTo(s / 2, -s / 2 + s * 0.32);   // the fold
      ctx!.lineTo(s / 2, s / 2);
      ctx!.lineTo(-s / 2, s / 2);
      ctx!.closePath();
      ctx!.stroke();
      ctx!.restore();
    }

    function frame(): void {
      frameNo++;
      ctx!.clearRect(0, 0, w, h);

      // strata: settled corners, oldest fading first
      for (let i = strata.length - 1; i >= 0; i--) {
        const st = strata[i];
        const age = frameNo - st.born;
        const a = Math.max(0, (0.16 - age * 0.00004)) * opacity;
        if (a <= 0.004) { strata.splice(i, 1); continue; }
        drawCorner(st.x, st.y, st.size, st.rot, a);
      }

      // flakes in flight
      for (const f of flakes) {
        f.y += f.vy;
        f.phase += 0.012;
        f.rot += f.spin;
        const fx = f.x + Math.sin(f.phase) * f.sway;
        drawCorner(fx, f.y, f.size, f.rot, (0.28 + f.vy * 0.35) * opacity);

        // the floor: settle into the strata, then respawn aloft
        if (f.y >= h - 6 - Math.random() * 10) {
          strata.push({
            x: fx, y: h - 4 - Math.random() * 8,
            size: f.size, rot: f.rot, born: frameNo,
          });
          if (strata.length > MAX_STRATA) strata.splice(0, strata.length - MAX_STRATA);
          Object.assign(f, spawn());
        }
      }
    }

    function loop(): void {
      if (!document.hidden) frame();
      raf = requestAnimationFrame(loop);
    }

    resize();
    if (reduced) {
      frame();  // one honest still — the snow frozen mid-fall, not faked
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

<canvas bind:this={canvas} class="lsnow" aria-hidden="true"></canvas>

<style>
  .lsnow {
    position: absolute; inset: 0; width: 100%; height: 100%;
    pointer-events: none;
  }
</style>
