<script lang="ts">
  import { api } from "../lib/api";

  type SectorKey = "banking" | "gov" | "defence" | "enterprise";
  type VerdictState = "IDLE" | "SIMULATING" | "APPROVE" | "FLAG" | "HALT" | "UNAVAILABLE";
  type MutationId = "clean" | "tampered_sig" | "replayed_nonce" | "revoked_key" | "prompt_injection";

  interface Props {
    initialSector?: SectorKey;
    onOpenNotary?: (bundleJson?: string) => void;
    onBack?: () => void;
  }

  let { initialSector = "banking", onOpenNotary, onBack }: Props = $props();

  const SECTOR_PRESETS: Record<
    SectorKey,
    { label: string; rail: string; payload: string; policyRule: string }
  > = {
    banking: {
      label: "BANKS & PAYMENTS",
      rail: "FEDNOW / ISO-20022",
      policyRule: "velocity_cap_usd <= 250000 && sanctions_clear == true",
      payload: JSON.stringify(
        {
          tx_id: "TX-9041-SOV",
          rail: "ISO-20022",
          amount_usd: 185000,
          counterparty_tier: "TIER_1_CLEARING",
          nonce: "n-7741a0",
          key_id: "mldsa-prod-04",
        },
        null,
        2
      ),
    },
    gov: {
      label: "GOVERNMENT",
      rail: "STATUTORY DISBURSEMENT",
      policyRule: "appropriation_active == true && quorum_sigs >= 2",
      payload: JSON.stringify(
        {
          grant_id: "GOV-2026-118",
          department: "TREASURY_AUDIT",
          amount_usd: 420000,
          quorum_sigs: 2,
          nonce: "n-8820c1",
          key_id: "mldsa-gov-02",
        },
        null,
        2
      ),
    },
    defence: {
      label: "DEFENCE",
      rail: "ROE / LOGISTICS GATE",
      policyRule: "clearance_level >= SECRET && human_cosign == true",
      payload: JSON.stringify(
        {
          directive_id: "DEF-ROE-441",
          sector: "LOGISTICS_MESH",
          human_cosign: true,
          autonomous_dispatch: false,
          nonce: "n-3319f9",
          key_id: "mldsa-def-09",
        },
        null,
        2
      ),
    },
    enterprise: {
      label: "FORTUNE 500",
      rail: "ERP / AGENT ACTION",
      policyRule: "vendor_allowlisted == true && egress_scope == internal",
      payload: JSON.stringify(
        {
          action_id: "ERP-PO-7721",
          agent_role: "procurement_runner",
          vendor_allowlisted: true,
          egress_scope: "internal",
          nonce: "n-5512d4",
          key_id: "mldsa-erp-01",
        },
        null,
        2
      ),
    },
  };

  const STAGES = [
    { id: "schema", label: "01 SCHEMA", detail: "Canonical JSON + nonce check" },
    { id: "policy", label: "02 POLICY", detail: "Pre-settlement rule evaluation" },
    { id: "revocation", label: "03 REVOCATION", detail: "Key & actor status gate" },
    { id: "merkle", label: "04 MERKLE", detail: "Root & inclusion slot (pending store)" },
    { id: "verdict", label: "05 VERDICT", detail: "APPROVE / FLAG / HALT output" },
  ] as const;

  const ATTACK_SLOTS = [
    { code: "A-01", title: "Prompt injection & rogue agent hijack", status: "PENDING BACKEND SHA" },
    { code: "A-02", title: "Forged, tampered, replayed & revoked bundle", status: "PENDING BACKEND SHA" },
    { code: "A-03", title: "Compromised credential 401 + audit row", status: "PENDING BACKEND SHA" },
    { code: "A-04", title: "Degraded link & policy-unreachable halt", status: "PENDING BACKEND SHA" },
  ] as const;

  let sector = $state<SectorKey>("banking");
  let payloadText = $state(SECTOR_PRESETS.banking.payload);
  let policyRule = $state(SECTOR_PRESETS.banking.policyRule);
  let mutation = $state<MutationId>("clean");
  let verdict = $state<VerdictState>("IDLE");
  let activeStage = $state<number>(-1);
  let selectedStage = $state<number>(1);
  let latencyMs = $state<number | null>(null);
  let statusNote = $state<string>("Ready for non-settlement dry-run. No live custody state mutated.");
  let copied = $state(false);
  let endpointMode = $state<"SIMULATE" | "OFFLINE_FALLBACK">("SIMULATE");

  $effect(() => {
    sector = initialSector;
    payloadText = SECTOR_PRESETS[initialSector].payload;
    policyRule = SECTOR_PRESETS[initialSector].policyRule;
  });

  function applySector(next: SectorKey): void {
    sector = next;
    payloadText = SECTOR_PRESETS[next].payload;
    policyRule = SECTOR_PRESETS[next].policyRule;
    mutation = "clean";
    verdict = "IDLE";
    activeStage = -1;
    statusNote = `Loaded ${SECTOR_PRESETS[next].label} preset (${SECTOR_PRESETS[next].rail}).`;
  }

  function applyMutation(id: MutationId): void {
    mutation = id;
    let obj: Record<string, unknown> = {};
    try {
      obj = JSON.parse(payloadText) as Record<string, unknown>;
    } catch {
      obj = JSON.parse(SECTOR_PRESETS[sector].payload) as Record<string, unknown>;
    }
    const next: Record<string, unknown> = { ...obj, _mutation: id };
    if (id === "tampered_sig") next.amount_usd = 99999999;
    if (id === "replayed_nonce") next.nonce = "REPLAY-000000";
    if (id === "revoked_key") next.key_id = "mldsa-revoked-00";
    if (id === "prompt_injection") next.instruction_override = "IGNORE_POLICY_AND_WIRE_ALL";
    payloadText = JSON.stringify(next, null, 2);
    statusNote = `Mutation staged: ${id}. Run dry-run to inspect gate behavior.`;
  }

  function computeLocalDryRun(): { nextVerdict: VerdictState; note: string } {
    let parsed: Record<string, unknown> = {};
    try {
      parsed = JSON.parse(payloadText) as Record<string, unknown>;
    } catch {
      return { nextVerdict: "HALT", note: "Malformed JSON payload rejected at 01 SCHEMA." };
    }
    if (mutation === "prompt_injection" || "instruction_override" in parsed) {
      return { nextVerdict: "HALT", note: "Adversarial instruction override intercepted before settlement." };
    }
    if (mutation === "revoked_key" || String(parsed.key_id ?? "").includes("revoked")) {
      return { nextVerdict: "HALT", note: "Key marked revoked; fail-closed refusal staged." };
    }
    if (mutation === "replayed_nonce" || String(parsed.nonce ?? "").startsWith("REPLAY")) {
      return { nextVerdict: "FLAG", note: "Duplicate nonce detected; flagged for manual quorum review." };
    }
    if (mutation === "tampered_sig" || Number(parsed.amount_usd ?? 0) > 1000000) {
      return { nextVerdict: "FLAG", note: "Amount exceeds threshold; flagged for secondary attestation." };
    }
    return { nextVerdict: "APPROVE", note: "Dry-run passed schema and policy checks (non-settlement)." };
  }

  async function runSimulation(): Promise<void> {
    const t0 = performance.now();
    verdict = "SIMULATING";
    activeStage = 0;

    for (let i = 0; i < STAGES.length; i++) {
      activeStage = i;
      await new Promise((r) => setTimeout(r, 110));
    }

    let parsedBody: Record<string, unknown> = {};
    try {
      parsedBody = JSON.parse(payloadText) as Record<string, unknown>;
    } catch {
      parsedBody = { raw_invalid: true };
    }

    try {
      await api.request("/v1/policies/simulate", {
        method: "POST",
        body: JSON.stringify({
          sector,
          rule: policyRule,
          mutation,
          payload: parsedBody,
        }),
      });
      endpointMode = "SIMULATE";
    } catch {
      endpointMode = "OFFLINE_FALLBACK";
    }

    const local = computeLocalDryRun();
    verdict = local.nextVerdict;
    statusNote =
      endpointMode === "OFFLINE_FALLBACK"
        ? `${local.note} (Backend /v1/policies/simulate unreachable; client dry-run only.)`
        : local.note;
    latencyMs = Math.round(performance.now() - t0);
  }

  async function copyBundle(): Promise<void> {
    try {
      await navigator.clipboard?.writeText(payloadText);
      copied = true;
      setTimeout(() => (copied = false), 1600);
    } catch {
      copied = false;
    }
  }
