<script lang="ts">
  import { onMount } from "svelte";
  import { gate } from "../lib/gateState.svelte";
  import { checkTrust, sealTrust, deviceId } from "../lib/trustGate";
  import { AGENT_BASE } from "../lib/api";

  const GLYPHS = [
    { id: 0,  name: "AETHER",   shape: "cross",     color: "#00e5ff", glow: "rgba(0,229,255,0.4)" },
    { id: 1,  name: "NEXUS",    shape: "diamond",   color: "#a855f7", glow: "rgba(168,85,247,0.4)" },
    { id: 2,  name: "PRISM",    shape: "hexagon",   color: "#f59e0b", glow: "rgba(245,158,11,0.4)" },
    { id: 3,  name: "VORTEX",   shape: "circle",    color: "#ef4444", glow: "rgba(239,68,68,0.4)" },
    { id: 4,  name: "SEED",     shape: "star",      color: "#22c55e", glow: "rgba(34,197,94,0.4)" },
    { id: 5,  name: "CIPHER",   shape: "triangle",  color: "#3b82f6", glow: "rgba(59,130,246,0.4)" },
    { id: 6,  name: "SHARD",    shape: "square",    color: "#ec4899", glow: "rgba(236,72,153,0.4)" },
    { id: 7,  name: "FLUX",     shape: "ring",      color: "#f97316", glow: "rgba(249,115,22,0.4)" },
    { id: 8,  name: "ZENITH",   shape: "bolt",      color: "#14b8a6", glow: "rgba(20,184,166,0.4)" },
    { id: 9,  name: "ECHO",     shape: "diamond2",  color: "#8b5cf6", glow: "rgba(139,92,246,0.4)" },
    { id: 10, name: "WRAITH",   shape: "chevron",   color: "#06b6d4", glow: "rgba(6,182,212,0.4)" },
    { id: 11, name: "OMEGA",    shape: "eye",       color: "#f43f5e", glow: "rgba(244,63,94,0.4)" },
  ];

  // The sovereign sequence is deliberately NOT rendered anywhere in the UI.
  // It is issued offline to the operator. The lock stands on its own — no
  // hint, no spoiler, no bypass. After one correct entry the device pass is
  // sealed into localStorage via trustGate; later launches skip the matrix.
  // Re-arm on a trusted machine: localStorage.removeItem("harmos.trusted-device")

  let entered: number[] = $state([]);
  let shake = $state(false);
  let bloom = $state(false);
  let attempts = $state(0);
  let statusMsg = $state("Awaiting sovereign convergence...");

  let portalText = $state("");
  let recap = $state<boolean[]>([false, false, false, false]);
  let sealed = $state(false);
  let depart = $state(false);
  let bloomTimers: ReturnType<typeof setTimeout>[] = [];
  const SCRAMBLE_CHARS = "!<>-_\/[]{}=+*^?#01";

  function scrambleTo(final: string, dur = 900) {
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduced) { portalText = final; return; }
    const start = performance.now();
    const tick = () => {
      const p = Math.min(1, (performance.now() - start) / dur);
      const locked = Math.floor(final.length * p);
      let out = final.slice(0, locked);
      for (let i = locked; i < final.length; i++) {
        out += final[i] === " " ? " " : SCRAMBLE_CHARS[Math.floor(Math.random() * SCRAMBLE_CHARS.length)];
      }
      portalText = out;
      if (p < 1) bloomTimers.push(setTimeout(tick, 40));
    };
    tick();
  }

  // Honest lock telemetry: one real gateway probe + real session uptime +
  // the server-verified device-pass state. No fabricated CPU/mem/firewall.
  let liveLatency = $state<number | null>(null);
  let gatewayUp = $state<boolean | null>(null);
  let latencyHist = $state<number[]>([]);
  let liveUptime = $state(0);
  let devicePassValid = $state<boolean | null>(null);
  let probeCount = $state(0);
  let passExpiryDays = $state<number | null>(null);
  let attemptLog = $state<{ n: number; t: string; ok: boolean }[]>([]);
  let verifying = $state(false);

  const latencyPoints = $derived.by(() => {
    const h = latencyHist.length ? latencyHist : [0];
    const max = Math.max(40, ...h);
    return h.map((v, i) => `${(i / Math.max(1, h.length - 1)) * 200},${28 - (v / max) * 26}`).join(" ");
  });

  const latStats = $derived.by(() => {
    const h = latencyHist;
    if (!h.length) return { min: 0, avg: 0, max: 0, jitter: 0 };
    const min = Math.min(...h);
    const max = Math.max(...h);
    const avg = Math.round(h.reduce((a, b) => a + b, 0) / h.length);
    const jitter = h.length > 1
      ? Math.round(Math.sqrt(h.reduce((a, b) => a + (b - avg) ** 2, 0) / h.length))
      : 0;
    return { min, avg, max, jitter };
  });

  const uptimeLabel = $derived(`${Math.floor(liveUptime / 60)}m ${liveUptime % 60}s`);
  const deviceLabel = $derived.by(() => {
    const d = deviceId();
    return d.length > 12 ? `${d.slice(0, 6)}…${d.slice(-4)}` : d;
  });

  // Unlock path progress driven by real interaction state.
  const unlockStep = $derived.by(() => {
    if (devicePassValid === true && bloom) return 5;
    if (verifying) return 3;
    if (entered.length === 4) return 2;
    if (entered.length > 0) return 1;
    return 0;
  });

  async function probe(): Promise<void> {
    const t0 = performance.now();
    try {
      const r = await fetch(`${AGENT_BASE}/healthz`, { cache: "no-store" });
      const ms = Math.round(performance.now() - t0);
      probeCount++;
      gatewayUp = r.ok;
      liveLatency = r.ok ? ms : null;
      if (r.ok) latencyHist = [...latencyHist.slice(-19), ms];
    } catch {
      probeCount++;
      gatewayUp = false;
      liveLatency = null;
    }
  }

  onMount(() => {
    void checkTrust().then((ok) => { devicePassValid = ok; if (ok) { gate.unlocked = true; gate.phase = "deck"; } });
    void probe();
    const tp = setInterval(() => void probe(), 2000);
    const tu = setInterval(() => liveUptime++, 1000);
    return () => { clearInterval(tp); clearInterval(tu); bloomTimers.forEach(clearTimeout); };
  });

  function press(g: typeof GLYPHS[0]) {
    if (bloom || verifying) return;
    if (entered.length >= 4) return;
    entered = [...entered, g.id];
    statusMsg = `Glyph ${g.name} inscribed... (${entered.length}/4)`;
    if (entered.length === 4) check();
  }

  async function check() {
    attempts++;
    verifying = true;
    statusMsg = "Verifying with the sovereign core…";
    const t = new Date().toLocaleTimeString([], { hour12: false });
    try {
      const r = await fetch(`${AGENT_BASE}/v1/auth/glyph/verify`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ sequence: entered, device_id: deviceId() }) });
      const d = (await r.json().catch(() => ({}))) as { detail?: string; device_pass?: string; expires_in?: number };
      if (!r.ok || !d.device_pass) {
        attemptLog = [{ n: attempts, t, ok: false }, ...attemptLog].slice(0, 6);
        shake = true; verifying = false;
        statusMsg = String(d.detail ?? "SOVEREIGN CONVERGENCE FAILED.") + " — ATTEMPT #" + attempts;
        setTimeout(() => { entered = []; shake = false; statusMsg = "Awaiting sovereign convergence..."; }, 1200);
        return;
      }
      attemptLog = [{ n: attempts, t, ok: true }, ...attemptLog].slice(0, 6);
      if (typeof d.expires_in === "number") passExpiryDays = Math.round(d.expires_in / 86400);
      sealTrust(d.device_pass);
      devicePassValid = true;
      verifying = false;
      bloom = true; statusMsg = "SOVEREIGN CONVERGENCE ACHIEVED";
      scrambleTo("ACCESS GRANTED");
      [0,1,2,3].forEach((i) => bloomTimers.push(setTimeout(() => { recap = recap.map((v, j) => j <= i); }, 550 + i * 170)));
      bloomTimers.push(setTimeout(() => sealed = true, 1350));
      bloomTimers.push(setTimeout(() => depart = true, 1950));
      bloomTimers.push(setTimeout(() => { gate.unlocked = true; gate.phase = "deck"; }, 2750));
    } catch {
      attemptLog = [{ n: attempts, t, ok: false }, ...attemptLog].slice(0, 6);
      shake = true; verifying = false;
      statusMsg = "UPLINK LOST: the sovereign core did not answer.";
      setTimeout(() => { entered = []; shake = false; statusMsg = "Awaiting sovereign convergence..."; }, 1200);
    }
  }

  function glyphSVG(shape: string, color: string) {
    const stroke = color; const fill = "none";
    switch(shape) {
      case "cross": return `<svg viewBox="0 0 48 48" style="width:70%;height:70%;filter:drop-shadow(0 0 6px ${color})"><line x1="24" y1="8" x2="24" y2="40" stroke="${stroke}" stroke-width="3" stroke-linecap="round"/><line x1="8" y1="24" x2="40" y2="24" stroke="${stroke}" stroke-width="3" stroke-linecap="round"/></svg>`;
      case "diamond": return `<svg viewBox="0 0 48 48" style="width:70%;height:70%;filter:drop-shadow(0 0 6px ${color})"><polygon points="24,6 42,24 24,42 6,24" fill="${fill}" stroke="${stroke}" stroke-width="2.5"/></svg>`;
      case "hexagon": return `<svg viewBox="0 0 48 48" style="width:70%;height:70%;filter:drop-shadow(0 0 6px ${color})"><polygon points="24,4 42,13 42,35 24,44 6,35 6,13" fill="${fill}" stroke="${stroke}" stroke-width="2.5"/></svg>`;
      case "circle": return `<svg viewBox="0 0 48 48" style="width:70%;height:70%;filter:drop-shadow(0 0 6px ${color})"><circle cx="24" cy="24" r="16" fill="${fill}" stroke="${stroke}" stroke-width="2.5"/></svg>`;
      case "star": return `<svg viewBox="0 0 48 48" style="width:70%;height:70%;filter:drop-shadow(0 0 6px ${color})"><polygon points="24,4 29,18 44,18 32,27 36,42 24,33 12,42 16,27 4,18 19,18" fill="${fill}" stroke="${stroke}" stroke-width="2"/></svg>`;
      case "triangle": return `<svg viewBox="0 0 48 48" style="width:70%;height:70%;filter:drop-shadow(0 0 6px ${color})"><polygon points="24,6 42,40 6,40" fill="${fill}" stroke="${stroke}" stroke-width="2.5"/></svg>`;
      case "square": return `<svg viewBox="0 0 48 48" style="width:70%;height:70%;filter:drop-shadow(0 0 6px ${color})"><rect x="8" y="8" width="32" height="32" rx="4" fill="${fill}" stroke="${stroke}" stroke-width="2.5"/></svg>`;
      case "ring": return `<svg viewBox="0 0 48 48" style="width:70%;height:70%;filter:drop-shadow(0 0 6px ${color})"><circle cx="24" cy="24" r="16" fill="${fill}" stroke="${stroke}" stroke-width="2.5"/><circle cx="24" cy="24" r="8" fill="${fill}" stroke="${stroke}" stroke-width="2"/></svg>`;
      case "bolt": return `<svg viewBox="0 0 48 48" style="width:70%;height:70%;filter:drop-shadow(0 0 6px ${color})"><polygon points="26,4 14,26 22,26 18,44 34,20 26,20" fill="${fill}" stroke="${stroke}" stroke-width="2.5" stroke-linejoin="round"/></svg>`;
      case "diamond2": return `<svg viewBox="0 0 48 48" style="width:70%;height:70%;filter:drop-shadow(0 0 6px ${color})"><polygon points="24,4 44,24 24,44 4,24" fill="${fill}" stroke="${stroke}" stroke-width="2.5"/><line x1="24" y1="12" x2="24" y2="36" stroke="${stroke}" stroke-width="1.5"/><line x1="12" y1="24" x2="36" y2="24" stroke="${stroke}" stroke-width="1.5"/></svg>`;
      case "chevron": return `<svg viewBox="0 0 48 48" style="width:70%;height:70%;filter:drop-shadow(0 0 6px ${color})"><polyline points="12,16 24,8 36,16" fill="${fill}" stroke="${stroke}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/><polyline points="12,32 24,40 36,32" fill="${fill}" stroke="${stroke}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
      case "eye": return `<svg viewBox="0 0 48 48" style="width:70%;height:70%;filter:drop-shadow(0 0 6px ${color})"><ellipse cx="24" cy="24" rx="18" ry="12" fill="${fill}" stroke="${stroke}" stroke-width="2.5"/><circle cx="24" cy="24" r="6" fill="${stroke}"/></svg>`;
      default: return "";
    }
  }

  const ARCH = [
    { label: "SIGNATURES", val: "ML-DSA-87 · FIPS 204", color: "#00e5ff" },
    { label: "KEY EXCHANGE", val: "ML-KEM-1024 · FIPS 203", color: "#00e5ff" },
    { label: "DIGESTS", val: "SHA-512 · FIPS 180-4", color: "#00e5ff" },
    { label: "CHECKPOINTS", val: "ML-DSA + SLH-DSA · AND-POLICY", color: "#a855f7" },
    { label: "PASSWORD KDF", val: "ARGON2id · RFC 9106", color: "#a855f7" },
    { label: "EVIDENCE LABELS", val: "MLDSA87 / EXTERNAL_RECORDED / NONE", color: "#7aa0d2" },
    { label: "EDGE TLS", val: "CLASSICAL · CONFIDENTIALITY ONLY", color: "#f59e0b" },
    { label: "VERIFICATION", val: "SECRETLESS · PUBLIC FIELDS ALONE", color: "#22c55e" },
  ];

  const UNLOCK_PATH = [
    "client inscribes four glyphs",
    "sequence sent to sovereign core",
    "core compares Argon2id hash",
    "on match: signed device pass",
    "pass verified each launch",
  ];
</script>

<div class="gate-root" class:shake class:bloom>
  <div class="scan-line"></div>
  <div class="quantum-field"></div>

  <div class="gate-grid">
    <!-- LEFT PANEL — REAL TELEMETRY -->
    <aside class="gate-panel gate-left">
      <div class="panel-header"><span class="pulse-dot"></span><span class="mono panel-title">ACCESS TELEMETRY</span><span class="mono panel-count">{probeCount} PROBES</span></div>
      <div class="panel-scroll">
        <div class="section"><span class="mono sec-label">GATEWAY</span><span class="mono sec-val" style="color:{gatewayUp===true?'#22c55e':gatewayUp===false?'#ef4444':'#7aa0d2'}">{gatewayUp===true?"ONLINE":gatewayUp===false?"OFFLINE":"PROBING…"}</span></div>
        <div class="section"><span class="mono sec-label">ROUND-TRIP {liveLatency!==null?liveLatency+"ms":"—"}</span>
          <svg viewBox="0 0 200 30" class="spark-svg" preserveAspectRatio="none" aria-label="Gateway round-trip latency history"><polyline points={latencyPoints} fill="none" stroke="#00e5ff" stroke-width="1.5" opacity="0.7"/></svg>
          <div class="stat-grid mono">
            <span class="stat"><i>MIN</i>{latStats.min}ms</span>
            <span class="stat"><i>AVG</i>{latStats.avg}ms</span>
            <span class="stat"><i>MAX</i>{latStats.max}ms</span>
            <span class="stat"><i>JIT</i>{latStats.jitter}ms</span>
          </div>
        </div>
        <div class="section"><span class="mono sec-label">SESSION UPTIME</span><span class="mono sec-val" style="color:#00e5ff">{uptimeLabel}</span></div>
        <div class="section"><span class="mono sec-label">DEVICE PASS</span><span class="mono sec-val" style="color:{devicePassValid===true?'#22c55e':'#7aa0d2'}">{devicePassValid===true?"VALID · SERVER-SIGNED":devicePassValid===false?"NONE PRESENT":"CHECKING…"}</span></div>
        <div class="section"><span class="mono sec-label">DEVICE ID</span><span class="mono sec-val" style="color:#7aa0d2" title={deviceId()}>{deviceLabel}</span></div>
        <div class="section"><span class="mono sec-label">PASS LIFETIME</span><span class="mono sec-val" style="color:#7aa0d2">{passExpiryDays!==null?passExpiryDays+" DAYS · SERVER-ISSUED":"30 DAYS · ON ISSUE"}</span></div>
        <div class="section"><span class="mono sec-label">CLEARANCE FACTOR</span><span class="mono sec-val" style="color:#7aa0d2">ARGON2id · SERVER-HELD</span></div>
        <div class="section"><span class="mono sec-label">SOVEREIGN SEQUENCE</span><span class="mono sec-val" style="color:#7aa0d2">ISSUED OFFLINE · NEVER RENDERED</span></div>
        <div class="section"><span class="mono sec-label">UNLOCK PATH</span>
          <div class="boot-log">
            {#each UNLOCK_PATH as step, i}
              <div class="log-line" class:active={unlockStep===i+1} class:done={unlockStep>i+1}><span class="mono log-time">{String(i+1).padStart(2,"0")}</span>{step}</div>
            {/each}
          </div>
        </div>
        <div class="section"><span class="mono sec-label">ATTEMPT LOG</span>
          <div class="boot-log">
            {#if attemptLog.length===0}
              <div class="log-line"><span class="mono log-time">--</span>No unlock attempts recorded</div>
            {:else}
              {#each attemptLog as a (a.n)}
                <div class="log-line"><span class="mono log-time">{a.t}</span><span style="color:{a.ok?'#22c55e':'#ef4444'}">#{a.n} {a.ok?"CONVERGED":"REJECTED"}</span></div>
              {/each}
            {/if}
          </div>
        </div>
      </div>
    </aside>

    <!-- CENTER — GLYPH MATRIX -->
    <section class="gate-center">
      <div class="gate-inner" class:shake class:bloom>
        {#if bloom}
          <div class="portal-overlay" class:depart>
            <div class="portal-stage">
              <div class="vring vr1"></div>
              <div class="vring vr2"></div>
              <div class="vring vr3"></div>
              <svg class="portal-logo" viewBox="0 0 64 64" aria-hidden="true"><path d="M16 8v48M48 8v48M16 32h32" stroke="#00e5ff" stroke-width="6" stroke-linecap="round" fill="none"/></svg>
            </div>
            <span class="portal-text mono">{portalText}</span>
            <div class="recap-row mono">
              {#each entered as g, i}
                <span class="recap-slot" class:filled={recap[i]} style="--rc:{GLYPHS[g].color}">{String(g).padStart(2,"0")}</span>
              {/each}
              <span class="seal" class:on={sealed}>✓ SEALED</span>
            </div>
          </div>
        {:else}
          <div class="gate-header">
            <span class="mono gate-id">TERMINAL CONVERGENCE</span>
            <h1 class="gate-title font-display">Enter the Glyph Matrix</h1>
            <p class="gate-sub">Inscribe four glyphs in sacred sequence to unlock the Q-Deck</p>
          </div>
          <div class="glyph-matrix">
            {#each GLYPHS as g}
              <button class="glyph-card" class:pressed={entered.includes(g.id)} onclick={()=>press(g)} type="button" aria-label={g.name}>
                <div class="glyph-glass" style="--g-color:{g.color};--g-glow:{g.glow}">
                  <div class="glyph-icon">{@html glyphSVG(g.shape, g.color)}</div>
                  <span class="mono glyph-num">{String(g.id).padStart(2,"0")}</span>
                  <span class="mono glyph-name">{g.name}</span>
                </div>
              </button>
            {/each}
          </div>
          <div class="sequence-track">
            {#each [0,1,2,3] as slot}
              <div class="seq-slot" class:filled={entered[slot]!==undefined}>
                {#if entered[slot]!==undefined}
                  {@html glyphSVG(GLYPHS.find(g=>g.id===entered[slot])?.shape||"", GLYPHS.find(g=>g.id===entered[slot])?.color||"#fff")}
                {:else}<span class="seq-placeholder">—</span>{/if}
              </div>
            {/each}
          </div>
          <div class="gate-status"><span class="mono status-text" class:ok={bloom} class:err={shake}>{statusMsg}</span></div>
          <div class="gate-attempts mono">Attempts: {attempts}</div>
        {/if}
      </div>
    </section>

    <!-- RIGHT PANEL — FACTUAL ARCHITECTURE + REAL POSTURE -->
    <aside class="gate-panel gate-right">
      <div class="panel-header"><span class="pulse-dot"></span><span class="mono panel-title">SOVEREIGN ARCHITECTURE</span></div>
      <div class="panel-scroll">
        {#each ARCH as a (a.label)}
          <div class="section"><span class="mono sec-label">{a.label}</span><span class="mono sec-val" style="color:{a.color}">{a.val}</span></div>
        {/each}
        <div class="section"><span class="mono sec-label">TRUST CHAIN</span>
          <div class="trust-chain mono">
            <div class="tc-node" class:on={devicePassValid===true}>DEVICE PASS</div>
            <div class="tc-arrow">↓</div>
            <div class="tc-node" class:on={devicePassValid===true}>SERVER SIGNATURE</div>
            <div class="tc-arrow">↓</div>
            <div class="tc-node" class:on={devicePassValid===true}>LOCAL SEAL</div>
          </div>
        </div>
        <div class="section"><span class="mono sec-label">VERIFICATION POSTURE</span><span class="mono sec-val" style="color:{devicePassValid===true?'#22c55e':'#f59e0b'}">{devicePassValid===true?"SEALED · VERIFIED EACH LAUNCH":"UNSEALED · GLYPH ENTRY REQUIRED"}</span></div>
        <div class="section"><span class="mono sec-label">CORE LINK</span><span class="mono sec-val" style="color:{gatewayUp===true?'#22c55e':'#ef4444'}">{gatewayUp===true?"SOVEREIGN CORE REACHABLE":"CORE UNREACHABLE"}</span></div>
      </div>
    </aside>
  </div>
</div>



<p class="a11y-status" role="status" aria-live="polite">{statusMsg}</p>
<style>
  :global(body) { margin: 0; padding: 0; overflow: hidden; }
  .gate-root { position: fixed; inset: 0; background: var(--bg-void); display: flex; flex-direction: column; z-index: 200; }
  .scan-line { position: absolute; top: 0; left: 0; right: 0; height: 2px; background: linear-gradient(90deg, transparent, rgba(0,229,255,0.15), transparent); animation: scan-sweep 5s ease-in-out infinite; pointer-events: none; z-index: 60; }
  @keyframes scan-sweep { 0%,100%{transform:translateY(0);opacity:0} 50%{transform:translateY(100vh);opacity:1} }
  .quantum-field { position: fixed; top: -30%; left: 50%; width: 80%; height: 80%; transform: translateX(-50%); background: radial-gradient(ellipse, rgba(0,229,255,0.02), transparent 70%); pointer-events: none; filter: blur(100px); z-index: 0; }

  .gate-grid { display: grid; grid-template-columns: minmax(280px, 22vw) 1fr minmax(280px, 22vw); gap: 10px; flex: 1; padding: 10px; align-items: stretch; min-height: 0; position: relative; z-index: 5; }

  .gate-panel { background: rgba(8, 12, 18, 0.55); backdrop-filter: blur(12px); border: 1px solid rgba(122,160,210,0.08); border-radius: 12px; padding: 12px; display: flex; flex-direction: column; overflow: hidden; }
  .panel-header { display: flex; align-items: center; gap: 8px; padding-bottom: 8px; border-bottom: 1px solid rgba(122,160,210,0.08); flex-shrink: 0; margin-bottom: 6px; }
  .panel-title { font-size: 8px; letter-spacing: 0.25em; color: rgba(122,160,210,0.35); }
  .panel-count { font-size: 7px; letter-spacing: 0.12em; color: rgba(122,160,210,0.25); margin-left: auto; }
  .pulse-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--ok); box-shadow: 0 0 8px var(--ok); animation: pulse-beat 1.5s ease-in-out infinite; }
  @keyframes pulse-beat { 0%,100%{opacity:1} 50%{opacity:0.3} }

  .panel-scroll { flex: 1; overflow-y: auto; display: flex; flex-direction: column; gap: 6px; padding-right: 3px; }
  .panel-scroll::-webkit-scrollbar { width: 3px; }
  .panel-scroll::-webkit-scrollbar-thumb { background: rgba(122,160,210,0.1); border-radius: 2px; }

  .section { display: flex; flex-direction: column; gap: 2px; padding: 5px 0; border-bottom: 1px solid rgba(122,160,210,0.04); }
  .sec-label { font-size: 6px; letter-spacing: 0.18em; color: rgba(122,160,210,0.3); margin-bottom: 2px; }
  .sec-val { font-size: 8px; transition: color 0.3s; }

  .stat-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 4px; margin-top: 4px; }
  .stat { display: flex; flex-direction: column; gap: 1px; font-size: 8px; color: rgba(168,200,240,0.6); background: rgba(0,0,0,0.2); border: 1px solid rgba(122,160,210,0.05); border-radius: 4px; padding: 3px 4px; }
  .stat i { font-style: normal; font-size: 5.5px; letter-spacing: 0.1em; color: rgba(122,160,210,0.3); }

  .boot-log { background: rgba(0,0,0,0.2); border: 1px solid rgba(122,160,210,0.05); border-radius: 4px; padding: 6px; font-family: 'JetBrains Mono', monospace; font-size: 7.5px; line-height: 1.7; color: rgba(168,200,240,0.5); }
  .log-line { display: flex; gap: 6px; transition: color 0.3s; }
  .log-line.active { color: var(--harmos); }
  .log-line.done { color: rgba(34,197,94,0.7); }
  .log-time { color: rgba(122,160,210,0.25); flex-shrink: 0; }
  .spark-svg { width: 100%; height: 20px; }

  .trust-chain { display: flex; flex-direction: column; align-items: stretch; gap: 2px; padding: 4px 0; }
  .tc-node { font-size: 7px; letter-spacing: 0.12em; text-align: center; padding: 4px; border: 1px solid rgba(122,160,210,0.1); border-radius: 4px; color: rgba(122,160,210,0.35); background: rgba(0,0,0,0.2); transition: all 0.3s; }
  .tc-node.on { color: var(--ok); border-color: rgba(34,197,94,0.4); box-shadow: 0 0 10px rgba(34,197,94,0.15); }
  .tc-arrow { text-align: center; font-size: 8px; color: rgba(122,160,210,0.2); }

  .gate-center { display: flex; align-items: center; justify-content: center; min-height: 0; }
  .gate-inner { width: 100%; height: 100%; max-height: 96vh; background: rgba(8, 12, 18, 0.45); backdrop-filter: blur(16px); border: 1px solid rgba(122,160,210,0.1); border-radius: 16px; padding: 14px; display: flex; flex-direction: column; align-items: center; justify-content: space-between; overflow-y: auto; position: relative; }
  .gate-inner::-webkit-scrollbar { width: 3px; }
  .gate-header { text-align: center; flex-shrink: 0; margin-bottom: 6px; }
  .gate-id { font-size: 8px; letter-spacing: 0.3em; color: var(--harmos); display: block; margin-bottom: 3px; }
  .gate-title { font-size: clamp(16px, 2.2vw, 24px); margin: 0 0 4px; letter-spacing: 0.05em; }
  .gate-sub { font-size: 9px; color: rgba(168,200,240,0.4); margin: 0; max-width: 280px; }

  .glyph-matrix { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; width: 100%; max-width: 420px; }
  .glyph-card { background: none; border: none; padding: 0; cursor: pointer; position: relative; }
  .glyph-glass { position: relative; aspect-ratio: 1; background: rgba(255,255,255,0.03); backdrop-filter: blur(10px); border: 1px solid rgba(255,255,255,0.06); border-radius: 12px; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 3px; transition: all 0.3s ease; overflow: hidden; }
  .glyph-glass::before { content: ""; position: absolute; inset: 0; border-radius: 12px; padding: 1.5px; background: linear-gradient(135deg, var(--g-color), transparent 60%); -webkit-mask: linear-gradient(var(--paper) 0 0) content-box, linear-gradient(var(--paper) 0 0); mask: linear-gradient(var(--paper) 0 0) content-box, linear-gradient(var(--paper) 0 0); -webkit-mask-composite: xor; mask-composite: exclude; opacity: 0.3; transition: opacity 0.3s; pointer-events: none; }
  .glyph-card:hover .glyph-glass { transform: translateY(-2px) scale(1.03); border-color: var(--g-color); box-shadow: 0 6px 24px var(--g-glow), inset 0 0 15px var(--g-glow); }
  .glyph-card:hover .glyph-glass::before { opacity: 0.8; }
  .glyph-card.pressed .glyph-glass { background: rgba(0,0,0,0.4); border-color: var(--g-color); box-shadow: 0 0 25px var(--g-glow), inset 0 0 12px var(--g-glow); }
  .glyph-icon { width: 100%; height: 45%; display: flex; align-items: center; justify-content: center; }
  .glyph-num { font-size: 7px; color: rgba(122,160,210,0.3); letter-spacing: 0.1em; }
  .glyph-name { font-size: 5px; color: rgba(122,160,210,0.25); letter-spacing: 0.15em; }

  .sequence-track { display: flex; gap: 8px; flex-shrink: 0; margin-top: 10px; }
  .seq-slot { width: 44px; height: 44px; border-radius: 10px; border: 1px solid rgba(122,160,210,0.1); background: rgba(0,0,0,0.2); display: flex; align-items: center; justify-content: center; transition: all 0.3s; }
  .seq-slot.filled { border-color: var(--harmos); box-shadow: 0 0 12px rgba(0,229,255,0.2); background: rgba(0,229,255,0.05); }
  .seq-placeholder { font-size: 12px; color: rgba(122,160,210,0.15); }

  .gate-status { min-height: 14px; text-align: center; flex-shrink: 0; margin-top: 6px; }
  .status-text { font-size: 8px; letter-spacing: 0.15em; color: rgba(122,160,210,0.35); }
  .status-text.ok { color: var(--ok); }
  .status-text.err { color: var(--bad); }
  .gate-attempts { font-size: 7px; letter-spacing: 0.1em; color: rgba(122,160,210,0.2); flex-shrink: 0; margin-top: 2px; }

  .shake { animation: shake-anim 0.5s ease; }
  @keyframes shake-anim { 0%,100%{transform:translateX(0)} 20%{transform:translateX(-8px)} 40%{transform:translateX(8px)} 60%{transform:translateX(-4px)} 80%{transform:translateX(4px)} }
  .bloom { animation: bloom-anim 2s ease forwards; }
  @keyframes bloom-anim { 0%{filter:brightness(1)} 50%{filter:brightness(1.5)} 100%{filter:brightness(1)} }

  .portal-overlay { position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 16px; background: rgba(0,0,0,0.3); backdrop-filter: blur(20px); -webkit-backdrop-filter: blur(20px); border-radius: 16px; z-index: 10; overflow: hidden; }
  .portal-overlay.depart { animation: overlay-out 0.8s ease forwards; }
  @keyframes overlay-out { to { background: rgba(2,4,6,0.85); backdrop-filter: blur(0px); -webkit-backdrop-filter: blur(0px); } }

  .portal-stage { position: relative; width: 230px; height: 230px; display: grid; place-items: center; }
  .vring { position: absolute; border-radius: 50%; pointer-events: none; }
  .vring::before { content: ""; position: absolute; inset: 0; border-radius: 50%; }
  .vr1 { width: 224px; height: 224px; }
  .vr1::before { background: repeating-conic-gradient(from 0deg, rgba(0,229,255,0.9) 0deg 1.5deg, transparent 1.5deg 14deg); -webkit-mask: radial-gradient(farthest-side, transparent calc(100% - 7px), black calc(100% - 6px)); mask: radial-gradient(farthest-side, transparent calc(100% - 7px), black calc(100% - 6px)); animation: vault-settle-1 1.5s cubic-bezier(0.2, 0.7, 0.25, 1) forwards; filter: drop-shadow(0 0 5px rgba(0,229,255,0.6)); }
  .vr2 { width: 188px; height: 188px; }
  .vr2::before { background: repeating-conic-gradient(from 0deg, rgba(168,85,247,0.9) 0deg 1.5deg, transparent 1.5deg 10deg); -webkit-mask: radial-gradient(farthest-side, transparent calc(100% - 6px), black calc(100% - 5px)); mask: radial-gradient(farthest-side, transparent calc(100% - 6px), black calc(100% - 5px)); animation: vault-settle-2 1.5s cubic-bezier(0.2, 0.7, 0.25, 1) forwards; filter: drop-shadow(0 0 5px rgba(168,85,247,0.6)); }
  .vr3 { width: 152px; height: 152px; }
  .vr3::before { background: repeating-conic-gradient(from 0deg, rgba(245,158,11,0.95) 0deg 2deg, transparent 2deg 24deg); -webkit-mask: radial-gradient(farthest-side, transparent calc(100% - 5px), black calc(100% - 4px)); mask: radial-gradient(farthest-side, transparent calc(100% - 5px), black calc(100% - 4px)); animation: vault-settle-3 1.5s cubic-bezier(0.2, 0.7, 0.25, 1) forwards; filter: drop-shadow(0 0 5px rgba(245,158,11,0.6)); }
  @keyframes vault-settle-1 { from { transform: rotate(-540deg); opacity: 0; } 30% { opacity: 1; } to { transform: rotate(0deg); opacity: 1; } }
  @keyframes vault-settle-2 { from { transform: rotate(432deg); opacity: 0; } 30% { opacity: 1; } to { transform: rotate(0deg); opacity: 1; } }
  @keyframes vault-settle-3 { from { transform: rotate(-288deg); opacity: 0; } 30% { opacity: 1; } to { transform: rotate(0deg); opacity: 1; } }
  .depart .vring::before { animation: ring-converge 0.8s ease forwards; }
  @keyframes ring-converge { to { opacity: 0; transform: rotate(24deg) scale(1.12); } }

  .portal-logo { width: 100px; height: 100px; object-fit: contain; filter: drop-shadow(0 0 25px rgba(0,229,255,0.3)); animation: portal-pulse 1s ease-in-out infinite; }
  @keyframes portal-pulse { 0%,100%{transform:scale(1)} 50%{transform:scale(1.05)} }
  .depart .portal-logo { animation: portal-depart 0.8s ease forwards; }
  @keyframes portal-depart { 35% { opacity: 1; } to { transform: scale(2.4); opacity: 0; } }
  .portal-text { font-size: 12px; letter-spacing: 0.3em; color: var(--harmos); text-shadow: 0 0 15px rgba(0,229,255,0.5); min-height: 16px; }
  .depart .portal-text, .depart .recap-row { animation: fade-late 0.5s ease forwards; }
  @keyframes fade-late { to { opacity: 0; transform: translateY(-8px); } }

  .recap-row { display: flex; align-items: center; gap: 8px; }
  .recap-slot { display: grid; place-items: center; width: 34px; height: 24px; border: 1px solid rgba(122,160,210,0.2); border-radius: 4px; font-size: 9px; letter-spacing: 0.1em; color: rgba(122,160,210,0.35); transition: all 0.25s ease; background: rgba(8,12,18,0.4); }
  .recap-slot.filled { color: var(--rc); border-color: var(--rc); box-shadow: 0 0 12px color-mix(in srgb, var(--rc) 45%, transparent), inset 0 0 8px color-mix(in srgb, var(--rc) 20%, transparent); text-shadow: 0 0 8px var(--rc); }
  .seal { font-size: 9px; letter-spacing: 0.16em; color: rgba(34,197,94,0); margin-left: 4px; transition: color 0.3s ease, text-shadow 0.3s ease; }
  .seal.on { color: var(--ok); text-shadow: 0 0 10px rgba(34,197,94,0.6); }

  @media (prefers-reduced-motion: reduce) {
    .vring::before, .portal-logo, .depart .portal-logo, .depart .vring::before, .portal-overlay.depart { animation: none; }
  }

  @media (max-width: 900px) {
    .gate-grid { grid-template-columns: 1fr; }
    .gate-left, .gate-right { display: none; }
    .gate-inner { max-height: 100vh; padding: 10px; }
    .glyph-matrix { gap: 5px; max-width: 340px; }
    .seq-slot { width: 36px; height: 36px; }
    .gate-title { font-size: 14px; }
  }
  @media (max-width: 480px) {
    .glyph-matrix { gap: 3px; max-width: 280px; }
    .glyph-glass { border-radius: 8px; }
  }

  /* reduced-motion guard */
  @media (prefers-reduced-motion: reduce) {
    .scan-line { animation: none; }
    .pulse-dot { animation: none; }
    .shake { animation: none; }
    .bloom { animation: none; }
    .vr1::before { animation: none; }
    .vr2::before { animation: none; }
    .vr3::before { animation: none; }
    .depart .portal-text { animation: none; }
    .depart .recap-row { animation: none; }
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
  .panel-scroll, .gate-inner {
    scrollbar-width: thin;
    scrollbar-color: color-mix(in oklch, var(--ink) 24%, transparent) transparent;
  }


  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
