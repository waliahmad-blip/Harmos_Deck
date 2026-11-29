<script lang="ts">
  // Conduit's consensus and mesh. The tolerance line is arithmetic, not optimism:
  // one validator tolerates nothing, and the panel says so.
  import { loadBft, loadKademlia, loadCrdt, type BftStatus, type KademliaBuckets, type CrdtState } from "../lib/mesh";
  import { bftTolerance, quorumFraction, consensusClaim } from "../lib/meshFormat";
  import { shortHex } from "../lib/attestFormat";

  let bft = $state<BftStatus | null>(null);
  let kad = $state<KademliaBuckets | null>(null);
  let crdt = $state<CrdtState | null>(null);
  let live = $state(false);
  let why = $state("");
  let announce = $state("");
  let tick = $state(false);
  let prevClock: number | null = null;

  const n = $derived(bft?.total_validators);
  const f = $derived(bftTolerance(n));
  const frac = $derived(quorumFraction(bft?.quorum_threshold, n));
  const ring = 2 * Math.PI * 10;
  const contacts = $derived(kad?.total_contacts ?? 0);

  async function refresh(): Promise<void> {
    const [a, b, c] = await Promise.all([loadBft(), loadKademlia(), loadCrdt()]);
    live = [a, b, c].some((x) => x.source === "live");
    bft = a.value; kad = b.value; crdt = c.value;
    why = [a, b, c].find((x) => x.source !== "live")?.reason ?? "";
    const clk = c.value?.lamport_clock ?? null;
    if (clk !== null && prevClock !== null && clk !== prevClock) {
      tick = true; setTimeout(() => { tick = false; }, 700);
    }
    prevClock = clk;
    announce = live ? `Consensus loaded, view ${a.value?.current_view ?? 0}.` : `Consensus: ${why || "unavailable"}.`;
  }

  $effect(() => { void refresh(); });
</script>

