<script lang="ts">
  import { onMount } from "svelte";
  import ProvChip from "../components/ProvChip.svelte";
  import { gateway } from "../lib/api";
  import { KUN_LAST_KNOWN, QUERY_CAP, KUN_LANE_SUMMARY, KUN_DERIVATION, KUN_DIGEST_CARD, CLASSICAL_LINE_BITS } from "../lib/kunNumbers";

  type KunTab = "overview" | "matrix" | "profiles" | "payload";
  type BarMode = "all" | "figure" | "ceilings";
  type MatrixFilter = "all" | "figure" | "ceilings";

  interface KunProfileRow {
    profile: string;
    status: string;
    reason: string;
    allowlisted_statements: string[];
    allowlist_size: number;
    verifier_gate: string | null;
  }

  interface KunCeilings {
    d11_commit_phase_bits: number | null;
    d11_quantum_bits: number | null;
    v4_commit_phase_bits: number | null;
    v4_digest_quantum_bits: number | null;
    v4_quantum_ceiling_bits: number | null;
    v4_measured_commit_phase_bits: number | null;
    v4_measured_quantum_ceiling_bits: number | null;
    q300_quantum_target_bits: number | null;
  }

  interface KunFigureBlock {
    end_to_end_bits: number | null;
    num_queries: number | null;
    proximity_bits: number | null;
    fs_bits: number | null;
    commit_bits: number | null;
    challenge_bits: number | null;
    hash_bits: number | null;
    digest: string | null;
    digest_bytes: number | null;
    source: string | null;
    claim_withdrawn: boolean | null;
  }

  interface KunClaimStatusResponse {
    profiles: KunProfileRow[];
    ceilings: KunCeilings;
    figure: KunFigureBlock;
    q300_allowlist_blocker: string | null;
    labels: string[];
    disclaimer: string;
    source_commit: string | null;
  }

  interface BarEntry {
    id: string;
    label: string;
    short: string;
    group: "figure" | "ceilings";
    value: number | null;
    accent: string;
    role: string;
    detail: string;
    bottleneck?: boolean;
    missingField?: string | null;
  }

  const endpointLabel = "/v1/kun/claim-status";
  const GAUGE_R = 54;
  const GAUGE_C = 2 * Math.PI * GAUGE_R;

  const AUDIT_DETAILS: Record<string, { area: string; summary: string; blocker: string }> = {
    "capacity-2304 sponge margin": {
      area: "HASH & SPONGE LAYER",
      summary: "Evaluates whether the sponge capacity leaves an acceptable security margin under quantum adversaries.",
      blocker: "Open audit check - margin proof not yet closed in the registry.",
    },
    "v4 query-index derivation audit": {
      area: "FIAT-SHAMIR DERIVATION",
      summary: "Audits how v4 derives query indices from the transcript to rule out correlation or grinding biases.",
      blocker: "Open audit check - derivation audit still pending sign-off.",
    },
    "batched-layer proofs": {
      area: "COMPOSITION LAYER",
      summary: "Verifies soundness across batched folding/opening layers without losing tightness against the end-to-end bound.",
      blocker: "Open audit check - batched-layer soundness proofs remain open.",
    },
  };

  let loading = $state(true);
  let error = $state("");
  let data = $state<KunClaimStatusResponse | null>(null);
  let asOf = $state("");
  let provenance = $state<"live" | "mock">("mock");
  let activeTab = $state<KunTab>("overview");
  let barMode = $state<BarMode>("all");
  let matrixFilter = $state<MatrixFilter>("all");
  let selectedId = $state<string>("proximity");
  let profileQuery = $state("");
  let profileFilter = $state<"all" | "withdrawn" | "verified">("all");
  let copyMsg = $state("");
  let openAudit = $state<string | null>(null);

  function num(v: unknown): number | null {
    return typeof v === "number" && Number.isFinite(v) ? v : null;
  }

  function strOrNull(v: unknown): string | null {
    return typeof v === "string" && v.trim().length > 0 ? v.trim() : null;
  }

  function boolOrNull(v: unknown): boolean | null {
    return typeof v === "boolean" ? v : null;
  }

  function fmtBits(v: number | null | undefined): string {
    if (typeof v !== "number" || !Number.isFinite(v)) return "not reported";
    if (Number.isInteger(v)) return `${v.toFixed(1)} bits`;
    return `${Number(v.toFixed(4))} bits`;
  }

  function fmtExact(v: number | null | undefined): string {
    if (typeof v !== "number" || !Number.isFinite(v)) return "not reported";
    if (Number.isInteger(v)) return `${v.toFixed(1)}`;
    return String(v);
  }

  function fmtFixed1(v: number | null | undefined): string {
    return typeof v === "number" && Number.isFinite(v) ? v.toFixed(1) : "not reported";
  }

  function fmtCompact(v: number | null | undefined, maxDecimals = 2): string {
    if (typeof v !== "number" || !Number.isFinite(v)) return "not reported";
    if (Number.isInteger(v)) return String(v);
    return Number(v.toFixed(maxDecimals)).toString();
  }

  function fmtInt(v: number | null | undefined): string {
    return typeof v === "number" && Number.isFinite(v) ? String(v) : "not reported";
  }

  function fmtBytes(v: number | null | undefined): string {
    return typeof v === "number" && Number.isFinite(v) ? `${v}-byte roots` : "not reported";
  }

  function parsePayload(raw: unknown): KunClaimStatusResponse {
    const rec = raw && typeof raw === "object" ? (raw as Record<string, unknown>) : {};
    const rawProfiles = Array.isArray(rec.profiles) ? rec.profiles : [];
    const profiles: KunProfileRow[] = rawProfiles
      .filter((item): item is Record<string, unknown> => Boolean(item) && typeof item === "object")
      .map((item) => ({
        profile: String(item.profile ?? ""),
        status: String(item.status ?? "NOT_CERTIFIABLE"),
        reason: String(item.reason ?? ""),
        allowlisted_statements: Array.isArray(item.allowlisted_statements)
          ? item.allowlisted_statements.map((s) => String(s))
          : [],
        allowlist_size: typeof item.allowlist_size === "number" ? item.allowlist_size : 0,
        verifier_gate: strOrNull(item.verifier_gate),
      }))
      .filter((p) => p.profile.length > 0);

    const rc = rec.ceilings && typeof rec.ceilings === "object" ? (rec.ceilings as Record<string, unknown>) : {};
    const rf = rec.figure && typeof rec.figure === "object" ? (rec.figure as Record<string, unknown>) : {};

    return {
      profiles,
      ceilings: {
        d11_commit_phase_bits: num(rc.d11_commit_phase_bits),
        d11_quantum_bits: num(rc.d11_quantum_bits),
        v4_commit_phase_bits: num(rc.v4_commit_phase_bits),
        v4_digest_quantum_bits: num(rc.v4_digest_quantum_bits),
        v4_quantum_ceiling_bits: num(rc.v4_quantum_ceiling_bits),
        v4_measured_commit_phase_bits: num(rc.v4_measured_commit_phase_bits),
        v4_measured_quantum_ceiling_bits: num(rc.v4_measured_quantum_ceiling_bits),
        q300_quantum_target_bits: num(rc.q300_quantum_target_bits),
      },
      figure: {
        end_to_end_bits: num(rf.end_to_end_bits),
        num_queries: num(rf.num_queries),
        proximity_bits: num(rf.proximity_bits),
        fs_bits: num(rf.fs_bits),
        commit_bits: num(rf.commit_bits),
        challenge_bits: num(rf.challenge_bits),
        hash_bits: num(rf.hash_bits),
        digest: strOrNull(rf.digest),
        digest_bytes: num(rf.digest_bytes),
        source: strOrNull(rf.source),
        claim_withdrawn: boolOrNull(rf.claim_withdrawn),
      },
      q300_allowlist_blocker: strOrNull(rec.q300_allowlist_blocker),
      labels: Array.isArray(rec.labels) ? rec.labels.map((s) => String(s)) : [],
      disclaimer: typeof rec.disclaimer === "string" ? rec.disclaimer : "",
      source_commit: strOrNull(rec.source_commit) ?? strOrNull(rec.commit) ?? strOrNull(rf.commit),
    };
  }

  const q300Row = $derived(data?.profiles.find((p) => p.profile === "KUN-Q300-EXP") ?? null);
  const isLive = $derived(!loading && provenance === "live" && data !== null);
  const isStaleFallback = $derived(!loading && provenance !== "live");
  const hasLiveFigure = $derived(isLive && data !== null && data.figure.end_to_end_bits !== null);

  const displayedFigureBits = $derived(
    hasLiveFigure && data ? data.figure.end_to_end_bits : KUN_LAST_KNOWN.end_to_end_bits,
  );
  const displayedNumQueries = $derived(
    hasLiveFigure && data ? data.figure.num_queries : KUN_LAST_KNOWN.num_queries,
  );
  const displayedProximity = $derived(
    hasLiveFigure && data ? data.figure.proximity_bits : KUN_LAST_KNOWN.proximity_bits,
  );
  const displayedFs = $derived(
    hasLiveFigure && data ? data.figure.fs_bits : KUN_LAST_KNOWN.fs_bits,
  );
  const displayedCommit = $derived(
    hasLiveFigure && data ? data.figure.commit_bits : KUN_LAST_KNOWN.commit_bits,
  );
  const displayedChallengeBits = $derived(
    hasLiveFigure && data ? data.figure.challenge_bits : KUN_LAST_KNOWN.challenge_bits,
  );
  const displayedHashBits = $derived(
    hasLiveFigure && data ? data.figure.hash_bits : KUN_LAST_KNOWN.hash_bits,
  );
  const displayedDigest = $derived(
    hasLiveFigure && data ? data.figure.digest : KUN_LAST_KNOWN.digest,
  );
  const displayedDigestBytes = $derived(
    hasLiveFigure && data ? data.figure.digest_bytes : KUN_LAST_KNOWN.digest_bytes,
  );
  const displayedSource = $derived(
    hasLiveFigure && data ? data.figure.source ?? data.source_commit : KUN_LAST_KNOWN.source,
  );

  const measuredQuantumCeiling = $derived(
    isLive && data
      ? data.ceilings.v4_measured_quantum_ceiling_bits
      : KUN_LAST_KNOWN.v4_measured_quantum_ceiling_bits,
  );
  const digestQuantumBits = $derived(
    isLive && data
      ? data.ceilings.v4_digest_quantum_bits
      : KUN_LAST_KNOWN.v4_digest_quantum_bits,
  );
  const measuredCommitPhaseField = $derived.by((): { value: number | null; missingField: string | null } => {
    const cVal = data?.ceilings.v4_measured_commit_phase_bits ?? null;
    if (typeof cVal === "number" && Number.isFinite(cVal)) {
      return { value: cVal, missingField: null };
    }
    const fVal = data?.ceilings.v4_commit_phase_bits ?? null;
    if (typeof fVal === "number" && Number.isFinite(fVal)) {
      return { value: fVal, missingField: null };
    }
    return {
      value: null,
      missingField: data ? "ceilings.v4_measured_commit_phase_bits" : "claim-status payload (ceilings.v4_measured_commit_phase_bits)",
    };
  });
  const measuredCommitPhase = $derived(measuredCommitPhaseField.value);

  const breakdownMin = $derived.by(() => {
    const terms = [displayedProximity, displayedFs, displayedCommit].filter(
      (v): v is number => typeof v === "number" && Number.isFinite(v),
    );
    return terms.length > 0 ? Math.min(...terms) : displayedFigureBits;
  });

  const bindingTermId = $derived.by((): "proximity" | "fs" | "commit" => {
    const terms: Array<["proximity" | "fs" | "commit", number | null]> = [
      ["proximity", displayedProximity],
      ["fs", displayedFs],
      ["commit", displayedCommit],
    ];
    let bestId: "proximity" | "fs" | "commit" = "proximity";
    let bestVal = Infinity;
    for (const [id, v] of terms) {
      if (typeof v === "number" && Number.isFinite(v) && v < bestVal) {
        bestVal = v;
        bestId = id;
      }
    }
    return bestId;
  });

  const digestCardCopy = $derived(
    displayedDigest === KUN_LAST_KNOWN.digest || !displayedDigest
      ? `${KUN_DIGEST_CARD.sponge_id} - ${KUN_DIGEST_CARD.capacity_bits} cap - ${KUN_DIGEST_CARD.output_bytes} B - claimable=${KUN_DIGEST_CARD.claimable}`
      : `${displayedDigest} - ${fmtBytes(displayedDigestBytes)}, classical ${fmtInt(displayedHashBits)}, quantum ${fmtBits(digestQuantumBits)}`,
  );

  const allBars = $derived.by((): BarEntry[] => [
    {
      id: "proximity",
      label: "Proximity Bound",
      short: "PROXIMITY",
      group: "figure",
      value: displayedProximity,
      accent: "var(--intel)",
      role: bindingTermId === "proximity"
        ? "Binding minimum term in end-to-end equation"
        : "Query-phase soundness term",
      detail: bindingTermId === "proximity"
        ? "Binding term among proximity, Fiat-Shamir, and commit bounds - directly caps the published end-to-end figure."
        : "Derived across the published query count (figure.num_queries).",
      bottleneck: bindingTermId === "proximity",
    },
    {
      id: "fs",
      label: "Fiat-Shamir (FS)",
      short: "FS BITS",
      group: "figure",
      value: displayedFs,
      accent: "var(--steel-violet)",
      role: bindingTermId === "fs"
        ? "Binding minimum term in end-to-end equation"
        : "Non-interactive transform bound",
      detail: "Transcript-hash binding bound for the non-interactive proof transform.",
      bottleneck: bindingTermId === "fs",
    },
    {
      id: "commit",
      label: "Commit Phase",
      short: "COMMIT",
      group: "figure",
      value: displayedCommit,
      accent: "var(--harmos)",
      role: bindingTermId === "commit"
        ? "Binding minimum term in end-to-end equation"
        : "Commitment-layer soundness term",
      detail: bindingTermId === "commit"
        ? "Binding term among proximity, Fiat-Shamir, and commit bounds - directly caps the published end-to-end figure."
        : "Merkle commitment soundness bound (hash_bits - 2*log2(QUERY_CAP)).",
      bottleneck: bindingTermId === "commit",
    },
    {
      id: "challenge",
      label: "Challenge Entropy",
      short: "CHALLENGE",
      group: "figure",
      value: displayedChallengeBits,
      accent: "var(--acc-soft)",
      role: "Upper transcript challenge bound",
      detail: "Challenge space width feeding the Fiat-Shamir transcript.",
    },
    {
      id: "hash",
      label: "Hash Width",
      short: "HASH BITS",
      group: "figure",
      value: displayedHashBits,
      accent: "var(--ok)",
      role: "Digest bit-length parameter",
      detail: "Bit width corresponding to the active digest format and root size.",
    },
    {
      id: "measured_q",
      label: "Measured Quantum Ceiling",
      short: "Q-MEASURED",
      group: "ceilings",
      value: measuredQuantumCeiling,
      accent: "var(--alert)",
      role: "Conservative measured ceiling - not certified",
      detail: "Published v4 measured quantum ceiling from registry ceilings.v4_measured_quantum_ceiling_bits.",
    },
    {
      id: "digest_q",
      label: "Digest Quantum Ceiling",
      short: "Q-DIGEST",
      group: "ceilings",
      value: digestQuantumBits,
      accent: "var(--aegis)",
      role: "Digest collision/preimage quantum bound",
      detail: "Digest-layer ceiling from registry ceilings.v4_digest_quantum_bits.",
    },
    {
      id: "commit_q",
      label: "Measured Commit-Phase Ceiling",
      short: "C-MEASURED",
      group: "ceilings",
      value: measuredCommitPhase,
      accent: "var(--amber)",
      role: measuredCommitPhaseField.missingField
        ? `Not reported - missing ${measuredCommitPhaseField.missingField}`
        : "Measured commit-phase ceiling",
      detail: measuredCommitPhaseField.missingField
        ? `Missing payload field: ${measuredCommitPhaseField.missingField}. Displayed with ProvChip (sim) until the endpoint reports it.`
        : "Live registry bound read from ceilings.v4_measured_commit_phase_bits (fallback ceilings.v4_commit_phase_bits).",
      missingField: measuredCommitPhaseField.missingField,
    },
  ]);

  const visibleBars = $derived(
    barMode === "all" ? allBars : allBars.filter((b) => b.group === barMode),
  );

  const maxBarVal = $derived.by(() => {
    const vals = allBars
      .map((b) => b.value)
      .filter((v): v is number => typeof v === "number" && Number.isFinite(v) && v > 0);
    return vals.length > 0 ? Math.max(...vals) * 1.06 : 1;
  });

  const selectedEntry = $derived(
    allBars.find((b) => b.id === selectedId) ?? allBars[0],
  );

  const gaugeRatio = $derived.by(() => {
    if (typeof displayedFigureBits !== "number" || !Number.isFinite(displayedFigureBits) || CLASSICAL_LINE_BITS <= 0) {
      return 0;
    }
    return Math.max(0.04, Math.min(1, displayedFigureBits / CLASSICAL_LINE_BITS));
  });

  const gaugeDashOffset = $derived(GAUGE_C * (1 - gaugeRatio));

  const matrixCards = $derived.by(() => {
    const base = allBars.map((b) => ({
      id: b.id,
      group: b.group,
      label: b.label,
      value: fmtBits(b.value),
      sub: b.role,
      accent: b.accent,
    }));
    const extras: { id: string; group: "figure" | "ceilings"; label: string; value: string; sub: string; accent: string }[] = [
      { id: "queries", group: "figure", label: "Query Count", value: fmtInt(displayedNumQueries), sub: "figure.num_queries", accent: "var(--intel)" },
      { id: "digest", group: "figure", label: "Digest & Root Size", value: displayedDigest ?? "not reported", sub: fmtBytes(displayedDigestBytes), accent: "var(--ok)" },
    ];
    if (isLive && data) {
      extras.push(
        { id: "v4_assumed", group: "ceilings", label: "v4 Assumed Quantum Ceiling", value: fmtBits(data.ceilings.v4_quantum_ceiling_bits), sub: "Live assumption ceiling", accent: "var(--aegis)" },
        { id: "q300_target", group: "ceilings", label: "Q300 Quantum Target", value: fmtBits(data.ceilings.q300_quantum_target_bits), sub: "Withdrawn profile target", accent: "var(--alert)" },
        { id: "d11_commit", group: "ceilings", label: "d11 Commit-Phase Bits", value: fmtBits(data.ceilings.d11_commit_phase_bits), sub: "Baseline d11 bound", accent: "var(--ink-dim)" },
        { id: "d11_quantum", group: "ceilings", label: "d11 Quantum Bits", value: fmtBits(data.ceilings.d11_quantum_bits), sub: "Baseline d11 bound", accent: "var(--ink-dim)" },
      );
    }
    const merged = [...base, ...extras];
    return matrixFilter === "all" ? merged : merged.filter((m) => m.group === matrixFilter);
  });

  const filteredProfiles = $derived.by(() => {
    const list = data?.profiles ?? [];
    const q = profileQuery.trim().toLowerCase();
    return list.filter((p) => {
      if (profileFilter === "verified" && p.status !== "verified") return false;
      if (profileFilter === "withdrawn" && p.status === "verified") return false;
      if (!q) return true;
      return (
        p.profile.toLowerCase().includes(q) ||
        p.reason.toLowerCase().includes(q) ||
        p.allowlisted_statements.some((s) => s.toLowerCase().includes(q))
      );
    });
  });

  const fallbackLabel = `${KUN_LAST_KNOWN.currency_label} · backend not running`;
  const figureCurrencyTag = $derived(
    hasLiveFigure
      ? `LIVE${displayedSource ? ` · ${displayedSource}` : ""}`
      : isLive
        ? `${fallbackLabel} (figure omitted)`
        : `${fallbackLabel} (${KUN_LAST_KNOWN.commit})`,
  );

  const chipSource = $derived<"live" | "sim" | "mock">(
    loading ? "sim" : provenance === "live" ? "live" : "mock",
  );
  const chipTitle = $derived(
    loading
      ? `Checking ${endpointLabel}`
      : provenance === "live"
        ? `Live read from ${endpointLabel}`
        : `${fallbackLabel} (${endpointLabel} unavailable)`,
  );

  const bannerWithdrawn = $derived(
    data?.figure.claim_withdrawn === true ||
      !q300Row ||
      q300Row.status !== "verified" ||
      q300Row.reason.toLowerCase().includes("claim withdrawn"),
  );
  const bannerStatus = $derived(
    bannerWithdrawn ? "NOT_CERTIFIABLE" : (q300Row?.status ?? "NOT_CERTIFIABLE"),
  );

  const payloadPreview = $derived(
    JSON.stringify(
      isLive && data
        ? data
        : {
            _provenance: fallbackLabel,
            _commit: KUN_LAST_KNOWN.commit,
            status: bannerStatus,
            claim_withdrawn: KUN_LAST_KNOWN.claim_withdrawn,
            figure: {
              end_to_end_bits: KUN_LAST_KNOWN.end_to_end_bits,
              num_queries: KUN_LAST_KNOWN.num_queries,
              proximity_bits: KUN_LAST_KNOWN.proximity_bits,
              fs_bits: KUN_LAST_KNOWN.fs_bits,
              commit_bits: KUN_LAST_KNOWN.commit_bits,
              challenge_bits: KUN_LAST_KNOWN.challenge_bits,
              hash_bits: KUN_LAST_KNOWN.hash_bits,
              digest: KUN_LAST_KNOWN.digest,
              digest_bytes: KUN_LAST_KNOWN.digest_bytes,
              source: KUN_LAST_KNOWN.source,
            },
            ceilings: {
              v4_measured_quantum_ceiling_bits: KUN_LAST_KNOWN.v4_measured_quantum_ceiling_bits,
              v4_digest_quantum_bits: KUN_LAST_KNOWN.v4_digest_quantum_bits,
              v4_measured_commit_phase_bits: KUN_LAST_KNOWN.v4_measured_commit_phase_bits,
            },
          },
      null,
      2,
    ),
  );

  function barPct(val: number | null): number {
    if (typeof val !== "number" || !Number.isFinite(val) || val <= 0 || maxBarVal <= 0) return 0;
    return Math.max(4, Math.min(100, (val / maxBarVal) * 100));
  }

  async function copyPayload(): Promise<void> {
    try {
      await navigator.clipboard.writeText(payloadPreview);
      copyMsg = "Copied snapshot JSON.";
      setTimeout(() => (copyMsg = ""), 1800);
    } catch {
      copyMsg = "Clipboard blocked - select text manually.";
    }
  }

  async function load(): Promise<void> {
    loading = true;
    error = "";
    try {
      const raw = await gateway.kun.claimStatus();
      data = parsePayload(raw);
      provenance = "live";
      asOf = new Date().toISOString();
    } catch (err) {
      data = null;
      provenance = "mock";
      error = err instanceof Error && err.message ? err.message : `Could not reach ${endpointLabel}`;
    } finally {
      loading = false;
    }
  }

  onMount(() => {
    void load();
  });
