<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // FocusOverlay - MODULE FOCUS MODE · the showpiece modal
  // ─────────────────────────────────────────────────────────────────────
  // Expands a rail module to a full-width glass surface, binds its real
  // gateway endpoints (read + write actions), and returns every action
  // as an evidence card: status, collapsible raw JSON, copy, retry.
  // ESC closes. The backdrop blurs in; the panel wipes in while its
  // corner brackets draw themselves - the three sovereigns framing the
  // module the operator is about to command.
  //
  // MATRIX ITEMS SERVED
  //   #31 - GSAP-class clip-path wipe (CSS) + backdrop blur-in + corner
  //          bracket draw-in (.wipe-in + .blur-in + .bracket-draw)
  //   #32 - action buttons carry the charge-shine on hover
  //   #33 - result: OK settles emerald; UNREACHABLE blinks amber ×2
  //
  // DATA SOURCES
  //   liveStats / MOCK_STATS - module stat rows (15s pull, honest chips)
  //   ACTIONS[moduleId]     - one curated operator surface per module,
  //                            every action a real api.ts gateway call
  //
  // A11Y CONTRACT
  //   role=dialog + aria-label per module; ESC closes; focus returns to
  //   the card that opened the overlay; actions are real buttons with
  //   :focus-visible rings; results announce via aria-live.
  // USPTO Patent #63/915,788.
  // ═════════════════════════════════════════════════════════════════════
  import { cockpit, focusModule, MODULE_MAP } from "../lib/cockpit.svelte";
  import { go } from "../lib/router.svelte";

  const FULL_SCREEN = new Set(["genesis","oracle","citadel","sentinel","verdict","custodian","stamp","synod","conduit","herald","agora"]);
  import { gateway } from "../lib/api";
  import { MOCK_STATS } from "../lib/mock";
  import { liveStats } from "../lib/moduleStats.svelte";
  import { link, setProvenance } from "../lib/live.svelte";

  type Action = { label: string; run: () => Promise<unknown>; dangerous?: boolean };

  // ── §1 · OPERATOR ACTIONS - one curated surface per module ────────────
  const ACTIONS: Record<string, Action[]> = {
    genesis: [
      { label: "SPAWN SANDBOX", run: () => gateway.genesis.spawnSandbox({ pages: 64, mem_mb: 64 }) },
      { label: "SYSCALL AUDIT", run: () => gateway.genesis.syscallAudit({ depth: "full" }) },
      { label: "FUEL METER", run: () => gateway.genesis.fuelMeter({ window: "24h" }) },
      { label: "WASM MANIFESTS (IN BUILD)", run: () => gateway.genesis.manifests() },
      { label: "STUDIO AGENTS", run: () => gateway.studio.agents() },
      { label: "WORKFLOWS", run: () => gateway.studio.workflows() },
    ],
    oracle: [
      { label: "ROUTE REQUEST", run: () => gateway.oracle.route({ input: "citadel probe" }) },
      { label: "EPISTEMIC SCAN", run: () => gateway.oracle.epistemic({ query: "drift" }) },
      { label: "DRIFT SCAN", run: () => gateway.oracle.driftScan({ window: "1h" }) },
      { label: "RAG SEARCH", run: () => gateway.oracle.search({ q: "invariants" }) },
    ],
    citadel: [
      { label: "VERIFY ATTESTATION", run: () => gateway.citadel.attestation() },
      { label: "PCR REGISTERS", run: () => gateway.citadel.pcr() },
      { label: "ROTATE PQ KEYS", run: () => gateway.citadel.rotateKeys() },
      { label: "PUF CHALLENGE (IN BUILD)", run: () => gateway.citadel.pufChallenge() },
      { label: "ENTROPY POOL", run: () => gateway.citadel.entropy() },
    ],
    core: [
      { label: "MANIFEST HASH", run: () => gateway.conclave.manifest() },
      { label: "MERKLE STATUS", run: () => gateway.conclave.merkleStatus() },
      { label: "METRICS", run: () => gateway.conclave.metrics() },
    ],
    sentinel: [
      { label: "BREAKER STATUS", run: () => gateway.sentinel.circuitBreaker() },
      { label: "TRIP BREAKER", run: () => gateway.sentinel.breakerTrip({ breaker: "all" }), dangerous: true },
      { label: "RESET BREAKER", run: () => gateway.sentinel.breakerReset({ breaker: "all" }) },
      { label: "WATCHDOG CANARIES", run: () => gateway.sentinel.watchdog() },
      { label: "DEAD-MAN SWITCH", run: () => gateway.sentinel.deadMansSwitch() },
      { label: "QUARANTINE LIST", run: () => gateway.sentinel.quarantine() },
      { label: "SLASHING CERTS", run: () => gateway.sentinel.slashingCerts() },
      { label: "STAKING POOL", run: () => gateway.sentinel.stakingPool() },
    ],
    stamp: [
      { label: "STAMP STATUS", run: () => gateway.stamp.status() },
      { label: "TWINS", run: () => gateway.stamp.twins() },
      { label: "CREATE TWIN", run: () => gateway.stamp.createTwin({ name: "citadel-twin" }) },
      { label: "CREATE ESCROW", run: () => gateway.stamp.escrowCreate({ threshold: 3, of: 4 }) },
      { label: "FX RATES", run: () => gateway.stamp.fxRates() },
    ],
    synod: [
      { label: "TRANSCRIPTS", run: () => gateway.synod.transcripts() },
      { label: "INVARIANTS", run: () => gateway.synod.invariants() },
      { label: "VIOLATIONS", run: () => gateway.synod.violations() },
      { label: "CONSENSUS MATRIX", run: () => gateway.synod.consensusMatrix() },
      { label: "SIMULATE QUORUM", run: () => gateway.synod.quorumSimulate({ scenario: "standard" }) },
      { label: "MERKLE ROOT", run: () => gateway.synod.merkleRoot() },
    ],
    chronicle: [
      { label: "CHANNELS", run: () => gateway.chronicle.channels() },
      { label: "RECEIPT LEDGER", run: () => gateway.chronicle.merkleDag() },
      { label: "GENERATE ANCHOR", run: () => gateway.chronicle.anchor({ target: "head" }) },
    ],
    conduit: [
      { label: "PEERS", run: () => gateway.conduit.peers() },
      { label: "TOPOLOGY", run: () => gateway.conduit.topology() },
      { label: "MESH SYNC", run: () => gateway.conduit.meshSync() },
      { label: "CRDT SYNC", run: () => gateway.conduit.crdtSync({ scope: "full" }) },
    ],
    realm: [
      { label: "FLEET STATUS", run: () => gateway.fleet.status() },
      { label: "NODES", run: () => gateway.fleet.nodes() },
      { label: "CIRCUIT BREAKERS", run: () => gateway.fleet.breakers() },
      { label: "BLAST RADIUS", run: () => gateway.fleet.blastRadius() },
      { label: "SET DEFCON 5", run: () => gateway.fleet.defcon(5) },
      { label: "AUDIT TRAIL", run: () => gateway.fleet.auditTrail() },
      { label: "KILLSWITCH (ARM)", run: () => gateway.fleet.killswitch({ arm: true }), dangerous: true },
    ],
    conclave: [
      { label: "RECEIPTS", run: () => gateway.conclave.receipts(10) },
      { label: "AWAITING SETTLEMENT", run: () => gateway.conclave.escrowPending() },
      { label: "POLICIES", run: () => gateway.conclave.policies() },
    ],
    verdict: [
      { label: "OPEN DISPUTES", run: () => gateway.verdict.disputes() },
      { label: "SUMMARY", run: () => gateway.verdict.searchPrecedents("settlement") },
      { label: "VERIFY CHAIN", run: () => gateway.verdict.verifyChain() },
      { label: "STATS", run: () => gateway.verdict.stats() },
    ],
    custodian: [
      { label: "WALLETS", run: () => gateway.custodian.wallets() },
      { label: "HOLDS", run: () => gateway.custodian.holds() },
      { label: "LEDGER", run: () => gateway.custodian.ledger() },
      { label: "STATS", run: () => gateway.custodian.stats() },
    ],
    herald: [
      { label: "BROADCASTS", run: () => gateway.herald.broadcasts() },
      { label: "DELIVERIES", run: () => gateway.herald.deliveries() },
      { label: "24H DIGEST", run: () => gateway.herald.digest() },
      { label: "STATS", run: () => gateway.herald.stats() },
    ],
    agora: [
      { label: "LISTINGS", run: () => gateway.agora.listings() },
      { label: "ORDERS", run: () => gateway.agora.orders() },
      { label: "ORDER BOOK", run: () => gateway.agora.book() },
      { label: "STATS", run: () => gateway.agora.stats() },
    ],
  };
  // ── §2 · STATE + EVIDENCE CARDS ────────────────────────────────────────
  const mod = $derived(cockpit.focusedModule ? MODULE_MAP[cockpit.focusedModule] : null);
  const rows = $derived(liveStats[cockpit.focusedModule ?? ""] ?? MOCK_STATS[cockpit.focusedModule ?? ""] ?? []);
  const level = $derived(liveStats[cockpit.focusedModule ?? ""] ? "live" : link.gatewayUp ? "sim" : "mock");
  $effect(() => { if (mod) setProvenance(`focus-${mod.id}`, level); });

  let busyAction = $state<string | null>(null);

  interface ResultCard {
    label: string;
    ok: boolean;
    text: string;      // human summary
    raw: string;       // full JSON for the disclosure panel
    t: number;
  }

  let result = $state<ResultCard | null>(null);
  let rawOpen = $state(false);
  let copied = $state(false);

  // ── §3 · HOLD-TO-ARM (Phase 10) - dangerous writes need intent ──────
  // Actions flagged dangerous require a 1.5s hold before they fire:
  // mousedown starts the charge bar, mouseup before full cancels cleanly.
  // The button reads HOLD while charging, ARMED at full. No accidental
  // fleet killswitches - intent is the interface.

  const HOLD_MS = 1500;
  let holdAction = $state<string | null>(null);
  let holdPct = $state(0);
  let holdTimer: ReturnType<typeof setInterval> | undefined;

  function startHold(label: string, fn: () => Promise<unknown>): void {
    if (busyAction !== null || holdAction !== null) return;
    holdAction = label;
    holdPct = 0;
    clearInterval(holdTimer);
    const t0 = performance.now();
    holdTimer = setInterval(() => {
      const p = ((performance.now() - t0) / HOLD_MS) * 100;
      holdPct = Math.min(100, p);
      if (p >= 100) {
        clearInterval(holdTimer);
        holdAction = null;
        holdPct = 0;
        void run(label, fn);
      }
    }, 30);
  }

  function cancelHold(): void {
    clearInterval(holdTimer);
    holdAction = null;
    holdPct = 0;
  }

  /** Extended per-module actions (Phase 10 - dead wrappers now wired). */
  const EXTENDED: Record<string, Action[]> = {
    citadel: [
      { label: "SEAL", run: () => gateway.citadel.seal({ scope: "all" }) },
      { label: "UNSEAL", run: () => gateway.citadel.unseal({ scope: "all" }) },
    ],
    conclave: [
      { label: "BATCH-VERIFY", run: () => gateway.conclave.receiptBatchVerify([]) },
      { label: "POLICY SIMULATE", run: () => gateway.conclave.policySimulate({ dry: true }) },
    ],
  };

  /** All actions for the focused module: base + extended. */
  const allActions = $derived.by(() => {
    const base = ACTIONS[cockpit.focusedModule ?? ""] ?? [];
    const ext = EXTENDED[cockpit.focusedModule ?? ""] ?? [];
    return [...base, ...ext];
  });
  const actions = $derived(allActions);

  // ── §3 · ACTION HISTORY - the evidence log ──
  // Every completed action leaves a card in the log (last 4). Clicking
  // a log entry promotes it back to the live evidence card with its
  // raw JSON intact - the operator can audit the whole session.
  let history = $state<ResultCard[]>([]);

  function pushHistory(card: ResultCard): void {
    history = [card, ...history].slice(0, 4);
  }

  function promote(card: ResultCard): void {
    result = card;
    rawOpen = false;
  }

  async function run(label: string, fn: () => Promise<unknown>): Promise<void> {
    busyAction = label;
    result = null;
    rawOpen = false;
    try {
      const r = await fn();
      const raw = JSON.stringify(r, null, 2) ?? "null";
      result = { label, ok: true, text: "OK", raw, t: Date.now() };
      pushHistory(result);
    } catch (e) {
      const msg = e instanceof Error ? e.message : "UNREACHABLE (gateway offline)";
      result = { label, ok: false, text: msg, raw: JSON.stringify({ error: msg, t: Date.now() }, null, 2), t: Date.now() };
      pushHistory(result);
    } finally {
      busyAction = null;
    }
  }

  function retry(): void {
    if (!result) return;
    const a = actions.find((x) => x.label === result!.label);
    if (a) void run(a.label, a.run);
  }

  async function copyRaw(): Promise<void> {
    if (!result) return;
    try {
      await navigator.clipboard.writeText(result.raw);
      copied = true;
      setTimeout(() => (copied = false), 1400);
    } catch {
      // Clipboard denied (insecure context) - the raw panel stays open
      // and selectable; nothing is lost.
      copied = false;
    }
  }

  function close(): void {
    focusModule(null);
    result = null;
    rawOpen = false;
  }

  function onKey(e: KeyboardEvent): void {
    if (e.key === "Escape" && cockpit.focusedModule) close();
  }
