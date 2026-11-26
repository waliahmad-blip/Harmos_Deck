<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // AskWatchtower — THE WATCHTOWER (#/watchtower)
  // ─────────────────────────────────────────────────────────────────────
  // Two ledgers the oracle keeps on your behalf: watches, which re-ask a
  // question on a cadence and flag when the answer changes, and appeals,
  // which contest a verdict and carry the ruling that followed.
  // ═════════════════════════════════════════════════════════════════════

  import { onMount } from "svelte";
  import { go } from "../../lib/router.svelte";
  import { askApi } from "../../lib/ask.api";
  import type { AskWatch, AskAppeal } from "../../lib/ask.api";
  import {
    watches, loadWatches, closeWatch,
    appeals, loadAppeals,
    WATCH_STATUS_FACES, APPEAL_STATUS_FACES,
    refreshAskSession,
  } from "../../lib/ask.svelte";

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
  const busy = $derived(tab === "watches" ? watches.loading : appeals.loading);
  const loadError = $derived(tab === "watches" ? watches.error : appeals.error);

  async function refresh(): Promise<void> {
    notice = "";
    // The Ask client carries its own credential, bridged from the deck session.
    // Bridge first: checking before the bridge reports a signed-in operator as a stranger.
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

  function toggleWatch(id: string): void {
    openWatch = openWatch === id ? null : id;
  }
  function toggleAppeal(id: string): void {
    openAppeal = openAppeal === id ? null : id;
  }
  function openCard(queryId: string): void {
    go("/ask/c/" + encodeURIComponent(queryId));
  }

  onMount(() => {
    mounted = true;
    void refresh();
  });
</script>

<section class="wt" aria-label="Watchtower">
  <header class="wt-head">
    <div class="wt-title">
      <span class="wt-kicker mono">ASK · STANDING LEDGERS</span>
      <h1 class="font-display">THE <span class="spectral-text">WATCHTOWER</span></h1>
      <p class="wt-sub">Questions re-asked on a cadence, and verdicts you contested.</p>
    </div>
    <div class="wt-head-right">
      <span class="wt-cred mono" class:off={!signedIn}>
        {signedIn ? "SIGNED IN" : "SIGN-IN REQUIRED"}
      </span>
      <button class="wt-refresh mono" type="button" onclick={() => void refresh()}
              disabled={busy} aria-busy={busy}>
        {busy ? "LOADING…" : "REFRESH"}
      </button>
    </div>
  </header>

  {#if !signedIn && mounted}
    <div class="wt-gate" role="alert">
      <span class="wt-gate-mark" aria-hidden="true">◈</span>
      <h2 class="wt-gate-title">Your watchtower is private</h2>
      <p class="wt-gate-body">
        Watches and appeals belong to your identity. Sign in to read them — nothing
        is shown here until the gateway confirms who is asking.
      </p>
      <button class="wt-gate-btn mono" type="button" onclick={() => go("/auth")}>SIGN IN</button>
      <button class="wt-gate-recheck mono" type="button" onclick={() => void refresh()}>I ALREADY SIGNED IN — RECHECK</button>
    </div>
  {:else}
    <div class="wt-stats">
      <div class="wt-stat">
        <span class="wt-stat-n font-display">{watchCount}</span>
        <span class="wt-stat-l mono">WATCHES</span>
      </div>
      <div class="wt-stat" class:hot={changedCount > 0}>
        <span class="wt-stat-n font-display">{changedCount}</span>
        <span class="wt-stat-l mono">CHANGED</span>
      </div>
      <div class="wt-stat">
        <span class="wt-stat-n font-display">{appealCount}</span>
        <span class="wt-stat-l mono">APPEALS</span>
      </div>
      <div class="wt-stat" class:hot={openAppealCount > 0}>
        <span class="wt-stat-n font-display">{openAppealCount}</span>
        <span class="wt-stat-l mono">AWAITING RULING</span>
      </div>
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
        <input class="wt-search-in mono" type="search" bind:value={search}
               placeholder="Filter by question, reason or id" />
      </label>
    </div>

    <div class="wt-filters" role="group" aria-label="Status filter">
      {#if tab === "watches"}
        {#each WATCH_FILTERS as f (f.id)}
          <button class="wt-chip mono" type="button" class:on={watchFilter === f.id}
                  aria-pressed={watchFilter === f.id} onclick={() => (watchFilter = f.id)}>
            {f.label}
          </button>
        {/each}
      {:else}
        {#each APPEAL_FILTERS as f (f.id)}
          <button class="wt-chip mono" type="button" class:on={appealFilter === f.id}
                  aria-pressed={appealFilter === f.id} onclick={() => (appealFilter = f.id)}>
            {f.label}
          </button>
        {/each}
      {/if}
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
          <li class="wt-skel">
            <span class="sk-line w70"></span>
            <span class="sk-line w40"></span>
          </li>
        {/each}
      </ul>
    {:else if tab === "watches"}
      {#if watchRows.length === 0}
        <div class="wt-empty">
          <span class="wt-empty-mark" aria-hidden="true">◎</span>
          <h2 class="wt-empty-title">
            {watchCount === 0 ? "Nothing on watch yet" : "No watch matches this filter"}
          </h2>
          <p class="wt-empty-body">
            {watchCount === 0
              ? "Ask a question, then put it on watch. The oracle re-asks it on your cadence and flags the moment the answer changes."
              : "Clear the filter or search to see the rest of your watches."}
          </p>
          {#if watchCount === 0}
            <button class="wt-empty-btn mono" type="button" onclick={() => go("/ask")}>ASK A QUESTION</button>
          {:else}
            <button class="wt-empty-btn mono" type="button"
                    onclick={() => { watchFilter = "all"; search = ""; }}>CLEAR FILTERS</button>
          {/if}
        </div>
      {:else}
        <ul class="wt-list">
          {#each watchRows as w (w.watch_id)}
            {@const f = faceOf(WATCH_STATUS_FACES, w.status)}
            <li class="wt-row" class:open={openWatch === w.watch_id}>
              <button class="wt-row-head" type="button" onclick={() => toggleWatch(w.watch_id)}
                      aria-expanded={openWatch === w.watch_id}>
                <span class="wt-face mono" style="--face:var(--{f.token})">{f.label}</span>
                <span class="wt-q">{w.question}</span>
                <span class="wt-when mono">{ago(w.last_swept_at)}</span>
                <span class="wt-caret" aria-hidden="true">›</span>
              </button>
              {#if openWatch === w.watch_id}
                <div class="wt-detail">
                  <dl class="wt-dl">
                    <div><dt class="mono">CADENCE</dt><dd>{cadence(w.cadence_hours)}</dd></div>
                    <div><dt class="mono">LAST SWEPT</dt><dd>{stamp(w.last_swept_at)}</dd></div>
                    <div><dt class="mono">CHANGED</dt><dd>{stamp(w.triggered_at)}</dd></div>
                    <div><dt class="mono">OPENED</dt><dd>{stamp(w.created_at)}</dd></div>
                    <div><dt class="mono">QUERY</dt><dd class="mono wt-id">{w.query_id}</dd></div>
                    <div><dt class="mono">WATCH</dt><dd class="mono wt-id">{w.watch_id}</dd></div>
                  </dl>
                  {#if w.trigger_note}
                    <p class="wt-note"><span class="mono wt-note-l">WHAT CHANGED</span>{w.trigger_note}</p>
                  {/if}
                  <div class="wt-actions">
                    <button class="wt-act mono" type="button" onclick={() => openCard(w.query_id)}>
                      OPEN ANSWER
                    </button>
                    {#if w.status !== "closed"}
                      {#if confirming === w.watch_id}
                        <span class="wt-confirm">
                          <span class="wt-confirm-q">Stop watching this question?</span>
                          <button class="wt-act danger mono" type="button" disabled={closing === w.watch_id}
                                  onclick={() => void doClose(w.watch_id)}>
                            {closing === w.watch_id ? "CLOSING…" : "YES, CLOSE"}
                          </button>
                          <button class="wt-act mono" type="button" onclick={() => (confirming = null)}>KEEP</button>
                        </span>
                      {:else}
                        <button class="wt-act mono" type="button" onclick={() => (confirming = w.watch_id)}>
                          CLOSE WATCH
                        </button>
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
        <span class="wt-empty-mark" aria-hidden="true">⚖</span>
        <h2 class="wt-empty-title">
          {appealCount === 0 ? "No appeal filed" : "No appeal matches this filter"}
        </h2>
        <p class="wt-empty-body">
          {appealCount === 0
            ? "When you disagree with a verdict, appeal it from the answer card. The ruling and its reasoning appear here."
            : "Clear the filter or search to see the rest of your appeals."}
        </p>
        {#if appealCount === 0}
          <button class="wt-empty-btn mono" type="button" onclick={() => go("/ask")}>OPEN THE ORACLE</button>
        {:else}
          <button class="wt-empty-btn mono" type="button"
                  onclick={() => { appealFilter = "all"; search = ""; }}>CLEAR FILTERS</button>
        {/if}
      </div>
    {:else}
      <ul class="wt-list">
        {#each appealRows as a (a.appeal_id)}
          {@const f = faceOf(APPEAL_STATUS_FACES, a.status)}
          <li class="wt-row" class:open={openAppeal === a.appeal_id}>
            <button class="wt-row-head" type="button" onclick={() => toggleAppeal(a.appeal_id)}
                    aria-expanded={openAppeal === a.appeal_id}>
              <span class="wt-face mono" style="--face:var(--{f.token})">{f.label}</span>
              <span class="wt-q">{a.reason}</span>
              <span class="wt-when mono">{ago(a.created_at)}</span>
              <span class="wt-caret" aria-hidden="true">›</span>
            </button>
            {#if openAppeal === a.appeal_id}
              <div class="wt-detail">
                <dl class="wt-dl">
                  <div><dt class="mono">FILED</dt><dd>{stamp(a.created_at)}</dd></div>
                  <div><dt class="mono">RULED</dt><dd>{stamp(a.resolved_at)}</dd></div>
                  <div><dt class="mono">QUERY</dt><dd class="mono wt-id">{a.query_id}</dd></div>
                  <div><dt class="mono">APPEAL</dt><dd class="mono wt-id">{a.appeal_id}</dd></div>
                </dl>
                {#if a.resolution_note}
                  <p class="wt-note"><span class="mono wt-note-l">RULING</span>{a.resolution_note}</p>
                {:else}
                  <p class="wt-note pending"><span class="mono wt-note-l">RULING</span>No ruling recorded yet.</p>
                {/if}
                <div class="wt-actions">
                  <button class="wt-act mono" type="button" onclick={() => openCard(a.query_id)}>
                    OPEN ANSWER
                  </button>
                </div>
              </div>
            {/if}
          </li>
        {/each}
      </ul>
    {/if}
  {/if}
</section>

<style>
  .wt { display: flex; flex-direction: column; gap: 18px; padding: 22px 24px 40px; max-width: 1180px; margin: 0 auto; }
  .sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }

  .wt-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 18px; flex-wrap: wrap; }
  .wt-kicker { display: block; font-size: 8px; letter-spacing: .22em; color: var(--ink-faint); margin-bottom: 6px; }
  .wt-title h1 { margin: 0; font-size: 30px; letter-spacing: .02em; line-height: 1.05; }
  .wt-sub { margin: 7px 0 0; font-size: 12px; color: var(--ink-faint); letter-spacing: .02em; max-width: 52ch; }
  .wt-head-right { display: flex; align-items: center; gap: 10px; }
  .wt-cred { font-size: 8px; letter-spacing: .16em; padding: 5px 9px; border: 1px solid var(--proof); color: var(--proof); border-radius: 999px; }
  .wt-cred.off { border-color: var(--amber); color: var(--amber); border-style: dashed; }
  .wt-refresh { font-size: 8.5px; letter-spacing: .16em; padding: 7px 13px; border-radius: 8px; cursor: pointer;
    background: transparent; border: 1px solid var(--line-strong); color: var(--ink);
    transition: border-color .18s ease, color .18s ease, background .18s ease, transform .12s ease; }
  .wt-refresh:hover:not(:disabled) { border-color: var(--aegis); color: var(--aegis); transform: translateY(-1px); }
  .wt-refresh:focus-visible { outline: 2px solid var(--aegis); outline-offset: 2px; }
  .wt-refresh:disabled { opacity: .45; cursor: not-allowed; }

  .wt-gate { display: flex; flex-direction: column; align-items: center; gap: 10px; text-align: center;
    padding: 40px 26px; border: 1px dashed var(--amber); border-radius: 14px; background: rgba(251, 191, 36, .04); }
  .wt-gate-mark { font-size: 26px; color: var(--amber); }
  .wt-gate-title { margin: 0; font-size: 17px; letter-spacing: .02em; }
  .wt-gate-body { margin: 0; font-size: 12px; color: var(--ink-faint); max-width: 46ch; line-height: 1.6; }
  .wt-gate-btn { margin-top: 6px; font-size: 9px; letter-spacing: .18em; padding: 9px 20px; border-radius: 8px; cursor: pointer;
    background: var(--amber); border: 1px solid var(--amber); color: var(--bg);
    transition: filter .18s ease, transform .12s ease; }
  .wt-gate-btn:hover { filter: brightness(1.1); transform: translateY(-1px); }
  .wt-gate-btn:focus-visible { outline: 2px solid var(--ink); outline-offset: 2px; }
  .wt-gate-recheck { margin-top: 2px; font-size: 8px; letter-spacing: .16em; padding: 7px 14px; border-radius: 8px; cursor: pointer;
    background: transparent; border: 1px solid var(--line-strong); color: var(--ink-faint);
    transition: border-color .18s ease, color .18s ease, transform .12s ease; }
  .wt-gate-recheck:hover { border-color: var(--aegis); color: var(--aegis); transform: translateY(-1px); }
  .wt-gate-recheck:focus-visible { outline: 2px solid var(--aegis); outline-offset: 2px; }
  @media (prefers-reduced-motion: reduce) { .wt-gate-recheck:hover { transform: none; } }

  .wt-stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; }
  .wt-stat { display: flex; flex-direction: column; gap: 3px; padding: 13px 15px; border: 1px solid var(--line);
    border-radius: 11px; background: rgba(255, 255, 255, .015); transition: border-color .2s ease, background .2s ease; }
  .wt-stat:hover { border-color: var(--line-strong); background: rgba(255, 255, 255, .03); }
  .wt-stat.hot { border-color: var(--amber); }
  .wt-stat-n { font-size: 24px; line-height: 1; }
  .wt-stat.hot .wt-stat-n { color: var(--amber); }
  .wt-stat-l { font-size: 7.5px; letter-spacing: .18em; color: var(--ink-faint); }

  .wt-bar { display: flex; align-items: center; justify-content: space-between; gap: 14px; flex-wrap: wrap;
    border-bottom: 1px solid var(--line); padding-bottom: 10px; }
  .wt-tabs { display: flex; gap: 4px; }
  .wt-tab { display: inline-flex; align-items: center; gap: 7px; font-size: 9px; letter-spacing: .17em;
    padding: 8px 15px; border-radius: 8px 8px 0 0; cursor: pointer; background: transparent;
    border: 1px solid transparent; border-bottom: none; color: var(--ink-faint);
    transition: color .18s ease, background .18s ease, border-color .18s ease; }
  .wt-tab:hover { color: var(--ink); background: rgba(255, 255, 255, .03); }
  .wt-tab:focus-visible { outline: 2px solid var(--aegis); outline-offset: -2px; }
  .wt-tab.on { color: var(--aegis); border-color: var(--line); background: rgba(255, 255, 255, .04); }
  .wt-tab-n { font-size: 8px; padding: 1px 6px; border-radius: 999px; background: rgba(255, 255, 255, .07); }
  .wt-search { flex: 1; min-width: 210px; max-width: 340px; }
  .wt-search-in { width: 100%; font-size: 10px; padding: 8px 12px; border-radius: 8px; color: var(--ink);
    background: rgba(255, 255, 255, .02); border: 1px solid var(--line);
    transition: border-color .18s ease, background .18s ease; }
  .wt-search-in::placeholder { color: var(--ink-faint); }
  .wt-search-in:hover { border-color: var(--line-strong); }
  .wt-search-in:focus { outline: none; border-color: var(--aegis); background: rgba(255, 255, 255, .04); }

  .wt-filters { display: flex; gap: 6px; flex-wrap: wrap; }
  .wt-chip { font-size: 8px; letter-spacing: .15em; padding: 5px 11px; border-radius: 999px; cursor: pointer;
    background: transparent; border: 1px solid var(--line); color: var(--ink-faint);
    transition: color .16s ease, border-color .16s ease, background .16s ease; }
  .wt-chip:hover { color: var(--ink); border-color: var(--line-strong); }
  .wt-chip:focus-visible { outline: 2px solid var(--aegis); outline-offset: 2px; }
  .wt-chip.on { color: var(--aegis); border-color: var(--aegis); background: rgba(56, 189, 248, .07); }

  .wt-notice { margin: 0; font-size: 9.5px; letter-spacing: .08em; padding: 9px 13px; border-radius: 8px;
    border: 1px solid var(--proof); color: var(--proof); background: rgba(52, 211, 153, .05); }
  .wt-notice.err { border-color: var(--alert); color: var(--alert); background: rgba(248, 113, 113, .05); }

  .wt-fail { display: flex; align-items: center; gap: 13px; padding: 16px 18px; border-radius: 11px;
    border: 1px solid var(--alert); background: rgba(248, 113, 113, .05); }
  .wt-fail-mark { display: grid; place-items: center; width: 26px; height: 26px; flex: none; border-radius: 50%;
    border: 1px solid var(--alert); color: var(--alert); font-size: 13px; }
  .wt-fail-text { display: flex; flex-direction: column; gap: 3px; flex: 1; font-size: 11.5px; }
  .wt-fail-text strong { color: var(--alert); font-weight: 600; }
  .wt-fail-text span { color: var(--ink-faint); line-height: 1.5; }
  .wt-fail-btn { font-size: 8.5px; letter-spacing: .16em; padding: 7px 14px; border-radius: 8px; cursor: pointer;
    background: transparent; border: 1px solid var(--alert); color: var(--alert); transition: background .18s ease; }
  .wt-fail-btn:hover { background: rgba(248, 113, 113, .12); }
  .wt-fail-btn:focus-visible { outline: 2px solid var(--ink); outline-offset: 2px; }

  .wt-list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 8px; }
  .wt-skel { display: flex; flex-direction: column; gap: 9px; padding: 17px 18px; border: 1px solid var(--line); border-radius: 11px; }
  .sk-line { display: block; height: 9px; border-radius: 5px; background: linear-gradient(90deg, rgba(255,255,255,.05), rgba(255,255,255,.11), rgba(255,255,255,.05));
    background-size: 200% 100%; animation: wt-shimmer 1.4s ease-in-out infinite; }
  .sk-line.w70 { width: 70%; }
  .sk-line.w40 { width: 40%; }
  @keyframes wt-shimmer { 0% { background-position: 200% 0; } 100% { background-position: -200% 0; } }

  .wt-row { border: 1px solid var(--line); border-radius: 11px; overflow: hidden; background: rgba(255, 255, 255, .012);
    transition: border-color .2s ease, background .2s ease; }
  .wt-row:hover { border-color: var(--line-strong); background: rgba(255, 255, 255, .028); }
  .wt-row.open { border-color: var(--aegis); }
  .wt-row-head { display: grid; grid-template-columns: auto 1fr auto auto; align-items: center; gap: 12px;
    width: 100%; text-align: left; padding: 14px 16px; background: transparent; border: none; cursor: pointer; color: var(--ink); }
  .wt-row-head:focus-visible { outline: 2px solid var(--aegis); outline-offset: -2px; }
  .wt-face { font-size: 7.5px; letter-spacing: .16em; padding: 4px 9px; border-radius: 999px;
    border: 1px solid var(--face); color: var(--face); white-space: nowrap; }
  .wt-q { font-size: 12.5px; line-height: 1.45; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .wt-when { font-size: 8.5px; letter-spacing: .1em; color: var(--ink-faint); white-space: nowrap; }
  .wt-caret { font-size: 17px; color: var(--ink-faint); transition: transform .22s ease, color .22s ease; }
  .wt-row.open .wt-caret { transform: rotate(90deg); color: var(--aegis); }

  .wt-detail { padding: 4px 16px 16px; border-top: 1px solid var(--line); animation: wt-unfold .22s ease; }
  @keyframes wt-unfold { from { opacity: 0; transform: translateY(-4px); } to { opacity: 1; transform: none; } }
  .wt-dl { display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px 20px; margin: 14px 0 0; }
  .wt-dl div { display: flex; flex-direction: column; gap: 3px; min-width: 0; }
  .wt-dl dt { font-size: 7px; letter-spacing: .18em; color: var(--ink-faint); }
  .wt-dl dd { margin: 0; font-size: 11.5px; line-height: 1.45; }
  .wt-id { font-size: 9.5px; overflow-wrap: anywhere; color: var(--ink-faint); }
  .wt-note { margin: 14px 0 0; padding: 11px 13px; border-radius: 9px; border: 1px solid var(--line);
    background: rgba(255, 255, 255, .02); font-size: 11.5px; line-height: 1.6; }
  .wt-note.pending { border-style: dashed; color: var(--ink-faint); }
  .wt-note-l { display: block; font-size: 7px; letter-spacing: .18em; color: var(--ink-faint); margin-bottom: 5px; }

  .wt-actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-top: 14px; }
  .wt-act { font-size: 8.5px; letter-spacing: .15em; padding: 7px 14px; border-radius: 8px; cursor: pointer;
    background: transparent; border: 1px solid var(--line-strong); color: var(--ink);
    transition: border-color .18s ease, color .18s ease, background .18s ease, transform .12s ease; }
  .wt-act:hover:not(:disabled) { border-color: var(--aegis); color: var(--aegis); transform: translateY(-1px); }
  .wt-act:focus-visible { outline: 2px solid var(--aegis); outline-offset: 2px; }
  .wt-act:disabled { opacity: .5; cursor: not-allowed; }
  .wt-act.danger { border-color: var(--alert); color: var(--alert); }
  .wt-act.danger:hover:not(:disabled) { border-color: var(--alert); color: var(--alert); background: rgba(248, 113, 113, .12); }
  .wt-confirm { display: inline-flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .wt-confirm-q { font-size: 11px; color: var(--amber); }
  .wt-closed { font-size: 8.5px; letter-spacing: .12em; color: var(--ink-faint); }

  .wt-empty { display: flex; flex-direction: column; align-items: center; gap: 10px; text-align: center;
    padding: 46px 26px; border: 1px dashed var(--line-strong); border-radius: 14px; }
  .wt-empty-mark { font-size: 28px; color: var(--ink-faint); }
  .wt-empty-title { margin: 0; font-size: 16px; letter-spacing: .02em; }
  .wt-empty-body { margin: 0; font-size: 12px; color: var(--ink-faint); max-width: 48ch; line-height: 1.65; }
  .wt-empty-btn { margin-top: 6px; font-size: 8.5px; letter-spacing: .17em; padding: 9px 18px; border-radius: 8px; cursor: pointer;
    background: transparent; border: 1px solid var(--aegis); color: var(--aegis);
    transition: background .18s ease, transform .12s ease; }
  .wt-empty-btn:hover { background: rgba(56, 189, 248, .1); transform: translateY(-1px); }
  .wt-empty-btn:focus-visible { outline: 2px solid var(--ink); outline-offset: 2px; }

  @media (max-width: 860px) {
    .wt { padding: 16px 14px 32px; gap: 14px; }
    .wt-title h1 { font-size: 23px; }
    .wt-stats { grid-template-columns: repeat(2, 1fr); }
    .wt-dl { grid-template-columns: 1fr; }
    .wt-row-head { grid-template-columns: auto 1fr auto; gap: 9px; padding: 12px 13px; }
    .wt-when { display: none; }
    .wt-q { white-space: normal; }
    .wt-search { max-width: none; }
  }
  @media (prefers-reduced-motion: reduce) {
    .wt *, .wt *::before, .wt *::after { animation-duration: .001ms !important; animation-iteration-count: 1 !important; transition-duration: .001ms !important; }
    .wt-refresh:hover:not(:disabled), .wt-act:hover:not(:disabled), .wt-empty-btn:hover, .wt-gate-btn:hover { transform: none; }
  }
</style>
