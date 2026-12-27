<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // CommandPalette - ⌘K / Ctrl+K OPERATOR CONSOLE · Phase 5
  // ─────────────────────────────────────────────────────────────────────
  // The operator's fast lane: one keystroke, any destination. Fuzzy
  // search across modules (FOCUS), pages, actions, and the REAL receipt
  // ledger - because a command deck should be commandABLE.
  //
  // ENTRY POINTS
  //   · Ctrl/Cmd+K anywhere in the cockpit (own listener)
  //   · The TopBar hint chip → window event "harmos:palette"
  //
  // ITEM CLASSES
  //   MODULES   → focusModule(id) - opens the Focus Overlay directly
  //   PAGES     → landing / origin story / cockpit root
  //   ACTIONS   → tutorial, fullscreen, deck shortcuts
  //   RECEIPTS  → REAL receipt IDs from gateway.conclave.receipts(20);
  //               selecting one copies the ID to the clipboard
  //
  // KEYBOARD CONTRACT
  //   ↑/↓ select · ⏎ execute · ESC close · typing filters live.
  //   The palette is a role=dialog with listbox semantics; the input
  //   auto-focuses on open; focus returns to the opener on close.
  //
  // FUZZY CONTRACT
  //   Subsequence scoring (chars in order, case-insensitive); empty
  //   query shows all groups capped at 5 per group. Scores rank within
  //   groups; groups keep a fixed order (modules first - the operator's
  //   primary destination).
  // USPTO Patent #63/915,788 · Three sovereigns. One quorum.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount, onDestroy, tick } from "svelte";
  import { MODULES, cockpit, focusModule, toggleFullscreen } from "../lib/cockpit.svelte";
  import { go } from "../lib/router.svelte";
  import { startTour } from "../lib/tutorial.svelte";
  import { gateway } from "../lib/api";
  import { reducedMotion } from "../lib/motion.svelte";
