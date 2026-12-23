<script lang="ts">
  import { onMount } from "svelte";
  import { gateway } from "../lib/api";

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

  interface KunClaimStatusResponse {
    profiles: KunProfileRow[];
    ceilings: Partial<KunCeilings>;
    q300_allowlist_blocker: string | null;
    labels: string[];
    disclaimer: string;
  }

  // Last-known authoritative figures from backend commit 174caf84 (KUN-FL L6).
  // Shown ONLY as a clearly labelled fallback when /v1/kun/claim-status 404s or
  // is unreachable. Never labelled live and never presented as a certified claim.
  const LAST_KNOWN = {
    commit: "174caf84",
    end_to_end_bits: 736.0,
    deep_proximity_bits: 760.0,
    deep_fs_bits: 1081.888725039747,
    deep_eps_commit_bits: 736.0,
    batched_v4_composed_bits: 736.0,
    v4_measured_quantum_ceiling_bits: 512.0,
    v4_measured_commit_phase_bits: 1052.3,
  } as const;

  const endpointLabel = "/v1/kun/claim-status";

  let loading = $state(true);
  let error = $state("");
  let data = $state<KunClaimStatusResponse | null>(null);
  let asOf = $state("");
  let provenance = $state<"live" | "mock">("mock");

  function num(v: unknown): number | null {
    return typeof v === "number" && Number.isFinite(v) ? v : null;
  }

  function fmtBits(v: number | null | undefined, digits = 1): string {
    return typeof v === "number" && Number.isFinite(v) ? `${v.toFixed(digits)} bits` : "not reported";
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
        verifier_gate:
          typeof item.verifier_gate === "string" && item.verifier_gate.length > 0
            ? item.verifier_gate
            : null,
      }))
      .filter((p) => p.profile.length > 0);

    const rc =
      rec.ceilings && typeof rec.ceilings === "object"
        ? (rec.ceilings as Record<string, unknown>)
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
      q300_allowlist_blocker:
        typeof rec.q300_allowlist_blocker === "string" && rec.q300_allowlist_blocker.length > 0
          ? rec.q300_allowlist_blocker
          : null,
      labels: Array.isArray(rec.labels) ? rec.labels.map((s) => String(s)) : [],
      disclaimer: typeof rec.disclaimer === "string" ? rec.disclaimer : "",
    };
  }

  const q300Row = $derived(
    data?.profiles.find((p) => p.profile === "KUN-Q300-EXP") ?? null,
  );
  const measuredQuantumCeiling = $derived(
    data?.ceilings.v4_measured_quantum_ceiling_bits ?? LAST_KNOWN.v4_measured_quantum_ceiling_bits,
  );
  const measuredCommitPhase = $derived(
    data?.ceilings.v4_measured_commit_phase_bits ?? LAST_KNOWN.v4_measured_commit_phase_bits,
  );
  const assumedQuantumCeiling = $derived(data?.ceilings.v4_quantum_ceiling_bits ?? null);
  const isStaleFallback = $derived(!loading && provenance !== "live");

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
          : "Could not reach /v1/kun/claim-status";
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
      <span
        class="prov-chip mono"
        class:is-live={provenance === "live"}
        class:is-offline={provenance !== "live"}
        data-prov={provenance}
        aria-live="polite"
      >
        {#if loading}
          CHECKING
        {:else if provenance === "live"}
          LIVE · {endpointLabel}
        {:else}
          MOCK · backend not running / stale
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
<p class="harmos-plain-sub" data-plain-subtitle="1">Current audit standing with measured ceilings and open checks listed plainly.</p>


  <section class="withdrawn-banner" aria-label="Withdrawn claim disclosure">
    <div class="banner-top">
      <span class="status-pill status-not-cert mono">NOT_CERTIFIABLE</span>
      <span class="banner-profile mono">KUN-Q300-EXP · claim withdrawn</span>
    </div>
    <p class="banner-lead">
      Figure published: <strong>736.0 bits end-to-end</strong>. Claim withdrawn:
      the capacity-2048 sponge margin, the v4 query-index derivation audit and the
      batched-layer proofs are open.
    </p>
    <ul class="open-items">
      <li><strong>Open:</strong> capacity-2048 sponge margin</li>
      <li><strong>Open:</strong> v4 query-index derivation audit</li>
      <li><strong>Open:</strong> batched-layer proofs</li>
    </ul>
    {#if q300Row?.reason}
      <p class="banner-reason mono">{q300Row.reason}</p>
    {:else if data?.q300_allowlist_blocker}
      <p class="banner-reason mono">{data.q300_allowlist_blocker}</p>
    {/if}
  </section>

  {#if loading}
    <section class="state-card mono" aria-busy="true">
      Reading live claim status from {endpointLabel}…
    </section>
  {:else if error}
    <section class="state-card is-stale" role="alert">
      <p class="state-head mono">backend not running / stale · {endpointLabel}</p>
      <p class="state-detail mono">{error}</p>
      <p class="state-note">
        Showing last-known figures from backend commit {LAST_KNOWN.commit} below so this screen
        stays honest and readable. Live profile rows are withheld until the gateway serves
        {endpointLabel}. KUN-Q300-EXP remains NOT_CERTIFIABLE (claim withdrawn).
      </p>
    </section>
  {/if}

  <section class="section" aria-label="Published figure and ceilings">
    <div class="section-head">
      <h2 class="section-title mono">FIGURE, DEEP LAYER & CEILINGS</h2>
      <span class="section-meta mono">
        {#if provenance === "live" && asOf}
          LIVE READ AT {asOf}
        {:else if isStaleFallback}
          LAST-KNOWN SNAPSHOT ({LAST_KNOWN.commit}) · STALE
        {:else}
          LAST-KNOWN BASELINE ({LAST_KNOWN.commit})
        {/if}
      </span>
    </div>

    <div class="ceiling-grid">
      <div class="metric-card is-figure">
        <span class="metric-label mono">PUBLISHED END-TO-END FIGURE</span>
        <strong class="metric-val mono">{fmtBits(LAST_KNOWN.end_to_end_bits)}</strong>
        <span class="metric-sub">Published figure; claim withdrawn, NOT certified.</span>
      </div>
      <div class="metric-card">
        <span class="metric-label mono">V4 MEASURED QUANTUM CEILING</span>
        <strong class="metric-val mono">{fmtBits(measuredQuantumCeiling)}</strong>
        <span class="metric-sub">Measured quantum ceiling only — never the figure, not certified.</span>
      </div>
      <div class="metric-card">
        <span class="metric-label mono">V4 MEASURED COMMIT-PHASE</span>
        <strong class="metric-val mono">{fmtBits(measuredCommitPhase)}</strong>
        <span class="metric-sub">Measured commit-phase bound; uncertified.</span>
      </div>
      <div class="metric-card">
        <span class="metric-label mono">BATCHED_V4 COMPOSED</span>
        <strong class="metric-val mono">{fmtBits(LAST_KNOWN.batched_v4_composed_bits)}</strong>
        <span class="metric-sub">Last-known batched_v4 composed figure ({LAST_KNOWN.commit}).</span>
      </div>
      <div class="metric-card">
        <span class="metric-label mono">DEEP LAYER · PROXIMITY</span>
        <strong class="metric-val mono">{fmtBits(LAST_KNOWN.deep_proximity_bits)}</strong>
        <span class="metric-sub">Deep-layer proximity component ({LAST_KNOWN.commit}).</span>
      </div>
      <div class="metric-card">
        <span class="metric-label mono">DEEP LAYER · FS</span>
        <strong class="metric-val mono">{LAST_KNOWN.deep_fs_bits} bits</strong>
        <span class="metric-sub">Deep-layer Fiat-Shamir component ({LAST_KNOWN.commit}).</span>
      </div>
      <div class="metric-card">
        <span class="metric-label mono">DEEP LAYER · EPS_COMMIT (BINDING)</span>
        <strong class="metric-val mono">{fmtBits(LAST_KNOWN.deep_eps_commit_bits)}</strong>
        <span class="metric-sub">Binding deep-layer term ({LAST_KNOWN.commit}).</span>
      </div>
      {#if data}
        <div class="metric-card">
          <span class="metric-label mono">V4 ASSUMED QUANTUM CEILING</span>
          <strong class="metric-val mono">{fmtBits(assumedQuantumCeiling)}</strong>
          <span class="metric-sub">Registry assumption ceiling (live).</span>
        </div>
        <div class="metric-card">
          <span class="metric-label mono">Q300 QUANTUM TARGET</span>
          <strong class="metric-val mono">{fmtBits(data.ceilings.q300_quantum_target_bits)}</strong>
          <span class="metric-sub">Target threshold for withdrawn profile.</span>
        </div>
        <div class="metric-card">
          <span class="metric-label mono">V4 DIGEST QUANTUM BITS</span>
          <strong class="metric-val mono">{fmtBits(data.ceilings.v4_digest_quantum_bits)}</strong>
          <span class="metric-sub">Digest bound input to ceiling calculation.</span>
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
    </div>

    {#if data?.q300_allowlist_blocker}
      <div class="blocker-box">
        <span class="blocker-label mono">Q300 ALLOWLIST BLOCKER (LIVE REGISTRY)</span>
        <p class="blocker-text mono">{data.q300_allowlist_blocker}</p>
      </div>
    {/if}
  </section>

  {#if data}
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
  .banner-lead { margin: 0; font-size: 14px; line-height: 1.55; color: var(--ink); }
  .open-items { margin: 0; padding-left: 20px; display: grid; gap: 4px; font-size: 13px; color: var(--ink-dim); }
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
  }
</style>
