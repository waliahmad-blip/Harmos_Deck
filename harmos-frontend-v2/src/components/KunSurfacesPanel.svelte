<script lang="ts">
  import {onMount, onDestroy} from "svelte";
  import { go } from "../lib/router.svelte";
  import {
    loadCacheManifest,
    loadCachedJson,
    loadCachedText,
    parseVerificationStatus,
    type CacheManifest,
    type VerificationItem,
  } from "../lib/kunCache";

  type SurfacePage = "ledger" | "status" | "rungs" | "audit";
  type StatusFilter = "ALL" | "TESTED" | "CLOSING" | "OPEN";

  let activePage = $state<SurfacePage>("ledger");
  let statusFilter = $state<StatusFilter>("ALL");
  let manifest = $state<CacheManifest | null>(null);
  let friTable = $state<Record<string, unknown> | null>(null);
  let verStatusMd = $state<string | null>(null);
  let auditMd = $state<string | null>(null);
  let auditView = $state<"executed" | "pqc" | "scenarios" | "regions">("executed");
  const auditLive = $derived(auditMd !== null);

  const auditorSources = [
    { name: "CertiK", status: "VERIFIED", note: "6,302+ audits, PQC migration tracker, formal verification" },
    { name: "Zellic", status: "VERIFIED", note: "Applied cryptography, ZK underconstrained-circuit hunting" },
    { name: "Trail of Bits", status: "UNVERIFIED", note: "Fetch failure logged in repo; unverified lineage" },
    { name: "NCC Group", status: "UNVERIFIED", note: "Fetch failure logged in repo; unverified lineage" },
  ] as const;

  const executedTests = [
    { id: "E1", name: "KAT parity", result: "30/30 byte-identical" },
    { id: "E2", name: "Q=20000 round trip", result: "4/4 green, 79.00s" },
    { id: "E3", name: "GPU/CPU parity", result: "18/18 byte-identical, 3.78-3.97x" },
    { id: "E4", name: "Avalanche", result: "50.0% (6144), 60160 recorded" },
    { id: "E5", name: "Determinism", result: "Serial deterministic" },
    { id: "E6", name: "Throughput (64 MB)", result: "128.99 / 86.05 / 62.83 MB/s" },
    { id: "E7", name: "Statement binding", result: "PROVEN (Q=20000)" },
    { id: "E8", name: "Non-affinity", result: "Measured" },
    { id: "E9", name: "Period-4 subspace", result: "Measured" },
    { id: "E10", name: "Constants derivation", result: "Verified" },
    { id: "E11", name: "Union bound", result: "Checked" },
    { id: "E12", name: "Rate sizing", result: "Verified across active rungs" },
  ] as const;

  const pqcPasses = [
    { id: "P1", name: "Harvest-now-decrypt-later (HNDL)", status: "PLANNED" },
    { id: "P2", name: "Hybrid binding", status: "PLANNED" },
    { id: "P3", name: "Downgrade prevention", status: "PLANNED" },
    { id: "P4", name: "FIPS 203/204/205 conformance", status: "PLANNED" },
    { id: "P5", name: "Key lifetime", status: "PLANNED" },
  ] as const;

  const auditScenarios = [
    { id: "S1", group: "Sponge", title: "Differential trail search", status: "PLANNED" },
    { id: "S2", group: "Sponge", title: "Linear trail search", status: "PLANNED" },
    { id: "S3", group: "Sponge", title: "Reduced-round collision hunt", status: "PLANNED" },
    { id: "S4", group: "Sponge", title: "Weak-key / invariant subspace sweep", status: "PLANNED" },
    { id: "S5", group: "Sponge", title: "Algebraic degree & branch number", status: "PLANNED" },
    { id: "S6", group: "Sponge", title: "Zero/constant input symmetry", status: "PLANNED" },
    { id: "S7", group: "Merkle", title: "Second-preimage resistance", status: "PLANNED" },
    { id: "S8", group: "Merkle", title: "Deep-tree depth & memory stress", status: "PLANNED" },
    { id: "S9", group: "Merkle", title: "Duplicate leaf / domain confusion", status: "PLANNED" },
    { id: "S10", group: "Merkle", title: "Parallel rayon vs serial determinism", status: "PLANNED" },
    { id: "S11", group: "FRI", title: "Statement substitution (lower rungs)", status: "PLANNED" },
    { id: "S12", group: "FRI", title: "Query index replay & bias check", status: "PLANNED" },
    { id: "S13", group: "FRI", title: "Final poly tamper sweep", status: "PLANNED" },
    { id: "S14", group: "FRI", title: "Fold consistency & degree bound", status: "PLANNED" },
    { id: "S15", group: "Transcript", title: "Transcript collision tests", status: "PLANNED" },
    { id: "S16", group: "Transcript", title: "Domain separation across rungs", status: "PLANNED" },
    { id: "S17", group: "Transcript", title: "H2a order enforcement audit", status: "PLANNED" },
    { id: "S18", group: "System", title: "Continuous fuzzing targets", status: "PLANNED" },
    { id: "S19", group: "System", title: "Constant-time / timing side-channel", status: "PLANNED" },
    { id: "S20", group: "System", title: "DoS / malformed input resilience", status: "PLANNED" },
    { id: "S21", group: "System", title: "Concurrency & race audit", status: "PLANNED" },
    { id: "S22", group: "System", title: "Cross-rung wire/version isolation", status: "PLANNED" },
    { id: "S23", group: "System", title: "271-failure audit report triage", status: "PLANNED" },
    { id: "S24", group: "System", title: "Stale doc formula reconciliation", status: "PLANNED" },
  ] as const;

  const regionalScenarios = [
    { region: "Middle East", focus: "RWA/VARA proofs, sovereign 30-year HNDL threat, rig terminals" },
    { region: "EU", focus: "DORA evidence chains, MiCA reserve proofs, eIDAS PQC" },
    { region: "China", focus: "Guomi dual-stack hybrid binding, PIPL proof-over-data" },
    { region: "Pakistan", focus: "Audit-infrastructure gap, transparent proofs as substitute" },
    { region: "India", focus: "CERT-In PQC migration, UPI-scale batch proofs" },
    { region: "London", focus: "FCA reserve proofs, adversarial-math doctrine" },
    { region: "Canada", focus: "CSE hybrid KEM alignment" },
    { region: "USA", focus: "NIST FIPS conformance, SEC evidence chains" },
    { region: "Africa", focus: "Mobile-money solvency proofs, 2G/3G micro-rung verification" },
  ] as const;
  let loading = $state(true);
  let animRafId = 0;
  onDestroy(() => { if (animRafId) cancelAnimationFrame(animRafId); });
  let animTick = $state(0);

  const friPresent = $derived(manifest?.files?.["q20000_fri_sourced_soundness_table.json"]?.present === true);
  const verStatusPresent = $derived(verStatusMd !== null);

  const targetProven = $derived.by(() => {
    const sr = friTable?.sourced_result as Record<string, unknown> | undefined;
    const v = sr?.bits_at_ell_queries;
    return typeof v === "number" ? v : 1625.7;
  });
  const targetConjectured = $derived(
    typeof friTable?.sponge_ceiling_conjectured === "number"
      ? friTable.sponge_ceiling_conjectured
      : 20053.33
  );
  const targetAccounting = $derived(
    typeof friTable?.challenge_space_accounting === "number"
      ? friTable.challenge_space_accounting
      : 20001.07
  );

  // Smooth count-up factor (0 -> 1)
  const ease = $derived(1 - Math.pow(1 - Math.min(1, animTick), 3));

  const provenBits = $derived((targetProven * ease).toFixed(1));
  const conjecturedBits = $derived((targetConjectured * ease).toFixed(2));
  const accountingBits = $derived((targetAccounting * ease).toFixed(2));

  // Separate normalized gauge arcs (visualizing each term inside its own lane, never merged)
  const RING_R = 46;
  const RING_C = 2 * Math.PI * RING_R;

  const ledgerGauges = $derived([
    {
      id: "proven",
      grade: "PROVEN",
      tone: "proof",
      label: "FRI Floor (Thm 3.3)",
      sub: "ell=5001 · eta=1 · rho=1/16",
      value: `${provenBits}`,
      unit: "bits",
      pct: Math.min(1, targetProven / 2000) * ease,
    },
    {
      id: "conjectured",
      grade: "CONJECTURED",
      tone: "conj",
      label: "Sponge Ceiling (1880 lanes)",
      sub: "Generic bound · pending cryptanalysis",
      value: conjecturedBits,
      unit: "bits",
      pct: Math.min(1, targetConjectured / 22000) * ease,
    },
    {
      id: "accounting",
      grade: "ACCOUNTING",
      tone: "acct",
      label: "Published Quantum (FS)",
      sub: "Challenge space · FS term binds",
      value: accountingBits,
      unit: "bits",
      pct: Math.min(1, targetAccounting / 22000) * ease,
    },
  ] as const);

  // Surface B: parsed items + donut geometry
  const parsedItems = $derived<VerificationItem[]>(
    verStatusMd ? parseVerificationStatus(verStatusMd) : []
  );

  const fallbackStatusItems: readonly VerificationItem[] = [
    { badge: "TESTED", text: "Size-sweep differential (Gap 1 closed): 30/30 byte-identical across 6144 / 30208 / 60160 and all 10 sizes (0 B to 1 MB)." },
    { badge: "TESTED", text: "Q=10000 rung BUILT (944 lanes, 3776 B rate): differential 10/10, KAT green." },
    { badge: "TESTED", text: "Throughput EXECUTED (64 MB): 6144 at 128.99 MB/s, 30208 at 86.05 MB/s, 60160 at 62.83 MB/s." },
    { badge: "TESTED", text: "Q=20000 proof round trip: 4/4, 79.00s. Tampered final, swapped index, statement mismatch rejected." },
    { badge: "TESTED", text: "GPU/CPU byte parity: 18/18, 3.78-3.97x, byte-identical." },
    { badge: "OPEN", text: "Parallel determinism (rayon Merkle vs serial)." },
    { badge: "OPEN", text: "Merkle stress at scale (deep tree, single-byte flip rejection)." },
    { badge: "OPEN", text: "Fuzz targets (scaffold only)." },
    { badge: "TESTED", text: "Cryptanalysis (6144 / 30208 / 60160): SAC ~7% outside 2-6 band = PASS (random function expectation 7.03%); differential 49.79% avg flip, weak-key distinct, length-ext confirmed (20053.33 stays CONJECTURED until reviewed)." },
    { badge: "CLOSING", text: "Advisor 4-phase strategy ratified (d6f0ca7 / 4df07e0): A protocol hardening, B cryptanalysis battery, C KUN-99 (SPONGE-PRIMARY + SHA-512-CERTIFIED, 3 hash families: sponge, SHA-512, ML-DSA-87), D Q=64 batch aggregation. Next: BF-1 SHA-512 KAT, BF-2 zk_blinding SipHash rewrite, BF-3 shadow digests + S11." },
    { badge: "TESTED", text: "head8 KAT stale pins EXECUTED (448/448 GREEN, commit a298b8c; chain 78e7a60 -> aa5e97d -> a298b8c): all 6 pre-widening Python records moved to differential-verified Rust values." },
    { badge: "TESTED", text: "Q=100000 rung (wide_digest300032) COMPLETE (commit 89eb688, suite 457/457 GREEN, doc gate 112 py / 81 rs): full 5-rung ladder built (6144 -> 30208 -> 60160 -> 150016 -> 300032)." },
    { badge: "CLOSING", text: "kun_audit 15-scenario battery: binary BUILDS (commit 7caa66b); iter 77 generating deterministic fuzz_oracle_50k.json (50k x 3 rungs) to execute." },
    { badge: "OPEN", text: "fri10000 / fri2000 2-arg alpha (statement binding on lower rungs)." },
    { badge: "OPEN", text: "Conformance factory re-run (last known 10/12)." },
    { badge: "OPEN", text: "H2a (W11) and benchmark record (W12); FS entropy stays HEURISTIC until H2a closes." },
    { badge: "OPEN", text: "KT-1 proximity and KT-3 ladder machine-checked proofs." },
    { badge: "OPEN", text: "Audit report triage (271 failures)." },
    { badge: "OPEN", text: "Stale doc formulas cleanup." },
  ];

  const allStatusItems = $derived(parsedItems.length > 0 ? parsedItems : fallbackStatusItems);
  const testedCount = $derived(allStatusItems.filter((i) => i.badge === "TESTED").length);
  const closingCount = $derived(allStatusItems.filter((i) => i.badge === "CLOSING").length);
  const openCount = $derived(allStatusItems.filter((i) => i.badge === "OPEN").length);
  const totalStatus = $derived(Math.max(1, allStatusItems.length));

  const filteredItems = $derived(
    statusFilter === "ALL"
      ? allStatusItems
      : allStatusItems.filter((i) => i.badge === statusFilter)
  );

  const DONUT_R = 44;
  const DONUT_C = 2 * Math.PI * DONUT_R;
  const testedLen = $derived((testedCount / totalStatus) * DONUT_C * ease);
  const closingLen = $derived((closingCount / totalStatus) * DONUT_C * ease);
  const openLen = $derived((openCount / totalStatus) * DONUT_C * ease);

  // Surface C: Throughput bars + visual rung ladder
  const throughputBars = [
    { width: "6144 (Q=2000)", mbs: 128.99, pct: 100, tone: "proof" },
    { width: "30208 (Q=10000)", mbs: 86.05, pct: 66.7, tone: "conj" },
    { width: "60160 (Q=20000)", mbs: 62.83, pct: 48.7, tone: "acct" },
  ] as const;

  const ladderVisual = [
    { q: "Q=2K", lanes: "192", status: "BUILT CPU", h: 36, tone: "proof" },
    { q: "Q=10K", lanes: "944", status: "BUILT · DIFF 10/10", h: 52, tone: "proof" },
    { q: "Q=20K", lanes: "1880", status: "BUILT GPU", h: 68, tone: "proof" },
    { q: "Q=50K", lanes: "4688", status: "GEN ONLY", h: 82, tone: "open" },
    { q: "Q=100K", lanes: "9376", status: "GEN ONLY", h: 96, tone: "open" },
  ] as const;

  function replayAnimation() {
    if (typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) {
      animTick = 1;
      return;
    }
    animTick = 0;
    const start = performance.now();
    if (animRafId) cancelAnimationFrame(animRafId);
    const duration = 850;
    const step = (now: number) => {
      const p = Math.min(1, (now - start) / duration);
      animTick = p;
      if (p < 1) animRafId = requestAnimationFrame(step);
      else animRafId = 0;
    };
    animRafId = requestAnimationFrame(step);
  }

  function switchTab(page: SurfacePage) {
    activePage = page;
    replayAnimation();
  }

  onMount(async () => {
    manifest = await loadCacheManifest();
    friTable = await loadCachedJson<Record<string, unknown>>("q20000_fri_sourced_soundness_table.json");
    verStatusMd = await loadCachedText("VERIFICATION_STATUS.md");
    auditMd = await loadCachedText("AUDIT_METHODOLOGY.md");
    loading = false;
    replayAnimation();
  });
