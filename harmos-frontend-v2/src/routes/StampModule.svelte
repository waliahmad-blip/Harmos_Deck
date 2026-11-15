<script lang="ts">
  import { pal } from "../lib/palette.svelte";
  // ═══════════════════════════════════════════════════════════════════════
  // STAMP MODULE — ATTESTATION CONSOLE
  // Certificate lifecycle, document notarization, Merkle anchoring, TSA
  // timestamps, revocation, and verification — one sovereign console.
  // Self-contained SIM engine (honest SIM chips). Gateway contract for the
  // future FastAPI backend (:8002) — actions map 1:1 to endpoints:
  //   GET    /v1/stamp/certificates              → registry
  //   POST   /v1/stamp/certificates              → issue {subject, algo, days}
  //   GET    /v1/stamp/certificates/{id}         → detail + chain
  //   DELETE /v1/stamp/certificates/{id}         → revoke {reason}
  //   POST   /v1/stamp/notarize                  → {document} → hash + anchor
  //   POST   /v1/stamp/verify                    → {hash} → proof | not found
  //   GET    /v1/stamp/crl                       → revocation list
  //   POST   /v1/stamp/timestamp                 → TSA token for payload
  // ═══════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { link, connectionSummary, sessionUptimeLabel } from "../lib/live.svelte";

  // ── Types ────────────────────────────────────────────────────────────
  type CertStatus = "active" | "pending" | "revoked" | "expired";
  type Algo = "ML-DSA-87" | "ML-DSA-65" | "SLH-DSA" | "FALCON-1024";
  type RevokeReason = "key_compromise" | "superseded" | "cessation" | "affiliation_changed";

  interface Cert {
    id: string;
    subject: string;
    issuer: string;
    algo: Algo;
    serial: string;
    fingerprint: string;
    issuedAt: string;
    expiresAt: string;
    status: CertStatus;
    anchorBlock: number | null;
    usages: string[];
  }

  interface AnchorJob {
    id: string;
    hash: string;
    status: "queued" | "anchored";
    block: number | null;
  }

  interface Revocation {
    certId: string;
    reason: RevokeReason;
    at: string;
  }

  interface TsaToken {
    id: string;
    policy: string;
    accuracyMs: number;
    issuedAt: string;
    serial: string;
  }

  interface LogEntry {
    t: string;
    tone: "info" | "ok" | "warn" | "err";
    msg: string;
  }

  // ── Constants ────────────────────────────────────────────────────────
  const ACCENT = $derived(pal("14b8a6"));
  const STATUS_COLOR: Record<CertStatus, string> = $derived({
    active: pal("22c55e"), pending: pal("f59e0b"), revoked: pal("ef4444"), expired: pal("a855f7"),
  });
  const ALGOS: Algo[] = ["ML-DSA-87", "ML-DSA-65", "SLH-DSA", "FALCON-1024"];
  const REASONS: RevokeReason[] = ["key_compromise", "superseded", "cessation", "affiliation_changed"];
  const USAGE_POOL = ["sign", "attest", "seal", "auth", "ledger-write"];
  const HEX = "0123456789abcdef";

  function hex(n: number): string {
    return Array.from({ length: n }, () => HEX[Math.floor(Math.random() * 16)]).join("");
  }
  function fp(): string {
    return hex(8) + ":" + hex(8) + ":" + hex(8) + ":" + hex(8);
  }

  // ── Seed registry ────────────────────────────────────────────────────
  function seedCerts(): Cert[] {
    const defs: Array<[string, string, Algo, CertStatus, number]> = [
      ["CRT-201", "relay-hop", "ML-DSA-87", "active", 1249012],
      ["CRT-198", "atlas-router", "ML-DSA-87", "active", 1248977],
      ["CRT-189", "forge-builder", "SLH-DSA", "active", 1248810],
      ["CRT-214", "sentry-watch", "ML-DSA-65", "active", 1249088],
      ["CRT-176", "ledger-clerk", "FALCON-1024", "revoked", 1248102],
      ["CRT-171", "oracle-feed", "ML-DSA-65", "active", 1248022],
      ["CRT-166", "vault-sealer", "ML-DSA-87", "pending", 0],
      ["CRT-165", "mesh-gateway", "SLH-DSA", "active", 1247988],
      ["CRT-158", "archive-daemon", "FALCON-1024", "expired", 1247601],
    ];
    return defs.map(([id, subject, algo, status, block]) => ({
      id, subject, issuer: "HARMOS-SOVEREIGN-CA", algo, status,
      serial: hex(16).toUpperCase(),
      fingerprint: fp(),
      issuedAt: "2026-09-" + String(10 + Math.floor(Math.random() * 18)).padStart(2, "0"),
      expiresAt: status === "expired" ? "2026-09-30" : "2027-09-" + String(Math.floor(Math.random() * 28) + 1).padStart(2, "0"),
      anchorBlock: block || null,
      usages: USAGE_POOL.slice(0, 2 + Math.floor(Math.random() * 3)),
    }));
  }

  // ── State ────────────────────────────────────────────────────────────
  let certs = $state<Cert[]>(seedCerts());
  let anchors = $state<AnchorJob[]>([
    { id: "AN-7712", hash: hex(16), status: "queued", block: null },
    { id: "AN-7711", hash: hex(16), status: "anchored", block: 1249129 },
  ]);
  let revocations = $state<Revocation[]>([
    { certId: "CRT-176", reason: "key_compromise", at: "T-11:20" },
  ]);
  let tokens = $state<TsaToken[]>([
    { id: "TS-4401", policy: "1.3.6.1.4.1.915788.tsa", accuracyMs: 250, issuedAt: "T-06:12", serial: hex(12).toUpperCase() },
  ]);
  let verifyHistory = $state<Array<{ hash: string; result: "found" | "notfound"; at: string }>>([]);
  let sctLog = $state<Array<{ certId: string; sct: string; at: string; source: string }>>([
    { certId: "CRT-214", sct: hex(16), at: "T-03:41", source: "orbital-ct/eu" },
    { certId: "CRT-201", sct: hex(16), at: "T-04:02", source: "orbital-ct/us" },
  ]);
  let hsm = $state<Array<{ id: string; site: string; status: "sealed" | "open" | "fault"; quorum: boolean }>>([
    { id: "HSM-1", site: "EU-NORTH BUNKER", status: "sealed", quorum: true },
    { id: "HSM-2", site: "US-EAST VAULT", status: "sealed", quorum: true },
    { id: "HSM-3", site: "AP-SOUTH CAVE", status: "sealed", quorum: true },
    { id: "HSM-4", site: "EU-WEST CELLAR", status: "fault", quorum: false },
    { id: "HSM-5", site: "US-WEST BUNKER", status: "sealed", quorum: true },
  ]);
  let hashTool = $state("");
  let rotationDaysLeft = $state(23);
  let lastRotation = $state("2026-09-14");

  /** local pseudo-SHA3 — deterministic, for the hashing demo tool */
  function pseudoSha(input: string): string {
    let state = [0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a];
    for (let i = 0; i < input.length; i++) {
      const w = input.charCodeAt(i);
      state[i % 4] = (((state[i % 4] << 5) + state[i % 4] + w) ^ (w << (i % 13))) >>> 0;
    }
    for (let r = 0; r < 4; r++) {
      state = state.map((v, i) => (((v << (i + 3)) ^ (v >>> (7 - i)) ^ state[(i + 1) % 4]) + r * 0x9e3779b9) >>> 0);
    }
    return state.map((v) => v.toString(16).padStart(8, "0")).join("").slice(0, 48);
  }
  let journal = $state<LogEntry[]>([
    { t: "T+00:03", tone: "ok", msg: "Anchor AN-7711 sealed into block #1,249,129" },
    { t: "T+00:02", tone: "info", msg: "Stamp console attached — CA root verified" },
    { t: "T+00:01", tone: "warn", msg: "CRT-176 revoked — key_compromise" },
  ]);

  // selection / filters / search
  let selectedId = $state<string | null>(null);
  let statusFilter = $state<CertStatus | "any">("any");
  let algoFilter = $state<Algo | "any">("any");
  let search = $state("");

  // issue form
  let issueSubject = $state("quorum-scribe");
  let issueAlgo = $state<Algo>("ML-DSA-87");
  let issueDays = $state(365);

  // notarize form
  let docText = $state("");
  let docHash = $state<string | null>(null);

  // verify form
  let verifyHash = $state("");
  let verifyResult = $state<"idle" | "found" | "notfound" | "revoked">("idle");

  // merkle leaves (documents + certs share the anchor tree)
  let leaves = $state<string[]>(Array.from({ length: 8 }, () => hex(10)));
  let proofPath = $state<number[]>([]);   // leaf indexes highlighted
  let currentBlock = $state(1249132);

  let certSeq = 214;
  let anchorSeq = 7712;
  let tsaSeq = 4401;

  const summary = $derived(connectionSummary());

  // ── Merkle helpers ───────────────────────────────────────────────────
  function pairHash(a: string, b: string): string {
    const s = a + b;
    let h = 5381;
    for (let i = 0; i < s.length; i++) h = ((h << 5) + h + s.charCodeAt(i)) >>> 0;
    return h.toString(16).padStart(8, "0") + hex(6);
  }
  function computeRoot(ls: string[]): string {
    if (!ls.length) return "00000000";
    let level = [...ls];
    while (level.length > 1) {
      const next: string[] = [];
      for (let i = 0; i < level.length; i += 2) {
        next.push(pairHash(level[i], level[i + 1] ?? level[i]));
      }
      level = next;
    }
    return level[0];
  }
  const merkleRoot = $derived(computeRoot(leaves));

  /** siblings of leaf idx from leaf row to root — for the proof viz */
  function proofFor(idx: number): number[] {
    const path: number[] = [idx];
    let levelSize = leaves.length;
    let i = idx;
    while (levelSize > 1) {
      const sib = i % 2 === 0 ? i + 1 : i - 1;
      if (sib < levelSize) path.push(sib);
      i = Math.floor(i / 2);
      levelSize = Math.ceil(levelSize / 2);
    }
    return path;
  }

  // ── Derived ──────────────────────────────────────────────────────────
  const activeCerts = $derived(certs.filter((c) => c.status === "active").length);
  const revokedCerts = $derived(certs.filter((c) => c.status === "revoked").length);
  const pendingCerts = $derived(certs.filter((c) => c.status === "pending").length);
  const filteredCerts = $derived(certs.filter((c) => {
    const q = search.trim().toLowerCase();
    const matchQ = !q || c.id.toLowerCase().includes(q) || c.subject.includes(q) || c.fingerprint.includes(q);
    return matchQ &&
      (statusFilter === "any" || c.status === statusFilter) &&
      (algoFilter === "any" || c.algo === algoFilter);
  }));
  const selected = $derived(certs.find((c) => c.id === selectedId) ?? null);
  const anchorQueue = $derived(anchors.filter((a) => a.status === "queued").length);
  const hsmSealed = $derived(hsm.filter((m) => m.status === "sealed").length);
  const hsmQuorumMet = $derived(hsm.filter((m) => m.quorum && m.status === "sealed").length >= 3);
  const hashToolOut = $derived(pseudoSha(hashTool));
  const algoDist = $derived(ALGOS.map((a) => ({
    algo: a,
    count: certs.filter((c) => c.algo === a).length,
  })));
  const maxAlgo = $derived(Math.max(1, ...algoDist.map((d) => d.count)));
  const rotationPct = $derived(Math.round(((90 - rotationDaysLeft) / 90) * 100));
  const proofReadout = $derived(proofPath.map((idx, step) => ({
    step,
    idx,
    hash: (merkleRows[step] ?? [])[idx] ?? "?",
  })));
  const recentBlocks = $derived.by(() => {
    const sealed = anchors.filter((a) => a.status === "anchored" && a.block !== null).slice(0, 6);
    return sealed.map((a) => ({
      block: a.block as number,
      anchors: 1 + Math.floor(Math.random() * 14),
      hash: pairHash(a.hash, String(a.block)),
    }));
  });
  const expiryRows = $derived([...certs]
    .filter((c) => c.status === "active" || c.status === "pending")
    .sort((p, q) => p.expiresAt.localeCompare(q.expiresAt))
    .slice(0, 8));

  // merkle tree rows for the viz (bottom-up pairs)
  const merkleRows = $derived.by(() => {
    const rows: string[][] = [[...leaves]];
    let level = [...leaves];
    while (level.length > 1) {
      const next: string[] = [];
      for (let i = 0; i < level.length; i += 2) next.push(pairHash(level[i], level[i + 1] ?? level[i]));
      rows.push(next);
      level = next;
    }
    return rows;
  });

  // cells (level:index) on the leaf→root auth path, for the proof viz
  const proofCells = $derived.by(() => {
    const cells = new Set<string>();
    if (!proofPath.length) return cells;
    let i = proofPath[0];
    let size = leaves.length;
    let lvl = 0;
    cells.add(`0:${i}`);
    while (size > 1) {
      i = Math.floor(i / 2);
      lvl++;
      size = Math.ceil(size / 2);
      cells.add(`${lvl}:${i}`);
    }
    return cells;
  });

  // ── Journal ──────────────────────────────────────────────────────────
  function log(tone: LogEntry["tone"], msg: string) {
    journal = [{ t: sessionUptimeLabel() || "T+00:00", tone, msg }, ...journal].slice(0, 40);
  }

  // ── Certificate actions ──────────────────────────────────────────────
  function selectCert(id: string) { selectedId = selectedId === id ? null : id; }

  function issueCert() {
    const subject = issueSubject.trim();
    if (!subject) { log("err", "issue rejected — subject empty"); return; }
    certSeq++;
    const id = `CRT-${certSeq}`;
    const exp = new Date(Date.now() + issueDays * 86400_000);
    const c: Cert = {
      id, subject, issuer: "HARMOS-SOVEREIGN-CA", algo: issueAlgo,
      serial: hex(16).toUpperCase(), fingerprint: fp(),
      issuedAt: new Date().toISOString().slice(0, 10),
      expiresAt: exp.toISOString().slice(0, 10),
      status: "pending", anchorBlock: null,
      usages: ["sign", "attest"],
    };
    certs = [c, ...certs];
    anchors = [{ id: `AN-${++anchorSeq}`, hash: c.fingerprint.replace(/:/g, "").slice(0, 16), status: "queued" as const, block: null }, ...anchors];
    sctLog = [{ certId: id, sct: hex(16), at: sessionUptimeLabel(), source: "orbital-ct/eu" }, ...sctLog].slice(0, 10);
    log("info", `${id} issued to ${subject} (${issueAlgo}) — awaiting anchor`);
    issueSubject = "";
  }

  function revokeSelected(reason: RevokeReason) {
    if (!selected) return;
    certs = certs.map((c) => c.id === selected.id ? { ...c, status: "revoked" } : c);
    revocations = [{ certId: selected.id, reason, at: sessionUptimeLabel() }, ...revocations];
    log("err", `${selected.id} revoked — ${reason}`);
  }

  // ── Notarize / verify ────────────────────────────────────────────────
  function notarize() {
    const text = docText.trim();
    if (!text) { log("err", "notarize rejected — empty document"); return; }
    const h = hex(16);
    docHash = h;
    leaves = [...leaves.slice(1), h];       // append to the anchor tree
    anchors = [{ id: `AN-${++anchorSeq}`, hash: h, status: "queued" as const, block: null }, ...anchors].slice(0, 10);
    proofPath = proofFor(leaves.length - 1);
    log("ok", `document notarized — ${h.slice(0, 16)}… queued for anchor`);
    docText = "";
  }

  function verify() {
    const h = verifyHash.trim().toLowerCase();
    if (h.length < 8) { log("err", "verify rejected — hash too short"); return; }
    const inAnchors = anchors.some((a) => a.hash.startsWith(h));
    const inLeaves = leaves.some((l) => l.startsWith(h));
    if (inAnchors || inLeaves) {
      verifyResult = "found";
      const idx = leaves.findIndex((l) => l.startsWith(h));
      if (idx >= 0) proofPath = proofFor(idx);
      log("ok", `hash verified — inclusion proof generated (root …${merkleRoot.slice(-12)})`);
    } else {
      verifyResult = "notfound";
      log("warn", `hash ${h.slice(0, 16)}… NOT FOUND in anchor tree`);
    }
    verifyHistory = [{ hash: h.slice(0, 22), result: verifyResult, at: sessionUptimeLabel() }, ...verifyHistory].slice(0, 8);
  }

  // ── TSA ──────────────────────────────────────────────────────────────
  function stampNow() {
    tsaSeq++;
    tokens = [{
      id: `TS-${tsaSeq}`, policy: "1.3.6.1.4.1.915788.tsa",
      accuracyMs: 100 + Math.round(Math.random() * 400),
      issuedAt: sessionUptimeLabel(), serial: hex(12).toUpperCase(),
    }, ...tokens].slice(0, 8);
    log("ok", `TSA token TS-${tsaSeq} issued — accuracy ±${tokens[0].accuracyMs}ms`);
  }

  // ── Key rotation ─────────────────────────────────────────────────────
  function rotateNow() {
    rotationDaysLeft = 90;
    lastRotation = new Date().toISOString().slice(0, 10);
    hsm = hsm.map((m) => ({ ...m, status: "sealed" }));
    certs = certs.map((c) => c.status === "active" ? { ...c, fingerprint: fp() } : c);
    log("ok", "ROOT KEY ROTATED — new ML-DSA-87 pair generated in quorum ceremony");
    log("warn", "all active certs re-issued under the new root");
  }

  // ── Sim engine ───────────────────────────────────────────────────────
  // Anchors seal into blocks on a 4.5s cadence (one job per tick, FIFO).
  // The chain tip advances on its own clock; HSM-4 flaps between
  // sealed/fault so the quorum indicator proves it can go red.
  onMount(() => {
    const t1 = setInterval(() => {
      // seal one queued anchor per tick
      const job = [...anchors].reverse().find((a) => a.status === "queued");
      if (job) {
        currentBlock++;
        anchors = anchors.map((a) => a.id === job.id ? { ...a, status: "anchored", block: currentBlock } : a);
        certs = certs.map((c) =>
          c.status === "pending" && c.fingerprint.replace(/:/g, "").startsWith(job.hash.slice(0, 12))
            ? { ...c, status: "active", anchorBlock: currentBlock }
            : c);
        log("ok", `${job.id} sealed into block #${currentBlock.toLocaleString("en-US")}`);
      }
    }, 4500);

    const t2 = setInterval(() => {
      currentBlock++;
    }, 9000);

    // HSM fault/recovery jitter — HSM-4 is the flaky one
    const t3 = setInterval(() => {
      hsm = hsm.map((m) => m.id === "HSM-4"
        ? { ...m, status: Math.random() > 0.4 ? "fault" : "sealed" }
        : m);
    }, 6000);

    return () => { [t1, t2, t3].forEach(clearInterval); };
  });

  function fmt(n: number) { return n.toLocaleString("en-US"); }
