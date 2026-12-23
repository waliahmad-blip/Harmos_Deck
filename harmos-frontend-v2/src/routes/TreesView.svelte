<script lang="ts">
  import { gateway } from "../lib/api";
  import ProvChip from "../components/ProvChip.svelte";
  import ConsistencyPanel from "../components/ConsistencyPanel.svelte";
  // FRONTEND_POLISH_TASK.md phase 2 — the Merkle tree view (ledger D158 §5).
  // Data: GET /v1/trees and /v1/trees/proof/{receipt_id} through the provenance
  // adapter. The browser recomputes every root itself (lib/rfc6962.ts); the
  // server's `verified` flag is shown only beside the browser's own result.
  import { onDestroy, onMount } from "svelte";
  import MerkleTutorial from "../components/MerkleTutorial.svelte";
  import SignInGate from "../components/SignInGate.svelte";
  import { badge, type Prov } from "../lib/provenance";
  import { anchorLabel, leafHash, loadProof, loadTrees, shape, walkPath, type ReceiptProof, type ShapeNode,
           type TreesPayload } from "../lib/trees";

  type Tab = "day" | "checkpoint" | "registry";
  type Walk = Awaited<ReturnType<typeof walkPath>>;

  let tab = $state<Tab>("day");
  let trees = $state<Prov<TreesPayload> | null>(null);
  let proof = $state<Prov<ReceiptProof> | null>(null);
  let walks = $state<{ day: Walk; checkpoint: Walk } | null>(null);
  let receiptId = $state("");
  let busy = $state(false);
  let showAllLeaves = $state(false);
  let announce = $state("");
  let copied = $state<string | null>(null);
  const LEAF_PREVIEW = 8;
  let auxLoading = $state(false);
  let auxErr = $state("");
  let auxSummary = $state<Record<string, unknown> | null>(null);
  let auxMerkle = $state<Record<string, unknown> | null>(null);
  let auxRev = $state<Record<string, unknown> | null>(null);

  const treesChipSource = $derived<"live" | "sim" | "mock">(
    busy && !trees ? "sim" : trees?.source === "live" ? "live" : trees?.source === "sample" ? "sim" : "mock"
  );

  async function loadRootStatus(): Promise<void> {
    auxLoading = true;
    auxErr = "";
    try {
      const [sRes, mRes, rRes] = await Promise.allSettled([
        gateway.proof.summary(),
        gateway.conclave.merkleStatus(),
        gateway.verify.revocationStatus(),
      ]);
      auxSummary = sRes.status === "fulfilled" ? (sRes.value as Record<string, unknown>) : null;
      auxMerkle = mRes.status === "fulfilled" ? (mRes.value as Record<string, unknown>) : null;
      auxRev = rRes.status === "fulfilled" ? (rRes.value as Record<string, unknown>) : null;
      const fails = [sRes, mRes, rRes].filter((x) => x.status === "rejected").length;
      if (fails > 0) auxErr = `${fails}/3 status probes did not answer — showing only live fields.`;
    } catch (e) {
      auxErr = e instanceof Error ? e.message : "Could not load root status.";
    } finally {
      auxLoading = false;
    }
  }
  onMount(() => { void loadRootStatus(); });

  const DRAW_LIMIT = 16;

  // Privacy opt-in. Never persisted, never read from storage: every visit starts
  // with the public, id-free tree. Revealing ids is a deliberate act by whoever
  // is looking, not a property of the deck.
  let revealIds = $state(false);

  async function toggleIds() {
    revealIds = !revealIds;
    leafCheck = null;
    announce = revealIds
      ? "Receipt ids revealed for this view. They are not saved; reloading hides them again."
      : "Receipt ids hidden. The public tree carries hashes only.";
    await refresh();
  }

  async function refresh(epochDay?: number) {
    busy = true;
    trees = await loadTrees(epochDay, revealIds);
    proof = null; walks = null; busy = false;
    announce = `Trees loaded, ${badge(trees)}.`;
  }

  async function verify() {
    const id = receiptId.trim();
    if (!id) return;
    busy = true; walks = null;
    proof = await loadProof(id);
    const p = proof.value;
    if (p) {
      walks = {
        day: await walkPath(p.leaf.digest, p.day.index, p.day.size, p.day.path, p.day.root),
        checkpoint: await walkPath(p.checkpoint.leaf, p.checkpoint.index, p.checkpoint.size,
                                   p.checkpoint.path, p.checkpoint.root),
      };
      tab = "day";
      announce = walks.day.ok && walks.checkpoint.ok
        ? `Verified in this browser: leaf to day root of ${p.day.size} leaves, then to the checkpoint root of ${p.checkpoint.size} days. ${anchorLabel(p.anchor)}`
        : `Verification failed: ${walks.day.reason ?? walks.checkpoint.reason}.`;
    } else {
      announce = `No proof: ${proof.reason}`;
    }
    busy = false;
  }

  async function copy(hash: string) {
    try {
      await navigator.clipboard.writeText(hash);
      copied = hash; announce = "Hash copied.";
      setTimeout(() => { if (copied === hash) copied = null; }, 1500);
    } catch {
      announce = "Copy was blocked by the browser; select the hash text instead.";
    }
  }

  // The verdict is the browser's own recomputation, never the server's flag.
  // A non-live proof is "could not check" — never TAMPERED, which is a claim
  // about the data rather than about our ability to reach it.
  const verdict = $derived.by(() => {
    if (!proof) return null;
    if (proof.source !== "live") {
      return { kind: "unk", label: "COULD NOT CHECK", detail: proof.reason ?? "The proof service did not answer." };
    }
    if (!walks) return null;
    if (walks.day.ok && walks.checkpoint.ok) {
      return { kind: "ok", label: "VERIFIED", detail: "Recomputed here from the leaf to the day root, then to the checkpoint root." };
    }
    return { kind: "bad", label: "TAMPERED", detail: walks.day.reason ?? walks.checkpoint.reason ?? "The recomputed root does not match." };
  });

  // Clicking a day leaf recomputes its leaf hash here from the digest. This
  // proves the domain separation is correct; it is NOT an inclusion proof,
  // which needs a receipt id the day payload does not carry.
  let leafCheck = $state<{ index: number; ok: boolean; computed: string } | null>(null);
  async function checkLeaf(i: number): Promise<void> {
    const l = t?.day.leaves[i];
    if (!l) return;
    const computed = await leafHash(l.digest);
    const ok = computed === l.leaf_hash;
    leafCheck = { index: i, ok, computed };
    announce = ok
      ? `Leaf ${i}: the browser recomputed its leaf hash and it matches.`
      : `Leaf ${i}: the recomputed leaf hash does not match the published one.`;
  }

  /** A leaf's inclusion proof, via the same verifier the manual field uses. */
  async function proveLeaf(i: number): Promise<void> {
    const l = t?.day.leaves[i];
    if (!l?.receipt_id) {
      announce = `Leaf ${i} carries no receipt id. Reveal receipt ids to fetch its inclusion proof.`;
      return;
    }
    receiptId = l.receipt_id;
    await verify();
  }

  const t = $derived(trees?.value ?? null);
  const active = $derived.by(() => {
    if (!t) return null;
    if (tab === "day") return { size: t.day.size, root: t.day.root, leaves: t.day.leaves.map((l) => l.digest) };
    if (tab === "checkpoint") return { size: t.checkpoint.size, root: t.checkpoint.root, leaves: t.checkpoint.leaves.map((l) => l.leaf) };
    return null;
  });
  // Ancestors of the proved leaf, for the highlight; only on the tree it belongs to.
  const pathIndex = $derived(proof?.value && walks ? (tab === "day" ? proof.value.day.index : tab === "checkpoint" ? proof.value.checkpoint.index : -1) : -1);

  interface Placed { node: ShapeNode; x: number; y: number; onPath: boolean }
  const layout = $derived.by((): Placed[] => {
    if (!active || active.size < 1 || active.size > DRAW_LIMIT) return [];
    const root = shape(0, active.size);
    const out: Placed[] = [];
    const maxDepth = Math.ceil(Math.log2(Math.max(active.size, 1)));
    const walk = (n: ShapeNode) => {
      const x = ((n.lo + n.hi) / 2) / active.size * 100;
      const y = 8 + (n.left ? n.depth : maxDepth) * (84 / Math.max(maxDepth, 1));
      out.push({ node: n, x, y, onPath: pathIndex >= n.lo && pathIndex < n.hi });
      if (n.left) walk(n.left);
      if (n.right) walk(n.right);
    };
    walk(root);
    return out;
  });
  const edges = $derived(layout.flatMap((p) => [p.node.left, p.node.right].filter(Boolean).map((c) => {
    const child = layout.find((q) => q.node === c)!;
    return { x1: p.x, y1: p.y, x2: child.x, y2: child.y, onPath: p.onPath && child.onPath };
  })));
  const svgLabel = $derived(active
    ? `${tab === "day" ? "Day tree" : "Checkpoint log"} with ${active.size} leaves${active.root ? `, root ${active.root.slice(0, 16)}…` : ", empty"}.` +
      (walks ? ` Audit path ${walks.day.ok && walks.checkpoint.ok ? "verified" : "failed"} in this browser.` : "")
    : "");


  // The tree/deal is not static. Poll on an interval, but never while the tab is
  // hidden: a background tab must not spend the tenant's rate budget, and a
  // returning tab re-reads immediately so it never shows a stale state as current.
  let pollTimer: ReturnType<typeof setInterval> | null = null;
  function startPolling(): void {
    if (pollTimer !== null) return;
    pollTimer = setInterval(() => { if (!document.hidden) void refresh(); }, 30000);
  }
  function stopPolling(): void {
    if (pollTimer !== null) { clearInterval(pollTimer); pollTimer = null; }
  }
  function onVisibility(): void {
    if (document.hidden) { stopPolling(); return; }
    void refresh();
    startPolling();
  }

  onMount(() => {
    void refresh();
    startPolling();
    document.addEventListener("visibilitychange", onVisibility);
  });
  onDestroy(() => {
    stopPolling();
    document.removeEventListener("visibilitychange", onVisibility);
  });