<section class="cm" aria-label="Conduit consensus and mesh">
  <header class="cm-head">
    <h3 class="cm-title">CONDUIT · CONSENSUS</h3>
    {#if bft}<span class="cm-view mono">VIEW {bft.current_view ?? 0}</span>{/if}
    {#if !live}<span class="cm-src">sample</span>{/if}
  </header>

  {#if !live}
    <p class="cm-why">{why || "No live consensus state."}</p>
  {:else}
    <div class="cm-bft">
      <span class="cm-ringwrap">
        <svg viewBox="0 0 24 24" class="cm-ring" aria-hidden="true">
          <circle cx="12" cy="12" r="10" class="cm-ring-bg" />
          <circle cx="12" cy="12" r="10" class="cm-ring-fg"
            stroke-dasharray={ring} stroke-dashoffset={ring * (1 - (frac ?? 0))} />
        </svg>
        <span class="cm-ringtxt mono">{bft?.quorum_threshold ?? 0}/{n ?? 0}</span>
      </span>
      <div class="cm-bfttxt">
        <span class="cm-k mono">QUORUM · PRIMARY {shortHex(bft?.primary_leader_id, 12)}</span>
        <p class="cm-claim" class:weak={f === 0}>{consensusClaim(n)}</p>
      </div>
    </div>

    <div class="cm-grid">
      <div class="cm-cell"><span class="cm-k mono">LAMPORT</span>
        <span class="cm-v mono big" class:tick>{crdt?.lamport_clock?.toLocaleString() ?? "—"}</span></div>
      <div class="cm-cell"><span class="cm-k mono">OR-SET</span>
        <span class="cm-v mono">{crdt?.or_set_active_elements ?? 0}</span></div>
      <div class="cm-cell"><span class="cm-k mono">PN-COUNTERS</span>
        <span class="cm-v mono">{crdt?.pn_counter_keys ?? 0}</span></div>
      <div class="cm-cell"><span class="cm-k mono">LWW KEYS</span>
        <span class="cm-v mono">{crdt?.lww_register_keys ?? 0}</span></div>
      <div class="cm-cell"><span class="cm-k mono">OPS LOGGED</span>
        <span class="cm-v mono">{crdt?.total_operations_logged?.toLocaleString() ?? 0}</span></div>
    </div>

    <div class="cm-kad">
      <span class="cm-k mono">KADEMLIA · k={kad?.k_size ?? 0} · node {shortHex(kad?.local_node_id, 12)}</span>
      {#if contacts === 0}
        <p class="cm-empty">No contacts in any bucket. This node knows only itself — the routing table is empty, not hidden.</p>
      {:else}
        <p class="cm-contacts mono">{contacts} contact{contacts === 1 ? "" : "s"} across {(kad?.buckets ?? []).length} bucket{(kad?.buckets ?? []).length === 1 ? "" : "s"}</p>
      {/if}
    </div>
  {/if}
  <p class="sr-only" role="status" aria-live="polite">{announce}</p>
</section>

<style>
  .cm { border: 1px solid var(--line); border-radius: 12px; padding: 13px 15px;
    background: radial-gradient(130% 100% at 100% 100%, color-mix(in oklch, var(--violet-soft) 7%, transparent), transparent 60%),
      color-mix(in oklch, var(--ink) 3%, transparent); }
  .cm-head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-bottom: 11px; }
  .cm-title { margin: 0; font: 700 10.5px/1 var(--mono, monospace); letter-spacing: .22em; color: var(--ink); }
  .cm-view { font-size: 8px; letter-spacing: .14em; color: var(--violet-soft);
    border: 1px solid color-mix(in oklch, var(--violet-soft) 45%, transparent); border-radius: 999px; padding: 3px 8px; }
  .cm-src { font: 700 7px/1 var(--mono, monospace); letter-spacing: .16em; color: var(--ink-faint); text-transform: uppercase; }
  .cm-why { margin: 0; font-size: 9.5px; line-height: 1.55; color: var(--warn-hi);
    border-left: 2px solid var(--warn-hi); padding-left: 10px; }
  .cm-bft { display: flex; gap: 12px; align-items: center; margin-bottom: 12px; }
  .cm-ringwrap { position: relative; flex: none; width: 42px; height: 42px; display: grid; place-items: center; }
  .cm-ring { position: absolute; inset: 0; width: 42px; height: 42px; transform: rotate(-90deg); }
  .cm-ring-bg { fill: none; stroke: var(--line); stroke-width: 2.6; }
  .cm-ring-fg { fill: none; stroke: var(--violet-soft); stroke-width: 2.6; stroke-linecap: round;
    transition: stroke-dashoffset .7s cubic-bezier(.3,1,.4,1); }
  .cm-ringtxt { font-size: 8.5px; color: var(--ink); }
  .cm-bfttxt { min-width: 0; display: flex; flex-direction: column; gap: 4px; }
  .cm-k { font-size: 7.5px; letter-spacing: .16em; color: var(--ink-dim); }
  .cm-claim { margin: 0; font-size: 10px; line-height: 1.5; color: var(--ink); }
  .cm-claim.weak { color: var(--warn-hi); }
  .cm-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(84px, 1fr)); gap: 10px; }
  .cm-cell { display: flex; flex-direction: column; gap: 3px; padding: 3px 4px; border-radius: 6px;
    transition: background .18s ease; }
  .cm-cell:hover { background: color-mix(in oklch, var(--ink) 5%, transparent); }
  .cm-v { font-size: 12px; color: var(--ink); }
  .cm-v.big { font-size: 17px; color: var(--violet-soft); transition: color .5s ease, text-shadow .5s ease; }
  .cm-v.big.tick { color: var(--ink); text-shadow: 0 0 12px color-mix(in oklch, var(--violet-soft) 70%, transparent); }
  .cm-kad { margin-top: 12px; padding-top: 10px; border-top: 1px dashed var(--line); }
  .cm-empty { margin: 6px 0 0; font-size: 9px; line-height: 1.55; color: var(--ink-faint); }
  .cm-contacts { margin: 6px 0 0; font-size: 9.5px; color: var(--ink-dim); }
  .sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
  @media (prefers-reduced-motion: reduce) {
    .cm-ring-fg, .cm-v.big, .cm-cell { transition: none; }
    .cm-v.big.tick { text-shadow: none; }
  }
</style>
