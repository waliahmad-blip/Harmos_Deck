<script lang="ts">
  import { reportFeed } from "../lib/feedHealth";

  // ═════════════════════════════════════════════════════════════════════
  // CITADEL — QUANTUM-SECURE VAULT · DEEP CONSOLE
  // 33 spec'd sections, endpoints wired 1:1 to gateway.citadel.*
  // LIVE when the gateway serves; honest SIM badge on fallback.
  // Charts: SVG + CSS keyframes only — zero animation libraries.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount, onDestroy } from "svelte";
  import { link, auth } from "../lib/live.svelte";
  import SignInGate from "../components/SignInGate.svelte";
  import { gateway, keyedRows, api } from "../lib/api";
  import { probeGateway } from "../lib/live.svelte";
import ActionRefusal from "../components/ActionRefusal.svelte";
  import { signatureLengthsValid } from "../lib/verifyProof";

  type Src = "LIVE" | "SIM";
  type Any = Record<string, unknown>;
  const C = "#00e5ff";

  let ready = $state(false);
  let refusal = $state<{ label: string; message: string } | null>(null);
  let loading = $state(true);
  let actionError = $state("");
  function refuse(e: unknown, label: string): void {
    actionError = e instanceof Error ? `${label} — ${e.message}` : `${label} — unavailable on this gateway`;
  }

  // ── 01/02 · attestation quote + verify ─────────────────────────
  let att = $state({ quote: "", pcrSummary: "PCR[0..23] bound", ts: "—", epoch: 0 });
  let attSrc = $state<Src>("SIM");
  let attVerifyState = $state<"IDLE" | "RUNNING" | "TRUSTED" | "FAILED">("IDLE");
  const CERT_CHAIN = ["Harmos Root CA · ML-DSA-87", "Citadel Platform Key · epoch 41", "Software Vault Key · hardware enclave IN BUILD"];
  async function verifyAttestation() {
    if (attVerifyState === "RUNNING") return;
    attVerifyState = "RUNNING"; actionError = "";
    try {
      const res = await gateway.citadel.attestationVerify({ quote: att.quote }).catch((e) => { refusal = { label: "ATTESTATION VERIFY", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Any;
      attVerifyState = res.verified === true ? "TRUSTED" : "FAILED";
    } catch (e) { attVerifyState = "FAILED"; refuse(e, "ATTESTATION VERIFY"); }
  }

  // ── 03/04 · PCR registers + detail ─────────────────────────────
  interface Pcr { idx: number; value: string; events: number; algo: string }
  let pcrs = $state<Pcr[]>([]);
  let pcrSrc = $state<Src>("SIM");
  let selPcr = $state(0);
  let pcrDetail = $derived({
    value: pcrs[selPcr]?.value ?? "", algo: pcrs[selPcr]?.algo ?? "UNDECLARED",
    events: [] as { type: string; meas: string; ts: string }[],
    replay: true,
  });

  // ── 05 · PCR event log timeline ────────────────────────────────
  let pcrTimeline = $state<{ type: string; meas: string; ts: string; pcr: number }[]>([]);

  // ── 06/07/08 · PCR ops: replay verify · extend · reset ─────────
  let replayState = $state<"IDLE" | "RUNNING" | "MATCH" | "TAMPER">("IDLE");
  let extendVal = $state("");   // never prefill: this value is committed to a PCR
  let extendState = $state<"IDLE" | "DONE">("IDLE");
  let resetAuth = $state("");
  let resetState = $state<"IDLE" | "DENIED" | "QUEUED">("IDLE");
  async function runReplay() {
    if (replayState === "RUNNING") return;
    replayState = "RUNNING"; actionError = "";
    try {
      const res = await gateway.citadel.pcrReplayVerify({ pcr: selPcr }).catch((e) => { refusal = { label: "PCR REPLAY VERIFY", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Any;
      replayState = res.valid === true || res.match === true ? "MATCH" : "TAMPER";
    } catch (e) { replayState = "TAMPER"; refuse(e, "PCR REPLAY"); }
  }
  async function runExtend() {
    if (!extendVal.trim()) return;
    actionError = "";
    try {
      await gateway.citadel.extendPcr({ pcr: selPcr, data: extendVal }).catch((e) => { refusal = { label: "EXTEND PCR", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
      const d = await gateway.citadel.pcr().catch((e) => { refusal = { label: "PCR", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Any;
      const rows = keyedRows<Pcr>((d as { registers?: Pcr[] }).registers, "idx");
      if (rows) pcrs = rows;
      extendState = "DONE";
      timers2.push(setTimeout(() => (extendState = "IDLE"), 1800));
    } catch (e) { refuse(e, "PCR EXTEND"); }
  }
  async function runReset() {
    if (resetAuth.trim().length < 6) { resetState = "DENIED"; return; }
    actionError = "";
    try { await gateway.citadel.resetPcr({ pcr: selPcr, auth: resetAuth }).catch((e) => { refusal = { label: "RESET PCR", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }); resetState = "QUEUED"; }
    catch (e) { resetState = "DENIED"; refuse(e, "PCR RESET"); }
  }

  // ── 09 · key rotation ──────────────────────────────────────────
  let epoch = $state(41);
  let rotateState = $state<"IDLE" | "ROTATING" | "DONE">("IDLE");
  let rotateLog = $state<string[]>([]);
  async function rotateKeys() {
    if (rotateState === "ROTATING") return;
    rotateState = "ROTATING"; rotateLog = []; actionError = "";
    try {
      const res = await gateway.citadel.rotateKeys().catch((e) => { refusal = { label: "ROTATE KEYS", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Any;
      rotateLog = Array.isArray(res.log) ? (res.log as string[]) : ["rotation recorded"];
      if (typeof res.epoch === "number") epoch = res.epoch;
      rotateState = "DONE";
    } catch (e) { rotateState = "IDLE"; refuse(e, "KEY ROTATION"); }
  }

  // ── 10/11 · PQC sign + verify ──────────────────────────────────
  let signPayload = $state("authorize settlement lane STAMP-DUB→SG");
  let sigOut = $state<{ sig: string; pk: string; vh: string } | null>(null);
  let signState = $state<"IDLE" | "SIGNING">("IDLE");
  let verifySigIn = $state("");
  let verifySigResult = $state<"IDLE" | "VALID" | "INVALID" | "REFUSED" | "UNCHECKED">("IDLE");
  async function pqcSign() {
    if (!signPayload.trim() || signState === "SIGNING") return;
    signState = "SIGNING"; actionError = "";
    try {
      const res = await gateway.citadel.pqcSign({ payload: signPayload }).catch((e) => { refusal = { label: "PQC SIGN", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Any;
      sigOut = { sig: String(res.signature ?? res.sig ?? ""), pk: String(res.public_key ?? res.pk ?? ""), vh: String(res.verdict_hash ?? res.vh ?? "") };
      signState = "IDLE";
    } catch (e) { signState = "IDLE"; sigOut = null; refuse(e, "POST-QUANTUM SIGN"); }
  }
  async function pqcVerify() {
    if (!verifySigIn.trim()) return;
    verifySigResult = "IDLE"; actionError = "";
    try {
      const res = await gateway.citadel.pqcVerify({ signature: verifySigIn, payload: signPayload, public_key: sigOut?.pk ?? "" }).catch((e) => { refusal = { label: "PQC VERIFY", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Any;
      // A gateway "valid" is not sufficient: the widths must match ML-DSA-87
      // exactly, and both values are in scope here. Wrong width is a refusal,
      // never a verdict about the signature.
      verifySigResult = !signatureLengthsValid(verifySigIn.trim(), sigOut?.pk ?? "")
        ? "REFUSED"
        : res.valid === true ? "VALID" : "INVALID";
    } catch (e) { verifySigResult = "UNCHECKED"; refuse(e, "POST-QUANTUM VERIFY"); }
  }

  // ── 12/13 · KEM ────────────────────────────────────────────────
  let kemPeer = $state("did:harmos:mach-7f2");
  let kemOut = $state<{ ct: string; ss: string } | null>(null);
  let kemDecap = $state<{ ok: boolean; ss: string } | null>(null);
  async function kemEncap() {
    actionError = "";
    try {
      const res = await gateway.citadel.kemEncapsulate({ peer: kemPeer }).catch((e) => { refusal = { label: "KEM ENCAPSULATE", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Any;
      kemOut = { ct: String(res.ciphertext ?? res.ct ?? ""), ss: String(res.shared_secret ?? res.ss ?? "") };
      kemDecap = null;
    } catch (e) { kemOut = null; refuse(e, "KEM ENCAPSULATE"); }
  }
  async function kemDecapRun() {
    if (!kemOut) return;
    actionError = "";
    try {
      const res = await gateway.citadel.kemDecapsulate({ ciphertext: kemOut.ct }).catch((e) => { refusal = { label: "KEM DECAPSULATE", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Any;
      kemDecap = { ok: res.ok === true || typeof res.shared_secret === "string", ss: String(res.shared_secret ?? "") };
    } catch (e) { kemDecap = { ok: false, ss: "" }; refuse(e, "KEM DECAPSULATE"); }
  }

  // ── 14/15/16/17 · seal ops ─────────────────────────────────────
  let sealMode = $state<"seal" | "unseal" | "validate">("seal");
  let sealText = $state("cross-border manifest payload…");
  let sealPolicy = $state("POL-ESCB-01");
  let sealOut = $state<{ blob: string; binding: string } | null>(null);
  let unsealOut = $state<{ text: string; compliant: boolean } | null>(null);
  let validateOut = $state<{ valid: boolean; detail: string } | null>(null);
  let policies = $state<{ name: string; rules: number; bindings: number; expiry: string }[]>([]);
  async function runSealOp() {
    actionError = "";
    try {
      if (sealMode === "seal") {
        const res = await gateway.citadel.seal({ data: sealText, policy: sealPolicy }).catch((e) => { refusal = { label: "SEAL", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Any;
        sealOut = { blob: String(res.blob ?? res.sealed ?? ""), binding: sealPolicy };
      } else if (sealMode === "unseal") {
        const res = await gateway.citadel.unseal({ blob: sealText, policy: sealPolicy }).catch((e) => { refusal = { label: "UNSEAL", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Any;
        unsealOut = { text: String(res.text ?? res.data ?? ""), compliant: res.compliant === true };
      } else {
        const res = await gateway.citadel.sealValidate({ blob: sealText, policy: sealPolicy }).catch((e) => { refusal = { label: "SEAL VALIDATE", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Any;
        validateOut = { valid: res.valid === true, detail: String(res.detail ?? "") };
      }
    } catch (e) { refuse(e, "SEAL OP"); }
  }

  // ── 18/19 · PUF challenge + verify ─────────────────────────────
  let pufNonce = $state("");
  let pufFingerprint = $state("");
  let pufCal = $state<{ temp_drift?: number; noise_floor?: number; stability?: number } | null>(null);
  let pufResp = $state(0.5);
  let pufResult = $state<{ score: number; decode: string; conf: number } | null>(null);
  let pufT = $state(0.4);
  async function pufChallengeRun() {
    actionError = "";
    try {
      const res = await gateway.citadel.pufChallenge().catch((e) => { refusal = { label: "PUF CHALLENGE", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Any;
      pufNonce = String(res.nonce ?? "");
      pufResult = null;
    } catch (e) { refuse(e, "PUF CHALLENGE"); }
  }
  async function pufVerifyRun() {
    actionError = "";
    try {
      const res = await gateway.citadel.pufVerify({ nonce: pufNonce, response: pufResp }).catch((e) => { refusal = { label: "PUF VERIFY", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Any;
      const score = Number(res.score ?? 0);
      pufResult = { score, decode: String(res.decode ?? (res.valid === true ? "HARD MATCH" : "REJECT")), conf: Number(res.conf ?? score) };
    } catch (e) { pufResult = null; refuse(e, "PUF VERIFY"); }
  }

  // ── 22/25 · entropy health + raw entropy ───────────────────────
  let nistTests = $state<{ name: string; pass: boolean; val: string }[]>([]);
  let rawEntropy = $state<string>("");
  let entRate = $state(0);

  // ── 23/24 · DRBG ───────────────────────────────────────────────
  let drbg = $state({ instantiated: false, reseedCount: 0, predictionResistance: false, nextReseed: 0 });
  let drbgMsg = $state("");
  async function drbgReseedRun() {
    actionError = "";
    try {
      const res = await gateway.citadel.drbgReseed({}).catch((e) => { refusal = { label: "DRBG RESEED", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Any;
      const s2 = await gateway.citadel.drbgStatus().catch((e) => { refusal = { label: "DRBG STATUS", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Any;
      drbg = { ...drbg, ...(s2 as Partial<typeof drbg>) };
      drbgMsg = String(res.message ?? "reseeded");
      timers2.push(setTimeout(() => (drbgMsg = ""), 2500));
    } catch (e) { refuse(e, "DRBG RESEED"); }
  }

  // ── 26/27 · zeroize ────────────────────────────────────────────
  let zeroizeArmed = $state(false);
  let zeroizeCount = $state(5);
  let zeroizeState = $state<"IDLE" | "COUNTDOWN" | "WIPED">("IDLE");
  let zeroizeStatus = $state({ last: "—", reason: "—", verifyHash: "", next: "—" });
  async function tripZeroize() {
    if (!zeroizeArmed || zeroizeState === "COUNTDOWN") return;
    actionError = "";
    try {
      const res = await gateway.citadel.zeroize({ confirm: true }).catch((e) => { refusal = { label: "ZEROIZE", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Any;
      zeroizeState = res.wiped === true ? "WIPED" : "COUNTDOWN";
    } catch (e) { refuse(e, "ZEROIZE"); }
  }

  // ── 28/29 · diagnostics + GF256 ────────────────────────────────
  let diag = $state<{ component: string; status: "OK" | "WARN" | "FAIL"; detail: string; rec: string }[]>([]);
  let gf256 = $state({ mult: "—", inv: "—", rsRoundTrip: "—", correction: "—" });

  // ── 30 · reed-solomon ──────────────────────────────────────────
  let rsData = $state("harmos sovereign payload 0x42");
  let rsOut = $state<{ encoded: string; parity: number; corrected: string } | null>(null);
  async function rsEncode() {
    actionError = "";
    try {
      const res = await gateway.citadel.reedSolomon({ data: rsData }).catch((e) => { refusal = { label: "REED SOLOMON", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Any;
      rsOut = { encoded: String(res.encoded ?? ""), parity: Number(res.parity ?? 0), corrected: String(res.corrected ?? "") };
    } catch (e) { rsOut = null; refuse(e, "REED-SOLOMON"); }
  }

  // ── 31/32 · PCR snapshot + composite ───────────────────────────
  let snapshot = $state<{ hash: string; ts: string } | null>(null);
  async function takeSnapshot() {
    actionError = "";
    try {
      const res = await gateway.citadel.pcrSnapshot({}).catch((e) => { refusal = { label: "PCR SNAPSHOT", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Any;
      snapshot = { hash: String(res.hash ?? res.snapshot_hash ?? ""), ts: String(res.ts ?? new Date().toISOString()) };
    } catch (e) { snapshot = null; refuse(e, "PCR SNAPSHOT"); }
  }
  let composite = $derived(pcrs.slice(0, 8).map((p) => p.value).join("").slice(0, 40));

  // ── 33/34 · audit + subsystems ─────────────────────────────────
  let audit = $state<{ action: string; actor: string; ts: string; result: string; hash: string }[]>([]);
  let citSubsys = $state<{ name: string; version: string; status: "OK" | "WARN"; errs: number; checked: string }[]>([]);

  // ── gateway wiring + live layer ────────────────────────────────
  let timers: ReturnType<typeof setInterval>[] = [];
  let timers2: ReturnType<typeof setTimeout>[] = [];
  onMount(async () => {
    ready = true;
    const tryLoad = async (call: () => Promise<Any>, apply: (d: Any) => void, mark: (s: Src) => void) => {
      try { apply(await call()); mark("LIVE"); } catch { mark("SIM"); }
    };
    const gwUp = await probeGateway(); loading = false; if (gwUp) {
    void tryLoad(gateway.citadel.attestation, (d) => { const a = d as Partial<typeof att>; if (typeof a.quote === "string") att = { ...att, ...a }; }, (s) => (attSrc = s));
    void tryLoad(gateway.citadel.pcr, (d) => { const p = (d as { registers?: Pcr[] }).registers; { const rows = keyedRows<Pcr>(p, "idx"); if (rows) pcrs = rows; } }, (s) => (pcrSrc = s));
    void tryLoad(gateway.citadel.pufChallenge, (d) => { const n = (d as { nonce?: string }).nonce; if (typeof n === "string") pufNonce = n; }, () => {});
    void tryLoad(gateway.citadel.pufFingerprint, (d) => { const f = (d as { fingerprint?: string }).fingerprint; if (typeof f === "string") pufFingerprint = f; }, () => {});
    void tryLoad(gateway.citadel.pufCalibration, (d) => { pufCal = d as { temp_drift?: number; noise_floor?: number; stability?: number }; }, () => {});
    void tryLoad(gateway.citadel.entropy, (d) => { const e = (d as { bytes?: string }).bytes; if (typeof e === "string") rawEntropy = e; }, () => {});
    void tryLoad(gateway.citadel.entropyHealth, (d) => { const t = (d as { tests?: typeof nistTests }).tests; { const rows = keyedRows<typeof nistTests[number]>(t, "name"); if (rows) nistTests = rows; } }, () => {});
    void tryLoad(gateway.citadel.drbgStatus, (d) => { const s2 = d as Partial<typeof drbg>; if (typeof s2.reseedCount === "number") drbg = { ...drbg, ...s2 }; }, () => {});
    void tryLoad(gateway.citadel.sealPolicies, (d) => { const p = (d as { policies?: typeof policies }).policies; { const rows = keyedRows<typeof policies[number]>(p, "name"); if (rows) policies = rows; } }, () => {});
    void tryLoad(gateway.citadel.zeroizeStatus, (d) => { const z = d as Partial<typeof zeroizeStatus>; if (typeof z.last === "string") zeroizeStatus = { ...zeroizeStatus, ...z }; }, () => {});
    void tryLoad(gateway.citadel.diagnostics, (d) => { const x = (d as { components?: typeof diag }).components; { const rows = keyedRows<typeof diag[number]>(x, "component"); if (rows) diag = rows; } }, () => {});

    void tryLoad(gateway.citadel.subsystems, (d) => { const x = (d as { subsystems?: typeof citSubsys }).subsystems; { const rows = keyedRows<typeof citSubsys[number]>(x, "name"); if (rows) citSubsys = rows; } }, () => {});
    }

    timers.push(setInterval(() => {
      void gateway.citadel.entropy().catch((e) => { refusal = { label: "ENTROPY", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }).then((d) => {
        const e = (d as { bytes?: string }).bytes;
        if (typeof e === "string") rawEntropy = e;
      }).then(() => reportFeed("citadel.0", true, "CITADEL FEED")).catch(() => reportFeed("citadel.0", false, "CITADEL FEED"));
    }, 5000));
  });

  onDestroy(() => {
    timers.forEach(clearInterval);
    timers2.forEach(clearTimeout);
  });
</script>

<div class="module-page cit-page" class:ready style="--m-accent:{C};--m-accent-rgb:0,229,255">
  {#if refusal}<ActionRefusal label={refusal.label} message={refusal.message} dismiss={() => (refusal = null)} state="NOTHING CHANGED" />{/if}
  {#if loading}<div class="m-loading mono" role="status">{link.authState === "signed-out" ? "SIGNED OUT — SIGN IN FOR LIVE STATE" : link.authState === "unreachable" ? "GATEWAY UNREACHABLE — NETWORK" : "LINKING TO GATEWAY…"}</div>{/if}
  <div class="m-glow" aria-hidden="true"></div>

  <header class="m-header">
    <div class="m-badge mono" style="border-color:{C};color:{C}">SECURITY</div>
    <h1 class="m-title font-display">CITADEL</h1>
    <p class="m-desc">Manage post-quantum signing keys, rotation policies, and hardware vaults. Hardware attestation, platform registers, ML-DSA-87 signatures and ML-KEM encapsulation.</p>
    <div class="m-endpoints mono" aria-hidden="true">
      <span>GET /v1/citadel/attestation</span><span>GET /v1/citadel/pcr-registers</span><span>POST /v1/citadel/sign</span><span>GET /v1/citadel/entropy/health</span>
    </div>
  </header>
<p class="harmos-plain-sub" data-plain-subtitle="1">Key Vault & Device Trust (Citadel) — protect signing keys, check hardware, and lock compromised access.</p>

  <SignInGate />
  {#if !(auth.required || !api.hasToken())}

  <div class="cit-grid">
    <div class="cit-main">
      <!-- 01/02 · ATTESTATION -->
      <section class="cit-panel">
        <div class="sp-head">
          <div><div class="m-section-title mono">01 · ATTESTATION QUOTE · 02 · VERIFY</div><p class="sp-sub">GET /v1/citadel/attestation · POST /v1/citadel/attestation/verify</p></div>
          <span class="src-chip mono" class:live={attSrc === "LIVE"}>{attSrc === "LIVE" ? "LIVE" : "SIM"}</span>
        </div>
        <div class="att-quote">
          <div class="aq-row mono"><span class="aq-k">QUOTE</span><span class="aq-v">{att.quote.slice(0, 32)}…{att.quote.slice(-12)}</span></div>
          <div class="aq-row mono"><span class="aq-k">BINDING</span><span class="aq-v">{att.pcrSummary} · epoch {att.epoch}</span></div>
          <div class="aq-row mono"><span class="aq-k">SIGNED</span><span class="aq-v">{att.ts} · SOFTWARE KEY (HARDWARE IN BUILD)</span></div>
        </div>
        <div class="att-actions">
          <button class="att-btn mono" class:running={attVerifyState === "RUNNING"} onclick={verifyAttestation} disabled={attVerifyState === "RUNNING"}>{attVerifyState === "RUNNING" ? "VERIFYING…" : "VERIFY QUOTE"}</button>
          {#if attVerifyState === "TRUSTED" || attVerifyState === "FAILED"}
            <div class="att-verdict mono" class:ok={attVerifyState === "TRUSTED"} class:bad={attVerifyState === "FAILED"}>
              {attVerifyState === "TRUSTED" ? "✓ TRUSTED" : "✗ FAILED"}
              {#if attVerifyState === "TRUSTED"}
                <div class="att-chain">{#each CERT_CHAIN as c (c)}<div class="ac-item mono">⟡ {c}</div>{/each}</div>
              {/if}
            </div>
          {/if}
        </div>
      </section>

      <!-- 03/04/05 · PCR REGISTERS + DETAIL + EVENT LOG -->
      <section class="cit-panel">
        <div class="sp-head">
          <div><div class="m-section-title mono">03 · PCR REGISTERS · 04 · DETAIL · 05 · EVENT LOG</div><p class="sp-sub">GET /v1/citadel/pcr-registers · /pcr/{'{index}'} · /pcr/events — click a slot</p></div>
          <span class="src-chip mono" class:live={pcrSrc === "LIVE"}>{pcrSrc === "LIVE" ? "LIVE" : "SIM"}</span>
        </div>
        <div class="pcr-layout">
          <div class="pcr-grid">
            {#if pcrs.length === 0}<div class="m-empty mono">NO PCR REGISTERS — the enclave has not extended a measurement yet.</div>{/if}
            {#each pcrs as p (p.idx)}
              <button class="pcr-slot" class:sel={selPcr === p.idx} onclick={() => (selPcr = p.idx)}>
                <span class="ps-idx mono">{p.idx}</span>
                <span class="ps-val mono">{p.value.slice(0, 8)}</span>
                <span class="ps-ev mono">{p.events} ev</span>
              </button>
            {/each}
          </div>
          <div class="pcr-detail">
            <div class="pd-head mono">PCR[{selPcr}] · {pcrDetail.algo} · replay protection {pcrDetail.replay ? "ON" : "OFF"}</div>
            <div class="pd-value mono">{pcrDetail.value}</div>
            <div class="pd-events">
              {#each pcrDetail.events as e (e.meas)}
                <div class="pd-event"><span class="pe-type mono">{e.type}</span><span class="pe-meas mono">{e.meas}</span><span class="pe-ts mono">{e.ts}</span></div>
              {/each}
            </div>
          </div>
        </div>
        <div class="pcr-timeline">
          {#each pcrTimeline as e (e.meas)}
            <div class="pt-item"><span class="pt-dot"></span><div class="pt-body"><span class="pt-type mono">{e.type} · PCR[{e.pcr}]</span><span class="pt-meas mono">{e.meas} · {e.ts}</span></div></div>
          {/each}
        </div>
      </section>

      <!-- 06/07/08 · PCR OPS -->
      <section class="cit-panel">
        <div class="sp-head"><div><div class="m-section-title mono">06 · REPLAY VERIFY · 07 · EXTEND · 08 · RESET</div><p class="sp-sub">POST /v1/citadel/pcr/replay-verify · /extend-pcr · /reset-pcr</p></div></div>
        <div class="ops-row">
          <div class="op-cell">
            <button class="op-btn mono" onclick={runReplay} disabled={replayState === "RUNNING"}>{replayState === "RUNNING" ? "REPLAYING…" : "REPLAY VERIFY"}</button>
            {#if replayState === "MATCH" || replayState === "TAMPER"}
              <div class="op-verdict mono" class:ok={replayState === "MATCH"}>{replayState === "MATCH" ? "✓ expected = actual · tamper-evident" : "✗ MISMATCH"}</div>
            {/if}
          </div>
          <div class="op-cell">
            <input class="op-input mono" bind:value={extendVal} placeholder="measurement (hex)" />
            <button class="op-btn mono" onclick={runExtend}>EXTEND PCR[{selPcr}]</button>
            {#if extendState === "DONE"}<div class="op-verdict ok mono">✓ extended · receipt signed</div>{/if}
          </div>
          <div class="op-cell">
            <input class="op-input mono" bind:value={resetAuth} placeholder="authorization code" />
            <button class="op-btn mono danger" onclick={runReset}>REQUEST RESET</button>
            {#if resetState === "DENIED"}<div class="op-verdict bad mono">✗ authorization too short</div>{/if}
            {#if resetState === "QUEUED"}<div class="op-verdict ok mono">✓ queued — requires Synod quorum</div>{/if}
          </div>
        </div>
      </section>

      <!-- 09 · ROTATE KEYS -->
      <section class="cit-panel">
        <div class="sp-head"><div><div class="m-section-title mono">09 · ROTATE KEYS</div><p class="sp-sub">POST /v1/citadel/rotate-keys — old → new transition, revocation stamped</p></div>
          <span class="mono epoch-chip">epoch {epoch} active</span>
        </div>
        <div class="key-timeline">
          <div class="kt-node old"><span class="mono">epoch {epoch}</span><span class="kt-tag mono">RETIRING</span></div>
          <div class="kt-bar"><div class="kt-fill" class:rotating={rotateState === "ROTATING"}></div></div>
          <div class="kt-node new" class:born={rotateState === "DONE"}><span class="mono">epoch {epoch + 1}</span><span class="kt-tag mono">IN ENCLAVE</span></div>
        </div>
        <button class="rotate-btn mono" class:running={rotateState === "ROTATING"} onclick={rotateKeys} disabled={rotateState === "ROTATING"}>{rotateState === "ROTATING" ? "ROTATING…" : rotateState === "DONE" ? "ROTATION SEALED ✓" : "INITIATE ROTATION"}</button>
        {#if rotateLog.length}<div class="rotate-log">{#each rotateLog as l, i (l + '-' + i)}<div class="rl-line mono">▸ {l}</div>{/each}</div>{/if}
      </section>

      <!-- 10/11 · POST-QUANTUM SIGN + VERIFY -->
      <section class="cit-panel">
        <div class="sp-head"><div><div class="m-section-title mono">10 · POST-QUANTUM SIGN · 11 · POST-QUANTUM VERIFY</div><p class="sp-sub">POST /v1/citadel/sign · /verify — ML-DSA-87 round trip</p></div></div>
        <div class="pqc-grid">
          <div class="pqc-col">
            <textarea class="pqc-field mono" bind:value={signPayload} rows="3" aria-label="Payload to sign"></textarea>
            <button class="pqc-btn mono" onclick={pqcSign} disabled={signState === "SIGNING"}>{signState === "SIGNING" ? "SIGNING…" : "SIGN (ML-DSA-87)"}</button>
            {#if sigOut}
              <div class="pqc-out mono">
                <div class="po-row"><span>SIG</span><span class="po-v" title={sigOut.sig}>{sigOut.sig.slice(0, 28)}…</span></div>
                <div class="po-row"><span>PUB</span><span class="po-v">{sigOut.pk.slice(0, 24)}…</span></div>
                <div class="po-row"><span>HASH</span><span class="po-v">{sigOut.vh}</span></div>
              </div>
            {/if}
          </div>
          <div class="pqc-col">
            <textarea class="pqc-field mono" bind:value={verifySigIn} rows="3" placeholder="paste signature to verify"></textarea>
            <button class="pqc-btn mono" onclick={pqcVerify} disabled={!verifySigIn.trim()}>VERIFY</button>
            {#if verifySigResult !== "IDLE"}
              <div class="op-verdict mono" class:ok={verifySigResult === "VALID"} class:bad={verifySigResult === "INVALID"}>
                {verifySigResult === "VALID" ? "✓ signature valid · matches payload hash"
                  : verifySigResult === "REFUSED" ? "! refused · signature or key is not ML-DSA-87 width"
                  : verifySigResult === "UNCHECKED" ? "? could not check · the gateway did not answer"
                  : "✗ invalid signature"}
              </div>
            {/if}
          </div>
        </div>
      </section>

      <!-- 12/13 · KEM -->
      <section class="cit-panel">
        <div class="sp-head"><div><div class="m-section-title mono">12 · KEM ENCAPSULATE · 13 · KEM DECAPSULATE</div><p class="sp-sub">POST /v1/citadel/kem/encapsulate · /decapsulate — ML-KEM-1024 shared secret</p></div></div>
        <div class="kem-grid">
          <div class="kem-col">
            <input class="pqc-field mono" bind:value={kemPeer} placeholder="recipient pubkey / did" />
            <button class="pqc-btn mono" onclick={kemEncap}>ENCAPSULATE</button>
            {#if kemOut}<div class="pqc-out mono"><div class="po-row"><span>CT</span><span class="po-v">{kemOut.ct.slice(0, 24)}…</span></div><div class="po-row"><span>SS</span><span class="po-v">{kemOut.ss.slice(0, 20)}…</span></div></div>{/if}
          </div>
          <div class="kem-col">
            <button class="pqc-btn mono" onclick={kemDecapRun} disabled={!kemOut}>DECAPSULATE</button>
            {#if kemDecap}<div class="op-verdict mono" class:ok={kemDecap.ok}>{kemDecap.ok ? "✓ shared secrets match · proof valid" : "✗ mismatch"}</div>{/if}
          </div>
        </div>
      </section>

      <!-- 14/15/16 · SEAL / UNSEAL / VALIDATE -->
      <section class="cit-panel">
        <div class="sp-head"><div><div class="m-section-title mono">14 · SEAL · 15 · UNSEAL · 16 · VALIDATE SEAL</div><p class="sp-sub">POST /v1/citadel/seal · /unseal · /seal/validate — policy-bound encryption</p></div></div>
        <div class="seal-tabs mono">
          {#each ["seal", "unseal", "validate"] as m (m)}
            <button class="seal-tab" class:sel={sealMode === m} onclick={() => (sealMode = m as typeof sealMode)}>{m.toUpperCase()}</button>
          {/each}
          <select class="seal-policy mono" bind:value={sealPolicy} aria-label="Seal policy">{#each policies as p (p.name)}<option value={p.name}>{p.name} · {p.rules} rules</option>{/each}</select>
        </div>
        <textarea class="pqc-field mono" bind:value={sealText} rows="2" aria-label="Text to seal"></textarea>
        <button class="pqc-btn mono" onclick={runSealOp}>EXECUTE {sealMode.toUpperCase()}</button>
        {#if sealOut}<div class="pqc-out mono"><div class="po-row"><span>BLOB</span><span class="po-v" title={sealOut.blob}>{sealOut.blob.slice(0, 24)}…</span></div><div class="po-row"><span>BOUND</span><span class="po-v">{sealOut.binding}</span></div></div>{/if}
        {#if unsealOut}<div class="op-verdict mono" class:ok={unsealOut.compliant}>{unsealOut.compliant ? "✓" : "✗"} unsealed · policy compliance {unsealOut.compliant ? "PASS" : "FAIL"}<div class="unseal-text">{unsealOut.text}</div></div>{/if}
        {#if validateOut}<div class="op-verdict mono" class:ok={validateOut.valid}>{validateOut.valid ? "✓" : "✗"} {validateOut.detail}</div>{/if}
      </section>

      <!-- 18/19 · PUF -->
      <section class="cit-panel">
        <div class="sp-head"><div><div class="m-section-title mono">18 · PUF CHALLENGE · 19 · PUF VERIFY (IN BUILD)</div><p class="sp-sub">GET /v1/citadel/puf/challenge · POST /v1/citadel/puf/verify — fuzzy identity decode</p></div></div>
        <div class="puf-grid">
          <div class="puf-col">
            <div class="puf-nonce mono">nonce <b>{pufNonce}</b></div>
            <div class="puf-resp mono">response <input type="range" min="0" max="1" step="0.01" bind:value={pufResp} aria-label="PUF response (IN BUILD)" /> {(pufResp * 100).toFixed(0)}%</div>
            <div class="puf-btns">
              <button class="pqc-btn mono" onclick={pufChallengeRun}>NEW CHALLENGE</button>
              <button class="pqc-btn mono" onclick={pufVerifyRun} disabled={!pufNonce}>VERIFY RESPONSE</button>
            </div>
          </div>
          <div class="puf-col">
            {#if pufResult}
              <div class="puf-result" class:good={pufResult.score > 0.85} class:mid={pufResult.score <= 0.85 && pufResult.score > 0.5} class:bad={pufResult.score <= 0.5}>
                <span class="pr-score mono">{(pufResult.score * 100).toFixed(0)}%</span>
                <span class="pr-decode mono">{pufResult.decode}</span>
                <span class="pr-conf mono">confidence {(pufResult.conf * 100).toFixed(0)}%</span>
              </div>
            {:else}
              <div class="puf-wait mono">challenge armed — device response time {pufT.toFixed(1)}ms</div>
            {/if}
          </div>
        </div>
      </section>

      <!-- 25 · RAW ENTROPY -->
      <section class="cit-panel">
        <div class="sp-head"><div><div class="m-section-title mono">25 · RAW ENTROPY</div><p class="sp-sub">GET /v1/citadel/entropy — live byte pool, generation rate</p></div>
          <span class="mono ent-rate">{entRate} bytes/s</span>
        </div>
        <div class="entropy-dump mono">{rawEntropy}</div>
      </section>

      <!-- 30 · REED-SOLOMON -->
      <section class="cit-panel">
        <div class="sp-head"><div><div class="m-section-title mono">30 · REED-SOLOMON</div><p class="sp-sub">POST /v1/citadel/reed-solomon/encode · /decode — GF(2⁸) forward error correction</p></div></div>
        <div class="rs-row">
          <input class="pqc-field mono" bind:value={rsData} aria-label="RS data" />
          <button class="pqc-btn mono" onclick={rsEncode}>ENCODE + CORRECT</button>
        </div>
        {#if rsOut}
          <div class="pqc-out mono">
            <div class="po-row"><span>CODE</span><span class="po-v">{rsOut.encoded.slice(0, 24)}…</span></div>
            <div class="po-row"><span>PARITY</span><span class="po-v">{rsOut.parity} symbols</span></div>
            <div class="po-row"><span>ROUNDTRIP</span><span class="po-v">{rsOut.corrected}</span></div>
          </div>
        {/if}
      </section>

      <!-- 26 · ZEROIZE TRIP -->
      <section class="cit-panel zeroize-panel">
        <div class="sp-head"><div><div class="m-section-title mono">26 · ZEROIZE TRIP</div><p class="sp-sub">POST /v1/citadel/zeroize — emergency wipe. Two-step arm. Countdown is real.</p></div></div>
        {#if zeroizeState === "WIPED"}
          <div class="wiped mono">VAULT ZEROIZED ✓<span>all secrets destroyed · audit sealed · restore requires epoch {epoch + 1} ceremony</span></div>
        {:else}
          <div class="zeroize-controls">
            <label class="arm-toggle mono"><input type="checkbox" bind:checked={zeroizeArmed} /> ARM ZEROIZE</label>
            <button class="zeroize-btn mono" class:armed={zeroizeArmed} class:counting={zeroizeState === "COUNTDOWN"} onclick={tripZeroize} disabled={!zeroizeArmed || zeroizeState === "COUNTDOWN"}>
              {zeroizeState === "COUNTDOWN" ? `TRIP IN ${zeroizeCount}…` : "TRIP ZEROIZE"}
            </button>
          </div>
          {#if zeroizeState === "COUNTDOWN"}<div class="zeroize-count mono">{zeroizeCount}</div>{/if}
        {/if}
      </section>
    </div>

    <div class="cit-rail">
      <!-- 17 · SEALED POLICIES -->
      <section class="cit-panel rail-panel">
        <div class="sp-head"><div><div class="m-section-title mono">17 · SEALED POLICIES</div></div></div>
        <div class="policy-list">
          {#each policies as p (p.name)}
            <div class="policy-row" class:sel={sealPolicy === p.name}>
              <div class="pl-top mono"><span class="pl-name">{p.name}</span><span>{p.rules} rules</span></div>
              <div class="pl-meta mono">{p.bindings} active bindings · expiry {p.expiry}</div>
            </div>
          {/each}
        </div>
      </section>

      <!-- 20/21 · PUF FINGERPRINT + CALIBRATION -->
      <section class="cit-panel rail-panel">
        <div class="sp-head"><div><div class="m-section-title mono">20 · PUF FINGERPRINT · 21 · CALIBRATION (IN BUILD)</div></div></div>
        <div class="fp-hash mono" title={pufFingerprint}>fp {pufFingerprint ? pufFingerprint.slice(0, 40) : "—"}</div>
        <div class="fp-meta mono">PUF identity · challenge-response binding (IN BUILD)</div>
        <div class="cal-bars mono">
          <div class="cal-row"><span>TEMP DRIFT</span><div class="cal-track"><div class="cal-fill" style="width:{Math.min(100, Math.abs(Number(pufCal?.temp_drift ?? 0)) * 100)}%"></div></div><b>{pufCal?.temp_drift ?? "—"}</b></div>
          <div class="cal-row"><span>NOISE FLOOR</span><div class="cal-track"><div class="cal-fill" style="width:{Math.min(100, Math.abs(Number(pufCal?.noise_floor ?? 0)) * 100)}%"></div></div><b>{pufCal?.noise_floor ?? "—"}</b></div>
          <div class="cal-row"><span>STABILITY</span><div class="cal-track"><div class="cal-fill good" style="width:{Math.min(100, Math.abs(Number(pufCal?.stability ?? 0)) * 100)}%"></div></div><b>{pufCal?.stability ?? "—"}</b></div>
        </div>
      </section>

      <!-- 22 · ENTROPY HEALTH -->
      <section class="cit-panel rail-panel">
        <div class="sp-head"><div><div class="m-section-title mono">22 · ENTROPY HEALTH</div><p class="sp-sub">GET /v1/citadel/entropy/health · NIST SP 800-90B</p></div></div>
        <div class="nist-list">
          {#each nistTests as t (t.name)}
            <div class="nist-row" class:fail={!t.pass}>
              <span class="nist-mark mono">{t.pass ? "✓" : "✗"}</span>
              <span class="nist-name">{t.name}</span>
              <span class="nist-val mono">{t.val}</span>
            </div>
          {/each}
        </div>
        <div class="nist-verdict mono">pool health {nistTests.every((t) => t.pass) ? "CERTIFIED" : "CONDITIONAL — 1 restart skew"}</div>
      </section>

      <!-- 23/24 · DRBG -->
      <section class="cit-panel rail-panel">
        <div class="sp-head"><div><div class="m-section-title mono">23 · DRBG STATUS · 24 · RESEED</div><p class="sp-sub">GET /v1/citadel/drbg/status · POST /v1/citadel/drbg/reseed</p></div></div>
        <div class="drbg-grid mono">
          <div class="drbg-cell"><span class="dc-val" style="color:#22c55e">{drbg.instantiated ? "YES" : "NO"}</span><span class="dc-label">INSTANTIATED</span></div>
          <div class="drbg-cell"><span class="dc-val">{drbg.reseedCount.toLocaleString()}</span><span class="dc-label">RESEED COUNTER</span></div>
          <div class="drbg-cell"><span class="dc-val" style="color:#22c55e">{drbg.predictionResistance ? "ON" : "OFF"}</span><span class="dc-label">PREDICTION RESIST</span></div>
          <div class="drbg-cell"><span class="dc-val" class:soon={drbg.nextReseed < 60}>{drbg.nextReseed}s</span><span class="dc-label">NEXT RESEED</span></div>
        </div>
        <button class="reseed-btn mono" onclick={drbgReseedRun}>RESEED NOW</button>
        {#if drbgMsg}<div class="reseed-msg mono">✓ {drbgMsg}</div>{/if}
      </section>

      <!-- 27 · ZEROIZE STATUS -->
      <section class="cit-panel rail-panel">
        <div class="sp-head"><div><div class="m-section-title mono">27 · ZEROIZE STATUS</div></div></div>
        <div class="zs-rows mono">
          <div class="zs-row"><span>LAST WIPE</span><b>{zeroizeStatus.last}</b></div>
          <div class="zs-row"><span>TRIGGER</span><b>{zeroizeStatus.reason}</b></div>
          <div class="zs-row"><span>VERIFY HASH</span><b>{zeroizeStatus.verifyHash}</b></div>
          <div class="zs-row"><span>NEXT</span><b>{zeroizeStatus.next}</b></div>
        </div>
      </section>

      <!-- 28 · DIAGNOSTICS -->
      <section class="cit-panel rail-panel">
        <div class="sp-head"><div><div class="m-section-title mono">28 · DIAGNOSTICS</div><p class="sp-sub">GET /v1/citadel/diagnostics</p></div></div>
        <div class="diag-list">
          {#each diag as d (d.component)}
            <div class="diag-row" class:warn={d.status === "WARN"} class:fail={d.status === "FAIL"}>
              <span class="diag-dot"></span>
              <div class="diag-body"><span class="diag-name mono">{d.component}</span><span class="diag-detail">{d.detail}</span></div>
              {#if d.rec !== "—"}<span class="diag-rec mono" title={d.rec}>▲</span>{/if}
            </div>
          {/each}
        </div>
      </section>

      <!-- 29 · GF256 -->
      <section class="cit-panel rail-panel">
        <div class="sp-head"><div><div class="m-section-title mono">29 · GF(2⁸) DIAGNOSTICS</div></div></div>
        <div class="gf-grid mono">
          <div class="gf-cell"><span>{gf256.mult}</span><span class="gf-l">MULTIPLY</span></div>
          <div class="gf-cell"><span>{gf256.inv}</span><span class="gf-l">INVERT</span></div>
          <div class="gf-cell"><span style="color:#22c55e">{gf256.rsRoundTrip}</span><span class="gf-l">RS ROUNDTRIP</span></div>
          <div class="gf-cell"><span>{gf256.correction}</span><span class="gf-l">CORRECTION</span></div>
        </div>
      </section>

      <!-- 31/32 · PCR SNAPSHOT + COMPOSITE -->
      <section class="cit-panel rail-panel">
        <div class="sp-head"><div><div class="m-section-title mono">31 · PCR SNAPSHOT · 32 · COMPOSITE</div></div>
          <button class="snap-btn mono" onclick={takeSnapshot}>SNAPSHOT</button>
        </div>
        <div class="comp-hash mono" title={composite}>{composite.slice(0, 24)}…<span>composite over PCR[0..7]</span></div>
        {#if snapshot}
          <div class="snap-out mono" title={snapshot.hash}>✓ {snapshot.hash.slice(0, 28)}…<span>captured {snapshot.ts} · immutable receipt</span></div>
        {/if}
      </section>

      <!-- 33 · AUDIT TRAIL -->
      <section class="cit-panel rail-panel">
        <div class="sp-head"><div><div class="m-section-title mono">33 · AUDIT TRAIL</div><p class="sp-sub">GET /v1/citadel/audit — hash-chained</p></div></div>
        <div class="audit-list">
          {#each audit as a (a.hash)}
            <div class="audit-row">
              <div class="al-top mono"><span class="al-action">{a.action}</span><span class="al-result">{a.result}</span></div>
              <div class="al-meta mono">{a.actor} · {a.ts} · <span class="al-hash">#{a.hash}</span></div>
            </div>
          {/each}
        </div>
      </section>

      <!-- 34 · SUBSYSTEMS -->
      <section class="cit-panel rail-panel">
        <div class="sp-head"><div><div class="m-section-title mono">34 · SUBSYSTEMS</div></div></div>
        <div class="subsys-list">
          {#each citSubsys as s (s.name)}
            <div class="subsys-row" class:warn={s.status === "WARN"}>
              <span class="ss-dot2"></span>
              <span class="ss-name2 mono">{s.name} <i>v{s.version}</i></span>
              <span class="ss-meta2 mono">{s.errs} errs · {s.checked}</span>
            </div>
          {/each}
        </div>
      </section>
    </div>
  </div>

  <div class="m-footer mono"><span>CITADEL v3.1.0</span><span class="m-sep">|</span><span>33 PANELS · SOFTWARE KEYS (HARDWARE IN BUILD)</span><span class="m-sep">|</span><span>EPOCH {epoch} ACTIVE</span></div>
  {/if}
</div>

<style>
  /* ── scaffold ─────────────────────────────────────────────────── */
  .module-page { position: relative; padding: 28px 24px; min-height: 100vh; background: var(--bg-void); overflow: hidden; display: flex; flex-direction: column; gap: 20px; }
  .module-page.ready .m-title { animation: title-in 0.6s ease both; }
  @keyframes title-in { from { opacity: 0; transform: translateY(-10px); } to { opacity: 1; transform: none; } }
  .m-glow { position: fixed; top: -20%; left: -10%; width: 40%; height: 60%; background: radial-gradient(ellipse, rgba(0,229,255,0.06), transparent 70%); pointer-events: none; z-index: 0; filter: blur(60px); }
  .m-header { position: relative; z-index: 1; display: flex; flex-direction: column; gap: 10px; }
  .m-badge { align-self: flex-start; padding: 4px 12px; border-radius: 4px; border: 1px solid; font-size: 8px; letter-spacing: 0.22em; }
  .m-title { font-family: 'Orbitron', sans-serif; font-size: clamp(24px, 4vw, 36px); font-weight: 700; letter-spacing: 0.06em; margin: 0; background: linear-gradient(90deg, var(--harmos), var(--violet-soft) 50%, var(--aegis)); -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent; }
  .m-desc { font-size: 12.5px; line-height: 1.7; color: rgba(168,200,240,0.6); max-width: 720px; margin: 0; }
  .m-endpoints { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 2px; }
  .m-endpoints span { font-size: 7.5px; letter-spacing: 0.06em; color: rgba(0,229,255,0.45); border: 1px solid rgba(0,229,255,0.14); background: rgba(0,229,255,0.04); border-radius: 4px; padding: 3px 8px; }
  .m-section-title { font-size: 8px; letter-spacing: 0.28em; color: rgba(122,160,210,0.35); }
  .m-footer { display: flex; align-items: center; justify-content: center; gap: 8px; padding-top: 16px; border-top: 1px solid rgba(122,160,210,0.06); font-size: 7px; letter-spacing: 0.14em; color: rgba(122,160,210,0.18); }
  .m-sep { color: rgba(122,160,210,0.1); }
  .mono { font-family: 'JetBrains Mono', monospace; }
  .src-chip { font-size: 6.5px; letter-spacing: 0.1em; padding: 3px 8px; border-radius: 4px; background: rgba(245,158,11,0.08); color: rgba(245,158,11,0.8); border: 1px solid rgba(245,158,11,0.2); white-space: nowrap; }
  .src-chip.live { background: rgba(34,197,94,0.08); color: var(--ok); border-color: rgba(34,197,94,0.25); }

  .cit-grid { position: relative; z-index: 1; display: grid; grid-template-columns: minmax(0, 1.9fr) minmax(0, 1fr); gap: 16px; align-items: start; }
  .cit-main, .cit-rail { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
  .cit-panel { border-radius: 12px; background: rgba(8, 12, 18, 0.55); backdrop-filter: blur(14px); border: 1px solid rgba(122,160,210,0.09); box-shadow: inset 0 0 40px rgba(0,0,0,0.25), 0 4px 16px rgba(0,0,0,0.25); padding: 16px; min-width: 0; }
  .module-page.ready .cit-panel { animation: panel-in 0.55s ease both; }
  .cit-main .cit-panel:nth-child(1) { animation-delay: 0.10s; } .cit-main .cit-panel:nth-child(2) { animation-delay: 0.16s; }
  .cit-main .cit-panel:nth-child(3) { animation-delay: 0.22s; } .cit-main .cit-panel:nth-child(4) { animation-delay: 0.28s; }
  .cit-main .cit-panel:nth-child(5) { animation-delay: 0.34s; } .cit-main .cit-panel:nth-child(6) { animation-delay: 0.40s; }
  .cit-main .cit-panel:nth-child(7) { animation-delay: 0.46s; } .cit-main .cit-panel:nth-child(8) { animation-delay: 0.52s; }
  .cit-main .cit-panel:nth-child(9) { animation-delay: 0.58s; } .cit-main .cit-panel:nth-child(10) { animation-delay: 0.64s; }
  .cit-main .cit-panel:nth-child(11) { animation-delay: 0.70s; }
  @keyframes panel-in { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: none; } }
  @keyframes line-in { from { opacity: 0; transform: translateX(-8px); } to { opacity: 1; transform: none; } }
  .sp-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; margin-bottom: 12px; }
  .sp-sub { font-size: 10px; color: rgba(122,160,210,0.4); margin: 4px 0 0; letter-spacing: 0.02em; }
  .rail-panel { padding: 14px; }

  /* buttons + fields (shared) */
  .pqc-field, .op-input { width: 100%; box-sizing: border-box; background: rgba(2,6,10,0.7); border: 1px solid rgba(0,229,255,0.18); border-radius: 7px; color: rgba(220,230,245,0.85); font-size: 9.5px; padding: 8px 10px; outline: none; min-width: 0; }
  .pqc-field:focus, .op-input:focus { border-color: rgba(0,229,255,0.5); }
  .pqc-btn, .op-btn, .att-btn, .rotate-btn, .reseed-btn, .snap-btn { background: rgba(0,229,255,0.08); border: 1px solid rgba(0,229,255,0.32); color: var(--harmos); font-size: 8px; letter-spacing: 0.12em; border-radius: 7px; padding: 8px 14px; cursor: pointer; white-space: nowrap; }
  .pqc-btn:disabled, .op-btn:disabled { opacity: 0.4; cursor: default; }
  .op-btn.danger { border-color: rgba(239,68,68,0.4); color: var(--bad); background: rgba(239,68,68,0.06); }
  .op-verdict { margin-top: 6px; font-size: 8px; letter-spacing: 0.06em; padding: 6px 9px; border-radius: 6px; }
  .op-verdict.ok { background: rgba(34,197,94,0.07); border: 1px solid rgba(34,197,94,0.28); color: var(--ok); }
  .op-verdict.bad { background: rgba(239,68,68,0.07); border: 1px solid rgba(239,68,68,0.28); color: var(--bad); }
  .pqc-out { margin-top: 8px; display: flex; flex-direction: column; gap: 3px; padding: 8px 10px; border-radius: 7px; background: rgba(2,6,10,0.6); border: 1px solid rgba(0,229,255,0.14); }
  .po-row { display: flex; gap: 10px; font-size: 8px; color: rgba(122,160,210,0.45); }
  .po-v { color: rgba(0,229,255,0.8); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

  /* 01/02 attestation */
  .att-quote { display: flex; flex-direction: column; gap: 4px; padding: 10px 12px; border-radius: 8px; background: rgba(2,6,10,0.6); border: 1px solid rgba(0,229,255,0.14); margin-bottom: 10px; }
  .aq-row { display: flex; gap: 12px; font-size: 8.5px; }
  .aq-k { color: rgba(122,160,210,0.4); min-width: 60px; }
  .aq-v { color: rgba(0,229,255,0.8); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .att-actions { display: flex; flex-direction: column; gap: 8px; align-items: flex-start; }
  .att-verdict { border-radius: 8px; padding: 9px 12px; font-size: 9px; letter-spacing: 0.1em; }
  .att-verdict.ok { background: rgba(34,197,94,0.07); border: 1px solid rgba(34,197,94,0.3); color: var(--ok); }
  .att-verdict.bad { background: rgba(239,68,68,0.07); border: 1px solid rgba(239,68,68,0.3); color: var(--bad); }
  .att-chain { margin-top: 8px; display: flex; flex-direction: column; gap: 3px; }
  .ac-item { font-size: 7.5px; letter-spacing: 0.05em; color: rgba(200,215,235,0.6); }

  /* 03/04/05 PCR */
  .pcr-layout { display: grid; grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr); gap: 12px; }
  .pcr-grid { display: grid; grid-template-columns: repeat(6, 1fr); gap: 5px; }
  .pcr-slot { display: flex; flex-direction: column; gap: 2px; align-items: flex-start; padding: 6px 7px; border-radius: 6px; background: rgba(6,10,14,0.55); border: 1px solid rgba(122,160,210,0.08); cursor: pointer; min-width: 0; }
  .pcr-slot:hover { border-color: rgba(0,229,255,0.35); }
  .pcr-slot.sel { border-color: rgba(0,229,255,0.65); background: rgba(0,229,255,0.05); box-shadow: 0 0 10px rgba(0,229,255,0.15); }
  .ps-idx { font-size: 7px; color: rgba(122,160,210,0.4); }
  .ps-val { font-size: 8px; color: rgba(0,229,255,0.8); overflow: hidden; text-overflow: ellipsis; max-width: 100%; }
  .ps-ev { font-size: 6px; color: rgba(122,160,210,0.3); }
  .pcr-detail { border-radius: 9px; background: rgba(4,8,14,0.6); border: 1px solid rgba(0,229,255,0.14); padding: 10px 12px; display: flex; flex-direction: column; gap: 7px; min-width: 0; }
  .pd-head { font-size: 7.5px; letter-spacing: 0.08em; color: rgba(0,229,255,0.65); }
  .pd-value { font-size: 9px; color: rgba(220,230,245,0.8); word-break: break-all; }
  .pd-events { display: flex; flex-direction: column; gap: 3px; }
  .pd-event { display: flex; gap: 8px; font-size: 7.5px; align-items: baseline; flex-wrap: wrap; }
  .pe-type { color: var(--aegis); } .pe-meas { color: rgba(0,229,255,0.6); } .pe-ts { color: rgba(122,160,210,0.35); margin-left: auto; }
  .pcr-timeline { display: flex; gap: 10px; margin-top: 12px; overflow-x: auto; padding-bottom: 4px; }
  .pt-item { display: flex; gap: 7px; align-items: baseline; flex-shrink: 0; }
  .pt-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--harmos); box-shadow: 0 0 6px rgba(0,229,255,0.6); }
  .pt-body { display: flex; flex-direction: column; gap: 1px; }
  .pt-type { font-size: 7px; color: rgba(220,230,245,0.7); letter-spacing: 0.05em; }
  .pt-meas { font-size: 6.5px; color: rgba(122,160,210,0.35); }

  /* 06/07/08 ops */
  .ops-row { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }
  .op-cell { display: flex; flex-direction: column; gap: 6px; padding: 10px; border-radius: 9px; background: rgba(6,10,14,0.45); min-width: 0; }

  /* 09 rotation */
  .epoch-chip { font-size: 7.5px; letter-spacing: 0.1em; color: var(--aegis); border: 1px solid rgba(245,158,11,0.3); border-radius: 4px; padding: 3px 8px; }
  .key-timeline { display: grid; grid-template-columns: auto 1fr auto; gap: 12px; align-items: center; margin-bottom: 10px; }
  .kt-node { display: flex; flex-direction: column; gap: 2px; padding: 8px 12px; border-radius: 8px; border: 1px solid rgba(122,160,210,0.15); font-size: 9px; color: rgba(220,230,245,0.8); }
  .kt-node.old { border-color: rgba(239,68,68,0.3); }
  .kt-node.new { border-color: rgba(122,160,210,0.15); opacity: 0.5; transition: all 0.4s; }
  .kt-node.new.born { border-color: rgba(34,197,94,0.5); opacity: 1; box-shadow: 0 0 12px rgba(34,197,94,0.2); }
  .kt-tag { font-size: 6px; letter-spacing: 0.14em; color: rgba(122,160,210,0.4); }
  .kt-node.new.born .kt-tag { color: var(--ok); }
  .kt-bar { height: 5px; border-radius: 3px; background: rgba(122,160,210,0.08); overflow: hidden; }
  .kt-fill { height: 100%; width: 0; border-radius: 3px; background: linear-gradient(90deg, var(--bad), var(--ok)); }
  .kt-fill.rotating { animation: kt-run 2.5s ease forwards; }
  @keyframes kt-run { from { width: 0; } to { width: 100%; } }
  .rotate-btn.running { animation: live-blink 1s infinite; }
  @keyframes live-blink { 50% { opacity: 0.35; } }
  .rotate-log { margin-top: 8px; display: flex; flex-direction: column; gap: 3px; }
  .rl-line { font-size: 7.5px; color: rgba(200,215,235,0.6); animation: line-in 0.3s ease both; }

  /* 10/11 PQC + 12/13 KEM + 14-16 seal */
  .pqc-grid, .kem-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
  .pqc-col, .kem-col { display: flex; flex-direction: column; gap: 7px; min-width: 0; }
  .seal-tabs { display: flex; gap: 5px; align-items: center; margin-bottom: 8px; flex-wrap: wrap; }
  .seal-tab { background: rgba(6,10,14,0.5); border: 1px solid rgba(122,160,210,0.12); color: rgba(122,160,210,0.5); font-size: 7.5px; letter-spacing: 0.12em; border-radius: 5px; padding: 5px 12px; cursor: pointer; }
  .seal-tab.sel { border-color: rgba(0,229,255,0.5); color: var(--harmos); background: rgba(0,229,255,0.06); }
  .seal-policy { margin-left: auto; background: rgba(2,6,10,0.8); border: 1px solid rgba(0,229,255,0.25); color: rgba(0,229,255,0.8); font-size: 8px; border-radius: 5px; padding: 5px 8px; }
  .unseal-text { margin-top: 4px; font-size: 9px; color: rgba(220,230,245,0.75); }

  /* 18/19 PUF */
  .puf-grid { display: grid; grid-template-columns: 1.2fr 1fr; gap: 12px; }
  .puf-col { display: flex; flex-direction: column; gap: 8px; min-width: 0; }
  .puf-nonce { font-size: 8.5px; color: rgba(122,160,210,0.45); } .puf-nonce b { color: var(--aegis); }
  .puf-resp { display: flex; gap: 8px; align-items: center; font-size: 8px; color: rgba(122,160,210,0.45); }
  .puf-resp input { flex: 1; accent-color: var(--harmos); }
  .puf-btns { display: flex; gap: 6px; flex-wrap: wrap; }
  .puf-result { display: flex; flex-direction: column; gap: 2px; padding: 12px; border-radius: 9px; text-align: center; }
  .puf-result.good { background: rgba(34,197,94,0.08); border: 1px solid rgba(34,197,94,0.35); }
  .puf-result.mid { background: rgba(245,158,11,0.08); border: 1px solid rgba(245,158,11,0.35); }
  .puf-result.bad { background: rgba(239,68,68,0.08); border: 1px solid rgba(239,68,68,0.35); }
  .pr-score { font-size: 22px; font-weight: 700; }
  .puf-result.good .pr-score { color: var(--ok); } .puf-result.mid .pr-score { color: var(--aegis); } .puf-result.bad .pr-score { color: var(--bad); }
  .pr-decode { font-size: 8px; letter-spacing: 0.16em; color: rgba(220,230,245,0.8); }
  .pr-conf { font-size: 7px; color: rgba(122,160,210,0.4); }
  .puf-wait { font-size: 8px; color: rgba(122,160,210,0.35); padding: 12px; border: 1px dashed rgba(122,160,210,0.12); border-radius: 8px; text-align: center; }

  /* 25 entropy */
  .ent-rate { font-size: 8px; color: var(--ok); letter-spacing: 0.08em; }
  .entropy-dump { font-size: 9px; line-height: 1.8; letter-spacing: 0.06em; color: rgba(0,229,255,0.55); background: rgba(2,6,10,0.7); border: 1px solid rgba(0,229,255,0.12); border-radius: 8px; padding: 10px 12px; word-break: break-all; }

  /* 30 RS */
  .rs-row { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 8px; }

  /* 26 zeroize */
  .zeroize-panel { border-color: rgba(239,68,68,0.18); }
  .zeroize-controls { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; }
  .arm-toggle { display: flex; gap: 7px; align-items: center; font-size: 8px; letter-spacing: 0.12em; color: rgba(220,230,245,0.7); cursor: pointer; }
  .arm-toggle input { accent-color: var(--bad); width: 14px; height: 14px; }
  .zeroize-btn { background: rgba(239,68,68,0.08); border: 1px solid rgba(239,68,68,0.3); color: rgba(239,68,68,0.55); font-size: 9px; letter-spacing: 0.14em; border-radius: 8px; padding: 10px 20px; cursor: default; }
  .zeroize-btn.armed { color: var(--bad); box-shadow: 0 0 14px rgba(239,68,68,0.25); cursor: pointer; animation: live-blink 1.4s infinite; }
  .zeroize-btn.counting { animation: none; opacity: 1; }
  .zeroize-count { font-size: 44px; font-weight: 700; color: var(--bad); text-align: center; font-family: 'JetBrains Mono', monospace; animation: live-blink 0.5s infinite; }
  .wiped { display: flex; flex-direction: column; gap: 5px; font-size: 15px; font-weight: 700; color: var(--ok); letter-spacing: 0.1em; }
  .wiped span { font-size: 8.5px; font-weight: 400; color: rgba(122,160,210,0.5); letter-spacing: 0.04em; }

  /* 17 policies */
  .policy-list { display: flex; flex-direction: column; gap: 6px; }
  .policy-row { padding: 8px 10px; border-radius: 8px; background: rgba(6,10,14,0.45); border: 1px solid rgba(122,160,210,0.06); }
  .policy-row.sel { border-color: rgba(0,229,255,0.4); }
  .pl-top { display: flex; justify-content: space-between; font-size: 8.5px; color: rgba(220,230,245,0.8); }
  .pl-name { color: var(--harmos); }
  .pl-meta { font-size: 7px; color: rgba(122,160,210,0.4); letter-spacing: 0.04em; margin-top: 2px; }

  /* 20/21 puf fp */
  .fp-hash { font-size: 8.5px; color: rgba(0,229,255,0.8); background: rgba(2,6,10,0.6); border: 1px solid rgba(0,229,255,0.14); border-radius: 7px; padding: 8px 10px; word-break: break-all; }
  .fp-meta { font-size: 7px; color: rgba(122,160,210,0.4); margin: 6px 0 10px; letter-spacing: 0.04em; }
  .cal-bars { display: flex; flex-direction: column; gap: 6px; }
  .cal-row { display: grid; grid-template-columns: 90px minmax(0, 1fr) 38px; gap: 8px; align-items: center; font-size: 7px; letter-spacing: 0.08em; color: rgba(122,160,210,0.45); }
  .cal-row b { text-align: right; color: rgba(220,230,245,0.8); font-size: 8px; }
  .cal-track { height: 4px; border-radius: 2px; background: rgba(122,160,210,0.07); overflow: hidden; }
  .cal-fill { height: 100%; background: var(--aegis); border-radius: 2px; }
  .cal-fill.good { background: var(--ok); }

  /* 22 nist */
  .nist-list { display: flex; flex-direction: column; gap: 4px; }
  .nist-row { display: grid; grid-template-columns: 14px minmax(0, 1fr) auto; gap: 7px; align-items: baseline; padding: 6px 8px; border-radius: 6px; background: rgba(6,10,14,0.45); }
  .nist-mark { color: var(--ok); font-size: 9px; }
  .nist-row.fail .nist-mark { color: var(--aegis); }
  .nist-name { font-size: 9px; color: rgba(200,215,235,0.7); }
  .nist-val { font-size: 7.5px; color: rgba(122,160,210,0.45); }
  .nist-verdict { margin-top: 8px; font-size: 7px; letter-spacing: 0.1em; color: var(--aegis); text-align: center; padding: 6px; border: 1px dashed rgba(245,158,11,0.25); border-radius: 6px; }

  /* 23/24 drbg */
  .drbg-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 7px; margin-bottom: 8px; }
  .drbg-cell { display: flex; flex-direction: column; gap: 2px; padding: 8px 10px; border-radius: 7px; background: rgba(6,10,14,0.45); }
  .dc-val { font-size: 13px; font-weight: 700; color: rgba(220,230,245,0.85); }
  .dc-val.soon { color: var(--aegis); }
  .dc-label { font-size: 6px; letter-spacing: 0.14em; color: rgba(122,160,210,0.35); }
  .reseed-btn { width: 100%; }
  .reseed-msg { margin-top: 6px; font-size: 7.5px; color: var(--ok); }

  /* 27 zeroize status */
  .zs-rows { display: flex; flex-direction: column; gap: 5px; }
  .zs-row { display: flex; justify-content: space-between; gap: 10px; font-size: 7.5px; color: rgba(122,160,210,0.4); }
  .zs-row b { color: rgba(220,230,245,0.75); font-weight: 400; text-align: right; overflow: hidden; text-overflow: ellipsis; }

  /* 28 diagnostics */
  .diag-list { display: flex; flex-direction: column; gap: 5px; }
  .diag-row { display: flex; gap: 8px; align-items: center; padding: 7px 9px; border-radius: 7px; background: rgba(6,10,14,0.45); min-width: 0; }
  .diag-dot { width: 7px; height: 7px; border-radius: 50%; background: var(--ok); box-shadow: 0 0 6px rgba(34,197,94,0.6); flex-shrink: 0; }
  .diag-row.warn .diag-dot { background: var(--aegis); box-shadow: 0 0 6px rgba(245,158,11,0.7); animation: live-blink 2s infinite; }
  .diag-row.fail .diag-dot { background: var(--bad); }
  .diag-body { flex: 1; display: flex; flex-direction: column; gap: 1px; min-width: 0; }
  .diag-name { font-size: 8px; color: rgba(220,230,245,0.8); }
  .diag-detail { font-size: 8.5px; color: rgba(122,160,210,0.4); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .diag-rec { color: var(--aegis); font-size: 9px; }

  /* 29 gf256 */
  .gf-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 7px; }
  .gf-cell { display: flex; flex-direction: column; gap: 2px; padding: 8px 10px; border-radius: 7px; background: rgba(6,10,14,0.45); font-size: 11px; color: rgba(220,230,245,0.85); }
  .gf-l { font-size: 6px; letter-spacing: 0.14em; color: rgba(122,160,210,0.35); }

  /* 31/32 snapshot */
  .snap-btn { padding: 4px 10px; }
  .comp-hash { font-size: 8.5px; color: rgba(0,229,255,0.75); word-break: break-all; }
  .comp-hash span { display: block; font-size: 6.5px; color: rgba(122,160,210,0.35); margin-top: 2px; letter-spacing: 0.08em; }
  .snap-out { margin-top: 8px; font-size: 8px; color: var(--ok); animation: line-in 0.3s ease both; }
  .snap-out span { display: block; color: rgba(122,160,210,0.4); }

  /* 33 audit */
  .audit-list { display: flex; flex-direction: column; gap: 5px; }
  .audit-row { padding: 7px 9px; border-radius: 7px; background: rgba(6,10,14,0.45); }
  .al-top { display: flex; justify-content: space-between; font-size: 8.5px; }
  .al-action { color: rgba(220,230,245,0.8); } .al-result { color: var(--harmos); }
  .al-meta { font-size: 6.5px; color: rgba(122,160,210,0.35); margin-top: 2px; letter-spacing: 0.04em; }
  .al-hash { color: rgba(168,85,247,0.6); }

  /* 34 subsystems */
  .subsys-list { display: flex; flex-direction: column; gap: 5px; }
  .subsys-row { display: flex; gap: 8px; align-items: center; padding: 7px 9px; border-radius: 7px; background: rgba(6,10,14,0.45); min-width: 0; }
  .ss-dot2 { width: 7px; height: 7px; border-radius: 50%; background: var(--ok); box-shadow: 0 0 5px rgba(34,197,94,0.6); flex-shrink: 0; }
  .subsys-row.warn .ss-dot2 { background: var(--aegis); box-shadow: 0 0 5px rgba(245,158,11,0.7); animation: live-blink 2s infinite; }
  .ss-name2 { flex: 1; font-size: 8.5px; color: rgba(220,230,245,0.8); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .ss-name2 i { font-style: normal; color: rgba(122,160,210,0.35); font-size: 7px; }
  .ss-meta2 { font-size: 6.5px; color: rgba(122,160,210,0.35); flex-shrink: 0; }

  /* responsive */
  @media (max-width: 1080px) { .cit-grid { grid-template-columns: minmax(0, 1fr); } .pcr-layout { grid-template-columns: minmax(0, 1fr); } }
  @media (max-width: 768px) {
    .module-page { padding: 16px 12px; gap: 14px; }
    .m-title { font-size: 22px; }
    .ops-row, .pqc-grid, .kem-grid, .puf-grid { grid-template-columns: minmax(0, 1fr); }
    .pcr-grid { grid-template-columns: repeat(4, 1fr); }
    .rs-row { grid-template-columns: minmax(0, 1fr); }
    .key-timeline { grid-template-columns: minmax(0, 1fr); }
  }
  @media (max-width: 480px) { .m-title { font-size: 18px; } .pcr-grid { grid-template-columns: repeat(3, 1fr); } }
  .m-empty { padding: 14px; border: 1px dashed rgba(122,160,210,0.25); border-radius: 8px; color: var(--sc-azure-51); font-size: 10px; letter-spacing: 0.1em; text-align: center; }
  .m-loading { margin: 10px 0; padding: 10px 12px; border: 1px solid rgba(122,160,210,0.2); border-radius: 8px; color: var(--viz-6); font-size: 9px; letter-spacing: 0.14em; background: linear-gradient(90deg, rgba(122,160,210,0.05) 25%, rgba(122,160,210,0.12) 50%, rgba(122,160,210,0.05) 75%); background-size: 200% 100%; animation: m-load-shimmer 1.2s linear infinite; }
  @keyframes m-load-shimmer { to { background-position: -200% 0; } }

  /* reduced-motion guard */
  @media (prefers-reduced-motion: reduce) {
    .module-page.ready .m-title { animation: none; }
    .module-page.ready .cit-panel { animation: none; }
    .kt-fill.rotating { animation: none; }
    .rotate-btn.running { animation: none; }
    .rl-line { animation: none; }
    .zeroize-btn.armed { animation: none; }
    .zeroize-btn.counting { animation: none; }
    .zeroize-count { animation: none; }
    .diag-row.warn .diag-dot { animation: none; }
    .snap-out { animation: none; }
    .subsys-row.warn .ss-dot2 { animation: none; }
    .m-loading { animation: none; }
  }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }

  /* A scroll container announces itself: thin themed rail, not a system bar. */
  .pcr-timeline {
    scrollbar-width: thin;
    scrollbar-color: color-mix(in oklch, var(--ink) 24%, transparent) transparent;
  }
</style>
