<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // FlagsCabinet — the moderation file cabinet (25/26)
  // #/bazar/sentinel/flags — reads the Drop 5 route (the service shipped
  // with Drop 4; the wire is this drop's rider). Newest first — the
  // operator's queue is a stack, not an archive. Filters compose.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bzToken, fmtAgo, shortId, errLine,
           FLAG_SEVERITIES, FLAG_SEVERITY_COLORS, FLAG_CATEGORIES }
    from "../../lib/bazar.svelte";
  import ObserverVeil from "./ObserverVeil.svelte";

  interface Flag {
    flag_id: string; category: string; severity: string; status: string;
    herald_id?: string; realm_id?: string; summary?: string;
    created_at?: number; updated_at?: number;
  }

  let items = $state<Flag[]>([]);
  let total = $state(0);
  let page = $state(1);
  let status = $state("");
  let category = $state("");
  let severity = $state("");
  let err = $state("");
  let denied = $state(false);
  let loading = $state(true);
  // OBSERVER SEAM (phase 20): no token renders the plane behind the veil
  // instead of bouncing to the phone gate.
  const observer = !bzToken();

  async function sweep(): Promise<void> {
    const t = bzToken();
    if (!t) { loading = false; return; }  // observer: the veil stands in
    loading = true; err = "";
    try {
      const res = await gateway.bazar.sentinelFlags(t, {
        status: status || undefined,
        category: category || undefined,
        severity: severity || undefined,
        page, per_page: 20,
      });
      items = (res.items ?? []) as Flag[];
      total = res.total ?? items.length;
    } catch (e) {
      err = errLine(e);
      denied = (e as { status?: number }).status === 403;
      items = [];
    } finally {
      loading = false;
    }
  }

  function refilter(): void { page = 1; sweep(); }

  onMount(sweep);
</script>

<section class="bz-panel">
  <div class="bz-spread">
    <div>
      <h2 class="bz-title">THE FLAGS CABINET</h2>
      <p class="bz-sub">{total} files — ward-layer observations, deduplicated, each
        resolved exactly once. Until a human acts, a flag is only a file.</p>
    </div>
    <button class="bz-btn ghost" data-nav onclick={() => go("/bazar/sentinel")}>THE CONSOLE</button>
  </div>

  {#if observer}
    <ObserverVeil
      plane="THE FLAGS CABINET"
      what="The moderation file cabinet — ward-layer observations, deduplicated, newest first. Until a human acts, a flag is only a file; each resolves exactly once."
      sees={[
        "The operator's queue — open files with severity, category, and subject",
        "Filters that compose: state, category, severity",
        "One click into any file — the evidence, and the one hammer",
      ]} />
  {:else}
  <div class="bz-row" style="margin-bottom:14px">
    <select class="bz-select fc-sel" bind:value={status} onchange={refilter} aria-label="Status filter">
      <option value="">ALL STATES</option>
      <option value="open">OPEN</option>
      <option value="dismissed">DISMISSED</option>
      <option value="acted">ACTED</option>
    </select>
    <select class="bz-select fc-sel" bind:value={category} onchange={refilter} aria-label="Category filter">
      <option value="">ALL CATEGORIES</option>
      {#each FLAG_CATEGORIES as c (c)}<option value={c}>{c.replace(/_/g, " ").toUpperCase()}</option>{/each}
    </select>
    <select class="bz-select fc-sel" bind:value={severity} onchange={refilter} aria-label="Severity filter">
      <option value="">ALL SEVERITIES</option>
      {#each FLAG_SEVERITIES as s (s)}<option value={s}>{s.toUpperCase()}</option>{/each}
    </select>
  </div>

  {#if err}
    <div class="bz-err">{#if denied}<b>THE CABINET IS SENTINEL-ONLY.</b> {/if}{err}</div>
  {:else if loading}
    <div class="bz-empty">OPENING THE CABINET…</div>
  {:else if items.length === 0}
    <div class="bz-empty">THE CABINET IS EMPTY UNDER THIS FILTER — the ward layer
      raises a file only when the record demands one.</div>
  {:else}
    <div class="fc-list">
      {#each items as f (f.flag_id)}
        <button class="fc-row" data-nav onclick={() => go(`/bazar/sentinel/flags/${f.flag_id}`)}>
          <span class="fc-sev bz-state-chip"
                style="color:{FLAG_SEVERITY_COLORS[f.severity] ?? 'var(--dim)'}">
            {f.severity.toUpperCase()}
          </span>
          <span class="fc-cat">{f.category.replace(/_/g, " ").toUpperCase()}</span>
          <span class="fc-summary">{f.summary ?? "—"}</span>
          <span class="fc-who bz-hash">{f.herald_id ? shortId(f.herald_id) : "platform"}</span>
          <span class="fc-status bz-state-chip"
                style="color:{f.status === 'open' ? 'var(--amber)' : 'var(--seal)'}">
            {f.status.toUpperCase()}
          </span>
          <span class="fc-when">{fmtAgo(f.updated_at ?? f.created_at)}</span>
        </button>
      {/each}
    </div>

    <div class="bz-row bz-mt" style="justify-content:center">
      <button class="bz-btn ghost" disabled={page <= 1} onclick={() => { page -= 1; sweep(); }}>← PREV</button>
      <span class="bz-chip">PAGE {page} · {total} FILES</span>
      <button class="bz-btn ghost" disabled={page * 20 >= total} onclick={() => { page += 1; sweep(); }}>NEXT →</button>
    </div>
  {/if}
  {/if}
</section>

<style>
  .fc-sel { width: auto; min-width: 150px; flex: none; }
  .fc-list { display: flex; flex-direction: column; gap: 8px; }
  .fc-row {
    display: grid; grid-template-columns: 90px 170px 1fr 100px 100px 70px;
    gap: 10px; align-items: center; text-align: left;
    background: rgba(255, 255, 255, 0.02); border: 1px solid var(--line);
    border-radius: 9px; padding: 11px 14px; cursor: pointer;
    font-family: inherit; color: var(--ink); transition: border-color 0.2s;
  }
  .fc-row:hover { border-color: rgba(255, 92, 92, 0.4); }
  .fc-cat { font-size: 10px; letter-spacing: 1.2px; color: var(--ink); }
  .fc-summary {
    font-size: 11.5px; color: var(--dim);
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  }
  .fc-who { font-size: 10px; }
  .fc-when { font-size: 10px; color: var(--dim); text-align: right; }
  @media (max-width: 860px) {
    .fc-row { grid-template-columns: 84px 1fr 80px; }
    .fc-summary, .fc-who, .fc-when { display: none; }
  }
</style>
