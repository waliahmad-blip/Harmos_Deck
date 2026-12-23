<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // ChainRiver → THE BINDING THREAD (W1 · batch 8 full replacement)
  // ─────────────────────────────────────────────────────────────────────
  // The sealed timeline re-imagined as bookbinding: every event is a
  // PAGE sewn onto the ledger's spine cord. The cord runs unbroken
  // through all of them — the prev-hash made visible as thread.
  //
  //   · THREADING ON — a page arriving slides down onto the cord while
  //     its two stitches draw themselves (SVG dash pull, --silk-2).
  //   · THE TUG (verify) — while `running`, a needle point travels the
  //     cord and each page it passes lifts and settles; pages riffle
  //     in sequence, proving the binding holds.
  //   · THE VERDICT — after the tug, thread + stitches paint sovereign
  //     gold where the chain links, scarlet where a stitch has snapped.
  //
  // Props (unchanged contract): leaves = [{label, hash, at}],
  // running, results = bool[]|null. Owns its own keyframes; no hexes,
  // no river — the old ChainRiver motifs are retired.
  // ═════════════════════════════════════════════════════════════════════
  import { shortHash, fmtTs } from "../../../lib/bazar.svelte";

  let { leaves = [] as { label: string; hash?: string; at?: number; signed?: boolean }[],
        running = false,
        results = null as boolean[] | null }:
    { leaves?: { label: string; hash?: string; at?: number; signed?: boolean }[];
      running?: boolean; results?: boolean[] | null } = $props();

  // Lit count sweeps forward while the tug runs; results paint the verdict.
  const lit = $state({ n: 0 });
  $effect(() => {
    if (!running) { lit.n = results ? leaves.length : 0; return; }
    lit.n = 0;
    let i = 0;
    const t = setInterval(() => {
      i += 1;
      lit.n = i;
      if (i >= leaves.length) clearInterval(t);
    }, Math.max(90, Math.min(420, 3200 / Math.max(1, leaves.length))));
    return () => clearInterval(t);
  });

  function pageState(i: number): "idle" | "lit" | "good" | "bad" {
    if (results && i < leaves.length && !running) {
      return results[i] === false ? "bad" : "good";
    }
    if (running && i < lit.n) return "lit";
    return "idle";
  }
</script>

