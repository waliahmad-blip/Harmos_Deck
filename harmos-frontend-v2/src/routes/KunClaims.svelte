<script lang="ts">
  import { onMount } from "svelte";
  import ProvChip from "../components/ProvChip.svelte";
  import { gateway } from "../lib/api";
  import { KUN_LAST_KNOWN } from "../lib/kunNumbers";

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

  const endpointLabel = "/v1/kun/claim-status";

  let loading = $state(true);
  let error = $state("");
  let data = $state<KunClaimStatusResponse | null>(null);
  let asOf = $state("");
  let provenance = $state<"live" | "mock">("mock");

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

    const rc =
      rec.ceilings && typeof rec.ceilings === "object"
        ? (rec.ceilings as Record<string, unknown>)
        : {};
    const rf =
      rec.figure && typeof rec.figure === "object"
        ? (rec.figure as Record<string, unknown>)
        : {};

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

  const q300Row = $derived(
    data?.profiles.find((p) => p.profile === "KUN-Q300-EXP") ?? null,
  );
  const isLive = $derived(!loading && provenance === "live" && data !== null);
  const isStaleFallback = $derived(!loading && provenance !== "live");
  const hasAnyLiveCeiling = $derived(
    data !== null &&
      Object.values(data.ceilings).some((v) => typeof v === "number" && Number.isFinite(v)),
  );
  const hasLiveFigure = $derived(
    isLive && data !== null && data.figure.end_to_end_bits !== null,
  );
  const isRegistryEmpty = $derived(
    isLive && data !== null && data.profiles.length === 0 && !hasAnyLiveCeiling && !hasLiveFigure,
  );

  // Read live endpoint values when reachable; fall back to src/lib/kunNumbers.ts only when unreachable or figure block is absent.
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
    hasLiveFigure && data
      ? data.figure.source ?? data.source_commit
      : KUN_LAST_KNOWN.source,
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
  const measuredCommitPhase = $derived(
    isLive && data
      ? data.ceilings.v4_measured_commit_phase_bits
      : KUN_LAST_KNOWN.v4_measured_commit_phase_bits,
  );

  const breakdownMin = $derived.by(() => {
    const terms = [displayedProximity, displayedFs, displayedCommit].filter(
      (v): v is number => typeof v === "number" && Number.isFinite(v),
    );
    return terms.length > 0 ? Math.min(...terms) : displayedFigureBits;
  });

  const fallbackLabel = `${KUN_LAST_KNOWN.currency_label} · backend not running`;
  const figureCurrencyTag = $derived(
    hasLiveFigure
      ? `LIVE${displayedSource ? ` · ${displayedSource}` : ""}`
      : isLive
        ? `${fallbackLabel} (figure block omitted)`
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
      error =
        err instanceof Error && err.message
          ? err.message
          : `Could not reach ${endpointLabel}`;
    } finally {
      loading = false;
    }
  }

  onMount(() => {
    void load();
  });
</script>