</script>

<ConsistencyPanel />

<section class="trees" aria-labelledby="trees-h">
  <SignInGate />
  <header class="tr-head">
    <h1 id="trees-h" class="mono">RECEIPT LOG CHAINS</h1>
    <ProvChip source={treesChipSource} title={trees?.reason ?? (auxErr || undefined)} />
    {#if trees}
      <span class="tr-badge mono" data-source={trees.source} title={trees.reason ?? ""}>{badge(trees)}</span>
      <span class="tr-asof mono">as of {trees.asOf}</span>
    {/if}
  </header>
<p class="harmos-plain-sub" data-plain-subtitle="1">Trace any receipt back to its permanent log chain and spot unauthorized edits.</p>

  <div class="tr-aux mono" aria-live="polite">
    {#if auxLoading}
      <span>Checking live merkle, proof summary, and revocation status…</span>
    {:else}
      <span>MERKLE: {auxMerkle ? "LIVE" : "UNAVAILABLE"}</span>
      <span> · SUMMARY: {auxSummary ? "LIVE" : "UNAVAILABLE"}</span>
      <span> · REVOCATION: {auxRev ? "LIVE" : "UNAVAILABLE"}</span>
      {#if auxErr}<span class="tr-aux-err"> · {auxErr}</span>{/if}
    {/if}
  </div>
  {#if trees?.source === "sample"}
    <div class="tr-sample" role="note">
      <span class="trs-hatch" aria-hidden="true"></span>
      <span class="trs-beacon" aria-hidden="true"><span class="trs-dot"></span><span class="trs-halo"></span></span>
      <span class="trs-body">
        <span class="trs-head">
          <strong class="trs-title mono">SAMPLE PREVIEW</strong>
          <span class="trs-pill mono">NOT A REAL RECEIPT</span>
        </span>
        <span class="trs-reason">{trees.reason} Nothing below is a real receipt or a real root.</span>
      </span>
    </div>
  {/if}

  {#if t}
    <p class="tr-wire mono">
      Wire {t.wire.version} · {t.wire.hash} · leaf prefix 0x{t.wire.leaf_prefix_hex} · node prefix 0x{t.wire.node_prefix_hex}
      · checkpoint domain “{t.wire.checkpoint_domain}” · {t.wire.frozen ? "frozen" : "not frozen"}
    </p>
    <p class="tr-v2">{t.wire.v2}</p>

    <div class="tr-controls">
      <label class="mono">epoch_day
        <select aria-label="Tree refresh interval" onchange={(e) => refresh(Number((e.currentTarget as HTMLSelectElement).value))} disabled={busy}>
          {#each [t.epoch_day, ...t.days_with_receipts.filter((d) => d !== t.epoch_day)] as d}
            <option value={d} selected={d === t.epoch_day}>{d}</option>
          {/each}
        </select>
      </label>
      <form class="tr-verify" onsubmit={(e) => { e.preventDefault(); void verify(); }}>
        <label class="mono" for="tr-rid">receipt id</label>
        <input id="tr-rid" class="mono" bind:value={receiptId} placeholder={trees?.source === "sample" ? "SAMPLE-0003" : "a receipt id you hold"} autocomplete="off" />
        <button type="submit" class="ctl mono" disabled={busy || !receiptId.trim()}>VERIFY</button>
      </form>
    </div>

    <div class="tr-tabs" role="tablist" aria-label="Trees">
      {#each [["day", "DAY TREE"], ["checkpoint", "CHECKPOINT LOG"], ["registry", "REGISTRY"]] as [k, label]}
        <button role="tab" type="button" class="mono" aria-selected={tab === k} onclick={() => (tab = k as Tab)}>{label}</button>
      {/each}
    </div>

    <div class="tr-panel" role="tabpanel">
      {#if tab === "registry"}
        <p class="tr-empty"><strong>Not available.</strong> {t.registry.reason}. Keys registered: {t.registry.keys_registered}.</p>
      {:else if active}
        <dl class="tr-facts mono">
          <dt>size</dt><dd>{active.size} {tab === "day" ? "receipts" : "days"}</dd>
          <dt>root</dt>
          <dd>{#if active.root}<code>{active.root}</code> <button type="button" class="tr-copy" onclick={() => copy(active.root!)} aria-label="Copy root hash">{copied === active.root ? "COPIED" : "COPY"}</button>{:else}none — an empty tree has no root{/if}</dd>
          {#if tab === "day"}<dt>proofs</dt><dd>Inclusion proof only. Chronological indexing does not include a cryptographic append-only proof.</dd>{/if}
          {#if tab === "day"}<dt>anchor</dt><dd>{t.day.anchor ? `${t.day.anchor.status}${t.day.anchor.block_height ? ` at block ${t.day.anchor.block_height}` : ", no block height yet"}` : "not anchored"}</dd>{/if}
        </dl>

        {#if active.size === 0}
          <p class="tr-empty">{tab === "day" ? (t.day.reason ?? "No receipts on this day.") : (t.checkpoint.reason ?? "No day has receipts yet.")} Nothing is committed, so nothing is drawn.</p>
        {:else if layout.length}
          <svg class="tr-svg" viewBox="0 0 100 100" preserveAspectRatio="none" role="img" aria-labelledby="tr-svg-desc">
            <desc id="tr-svg-desc">{svgLabel}</desc>
            <g aria-hidden="true">
              {#each edges as e}
                <line x1={e.x1} y1={e.y1} x2={e.x2} y2={e.y2} class:on={e.onPath && !!walks} />
              {/each}
              {#each layout as p, i}
                <circle cx={p.x} cy={p.y} r={p.node.left ? 1.6 : 1.3} class:leaf={!p.node.left} class:on={p.onPath && !!walks}
                        style="animation-delay: calc({i} * 30ms)" />
              {/each}
            </g>
          </svg>
        {:else}
          <p class="tr-empty">{active.size} leaves: too many to draw legibly, so only the list and the proof walk are shown.</p>
        {/if}

        {#if active.leaves.length}
          <ol class="tr-leaves mono" start="0">
        <div class="tr-ids">
          <button type="button" class="tr-reveal" class:on={revealIds} onclick={toggleIds}
            aria-pressed={revealIds}>
            {revealIds ? "HIDE RECEIPT IDS" : "REVEAL RECEIPT IDS"}
          </button>
          <p class="tr-ids-note">
            {revealIds
              ? "Ids are visible in this view only. Anyone holding this payload can enumerate the day's receipts — that is why it is off by default."
              : "The public tree carries hashes only. Reveal ids to walk a leaf's inclusion proof."}
          </p>
        </div>
            {#each (showAllLeaves ? active.leaves : active.leaves.slice(0, LEAF_PREVIEW)) as h, i}
              <li class:on={pathIndex === i}><code>{h}</code> <button type="button" class="tr-copy" onclick={() => copy(h)} aria-label={`Copy leaf ${i}`}>{copied === h ? "COPIED" : "COPY"}</button>{#if tab === "day"} <button type="button" class="tr-copy" onclick={() => checkLeaf(i)} aria-label={`Recompute leaf ${i} hash in this browser`}>VERIFY</button>
                <button type="button" class="tr-prove" onclick={() => proveLeaf(i)}
                  aria-label={`Fetch and verify the inclusion proof for leaf ${i}`}>PROVE</button>{/if}{#if leafCheck?.index === i}<span class="tr-leafcheck" class:ok={leafCheck.ok} class:bad={!leafCheck.ok}>{leafCheck.ok ? "LEAF HASH VERIFIED" : "LEAF HASH MISMATCH"}</span>{/if}</li>
            {/each}
          </ol>
          {#if active.leaves.length > LEAF_PREVIEW}
            <button type="button" class="ctl mono" aria-expanded={showAllLeaves} onclick={() => (showAllLeaves = !showAllLeaves)}>
              {showAllLeaves ? "COLLAPSE" : `SHOW ALL ${active.leaves.length}`}
            </button>
          {/if}
          {#if tab === "day" && t.day.truncated}<p class="tr-empty">The list is truncated to the first {t.day.leaves.length}; the root covers all {t.day.size}.</p>{/if}
        {/if}
      {/if}
    </div>

    {#if proof}
      {#if verdict}
        <div class="tr-verdict mono" class:ok={verdict.kind === "ok"} class:bad={verdict.kind === "bad"}
             class:unk={verdict.kind === "unk"} role="status" aria-live="polite">
          <span class="tv-glyph" aria-hidden="true">{verdict.kind === "ok" ? "✓" : verdict.kind === "bad" ? "✕" : "?"}</span>
          <span class="tv-body">
            <b class="tv-label">{verdict.label}</b>
            <span class="tv-detail">{verdict.detail}</span>
          </span>
          {#if proof.value?.anchor}<span class="tv-anchor">{anchorLabel(proof.value.anchor)}</span>{/if}
        </div>
      {/if}
      <section class="tr-proof" aria-labelledby="tr-proof-h">
        <h2 id="tr-proof-h" class="mono">PROOF WALK <span class="tr-badge mono" data-source={proof.source}>{badge(proof)}</span></h2>
        {#if proof.value && walks}
          {@const p = proof.value}
          <ol class="tr-steps mono">
            <li>leaf digest <code>{p.leaf.digest}</code> → leaf hash <code>{walks.day.steps[0]}</code></li>
            <li class:ok={walks.day.ok} class:bad={!walks.day.ok}>day root of <strong>{p.day.size}</strong> receipts (epoch_day {p.epoch_day}), {p.day.path.length} siblings:
              recomputed <code>{walks.day.computedRoot}</code> — {walks.day.ok ? "matches" : `FAILED: ${walks.day.reason}`}</li>
            <li class:ok={walks.checkpoint.ok} class:bad={!walks.checkpoint.ok}>checkpoint root of <strong>{p.checkpoint.size}</strong> days, {p.checkpoint.path.length} siblings:
              recomputed <code>{walks.checkpoint.computedRoot}</code> — {walks.checkpoint.ok ? "matches" : `FAILED: ${walks.checkpoint.reason}`}</li>
            <li>anchor: {p.anchor ? `${p.anchor.status}${p.anchor.block_height ? `, Bitcoin block ${p.anchor.block_height}` : ", no block height yet"}` : "not anchored: no Bitcoin block height exists for this day"}</li>
          </ol>
          <p class="tr-note">Each size above is the committed tree's size; a path alone does not fix it. Server flags: day {p.day.verified ? "true" : "false"}, checkpoint {p.checkpoint.verified ? "true" : "false"}.</p>
        {:else}
          <p class="tr-empty">{proof.reason}</p>
        {/if}
      </section>
    {/if}
  {:else}
    <p class="tr-empty" aria-busy="true">Loading the trees…</p>
  {/if}
  <p class="sr-only" role="status" aria-live="polite">{announce}</p>
</section>

<style>
  .trees { max-width: 1100px; margin: 0 auto; padding: 24px 16px 64px; color: var(--ink); }
  .tr-head { display: flex; flex-wrap: wrap; align-items: baseline; gap: 12px; }
  .tr-head h1 { font-size: 18px; letter-spacing: 0.18em; margin: 0; }
  .tr-badge { font-size: 10px; letter-spacing: 0.12em; padding: 2px 8px; border-radius: 4px; border: 1px solid var(--line); }
  .tr-badge[data-source="live"] { color: var(--intel); border-color: color-mix(in oklch, var(--intel) 50%, transparent); }
  .tr-badge[data-source="sample"] { color: var(--amber); border-color: var(--amber); background: color-mix(in oklch, var(--amber) 12%, transparent); }
  .tr-badge[data-source="unavailable"] { color: var(--ink-dim); }
  .tr-asof { font-size: 11px; color: var(--ink-dim); }
  .tr-sample { border: 1px solid var(--amber); padding: 8px 12px; border-radius: 6px; color: var(--ink); background: color-mix(in oklch, var(--amber) 10%, transparent); }
  .tr-wire { font-size: 11px; color: var(--ink-dim); margin: 12px 0 2px; overflow-wrap: anywhere; }
  .tr-v2 { font-size: 12px; color: var(--ink-dim); margin: 0 0 16px; }
  .tr-controls { display: flex; flex-wrap: wrap; gap: 16px; align-items: end; margin-bottom: 12px; }
  .tr-controls label { display: flex; flex-direction: column; gap: 4px; font-size: 11px; color: var(--ink-dim); }
  .tr-verify { display: flex; flex-wrap: wrap; gap: 8px; align-items: end; }
  .tr-verify input, .tr-controls select { background: var(--bg-raise); color: var(--ink); border: 1px solid var(--line); border-radius: 4px; padding: 6px 8px; min-width: 14ch; }
  .tr-tabs { display: flex; gap: 4px; border-bottom: 1px solid var(--line); }
  .tr-tabs button { background: none; border: 0; color: var(--ink-dim); padding: 8px 12px; cursor: pointer; font-size: 11px; letter-spacing: 0.12em; border-bottom: 2px solid transparent; }
  .tr-tabs button[aria-selected="true"] { color: var(--ink); border-bottom-color: var(--proof); }
  .tr-panel { padding: 16px 0; }
  .tr-facts { display: grid; grid-template-columns: max-content 1fr; gap: 6px 16px; font-size: 12px; margin: 0 0 12px; }
  .tr-facts dt { color: var(--ink-dim); }
  .tr-facts dd { margin: 0; overflow-wrap: anywhere; }
  code { font-size: 11px; overflow-wrap: anywhere; }
  .tr-copy { font: inherit; font-size: 10px; background: none; border: 1px solid var(--line); color: var(--ink-dim); border-radius: 3px; padding: 0 6px; cursor: pointer; }
  .tr-leafcheck { font-size: 9px; letter-spacing: .12em; margin-left: 6px; padding: 1px 6px;
    border-radius: 999px; white-space: nowrap; animation: tv-in .22s ease both; }
  .tr-leafcheck.ok { color: var(--ok, #3ddc97); border: 1px solid color-mix(in oklch, var(--ok, #3ddc97) 50%, transparent);
    background: color-mix(in oklch, var(--ok, #3ddc97) 10%, transparent); }
  .tr-leafcheck.bad { color: var(--bad, #ff5d6c); border: 1px solid color-mix(in oklch, var(--bad, #ff5d6c) 55%, transparent);
    background: color-mix(in oklch, var(--bad, #ff5d6c) 10%, transparent); }
  .tr-verdict { position: relative; display: flex; align-items: flex-start; gap: 11px;
    padding: 11px 13px 11px 15px; margin: 12px 0; border-radius: 8px; overflow: hidden;
    border: 1px solid var(--line); background: color-mix(in oklch, var(--ink) 4%, transparent);
    animation: tv-in .28s cubic-bezier(.2,.8,.2,1) both; }
  .tr-verdict::before { content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 3px; }
  .tr-verdict.ok { border-color: color-mix(in oklch, var(--ok, #3ddc97) 55%, transparent);
    background: color-mix(in oklch, var(--ok, #3ddc97) 9%, transparent); }
  .tr-verdict.ok::before { background: var(--ok, #3ddc97); }
  .tr-verdict.bad { border-color: color-mix(in oklch, var(--bad, #ff5d6c) 60%, transparent);
    background: color-mix(in oklch, var(--bad, #ff5d6c) 10%, transparent); }
  .tr-verdict.bad::before { background: var(--bad, #ff5d6c); }
  .tr-verdict.unk { border-color: color-mix(in oklch, var(--amber) 55%, transparent);
    background: color-mix(in oklch, var(--amber) 9%, transparent); }
  .tr-verdict.unk::before { background: var(--amber); }
  .tv-glyph { flex: none; width: 22px; height: 22px; border-radius: 50%; display: grid; place-items: center;
    font-size: 12px; font-weight: 700; color: var(--ink); background: color-mix(in oklch, var(--ink) 10%, transparent);
    animation: tv-pop .34s .06s cubic-bezier(.2,1.4,.4,1) both; }
  .tr-verdict.ok .tv-glyph { color: var(--ok, #3ddc97); box-shadow: 0 0 0 3px color-mix(in oklch, var(--ok, #3ddc97) 18%, transparent); }
  .tr-verdict.bad .tv-glyph { color: var(--bad, #ff5d6c); box-shadow: 0 0 0 3px color-mix(in oklch, var(--bad, #ff5d6c) 18%, transparent); }
  .tr-verdict.unk .tv-glyph { color: var(--amber); box-shadow: 0 0 0 3px color-mix(in oklch, var(--amber) 18%, transparent); }
  .tv-body { display: flex; flex-direction: column; gap: 3px; min-width: 0; }
  .tv-label { font-size: 11px; font-weight: 700; letter-spacing: .18em; color: var(--ink); }
  .tv-detail { font-size: 10.5px; line-height: 1.5; color: var(--ink-dim); letter-spacing: .02em; }
  .tv-anchor { margin-left: auto; flex: none; align-self: center; font-size: 9px; letter-spacing: .12em;
    padding: 3px 8px; border-radius: 999px; color: var(--ink-dim);
    border: 1px dashed var(--line); white-space: nowrap; }
  @keyframes tv-in { from { opacity: 0; transform: translateY(-4px); } to { opacity: 1; transform: none; } }
  @keyframes tv-pop { from { opacity: 0; transform: scale(.6); } to { opacity: 1; transform: scale(1); } }
  @media (max-width: 620px) {
    .tr-verdict { flex-wrap: wrap; gap: 9px; padding: 10px 11px 10px 13px; }
    .tv-anchor { margin-left: 33px; }
  }
  @media (prefers-reduced-motion: reduce) {
    .tr-verdict, .tv-glyph { animation: none; }
  }
  .tr-svg { width: 100%; height: 220px; display: block; margin: 8px 0 16px; }
  .tr-svg line { stroke: var(--line); stroke-width: 0.3; vector-effect: non-scaling-stroke; }
  .tr-svg line.on { stroke: var(--proof); stroke-width: 2; animation: tr-path-glow var(--d-6) var(--ease-out) both; }
  .tr-svg circle { fill: var(--ink-dim); animation: tr-leaf-in var(--d-3) var(--ease-out) both; }
  .tr-svg circle.leaf { fill: var(--ink); }
  .tr-svg circle.on { fill: var(--proof); }
  @keyframes tr-leaf-in { from { opacity: 0; transform: translateY(2px); } to { opacity: 1; transform: none; } }
  @keyframes tr-path-glow { from { opacity: 0.2; } to { opacity: 1; } }
  .tr-leaves { list-style: decimal; padding-left: 4ch; font-size: 11px; display: grid; gap: 4px; }
  .tr-leaves li.on code { color: var(--proof); }
  .tr-proof { border-top: 1px solid var(--line); padding-top: 16px; }
  .tr-proof h2 { font-size: 13px; letter-spacing: 0.16em; display: flex; gap: 8px; align-items: center; }
  .tr-steps { display: grid; gap: 8px; font-size: 12px; padding-left: 3ch; }
  .tr-steps .ok { color: var(--intel); }
  .tr-steps .bad { color: var(--alert); }
  .tr-note, .tr-empty { font-size: 12px; color: var(--ink-dim); }
  .sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
  @media (prefers-reduced-motion: reduce) {
    .tr-svg circle, .tr-svg line.on { animation: none; }
  }

  .tr-sample { position: relative; display: flex; align-items: flex-start; gap: 11px; overflow: hidden; }
  .trs-hatch { position: absolute; inset: 0; pointer-events: none; opacity: .5;
    background: repeating-linear-gradient(135deg, color-mix(in oklch, var(--amber) 9%, transparent) 0 6px, transparent 6px 13px); }
  .trs-beacon { position: relative; flex: none; width: 18px; height: 18px; margin-top: 1px; display: grid; place-items: center; }
  .trs-dot { position: absolute; width: 7px; height: 7px; border-radius: 50%; background: var(--amber);
    box-shadow: 0 0 9px var(--amber-glow); }
  .trs-halo { position: absolute; inset: 0; border-radius: 50%; border: 1px solid var(--amber);
    animation: trs-halo 2.1s ease-out infinite; }
  .trs-body { position: relative; display: flex; flex-direction: column; gap: 4px; min-width: 0; }
  .trs-head { display: flex; align-items: center; gap: 9px; flex-wrap: wrap; }
  .trs-title { font-size: 10px; font-weight: 700; letter-spacing: .18em; color: var(--amber); }
  .trs-pill { font-size: 8px; font-weight: 700; letter-spacing: .16em; padding: 2px 7px; border-radius: 999px;
    color: var(--amber); border: 1px dashed var(--amber); background: color-mix(in oklch, var(--amber) 10%, transparent); }
  .trs-reason { font-size: 11px; line-height: 1.55; color: var(--ink-dim); }
  @keyframes trs-halo { 0% { transform: scale(.55); opacity: .9; } 100% { transform: scale(1.25); opacity: 0; } }
  @media (max-width: 620px) {
    .tr-sample { gap: 9px; }
    .trs-title { font-size: 9px; letter-spacing: .12em; }
    .trs-reason { font-size: 10.5px; }
  }
  @media (prefers-reduced-motion: reduce) { .trs-halo { animation: none; } }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  button:hover:not(:disabled) { filter: brightness(1.09); }
  button:active:not(:disabled) { filter: brightness(.96); }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  code, .mono { font-variant-numeric: tabular-nums; }

  input:focus-visible, select:focus-visible { outline: 2px solid var(--acc, #00e5ff); outline-offset: 1px; }

  .tr-ids { display: flex; align-items: flex-start; gap: 10px; flex-wrap: wrap;
    margin: 10px 0 8px; padding: 9px 11px; border-radius: 8px;
    border: 1px dashed var(--line); background: color-mix(in oklch, var(--ink) 3%, transparent); }
  .tr-reveal { flex: none; font: 700 8.5px/1 var(--mono, monospace); letter-spacing: .16em;
    padding: 6px 10px; border-radius: 999px; cursor: pointer;
    color: var(--ink-dim); background: transparent; border: 1px solid var(--line);
    transition: color .15s ease, border-color .15s ease, background .15s ease; }
  .tr-reveal:hover { color: var(--ink); border-color: color-mix(in oklch, var(--acc, #00e5ff) 45%, transparent); }
  .tr-reveal.on { color: var(--amber); border-color: color-mix(in oklch, var(--amber) 60%, transparent);
    background: color-mix(in oklch, var(--amber) 9%, transparent); }
  .tr-ids-note { flex: 1 1 240px; margin: 0; font-size: 9.5px; line-height: 1.5; color: var(--ink-dim); }
  .tr-prove { font: 700 8px/1 var(--mono, monospace); letter-spacing: .14em; padding: 4px 8px;
    margin-left: 5px; border-radius: 999px; cursor: pointer; color: var(--acc, #00e5ff);
    background: color-mix(in oklch, var(--acc, #00e5ff) 10%, transparent);
    border: 1px solid color-mix(in oklch, var(--acc, #00e5ff) 45%, transparent); }
  .tr-prove:hover { background: color-mix(in oklch, var(--acc, #00e5ff) 20%, transparent); }
  .tr-aux { margin: 8px 0 10px; font-size: 10px; letter-spacing: 0.08em; color: var(--ink-faint); display: flex; flex-wrap: wrap; gap: 6px; }
  .tr-aux-err { color: var(--amber); }
</style>

<MerkleTutorial />
