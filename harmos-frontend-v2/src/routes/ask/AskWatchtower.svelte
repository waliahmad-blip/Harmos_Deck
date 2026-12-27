<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // AskWatchtower - THE WATCHTOWER (Lane 2 · #/watchtower)
  // ─────────────────────────────────────────────────────────────────────
  // Standing obligations the oracle owes you: watches re-ask a question on
  // a cadence and flag the moment the answer changes; appeals carry a
  // contested verdict and the ruling that followed.
  // ═════════════════════════════════════════════════════════════════════

  import { onMount } from "svelte";
  import { go } from "../../lib/router.svelte";
  import { askApi } from "../../lib/ask.api";
  import type { AskWatch, AskAppeal } from "../../lib/ask.api";
  import {
    activeDoor, appeals, closeWatch, loadAppeals, loadWatches,
    refreshAskSession, setMachineKey, watches,
    APPEAL_STATUS_FACES, WATCH_STATUS_FACES,
  } from "../../lib/ask.svelte";

  let { onClose }: { onClose?: () => void } = $props();

  type Tab = "watches" | "appeals";
  type Face = { label: string; token: string };

  let tab = $state<Tab>("watches");
  let watchFilter = $state("all");
  let appealFilter = $state("all");
  let search = $state("");
  let openWatch = $state<string | null>(null);
  let openAppeal = $state<string | null>(null);
  let confirming = $state<string | null>(null);
  let closing = $state<string | null>(null);
  let notice = $state("");
  let noticeOk = $state(true);
  let signedIn = $state(false);
  let mounted = $state(false);
  let keyDraft = $state("");
  let keyOpen = $state(false);
  let keyError = $state("");
  let copied = $state("");
  let tick = $state(0);
  let searchEl = $state<HTMLInputElement | null>(null);

  const WATCH_FILTERS: readonly { id: string; label: string }[] = [
    { id: "all", label: "All" },
    { id: "active", label: "Watching" },
    { id: "triggered", label: "Changed" },
    { id: "closed", label: "Closed" },
  ];
  const APPEAL_FILTERS: readonly { id: string; label: string }[] = [
    { id: "all", label: "All" },
    { id: "open", label: "Open" },
    { id: "upheld", label: "Upheld" },
    { id: "overturned", label: "Overturned" },
    { id: "dismissed", label: "Dismissed" },
  ];

  // An unrecognised status is shown as unrecognised, never guessed into a
  // known face: a value the client does not know is not a verdict it may name.
  function faceOf(map: Record<string, Face>, key: string): Face {
    const hit = map[key];
    return hit ? hit : { label: "UNRECOGNISED", token: "alert" };
  }

  function epochMs(v: number | null): number | null {
    if (v === null || !Number.isFinite(v) || v <= 0) return null;
    return v < 1e12 ? v * 1000 : v;
  }

  function stamp(v: number | null): string {
    const ms = epochMs(v);
    if (ms === null) return "Not recorded";
    return new Date(ms).toLocaleString(undefined, {
      year: "numeric", month: "short", day: "2-digit",
      hour: "2-digit", minute: "2-digit",
    });
  }

  function ago(v: number | null): string {
    void tick;
    const ms = epochMs(v);
    if (ms === null) return "never";
    const diff = Date.now() - ms;
    if (diff < 0) return "scheduled";
    const mins = Math.floor(diff / 60000);
    if (mins < 1) return "just now";
    if (mins < 60) return mins + "m ago";
    const hrs = Math.floor(mins / 60);
    if (hrs < 24) return hrs + "h ago";
    const days = Math.floor(hrs / 24);
    if (days < 30) return days + "d ago";
    return Math.floor(days / 30) + "mo ago";
  }

  function cadence(hours: number): string {
    if (!Number.isFinite(hours) || hours <= 0) return "No cadence set";
    if (hours === 1) return "Every hour";
    if (hours < 24) return "Every " + hours + " hours";
    if (hours === 24) return "Every day";
    if (hours % 24 === 0) return "Every " + hours / 24 + " days";
    return "Every " + hours + " hours";
  }

  // A sweep is due when the cadence has elapsed since the last one. Shown as
  // an estimate from the recorded fields, never as a gateway promise.
  function duePct(w: AskWatch): number {
    void tick;
    const ms = epochMs(w.last_swept_at);
    if (ms === null || w.status !== "active" || w.cadence_hours <= 0) return 0;
    const span = w.cadence_hours * 3600000;
    return Math.max(0, Math.min(100, Math.round(((Date.now() - ms) / span) * 100)));
  }

  const needle = $derived(search.trim().toLowerCase());

  const watchRows = $derived.by(() => {
    let rows: AskWatch[] = watches.rows;
    if (watchFilter !== "all") rows = rows.filter((w) => w.status === watchFilter);
    if (needle) {
      rows = rows.filter((w) =>
        w.question.toLowerCase().includes(needle) ||
        w.query_id.toLowerCase().includes(needle) ||
        w.trigger_note.toLowerCase().includes(needle));
    }
    return rows;
  });

  const appealRows = $derived.by(() => {
    let rows: AskAppeal[] = appeals.rows;
    if (appealFilter !== "all") rows = rows.filter((a) => a.status === appealFilter);
    if (needle) {
      rows = rows.filter((a) =>
        a.reason.toLowerCase().includes(needle) ||
        a.query_id.toLowerCase().includes(needle) ||
        a.resolution_note.toLowerCase().includes(needle));
    }
    return rows;
  });

  const watchCount = $derived(watches.rows.length);
  const appealCount = $derived(appeals.rows.length);
  const changedCount = $derived(watches.rows.filter((w) => w.status === "triggered").length);
  const openAppealCount = $derived(appeals.rows.filter((a) => a.status === "open").length);
  const activeCount = $derived(watches.rows.filter((w) => w.status === "active").length);
  const busy = $derived(tab === "watches" ? watches.loading : appeals.loading);
  const loadError = $derived(tab === "watches" ? watches.error : appeals.error);
  const door = $derived(activeDoor());
  const doorLabel = $derived(
    door === "machine" ? "MACHINE KEY" : door === "herald" ? "HERALD SESSION"
    : door === "deck" ? "DECK SESSION" : "NO CREDENTIAL");
  const shownCount = $derived(tab === "watches" ? watchRows.length : appealRows.length);
  const totalCount = $derived(tab === "watches" ? watchCount : appealCount);

  async function refresh(): Promise<void> {
    notice = "";
    // The Ask client carries its own credential, bridged from the Notary
    // session. Bridge first: checking before it reports a signed-in herald
    // as a stranger.
    refreshAskSession();
    signedIn = askApi.hasCredential();
    if (!signedIn) return;
    await Promise.all([loadWatches(), loadAppeals()]);
  }

  async function doClose(watchId: string): Promise<void> {
    closing = watchId;
    notice = "";
    const msg = await closeWatch(watchId);
    closing = null;
    confirming = null;
    noticeOk = msg === "Watch closed.";
    notice = msg;
  }

  function applyKey(): void {
    const k = keyDraft.trim();
    if (!k.startsWith("hmk_")) {
      keyError = "A machine key starts with hmk_. Nothing was stored.";
      return;
    }
    keyError = "";
    setMachineKey(k);
    keyDraft = "";
    keyOpen = false;
    void refresh();
  }

  async function copyId(value: string): Promise<void> {
    try {
      await navigator.clipboard.writeText(value);
      copied = value;
      setTimeout(() => { if (copied === value) copied = ""; }, 1600);
    } catch {
      noticeOk = false;
      notice = "This browser blocked the clipboard. Select the id and copy it manually.";
    }
  }

  function toggleWatch(id: string): void { openWatch = openWatch === id ? null : id; }
  function toggleAppeal(id: string): void { openAppeal = openAppeal === id ? null : id; }
  function openCard(queryId: string): void { go("/ask/c/" + encodeURIComponent(queryId)); }

  function onKey(e: KeyboardEvent): void {
    if (e.key === "Escape") {
      if (confirming) { confirming = null; return; }
      if (keyOpen) { keyOpen = false; return; }
      if (openWatch !== null || openAppeal !== null) {
        openWatch = null; openAppeal = null;
        return;
      }
      if (onClose) onClose();
      return;
    }
    if (e.key === "/" && document.activeElement !== searchEl) {
      e.preventDefault();
      searchEl?.focus();
    }
  }

  onMount(() => {
    mounted = true;
    void refresh();
    const id = setInterval(() => { tick += 1; }, 30000);
    // A herald admitted at the Notary, in this tab or another, opens this
    // ledger without the operator having to press recheck.
    const admitted = () => { void refresh(); };
    const stored = (e: StorageEvent) => { if (e.key === "harmos.bazar.session") void refresh(); };
    const focused = () => { if (!askApi.hasCredential()) void refresh(); };
    window.addEventListener("harmos:herald-admitted", admitted);
    window.addEventListener("storage", stored);
    window.addEventListener("focus", focused);
    return () => {
      clearInterval(id);
      window.removeEventListener("harmos:herald-admitted", admitted);
      window.removeEventListener("storage", stored);
      window.removeEventListener("focus", focused);
    };
  });
