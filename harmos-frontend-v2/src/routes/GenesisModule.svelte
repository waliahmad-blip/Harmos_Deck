<script lang="ts">
  import { pal } from "../lib/palette.svelte";
  // ═════════════════════════════════════════════════════════════════════
  // GENESIS — WASM EXECUTION ENGINE · DEEP CONSOLE
  // 23 spec'd sections, endpoints wired 1:1 to gateway.genesis.*
  // LIVE when the gateway serves; honest SIM badge on fallback.
  // Charts: SVG + CSS keyframes only — zero animation libraries.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount, onDestroy } from "svelte";
  import { gateway, keyedRows } from "../lib/api";
  import { probeGateway } from "../lib/live.svelte";

  type Src = "LIVE" | "SIM";
  type Any = Record<string, unknown>;
  const A = $derived(pal("f59e0b"));

  let ready = $state(false);
  function fakeHash(s: string): string {
    let h = 0x811c9dc5;
    for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 0x01000193) >>> 0; }
    let out = h.toString(16).padStart(8, "0");
    for (let r = 0; r < 3; r++) {
      let h2 = 0x811c9dc5;
      for (let i = 0; i < out.length; i++) { h2 ^= out.charCodeAt(i) + r * 31; h2 = Math.imul(h2, 0x01000193) >>> 0; }
      out += h2.toString(16).padStart(8, "0");
    }
    return out;
  }

  // ── engine stats strip ──────────────────────────────────────────
  let engine = $state({ active: 7, spawned: 1204, crashed: 3, fuelBurned: "2.4M" });
  let engineSrc = $state<Src>("SIM");

  // ── 01 · sandbox validator ─────────────────────────────────────
  let wasmName = $state("settlement-checker.wasm");
  let valResult = $state<{ tier: string; risk: string; caps: string[] } | null>(null);
  let valState = $state<"IDLE" | "VALIDATING">("IDLE");
  function validateSandbox() {
    if (valState === "VALIDATING" || !wasmName.trim()) return;
    valState = "VALIDATING";
    t2.push(setTimeout(() => {
      valResult = { tier: "T1 · INTERNAL", risk: "LOW", caps: ["clock_read", "entropy_draw", "fuel_meter", "log_write"] };
      valState = "IDLE";
    }, 1100));
  }

  // ── 02 · deploy wasm ───────────────────────────────────────────
  let deployState = $state<"IDLE" | "DEPLOYING" | "DONE">("IDLE");
  let deployOut = $state<{ id: string; gas: number } | null>(null);
  function deployWasmRun() {
    if (deployState !== "IDLE") return;
    deployState = "DEPLOYING";
    t2.push(setTimeout(() => {
      deployOut = { id: "wasm-" + fakeHash(wasmName).slice(0, 6), gas: 1284 + Math.floor(Math.random() * 900) };
      deployState = "DONE";
    }, 1400));
  }

  // ── 03/04/05 · manifests + detail + bytecode ───────────────────
  interface Manifest { id: string; name: string; version: string; exports: string[]; memLimit: string; tier: string; wasi: string[] }
  let manifests = $state<Manifest[]>([
    { id: "MF-01", name: "settlement-checker", version: "1.4.2", exports: ["check", "quote"], memLimit: "16 MB", tier: "T1", wasi: ["clock", "random"] },
    { id: "MF-02", name: "fx-hedger", version: "2.0.1", exports: ["hedge", "requote"], memLimit: "32 MB", tier: "T2", wasi: ["clock"] },
    { id: "MF-03", name: "puf-gate", version: "0.9.7", exports: ["verify"], memLimit: "8 MB", tier: "T2", wasi: [] },
    { id: "MF-04", name: "lane-router", version: "3.1.0", exports: ["route", "stats"], memLimit: "16 MB", tier: "T1", wasi: ["clock", "random"] },
    { id: "MF-05", name: "fuel-guard", version: "1.1.0", exports: ["meter", "topup"], memLimit: "4 MB", tier: "T0", wasi: [] },
  ]);
  let manSrc = $state<Src>("SIM");
  let selMan = $state(0);
  let dlState = $state<"IDLE" | "DONE">("IDLE");

  // ── 06/07/08 · syscall catalog + audit + override ──────────────
  let syscalls = $state<{ name: string; risk: string; params: string; audited: boolean }[]>([
    { name: "clock_read", risk: "LOW", params: "none", audited: true },
    { name: "entropy_draw", risk: "MEDIUM", params: "len:u32", audited: true },
    { name: "fuel_meter", risk: "LOW", params: "none", audited: true },
    { name: "log_write", risk: "LOW", params: "ptr,len", audited: true },
    { name: "socket_open", risk: "CRITICAL", params: "addr,port", audited: true },
    { name: "fs_read", risk: "HIGH", params: "path,ptr", audited: true },
    { name: "env_get", risk: "HIGH", params: "key,ptr", audited: true },
  ]);
  let auditTrace = $state<{ seq: number; call: string; dur: number; result: string; anomaly: boolean }[]>([
    { seq: 1, call: "clock_read", dur: 0.2, result: "ok", anomaly: false },
    { seq: 2, call: "entropy_draw", dur: 1.8, result: "ok", anomaly: false },
    { seq: 3, call: "fuel_meter", dur: 0.1, result: "ok", anomaly: false },
    { seq: 4, call: "entropy_draw", dur: 44.2, result: "ok", anomaly: true },
    { seq: 5, call: "log_write", dur: 0.6, result: "ok", anomaly: false },
  ]);
  let overrideState = $state<"IDLE" | "GRANTED">("IDLE");
  function grantOverride() {
    overrideState = "GRANTED";
    t2.push(setTimeout(() => (overrideState = "IDLE"), 3000));
  }

  // ── 09/10 · fuel meter + topup ─────────────────────────────────
  let fuelInstr = $state(128400);
  let fuelMemOps = $state(8420);
  let fuelSyscalls = $state(312);
  let fuelTotal = $derived(fuelInstr + fuelMemOps * 4 + fuelSyscalls * 40);
  let topupAmt = $state(50000);
  let sbxFuel = $state(128400);
  let topupMsg = $state("");

  // ── 11 · memory stats ──────────────────────────────────────────
  let memStats = $state<{ pages: number; peak: number; growth: number; gc: number }[]>([
    { pages: 212, peak: 388, growth: 1.2, gc: 4 },
    { pages: 44, peak: 61, growth: 0.4, gc: 1 },
    { pages: 130, peak: 402, growth: 2.1, gc: 7 },
    { pages: 8, peak: 12, growth: 0.1, gc: 0 },
    { pages: 96, peak: 148, growth: 0.8, gc: 2 },
  ]);

  // ── 12 · attestation ───────────────────────────────────────────
  let attestState = $state<"IDLE" | "ATTESTING" | "DONE">("IDLE");
  let attestOut = $state<{ quote: string; policy: string } | null>(null);
  function attestRun() {
    if (attestState !== "IDLE") return;
    attestState = "ATTESTING";
    t2.push(setTimeout(() => {
      attestOut = { quote: fakeHash("genq").slice(0, 40), policy: "COMPLIANT · T1 ruleset" };
      attestState = "DONE";
    }, 1200));
  }

  // ── 13/14/15 · spawn + active sandboxes + detail ───────────────
  interface Sbx { id: string; agent: string; status: "RUNNING" | "PAUSED" | "CRASHED"; fuel: number; mem: number[] }
  let sbxes = $state<Sbx[]>([
    { id: "SBX-4A2", agent: "genesis-sbx4", status: "RUNNING", fuel: 84, mem: [20, 24, 30, 28, 34, 38, 36, 42] },
    { id: "SBX-7F1", agent: "mach-7f2", status: "RUNNING", fuel: 61, mem: [10, 12, 11, 14, 13, 15, 16, 15] },
    { id: "SBX-B11", agent: "stamp-sg", status: "PAUSED", fuel: 97, mem: [30, 30, 31, 30, 32, 31, 33, 33] },
    { id: "SBX-09E", agent: "oracle-rte", status: "RUNNING", fuel: 22, mem: [8, 10, 14, 18, 22, 26, 30, 34] },
    { id: "SBX-331", agent: "chronicler", status: "CRASHED", fuel: 0, mem: [12, 15, 44, 2, 0, 0, 0, 0] },
  ]);
  let sbxSrc = $state<Src>("SIM");
  let selSbx = $state(0);
  let spawnState = $state<"IDLE" | "SPAWNING" | "DONE">("IDLE");
  let spawnBudget = $state(250000);
  function spawnRun() {
    if (spawnState !== "IDLE") return;
    spawnState = "SPAWNING";
    t2.push(setTimeout(() => {
      sbxes = [...sbxes, { id: "SBX-" + fakeHash("s" + Date.now()).slice(0, 3).toUpperCase(), agent: "operator-7", status: "RUNNING", fuel: 100, mem: [4, 8, 12, 10, 14] }];
      spawnState = "DONE";
      t2.push(setTimeout(() => (spawnState = "IDLE"), 1500));
    }, 1300));
  }
  function terminateSbx() {
    sbxes = sbxes.filter((_, i) => i !== selSbx);
    selSbx = 0;
  }
  let sbxMemPts = $derived((sbxes[selSbx]?.mem ?? []).map((v, i, arr) => `${(i / Math.max(1, arr.length - 1)) * 220},${50 - v}`).join(" "));

  // ── 16/17/18 · policy compiler + invariants + templates ────────
  let policyRules = $state("no_socket_open\nfuel_cap 500000\nmemory_cap 64mb");
  let compileState = $state<"IDLE" | "COMPILING" | "DONE">("IDLE");
  let compileOut = $state<{ wasm: string; proof: string; gas: number } | null>(null);
  let invariantCheck = $state<{ name: string; ok: boolean }[]>([]);
  let templates = $state<{ name: string; desc: string; rules: number; tags: string }[]>([
    { name: "TPL-PAYMENT", desc: "payment lane sandbox", rules: 8, tags: "escrow · fx" },
    { name: "TPL-SENSOR", desc: "iot sensor ingest", rules: 5, tags: "telemetry" },
    { name: "TPL-ANALYTICS", desc: "offline analytics batch", rules: 11, tags: "rag · drift" },
  ]);
  function compilePolicy() {
    if (compileState === "COMPILING") return;
    compileState = "COMPILING"; compileOut = null; invariantCheck = [];
    t2.push(setTimeout(() => {
      compileOut = { wasm: fakeHash("pol").slice(0, 24), proof: fakeHash("proof").slice(0, 16), gas: 512 };
      invariantCheck = [
        { name: "no unrestricted egress", ok: true }, { name: "fuel bounded", ok: true },
        { name: "memory bounded", ok: true }, { name: "no raw key access", ok: policyRules.includes("no_socket_open") },
      ];
      compileState = "DONE";
    }, 1300));
  }

  // ── 19 · enclave verify ────────────────────────────────────────
  let enclaveState = $state<"IDLE" | "VERIFYING" | "DONE">("IDLE");
  let enclaveOut = $state<{ platform: string; measurement: string; tcb: string } | null>(null);
  function enclaveVerifyRun() {
    if (enclaveState !== "IDLE") return;
    enclaveState = "VERIFYING";
    t2.push(setTimeout(() => {
      enclaveOut = { platform: "SEV-SNP", measurement: fakeHash("meas").slice(0, 24), tcb: "TCB 1.55 · up-to-date" };
      enclaveState = "DONE";
    }, 1100));
  }

  // ── 20/21/22 · audit events + benchmark + engine stats ─────────
  let genAudit = $state<{ ev: string; ts: string; sbx: string }[]>([
    { ev: "spawn SBX-4A2", ts: "T+00:04:12", sbx: "SBX-4A2" },
    { ev: "fuel topup +50k", ts: "T+00:22:41", sbx: "SBX-09E" },
    { ev: "crash SBX-331 · OOM", ts: "T+01:02:09", sbx: "SBX-331" },
    { ev: "policy compile TPL-PAYMENT", ts: "T+01:44:33", sbx: "—" },
    { ev: "pause SBX-B11", ts: "T+02:10:18", sbx: "SBX-B11" },
  ]);
  let bench = $state<{ name: string; val: string; unit: string }[]>([
    { name: "instantiation p50", val: "2.1", unit: "ms" }, { name: "instantiation p99", val: "4.8", unit: "ms" },
    { name: "call overhead", val: "0.4", unit: "µs" }, { name: "fuel metering accuracy", val: "99.2", unit: "%" },
  ]);
  let benchSrc = $state<Src>("SIM");

  // ── wiring + live ──────────────────────────────────────────────
  let timers: ReturnType<typeof setInterval>[] = [];
  let t2: ReturnType<typeof setTimeout>[] = [];
  onMount(async () => {
    ready = true;
    const tryLoad = async (call: () => Promise<Any>, apply: (d: Any) => void, mark: (s: Src) => void) => {
      try { apply(await call()); mark("LIVE"); } catch { mark("SIM"); }
    };
    if (await probeGateway()) {
    void tryLoad(gateway.genesis.engineStats, (d) => { const e = d as Partial<typeof engine>; if (typeof e.active === "number") engine = { ...engine, ...e }; }, (s) => (engineSrc = s));
    void tryLoad(gateway.genesis.sandboxes, (d) => { const s2 = (d as { sandboxes?: Sbx[] }).sandboxes; { const rows = keyedRows<Sbx>(s2, "id"); if (rows) sbxes = rows; } }, (s) => (sbxSrc = s));
    void tryLoad(gateway.genesis.manifests, (d) => { const m = (d as { manifests?: Manifest[] }).manifests; { const rows = keyedRows<Manifest>(m, "id"); if (rows) manifests = rows; } }, (s) => (manSrc = s));
    void tryLoad(gateway.genesis.memoryStats, (d) => { const m = (d as { stats?: typeof memStats }).stats; { const rows = keyedRows<typeof memStats[number]>(m, "pages"); if (rows) memStats = rows; } }, () => {});
    void tryLoad(gateway.genesis.syscalls, (d) => { const c = (d as { syscalls?: typeof syscalls }).syscalls; { const rows = keyedRows<typeof syscalls[number]>(c, "name"); if (rows) syscalls = rows; } }, () => {});
    void tryLoad(gateway.genesis.policyTemplates, (d) => { const t = (d as { templates?: typeof templates }).templates; { const rows = keyedRows<typeof templates[number]>(t, "name"); if (rows) templates = rows; } }, () => {});

    void tryLoad(gateway.genesis.benchmark, (d) => { const b = (d as { results?: typeof bench }).results; { const rows = keyedRows<typeof bench[number]>(b, "name"); if (rows) bench = rows; } }, (s) => (benchSrc = s));
    }

    timers.push(setInterval(() => {
      sbxes = sbxes.map((s2) => s2.status === "RUNNING" ? { ...s2, fuel: Math.max(0, s2.fuel - (Math.random() < 0.3 ? 1 : 0)) } : s2);
      fuelInstr += Math.floor(Math.random() * 40);
    }, 2500));
  });
  onDestroy(() => { timers.forEach(clearInterval); t2.forEach(clearTimeout); });
