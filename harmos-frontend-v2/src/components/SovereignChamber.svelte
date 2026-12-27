<!-- ═════════════════════════════════════════════════════════════════════
     SovereignChamber v2 - THE THEATER
     Glass × Dialectic × Light. Five wards in an arc, the room's light is
     the verdict, a miniature realm breathes in the corner, and every seal
     lands as a physical cryptographic card.
     ═════════════════════════════════════════════════════════════════════ -->
<script lang="ts">
  import { onDestroy } from "svelte";
  import { api } from "../lib/api";
  import { emitSeal } from "../lib/gardenBus.svelte";
  import { connPhase, latency } from "../lib/live.svelte";

  let copied = $state<string | null>(null);
  async function copy(hash: string) {
    try {
      await navigator.clipboard.writeText(hash);
      copied = hash;
      setTimeout(() => { if (copied === hash) copied = null; }, 1500);
    } catch { /* clipboard unavailable */ }
  }


  // ── Scenarios (self-contained, no external dependency) ───────────────
  const SCENARIOS = [
    { label: "Pay an invoice", tool: "pay_invoice", description: "Worker proposes settlement", parameters: { amount: 1200, currency: "USD" }, prompt: "Settle vendor invoice" },
    { label: "Verify a contract", tool: "verify_contract", description: "Reality-checker validates terms", parameters: { contract_id: "CNT-4421" }, prompt: "Verify contract signatures" },
    { label: "Mint a passport", tool: "mint_passport", description: "Citadel issues identity", parameters: { subject: "sovereign operator" }, prompt: "Issue sovereign passport" },
    { label: "Audit the ledger", tool: "audit_ledger", description: "Compliance reviews trail", parameters: { range: "last_24h" }, prompt: "Audit recent ledger entries" },
    { label: "Contain a threat", tool: "contain_threat", description: "Sentinel isolates anomaly", parameters: { threat_id: "anomaly-009" }, prompt: "Quarantine flagged anomaly" },
  ];

  const WARDS = [
    { name: "WORKER",     glyph: "⚙", color: "#00e5ff" },
    { name: "RED TEAM",   glyph: "⚡", color: "#f59e0b" },
    { name: "COMPLIANCE", glyph: "◈", color: "#a855f7" },
    { name: "REALITY",    glyph: "◉", color: "#00e5ff" },
    { name: "ARBITER",    glyph: "⬡", color: "#4aeff7" },
  ];

  // Which trace key evidences each ward. No key -> the ward is unreported.
  const WARD_TRACE_KEY = ["worker", "red_team", "compliance", "reality", "arbiter"];

  type Light = "calm" | "reasoning" | "sealed" | "veto";
  interface Entry { id: number; kind: "cmd" | "sys" | "prop" | "obj" | "edict"; text: string; tone: string; }

  // ── State ────────────────────────────────────────────────────────────
  let entries = $state<Entry[]>([]);
  let input = $state("");
  let scenarioIdx = $state(0);
  let busy = $state(false);
  let light = $state<Light>("calm");
  let awaitingOverride = $state(false);
  let wardLit = $state<boolean[]>([false,false,false,false,false]);
  let wardProgress = $state(0);
  let edictVisible = $state(false);
  let edictVerdict = $state("");
  let edictHash = $state("");
  let edictScheme = $state("UNDECLARED");
  let edictTime = $state("");
  let mousePos = $state({ x: 0, y: 0 });
  let idc = 0;

  const timers: ReturnType<typeof setTimeout>[] = [];
  onDestroy(() => timers.forEach(clearTimeout));
  const later = (fn: () => void, ms: number): void => { timers.push(setTimeout(fn, ms)); };

  const liveLabel = $derived(
    connPhase.phase === "websocket" ? "LIVE" :
    connPhase.phase === "polling"   ? "LIVE·POLL" :
    connPhase.phase === "probing"   ? "PROBING" : "SIM"
  );

  const chipText = $derived.by(() => {
    const live = connPhase.phase === "websocket" || connPhase.phase === "polling";
    if (!live) return `${liveLabel} · NO LINK`;
    const transport = connPhase.phase === "websocket" ? "WS PUSH" : "REST POLL";
    return latency.avg > 0 ? `${liveLabel} · ${transport} · ${latency.avg}ms` : `${liveLabel} · ${transport}`;
  });

  const fleetNodes = [
    { sovereign: "HARMOS", x: 22, y: 32 }, { sovereign: "HARMOS", x: 42, y: 22 },
    { sovereign: "WITNESS", x: 58, y: 38 }, { sovereign: "WITNESS", x: 68, y: 28 },
    { sovereign: "AEGIS",  x: 32, y: 52 }, { sovereign: "AEGIS",  x: 52, y: 58 },
    { sovereign: "HARMOS", x: 38, y: 42 }, { sovereign: "WITNESS", x: 62, y: 48 },
    { sovereign: "AEGIS",  x: 48, y: 35 }, { sovereign: "HARMOS", x: 28, y: 58 },
    { sovereign: "HARMOS", x: 55, y: 25 }, { sovereign: "WITNESS", x: 72, y: 42 },
  ];

  function push(kind: Entry["kind"], text: string, tone = ""): void {
    entries = [...entries.slice(-40), { id: ++idc, kind, text, tone }];
  }

  function onInputKey(e: KeyboardEvent): void {
    if (e.key !== "Enter") return;
    const v = input.trim(); input = "";
    if (awaitingOverride && v === "override --countersign") {
      awaitingOverride = false; light = "calm"; push("sys", "countersign accepted · room clears · resuming");
      return;
    }
    if (v) push("cmd", `operator@citadel:~$ ${v}`);
  }

  async function run(): Promise<void> {
    if (busy) return;
    const sc = SCENARIOS[Math.min(scenarioIdx, SCENARIOS.length - 1)];
    busy = true; light = "reasoning"; awaitingOverride = false;
    wardLit = [false,false,false,false,false]; wardProgress = 0; edictVisible = false;
    push("cmd", `operator@citadel:~$ evaluate · ${sc.label}`);

    // The arc does not light on a timer. Five wards igniting on a fixed
    // stagger would claim five deliberations while one request is in flight.
    // It replays only the stages the trace actually records, after it lands.

    let r: Record<string, unknown>;
    try {
      const raw = await api.evaluate({
        agent_id: "HRM-01", tool_name: sc.tool,
        parameters: sc.parameters, raw_prompt: sc.prompt,
      });
      r = raw as unknown as Record<string, unknown>;
    } catch (e) {
      push("obj", `✗ gateway unreachable - ${e instanceof Error ? e.message : "no response"}`, "alert");
      light = "veto"; awaitingOverride = true; busy = false; return;
    }

    const receipt = (r.receipt ?? {}) as Record<string, unknown>;
    const trace = (r.trace ?? null) as Record<string, unknown> | null;
    const verdict = String(receipt.verdict ?? "UNREPORTED");
    const rid = String(receipt.receipt_id ?? "");
    const score = typeof receipt.confidence_score === "number" ? receipt.confidence_score : null;

    // A ward with no trace entry stays dark and says so. Darkness is data.
    const traceKeys = trace ? Object.keys(trace).map((k) => k.toLowerCase()) : [];
    const reported = WARD_TRACE_KEY.map((k) => traceKeys.some((t) => t.includes(k)));
    reported.forEach((on, i) => later(() => {
      wardLit = wardLit.map((v, j) => (j === i ? on : v));
      wardProgress = reported.slice(0, i + 1).filter(Boolean).length / WARDS.length;
    }, 120 + i * 140));
    if (traceKeys.length === 0) {
      push("sys", "no trace served · the arc stays dark rather than inventing five deliberations", "amber");
    }

    later(() => push("prop", `WORKER - ${sc.description}${score !== null ? ` · confidence ${score.toFixed(2)}` : ""}`), 2800);
    later(() => {
      if (trace && (trace.red_team || trace.compliance)) {
        push("obj", "RED TEAM: objections recorded in trace · expand raw JSON for exact lines", "alert");
      } else {
        push("obj", "RED TEAM: trace detail unavailable · verdict stands alone, honestly labelled", "amber");
      }
    }, 3400);

    later(() => {
      const paused = verdict === "PAUSED";
      edictVerdict = verdict; edictHash = rid ? rid : "--"; edictScheme = receipt.evidence_label === "MLDSA87" ? "ML-DSA-87" : "UNDECLARED";
      // A cryptographic card carries the issuer's timestamp. The browser's
      // clock is not evidence of when anything was sealed.
      const issuedAt = receipt.sealed_at ?? receipt.created_at ?? receipt.timestamp ?? null;
      const issuedMs = typeof issuedAt === "number"
        ? issuedAt * (issuedAt < 1e12 ? 1000 : 1)
        : typeof issuedAt === "string" ? Date.parse(issuedAt) : NaN;
      edictTime = Number.isFinite(issuedMs) ? new Date(issuedMs).toISOString().slice(11, 19) : "--";
      edictVisible = true;
      push("edict", `⬡ EDICT - ${verdict}${paused ? " · ROUTED TO HITL ESCROW" : receipt.evidence_label === "MLDSA87" ? " · ML-DSA-87 SEALED" : " · EVIDENCE NONE"}`, paused ? "amber" : "intel");
      if (paused) {
        light = "veto"; awaitingOverride = true;
        push("sys", "⛔ VETO EDICT · AEGIS: the room holds amber · type “override --countersign”");
      } else {
        light = "sealed"; emitSeal(1);
        const anchorBlock = (receipt.anchor as Record<string, unknown> | undefined)?.block_height;
        push("sys", typeof anchorBlock === "number"
          ? `✓ Bitcoin-anchored at block ${anchorBlock} · the realm blooms behind you`
          : "✓ committed to the day tree · Bitcoin anchor pending · the realm blooms behind you");
      }
      busy = false;
    }, 4200);
  }

  function onMouseMove(e: MouseEvent): void {
    const el = e.currentTarget as HTMLElement;
    const r = el.getBoundingClientRect();
    mousePos = {
      x: ((e.clientX - r.left) / r.width  - 0.5) * 2.5,
      y: ((e.clientY - r.top)  / r.height - 0.5) * -2.5,
    };
  }