</script>

<svelte:window onkeydown={onKey} />

<section class="wt" aria-label="Watchtower">
  <div class="wt-aurora" aria-hidden="true"></div>
  <div class="wt-grid" aria-hidden="true"></div>

  <header class="wt-head">
    <div class="wt-title">
      <button data-nav class="wt-back mono" type="button" onclick={() => go("/ask")}>
        <span aria-hidden="true">‹</span> ASK
      </button>
      <span class="wt-kicker mono">STANDING LEDGERS</span>
      <h1 class="wt-h1">THE <em>WATCHTOWER</em></h1>
      <p class="wt-sub">Questions re-asked on a cadence, and verdicts you contested.</p>
    </div>
    <div class="wt-head-right">
      <span class="wt-door mono" class:off={door === "anonymous"} title="Which door your requests walk through">
        <i class="wt-door-dot"></i>{doorLabel}
      </span>
      <button class="wt-refresh mono" type="button" onclick={() => void refresh()}
              disabled={busy} aria-busy={busy}>
        <span class="wt-spin" class:go={busy} aria-hidden="true">⟳</span>
        {busy ? "LOADING" : "REFRESH"}
      </button>
      {#if onClose}
        <button class="wt-close mono" type="button" onclick={onClose} aria-label="Close the watchtower">
          <span aria-hidden="true">✕</span>
        </button>
      {/if}
    </div>
  </header>
<p class="harmos-plain-sub harmos-plain-sub--compact" data-plain-subtitle="1">Track answers and get alerted when supporting facts change.</p>


  {#if !signedIn && mounted}
    <div class="wt-gate" role="alert">
      <span class="wt-gate-mark" aria-hidden="true">◈</span>
      <h2 class="wt-gate-title">This ledger needs an Ask credential</h2>
      <p class="wt-gate-body">
        Watches and appeals belong to the identity that filed them. The Ask door takes a
        herald session from the Notary, or a machine key. A deck login is a different
        principal and does not open this ledger.
      </p>
      <div class="wt-gate-doors">
        <button data-nav class="wt-gate-btn mono" type="button" onclick={() => go("/bazar")}>
          SIGN IN AT THE BAZAR
        </button>
        <button class="wt-gate-alt mono" type="button" onclick={() => { keyOpen = !keyOpen; keyError = ""; }}>
          {keyOpen ? "HIDE MACHINE KEY" : "USE A MACHINE KEY"}
        </button>
      </div>
      {#if keyOpen}
        <div class="wt-key">
          <label class="wt-key-l mono" for="wt-key-in">MACHINE KEY</label>
          <div class="wt-key-row">
            <input id="wt-key-in" class="wt-key-in mono" type="password" bind:value={keyDraft}
                   placeholder="hmk_…" autocomplete="off" spellcheck="false" />
            <button class="wt-key-go mono" type="button" onclick={applyKey}>USE KEY</button>
          </div>
          <p class="wt-key-note">Held in memory for this tab only. Never written to storage.</p>
          {#if keyError}<p class="wt-key-err mono" role="alert">{keyError}</p>{/if}
        </div>
      {/if}
      <button class="wt-gate-recheck mono" type="button" onclick={() => void refresh()}>
        I ALREADY SIGNED IN: RECHECK
      </button>
    </div>
  {:else}
    <div class="wt-stats">
      <button class="wt-stat" type="button" class:on={tab === "watches" && watchFilter === "active"}
              onclick={() => { tab = "watches"; watchFilter = "active"; }}>
        <span class="wt-stat-n">{activeCount}</span>
        <span class="wt-stat-l mono">ON WATCH</span>
        <span class="wt-stat-bar"><i style="width:{watchCount ? (activeCount / watchCount) * 100 : 0}%"></i></span>
      </button>
      <button class="wt-stat" type="button" class:hot={changedCount > 0}
              class:on={tab === "watches" && watchFilter === "triggered"}
              onclick={() => { tab = "watches"; watchFilter = "triggered"; }}>
        <span class="wt-stat-n">{changedCount}</span>
        <span class="wt-stat-l mono">CHANGED</span>
        <span class="wt-stat-bar amber"><i style="width:{watchCount ? (changedCount / watchCount) * 100 : 0}%"></i></span>
      </button>
      <button class="wt-stat" type="button" class:hot={openAppealCount > 0}
              class:on={tab === "appeals" && appealFilter === "open"}
              onclick={() => { tab = "appeals"; appealFilter = "open"; }}>
        <span class="wt-stat-n">{openAppealCount}</span>
        <span class="wt-stat-l mono">AWAITING RULING</span>
        <span class="wt-stat-bar amber"><i style="width:{appealCount ? (openAppealCount / appealCount) * 100 : 0}%"></i></span>
      </button>
      <button class="wt-stat" type="button" class:on={tab === "appeals" && appealFilter === "all"}
              onclick={() => { tab = "appeals"; appealFilter = "all"; }}>
        <span class="wt-stat-n">{appealCount}</span>
        <span class="wt-stat-l mono">APPEALS FILED</span>
        <span class="wt-stat-bar"><i style="width:{appealCount ? 100 : 0}%"></i></span>
      </button>
    </div>

    <div class="wt-bar">
      <div class="wt-tabs" role="tablist" aria-label="Ledger">
        <button class="wt-tab mono" type="button" role="tab" aria-selected={tab === "watches"}
                class:on={tab === "watches"} onclick={() => { tab = "watches"; notice = ""; }}>
          WATCHES<span class="wt-tab-n">{watchCount}</span>
        </button>
        <button class="wt-tab mono" type="button" role="tab" aria-selected={tab === "appeals"}
                class:on={tab === "appeals"} onclick={() => { tab = "appeals"; notice = ""; }}>
          APPEALS<span class="wt-tab-n">{appealCount}</span>
        </button>
      </div>
      <label class="wt-search">
        <span class="sr-only">Filter rows</span>
        <span class="wt-search-ico" aria-hidden="true">⌕</span>
        <input class="wt-search-in mono" type="search" bind:value={search} bind:this={searchEl}
               placeholder="Filter by question, reason or id" />
        <kbd class="wt-kbd mono" aria-hidden="true">/</kbd>
      </label>
    </div>

    <div class="wt-filters">
      <div class="wt-chips" role="group" aria-label="Status filter">
        {#if tab === "watches"}
          {#each WATCH_FILTERS as f (f.id)}
            <button class="wt-chip mono" type="button" class:on={watchFilter === f.id}
                    aria-pressed={watchFilter === f.id} onclick={() => (watchFilter = f.id)}>{f.label}</button>
          {/each}
        {:else}
          {#each APPEAL_FILTERS as f (f.id)}
            <button class="wt-chip mono" type="button" class:on={appealFilter === f.id}
                    aria-pressed={appealFilter === f.id} onclick={() => (appealFilter = f.id)}>{f.label}</button>
          {/each}
        {/if}
      </div>
      <span class="wt-shown mono">{shownCount} OF {totalCount}</span>
    </div>

    {#if notice}
      <p class="wt-notice mono" class:err={!noticeOk} role="status">{notice}</p>
    {/if}

    {#if loadError}
      <div class="wt-fail" role="alert">
        <span class="wt-fail-mark" aria-hidden="true">!</span>
        <div class="wt-fail-text">
          <strong>This ledger could not be read.</strong>
          <span>{loadError}</span>
        </div>
        <button class="wt-fail-btn mono" type="button" onclick={() => void refresh()}>RETRY</button>
      </div>
    {:else if busy}
      <ul class="wt-list" aria-busy="true">
        {#each [0, 1, 2] as i (i)}
          <li class="wt-skel" style="--d:{i * 90}ms">
            <span class="sk-pill"></span><span class="sk-line w70"></span><span class="sk-line w40"></span>
          </li>
        {/each}
      </ul>
    {:else if tab === "watches"}
      {#if watchRows.length === 0}
        <div class="wt-empty">
          <span class="wt-empty-art" aria-hidden="true"><i></i><i></i><i></i></span>
          <h2 class="wt-empty-title">{watchCount === 0 ? "Nothing on watch yet" : "No watch matches this filter"}</h2>
          <p class="wt-empty-body">
            {watchCount === 0
              ? "Ask a question, then put it on watch. The oracle re-asks it on your cadence and flags the moment the answer changes."
              : "Clear the filter or search to see the rest of your watches."}
          </p>
          {#if watchCount === 0}
            <button data-nav class="wt-empty-btn mono" type="button" onclick={() => go("/ask")}>ASK A QUESTION</button>
          {:else}
            <button class="wt-empty-btn mono" type="button" onclick={() => { watchFilter = "all"; search = ""; }}>CLEAR FILTERS</button>
          {/if}
        </div>
      {:else}
        <ul class="wt-list">
          {#each watchRows as w, i (w.watch_id)}
            {@const f = faceOf(WATCH_STATUS_FACES, w.status)}
            {@const pct = duePct(w)}
            <li class="wt-row" class:open={openWatch === w.watch_id} class:changed={w.status === "triggered"} style="--d:{i * 45}ms">
              <button class="wt-row-head" type="button" onclick={() => toggleWatch(w.watch_id)} aria-expanded={openWatch === w.watch_id}>
                <span class="wt-face mono" style="--face:var(--{f.token})">
                  {#if w.status === "triggered"}<i class="wt-pulse"></i>{/if}{f.label}
                </span>
                <span class="wt-q">{w.question}</span>
                <span class="wt-meta">
                  <span class="wt-when mono">{ago(w.last_swept_at)}</span>
                  {#if w.status === "active"}
                    <span class="wt-due" title="Estimated from the recorded cadence and last sweep">
                      <i style="width:{pct}%"></i>
                    </span>
                  {/if}
                </span>
                <span class="wt-caret" aria-hidden="true">›</span>
              </button>
              {#if openWatch === w.watch_id}
                <div class="wt-detail">
                  <dl class="wt-dl">
                    <div><dt class="mono">CADENCE</dt><dd>{cadence(w.cadence_hours)}</dd></div>
                    <div><dt class="mono">LAST SWEPT</dt><dd>{stamp(w.last_swept_at)}</dd></div>
                    <div><dt class="mono">CHANGED</dt><dd>{stamp(w.triggered_at)}</dd></div>
                    <div><dt class="mono">OPENED</dt><dd>{stamp(w.created_at)}</dd></div>
                  </dl>
                  <div class="wt-ids">
                    <button class="wt-id mono" type="button" onclick={() => void copyId(w.query_id)} title="Copy query id">
                      <span class="wt-id-l">QUERY</span>{w.query_id}
                      <span class="wt-id-c">{copied === w.query_id ? "COPIED" : "COPY"}</span>
                    </button>
                    <button class="wt-id mono" type="button" onclick={() => void copyId(w.watch_id)} title="Copy watch id">
                      <span class="wt-id-l">WATCH</span>{w.watch_id}
                      <span class="wt-id-c">{copied === w.watch_id ? "COPIED" : "COPY"}</span>
                    </button>
                  </div>
                  {#if w.trigger_note}
                    <p class="wt-note"><span class="mono wt-note-l">WHAT CHANGED</span>{w.trigger_note}</p>
                  {/if}
                  <div class="wt-actions">
                    <button class="wt-act mono" type="button" onclick={() => openCard(w.query_id)}>OPEN ANSWER</button>
                    {#if w.status !== "closed"}
                      {#if confirming === w.watch_id}
                        <span class="wt-confirm">
                          <span class="wt-confirm-q">Stop watching this question?</span>
                          <button class="wt-act danger mono" type="button" disabled={closing === w.watch_id} onclick={() => void doClose(w.watch_id)}>
                            {closing === w.watch_id ? "CLOSING…" : "YES, CLOSE"}
                          </button>
                          <button class="wt-act mono" type="button" onclick={() => (confirming = null)}>KEEP</button>
                        </span>
                      {:else}
                        <button class="wt-act mono" type="button" onclick={() => (confirming = w.watch_id)}>CLOSE WATCH</button>
                      {/if}
                    {:else}
                      <span class="wt-closed mono">This watch is closed.</span>
                    {/if}
                  </div>
                </div>
              {/if}
            </li>
          {/each}
        </ul>
      {/if}
    {:else if appealRows.length === 0}
      <div class="wt-empty">
        <span class="wt-empty-art scales" aria-hidden="true"><i></i><i></i><i></i></span>
        <h2 class="wt-empty-title">{appealCount === 0 ? "No appeal filed" : "No appeal matches this filter"}</h2>
        <p class="wt-empty-body">
          {appealCount === 0
            ? "When you disagree with a verdict, appeal it from the answer card. The ruling and its reasoning appear here."
            : "Clear the filter or search to see the rest of your appeals."}
        </p>
        {#if appealCount === 0}
          <button data-nav class="wt-empty-btn mono" type="button" onclick={() => go("/ask")}>OPEN THE ORACLE</button>
        {:else}
          <button class="wt-empty-btn mono" type="button" onclick={() => { appealFilter = "all"; search = ""; }}>CLEAR FILTERS</button>
        {/if}
      </div>
    {:else}
      <ul class="wt-list">
        {#each appealRows as a, i (a.appeal_id)}
          {@const f = faceOf(APPEAL_STATUS_FACES, a.status)}
          <li class="wt-row" class:open={openAppeal === a.appeal_id} class:changed={a.status === "open"} style="--d:{i * 45}ms">
            <button class="wt-row-head" type="button" onclick={() => toggleAppeal(a.appeal_id)} aria-expanded={openAppeal === a.appeal_id}>
              <span class="wt-face mono" style="--face:var(--{f.token})">
                {#if a.status === "open"}<i class="wt-pulse"></i>{/if}{f.label}
              </span>
              <span class="wt-q">{a.reason}</span>
              <span class="wt-meta"><span class="wt-when mono">{ago(a.created_at)}</span></span>
              <span class="wt-caret" aria-hidden="true">›</span>
            </button>
            {#if openAppeal === a.appeal_id}
              <div class="wt-detail">
                <dl class="wt-dl">
                  <div><dt class="mono">FILED</dt><dd>{stamp(a.created_at)}</dd></div>
                  <div><dt class="mono">RULED</dt><dd>{stamp(a.resolved_at)}</dd></div>
                </dl>
                <div class="wt-ids">
                  <button class="wt-id mono" type="button" onclick={() => void copyId(a.query_id)} title="Copy query id">
                    <span class="wt-id-l">QUERY</span>{a.query_id}
                    <span class="wt-id-c">{copied === a.query_id ? "COPIED" : "COPY"}</span>
                  </button>
                  <button class="wt-id mono" type="button" onclick={() => void copyId(a.appeal_id)} title="Copy appeal id">
                    <span class="wt-id-l">APPEAL</span>{a.appeal_id}
                    <span class="wt-id-c">{copied === a.appeal_id ? "COPIED" : "COPY"}</span>
                  </button>
                </div>
                {#if a.resolution_note}
                  <p class="wt-note"><span class="mono wt-note-l">RULING</span>{a.resolution_note}</p>
                {:else}
                  <p class="wt-note pending"><span class="mono wt-note-l">RULING</span>No ruling recorded yet.</p>
                {/if}
                <div class="wt-actions">
                  <button class="wt-act mono" type="button" onclick={() => openCard(a.query_id)}>OPEN ANSWER</button>
                </div>
              </div>
            {/if}
          </li>
        {/each}
      </ul>
    {/if}
    <p class="wt-foot mono">Esc collapses · / searches · times refresh every 30s</p>
  {/if}
</section>

<style>
  .wt { position: relative; width: 100%; min-width: 0; display: flex; flex-direction: column; gap: 18px;
    padding: 26px 26px 44px; max-width: 1180px; margin: 0 auto; isolation: isolate; overflow-x: clip; }
  .sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }

  .wt-aurora { position: absolute; inset: 0 0 auto; height: 340px; z-index: -2; pointer-events: none; overflow: hidden;
    background: radial-gradient(50% 95% at 24% 0%, rgba(0,229,255,.10), transparent 70%),
                radial-gradient(45% 95% at 80% 10%, rgba(147,197,253,.08), transparent 70%);
    filter: blur(14px); }
  .wt-grid { position: absolute; inset: 0; z-index: -1; pointer-events: none; opacity: .35;
    background-image: linear-gradient(rgba(103,232,249,.045) 1px, transparent 1px),
                      linear-gradient(90deg, rgba(103,232,249,.045) 1px, transparent 1px);
    background-size: 46px 46px;
    mask-image: radial-gradient(70% 55% at 50% 0%, #000, transparent 85%); }

  .wt-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 18px; flex-wrap: wrap; }
  .wt-back { display: inline-flex; align-items: center; gap: 5px; font-size: 8px; letter-spacing: .18em;
    padding: 4px 9px 4px 6px; margin-bottom: 9px; border-radius: 999px; cursor: pointer;
    background: rgba(8,14,24,.6); border: 1px solid var(--line); color: var(--info-soft);
    transition: border-color .18s ease, color .18s ease, transform .14s ease; }
  .wt-back span { font-size: 12px; line-height: 1; }
  .wt-back:hover { border-color: var(--harmos); color: var(--acc-soft); transform: translateX(-2px); }
  .wt-back:focus-visible { outline: 2px solid var(--harmos); outline-offset: 2px; }
  .wt-kicker { display: block; font-size: 8px; letter-spacing: .24em; color: var(--ink-faint); margin-bottom: 7px; }
  .wt-h1 { margin: 0; font-family: Orbitron, sans-serif; font-weight: 800; font-size: 32px;
    letter-spacing: .03em; line-height: 1.02; color: var(--ink); }
  .wt-h1 em { font-style: normal; background: linear-gradient(96deg, var(--acc-soft), var(--info-soft) 55%, var(--harmos));
    -webkit-background-clip: text; background-clip: text; color: transparent; }
  .wt-sub { margin: 8px 0 0; font-size: 12px; color: var(--ink-faint); letter-spacing: .02em; max-width: 52ch; line-height: 1.6; }
  .wt-head-right { display: flex; align-items: center; gap: 10px; }
  .wt-door { display: inline-flex; align-items: center; gap: 6px; font-size: 7.5px; letter-spacing: .16em;
    padding: 5px 10px; border: 1px solid var(--proof); color: var(--proof); border-radius: 999px; }
  .wt-door-dot { width: 5px; height: 5px; border-radius: 50%; background: currentColor; box-shadow: 0 0 6px currentColor; }
  .wt-door.off { border-color: var(--amber); color: var(--amber); border-style: dashed; }
  .wt-refresh { display: inline-flex; align-items: center; gap: 6px; font-size: 8.5px; letter-spacing: .16em;
    padding: 7px 13px; border-radius: 8px; cursor: pointer; background: rgba(8,14,24,.6);
    border: 1px solid var(--line-strong); color: var(--ink);
    transition: border-color .18s ease, color .18s ease, transform .12s ease; }
  .wt-refresh:hover:not(:disabled) { border-color: var(--harmos); color: var(--acc-soft); transform: translateY(-1px); }
  .wt-refresh:focus-visible { outline: 2px solid var(--harmos); outline-offset: 2px; }
  .wt-refresh:disabled { opacity: .5; cursor: progress; }
  .wt-close { display: grid; place-items: center; width: 30px; height: 30px; border-radius: 8px; cursor: pointer;
    background: rgba(8,14,24,.6); border: 1px solid var(--line-strong); color: var(--ink-faint); font-size: 12px;
    transition: border-color .18s ease, color .18s ease, transform .14s ease, background .18s ease; }
  .wt-close:hover { border-color: var(--bad-soft); color: var(--bad-soft); background: rgba(248,113,113,.1); transform: rotate(90deg); }
  .wt-close:focus-visible { outline: 2px solid var(--harmos); outline-offset: 2px; }
  .wt-spin { display: inline-block; font-size: 11px; }
  .wt-spin.go { animation: wt-rot .9s linear infinite; }
  @keyframes wt-rot { to { transform: rotate(360deg); } }

  .wt-gate { display: flex; flex-direction: column; align-items: center; gap: 11px; text-align: center;
    padding: 42px 26px; border: 1px dashed var(--amber); border-radius: 16px;
    background: linear-gradient(180deg, rgba(251,191,36,.05), rgba(251,191,36,.01)); }
  .wt-gate-mark { font-size: 28px; color: var(--amber); text-shadow: 0 0 18px rgba(251,191,36,.45); }
  .wt-gate-title { margin: 0; font-size: 18px; letter-spacing: .02em; }
  .wt-gate-body { margin: 0; font-size: 12px; color: var(--ink-faint); max-width: 52ch; line-height: 1.7; }
  .wt-gate-doors { display: flex; gap: 9px; flex-wrap: wrap; justify-content: center; margin-top: 4px; }
  .wt-gate-btn { font-size: 9px; letter-spacing: .18em; padding: 10px 20px; border-radius: 9px; cursor: pointer;
    background: var(--amber); border: 1px solid var(--amber); color: var(--sc-azure-8); font-weight: 600;
    transition: filter .18s ease, transform .12s ease, box-shadow .18s ease; }
  .wt-gate-btn:hover { filter: brightness(1.08); transform: translateY(-1px); box-shadow: 0 6px 20px rgba(251,191,36,.22); }
  .wt-gate-btn:focus-visible { outline: 2px solid var(--ink); outline-offset: 2px; }
  .wt-gate-alt { font-size: 9px; letter-spacing: .18em; padding: 10px 18px; border-radius: 9px; cursor: pointer;
    background: transparent; border: 1px solid var(--line-strong); color: var(--ink);
    transition: border-color .18s ease, color .18s ease, transform .12s ease; }
  .wt-gate-alt:hover { border-color: var(--harmos); color: var(--acc-soft); transform: translateY(-1px); }
  .wt-gate-alt:focus-visible { outline: 2px solid var(--harmos); outline-offset: 2px; }
  .wt-key { width: min(420px, 100%); display: flex; flex-direction: column; gap: 6px; text-align: left;
    padding: 14px; border-radius: 11px; border: 1px solid var(--line); background: rgba(8,14,24,.55);
    animation: wt-unfold .22s ease; }
  .wt-key-l { font-size: 7px; letter-spacing: .2em; color: var(--ink-faint); }
  .wt-key-row { display: flex; gap: 7px; }
  .wt-key-in { flex: 1; min-width: 0; font-size: 11px; padding: 8px 11px; border-radius: 8px; color: var(--ink);
    background: rgba(255,255,255,.03); border: 1px solid var(--line); transition: border-color .18s ease; }
  .wt-key-in:focus { outline: none; border-color: var(--harmos); }
  .wt-key-go { font-size: 8px; letter-spacing: .16em; padding: 8px 13px; border-radius: 8px; cursor: pointer;
    background: transparent; border: 1px solid var(--harmos); color: var(--acc-soft); transition: background .18s ease; }
  .wt-key-go:hover { background: rgba(0,229,255,.12); }
  .wt-key-go:focus-visible { outline: 2px solid var(--ink); outline-offset: 2px; }
  .wt-key-note { margin: 0; font-size: 10px; color: var(--ink-faint); }
  .wt-key-err { margin: 0; font-size: 9.5px; color: var(--alert); }
  .wt-gate-recheck { font-size: 8px; letter-spacing: .16em; padding: 7px 14px; border-radius: 8px; cursor: pointer;
    background: transparent; border: 1px solid var(--line); color: var(--ink-faint);
    transition: border-color .18s ease, color .18s ease, transform .12s ease; }
  .wt-gate-recheck:hover { border-color: var(--harmos); color: var(--acc-soft); transform: translateY(-1px); }
  .wt-gate-recheck:focus-visible { outline: 2px solid var(--harmos); outline-offset: 2px; }

  .wt-stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; }
  .wt-stat { display: flex; flex-direction: column; gap: 5px; padding: 14px 15px; text-align: left; cursor: pointer;
    border: 1px solid var(--line); border-radius: 12px; background: rgba(255,255,255,.015); color: var(--ink);
    transition: border-color .2s ease, background .2s ease, transform .14s ease; }
  .wt-stat:hover { border-color: var(--line-strong); background: rgba(255,255,255,.035); transform: translateY(-2px); }
  .wt-stat:focus-visible { outline: 2px solid var(--harmos); outline-offset: 2px; }
  .wt-stat.on { border-color: var(--harmos); background: rgba(0,229,255,.06); }
  .wt-stat.hot { border-color: var(--amber); }
  .wt-stat-n { font-family: Orbitron, sans-serif; font-weight: 700; font-size: 25px; line-height: 1; }
  .wt-stat.hot .wt-stat-n { color: var(--amber); }
  .wt-stat-l { font-size: 7px; letter-spacing: .18em; color: var(--ink-faint); }
  .wt-stat-bar { display: block; height: 2px; border-radius: 2px; background: rgba(255,255,255,.07); overflow: hidden; }
  .wt-stat-bar i { display: block; height: 100%; background: var(--harmos); transition: width .5s cubic-bezier(.2,.7,.3,1); }
  .wt-stat-bar.amber i { background: var(--amber); }

  .wt-bar { position: sticky; top: 0; z-index: 3; display: flex; align-items: center; justify-content: space-between;
    gap: 14px; flex-wrap: wrap; padding: 10px 0; border-bottom: 1px solid var(--line);
    background: linear-gradient(180deg, rgba(6,10,18,.94), rgba(6,10,18,.78)); backdrop-filter: blur(8px); }
  .wt-tabs { display: flex; gap: 4px; }
  .wt-tab { display: inline-flex; align-items: center; gap: 7px; font-size: 9px; letter-spacing: .17em;
    padding: 8px 15px; border-radius: 8px 8px 0 0; cursor: pointer; background: transparent;
    border: 1px solid transparent; border-bottom: none; color: var(--ink-faint);
    transition: color .18s ease, background .18s ease, border-color .18s ease; }
  .wt-tab:hover { color: var(--ink); background: rgba(255,255,255,.03); }
  .wt-tab:focus-visible { outline: 2px solid var(--harmos); outline-offset: -2px; }
  .wt-tab.on { color: var(--acc-soft); border-color: var(--line); background: rgba(0,229,255,.07); }
  .wt-tab-n { font-size: 8px; padding: 1px 6px; border-radius: 999px; background: rgba(255,255,255,.08); }
  .wt-search { position: relative; flex: 1; min-width: 220px; max-width: 360px; display: flex; align-items: center; }
  .wt-search-ico { position: absolute; left: 10px; font-size: 12px; color: var(--ink-faint); pointer-events: none; }
  .wt-search-in { width: 100%; font-size: 10px; padding: 8px 30px 8px 26px; border-radius: 8px; color: var(--ink);
    background: rgba(255,255,255,.025); border: 1px solid var(--line);
    transition: border-color .18s ease, background .18s ease, box-shadow .18s ease; }
  .wt-search-in::placeholder { color: var(--ink-faint); }
  .wt-search-in:hover { border-color: var(--line-strong); }
  .wt-search-in:focus { outline: none; border-color: var(--harmos); background: rgba(0,229,255,.05); box-shadow: 0 0 0 3px rgba(0,229,255,.09); }
  .wt-kbd { position: absolute; right: 9px; font-size: 8px; padding: 1px 5px; border-radius: 4px;
    border: 1px solid var(--line); color: var(--ink-faint); pointer-events: none; }

  .wt-filters { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
  .wt-chips { display: flex; gap: 6px; flex-wrap: wrap; }
  .wt-chip { font-size: 8px; letter-spacing: .15em; padding: 5px 11px; border-radius: 999px; cursor: pointer;
    background: transparent; border: 1px solid var(--line); color: var(--ink-faint);
    transition: color .16s ease, border-color .16s ease, background .16s ease, transform .12s ease; }
  .wt-chip:hover { color: var(--ink); border-color: var(--line-strong); transform: translateY(-1px); }
  .wt-chip:focus-visible { outline: 2px solid var(--harmos); outline-offset: 2px; }
  .wt-chip.on { color: var(--acc-soft); border-color: var(--harmos); background: rgba(0,229,255,.09); }
  .wt-shown { font-size: 7.5px; letter-spacing: .16em; color: var(--ink-faint); }

  .wt-notice { margin: 0; font-size: 9.5px; letter-spacing: .08em; padding: 9px 13px; border-radius: 8px;
    border: 1px solid var(--proof); color: var(--proof); background: rgba(52,211,153,.06); animation: wt-unfold .2s ease; }
  .wt-notice.err { border-color: var(--alert); color: var(--alert); background: rgba(248,113,113,.06); }

  .wt-fail { display: flex; align-items: center; gap: 13px; padding: 16px 18px; border-radius: 12px;
    border: 1px solid var(--alert); background: rgba(248,113,113,.05); }
  .wt-fail-mark { display: grid; place-items: center; width: 26px; height: 26px; flex: none; border-radius: 50%;
    border: 1px solid var(--alert); color: var(--alert); font-size: 13px; }
  .wt-fail-text { display: flex; flex-direction: column; gap: 3px; flex: 1; font-size: 11.5px; }
  .wt-fail-text strong { color: var(--alert); font-weight: 600; }
  .wt-fail-text span { color: var(--ink-faint); line-height: 1.5; }
  .wt-fail-btn { font-size: 8.5px; letter-spacing: .16em; padding: 7px 14px; border-radius: 8px; cursor: pointer;
    background: transparent; border: 1px solid var(--alert); color: var(--alert); transition: background .18s ease; }
  .wt-fail-btn:hover { background: rgba(248,113,113,.12); }
  .wt-fail-btn:focus-visible { outline: 2px solid var(--ink); outline-offset: 2px; }

  .wt-list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 8px; }
  .wt-skel { display: flex; flex-direction: column; gap: 9px; padding: 17px 18px; border: 1px solid var(--line);
    border-radius: 12px; animation: wt-in .3s ease both; animation-delay: var(--d); }
  .sk-pill { width: 74px; height: 16px; border-radius: 999px; }
  .sk-line { display: block; height: 9px; border-radius: 5px; }
  .sk-line.w70 { width: 70%; } .sk-line.w40 { width: 40%; }
  .sk-pill, .sk-line { background: linear-gradient(90deg, rgba(255,255,255,.05), rgba(255,255,255,.12), rgba(255,255,255,.05));
    background-size: 200% 100%; animation: wt-shimmer 1.4s ease-in-out infinite; }
  @keyframes wt-shimmer { 0% { background-position: 200% 0; } 100% { background-position: -200% 0; } }
  @keyframes wt-in { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: none; } }

  .wt-row { border: 1px solid var(--line); border-radius: 12px; overflow: hidden; background: rgba(255,255,255,.014);
    animation: wt-in .32s ease both; animation-delay: var(--d);
    transition: border-color .2s ease, background .2s ease, box-shadow .2s ease; }
  .wt-row:hover { border-color: var(--line-strong); background: rgba(255,255,255,.03); }
  .wt-row.changed { border-left: 2px solid var(--amber); }
  .wt-row.open { border-color: var(--harmos); box-shadow: 0 6px 26px rgba(0,229,255,.08); }
  .wt-row-head { display: grid; grid-template-columns: auto 1fr auto auto; align-items: center; gap: 12px;
    width: 100%; text-align: left; padding: 14px 16px; background: transparent; border: none; cursor: pointer; color: var(--ink); }
  .wt-row-head:focus-visible { outline: 2px solid var(--harmos); outline-offset: -2px; }
  .wt-face { display: inline-flex; align-items: center; gap: 5px; font-size: 7.5px; letter-spacing: .16em;
    padding: 4px 9px; border-radius: 999px; border: 1px solid var(--face); color: var(--face); white-space: nowrap; }
  .wt-pulse { width: 5px; height: 5px; border-radius: 50%; background: currentColor; animation: wt-pulse 1.8s ease-in-out infinite; }
  @keyframes wt-pulse { 0%,100% { opacity: 1; box-shadow: 0 0 0 0 currentColor; } 50% { opacity: .55; box-shadow: 0 0 0 4px transparent; } }
  .wt-q { font-size: 12.5px; line-height: 1.45; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .wt-meta { display: flex; flex-direction: column; align-items: flex-end; gap: 5px; }
  .wt-when { font-size: 8.5px; letter-spacing: .1em; color: var(--ink-faint); white-space: nowrap; }
  .wt-due { display: block; width: 54px; height: 2px; border-radius: 2px; background: rgba(255,255,255,.08); overflow: hidden; }
  .wt-due i { display: block; height: 100%; background: var(--acc-soft); transition: width .6s ease; }
  .wt-caret { font-size: 17px; color: var(--ink-faint); transition: transform .22s ease, color .22s ease; }
  .wt-row.open .wt-caret { transform: rotate(90deg); color: var(--harmos); }

  .wt-detail { padding: 4px 16px 16px; border-top: 1px solid var(--line); animation: wt-unfold .22s ease; }
  @keyframes wt-unfold { from { opacity: 0; transform: translateY(-4px); } to { opacity: 1; transform: none; } }
  .wt-dl { display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px 20px; margin: 14px 0 0; }
  .wt-dl div { display: flex; flex-direction: column; gap: 3px; min-width: 0; }
  .wt-dl dt { font-size: 7px; letter-spacing: .18em; color: var(--ink-faint); }
  .wt-dl dd { margin: 0; font-size: 11.5px; line-height: 1.45; }
  .wt-ids { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 12px; }
  .wt-id { display: inline-flex; align-items: center; gap: 7px; max-width: 100%; font-size: 9px; padding: 6px 10px;
    border-radius: 8px; cursor: pointer; background: rgba(255,255,255,.02); border: 1px solid var(--line);
    color: var(--ink-faint); overflow-wrap: anywhere; transition: border-color .18s ease, color .18s ease; }
  .wt-id:hover { border-color: var(--harmos); color: var(--acc-soft); }
  .wt-id:focus-visible { outline: 2px solid var(--harmos); outline-offset: 2px; }
  .wt-id-l { font-size: 6.5px; letter-spacing: .18em; opacity: .7; }
  .wt-id-c { font-size: 6.5px; letter-spacing: .16em; padding: 1px 5px; border-radius: 4px; border: 1px solid currentColor; }
  .wt-note { margin: 14px 0 0; padding: 11px 13px; border-radius: 9px; border: 1px solid var(--line);
    background: rgba(255,255,255,.02); font-size: 11.5px; line-height: 1.65; }
  .wt-note.pending { border-style: dashed; color: var(--ink-faint); }
  .wt-note-l { display: block; font-size: 7px; letter-spacing: .18em; color: var(--ink-faint); margin-bottom: 5px; }

  .wt-actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-top: 14px; }
  .wt-act { font-size: 8.5px; letter-spacing: .15em; padding: 7px 14px; border-radius: 8px; cursor: pointer;
    background: transparent; border: 1px solid var(--line-strong); color: var(--ink);
    transition: border-color .18s ease, color .18s ease, background .18s ease, transform .12s ease; }
  .wt-act:hover:not(:disabled) { border-color: var(--harmos); color: var(--acc-soft); transform: translateY(-1px); }
  .wt-act:focus-visible { outline: 2px solid var(--harmos); outline-offset: 2px; }
  .wt-act:disabled { opacity: .5; cursor: progress; }
  .wt-act.danger { border-color: var(--alert); color: var(--alert); }
  .wt-act.danger:hover:not(:disabled) { background: rgba(248,113,113,.12); }
  .wt-confirm { display: inline-flex; align-items: center; gap: 8px; flex-wrap: wrap; animation: wt-unfold .18s ease; }
  .wt-confirm-q { font-size: 11px; color: var(--amber); }
  .wt-closed { font-size: 8.5px; letter-spacing: .12em; color: var(--ink-faint); }

  .wt-empty { display: flex; flex-direction: column; align-items: center; gap: 11px; text-align: center;
    padding: 48px 26px; border: 1px dashed var(--line-strong); border-radius: 16px; background: rgba(255,255,255,.012); }
  .wt-empty-art { position: relative; display: block; width: 54px; height: 54px; }
  .wt-empty-art i { position: absolute; inset: 0; border: 1px solid rgba(103,232,249,.35); border-radius: 50%;
    animation: wt-ring 3.2s ease-in-out infinite; }
  .wt-empty-art i:nth-child(2) { inset: 9px; animation-delay: .35s; }
  .wt-empty-art i:nth-child(3) { inset: 18px; animation-delay: .7s; background: rgba(0,229,255,.18); }
  .wt-empty-art.scales i { border-radius: 10px; }
  @keyframes wt-ring { 0%,100% { opacity: .35; transform: scale(1); } 50% { opacity: .9; transform: scale(1.06); } }
  .wt-empty-title { margin: 0; font-size: 16px; letter-spacing: .02em; }
  .wt-empty-body { margin: 0; font-size: 12px; color: var(--ink-faint); max-width: 50ch; line-height: 1.7; }
  .wt-empty-btn { margin-top: 4px; font-size: 8.5px; letter-spacing: .17em; padding: 9px 18px; border-radius: 9px; cursor: pointer;
    background: transparent; border: 1px solid var(--harmos); color: var(--acc-soft);
    transition: background .18s ease, transform .12s ease, box-shadow .18s ease; }
  .wt-empty-btn:hover { background: rgba(0,229,255,.1); transform: translateY(-1px); box-shadow: 0 6px 20px rgba(0,229,255,.14); }
  .wt-empty-btn:focus-visible { outline: 2px solid var(--ink); outline-offset: 2px; }
  .wt-foot { margin: 4px 0 0; font-size: 7.5px; letter-spacing: .14em; color: var(--ink-faint); text-align: center; opacity: .7; }

  @media (max-width: 860px) {
    .wt { padding: 18px 14px 34px; gap: 14px; }
    .wt-h1 { font-size: 24px; }
    .wt-stats { grid-template-columns: repeat(2, 1fr); }
    .wt-dl { grid-template-columns: 1fr; }
    .wt-row-head { grid-template-columns: auto 1fr auto; gap: 9px; padding: 12px 13px; }
    .wt-meta { display: none; }
    .wt-q { white-space: normal; }
    .wt-search { max-width: none; }
    .wt-bar { position: static; }
  }
  @media (prefers-reduced-motion: reduce) {
    .wt *, .wt *::before, .wt *::after { animation-duration: .001ms !important; animation-iteration-count: 1 !important; transition-duration: .001ms !important; }
    .wt-stat:hover, .wt-chip:hover, .wt-act:hover:not(:disabled), .wt-empty-btn:hover,
    .wt-gate-btn:hover, .wt-gate-alt:hover, .wt-gate-recheck:hover, .wt-refresh:hover:not(:disabled), .wt-back:hover { transform: none; }
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }

  input:focus-visible { outline: 2px solid var(--acc, #00e5ff); outline-offset: 1px; }
</style>
