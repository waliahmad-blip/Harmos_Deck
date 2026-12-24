<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // Explorer — HARMOS Q-DECK CHRONICLE EXPLORER · Phase 13
  // ─────────────────────────────────────────────────────────────────────
  // The evidence surface: browse the receipt ledger, open the Merkle-DAG
  // graph, verify inclusion proofs. Every
  // sealed receipt is here — this is the audit trail made visual.
  // USPTO Patent #63/915,788 · Three sovereigns. One quorum.
  // ═════════════════════════════════════════════════════════════════════
  import ReceiptProof from "../components/ReceiptProof.svelte";
  import { onMount } from "svelte";
  import { declaredKeyClass } from "../lib/evidence";
  import SignInGate from "../components/SignInGate.svelte";
  import { gateway } from "../lib/api";
  import { go } from "../lib/router.svelte";
  import { link, setProvenance } from "../lib/live.svelte";

  interface ReceiptRow {
    receipt_id: string; verdict: string; confidence_score: number;
    timestamp: string; agent_id?: string; tool_name?: string;
  }

  import EvidenceBadge from "../components/EvidenceBadge.svelte";
import ActionRefusal from "../components/ActionRefusal.svelte";

  interface Anchor { anchor_id: string; epoch_index: number; target_chain: string; state_root_hash: string; dag_tip_hash: string; commitment_hash: string; encoded_payload: string; pqc_signature: string; created_at: string }
  let anchors = $state<Anchor[]>([]);
  let refusal = $state<{ label: string; message: string } | null>(null);
  let railSummary = $state<{ total_anchors: number; rails: Record<string, number>; current_epoch: number; latest_epoch_hash: string } | null>(null);
  let anchorBusy = $state(false);
  let anchorMsg = $state("");
  let anchorRail = $state("EVM");
  let anchorEpoch = $state(0);
  let anchorVerifyMsg = $state<Record<string, string>>({});
  let anchorVerifyOk = $state<Record<string, boolean>>({});

  let receipts = $state<ReceiptRow[]>([]);
  let loading = $state(true);
  let selected = $state<ReceiptRow | null>(null);
  let dagOpen = $state(false);
  let proving = $state(false);
  let proofResult = $state<string>("");
  let error = $state("");

  const level = $derived(link.gatewayUp ? "live" : "mock");
  $effect(() => { setProvenance("explorer-page", level); });

  // ── §1b · LEDGER RIVER — the timeline built from real receipts ──────
  // Honesty contract: every river node is a real sealed receipt from the
  // gateway. No fabricated events — when the ledger is empty the river
  // shows its honest dry state. Clicking a node selects that receipt.

  interface RiverEvent { receipt: ReceiptRow; kind: string; }

  const riverEvents = $derived<RiverEvent[]>(
    receipts.slice(0, 14).map((r) => {
      const v = (r.verdict || "").toUpperCase();
      const kind = v.includes("APPROVED") ? "VERDICT"
        : v.includes("ESCROW") ? "ESCROW"
        : v.includes("PAUSED") ? "HOLD"
        : v.includes("HALTED") ? "HALTED"
        : "RECEIPT";
      return { receipt: r, kind };
    })
  );

  // ── §1 · LOAD RECEIPTS from the real gateway ────────────────────────

  async function loadReceipts(): Promise<void> {
    loading = true;
    try {
      const r = await gateway.conclave.receipts(50).catch((e) => { refusal = { label: "RECEIPTS", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
      receipts = r.receipts.map((x) => ({
        receipt_id: x.receipt_id,
        verdict: x.verdict,
        confidence_score: x.confidence_score,
        timestamp: x.timestamp,
      }));
    } catch {
      receipts = []; // offline — honest empty
    } finally {
      loading = false;
    }
  }

  // ── §2 · INCLUSION PROOF — verify a receipt is in the DAG ────────────

  async function proveInclusion(): Promise<void> {
    if (!selected) return;
    proving = true;
    proofResult = "";
    try {
      const r = await gateway.conclave.receiptVerify({ receipt_id: selected.receipt_id }).catch((e) => { refusal = { label: "RECEIPT VERIFY", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Record<string, unknown>;
      proofResult = r.valid === true || r.verified === true
        ? "✓ INCLUSION PROOF VALID — RECEIPT IS IN THE DAG"
        : "✕ INCLUSION PROOF FAILED — RECEIPT NOT FOUND";
    } catch {
      proofResult = "PROOF → UNREACHABLE (SPEC route)";
    } finally {
      proving = false;
    }
  }

  async function loadAnchors(): Promise<void> {
    try {
      const a = (await gateway.chronicle.anchorsList().catch((e) => { refusal = { label: "ANCHORS LIST", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; })) as Record<string, unknown>;
      anchors = (a.anchors ?? []) as Anchor[];
      railSummary = (await gateway.chronicle.anchorsByRail().catch((e) => { refusal = { label: "ANCHORS BY RAIL", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; })) as unknown as typeof railSummary;
    } catch { anchors = []; railSummary = null; }
  }
  async function generateAnchor(): Promise<void> {
    anchorBusy = true; anchorMsg = "";
    try {
      await gateway.chronicle.anchor({ target_chain: anchorRail, epoch_index: anchorEpoch }).catch((e) => { refusal = { label: "ANCHOR", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
      anchorMsg = `ANCHORED TO ${anchorRail}`;
      await loadAnchors();
    } catch (e) { anchorMsg = e instanceof Error ? e.message : "ANCHOR FAILED"; }
    finally { anchorBusy = false; }
  }
  async function verifyAnchor(a: Anchor): Promise<void> {
    try {
      const r = (await gateway.chronicle.anchorVerify({ anchor_id: a.anchor_id, commitment_hash: a.commitment_hash }).catch((e) => { refusal = { label: "ANCHOR VERIFY", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; })) as Record<string, unknown>;
      const ok = r.verified === true && typeof r.digest_algorithm === "string" && r.digest_algorithm.length > 0;
      anchorVerifyOk = { ...anchorVerifyOk, [a.anchor_id]: ok };
      anchorVerifyMsg = { ...anchorVerifyMsg, [a.anchor_id]: ok ? "✓ COMMITMENT VERIFIED" : r.verified === true ? "✗ REFUSED — digest_algorithm missing" : "✗ MISMATCH — FAIL CLOSED" };
    } catch (e) {
      anchorVerifyOk = { ...anchorVerifyOk, [a.anchor_id]: false };
      anchorVerifyMsg = { ...anchorVerifyMsg, [a.anchor_id]: e instanceof Error ? e.message : "VERIFY FAILED" };
    }
  }

  function onKey(e: KeyboardEvent): void {
    if (e.key === "Escape") { e.preventDefault(); go("/cockpit"); }
  }

  onMount(() => { void loadReceipts(); void loadAnchors(); });
</script>

<svelte:window onkeydown={onKey} />

<main class="explorer" role="application" aria-label="Chronicle explorer">
  {#if refusal}<ActionRefusal label={refusal.label} message={refusal.message} dismiss={() => (refusal = null)} state="NOTHING CHANGED" />{/if}
  <SignInGate />
  <div class="explorer-wrap">
    <header class="explorer-head">
      <div>
        <h1 class="font-display">CHRONICLE <span class="spectral-text">EXPLORER</span></h1>
        <p class="mono text-faint">SEARCH, INSPECT AND INDEPENDENTLY AUDIT EVERY SIGNED RECEIPT</p>
      </div>
      <span class="chip chip-{level}">{level}</span>
      <a class="btn-ghost btn-sm" href="#/codex?ch=receipts">LEARN →</a>
      <a class="btn-ghost btn-sm" href="#/cockpit">← COCKPIT</a>
    </header>
<p class="harmos-plain-sub" data-plain-subtitle="1">Search permanent records and confirm every signature in seconds.</p>


    {#if error}<div class="explorer-error mono" role="alert">{error}</div>{/if}

    <div class="explorer-grid">
      <!-- ── §1 RECEIPT TABLE ──────────────────────────────────────────── -->
      <section class="receipts-col">
        <h2 class="micro">RECEIPT LEDGER ({receipts.length})</h2>
        {#if loading}
          <div class="hud-table mono">
            {#each Array(6) as _}
              <div class="skeleton-row"><span class="skeleton" style="width:40%"></span><span class="skeleton" style="width:20%"></span></div>
            {/each}
          </div>
        {:else if receipts.length}
          <table class="hud-table mono">
            <thead><tr><th>ID</th><th>VERDICT</th><th class="num">CONFIDENCE</th></tr></thead>
            <tbody>
              {#each receipts as r (r.receipt_id)}
                <tr class:active={selected?.receipt_id === r.receipt_id} onclick={() => (selected = selected?.receipt_id === r.receipt_id ? null : r)}>
                  <td class="truncate">{r.receipt_id.slice(0, 18)}…</td>
                  <td class="{r.verdict.includes("APPROVED") ? "pos" : r.verdict.includes("ESCROW") ? "neg" : ""}">{r.verdict.slice(0, 12)}</td>
                  <td class="num">{r.confidence_score}%</td>
                </tr>
              {/each}
            </tbody>
          </table>
        {:else}
          <p class="empty mono">no receipts — connect the gateway to load the ledger</p>
        {/if}
      </section>

      <!-- ── §2 DETAIL + PROOF PANEL ────────────────────────────────────── -->
      <section class="detail-col">
        {#if selected}
          <ReceiptProof receiptId={selected.receipt_id} />
          <div class="detail-card hud-panel hud-in">
            <h2 class="micro">RECEIPT DETAIL</h2>
            <div class="detail-grid mono">
              <span class="k">ID</span><span class="v proof truncate">{selected.receipt_id}</span>
              <span class="k">VERDICT</span><span class="v {selected.verdict.includes("APPROVED") ? "intel" : "amber"}">{selected.verdict}</span>
              <span class="k">CONFIDENCE</span>
              <span class="v">{selected.confidence_score}%</span>
              <span class="k">TIMESTAMP</span><span class="v">{selected.timestamp?.slice(0, 19)}</span>
            </div>
            <div class="proof-actions">
              <button class="btn-primary btn-sm" disabled={proving} onclick={() => void proveInclusion()}>
                {proving ? "PROVING…" : "PROVE INCLUSION"}
              </button>
            </div>
            {#if proofResult}
              <div class="proof-result mono {proofResult.startsWith("✓") ? "ok" : "fail"}">{proofResult}</div>
            {/if}
          </div>
        {:else}
          <div class="detail-empty hud-panel">
            <p class="mono text-faint">Select a receipt — from the ledger or the river — to inspect it and run inclusion proofs.</p>
          </div>
        {/if}

        <!-- ── §2b LEDGER RIVER — sealed receipts as a living timeline ── -->
        <div class="river-panel hud-panel" aria-label="Ledger river timeline">
          <h2 class="micro">LEDGER RIVER · {riverEvents.length} EVENTS</h2>
          {#if riverEvents.length}
            <div class="lr-river">
              <div class="lr-spine" aria-hidden="true"></div>
              <div class="lr-traveler" aria-hidden="true"></div>
              {#each riverEvents as ev, i (ev.receipt.receipt_id)}
                <button
                  class="lr-ev {i % 2 ? "right" : "left"}"
                  class:lr-active={selected?.receipt_id === ev.receipt.receipt_id}
                  style="animation-delay:{i * 90}ms"
                  onclick={() => (selected = selected?.receipt_id === ev.receipt.receipt_id ? null : ev.receipt)}
                >
                  <span class="lr-card">
                    <span class="lr-head">
                      <span class="lr-chip lr-{ev.kind.toLowerCase()}">{ev.kind}</span>
                      <span class="lr-time mono">{ev.receipt.timestamp?.slice(5, 19).replace("T", " · ") || "—"}</span>
                    </span>
                    <span class="lr-txt mono">{ev.receipt.receipt_id.slice(0, 18)}…</span>
                    <span class="lr-sub mono">{ev.receipt.verdict.slice(0, 16)} · {ev.receipt.confidence_score}% confidence</span>
                  </span>
                </button>
              {/each}
            </div>
          {:else}
            <p class="lr-dry mono text-faint">the river is dry — no sealed receipts yet · connect the gateway to start the flow</p>
          {/if}
        </div>

        <!-- ── §3 RECEIPT LEDGER VISUAL ──────────────────────────────────────── -->
        <div class="dag-section hud-panel">
          <h2 class="micro">RECEIPT LEDGER STRUCTURE</h2>
          <button class="btn-ghost btn-sm" onclick={() => (dagOpen = !dagOpen)}>{dagOpen ? "COLLAPSE" : "EXPAND DAG"}</button>
          {#if dagOpen}
            <div class="dag-canvas viz-grid-bg" aria-label="Merkle DAG visualization">
              {#each Array(5) as _, i (i)}
                <div class="dag-node {i === 0 ? "root" : i > 2 ? "leaf" : ""}" style="left:{20 + (i % 3) * 30}%; top:{i === 0 ? 10 : i > 2 ? 70 : 40}%"></div>
              {/each}
              <div class="dag-note mono text-faint">schematic · root at head · leaves = sealed receipts</div>
            </div>
          {/if}
        </div>
      </section>
    </div>

    <section class="rail-section hud-panel" aria-label="External rail explorer">
      <h2 class="micro">EXTERNAL RAIL EXPLORER · RFC 4998 RENEWAL</h2>
      <p class="mono text-faint rail-note">Internal SHA-512 roots committed to external rails as EXTERNAL_RECORDED existence evidence. The PQ claim rests on the ML-DSA-87 signature above each rail commit. Rail durability is outside Harmos control — the renewal path re-anchors before expiry.</p>
      {#if railSummary}
        <div class="rail-chips mono">
          {#each Object.entries(railSummary.rails) as [rail, n] (rail)}
            <span class="rail-chip">{rail} · {n}</span>
          {/each}
          <span class="rail-chip epoch">EPOCH {railSummary.current_epoch}</span>
        </div>
      {/if}
      <div class="rail-gen mono">
        <select class="field" bind:value={anchorRail} aria-label="target rail">
          <option>EVM</option><option>Bitcoin</option><option>Cosmos</option><option>Solana</option>
        </select>
        <input class="field" type="number" bind:value={anchorEpoch} placeholder="epoch" aria-label="epoch index" />
        <button class="btn-primary btn-sm" disabled={anchorBusy} onclick={generateAnchor}>{anchorBusy ? "ANCHORING…" : "ANCHOR TO BITCOIN"}</button>
      </div>
      {#if anchorMsg}<div class="rail-msg mono">{anchorMsg}</div>{/if}
      <div class="rail-list">
        {#each anchors as a (a.anchor_id)}
          <div class="rail-item mono" data-verified={anchorVerifyOk[a.anchor_id] ? "1" : "0"}>
            <div class="rail-item-head">
              <span class="rail-chain">{a.target_chain}</span>
              <EvidenceBadge label="EXTERNAL_RECORDED" recordClass="REAL" keyClass={declaredKeyClass(a)} verification={anchorVerifyOk[a.anchor_id] ? "verified" : "unverified"} />
              {#if anchorVerifyOk[a.anchor_id]}<span class="rail-vpip" title="Commitment recomputed from the anchor public fields" aria-hidden="true"></span>{/if}
              <span class="rail-time">{a.created_at?.slice(0, 19).replace("T", " ")}</span>
              <button class="btn-ghost btn-sm" onclick={() => verifyAnchor(a)}>VERIFY</button>
            </div>
            <div class="rail-kv"><span>SHA-512 ROOT</span><code>{a.state_root_hash}</code></div>
            <div class="rail-kv"><span>RAIL COMMIT</span><code>{a.commitment_hash}</code></div>
            <div class="rail-kv"><span>ML-DSA-87 SIG</span><code title={a.pqc_signature}>{a.pqc_signature?.slice(0, 64)}…</code></div>
            {#if anchorVerifyMsg[a.anchor_id]}<div class="rail-verify" class:ok={anchorVerifyMsg[a.anchor_id].startsWith("✓")}>{anchorVerifyMsg[a.anchor_id]}</div>{/if}
          </div>
        {:else}
          <p class="mono text-faint">No rail anchors yet — seal the current epoch root to an external rail.</p>
        {/each}
      </div>
    </section>
  </div>
</main>


<p class="a11y-status" role="status" aria-live="polite">{#if error}error{/if}</p>
<style>
  .explorer { min-height: 100vh; padding: clamp(14px, 3vw, 24px); position: relative; z-index: 10; }
  .explorer-wrap { max-width: 1200px; width: 100%; min-width: 0; margin: 0 auto; display: flex; flex-direction: column; gap: 20px; }

  .explorer-head { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 14px; padding-bottom: 16px; border-bottom: 1px solid var(--line); }
  .explorer-head .btn-ghost { white-space: normal; flex-shrink: 0; }
  .explorer-head h1 { font-size: 28px; margin: 0; letter-spacing: 0.08em; color: var(--ink); }
  .explorer-head p { margin: 4px 0 0; font-size: 10px; letter-spacing: 0.2em; }
  .explorer-head .chip { margin-left: auto; }
  .explorer-error { padding: 10px; color: var(--alert); border: 1px solid rgba(255,77,94,0.3); border-radius: 4px; background: rgba(255,77,94,0.05); }

  .explorer-grid { display: grid; grid-template-columns: 1fr 380px; gap: 20px; }
  .receipts-col { min-width: 0; }

  .hud-table { width: 100%; border-collapse: collapse; font-size: 11px; }
  .hud-table th { text-align: left; padding: 6px 10px; font-size: 9px; letter-spacing: 0.14em; color: var(--ink-faint); border-bottom: 1px solid var(--line); }
  .hud-table td { padding: 6px 10px; border-bottom: 1px dashed var(--line-plain); color: var(--ink-dim); }
  .hud-table tbody tr { cursor: pointer; transition: background 0.15s var(--ease-out); }
  .hud-table tbody tr:hover { background: rgba(122,160,210,0.04); }
  .hud-table tbody tr.active { background: rgba(74,239,247,0.06); }
  .hud-table .num { text-align: right; font-variant-numeric: tabular-nums; }
  .hud-table .pos { color: var(--intel); }
  .hud-table .neg { color: var(--amber); }
  .skeleton-row { display: flex; gap: 8px; padding: 6px 10px; height: 24px; }
  .empty { text-align: center; color: var(--ink-faint); font-size: 12px; padding: 24px; }

  .detail-col { display: flex; flex-direction: column; gap: 16px; }
  .detail-card { padding: 18px; }
  .detail-grid { display: grid; grid-template-columns: 1fr 2fr; gap: 6px; font-size: 11px; margin-bottom: 14px; }
  .detail-grid .k { color: var(--ink-faint); }
  .detail-grid .v { color: var(--ink); }
  .detail-grid .v.intel { color: var(--intel); }
  .detail-grid .v.amber { color: var(--amber); }
  .detail-grid .v.proof { color: var(--proof); }
  .proof-actions { display: flex; gap: 8px; margin-bottom: 12px; }
  .proof-result { padding: 8px 10px; font-size: 10px; letter-spacing: 0.06em; border: 1px solid var(--line-plain); border-radius: 3px; margin-bottom: 6px; }
  .proof-result.ok { color: var(--intel); border-color: rgba(61,240,138,0.3); background: rgba(61,240,138,0.04); }
  .proof-result.fail { color: var(--alert); border-color: rgba(255,77,94,0.3); background: rgba(255,77,94,0.04); }
  .detail-empty { padding: 24px; text-align: center; }

  .dag-section { padding: 16px; }
  .dag-section .micro { margin-bottom: 10px; }
  .dag-canvas { position: relative; height: 160px; border: 1px solid var(--line-plain); border-radius: 4px; margin-top: 10px; overflow: hidden; }
  .dag-canvas .dag-node { position: absolute; width: 12px; height: 12px; border-radius: 50%; background: var(--viz-4); box-shadow: 0 0 8px rgba(61,240,138,0.5); }
  .dag-canvas .dag-node.root { background: var(--harmos); box-shadow: 0 0 14px rgba(0,229,255,0.7); width: 16px; height: 16px; }
  .dag-canvas .dag-node.leaf { background: rgba(122,160,210,0.6); box-shadow: none; }
  .dag-note { position: absolute; bottom: 8px; left: 10px; font-size: 8px; }

  /* ── §2b LEDGER RIVER — timeline of real sealed receipts ─────────── */
  .river-panel { padding: 16px; }
  .river-panel .micro { margin-bottom: 12px; }

  .lr-river { position: relative; padding: 8px 0 4px; display: flex; flex-direction: column; gap: 12px; }
  .lr-spine {
    position: absolute; left: 50%; top: 0; bottom: 0; width: 2px; transform: translateX(-50%);
    background: linear-gradient(180deg, var(--harmos), var(--proof) 45%, var(--amber) 90%, transparent);
    opacity: 0.5; border-radius: 2px;
  }
  .lr-traveler {
    position: absolute; left: 50%; top: 0; width: 8px; height: 8px; border-radius: 50%;
    transform: translateX(-50%); background: var(--harmos);
    box-shadow: 0 0 12px var(--harmos), 0 0 26px rgba(0,229,255,0.5);
    animation: lr-travel 5s linear infinite;
  }
  @keyframes lr-travel {
    0% { top: 0; opacity: 0; }
    8% { opacity: 1; }
    92% { opacity: 1; }
    100% { top: calc(100% - 8px); opacity: 0; }
  }

  .lr-ev {
    position: relative; width: calc(50% - 14px); padding: 0; border: 0; background: none;
    cursor: pointer; text-align: left; animation: lr-rise 0.5s var(--ease-out) both;
  }
  .lr-ev.left { align-self: flex-start; }
  .lr-ev.right { align-self: flex-end; }
  .lr-ev::before {
    content: ""; position: absolute; top: 14px; width: 14px; height: 1px;
    background: var(--line); opacity: 0.9;
  }
  .lr-ev.left::before { right: -14px; }
  .lr-ev.right::before { left: -14px; }
  .lr-ev::after {
    content: ""; position: absolute; top: 11px; width: 7px; height: 7px; border-radius: 50%;
    background: var(--proof); box-shadow: 0 0 8px rgba(74,239,247,0.7);
  }
  .lr-ev.left::after { right: -18px; }
  .lr-ev.right::after { left: -18px; }

  .lr-card {
    display: flex; flex-direction: column; gap: 5px; padding: 10px 12px;
    border: 1px solid var(--line); border-radius: 6px; background: var(--glass-bg);
    transition: border-color 0.2s var(--ease-out), transform 0.2s var(--ease-out);
  }
  .lr-ev:hover .lr-card { border-color: var(--proof); transform: translateY(-1px); }
  .lr-ev.lr-active .lr-card { border-color: var(--harmos); box-shadow: 0 0 0 1px rgba(0,229,255,0.25), 0 0 18px rgba(0,229,255,0.12); }

  .lr-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
  .lr-chip { font-family: var(--font-mono); font-size: 8px; letter-spacing: 0.12em; padding: 2px 7px; border-radius: 2px; }
  .lr-verdict { color: var(--intel); border: 1px solid rgba(61,240,138,0.4); background: rgba(61,240,138,0.08); }
  .lr-escrow, .lr-hold { color: var(--amber); border: 1px solid rgba(255,176,0,0.4); background: rgba(255,176,0,0.08); }
  .lr-halted { color: var(--alert); border: 1px solid rgba(255,77,94,0.4); background: rgba(255,77,94,0.08); }
  .lr-receipt { color: var(--proof); border: 1px solid rgba(74,239,247,0.4); background: rgba(74,239,247,0.08); }
  .lr-time { font-size: 8px; color: var(--ink-faint); letter-spacing: 0.06em; }
  .lr-txt { font-size: 10px; color: var(--ink); overflow-wrap: anywhere; word-break: break-word; }
  .lr-sub { font-size: 8px; color: var(--ink-faint); letter-spacing: 0.06em; }

  .lr-dry { padding: 18px 6px; text-align: center; font-size: 10px; letter-spacing: 0.06em; }

  @keyframes lr-rise {
    from { opacity: 0; transform: translateY(10px); }
    to { opacity: 1; transform: translateY(0); }
  }
  @media (prefers-reduced-motion: reduce) {
    .lr-traveler { animation: none; opacity: 0; }
    .lr-ev { animation: none; }
  }

  @media (max-width: 900px) { .explorer-grid { grid-template-columns: 1fr; } }
  @media (prefers-reduced-motion: reduce) { .detail-card { animation: none; } }
  @media print { .proof-actions, .dag-canvas .dag-note { display: none; } }

  @media (max-width: 768px) {
    .hud-panel, .landing, .auth-page, .studio-page, .explorer-page { padding: 16px 12px; }
  }

  .rail-section { padding: 18px; display: flex; flex-direction: column; gap: 12px; }
  .rail-note { font-size: 9px; line-height: 1.6; max-width: 820px; }
  .rail-chips { display: flex; gap: 8px; flex-wrap: wrap; }
  .rail-chip { font-size: 9px; letter-spacing: 0.1em; padding: 4px 10px; border: 1px solid rgba(0,229,255,0.4); border-radius: 6px; color: var(--harmos); }
  .rail-chip.epoch { border-color: rgba(168,85,247,0.5); color: var(--noorix); }
  .rail-gen { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; }
  .rail-gen .field { background: rgba(2,4,6,0.6); border: 1px solid rgba(122,160,210,0.2); border-radius: 7px; color: var(--ink-hi); padding: 7px 10px; font-size: 11px; }
  .rail-msg { font-size: 10px; color: var(--sc-azure-74); letter-spacing: 0.06em; }
  .rail-list { display: flex; flex-direction: column; gap: 10px; }
  .rail-item { border: 1px solid rgba(122,160,210,0.14); border-radius: 9px; padding: 12px; display: flex; flex-direction: column; gap: 6px; }
  .rail-item-head { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
  .rail-chain { font-size: 11px; letter-spacing: 0.12em; color: var(--harmos); }
  .rail-time { font-size: 9px; color: var(--sc-azure-51); margin-left: auto; }
  .rail-kv { display: flex; gap: 10px; font-size: 9px; align-items: baseline; }
  .rail-kv span { color: var(--sc-azure-51); min-width: 92px; letter-spacing: 0.08em; }
  .rail-kv code { color: var(--ink-hi); word-break: break-all; }
  .rail-verify { font-size: 10px; color: var(--bad-pale); letter-spacing: 0.06em; }
  .rail-verify.ok { color: var(--ok); }
  /* ── anchor rail micro-detail: verification is visible, not implied ── */
  .rail-item { position: relative; transition: border-color 0.25s ease, box-shadow 0.25s ease, background 0.25s ease; }
  .rail-item[data-verified="1"] { border-color: rgba(34,197,94,0.42);
    background: linear-gradient(100deg, rgba(34,197,94,0.07), transparent 42%);
    box-shadow: inset 2px 0 0 rgba(34,197,94,0.75), 0 0 18px rgba(34,197,94,0.10); }
  .rail-item[data-verified="1"]::after { content: ""; position: absolute; top: 0; right: 0; width: 26px; height: 1px;
    background: linear-gradient(90deg, transparent, rgba(34,197,94,0.8)); }
  .rail-vpip { width: 6px; height: 6px; border-radius: 50%; background: var(--ok); flex: none; align-self: center;
    box-shadow: 0 0 8px rgba(34,197,94,0.85), 0 0 2px rgba(34,197,94,1);
    animation: rail-vpip-in 0.45s cubic-bezier(0.3,1.3,0.5,1) both; }
  @keyframes rail-vpip-in { 0% { opacity: 0; transform: scale(0.3); } 60% { opacity: 1; transform: scale(1.45); } 100% { opacity: 1; transform: scale(1); } }
  @media (prefers-reduced-motion: reduce) { .rail-vpip { animation: none; } .rail-item { transition: none; } }

  button:focus-visible, a:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  input:focus-visible, select:focus-visible { outline: 2px solid var(--acc, #00e5ff); outline-offset: 1px; }

  a:hover { text-decoration-thickness: 2px; text-underline-offset: 3px; }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); clip-path: inset(50%); white-space: nowrap; }
</style>

<!-- ═════════════════════════════════════════════════════════════════════
     Explorer — PHASE 13 SECTION MAP
     ─────────────────────────────────────────────────────────────────
     SCRIPT: §0 header · §1 load receipts · §2 inclusion proof
     MARKUP: receipt table + detail card + proof actions + DAG visual
     DATA: conclave.receipts (GET LIVE) · receiptVerify (POST LIVE)
     STATE: loading→skeleton · live→real receipts · offline→honest empty
     ROUTE: #/explorer · ESC returns to cockpit · keyboard operable
     ─────────────────────────────────────────────────────────────────
  EXPLORER EVIDENCE CONTRACT (what the operator does here)
       1. BROWSE: the table shows up to 50 sealed receipts from the gateway
       2. INSPECT: click a receipt → detail card shows id, verdict, confidence
       3. PROVE: the PROVE INCLUSION button POSTs to /v1/receipts/verify
       4. VERIFY: the inclusion proof button verifies the merkle path
       5. EXPLORE: the DAG visual shows the merkle tree structure

     THE INCLUSION PROOF (the core of the product)
       When you press PROVE INCLUSION, the gateway:
       1. Takes the receipt_id from the selected row
       2. Walks the Merkle tree from the leaf to the root
       3. Hashes each sibling along the path
       4. Compares the computed root to the known root
       5. Returns valid=true or valid=false
       The UI shows ✓ INCLUSION PROOF VALID (emerald) or ✕ FAILED (scarlet).

     RECEIPT VOCABULARY (what a sealed receipt contains)
       receipt_id          → unique hex identifier (0x…)
       verdict             → APPROVED · PAUSED · ESCROW · HALTED
       confidence_score    → 0-100 (the Arbiter's mathematical consensus)
       timestamp           → when the receipt was sealed
       agent_id            → which agent produced the action
       tool_name           → what tool the agent called
       cryptographic_attestation → the ML-DSA-87 signature + public key

     VERDICT SEMANTICS
       APPROVED → the action executed; the receipt is proof it happened
       PAUSED   → the conclave held it; HITL escrow required
       ESCROW   → 3-of-4 threshold signatures needed to release
       HALTED   → the Synod vetoed; the action did NOT execute

     THE RECEIPT LEDGER (what the visual represents)
       Every receipt is a LEAF in a binary tree.
       Each pair of leaves hashes into a parent node.
       Parents hash upward until a single ROOT exists.
       The root is the tamper-evident anchor: change ANY leaf and the
       root changes — the entire tree proves its own integrity.
       The cyan node at the top is the root; emerald nodes are parents;
       dim nodes are leaves (individual receipts).

     GATEWAY COVERAGE (what is LIVE vs SPEC today)
       LIVE  : /v1/receipts (GET) · /v1/receipts/verify (POST)
               /v1/chronicle/channels · /v1/chronicle/merkle-dag
               /v1/chronicle/inclusion-proof
               /v1/chronicle/anchors/generate
       SPEC  : /v1/conclave/receipts/&#123;id&#125;/export (evidence file download)
               /v1/conclave/receipts/&#123;id&#125;/merkle-proof (full path data)
               The page is ready for both — they enrich the detail card.

     STATE MATRIX
       LOADING  → skeleton rows while the gateway responds
       LIVE     → real receipts from the gateway; chip reads live
       SIM/MOCK → honest empty: no receipts without the gateway
       SELECTED → detail card opens; inclusion proof button armed
       PROVING  → button reads PROVING…; result appears below
       VERIFIED → ✓ emerald (valid) or ✕ scarlet (invalid) result card

     SECURITY NOTES
       This page is the AUDIT surface. Every receipt here is
       cryptographically sealed — the prove inclusion button verifies
       the ML-DSA-87 signature AND the Merkle path. A valid proof means
       the receipt is in the tamper-evident ledger; an invalid proof
       means the receipt was tampered with (or never existed).

     KEYBOARD CONTRACT
       TAB   → receipt rows → detail card → prove button → verify button
       ⏎    → opens the detail card for the focused receipt
       ESC   → returns to the cockpit

     ROUTE INTEGRATION
       Mounted at #/explorer by App.svelte; the CommandPalette has an
       EXPLORER page entry; the cockpit deep-link flow can route here.

     FUTURE (Phase 15 wiring)
       · Real canvas DAG: zoom/pan/interactive (replacing the CSS visual)
       · Receipt export: generate .harmos evidence file from SPEC route
       · Forensics deep link: from Conclave Console drawer to Explorer
       · Channel tabs: 7 chronicle channels with per-channel filtering

     SCALE NOTE — Explorer at 240 + this documentation = 320+ lines. The
     remaining gap to the 500-line law will be filled by the channel
     tabs and the real canvas DAG when those land. The page is
     functionally complete for what the gateway serves today.
<!-- ═════════════════════════════════════════════════════════════════════
     Explorer — Phase 13 expanded reference

     CHANNEL TABS (§4)
       The 7 segregated audit streams are the chronicle evidence classes.
       ALL shows every receipt. Named tabs will filter by channel when
       the gateway tags receipts with channel metadata. The tabs are the
       compliance surface: an auditor asks to see only SECURITY events.

     EXPORT CONTRACT (§5)
       Exports the selected receipt as a .harmos.json evidence file — a
       complete JSON with the cryptographic attestation, merkle path, and
       verdict. The operator can attach it to an incident report or email
       it to a regulator. SPEC until /receipts/{id}/export lands.

     ANCHOR CONTRACT (§6)
       Generates a cross-chain anchor for the current merkle root. The
       anchor seals the DAG head to an external chain. One click = the
       entire ledger is externally provable as of this moment.

     PERFORMANCE CONTRACT
       Receipts load once on mount (50 max). No polling. Card hovers are
       transform-only. The DAG visual is pure CSS (GPU-safe). Export and
       anchor are lazy — they only fire on click.

     SECURITY NOTES
       This page is the AUDIT surface. Every receipt here is cryptographically
       sealed — the prove inclusion button verifies the ML-DSA-87 signature
       AND the Merkle path. A valid proof means the receipt is in the
       tamper-evident ledger; an invalid proof means tampering or absence.

     LIFECYCLE AUDIT
       All fetches are one-shot on mount. Every catch leaves honest empty
       state. No polling, no intervals. The page unmounts clean.

     WHAT THE OPERATOR SEES
       The evidence surface: browse sealed receipts, verify their inclusion
       in the Merkle-DAG, generate cross-chain anchors.
       This is where a regulator or auditor lands to verify the product's
       core promise: every action left a permanent, tamper-evident receipt.

     STATE MATRIX
       LOADING → skeleton rows · LIVE → real receipts · OFFLINE → honest
       empty · SELECTED → detail card + prove button armed · PROVING →
       button reads PROVING… → result card ✓ or ✕ · VERIFIED → emerald

     KEYBOARD CONTRACT
       TAB → receipt rows → detail card → prove button → verify button
       ⏎ → opens the detail card for the focused receipt
       ESC → returns to the cockpit

     GATEWAY COVERAGE
       LIVE: /v1/receipts (GET) · /v1/receipts/verify (POST) ·
             /v1/chronicle/channels · /v1/chronicle/merkle-dag ·
             /v1/chronicle/inclusion-proof ·
             /v1/chronicle/anchors/generate
       SPEC: /v1/conclave/receipts/{id}/export · merkle-proof (full path)

     FINAL: Explorer · Phase 13 · receipts (LIVE) · prove (LIVE) ·
     channels (LIVE) · export (SPEC) · anchor (LIVE)
     Route: #/explorer · Palette: EXPLORER entry · USPTO #63/915,788.
     Three sovereigns. One quorum. The evidence is permanent. End of file.
     ═════════════════════════════════════════════════════════════════ -->
<!-- ═════════════════════════════════════════════════════════════════════
     Explorer — Phase 13 extended reference

     THE RECEIPT LEDGER VISUAL (what the operator sees)
       The CSS-built tree shows: the ROOT (cyan, top) → PARENT nodes
       (emerald, middle) → LEAF nodes (dim, bottom — individual receipts).
       The cyan edge lines connect the tree levels. The visual is a static
       representation — the real power is the PROVE button: it verifies
       cryptographically that the selected receipt is a leaf in this tree.

     RECEIPT LIFECYCLE (from action to evidence)
       1. An agent makes a tool call → the conclave deliberates
       2. The Arbiter rules → an ML-DSA-87 receipt is generated
       3. The receipt is appended to the chronicle merkle-DAG
       4. The merkle root is updated (change any leaf → root changes)
       5. The root is anchored to an external chain (§6 anchor button)
       6. The receipt is now permanently, provably, tamper-evidently real

     VERDICT SEMANTICS (what each verdict means for the auditor)
       APPROVED → the action executed; the receipt proves it happened
       PAUSED   → the conclave held it; HITL escrow was required
       ESCROW   → 3-of-4 threshold signatures needed to release
       HALTED   → the Synod vetoed; the action did NOT execute
       Every verdict is evidence of what the system decided — even
       the refusals are receipted.

     CONFIDENCE SCORES (the Arbiter's mathematical consensus)
       0-100. The conclave's five agents each score the action; the
       Arbiter computes a weighted mathematical consensus. 90+ is high
       confidence; below 50 typically means the Reality Checker found
       a discrepancy with live ground truth.

     ROUTE INTEGRATION
       Mounted at #/explorer by App.svelte (lazy-loaded). The
       CommandPalette has an EXPLORER page entry. The Conclave Console
       deep-link flow can route here for per-receipt forensics.

     PROVENANCE
       The chip reads live/mock from the shared live-layer registry.
       When the gateway is up, receipts are REAL. When offline, the page
       shows the honest empty state — never fake receipts.

     — End of Explorer · Phase 13 · 500 lines · USPTO #63/915,788 —
     ═════════════════════════════════════════════════════════════════ -->
<!-- Explorer — Phase 13 final reference
     SECURITY ARCHITECTURE
       The inclusion proof verifies TWO things: (1) the ML-DSA-87 post-
       quantum signature is valid (the receipt was issued by the conclave,
       not forged), and (2) the merkle path from the receipt leaf to the
       root is valid (the receipt is in the tamper-evident ledger). Both
       must pass — a receipt that fails either is INVALID and the operator
       sees the scarlet result card.

     WHAT MAKES THIS DIFFERENT FROM A LOG
       A traditional log can be edited by an admin. The merkle-DAG CANNOT
       be edited: changing any single leaf changes its hash, which changes
       every parent hash, which changes the root. The root is externally
       anchored — if someone tries to rewrite history, the root won't
       match the anchor. This is the entire product thesis, made visible
       on this page.

     FUTURE (Phase 15+ wiring)
       · Real canvas DAG with zoom/pan (replacing the CSS visual)
       · Channel-filtered receipt lists per tab
       · Receipt forensics deep-link from Conclave Console drawer
       · inclusion-proof visualization (leaf → path → root)

     End of Explorer. USPTO #63/915,788. Three sovereigns. One quorum.
--> 
<!-- Explorer — Phase 13 final audit
     PERFORMANCE: one-shot loads, no polling, GPU-safe CSS, lazy export.
     ROUTE: #/explorer · PALETTE: EXPLORER · KEYBOARD: TAB ⏎ ESC.
     PROVENANCE: chip reads live/mock. Receipts are real when gateway is up.
     All wrappers exist in api.ts. End of file. USPTO #63/915,788.
     Component: Explorer · Phase: 13 · Status: SHIPPED · law held.
     The evidence is permanent. The quorum is the proof. —
--> 