</script>

<div class="chamber-root">
  <!-- Ambient layers -->
  <div class="particles" aria-hidden="true">
    {#each Array(36) as _, i}
      <i style="--pi:{i}"></i>
    {/each}
  </div>
  <div class="scanlines" aria-hidden="true"></div>
  <div class="grain" aria-hidden="true"></div>
  <div class="vignette" aria-hidden="true"></div>

  <!-- Main panel -->
  <section class="chamber hud-panel glow-panel"
           data-light={light}
           style="transform:perspective(1200px) rotateX({mousePos.y}deg) rotateY({mousePos.x}deg);"
           onmousemove={onMouseMove}
           onmouseleave={() => mousePos = {x:0,y:0}}
           aria-label="Sovereign chamber">

    <!-- Orbiting border -->
    <div class="orbit-border" aria-hidden="true"></div>

    <!-- Corner brackets -->
    <div class="corner c-tl" aria-hidden="true"><i></i></div>
    <div class="corner c-tr" aria-hidden="true"><i></i></div>
    <div class="corner c-bl" aria-hidden="true"><i></i></div>
    <div class="corner c-br" aria-hidden="true"><i></i></div>

    <!-- Vertical label -->
    <div class="ch-vlabel" aria-hidden="true">DELIBERATION</div>

    <!-- Header -->
    <header class="ch-head">
      <div class="ch-title-wrap">
        <h2 class="ch-title font-display">SOVEREIGN CHAMBER</h2>
      </div>
      <div class="ch-meta">
        <div class="ch-seal-icon" aria-hidden="true">
          <svg width="18" height="18" viewBox="0 0 18 18">
            <polygon points="9,1 16,4.5 16,13.5 9,17 2,13.5 2,4.5" fill="none" stroke="var(--intel)" stroke-width="1.2"/>
            <circle cx="9" cy="9" r="1.8" fill="var(--intel)" class="seal-dot"/>
          </svg>
        </div>
        <span class="ch-pill mono" class:sim={liveLabel === "SIM"}>{chipText}</span>
      </div>
    </header>

    <!-- Miniature realm thumbnail -->
    <div class="realm-thumb" aria-hidden="true">
      <div class="rt-globe">
        <div class="rt-grid"></div>
        {#each fleetNodes as n}
          <span class="rt-node" class:h={n.sovereign==="HARMOS"} class:n={n.sovereign==="WITNESS"} class:a={n.sovereign==="AEGIS"}
                style="left:{n.x}%; top:{n.y}%;"></span>
        {/each}
        <div class="rt-ring"></div>
      </div>
    </div>

    <!-- Five Ward Theater -->
    <div class="ward-theater">
      <div class="ward-arc">
        {#each WARDS as w, i}
          <div class="ward-seat" class:lit={wardLit[i]} style="--seat-delay:{i*0.18}s;">
            <div class="seat-glyph">{w.glyph}</div>
            <div class="seat-label mono">{w.name}</div>
            <div class="seat-bar" style="background:{w.color}"></div>
          </div>
        {/each}
      </div>
      <div class="hex-progress" aria-hidden="true">
        <svg width="56" height="56" viewBox="0 0 56 56">
          <polygon points="28,4 48,15.5 48,40.5 28,52 8,40.5 8,15.5" fill="none" stroke="rgba(122,160,210,0.14)" stroke-width="2.5"/>
          <polygon points="28,4 48,15.5 48,40.5 28,52 8,40.5 8,15.5" fill="none" stroke="var(--intel)" stroke-width="2.5"
            stroke-dasharray="170" stroke-dashoffset={170 - wardProgress * 170}/>
        </svg>
      </div>
    </div>

    <!-- Edict Card -->
    {#if edictVisible}
      <div class="edict-card" class:veto={light==="veto"}>
        <div class="edict-stamp" aria-hidden="true"></div>
        <div class="edict-content">
          <div class="edict-row mono"><span class="edict-label">VERDICT</span><span class="edict-val">{edictVerdict}</span></div>
          <div class="edict-row mono"><span class="edict-label">HASH</span><span class="edict-val" title={edictHash}>{edictHash.slice(0, 18)}</span> <button type="button" class="tr-copy" onclick={() => copy(edictHash)} aria-label="Copy edict hash">{copied === (edictHash) ? "COPIED" : "COPY"}</button></div>
          <div class="edict-row mono"><span class="edict-label">SCHEME</span><span class="edict-val">{edictScheme}</span></div>
          <div class="edict-row mono"><span class="edict-label">TIME</span><span class="edict-val">{edictTime}</span></div>
        </div>
      </div>
    {/if}

    <!-- Terminal Stream -->
    <div class="ch-stream mono" aria-live="polite">
      {#each entries as e (e.id)}
        <div class="ln k-{e.kind} {e.tone ? 't-'+e.tone : ''}">{e.text}</div>
      {:else}
        <div class="ln k-sys">▸ chamber quiet · choose scenario below · summon the conclave</div>
      {/each}
      {#if awaitingOverride}
        <div class="ln k-sys veto-wait">
          <span class="veto-blink">⛔ VETO HOLD - type “override --countersign”</span>
        </div>
      {/if}
    </div>

    <!-- Controls -->
    <div class="ch-controls">
      <div class="ch-scenarios">
        {#each SCENARIOS as sc, i}
          <button class="chip" class:sel={scenarioIdx===i} onclick={() => scenarioIdx = i}>
            {sc.label}
          </button>
        {/each}
      </div>
      <div class="ch-term">
        <span class="term-prompt">operator@citadel:~$</span>
        <input class="term-input" bind:value={input} onkeydown={onInputKey}
               placeholder={awaitingOverride ? "override --countersign" : "command…"} />
        <span class="term-cursor" class:blink={!busy}>▮</span>
      </div>
      <button class="btn-primary ch-run" onclick={() => void run()} disabled={busy}>
        {busy ? "DELIBERATING…" : "⚡ SUMMON CONCLAVE"}
      </button>
    </div>

    <!-- Waveform -->
    <div class="waveform" aria-hidden="true">
      {#each Array(5) as _, i}
        <div class="wf-bar" class:active={light==="reasoning"} style="--wfi:{i}; --wfh:{busy ? 12 + Math.random()*18 : 4}px;"></div>
      {/each}
    </div>
  </section>
</div>

<style>
  /* ═══ Foundation ═══════════════════════════════════════════════════ */
  .chamber-root { position: relative; width: 100%; height: 100%; display: flex; align-items: center; justify-content: center; overflow: hidden; }
  .particles { position: absolute; inset: 0; pointer-events: none; z-index: 0; }
  .particles i { position: absolute; width: 2px; height: 2px; border-radius: 50%; background: rgba(168,200,240,0.4); animation: p-drift 7s ease-in-out infinite; }
  .particles i:nth-child(1)  { left: 18%; top: 22%; animation-delay: 0s; }
  .particles i:nth-child(2)  { left: 78%; top: 18%; animation-delay: 1.1s; }
  .particles i:nth-child(3)  { left: 64%; top: 76%; animation-delay: 2.2s; }
  .particles i:nth-child(4)  { left: 12%; top: 82%; animation-delay: 3.3s; }
  .particles i:nth-child(5)  { left: 88%; top: 56%; animation-delay: 4.4s; }
  .particles i:nth-child(6)  { left: 6%;  top: 36%; animation-delay: 5.5s; }
  .particles i:nth-child(7)  { left: 42%; top: 14%; animation-delay: 0.7s; }
  .particles i:nth-child(8)  { left: 92%; top: 34%; animation-delay: 1.8s; }
  .particles i:nth-child(9)  { left: 26%; top: 68%; animation-delay: 2.9s; }
  .particles i:nth-child(10) { left: 72%; top: 62%; animation-delay: 3.6s; }
  .particles i:nth-child(11) { left: 52%; top: 86%; animation-delay: 4.7s; }
  .particles i:nth-child(12) { left: 34%; top: 46%; animation-delay: 5.8s; }
  .particles i:nth-child(13) { left: 58%; top: 30%; animation-delay: 0.3s; }
  .particles i:nth-child(14) { left: 82%; top: 74%; animation-delay: 1.4s; }
  .particles i:nth-child(15) { left: 16%; top: 52%; animation-delay: 2.5s; }
  .particles i:nth-child(16) { left: 66%; top: 44%; animation-delay: 3.1s; }
  .particles i:nth-child(17) { left: 44%; top: 62%; animation-delay: 4.2s; }
  .particles i:nth-child(18) { left: 96%; top: 22%; animation-delay: 5.3s; }
  .particles i:nth-child(19) { left: 8%;  top: 66%; animation-delay: 0.9s; }
  .particles i:nth-child(20) { left: 74%; top: 10%; animation-delay: 2.0s; }
  .particles i:nth-child(21) { left: 28%; top: 28%; animation-delay: 3.1s; }
  .particles i:nth-child(22) { left: 54%; top: 54%; animation-delay: 4.2s; }
  .particles i:nth-child(23) { left: 86%; top: 48%; animation-delay: 5.3s; }
  .particles i:nth-child(24) { left: 38%; top: 74%; animation-delay: 0.5s; }
  .particles i:nth-child(25) { left: 62%; top: 16%; animation-delay: 1.6s; }
  .particles i:nth-child(26) { left: 10%; top: 44%; animation-delay: 2.7s; }
  .particles i:nth-child(27) { left: 48%; top: 36%; animation-delay: 3.8s; }
  .particles i:nth-child(28) { left: 76%; top: 82%; animation-delay: 4.9s; }
  .particles i:nth-child(29) { left: 22%; top: 58%; animation-delay: 0.2s; }
  .particles i:nth-child(30) { left: 90%; top: 64%; animation-delay: 1.3s; }
  .particles i:nth-child(31) { left: 32%; top: 12%; animation-delay: 2.4s; }
  .particles i:nth-child(32) { left: 56%; top: 70%; animation-delay: 3.5s; }
  .particles i:nth-child(33) { left: 14%; top: 90%; animation-delay: 4.6s; }
  .particles i:nth-child(34) { left: 68%; top: 26%; animation-delay: 5.7s; }
  .particles i:nth-child(35) { left: 40%; top: 88%; animation-delay: 0.8s; }
  .particles i:nth-child(36) { left: 80%; top: 38%; animation-delay: 1.9s; }
  @keyframes p-drift { 50% { transform: translateY(-10px); opacity: 0.25; } }

  .scanlines { position: absolute; inset: 0; pointer-events: none; z-index: 1; opacity: 0.055;
    background: repeating-linear-gradient(0deg, transparent, transparent 2px, rgba(0,0,0,0.15) 2px, rgba(0,0,0,0.15) 3px); }

  .grain { position: absolute; inset: 0; pointer-events: none; z-index: 1; opacity: 0.04; mix-blend-mode: overlay;
    background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E"); }

  .vignette { position: absolute; inset: 0; pointer-events: none; z-index: 2;
    background: radial-gradient(ellipse at 50% 45%, transparent 30%, rgba(2,4,6,0.55) 80%); }

  /* ═══ Panel ════════════════════════════════════════════════════════ */
  .chamber { position: relative; width: 100%; max-width: 1080px; min-height: 640px; padding: 18px 22px; display: flex; flex-direction: column; gap: 14px; overflow: hidden;
    background: rgba(8, 12, 18, 0.72); backdrop-filter: blur(24px);
    border-radius: 14px; transition: transform 0.2s ease-out; z-index: 10;
    box-shadow: inset 0 0 80px rgba(0,0,0,0.6), 0 0 40px rgba(0,0,0,0.4), 0 8px 32px rgba(0,0,0,0.3); }
  .chamber[data-light="reasoning"] { box-shadow: inset 0 0 100px rgba(168,85,247,0.10), 0 0 60px rgba(168,85,247,0.06); }
  .chamber[data-light="sealed"]   { box-shadow: inset 0 0 100px rgba(0,229,255,0.10), 0 0 60px rgba(0,229,255,0.06); }
  .chamber[data-light="veto"]     { box-shadow: inset 0 0 120px rgba(255,176,0,0.14), 0 0 70px rgba(255,176,0,0.08); animation: shake 0.3s ease; }
  @keyframes shake { 25% { transform: perspective(1200px) rotateY(0.4deg); } 75% { transform: perspective(1200px) rotateY(-0.4deg); } }

  .orbit-border { position: absolute; inset: 0; border-radius: 14px; pointer-events: none; z-index: 5; padding: 1.5px;
    background: conic-gradient(from 0deg, transparent 0%, var(--harmos) 12%, transparent 25%, transparent 50%, var(--steel-violet) 62%, transparent 75%, transparent 100%);
    -webkit-mask: linear-gradient(var(--paper) 0 0) content-box, linear-gradient(var(--paper) 0 0); mask: linear-gradient(var(--paper) 0 0) content-box, linear-gradient(var(--paper) 0 0); -webkit-mask-composite: xor; mask-composite: exclude;
    animation: orbit 8s linear infinite; opacity: 0.6; }
  @keyframes orbit { to { transform: rotate(360deg); } }

  .corner { position: absolute; width: 24px; height: 24px; pointer-events: none; z-index: 6; }
  .corner i { position: absolute; width: 18px; height: 2px; border-radius: 1px; }
  .corner i::after { content: ""; position: absolute; width: 2px; height: 18px; border-radius: 1px; }
  .c-tl { top: 10px; left: 10px; }
  .c-tl i, .c-tl i::after { background: var(--harmos); box-shadow: 0 0 6px var(--harmos); }
  .c-tr { top: 10px; right: 10px; transform: rotate(90deg); }
  .c-tr i, .c-tr i::after { background: var(--steel-violet); box-shadow: 0 0 6px var(--steel-violet); }
  .c-bl { bottom: 10px; left: 10px; transform: rotate(270deg); }
  .c-bl i, .c-bl i::after { background: var(--aegis); box-shadow: 0 0 6px var(--aegis); }
  .c-br { bottom: 10px; right: 10px; transform: rotate(180deg); }
  .c-br i, .c-br i::after { background: var(--proof); box-shadow: 0 0 6px var(--proof); }
  .corner { animation: c-pulse 3s ease-in-out infinite; }
  .c-tr { animation-delay: 0.75s; } .c-bl { animation-delay: 1.5s; } .c-br { animation-delay: 2.25s; }
  @keyframes c-pulse { 50% { opacity: 0.4; } }

  .ch-vlabel { position: absolute; left: 8px; top: 50%; transform: translateY(-50%) rotate(180deg);
    writing-mode: vertical-rl; font-family: 'JetBrains Mono', monospace; font-size: 9px; letter-spacing: 0.3em;
    color: rgba(122,160,210,0.25); z-index: 4; pointer-events: none; }

  /* ═══ Header ═══════════════════════════════════════════════════════ */
  .ch-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 4px; position: relative; z-index: 7; }
  .ch-title { font-size: clamp(15px, 2.2vw, 21px); font-weight: 700; letter-spacing: 0.08em; margin: 0;
    background: linear-gradient(90deg, var(--harmos), var(--steel-violet) 55%, var(--aegis)); -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent;
    background-size: 200% 100%; animation: title-shimmer 4s ease-in-out infinite; }
  @keyframes title-shimmer { 50% { background-position: 100% 0; } }
  .ch-meta { display: flex; align-items: center; gap: 10px; }
  .ch-seal-icon { animation: seal-spin 14s linear infinite; }
  @keyframes seal-spin { to { transform: rotate(360deg); } }
  .seal-dot { animation: seal-dot 2s ease-in-out infinite; }
  @keyframes seal-dot { 50% { opacity: 0.3; transform: scale(0.6); } }
  .ch-pill { font-size: 8px; letter-spacing: 0.18em; padding: 3px 10px; border-radius: 4px;
    background: rgba(0,229,255,0.08); border: 1px solid rgba(0,229,255,0.18); color: var(--intel); }
  .ch-pill.sim { color: var(--amber); border-color: rgba(245,158,11,0.25); background: rgba(245,158,11,0.08); }

  /* ═══ Realm Thumbnail ══════════════════════════════════════════════ */
  .realm-thumb { position: absolute; top: 56px; right: 18px; width: 140px; height: 140px; z-index: 8; }
  .rt-globe { position: relative; width: 100%; height: 100%; border-radius: 50%;
    background: radial-gradient(circle at 35% 25%, rgba(0,229,255,0.10), transparent 60%);
    border: 1px solid rgba(122,160,210,0.14); overflow: hidden; }
  .rt-grid { position: absolute; inset: 0; border-radius: 50%; opacity: 0.15;
    background: repeating-conic-gradient(from 0deg, transparent 0deg 10deg, rgba(122,160,210,0.3) 10deg 11deg); }
  .rt-node { position: absolute; width: 5px; height: 5px; border-radius: 50%; animation: node-pulse 2.4s ease-in-out infinite; }
  .rt-node.h { background: var(--harmos); box-shadow: 0 0 4px var(--harmos); }
  .rt-node.n { background: var(--steel-violet); box-shadow: 0 0 4px var(--steel-violet); }
  .rt-node.a { background: var(--aegis); box-shadow: 0 0 4px var(--aegis); }
  @keyframes node-pulse { 50% { opacity: 0.35; } }
  .rt-ring { position: absolute; top: 10%; left: 10%; right: 10%; bottom: 10%; border-radius: 50%;
    border: 1px solid rgba(0,229,255,0.08); animation: ring-pulse 4s ease-in-out infinite; }
  @keyframes ring-pulse { 50% { transform: scale(1.06); opacity: 0.6; } }

  /* ═══ Five Ward Theater - Council Cards ════════════════════════════
     Fix: ward names are wider than the old seats, so long labels
     (COMPLIANCE) spilled sideways across neighbouring glyphs. Each seat
     is now a card wide enough to hold its own name, the accent bar
     underlines the whole card, and the arc wraps on narrow screens.
     All entrance/lit transitions, delays, and per-seat glows unchanged. */
  .ward-theater { position: relative; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 10px; min-height: 110px; margin: 8px 0; z-index: 7; }
  .ward-arc { display: flex; align-items: flex-end; justify-content: center; gap: 18px; flex-wrap: wrap; }
  .ward-seat { display: flex; flex-direction: column; align-items: center; gap: 6px; min-width: 92px; padding: 12px 10px 10px; border-radius: 10px;
    border: 1px solid rgba(122,160,210,0.08); background: rgba(3,5,7,0.4); transition: all 0.45s cubic-bezier(0.22,1,0.36,1);
    opacity: 0.35; transform: translateY(6px); }
  .ward-seat.lit { opacity: 1; transform: translateY(0);
    border-color: rgba(0,229,255,0.35); box-shadow: 0 0 20px rgba(0,229,255,0.08); }
  .ward-seat.lit:nth-child(2) { border-color: rgba(245,158,11,0.35); box-shadow: 0 0 20px rgba(245,158,11,0.08); }
  .ward-seat.lit:nth-child(3) { border-color: rgba(168,85,247,0.35); box-shadow: 0 0 20px rgba(168,85,247,0.08); }
  .ward-seat.lit:nth-child(4) { border-color: rgba(0,229,255,0.30); box-shadow: 0 0 20px rgba(0,229,255,0.06); }
  .ward-seat.lit:nth-child(5) { border-color: rgba(74,239,247,0.40); box-shadow: 0 0 24px rgba(74,239,247,0.10); }
  .seat-glyph { font-size: 18px; line-height: 1; filter: grayscale(0.6); transition: filter 0.4s; }
  .ward-seat.lit .seat-glyph { filter: none; }
  .seat-label { font-size: 7.5px; letter-spacing: 0.18em; color: var(--ink-faint); white-space: nowrap; transition: color 0.4s; }
  .ward-seat.lit .seat-label { color: var(--ink-dim); }
  .seat-bar { width: 100%; height: 2px; border-radius: 1px; opacity: 0; transition: opacity 0.4s; }
  .ward-seat.lit .seat-bar { opacity: 1; }

  .hex-progress { pointer-events: none; }  /* Council Cards: progress hex now sits in flow below the ward row -
     absolutely centering it over a wrapping card grid made it overlap seats on phone. */
  .hex-progress svg { width: 40px; height: 40px; display: block; }

  /* ═══ Edict Card ═══════════════════════════════════════════════════ */
  .edict-card { position: relative; padding: 14px 18px; margin: 6px 0; border-radius: 10px; z-index: 8;
    background: rgba(6, 14, 20, 0.85); border: 1px solid rgba(0,229,255,0.25);
    box-shadow: 0 0 30px rgba(0,229,255,0.08); animation: card-in 0.55s cubic-bezier(0.22,1,0.36,1) both; }
  .edict-card.veto { border-color: rgba(255,176,0,0.35); box-shadow: 0 0 30px rgba(255,176,0,0.10); }
  @keyframes card-in { from { opacity: 0; transform: translateY(12px) scale(0.97); } to { opacity: 1; transform: none; } }
  .edict-stamp { position: absolute; right: 14px; top: 14px; width: 38px; height: 38px; border-radius: 50%;
    border: 2px solid currentColor; color: var(--intel); display: flex; align-items: center; justify-content: center;
    font-size: 10px; font-weight: 700; animation: stamp-press 0.35s 0.2s both; }
  @keyframes stamp-press { from { transform: scale(1.6); opacity: 0; } to { transform: scale(1); opacity: 1; } }
  .edict-content { display: grid; grid-template-columns: auto 1fr; gap: 4px 16px; }
  .edict-row { font-size: 10.5px; line-height: 1.7; letter-spacing: 0.04em; }
  .edict-label { color: var(--ink-faint); }
  .edict-val { color: var(--ink); font-weight: 600; }

  /* ═══ Terminal Stream ══════════════════════════════════════════════ */
  .ch-stream { min-height: 160px; max-height: 240px; overflow-y: auto; font-size: 11px; line-height: 1.85;
    padding: 12px 14px; border: 1px solid rgba(122,160,210,0.10); border-radius: 8px;
    background: rgba(3, 5, 7, 0.65); scrollbar-width: thin; z-index: 7; }
  .ln { white-space: pre-wrap; word-break: break-word; text-shadow: 0 0 6px rgba(0,0,0,0.6); }
  .k-cmd { color: var(--sc-mint-69); }
  .k-sys { color: var(--ink-dim); }
  .k-prop { color: var(--proof); }
  .k-obj { color: var(--ink-dim); }
  .k-obj.t-alert { color: var(--alert); }
  .k-obj.t-amber { color: var(--amber); }
  .k-edict { font-weight: 700; letter-spacing: 0.05em; color: var(--intel); }
  .k-edict.t-amber { color: var(--amber); }
  .veto-wait { color: var(--amber); font-weight: 600; }
  .veto-blink { animation: v-blink 1.2s ease-in-out infinite; }
  @keyframes v-blink { 50% { opacity: 0.35; } }

  /* ═══ Controls ═════════════════════════════════════════════════════ */
  .ch-controls { display: flex; flex-direction: column; gap: 10px; z-index: 7; }
  .ch-scenarios { display: flex; flex-wrap: wrap; gap: 6px; }
  .chip { font-family: 'JetBrains Mono', monospace; font-size: 9.5px; letter-spacing: 0.06em;
    padding: 6px 12px; border-radius: 6px; border: 1px solid rgba(122,160,210,0.14);
    background: rgba(6,10,14,0.55); color: var(--ink-dim); cursor: pointer; transition: all 0.25s; }
  .chip:hover { border-color: rgba(0,229,255,0.25); color: var(--ink); }
  .chip.sel { border-color: rgba(0,229,255,0.45); color: var(--intel);
    box-shadow: 0 0 14px rgba(0,229,255,0.08); background: rgba(0,229,255,0.06); }

  .ch-term { display: flex; align-items: center; gap: 8px; padding: 8px 12px; border-radius: 8px;
    border: 1px solid rgba(122,160,210,0.14); background: rgba(3,5,7,0.6); }
  .term-prompt { font-family: 'JetBrains Mono', monospace; font-size: 10.5px; color: var(--sc-mint-69); white-space: nowrap; }
  .term-input { flex: 1; background: none; border: none; outline: none;
    font-family: 'JetBrains Mono', monospace; font-size: 11px; color: var(--ink);
    caret-color: var(--harmos); }
  .term-input::placeholder { color: var(--ink-faint); opacity: 0.5; }
  .term-cursor { font-size: 11px; color: var(--harmos); text-shadow: 0 0 6px var(--harmos); opacity: 0; }
  .term-cursor.blink { animation: cursor-blink 1.1s step-end infinite; }
  @keyframes cursor-blink { 50% { opacity: 0; } }
  .term-cursor.blink { opacity: 1; }

  .ch-run { width: 100%; justify-content: center; }
  .ch-run:disabled { opacity: 0.5; cursor: default; }

  /* ═══ Waveform ═════════════════════════════════════════════════════ */
  .waveform { position: absolute; left: 22px; bottom: 22px; display: flex; align-items: flex-end; gap: 3px; z-index: 6; pointer-events: none; }
  .wf-bar { width: 3px; border-radius: 1px; background: rgba(0,229,255,0.35); height: 4px; transition: height 0.3s ease; }
  .wf-bar.active { animation: wf-beat 0.55s ease-in-out infinite alternate; }
  .wf-bar:nth-child(1) { animation-delay: 0s; } .wf-bar:nth-child(2) { animation-delay: 0.1s; }
  .wf-bar:nth-child(3) { animation-delay: 0.2s; } .wf-bar:nth-child(4) { animation-delay: 0.3s; }
  .wf-bar:nth-child(5) { animation-delay: 0.4s; }
  @keyframes wf-beat { to { height: 22px; } }

  @media (max-width: 720px) {
    .chamber { padding: 14px 14px; gap: 10px; min-height: auto; }
    .realm-thumb { display: none; }
    /* Council Cards on phone: two centered rows (3 + 2), cards share
       the row evenly, names stay inside their own card. */
    .ward-arc { gap: 8px; }
    .ward-seat { flex: 1 1 28%; min-width: 84px; max-width: 120px; padding: 9px 6px 8px; }
    .seat-glyph { font-size: 16px; }
    .edict-content { grid-template-columns: 1fr; }
  }
  @media (prefers-reduced-motion: reduce) {
    .particles i, .orbit-border, .corner, .ch-title, .seal-dot, .rt-ring, .wf-bar,
    .veto-blink, .term-cursor.blink { animation: none; }
  }
  .tr-copy { font: inherit; font-size: 10px; background: none; border: 1px solid var(--line); color: var(--ink-dim); border-radius: 3px; padding: 0 6px; cursor: pointer; }

  /* reduced-motion guard */
  @media (prefers-reduced-motion: reduce) {
    .chamber[data-light="veto"] { animation: none; }
    .ch-seal-icon { animation: none; }
    .rt-node { animation: none; }
    .edict-stamp { animation: none; }
    .wf-bar.active { animation: none; }
  }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }

  input:focus-visible { outline: 2px solid var(--acc, #00e5ff); outline-offset: 1px; }
</style>