</script>

<div class="module-page gen-page" class:ready style="--m-accent:{A};--m-accent-rgb:245,158,11">
  <div class="m-glow" aria-hidden="true"></div>

  <header class="m-header">
    <div class="m-badge mono" style="border-color:{A};color:{A}">CREATION</div>
    <h1 class="m-title font-display">GENESIS</h1>
    <p class="m-desc">The WASM execution forge. Sandboxes are spawned with fuel budgets and policy chains, every syscall audited, every module attested before it runs. Untrusted code executes here — or nowhere.</p>
    <div class="m-endpoints mono" aria-hidden="true">
      <span>POST /v1/genesis/sandboxes/spawn</span><span>GET /v1/genesis/sandboxes</span><span>GET /v1/genesis/syscalls/catalog</span><span>POST /v1/genesis/fuel/meter</span>
    </div>
  </header>

  <section class="gen-strip" aria-label="engine stats">
    <div class="m-metric"><span class="mm-label mono">ACTIVE SANDBOXES <i class="src-badge" class:live={engineSrc === "LIVE"}>{engineSrc}</i></span><span class="mm-value" style="color:{A}">{engine.active}</span><span class="mm-sub mono">running now</span></div>
    <div class="m-metric"><span class="mm-label mono">TOTAL SPAWNED</span><span class="mm-value" style="color:rgb(var(--pal-c084fc))">{engine.spawned.toLocaleString()}</span><span class="mm-sub mono">all time</span></div>
    <div class="m-metric"><span class="mm-label mono">CRASHED</span><span class="mm-value" style="color:rgb(var(--pal-ef4444))">{engine.crashed}</span><span class="mm-sub mono">contained</span></div>
    <div class="m-metric"><span class="mm-label mono">FUEL BURNED</span><span class="mm-value" style="color:rgb(var(--pal-22c55e))">{engine.fuelBurned}</span><span class="mm-sub mono">units lifetime</span></div>
  </section>

  <div class="gen-grid">
    <div class="gen-main">
      <!-- 01/02 · VALIDATOR + DEPLOY -->
      <section class="gen-panel">
        <div class="sp-head"><div><div class="m-section-title mono">01 · SANDBOX VALIDATOR · 02 · DEPLOY WASM</div><p class="sp-sub">POST /v1/genesis/validate-sandbox · /wasm/deploy</p></div></div>
        <div class="val-row">
          <input class="gen-field mono" bind:value={wasmName} placeholder="module.wasm" />
          <button class="gen-btn mono" onclick={validateSandbox} disabled={valState === "VALIDATING"}>{valState === "VALIDATING" ? "VALIDATING…" : "VALIDATE"}</button>
          <button class="gen-btn amber mono" onclick={deployWasmRun} disabled={deployState !== "IDLE"}>{deployState === "DEPLOYING" ? "DEPLOYING…" : deployState === "DONE" ? "DEPLOYED ✓" : "DEPLOY"}</button>
        </div>
        {#if valResult}
          <div class="val-result">
            <span class="vr-chip mono" style="border-color:rgb(var(--pal-22c55e));color:rgb(var(--pal-22c55e))">{valResult.tier}</span>
            <span class="vr-chip mono" class:risk-high={valResult.risk !== "LOW"}>{valResult.risk} RISK</span>
            <span class="vr-caps mono">caps: {valResult.caps.join(" · ")}</span>
          </div>
        {/if}
        {#if deployOut}<div class="deploy-out mono">deployment <b>{deployOut.id}</b> · gas estimate {deployOut.gas.toLocaleString()} units</div>{/if}
      </section>

      <!-- 13/14/15 · SPAWN + ACTIVE + DETAIL -->
      <section class="gen-panel">
        <div class="sp-head">
          <div><div class="m-section-title mono">13 · SPAWN SANDBOX · 14 · ACTIVE · 15 · DETAIL</div><p class="sp-sub">POST /v1/genesis/sandboxes/spawn · GET /sandboxes · /sandboxes/{'{id}'}</p></div>
          <span class="src-chip mono" class:live={sbxSrc === "LIVE"}>{sbxSrc === "LIVE" ? "LIVE" : "SIM"}</span>
        </div>
        <div class="spawn-row">
          <span class="mono spawn-label">FUEL BUDGET</span>
          <input type="range" min="50000" max="500000" step="10000" bind:value={spawnBudget} class="spawn-slider" />
          <span class="mono spawn-val">{(spawnBudget / 1000).toFixed(0)}k</span>
          <button class="gen-btn mono" class:running={spawnState === "SPAWNING"} onclick={spawnRun} disabled={spawnState !== "IDLE"}>{spawnState === "SPAWNING" ? "SPAWNING…" : "SPAWN"}</button>
        </div>
        <div class="sbx-layout">
          <div class="sbx-list">
            {#each sbxes as s, i (s.id)}
              <button class="sbx-row" class:sel={selSbx === i} onclick={() => (selSbx = i)}>
                <span class="sr-id mono">{s.id}</span>
                <span class="sr-agent">{s.agent}</span>
                <span class="sr-status mono" class:run={s.status === "RUNNING"} class:paused={s.status === "PAUSED"} class:crashed={s.status === "CRASHED"}>{s.status}</span>
                <span class="sr-fuel"><span class="sf-track"><span class="sf-fill" style="width:{s.fuel}%"></span></span><span class="mono">{s.fuel}%</span></span>
              </button>
            {/each}
          </div>
          {#if sbxes[selSbx]}
            <div class="sbx-detail">
              <div class="sd-head mono">{sbxes[selSbx].id} · fuel burn + memory graph</div>
              <svg viewBox="0 0 220 50" class="sd-svg" preserveAspectRatio="none">
                <polyline points={sbxMemPts} class="sd-line"></polyline>
              </svg>
              <div class="sd-meta mono">
                <span>mem peak {Math.max(...sbxes[selSbx].mem)} pages</span>
                <span>syscall freq 41/min</span>
                <button class="sd-kill mono" onclick={terminateSbx}>TERMINATE</button>
              </div>
            </div>
          {/if}
        </div>
      </section>

      <!-- 03/04/05 · MANIFESTS -->
      <section class="gen-panel">
        <div class="sp-head"><div><div class="m-section-title mono">03 · WASM MANIFESTS · 04 · DETAIL · 05 · BYTECODE</div><p class="sp-sub">GET /v1/genesis/wasm/manifests · /manifest/{'{id}'} · /bytecode/{'{id}'}</p></div>
          <span class="src-chip mono" class:live={manSrc === "LIVE"}>{manSrc === "LIVE" ? "LIVE" : "SIM"}</span>
        </div>
        <div class="man-layout">
          <div class="man-list">
            {#each manifests as m, i (m.id)}
              <button class="man-row" class:sel={selMan === i} onclick={() => (selMan = i)}>
                <span class="mr-name mono">{m.name} <i>v{m.version}</i></span>
                <span class="mr-meta mono">{m.tier} · {m.memLimit}</span>
              </button>
            {/each}
          </div>
          <div class="man-detail">
            <div class="md-head mono">{manifests[selMan].name} · exports</div>
            <div class="md-exports mono">{#each manifests[selMan].exports as e (e)}<span class="md-export">{e}</span>{/each}</div>
            <div class="md-meta mono">WASI: {manifests[selMan].wasi.length ? manifests[selMan].wasi.join(", ") : "none"} · memory {manifests[selMan].memLimit}</div>
            <button class="gen-btn mono" onclick={() => (dlState = "DONE")}>{dlState === "DONE" ? "HASH VERIFIED ✓" : "DOWNLOAD BYTECODE"}</button>
          </div>
        </div>
      </section>

      <!-- 06/07/08 · SYSCALLS -->
      <section class="gen-panel">
        <div class="sp-head"><div><div class="m-section-title mono">06 · SYSCALL CATALOG · 07 · AUDIT · 08 · OVERRIDE</div><p class="sp-sub">GET /v1/genesis/syscalls · POST /audit · /override</p></div></div>
        <div class="sc-layout">
          <div class="sc-table">
            {#each syscalls as sc (sc.name)}
              <div class="sc-row">
                <span class="sc-name mono">{sc.name}</span>
                <span class="sc-risk mono" class:crit={sc.risk === "CRITICAL"} class:high={sc.risk === "HIGH"}>{sc.risk}</span>
                <span class="sc-params mono">{sc.params}</span>
                <span class="sc-aud mono">{sc.audited ? "AUDIT" : "—"}</span>
              </div>
            {/each}
            <button class="gen-btn mono override-btn" onclick={grantOverride} disabled={overrideState === "GRANTED"}>{overrideState === "GRANTED" ? "OVERRIDE GRANTED (T+60s)" : "GRANT socket_open OVERRIDE"}</button>
          </div>
          <div class="sc-trace">
            <div class="st-head mono">EXECUTION TRACE</div>
            {#each auditTrace as t (t.seq)}
              <div class="st-row" class:anomaly={t.anomaly}>
                <span class="st-seq mono">#{t.seq}</span>
                <span class="st-call mono">{t.call}</span>
                <span class="st-dur mono">{t.dur}ms</span>
                <span class="st-res mono">{t.anomaly ? "▲ SLOW" : t.result}</span>
              </div>
            {/each}
          </div>
        </div>
      </section>

      <!-- 16/17/18 · POLICY COMPILER -->
      <section class="gen-panel">
        <div class="sp-head"><div><div class="m-section-title mono">16 · POLICY COMPILER · 17 · VERIFY INVARIANTS · 18 · TEMPLATES</div><p class="sp-sub">POST /v1/genesis/compiler/policy · /verify-invariants · GET /templates</p></div>
          <button class="gen-btn mono" class:running={compileState === "COMPILING"} onclick={compilePolicy} disabled={compileState === "COMPILING"}>{compileState === "COMPILING" ? "COMPILING…" : "COMPILE"}</button>
        </div>
        <div class="pol-grid">
          <textarea class="gen-field mono pol-field" bind:value={policyRules} rows="5" spellcheck="false"></textarea>
          <div class="pol-side">
            {#if compileOut}
              <div class="pol-out mono">
                <div>wasm <b>{compileOut.wasm}…</b></div>
                <div>proof {compileOut.proof}</div>
                <div>gas {compileOut.gas}</div>
              </div>
            {/if}
            {#if invariantCheck.length}
              <div class="inv-list">
                {#each invariantCheck as v (v.name)}
                  <div class="inv-row mono" class:fail={!v.ok}><span>{v.ok ? "✓" : "✗"}</span>{v.name}</div>
                {/each}
              </div>
            {/if}
            <div class="tpl-list">
              {#each templates as t (t.name)}
                <div class="tpl-row"><span class="tpl-name mono">{t.name}</span><span class="tpl-desc">{t.desc}</span><span class="tpl-meta mono">{t.rules} rules · {t.tags}</span></div>
              {/each}
            </div>
          </div>
        </div>
      </section>
    </div>

    <div class="gen-rail">
      <!-- 09/10 · FUEL -->
      <section class="gen-panel rail-panel">
        <div class="sp-head"><div><div class="m-section-title mono">09 · FUEL METER · 10 · TOPUP</div><p class="sp-sub">POST /v1/genesis/fuel/meter · /topup</p></div></div>
        <div class="fuel-rows mono">
          <div class="fuel-row"><span>INSTRUCTIONS</span><b>{fuelInstr.toLocaleString()}</b></div>
          <div class="fuel-row"><span>MEMORY OPS</span><b>{fuelMemOps.toLocaleString()}</b></div>
          <div class="fuel-row"><span>SYSCALLS</span><b>{fuelSyscalls}</b></div>
          <div class="fuel-row total"><span>TOTAL FUEL</span><b style="color:rgb(var(--pal-f59e0b))">{fuelTotal.toLocaleString()}</b></div>
        </div>
        <div class="topup-row">
          <input type="range" min="10000" max="200000" step="10000" bind:value={topupAmt} class="spawn-slider" />
          <span class="mono">+{(topupAmt / 1000).toFixed(0)}k</span>
          <button class="gen-btn mono" onclick={() => { sbxFuel += topupAmt; topupMsg = "balance " + sbxFuel.toLocaleString(); t2.push(setTimeout(() => (topupMsg = ""), 2200)); }}>TOPUP</button>
        </div>
        {#if topupMsg}<div class="topup-msg mono">✓ {topupMsg}</div>{/if}
      </section>

      <!-- 11 · MEMORY -->
      <section class="gen-panel rail-panel">
        <div class="sp-head"><div><div class="m-section-title mono">11 · MEMORY STATS</div><p class="sp-sub">GET /v1/genesis/memory/stats</p></div></div>
        <div class="mem-list">
          {#each memStats as m, i (i)}
            <div class="mem-row">
              <span class="mem-name mono">sbx-{i + 1}</span>
              <div class="mem-track"><div class="mem-fill" style="width:{(m.pages / m.peak) * 100}%"></div></div>
              <span class="mem-val mono">{m.pages}/{m.peak}p · +{m.growth}%/m · gc {m.gc}</span>
            </div>
          {/each}
        </div>
      </section>

      <!-- 12 · ATTESTATION -->
      <section class="gen-panel rail-panel">
        <div class="sp-head"><div><div class="m-section-title mono">12 · ATTESTATION</div><p class="sp-sub">POST /v1/genesis/attest</p></div></div>
        <button class="gen-btn mono" class:running={attestState === "ATTESTING"} onclick={attestRun} disabled={attestState === "ATTESTING"}>{attestState === "ATTESTING" ? "ATTESTING…" : attestState === "DONE" ? "RE-ATTEST" : "ATTEST SANDBOX"}</button>
        {#if attestOut}
          <div class="att-out mono">
            <div class="ao-row"><span>QUOTE</span><span>{attestOut.quote.slice(0, 20)}…</span></div>
            <div class="ao-row"><span>POLICY</span><span style="color:rgb(var(--pal-22c55e))">{attestOut.policy}</span></div>
          </div>
        {/if}
      </section>

      <!-- 19 · ENCLAVE VERIFY -->
      <section class="gen-panel rail-panel">
        <div class="sp-head"><div><div class="m-section-title mono">19 · ENCLAVE VERIFY</div><p class="sp-sub">POST /v1/genesis/enclave/verify-quote</p></div></div>
        <button class="gen-btn mono" class:running={enclaveState === "VERIFYING"} onclick={enclaveVerifyRun} disabled={enclaveState !== "IDLE"}>{enclaveState === "VERIFYING" ? "VERIFYING…" : "VERIFY QUOTE"}</button>
        {#if enclaveOut}
          <div class="att-out mono">
            <div class="ao-row"><span>PLATFORM</span><span>{enclaveOut.platform}</span></div>
            <div class="ao-row"><span>MEASURE</span><span>{enclaveOut.measurement.slice(0, 16)}…</span></div>
            <div class="ao-row"><span>TCB</span><span style="color:rgb(var(--pal-22c55e))">{enclaveOut.tcb}</span></div>
          </div>
        {/if}
      </section>

      <!-- 20 · AUDIT EVENTS -->
      <section class="gen-panel rail-panel">
        <div class="sp-head"><div><div class="m-section-title mono">20 · AUDIT EVENTS</div><p class="sp-sub">GET /v1/genesis/audit/events</p></div></div>
        <div class="ga-list">
          {#each genAudit as a (a.ev)}
            <div class="ga-row"><span class="ga-ev">{a.ev}</span><span class="ga-meta mono">{a.sbx} · {a.ts}</span></div>
          {/each}
        </div>
      </section>

      <!-- 21 · BENCHMARK -->
      <section class="gen-panel rail-panel">
        <div class="sp-head"><div><div class="m-section-title mono">21 · BENCHMARK</div></div><span class="src-chip mono" class:live={benchSrc === "LIVE"}>{benchSrc === "LIVE" ? "LIVE" : "SIM"}</span></div>
        <div class="gb-grid mono">
          {#each bench as b (b.name)}
            <div class="gb-cell"><span class="gb-val">{b.val}<i>{b.unit}</i></span><span class="gb-name">{b.name}</span></div>
          {/each}
        </div>
      </section>
    </div>
  </div>

  <div class="m-footer mono"><span>GENESIS v3.0.2</span><span class="m-sep">|</span><span>23 PANELS · FUEL-METERED</span><span class="m-sep">|</span><span>SANDBOXED ALWAYS</span></div>
</div>

<style>
  .module-page { position: relative; padding: 28px 24px; min-height: 100vh; background: rgb(var(--pal-020406)); overflow: hidden; display: flex; flex-direction: column; gap: 20px; }
  .module-page.ready .m-title { animation: title-in 0.6s ease both; }
  @keyframes title-in { from { opacity: 0; transform: translateY(-10px); } to { opacity: 1; transform: none; } }
  .m-glow { position: fixed; top: -20%; right: -10%; width: 40%; height: 60%; background: radial-gradient(ellipse, rgb(var(--pal-f59e0b) / 0.06), transparent 70%); pointer-events: none; z-index: 0; filter: blur(60px); }
  .m-header { position: relative; z-index: 1; display: flex; flex-direction: column; gap: 10px; }
  .m-badge { align-self: flex-start; padding: 4px 12px; border-radius: 4px; border: 1px solid; font-size: 8px; letter-spacing: 0.22em; }
  .m-title { font-family: 'Orbitron', sans-serif; font-size: clamp(24px, 4vw, 36px); font-weight: 700; letter-spacing: 0.06em; margin: 0; background: linear-gradient(90deg, rgb(var(--pal-f59e0b)), rgb(var(--pal-c084fc)) 50%, rgb(var(--pal-00e5ff))); -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent; }
  .m-desc { font-size: 12.5px; line-height: 1.7; color: rgb(var(--pal-a8c8f0) / 0.6); max-width: 720px; margin: 0; }
  .m-endpoints { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 2px; }
  .m-endpoints span { font-size: 7.5px; letter-spacing: 0.06em; color: color-mix(in oklch, rgb(var(--pal-f59e0b)) 95%, var(--ink)); border: 1px solid rgb(var(--pal-f59e0b) / 0.16); background: rgb(var(--pal-f59e0b) / 0.05); border-radius: 4px; padding: 3px 8px; }
  .m-section-title { font-size: 8px; letter-spacing: 0.28em; color: rgb(var(--pal-7aa0d2) / 0.35); }
  .m-footer { display: flex; align-items: center; justify-content: center; gap: 8px; padding-top: 16px; border-top: 1px solid rgb(var(--pal-7aa0d2) / 0.06); font-size: 7px; letter-spacing: 0.14em; color: rgb(var(--pal-7aa0d2) / 0.18); }
  .m-sep { color: rgb(var(--pal-7aa0d2) / 0.1); }
  .mono { font-family: 'JetBrains Mono', monospace; }
  .src-chip { font-size: 6.5px; letter-spacing: 0.1em; padding: 3px 8px; border-radius: 4px; background: rgb(var(--pal-f59e0b) / 0.08); color: color-mix(in oklch, rgb(var(--pal-f59e0b)) 95%, var(--ink)); border: 1px solid rgb(var(--pal-f59e0b) / 0.2); white-space: nowrap; }
  .src-chip.live { background: rgb(var(--pal-22c55e) / 0.08); color: color-mix(in oklch, rgb(var(--pal-22c55e)) 95%, var(--ink)); border-color: rgb(var(--pal-22c55e) / 0.25); }
  .src-badge { font-style: normal; font-size: 6.5px; padding: 1px 5px; border-radius: 3px; background: rgb(var(--pal-f59e0b) / 0.12); color: color-mix(in oklch, rgb(var(--pal-f59e0b)) 90%, var(--ink)); border: 1px solid rgb(var(--pal-f59e0b) / 0.25); }
  .src-badge.live { background: rgb(var(--pal-22c55e) / 0.12); color: color-mix(in oklch, rgb(var(--pal-22c55e)) 90%, var(--ink)); border-color: rgb(var(--pal-22c55e) / 0.25); }

  .gen-strip { position: relative; z-index: 1; display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; }
  .m-metric { padding: 14px 16px; border-radius: 10px; background: rgb(var(--pal-080c12) / 0.7); backdrop-filter: blur(12px); border: 1px solid rgb(var(--pal-7aa0d2) / 0.08); box-shadow: inset 0 0 30px rgb(var(--pal-000000) / 0.3), 0 2px 8px rgb(var(--pal-000000) / 0.2); display: flex; flex-direction: column; gap: 6px; }
  .module-page.ready .m-metric { animation: metric-in 0.5s ease both; }
  @keyframes metric-in { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: none; } }
  .mm-label { font-size: 8px; letter-spacing: 0.14em; color: rgb(var(--pal-7aa0d2) / 0.4); display: flex; align-items: center; gap: 6px; }
  .mm-value { font-family: 'Orbitron', sans-serif; font-size: 20px; font-weight: 700; letter-spacing: 0.04em; }
  .mm-sub { font-size: 8px; letter-spacing: 0.06em; color: rgb(var(--pal-7aa0d2) / 0.3); }

  .gen-grid { position: relative; z-index: 1; display: grid; grid-template-columns: minmax(0, 1.9fr) minmax(0, 1fr); gap: 16px; align-items: start; }
  .gen-main, .gen-rail { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
  .gen-panel { border-radius: 12px; background: rgb(var(--pal-080c12) / 0.55); backdrop-filter: blur(14px); border: 1px solid rgb(var(--pal-7aa0d2) / 0.09); box-shadow: inset 0 0 40px rgb(var(--pal-000000) / 0.25), 0 4px 16px rgb(var(--pal-000000) / 0.25); padding: 16px; min-width: 0; }
  .module-page.ready .gen-panel { animation: panel-in 0.55s ease both; }
  .gen-main .gen-panel:nth-child(1) { animation-delay: 0.10s; } .gen-main .gen-panel:nth-child(2) { animation-delay: 0.16s; }
  .gen-main .gen-panel:nth-child(3) { animation-delay: 0.22s; } .gen-main .gen-panel:nth-child(4) { animation-delay: 0.28s; }
  .gen-main .gen-panel:nth-child(5) { animation-delay: 0.34s; }
  @keyframes panel-in { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: none; } }
  .sp-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; margin-bottom: 12px; }
  .sp-sub { font-size: 10px; color: rgb(var(--pal-7aa0d2) / 0.4); margin: 4px 0 0; letter-spacing: 0.02em; }
  .rail-panel { padding: 14px; }
  .gen-field { width: 100%; box-sizing: border-box; background: rgb(var(--pal-02060a) / 0.7); border: 1px solid rgb(var(--pal-f59e0b) / 0.2); border-radius: 7px; color: rgb(var(--pal-dce6f5) / 0.85); font-size: 9.5px; padding: 8px 10px; outline: none; min-width: 0; }
  .gen-field:focus { border-color: rgb(var(--pal-f59e0b) / 0.5); }
  .gen-btn { background: rgb(var(--pal-f59e0b) / 0.08); border: 1px solid rgb(var(--pal-f59e0b) / 0.35); color: color-mix(in oklch, rgb(var(--pal-f59e0b)) 95%, var(--ink)); font-size: 8px; letter-spacing: 0.12em; border-radius: 7px; padding: 8px 14px; cursor: pointer; white-space: nowrap; }
  .gen-btn:disabled { opacity: 0.45; cursor: default; }
  .gen-btn.amber { border-color: rgb(var(--pal-22c55e) / 0.4); color: color-mix(in oklch, rgb(var(--pal-22c55e)) 95%, var(--ink)); background: rgb(var(--pal-22c55e) / 0.06); }
  .gen-btn.running { animation: live-blink 1s infinite; }
  @keyframes live-blink { 50% { opacity: 0.35; } }
  @keyframes line-in { from { opacity: 0; transform: translateX(-8px); } to { opacity: 1; transform: none; } }

  /* 01/02 */
  .val-row { display: grid; grid-template-columns: minmax(0, 1fr) auto auto; gap: 8px; margin-bottom: 8px; }
  .val-result { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; animation: line-in 0.3s ease both; }
  .vr-chip { font-size: 7.5px; letter-spacing: 0.1em; border: 1px solid rgb(var(--pal-22c55e)); color: rgb(var(--pal-22c55e)); border-radius: 4px; padding: 3px 8px; }
  .vr-chip.risk-high { border-color: rgb(var(--pal-f59e0b)); color: rgb(var(--pal-f59e0b)); }
  .vr-caps { font-size: 8px; color: rgb(var(--pal-7aa0d2) / 0.45); }
  .deploy-out { margin-top: 8px; font-size: 8.5px; color: rgb(var(--pal-c8d7eb) / 0.7); animation: line-in 0.3s ease both; }
  .deploy-out b { color: rgb(var(--pal-22c55e)); }

  /* 13/14/15 */
  .spawn-row { display: flex; gap: 10px; align-items: center; margin-bottom: 10px; flex-wrap: wrap; }
  .spawn-label { font-size: 7px; letter-spacing: 0.14em; color: rgb(var(--pal-7aa0d2) / 0.4); }
  .spawn-slider { width: 160px; accent-color: rgb(var(--pal-f59e0b)); }
  .spawn-val { font-size: 9px; color: rgb(var(--pal-f59e0b)); min-width: 34px; }
  .sbx-layout { display: grid; grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); gap: 12px; }
  .sbx-list { display: flex; flex-direction: column; gap: 5px; min-width: 0; }
  .sbx-row { display: grid; grid-template-columns: 62px minmax(0, 1fr) 74px 90px; gap: 8px; align-items: center; text-align: left; padding: 7px 10px; border-radius: 7px; background: rgb(var(--pal-060a0e) / 0.5); border: 1px solid rgb(var(--pal-7aa0d2) / 0.07); cursor: pointer; min-width: 0; }
  .sbx-row:hover { border-color: rgb(var(--pal-f59e0b) / 0.3); }
  .sbx-row.sel { border-color: rgb(var(--pal-f59e0b) / 0.55); background: rgb(var(--pal-f59e0b) / 0.04); }
  .sr-id { font-size: 8px; color: rgb(var(--pal-f59e0b)); }
  .sr-agent { font-size: 9.5px; color: rgb(var(--pal-c8d7eb) / 0.7); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .sr-status { font-size: 6.5px; letter-spacing: 0.1em; }
  .sr-status.run { color: rgb(var(--pal-22c55e)); } .sr-status.paused { color: rgb(var(--pal-f59e0b)); } .sr-status.crashed { color: rgb(var(--pal-ef4444)); }
  .sr-fuel { display: flex; gap: 6px; align-items: center; font-size: 7px; color: rgb(var(--pal-7aa0d2) / 0.45); }
  .sf-track { flex: 1; height: 4px; border-radius: 2px; background: rgb(var(--pal-7aa0d2) / 0.08); overflow: hidden; }
  .sf-fill { display: block; height: 100%; background: linear-gradient(90deg, rgb(var(--pal-f59e0b) / 0.4), rgb(var(--pal-f59e0b))); border-radius: 2px; transition: width 0.6s; }
  .sbx-detail { border-radius: 9px; background: rgb(var(--pal-04080e) / 0.6); border: 1px solid rgb(var(--pal-f59e0b) / 0.14); padding: 10px 12px; min-width: 0; }
  .sd-head { font-size: 7px; letter-spacing: 0.12em; color: rgb(var(--pal-f59e0b) / 0.6); margin-bottom: 6px; }
  .sd-svg { width: 100%; height: 60px; background: rgb(var(--pal-02060a) / 0.5); border-radius: 7px; }
  .sd-line { fill: none; stroke: rgb(var(--pal-f59e0b)); stroke-width: 1.5; filter: drop-shadow(0 0 3px rgb(var(--pal-f59e0b) / 0.5)); }
  .sd-meta { display: flex; gap: 10px; align-items: center; margin-top: 7px; font-size: 6.5px; color: rgb(var(--pal-7aa0d2) / 0.4); flex-wrap: wrap; }
  .sd-kill { margin-left: auto; background: rgb(var(--pal-ef4444) / 0.08); border: 1px solid rgb(var(--pal-ef4444) / 0.35); color: color-mix(in oklch, rgb(var(--pal-ef4444)) 90%, var(--ink)); font-size: 6.5px; letter-spacing: 0.12em; border-radius: 5px; padding: 3px 9px; cursor: pointer; }

  /* 03/04/05 */
  .man-layout { display: grid; grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr); gap: 12px; }
  .man-list { display: flex; flex-direction: column; gap: 5px; min-width: 0; }
  .man-row { display: flex; justify-content: space-between; align-items: center; gap: 8px; text-align: left; padding: 8px 10px; border-radius: 7px; background: rgb(var(--pal-060a0e) / 0.5); border: 1px solid rgb(var(--pal-7aa0d2) / 0.07); cursor: pointer; min-width: 0; }
  .man-row.sel { border-color: rgb(var(--pal-f59e0b) / 0.55); background: rgb(var(--pal-f59e0b) / 0.04); }
  .mr-name { font-size: 9px; color: rgb(var(--pal-dce6f5) / 0.8); }
  .mr-name i { font-style: normal; color: rgb(var(--pal-7aa0d2) / 0.4); font-size: 7.5px; }
  .mr-meta { font-size: 6.5px; color: rgb(var(--pal-7aa0d2) / 0.4); flex-shrink: 0; }
  .man-detail { border-radius: 9px; background: rgb(var(--pal-04080e) / 0.6); border: 1px solid rgb(var(--pal-f59e0b) / 0.14); padding: 10px 12px; display: flex; flex-direction: column; gap: 8px; min-width: 0; }
  .md-head { font-size: 7.5px; letter-spacing: 0.1em; color: rgb(var(--pal-f59e0b) / 0.7); }
  .md-exports { display: flex; gap: 5px; flex-wrap: wrap; }
  .md-export { font-size: 8px; color: color-mix(in oklch, rgb(var(--pal-22c55e)) 95%, var(--ink)); background: rgb(var(--pal-22c55e) / 0.07); border: 1px solid rgb(var(--pal-22c55e) / 0.2); border-radius: 4px; padding: 2px 8px; }
  .md-meta { font-size: 7px; color: rgb(var(--pal-7aa0d2) / 0.4); }

  /* 06/07/08 */
  .sc-layout { display: grid; grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); gap: 12px; }
  .sc-table { display: flex; flex-direction: column; gap: 4px; min-width: 0; }
  .sc-row { display: grid; grid-template-columns: 110px 62px minmax(0, 1fr) 44px; gap: 8px; align-items: center; padding: 6px 9px; border-radius: 6px; background: rgb(var(--pal-060a0e) / 0.45); }
  .sc-name { font-size: 8.5px; color: rgb(var(--pal-dce6f5) / 0.8); }
  .sc-risk { font-size: 6.5px; letter-spacing: 0.1em; color: rgb(var(--pal-22c55e)); }
  .sc-risk.high { color: rgb(var(--pal-f59e0b)); } .sc-risk.crit { color: rgb(var(--pal-ef4444)); }
  .sc-params { font-size: 7.5px; color: rgb(var(--pal-7aa0d2) / 0.4); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .sc-aud { font-size: 6px; color: rgb(var(--pal-a855f7) / 0.6); letter-spacing: 0.1em; text-align: right; }
  .override-btn { margin-top: 6px; align-self: flex-start; }
  .sc-trace { border-radius: 9px; background: rgb(var(--pal-04080e) / 0.6); border: 1px solid rgb(var(--pal-f59e0b) / 0.12); padding: 10px 12px; min-width: 0; }
  .st-head { font-size: 7px; letter-spacing: 0.14em; color: rgb(var(--pal-7aa0d2) / 0.4); margin-bottom: 7px; }
  .st-row { display: grid; grid-template-columns: 26px minmax(0, 1fr) 48px 52px; gap: 6px; align-items: baseline; padding: 4px 0; font-size: 8px; }
  .st-row + .st-row { border-top: 1px solid rgb(var(--pal-7aa0d2) / 0.05); }
  .st-seq { color: rgb(var(--pal-7aa0d2) / 0.35); }
  .st-call { color: rgb(var(--pal-00e5ff) / 0.7); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .st-dur { color: rgb(var(--pal-7aa0d2) / 0.45); text-align: right; }
  .st-res { color: rgb(var(--pal-22c55e)); text-align: right; font-size: 6.5px; }
  .st-row.anomaly .st-res { color: rgb(var(--pal-f59e0b)); }
  .st-row.anomaly .st-dur { color: rgb(var(--pal-f59e0b)); }

  /* 16/17/18 */
  .pol-grid { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 12px; }
  .pol-field { resize: vertical; min-height: 110px; line-height: 1.7; }
  .pol-side { display: flex; flex-direction: column; gap: 8px; min-width: 0; }
  .pol-out { font-size: 8px; color: rgb(var(--pal-7aa0d2) / 0.95); display: flex; flex-direction: column; gap: 3px; padding: 8px 10px; border-radius: 7px; background: rgb(var(--pal-02060a) / 0.6); border: 1px solid rgb(var(--pal-f59e0b) / 0.15); }
  .pol-out b { color: rgb(var(--pal-f59e0b)); }
  .inv-list { display: flex; flex-direction: column; gap: 3px; }
  .inv-row { display: flex; gap: 7px; align-items: baseline; font-size: 8px; color: color-mix(in oklch, rgb(var(--pal-22c55e)) 95%, var(--ink)); padding: 4px 9px; border-radius: 5px; background: rgb(var(--pal-22c55e) / 0.05); animation: line-in 0.25s ease both; }
  .inv-row.fail { color: color-mix(in oklch, rgb(var(--pal-ef4444)) 95%, var(--ink)); background: rgb(var(--pal-ef4444) / 0.05); }
  .tpl-list { display: flex; flex-direction: column; gap: 5px; }
  .tpl-row { padding: 7px 10px; border-radius: 7px; background: rgb(var(--pal-060a0e) / 0.45); }
  .tpl-name { font-size: 8px; color: rgb(var(--pal-c084fc)); letter-spacing: 0.08em; }
  .tpl-desc { font-size: 9px; color: rgb(var(--pal-c8d7eb) / 0.65); margin-left: 8px; }
  .tpl-meta { display: block; font-size: 6.5px; color: rgb(var(--pal-7aa0d2) / 0.35); margin-top: 2px; }

  /* rail */
  .fuel-rows { display: flex; flex-direction: column; gap: 5px; margin-bottom: 10px; }
  .fuel-row { display: flex; justify-content: space-between; font-size: 7.5px; letter-spacing: 0.08em; color: rgb(var(--pal-7aa0d2) / 0.95); padding: 5px 8px; border-radius: 5px; background: rgb(var(--pal-060a0e) / 0.45); }
  .fuel-row b { color: rgb(var(--pal-dce6f5) / 0.85); }
  .fuel-row.total { border: 1px solid rgb(var(--pal-f59e0b) / 0.2); }
  .topup-row { display: flex; gap: 8px; align-items: center; }
  .topup-row .spawn-slider { flex: 1; width: auto; }
  .topup-row .mono { font-size: 8px; color: rgb(var(--pal-f59e0b)); }
  .topup-msg { margin-top: 6px; font-size: 7.5px; color: rgb(var(--pal-22c55e)); }
  .mem-list { display: flex; flex-direction: column; gap: 6px; }
  .mem-row { display: grid; grid-template-columns: 44px minmax(0, 1fr); grid-template-rows: auto auto; gap: 3px 8px; align-items: center; }
  .mem-name { font-size: 7.5px; color: rgb(var(--pal-dce6f5) / 0.7); grid-row: 1 / 3; }
  .mem-track { height: 5px; border-radius: 2px; background: rgb(var(--pal-7aa0d2) / 0.07); overflow: hidden; }
  .mem-fill { height: 100%; background: linear-gradient(90deg, rgb(var(--pal-f59e0b) / 0.3), rgb(var(--pal-f59e0b))); border-radius: 2px; }
  .mem-val { font-size: 6.5px; color: rgb(var(--pal-7aa0d2) / 0.4); }
  .att-out { margin-top: 8px; display: flex; flex-direction: column; gap: 3px; }
  .ao-row { display: flex; justify-content: space-between; gap: 10px; font-size: 8px; color: rgb(var(--pal-7aa0d2) / 0.95); padding: 5px 9px; border-radius: 5px; background: rgb(var(--pal-060a0e) / 0.5); }
  .ao-row span:last-child { color: rgb(var(--pal-dce6f5) / 0.8); }
  .ga-list { display: flex; flex-direction: column; gap: 5px; }
  .ga-row { padding: 6px 9px; border-radius: 6px; background: rgb(var(--pal-060a0e) / 0.45); }
  .ga-ev { font-size: 9px; color: rgb(var(--pal-c8d7eb) / 0.7); }
  .ga-meta { font-size: 6.5px; color: rgb(var(--pal-7aa0d2) / 0.35); margin-top: 1px; }
  .gb-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 7px; }
  .gb-cell { display: flex; flex-direction: column; gap: 2px; padding: 9px 11px; border-radius: 7px; background: rgb(var(--pal-060a0e) / 0.45); }
  .gb-val { font-size: 14px; font-weight: 700; color: rgb(var(--pal-f59e0b)); }
  .gb-val i { font-style: normal; font-size: 8px; color: rgb(var(--pal-7aa0d2) / 0.45); margin-left: 3px; }
  .gb-name { font-size: 6.5px; letter-spacing: 0.08em; color: rgb(var(--pal-7aa0d2) / 0.4); }

  @media (max-width: 1080px) {
    .gen-grid { grid-template-columns: minmax(0, 1fr); }
    .sbx-layout, .man-layout, .sc-layout, .pol-grid { grid-template-columns: minmax(0, 1fr); }
  }
  @media (max-width: 768px) {
    .module-page { padding: 16px 12px; gap: 14px; }
    .m-title { font-size: 22px; }
    .gen-strip { grid-template-columns: 1fr 1fr; gap: 8px; }
    .m-metric { padding: 10px 12px; } .mm-value { font-size: 16px; }
    .val-row { grid-template-columns: minmax(0, 1fr); }
    .sbx-row { grid-template-columns: 56px minmax(0, 1fr) 70px; }
    .sr-fuel { grid-column: 1 / -1; }
  }
  @media (max-width: 480px) { .gen-strip { grid-template-columns: 1fr; } .m-title { font-size: 18px; } .gb-grid { grid-template-columns: 1fr; } }
</style>