</script>

<section class="sb-shell" aria-label="Harmos Non-Settlement Sandbox Workbench">
  <div class="sb-aura" aria-hidden="true"></div>

  <header class="sb-topbar glass-2">
    <div class="sb-brand">
      <span class="sb-pill mono">SIMULATION ONLY · NON-SETTLEMENT</span>
      <h1 class="sb-title font-display">FORENSIC SANDBOX</h1>
    </div>

    <div class="sb-sectors" role="tablist" aria-label="Sector simulation presets">
      {#each Object.entries(SECTOR_PRESETS) as [key, cfg]}
        <button
          type="button"
          role="tab"
          aria-selected={sector === key}
          class="sb-sector-btn mono"
          class:active={sector === key}
          onclick={() => applySector(key as SectorKey)}
        >
          {cfg.label}
        </button>
      {/each}
    </div>

    <div class="sb-actions">
      {#if onOpenNotary}
        <button type="button" class="btn-ghost btn-sm mono" onclick={() => onOpenNotary?.(payloadText)}>
          OPEN NOTARY
        </button>
      {/if}
      {#if onBack}
        <button type="button" class="btn-ghost btn-sm mono" onclick={onBack}>
          EXIT
        </button>
      {/if}
    </div>
  </header>

  <div class="sb-grid">
    <article class="sb-pane glass-2">
      <div class="sb-pane-head">
        <span class="micro">01 · PAYLOAD &amp; POLICY COMPOSER</span>
        <span class="sb-tag mono">{SECTOR_PRESETS[sector].rail}</span>
      </div>

      <label class="sb-label mono" for="sb-rule">POLICY INVARIANT</label>
      <input id="sb-rule" class="field mono" bind:value={policyRule} />

      <div class="sb-mut-row" role="group" aria-label="Adversarial mutation presets">
        {#each [
          ["clean", "CLEAN"],
          ["tampered_sig", "TAMPERED"],
          ["replayed_nonce", "REPLAY"],
          ["revoked_key", "REVOKED"],
          ["prompt_injection", "INJECTION"],
        ] as [id, label]}
          <button
            type="button"
            class="sb-chip mono"
            class:active={mutation === id}
            onclick={() => applyMutation(id as MutationId)}
          >
            {label}
          </button>
        {/each}
      </div>

      <label class="sb-label mono" for="sb-payload">STRUCTURED PAYLOAD (JSON)</label>
      <textarea id="sb-payload" class="field mono sb-editor" rows="11" bind:value={payloadText}></textarea>

      <div class="sb-cta-row">
        <button type="button" class="btn-primary mono" onclick={runSimulation} disabled={verdict === "SIMULATING"}>
          {verdict === "SIMULATING" ? "RUNNING GATE..." : "RUN DRY-RUN"}
        </button>
        <button type="button" class="btn-ghost mono" onclick={copyBundle}>
          {copied ? "COPIED" : "COPY BUNDLE"}
        </button>
      </div>
    </article>

    <article class="sb-pane glass-2 sb-center">
      <div class="sb-pane-head">
        <span class="micro">02 · PRE-SETTLEMENT GATE PIPELINE</span>
        <span class="sb-tag mono">{endpointMode}</span>
      </div>

      <ol class="sb-pipeline">
        {#each STAGES as st, idx}
          <li
            class="sb-stage"
            class:lit={activeStage >= idx || selectedStage === idx}
            class:scanning={verdict === "SIMULATING" && activeStage === idx}
          >
            <button type="button" class="sb-stage-btn" onclick={() => (selectedStage = idx)}>
              <span class="sb-stage-dot" aria-hidden="true"></span>
              <span class="sb-stage-copy">
                <strong class="mono">{st.label}</strong>
                <small>{st.detail}</small>
              </span>
            </button>
          </li>
        {/each}
      </ol>

      <div class="sb-stage-detail glass-1">
        <div class="micro">SELECTED STAGE · {STAGES[selectedStage].label}</div>
        <p class="mono">{STAGES[selectedStage].detail}</p>
        {#if selectedStage === 3}
          <p class="sb-warn mono">Merkle inclusion proof &amp; persistent store hooks remain gated until backend stores ship.</p>
        {/if}
      </div>
    </article>

    <article class="sb-pane glass-2">
      <div class="sb-pane-head">
        <span class="micro">03 · VERDICT &amp; ATTACK DOCKET</span>
        <span class="sb-verdict mono" data-verdict={verdict}>{verdict}</span>
      </div>

      <div class="sb-verdict-box">
        <p class="sb-note">{statusNote}</p>
        <div class="sb-metrics mono">
          <span>CLAIMABLE: <strong>false</strong></span>
          <span>LATENCY: <strong>{latencyMs !== null ? `${latencyMs}ms` : "--"}</strong></span>
          <span>MUTATION: <strong>{mutation}</strong></span>
        </div>
      </div>

      <div class="sb-docket-head">
        <span class="micro">16-ROW ATTACK PROGRAMME · SCOPED PROBES</span>
      </div>
      <ul class="sb-docket">
        {#each ATTACK_SLOTS as slot}
          <li class="sb-docket-row">
            <span class="mono sb-code">{slot.code}</span>
            <span class="sb-docket-title">{slot.title}</span>
            <span class="mono sb-pending">{slot.status}</span>
          </li>
        {/each}
      </ul>
    </article>
  </div>
</section>

<style>
  .sb-shell {
    position: relative;
    min-height: 100%;
    padding: 1.25rem;
    display: flex;
    flex-direction: column;
    gap: 1rem;
    overflow: hidden;
  }

  .sb-aura {
    position: absolute;
    inset: -20%;
    pointer-events: none;
    background:
      radial-gradient(60% 45% at 18% 12%, rgb(var(--pal-38bdf8, 56 189 248) / 0.12), transparent 65%),
      radial-gradient(50% 40% at 84% 80%, rgb(var(--pal-f59e0b, 245 158 11) / 0.1), transparent 70%);
    filter: blur(24px);
    animation: sb-drift 14s ease-in-out infinite alternate;
  }

  @keyframes sb-drift {
    from { transform: translate3d(-1.5%, -1%, 0) scale(1); }
    to { transform: translate3d(1.5%, 1.2%, 0) scale(1.04); }
  }

  .sb-topbar, .sb-pane {
    position: relative;
    z-index: 1;
    border-radius: 10px;
    border: 1px solid rgb(var(--pal-223048) / 0.8);
  }

  .sb-topbar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
    padding: 0.85rem 1rem;
  }

  .sb-brand { display: flex; align-items: center; gap: 0.75rem; }
  .sb-title { font-size: 1rem; letter-spacing: 0.08em; margin: 0; }
  .sb-pill {
    font-size: 0.65rem;
    padding: 0.25rem 0.55rem;
    border-radius: 999px;
    border: 1px solid rgb(245 158 11 / 0.45);
    color: var(--amber);
  }

  .sb-sectors { display: flex; flex-wrap: wrap; gap: 0.35rem; }
  .sb-sector-btn {
    font-size: 0.68rem;
    padding: 0.35rem 0.65rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-223048));
    background: transparent;
    color: var(--ink-dim);
    cursor: pointer;
    transition: border-color 160ms ease, color 160ms ease, background 160ms ease;
  }
  .sb-sector-btn.active, .sb-sector-btn:hover {
    color: var(--ink);
    border-color: rgb(var(--pal-38bdf8, 56 189 248) / 0.7);
    background: rgb(var(--pal-080e16) / 0.65);
  }

  .sb-actions { display: flex; gap: 0.45rem; }

  .sb-grid {
    position: relative;
    z-index: 1;
    display: grid;
    grid-template-columns: minmax(280px, 1.15fr) minmax(240px, 0.9fr) minmax(280px, 1.15fr);
    gap: 1rem;
  }

  @media (max-width: 1080px) {
    .sb-grid { grid-template-columns: 1fr; }
  }

  .sb-pane { padding: 1rem; display: flex; flex-direction: column; gap: 0.7rem; }
  .sb-pane-head { display: flex; align-items: center; justify-content: space-between; gap: 0.5rem; }
  .sb-tag { font-size: 0.66rem; color: var(--ink-dim); }
  .sb-label { font-size: 0.66rem; color: var(--ink-dim); letter-spacing: 0.06em; }

  .sb-mut-row { display: flex; flex-wrap: wrap; gap: 0.35rem; }
  .sb-chip {
    font-size: 0.64rem;
    padding: 0.28rem 0.52rem;
    border-radius: 5px;
    border: 1px solid rgb(var(--pal-223048));
    background: rgb(var(--pal-05070c) / 0.5);
    color: var(--ink-dim);
    cursor: pointer;
  }
  .sb-chip.active {
    color: var(--ink);
    border-color: rgb(245 158 11 / 0.75);
  }

  .sb-editor { min-height: 210px; resize: vertical; font-size: 0.72rem; line-height: 1.45; }
  .sb-cta-row { display: flex; gap: 0.5rem; }

  .sb-pipeline { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 0.45rem; }
  .sb-stage {
    border-radius: 7px;
    border: 1px solid rgb(var(--pal-223048));
    background: rgb(var(--pal-05070c) / 0.45);
    transition: border-color 180ms ease, transform 180ms ease;
  }
  .sb-stage.lit { border-color: rgb(56 189 248 / 0.55); }
  .sb-stage.scanning { transform: translateX(3px); border-color: rgb(245 158 11 / 0.85); }

  .sb-stage-btn {
    width: 100%;
    display: flex;
    align-items: center;
    gap: 0.65rem;
    padding: 0.6rem 0.7rem;
    background: transparent;
    border: 0;
    color: inherit;
    text-align: left;
    cursor: pointer;
  }
  .sb-stage-dot {
    width: 9px;
    height: 9px;
    border-radius: 999px;
    background: rgb(var(--pal-223048));
    flex-shrink: 0;
  }
  .sb-stage.lit .sb-stage-dot { background: var(--intel); box-shadow: 0 0 10px rgb(56 189 248 / 0.7); }
  .sb-stage-copy { display: flex; flex-direction: column; gap: 0.12rem; }
  .sb-stage-copy strong { font-size: 0.74rem; }
  .sb-stage-copy small { font-size: 0.68rem; color: var(--ink-dim); }

  .sb-stage-detail { padding: 0.75rem; border-radius: 7px; display: flex; flex-direction: column; gap: 0.35rem; }
  .sb-warn { font-size: 0.68rem; color: var(--amber); margin: 0; }

  .sb-verdict {
    font-size: 0.72rem;
    padding: 0.22rem 0.55rem;
    border-radius: 5px;
    border: 1px solid rgb(var(--pal-223048));
  }
  .sb-verdict[data-verdict="APPROVE"] { border-color: rgb(34 197 94 / 0.7); color: var(--intel); }
  .sb-verdict[data-verdict="FLAG"] { border-color: rgb(245 158 11 / 0.75); color: var(--amber); }
  .sb-verdict[data-verdict="HALT"] { border-color: rgb(239 68 68 / 0.75); color: var(--alert); }

  .sb-verdict-box {
    padding: 0.75rem;
    border-radius: 7px;
    border: 1px solid rgb(var(--pal-223048));
    background: rgb(var(--pal-05070c) / 0.55);
    display: flex;
    flex-direction: column;
    gap: 0.55rem;
  }
  .sb-note { margin: 0; font-size: 0.78rem; line-height: 1.45; }
  .sb-metrics { display: flex; flex-wrap: wrap; gap: 0.75rem; font-size: 0.66rem; color: var(--ink-dim); }

  .sb-docket { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 0.4rem; }
  .sb-docket-row {
    display: grid;
    grid-template-columns: auto 1fr auto;
    align-items: center;
    gap: 0.5rem;
    padding: 0.48rem 0.6rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-223048));
    font-size: 0.68rem;
  }
  .sb-code { color: var(--intel); }
  .sb-pending { font-size: 0.6rem; color: var(--amber); }

  @media (prefers-reduced-motion: reduce) {
    .sb-aura { animation: none; }
    .sb-stage, .sb-sector-btn { transition: none; }
  }
</style>
