<script lang="ts">
  import { gateway } from "../lib/api";
  import { onMount } from "svelte";
  import ProvChip from "../components/ProvChip.svelte";
  // VERIFY — THE PROOF MONUMENT (v2). Architectural two-chamber public proof
  // entry: the 3D-faceted Obsidian Three-Rune Monolith (left) isolates
  // Signature, Chain Link and Evidence Root with live SHA-512 input
  // fingerprinting, while the Ingress Console (right) supports receipt IDs,
  // pasteable JSON bundles, and drag-and-drop .json files. Zero signup.
  import { go } from "../lib/router.svelte";

  type RuneIdx = 0 | 1 | 2;

  interface RuneSpec {
    idx: RuneIdx;
    num: string;
    short: string;
    name: string;
    primitive: string;
    offset: string;
    color: string;
    glow: string;
    scanY: number;
    summary: string;
    isolation: string;
  }

  const RUNES: RuneSpec[] = [
    {
      idx: 0,
      num: "RUNE I",
      short: "SIG",
      name: "SIGNATURE",
      primitive: "ML-DSA-87 · POST-QUANTUM",
      offset: "0x00..20",
      color: "#00e5ff",
      glow: "rgba(0, 229, 255, 0.36)",
      scanY: 50,
      summary: "Verifies the lattice signature directly against the canonical receipt digest and issuer public key.",
      isolation: "ISOLATED FAULT → Tampered verdict, altered timestamp, or forged issuer key."
    },
    {
      idx: 1,
      num: "RUNE II",
      short: "CHAIN",
      name: "CHAIN LINK",
      primitive: "prev_hash · LEDGER CONTINUITY",
      offset: "0x20..40",
      color: "#a855f7",
      glow: "rgba(168, 85, 247, 0.36)",
      scanY: 100,
      summary: "Confirms prev_hash binds this receipt into the append-only sequence without gaps or rewrites.",
      isolation: "ISOLATED FAULT → Detached record, reordered history, or broken sequence link."
    },
    {
      idx: 2,
      num: "RUNE III",
      short: "ROOT",
      name: "EVIDENCE ROOT",
      primitive: "SHA-512 · MERKLE RECOMPUTE",
      offset: "0x40..80",
      color: "#f59e0b",
      glow: "rgba(245, 158, 11, 0.36)",
      scanY: 150,
      summary: "Recomputes the Merkle evidence root in your browser from public hashes alone: zero plaintext needed.",
      isolation: "ISOLATED FAULT → Modified source citation or mismatched artifact hash."
    }
  ];

  let receiptId = $state("");
  let bundle = $state("");
  let navigating = $state(false);
  let err = $state("");
  let statusSource = $state<"live" | "sim" | "mock">("sim");
  let statusLoading = $state(true);
  let statusErr = $state("");
  let revSummary = $state("");

  onMount(() => {
    void (async () => {
      statusLoading = true;
      statusErr = "";
      try {
        const [pRes, rRes] = await Promise.allSettled([
          gateway.proof.summary(),
          gateway.verify.revocationStatus(),
        ]);
        const liveCount = (pRes.status === "fulfilled" ? 1 : 0) + (rRes.status === "fulfilled" ? 1 : 0);
        if (liveCount > 0) {
          statusSource = "live";
          revSummary = rRes.status === "fulfilled" ? "revocation check live" : "proof summary live";
          if (liveCount < 2) statusErr = "One public status check did not answer.";
        } else {
          statusSource = "mock";
          statusErr = "Public proof and revocation checks could not reach the gateway.";
        }
      } catch (e) {
        statusSource = "mock";
        statusErr = e instanceof Error ? e.message : "Could not check gateway status.";
      } finally {
        statusLoading = false;
      }
    })();
  });

  let mode = $state<"id" | "bundle">("id");
  let activeRune = $state<RuneIdx>(0);
  let dragging = $state(false);
  let liveDigest = $state("");

  const selectedRune = $derived(RUNES[activeRune]);

  // Live client-side inspection of pasted JSON bundle (read-only preview)
  const bundlePreview = $derived.by(() => {
    const raw = bundle.trim();
    if (!raw) return { state: "empty" as const, id: "", hasSig: false, hasChain: false, hasRoot: false };
    try {
      const obj = JSON.parse(raw) as Record<string, unknown>;
      if (!obj || typeof obj !== "object" || Array.isArray(obj)) {
        return { state: "invalid" as const, id: "", hasSig: false, hasChain: false, hasRoot: false };
      }
      const id = String(obj.receipt_id ?? obj.receipt_number ?? obj.id ?? "").trim();
      const hasSig = Boolean(obj.signature ?? obj.sig ?? obj.mldsa_sig);
      const hasChain = Boolean(obj.prev_hash ?? obj.previous_hash ?? obj.chain_hash);
      const hasRoot = Boolean(obj.evidence_root ?? obj.merkle_root ?? obj.root);
      return {
        state: id ? ("ready" as const) : ("noid" as const),
        id,
        hasSig,
        hasChain,
        hasRoot
      };
    } catch {
      return { state: "invalid" as const, id: "", hasSig: false, hasChain: false, hasRoot: false };
    }
  });

  const armedTarget = $derived.by(() => {
    if (mode === "id") return receiptId.trim();
    return bundlePreview.id;
  });

  const rawMaterial = $derived(mode === "id" ? receiptId.trim() : bundle.trim());

  // Real-time browser SHA-512 fingerprint of current input material
  $effect(() => {
    const material = rawMaterial;
    if (!material) {
      liveDigest = "";
      return;
    }
    let cancelled = false;
    (async () => {
      try {
        if (typeof window !== "undefined" && window.crypto?.subtle) {
          const bytes = new TextEncoder().encode(material);
          const buf = await window.crypto.subtle.digest("SHA-512", bytes);
          if (cancelled) return;
          const hex = Array.from(new Uint8Array(buf))
            .map((b) => b.toString(16).padStart(2, "0"))
            .join("");
          liveDigest = hex;
        } else {
          // Deterministic fallback when subtle crypto is unavailable
          let h1 = 0x811c9dc5;
          let h2 = 0x1b873593;
          for (let i = 0; i < material.length; i++) {
            const c = material.charCodeAt(i);
            h1 = Math.imul(h1 ^ c, 0x01000193);
            h2 = Math.imul(h2 ^ (c + i), 0x85ebca6b);
          }
          if (!cancelled) {
            liveDigest = ((h1 >>> 0).toString(16).padStart(8, "0") + (h2 >>> 0).toString(16).padStart(8, "0")).repeat(4);
          }
        }
      } catch {
        if (!cancelled) liveDigest = "";
      }
    })();
    return () => {
      cancelled = true;
    };
  });

  function verifyId(): void {
    const id = receiptId.trim();
    if (!id) { err = "Enter a receipt number to verify."; return; }
    err = "";
    go("/verify/" + encodeURIComponent(id));
  }

  function verifyBundle(): void {
    const raw = bundle.trim();
    if (!raw) { err = "Paste a portable receipt bundle (JSON)."; return; }
    try {
      const obj = JSON.parse(raw) as Record<string, unknown>;
      const id = String(obj.receipt_id ?? obj.receipt_number ?? obj.id ?? "").trim();
      if (!id) { err = "Bundle has no receipt_id / receipt_number / id field."; return; }
      err = "";
      go("/verify/" + encodeURIComponent(id));
    } catch {
      err = "That is not valid JSON. Paste the exported receipt bundle.";
    }
  }

  function formatBundleJson(): void {
    const raw = bundle.trim();
    if (!raw) return;
    try {
      const parsed = JSON.parse(raw);
      bundle = JSON.stringify(parsed, null, 2);
      err = "";
    } catch {
      err = "Cannot format: fix invalid JSON syntax first.";
    }
  }

  async function onDropBundle(e: DragEvent): Promise<void> {
    e.preventDefault();
    dragging = false;
    const file = e.dataTransfer?.files?.[0];
    if (!file) return;
    try {
      const text = await file.text();
      bundle = text;
      mode = "bundle";
      err = "";
    } catch {
      err = "Unable to read dropped file.";
    }
  }

  function onIdKey(e: KeyboardEvent): void {
    if (e.key === "Enter") verifyId();
  }

  function onBundleKey(e: KeyboardEvent): void {
    if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
      e.preventDefault();
      verifyBundle();
    }
  }

  function onWindowKey(e: KeyboardEvent): void {
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    const t = e.target;
    if (t instanceof HTMLElement && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.isContentEditable)) return;
    if (e.key === "1") { e.preventDefault(); activeRune = 0; }
    else if (e.key === "2") { e.preventDefault(); activeRune = 1; }
    else if (e.key === "3") { e.preventDefault(); activeRune = 2; }
  }

  function trackPointer(e: PointerEvent): void {
    const el = e.currentTarget as HTMLElement;
    const rect = el.getBoundingClientRect();
    el.style.setProperty("--mx", `${((e.clientX - rect.left) / rect.width) * 100}%`);
    el.style.setProperty("--my", `${((e.clientY - rect.top) / rect.height) * 100}%`);
  }

  const CONSERVATION_REQUIRED = [
    "schema_version",
    "alg_id",
    "alg_version",
    "key_class",
    "key_id",
    "fips204_context",
    "digest_algorithm",
    "arithmetic_domain",
    "input_root_source",
    "inputs_merkle_root",
    "leaf_count",
    "input_leaves",
    "output_allocations",
    "public_residual",
    "invariant_digest",
    "evidence_label",
    "signature",
    "public_key",
  ] as const;

  let consJson = $state("");
  let consBusy = $state(false);
  let consErr = $state("");
  let consMissing = $state<string[]>([]);
  let consResult = $state("");
  let consProv = $state<"live" | "sim" | "mock">("mock");

  async function runConservation(): Promise<void> {
    consErr = "";
    consMissing = [];
    consResult = "";
    const raw = consJson.trim();
    if (!raw) {
      consErr = "Paste a JSON ConservationStatement first.";
      consProv = "mock";
      return;
    }
    let parsed: unknown;
    try {
      parsed = JSON.parse(raw);
    } catch {
      consErr = "Invalid JSON syntax.";
      consProv = "mock";
      return;
    }
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      consErr = "Expected a single JSON object.";
      consProv = "mock";
      return;
    }
    const obj = parsed as Record<string, unknown>;
    const missing = CONSERVATION_REQUIRED.filter((k) => !(k in obj));
    if (missing.length > 0) {
      consMissing = [...missing];
      consErr = "Required fields are missing from the statement.";
      consProv = "mock";
      return;
    }
    consBusy = true;
    consProv = "sim";
    try {
      const res = await gateway.verify.conservation(obj);
      consResult = JSON.stringify(res ?? {}, null, 2);
      consProv = "live";
    } catch (e) {
      consErr = e instanceof Error && e.message ? e.message : "Could not reach conservation verifier.";
      consProv = "mock";
    } finally {
      consBusy = false;
    }
  }

  function clearConservation(): void {
    consJson = "";
    consErr = "";
    consMissing = [];
    consResult = "";
    consProv = "mock";
  }