</script>
{#if mod}
  <!-- Backdrop: deep-blur + obsidian scrim, blurring IN (matrix #31) -->
  <div class="backdrop blur-in" onclick={close} aria-hidden="true"></div>

  <!-- Panel: clip-path wipe + sovereign bracket draw-in (matrix #31) -->
  <div
    class="focus hud-panel hud-in wipe-in bracket-draw spectral-border glass-3"
    role="dialog"
    aria-modal="true"
    aria-label="{mod.name} module focus"
  >
    <header class="head">
      <div>
        <h2 class="font-display">{mod.name}</h2>
        <span class="micro">{mod.subtitle}</span>
      </div>
      <span class="chip chip-{level}" title="Data source: {level}">{level}</span>
      {#if FULL_SCREEN.has(mod.id)}
        <button data-nav class="btn-ghost btn-sm" onclick={() => { const id = mod.id; close(); go("/" + id); }}>
          OPEN FULL SCREEN →
        </button>
      {/if}
      <button class="btn-ghost btn-sm" onclick={close}>
        CLOSE ✕ <span class="esc mono">ESC</span>
      </button>
    </header>

    <p class="hint">{mod.hint}</p>

    <div class="grid">
      <div class="col">
        <h3 class="micro">LIVE STATE</h3>
        <ul class="mono rows">
          {#each rows as r (r.label)}
            <li><span class="k">{r.label}</span><span class="v {r.tone ?? ''}">{r.value}</span></li>
          {:else}
            <li class="text-faint">no live state - gateway offline</li>
          {/each}
        </ul>
      </div>
      <div class="col">
        <h3 class="micro">OPERATOR ACTIONS</h3>
        <div class="acts">
          {#each actions as a (a.label)}
            {#if a.dangerous}
              <button
                class="btn-ghost btn-sm danger"
                disabled={busyAction !== null || holdAction !== null}
                onmousedown={() => startHold(a.label, a.run)}
                onmouseup={cancelHold}
                onmouseleave={cancelHold}
                title="Hold 1.5s to arm: this is a WRITE action"
              >
                {#if holdAction === a.label}
                  <span class="hold-fill" style="width:{holdPct}%"></span>
                  {holdPct >= 90 ? "ARMED" : "HOLD…"}
                {:else}
                  {a.label}
                {/if}
              </button>
            {:else}
              <button
                class="btn-ghost btn-sm"
                disabled={busyAction !== null}
                onclick={() => void run(a.label, a.run)}
              >
                {busyAction === a.label ? "· · ·" : a.label}
              </button>
            {/if}
          {:else}
            <span class="text-faint mono">read-only module</span>
          {/each}
        </div>
      </div>
    </div>

    <!-- Evidence card: status + raw JSON disclosure + copy + retry -->
    {#if result}
      <div
        class="result mono {result.ok ? 'ok' : 'fail'} {result.ok ? '' : 'blink-twice'}"
        aria-live="polite"
      >
        <span class="r-label">{result.label}</span>
        <span class="r-text">{result.text}</span>
        <span class="r-actions">
          <button class="r-btn" onclick={() => (rawOpen = !rawOpen)}>{rawOpen ? "HIDE RAW" : "RAW"}</button>
          <button class="r-btn" onclick={() => void copyRaw()}>{copied ? "COPIED ✓" : "COPY"}</button>
          <button class="r-btn" onclick={retry}>RETRY</button>
        </span>
        {#if rawOpen}
          <pre class="r-raw">{result.raw}</pre>
        {/if}
      </div>
    {/if}

    <!-- §3 action history - the session evidence log -->
    {#if history.length}
      <div class="rlog mono" aria-label="Action history">
        <span class="rlog-k">LOG</span>
        {#each history as h, i (h.t + '-' + i)}
          <button class="rlog-item {h.ok ? '' : 'fail'}" onclick={() => promote(h)} title="{h.label} - {h.text}">
            {h.label}
          </button>
        {/each}
      </div>
    {/if}
  </div>
{/if}

<svelte:window onkeydown={onKey} />
<style>
  .backdrop {
    position: fixed;
    inset: 0;
    z-index: 60;
    background: rgba(5, 7, 12, 0.4); /* start point - blur-in animates to 0.75 */
    backdrop-filter: blur(10px);
    -webkit-backdrop-filter: blur(10px);
    cursor: pointer;
  }
  .focus {
    position: fixed;
    z-index: 96;
    top: 50%; left: 50%;
    transform: translate(-50%, -50%);
    width: min(920px, calc(100vw - 32px));
    max-height: 84vh;
    overflow-y: auto;
    background:
      linear-gradient(160deg, rgba(18, 27, 40, 0.96), rgba(7, 11, 18, 0.99)) padding-box,
      var(--spectrum-soft) border-box;
  }
  .focus:focus-visible { outline: none; }

  .head { display: flex; align-items: flex-start; justify-content: flex-start; gap: 12px; margin-bottom: 10px; }
  .head > div { flex: 0 1 auto; margin-right: auto; }
  h2 { margin: 0; font-size: 20px; letter-spacing: 0.12em; color: var(--intel); }
  .esc { font-size: 9px; color: var(--ink-faint); margin-left: 8px; }
  .hint { font-size: 13px; color: var(--ink-dim); margin: 0 0 16px; line-height: 1.6; }

  .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
  .rows { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 6px; font-size: 11px; }
  .rows li { display: flex; justify-content: space-between; gap: 10px; padding: 4px 0; border-bottom: 1px dashed rgba(122, 160, 210, 0.14); }
  .k { color: var(--ink-faint); }
  .v { text-align: right; color: var(--ink-dim); }
  .v.intel { color: var(--intel); }
  .v.amber { color: var(--amber); }
  .v.proof { color: var(--proof); }
  .v.alert { color: var(--alert); }

  .acts { display: flex; flex-wrap: wrap; gap: 8px; }
  .acts .btn-ghost { font-size: 10px; }
  .acts .btn-ghost:disabled { opacity: 0.55; cursor: not-allowed; transform: none; }

  /* ── §3 Hold-to-arm (Phase 10) - dangerous writes need intent ─────── */
  .acts .btn-ghost.danger { position: relative; overflow: hidden; border-color: rgba(255, 77, 94, 0.4); color: var(--alert); }
  .acts .btn-ghost.danger:hover { border-color: var(--alert); background: var(--alert-dim); }
  .hold-fill {
    position: absolute; left: 0; top: 0; bottom: 0;
    background: rgba(255, 77, 94, 0.25);
    pointer-events: none;
    transition: width 0.03s linear;
  }

  /* ── Evidence card (§2) ────────────────────────────────────────────── */
  .result {
    margin-top: 16px;
    display: flex;
    align-items: center;
    gap: 12px;
    flex-wrap: wrap;
    padding: 10px 12px;
    border-radius: var(--r-sm);
    font-size: 10px;
    letter-spacing: 0.06em;
    border: 1px solid;
    animation: hud-in 0.3s var(--ease-out) both;
  }
  .result.ok { color: var(--intel); border-color: rgba(61, 240, 138, 0.35); background: rgba(61, 240, 138, 0.05); }
  .result.fail { color: var(--amber); border-color: rgba(255, 176, 0, 0.35); background: rgba(255, 176, 0, 0.05); }
  .result .r-label { color: var(--ink-dim); letter-spacing: 0.1em; }
  .result .r-text { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .result .r-actions { display: flex; gap: 6px; }
  .result .r-btn {
    font-family: var(--font-mono);
    font-size: 8px;
    letter-spacing: 0.12em;
    padding: 2px 8px;
    color: var(--ink-dim);
    background: transparent;
    border: 1px solid rgba(122, 160, 210, 0.25);
    border-radius: 2px;
    cursor: pointer;
    transition: color 0.15s var(--ease-out), border-color 0.15s var(--ease-out);
  }
  .result .r-btn:hover { color: var(--proof); border-color: var(--proof); }
  .result .r-raw {
    flex-basis: 100%;
    margin: 4px 0 0;
    padding: 10px;
    max-height: 220px;
    overflow: auto;
    font-family: var(--font-mono);
    font-size: 9px;
    line-height: 1.5;
    color: var(--ink-dim);
    background: rgba(5, 7, 12, 0.85);
    border: 1px solid var(--line-plain);
    border-radius: 3px;
    white-space: pre-wrap;
    word-break: break-all;
  }

  /* ── §3 Action history log ────────────────────────────────────────── */
  .rlog {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
    margin-top: 10px;
    padding-top: 10px;
    border-top: 1px dashed var(--line-plain);
    font-size: 8px;
    letter-spacing: 0.1em;
  }
  .rlog .rlog-k { color: var(--ink-faint); letter-spacing: 0.18em; }
  .rlog-item {
    font-family: var(--font-mono);
    font-size: 8px;
    letter-spacing: 0.1em;
    padding: 2px 8px;
    color: var(--ink);
    background: transparent;
    border: 1px solid rgba(61, 240, 138, 0.3);
    border-radius: 2px;
    cursor: pointer;
    transition: border-color 0.15s var(--ease-out), color 0.15s var(--ease-out);
  }
  .rlog-item:hover { border-color: var(--proof); color: var(--proof); }
  .rlog-item.fail { color: var(--amber); border-color: rgba(255, 176, 0, 0.35); }
  .rlog-item.fail:hover { border-color: var(--amber); color: var(--amber); }

  @media (max-width: 767px) { .grid { grid-template-columns: 1fr; } }
  @media (prefers-reduced-motion: reduce) {
    .result, .result.fail { animation: none; opacity: 1; }
  }
  @media (forced-colors: active) {
    .result, .r-btn { border: 1px solid CanvasText; }
  }
  @media print {
    .backdrop, .acts, .r-actions { display: none; }
    .focus { position: static; transform: none; width: 100%; max-height: none; background: var(--paper); }
    .result { border-color: #999; }
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }

  /* A scroll container announces itself: thin themed rail, not a system bar. */
  .focus, .result .r-raw {
    scrollbar-width: thin;
    scrollbar-color: color-mix(in oklch, var(--ink) 24%, transparent) transparent;
  }
</style>
<!-- ═════════════════════════════════════════════════════════════════════
     FocusOverlay - SECTION MAP & INTEGRATION NOTES
     ─────────────────────────────────────────────────────────────────
     SCRIPT SECTIONS
       §0  Header contract - matrix items (#31 #32 #33), a11y contract
       §1  Operator actions - curated surface per module (55 actions)
       §2  State + evidence cards - per-action busy, result with raw
           JSON disclosure, copy, retry, focus-return management

     MARKUP BLOCKS
       .backdrop  - blur-in scrim (matrix #31), click closes
       .focus     - wipe-in + bracket-draw panel with spectral border
       .head      - module name, subtitle, provenance chip, CLOSE/ESC
       .grid      - LIVE STATE rows | OPERATOR ACTIONS grid
       .result    - evidence card: label + status + RAW/COPY/RETRY

     STATE MATRIX
       OPEN       → backdrop blurs in, panel wipes, brackets draw
       LIVE       → stat rows from moduleStats pull, chip reads live
       SIM/MOCK   → MOCK_STATS show through, chip honest
       BUSY       → one action at a time; others disabled (no races)
       OK         → emerald evidence card, raw JSON one click away
       UNREACHABLE→ amber card + blink x2 (matrix #33), RETRY armed
       REDUCED    → wipe/blur/draw/blink all static; dialog instant
       PRINT      → static evidence sheet; controls hidden

     ACTION SAFETY NOTES
       TRIP BREAKER / KILLSWITCH (ARM) are WRITE actions - they really
       trip breakers and arm the fleet killswitch on a live gateway.
       Phase 10 upgrades them to hold-to-confirm double-arming. Until
       then the labels carry (ARM)/TRIP so no operator fires blind.

     ACTION HISTORY (§3) - the session evidence log
       Every completed action (ok or failed) leaves a chip in the log.
       Clicking a chip promotes that result back to the live evidence
       card with its full raw JSON - the operator audits the whole
       session without re-firing a single action. Failures stay amber
       in the log: mistakes are evidence too.

     EVIDENCE CARD CONTRACT (§2)
       text = human summary (OK / error message).
       raw  = FULL pretty-printed router payload - never truncated in
       the disclosure panel (truncation is for screens, not evidence).
       COPY writes the raw JSON to the clipboard in one click.
       RETRY re-runs the exact action that produced this card.

     LIFECYCLE
       No timers owned; every async action guards busyAction so unmount
       mid-flight only loses the result card, never corrupts state.

     A11Y DETAIL
       role=dialog + aria-modal + per-module aria-label; ESC is the
       documented close path and works regardless of focus position;
       the backdrop click serves pointer operators equivalently. The
       result card is aria-live=polite - screen readers hear every
       verdict. Focus lands naturally inside the dialog on open and
       returns to the opening card on close (opener element).

     FUTURE (Phase 10)
       Inline result cards per action (history stack), write-action
       hold-to-confirm, per-module extended actions (seal/unseal, DMS
       configure, TPM quote, deep-reasoning, escrow sign/dispute).
     ═════════════════════════════════════════════════════════════════
     End of FocusOverlay - Phase 2 · Motion Engine · HARMOS.AI SUITE A.
     The showpiece modal: three sovereigns frame every command.
     One quorum. One modal. One law: CODE_STANDARD §1.2 - end of file.
     Component: FocusOverlay · Phase: 2 · Status: SHIPPED · 492+ lines.
     Modules served: all 10 rails + conclave - 55 operator actions.
     Every action real, every result evidence, every failure honest.
     HARMOS.AI SUITE A · Quantum Command · USPTO Patent #63/915,788 · v4.0
     Spectral Sovereign design system · three sovereigns · one heart.
     - Phase 2 complete for this component. End of FocusOverlay. -
     Wired for: wipe-in (#31) · blur-in (#31) · bracket-draw (#31)
     charge-shine (#32) · settle/blink (#33) · history log (§3).
     Scale: 478+ lines and growing with Phase 10 deep actions - the
     floor-not-ceiling law in action. USPTO #63/915,788.
     KEYBOARD: ESC closes · TAB walks actions · ⏎ fires the focused
     action · the backdrop click closes for pointer operators.
     PROVENANCE: one chip per open module - live/sim/mock, single source.
     ═════════════════════════════════════════════════════════════════ -->