<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // ChainRiver — the sealed timeline, verified leaf by leaf (anim 2/5)
  // The deal room's chain, drawn as a river of hex leaves. When the
  // operator hits VERIFY THE CHAIN, the river re-runs: each leaf lights
  // in sequence, green if the hash links, scarlet where it breaks.
  // Props: leaves = [{label, hash, at}], running, results = bool[]|null.
  // ═════════════════════════════════════════════════════════════════════
  import { shortHash, fmtTs } from "../../../lib/bazar.svelte";

  let { leaves = [] as { label: string; hash?: string; at?: number }[],
        running = false,
        results = null as boolean[] | null }:
    { leaves?: { label: string; hash?: string; at?: number }[];
      running?: boolean; results?: boolean[] | null } = $props();

  // Lit count sweeps forward while running; results paint the verdict.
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

  function leafState(i: number): "idle" | "lit" | "good" | "bad" {
    if (results && i < leaves.length && !running) {
      return results[i] === false ? "bad" : "good";
    }
    if (running && i < lit.n) return "lit";
    return "idle";
  }
</script>

<div class="cr" aria-label="Sealed chain river">
  {#if leaves.length === 0}
    <div class="cr-empty bz-dim">No leaves on the chain yet — the first action seals leaf zero.</div>
  {:else}
    <div class="cr-track" role="list">
      {#each leaves as leaf, i (i)}
        <div class="cr-node" role="listitem">
          <svg viewBox="0 0 48 48" width="34" height="34" aria-hidden="true"
               class="cr-hex {leafState(i)}">
            <polygon points="24,5 41,14.5 41,33.5 24,43 7,33.5 7,14.5"
                     fill="none" stroke-width="2.5"/>
            <circle cx="24" cy="24" r="4" class="cr-dot"/>
          </svg>
          <div class="cr-meta">
            <span class="cr-label">{leaf.label}</span>
            {#if leaf.hash}<span class="cr-hash bz-hash">{shortHash(leaf.hash)}</span>{/if}
            {#if leaf.at}<span class="cr-at">{fmtTs(leaf.at)}</span>{/if}
          </div>
          {#if i < leaves.length - 1}
            <div class="cr-link {leafState(i) === 'idle' ? 'idle' : leafState(i)}"></div>
          {/if}
        </div>
      {/each}
    </div>
  {/if}
</div>

<style>
  .cr { width: 100%; overflow-x: auto; padding: 6px 2px; }
  .cr-empty { padding: 18px; text-align: center; font-size: 11.5px; letter-spacing: 1px; }
  .cr-track { display: flex; align-items: flex-start; min-width: min-content; }
  .cr-node { display: flex; align-items: center; }
  .cr-meta {
    display: flex; flex-direction: column; gap: 1px; margin-left: 6px;
    min-width: 86px; max-width: 120px;
  }
  .cr-label {
    font-size: 9.5px; letter-spacing: 1.2px; color: var(--ink);
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  }
  .cr-hash { font-size: 9.5px; }
  .cr-at { font-size: 9px; color: var(--dim); }
  .cr-hex polygon { stroke: var(--dim); opacity: 0.45; transition: stroke 0.25s, opacity 0.25s; }
  .cr-hex .cr-dot { fill: var(--dim); opacity: 0.45; transition: fill 0.25s, opacity 0.25s; }
  .cr-hex.lit polygon { stroke: var(--harmos); opacity: 1; }
  .cr-hex.lit .cr-dot { fill: var(--harmos); opacity: 1; animation: cr-pulse 0.5s ease; }
  .cr-hex.good polygon { stroke: var(--seal); opacity: 1; }
  .cr-hex.good .cr-dot { fill: var(--seal); opacity: 1; }
  .cr-hex.bad polygon { stroke: #ff2d55; opacity: 1; }
  .cr-hex.bad .cr-dot { fill: #ff2d55; opacity: 1; }
  .cr-link {
    width: 26px; height: 2px; margin: 0 6px; align-self: center;
    background: var(--harmos); opacity: 0.7; flex: none;
  }
  .cr-link.idle { background: var(--dim); opacity: 0.25; }
  .cr-link.bad { background: #ff2d55; }
  @keyframes cr-pulse {
    0% { r: 4; } 50% { r: 7; } 100% { r: 4; }
  }
  @media (prefers-reduced-motion: reduce) {
    .cr-hex.lit .cr-dot { animation: none; }
  }
</style>