<main class="kun-page" aria-label="KUN claim status registry">
  <header class="kun-head">
    <div class="kun-title-group">
      <p class="kun-eyebrow mono">REGISTRY CLAIM BOARD · {endpointLabel}</p>
      <h1 class="kun-title">KUN Claim Status</h1>
    </div>
    <div class="kun-head-meta">
      <ProvChip source={chipSource} title={chipTitle} />
      <span
        class="prov-chip mono"
        class:is-live={isLive}
        class:is-offline={!isLive && !loading}
        data-prov={chipSource}
        aria-live="polite"
      >
        {#if loading}
          CHECKING · {endpointLabel}
        {:else if isLive}
          LIVE · {endpointLabel}
        {:else}
          {fallbackLabel}
        {/if}
      </span>
      <button
        type="button"
        class="refresh-btn mono"
        onclick={() => void load()}
        disabled={loading}
      >
        {loading ? "CHECKING…" : "REFRESH"}
      </button>
    </div>
  </header>
  <p class="harmos-plain-sub" data-plain-subtitle="1">Current audit standing with measured ceilings, digest parameters, and open checks listed plainly.</p>

  <section class="withdrawn-banner" aria-label="Withdrawn claim disclosure">
    <div class="banner-top">
      <span class="status-pill status-not-cert mono">{bannerStatus}</span>
      <span class="banner-profile mono">
        KUN-Q300-EXP{bannerWithdrawn ? " · claim withdrawn" : ""}
      </span>
      <span class="banner-source mono">{figureCurrencyTag}</span>
    </div>
    <p class="banner-lead">
      Figure published: <strong>{fmtFixed1(displayedFigureBits)} bits end-to-end</strong>. Claim withdrawn: the capacity-2048 sponge margin, the v4 query-index derivation audit and the batched-layer proofs are open.
    </p>
    {#if q300Row?.reason}
      <p class="banner-reason mono">{q300Row.reason}</p>
    {:else if data?.q300_allowlist_blocker}
      <p class="banner-reason mono">{data.q300_allowlist_blocker}</p>
    {/if}
  </section>

  <section class="breakdown-panel" aria-label="Figure breakdown">
    <div class="breakdown-head">
      <h2 class="section-title mono">FIGURE BREAKDOWN</h2>
      <span class="section-meta mono">{figureCurrencyTag}</span>
    </div>
    <p class="breakdown-line mono">
      proximity <strong>{fmtCompact(displayedProximity, 2)}</strong>
      · FS <strong>{fmtCompact(displayedFs, 2)}</strong>
      · commit <strong>{fmtCompact(displayedCommit, 2)}</strong>
      → min = <strong>{fmtFixed1(breakdownMin)}</strong>;
      up to digest_bytes <strong>{fmtInt(displayedDigestBytes)}</strong>,
      hash_bits <strong>{fmtInt(displayedHashBits)}</strong>,
      challenge_bits <strong>{fmtCompact(displayedChallengeBits, 2)}</strong>.
    </p>
    <p class="breakdown-meta mono">
      num_queries: {fmtInt(displayedNumQueries)} · digest: {displayedDigest ?? "not reported"} · source: {displayedSource ?? "not reported"} · claim_withdrawn: {String(bannerWithdrawn)}
    </p>
  </section>

  {#if loading}
    <section class="state-card mono" aria-busy="true" role="status">
      Reading live claim status from {endpointLabel}…
    </section>
  {:else if error}
    <section class="state-card is-stale" role="alert">
      <p class="state-head mono">{fallbackLabel} · {endpointLabel}</p>
      <p class="state-detail mono">{error}</p>
      <p class="state-note">
        Showing {fallbackLabel} fallback values from commit {KUN_LAST_KNOWN.commit} ({KUN_LAST_KNOWN.landing}).
        Live profile rows are withheld until {endpointLabel} responds. KUN-Q300-EXP remains NOT_CERTIFIABLE (claim withdrawn).
      </p>
    </section>
  {:else if isRegistryEmpty}
    <section class="state-card mono" role="status">
      {endpointLabel} responded with no registered profiles, figure block, or ceiling values.
      No claims are assumed or inferred. KUN-Q300-EXP remains treated as NOT_CERTIFIABLE (claim withdrawn).
    </section>
  {/if}

  <section class="section" aria-label="Published figure and ceilings">
    <div class="section-head">
      <h2 class="section-title mono">FIGURE, DIGEST & CEILINGS</h2>
      <span class="section-meta mono">
        {#if isLive && asOf}
          LIVE READ AT {asOf}
        {:else if isStaleFallback}
          {fallbackLabel} ({KUN_LAST_KNOWN.commit})
        {:else}
          CHECKING REGISTRY
        {/if}
      </span>
    </div>

    <div class="ceiling-grid">
      <div class="metric-card is-figure">
        <span class="metric-label mono">
          {hasLiveFigure ? "END-TO-END FIGURE (LIVE)" : `END-TO-END FIGURE (${KUN_LAST_KNOWN.currency_label})`}
        </span>
        <strong class="metric-val mono">{fmtBits(displayedFigureBits)}</strong>
        <span class="metric-sub">{figureCurrencyTag}. Claim withdrawn, NOT certified.</span>
      </div>

      <div class="metric-card">
        <span class="metric-label mono">
          V4 MEASURED QUANTUM CEILING{isLive ? "" : ` (${KUN_LAST_KNOWN.currency_label})`}
        </span>
        <strong class="metric-val mono">{fmtBits(measuredQuantumCeiling)}</strong>
        <span class="metric-sub">
          {isLive
            ? "Live v4_measured_quantum_ceiling_bits — ceiling only, not certified."
            : `${fallbackLabel} (${KUN_LAST_KNOWN.commit}) — ceiling only, not certified.`}
        </span>
      </div>

      <div class="metric-card">
        <span class="metric-label mono">
          V4 DIGEST QUANTUM CEILING{isLive ? "" : ` (${KUN_LAST_KNOWN.currency_label})`}
        </span>
        <strong class="metric-val mono">{fmtBits(digestQuantumBits)}</strong>
        <span class="metric-sub">
          {isLive
            ? "Live v4_digest_quantum_bits — digest bound only, not certified."
            : `${fallbackLabel} (${KUN_LAST_KNOWN.commit}) — digest bound only, not certified.`}
        </span>
      </div>

      <div class="metric-card">
        <span class="metric-label mono">
          DIGEST & ROOT SIZE{hasLiveFigure ? " (LIVE)" : ` (${KUN_LAST_KNOWN.currency_label})`}
        </span>
        <strong class="metric-val mono">{displayedDigest ?? "not reported"}</strong>
        <span class="metric-sub">{fmtBytes(displayedDigestBytes)} · source: {displayedSource ?? "not reported"}.</span>
      </div>

      <div class="metric-card">
        <span class="metric-label mono">
          V4 MEASURED COMMIT-PHASE{isLive ? "" : ` (${KUN_LAST_KNOWN.currency_label})`}
        </span>
        <strong class="metric-val mono">{fmtBits(measuredCommitPhase)}</strong>
        <span class="metric-sub">
          {isLive
            ? "Live v4_measured_commit_phase_bits — uncertified bound."
            : `${fallbackLabel} (${KUN_LAST_KNOWN.commit}) — awaiting live bound.`}
        </span>
      </div>

      {#if isLive && data}
        <div class="metric-card">
          <span class="metric-label mono">V4 ASSUMED QUANTUM CEILING</span>
          <strong class="metric-val mono">{fmtBits(data.ceilings.v4_quantum_ceiling_bits)}</strong>
          <span class="metric-sub">Registry assumption ceiling (live).</span>
        </div>
        <div class="metric-card">
          <span class="metric-label mono">Q300 QUANTUM TARGET</span>
          <strong class="metric-val mono">{fmtBits(data.ceilings.q300_quantum_target_bits)}</strong>
          <span class="metric-sub">Target threshold for withdrawn profile.</span>
        </div>
        <div class="metric-card">
          <span class="metric-label mono">D11 COMMIT-PHASE BITS</span>
          <strong class="metric-val mono">{fmtBits(data.ceilings.d11_commit_phase_bits)}</strong>
          <span class="metric-sub">Baseline d11 commit-phase bound.</span>
        </div>
        <div class="metric-card">
          <span class="metric-label mono">D11 QUANTUM BITS</span>
          <strong class="metric-val mono">{fmtBits(data.ceilings.d11_quantum_bits)}</strong>
          <span class="metric-sub">Baseline d11 quantum bound.</span>
        </div>
      {/if}

      <div class="metric-card">
        <span class="metric-label mono">FIGURE · NUM_QUERIES</span>
        <strong class="metric-val mono">{fmtInt(displayedNumQueries)}</strong>
        <span class="metric-sub">{hasLiveFigure ? "Live figure.num_queries." : `${fallbackLabel}.`}</span>
      </div>
      <div class="metric-card">
        <span class="metric-label mono">FIGURE · PROXIMITY_BITS</span>
        <strong class="metric-val mono">{fmtBits(displayedProximity)}</strong>
        <span class="metric-sub">{hasLiveFigure ? "Live figure.proximity_bits." : `${fallbackLabel}.`}</span>
      </div>
      <div class="metric-card">
        <span class="metric-label mono">FIGURE · FS_BITS</span>
        <strong class="metric-val mono">{fmtBits(displayedFs)}</strong>
        <span class="metric-sub">{hasLiveFigure ? "Live figure.fs_bits." : `${fallbackLabel}.`}</span>
      </div>
      <div class="metric-card">
        <span class="metric-label mono">FIGURE · COMMIT_BITS</span>
        <strong class="metric-val mono">{fmtBits(displayedCommit)}</strong>
        <span class="metric-sub">{hasLiveFigure ? "Live figure.commit_bits." : `${fallbackLabel}.`}</span>
      </div>
      <div class="metric-card">
        <span class="metric-label mono">FIGURE · CHALLENGE_BITS</span>
        <strong class="metric-val mono">{fmtBits(displayedChallengeBits)}</strong>
        <span class="metric-sub">{hasLiveFigure ? "Live figure.challenge_bits." : `${fallbackLabel}.`}</span>
      </div>
      <div class="metric-card">
        <span class="metric-label mono">FIGURE · HASH_BITS</span>
        <strong class="metric-val mono">{fmtBits(displayedHashBits)}</strong>
        <span class="metric-sub">{hasLiveFigure ? "Live figure.hash_bits." : `${fallbackLabel}.`}</span>
      </div>
    </div>

    {#if data?.q300_allowlist_blocker}
      <div class="blocker-box">
        <span class="blocker-label mono">Q300 ALLOWLIST BLOCKER (LIVE REGISTRY)</span>
        <p class="blocker-text mono">{data.q300_allowlist_blocker}</p>
      </div>
    {/if}
  </section>

  {#if isLive && data}
    <section class="section" aria-label="Registered profiles">
      <div class="section-head">
        <h2 class="section-title mono">REGISTERED PROFILES ({data.profiles.length})</h2>
        <span class="section-meta mono">VERIFIED = ALLOWLISTED + GATE (NOT A SECURITY FIGURE)</span>
      </div>

      {#if data.profiles.length === 0}
        <p class="state-card mono">No profiles returned by the registry.</p>
      {:else}
        <div class="profile-list">
          {#each data.profiles as row (row.profile)}
            <article class="profile-card" class:is-withdrawn={row.status !== "verified"}>
              <div class="profile-top">
                <h3 class="profile-name mono">{row.profile}</h3>
                <span
                  class="status-pill mono"
                  class:status-not-cert={row.status !== "verified"}
                  class:status-allowlisted={row.status === "verified"}
                >
                  {row.status}
                </span>
              </div>
              <p class="profile-reason">{row.reason}</p>
              <dl class="profile-dl mono">
                <dt>VERIFIER GATE</dt>
                <dd>{row.verifier_gate ?? "none"}</dd>
                <dt>ALLOWLIST SIZE</dt>
                <dd>{row.allowlist_size}</dd>
                <dt>STATEMENTS</dt>
                <dd>
                  {#if row.allowlisted_statements.length > 0}
                    {row.allowlisted_statements.join(", ")}
                  {:else}
                    none
                  {/if}
                </dd>
              </dl>
            </article>
          {/each}
        </div>
      {/if}
    </section>

    {#if data.disclaimer}
      <footer class="disclaimer mono">
        <strong>REGISTRY DISCLAIMER:</strong> {data.disclaimer}
      </footer>
    {/if}
  {/if}
</main>

<style>
  .kun-page {
    max-width: 1160px;
    margin: 0 auto;
    padding: 36px clamp(18px, 4vw, 40px) 108px;
    color: var(--ink);
    display: flex;
    flex-direction: column;
    gap: 20px;
  }

  .kun-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: flex-end;
    gap: 16px;
    padding-bottom: 14px;
    border-bottom: 1px solid var(--line);
  }

  .kun-eyebrow { margin: 0 0 6px; font-size: 10px; letter-spacing: 0.2em; color: var(--ink-faint); }
  .kun-title { margin: 0; font-size: 28px; letter-spacing: 0.06em; color: var(--ink-hi, var(--ink)); }
  .kun-head-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }

  .prov-chip {
    font-size: 10px;
    letter-spacing: 0.14em;
    padding: 5px 10px;
    border: 1px solid var(--line-strong, var(--line));
    border-radius: 2px;
    color: var(--ink-dim);
    background: var(--bg-card, var(--bg));
  }
  .prov-chip.is-live { color: var(--ok, var(--intel)); border-color: var(--ok, var(--intel)); }
  .prov-chip.is-offline { color: var(--amber, var(--alert)); border-color: var(--amber, var(--alert)); }

  .refresh-btn {
    padding: 6px 12px;
    font-size: 10px;
    letter-spacing: 0.16em;
    color: var(--ink);
    background: var(--bg-raise, var(--bg-card));
    border: 1px solid var(--line-strong, var(--line));
    border-radius: 2px;
    cursor: pointer;
  }
  .refresh-btn:disabled { opacity: 0.5; cursor: wait; }
  .refresh-btn:focus-visible { outline: 2px solid var(--harmos, var(--intel)); outline-offset: 2px; }

  .withdrawn-banner {
    padding: 18px 20px;
    background: var(--bg-card, var(--bg));
    border: 1px solid var(--alert);
    border-left-width: 4px;
    border-radius: 2px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .banner-top { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
  .banner-profile { font-size: 11px; letter-spacing: 0.18em; color: var(--alert); }
  .banner-source { font-size: 10px; letter-spacing: 0.12em; color: var(--ink-faint); margin-left: auto; }
  .banner-lead { margin: 0; font-size: 14px; line-height: 1.55; color: var(--ink); }
  .banner-reason {
    margin: 4px 0 0;
    padding: 8px 10px;
    font-size: 11px;
    line-height: 1.5;
    color: var(--ink-dim);
    background: var(--bg-raise, var(--bg));
    border: 1px solid var(--line);
    border-radius: 2px;
  }

  .breakdown-panel {
    padding: 14px 18px;
    background: var(--bg-card, var(--bg));
    border: 1px solid var(--line-strong, var(--line));
    border-left: 3px solid var(--harmos, var(--intel));
    border-radius: 2px;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .breakdown-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: baseline;
    gap: 8px;
  }
  .breakdown-line {
    margin: 0;
    font-size: 12px;
    line-height: 1.6;
    color: var(--ink);
    word-break: break-word;
  }
  .breakdown-meta {
    margin: 0;
    font-size: 10.5px;
    line-height: 1.5;
    color: var(--ink-faint);
    word-break: break-word;
  }

  .status-pill {
    display: inline-block;
    font-size: 10px;
    letter-spacing: 0.16em;
    padding: 3px 8px;
    border-radius: 2px;
    border: 1px solid var(--line);
  }
  .status-not-cert { color: var(--alert); border-color: var(--alert); }
  .status-allowlisted { color: var(--aegis, var(--ok)); border-color: var(--aegis, var(--ok)); }

  .state-card {
    padding: 16px 18px;
    background: var(--bg-card, var(--bg));
    border: 1px solid var(--line);
    border-radius: 2px;
    color: var(--ink-dim);
    font-size: 12px;
    line-height: 1.55;
  }
  .state-card.is-stale { border-color: var(--amber, var(--alert)); border-left-width: 4px; }
  .state-head { margin: 0 0 6px; font-size: 11px; letter-spacing: 0.16em; color: var(--amber, var(--alert)); }
  .state-detail { margin: 0 0 8px; color: var(--ink); word-break: break-word; }
  .state-note { margin: 0; color: var(--ink-dim); }

  .section { display: flex; flex-direction: column; gap: 12px; }
  .section-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: baseline; gap: 10px; }
  .section-title { margin: 0; font-size: 11px; letter-spacing: 0.2em; color: var(--ink-dim); }
  .section-meta { font-size: 10px; letter-spacing: 0.12em; color: var(--ink-faint); }

  .ceiling-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 10px; }
  .metric-card {
    padding: 14px;
    background: var(--bg-card, var(--bg));
    border: 1px solid var(--line);
    border-radius: 2px;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .metric-card.is-figure { border-color: var(--harmos, var(--proof)); }
  .metric-label { font-size: 10px; letter-spacing: 0.14em; color: var(--ink-faint); }
  .metric-val { font-size: 18px; color: var(--ink); font-variant-numeric: tabular-nums; word-break: break-word; }
  .metric-sub { font-size: 11px; color: var(--ink-dim); line-height: 1.4; }

  .blocker-box {
    padding: 12px 14px;
    background: var(--bg-card, var(--bg));
    border: 1px solid var(--aegis, var(--alert));
    border-radius: 2px;
  }
  .blocker-label { display: block; font-size: 10px; letter-spacing: 0.16em; color: var(--aegis, var(--alert)); margin-bottom: 4px; }
  .blocker-text { margin: 0; font-size: 11px; line-height: 1.5; color: var(--ink); }

  .profile-list { display: grid; gap: 10px; }
  .profile-card {
    padding: 16px 18px;
    background: var(--bg-card, var(--bg));
    border: 1px solid var(--line);
    border-radius: 2px;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .profile-card.is-withdrawn { border-color: var(--alert); }
  .profile-top { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px; }
  .profile-name { margin: 0; font-size: 14px; letter-spacing: 0.12em; color: var(--ink); }
  .profile-reason { margin: 0; font-size: 12px; line-height: 1.5; color: var(--ink-dim); }
  .profile-dl { margin: 0; display: grid; grid-template-columns: 140px 1fr; gap: 4px 12px; font-size: 11px; }
  .profile-dl dt { color: var(--ink-faint); letter-spacing: 0.1em; }
  .profile-dl dd { margin: 0; color: var(--ink); word-break: break-word; }

  .disclaimer {
    padding: 12px 14px;
    border-top: 1px solid var(--line);
    font-size: 11px;
    line-height: 1.55;
    color: var(--ink-faint);
  }

  @media (max-width: 600px) {
    .profile-dl { grid-template-columns: 1fr; gap: 2px; }
    .banner-source { margin-left: 0; }
  }
</style>