</script>

<section class="ksp-wrap" aria-label="Soundness ledger, verification status, and rung ladder graphics">
  <div class="ksp-head">
    <div>
      <div class="ksp-kicker mono">HARMOS TELEMETRY · ANIMATED PROOF GRAPHICS</div>
      <h2 class="ksp-title">Soundness Gauges, Verification Ring &amp; Speed Ladder</h2>
    </div>
    <div class="ksp-meta mono">
      {#if loading}
        <span>LOADING...</span>
      {:else if manifest}
        <span>SYNCED: {manifest.synced_at.slice(0, 19)}Z</span>
      {:else}
        <span>CACHE: NOT_BUILT</span>
      {/if}
    </div>
  </div>

  <div class="ksp-tabs mono" role="tablist" aria-label="Verification surfaces">
    <button
      type="button"
      role="tab"
      class="ksp-tab"
      class:active={activePage === "ledger"}
      aria-selected={activePage === "ledger"}
      onclick={() => switchTab("ledger")}
    >
      A · Soundness Gauges
    </button>
    <button
      type="button"
      role="tab"
      class="ksp-tab"
      class:active={activePage === "status"}
      aria-selected={activePage === "status"}
      onclick={() => switchTab("status")}
    >
      B · Verification Ring
    </button>
    <button
      type="button"
      role="tab"
      class="ksp-tab"
      class:active={activePage === "rungs"}
      aria-selected={activePage === "rungs"}
      onclick={() => switchTab("rungs")}
    >
      C · Speed &amp; Rung Ladder
    </button>
    <button
      type="button"
      role="tab"
      class="ksp-tab"
      class:active={activePage === "audit"}
      aria-selected={activePage === "audit"}
      onclick={() => switchTab("audit")}
    >
      D · Audit Methodology
    </button>
  </div>
      <div class="ksp-meta-strip mono">
        <div>
          <span class="ksp-meta-k">LADDER STRIDES:</span>
          <span class="ksp-pill proof">6144 -&gt; 11</span>
          <span class="ksp-pill proof">30208 -&gt; 10</span>
          <span class="ksp-pill acct">150016 -&gt; 13 (1..4096)</span>
          <span class="ksp-pill acct">300032 -&gt; 14 (1..8192)</span>
        </div>
        <div>
          <span class="ksp-meta-k">HASH_ID:</span>
          <span class="ksp-pill proof">KUN-W300032-v2 (545a751)</span>
          <span class="ksp-pill proof">KUN-W600064-v2 (89eb688)</span>
        </div>
      </div>

      <div class="ksp-status-row mono">
        <span class="ksp-pill proof">GREEN</span>
        <strong>Q=50000 (wide_digest150016):</strong>
        <span>4688 lanes · state 300032 b · rate 150016 b · cap 150016 b · ONE squeeze · quantum 50004.0 · 13 strides · commit 545a751</span>
      </div>
      <div class="ksp-status-row mono">
        <span class="ksp-pill proof">GREEN</span>
        <strong>Q=100000 (wide_digest300032):</strong>
        <span>9376 lanes · rate 37504 B (300032 b) · cap 300032 b · state 600064 b · squeezes 1 · 14 strides (1..8192) · ceiling <strong>100010.67</strong> <span class="ksp-pill conj">CONJECTURED</span> · published quantum <strong>100004</strong> <span class="ksp-pill acct">ACCOUNTING</span> · KUN-W600064-v2 · commit 89eb688</span>
      </div>
      <div class="ksp-status-row mono">
        <span class="ksp-pill acct">PRE-ANNOUNCED</span>
        <strong>Q=64 (micro-rung):</strong>
        <span>batch aggregation under a strong rung · published ledger <strong>68 bits</strong> · 57-118 us/proof (single CPU thread) · design frozen (iter 79)</span>
      </div>


  <!-- SURFACE A: THREE SEPARATED ANIMATED RADIAL GAUGES -->
  {#if activePage === "ledger"}
    <div class="ksp-block" data-guide="soundness">
      <div class="ksp-sub mono">THREE SEPARATE SOUNDNESS LANES (NEVER MERGED)</div>
      <div class="ksp-lane-trio">
        <!-- LANE 1: PROVEN - Counter-rotating Precision Vault Lock -->
        <article class="ksp-lane-card ksp-tone-proof">
          <div class="ksp-viz-box">
            <svg class="ksp-viz-svg" viewBox="0 0 140 140" aria-hidden="true">
              <circle class="ksp-lock-outer" cx="70" cy="70" r="56" />
              <polygon class="ksp-lock-hex-a" points="70,18 115,44 115,96 70,122 25,96 25,44" />
              <polygon class="ksp-lock-hex-b" points="70,28 106,49 106,91 70,112 34,91 34,49" />
              <circle class="ksp-lock-core-ring" cx="70" cy="70" r="32" />
            </svg>
            <div class="ksp-viz-center">
              <strong class="ksp-viz-num mono">{provenBits}</strong>
              <span class="ksp-viz-unit mono">bits</span>
            </div>
          </div>
          <div class="ksp-gauge-meta">
            <span class="ksp-pill proof mono">PROVEN</span>
            <div class="ksp-gauge-label">FRI Floor (Thm 3.3)</div>
            <div class="ksp-gauge-sub">ell=5001 · eta=1 · rho=1/16</div>
          </div>
        </article>

        <!-- LANE 2: CONJECTURED - 1880-Lane Wave Spectrum Matrix -->
        <article class="ksp-lane-card ksp-tone-conj">
          <div class="ksp-viz-box ksp-wave-box">
            <div class="ksp-wave-bars" aria-hidden="true">
              {#each [0,1,2,3,4,5,6,7,8,9,10,11,12,13] as i}
                <span
                  class="ksp-wave-bar"
                  style={`animation-delay: ${(i * 0.11).toFixed(2)}s; animation-duration: ${(1.15 + (i % 4) * 0.22).toFixed(2)}s;`}
                ></span>
              {/each}
            </div>
            <div class="ksp-viz-center ksp-viz-center-scrim">
              <strong class="ksp-viz-num mono">{conjecturedBits}</strong>
              <span class="ksp-viz-unit mono">bits</span>
            </div>
          </div>
          <div class="ksp-gauge-meta">
            <span class="ksp-pill conj mono">CONJECTURED</span>
            <div class="ksp-gauge-label">Sponge Ceiling (1880 lanes)</div>
            <div class="ksp-gauge-sub">Generic bound · pending cryptanalysis</div>
          </div>
        </article>

        <!-- LANE 3: ACCOUNTING - Challenge-Space Polar Radar Sweep -->
        <article class="ksp-lane-card ksp-tone-acct">
          <div class="ksp-viz-box">
            <svg class="ksp-viz-svg" viewBox="0 0 140 140" aria-hidden="true">
              <circle class="ksp-radar-ring" cx="70" cy="70" r="56" />
              <circle class="ksp-radar-ring inner" cx="70" cy="70" r="38" />
              <line class="ksp-radar-axis" x1="14" y1="70" x2="126" y2="70" />
              <line class="ksp-radar-axis" x1="70" y1="14" x2="70" y2="126" />
              <g class="ksp-radar-sweep">
                <path class="ksp-radar-cone" d="M70,70 L70,14 A56,56 0 0,1 116,38 Z" />
                <line class="ksp-radar-beam" x1="70" y1="70" x2="70" y2="14" />
              </g>
              <circle class="ksp-radar-blip b1" cx="96" cy="44" r="3" />
              <circle class="ksp-radar-blip b2" cx="46" cy="92" r="2.6" />
              <circle class="ksp-radar-blip b3" cx="99" cy="86" r="2.2" />
            </svg>
            <div class="ksp-viz-center ksp-viz-center-scrim">
              <strong class="ksp-viz-num mono">{accountingBits}</strong>
              <span class="ksp-viz-unit mono">bits</span>
            </div>
          </div>
          <div class="ksp-gauge-meta">
            <span class="ksp-pill acct mono">ACCOUNTING</span>
            <div class="ksp-gauge-label">Published Quantum (FS)</div>
            <div class="ksp-gauge-sub">Challenge space · FS term binds</div>
          </div>
        </article>
      </div>

      <!-- Visual Round-Trip Speedup Bar -->
      <div class="ksp-rt-strip">
        <div class="ksp-rt-top mono">
          <span>Q=20000 ROUND-TRIP SPEEDUP</span>
          <strong>79.00s vs 1754.06s · <span class="ksp-pill proof">22.2x FASTER</span></strong>
        </div>
        <div class="ksp-rt-bars">
          <div class="ksp-bar-row mono">
            <span>Legacy (948 lanes)</span>
            <div class="ksp-bar-track"><div class="ksp-bar-fill ksp-fill-open" style={`width: ${100 * ease}%`}></div></div>
            <span>1754.06s</span>
          </div>
          <div class="ksp-bar-row mono">
            <span>Widened (1880 lanes)</span>
            <div class="ksp-bar-track"><div class="ksp-bar-fill ksp-fill-proof ksp-shimmer" style={`width: ${Math.max(4.5, 4.5 * ease)}%`}></div></div>
            <span>79.00s</span>
          </div>
        </div>
      </div>

      <div class="ksp-ladder-max mono">
        <span>Ladder max <strong>Q=100000</strong>:</span>
        <span><strong>100010.67</strong> <span class="ksp-pill conj">CONJECTURED</span></span>
        <span><strong>100004</strong> <span class="ksp-pill acct">ACCOUNTING</span></span>
        <span class="ksp-src">{friPresent ? "SOURCE: CACHED JSON" : "SOURCE: NOT_BUILT"}</span>
      </div>
    </div>
  {/if}

  <!-- SURFACE B: ANIMATED DONUT RING + FILTERABLE STATUS CHIPS -->
  {#if activePage === "status"}
    <div class="ksp-block">
      <div class="ksp-head-inline">
        <div class="ksp-sub mono">WHAT WE RAN, WHAT WE DIDN'T</div>
        <span class="ksp-pill mono" class:proof={verStatusPresent} class:open={!verStatusPresent}>
          {verStatusPresent ? "LIVE: VERIFICATION_STATUS.md" : "TEMPLATE MODE"}
        </span>
      </div>

      <div class="ksp-donut-hero">
        <div class="ksp-donut-box">
          <svg class="ksp-donut-svg" viewBox="0 0 120 120" aria-hidden="true">
            <circle class="ksp-track" cx="60" cy="60" r={DONUT_R} />
            <circle
              class="ksp-arc ksp-arc-proof"
              cx="60" cy="60" r={DONUT_R}
              stroke-dasharray={`${testedLen} ${DONUT_C}`}
              stroke-dashoffset="0"
            />
            <circle
              class="ksp-arc ksp-arc-conj"
              cx="60" cy="60" r={DONUT_R}
              stroke-dasharray={`${closingLen} ${DONUT_C}`}
              stroke-dashoffset={-testedLen}
            />
            <circle
              class="ksp-arc ksp-arc-open"
              cx="60" cy="60" r={DONUT_R}
              stroke-dasharray={`${openLen} ${DONUT_C}`}
              stroke-dashoffset={-(testedLen + closingLen)}
            />
          </svg>
          <div class="ksp-gauge-center">
            <strong class="ksp-gauge-num mono">{Math.round(totalStatus * ease)}</strong>
            <span class="ksp-gauge-unit mono">ITEMS</span>
          </div>
        </div>

        <div class="ksp-stat-chips mono">
          <button type="button" class="ksp-chip" class:active={statusFilter === "ALL"} onclick={() => (statusFilter = "ALL")}>
            ALL <strong>{totalStatus}</strong>
          </button>
          <button type="button" class="ksp-chip proof" class:active={statusFilter === "TESTED"} onclick={() => (statusFilter = "TESTED")}>
            TESTED <strong>{testedCount}</strong>
          </button>
          <button type="button" class="ksp-chip conj" class:active={statusFilter === "CLOSING"} onclick={() => (statusFilter = "CLOSING")}>
            CLOSING <strong>{closingCount}</strong>
          </button>
          <button type="button" class="ksp-chip open" class:active={statusFilter === "OPEN"} onclick={() => (statusFilter = "OPEN")}>
            OPEN <strong>{openCount}</strong>
          </button>
        </div>
      </div>

      <div class="ksp-meta-strip mono">
        <div>
          <span class="ksp-meta-k">THE FOUR CONCERNS:</span>
          <span class="ksp-pill acct">SOUNDNESS</span>
          <span class="ksp-pill proof">SPEED</span>
          <span class="ksp-pill conj">ATTACK SURFACE</span>
          <span class="ksp-pill open">AUDIT READINESS</span>
        </div>
        <div>
          <span class="ksp-meta-k">OPEN GAP COUNT:</span>
          <span class="ksp-pill conj">10 OPEN (down from 12)</span>
        </div>
      </div>

      <div class="ksp-status-list">
        {#each filteredItems as item, idx}
          <div class="ksp-status-row" style={`animation-delay: ${Math.min(idx, 8) * 35}ms`}>
            <span
              class="ksp-pill mono"
              class:proof={item.badge === "TESTED"}
              class:conj={item.badge === "CLOSING"}
              class:open={item.badge === "OPEN"}
            >
              {item.badge}
            </span>
            <span>{item.text}</span>
          </div>
        {/each}
      </div>
    </div>
  {/if}

  <!-- SURFACE C: ANIMATED THROUGHPUT BARS + VERTICAL RUNG LADDER -->
  {#if activePage === "rungs"}
    <div class="ksp-block">
      <div class="ksp-sub mono">MEASURED THROUGHPUT (64 MB INPUT)</div>
      <div class="ksp-rt-bars">
        {#each throughputBars as b}
          <div class="ksp-bar-row mono">
            <span>{b.width}</span>
            <div class="ksp-bar-track">
              <div
                class={`ksp-bar-fill ksp-fill-${b.tone} ksp-shimmer`}
                style={`width: ${b.pct * ease}%`}
              ></div>
            </div>
            <strong>{(b.mbs * ease).toFixed(2)} MB/s</strong>
          </div>
        {/each}
      </div>
    </div>

    <div class="ksp-block">
      <div class="ksp-sub mono">RUNG LADDER VISUALIZATION (LANE WIDTH &amp; BUILD STATUS)</div>
      <div class="ksp-ladder-chart">
        {#each ladderVisual as col, i}
          <div class="ksp-ladder-col" style={`animation-delay: ${i * 65}ms`}>
            <div class="ksp-col-lanes mono">{col.lanes} lanes</div>
            <div class="ksp-col-rail">
              <div
                class={`ksp-col-bar ksp-fill-${col.tone}`}
                style={`height: ${col.h * ease}%`}
              ></div>
            </div>
            <div class="ksp-col-q mono">{col.q}</div>
            <span class={`ksp-pill ${col.tone} mono`}>{col.status}</span>
          </div>
        {/each}
      </div>
      <p class="ksp-note mono">
        Micro (Q=64) and Max (ell=61688, ~26 GB deduped expected): <span class="ksp-pill open">NOT STARTED</span>
      </p>
    </div>
  {/if}

  <!-- SURFACE D: AUDIT METHODOLOGY v2 -->
  {#if activePage === "audit"}
    <div class="ksp-block">
      <div class="ksp-head-inline">
        <div class="ksp-sub mono">SURFACE D · AUDIT METHODOLOGY (EXECUTED VS PLANNED) · <button type="button" class="ksp-pill acct" style="cursor:pointer;background:transparent;" data-nav="/audit" onclick={() => go("/audit")}>OPEN FULL SCREEN &rarr;</button></div>
        <span class="ksp-pill mono" class:proof={auditLive} class:open={!auditLive}>
          {auditLive ? "LIVE: AUDIT_METHODOLOGY.md" : "PENDING SYNC: TEMPLATE"}
        </span>
      </div>

      <div class="ksp-roster-grid">
        {#each auditorSources as firm}
          <div class="ksp-roster-card mono">
            <div class="ksp-head-inline">
              <strong>{firm.name}</strong>
              <span class="ksp-pill" class:proof={firm.status === "VERIFIED"} class:conj={firm.status !== "VERIFIED"}>
                {firm.status}
              </span>
            </div>
            <small>{firm.note}</small>
          </div>
        {/each}
      </div>

      <div class="ksp-stat-chips mono">
        <button type="button" class="ksp-chip proof" class:active={auditView === "executed"} onclick={() => (auditView = "executed")}>
          TESTS WE RAN <strong>E1-E12</strong>
        </button>
        <button type="button" class="ksp-chip conj" class:active={auditView === "pqc"} onclick={() => (auditView = "pqc")}>
          PQC PASSES <strong>P1-P5</strong>
        </button>
        <button type="button" class="ksp-chip open" class:active={auditView === "scenarios"} onclick={() => (auditView = "scenarios")}>
          AUDIT PLAN <strong>S1-S24</strong>
        </button>
        <button type="button" class="ksp-chip" class:active={auditView === "regions"} onclick={() => (auditView = "regions")}>
          REGIONAL LAYER <strong>9</strong>
        </button>
      </div>

      {#if auditView === "executed"}
        <div class="ksp-status-list">
          {#each executedTests as t}
            <div class="ksp-status-row mono">
              <span class="ksp-pill proof">EXECUTED</span>
              <strong>{t.id} · {t.name}:</strong>
              <span>{t.result}</span>
            </div>
          {/each}
        </div>
      {:else if auditView === "pqc"}
        <div class="ksp-status-list">
          {#each pqcPasses as pass}
            <div class="ksp-status-row mono">
              <span class="ksp-pill conj">{pass.status}</span>
              <strong>{pass.id} · {pass.name}</strong>
            </div>
          {/each}
        </div>
      {:else if auditView === "scenarios"}
        <div class="ksp-status-list">
          {#each auditScenarios as s}
            <div class="ksp-status-row mono">
              <span class="ksp-pill open">{s.status}</span>
              <strong>{s.id} · [{s.group}]</strong>
              <span>{s.title}</span>
            </div>
          {/each}
        </div>
      {:else}
        <div class="ksp-region-grid">
          {#each regionalScenarios as r}
            <article class="ksp-region-card">
              <div class="ksp-head-inline mono">
                <strong>{r.region}</strong>
                <span class="ksp-pill acct">SCENARIO</span>
              </div>
              <p>{r.focus}</p>
            </article>
          {/each}
        </div>
      {/if}
    </div>
  {/if}
</section>

<style>
  .ksp-wrap {
    display: grid;
    gap: 14px;
    padding: 18px;
    border-radius: 16px;
    border: 1px solid rgb(var(--pal-00e5ff) / 0.25);
    background: rgb(var(--pal-0a101d) / 0.78);
    color: rgb(var(--pal-e6edf4));
  }

  :global([data-theme="light"]) .ksp-wrap {
    background: rgb(var(--pal-ffffff) / 0.97);
    color: rgb(var(--pal-0f172a));
    border-color: rgb(var(--pal-0f172a) / 0.16);
  }

  .ksp-head, .ksp-head-inline {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
  }

  .ksp-kicker, .ksp-sub {
    font-size: 10.5px;
    letter-spacing: 0.14em;
    opacity: 0.82;
    font-weight: 700;
  }

  .ksp-title {
    margin: 4px 0 0;
    font-size: clamp(17px, 2.2vw, 22px);
    font-weight: 700;
  }

  .ksp-meta, .ksp-src {
    font-size: 11px;
    opacity: 0.72;
  }

  .ksp-tabs {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }

  .ksp-tab {
    min-height: 38px;
    padding: 6px 14px;
    border-radius: 999px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.3);
    background: transparent;
    color: inherit;
    font-size: 11.5px;
    font-weight: 600;
    cursor: pointer;
    opacity: 0.78;
    transition: transform 0.16s ease, border-color 0.16s ease, opacity 0.16s ease;
  }

  .ksp-tab:hover {
    opacity: 1;
    transform: translateY(-1px);
  }

  .ksp-tab.active {
    opacity: 1;
    border-color: rgb(var(--pal-00e5ff));
    background: rgb(var(--pal-00e5ff) / 0.16);
  }

  .ksp-block {
    display: grid;
    gap: 14px;
    padding: 16px;
    border-radius: 14px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.2);
    background: rgb(var(--pal-94a3b8) / 0.04);
  }

  /* Surface A: Radial Gauges */
  .ksp-gauge-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 14px;
  }

  @media (max-width: 820px) {
    .ksp-gauge-grid {
      grid-template-columns: 1fr;
    }
  }

  .ksp-gauge-card {
    display: grid;
    justify-items: center;
    text-align: center;
    gap: 10px;
    padding: 18px 14px;
    border-radius: 14px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.24);
    background: rgb(var(--pal-94a3b8) / 0.05);
    animation: ksp-rise 0.4s cubic-bezier(0.22, 1, 0.36, 1) both;
    transition: transform 0.2s ease, box-shadow 0.2s ease;
  }

  .ksp-gauge-card:hover {
    transform: translateY(-3px);
  }

  .ksp-tone-proof { border-color: rgb(var(--pal-3df08a) / 0.55); box-shadow: 0 0 28px rgb(var(--pal-3df08a) / 0.09); }
  .ksp-tone-conj { border-color: rgb(var(--pal-f59e0b) / 0.55); box-shadow: 0 0 28px rgb(var(--pal-f59e0b) / 0.09); }
  .ksp-tone-acct { border-color: rgb(var(--pal-00e5ff) / 0.55); box-shadow: 0 0 28px rgb(var(--pal-00e5ff) / 0.09); }

  .ksp-gauge-stage, .ksp-donut-box {
    position: relative;
    width: 132px;
    height: 132px;
    display: grid;
    place-items: center;
  }

  .ksp-gauge-svg, .ksp-donut-svg {
    width: 100%;
    height: 100%;
    transform: rotate(-90deg);
  }

  .ksp-orbit {
    fill: none;
    stroke: rgb(var(--pal-94a3b8) / 0.18);
    stroke-width: 1;
    stroke-dasharray: 4 7;
    transform-origin: 60px 60px;
    animation: ksp-spin 22s linear infinite;
  }

  .ksp-track {
    fill: none;
    stroke: rgb(var(--pal-94a3b8) / 0.2);
    stroke-width: 9;
  }

  .ksp-arc {
    fill: none;
    stroke-width: 9;
    stroke-linecap: round;
  }

  .ksp-arc-proof { stroke: rgb(var(--pal-3df08a)); }
  .ksp-arc-conj { stroke: rgb(var(--pal-f59e0b)); }
  .ksp-arc-acct { stroke: rgb(var(--pal-00e5ff)); }
  .ksp-arc-open { stroke: rgb(var(--pal-94a3b8) / 0.65); }

  .ksp-gauge-center {
    position: absolute;
    inset: 0;
    display: grid;
    place-content: center;
    text-align: center;
  }

  .ksp-gauge-num {
    font-size: 18px;
    font-weight: 700;
    line-height: 1.1;
  }

  .ksp-gauge-unit {
    font-size: 10px;
    letter-spacing: 0.1em;
    opacity: 0.72;
  }

  .ksp-gauge-meta {
    display: grid;
    justify-items: center;
    gap: 4px;
  }

  .ksp-gauge-label {
    font-size: 13px;
    font-weight: 700;
  }

  .ksp-gauge-sub {
    font-size: 11px;
    opacity: 0.76;
  }

  /* Speed & Progress Bars */
  .ksp-rt-strip {
    display: grid;
    gap: 10px;
    padding: 12px 14px;
    border-radius: 10px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.22);
  }

  .ksp-rt-top {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    font-size: 11.5px;
  }

  .ksp-rt-bars {
    display: grid;
    gap: 10px;
  }

  .ksp-bar-row {
    display: grid;
    grid-template-columns: 155px 1fr 84px;
    align-items: center;
    gap: 10px;
    font-size: 11.5px;
  }

  @media (max-width: 600px) {
    .ksp-bar-row {
      grid-template-columns: 1fr;
      gap: 4px;
    }
  }

  .ksp-bar-track {
    height: 12px;
    border-radius: 999px;
    background: rgb(var(--pal-94a3b8) / 0.18);
    overflow: hidden;
  }

  .ksp-bar-fill {
    height: 100%;
    border-radius: 999px;
    position: relative;
    overflow: hidden;
  }

  .ksp-fill-proof { background: rgb(var(--pal-3df08a)); }
  .ksp-fill-conj { background: rgb(var(--pal-f59e0b)); }
  .ksp-fill-acct { background: rgb(var(--pal-00e5ff)); }
  .ksp-fill-open { background: rgb(var(--pal-94a3b8) / 0.55); }

  .ksp-shimmer::after {
    content: "";
    position: absolute;
    inset: 0;
    background: linear-gradient(90deg, transparent, rgb(var(--pal-ffffff) / 0.45), transparent);
    animation: ksp-sweep 2.2s ease-in-out infinite;
  }

  .ksp-ladder-max {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 12px;
    padding: 10px 12px;
    border-radius: 8px;
    border: 1px dashed rgb(var(--pal-94a3b8) / 0.35);
    font-size: 12px;
  }

  /* Surface B: Donut Hero + Chips */
  .ksp-donut-hero {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 20px;
  }

  .ksp-stat-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    flex: 1;
  }

  .ksp-chip {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    min-height: 38px;
    padding: 6px 12px;
    border-radius: 999px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.32);
    background: transparent;
    color: inherit;
    font-size: 11.5px;
    cursor: pointer;
    opacity: 0.8;
    transition: transform 0.15s ease, opacity 0.15s ease;
  }

  .ksp-chip:hover, .ksp-chip.active {
    opacity: 1;
    transform: translateY(-1px);
  }

  .ksp-chip.proof.active { border-color: rgb(var(--pal-3df08a)); background: rgb(var(--pal-3df08a) / 0.14); }
  .ksp-chip.conj.active { border-color: rgb(var(--pal-f59e0b)); background: rgb(var(--pal-f59e0b) / 0.14); }
  .ksp-chip.open.active { border-color: rgb(var(--pal-94a3b8)); background: rgb(var(--pal-94a3b8) / 0.18); }

  .ksp-status-list {
    display: grid;
    gap: 6px;
    max-height: 340px;
    overflow-y: auto;
  }

  .ksp-status-row {
    display: flex;
    align-items: flex-start;
    gap: 10px;
    padding: 8px 10px;
    border-radius: 8px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.18);
    font-size: 12px;
    line-height: 1.4;
    animation: ksp-rise 0.25s ease-out both;
  }

  /* Surface C: Vertical Rung Ladder */
  .ksp-ladder-chart {
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 12px;
    align-items: end;
    padding: 12px 6px 4px;
  }

  @media (max-width: 640px) {
    .ksp-ladder-chart {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
  }

  .ksp-ladder-col {
    display: grid;
    justify-items: center;
    gap: 7px;
    animation: ksp-rise 0.35s ease-out both;
  }

  .ksp-col-lanes {
    font-size: 10px;
    opacity: 0.72;
  }

  .ksp-col-rail {
    width: 100%;
    max-width: 58px;
    height: 130px;
    border-radius: 10px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.22);
    background: rgb(var(--pal-94a3b8) / 0.08);
    display: flex;
    align-items: flex-end;
    overflow: hidden;
  }

  .ksp-col-bar {
    width: 100%;
    border-radius: 8px 8px 0 0;
  }

  .ksp-col-q {
    font-size: 12px;
    font-weight: 700;
  }

  .ksp-note {
    margin: 0;
    font-size: 11.5px;
    opacity: 0.8;
  }

  .ksp-pill {
    display: inline-block;
    font-size: 10px;
    padding: 2px 7px;
    border-radius: 4px;
    border: 1px solid rgb(var(--pal-94a3b8) / 0.38);
    font-weight: 700;
    white-space: nowrap;
  }

  .ksp-pill.proof { border-color: rgb(var(--pal-3df08a) / 0.72); color: rgb(var(--pal-3df08a)); }
  .ksp-pill.conj { border-color: rgb(var(--pal-f59e0b) / 0.72); color: rgb(var(--pal-f59e0b)); }
  .ksp-pill.acct { border-color: rgb(var(--pal-00e5ff) / 0.72); color: rgb(var(--pal-00e5ff)); }
  .ksp-pill.open { border-color: rgb(var(--pal-94a3b8) / 0.55); color: rgb(var(--pal-94a3b8)); }

  :global([data-theme="light"]) .ksp-pill.proof { color: rgb(var(--pal-15803d)); }
  :global([data-theme="light"]) .ksp-pill.acct { color: rgb(var(--pal-0369a1)); }
  :global([data-theme="light"]) .ksp-pill.open { color: rgb(var(--pal-334155)); }

  @keyframes ksp-spin {
    from { transform: rotate(0deg); }
    to { transform: rotate(360deg); }
  }

  @keyframes ksp-sweep {
    0% { transform: translateX(-100%); }
    100% { transform: translateX(100%); }
  }

  @keyframes ksp-rise {
    from { opacity: 0; transform: translateY(10px); }
    to { opacity: 1; transform: translateY(0); }
  }

  @media (prefers-reduced-motion: reduce) {
    .ksp-orbit, .ksp-shimmer::after, .ksp-gauge-card, .ksp-status-row, .ksp-ladder-col {
      animation: none;
    }
  }
  .ksp-meta-strip {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    padding: 8px 10px;
    border-radius: 8px;
    border: 1px dashed rgb(var(--pal-94a3b8) / 0.3);
    font-size: 10.5px;
  }
  .ksp-meta-strip > div {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 5px;
  }
  .ksp-meta-k {
    opacity: 0.72;
    font-weight: 700;
  }

  .ksp-lane-trio { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; }
  @media (max-width: 820px) { .ksp-lane-trio { grid-template-columns: 1fr; } }
  .ksp-lane-card { display: grid; justify-items: center; text-align: center; gap: 10px; padding: 18px 14px; border-radius: 14px; border: 1px solid rgb(var(--pal-94a3b8) / 0.24); background: rgb(var(--pal-94a3b8) / 0.05); animation: ksp-rise 0.4s cubic-bezier(0.22, 1, 0.36, 1) both; transition: transform 0.2s ease, box-shadow 0.2s ease; }
  .ksp-lane-card:hover { transform: translateY(-3px); }
  .ksp-viz-box { position: relative; width: 144px; height: 144px; display: grid; place-items: center; border-radius: 14px; overflow: hidden; }
  .ksp-viz-svg { width: 100%; height: 100%; display: block; }
  .ksp-viz-center { position: absolute; inset: 0; display: grid; place-content: center; text-align: center; pointer-events: none; }
  .ksp-viz-center-scrim { background: radial-gradient(circle, rgb(var(--pal-0a101d) / 0.82) 0%, transparent 66%); }
  :global([data-theme="light"]) .ksp-viz-center-scrim { background: radial-gradient(circle, rgb(var(--pal-ffffff) / 0.9) 0%, transparent 68%); }
  .ksp-viz-num { font-size: 18px; font-weight: 700; line-height: 1.1; }
  .ksp-viz-unit { font-size: 10px; letter-spacing: 0.1em; opacity: 0.78; }
  .ksp-lock-outer { fill: none; stroke: rgb(var(--pal-3df08a) / 0.42); stroke-width: 1.6; stroke-dasharray: 8 6; transform-origin: 70px 70px; animation: ksp-spin 18s linear infinite; }
  .ksp-lock-hex-a { fill: rgb(var(--pal-3df08a) / 0.05); stroke: rgb(var(--pal-3df08a) / 0.82); stroke-width: 1.8; transform-origin: 70px 70px; animation: ksp-spin-rev 26s linear infinite; }
  .ksp-lock-hex-b { fill: none; stroke: rgb(var(--pal-3df08a) / 0.55); stroke-width: 1.2; stroke-dasharray: 5 4; transform-origin: 70px 70px; animation: ksp-spin 14s linear infinite; }
  .ksp-lock-core-ring { fill: none; stroke: rgb(var(--pal-3df08a)); stroke-width: 1.8; transform-origin: 70px 70px; animation: ksp-lock-pulse 2.4s ease-in-out infinite; }
  .ksp-wave-box { border: 1px solid rgb(var(--pal-f59e0b) / 0.28); background: linear-gradient(180deg, rgb(var(--pal-f59e0b) / 0.04), rgb(var(--pal-f59e0b) / 0.1)); }
  .ksp-wave-bars { width: 100%; height: 100%; padding: 18px 10px; display: flex; align-items: flex-end; justify-content: space-between; gap: 3px; }
  .ksp-wave-bar { flex: 1; height: 45%; border-radius: 3px 3px 1px 1px; background: rgb(var(--pal-f59e0b) / 0.72); transform-origin: bottom; animation: ksp-wave 1.4s ease-in-out infinite alternate; }
  .ksp-radar-ring { fill: none; stroke: rgb(var(--pal-00e5ff) / 0.34); stroke-width: 1.2; }
  .ksp-radar-ring.inner { stroke-dasharray: 4 5; }
  .ksp-radar-axis { stroke: rgb(var(--pal-00e5ff) / 0.18); stroke-width: 1; }
  .ksp-radar-sweep { transform-origin: 70px 70px; animation: ksp-spin 4.8s linear infinite; }
  .ksp-radar-cone { fill: rgb(var(--pal-00e5ff) / 0.18); }
  .ksp-radar-beam { stroke: rgb(var(--pal-00e5ff)); stroke-width: 1.8; }
  .ksp-radar-blip { fill: rgb(var(--pal-00e5ff)); animation: ksp-blip 2.4s ease-in-out infinite; }
  .ksp-radar-blip.b2 { animation-delay: 0.8s; }
  .ksp-radar-blip.b3 { animation-delay: 1.5s; }
  @keyframes ksp-spin-rev { from { transform: rotate(360deg); } to { transform: rotate(0deg); } }
  @keyframes ksp-lock-pulse { 0%, 100% { transform: scale(0.96); opacity: 0.55; } 50% { transform: scale(1.06); opacity: 1; } }
  @keyframes ksp-wave { 0% { transform: scaleY(0.28); opacity: 0.48; } 100% { transform: scaleY(1.85); opacity: 0.95; } }
  @keyframes ksp-blip { 0%, 100% { opacity: 0.2; transform: scale(0.8); } 50% { opacity: 1; transform: scale(1.25); } }
  @media (prefers-reduced-motion: reduce) { .ksp-lock-outer, .ksp-lock-hex-a, .ksp-lock-hex-b, .ksp-lock-core-ring, .ksp-wave-bar, .ksp-radar-sweep, .ksp-radar-blip { animation: none; } }

  .ksp-roster-grid, .ksp-region-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 8px; }
  .ksp-roster-card, .ksp-region-card { display: grid; gap: 4px; padding: 9px 11px; border-radius: 9px; border: 1px solid rgb(var(--pal-94a3b8) / 0.22); background: rgb(var(--pal-94a3b8) / 0.04); font-size: 11px; }
  .ksp-roster-card small, .ksp-region-card p { margin: 0; font-size: 11px; line-height: 1.4; opacity: 0.82; }
</style>