</script>

<main class="kun-shell" aria-label="KUN claim status registry">
  <div class="kun-wrap hud-panel hud-in spectral-border wipe-in">
    <!-- Top Monument Header -->
    <header class="kun-head">
      <div class="kun-head-left">
        <p class="kun-eyebrow mono">REGISTRY CLAIM OBSERVATORY · {endpointLabel}</p>
        <h1 class="kun-title font-display">KUN <span class="spectral-text">CLAIM STATUS</span></h1>
        <p class="harmos-plain-sub" data-plain-subtitle="1">Current audit standing with measured ceilings, digest parameters, and open checks listed plainly.</p>
      </div>
      <div class="kun-head-actions">
        <ProvChip source={chipSource} title={chipTitle} />
        <span class="state-pill mono" class:is-live={isLive} class:is-offline={isStaleFallback} aria-live="polite">
          {#if loading}
            CHECKING…
          {:else if isLive}
            LIVE REGISTRY
          {:else}
            {fallbackLabel}
          {/if}
        </span>
        <button type="button" class="k-btn mono" onclick={() => void load()} disabled={loading}>
          {loading ? "PROBING…" : "REFRESH"}
        </button>
        <button type="button" class="k-btn k-btn-quiet mono" onclick={() => void copyPayload()}>
          {copyMsg ? "COPIED ✓" : "COPY JSON"}
        </button>
      </div>
    </header>
    <div class="kun-params mono" aria-label="KUN parameters and derivation">
      <span>figure <strong>{displayedFigureBits !== null ? displayedFigureBits.toFixed(1) : "-"}</strong></span>
      <span>{KUN_DERIVATION}</span>
      <span>QUERY_CAP = <strong>{QUERY_CAP}</strong> (the largest query count any verifier accepts)</span>
      <span>{KUN_LANE_SUMMARY}</span>
    </div>

    <!-- Hero Monument: Radial Gauge + Standing & Disclosure -->
    <section class="kun-hero" aria-label="Published figure and standing">
      <div class="gauge-card">
        <svg class="gauge-svg" viewBox="0 0 140 140" aria-hidden="true">
          <circle class="gauge-ring-bg" cx="70" cy="70" r={GAUGE_R} />
          <circle class="gauge-ring-tick" cx="70" cy="70" r="62" />
          <circle
            class="gauge-ring-val"
            cx="70"
            cy="70"
            r={GAUGE_R}
            stroke-dasharray={GAUGE_C}
            stroke-dashoffset={gaugeDashOffset}
            transform="rotate(-90 70 70)"
          />
          <circle class="gauge-ring-ceil" cx="70" cy="70" r="42" />
        </svg>
        <div class="gauge-center">
          <span class="gauge-k mono">END-TO-END</span>
          <strong class="gauge-num font-display">{fmtFixed1(displayedFigureBits)}</strong>
          <span class="gauge-u mono">BITS</span>
        </div>
      </div>

      <div class="hero-dossier">
        <div class="dossier-badges">
          <span class="standing-pill mono is-alert">{bannerStatus}</span>
          <span class="standing-pill mono is-dim">KUN-Q300-EXP{bannerWithdrawn ? " · claim withdrawn" : ""}</span>
          <span class="standing-pill mono is-intel">{displayedDigest ?? "not reported"}</span>
          <span class="standing-pill mono is-soft">{fmtBytes(displayedDigestBytes)}</span>
        </div>

        <p class="dossier-lead">
          Figure published: <strong>{fmtFixed1(displayedFigureBits)} bits end-to-end</strong>. 512-bit quantum claim WITHDRAWN (open obligations: H1, H2a, H2b, H3); Q300 remains NOT_CERTIFIABLE / "claim withdrawn" while capacity-2304 sponge margin, v4 query-index derivation audit, and batched-layer proofs stay open.
        </p>

        <div class="hero-equation mono">
          <span class="eq-k">BOUND</span>
          <span class="eq-v">
            <span class:is-binding={bindingTermId === "proximity"}>proximity <strong>{fmtCompact(displayedProximity, 2)}</strong>{#if bindingTermId === "proximity"} <em>(BINDING)</em>{/if}</span>
            · <span class:is-binding={bindingTermId === "fs"}>FS <strong>{fmtCompact(displayedFs, 4)}</strong>{#if bindingTermId === "fs"} <em>(BINDING)</em>{/if}</span>
            · <span class:is-binding={bindingTermId === "commit"}>commit <strong>{fmtCompact(displayedCommit, 2)}</strong>{#if bindingTermId === "commit"} <em>(BINDING)</em>{/if}</span>
            → min = <strong>{fmtFixed1(breakdownMin)}</strong>;
            digest_bytes <strong>{fmtInt(displayedDigestBytes)}</strong>,
            hash_bits <strong>{fmtInt(displayedHashBits)}</strong>,
            challenge_bits <strong>{fmtCompact(displayedChallengeBits, 2)}</strong>.
          </span>
        </div>

        <div class="hero-equation mono" aria-label="Active KUN digest specification">
          <span class="eq-k">DIGEST</span>
          <span class="eq-v">{digestCardCopy}</span>
        </div>

        <div class="hero-strip mono">
          <div><span class="hs-k">QUERIES</span><b>{fmtInt(displayedNumQueries)}</b></div>
          <div><span class="hs-k">MEASURED CEILING</span><b class="tone-alert">{fmtBits(measuredQuantumCeiling)}</b></div>
          <div><span class="hs-k">DIGEST CEILING</span><b class="tone-aegis">{fmtBits(digestQuantumBits)}</b></div>
          <div><span class="hs-k">SOURCE</span><b>{displayedSource ?? "not reported"}</b></div>
        </div>

        {#if q300Row?.reason}
          <p class="dossier-reason mono">{q300Row.reason}</p>
        {:else if data?.q300_allowlist_blocker}
          <p class="dossier-reason mono">{data.q300_allowlist_blocker}</p>
        {/if}
      </div>
    </section>

    {#if isStaleFallback && error}
      <div class="fallback-strip mono" role="alert">
        <span class="fb-dot" aria-hidden="true"></span>
        <span><strong>{fallbackLabel}</strong> - {error}. Displaying snapshot commit {KUN_LAST_KNOWN.commit} ({KUN_LAST_KNOWN.landing}); click REFRESH once the gateway restarts.</span>
      </div>
    {:else if loading}
      <div class="fallback-strip is-loading mono" role="status" aria-busy="true">
        Probing {endpointLabel} for live registry claim status…
      </div>
    {/if}

    <!-- Interactive Workspace Tabs -->
    <nav class="kun-tabs mono" aria-label="KUN views">
      {#each [
        ["overview", "OVERVIEW & BREAKDOWN"],
        ["matrix", "METRICS MATRIX"],
        ["profiles", `PROFILES (${data?.profiles.length ?? 0})`],
        ["payload", "RAW PAYLOAD"],
      ] as [id, label] (id)}
        <button
          type="button"
          class="k-tab"
          class:is-active={activeTab === id}
          onclick={() => (activeTab = id as KunTab)}
        >{label}</button>
      {/each}
      {#if copyMsg}<span class="copy-toast mono">{copyMsg}</span>{/if}
    </nav>

    <!-- TAB 1: OVERVIEW & INTERACTIVE BREAKDOWN -->
    {#if activeTab === "overview"}
      <section class="kun-panel-grid" aria-label="Interactive soundness visualizer">
        <div class="viz-card">
          <div class="viz-head">
            <div>
              <h2 class="k-sec-title mono">MARGIN &amp; CEILING VISUALIZER</h2>
              <span class="k-sec-sub mono">Select any bar to inspect its exact bound and role</span>
            </div>
            <div class="seg-group mono" role="group" aria-label="Filter bars">
              {#each [["all", "ALL"], ["figure", "FIGURE"], ["ceilings", "CEILINGS"]] as [m, lbl] (m)}
                <button
                  type="button"
                  class="seg-btn"
                  class:is-active={barMode === m}
                  onclick={() => (barMode = m as BarMode)}
                >{lbl}</button>
              {/each}
            </div>
          </div>

          <div class="bar-list">
            {#each visibleBars as bar (bar.id)}
              <button
                type="button"
                class="bar-row"
                class:is-selected={selectedId === bar.id}
                class:is-bottleneck={Boolean(bar.bottleneck)}
                title={bar.missingField ? `Missing field: ${bar.missingField}` : undefined}
                onclick={() => (selectedId = bar.id)}
                onpointerenter={() => (selectedId = bar.id)}
              >
                <div class="bar-meta mono">
                  <span class="bar-name">
                    {bar.short}
                    {#if bar.bottleneck}<em class="min-tag">BINDING</em>{/if}
                    {#if bar.missingField}<ProvChip source="sim" />{/if}
                  </span>
                  <span class="bar-val" title={bar.missingField ? `Missing field: ${bar.missingField}` : undefined}>{fmtBits(bar.value)}</span>
                </div>
                <div class="bar-track" aria-hidden="true">
                  <div
                    class="bar-fill"
                    style="width: {barPct(bar.value)}%; --bar-c: {bar.accent};"
                  ></div>
                </div>
              </button>
            {/each}
          </div>
        </div>

        <aside class="inspector-card" aria-label="Selected metric inspector">
          <div class="insp-top mono">
            <span class="insp-k">SELECTED TERM</span>
            <span class="insp-grp" style="color: {selectedEntry.accent};">{selectedEntry.group.toUpperCase()}</span>
          </div>
          <h3 class="insp-title font-display">{selectedEntry.label}</h3>
          <div class="insp-val mono" style="color: {selectedEntry.accent};" title={selectedEntry.missingField ? `Missing field: ${selectedEntry.missingField}` : undefined}>
            {fmtBits(selectedEntry.value)}
            {#if selectedEntry.missingField} <ProvChip source="sim" />{/if}
          </div>
          <div class="insp-exact mono">Exact value: <strong>{fmtExact(selectedEntry.value)}</strong></div>
          <p class="insp-detail">{selectedEntry.detail}</p>
          <dl class="insp-dl mono">
            <dt>ROLE</dt>
            <dd>{selectedEntry.role}</dd>
            <dt>SOURCE</dt>
            <dd>{figureCurrencyTag}</dd>
            <dt>CERTIFIED</dt>
            <dd>NO · {bannerStatus}</dd>
          </dl>
        </aside>
      </section>

      <section class="audit-block" aria-label="Open audit checks">
        <div class="viz-head">
          <div>
            <h2 class="k-sec-title mono">WHY CLAIM IS WITHDRAWN · OPEN AUDIT CHECKS</h2>
            <span class="k-sec-sub mono">Click a gate card to expand details</span>
          </div>
          <span class="standing-pill mono is-alert">NOT CERTIFIED</span>
        </div>
        <div class="audit-grid">
          {#each KUN_LAST_KNOWN.open_items as item (item)}
            {@const info = AUDIT_DETAILS[item] ?? { area: "AUDIT GATE", summary: "Open verification item keeping this claim withdrawn.", blocker: "Pending closure." }}
            {@const isOpen = openAudit === item}
            <button
              type="button"
              class="audit-card"
              class:is-open={isOpen}
              onclick={() => (openAudit = isOpen ? null : item)}
            >
              <div class="ac-top mono">
                <span class="ac-area">{info.area}</span>
                <span class="ac-state">OPEN {isOpen ? "−" : "+"}</span>
              </div>
              <div class="ac-title">{item}</div>
              {#if isOpen}
                <p class="ac-body">{info.summary}</p>
                <p class="ac-blocker mono">{info.blocker}</p>
              {/if}
            </button>
          {/each}
        </div>
      </section>
    {/if}

    <!-- TAB 2: METRICS MATRIX -->
    {#if activeTab === "matrix"}
      <section class="matrix-sec" aria-label="Full metrics matrix">
        <div class="viz-head">
          <h2 class="k-sec-title mono">FIGURE &amp; CEILINGS MATRIX</h2>
          <div class="seg-group mono" role="group" aria-label="Filter metrics">
            {#each [["all", "ALL"], ["figure", "FIGURE"], ["ceilings", "CEILINGS"]] as [m, lbl] (m)}
              <button
                type="button"
                class="seg-btn"
                class:is-active={matrixFilter === m}
                onclick={() => (matrixFilter = m as MatrixFilter)}
              >{lbl}</button>
            {/each}
          </div>
        </div>
        <div class="matrix-grid">
          {#each matrixCards as card (card.id)}
            <div class="m-card" style="--mc: {card.accent};">
              <span class="m-lbl mono">{card.label}</span>
              <strong class="m-val mono">{card.value}</strong>
              <span class="m-sub mono">{card.sub}</span>
            </div>
          {/each}
        </div>
      </section>
    {/if}

    <!-- TAB 3: PROFILES & GATE -->
    {#if activeTab === "profiles"}
      <section class="profiles-sec" aria-label="Registered profiles">
        <div class="viz-head">
          <h2 class="k-sec-title mono">REGISTERED PROFILES</h2>
          <div class="prof-controls">
            <input
              type="search"
              class="k-input mono"
              bind:value={profileQuery}
              placeholder="Filter profiles or statements…"
              aria-label="Filter profiles"
            />
            <div class="seg-group mono" role="group" aria-label="Profile status filter">
              {#each [["all", "ALL"], ["withdrawn", "NOT CERT"], ["verified", "VERIFIED"]] as [f, lbl] (f)}
                <button
                  type="button"
                  class="seg-btn"
                  class:is-active={profileFilter === f}
                  onclick={() => (profileFilter = f as "all" | "withdrawn" | "verified")}
                >{lbl}</button>
              {/each}
            </div>
          </div>
        </div>

        {#if !isLive}
          <div class="empty-box mono">
            {fallbackLabel} - live profile rows load once {endpointLabel} responds. Snapshot commit: {KUN_LAST_KNOWN.commit}.
          </div>
        {:else if filteredProfiles.length === 0}
          <div class="empty-box mono">No profiles match your filter.</div>
        {:else}
          <div class="prof-cards">
            {#each filteredProfiles as row (row.profile)}
              <article class="prof-card" class:is-withdrawn={row.status !== "verified"}>
                <div class="pc-head">
                  <h3 class="pc-name font-display">{row.profile}</h3>
                  <span class="standing-pill mono" class:is-alert={row.status !== "verified"} class:is-ok={row.status === "verified"}>{row.status}</span>
                </div>
                <p class="pc-reason">{row.reason}</p>
                <dl class="pc-dl mono">
                  <dt>GATE</dt>
                  <dd>{row.verifier_gate ?? "none"}</dd>
                  <dt>ALLOWLIST</dt>
                  <dd>{row.allowlist_size}</dd>
                  <dt>STATEMENTS</dt>
                  <dd>{row.allowlisted_statements.length ? row.allowlisted_statements.join(", ") : "none"}</dd>
                </dl>
              </article>
            {/each}
          </div>
        {/if}

        {#if data?.disclaimer}
          <p class="disclaimer mono"><strong>REGISTRY DISCLAIMER:</strong> {data.disclaimer}</p>
        {/if}
      </section>
    {/if}

    <!-- TAB 4: RAW PAYLOAD -->
    {#if activeTab === "payload"}
      <section class="payload-sec" aria-label="Raw registry payload">
        <div class="viz-head">
          <div>
            <h2 class="k-sec-title mono">{isLive ? "LIVE RESPONSE JSON" : "FALLBACK SNAPSHOT JSON (NOT LIVE)"}</h2>
            <span class="k-sec-sub mono">{isLive && asOf ? `Captured ${asOf}` : fallbackLabel}</span>
          </div>
          <button type="button" class="k-btn mono" onclick={() => void copyPayload()}>
            {copyMsg ? "COPIED ✓" : "COPY JSON"}
          </button>
        </div>
        <pre class="json-box mono">{payloadPreview}</pre>
      </section>
    {/if}

    <footer class="kun-foot mono">
      <span>HARMOS · KUN REGISTRY</span>
      <span>{isLive && asOf ? `LIVE READ ${asOf}` : `${fallbackLabel} · ${KUN_LAST_KNOWN.commit}`}</span>
    </footer>
  </div>
</main>

<style>
  .kun-shell {
    position: relative;
    min-height: 100vh;
    width: 100%;
    padding: clamp(18px, 3vh, 36px) clamp(14px, 3.5vw, 42px) 108px;
    color: var(--ink-hi, var(--ink));
    background:
      radial-gradient(circle at 50% 24%, transparent 280px, rgba(103, 232, 249, 0.045) 281px, transparent 282px),
      radial-gradient(circle at 50% 24%, transparent 430px, rgba(168, 85, 247, 0.035) 431px, transparent 432px),
      linear-gradient(rgba(103, 232, 249, 0.03), rgba(103, 232, 249, 0.03)) 50% 0 / 1px 100% no-repeat;
    z-index: 0;
  }
  .kun-shell::before {
    content: "";
    position: fixed;
    inset: -20%;
    z-index: -2;
    pointer-events: none;
    filter: blur(95px);
    background:
      radial-gradient(36% 28% at 16% 18%, rgba(0, 229, 255, 0.14), transparent 70%),
      radial-gradient(34% 28% at 86% 20%, rgba(168, 85, 247, 0.12), transparent 70%),
      radial-gradient(38% 30% at 50% 96%, rgba(245, 158, 11, 0.08), transparent 70%);
  }
  .kun-shell::after {
    content: "";
    position: fixed;
    left: -20%;
    right: -20%;
    bottom: -6%;
    height: 40vh;
    z-index: -1;
    pointer-events: none;
    background:
      linear-gradient(rgba(0, 229, 255, 0.05) 1px, transparent 1px) 0 0 / 48px 48px,
      linear-gradient(90deg, rgba(0, 229, 255, 0.05) 1px, transparent 1px) 0 0 / 48px 48px;
    transform: perspective(500px) rotateX(62deg);
    transform-origin: center bottom;
    opacity: 0.45;
  }

  .kun-wrap {
    max-width: 1180px;
    margin: 0 auto;
    padding: clamp(18px, 3vw, 30px);
    border-radius: 14px;
    background: linear-gradient(180deg, rgba(10, 14, 24, 0.88), rgba(6, 9, 16, 0.92));
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    display: flex;
    flex-direction: column;
    gap: 20px;
  }

  .kun-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: flex-start;
    gap: 16px;
    padding-bottom: 16px;
    border-bottom: 1px solid var(--line);
  }
  .kun-eyebrow { margin: 0 0 6px; font-size: 9.5px; letter-spacing: 0.22em; color: var(--ink-faint); }
  .kun-title { margin: 0; font-size: clamp(22px, 3.2vw, 32px); letter-spacing: 0.08em; }
  .kun-head-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }

  .state-pill {
    font-size: 9.5px;
    letter-spacing: 0.14em;
    padding: 5px 10px;
    border-radius: 999px;
    border: 1px solid var(--line-strong, var(--line));
    color: var(--ink-dim);
    background: rgba(122, 160, 210, 0.08);
  }
  .state-pill.is-live { color: var(--ok); border-color: var(--ok); background: rgba(34, 197, 94, 0.12); }
  .state-pill.is-offline { color: var(--amber); border-color: var(--amber); background: rgba(245, 158, 11, 0.12); }

  .k-btn {
    font-size: 9.5px;
    letter-spacing: 0.16em;
    padding: 6px 12px;
    border-radius: 6px;
    border: 1px solid var(--acc);
    background: rgba(0, 229, 255, 0.1);
    color: var(--ink-hi, var(--ink));
    cursor: pointer;
    transition: background 0.2s ease, transform 0.16s ease, box-shadow 0.2s ease;
  }
  .k-btn:hover:not(:disabled) {
    background: rgba(0, 229, 255, 0.2);
    transform: translateY(-1px);
    box-shadow: 0 0 18px rgba(0, 229, 255, 0.24);
  }
  .k-btn-quiet { border-color: var(--line-strong, var(--line)); background: transparent; color: var(--ink-dim); }
  .k-btn:disabled { opacity: 0.5; cursor: wait; }

  /* Hero */
  .kun-hero {
    display: grid;
    grid-template-columns: 188px minmax(0, 1fr);
    gap: 20px;
    padding: 18px;
    border-radius: 12px;
    border: 1px solid rgba(103, 232, 249, 0.22);
    background: linear-gradient(135deg, rgba(16, 22, 36, 0.72), rgba(10, 12, 22, 0.85));
  }
  .gauge-card {
    position: relative;
    width: 170px;
    height: 170px;
    margin: auto;
    display: grid;
    place-items: center;
  }
  .gauge-svg { width: 100%; height: 100%; overflow: visible; }
  .gauge-ring-bg { fill: none; stroke: rgba(122, 160, 210, 0.16); stroke-width: 8; }
  .gauge-ring-tick { fill: none; stroke: rgba(103, 232, 249, 0.25); stroke-width: 1; stroke-dasharray: 2 7; }
  .gauge-ring-ceil { fill: none; stroke: rgba(245, 158, 11, 0.25); stroke-width: 1.5; stroke-dasharray: 6 6; }
  .gauge-ring-val {
    fill: none;
    stroke: var(--harmos, var(--intel));
    stroke-width: 8;
    stroke-linecap: round;
    transition: stroke-dashoffset 0.55s ease;
    filter: drop-shadow(0 0 10px rgba(0, 229, 255, 0.45));
  }
  .gauge-center {
    position: absolute;
    inset: 0;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    pointer-events: none;
  }
  .gauge-k { font-size: 8px; letter-spacing: 0.2em; color: var(--ink-faint); }
  .gauge-num { font-size: 28px; line-height: 1.1; color: var(--ink-hi, var(--ink)); font-variant-numeric: tabular-nums; }
  .gauge-u { font-size: 9px; letter-spacing: 0.22em; color: var(--acc-soft, var(--intel)); }

  .hero-dossier { display: flex; flex-direction: column; gap: 12px; min-width: 0; }
  .dossier-badges { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
  .standing-pill {
    font-size: 9px;
    letter-spacing: 0.15em;
    padding: 4px 9px;
    border-radius: 4px;
    border: 1px solid var(--line);
    color: var(--ink-dim);
    background: rgba(122, 160, 210, 0.08);
  }
  .standing-pill.is-alert { color: var(--amber); border-color: rgba(245, 158, 11, 0.55); background: rgba(245, 158, 11, 0.1); }
  .standing-pill.is-intel { color: var(--acc-soft, var(--intel)); border-color: rgba(103, 232, 249, 0.4); }
  .standing-pill.is-ok { color: var(--ok); border-color: rgba(34, 197, 94, 0.5); }
  .standing-pill.is-soft { color: var(--ink); border-color: var(--line-strong, var(--line)); }
  .standing-pill.is-dim { color: var(--alert); border-color: rgba(239, 68, 68, 0.42); background: rgba(239, 68, 68, 0.08); }

  .dossier-lead { margin: 0; font-size: 13.5px; line-height: 1.6; color: var(--ink); }
  .hero-equation {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 10px;
    padding: 10px 12px;
    border-radius: 8px;
    border: 1px solid rgba(168, 85, 247, 0.28);
    background: rgba(168, 85, 247, 0.06);
    font-size: 11px;
    line-height: 1.55;
  }
  .eq-k { font-size: 9px; letter-spacing: 0.18em; color: var(--harmos, var(--intel)); }
  .eq-v { color: var(--ink); word-break: break-word; }

  .hero-strip {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
    gap: 8px;
  }
  .hero-strip > div {
    padding: 9px 11px;
    border-radius: 8px;
    border: 1px solid var(--line);
    background: rgba(122, 160, 210, 0.05);
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  .hs-k { font-size: 8.5px; letter-spacing: 0.16em; color: var(--ink-faint); }
  .hero-strip b { font-size: 12px; color: var(--ink-hi, var(--ink)); word-break: break-word; }
  .hero-strip b.tone-alert { color: var(--alert); }
  .hero-strip b.tone-aegis { color: var(--aegis); }

  .dossier-reason {
    margin: 0;
    padding: 8px 10px;
    border-radius: 6px;
    font-size: 10.5px;
    color: var(--ink-dim);
    background: rgba(122, 160, 210, 0.05);
    border: 1px solid var(--line);
  }

  .fallback-strip {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 10px 14px;
    border-radius: 8px;
    border: 1px solid rgba(245, 158, 11, 0.38);
    background: rgba(245, 158, 11, 0.07);
    color: var(--amber);
    font-size: 11px;
    line-height: 1.5;
  }
  .fallback-strip.is-loading { border-color: rgba(0, 229, 255, 0.35); color: var(--intel); background: rgba(0, 229, 255, 0.06); }
  .fb-dot { width: 8px; height: 8px; border-radius: 50%; background: var(--amber); flex-shrink: 0; }

  /* Tabs */
  .kun-tabs {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
    border-bottom: 1px solid var(--line);
    padding-bottom: 10px;
  }
  .k-tab {
    font: inherit;
    font-size: 10px;
    letter-spacing: 0.16em;
    padding: 7px 14px;
    border-radius: 6px;
    border: 1px solid var(--line);
    background: transparent;
    color: var(--ink-dim);
    cursor: pointer;
    transition: border-color 0.2s ease, color 0.2s ease, background 0.2s ease;
  }
  .k-tab:hover { color: var(--ink-hi, var(--ink)); border-color: rgba(103, 232, 249, 0.45); }
  .k-tab.is-active {
    color: var(--ink-hi, var(--ink));
    border-color: var(--acc);
    background: rgba(0, 229, 255, 0.12);
  }
  .copy-toast { margin-left: auto; font-size: 10px; color: var(--ok); }

  /* Visualizer & Inspector */
  .kun-panel-grid {
    display: grid;
    grid-template-columns: minmax(0, 1.45fr) minmax(260px, 0.9fr);
    gap: 16px;
  }
  .viz-card, .inspector-card, .matrix-sec, .profiles-sec, .payload-sec, .audit-block {
    padding: 16px;
    border-radius: 10px;
    border: 1px solid var(--line);
    background: rgba(10, 15, 26, 0.65);
    display: flex;
    flex-direction: column;
    gap: 14px;
  }
  .viz-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
  }
  .k-sec-title { margin: 0; font-size: 10.5px; letter-spacing: 0.2em; color: var(--ink-hi, var(--ink)); }
  .k-sec-sub { display: block; font-size: 10px; color: var(--ink-faint); margin-top: 2px; }

  .seg-group { display: inline-flex; border: 1px solid var(--line); border-radius: 6px; overflow: hidden; }
  .seg-btn {
    font: inherit;
    font-size: 9px;
    letter-spacing: 0.14em;
    padding: 5px 10px;
    border: none;
    background: transparent;
    color: var(--ink-dim);
    cursor: pointer;
    transition: background 0.16s ease, color 0.16s ease;
  }
  .seg-btn + .seg-btn { border-left: 1px solid var(--line); }
  .seg-btn.is-active { background: rgba(0, 229, 255, 0.18); color: var(--ink-hi, var(--ink)); }

  .bar-list { display: flex; flex-direction: column; gap: 8px; }
  .bar-row {
    width: 100%;
    text-align: left;
    padding: 9px 10px;
    border-radius: 8px;
    border: 1px solid transparent;
    background: rgba(122, 160, 210, 0.04);
    cursor: pointer;
    display: flex;
    flex-direction: column;
    gap: 6px;
    transition: border-color 0.18s ease, background 0.18s ease, transform 0.18s ease;
  }
  .bar-row:hover, .bar-row.is-selected {
    border-color: rgba(103, 232, 249, 0.5);
    background: rgba(0, 229, 255, 0.07);
    transform: translateX(2px);
  }
  .bar-meta { display: flex; justify-content: space-between; align-items: center; gap: 8px; font-size: 10.5px; color: var(--ink); }
  .bar-name { display: inline-flex; align-items: center; gap: 6px; letter-spacing: 0.12em; }
  .min-tag {
    font-style: normal;
    font-size: 8px;
    padding: 1px 5px;
    border-radius: 3px;
    border: 1px solid var(--harmos, var(--intel));
    color: var(--harmos, var(--intel));
  }
  .bar-val { color: var(--ink-hi, var(--ink)); font-variant-numeric: tabular-nums; }
  .bar-track {
    width: 100%;
    height: 8px;
    border-radius: 999px;
    background: rgba(122, 160, 210, 0.14);
    overflow: hidden;
  }
  .bar-fill {
    height: 100%;
    border-radius: 999px;
    background: linear-gradient(90deg, rgba(122, 160, 210, 0.4), var(--bar-c));
    transition: width 0.35s ease;
  }

  .inspector-card {
    border-color: rgba(103, 232, 249, 0.25);
    background: linear-gradient(180deg, rgba(16, 24, 42, 0.72), rgba(8, 12, 22, 0.85));
  }
  .insp-top { display: flex; justify-content: space-between; font-size: 9px; letter-spacing: 0.18em; color: var(--ink-faint); }
  .insp-title { margin: 0; font-size: 16px; letter-spacing: 0.06em; }
  .insp-val { font-size: 24px; font-variant-numeric: tabular-nums; }
  .insp-exact { font-size: 11px; color: var(--ink-dim); word-break: break-word; }
  .insp-detail { margin: 0; font-size: 12px; line-height: 1.55; color: var(--ink); }
  .insp-dl { margin: auto 0 0; padding-top: 10px; border-top: 1px solid var(--line); display: grid; grid-template-columns: 82px 1fr; gap: 6px 10px; font-size: 10px; }
  .insp-dl dt { color: var(--ink-faint); letter-spacing: 0.12em; }
  .insp-dl dd { margin: 0; color: var(--ink-hi, var(--ink)); word-break: break-word; }

  /* Open Audits */
  .audit-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 10px; }
  .audit-card {
    text-align: left;
    padding: 13px;
    border-radius: 9px;
    border: 1px solid var(--line);
    background: rgba(122, 160, 210, 0.04);
    color: var(--ink);
    cursor: pointer;
    display: flex;
    flex-direction: column;
    gap: 6px;
    transition: border-color 0.2s ease, background 0.2s ease;
  }
  .audit-card:hover, .audit-card.is-open { border-color: rgba(245, 158, 11, 0.55); background: rgba(245, 158, 11, 0.06); }
  .ac-top { display: flex; justify-content: space-between; font-size: 8.5px; letter-spacing: 0.16em; color: var(--amber); }
  .ac-title { font-size: 13px; font-weight: 600; color: var(--ink-hi, var(--ink)); }
  .ac-body { margin: 2px 0 0; font-size: 11.5px; line-height: 1.5; color: var(--ink-dim); }
  .ac-blocker { margin: 4px 0 0; font-size: 10px; color: var(--amber); }

  /* Matrix */
  .matrix-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 10px; }
  .m-card {
    padding: 14px;
    border-radius: 9px;
    border: 1px solid var(--line);
    border-left: 3px solid var(--mc);
    background: rgba(122, 160, 210, 0.04);
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .m-lbl { font-size: 9px; letter-spacing: 0.14em; color: var(--ink-faint); }
  .m-val { font-size: 18px; color: var(--ink-hi, var(--ink)); font-variant-numeric: tabular-nums; word-break: break-word; }
  .m-sub { font-size: 10px; color: var(--ink-dim); }

  /* Profiles */
  .prof-controls { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .k-input {
    min-width: 200px;
    padding: 6px 10px;
    border-radius: 6px;
    border: 1px solid var(--line-strong, var(--line));
    background: rgba(6, 10, 18, 0.8);
    color: var(--ink-hi, var(--ink));
    font-size: 11px;
  }
  .prof-cards { display: grid; gap: 10px; }
  .prof-card {
    padding: 15px;
    border-radius: 9px;
    border: 1px solid var(--line);
    background: rgba(122, 160, 210, 0.04);
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .prof-card.is-withdrawn { border-color: rgba(245, 158, 11, 0.48); }
  .pc-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px; }
  .pc-name { margin: 0; font-size: 14px; letter-spacing: 0.1em; }
  .pc-reason { margin: 0; font-size: 12px; color: var(--ink-dim); line-height: 1.5; }
  .pc-dl { margin: 0; display: grid; grid-template-columns: 110px 1fr; gap: 4px 10px; font-size: 10.5px; }
  .pc-dl dt { color: var(--ink-faint); }
  .pc-dl dd { margin: 0; word-break: break-word; }

  .empty-box { padding: 16px; border-radius: 8px; border: 1px dashed var(--line-strong, var(--line)); color: var(--ink-dim); font-size: 11px; }
  .disclaimer { margin: 0; font-size: 10.5px; color: var(--ink-faint); line-height: 1.55; }
  .json-box {
    margin: 0;
    padding: 14px;
    border-radius: 8px;
    border: 1px solid var(--line);
    background: rgba(4, 7, 13, 0.88);
    color: var(--acc-soft, var(--intel));
    font-size: 11px;
    line-height: 1.55;
    overflow-x: auto;
    max-height: 440px;
  }
  .kun-foot {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 8px;
    padding-top: 10px;
    border-top: 1px solid var(--line);
    font-size: 9px;
    letter-spacing: 0.18em;
    color: var(--ink-faint);
  }

  @media (max-width: 860px) {
    .kun-hero { grid-template-columns: 1fr; }
    .kun-panel-grid { grid-template-columns: 1fr; }
  }
  @media (max-width: 560px) {
    .pc-dl { grid-template-columns: 1fr; }
  }
  button:focus-visible, input:focus-visible {
    outline: 2px solid var(--acc);
    outline-offset: 2px;
  }
  @media (prefers-reduced-motion: reduce) {
    .gauge-ring-val, .bar-fill, .bar-row, .k-btn, .k-tab, .seg-btn, .audit-card { transition: none; animation: none; }
  }
  .kun-params { display: flex; flex-wrap: wrap; gap: 8px 18px; padding: 10px 14px; margin-bottom: 16px; border-radius: 8px; border: 1px solid rgba(103, 232, 249, 0.22); background: rgba(8, 14, 24, 0.72); font-size: 10.5px; color: var(--ink-dim); }
  .kun-params strong { color: var(--ink-hi, var(--ink)); }
  .eq-v .is-binding { color: var(--intel); }
  .eq-v .is-binding em { font-style: normal; opacity: 0.9; }
</style>