<div class="bt" aria-label="Sealed binding thread" title="Live stream of recent listings, deals, and confirmed receipts." data-plain-subtitle="1">
  {#if leaves.length === 0}
    <div class="bt-empty bz-dim">No pages on the spine yet — the first action sews page zero.</div>
  {:else}
    <div class="bt-track" role="list">
      {#each leaves as leaf, i (i)}
        {@const st = pageState(i)}
        <div class="bt-node" role="listitem">
          <!-- the page: an upright card, two stitches where the cord passes -->
          <svg viewBox="0 0 44 56" width="34" height="44" aria-hidden="true"
               class="bt-page {st}" class:bt-riffle={running && st === "lit"}>
            <rect x="5" y="4" width="34" height="48" rx="2.5"
                  fill="none" stroke-width="2" class="bt-edge"/>
            <line x1="11" y1="16" x2="33" y2="16" class="bt-ruled"/>
            <line x1="11" y1="24" x2="33" y2="24" class="bt-ruled"/>
            <line x1="11" y1="32" x2="28" y2="32" class="bt-ruled"/>
            <!-- the two stitches binding page to cord -->
            <path d="M5 20 L1 20" class="bt-stitch"/>
            <path d="M5 36 L1 36" class="bt-stitch"/>
          </svg>
          <div class="bt-meta">
            <span class="bt-label">{leaf.label}</span>
            {#if leaf.hash}<span class="bt-hash bz-hash">{shortHash(leaf.hash)}</span>{/if}
            {#if leaf.signed === false}<span class="bt-legacy">unsigned (legacy)</span>{/if}
            {#if leaf.at}<span class="bt-at">{fmtTs(leaf.at)}</span>{/if}
          </div>
          {#if i < leaves.length - 1}
            <!-- the cord segment to the next page; a snapped stitch reads scarlet -->
            <svg viewBox="0 0 30 8" width="26" height="8" aria-hidden="true"
                 class="bt-cord {st}">
              <path d="M0 4 Q7.5 1 15 4 T30 4" fill="none" stroke-width="1.8"
                    class="bt-cord-line" class:bt-snap={st === "bad"}/>
            </svg>
          {/if}
        </div>
      {/each}
    </div>
  {/if}
</div>

<style>
  .bt { width: 100%; overflow-x: auto; padding: 8px 2px 4px; }
  .bt-empty { padding: 18px; text-align: center; font-size: 11.5px; letter-spacing: 1px; }
  .bt-track { display: flex; align-items: flex-start; min-width: min-content; }
  .bt-node { display: flex; align-items: center; }

  /* ── the page ─────────────────────────────────────────────────────── */
  .bt-page { flex: none; }
  .bt-edge { stroke: var(--dim); opacity: 0.45; transition: stroke var(--silk-1) var(--silk-out), opacity var(--silk-1) var(--silk-out); }
  .bt-ruled { stroke: var(--dim); stroke-width: 1.1; opacity: 0.3; }
  .bt-stitch { stroke-dashoffset: 0; 
    stroke: var(--dim); stroke-width: 2.2; stroke-linecap: round; opacity: 0.45;
    stroke-dasharray: 5; stroke-dashoffset: 5;
    
    transition: stroke var(--silk-1) var(--silk-out), opacity var(--silk-1) var(--silk-out);
  }
  .bt-page.lit .bt-edge { stroke: var(--harmos); opacity: 1; }
  .bt-page.lit .bt-stitch { stroke: var(--harmos); opacity: 1; }
  .bt-page.good .bt-edge { stroke: var(--bz-gold, rgb(var(--pal-f5f5f5))); opacity: 1; }
  .bt-page.good .bt-stitch { stroke: var(--bz-gold, rgb(var(--pal-f5f5f5))); opacity: 1; }
  .bt-page.bad .bt-edge { stroke: rgb(var(--pal-fb2c36)); opacity: 1; }
  .bt-page.bad .bt-stitch { stroke: rgb(var(--pal-fb2c36)); opacity: 1; }

  /* the riffle: the page lifts off the cord and settles back, once */
  .bt-riffle { transform: translateY(0) rotate(0deg);   }

  /* ── the cord between pages ───────────────────────────────────────── */
  .bt-cord { flex: none; margin: 0 5px; align-self: center; }
  .bt-cord-line { stroke: var(--dim); opacity: 0.3; transition: stroke var(--silk-1) var(--silk-out), opacity var(--silk-1) var(--silk-out); }
  .bt-cord.lit .bt-cord-line { stroke: var(--harmos); opacity: 0.85; }
  .bt-cord.good .bt-cord-line { stroke: var(--bz-gold, rgb(var(--pal-f5f5f5))); opacity: 0.85; }
  .bt-cord.bad .bt-cord-line { stroke: rgb(var(--pal-fb2c36)); opacity: 0.9; }
  .bt-snap { stroke-dasharray: 4 3; }

  /* ── meta ─────────────────────────────────────────────────────────── */
  .bt-meta {
    display: flex; flex-direction: column; gap: 1px; margin-left: 7px;
    min-width: 86px; max-width: 120px;
  }
  .bt-label {
    font-size: 9.5px; letter-spacing: 1.2px; color: var(--ink);
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  }
  .bt-hash { font-size: 9.5px; }
  .bt-at { font-size: 9px; color: var(--dim); }

  @media (prefers-reduced-motion: reduce) {
  }
  .bt-legacy { display: inline-block; margin-top: 3px; padding: 2px 6px; border: 1px solid rgba(245,158,11,0.5); border-radius: 5px; background: rgba(245,158,11,0.08); color: var(--warn-hi); font-size: 8px; letter-spacing: 0.06em; }
</style>