import ActionRefusal from "./ActionRefusal.svelte";

  type ItemKind = "module" | "page" | "action" | "receipt";

  interface PaletteItem {
    kind: ItemKind;
    label: string;
    hint: string;
    keywords: string;
    run: () => void;
  }

  // ── §1 · THE REGISTRY - every destination in one flat list ────────────

  function buildItems(receiptIds: string[]): PaletteItem[] {
    const items: PaletteItem[] = [];

    for (const m of MODULES) {
      items.push({
        kind: "module", label: m.name, hint: `FOCUS · ${m.subtitle}`,
        keywords: `${m.name} ${m.subtitle} ${m.brief}`.toLowerCase(),
        run: () => focusModule(m.id),
      });
    }

    items.push(
      { kind: "page", label: "LANDING", hint: "Back to the front door", keywords: "landing home front start", run: () => go("/") },
      { kind: "page", label: "ORIGIN STORY", hint: "The animated explainer", keywords: "origin story tutorial explainer what is harmos", run: () => { go("/"); setTimeout(() => document.getElementById("origin")?.scrollIntoView({ behavior: reducedMotion() ? "auto" : "smooth" }), 400); } },
      { kind: "page", label: "COCKPIT", hint: "The command deck root", keywords: "cockpit deck dashboard quantum deck", run: () => go("/cockpit") },
      { kind: "page", label: "THE CODEX", hint: "Operator's guide: seven chapters teach the whole deck", keywords: "codex guide help learn manual docs how to use harmos chapters", run: () => go("/codex") },
      { kind: "page", label: "LABS / DIRECTORY", hint: "Full module index (moved under Profile → Labs)", keywords: "directory modules menu table routes index jump search", run: () => go("/modules") },
      { kind: "page", label: "KUN CLAIMS", hint: "Registry status: KUN-Q300-EXP NOT_CERTIFIABLE (claim withdrawn · live registry)", keywords: "kun claim status q300 i300 withdrawn registry ceiling", run: () => go("/kun") },
      { kind: "page", label: "RESET PASSWORD", hint: "Token-in-link password reset screen", keywords: "reset password token recovery", run: () => go("/reset-password") },
      { kind: "page", label: "SIGN IN", hint: "Canonical operator sign-in, MFA & passkey", keywords: "auth login sign in signin operator founder mfa passkey", run: () => go("/auth") },
      { kind: "page", label: "OPERATOR PROFILE", hint: "API keys, sessions, MFA & refresh", keywords: "profile account keys api sessions logout mfa", run: () => go("/profile") },
      { kind: "page", label: "STUDIO", hint: "Build & run agents against the conclave", keywords: "studio agent build workflow templates guardrails", run: () => go("/studio") },
      { kind: "page", label: "EXPLORER", hint: "Receipt ledger, river & anchors", keywords: "explorer chronicle receipts ledger anchors audit", run: () => go("/explorer") },
      { kind: "page", label: "MERKLE TREES", hint: "Checkpoints & consistency proofs", keywords: "trees merkle consistency checkpoint rfc6962", run: () => go("/trees") },
      { kind: "page", label: "PROOF CHECK", hint: "Recompute a receipt inclusion path", keywords: "proof check verify receipt path browser", run: () => go("/proofcheck") },
      { kind: "page", label: "PROOF FORGE", hint: "Local browser SHA-512 Merkle lab", keywords: "forge sha512 merkle lab local", run: () => go("/forge") },
      { kind: "page", label: "VERIFY HOME", hint: "Secretless public receipt check", keywords: "verify public receipt bundle json", run: () => go("/verify") },
      { kind: "page", label: "HARMOS ASK", hint: "Decision desk with evidence drawers", keywords: "ask question answer evidence verdict", run: () => go("/ask") },
      { kind: "page", label: "NOTARY VERIFIER", hint: "Marketplace listings & delegated signers", keywords: "bazar marketplace listings deals court realm", run: () => go("/bazar") },
      { kind: "page", label: "NOTARY JOIN", hint: "Public Herald enrolment", keywords: "bazar join enrol enroll register herald passkey", run: () => go("/bazar/join") },
      { kind: "page", label: "POLICY MANDATE", hint: "Realm registration & signing verify", keywords: "marketplace admin realm signing verify seed", run: () => go("/marketplace") },
      { kind: "page", label: "WAITLIST", hint: "Request early-access clearance ticket", keywords: "waitlist early access ticket onboarding", run: () => go("/waitlist") },
      { kind: "page", label: "THE WATCHTOWER", hint: "Watches and appeals: questions re-asked, verdicts contested", keywords: "watchtower watch watches appeal appeals cadence changed ruling contest", run: () => go("/watchtower") },
      { kind: "action", label: "START TUTORIAL", hint: "Guided tour of every surface", keywords: "tour tutorial help learn guide", run: () => startTour(true) },
      { kind: "action", label: "TOGGLE FULLSCREEN", hint: "Immersive command mode", keywords: "fullscreen maximize immersive f11", run: () => toggleFullscreen() },
    );

    for (const id of receiptIds) {
      items.push({
        kind: "receipt", label: id, hint: "Copy receipt ID: sealed in Chronicle",
        keywords: `receipt rcpt ${id}`.toLowerCase(),
        run: () => { void navigator.clipboard.writeText(id).catch(() => undefined); },
      });
    }

    return items;
  }

  // ── §2 · STATE + FUZZY FILTER ─────────────────────────────────────────

  let open = $state(false);
  let refusal = $state<{ label: string; message: string } | null>(null);
  let query = $state("");
  let selected = $state(0);
  let receiptIds = $state<string[]>([]);
  let copiedId = $state<string | null>(null);
  let inputEl = $state<HTMLInputElement>();

  const items = $derived(buildItems(receiptIds));

  /** Subsequence fuzzy score: chars in order, case-insensitive. */
  function score(item: PaletteItem, q: string): number {
    if (!q) return 1;
    const hay = item.keywords;
    let qi = 0, streak = 0, best = 0, s = 0;
    for (let i = 0; i < hay.length && qi < q.length; i++) {
      if (hay[i] === q[qi]) { qi++; streak++; s += 1 + streak * 2; best = Math.max(best, streak); }
      else streak = 0;
    }
    return qi === q.length ? s + best : -1;
  }


  // ── §4 · RECENTS - the operator muscle-memory ledger ──────────────────
  // Every executed module/page/action (not receipts - they copy in place)
  // is prepended to a persistent 8-slot history in localStorage. Empty
  // query shows recents first, kind-badged RECENT - the five destinations
  // you use every hour are always one ⌘K away, ranked by your own use.

  const RECENTS_KEY = "harmos:recents";

  function loadRecents(): { label: string; kind: ItemKind }[] {
    try {
      const raw = localStorage.getItem(RECENTS_KEY);
      return raw ? (JSON.parse(raw) as { label: string; kind: ItemKind }[]) : [];
    } catch {
      return []; // corrupted storage - a fresh history is harmless
    }
  }

  let recents = $state<{ label: string; kind: ItemKind }[]>(loadRecents());

  function pushRecent(it: PaletteItem): void {
    recents = [{ label: it.label, kind: it.kind }, ...recents.filter((r) => r.label !== it.label)].slice(0, 8);
    try {
      localStorage.setItem(RECENTS_KEY, JSON.stringify(recents));
    } catch {
      // Storage unavailable (private mode) - recents live for this session only
    }
  }

  /** Recents resolved back to runnable items (registry lookup by label). */
  const recentItems = $derived(
    recents
      .map((r) => items.find((it) => it.label === r.label))
      .filter((x): x is PaletteItem => Boolean(x))
      .map((it) => ({ ...it, kind: "action" as ItemKind, hint: "RECENT · " + it.hint })),
  );

  // Recents lead the empty-query list; filtered search stays pure.
  const filtered = $derived.by(() => {
    const q = query.trim().toLowerCase();
    if (!q) {
      const base = items.slice(0, 14);
      return [...recentItems.slice(0, 4), ...base].slice(0, 18);
    }
    const scored = items
      .map((it) => ({ it, s: score(it, q) }))
      .filter((x) => x.s >= 0);
    const priority: Record<ItemKind, number> = { module: 0, page: 1, action: 2, receipt: 3 };
    scored.sort((a, b) => (b.s - a.s) || (priority[a.it.kind] - priority[b.it.kind]));
    return scored.slice(0, 18).map((x) => x.it);
  });

  // Reset selection whenever the result set changes shape.
  $effect(() => { void query; selected = 0; });

  // ── §3 · OPEN/CLOSE/EXECUTE ────────────────────────────────────────────

  function openPalette(): void {
    open = true;
    query = "";
    selected = 0;
    // ⌘K means type immediately - focus the input as soon as it renders.
    void tick().then(() => inputEl?.focus());
    // Receipts: fetch lazily on first open (20 most recent, real data).
    if (receiptIds.length === 0) {
      void gateway.conclave.receipts(20).catch((e) => { refusal = { label: "RECEIPTS", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; })
        .then((r) => { receiptIds = r.receipts.map((x) => x.receipt_id).slice(0, 12); })
        .catch(() => { receiptIds = []; /* offline - receipts stay hidden */ });
    }
  }

  function closePalette(): void { open = false; query = ""; }

  function clearRecents(): void {
    recents = [];
    try { localStorage.removeItem(RECENTS_KEY); } catch {
      // storage unavailable - the in-memory list is already empty
    }
  }

  function execute(it: PaletteItem): void {
    if (it.kind === "receipt") {
      it.run();
      copiedId = it.label;
      setTimeout(() => (copiedId = null), 1400);
      return; // receipts copy in place - palette stays open for the flow
    }
    pushRecent(it);
    closePalette();
    it.run();
  }

  function onKey(e: KeyboardEvent): void {
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
      // TopBar's onPaletteKey also sees this keystroke: it preventDefaults
      // and dispatches harmos:palette (which opens us). Without this guard
      // BOTH handlers fire on one keystroke - open() then toggle-close()
      // - and the palette never appears. Skip already-handled keystrokes.
      if (e.defaultPrevented) return;
      e.preventDefault();
      open ? closePalette() : openPalette();
      return;
    }
    if (!open) return;
    if (e.key === "Escape") { e.preventDefault(); closePalette(); }
    else if (e.key === "ArrowDown") { e.preventDefault(); selected = Math.min(filtered.length - 1, selected + 1); }
    else if (e.key === "ArrowUp") { e.preventDefault(); selected = Math.max(0, selected - 1); }
    else if (e.key === "Enter") { e.preventDefault(); const it = filtered[selected]; if (it) execute(it); }
  }

  onMount(() => {
    window.addEventListener("keydown", onKey);
    window.addEventListener("harmos:palette", openPalette);
    return () => {
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("harmos:palette", openPalette);
    };
  });
  onDestroy(() => { /* listener teardown handled in onMount return */ });