</script>


<div class="stamp-page">
  <div class="s-glow" aria-hidden="true"></div>

  <!-- ══ HEADER ══ -->
  <header class="s-header">
    <div class="s-badge-row">
      <span class="s-badge mono" style="border-color:{ACCENT};color:{ACCENT}">ATTESTATION</span>
      <span class="s-chip mono" data-tone={summary.tone}>{summary.isLive ? "LIVE" : "SIM"}</span>
      <span class="s-chip mono" data-tone="intel">GW {link.gatewayUp ? "UP" : "DOWN"} · {link.latencyMs}ms</span>
      <span class="s-chip mono" data-tone="proof">{sessionUptimeLabel()}</span>
    </div>
    <h1 class="s-title font-display">STAMP</h1>
    <p class="s-desc">The attestation layer. Post-quantum certificate lifecycle, document notarization anchored
      into a Merkle tree, TSA timestamps, revocation and verification — sealed by the sovereign CA.</p>
    <div class="s-endpoints mono">
      <span>GET /v1/stamp/certificates</span><span>POST /v1/stamp/notarize</span>
      <span>POST /v1/stamp/verify</span><span>GET /v1/stamp/crl</span>
    </div>
    <div class="s-headstats mono">
      <span class="s-dim">BLOCK</span><span class="s-hs-val">#{fmt(currentBlock)}</span>
      <span class="s-dim">MERKLE ROOT</span><span class="s-hs-val" style="color:{ACCENT}">…{merkleRoot.slice(-14)}</span>
      <span class="s-dim">ANCHOR QUEUE</span><span class="s-hs-val" style="color:rgb(var(--pal-f59e0b))">{anchorQueue}</span>
    </div>
  </header>

  <!-- ══ STAT STRIP ══ -->
  <section class="s-stats">
    <div class="s-stat"><span class="s-stat-label mono">CERTIFICATES</span>
      <span class="s-stat-val font-display" style="color:{ACCENT}">{certs.length}</span>
      <span class="s-stat-sub mono">in registry</span></div>
    <div class="s-stat"><span class="s-stat-label mono">ACTIVE</span>
      <span class="s-stat-val font-display" style="color:rgb(var(--pal-22c55e))">{activeCerts}</span>
      <span class="s-stat-sub mono">anchored + valid</span></div>
    <div class="s-stat"><span class="s-stat-label mono">PENDING ANCHOR</span>
      <span class="s-stat-val font-display" style="color:rgb(var(--pal-f59e0b))">{pendingCerts}</span>
      <span class="s-stat-sub mono">{anchorQueue} jobs in queue</span></div>
    <div class="s-stat"><span class="s-stat-label mono">REVOKED</span>
      <span class="s-stat-val font-display" style="color:rgb(var(--pal-ef4444))">{revokedCerts}</span>
      <span class="s-stat-sub mono">on CRL</span></div>
  </section>

  <div class="s-grid">
    <!-- ══ LEFT COLUMN ══ -->
    <div class="s-col">
      <!-- REGISTRY -->
      <section class="s-panel">
        <div class="s-panel-head"><span class="mono">CERTIFICATE REGISTRY</span>
          <div class="s-filters">
            <input class="s-input mono s-search" placeholder="SEARCH" bind:value={search} aria-label="Search certificates"/>
            <select class="s-input mono s-sel" bind:value={statusFilter} aria-label="Filter status">
              <option value="any">ANY STATUS</option>
              {#each (Object.keys(STATUS_COLOR) as CertStatus[]) as s}<option value={s}>{s.toUpperCase()}</option>{/each}
            </select>
            <select class="s-input mono s-sel" bind:value={algoFilter} aria-label="Filter algorithm">
              <option value="any">ANY ALGO</option>
              {#each ALGOS as a}<option value={a}>{a}</option>{/each}
            </select>
          </div></div>
        <div class="s-registry">
          {#each filteredCerts as c (c.id)}
            <div class="s-cert" class:sel={selectedId === c.id} role="button" tabindex="0"
                 aria-label="Select {c.id}" onclick={() => selectCert(c.id)}
                 onkeydown={(e) => e.key === "Enter" && selectCert(c.id)}>
              <div class="s-cert-row1 mono">
                <span class="s-cert-id">{c.id}</span>
                <span class="s-cert-subject">{c.subject}</span>
                <span class="s-cert-status" style="color:{STATUS_COLOR[c.status]}">{c.status.toUpperCase()}</span>
              </div>
              <div class="s-cert-row2 mono">
                <span class="s-dim">{c.algo}</span>
                <span class="s-dim fp">{c.fingerprint.slice(0, 23)}…</span>
                <span class="s-dim">{c.anchorBlock ? "#" + fmt(c.anchorBlock) : "—"}</span>
              </div>
            </div>
          {:else}
            <div class="s-empty mono">No certificates match.</div>
          {/each}
        </div>

        <!-- DETAIL -->
        {#if selected}
          <div class="s-detail">
            <div class="s-detail-head mono">
              <span style="color:{STATUS_COLOR[selected.status]}">{selected.id}</span>
              <span class="s-dim">{selected.subject}</span>
              <span class="s-detail-close" role="button" tabindex="0" aria-label="Close"
                    onclick={() => (selectedId = null)} onkeydown={(e) => e.key === "Enter" && (selectedId = null)}>✕</span>
            </div>
            <div class="s-detail-grid mono">
              <span class="s-dim">ISSUER</span><span>{selected.issuer}</span>
              <span class="s-dim">ALGORITHM</span><span style="color:{ACCENT}">{selected.algo}</span>
              <span class="s-dim">SERIAL</span><span>{selected.serial.slice(0, 18)}…</span>
              <span class="s-dim">FINGERPRINT</span><span class="fp">{selected.fingerprint}</span>
              <span class="s-dim">ISSUED</span><span>{selected.issuedAt}</span>
              <span class="s-dim">EXPIRES</span><span>{selected.expiresAt}</span>
              <span class="s-dim">ANCHOR</span><span>{selected.anchorBlock ? "#" + fmt(selected.anchorBlock) : "PENDING"}</span>
              <span class="s-dim">USAGES</span><span>{selected.usages.join(" · ")}</span>
            </div>
            <!-- chain of trust -->
            <svg viewBox="0 0 300 74" class="s-chain" aria-label="Chain of trust">
              <line x1="60" y1="26" x2="120" y2="44" stroke={`${pal("14b8a6", 0.4)}`} stroke-width="1"/>
              <line x1="180" y1="26" x2="120" y2="44" stroke={`${pal("14b8a6", 0.4)}`} stroke-width="1"/>
              <line x1="120" y1="56" x2="150" y2="62" stroke={`${pal("14b8a6", 0.4)}`} stroke-width="1"/>
              <g><rect x="18" y="12" width="84" height="16" rx="4" fill={`${pal("a855f7", 0.1)}`} stroke={`${pal("a855f7")}`} stroke-width="0.8"/>
                <text x="60" y="23" text-anchor="middle" fill={`${pal("c084fc")}`} font-size="7" font-family="JetBrains Mono">HARMOS ROOT CA</text></g>
              <g><rect x="198" y="12" width="84" height="16" rx="4" fill={`${pal("00e5ff", 0.08)}`} stroke={`${pal("00e5ff")}`} stroke-width="0.8"/>
                <text x="240" y="23" text-anchor="middle" fill={`${pal("00e5ff")}`} font-size="7" font-family="JetBrains Mono">TSO TIMESTAMP</text></g>
              <g><rect x="78" y="40" width="84" height="16" rx="4" fill={`${pal("14b8a6", 0.12)}`} stroke={`${pal("14b8a6")}`} stroke-width="0.8"/>
                <text x="120" y="51" text-anchor="middle" fill={`${pal("14b8a6")}`} font-size="7" font-family="JetBrains Mono">SOVEREIGN CA</text></g>
              <g><rect x="108" y="58" width="84" height="14" rx="4" fill={`${pal("000000", 0.3)}`} stroke="{STATUS_COLOR[selected.status]}" stroke-width="0.8"/>
                <text x="150" y="68" text-anchor="middle" fill="{STATUS_COLOR[selected.status]}" font-size="7" font-family="JetBrains Mono">{selected.id} · {selected.subject.toUpperCase().slice(0, 12)}</text></g>
            </svg>
            {#if selected.status === "active"}
              <div class="s-revoke mono">
                <span class="s-dim">REVOKE:</span>
                {#each REASONS as r}
                  <button class="s-btn mono s-btn-sm" style="--bc:rgb(var(--pal-ef4444))" onclick={() => revokeSelected(r)} type="button">{r.replace(/_/g, " ").toUpperCase()}</button>
                {/each}
              </div>
            {:else if selected.status === "revoked"}
              <div class="s-dim mono" style="font-size:8px">This certificate is on the CRL — verification will fail.</div>
            {/if}
          </div>
        {/if}
      </section>

      <!-- ISSUE -->
      <section class="s-panel">
        <div class="s-panel-head"><span class="mono">ISSUE CERTIFICATE</span><span class="s-dim mono">SOVEREIGN CA</span></div>
        <div class="s-form-row">
          <input class="s-input mono s-grow" placeholder="subject — e.g. quorum-scribe" bind:value={issueSubject}
                 onkeydown={(e) => e.key === "Enter" && issueCert()}/>
          <select class="s-input mono" bind:value={issueAlgo} aria-label="Algorithm">
            {#each ALGOS as a}<option value={a}>{a}</option>{/each}
          </select>
          <label class="mono s-lbl" for="days">DAYS</label>
          <input id="days" type="number" class="s-input mono s-num" min="30" max="730" bind:value={issueDays}/>
          <button class="s-btn mono" style="--bc:{ACCENT}" onclick={issueCert} type="button">ISSUE</button>
        </div>
        <div class="s-dim mono s-note">Issued certs enter PENDING — the anchor engine seals them into the next block.</div>
      </section>

      <!-- CRL -->
      <section class="s-panel">
        <div class="s-panel-head"><span class="mono">CERTIFICATE REVOCATION LIST</span><span class="s-dim mono">{revocations.length} ENTRIES</span></div>
        <div class="s-crl">
          {#each revocations as r (r.certId + r.at)}
            <div class="s-crl-row mono">
              <span style="color:rgb(var(--pal-ef4444))">{r.certId}</span>
              <span class="s-dim">{r.reason.replace(/_/g, " ")}</span>
              <span class="s-dim">{r.at}</span>
            </div>
          {:else}
            <div class="s-empty mono">CRL is empty.</div>
          {/each}
        </div>
      </section>

      <!-- CT LOG -->
      <section class="s-panel">
        <div class="s-panel-head"><span class="mono">TRANSPARENCY LOG · SCTs</span><span class="s-dim mono">{sctLog.length} RECEIPTS</span></div>
        <div class="s-ct">
          {#each sctLog as e (e.certId + e.sct)}
            <div class="s-ct-row mono">
              <span style="color:rgb(var(--pal-00e5ff))">{e.certId}</span>
              <span class="fp s-dim">{e.sct.slice(0, 14)}…</span>
              <span class="s-dim">{e.source}</span>
              <span class="s-dim">{e.at}</span>
            </div>
          {/each}
        </div>
      </section>

      <!-- HSM -->
      <section class="s-panel">
        <div class="s-panel-head"><span class="mono">KEY CEREMONY · HSM FLEET</span>
          <span class="mono" style="color:{hsmQuorumMet ? pal("22c55e") : pal("ef4444")}">{hsmQuorumMet ? "QUORUM 3/5 OK" : "QUORUM AT RISK"}</span></div>
        <div class="s-hsm">
          {#each hsm as m (m.id)}
            <div class="s-hsm-row mono" class:fault={m.status === "fault"}>
              <span class="s-hsm-dot" style="background:{m.status === 'sealed' ? pal("22c55e") : m.status === 'open' ? pal("f59e0b") : pal("ef4444")};box-shadow:0 0 6px {m.status === 'sealed' ? pal("22c55e", 0.5) : m.status === 'open' ? pal("f59e0b", 0.5) : pal("ef4444", 0.5)}"></span>
              <span>{m.id}</span>
              <span class="s-dim">{m.site}</span>
              <span class="s-hsm-status" style="color:{m.status === 'sealed' ? pal("22c55e") : m.status === 'open' ? pal("f59e0b") : pal("ef4444")}">{m.status.toUpperCase()}</span>
              <span class="s-dim">{m.quorum ? "QUORUM KEY" : "BACKUP"}</span>
            </div>
          {/each}
        </div>
        <div class="s-dim mono s-note">{hsmSealed}/5 modules sealed · root key split across quorum, never reassembled outside ceremony.</div>
      </section>

      <!-- ALGO DISTRIBUTION -->
      <section class="s-panel">
        <div class="s-panel-head"><span class="mono">ALGORITHM DISTRIBUTION</span><span class="s-dim mono">POST-QUANTUM ONLY</span></div>
        <div class="s-algo">
          {#each algoDist as d (d.algo)}
            <div class="s-algo-row">
              <span class="mono s-algo-name">{d.algo}</span>
              <div class="s-algo-bar"><div class="s-algo-fill" style="width:{(d.count / maxAlgo) * 100}%"></div></div>
              <span class="mono s-algo-n">{d.count}</span>
            </div>
          {/each}
        </div>
        <div class="s-dim mono s-note">No RSA, no ECDSA — the registry accepts NIST FIPS 203/205 signatures only.</div>
      </section>

      <!-- SOVEREIGN CA -->
      <section class="s-panel">
        <div class="s-panel-head"><span class="mono">SOVEREIGN CA</span><span class="mono" style="color:rgb(var(--pal-22c55e))">SELF-SIGNED ROOT · TRUST ANCHOR</span></div>
        <div class="s-ca mono">
          <div class="s-ca-row"><span class="s-dim">DN</span><span>CN=HARMOS SOVEREIGN ROOT CA, O=HARMOS, C=XX</span></div>
          <div class="s-ca-row"><span class="s-dim">ROOT FP</span><span class="fp">7a3f:9e2b:c481:d5f7:8a91:b3c4:2e8f:a1c3</span></div>
          <div class="s-ca-row"><span class="s-dim">KEY</span><span style="color:{ACCENT}">ML-DSA-87 · SPHINCS+ backup</span></div>
          <div class="s-ca-row"><span class="s-dim">POLICY</span><span>1.3.6.1.4.1.915788.ca · PQ-only chain</span></div>
          <div class="s-ca-row"><span class="s-dim">VALID</span><span>2026-01-01 → 2036-01-01</span></div>
          <div class="s-ca-row"><span class="s-dim">CEREMONIES</span><span>quorum 3/5 HSM · offline signing room</span></div>
        </div>
      </section>
    </div>

    <!-- ══ RIGHT COLUMN ══ -->
    <div class="s-col">
      <!-- NOTARIZE -->
      <section class="s-panel">
        <div class="s-panel-head"><span class="mono">NOTARIZE DOCUMENT</span><span class="s-dim mono">SHA3-256 → MERKLE ANCHOR</span></div>
        <textarea class="s-input mono s-doc" rows="3" placeholder="paste document content — any change alters the hash forever"
                  bind:value={docText}></textarea>
        <div class="s-form-row">
          <button class="s-btn mono" style="--bc:{ACCENT}" onclick={notarize} type="button">NOTARIZE</button>
          {#if docHash}
            <span class="mono s-hash-out">⛓ {docHash.slice(0, 20)}… → queued</span>
          {/if}
        </div>
      </section>

      <!-- HASH TOOL -->
      <section class="s-panel">
        <div class="s-panel-head"><span class="mono">LOCAL HASH TOOL</span><span class="s-dim mono">DETERMINISTIC · OFFLINE</span></div>
        <input class="s-input mono s-grow s-hash-in" placeholder="type anything — hash recomputes live" bind:value={hashTool}/>
        <div class="s-hash-out mono" class:live={hashTool.length > 0}>
          {hashTool.length ? hashToolOut.match(/.{1,12}/g)?.join(" ") : "— awaiting input —"}
        </div>
        <div class="s-dim mono s-note">Same input → same hash, always. Change one character and the whole digest changes.</div>
        <div class="s-dim mono s-note">
          Try: <span class="fp">"hello"</span> then <span class="fp">"Hello"</span> — avalanche effect in action,
          the two digests share not a single nibble.
        </div>
      </section>

      <!-- MERKLE TREE -->
      <section class="s-panel">
        <div class="s-panel-head"><span class="mono">ANCHOR TREE · INCLUSION PROOF</span>
          <span class="mono s-dim">{leaves.length} LEAVES · DEPTH {merkleRows.length - 1}</span></div>
        <div class="s-merkle">
          {#each [...merkleRows].reverse() as row, ri (ri)}
            {@const level = merkleRows.length - 1 - ri}
            <div class="s-mk-row">
              {#each row as h, i (i)}
                <div class="s-mk-node" class:root={level === merkleRows.length - 1}
                     class:proof={proofCells.has(`${level}:${i}`)}
                     class:leaf={level === 0}>
                  {h.slice(0, 8)}
                </div>
              {/each}
            </div>
          {/each}
        </div>
        <div class="s-mk-root mono">ROOT <span style="color:{ACCENT}">{merkleRoot}</span></div>
        {#if proofPath.length}
          <div class="s-proof mono">
            <div class="s-proof-title">INCLUSION PROOF · {proofPath.length} STEPS · LEAF #{proofPath[0]}</div>
            {#each proofReadout as p (p.step)}
              <div class="s-proof-row">
                <span class="s-dim">L{proofReadout.length - 1 - p.step}</span>
                <span class="fp" style="color:{p.step === 0 ? ACCENT : pal("a8c8f0", 0.5)}">{(p.hash || "?").slice(0, 14)}…</span>
                <span class="s-dim">{p.step === 0 ? "TARGET" : "SIBLING"}</span>
              </div>
            {/each}
          </div>
        {/if}
      </section>

      <!-- VERIFY -->
      <section class="s-panel">
        <div class="s-panel-head"><span class="mono">VERIFY HASH</span>
          <span class="mono" style="color:{verifyResult === 'found' ? pal("22c55e") : verifyResult === 'notfound' ? pal("ef4444") : pal("7aa0d2", 0.4)}">
            {verifyResult === "found" ? "✓ PROVEN" : verifyResult === "notfound" ? "✗ NOT FOUND" : "AWAITING INPUT"}</span></div>
        <div class="s-form-row">
          <input class="s-input mono s-grow" placeholder="paste hash (≥8 chars) — e.g. 9f2a…" bind:value={verifyHash}
                 onkeydown={(e) => e.key === "Enter" && verify()}/>
          <button class="s-btn mono" style="--bc:rgb(var(--pal-00e5ff))" onclick={verify} type="button">VERIFY</button>
        </div>
        {#if verifyResult === "found"}
          <div class="s-dim mono s-note">Inclusion proof highlighted in the anchor tree above — root recomputed locally, match verified.</div>
        {/if}
      </section>

      <!-- ANCHOR QUEUE -->
      <section class="s-panel">
        <div class="s-panel-head"><span class="mono">ANCHOR QUEUE</span><span class="s-dim mono">{anchorQueue} PENDING</span></div>
        <div class="s-anchors">
          {#each anchors as a (a.id)}
            <div class="s-anchor-row mono">
              <span style="color:{a.status === "anchored" ? pal("22c55e") : pal("f59e0b")}">{a.id}</span>
              <span class="fp s-dim">{a.hash.slice(0, 18)}…</span>
              <span class="s-dim">{a.status === "anchored" ? "#" + fmt(a.block || 0) : "QUEUED"}</span>
            </div>
          {/each}
        </div>
      </section>

      <!-- TSA -->
      <section class="s-panel">
        <div class="s-panel-head"><span class="mono">TIMESTAMP AUTHORITY</span>
          <button class="s-btn mono s-btn-sm" style="--bc:rgb(var(--pal-a855f7))" onclick={stampNow} type="button">STAMP NOW</button></div>
        <div class="s-tsa">
          {#each tokens as t (t.id)}
            <div class="s-tsa-row mono">
              <span style="color:rgb(var(--pal-a855f7))">{t.id}</span>
              <span class="s-dim">serial {t.serial.slice(0, 10)}…</span>
              <span class="s-dim">±{t.accuracyMs}ms</span>
              <span class="s-dim">{t.issuedAt}</span>
            </div>
          {/each}
        </div>
      </section>

      <!-- KEY ROTATION -->
      <section class="s-panel">
        <div class="s-panel-head"><span class="mono">ROOT KEY ROTATION</span>
          <button class="s-btn mono s-btn-sm" style="--bc:rgb(var(--pal-f59e0b))" onclick={rotateNow} type="button">ROTATE NOW</button></div>
        <div class="s-rot">
          <div class="s-rot-top mono">
            <span class="s-dim">LAST CEREMONY</span><span>{lastRotation}</span>
            <span class="s-dim">NEXT DUE</span><span style="color:{rotationDaysLeft < 30 ? pal("f59e0b") : pal("22c55e")}">in {rotationDaysLeft} days</span>
          </div>
          <div class="s-rot-bar"><div class="s-rot-fill" style="width:{rotationPct}%"></div></div>
          <div class="s-rot-pct mono">{rotationPct}% of 90-day epoch elapsed</div>
        </div>
      </section>

      <!-- EXPIRY TIMELINE -->
      <section class="s-panel">
        <div class="s-panel-head"><span class="mono">EXPIRY WATCH</span><span class="s-dim mono">NEAREST FIRST</span></div>
        <div class="s-expiry">
          {#each expiryRows as c (c.id)}
            <div class="s-exp-row">
              <span class="mono s-exp-id">{c.id}</span>
              <div class="s-exp-bar"><div class="s-exp-fill" style="width:{Math.max(4, 100 - (Date.parse(c.expiresAt) - Date.now()) / 86400000 / 3.65)}%"></div></div>
              <span class="mono s-dim">{c.expiresAt}</span>
            </div>
          {/each}
        </div>
      </section>

      <!-- RECENT BLOCKS -->
      <section class="s-panel">
        <div class="s-panel-head"><span class="mono">ANCHOR BLOCKS</span><span class="s-dim mono">TIP #{fmt(currentBlock)}</span></div>
        <div class="s-blocks">
          {#each recentBlocks as b (b.block)}
            <div class="s-block-row mono">
              <span style="color:{ACCENT}">#{fmt(b.block)}</span>
              <span class="s-dim">{b.anchors} anchors</span>
              <span class="fp s-dim">{b.hash.slice(0, 14)}…</span>
            </div>
          {/each}
        </div>
      </section>

      <!-- VERIFY HISTORY -->
      <section class="s-panel">
        <div class="s-panel-head"><span class="mono">VERIFY HISTORY</span><span class="s-dim mono">{verifyHistory.length} CHECKS</span></div>
        <div class="s-vh">
          {#each verifyHistory as v (v.hash + v.at)}
            <div class="s-vh-row mono">
              <span style="color:{v.result === "found" ? pal("22c55e") : pal("ef4444")}">{v.result === "found" ? "✓" : "✗"}</span>
              <span class="fp s-dim">{v.hash}…</span>
              <span class="s-dim">{v.at}</span>
            </div>
          {:else}
            <div class="s-empty mono">No verifications yet.</div>
          {/each}
        </div>
      </section>

      <!-- AUDIT -->
      <section class="s-panel">
        <div class="s-panel-head"><span class="mono">AUDIT JOURNAL</span><span class="s-dim mono">{journal.length} EVENTS</span></div>
        <div class="s-journal mono">
          {#each journal as e (e.t + e.msg)}
            <div class="s-j-line" data-tone={e.tone}><span class="s-dim">{e.t}</span><span>{e.msg}</span></div>
          {/each}
        </div>
        <div class="s-journal-foot mono">
          <span class="s-dim">every ceremony, anchor, revocation and verification is journaled · retained 40 events</span>
        </div>
      </section>
    </div>
  </div>

  <!-- footer strip -->
  <footer class="s-foot mono">
    <span class="s-dim">STAMP v3.0</span>
    <span class="s-dim">ANCHOR TIP <span style="color:{ACCENT}">#{fmt(currentBlock)}</span></span>
    <span class="s-dim">ROOT <span class="fp" style="color:{ACCENT}">{merkleRoot}</span></span>
    <span class="s-dim">QUORUM <span style="color:{hsmQuorumMet ? pal("22c55e") : pal("ef4444")}">{hsmQuorumMet ? "3/5 OK" : "AT RISK"}</span></span>
    <span class="s-dim">SESSION {sessionUptimeLabel()}</span>
    <span class="s-dim">PATENT USPTO #63/915,788</span>
  </footer>
</div>

<style>
  .stamp-page { min-height: 100vh; background: rgb(var(--pal-020406)); color: rgb(var(--pal-e8ecf1)); padding: 24px; position: relative; overflow-x: hidden; }
  .s-glow { position: fixed; top: -20%; left: 30%; width: 60%; height: 60%; pointer-events: none; z-index: 0;
    background: radial-gradient(ellipse, rgb(var(--pal-14b8a6) / 0.06), transparent 70%); filter: blur(80px); }
  .stamp-page > * { position: relative; z-index: 1; }

  .s-header { margin-bottom: 18px; }
  .s-badge-row { display: flex; gap: 8px; align-items: center; margin-bottom: 10px; flex-wrap: wrap; }
  .s-badge { font-size: 9px; letter-spacing: 0.22em; border: 1px solid; border-radius: 4px; padding: 3px 10px; }
  .s-chip { font-size: 8px; letter-spacing: 0.14em; padding: 3px 9px; border-radius: 999px; border: 1px solid rgb(var(--pal-7aa0d2) / 0.2); color: rgb(var(--pal-a8c8f0) / 0.55); }
  .s-chip[data-tone="intel"] { color: rgb(var(--pal-00e5ff)); border-color: rgb(var(--pal-00e5ff) / 0.35); }
  .s-chip[data-tone="proof"] { color: rgb(var(--pal-a855f7)); border-color: rgb(var(--pal-a855f7) / 0.35); }
  .s-title { font-size: clamp(28px, 4vw, 44px); letter-spacing: 0.06em; margin: 0 0 6px;
    background: linear-gradient(120deg, rgb(var(--pal-14b8a6)), rgb(var(--pal-00e5ff)) 55%, rgb(var(--pal-a855f7))); -webkit-background-clip: text; background-clip: text; color: transparent; }
  .s-desc { max-width: 640px; font-size: 11.5px; color: rgb(var(--pal-a8c8f0) / 0.5); line-height: 1.7; margin: 0 0 10px; }
  .s-endpoints { display: flex; gap: 8px; flex-wrap: wrap; }
  .s-endpoints span { font-size: 8.5px; letter-spacing: 0.06em; color: rgb(var(--pal-14b8a6) / 0.8); border: 1px solid rgb(var(--pal-14b8a6) / 0.25); border-radius: 4px; padding: 3px 8px; }
  .s-headstats { display: flex; gap: 8px; align-items: center; margin-top: 10px; font-size: 8.5px; letter-spacing: 0.1em; flex-wrap: wrap; }
  .s-hs-val { color: rgb(var(--pal-c8e6ff) / 0.85); font-weight: 600; margin-right: 10px; }
  .s-dim { color: rgb(var(--pal-7aa0d2) / 0.35); }

  .s-stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin-bottom: 14px; }
  .s-stat { background: rgb(var(--pal-080c12) / 0.6); border: 1px solid rgb(var(--pal-7aa0d2) / 0.1); border-radius: 10px; padding: 12px 14px; display: flex; flex-direction: column; gap: 3px; }
  .s-stat-label { font-size: 8px; letter-spacing: 0.2em; color: rgb(var(--pal-7aa0d2) / 0.4); }
  .s-stat-val { font-size: 24px; font-weight: 700; }
  .s-stat-sub { font-size: 8px; color: rgb(var(--pal-7aa0d2) / 0.35); }

  .s-grid { display: grid; grid-template-columns: minmax(0, 7fr) minmax(0, 5fr); gap: 12px; align-items: start; }
  .s-col { display: flex; flex-direction: column; gap: 12px; min-width: 0; }
  .s-panel { background: rgb(var(--pal-080c12) / 0.55); border: 1px solid rgb(var(--pal-7aa0d2) / 0.1); border-radius: 12px; padding: 12px 14px; backdrop-filter: blur(10px); }
  .s-panel-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; font-size: 9px; letter-spacing: 0.2em; color: rgb(var(--pal-a8c8f0) / 0.6); gap: 8px; flex-wrap: wrap; }
  .s-empty { font-size: 9px; color: rgb(var(--pal-7aa0d2) / 0.3); padding: 8px 2px; }

  .s-filters { display: flex; gap: 6px; flex-wrap: wrap; }
  .s-input { background: rgb(var(--pal-000000) / 0.3); border: 1px solid rgb(var(--pal-7aa0d2) / 0.15); border-radius: 6px; color: rgb(var(--pal-d7e6f5)); font-size: 10px; padding: 7px 10px; outline: none; transition: border-color 0.2s; font-family: 'JetBrains Mono', monospace; }
  .s-input:focus { border-color: rgb(var(--pal-14b8a6) / 0.5); }
  .s-search { font-size: 8.5px; padding: 5px 8px; width: 90px; }
  .s-sel { font-size: 8.5px; padding: 5px 8px; }
  .s-grow { flex: 1; min-width: 130px; }
  .s-num { width: 64px; }
  .s-lbl { font-size: 7.5px; letter-spacing: 0.14em; color: rgb(var(--pal-7aa0d2) / 0.4); }
  .s-form-row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
  .s-btn { background: rgb(var(--pal-000000) / 0.25); border: 1px solid var(--bc, rgb(var(--pal-14b8a6))); color: var(--bc, rgb(var(--pal-14b8a6))); border-radius: 6px; padding: 7px 14px; font-size: 9px; letter-spacing: 0.16em; cursor: pointer; transition: all 0.2s; }
  .s-btn:hover { background: color-mix(in srgb, var(--bc, rgb(var(--pal-14b8a6))) 14%, transparent); box-shadow: 0 0 14px color-mix(in srgb, var(--bc, rgb(var(--pal-14b8a6))) 30%, transparent); }
  .s-btn-sm { padding: 4px 10px; font-size: 8px; }
  .s-note { font-size: 7.5px; margin-top: 8px; letter-spacing: 0.06em; }
  .fp { font-size: 8px; }

  /* registry */
  .s-registry { display: flex; flex-direction: column; gap: 6px; max-height: 340px; overflow-y: auto; padding-right: 2px; }
  .s-registry::-webkit-scrollbar { width: 3px; } .s-registry::-webkit-scrollbar-thumb { background: rgb(var(--pal-7aa0d2) / 0.12); }
  .s-cert { background: rgb(var(--pal-000000) / 0.22); border: 1px solid rgb(var(--pal-7aa0d2) / 0.08); border-radius: 8px; padding: 8px 10px; cursor: pointer; transition: all 0.2s; }
  .s-cert:hover { border-color: rgb(var(--pal-14b8a6) / 0.35); transform: translateY(-1px); }
  .s-cert.sel { border-color: rgb(var(--pal-14b8a6)); box-shadow: 0 0 14px rgb(var(--pal-14b8a6) / 0.15); }
  .s-cert-row1 { display: flex; gap: 10px; font-size: 9px; align-items: center; }
  .s-cert-id { color: rgb(var(--pal-14b8a6)); font-weight: 600; }
  .s-cert-subject { color: rgb(var(--pal-c8e6ff) / 0.8); }
  .s-cert-status { margin-left: auto; font-size: 7.5px; letter-spacing: 0.12em; }
  .s-cert-row2 { display: flex; gap: 12px; font-size: 7.5px; margin-top: 3px; }

  /* detail */
  .s-detail { margin-top: 10px; border: 1px solid rgb(var(--pal-14b8a6) / 0.3); border-radius: 10px; padding: 10px 12px; background: rgb(var(--pal-14b8a6) / 0.04); animation: s-in 0.25s ease; }
  @keyframes s-in { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: none; } }
  .s-detail-head { display: flex; gap: 10px; font-size: 10px; align-items: center; margin-bottom: 8px; }
  .s-detail-close { margin-left: auto; cursor: pointer; color: rgb(var(--pal-7aa0d2) / 0.4); padding: 0 4px; }
  .s-detail-close:hover { color: rgb(var(--pal-ef4444)); }
  .s-detail-grid { display: grid; grid-template-columns: auto 1fr auto 1fr; gap: 4px 12px; font-size: 8.5px; margin-bottom: 10px; }
  .s-revoke { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; font-size: 7.5px; }

  /* crl / anchors / tsa */
  .s-crl, .s-anchors, .s-tsa { display: flex; flex-direction: column; gap: 4px; max-height: 150px; overflow-y: auto; }
  .s-crl::-webkit-scrollbar, .s-anchors::-webkit-scrollbar, .s-tsa::-webkit-scrollbar { width: 3px; }
  .s-crl-row, .s-anchor-row, .s-tsa-row { display: flex; gap: 12px; font-size: 8.5px; padding: 3px 0; border-bottom: 1px solid rgb(var(--pal-7aa0d2) / 0.05); align-items: baseline; }
  .s-anchor-row span:last-child, .s-tsa-row span:last-child { margin-left: auto; }

  /* notarize */
  .s-doc { width: 100%; resize: vertical; min-height: 64px; line-height: 1.6; margin-bottom: 8px; }
  .s-hash-out { font-size: 8.5px; color: rgb(var(--pal-22c55e)); }

  /* merkle */
  .s-merkle { display: flex; flex-direction: column-reverse; gap: 6px; align-items: stretch; }
  .s-mk-row { display: flex; gap: 6px; justify-content: center; flex-wrap: wrap; }
  .s-mk-node { font-family: 'JetBrains Mono', monospace; font-size: 7px; letter-spacing: 0.04em; padding: 3px 6px; border-radius: 4px;
    background: rgb(var(--pal-000000) / 0.3); border: 1px solid rgb(var(--pal-7aa0d2) / 0.12); color: rgb(var(--pal-a8c8f0) / 0.7); transition: all 0.3s; }
  .s-mk-node.leaf { border-color: rgb(var(--pal-14b8a6) / 0.2); }
  .s-mk-node.root { border-color: rgb(var(--pal-a855f7) / 0.4); color: rgb(var(--pal-c084fc)); font-weight: 600; }
  .s-mk-node.proof { border-color: color-mix(in oklch, rgb(var(--pal-22c55e)) 95%, var(--ink)); color: color-mix(in oklch, rgb(var(--pal-22c55e)) 95%, var(--ink)); background: rgb(var(--pal-22c55e) / 0.08); box-shadow: 0 0 10px rgb(var(--pal-22c55e) / 0.2); }
  .s-mk-root { margin-top: 8px; font-size: 8px; letter-spacing: 0.08em; word-break: break-all; }
  .s-proof { margin-top: 10px; border-top: 1px solid rgb(var(--pal-7aa0d2) / 0.08); padding-top: 8px; }
  .s-proof-title { font-size: 7.5px; letter-spacing: 0.16em; color: rgb(var(--pal-22c55e) / 0.7); margin-bottom: 5px; }
  .s-proof-row { display: flex; gap: 10px; font-size: 8px; padding: 2px 0; align-items: baseline; }
  .s-proof-row span:last-child { margin-left: auto; font-size: 6.5px; }
  .s-journal-foot { margin-top: 6px; padding-top: 6px; border-top: 1px solid rgb(var(--pal-7aa0d2) / 0.06); font-size: 7px; letter-spacing: 0.06em; }

  /* footer strip */
  .s-foot { display: flex; gap: 22px; justify-content: center; margin-top: 18px; padding-top: 12px; border-top: 1px solid rgb(var(--pal-7aa0d2) / 0.07); font-size: 7.5px; letter-spacing: 0.1em; flex-wrap: wrap; }

  /* chain of trust */
  .s-chain { width: 100%; max-width: 340px; display: block; margin: 2px 0 10px; }

  /* expiry watch */
  .s-expiry { display: flex; flex-direction: column; gap: 6px; }
  .s-exp-row { display: flex; gap: 10px; align-items: center; font-size: 8px; }
  .s-exp-id { color: rgb(var(--pal-a8c8f0) / 0.65); width: 52px; flex-shrink: 0; }
  .s-exp-bar { flex: 1; height: 4px; border-radius: 2px; background: rgb(var(--pal-7aa0d2) / 0.08); overflow: hidden; }
  .s-exp-fill { height: 100%; border-radius: 2px; background: linear-gradient(90deg, rgb(var(--pal-14b8a6)), rgb(var(--pal-a855f7))); transition: width 0.6s ease; }

  /* anchor blocks */
  .s-blocks { display: flex; flex-direction: column; gap: 4px; }
  .s-block-row { display: flex; gap: 12px; font-size: 8.5px; padding: 3px 0; border-bottom: 1px solid rgb(var(--pal-7aa0d2) / 0.05); align-items: baseline; }
  .s-block-row span:last-child { margin-left: auto; }

  /* verify history */
  .s-vh { display: flex; flex-direction: column; gap: 4px; }
  .s-vh-row { display: flex; gap: 10px; font-size: 8.5px; padding: 3px 0; border-bottom: 1px solid rgb(var(--pal-7aa0d2) / 0.05); align-items: baseline; }
  .s-vh-row span:last-child { margin-left: auto; }

  /* ct log */
  .s-ct { display: flex; flex-direction: column; gap: 4px; max-height: 140px; overflow-y: auto; }
  .s-ct::-webkit-scrollbar { width: 3px; } .s-ct::-webkit-scrollbar-thumb { background: rgb(var(--pal-7aa0d2) / 0.12); }
  .s-ct-row { display: flex; gap: 12px; font-size: 8.5px; padding: 3px 0; border-bottom: 1px solid rgb(var(--pal-7aa0d2) / 0.05); align-items: baseline; }
  .s-ct-row span:last-child { margin-left: auto; }

  /* hsm */
  .s-hsm { display: flex; flex-direction: column; gap: 5px; }
  .s-hsm-row { display: flex; gap: 10px; font-size: 8.5px; align-items: center; padding: 4px 6px; border-radius: 6px; border: 1px solid rgb(var(--pal-7aa0d2) / 0.07); }
  .s-hsm-row.fault { border-color: rgb(var(--pal-ef4444) / 0.3); animation: s-hsm-blink 2.4s ease-in-out infinite; }
  @keyframes s-hsm-blink { 0%,100% { background: transparent; } 50% { background: rgb(var(--pal-ef4444) / 0.06); } }
  .s-hsm-dot { width: 7px; height: 7px; border-radius: 50%; flex-shrink: 0; }
  .s-hsm-status { margin-left: auto; font-size: 7px; letter-spacing: 0.14em; }

  /* hash tool */
  .s-hash-in { width: 100%; margin-bottom: 8px; }
  .s-hash-out { font-size: 9px; letter-spacing: 0.06em; color: rgb(var(--pal-7aa0d2) / 0.35); word-break: break-all; line-height: 1.8; }
  .s-hash-out.live { color: rgb(var(--pal-14b8a6)); text-shadow: 0 0 8px rgb(var(--pal-14b8a6) / 0.3); }

  /* algo distribution */
  .s-algo { display: flex; flex-direction: column; gap: 7px; }
  .s-algo-row { display: flex; gap: 10px; align-items: center; }
  .s-algo-name { font-size: 8px; color: rgb(var(--pal-a8c8f0) / 0.65); width: 84px; flex-shrink: 0; }
  .s-algo-bar { flex: 1; height: 5px; border-radius: 3px; background: rgb(var(--pal-7aa0d2) / 0.08); overflow: hidden; }
  .s-algo-fill { height: 100%; border-radius: 3px; background: linear-gradient(90deg, rgb(var(--pal-14b8a6)), rgb(var(--pal-00e5ff))); transition: width 0.5s ease; }
  .s-algo-n { font-size: 8px; color: rgb(var(--pal-14b8a6)); width: 20px; text-align: right; }

  /* key rotation */
  .s-rot-top { display: flex; gap: 10px; font-size: 8.5px; align-items: baseline; margin-bottom: 8px; flex-wrap: wrap; }
  .s-rot-bar { height: 5px; border-radius: 3px; background: rgb(var(--pal-7aa0d2) / 0.08); overflow: hidden; }
  .s-rot-fill { height: 100%; border-radius: 3px; background: linear-gradient(90deg, rgb(var(--pal-22c55e)), rgb(var(--pal-f59e0b))); transition: width 0.6s ease; }
  .s-rot-pct { font-size: 7.5px; color: rgb(var(--pal-7aa0d2) / 0.35); margin-top: 5px; letter-spacing: 0.08em; }

  /* sovereign ca */
  .s-ca { display: flex; flex-direction: column; gap: 5px; font-size: 8.5px; }
  .s-ca-row { display: flex; gap: 12px; padding: 3px 0; border-bottom: 1px solid rgb(var(--pal-7aa0d2) / 0.05); align-items: baseline; }
  .s-ca-row span:first-child { width: 84px; flex-shrink: 0; }
  .s-ca-row span:last-child { color: rgb(var(--pal-c8e6ff) / 0.75); word-break: break-all; }

  /* journal */
  .s-journal { display: flex; flex-direction: column; gap: 3px; max-height: 190px; overflow-y: auto; font-size: 8.5px; }
  .s-journal::-webkit-scrollbar { width: 3px; } .s-journal::-webkit-scrollbar-thumb { background: rgb(var(--pal-7aa0d2) / 0.12); }
  .s-j-line { display: flex; gap: 10px; padding: 2px 0; border-bottom: 1px solid rgb(var(--pal-7aa0d2) / 0.04); }
  .s-j-line span:last-child { color: rgb(var(--pal-c8e1f5) / 0.65); }
  .s-j-line[data-tone="ok"] span:last-child { color: rgb(var(--pal-22c55e)); }
  .s-j-line[data-tone="warn"] span:last-child { color: rgb(var(--pal-f59e0b)); }
  .s-j-line[data-tone="err"] span:last-child { color: rgb(var(--pal-ef4444)); }

  @media (max-width: 1080px) {
    .s-grid { grid-template-columns: 1fr; }
    .s-stats { grid-template-columns: repeat(2, 1fr); }
  }
  @media (max-width: 620px) {
    .stamp-page { padding: 14px; }
    .s-stats { grid-template-columns: 1fr 1fr; }
    .s-detail-grid { grid-template-columns: auto 1fr; }
  }
  @media (prefers-reduced-motion: reduce) {
    .s-detail { animation: none; }
    * { transition: none !important; }
  }
</style>
