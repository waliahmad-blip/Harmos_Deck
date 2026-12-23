<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // FlagsCabinet — 7.2A "The Filing Cabinet" (25/26 · #/bazar/sentinel/flags)
  // Ward-layer observations as manila folders standing in a drawer:
  // each folder wears its severity as the colored tab on its spine, and
  // hovering pulls the folder a finger's width out of the drawer.
  // Newest first — the operator's queue is a stack, not an archive.
  // Filters compose. Reads the Drop 5 route.
  // Motifs unique to this screen: folder spine tabs, the drawer pull.
  // Not the notice wall (2.1B) — nothing is pinned; files stand in
  // a drawer.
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
      <h2 class="bz-title">THE FILING CABINET</h2>
<p class="harmos-plain-sub" data-plain-subtitle="1">Listings flagged by community members for safety review.</p>

      <p class="bz-sub">{total} files — ward-layer observations, deduplicated, each
        resolved exactly once. Until a human acts, a flag is only a file.</p>
    </div>
    <button class="bz-btn ghost" data-nav onclick={() => go("/bazar/sentinel")}>THE WARDEN'S DESK</button>
  </div>

  {#if observer}
    <ObserverVeil
      plane="THE FLAGS CABINET"
      what="The moderation file cabinet — ward-layer observations, deduplicated, newest first. Until a human acts, a flag is only a file; each resolves exactly once."
      sees={[
        "The operator's queue: open files with severity, category, and subject",
        "Filters that compose: state, category, severity",
        "One click into any file: the evidence, and the one hammer",
      ]} />
  {:else}
  <div class="bz-row" style="margin-bottom:14px">
    <select class="bz-select fl-sel" bind:value={status} onchange={refilter} aria-label="Status filter">
      <option value="">ALL STATES</option>
      <option value="open">OPEN</option>
      <option value="dismissed">DISMISSED</option>
      <option value="acted">ACTED</option>
    </select>
    <select class="bz-select fl-sel" bind:value={category} onchange={refilter} aria-label="Category filter">
      <option value="">ALL CATEGORIES</option>
      {#each FLAG_CATEGORIES as c (c)}<option value={c}>{c.replace(/_/g, " ").toUpperCase()}</option>{/each}
    </select>
    <select class="bz-select fl-sel" bind:value={severity} onchange={refilter} aria-label="Severity filter">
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
    <div class="fl-drawer">
      {#each items as f, i (f.flag_id)}
        <button class="fl-folder" data-nav style="--i:{i}; --tab:{FLAG_SEVERITY_COLORS[f.severity] ?? 'var(--dim)'}"
                onclick={() => go(`/bazar/sentinel/flags/${f.flag_id}`)}>
          <span class="fl-spinetab">{f.severity.toUpperCase()}</span>
          <span class="fl-cat">{f.category.replace(/_/g, " ").toUpperCase()}</span>
          <span class="fl-summary">{f.summary ?? "—"}</span>
          <span class="fl-who bz-hash">{f.herald_id ? shortId(f.herald_id) : "platform"}</span>
          <span class="fl-status bz-state-chip"
                style="color:{f.status === 'open' ? 'var(--amber)' : 'var(--seal)'}">
            {f.status.toUpperCase()}
          </span>
          <span class="fl-when">{fmtAgo(f.updated_at ?? f.created_at)}</span>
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


<p class="a11y-status" role="status" aria-live="polite">{#if err}err{/if}</p>
<style>
  .fl-sel { width: auto; min-width: 150px; flex: none; }

  /* ── the drawer of folders ───────────────────────────────────────── */
  .fl-drawer {
    display: flex; flex-direction: column; gap: 6px;
    border: 1px solid var(--line); border-radius: 10px;
    background:
      linear-gradient(180deg, rgb(var(--pal-000000) / 0.25), transparent 18%),
      rgb(var(--pal-ffffff) / 0.01);
    padding: 10px;
    box-shadow: inset 0 6px 14px rgb(var(--pal-000000) / 0.4);
  }
  .fl-folder { opacity: 1; transform: translateX(0); 
    position: relative;
    display: grid; grid-template-columns: 92px 170px 1fr 100px 100px 70px;
    gap: 10px; align-items: center; text-align: left;
    background: linear-gradient(180deg, rgb(var(--pal-ffffff) / 0.045), rgb(var(--pal-ffffff) / 0.015));
    border: 1px solid var(--line);
    border-radius: 4px 8px 8px 4px; padding: 11px 14px 11px 16px;
    cursor: pointer; font-family: inherit; color: var(--ink);
    
    
    transition: transform var(--silk-2) var(--silk-out),
                border-color var(--silk-2) var(--silk-out),
                box-shadow var(--silk-2) var(--silk-out);
  }
  /* the pull: the folder slides a finger's width out of the drawer */
  .fl-folder:hover {
    transform: translateX(7px);
    border-color: color-mix(in srgb, var(--tab) 55%, transparent);
    box-shadow: -6px 4px 14px rgb(var(--pal-000000) / 0.45);
  }
  /* the spine tab, colored by severity */
  .fl-spinetab {
    position: relative; font-size: 8px; letter-spacing: 1.8px; font-weight: 700;
    color: var(--tab); padding-left: 10px;
  }
  .fl-spinetab::before {
    content: ""; position: absolute; left: 0; top: -3px; bottom: -3px;
    width: 4px; border-radius: 2px; background: var(--tab);
  }
  .fl-cat { font-size: 10px; letter-spacing: 1.2px; color: var(--ink); }
  .fl-summary {
    font-size: 11.5px; color: var(--dim);
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  }
  .fl-who { font-size: 10px; }
  .fl-when { font-size: 10px; color: var(--dim); text-align: right; }
  @media (max-width: 860px) {
    .fl-folder { grid-template-columns: 84px 1fr 80px; }
    .fl-summary, .fl-who, .fl-when { display: none; }
  }

  @media (prefers-reduced-motion: reduce) {
  }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  select:focus-visible { outline: 2px solid var(--acc, #00e5ff); outline-offset: 1px; }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); clip-path: inset(50%); white-space: nowrap; }
</style>
