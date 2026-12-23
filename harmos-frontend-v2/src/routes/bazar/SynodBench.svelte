<script lang="ts">
  import ProvChip from "../../components/ProvChip.svelte";
  import { pal } from "../../lib/palette.svelte";
  // ═════════════════════════════════════════════════════════════════════
  // SynodBench → THE OCTAGON TABLE (screen 4.4A · #/bazar/synod)
  // ─────────────────────────────────────────────────────────────────────
  // The bench of appeals, seen from above: eight ward seats around an
  // octagonal table. A landed ballot sweeps a violet glow around that
  // seat's rim — the count is visible, the vote stays BLIND. The seal
  // at the center of the table stays dark until all eight have turned;
  // then it reads the outcome.
  //
  // Deliberation runs against the local model server (Drop 4) — when
  // the wards are quiet, the bench says so honestly. The observer seam
  // shows the Eight Masks (W7) as the bench's instrument diagram —
  // honestly labeled, never a mock case.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bzToken, fmtTs, errLine } from "../../lib/bazar.svelte";
  import WardConstellation from "./w/WardConstellation.svelte";
  import ObserverVeil from "./ObserverVeil.svelte";
import ActionRefusal from "../../components/ActionRefusal.svelte";

  interface BenchItem {
    dispute_id: string; title?: string; status?: string;
    ballots?: number; quorum?: number; outcome?: string | null;
    appealed_at?: number;
  }

  let items = $state<BenchItem[]>([]);
  let refusal = $state<{ label: string; message: string } | null>(null);
  let wardsHealth = $state<Record<string, any> | null>(null);
  let note = $state("");
  let loading = $state(true);
  // OBSERVER SEAM (phase 20): no token renders the bench behind the veil
  // instead of bouncing to the phone gate.
  const observer = !bzToken();

  // the eight seats, clocked around the table from the top
  function seat(i: number): { x: number; y: number } {
    const a = (i / 8) * Math.PI * 2 - Math.PI / 2;
    return { x: 100 + 78 * Math.cos(a), y: 100 + 78 * Math.sin(a) };
  }
  const SEATS = Array.from({ length: 8 }, (_, i) => seat(i));

  function outcomeColor(sealed: boolean, outcome: string | null | undefined): string {
    if (!sealed) return pal("3080ff");
    return outcome === "overturn" ? "var(--alert)"
      : outcome === "uphold" ? "var(--seal)" : "var(--amber)";
  }

  onMount(async () => {
    const t = bzToken();
    if (!t) { loading = false; return; }  // observer: the veil stands in
    try {
      // Ward health is a sentinel view; a non-sentinel herald gets an
      // honest 403 and the bench still renders from their own appeals.
      gateway.bazar.sentinelWards(t).catch((e) => { refusal = { label: "SENTINEL WARDS", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; })
        .then((w) => { wardsHealth = w; })
        .catch(() => { wardsHealth = null; });

      const inbox = await gateway.bazar.dealsInbox(t).catch((e) => { refusal = { label: "DEALS INBOX", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
      const bench: BenchItem[] = [];
      for (const d of inbox.items ?? []) {
        try {
          const room = await gateway.bazar.dealRoom(t, d.deal_id).catch((e) => { refusal = { label: "DEAL ROOM", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
          const did = room?.dispute?.dispute_id;
          if (!did) continue;
          const file = await gateway.bazar.disputeRoom(t, did).catch((e) => { refusal = { label: "DISPUTE ROOM", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
          const ap = file?.appeal;
          if (!ap) continue;
          bench.push({
            dispute_id: did,
            title: d.listing_title,
            status: ap.status ?? "deliberating",
            ballots: ap.ballots_cast ?? ap.votes ?? 0,
            quorum: ap.quorum ?? 5,
            outcome: ap.outcome ?? null,
            appealed_at: ap.created_at ?? ap.appealed_at,
          });
        } catch { /* not your file */ }
      }
      items = bench;
      if (bench.length === 0) {
        note = "NO APPEALS BEFORE THE BENCH: the tier-1 court is holding its own.";
      }
    } catch (e) {
      note = errLine(e);
    } finally {
      loading = false;
    }
  });
</script>

<section class="bz-panel ot-panel">
  {#if refusal}<ActionRefusal label={refusal.label} message={refusal.message} dismiss={() => (refusal = null)} state="NOTHING CHANGED" compact />{/if}
  <h2 class="bz-title">THE OCTAGON TABLE <ProvChip source={loading ? "sim" : refusal ? "mock" : "live"} /></h2>
<p class="harmos-plain-sub" data-plain-subtitle="1">Review panel for weighing evidence and recording fair trade decisions.</p>

  <p class="bz-sub">Eight seats. Blind ballots. Quorum of five. A seat's rim glows
    when its ballot lands — the vote itself stays sealed until the table's
    center seal breaks dark.</p>

  {#if loading}
    <div class="bz-empty">SETTING THE TABLE…</div>
  {:else if observer}
    <div class="ot-observer">
      <WardConstellation votes={0} quorum={5} sealed={false} />
      <ObserverVeil
        plane="THE SYNOD BENCH"
        what="Every appeal you carry here sits at its own octagon table: a seat's rim glows when a ward's blind ballot lands, the vote sealed until the bench seals."
        sees={[
          "Your appeals, each drawn as its own eight-seat table",
          "Ballots landing in real time: count visible, votes blind",
          "The sealed outcome the moment the bench closes",
        ]} />
    </div>
  {:else if items.length === 0}
    <div class="bz-empty">{note}</div>
  {:else}
    <div class="bz-grid two">
      {#each items as it (it.dispute_id)}
        {@const sealed = it.status === "sealed" || !!it.outcome}
        {@const oc = outcomeColor(sealed, it.outcome)}
        <button class="ot-card" data-nav onclick={() => go(`/bazar/dispute/${it.dispute_id}`)}>
          <!-- the table, from above -->
          <svg viewBox="0 0 200 200" class="ot-table" role="img"
               aria-label={`${it.ballots ?? 0} of 8 blind ballots landed, quorum ${it.quorum ?? 5}`}>
            <!-- the octagon top -->
            <polygon points="100,14 160.8,39.2 186,100 160.8,160.8 100,186 39.2,160.8 14,100 39.2,39.2"
                     fill={`${pal("3080ff", 0.03)}`} stroke={`${pal("3080ff", 0.3)}`} stroke-width="1.5"/>
            <polygon points="100,30 149.5,50.5 170,100 149.5,149.5 100,170 50.5,149.5 30,100 50.5,50.5"
                     fill="none" stroke={`${pal("3080ff", 0.12)}`} stroke-width="1"/>
            <!-- the seats: a landed ballot sweeps the rim violet -->
            {#each SEATS as s, i (i)}
              <g class="ot-seat" class:lit={i < (it.ballots ?? 0)}
                 style="--oc:{sealed ? oc : pal("3080ff")}">
                <rect x={s.x - 9} y={s.y - 9} width="18" height="18" rx="3"
                      class="ot-seat-rim"/>
                <circle cx={s.x} cy={s.y} r="2.6" class="ot-seat-core"/>
              </g>
            {/each}
            <!-- the center seal — dark until the bench speaks -->
            <g class="ot-seal" class:broken={sealed} style="--oc:{oc}">
              <rect x="76" y="82" width="48" height="36" rx="4" class="ot-seal-face"/>
              <text x="100" y="99" text-anchor="middle" class="ot-seal-count">
                {sealed ? (it.outcome ?? "sealed").toUpperCase() : `${it.ballots ?? 0}/8`}
              </text>
              <text x="100" y="111" text-anchor="middle" class="ot-seal-sub">
                {sealed ? "THE BENCH HAS SPOKEN" : `QUORUM ${it.quorum ?? 5}`}
              </text>
            </g>
          </svg>
          <div class="ot-meta">
            <span class="ot-title">{it.title ?? `Appeal ${it.dispute_id.slice(0, 8)}`}</span>
            <span class="bz-dim" style="font-size:10px">
              appealed {fmtTs(it.appealed_at)} · {String(it.status ?? "deliberating").toUpperCase()}
            </span>
          </div>
        </button>
      {/each}
    </div>
  {/if}
</section>

{#if wardsHealth}
  <section class="bz-panel bz-mt">
    <h3 class="bz-title" style="font-size:12px">WARD UPLINK — SENTINEL VIEW</h3>
    <dl class="bz-mt">
      {#each Object.entries(wardsHealth) as [k, v] (k)}
        <div class="bz-kv"><dt>{k.toUpperCase().replace(/_/g, " ")}</dt>
          <dd>{typeof v === "object" ? JSON.stringify(v) : String(v)}</dd></div>
      {/each}
    </dl>
  </section>
{/if}

<section class="bz-panel bz-mt">
  <h3 class="bz-title" style="font-size:12px">WHY BLIND</h3>
  <p class="bz-sub" style="margin-bottom:0">A ward that can see the room's votes
    stops judging and starts following. Blind ballots force eight independent
    readings of the same sealed record — that independence is the entire product,
    and it is why a quorum of five means something.</p>
</section>


<p class="a11y-status" role="status" aria-live="polite">{#if loading}Loading…{:else}{#if items.length}{items.length} items loaded.{:else}No items.{/if}{/if}</p>
<style>
  .ot-panel { border-color: rgb(var(--pal-3080ff) / 0.18); }
  .ot-observer { display: flex; flex-direction: column; gap: 16px; }

  .ot-card {
    display: flex; flex-direction: column; gap: 8px; align-items: center;
    background: rgb(var(--pal-ffffff) / 0.02); border: 1px solid var(--line);
    border-radius: 12px; padding: 16px; cursor: pointer;
    font-family: inherit; color: var(--ink);
    transition: border-color var(--silk-1) var(--silk-out),
                transform var(--silk-1) var(--silk-out);
  }
  .ot-card:hover { border-color: rgb(var(--pal-3080ff) / 0.45); transform: translateY(-2px); }
  .ot-table { width: min(300px, 80vw); height: auto; }

  /* the seat: rim + core; lit = the violet sweep around the rim */
  .ot-seat-rim {
    fill: rgb(var(--pal-ffffff) / 0.02);
    stroke: var(--dim); stroke-width: 1; opacity: 0.5;
    transition: stroke var(--silk-2) var(--silk-out), opacity var(--silk-2) var(--silk-out),
                fill var(--silk-2) var(--silk-out);
  }
  .ot-seat-core { fill: var(--dim); opacity: 0.5; transition: fill var(--silk-2) var(--silk-out), opacity var(--silk-2) var(--silk-out); }
  .ot-seat.lit .ot-seat-rim {
    stroke: var(--oc); opacity: 1;
    fill: color-mix(in srgb, var(--oc) 16%, transparent);
    filter: drop-shadow(0 0 5px var(--oc));
  }
  .ot-seat.lit .ot-seat-core { fill: var(--oc); opacity: 1; }

  /* the center seal: dark until the bench speaks */
  .ot-seal-face {
    fill: rgb(var(--pal-0a0a10)); stroke: var(--dim); stroke-width: 1; opacity: 0.8;
    transition: stroke var(--silk-2) var(--silk-out);
  }
  .ot-seal.broken .ot-seal-face { stroke: var(--oc); }
  .ot-seal-count { font-size: 11px; font-weight: 700; fill: var(--ink); font-variant-numeric: tabular-nums; }
  .ot-seal.broken .ot-seal-count { fill: var(--oc); }
  .ot-seal-sub { font-size: 4.6px; letter-spacing: 1.4px; fill: var(--dim); }

  .ot-meta { display: flex; flex-direction: column; gap: 3px; align-items: center; }
  .ot-title { font-size: 12px; letter-spacing: 0.5px; }

  @media (prefers-reduced-motion: reduce) {
    .ot-seat-rim, .ot-seat-core, .ot-seal-face { transition: none; }
  }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
