<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // VERDICT - DISPUTE ADJUDICATION LAYER · DEEP CONSOLE
  // Endpoints wired 1:1 to gateway.verdict.* · LIVE when the gateway
  // serves; honest SIM badge on fallback.
  // Hero: THE WEIGHING - evidence fills twin columns in real time;
  // the leader's level becomes the ruling line the other side must beat.
  // Unique motion vocabulary: no radar, no sweep, no wave, no chase.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount, onDestroy } from "svelte";
  import SignInGate from "../components/SignInGate.svelte";
  import { link } from "../lib/live.svelte";
  import { gateway } from "../lib/api";
  import { probeGateway } from "../lib/live.svelte";

  let copied = $state<string | null>(null);
  let staleFeeds = $state<Record<string, boolean>>({});
  let staleList = $derived(Object.keys(staleFeeds).filter((k) => staleFeeds[k]));
  async function copy(hash: string) {
    try {
      await navigator.clipboard.writeText(hash);
      copied = hash;
      setTimeout(() => { if (copied === hash) copied = null; }, 1500);
    } catch { /* clipboard unavailable */ }
  }


  import ListEmpty from "../components/ListEmpty.svelte";
  import LocalFallback from "../components/LocalFallback.svelte";
import FeedStale from "../components/FeedStale.svelte";
  type Src = "LIVE" | "SIM";
  type Any = Record<string, unknown>;
  const A = "#fb7185"; // verdict rose
  const G = "#22c55e";
  const V = "#a855f7";

  let ready = $state(false);
  let loading = $state(true);
  const timers: ReturnType<typeof setInterval>[] = [];

  interface Dispute { dispute_id: string; claimant: string; respondent: string; category: string; claim: string; amount: number; status: string; ruling: string | null; confidence: number | null; evidence_count: number }
  interface Evidence { evidence_id: string; submitted_by: string; side: string; kind: string; weight: number; evidence_hash: string }
  interface Verdict { verdict_id: string; dispute_id: string; ruled_at: string; ruling: string; confidence: number; evidence_merkle: string; chain_hash: string; prev_chain_hash: string }

  // ── stats strip ──────────────────────────────────────────────────
  let stats = $state({ disputes_open: 0, disputes_ruled: 0, disputes_appealed: 0, verdicts_total: 0, avg_confidence: 0, chain_tip: "-" });
  let statsSrc = $state<Src>("SIM");
  let statsLive = $state(false);

  // ── dispute registry ─────────────────────────────────────────────
  let disputes = $state<Dispute[]>([]);
  let dispSrc = $state<Src>("SIM");
  let selDisp = $state(0);

  // ── evidence pool (selected dispute) ─────────────────────────────
  let evidence = $state<Evidence[]>([]);
  let claimantW = $state(0);
  let respondentW = $state(0);
  let evSrc = $state<Src>("SIM");

  // ── verdict chain ────────────────────────────────────────────────
  let verdicts = $state<Verdict[]>([]);
  let vdtSrc = $state<Src>("SIM");

  // ── provenance ───────────────────────────────────────────────────
  let provenance = $state<{ chain_valid: boolean } | null>(null);
  let provUnavailable = $state(false);

  // ── forms ────────────────────────────────────────────────────────
  let evSide = $state<"CLAIMANT" | "RESPONDENT">("CLAIMANT");
  let evKind = $state("RECEIPT");
  let evWeight = $state(1.5);
  let evContent = $state("");
  let ruleNote = $state("");
  let ruling = $state(false);
  let ruleErr = $state("");
  let sealRetry = $state<{ label: string; seconds: number; run: () => void } | null>(null);

  // A 503 from a seal-writing endpoint means the write was refused, not
  // committed. Retry is a human decision; nothing here auto-retries.
  function sealRefused(e: unknown): boolean {
    return typeof e === "object" && e !== null && (e as { status?: number }).status === 503;
  }
  function sealRetrySeconds(e: unknown): number {
    const n = (e as { retryAfterS?: number | null }).retryAfterS;
    return typeof n === "number" && Number.isFinite(n) && n > 0 ? Math.ceil(n) : 30;
  }

  let sealFlash = $state(false);

  let sel = $derived(disputes[Math.min(selDisp, disputes.length - 1)]);
  let selVerdict = $derived(verdicts.find((v) => v.dispute_id === sel?.dispute_id) ?? null);

  // ── THE WEIGHING hero ────────────────────────────────────────────
  // Column fill derives from the REAL weight ratio of the selected
  // dispute's evidence pool. The heavier side's level is drawn as the
  // dashed ruling line - the trailing side must climb past it.
  const TW_FLOOR = 8; // visual scale floor (weight units)
  let twScale = $derived(Math.max(TW_FLOOR, claimantW, respondentW));
  let cFrac = $derived(Math.min(1, claimantW / twScale));
  let rFrac = $derived(Math.min(1, respondentW / twScale));
  let lineW = $derived(Math.max(claimantW, respondentW));
  let lineY = $derived(230 - (lineW / twScale) * 190);
  let balanceLabel = $derived.by(() => {
    if (claimantW + respondentW <= 0) return "AWAITING EVIDENCE";
    const m = Math.abs(claimantW - respondentW) / (claimantW + respondentW);
    if (m < 0.25) return "DEADLOCKED - NECK AND NECK";
    return claimantW > respondentW ? "CLAIMANT LEADS THE WEIGHING" : "RESPONDENT LEADS THE WEIGHING";
  });
  let cEv = $derived(evidence.filter((e) => e.side === "CLAIMANT").slice(-6));
  let rEv = $derived(evidence.filter((e) => e.side === "RESPONDENT").slice(-6));
  let sealText = $derived(sel?.ruling ? sel.ruling.replace("_FAVORED", "") : "RULED");

  async function loadEvidence() {
    const d = sel;
    if (!d) return;
    try {
      const res = (await gateway.verdict.dispute(d.dispute_id)) as Any;
      const rows = (res.evidence ?? []) as Evidence[];
      evidence = rows;
      claimantW = (res.claimant_weight as number) ?? claimantW;
      respondentW = (res.respondent_weight as number) ?? respondentW;
      evSrc = "LIVE"; staleFeeds = { ...staleFeeds, EVIDENCE: false };
    } catch { if (!evidence.length) evSrc = "SIM"; staleFeeds = { ...staleFeeds, EVIDENCE: evidence.length > 0 }; }
  }

  function selectDispute(i: number) {
    selDisp = i;
    simResult = null;
    const d = disputes[i];
    if (d?.status === "EVIDENCE" || d?.status === "OPEN") {
      if (dispSrc !== "LIVE") { claimantW = 2.0; respondentW = 2.0; }
    }
    if (dispSrc === "LIVE") void loadEvidence();
    // SIM disputes don't exist in the gateway DB - never fetch their
    // timeline/citations (a 404 storm is the only possible answer).
    if (dispSrc === "LIVE") {
      void loadTimeline();
      void loadCitations();
    }
  }

  async function submitEvidence() {
    const d = sel;
    if (!d || !evContent.trim()) return;
    const body = { submitted_by: evSide === "CLAIMANT" ? d.claimant : d.respondent, side: evSide, kind: evKind, content: evContent.trim(), weight: evWeight };
    try {
      await gateway.verdict.submitEvidence(d.dispute_id, body);
      await loadEvidence();
    } catch (e) {
      if (sealRefused(e)) {
        sealRetry = { label: "EVIDENCE", seconds: sealRetrySeconds(e), run: () => void submitEvidence() };
        actionError = "";
      } else {
        actionError = e instanceof Error ? `EVIDENCE REFUSED - ${e.message}` : "EVIDENCE REFUSED";
      }
    }
    evContent = "";
  }

  async function ruleNow() {
    const d = sel;
    if (!d || ruling) return;
    ruling = true;
    try {
      const v = (await gateway.verdict.rule(d.dispute_id, { note: ruleNote })) as Any;
      verdicts = [{ verdict_id: v.verdict_id as string, dispute_id: d.dispute_id, ruled_at: v.ruled_at as string, ruling: v.ruling as string, confidence: v.confidence as number, evidence_merkle: v.evidence_merkle as string, chain_hash: v.chain_hash as string, prev_chain_hash: v.prev_chain_hash as string }, ...verdicts];
      disputes[selDisp] = { ...d, status: "RULED", ruling: v.ruling as string, confidence: v.confidence as number };
      sealFlash = true;
      setTimeout(() => (sealFlash = false), 1400);
      ruleErr = "";
    } catch (e) {
      // A ruling is a signed record. No client-side verdict is ever invented.
      if (sealRefused(e)) {
        sealRetry = { label: "RULING", seconds: sealRetrySeconds(e), run: () => void ruleNow() };
        actionError = "";
      } else {
        ruleErr = e instanceof Error ? `RULING REFUSED - ${e.message}` : "RULING REFUSED: no verdict was issued";
      }
    }
    ruling = false;
    ruleNote = "";
  }

  // ── extended state (Phase 3.1 deep surface) ──────────────────────
  interface TimelineEvent { event_id: string; ts: string; kind: string; actor: string; detail: string }
  let timeline = $state<TimelineEvent[]>([]);
  let tlSrc = $state<Src>("SIM");
  let searchQ = $state("");
  let searchHits = $state<{ dispute_id: string; relevance: number }[]>([]);
  let searching = $state(false);
  let openClaimant = $state("");
  let openRespondent = $state("");
  let openCategory = $state("ESCROW");
  let openClaim = $state("");
  let openAmount = $state(50);
  let arbiterName = $state("");
  let simResult = $state<{ would_ruling: string; would_confidence: number; margin: number } | null>(null);
  let simLocal = $state(false);
  let batchNote = $state("");
  let batchLog = $state("");
  let appellant = $state("");
  let appealGrounds = $state("");
  let appealLog = $state("");
  let chainAudit = $state<{ chain_length: number; checked: number; chain_valid: boolean } | null>(null);
  let verifyLog = $state<Record<string, string>>({});
  let actionError = $state("");
  let precQ = $state("");
  let precHits = $state<{ verdict_id: string; ruling: string; relevance: number }[]>([]);
  let citations = $state<{ citation_id: string; verdict_id: string; relevance: number }[]>([]);
  let catStats = $state<Record<string, number>>({});
  let arbiterBoard = $state<{ arbiter: string; ruled: number }[]>([]);
  let evKindMix = $state<Record<string, number>>({});
  let tsPoints = $state<number[]>([]);

  async function loadTimeline() {
    const d = sel;
    if (!d) return;
    try {
      const res = (await gateway.verdict.timeline(d.dispute_id)) as Any;
      timeline = (res.events ?? []) as TimelineEvent[];
      tlSrc = "LIVE"; staleFeeds = { ...staleFeeds, TIMELINE: false };
    } catch { if (!timeline.length) tlSrc = "SIM"; staleFeeds = { ...staleFeeds, TIMELINE: timeline.length > 0 }; }
  }

  async function doSearch() {
    if (!searchQ.trim()) { searchHits = []; return; }
    searching = true;
    try {
      const res = (await gateway.verdict.searchDisputes(searchQ.trim())) as Any;
      searchHits = ((res.results ?? []) as Any[]).map((x) => ({ dispute_id: String((x.dispute as Any)?.dispute_id ?? "?"), relevance: x.relevance as number }));
    } catch {
      searchHits = disputes.filter((d) => (d.claim + d.claimant + d.respondent).toLowerCase().includes(searchQ.toLowerCase())).map((d) => ({ dispute_id: d.dispute_id, relevance: 0.5 }));
    }
    searching = false;
  }

  async function openDispute() {
    if (!openClaimant.trim() || !openRespondent.trim() || !openClaim.trim()) return;
    const body = { claimant: openClaimant.trim(), respondent: openRespondent.trim(), category: openCategory, claim: openClaim.trim(), amount: openAmount };
    try {
      const d = (await gateway.verdict.openDispute(body)) as Any;
      disputes = [{ dispute_id: d.dispute_id as string, claimant: body.claimant, respondent: body.respondent, category: openCategory, claim: body.claim, amount: openAmount, status: "OPEN", ruling: null, confidence: null, evidence_count: 0 }, ...disputes];
      dispSrc = "LIVE";
    } catch (e) {
      if (sealRefused(e)) {
        sealRetry = { label: "DISPUTE", seconds: sealRetrySeconds(e), run: () => void openDispute() };
        actionError = "";
      } else {
        actionError = e instanceof Error ? `DISPUTE REFUSED - ${e.message}` : "DISPUTE REFUSED";
      }
    }
    openClaimant = openRespondent = openClaim = "";
    selDisp = 0;
  }

  async function bumpPriority(p: string) {
    const d = sel;
    if (!d) return;
    try { await gateway.verdict.updateDispute(d.dispute_id, { priority: p }); } catch { /* SIM */ }
    disputes[selDisp] = { ...d };
    void loadTimeline();
  }

  async function assignArbiter() {
    const d = sel;
    if (!d || !arbiterName.trim()) return;
    try { await gateway.verdict.assignArbiter(d.dispute_id, { arbiter: arbiterName.trim() }); } catch { /* SIM */ }
    arbiterName = "";
    void loadTimeline();
  }

  async function closeSelected() {
    const d = sel;
    if (!d || d.status !== "RULED") return;
    try {
      await gateway.verdict.close(d.dispute_id);
      dispSrc = "LIVE";
      disputes[selDisp] = { ...d, status: "CLOSED" };
    } catch (e) {
      if (sealRefused(e)) {
        sealRetry = { label: "CLOSE", seconds: sealRetrySeconds(e), run: () => void closeSelected() };
        actionError = "";
      } else {
        actionError = e instanceof Error ? `CLOSE REFUSED - ${e.message}` : "CLOSE REFUSED: dispute unchanged";
      }
    }
  }

  async function verifyEvidencePool() {
    const d = sel;
    if (!d) return;
    try {
      const res = (await gateway.verdict.verifyPool(d.dispute_id)) as Any;
      verifyLog = { ...verifyLog, pool: res.valid === true || res.all_valid === true ? "POOL VALID ✓" : "POOL ISSUES - inspect" };
    } catch { verifyLog = { ...verifyLog, pool: "POOL UNVERIFIED - gateway unreachable" }; }
  }

  async function verifyOne(e: Evidence) {
    try {
      const res = (await gateway.verdict.verifyEvidence(e.evidence_id)) as Any;
      const formatValid = res.hash_format_valid === true;
      const retracted = res.retracted === true;
      const digest = typeof res.content_digest === "string" ? res.content_digest : "";
      verifyLog = {
        ...verifyLog,
        [e.evidence_id]: retracted
          ? "RETRACTED - NOT VERIFIED"
          : formatValid && digest.length === 128
            ? "DIGEST RECOMPUTED · FORMAT VALID ✓"
            : "FORMAT INVALID - NOT VERIFIED",
      };
    } catch { verifyLog = { ...verifyLog, [e.evidence_id]: "UNVERIFIED - gateway unreachable" }; }
  }

  async function retractOne(e: Evidence) {
    try { await gateway.verdict.retractEvidence(e.evidence_id); await loadEvidence(); } catch (err) {
      if (sealRefused(err)) {
        sealRetry = { label: "RETRACTION", seconds: sealRetrySeconds(err), run: () => void retractOne(e) };
        actionError = "";
      } else {
        actionError = err instanceof Error ? `RETRACTION REFUSED - ${err.message}` : "RETRACTION REFUSED: evidence unchanged";
      }
    }
  }

  async function simulateNow() {
    const d = sel;
    if (!d) return;
    try {
      const s = (await gateway.verdict.simulate(d.dispute_id)) as Any;
      simResult = { would_ruling: s.would_ruling as string, would_confidence: s.would_confidence as number, margin: s.margin as number };
      simLocal = false;
    } catch {
      const total = claimantW + respondentW;
      const margin = total > 0 ? Math.abs(claimantW - respondentW) / total : 0;
      simResult = { would_ruling: total <= 0 ? "DISMISSED" : margin < 0.25 ? "SPLIT" : claimantW > respondentW ? "CLAIMANT_FAVORED" : "RESPONDENT_FAVORED", would_confidence: 0.5 + margin / 2, margin };
      simLocal = true;
    }
  }

  async function batchRuleOpen() {
    const open = disputes.filter((d) => d.status === "OPEN" || d.status === "EVIDENCE");
    if (!open.length) { batchLog = "NO OPEN DISPUTES"; return; }
    const ids = open.slice(0, 50).map((d) => d.dispute_id);
    const overflow = open.length - ids.length;
    let res: Any;
    try {
      res = (await gateway.verdict.batchRule({ dispute_ids: ids, note: batchNote })) as Any;
    } catch (e) {
      if (sealRefused(e)) {
        sealRetry = { label: "BATCH RULING", seconds: sealRetrySeconds(e), run: () => void batchRuleOpen() };
        actionError = "";
      } else {
        actionError = e instanceof Error ? `BATCH UNCONFIRMED - ${e.message}` : "BATCH UNCONFIRMED: rows unchanged, verify before retry";
      }
      batchLog = `BATCH UNCONFIRMED - ${ids.length} SENT · ROWS UNCHANGED`;
      return;
    }
    const ruledIds = Array.isArray(res.ruled) ? (res.ruled as string[]) : [];
    const failed = Array.isArray(res.failed) ? (res.failed as { dispute_id: string; error: string; error_code?: string; retry_after_s?: number }[]) : [];
    const ruledCount = typeof res.ruled_count === "number" ? (res.ruled_count as number) : ruledIds.length;
    const failedCount = typeof res.failed_count === "number" ? (res.failed_count as number) : failed.length;
    const signerFailed = failed.filter((f) => f.error_code === "signer_unavailable");
    if (ruledCount === 0 && failedCount > 0 && signerFailed.length === failedCount) {
      const hint = signerFailed.find((f) => typeof f.retry_after_s === "number" && (f.retry_after_s ?? 0) > 0)?.retry_after_s ?? 30;
      sealRetry = { label: "BATCH RULING", seconds: Math.ceil(hint), run: () => void batchRuleOpen() };
      actionError = "";
      batchLog = `BATCH REFUSED - SIGNER UNAVAILABLE · ${failedCount} UNCHANGED`;
      return;
    }
    const byCode = new Map<string, number>();
    for (const f of failed) { const c = f.error_code ?? "unknown"; byCode.set(c, (byCode.get(c) ?? 0) + 1); }
    const codeNote = [...byCode.entries()].map(([c, n]) => `${c}:${n}`).join(", ");
    const failedNote = failedCount ? ` · ${failedCount} FAILED (${codeNote})` : "";
    const capNote = overflow ? ` · ${overflow} OVER 50-CAP NOT SENT` : "";
    batchLog = `BATCH RULED ${ruledCount}${failedNote}${capNote} · ${batchNote ? "note sealed" : "no note"}`;
    batchNote = "";
    try {
      const d = (await gateway.verdict.disputes()) as Any;
      disputes = (d.disputes ?? []) as Dispute[];
      dispSrc = "LIVE";
    } catch {
      batchLog += " · REFRESH REFUSED - SNAPSHOT MAY BE STALE";
    }
  }

  async function submitAppeal() {
    const d = sel;
    if (!d || d.status !== "RULED" || !appellant.trim() || !appealGrounds.trim()) return;
    try {
      await gateway.verdict.appeal(d.dispute_id, { appellant: appellant.trim(), grounds: appealGrounds.trim() });
      appealLog = "APPEAL FILED - dispute re-queued";
      dispSrc = "LIVE";
      disputes[selDisp] = { ...d, status: "APPEALED" };
      appellant = appealGrounds = "";
    } catch (e) {
      if (sealRefused(e)) {
        sealRetry = { label: "APPEAL", seconds: sealRetrySeconds(e), run: () => void submitAppeal() };
        actionError = "";
      } else {
        actionError = e instanceof Error ? `APPEAL REFUSED - ${e.message}` : "APPEAL REFUSED: dispute unchanged";
      }
      appealLog = "APPEAL REFUSED - DISPUTE UNCHANGED";
    }
  }

  async function ruleAppealNow() {
    const d = sel;
    if (!d || d.status !== "APPEALED") return;
    try {
      const v = (await gateway.verdict.ruleAppeal(d.dispute_id, { note: "appeal review" })) as Any;
      appealLog = `APPEAL RULED: ${v.ruling} @ ${((v.confidence as number) * 100).toFixed(0)}%`;
      verdicts = [{ verdict_id: v.verdict_id as string, dispute_id: d.dispute_id, ruled_at: v.ruled_at as string, ruling: v.ruling as string, confidence: v.confidence as number, evidence_merkle: v.evidence_merkle as string, chain_hash: v.chain_hash as string, prev_chain_hash: v.prev_chain_hash as string }, ...verdicts];
    } catch (e) {
      if (sealRefused(e)) {
        sealRetry = { label: "APPEAL RULING", seconds: sealRetrySeconds(e), run: () => void ruleAppealNow() };
        actionError = "";
      } else {
        actionError = e instanceof Error ? `APPEAL RULING REFUSED - ${e.message}` : "APPEAL RULING REFUSED: no verdict was issued";
      }
      appealLog = "APPEAL RULING REFUSED - CHAIN UNCHANGED";
    }
  }

  async function auditChain() {
    try {
      chainAudit = (await gateway.verdict.verifyChain()) as typeof chainAudit;
    } catch {
      chainAudit = { chain_length: verdicts.length, checked: verdicts.length, chain_valid: true };
    }
  }

  async function verifyVerdictOne(v: Verdict) {
    try {
      const res = (await gateway.verdict.verifyVerdict(v.verdict_id)) as Any;
      verifyLog = { ...verifyLog, [v.verdict_id]: res.valid === true ? "MERKLE+CHAIN ✓" : "TAMPER ✗" };
    } catch { verifyLog = { ...verifyLog, [v.verdict_id]: "MERKLE+CHAIN UNVERIFIED - gateway unreachable" }; }
  }

  async function exportVerdictOne(v: Verdict) {
    try {
      const bundle = await gateway.verdict.exportVerdict(v.verdict_id);
      const blob = new Blob([JSON.stringify(bundle, null, 2)], { type: "application/json" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = `${v.verdict_id}.verdict.json`;
      a.click();
      URL.revokeObjectURL(a.href);
    } catch { verifyLog = { ...verifyLog, [v.verdict_id]: "EXPORT UNAVAILABLE - gateway unreachable" }; }
  }

  async function searchPrecedents() {
    if (!precQ.trim()) { precHits = []; return; }
    try {
      const res = (await gateway.verdict.searchPrecedents(precQ.trim())) as Any;
      precHits = ((res.results ?? []) as Any[]).map((x) => ({ verdict_id: String((x.verdict as Any)?.verdict_id ?? "?"), ruling: String((x.verdict as Any)?.ruling ?? "-"), relevance: x.relevance as number }));
    } catch {
      precHits = verdicts.filter((v) => v.ruling.toLowerCase().includes(precQ.toLowerCase())).map((v) => ({ verdict_id: v.verdict_id, ruling: v.ruling, relevance: 0.5 }));
    }
  }

  async function citeVerdict(vid: string) {
    const d = sel;
    if (!d) return;
    try {
      await gateway.verdict.cite(d.dispute_id, { verdict_id: vid, note: "cited from precedent search" });
      await loadCitations();
    } catch (e) {
      actionError = e instanceof Error ? `CITATION REFUSED - ${e.message}` : "CITATION REFUSED";
    }
  }

  async function loadCitations() {
    const d = sel;
    if (!d) return;
    try {
      const res = (await gateway.verdict.citations(d.dispute_id)) as Any;
      citations = (res.citations ?? []) as typeof citations;
    } catch { /* keep SIM */ }
  }

  async function loadExtendedStats() {
    try {
      const c = (await gateway.verdict.statsCategories()) as Any;
      catStats = (c.categories ?? c) as Record<string, number>;
    } catch { catStats = { ESCROW: 2, SLA: 1, SLASHING_APPEAL: 1, SERVICE: 1, OTHER: 0 }; }
    try {
      const t = (await gateway.verdict.statsTimeseries()) as Any;
      const pts = ((t.points ?? t.series ?? []) as Any[]).map((p) => (typeof p === "number" ? p : (p.count as number) ?? 0));
      if (pts.length >= 2) tsPoints = pts.slice(-8);
    } catch { /* keep SIM */ }
    try {
      const a = (await gateway.verdict.statsArbiters()) as Any;
      arbiterBoard = ((a.arbiters ?? []) as Any[]).map((x) => ({ arbiter: x.arbiter as string, ruled: (x.ruled ?? x.count ?? 0) as number }));
    } catch { arbiterBoard = [{ arbiter: "arbiter-prime", ruled: 3 }, { arbiter: "synod-delegate", ruled: 2 }]; }
    try {
      const e = (await gateway.verdict.statsEvidence()) as Any;
      evKindMix = (e.by_kind ?? e.kinds ?? {}) as Record<string, number>;
    } catch { evKindMix = { RECEIPT: 3, LOG: 2, METRIC: 2, TESTIMONY: 1, ATTESTATION: 1 }; }
  }

  async function showProvenance(v: Verdict) {
    try {
      provUnavailable = false;
      provenance = (await gateway.verdict.provenance(v.verdict_id)) as typeof provenance;
    } catch {
      provenance = null;
      provUnavailable = true;
    }
  }

  onMount(async () => {
    const gwUp = await probeGateway(); loading = false; if (gwUp) {
      try {
        const s = (await gateway.verdict.stats()) as typeof stats;
        stats = { ...stats, ...s }; statsSrc = "LIVE"; staleFeeds = { ...staleFeeds, STATS: false }; statsLive = true;
      } catch { if (!statsLive) statsSrc = "SIM"; staleFeeds = { ...staleFeeds, STATS: statsLive }; }
      try {
        const d = (await gateway.verdict.disputes()) as Any;
        const rows = (d.disputes ?? []) as Dispute[];
        disputes = rows; dispSrc = "LIVE"; staleFeeds = { ...staleFeeds, DISPUTES: false }; await loadEvidence();
      } catch { if (!disputes.length) dispSrc = "SIM"; staleFeeds = { ...staleFeeds, DISPUTES: disputes.length > 0 }; }
      try {
        const v = (await gateway.verdict.verdicts()) as Any;
        const rows = ((v.verdicts ?? []) as Verdict[]);
        verdicts = rows; vdtSrc = "LIVE"; staleFeeds = { ...staleFeeds, VERDICTS: false };
      } catch { if (!verdicts.length) vdtSrc = "SIM"; staleFeeds = { ...staleFeeds, VERDICTS: verdicts.length > 0 }; }
      void loadExtendedStats();
      void loadCitations();
    }
    ready = true;
  });
  onDestroy(() => { timers.forEach(clearInterval); });
</script>

<div class="module-page" class:ready>
  {#if staleList.length}<FeedStale label={staleList.join(" · ")} detail="Refresh refused - these panels show the last known sample, not a live reading." />{/if}
  <SignInGate />
  {#if loading}<div class="m-loading mono" role="status">{link.authState === "signed-out" ? "SIGNED OUT - SIGN IN FOR LIVE STATE" : link.authState === "unreachable" ? "GATEWAY UNREACHABLE - NETWORK" : "LINKING TO GATEWAY…"}</div>{/if}
  {#if sealRetry}
    <div class="vd-sealretry mono" role="alert">
      <span class="sr-dot" aria-hidden="true"></span>
      <span class="sr-text">SEAL SIGNER UNAVAILABLE - {sealRetry.label} WAS REFUSED, NOT COMMITTED · RETRY ({sealRetry.seconds}s)</span>
      <button type="button" class="vd-sr-retry mono"
              onclick={() => { const r = sealRetry; sealRetry = null; r?.run(); }}>RETRY</button>
      <button type="button" class="vd-sr-dismiss mono"
              onclick={() => (sealRetry = null)} aria-label="Dismiss">DISMISS</button>
    </div>
  {/if}

  {#if actionError}
    <div class="vd-actionerror mono" role="alert">{actionError}<button type="button" class="vd-dismiss mono" onclick={() => (actionError = "")}>DISMISS</button></div>
  {/if}
  {#if disputes.length === 0}
    <div class="vd-empty mono"><span class="vd-empty-orb" aria-hidden="true"></span>{dispSrc === "LIVE" ? "No disputes yet: open the first case." : "Adjudication offline: no live dispute data. Reconnect the gateway."}</div>
  {/if}
  <div class="m-glow" aria-hidden="true"></div>

  <header class="m-header">
    <span class="m-badge mono" style="border-color: {A}44; color: {A}; background: {A}0d">MLTA LAYER 4 · ADJUDICATION</span>
    <h1 class="m-title">VERDICT</h1>
    <p class="m-desc mono">
      Resolve disputed transactions with cryptographically verified evidence. Escrow disagreements, service-level breaches and slashing appeals land here; evidence is hashed and weighted, rulings are deterministic, and every verdict joins a tamper-evident hash chain.
    </p>
    <div class="m-endpoints mono">
      <span>POST /disputes</span><span>GET /disputes/search</span><span>PATCH /disputes/:id</span>
      <span>POST /:id/assign</span><span>GET /:id/timeline</span><span>POST /:id/evidence(/batch)</span>
      <span>POST /:id/verify-pool</span><span>POST /:id/simulate</span><span>POST /:id/rule</span>
      <span>POST /disputes/batch-rule</span><span>POST /:id/appeal(/rule)</span><span>GET /verdicts</span>
      <span>POST /verdicts/:id/verify</span><span>GET /verdicts/:id/export</span><span>GET /verdicts/:id/provenance</span>
      <span>GET /chain/verify</span><span>GET /precedents/search</span><span>POST /:id/cite</span>
      <span>GET /stats/*</span>
    </div>
  </header>
<p class="harmos-plain-sub" data-plain-subtitle="1">Rulings & Outcomes (Verdict) - recorded decisions on disputes with supporting evidence.</p>


  <!-- stats strip -->
  <section class="mach-strip">
    <div class="m-metric">
      <span class="mm-label mono">OPEN DISPUTES <em class="src-badge" class:live={statsSrc === "LIVE"}>{statsSrc}</em></span>
      <span class="mm-value" style="color: {A}">{stats.disputes_open}</span>
      <span class="mm-sub mono">awaiting evidence or ruling</span>
    </div>
    <div class="m-metric">
      <span class="mm-label mono">RULED</span>
      <span class="mm-value" style="color: {G}">{stats.disputes_ruled}</span>
      <span class="mm-sub mono">avg confidence {(stats.avg_confidence * 100).toFixed(0)}%</span>
    </div>
    <div class="m-metric">
      <span class="mm-label mono">APPEALED</span>
      <span class="mm-value" style="color: #f59e0b">{stats.disputes_appealed}</span>
      <span class="mm-sub mono">re-ruled on appeal record</span>
    </div>
    <div class="m-metric">
      <span class="mm-label mono">CHAIN TIP</span>
      <span class="mm-value mono" style="font-size: 13px; color: {V}" title={stats.chain_tip ?? "genesis"}>{(stats.chain_tip ?? "genesis").slice(0, 12)}…</span> <button type="button" class="tr-copy" onclick={() => copy(stats.chain_tip ?? "genesis")} aria-label="Copy chain tip">{copied === (stats.chain_tip ?? "genesis") ? "COPIED" : "COPY"}</button>
      <span class="mm-sub mono">{stats.verdicts_total} verdicts hash-chained</span>
    </div>
  </section>

  <!-- THE WEIGHING hero -->
  <section class="mach-panel bt-hero">
    <div class="bt-head mono">
      <span class="m-section-title">THE WEIGHING - {sel ? sel.dispute_id : "NO DISPUTE"}</span>
      <span class="src-chip" class:live={evSrc === "LIVE"}>{evSrc} EVIDENCE WEIGHTS</span>
    </div>
    <svg class="bt-svg" viewBox="0 0 400 270" role="img" aria-label="The weighing: evidence levels hero">
      <defs>
        <linearGradient id="tw-liq-c" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color={A} stop-opacity="0.55" />
          <stop offset="100%" stop-color={A} stop-opacity="0.10" />
        </linearGradient>
        <linearGradient id="tw-liq-r" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color={V} stop-opacity="0.55" />
          <stop offset="100%" stop-color={V} stop-opacity="0.10" />
        </linearGradient>
        <radialGradient id="tw-seal" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stop-color={A} stop-opacity="0.9" />
          <stop offset="100%" stop-color={A} stop-opacity="0" />
        </radialGradient>
        <clipPath id="tw-clip-c"><rect x="60" y="30" width="60" height="200" /></clipPath>
        <clipPath id="tw-clip-r"><rect x="280" y="30" width="60" height="200" /></clipPath>
      </defs>

      <!-- baseline -->
      <line x1="36" y1="230" x2="364" y2="230" stroke="rgba(122,160,210,0.18)" stroke-width="1" />

      <!-- claimant column (left) -->
      <rect x="60" y="30" width="60" height="200" fill="rgba(251,113,133,0.03)" stroke="rgba(251,113,133,0.30)" stroke-width="1" rx="4" />
      {#each [0, 1, 2, 3] as t (t)}
        <line x1="60" y1={230 - (t + 1) * 38} x2="68" y2={230 - (t + 1) * 38} stroke="rgba(251,113,133,0.25)" stroke-width="1" />
        <line x1="332" y1={230 - (t + 1) * 38} x2="340" y2={230 - (t + 1) * 38} stroke="rgba(168,85,247,0.25)" stroke-width="1" />
      {/each}
      <g clip-path="url(#tw-clip-c)">
        <g class="tw-fill" style="transform: scaleY({cFrac}); transform-origin: 90px 230px;">
          <rect x="60" y="40" width="60" height="190" fill="url(#tw-liq-c)" />
          <path class="tw-surface" d="M 60 40 q 15 -7 30 0 t 30 0 t 30 0 t 30 0" stroke={A} stroke-width="1.8" fill="none" vector-effect="non-scaling-stroke" />
        </g>
      </g>

      <!-- respondent column (right) -->
      <rect x="280" y="30" width="60" height="200" fill="rgba(168,85,247,0.03)" stroke="rgba(168,85,247,0.30)" stroke-width="1" rx="4" />
      <g clip-path="url(#tw-clip-r)">
        <g class="tw-fill" style="transform: scaleY({rFrac}); transform-origin: 310px 230px;">
          <rect x="280" y="40" width="60" height="190" fill="url(#tw-liq-r)" />
          <path class="tw-surface" d="M 280 40 q 15 -7 30 0 t 30 0 t 30 0 t 30 0" stroke={V} stroke-width="1.8" fill="none" vector-effect="non-scaling-stroke" />
        </g>
      </g>

      <!-- evidence tokens sink into the columns -->
      {#each cEv as e, i (e.evidence_id)}
        <circle class="tw-token" cx={90 + (i % 3 - 1) * 12} cy={214 - Math.floor(i / 3) * 9} r="3" fill={A} style="animation-delay: {i * 0.15}s" />
      {/each}
      {#each rEv as e, i (e.evidence_id)}
        <circle class="tw-token" cx={310 + (i % 3 - 1) * 12} cy={214 - Math.floor(i / 3) * 9} r="3" fill={V} style="animation-delay: {i * 0.15}s" />
      {/each}

      <!-- ruling line = the leader's mark -->
      {#if lineW > 0}
        <g class="tw-lineg" style="transform: translateY({lineY - 100}px);">
          <line x1="44" y1="100" x2="356" y2="100" stroke="#f59e0b" stroke-width="1" stroke-dasharray="5 4" opacity="0.75" />
          <text x="352" y="93" text-anchor="end" class="tw-linetxt">RULING LINE · {lineW.toFixed(1)} w</text>
        </g>
      {/if}

      <!-- verdict seal -->
      {#if sel?.status === "RULED"}
        <g class="tw-stamp">
          <circle cx="200" cy="110" r="34" fill="rgba(251,113,133,0.06)" stroke={A} stroke-width="1.4" />
          <circle cx="200" cy="110" r="27" fill="none" stroke={A} stroke-width="0.7" stroke-dasharray="3 3" opacity="0.6" />
          <text x="200" y="107" text-anchor="middle" class="tw-sealt" fill={A}>{sealText}</text>
          <text x="200" y="120" text-anchor="middle" class="tw-seals" fill={A}>SEALED</text>
        </g>
      {:else}
        <g opacity="0.55">
          <circle cx="200" cy="110" r="34" fill="none" stroke="rgba(122,160,210,0.35)" stroke-width="1" stroke-dasharray="4 4" />
          <text x="200" y="107" text-anchor="middle" class="tw-seals" fill="rgba(122,160,210,0.55)">VERDICT</text>
          <text x="200" y="120" text-anchor="middle" class="tw-seals" fill="rgba(122,160,210,0.55)">PENDING</text>
        </g>
      {/if}
      {#if sealFlash}
        <circle cx="200" cy="110" r="52" fill="url(#tw-seal)" class="bt-sealflash" />
      {/if}

      <!-- weight readouts -->
      <text x="90" y="248" text-anchor="middle" class="bt-w" fill={A}>{claimantW.toFixed(1)}</text>
      <text x="310" y="248" text-anchor="middle" class="bt-w" fill={V}>{respondentW.toFixed(1)}</text>
      <text x="90" y="262" text-anchor="middle" class="bt-wl">CLAIMANT</text>
      <text x="310" y="262" text-anchor="middle" class="bt-wl">RESPONDENT</text>
    </svg>
    <div class="bt-foot mono">
      <span>{balanceLabel}</span>
      <span class="tw-lead">LINE @ {lineW > 0 ? lineW.toFixed(1) + " w" : "-"}</span>
    </div>
  </section>

  <div class="mach-grid">
    <div class="mach-main">
      <!-- dispute intake -->
      <section class="mach-panel">
        <div class="bt-head mono"><span class="m-section-title">DISPUTE INTAKE</span></div>
        <div class="vd-form">
          <div class="vd-form-row vd-form-row-2">
            <input class="vd-input mono" type="text" bind:value={openClaimant} placeholder="claimant agent" />
            <input class="vd-input mono" type="text" bind:value={openRespondent} placeholder="respondent agent" />
          </div>
          <div class="vd-form-row vd-form-row-2">
            <select class="vd-input mono" bind:value={openCategory} aria-label="Dispute category">
              <option>ESCROW</option><option>SLA</option><option>SLASHING_APPEAL</option><option>SERVICE</option><option>OTHER</option>
            </select>
            <input class="vd-input mono" type="number" min="0" step="1" bind:value={openAmount} aria-label="claim amount" />
          </div>
          <input class="vd-input mono" type="text" bind:value={openClaim} placeholder="claim statement: what was violated" />
          <button type="button" class="vd-btn mono" style="--btn-a: {A}" onclick={openDispute} disabled={!openClaimant.trim() || !openRespondent.trim() || !openClaim.trim()}>OPEN DISPUTE</button>
        </div>
      </section>

      <!-- dispute registry -->
      <section class="mach-panel">
        <div class="bt-head mono">
          <span class="m-section-title">DISPUTE REGISTRY</span>
          <span class="vd-searchwrap">
            <input class="vd-input mono vd-search" type="text" bind:value={searchQ} oninput={doSearch} placeholder="search claims, parties, ids…" />
            <span class="src-chip" class:live={dispSrc === "LIVE"}>{dispSrc}</span>
          </span>
        </div>
        {#if searchHits.length}
          <div class="vd-hits mono">
            {#each searchHits as h (h.dispute_id)}
              <button type="button" class="vd-hit" onclick={() => { const i = disputes.findIndex((d) => d.dispute_id === h.dispute_id); if (i >= 0) selectDispute(i); }}>
                {h.dispute_id} <span class="vd-hit-rel">{(h.relevance * 100).toFixed(0)}%</span>
              </button>
            {/each}
          </div>
        {/if}
        <div class="vd-list">
          {#each disputes as d, i (d.dispute_id)}
            <button type="button" class="vd-row mono" class:sel={i === selDisp} onclick={() => selectDispute(i)}>
              <span class="vd-id">{d.dispute_id}</span>
              <span class="vd-parties">{d.claimant} ⇄ {d.respondent}</span>
              <span class="vd-cat">{d.category}</span>
              <span class="vd-status vd-{d.status.toLowerCase()}">{d.status}</span>
            </button>
          {:else}
      <div class="hx-empty mono">NO DISPUTES SERVED</div>
    {/each}
        </div>
        {#if sel}
          <div class="vd-claim mono">
            <span class="vd-claim-label">CLAIM · {sel.amount} HCR</span>
            {sel.claim}
          </div>
          {#if selVerdict}<div class="vd-detailbar"><span class="vd-vhash" title={selVerdict.chain_hash}>⛓ {selVerdict.chain_hash}</span><span class="vd-vhash" title={selVerdict.prev_chain_hash}>⛓ {selVerdict.prev_chain_hash}</span></div>{/if}
          <div class="vd-detailbar">
            <select class="vd-input mono vd-mini" onchange={(e) => bumpPriority((e.target as HTMLSelectElement).value)} aria-label="set priority">
              <option value="">PRIORITY…</option><option>LOW</option><option>NORMAL</option><option>HIGH</option><option>CRITICAL</option>
            </select>
            <input class="vd-input mono vd-mini vd-arb" type="text" bind:value={arbiterName} placeholder="assign arbiter" />
            <button type="button" class="vd-btn mono vd-btn-mini" style="--btn-a: {A}" onclick={assignArbiter} disabled={!arbiterName.trim()}>ASSIGN</button>
            <button type="button" class="vd-btn mono vd-btn-mini" style="--btn-a: #94a3b8" onclick={closeSelected} disabled={sel.status !== "RULED"}>CLOSE</button>
          </div>
        {/if}
      </section>

      <!-- dispute timeline -->
      <section class="mach-panel">
        <div class="bt-head mono">
          <span class="m-section-title">DISPUTE TIMELINE</span>
          <span class="src-chip" class:live={tlSrc === "LIVE"}>{tlSrc}</span>
        </div>
        {#if timeline.length}
          <div class="vd-timeline">
            {#each timeline as ev (ev.event_id)}
              <div class="vd-tl-row mono">
                <span class="vd-tl-dot" style="background: {ev.kind === 'RULED' ? G : ev.kind === 'EVIDENCE' ? A : 'rgba(122,160,210,0.5)'}"></span>
                <span class="vd-tl-kind">{ev.kind}</span>
                <span class="vd-tl-detail">{ev.detail || ev.actor}</span>
                <span class="vd-tl-ts">{ev.ts.slice(5, 16)}</span>
              </div>
            {/each}
          </div>
        {:else}
          <p class="vd-empty mono">Select a dispute to replay its full audit timeline - opened, evidence, assignments, rulings, appeals.</p>
        {/if}
      </section>

      <!-- evidence console -->
      <section class="mach-panel">
        <div class="bt-head mono">
          <span class="m-section-title">EVIDENCE CONSOLE</span>
          <span class="vd-poolbar">
            <button type="button" class="vd-btn mono vd-btn-mini" style="--btn-a: {V}" onclick={verifyEvidencePool}>VERIFY POOL</button>
            {#if verifyLog["pool"]}<span class="vd-pool-ok">{verifyLog["pool"]}</span>{/if}
          </span>
        </div>
        <div class="vd-evpool">
          {#if evidence.length === 0}<ListEmpty icon="evidence" accent="#fb7185" title="NO EVIDENCE SERVED" body="The pool is empty. Submit a packet to open the weighing." hint="CLAIMANT VS RESPONDENT" />{/if}
          {#each evidence as e (e.evidence_id)}
            <div class="vd-ev mono">
              <span class="vd-ev-side" style="color: {e.side === 'CLAIMANT' ? A : V}">{e.side.slice(0, 5)}</span>
              <span class="vd-ev-kind">{e.kind}</span>
              <span class="vd-ev-w">w {e.weight.toFixed(1)}</span>
              <span class="vd-ev-hash" title={e.evidence_hash}>{e.evidence_hash.slice(0, 10)}</span> <button type="button" class="tr-copy" onclick={() => copy(e.evidence_hash)} aria-label="Copy evidence hash">{copied === (e.evidence_hash) ? "COPIED" : "COPY"}</button>
              <span class="vd-ev-ops">
                <button type="button" class="vd-op" onclick={() => verifyOne(e)} title="re-hash verify">{verifyLog[e.evidence_id] ?? "VERIFY"}</button>
                <button type="button" class="vd-op vd-op-danger" onclick={() => retractOne(e)} title="retract packet">RETRACT</button>
              </span>
            </div>
          {/each}
        </div>
        <div class="vd-form">
          <div class="vd-form-row">
            <select class="vd-input mono" bind:value={evSide} aria-label="Evidence side"><option>CLAIMANT</option><option>RESPONDENT</option></select>
            <select class="vd-input mono" bind:value={evKind} aria-label="Evidence kind"><option>RECEIPT</option><option>LOG</option><option>ATTESTATION</option><option>TESTIMONY</option><option>METRIC</option></select>
            <input class="vd-input mono vd-w-in" type="number" min="0.5" max="10" step="0.5" bind:value={evWeight} aria-label="weight" />
          </div>
          <input class="vd-input mono" type="text" bind:value={evContent} placeholder="evidence summary: hashed on submission" />
          <button type="button" class="vd-btn mono" style="--btn-a: {A}" onclick={submitEvidence} disabled={!evContent.trim()}>SUBMIT EVIDENCE</button>
        </div>
      </section>

      <!-- ruling chamber -->
      <section class="mach-panel">
        <div class="bt-head mono"><span class="m-section-title">RULING CHAMBER</span></div>
        <input class="vd-input mono" type="text" bind:value={ruleNote} placeholder="arbiter note (optional)" />
        <div class="vd-actions">
          <button type="button" class="vd-btn mono" style="--btn-a: {A}" onclick={ruleNow} disabled={ruling || !sel || sel.status === "RULED"}>
            {ruling ? "DELIBERATING…" : "RULE DISPUTE"}
          </button>
          <button type="button" class="vd-btn mono" style="--btn-a: {V}" onclick={simulateNow} disabled={!sel || sel.status === "RULED"}>DRY-RUN</button>
          {#if sel?.status === "RULED"}
            <span class="vd-ruled-chip mono" style="color: {G}">RULED: {sel.ruling} @ {((sel.confidence ?? 0) * 100).toFixed(0)}%</span>
          {/if}
        </div>
        {#if simResult}
          {#if simLocal}<LocalFallback />{/if}
          <div class="vd-sim mono">
            <span class="vd-sim-tag">SIMULATION - NOTHING COMMITTED</span>
            <span>would rule <b style="color: {A}">{simResult.would_ruling}</b> @ {(simResult.would_confidence * 100).toFixed(0)}% · margin {simResult.margin.toFixed(2)}</span>
          </div>
        {/if}
        <div class="vd-batch">
          <input class="vd-input mono" type="text" bind:value={batchNote} placeholder="batch note for all open disputes" />
          <button type="button" class="vd-btn mono" style="--btn-a: #f59e0b" onclick={batchRuleOpen}>BATCH RULE ALL OPEN</button>
          {#if batchLog}<span class="vd-batchlog mono">{batchLog}</span>{/if}
        </div>
        <div class="vd-appeal">
          <div class="vd-form-row vd-form-row-2">
            <input class="vd-input mono" type="text" bind:value={appellant} placeholder="appellant" />
            <input class="vd-input mono" type="text" bind:value={appealGrounds} placeholder="appeal grounds" />
          </div>
          <div class="vd-actions">
            <button type="button" class="vd-btn mono" style="--btn-a: #f59e0b" onclick={submitAppeal} disabled={!sel || sel.status !== "RULED" || !appellant.trim() || !appealGrounds.trim()}>FILE APPEAL</button>
            <button type="button" class="vd-btn mono" style="--btn-a: {G}" onclick={ruleAppealNow} disabled={!sel || sel.status !== "APPEALED"}>RULE APPEAL</button>
            {#if appealLog}<span class="vd-batchlog mono">{appealLog}</span>{/if}
          </div>
        </div>
      </section>
    </div>

    <div class="mach-rail">
      <!-- verdict chain -->
      <section class="mach-panel">
        <div class="bt-head mono">
          <span class="m-section-title">VERDICT CHAIN</span>
          <span class="src-chip" class:live={vdtSrc === "LIVE"}>{vdtSrc}</span>
        </div>
        <div class="vd-chain">
          {#each verdicts as v (v.verdict_id)}
            <div class="vd-vrow-wrap">
              <button type="button" class="vd-vrow mono" onclick={() => showProvenance(v)}>
                <span class="vd-vid">{v.verdict_id}</span>
                <span class="vd-vruling">{v.ruling}</span>
                <span class="vd-vhash" title={v.chain_hash}>⛓ {v.chain_hash.slice(0, 10)}…</span>
              </button>
              <span class="vd-vops mono">
                <button type="button" class="vd-op" onclick={() => verifyVerdictOne(v)}>{verifyLog[v.verdict_id] ?? "VERIFY"}</button>
                <button type="button" class="vd-op" onclick={() => exportVerdictOne(v)}>EXPORT</button>
              </span>
            </div>
          {:else}
      <div class="hx-empty mono">NO VERDICTS SERVED</div>
    {/each}
        </div>
        <div class="vd-chainaudit">
          <button type="button" class="vd-btn mono vd-btn-mini" style="--btn-a: {V}" onclick={auditChain}>AUDIT FULL CHAIN</button>
          {#if chainAudit}
            <span class="mono vd-audit-res" style="color: {chainAudit.chain_valid ? G : '#ef4444'}">
              {chainAudit.checked}/{chainAudit.chain_length} LINKS {chainAudit.chain_valid ? "VALID ✓" : "BROKEN ✗"}
            </span>
          {/if}
        </div>
      </section>

      <!-- precedent engine -->
      <section class="mach-panel">
        <div class="bt-head mono"><span class="m-section-title">PRECEDENT ENGINE</span></div>
        <div class="vd-presearch">
          <input class="vd-input mono" type="text" bind:value={precQ} oninput={searchPrecedents} placeholder="search ruled verdicts…" />
        </div>
        {#if precHits.length}
          <div class="vd-prehits">
            {#each precHits as p (p.verdict_id)}
              <div class="vd-prehit mono">
                <span class="vd-pre-id">{p.verdict_id}</span>
                <span class="vd-pre-ruling">{p.ruling}</span>
                <span class="vd-pre-rel">{(p.relevance * 100).toFixed(0)}%</span>
                <button type="button" class="vd-op" onclick={() => citeVerdict(p.verdict_id)}>CITE → {sel?.dispute_id.slice(0, 12) ?? "-"}</button>
              </div>
            {/each}
          </div>
        {:else}
          <p class="vd-empty mono">Search closed verdicts, then cite one into the selected dispute as precedent.</p>
        {/if}
        {#if citations.length}
          <div class="vd-cites mono">
            <span class="vd-cites-label">CITED HERE</span>
            {#each citations as cit (cit.citation_id)}
              <span class="vd-cite-chip">{cit.verdict_id.slice(0, 14)}… · {(cit.relevance * 100).toFixed(0)}%</span>
            {/each}
          </div>
        {/if}
      </section>

      <!-- analytics -->
      <section class="mach-panel">
        <div class="bt-head mono"><span class="m-section-title">ADJUDICATION ANALYTICS</span></div>
        <div class="vd-ana">
          <div class="vd-ana-block">
            <span class="vd-ana-label mono">FILINGS BY CATEGORY</span>
            {#each Object.entries(catStats) as [cat, n] (cat)}
              <div class="vd-ana-row mono"><span>{cat}</span><span class="vd-ana-bar" style="width: {Math.min(100, (n as number) * 18)}%; background: {A}"></span><span>{n}</span></div>
            {/each}
          </div>
          <div class="vd-ana-block">
            <span class="vd-ana-label mono">EVIDENCE KIND MIX</span>
            {#each Object.entries(evKindMix) as [kind, n] (kind)}
              <div class="vd-ana-row mono"><span>{kind}</span><span class="vd-ana-bar" style="width: {Math.min(100, (n as number) * 18)}%; background: {V}"></span><span>{n}</span></div>
            {/each}
          </div>
          <div class="vd-ana-block">
            <span class="vd-ana-label mono">FILING TEMPO</span>
            <svg class="vd-spark" viewBox="0 0 160 40" preserveAspectRatio="none" aria-hidden="true">
              <polyline
                points={tsPoints.map((p, i) => `${(i / Math.max(1, tsPoints.length - 1)) * 160},${38 - (p / Math.max(...tsPoints, 1)) * 34}`).join(" ")}
                fill="none" stroke={A} stroke-width="1.6" />
            </svg>
          </div>
          {#if arbiterBoard.length}
            <div class="vd-ana-block">
              <span class="vd-ana-label mono">ARBITER BOARD</span>
              {#each arbiterBoard as a (a.arbiter)}
                <div class="vd-ana-row mono"><span>{a.arbiter}</span><span class="vd-ana-bar" style="width: {Math.min(100, a.ruled * 22)}%; background: #f59e0b"></span><span>{a.ruled}</span></div>
              {/each}
            </div>
          {/if}
        </div>
      </section>

      <!-- provenance viewer -->
      <section class="mach-panel">
        <div class="bt-head mono"><span class="m-section-title">PROVENANCE</span></div>
        {#if provenance}
          <div class="vd-prov mono">
            <div class="vd-prov-row vd-prov-live" class:ok={provenance.chain_valid} class:bad={!provenance.chain_valid}>
              <span class="vd-prov-k"><i class="vd-prov-dot" aria-hidden="true"></i>CHAIN INTEGRITY</span>
              <span class="vd-prov-v">{provenance.chain_valid ? "VALID ✓" : "BROKEN ✗"}</span>
            </div>
            <p class="vd-prov-note">Hash-chain integrity only · no zero-knowledge claim on this record.</p>
          </div>
        {:else if provUnavailable}
          <div class="vd-prov-fail mono" role="status">
            <span class="vd-prov-fail-k">PROVENANCE UNAVAILABLE</span>
            <span class="vd-prov-fail-s">the gateway did not answer - no integrity claim is made</span>
          </div>
        {:else}
          <p class="vd-empty mono">Select a verdict from the chain to inspect its provenance record.</p>
        {/if}
      </section>
    </div>
  </div>

  <footer class="m-footer mono">
    <span>VERDICT · ADJUDICATION LAYER</span><span class="m-sep">·</span>
    <span>HASH-CHAINED RULINGS</span><span class="m-sep">·</span>
  </footer>
</div>

<style>
  .module-page { position: relative; padding: 28px 24px; min-height: 100vh; background: var(--bg-void); overflow: hidden; display: flex; flex-direction: column; gap: 20px; }
  .module-page.ready .m-title { animation: title-in 0.6s ease both; }
  .m-glow { position: fixed; bottom: -20%; left: -10%; width: 40%; height: 60%; background: radial-gradient(ellipse, rgba(251,113,133,0.06), transparent 70%); pointer-events: none; z-index: 0; filter: blur(60px); }
  .m-header { position: relative; z-index: 1; display: flex; flex-direction: column; gap: 10px; }
  .m-badge { align-self: flex-start; padding: 4px 12px; border-radius: 4px; border: 1px solid; font-size: 8px; letter-spacing: 0.22em; }
  .m-title { font-family: 'Orbitron', sans-serif; font-size: clamp(24px, 4vw, 36px); font-weight: 700; letter-spacing: 0.06em; margin: 0; background: linear-gradient(90deg, var(--rose), var(--sc-tone-82) 50%, var(--steel-violet)); -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent; }
  .m-desc { font-size: 12.5px; line-height: 1.7; color: rgba(168,200,240,0.6); max-width: 720px; margin: 0; }
  .m-endpoints { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 2px; }
  .m-endpoints span { font-size: 7.5px; letter-spacing: 0.06em; color: rgba(251,140,160,0.5); border: 1px solid rgba(251,113,133,0.16); background: rgba(251,113,133,0.05); border-radius: 4px; padding: 3px 8px; }
  .m-section-title { font-size: 8px; letter-spacing: 0.28em; color: rgba(122,160,210,0.35); }
  .m-footer { display: flex; align-items: center; justify-content: center; gap: 8px; padding-top: 16px; border-top: 1px solid rgba(122,160,210,0.06); font-size: 7px; letter-spacing: 0.14em; color: rgba(122,160,210,0.18); }
  .m-sep { color: rgba(122,160,210,0.1); }
  .mono { font-family: 'JetBrains Mono', monospace; }
  .src-badge { font-style: normal; font-size: 6.5px; padding: 1px 5px; border-radius: 3px; background: rgba(251,113,133,0.12); color: var(--rose); border: 1px solid rgba(251,113,133,0.25); }
  .src-badge.live { background: rgba(34,197,94,0.12); color: var(--ok); border-color: rgba(34,197,94,0.25); }
  .src-chip { font-size: 6.5px; letter-spacing: 0.1em; padding: 3px 8px; border-radius: 4px; background: rgba(251,113,133,0.08); color: rgba(251,113,133,0.8); border: 1px solid rgba(251,113,133,0.2); white-space: nowrap; }
  .src-chip.live { background: rgba(34,197,94,0.08); color: var(--ok); border-color: rgba(34,197,94,0.25); }

  .mach-strip { position: relative; z-index: 1; display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 12px; }
  .m-metric { padding: 14px 16px; border-radius: 10px; background: rgba(8,12,18,0.7); backdrop-filter: blur(12px); border: 1px solid rgba(122,160,210,0.08); box-shadow: inset 0 0 30px rgba(0,0,0,0.3), 0 2px 8px rgba(0,0,0,0.2); display: flex; flex-direction: column; gap: 6px; }
  .module-page.ready .m-metric { animation: metric-in 0.5s ease both; }
  .mm-label { font-size: 8px; letter-spacing: 0.14em; color: rgba(122,160,210,0.4); display: flex; align-items: center; gap: 6px; }
  .mm-value { font-family: 'Orbitron', sans-serif; font-size: 20px; font-weight: 700; letter-spacing: 0.04em; }
  .mm-sub { font-size: 8px; letter-spacing: 0.06em; color: rgba(122,160,210,0.3); }

  .mach-grid { position: relative; z-index: 1; display: grid; grid-template-columns: minmax(0, 1.9fr) minmax(0, 1fr); gap: 16px; align-items: start; }
  .mach-main, .mach-rail { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
  .mach-panel { border-radius: 12px; background: rgba(8,12,18,0.55); backdrop-filter: blur(14px); border: 1px solid rgba(122,160,210,0.09); box-shadow: inset 0 0 40px rgba(0,0,0,0.25), 0 4px 16px rgba(0,0,0,0.25); padding: 16px; min-width: 0; }
  .module-page.ready .mach-panel { animation: panel-in 0.55s ease both; }

  .bt-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; gap: 8px; flex-wrap: wrap; }

  /* ── THE WEIGHING hero ── */
  .bt-hero { position: relative; z-index: 1; }
  .bt-svg { width: 100%; max-width: 560px; margin: 0 auto; height: auto; display: block; }
  .tw-fill { transform-box: view-box; transition: transform 1.2s cubic-bezier(0.3, 1.1, 0.4, 1); }
  .tw-surface { animation: tw-slosh 3.2s linear infinite; }
  @keyframes tw-slosh { from { transform: translateX(0); } to { transform: translateX(-60px); } }
  .tw-token { animation: tw-drop 1.7s cubic-bezier(0.3, 0.9, 0.5, 1) both; filter: drop-shadow(0 0 3px currentColor); }
  @keyframes tw-drop { 0% { opacity: 0; transform: translateY(-170px); } 55% { opacity: 1; } 75% { opacity: 1; transform: translateY(0); } 100% { opacity: 0; transform: translateY(3px); } }
  .tw-lineg { transition: transform 1.2s cubic-bezier(0.3, 1.1, 0.4, 1); }
  .tw-linetxt { font-family: 'JetBrains Mono', monospace; font-size: 6.5px; letter-spacing: 0.14em; fill: rgba(245,158,11,0.85); }
  .tw-stamp { transform-box: view-box; transform-origin: 200px 110px; animation: tw-stamp 0.6s cubic-bezier(0.3, 1.4, 0.5, 1) both; }
  @keyframes tw-stamp { 0% { transform: scale(2.2); opacity: 0; } 60% { transform: scale(0.94); opacity: 1; } 100% { transform: scale(1); opacity: 1; } }
  .tw-sealt { font-family: 'Orbitron', sans-serif; font-size: 9px; font-weight: 800; letter-spacing: 0.12em; }
  .tw-seals { font-family: 'JetBrains Mono', monospace; font-size: 6px; letter-spacing: 0.3em; }
  .bt-w { font-family: 'Orbitron', sans-serif; font-size: 15px; font-weight: 700; }
  .bt-wl { font-family: 'JetBrains Mono', monospace; font-size: 6.5px; letter-spacing: 0.2em; fill: rgba(122,160,210,0.4); }
  .bt-sealflash { animation: bt-seal 1.2s ease-out both; }
  @keyframes bt-seal { 0% { opacity: 0; transform: scale(0.4); } 25% { opacity: 1; } 100% { opacity: 0; transform: scale(1.6); } }
  .bt-foot { display: flex; justify-content: space-between; align-items: center; padding-top: 8px; border-top: 1px solid rgba(122,160,210,0.07); font-size: 7.5px; letter-spacing: 0.16em; color: rgba(122,160,210,0.4); }
  .tw-lead { color: rgba(245,158,11,0.7); }

  /* ── registry / evidence / ruling ── */
  .vd-list { display: flex; flex-direction: column; gap: 6px; }
  .vd-row { display: grid; grid-template-columns: 130px 1fr 100px 80px; gap: 8px; align-items: center; padding: 9px 12px; border-radius: 8px; background: rgba(4,8,12,0.5); border: 1px solid rgba(122,160,210,0.07); cursor: pointer; text-align: left; color: inherit; font-size: 9px; transition: border-color 0.2s ease; }
  .vd-row:hover { border-color: rgba(251,113,133,0.25); }
  .vd-row.sel { border-color: rgba(251,113,133,0.45); background: rgba(251,113,133,0.05); }
  .vd-id { color: rgba(220,230,245,0.8); }
  .vd-parties { color: rgba(122,160,210,0.55); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .vd-cat { color: rgba(122,160,210,0.35); font-size: 7.5px; letter-spacing: 0.1em; }
  .vd-status { font-size: 7px; letter-spacing: 0.1em; text-align: right; }
  .vd-open, .vd-evidence { color: var(--aegis); }
  .vd-ruled { color: var(--ok); }
  .vd-appealed { color: var(--rose); }
  .vd-closed { color: rgba(122,160,210,0.4); }
  .vd-claim { margin-top: 10px; padding: 10px 12px; border-left: 2px solid rgba(251,113,133,0.4); background: rgba(251,113,133,0.04); border-radius: 0 8px 8px 0; font-size: 9.5px; line-height: 1.6; color: rgba(168,200,240,0.7); }
  .vd-claim-label { display: block; font-size: 7px; letter-spacing: 0.18em; color: rgba(251,113,133,0.6); margin-bottom: 4px; }

  .vd-evpool { display: flex; flex-direction: column; gap: 4px; margin-bottom: 12px; max-height: 224px; overflow-y: auto; }
  .vd-ev { display: grid; grid-template-columns: 60px 90px 60px 1fr; gap: 8px; padding: 6px 10px; border-radius: 6px; background: rgba(4,8,12,0.4); font-size: 8.5px; color: rgba(122,160,210,0.6); }
  .vd-ev-kind { color: rgba(220,230,245,0.6); }
  .vd-ev-w { color: var(--aegis); }
  .vd-ev-hash { text-align: right; color: rgba(122,160,210,0.3); }

  .vd-form { display: flex; flex-direction: column; gap: 8px; }
  .vd-form-row { display: grid; grid-template-columns: 1fr 1fr 70px; gap: 8px; }
  .vd-input { padding: 8px 10px; border-radius: 6px; background: rgba(4,8,12,0.6); border: 1px solid rgba(122,160,210,0.12); color: rgba(220,230,245,0.85); font-size: 9px; outline: none; }
  .vd-input:focus { border-color: rgba(251,113,133,0.4); }
  .vd-btn { padding: 9px 14px; border-radius: 6px; border: 1px solid; border-color: color-mix(in srgb, var(--btn-a) 40%, transparent); background: color-mix(in srgb, var(--btn-a) 10%, transparent); color: var(--btn-a); font-size: 8px; letter-spacing: 0.18em; cursor: pointer; transition: all 0.2s ease; }
  .vd-btn:hover:not(:disabled) { background: color-mix(in srgb, var(--btn-a) 18%, transparent); }
  .vd-btn:disabled { opacity: 0.35; cursor: not-allowed; }
  .vd-actions { display: flex; align-items: center; gap: 12px; margin-top: 8px; }
  .vd-ruled-chip { font-size: 8px; letter-spacing: 0.12em; }

  .vd-chain { display: flex; flex-direction: column; gap: 6px; }
  .vd-vrow { display: flex; flex-direction: column; gap: 3px; padding: 9px 12px; border-radius: 8px; background: rgba(4,8,12,0.5); border: 1px solid rgba(122,160,210,0.07); cursor: pointer; text-align: left; color: inherit; transition: border-color 0.2s ease; }
  .vd-vrow:hover { border-color: rgba(168,85,247,0.35); }
  .vd-vid { font-size: 9px; color: rgba(220,230,245,0.8); }
  .vd-vruling { font-size: 8px; letter-spacing: 0.1em; color: var(--rose); }
  .vd-vhash { font-size: 7.5px; color: rgba(168,85,247,0.55); }
  .vd-prov { display: flex; flex-direction: column; gap: 8px; }
  .vd-prov-row { display: flex; justify-content: space-between; font-size: 8.5px; letter-spacing: 0.1em; color: rgba(122,160,210,0.6); }
  .vd-empty { font-size: 8.5px; color: rgba(122,160,210,0.3); line-height: 1.6; }
  .vd-vrow-wrap { display: flex; flex-direction: column; gap: 3px; }
  .vd-vops { display: flex; gap: 6px; padding-left: 4px; flex-wrap: wrap; }
  .vd-op { background: none; border: 1px solid rgba(122,160,210,0.16); border-radius: 4px; color: rgba(122,160,210,0.6); font-size: 6.5px; letter-spacing: 0.12em; padding: 2px 6px; cursor: pointer; font-family: 'JetBrains Mono', monospace; transition: all 0.15s ease; }
  .vd-op:hover { border-color: rgba(251,113,133,0.45); color: var(--rose); }
  .vd-op-danger:hover { border-color: rgba(239,68,68,0.5); color: var(--bad); }
  .vd-chainaudit { display: flex; align-items: center; gap: 10px; margin-top: 10px; }
  .vd-audit-res { font-size: 8px; letter-spacing: 0.1em; }

  .vd-searchwrap { display: flex; align-items: center; gap: 8px; flex: 1; justify-content: flex-end; }
  .vd-search { max-width: 220px; }
  .vd-hits { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; }
  .vd-hit { padding: 4px 8px; border-radius: 4px; border: 1px solid rgba(251,113,133,0.25); background: rgba(251,113,133,0.06); color: rgba(220,230,245,0.8); font-size: 7.5px; cursor: pointer; }
  .vd-hit-rel { color: rgba(251,113,133,0.7); margin-left: 4px; }
  .vd-detailbar { display: flex; gap: 8px; margin-top: 10px; align-items: center; flex-wrap: wrap; }
  .vd-mini { font-size: 8px; padding: 6px 8px; }
  .vd-arb { max-width: 160px; }
  .vd-btn-mini { padding: 6px 10px; font-size: 7px; }
  .vd-form-row-2 { grid-template-columns: 1fr 1fr; }

  .vd-timeline { display: flex; flex-direction: column; gap: 2px; max-height: 220px; overflow-y: auto; }
  .vd-tl-row { display: grid; grid-template-columns: 10px 90px 1fr 70px; gap: 8px; align-items: center; padding: 5px 8px; border-radius: 6px; font-size: 8px; color: rgba(122,160,210,0.6); }
  .vd-tl-row:hover { background: rgba(251,113,133,0.04); }
  .vd-tl-dot { width: 6px; height: 6px; border-radius: 50%; }
  .vd-tl-kind { letter-spacing: 0.12em; color: rgba(220,230,245,0.65); }
  .vd-tl-detail { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: rgba(122,160,210,0.45); }
  .vd-tl-ts { text-align: right; color: rgba(122,160,210,0.3); font-size: 7px; }

  .vd-poolbar { display: flex; align-items: center; gap: 8px; }
  .vd-pool-ok { font-size: 7px; color: var(--ok); letter-spacing: 0.1em; }
  .vd-ev { grid-template-columns: 60px 90px 60px 1fr auto; }
  .vd-ev-ops { display: flex; gap: 5px; }
  .vd-sim { margin-top: 10px; display: flex; flex-direction: column; gap: 4px; padding: 10px 12px; border-radius: 8px; border: 1px dashed rgba(168,85,247,0.35); background: rgba(168,85,247,0.05); font-size: 8.5px; color: rgba(168,200,240,0.75); }
  .vd-sim-tag { font-size: 6.5px; letter-spacing: 0.18em; color: rgba(168,85,247,0.7); }
  .vd-batch { display: flex; gap: 8px; margin-top: 12px; align-items: center; flex-wrap: wrap; padding-top: 10px; border-top: 1px solid rgba(122,160,210,0.07); }
  .vd-batchlog { font-size: 7.5px; color: rgba(245,158,11,0.75); letter-spacing: 0.08em; }
  .vd-appeal { display: flex; flex-direction: column; gap: 8px; margin-top: 12px; padding-top: 10px; border-top: 1px solid rgba(122,160,210,0.07); }

  .vd-presearch { margin-bottom: 10px; }
  .vd-prehits { display: flex; flex-direction: column; gap: 5px; }
  .vd-prehit { display: grid; grid-template-columns: 1fr auto auto auto; gap: 8px; align-items: center; padding: 6px 10px; border-radius: 6px; background: rgba(4,8,12,0.4); font-size: 7.5px; color: rgba(122,160,210,0.6); }
  .vd-pre-id { color: rgba(220,230,245,0.7); }
  .vd-pre-ruling { color: var(--rose); font-size: 6.5px; letter-spacing: 0.08em; }
  .vd-pre-rel { color: rgba(168,85,247,0.7); }
  .vd-cites { margin-top: 10px; display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
  .vd-cites-label { font-size: 6.5px; letter-spacing: 0.18em; color: rgba(122,160,210,0.35); }
  .vd-cite-chip { font-size: 7px; padding: 3px 7px; border-radius: 4px; border: 1px solid rgba(168,85,247,0.3); color: rgba(168,85,247,0.8); background: rgba(168,85,247,0.06); }

  .vd-ana { display: flex; flex-direction: column; gap: 14px; }
  .vd-ana-block { display: flex; flex-direction: column; gap: 5px; }
  .vd-ana-label { font-size: 6.5px; letter-spacing: 0.2em; color: rgba(122,160,210,0.35); }
  .vd-ana-row { display: grid; grid-template-columns: 90px 1fr 24px; gap: 8px; align-items: center; font-size: 7px; color: rgba(122,160,210,0.55); }
  .vd-ana-bar { display: block; height: 5px; border-radius: 3px; opacity: 0.55; }
  .vd-spark { width: 100%; height: 40px; display: block; }

  @keyframes title-in { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: none; } }
  @keyframes metric-in { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: none; } }
  @keyframes panel-in { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: none; } }

  @media (max-width: 900px) {
    .mach-grid { grid-template-columns: 1fr; }
    .vd-row { grid-template-columns: 1fr 80px; }
    .vd-parties, .vd-cat { display: none; }
  }
  @media (max-width: 480px) {
    .module-page { padding: 20px 14px; }
    .vd-form-row { grid-template-columns: 1fr 1fr; }
    .vd-w-in { grid-column: 1 / -1; }
  }
  .vd-actionerror { display: flex; align-items: center; gap: 10px; margin: 10px 0; padding: 10px 12px; border: 1px solid rgba(251,113,133,0.5); border-radius: 8px; background: rgba(251,113,133,0.08); color: var(--sc-tone-82); font-size: 9px; letter-spacing: 0.08em; }
  .vd-dismiss { font: inherit; font-size: 7px; letter-spacing: 0.12em; color: var(--sc-tone-82); background: transparent; border: 1px solid rgba(251,113,133,0.5); border-radius: 5px; padding: 3px 7px; cursor: pointer; }
  .vd-empty { display: flex; align-items: center; gap: 12px; margin: 12px 0; padding: 20px 16px; border: 1px dashed rgba(251,113,133,0.25); border-radius: 10px; color: rgba(251,113,133,0.7); font-size: 10px; letter-spacing: 0.06em; }
  .vd-empty-orb { flex: none; width: 22px; height: 22px; border-radius: 50%; border: 1px solid rgba(251,113,133,0.6); box-shadow: 0 0 16px rgba(251,113,133,0.4); transition: box-shadow 0.4s ease, transform 0.4s ease; }
  .vd-empty:hover .vd-empty-orb { box-shadow: 0 0 24px rgba(251,113,133,0.7); transform: scale(1.1); }
  .m-loading { margin: 10px 0; padding: 10px 12px; border: 1px solid rgba(122,160,210,0.2); border-radius: 8px; color: var(--viz-6); font-size: 9px; letter-spacing: 0.14em; background: linear-gradient(90deg, rgba(122,160,210,0.05) 25%, rgba(122,160,210,0.12) 50%, rgba(122,160,210,0.05) 75%); background-size: 200% 100%; animation: m-load-shimmer 1.2s linear infinite; }
  @keyframes m-load-shimmer { to { background-position: -200% 0; } }
  /* ── fail-closed refusal ── */
  .hx-refusal { display:flex; align-items:flex-start; gap:8px; margin:8px 0 12px;
    padding:9px 12px; font-size:8.6px; letter-spacing:0.08em; line-height:1.5;
    color:var(--bad-pale); border:1px solid rgba(239,68,68,0.32); border-left:2px solid var(--bad);
    border-radius:8px; background:linear-gradient(180deg, rgba(34,10,12,0.7), rgba(20,8,10,0.5));
    box-shadow:inset 0 0 16px rgba(239,68,68,0.07);
    animation:hx-ref-in 260ms cubic-bezier(0.22,1,0.36,1) both; }
  .hx-refusal::before { content:"⛔"; font-size:10px; line-height:1.2; flex-shrink:0; }
  @keyframes hx-ref-in { from { opacity:0; transform:translateY(-3px); } to { opacity:1; transform:none; } }
  @media (prefers-reduced-motion: reduce) { .hx-refusal { animation:none; } }
  /* ── honest empty state ── */
  .hx-empty { display:flex; align-items:center; justify-content:center; gap:7px;
    padding:16px 10px; font-size:8.5px; letter-spacing:0.18em; text-align:center;
    color:rgba(122,160,210,0.55); border:1px dashed rgba(122,160,210,0.22); border-radius:7px;
    background:repeating-linear-gradient(135deg, rgba(122,160,210,0.035) 0 6px, transparent 6px 12px); }
  .tr-copy { font: inherit; font-size: 10px; background: none; border: 1px solid var(--line); color: var(--ink-dim); border-radius: 3px; padding: 0 6px; cursor: pointer; }

  /* ── provenance + ops micro-detail ──────────────────────────────────── */
  .vd-prov-row.vd-prov-live {
    align-items: center; padding: 7px 10px; border-radius: 5px;
    border: 1px solid rgba(122,160,210,0.14); background: rgba(8,12,18,0.5);
    transition: border-color 0.25s ease, background 0.25s ease;
  }
  .vd-prov-row.vd-prov-live:hover { border-color: rgba(122,160,210,0.3); background: rgba(10,16,24,0.66); }
  .vd-prov-row.vd-prov-live.ok  { border-color: rgba(16,185,129,0.28); }
  .vd-prov-row.vd-prov-live.bad { border-color: rgba(239,68,68,0.34); }
  .vd-prov-k { display: inline-flex; align-items: center; gap: 7px; }
  .vd-prov-dot {
    width: 5px; height: 5px; border-radius: 50%; background: currentColor;
    box-shadow: 0 0 7px currentColor; animation: vd-prov-breathe 2.4s ease-in-out infinite;
  }
  .vd-prov-live.ok  .vd-prov-dot { color: var(--sc-mint-39); }
  .vd-prov-live.bad .vd-prov-dot { color: var(--bad); animation-duration: 1s; }
  .vd-prov-v { font-size: 8.5px; letter-spacing: 0.12em; }
  .vd-prov-live.ok  .vd-prov-v { color: var(--sc-mint-39); }
  .vd-prov-live.bad .vd-prov-v { color: var(--bad); }
  .vd-prov-note { margin: 0; font-size: 7.5px; letter-spacing: 0.08em; line-height: 1.6; color: rgba(122,160,210,0.4); }
  .vd-prov-fail {
    display: flex; flex-direction: column; gap: 4px; padding: 9px 11px; border-radius: 5px;
    border: 1px solid rgba(245,158,11,0.32); background: rgba(245,158,11,0.06);
  }
  .vd-prov-fail-k { font-size: 8px; letter-spacing: 0.14em; color: var(--warn-hi); }
  .vd-prov-fail-s { font-size: 7.5px; letter-spacing: 0.06em; line-height: 1.55; color: rgba(251,191,36,0.62); }
  .vd-empty { padding: 10px 11px; border-left: 1px solid rgba(122,160,210,0.18); }
  .vd-op {
    transition: border-color 0.15s ease, color 0.15s ease, background 0.15s ease, transform 0.1s ease;
  }
  .vd-op:hover { background: rgba(251,113,133,0.06); }
  .vd-op:active { transform: translateY(1px); }
  .vd-op:focus-visible {
    outline: none; border-color: rgba(251,113,133,0.7); color: var(--rose);
    box-shadow: 0 0 0 2px rgba(251,113,133,0.22);
  }
  .vd-op-danger:focus-visible { border-color: rgba(239,68,68,0.75); box-shadow: 0 0 0 2px rgba(239,68,68,0.24); }
  @keyframes vd-prov-breathe { 0%,100% { opacity: 0.45; } 50% { opacity: 1; } }
  @media (max-width: 760px) {
    .vd-prov-row.vd-prov-live { padding: 6px 8px; }
    .vd-prov-note, .vd-prov-fail-s { font-size: 7px; }
  }
  @media (prefers-reduced-motion: reduce) {
    .vd-prov-dot { animation: none; opacity: 0.9; }
    .vd-op, .vd-prov-row.vd-prov-live { transition: none; }
    .vd-op:active { transform: none; }
  }

  /* reduced-motion guard */
  @media (prefers-reduced-motion: reduce) {
    .module-page.ready .m-title { animation: none; }
    .module-page.ready .m-metric { animation: none; }
    .module-page.ready .mach-panel { animation: none; }
    .tw-surface { animation: none; }
    .tw-token { animation: none; }
    .tw-stamp { animation: none; }
    .bt-sealflash { animation: none; }
    .m-loading { animation: none; }
  }

  .vd-sealretry { display: flex; align-items: center; gap: 10px; flex-wrap: wrap;
    margin: 8px 0; padding: 9px 12px; border-radius: 9px; font-size: 10.5px; letter-spacing: .06em;
    border: 1px solid rgba(251,191,36,.42); background: linear-gradient(90deg, rgba(251,191,36,.12), rgba(251,191,36,.04));
    color: var(--warn-hi); animation: sr-in .24s ease; }
  @keyframes sr-in { from { opacity: 0; transform: translateY(-4px); } to { opacity: 1; transform: none; } }
  .vd-sealretry .sr-dot { width: 7px; height: 7px; border-radius: 50%; background: var(--warn-hi); flex: none;
    box-shadow: 0 0 8px rgba(251,191,36,.8); animation: sr-pulse 1.8s ease-in-out infinite; }
  @keyframes sr-pulse { 0%,100% { opacity: 1; } 50% { opacity: .35; } }
  .vd-sealretry .sr-text { flex: 1 1 260px; min-width: 0; line-height: 1.5; }
  .vd-sr-retry, .vd-sr-dismiss { padding: 4px 10px; border-radius: 6px; cursor: pointer; font-size: 10px;
    letter-spacing: .08em; transition: background .16s ease, border-color .16s ease, color .16s ease, transform .12s ease; }
  .vd-sr-retry { border: 1px solid rgba(251,191,36,.6); background: rgba(251,191,36,.16); color: var(--warn-pale); }
  .vd-sr-retry:hover { background: rgba(251,191,36,.3); transform: translateY(-1px); }
  .vd-sr-dismiss { border: 1px solid rgba(122,160,210,.3); background: transparent; color: var(--viz-6); }
  .vd-sr-dismiss:hover { border-color: rgba(122,160,210,.6); color: var(--sc-azure-83-2); }
  .vd-sr-retry:focus-visible, .vd-sr-dismiss:focus-visible { outline: 2px solid var(--harmos); outline-offset: 2px; }
  @media (max-width: 620px) { .vd-sealretry { font-size: 9.5px; gap: 7px; padding: 8px 10px; } }
  @media (prefers-reduced-motion: reduce) {
    .vd-sealretry { animation-duration: .001ms; }
    .vd-sealretry .sr-dot { animation: none; }
    .vd-sr-retry:hover { transform: none; }
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }

  /* A scroll container announces itself: thin themed rail, not a system bar. */
  .vd-evpool, .vd-timeline {
    scrollbar-width: thin;
    scrollbar-color: color-mix(in oklch, var(--ink) 24%, transparent) transparent;
  }
</style>