</script>

<svelte:window onkeydown={onWindowKey} />

<div class="vh" data-theme="dark" style="--rc: {selectedRune.color}; --rg: {selectedRune.glow};">
  <div class="vh-aurora" aria-hidden="true"></div>
  <div class="vh-grid-floor" aria-hidden="true"></div>
  <div class="vh-drift" aria-hidden="true">
    {#each Array(12) as _, i}
      <i style="--dx:{(i * 149) % 100}vw; --dy:{(i * 233) % 100}vh; --dd:{(i % 6) * 1.3}s; --ds:{3 + (i % 4)}s"></i>
    {/each}
  </div>

  <!-- ══ TOP TELEMETRY BAR ══ -->
  <header class="vh-top">
    <button class="vh-back mono" data-nav onclick={() => go("/")} type="button">← HOME</button>
    <div class="vh-brand-wrap">
      <span class="vh-brand font-display">HARMOS <span class="vh-accent">VERIFY</span></span>
      <span class="vh-subbrand mono">PUBLIC RECEIPT CHECKER</span>
    </div>
    <span class="vh-tag mono" title={statusErr || revSummary || undefined}><ProvChip source={statusSource} title={statusErr || revSummary || undefined} /> {statusLoading ? "CHECKING…" : statusErr ? "PARTIAL / OFFLINE" : "PUBLIC · NO SIGNUP"}</span>
  </header>

  <!-- ══ TWO-CHAMBER ARCHITECTURAL STAGE ══ -->
  <main class="vh-stage">
    <!-- LEFT CHAMBER: THE 3D-FACETED OBSIDIAN THREE-RUNE MONOLITH -->
    <section class="monolith-chamber" class:is-armed={Boolean(armedTarget)}
             aria-label="Three Cryptographic Proof Runes" onpointermove={trackPointer}>
      <div class="mc-top mono">
        <span class="mc-status" class:armed={Boolean(armedTarget)}>
          <i class="mc-dot"></i>
          {armedTarget ? `TARGET LOCKED // ${armedTarget}` : "MONOLITH STANDBY // AWAITING ID"}
        </span>
        <span class="mc-mode">OFFSET {selectedRune.offset}</span>
      </div>

      <div class="mc-arena">
        <!-- 3D Faceted Obsidian Obelisk SVG -->
        <div class="obelisk-wrap">
          <svg class="obelisk-svg" viewBox="0 0 156 220" aria-hidden="true">
            <defs>
              <linearGradient id="ob-left" x1="0" y1="0" x2="1" y2="1">
                <stop offset="0%" stop-color="#152b42"/>
                <stop offset="100%" stop-color="#050b12"/>
              </linearGradient>
              <linearGradient id="ob-right" x1="1" y1="0" x2="0" y2="1">
                <stop offset="0%" stop-color="#0c1826"/>
                <stop offset="100%" stop-color="#020509"/>
              </linearGradient>
              <linearGradient id="ob-core" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stop-color="#0e1e30"/>
                <stop offset="55%" stop-color="#060e17"/>
                <stop offset="100%" stop-color="#03060b"/>
              </linearGradient>
              <linearGradient id="ob-laser" x1="0" y1="0" x2="1" y2="0">
                <stop offset="0%" stop-color="rgba(103,232,249,0)"/>
                <stop offset="50%" stop-color={selectedRune.color}/>
                <stop offset="100%" stop-color="rgba(103,232,249,0)"/>
              </linearGradient>
              <radialGradient id="ob-halo" cx="50%" cy="50%" r="50%">
                <stop offset="0%" stop-color={selectedRune.glow}/>
                <stop offset="100%" stop-color="rgba(2,4,6,0)"/>
              </radialGradient>
            </defs>

            <!-- Dynamic harmonic aura -->
            <ellipse cx="78" cy="106" rx="70" ry="92" fill="url(#ob-halo)"/>

            <!-- Calibration rings -->
            <circle class="ob-dial" cx="78" cy="100" r="66" fill="none" stroke="rgba(122,160,210,0.14)" stroke-width="1" stroke-dasharray="3 6"/>

            <!-- Armed lock-on corner reticles -->
            {#if armedTarget}
              <g stroke="#22c55e" stroke-width="1.4" opacity="0.85">
                <path d="M22 24 H32 M22 24 V34"/>
                <path d="M134 24 H124 M134 24 V34"/>
                <path d="M22 184 H32 M22 184 V174"/>
                <path d="M134 184 H124 M134 184 V174"/>
              </g>
            {/if}

            <!-- 3D Faceted Obelisk Stone -->
            <!-- Outer silhouette -->
            <path d="M78 8 L106 26 L116 190 L40 190 L50 26 Z" fill="url(#ob-core)" stroke={selectedRune.color} stroke-opacity="0.65" stroke-width="1.3"/>
            <!-- Left chamfered bevel -->
            <path d="M78 8 L50 26 L40 190 L54 184 L61 32 Z" fill="url(#ob-left)" opacity="0.85"/>
            <!-- Right chamfered bevel -->
            <path d="M78 8 L106 26 L116 190 L102 184 L95 32 Z" fill="url(#ob-right)" opacity="0.9"/>
            <!-- Center inner face -->
            <path d="M78 16 L95 32 L102 184 L54 184 L61 32 Z" fill="none" stroke="rgba(148,182,226,0.2)" stroke-width="0.9"/>

            <!-- Conduit spine linking the 3 runes -->
            <line x1="78" y1="50" x2="78" y2="150" stroke="rgba(148,182,226,0.24)" stroke-width="1.2" stroke-dasharray="2 4"/>

            <!-- Targeted laser scan bar slewing to selected rune Y -->
            <rect class="ob-scanner" x="36" y={selectedRune.scanY - 2} width="84" height="4" rx="2" fill="url(#ob-laser)"/>

            <!-- RUNE I (y=50): ML-DSA-87 Signature -->
            <g class="ob-rune" class:active={activeRune === 0}>
              <circle cx="78" cy="50" r="18" fill="none" stroke="rgba(0,229,255,0.22)" stroke-width="0.9" stroke-dasharray="2 3"/>
              <circle cx="78" cy="50" r="13.5" fill="rgba(0,229,255,0.09)" stroke="#00e5ff" stroke-width={activeRune === 0 ? "1.8" : "1"}/>
              <path d="M70 50 H86 M78 42 V58" stroke="#00e5ff" stroke-width="2" stroke-linecap="round"/>
            </g>

            <!-- RUNE II (y=100): Chain Link prev_hash -->
            <g class="ob-rune" class:active={activeRune === 1}>
              <circle cx="78" cy="100" r="18" fill="none" stroke="rgba(168,85,247,0.22)" stroke-width="0.9" stroke-dasharray="2 3"/>
              <circle cx="78" cy="100" r="13.5" fill="rgba(168,85,247,0.09)" stroke="#a855f7" stroke-width={activeRune === 1 ? "1.8" : "1"}/>
              <path d="M69 96 H87 M69 104 H87" stroke="#c084fc" stroke-width="2" stroke-linecap="round"/>
            </g>

            <!-- RUNE III (y=150): Evidence Merkle Root -->
            <g class="ob-rune" class:active={activeRune === 2}>
              <circle cx="78" cy="150" r="18" fill="none" stroke="rgba(245,158,11,0.22)" stroke-width="0.9" stroke-dasharray="2 3"/>
              <circle cx="78" cy="150" r="13.5" fill="rgba(245,158,11,0.09)" stroke="#f59e0b" stroke-width={activeRune === 2 ? "1.8" : "1"}/>
              <path d="M71 150 L76 155 L86 144" fill="none" stroke="#fbbf24" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/>
            </g>

            <!-- Holographic plinth -->
            <ellipse cx="78" cy="204" rx="52" ry="6.5" fill="rgba(103,232,249,0.16)" stroke={selectedRune.color} stroke-opacity="0.45" stroke-width="0.9"/>
          </svg>
        </div>

        <!-- Interactive Three-Rune Selector Cards -->
        <div class="rune-stack" role="group" aria-label="Inspect cryptographic check">
          {#each RUNES as r}
            <button type="button"
                    class="rune-btn"
                    class:active={activeRune === r.idx}
                    aria-pressed={activeRune === r.idx}
                    style="--bc: {r.color}; --bg: {r.glow};"
                    onpointerenter={() => (activeRune = r.idx)}
                    onfocus={() => (activeRune = r.idx)}
                    onclick={() => (activeRune = r.idx)}>
              <div class="rb-head mono">
                <span class="rb-num">{r.num} · [{r.idx + 1}]</span>
                <span class="rb-prim">{r.primitive}</span>
              </div>
              <span class="rb-name font-display">{r.name}</span>
            </button>
          {/each}
        </div>
      </div>

      <!-- Active Rune Diagnostic Readout -->
      <div class="rune-readout">
        <div class="rr-bar mono">
          <span>{selectedRune.num} // {selectedRune.name}</span>
          <span>INDEPENDENT VERDICT</span>
        </div>
        <p class="rr-desc">{selectedRune.summary}</p>
        <p class="rr-fault mono">{selectedRune.isolation}</p>
      </div>

      <!-- Live SHA-512 Client Fingerprint Bar -->
      <div class="digest-bar mono" aria-live="polite">
        <span class="dg-tag">SHA-512</span>
        <span class="dg-hex" title={liveDigest}>
          {liveDigest ? `${liveDigest.slice(0, 24)}…${liveDigest.slice(-16)}` : "000000000000000000000000…0000000000000000"}
        </span>
        <span class="dg-state" class:live={Boolean(liveDigest)}>{liveDigest ? "LOCAL HASH" : "IDLE"}</span>
      </div>
    </section>

    <!-- RIGHT CHAMBER: HERO THESIS & VERIFICATION INGRESS CONSOLE -->
    <section class="console-chamber" aria-label="Receipt Verification Entry">
      <div class="vh-intro">
        <span class="vh-kicker mono">◈ NO ACCOUNT NEEDED</span>
        <h1 class="vh-title font-display">VERIFY A <span class="vh-title-grad">RECEIPT</span></h1>
<p class="harmos-plain-sub" data-plain-subtitle="1">Paste a receipt ID or proof file to check whether it has been altered since issue.</p>

        <p class="vh-sub">Upload or paste any Harmos receipt to verify its post-quantum signature locally. Three checks, reported separately, never one green blob.</p>
      </div>

      <div class="vh-card" role="group" aria-label="Receipt verification" onpointermove={trackPointer}>
        <span class="bracket tl" aria-hidden="true"></span>
        <span class="bracket tr" aria-hidden="true"></span>
        <span class="bracket bl" aria-hidden="true"></span>
        <span class="bracket br" aria-hidden="true"></span>

        <div class="vh-tabs" role="tablist">
          <button class="vh-tab mono" class:on={mode === "id"} role="tab" aria-selected={mode === "id"}
                  onclick={() => { mode = "id"; err = ""; }} type="button">
            1. BY RECEIPT ID
          </button>
          <button class="vh-tab mono" class:on={mode === "bundle"} role="tab" aria-selected={mode === "bundle"}
                  onclick={() => { mode = "bundle"; err = ""; }} type="button">
            2. PASTE PROOF FILE (JSON)
          </button>
        </div>

        {#if mode === "id"}
          <div class="field-head">
            <label class="vh-label mono" for="vh-id">RECEIPT NUMBER</label>
            <span class="field-hint mono">PRESS ENTER TO CHECK</span>
          </div>
          <div class="input-shell">
            <input id="vh-id" class="vh-input mono" type="text" bind:value={receiptId} onkeydown={onIdKey}
                   placeholder="e.g. HRM-2026-000123" autocomplete="off" spellcheck="false" />
            {#if receiptId}
              <button type="button" class="clear-btn mono" aria-label="Clear receipt number"
                      onclick={() => { receiptId = ""; err = ""; }}>×</button>
            {/if}
          </div>
          <div class="anatomy-row mono">
            <span>FORMAT: PREFIX-YEAR-SEQUENCE</span>
            <button type="button" class="sample-pill mono"
                    onclick={() => { receiptId = "HRM-2026-000123"; err = ""; }}>
              SAMPLE: HRM-2026-000123
            </button>
          </div>
        {:else}
          <div class="field-head">
            <label class="vh-label mono" for="vh-bundle">RECEIPT PROOF FILE (JSON)</label>
            <span class="bundle-badge mono" data-state={bundlePreview.state}>
              {#if bundlePreview.state === "ready"}
                ◈ ID: {bundlePreview.id}
              {:else if bundlePreview.state === "noid"}
                ◇ JSON OK · MISSING ID
              {:else if bundlePreview.state === "invalid"}
                ✕ INVALID JSON
              {:else}
                PASTE OR DROP .JSON
              {/if}
            </span>
          </div>
          <div class="drop-shell"
               class:dragging
               role="region"
               aria-label="Receipt bundle drop zone"
               ondragover={(e) => { e.preventDefault(); dragging = true; }}
               ondragleave={() => (dragging = false)}
               ondrop={onDropBundle}>
            <textarea id="vh-bundle" class="vh-textarea mono" bind:value={bundle} rows="5"
                      onkeydown={onBundleKey}
                      placeholder={'{\n  "receipt_id": "HRM-2026-000123",\n  ...\n}'} spellcheck="false"></textarea>
          </div>
          <div class="bundle-tools mono">
            <span class="bt-hint">DROP PROOF FILE OR PRESS CTRL+ENTER</span>
            <div class="bt-actions">
              {#if bundle.trim()}
                <button type="button" class="mini-tool mono" onclick={formatBundleJson}>FORMAT JSON</button>
                <button type="button" class="mini-tool mono" onclick={() => { bundle = ""; err = ""; }}>CLEAR</button>
              {/if}
            </div>
          </div>
        {/if}

        <!-- 3-Gate Pre-Flight Matrix -->
        <div class="preflight-strip mono" aria-label="Pre-flight verification gates">
          <div class="pf-cell" class:lit={mode === "id" ? Boolean(armedTarget) : bundlePreview.hasSig}>
            <span class="pf-k">[I] ML-DSA-87</span>
            <span class="pf-v">{mode === "id" ? (armedTarget ? "FETCH" : "WAIT") : (bundlePreview.hasSig ? "FOUND" : "AUTO")}</span>
          </div>
          <div class="pf-cell" class:lit={mode === "id" ? Boolean(armedTarget) : bundlePreview.hasChain}>
            <span class="pf-k">[II] PREV_HASH</span>
            <span class="pf-v">{mode === "id" ? (armedTarget ? "FETCH" : "WAIT") : (bundlePreview.hasChain ? "FOUND" : "AUTO")}</span>
          </div>
          <div class="pf-cell" class:lit={mode === "id" ? Boolean(armedTarget) : bundlePreview.hasRoot}>
            <span class="pf-k">[III] MERKLE</span>
            <span class="pf-v">{mode === "id" ? (armedTarget ? "FETCH" : "WAIT") : (bundlePreview.hasRoot ? "FOUND" : "AUTO")}</span>
          </div>
        </div>

        {#if mode === "id"}
          <button class="vh-go font-display" onclick={verifyId} type="button" disabled={navigating}>
            <span>VERIFY RECEIPT</span>
            <span class="vh-arr">→</span>
          </button>
        {:else}
          <button class="vh-go font-display" onclick={verifyBundle} type="button" disabled={navigating}>
            <span>VERIFY BUNDLE</span>
            <span class="vh-arr">→</span>
          </button>
        {/if}

        {#if err}<p class="vh-err mono" role="alert">⚠ {err}</p>{/if}

        <div class="vh-privacy">
          <span class="priv-badge mono">◈ ZERO-KNOWLEDGE PRIVACY</span>
          <p class="vh-note mono">The receipt's question and answer text are never shown here — only hashes, verdict, timestamps and the three checks. A private receipt is indistinguishable from one that never existed.</p>
        </div>
      </div>
    </section>
  
  <section class="cons-panel" aria-label="Conservation statement verifier">
    <div class="cons-head">
      <div>
        <h2 class="cons-title mono">CONSERVATION STATEMENT CHECK</h2>
        <p class="cons-sub">Paste a signed statement JSON to submit directly to /v1/verify/conservation (no login required).</p>
      </div>
      <ProvChip source={consProv} title="Conservation verification endpoint status" />
    </div>
    <textarea
      class="cons-input mono"
      rows="6"
      bind:value={consJson}
      placeholder="Paste ConservationStatement JSON object here…"
      aria-label="Conservation statement JSON"
    ></textarea>
    <div class="cons-actions">
      <button type="button" class="cons-btn mono" onclick={() => void runConservation()} disabled={consBusy}>
        {consBusy ? "CHECKING…" : "VERIFY STATEMENT"}
      </button>
      <button type="button" class="cons-btn is-ghost mono" onclick={clearConservation} disabled={consBusy}>
        CLEAR
      </button>
    </div>
    {#if consErr}
      <div class="cons-msg is-err mono" role="alert">
        {consErr}
        {#if consMissing.length > 0}
          <div class="cons-missing">Missing: {consMissing.join(", ")}</div>
        {/if}
      </div>
    {/if}
    {#if consResult}
      <pre class="cons-out mono" role="status" aria-live="polite">{consResult}</pre>
    {/if}
  </section>
</main>

  <!-- ══ FOOTER ══ -->
  <footer class="vh-foot">
    <div class="foot-left mono">
      <span class="vh-foot-line">NO ACCOUNT NEEDED · CHECKS PUBLIC DATA ONLY</span>
      <span class="foot-keys">RUNES [1–3]</span>
    </div>
    <button class="vh-waitlist mono" data-nav onclick={() => go("/waitlist")} type="button">JOIN THE WAITLIST →</button>
  </footer>
</div>

<style>
  .vh {
    --rc: var(--harmos);
    --rg: rgba(0, 229, 255, 0.36);
    position: relative;
    min-height: 100vh;
    background: var(--bg-void);
    color: var(--ink-hi);
    overflow-x: hidden;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    align-items: center;
    gap: clamp(14px, 2.2vh, 24px);
    padding: 16px clamp(16px, 3.6vw, 48px) 16px;
    z-index: 0;
  }

  /* ── house ambient — continuous with Landing threshold ────── */
  .vh-aurora { position: fixed; inset: -20%; pointer-events: none; z-index: 0; filter: blur(90px); background:
    radial-gradient(36% 30% at 22% 24%, rgba(103,232,249,0.11), transparent 70%),
    radial-gradient(34% 28% at 80% 30%, rgba(168,85,247,0.09), transparent 70%),
    radial-gradient(36% 28% at 52% 90%, rgba(245,158,11,0.06), transparent 70%); }
  .vh-grid-floor { position: fixed; left: -20%; right: -20%; bottom: -6%; height: 44vh; pointer-events: none; z-index: 0; transform: perspective(340px) rotateX(62deg); transform-origin: bottom; background:
    linear-gradient(rgba(103,232,249,0.045) 1px, transparent 1px) 0 0 / 100% 34px,
    linear-gradient(90deg, rgba(103,232,249,0.045) 1px, transparent 1px) 0 0 / 34px 100%;
    mask-image: linear-gradient(to top, rgba(0,0,0,0.9), transparent 85%); -webkit-mask-image: linear-gradient(to top, rgba(0,0,0,0.9), transparent 85%);
    animation: vh-floor 7s linear infinite; }
  @keyframes vh-floor { to { background-position: 0 34px, 0 0; } }
  .vh-drift { position: fixed; inset: 0; pointer-events: none; z-index: 0; }
  .vh-drift i { position: absolute; left: var(--dx); top: var(--dy); width: 2px; height: 2px; border-radius: 50%; background: rgba(140,200,255,0.5); box-shadow: 0 0 6px rgba(103,232,249,0.6); animation: vh-rise var(--ds) linear infinite; animation-delay: var(--dd); opacity: 0; }
  @keyframes vh-rise { 0% { transform: translateY(0); opacity: 0; } 12% { opacity: 0.8; } 88% { opacity: 0.5; } 100% { transform: translateY(-42vh); opacity: 0; } }
  .vh > *:not(.vh-aurora):not(.vh-grid-floor):not(.vh-drift) { position: relative; z-index: 2; }
  .mono { font-family: 'JetBrains Mono', monospace; }
  .font-display { font-family: 'Orbitron', sans-serif; }

  /* ── top HUD bar ─────────────────────────────────────────── */
  .vh-top { width: 100%; max-width: 1240px; display: flex; align-items: center; justify-content: space-between; gap: 12px; padding-bottom: 10px; border-bottom: 1px solid rgba(122,160,210,0.1); }
  .vh-back { font: inherit; font-size: 9.5px; letter-spacing: 0.18em; color: var(--viz-6); background: rgba(8,13,22,0.65); border: 1px solid rgba(122,160,210,0.28); border-radius: 999px; padding: 6px 14px; cursor: pointer; transition: border-color 0.2s, color 0.2s, box-shadow 0.2s; }
  .vh-back:hover { border-color: rgba(103,232,249,0.55); color: var(--acc-soft); box-shadow: 0 0 16px rgba(103,232,249,0.18); }
  .vh-brand-wrap { text-align: center; }
  .vh-brand { font-size: 15px; font-weight: 700; letter-spacing: 0.09em; display: block; color: var(--sc-azure-97); }
  .vh-accent { color: var(--acc-soft); }
  .vh-subbrand { font-size: 7px; letter-spacing: 0.24em; color: rgba(122,160,210,0.48); display: block; margin-top: 2px; }
  .vh-tag { font-size: 8px; letter-spacing: 0.2em; color: var(--ok-soft); border: 1px solid rgba(34,197,94,0.32); background: rgba(34,197,94,0.06); border-radius: 999px; padding: 4px 11px; }

  /* ── two-chamber architectural stage ─────────────────────── */
  .vh-stage {
    width: 100%;
    max-width: 1240px;
    flex: 1;
    display: grid;
    grid-template-columns: 0.98fr 1.02fr;
    gap: clamp(20px, 3vw, 44px);
    align-items: center;
  }

  /* ── LEFT CHAMBER: OBSIDIAN THREE-RUNE MONOLITH ──────────── */
  .monolith-chamber {
    --mx: 50%;
    --my: 40%;
    display: flex;
    flex-direction: column;
    gap: 14px;
    padding: 20px 22px 18px;
    border-radius: 24px;
    background:
      radial-gradient(320px circle at var(--mx) var(--my), color-mix(in srgb, var(--rc) 11%, transparent), transparent 72%),
      linear-gradient(165deg, rgba(11, 19, 31, 0.74), rgba(4, 7, 13, 0.95));
    border: 1px solid color-mix(in srgb, var(--rc) 34%, rgba(122, 160, 210, 0.15));
    box-shadow: inset 0 1px 0 rgba(255,255,255,0.09), 0 22px 52px rgba(0,0,0,0.5);
    backdrop-filter: blur(16px);
    transition: border-color 0.35s ease;
  }
  .mc-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    font-size: 7.5px;
    letter-spacing: 0.16em;
    color: rgba(148, 182, 226, 0.56);
    padding-bottom: 10px;
    border-bottom: 1px solid rgba(122, 160, 210, 0.1);
  }
  .mc-status { display: inline-flex; align-items: center; gap: 6px; color: rgba(168, 200, 240, 0.7); max-width: 72%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .mc-status.armed { color: var(--ok-soft); }
  .mc-dot { width: 6px; height: 6px; border-radius: 50%; background: rgba(122, 160, 210, 0.45); flex-shrink: 0; }
  .mc-status.armed .mc-dot { background: var(--ok); box-shadow: 0 0 8px var(--ok); }

  .mc-arena {
    display: grid;
    grid-template-columns: 158px 1fr;
    gap: 16px;
    align-items: center;
  }
  .obelisk-wrap {
    width: 158px;
    height: 222px;
    display: grid;
    place-items: center;
    border-radius: 18px;
    background: rgba(3, 6, 11, 0.72);
    border: 1px solid rgba(122, 160, 210, 0.14);
  }
  .obelisk-svg { width: 150px; height: 214px; overflow: visible; }
  .ob-dial { transform-origin: 78px 100px; animation: ob-spin 42s linear infinite; }
  @keyframes ob-spin { to { transform: rotate(360deg); } }
  .ob-scanner { transition: y 0.35s cubic-bezier(0.22, 1, 0.36, 1); filter: drop-shadow(0 0 7px var(--rc)); }
  .ob-rune { opacity: 0.45; transition: opacity 0.3s ease; }
  .ob-rune.active { opacity: 1; filter: drop-shadow(0 0 9px var(--rc)); }

  .rune-stack { display: flex; flex-direction: column; gap: 9px; }
  .rune-btn {
    text-align: left;
    display: flex;
    flex-direction: column;
    gap: 4px;
    padding: 11px 13px;
    border-radius: 13px;
    cursor: pointer;
    color: var(--ink-hi);
    background: rgba(6, 11, 18, 0.78);
    border: 1px solid rgba(122, 160, 210, 0.14);
    transition: transform 0.25s ease, border-color 0.25s ease, box-shadow 0.25s ease, background 0.25s ease;
  }
  .rune-btn:hover, .rune-btn:focus-visible, .rune-btn.active {
    outline: none;
    transform: translateX(4px);
    border-color: var(--bc);
    background: linear-gradient(95deg, color-mix(in srgb, var(--bc) 15%, rgba(8,13,22,0.92)), rgba(6,11,18,0.9));
    box-shadow: 0 8px 22px var(--bg);
  }
  .rb-head { display: flex; justify-content: space-between; align-items: center; gap: 6px; font-size: 7px; letter-spacing: 0.14em; }
  .rb-num { color: var(--bc); font-weight: 700; }
  .rb-prim { color: rgba(148, 182, 226, 0.52); }
  .rb-name { font-size: 13px; font-weight: 700; letter-spacing: 0.08em; color: var(--sc-azure-97-4); }

  .rune-readout {
    display: flex;
    flex-direction: column;
    gap: 6px;
    padding: 12px 14px;
    border-radius: 14px;
    background: rgba(3, 6, 11, 0.68);
    border: 1px solid color-mix(in srgb, var(--rc) 28%, rgba(122, 160, 210, 0.12));
  }
  .rr-bar { display: flex; justify-content: space-between; font-size: 7.5px; letter-spacing: 0.18em; color: var(--rc); }
  .rr-desc { font-size: 11.5px; line-height: 1.55; color: var(--sc-azure-77-2); margin: 0; }
  .rr-fault { font-size: 8px; letter-spacing: 0.08em; color: rgba(252, 165, 165, 0.8); margin: 2px 0 0; }

  /* Live SHA-512 fingerprint footer bar */
  .digest-bar {
    display: grid;
    grid-template-columns: auto 1fr auto;
    align-items: center;
    gap: 8px;
    padding: 7px 11px;
    border-radius: 10px;
    background: rgba(2, 4, 8, 0.72);
    border: 1px solid rgba(122, 160, 210, 0.12);
    font-size: 7.5px;
    letter-spacing: 0.12em;
  }
  .dg-tag { color: var(--acc-soft); font-weight: 700; }
  .dg-hex { color: rgba(148, 182, 226, 0.52); min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  @media (max-width: 520px) { .dg-hex { white-space: normal; overflow-wrap: anywhere; text-align: center; } }
  .dg-state { color: rgba(122, 160, 210, 0.42); }
  .dg-state.live { color: var(--ok-soft); }

  /* ── RIGHT CHAMBER: HERO & VERIFICATION CONSOLE ──────────── */
  .console-chamber {
    display: flex;
    flex-direction: column;
    gap: 15px;
    animation: vh-in 0.7s cubic-bezier(0.2, 0.7, 0.1, 1) both;
  }
  @keyframes vh-in { from { opacity: 0; transform: translateY(14px); } to { opacity: 1; transform: none; } }

  .vh-intro { display: flex; flex-direction: column; gap: 7px; }
  .vh-kicker { font-size: 9.5px; letter-spacing: 0.32em; color: var(--acc-soft); }
  .vh-title { font-size: clamp(28px, 4vw, 48px); margin: 0; letter-spacing: 0.03em; line-height: 1.05; }
  .vh-title-grad { background: linear-gradient(92deg, var(--acc-soft), var(--harmos), var(--noorix)); -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent; }
  .vh-sub { font-size: 13px; line-height: 1.6; color: var(--sc-slate-66); margin: 0; max-width: 54ch; }

  .vh-card {
    --mx: 50%;
    --my: 20%;
    position: relative;
    display: flex;
    flex-direction: column;
    gap: 12px;
    padding: 22px 24px 18px;
    border-radius: 22px;
    background:
      radial-gradient(280px circle at var(--mx) var(--my), rgba(103, 232, 249, 0.11), transparent 72%),
      linear-gradient(165deg, rgba(14, 22, 34, 0.82), rgba(6, 10, 17, 0.96));
    border: 1px solid rgba(103, 232, 249, 0.24);
    backdrop-filter: blur(16px);
    box-shadow: inset 0 1px 0 rgba(255,255,255,0.1), 0 20px 50px rgba(0, 0, 0, 0.48);
  }

  /* Precision viewfinder corner brackets */
  .bracket { position: absolute; width: 10px; height: 10px; border-color: rgba(103, 232, 249, 0.55); border-style: solid; pointer-events: none; }
  .bracket.tl { top: 8px; left: 8px; border-width: 1.5px 0 0 1.5px; border-radius: 3px 0 0 0; }
  .bracket.tr { top: 8px; right: 8px; border-width: 1.5px 1.5px 0 0; border-radius: 0 3px 0 0; }
  .bracket.bl { bottom: 8px; left: 8px; border-width: 0 0 1.5px 1.5px; border-radius: 0 0 0 3px; }
  .bracket.br { bottom: 8px; right: 8px; border-width: 0 1.5px 1.5px 0; border-radius: 0 0 3px 0; }

  .vh-tabs { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; padding: 4px; border-radius: 12px; background: rgba(2, 4, 8, 0.65); border: 1px solid rgba(122, 160, 210, 0.12); }
  .vh-tab { font: inherit; font-size: 8.5px; letter-spacing: 0.14em; color: var(--sc-slate-56); background: transparent; border: 1px solid transparent; border-radius: 9px; padding: 9px 10px; cursor: pointer; transition: all 0.2s ease; }
  .vh-tab:hover { color: var(--sc-azure-89); }
  .vh-tab.on { color: var(--acc-soft); border-color: rgba(103, 232, 249, 0.45); background: rgba(103, 232, 249, 0.1); box-shadow: 0 0 16px rgba(103, 232, 249, 0.14); }

  .field-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
  .vh-label { font-size: 8px; letter-spacing: 0.2em; color: rgba(148, 182, 226, 0.68); }
  .field-hint { font-size: 7px; letter-spacing: 0.16em; color: rgba(122, 160, 210, 0.45); }

  .input-shell { position: relative; display: flex; align-items: center; }
  .vh-input, .vh-textarea {
    width: 100%;
    font: inherit;
    font-size: 13.5px;
    color: var(--sc-azure-97);
    background: rgba(2, 4, 7, 0.78);
    border: 1px solid rgba(122, 160, 210, 0.22);
    border-radius: 11px;
    padding: 13px 14px;
    outline: none;
    transition: border-color 0.2s, box-shadow 0.2s;
    box-sizing: border-box;
  }
  .input-shell .vh-input { padding-right: 36px; }
  .vh-textarea { resize: vertical; line-height: 1.5; font-size: 12px; }
  .vh-input:focus, .vh-textarea:focus { border-color: rgba(103, 232, 249, 0.65); box-shadow: 0 0 0 3px rgba(103, 232, 249, 0.12); }
  .vh-input::placeholder, .vh-textarea::placeholder { color: rgba(122, 160, 210, 0.34); }

  .drop-shell { border-radius: 12px; transition: box-shadow 0.2s ease; }
  .drop-shell.dragging { box-shadow: 0 0 0 2px var(--harmos), 0 0 24px rgba(0, 229, 255, 0.28); }

  .clear-btn {
    position: absolute;
    right: 10px;
    width: 22px;
    height: 22px;
    border-radius: 6px;
    border: 1px solid rgba(122, 160, 210, 0.2);
    background: rgba(12, 18, 28, 0.8);
    color: var(--sc-slate-66);
    cursor: pointer;
    display: grid;
    place-items: center;
    font-size: 13px;
    line-height: 1;
  }
  .clear-btn:hover { border-color: var(--acc-soft); color: var(--acc-soft); }

  .anatomy-row, .bundle-tools { display: flex; justify-content: space-between; align-items: center; gap: 8px; font-size: 7.5px; letter-spacing: 0.14em; color: rgba(122, 160, 210, 0.48); }
  .bt-actions { display: flex; gap: 6px; }
  .sample-pill, .mini-tool {
    font: inherit;
    font-size: 7px;
    letter-spacing: 0.14em;
    padding: 3px 8px;
    border-radius: 5px;
    border: 1px solid rgba(103, 232, 249, 0.26);
    background: rgba(103, 232, 249, 0.06);
    color: var(--acc-soft);
    cursor: pointer;
    transition: background 0.2s, border-color 0.2s;
  }
  .sample-pill:hover, .mini-tool:hover { background: rgba(103, 232, 249, 0.15); border-color: var(--acc-soft); }

  .bundle-badge { font-size: 7.5px; letter-spacing: 0.14em; padding: 2px 8px; border-radius: 999px; border: 1px solid rgba(122, 160, 210, 0.2); color: rgba(148, 182, 226, 0.6); }
  .bundle-badge[data-state="ready"] { border-color: rgba(34, 197, 94, 0.45); color: var(--ok-soft); background: rgba(34, 197, 94, 0.08); }
  .bundle-badge[data-state="noid"] { border-color: rgba(245, 158, 11, 0.45); color: var(--warn-hi); background: rgba(245, 158, 11, 0.08); }
  .bundle-badge[data-state="invalid"] { border-color: rgba(239, 68, 68, 0.45); color: var(--bad-pale); background: rgba(239, 68, 68, 0.08); }

  /* 3-Gate Pre-Flight Strip */
  .preflight-strip {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 8px;
  }
  .pf-cell {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 6px 9px;
    border-radius: 8px;
    background: rgba(2, 4, 8, 0.65);
    border: 1px solid rgba(122, 160, 210, 0.13);
    font-size: 7px;
    letter-spacing: 0.12em;
    color: rgba(148, 182, 226, 0.5);
    transition: border-color 0.25s ease, color 0.25s ease;
  }
  .pf-cell.lit {
    border-color: rgba(103, 232, 249, 0.4);
    color: var(--sc-azure-89-2);
  }
  .pf-cell.lit .pf-v { color: var(--ok-soft); }

  .vh-go {
    width: 100%;
    font: inherit;
    font-size: 12.5px;
    font-weight: 700;
    letter-spacing: 0.2em;
    color: var(--bg-abyss);
    background: linear-gradient(90deg, var(--acc-soft), var(--harmos));
    border: none;
    border-radius: 11px;
    padding: 14px 22px;
    cursor: pointer;
    display: flex;
    align-items: center;
    justify-content: space-between;
    box-shadow: 0 8px 28px rgba(103, 232, 249, 0.32);
    transition: transform 0.22s ease, box-shadow 0.22s ease, filter 0.22s ease;
  }
  .vh-go:hover { transform: translateY(-2px); box-shadow: 0 12px 38px rgba(103, 232, 249, 0.5); filter: brightness(1.05); }
  .vh-arr { transition: transform 0.22s ease; font-size: 15px; }
  .vh-go:hover .vh-arr { transform: translateX(5px); }

  .vh-err { font-size: 10px; letter-spacing: 0.08em; color: var(--bad-pale); border: 1px solid rgba(239, 68, 68, 0.45); background: rgba(239, 68, 68, 0.1); border-radius: 9px; padding: 9px 12px; margin: 0; }

  .vh-privacy {
    display: flex;
    flex-direction: column;
    gap: 5px;
    padding-top: 10px;
    border-top: 1px solid rgba(122, 160, 210, 0.1);
  }
  .priv-badge { font-size: 7px; letter-spacing: 0.2em; color: var(--acc-soft); }
  .vh-note { font-size: 9px; line-height: 1.6; letter-spacing: 0.03em; color: rgba(148, 182, 226, 0.56); margin: 0; }

  /* ── footer ──────────────────────────────────────────────── */
  .vh-foot { width: 100%; max-width: 1240px; display: flex; align-items: center; justify-content: space-between; gap: 12px; padding-top: 10px; border-top: 1px solid rgba(122,160,210,0.1); }
  .foot-left { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
  .vh-foot-line { font-size: 8px; letter-spacing: 0.2em; color: rgba(122,160,210,0.45); }
  .foot-keys { font-size: 7.5px; letter-spacing: 0.16em; padding: 2px 7px; border-radius: 4px; border: 1px solid rgba(122,160,210,0.14); color: rgba(148,182,226,0.55); }
  .vh-waitlist { font: inherit; font-size: 9px; letter-spacing: 0.18em; color: var(--viz-6); background: transparent; border: 1px solid rgba(122,160,210,0.3); border-radius: 999px; padding: 6px 14px; cursor: pointer; transition: border-color 0.2s, color 0.2s; }
  .vh-waitlist:hover { border-color: rgba(103,232,249,0.5); color: var(--acc-soft); }

  @media (max-width: 980px) {
    .vh-stage { grid-template-columns: 1fr; gap: 22px; }
    .vh-intro { text-align: center; align-items: center; }
  }
  @media (max-width: 560px) {
    .mc-arena { grid-template-columns: 1fr; }
    .obelisk-wrap { margin: 0 auto; }
    .preflight-strip { grid-template-columns: 1fr; }
    .vh-top { flex-wrap: wrap; }
    .vh-foot { flex-direction: column; align-items: flex-start; gap: 8px; }
    .vh-tag, .vh-subbrand, .foot-keys { display: none; }
  }
  @media (prefers-reduced-motion: reduce) {
    .console-chamber, .vh-drift i, .vh-grid-floor, .ob-scanner, .ob-dial { animation: none; transition: none; }
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }

  .cons-panel {
    margin: 22px auto 0;
    max-width: 960px;
    padding: 18px;
    border: 1px solid var(--line);
    border-radius: 6px;
    background: var(--bg-card, var(--bg));
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .cons-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: flex-start;
    gap: 10px;
  }
  .cons-title {
    margin: 0;
    font-size: 11px;
    letter-spacing: 0.18em;
    color: var(--ink-hi, var(--ink));
  }
  .cons-sub {
    margin: 4px 0 0;
    font-size: 12px;
    color: var(--ink-dim);
  }
  .cons-input {
    width: 100%;
    padding: 10px;
    font-size: 11.5px;
    color: var(--ink);
    background: var(--bg-raise, var(--bg));
    border: 1px solid var(--line-strong, var(--line));
    border-radius: 4px;
    resize: vertical;
  }
  .cons-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
  .cons-btn {
    padding: 7px 14px;
    font-size: 10px;
    letter-spacing: 0.16em;
    color: var(--ink-hi, var(--ink));
    background: var(--bg-raise, var(--bg-card));
    border: 1px solid var(--harmos, var(--intel));
    border-radius: 4px;
    cursor: pointer;
  }
  .cons-btn.is-ghost {
    border-color: var(--line-strong, var(--line));
    color: var(--ink-dim);
  }
  .cons-btn:disabled { opacity: 0.5; cursor: not-allowed; }
  .cons-msg.is-err {
    padding: 10px 12px;
    font-size: 11px;
    color: var(--alert);
    border: 1px solid var(--alert);
    border-radius: 4px;
    word-break: break-word;
  }
  .cons-missing {
    margin-top: 6px;
    color: var(--ink-dim);
    font-size: 10.5px;
  }
  .cons-out {
    margin: 0;
    padding: 12px;
    font-size: 11px;
    color: var(--ok, var(--intel));
    background: var(--bg-raise, var(--bg));
    border: 1px solid var(--ok, var(--intel));
    border-radius: 4px;
    overflow-x: auto;
  }

</style>
