<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // SynodBench — eight wards, blind ballots (16/26 · #/bazar/synod)
  // The bench of appeals. Your appealed disputes render as
  // constellations: a star lights when a ballot lands, the vote stays
  // blind until the bench seals, then the outcome settles across the
  // stars. Deliberation runs against the local model server (Drop 4) —
  // when the wards are quiet, the bench says so honestly.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bzToken, fmtTs, errLine } from "../../lib/bazar.svelte";
  import WardConstellation from "./w/WardConstellation.svelte";
  import ObserverVeil from "./ObserverVeil.svelte";

  interface BenchItem {
    dispute_id: string; title?: string; status?: string;
    ballots?: number; quorum?: number; outcome?: string | null;
    appealed_at?: number;
  }

  let items = $state<BenchItem[]>([]);
  let wardsHealth = $state<Record<string, any> | null>(null);
  let note = $state("");
  let loading = $state(true);
  // OBSERVER SEAM (phase 20): no token renders the bench behind the veil
  // instead of bouncing to the phone gate.
  const observer = !bzToken();

  onMount(async () => {
    const t = bzToken();
    if (!t) { loading = false; return; }  // observer: the veil stands in
    try {
      // Ward health is a sentinel view; a non-sentinel herald gets an
      // honest 403 and the bench still renders from their own appeals.
      gateway.bazar.sentinelWards(t)
        .then((w) => { wardsHealth = w; })
        .catch(() => { wardsHealth = null; });

      const inbox = await gateway.bazar.dealsInbox(t);
      const bench: BenchItem[] = [];
      for (const d of inbox.items ?? []) {
        try {
          const room = await gateway.bazar.dealRoom(t, d.deal_id);
          const did = room?.dispute?.dispute_id;
          if (!did) continue;
          const file = await gateway.bazar.disputeRoom(t, did);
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
        note = "NO APPEALS BEFORE THE BENCH — the tier-1 court is holding its own.";
      }
    } catch (e) {
      note = errLine(e);
    } finally {
      loading = false;
    }
  });
</script>

<section class="bz-panel">
  <h2 class="bz-title">THE SYNOD BENCH</h2>
  <p class="bz-sub">Eight wards. Blind ballots. Quorum of five. A star lights when
    a ballot lands — the vote itself stays sealed until the bench does.</p>

  {#if loading}
    <div class="bz-empty">ASSEMBLING THE BENCH…</div>
  {:else if observer}
    <div class="sb-observer">
      <WardConstellation votes={0} quorum={5} sealed={false} />
      <ObserverVeil
        plane="THE SYNOD BENCH"
        what="Every appeal you carry here deliberates as a live constellation — a star lights when a ward's blind ballot lands, the vote sealed until the bench seals."
        sees={[
          "Your appeals, each drawn as its own ward constellation",
          "Ballots landing in real time — count visible, votes blind",
          "The sealed outcome the moment the bench closes",
        ]} />
    </div>
  {:else if items.length === 0}
    <div class="bz-empty">{note}</div>
  {:else}
    <div class="bz-grid two">
      {#each items as it (it.dispute_id)}
        <button class="sb-card" data-nav onclick={() => go(`/bazar/dispute/${it.dispute_id}`)}>
          <WardConstellation
            votes={it.ballots ?? 0}
            quorum={it.quorum ?? 5}
            sealed={it.status === "sealed" || !!it.outcome}
            outcome={it.outcome ?? null} />
          <div class="sb-meta">
            <span class="sb-title">{it.title ?? `Appeal ${it.dispute_id.slice(0, 8)}`}</span>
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

<style>
  .sb-card {
    display: flex; flex-direction: column; gap: 8px; align-items: center;
    background: rgba(255, 255, 255, 0.02); border: 1px solid var(--line);
    border-radius: 12px; padding: 16px; cursor: pointer;
    font-family: inherit; color: var(--ink);
    transition: border-color 0.2s, transform 0.15s;
  }
  .sb-card:hover { border-color: rgba(168, 85, 247, 0.45); transform: translateY(-2px); }
  .sb-meta { display: flex; flex-direction: column; gap: 3px; align-items: center; }
  .sb-title { font-size: 12px; letter-spacing: 0.5px; }
</style>