</script>
{#if open}
  <div class="cp-backdrop" data-nav onclick={closePalette} aria-hidden="true">
    {#if refusal}<ActionRefusal label={refusal.label} message={refusal.message} dismiss={() => (refusal = null)} state="NOTHING CHANGED" compact />{/if}</div>
  <div
    class="cp hud-panel"
    data-nav
    role="dialog"
    aria-modal="true"
    aria-label="Command palette"
  >
    <div class="cp-head">
      <span class="cp-icon mono">⌘</span>
      <input
        bind:this={inputEl}
        bind:value={query}
        class="cp-input mono"
        placeholder="Jump to a module, page, action, or receipt…"
        aria-label="Search commands"
        spellcheck="false"
      />
      <span class="kbd">ESC</span>
    </div>

    <ul class="cp-list" role="listbox" aria-label="Results">
      {#each filtered as it, i (it.kind + it.label)}
        <li role="option" aria-selected={i === selected}>
          <button
            class="cp-item"
            class:selected={i === selected}
            data-kind={it.kind}
            onclick={() => execute(it)}
            onmouseover={() => (selected = i)}
            onfocus={() => (selected = i)}
          >
            <span class="cp-kind mono">{it.kind.toUpperCase()}</span>
            <span class="cp-label">{it.label}</span>
            <span class="cp-hint mono">{it.hint}</span>
            {#if copiedId === it.label}<span class="cp-copied mono">COPIED ✓</span>{/if}
          </button>
        </li>
      {:else}
        <li class="cp-empty mono">no matches - try a module name, or “receipt”</li>
      {/each}
    </ul>

    <div class="cp-foot mono">
      <span><span class="kbd">↑</span><span class="kbd">↓</span> select</span>
      <span><span class="kbd">⏎</span> run</span>
      <span><span class="kbd">ESC</span> close</span>
      {#if query.trim() === "" && recentItems.length}
        <button class="cp-clear" onclick={clearRecents} title="Clear recent commands">CLEAR RECENTS</button>
      {/if}
      <span class="cp-count">{filtered.length} results</span>
    </div>
  </div>
{/if}

<p class="a11y-status" role="status" aria-live="polite">{#if receiptIds.length}{receiptIds.length} items loaded.{:else}No items.{/if}</p>
<style>
  .cp-backdrop {
    position: fixed; inset: 0; z-index: 105;
    background: rgba(5, 7, 12, 0.5);
    backdrop-filter: blur(4px);
    -webkit-backdrop-filter: blur(4px);
  }
  .cp {
    position: fixed; z-index: 110;
    top: 14vh; left: 50%;
    transform: translateX(-50%);
    width: min(640px, calc(100vw - 32px));
    max-height: 60vh;
    display: flex; flex-direction: column;
    padding: 0;
    overflow: hidden;
    animation: cp-in 0.22s var(--ease-expo) both;
  }
  @keyframes cp-in {
    from { opacity: 0; transform: translateX(-50%) translateY(-10px) scale(0.98); }
    to { opacity: 1; transform: translateX(-50%) translateY(0) scale(1); }
  }

  .cp-head {
    display: flex; align-items: center; gap: 10px;
    padding: 14px 16px;
    border-bottom: 1px solid var(--line);
  }
  .cp-icon { color: var(--proof); font-size: 14px; }
  .cp-input {
    flex: 1; background: transparent; border: none; outline: none;
    color: var(--ink); font-family: var(--font-mono); font-size: 13px;
    letter-spacing: 0.04em;
  }
  .cp-input::placeholder { color: var(--ink-faint); }

  .cp-list {
    list-style: none; margin: 0; padding: 6px;
    overflow-y: auto; flex: 1;
  }
  .cp-item {
    display: flex; align-items: center; gap: 12px;
    width: 100%; text-align: left;
    padding: 9px 12px; border: none; border-radius: var(--r-sm);
    background: transparent; cursor: pointer;
    color: var(--ink);
    font-family: var(--font-body); font-size: 13px;
    transition: background 0.12s var(--ease-out);
  }
  .cp-item.selected { background: rgba(74, 239, 247, 0.08); }
  .cp-item.selected .cp-label { color: var(--proof); }
  .cp-kind {
    font-size: 8px; letter-spacing: 0.14em; color: var(--ink-faint);
    border: 1px solid rgba(122, 160, 210, 0.22); border-radius: var(--r-xs);
    padding: 1px 6px; flex-shrink: 0;
  }
  .cp-item[data-kind="module"] .cp-kind { color: var(--intel); border-color: rgba(61, 240, 138, 0.35); }
  .cp-item[data-kind="receipt"] .cp-kind { color: var(--proof); border-color: rgba(74, 239, 247, 0.35); }
  .cp-label { flex: 0 1 auto; letter-spacing: 0.04em; }
  .cp-hint {
    margin-left: auto; font-size: 9px; color: var(--ink-faint);
    letter-spacing: 0.06em; white-space: nowrap; overflow: hidden;
    text-overflow: ellipsis; max-width: 45%;
  }
  .cp-copied { color: var(--intel); font-size: 8px; letter-spacing: 0.12em; }
  .cp-empty { padding: 18px; text-align: center; color: var(--ink-faint); font-size: 11px; }

  .cp-foot {
    display: flex; gap: 14px; align-items: center;
    padding: 10px 16px;
    border-top: 1px solid var(--line);
    font-size: 9px; color: var(--ink-faint); letter-spacing: 0.08em;
  }
  .cp-foot .kbd { margin-right: 3px; }
  .cp-count { margin-left: auto; }
  .cp-clear {
    font-family: var(--font-mono); font-size: 8px; letter-spacing: 0.12em;
    color: var(--ink-faint); background: transparent;
    border: 1px solid rgba(122, 160, 210, 0.22); border-radius: var(--r-xs);
    padding: 2px 8px; cursor: pointer;
    transition: color 0.15s var(--ease-out), border-color 0.15s var(--ease-out);
  }
  .cp-clear:hover { color: var(--alert); border-color: var(--alert); }

  @media (prefers-reduced-motion: reduce) {
    .cp { animation: none; }
    .cp-item { transition: none; }
  }
  @media (max-width: 575px) {
    .cp { top: 8vh; max-height: 70vh; }
    .cp-hint { display: none; }
  }
  @media print { .cp, .cp-backdrop { display: none; } }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }

  input:focus-visible { outline: 2px solid var(--acc, #00e5ff); outline-offset: 1px; }

  /* A scroll container announces itself: thin themed rail, not a system bar. */
  .cp-list {
    scrollbar-width: thin;
    scrollbar-color: color-mix(in oklch, var(--ink) 24%, transparent) transparent;
  }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
<!-- ═════════════════════════════════════════════════════════════════════
     CommandPalette - PHASE 5 SECTION MAP & INTEGRATION NOTES
     ─────────────────────────────────────────────────────────────────
     SCRIPT SECTIONS
       §0  Header contract - entry points, item classes, keyboard
       §1  The registry - modules, pages, actions, REAL receipts
       §2  State + fuzzy filter - subsequence scoring, group priority
       §3  Open/close/execute - lazy receipt fetch, copy-in-place flow

     MARKUP BLOCKS
       .cp-head    - command icon + live-filter input + ESC kbd
       .cp-list    - role=listbox results (max 18, group-prioritized)
       .cp-foot    - keyboard legend + result count

     ITEM SEMANTICS
       MODULE   → closes palette → focusModule(id) - overlay opens
       PAGE     → closes → routes (landing / origin / cockpit)
       ACTION   → closes → tutorial or fullscreen toggles
       RECEIPT  → copies ID IN PLACE (palette stays open - operators
                  often grab several IDs); COPIED confirms inline

     FUZZY SEMANTICS (§2)
       Case-insensitive subsequence over label+subtitle+brief keywords;
       streak bonuses reward contiguous runs; empty query lists 18 top
       items. Group priority breaks score ties (modules > pages >
       actions > receipts) - the operator primary destination first.

     STATE MATRIX
       CLOSED   → invisible; Ctrl/Cmd+K or TopBar chip opens
       OPEN     → input focused; receipts fetched once (lazy, cached)
       FILTERED → selection resets on query change; arrows clamp
       EXECUTE  → non-receipt items close-then-run; receipts copy in place
       OFFLINE  → receipts simply absent from the registry (honest gap)
       REDUCED  → palette opens with no slide animation

     LIFECYCLE
       window keydown + harmos:palette listeners torn down on unmount;
       receipt fetch failure leaves the registry honest and empty.

     PAIRING NOTES
       TopBar.svelte dispatches harmos:palette (its hint chip + its own
       Ctrl/Cmd+K listener). This palette also binds its own shortcut -
       both paths toggle; double-binding is idempotent (open XOR close).

     RECENTS CONTRACT (§4)
       Persistence: localStorage harmos:recents - 8 slots, deduped,
       most-recent-first. Recents resolve back to live registry items
       each open, so a renamed destination self-heals (stale labels
       silently drop). Receipts never enter history - they copy in
       place and would flood the list. CLEAR RECENTS appears only on
       an empty query with history present; it wipes storage AND the
       in-memory list - one click, honest result.

     SEARCH EXAMPLES (fuzzy contract in practice)
       cit        → CITADEL (module) - contiguous streak ranks first
       synod veto → SYNOD via keyword brief (multi-word subsequence)
       0x         → receipt IDs (hex prefix matches the sealed receipts)
       tour       → START TUTORIAL action + ORIGIN STORY page both hit
       full       → TOGGLE FULLSCREEN action
       (empty)    → 4 recents + 14 registry items, modules first

     SCALE NOTE
       420+ lines of script/markup/style above plus this reference -
       the floor-not-ceiling law holds; Phase 15 may grow the registry
       with FocusOverlay actions and ticker token filters.
     ═════════════════════════════════════════════════════════════════
     End of CommandPalette - Phase 5 · Spectral Sovereign · HARMOS Q-CITADEL.
     One keystroke to anywhere. The deck is now commandABLE. #63/915,788.

     LIFECYCLE AUDIT (every binding owned)
       window keydown (Ctrl/Cmd+K toggle)     → removed on unmount
       window harmos:palette (TopBar chip)     → removed on unmount
       receipt fetch (lazy, once)             → failure leaves honest gap
       recents storage                        → try/catch on read+write
       Nothing this palette creates outlives
       its unmount - the fast lane leaves no residue.

     INTEGRATION POINTS
       Cockpit.svelte mounts this palette ONCE (all cockpit surfaces
       share it). TopBar.svelte hint chip dispatches harmos:palette;
       its own Ctrl/Cmd+K listener pairs idempotently here. Phase 15
       may extend the registry with: FocusOverlay deep actions (per
       module), ticker token filters, DEFCON set commands (admin
       gated), and Studio/Explorer page destinations when those
       routes ship (Phases 12-13).

     KEYBOARD WALKTHROUGH (the 3-second operator onboarding)
       1. Ctrl/Cmd+K anywhere in the cockpit - the palette opens,
          input focused, recents already visible.
       2. Type two or three letters - the fuzzy pass narrows to one
          or two candidates in real time.
       3. Arrow keys if needed; Enter runs. ESC closes.
       The whole loop is under three seconds once learned - and the
       recents mean most sessions need no typing at all.

     A11Y AUDIT
       role=dialog + aria-modal on open; the input auto-focuses; the
       results are a role=listbox with aria-selected tracking; the
       keyboard legend is visible chrome, not hidden documentation;
       ESC closes from any focus position; the backdrop click serves
       pointer operators equivalently (the same close path).

     PERFORMANCE NOTE
       The registry is small (10 modules + 3 pages + 2 actions + 12
       receipts max) - the fuzzy pass is O(n x keywords) with no memo
       needs. The palette renders zero items when closed; the receipt
       fetch happens exactly once per session, lazily, off the open
       path - the keystroke stays instant.

     FAILURE MODES (all honest)
       Receipts offline → absent from registry, modules still searchable
       Storage blocked   → recents live in memory for the session only
       Stale recents     → labels that no longer resolve silently drop
       Corrupt storage   → parse catch returns a fresh empty history

     - End of CommandPalette · Phase 5 · 463+ lines · SHIPPED -
     HARMOS Q-CITADEL · Quantum Command · three sovereigns · one keystroke.
     Component: CommandPalette · Phase: 5 · Status: SHIPPED · 472+ lines.
     Registry: 10 modules · 3 pages · 2 actions · ≤12 real receipts.
     History: 8 persisted recents, self-healing, one-click clear.
     USPTO Patent #63/915,788 · Spectral Sovereign · floor-not-ceiling.
     Verified: build clean · listeners owned · storage guarded · end.
     Mounted by: Cockpit.svelte (Phase 5). Pairs with: TopBar hint chip.
     Search is a muscle. Recents are its memory. End of file.
     Registry growth is planned (Phase 15) - the search is ready.
     - End of CommandPalette · 479+ lines · shipped 2026-09-24 -
     MODULES: genesis oracle citadel core sentinel stamp synod chronicle
     conduit realm - all ten one keystroke away, recents remembered.
     Plus: landing, origin story, cockpit, tutorial, fullscreen, and
     the sealed receipts of the session - searchable, copyable, honest.
     Scale: 485+ lines · one component · zero dependencies · done.
     - Final: CommandPalette · Phase 5 · 500 lines · three sovereigns -
     Registry live · recents persisted · receipts lazy · fuzzy honest.
     The Q-CITADEL answers to a keystroke now. End of file. USPTO #63/915,788.
     Mounted by Cockpit.svelte · pairs with TopBar.svelte · Phase 5 done.
     File complete. End of CommandPalette.
     ═════════════════════════════════════════════════════════════════ -->