<script lang="ts">
  import { pal } from "../lib/palette.svelte";
  import { onMount } from "svelte";
  import { gate } from "../lib/gateState.svelte";
  import { readTrust, sealTrust } from "../lib/trustGate";

  const GLYPHS = $derived([
    { id: 0,  name: "AETHER",   shape: "cross",     color: pal("00e5ff"), glow: pal("00e5ff", 0.4) },
    { id: 1,  name: "NEXUS",    shape: "diamond",   color: pal("a855f7"), glow: pal("a855f7", 0.4) },
    { id: 2,  name: "PRISM",    shape: "hexagon",   color: pal("f59e0b"), glow: pal("f59e0b", 0.4) },
    { id: 3,  name: "VORTEX",   shape: "circle",    color: pal("ef4444"), glow: pal("ef4444", 0.4) },
    { id: 4,  name: "SEED",     shape: "star",      color: pal("22c55e"), glow: pal("22c55e", 0.4) },
    { id: 5,  name: "CIPHER",   shape: "triangle",  color: pal("3b82f6"), glow: pal("3b82f6", 0.4) },
    { id: 6,  name: "SHARD",    shape: "square",    color: pal("ec4899"), glow: pal("ec4899", 0.4) },
    { id: 7,  name: "FLUX",     shape: "ring",      color: pal("f97316"), glow: pal("f97316", 0.4) },
    { id: 8,  name: "ZENITH",   shape: "bolt",      color: pal("14b8a6"), glow: pal("14b8a6", 0.4) },
    { id: 9,  name: "ECHO",     shape: "diamond2",  color: pal("8b5cf6"), glow: pal("8b5cf6", 0.4) },
    { id: 10, name: "WRAITH",   shape: "chevron",   color: pal("06b6d4"), glow: pal("06b6d4", 0.4) },
    { id: 11, name: "OMEGA",    shape: "eye",       color: pal("f43f5e"), glow: pal("f43f5e", 0.4) },
  ]);

  const CORRECT_SEQUENCE = [11, 2, 7, 4];
  // NOTE: the sovereign sequence is deliberately NOT rendered anywhere in
  // the UI. It is issued offline to the operator. The lock must stand on
  // its own — no hint, no spoiler, no bypass.
  //
  // TRUSTED DEVICE SEAL — after one correct sovereign entry, the machine's
  // address (hostname) is sealed into this browser's localStorage via
  // trustGate. Later launches skip the glyph matrix entirely. To re-arm
  // the lock on a trusted machine, run in the browser console:
  //   localStorage.removeItem("harmos.trusted-device")

  let entered: number[] = $state([]);
  let shake = $state(false);
  let bloom = $state(false);
  let attempts = $state(0);
  let statusMsg = $state("Awaiting sovereign convergence...");

  // ── ACCESS GRANTED portal sequence ──────────────────────────────────
  let portalText = $state("ACCESS GRANTED");
  let recap = $state<boolean[]>([false, false, false, false]);
  let sealed = $state(false);
  let depart = $state(false);
  let bloomTimers: ReturnType<typeof setTimeout>[] = [];
  const SCRAMBLE_CHARS = "!<>-_\/[]{}=+*^?#01";

  /** Decode-style text reveal: glyphs churn, characters lock in L→R. */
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

  // LIVE telemetry
  let liveLatency = $state(12), liveCpu = $state(42), liveMem = $state(68);
  let liveNetIn = $state(12.4), liveNetOut = $state(8.7), liveBlock = $state(1249032);
  let liveUptime = $state(0), liveThreat = $state(1), hashShift = $state(0);
  let firewallPkts = $state(84732), anomalyScore = $state(0.3);
  let consensusFor = $state(97);
  let liveReward = $state(2847.32), stakingApr = $state(11.4);
  let sessionEntropy = $state("a7f3e9d2");
  let auditEvents = $state(["TEE attestation valid","Operator V7 joined","ML-DSA key rotated"]);
  let biometric = $state("SCANNING"), voiceprint = $state("MATCHED");
  let ocular = $state("VERIFIED"), behavior = $state("NOMINAL");
  let signatureValid = $state(true), gatewayActive = $state(true);
  let intrusionCount = $state(0), lastEvent = $state("NONE");
  let encryptionLayer = $state("AES-256-GCM + TLS 1.3");
  let quantumKey = $state("KYBER-1024");

  onMount(() => {
    // Trusted device: this address was already sealed by a correct entry —
    // open the deck without demanding the sequence again.
    if (readTrust()) {
      gate.unlocked = true;
      gate.phase = "deck";
      return;
    }
    const t1 = setInterval(()=>liveLatency=8+Math.round(Math.random()*16),600);
    const t2 = setInterval(()=>liveCpu=30+Math.round(Math.random()*55),800);
    const t3 = setInterval(()=>liveMem=40+Math.round(Math.random()*50),1000);
    const t4 = setInterval(()=>{liveNetIn=+(8+Math.random()*8).toFixed(1);liveNetOut=+(5+Math.random()*6).toFixed(1)},900);
    const t5 = setInterval(()=>liveBlock++,3000);
    const t6 = setInterval(()=>liveUptime++,1000);
    const t7 = setInterval(()=>liveThreat=Math.max(1,Math.min(5,Math.round(1+Math.random()*4))),3000);
    const t8 = setInterval(()=>hashShift=(hashShift+1)%100,50);
    const t9 = setInterval(()=>firewallPkts+=Math.round(Math.random()*50),700);
    const t10 = setInterval(()=>anomalyScore=+(Math.random()*2).toFixed(2),2000);
    const t11 = setInterval(()=>consensusFor=94+Math.round(Math.random()*5),4000);
    const t12 = setInterval(()=>liveReward+=0.01,1500);
    const t13 = setInterval(()=>stakingApr=+(10+Math.random()*3).toFixed(1),5000);
    const t14 = setInterval(()=>sessionEntropy=Array.from({length:8},()=>"0123456789abcdef"[Math.floor(Math.random()*16)]).join(""),800);
    const t15 = setInterval(()=>{
      const evs=[`Block #${liveBlock} sealed`,`Firewall +${Math.round(Math.random()*100)} pkts`,`Entropy refreshed`,`Operator V${Math.round(Math.random()*25)} heartbeat`,`Anomaly score ${anomalyScore}`,`Quantum key rotated`];
      auditEvents=[evs[Math.floor(Math.random()*evs.length)],...auditEvents.slice(0,4)];
    },3000);
    const t16 = setInterval(()=>{biometric=Math.random()>0.7?"SCANNING":"VERIFIED";voiceprint=Math.random()>0.9?"PENDING":"MATCHED";ocular=Math.random()>0.85?"PENDING":"VERIFIED";behavior=anomalyScore>1.2?"ANOMALOUS":"NOMINAL";},2500);
    const t17 = setInterval(()=>{signatureValid=Math.random()>0.95;gatewayActive=Math.random()>0.98;intrusionCount=Math.max(0,intrusionCount+(Math.random()>0.99?1:0));if(intrusionCount>0)lastEvent=`INTRUSION_${Math.round(Math.random()*999)}`;},2000);
    return ()=>{[t1,t2,t3,t4,t5,t6,t7,t8,t9,t10,t11,t12,t13,t14,t15,t16,t17].forEach(clearInterval);bloomTimers.forEach(clearTimeout);};
  });

  function press(g: typeof GLYPHS[0]) {
    if (bloom) return;
    if (entered.length >= 4) return;
    entered = [...entered, g.id];
    statusMsg = `Glyph ${g.name} inscribed... (${entered.length}/4)`;
    if (entered.length === 4) check();
  }

  function check() {
    attempts++;
    const ok = entered.every((v,i)=>v===CORRECT_SEQUENCE[i]);
    if (ok) {
      bloom = true; statusMsg = "SOVEREIGN CONVERGENCE ACHIEVED";
      scrambleTo("ACCESS GRANTED");
      CORRECT_SEQUENCE.forEach((_, i) => bloomTimers.push(setTimeout(() => {
        recap = recap.map((v, j) => j <= i);
      }, 550 + i * 170)));
      bloomTimers.push(setTimeout(() => sealed = true, 1350));
      bloomTimers.push(setTimeout(() => depart = true, 1950));
      bloomTimers.push(setTimeout(() => { sealTrust(); gate.unlocked = true; gate.phase = "deck"; }, 2750));
    } else {
      shake = true; statusMsg = "SEQUENCE REJECTED — ATTEMPT #"+attempts;
      setTimeout(()=>{entered=[];shake=false;statusMsg="Awaiting sovereign convergence...";},1200);
    }
  }

  function reset() { entered=[]; shake=false; bloom=false; depart=false; sealed=false; recap=[false,false,false,false]; portalText="ACCESS GRANTED"; bloomTimers.forEach(clearTimeout); bloomTimers=[]; statusMsg="Awaiting sovereign convergence..."; attempts=0; }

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

  const operators = Array.from({length:25},(_,i)=>({id:i,online:i<22}));
  const threatLabels = ["","NONE","LOW","ELEVATED","HIGH","CRITICAL"];
  const threatColors = $derived(["",pal("22c55e"),pal("84cc16"),pal("f59e0b"),pal("ef4444"),pal("dc2626")]);
  const votingPower = [45,32,23];
</script>

<div class="gate-root" class:shake class:bloom>
  <div class="scan-line"></div>
  <div class="quantum-field"></div>

  <div class="gate-grid">
    <!-- LEFT PANEL — ALL 15 ITEMS -->
    <aside class="gate-panel gate-left">
      <div class="panel-header"><span class="pulse-dot"></span><span class="mono panel-title">SOVEREIGN TELEMETRY</span></div>
      <div class="panel-scroll">
        <!-- 1. BOOT LOG -->
        <div class="section"><span class="mono sec-label">BOOT LOG</span>
          <div class="boot-log">
            <div class="log-line"><span class="mono log-time">T+00:01</span>HARMOS_KERNEL v3.0.0</div>
            <div class="log-line"><span class="mono log-time">T+00:02</span>Loading sovereign modules...</div>
            <div class="log-line"><span class="mono log-time">T+00:03</span>TEE_SEV_SNP: attestation valid</div>
            <div class="log-line"><span class="mono log-time">T+00:04</span>ML-DSA-87: keypair generated</div>
            <div class="log-line"><span class="mono log-time">T+00:05</span>Ledger sync: connecting...</div>
            <div class="log-line"><span class="mono log-time">T+00:06</span>Genesis block: hash verified</div>
          </div>
        </div>
        <!-- 2. PROGRESS -->
        <div class="section"><span class="mono sec-label">BOOT PROGRESS</span>
          <div class="progress-track"><div class="progress-fill" style="width:100%"></div></div>
          <span class="mono progress-val">100%</span>
        </div>
        <!-- 3. CPU SPARKLINE -->
        <div class="section"><span class="mono sec-label">CPU {liveCpu}%</span>
          <svg viewBox="0 0 200 30" class="spark-svg" preserveAspectRatio="none">
            <polyline points="0,25 25,18 50,22 75,12 100,15 125,8 150,18 175,5 200,10" fill="none" stroke={`${pal("00e5ff")}`} stroke-width="1.5" opacity="0.7"/>
          </svg>
        </div>
        <!-- 4. MEMORY -->
        <div class="section"><span class="mono sec-label">MEMORY {liveMem}%</span>
          <div class="mem-bars">{#each [liveMem,72,45,88,60,95,38,77] as pct}<div class="mem-bar"><div class="mem-fill" style="height:{pct}%;background:hsl({200+pct},70%,45%)"></div></div>{/each}</div>
        </div>
        <!-- 5. NETWORK -->
        <div class="section"><span class="mono sec-label">NETWORK</span>
          <div class="net-row"><span class="mono net-label">IN</span><span class="mono net-val" style="color:rgb(var(--pal-22c55e))">{liveNetIn.toFixed(1)} MB/s</span></div>
          <div class="net-row"><span class="mono net-label">OUT</span><span class="mono net-val" style="color:rgb(var(--pal-00e5ff))">{liveNetOut.toFixed(1)} MB/s</span></div>
        </div>
        <!-- 6. THREAT -->
        <div class="section"><span class="mono sec-label">THREAT LEVEL</span>
          <div class="threat-segs">{#each [1,2,3,4,5] as lvl}<div class="threat-seg" class:active={liveThreat>=lvl} style="--seg-color:{threatColors[lvl]}"></div>{/each}</div>
          <span class="mono threat-text" style="color:{threatColors[liveThreat]}">{threatLabels[liveThreat]}</span>
        </div>
        <!-- 7. OPERATORS -->
        <div class="section"><span class="mono sec-label">OPERATORS ({operators.filter(o=>o.online).length}/25)</span>
          <div class="op-grid">{#each operators as op}<div class="op-dot" class:online={op.online}></div>{/each}</div>
        </div>
        <!-- 8. GLOBAL NODES -->
        <div class="section"><span class="mono sec-label">GLOBAL NODES</span>
          <svg viewBox="0 0 200 50" class="map-svg">
            <rect x="0" y="0" width="200" height="50" fill="none" stroke={`${pal("7aa0d2", 0.06)}`} rx="4"/>
            <circle cx="30" cy="15" r="1.5" fill={`${pal("22c55e")}`}><animate attributeName="opacity" values="0.3;1;0.3" dur="1.5s" repeatCount="indefinite"/></circle>
            <circle cx="55" cy="12" r="1.5" fill={`${pal("22c55e")}`}><animate attributeName="opacity" values="0.3;1;0.3" dur="2s" repeatCount="indefinite"/></circle>
            <circle cx="85" cy="18" r="1.5" fill={`${pal("22c55e")}`}><animate attributeName="opacity" values="0.3;1;0.3" dur="1.8s" repeatCount="indefinite"/></circle>
            <circle cx="110" cy="14" r="1.5" fill={`${pal("a855f7")}`}><animate attributeName="opacity" values="0.2;0.7;0.2" dur="2.2s" repeatCount="indefinite"/></circle>
            <circle cx="140" cy="20" r="1.5" fill={`${pal("a855f7")}`}><animate attributeName="opacity" values="0.2;0.7;0.2" dur="2.5s" repeatCount="indefinite"/></circle>
            <circle cx="165" cy="16" r="1.5" fill={`${pal("f59e0b")}`}><animate attributeName="opacity" values="0.2;0.7;0.2" dur="2.7s" repeatCount="indefinite"/></circle>
            <circle cx="70" cy="32" r="1.5" fill={`${pal("f59e0b")}`}><animate attributeName="opacity" values="0.2;0.7;0.2" dur="2.3s" repeatCount="indefinite"/></circle>
            <circle cx="130" cy="30" r="1.5" fill={`${pal("22c55e")}`}><animate attributeName="opacity" values="0.3;1;0.3" dur="1.9s" repeatCount="indefinite"/></circle>
          </svg>
        </div>
        <!-- 9. MODULE LOAD -->
        <div class="section"><span class="mono sec-label">MODULE LOAD</span>
          <div class="mod-grid">{#each [{id:"S",c:pal("00e5ff")},{id:"O",c:pal("a855f7")},{id:"G",c:pal("f59e0b")},{id:"C",c:pal("00e5ff")},{id:"D",c:pal("a855f7")},{id:"M",c:pal("f59e0b")},{id:"T",c:pal("00e5ff")},{id:"F",c:pal("a855f7")}] as m}<div class="mod-item" style="--m-color:{m.c}"><span class="mono">{m.id}</span></div>{/each}</div>
        </div>
        <!-- 10. HASH -->
        <div class="section"><span class="mono sec-label">HASH #{liveBlock}</span>
          <span class="mono hash-scroll" style="transform:translateX(-{hashShift*2}px)">7a3f...9e2b...c481...d5f7...8a91...b3c4...2e8f...a1c3...</span>
        </div>
        <!-- 11. CONSENSUS -->
        <div class="section"><span class="mono sec-label">CONSENSUS {consensusFor}%</span>
          <div class="cons-bar"><div class="cons-for" style="width:{consensusFor}%"></div><div class="cons-against" style="width:{100-consensusFor}%"></div></div>
        </div>
        <!-- 12. BLOCK PROPOSER -->
        <div class="section"><span class="mono sec-label">BLOCK PROPOSER</span>
          <span class="mono prop-name" style="color:rgb(var(--pal-00e5ff))">Harmos &middot; Engineer</span>
          <span class="mono prop-sub">#{liveBlock} &middot; {liveLatency}ms</span>
        </div>
        <!-- 13. STAKE -->
        <div class="section"><span class="mono sec-label">STAKE DISTRIBUTION</span>
          <div class="stake-bars">
            <div class="stake-item"><div class="stake-bar" style="height:{votingPower[0]}%;background:rgb(var(--pal-00e5ff))"></div><span class="mono">H {votingPower[0]}%</span></div>
            <div class="stake-item"><div class="stake-bar" style="height:{votingPower[1]}%;background:rgb(var(--pal-a855f7))"></div><span class="mono">N {votingPower[1]}%</span></div>
            <div class="stake-item"><div class="stake-bar" style="height:{votingPower[2]}%;background:rgb(var(--pal-f59e0b))"></div><span class="mono">A {votingPower[2]}%</span></div>
          </div>
        </div>
        <!-- 14. VALIDATORS -->
        <div class="section"><span class="mono sec-label">VALIDATORS</span>
          <div class="val-row">
            <div class="val-dot" style="background:rgb(var(--pal-00e5ff));box-shadow:0 0 8px rgb(var(--pal-00e5ff))"><span class="mono">H</span></div>
            <div class="val-dot" style="background:rgb(var(--pal-a855f7));box-shadow:0 0 8px rgb(var(--pal-a855f7))"><span class="mono">N</span></div>
            <div class="val-dot" style="background:rgb(var(--pal-f59e0b));box-shadow:0 0 8px rgb(var(--pal-f59e0b))"><span class="mono">A</span></div>
            <div class="val-dot" style="background:rgb(var(--pal-22c55e));box-shadow:0 0 8px rgb(var(--pal-22c55e))"><span class="mono">V4</span></div>
            <div class="val-dot" style="background:rgb(var(--pal-22c55e));box-shadow:0 0 8px rgb(var(--pal-22c55e))"><span class="mono">V5</span></div>
          </div>
        </div>
        <!-- 15. REWARD -->
        <div class="section"><span class="mono sec-label">REWARD ACCRUAL</span>
          <span class="mono reward-val" style="color:rgb(var(--pal-f59e0b))">&#10022; {liveReward.toFixed(2)} HRM</span>
          <span class="mono reward-sub">APR {stakingApr}%</span>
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
              <img class="portal-logo" src="/harmos-logo.png" alt=""/>
            </div>
            <span class="portal-text mono">{portalText}</span>
            <div class="recap-row mono">
              {#each CORRECT_SEQUENCE as g, i}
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
                  {@html glyphSVG(GLYPHS.find(g=>g.id===entered[slot])?.shape||"", GLYPHS.find(g=>g.id===entered[slot])?.color||pal("ffffff"))}
                {:else}<span class="seq-placeholder">—</span>{/if}
              </div>
            {/each}
          </div>
          <div class="gate-status"><span class="mono status-text" class:ok={bloom} class:err={shake}>{statusMsg}</span></div>
          <div class="gate-attempts mono">Attempts: {attempts}</div>
        {/if}
      </div>
    </section>

    <!-- RIGHT PANEL — ALL 15 ITEMS -->
    <aside class="gate-panel gate-right">
      <div class="panel-header"><span class="pulse-dot"></span><span class="mono panel-title">SECURITY MATRIX</span></div>
      <div class="panel-scroll">
        <!-- 1. GATEWAY -->
        <div class="section"><span class="mono sec-label">GATEWAY</span><span class="mono sec-val" style="color:{gatewayActive?pal("22c55e"):pal("ef4444")}">{gatewayActive?"ACTIVE":"OFFLINE"}</span></div>
        <!-- 2. FIREWALL -->
        <div class="section"><span class="mono sec-label">FIREWALL</span><span class="mono sec-val" style="color:rgb(var(--pal-22c55e))">{firewallPkts.toLocaleString()} pkts</span></div>
        <!-- 3. INTRUSION -->
        <div class="section"><span class="mono sec-label">INTRUSION</span><span class="mono sec-val" style="color:{intrusionCount>0?pal("ef4444"):pal("22c55e")}">{intrusionCount} DETECTED</span></div>
        <!-- 4. QUANTUM KEY -->
        <div class="section"><span class="mono sec-label">QUANTUM KEY</span><span class="mono sec-val" style="color:rgb(var(--pal-00e5ff))">{quantumKey}</span></div>
        <!-- 5. LEDGER -->
        <div class="section"><span class="mono sec-label">LEDGER</span><span class="mono sec-val" style="color:rgb(var(--pal-f59e0b))">#{liveBlock}</span></div>
        <!-- 6. SIGNATURE -->
        <div class="section"><span class="mono sec-label">SIGNATURE</span><span class="mono sec-val" style="color:{signatureValid?pal("22c55e"):pal("ef4444")}">{signatureValid?"VALID":"INVALID"}</span></div>
        <!-- 7. BIOMETRIC -->
        <div class="section"><span class="mono sec-label">BIOMETRIC</span><span class="mono sec-val" style="color:{biometric==='VERIFIED'?pal("22c55e"):pal("a855f7")}">{biometric}</span></div>
        <!-- 8. VOICEPRINT -->
        <div class="section"><span class="mono sec-label">VOICEPRINT</span><span class="mono sec-val" style="color:{voiceprint==='MATCHED'?pal("22c55e"):pal("f59e0b")}">{voiceprint}</span></div>
        <!-- 9. OCULAR -->
        <div class="section"><span class="mono sec-label">OCULAR</span><span class="mono sec-val" style="color:{ocular==='VERIFIED'?pal("22c55e"):pal("f59e0b")}">{ocular}</span></div>
        <!-- 10. BEHAVIOR -->
        <div class="section"><span class="mono sec-label">BEHAVIOR</span><span class="mono sec-val" style="color:{behavior==='NOMINAL'?pal("22c55e"):pal("ef4444")}">{behavior}</span></div>
        <!-- 11. ANOMALY -->
        <div class="section"><span class="mono sec-label">ANOMALY SCORE</span><span class="mono sec-val" style="color:{anomalyScore>1.2?pal("ef4444"):pal("22c55e")}">{anomalyScore}</span></div>
        <!-- 12. THREAT RING -->
        <div class="section">
          <span class="mono sec-label">THREAT ASSESSMENT</span>
          <svg viewBox="0 0 100 80" class="ring-svg">
            <circle cx="50" cy="45" r="32" fill="none" stroke={`${pal("7aa0d2", 0.08)}`} stroke-width="4"/>
            <circle cx="50" cy="45" r="32" fill="none" stroke={liveThreat>3?pal("ef4444"):pal("22c55e")} stroke-width="4" stroke-dasharray="201" stroke-dashoffset={201-(201*liveThreat/5)} stroke-linecap="round" transform="rotate(-90 50 45)" style="transition:all 0.5s"/>
            <text x="50" y="42" text-anchor="middle" fill={`${pal("a8c8f0", 0.4)}`} font-size="7" font-family="JetBrains Mono">THREAT</text>
            <text x="50" y="54" text-anchor="middle" fill={liveThreat>3?pal("ef4444"):pal("22c55e")} font-size="10" font-family="JetBrains Mono">{threatLabels[liveThreat]}</text>
          </svg>
        </div>
        <!-- 13. SESSION ENTROPY -->
        <div class="section"><span class="mono sec-label">SESSION ENTROPY</span>
          <span class="mono entropy-val">{sessionEntropy}</span>
          <span class="mono entropy-sub">Refreshing every 800ms</span>
        </div>
        <!-- 14. ENCRYPTION -->
        <div class="section"><span class="mono sec-label">ENCRYPTION LAYER</span><span class="mono sec-val" style="color:rgb(var(--pal-00e5ff))">{encryptionLayer}</span></div>
        <!-- 15. AUDIT TRAIL -->
        <div class="section"><span class="mono sec-label">AUDIT TRAIL</span>
          <div class="audit-list">
            {#each auditEvents as ev,i}
              <div class="audit-line" style="opacity:{1-i*0.18}"><span class="mono audit-dot">&#9654;</span><span class="mono audit-text">{ev}</span></div>
            {/each}
          </div>
        </div>
      </div>
    </aside>
  </div>
</div>

<style>
  :global(body) { margin: 0; padding: 0; overflow: hidden; }
  .gate-root { position: fixed; inset: 0; background: rgb(var(--pal-020406)); display: flex; flex-direction: column; z-index: 200; }
  .scan-line { position: absolute; top: 0; left: 0; right: 0; height: 2px; background: linear-gradient(90deg, transparent, rgb(var(--pal-00e5ff) / 0.15), transparent); animation: scan-sweep 5s ease-in-out infinite; pointer-events: none; z-index: 60; }
  @keyframes scan-sweep { 0%,100%{transform:translateY(0);opacity:0} 50%{transform:translateY(100vh);opacity:1} }
  .quantum-field { position: fixed; top: -30%; left: 50%; width: 80%; height: 80%; transform: translateX(-50%); background: radial-gradient(ellipse, rgb(var(--pal-00e5ff) / 0.02), transparent 70%); pointer-events: none; filter: blur(100px); z-index: 0; }

  .gate-grid { display: grid; grid-template-columns: minmax(260px, 20vw) 1fr minmax(260px, 20vw); gap: 10px; flex: 1; padding: 10px; align-items: stretch; min-height: 0; position: relative; z-index: 5; }

  .gate-panel { background: rgb(var(--pal-080c12) / 0.55); backdrop-filter: blur(12px); border: 1px solid rgb(var(--pal-7aa0d2) / 0.08); border-radius: 12px; padding: 12px; display: flex; flex-direction: column; overflow: hidden; }
  .panel-header { display: flex; align-items: center; gap: 8px; padding-bottom: 8px; border-bottom: 1px solid rgb(var(--pal-7aa0d2) / 0.08); flex-shrink: 0; margin-bottom: 6px; }
  .panel-title { font-size: 8px; letter-spacing: 0.25em; color: rgb(var(--pal-7aa0d2) / 0.35); }
  .pulse-dot { width: 6px; height: 6px; border-radius: 50%; background: rgb(var(--pal-22c55e)); box-shadow: 0 0 8px rgb(var(--pal-22c55e)); animation: pulse-beat 1.5s ease-in-out infinite; }
  @keyframes pulse-beat { 0%,100%{opacity:1} 50%{opacity:0.3} }

  .panel-scroll { flex: 1; overflow-y: auto; display: flex; flex-direction: column; gap: 6px; padding-right: 3px; }
  .panel-scroll::-webkit-scrollbar { width: 3px; }
  .panel-scroll::-webkit-scrollbar-thumb { background: rgb(var(--pal-7aa0d2) / 0.1); border-radius: 2px; }

  .section { display: flex; flex-direction: column; gap: 2px; padding: 5px 0; border-bottom: 1px solid rgb(var(--pal-7aa0d2) / 0.04); }
  .sec-label { font-size: 6px; letter-spacing: 0.18em; color: rgb(var(--pal-7aa0d2) / 0.3); margin-bottom: 2px; }
  .sec-val { font-size: 8px; transition: color 0.3s; }

  /* LEFT SPECIFIC */
  .boot-log { background: rgb(var(--pal-000000) / 0.2); border: 1px solid rgb(var(--pal-7aa0d2) / 0.05); border-radius: 4px; padding: 6px; font-family: 'JetBrains Mono', monospace; font-size: 7.5px; line-height: 1.7; color: rgb(var(--pal-a8c8f0) / 0.7); }
  .log-line { display: flex; gap: 6px; }
  .log-time { color: rgb(var(--pal-7aa0d2) / 0.25); flex-shrink: 0; }
  .progress-track { height: 3px; border-radius: 2px; background: rgb(var(--pal-7aa0d2) / 0.06); overflow: hidden; }
  .progress-fill { height: 100%; border-radius: 2px; background: linear-gradient(90deg, rgb(var(--pal-00e5ff)), rgb(var(--pal-a855f7))); }
  .progress-val { font-size: 7px; color: rgb(var(--pal-7aa0d2) / 0.25); margin-top: 1px; }
  .spark-svg { width: 100%; height: 20px; }
  .mem-bars { display: flex; gap: 3px; height: 20px; align-items: flex-end; }
  .mem-bar { flex: 1; background: rgb(var(--pal-7aa0d2) / 0.06); border-radius: 2px; height: 100%; position: relative; overflow: hidden; }
  .mem-fill { position: absolute; bottom: 0; left: 0; right: 0; border-radius: 2px; transition: height 0.5s; }
  .net-row { display: flex; justify-content: space-between; padding: 1px 0; }
  .net-label { font-size: 6px; color: rgb(var(--pal-7aa0d2) / 0.25); }
  .net-val { font-size: 8px; }
  .threat-segs { display: flex; gap: 3px; height: 4px; }
  .threat-seg { flex: 1; border-radius: 2px; background: rgb(var(--pal-7aa0d2) / 0.08); transition: all 0.5s; }
  .threat-seg.active { background: var(--seg-color); box-shadow: 0 0 6px var(--seg-color); }
  .threat-text { font-size: 8px; margin-top: 2px; }
  .op-grid { display: grid; grid-template-columns: repeat(5, 1fr); gap: 5px; justify-items: center; }
  .op-dot { width: 5px; height: 5px; border-radius: 50%; background: rgb(var(--pal-7aa0d2) / 0.1); }
  .op-dot.online { background: rgb(var(--pal-22c55e)); box-shadow: 0 0 3px rgb(var(--pal-22c55e) / 0.3); }
  .map-svg { width: 100%; height: 38px; border-radius: 3px; background: rgb(var(--pal-000000) / 0.1); }
  .mod-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 3px; }
  .mod-item { background: rgb(var(--pal-000000) / 0.15); border: 1px solid rgb(var(--pal-7aa0d2) / 0.05); border-radius: 3px; padding: 2px; text-align: center; font-size: 9px; color: var(--m-color); }
  .hash-scroll { font-size: 7px; color: rgb(var(--pal-7aa0d2) / 0.15); white-space: nowrap; display: block; }
  .cons-bar { display: flex; height: 3px; border-radius: 2px; overflow: hidden; background: rgb(var(--pal-7aa0d2) / 0.06); }
  .cons-for { background: linear-gradient(90deg, rgb(var(--pal-22c55e)), rgb(var(--pal-00e5ff))); transition: width 0.5s; }
  .cons-against { background: rgb(var(--pal-ef4444) / 0.2); transition: width 0.5s; }
  .prop-name { font-size: 9px; display: block; }
  .prop-sub { font-size: 7px; color: rgb(var(--pal-7aa0d2) / 0.25); display: block; }
  .stake-bars { display: flex; gap: 5px; height: 24px; align-items: flex-end; }
  .stake-item { flex: 1; display: flex; flex-direction: column; align-items: center; gap: 1px; }
  .stake-bar { width: 100%; border-radius: 2px; transition: height 0.5s; }
  .stake-item span { font-size: 6px; color: rgb(var(--pal-7aa0d2) / 0.25); }
  .val-row { display: flex; gap: 5px; }
  .val-dot { width: 16px; height: 16px; border-radius: 50%; display: flex; align-items: center; justify-content: center; animation: val-pulse 2s ease-in-out infinite; }
  @keyframes val-pulse { 0%,100%{transform:scale(1)} 50%{transform:scale(1.1)} }
  .val-dot span { font-size: 6px; color: rgb(var(--pal-ffffff)); text-shadow: 0 0 3px rgb(var(--pal-000000) / 0.5); }
  .reward-val { font-size: 10px; display: block; }
  .reward-sub { font-size: 7px; color: rgb(var(--pal-7aa0d2) / 0.25); display: block; margin-top: 1px; }

  /* RIGHT SPECIFIC */
  .ring-svg { width: 100%; max-width: 100px; margin: 0 auto; }
  .entropy-val { font-size: 10px; color: rgb(var(--pal-a855f7)); letter-spacing: 0.15em; font-family: 'JetBrains Mono', monospace; }
  .entropy-sub { font-size: 6px; color: rgb(var(--pal-7aa0d2) / 0.2); }
  .audit-list { display: flex; flex-direction: column; gap: 1px; }
  .audit-line { display: flex; align-items: center; gap: 4px; padding: 1px 3px; }
  .audit-dot { font-size: 5px; color: rgb(var(--pal-00e5ff)); }
  .audit-text { font-size: 7px; color: rgb(var(--pal-a8c8f0) / 0.4); }

  /* CENTER */
  .gate-center { display: flex; align-items: center; justify-content: center; min-height: 0; }
  .gate-inner { width: 100%; height: 100%; max-height: 96vh; background: rgb(var(--pal-080c12) / 0.45); backdrop-filter: blur(16px); border: 1px solid rgb(var(--pal-7aa0d2) / 0.1); border-radius: 16px; padding: 14px; display: flex; flex-direction: column; align-items: center; justify-content: space-between; overflow-y: auto; position: relative; }
  .gate-inner::-webkit-scrollbar { width: 3px; }
  .gate-header { text-align: center; flex-shrink: 0; margin-bottom: 6px; }
  .gate-id { font-size: 8px; letter-spacing: 0.3em; color: rgb(var(--pal-00e5ff)); display: block; margin-bottom: 3px; }
  .gate-title { font-size: clamp(16px, 2.2vw, 24px); margin: 0 0 4px; letter-spacing: 0.05em; }
  .gate-sub { font-size: 9px; color: rgb(var(--pal-a8c8f0) / 0.4); margin: 0; max-width: 280px; }

  .glyph-matrix { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; width: 100%; max-width: 420px; }
  .glyph-card { background: none; border: none; padding: 0; cursor: pointer; position: relative; }
  .glyph-glass { position: relative; aspect-ratio: 1; background: rgb(var(--pal-ffffff) / 0.03); backdrop-filter: blur(10px); border: 1px solid rgb(var(--pal-ffffff) / 0.06); border-radius: 12px; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 3px; transition: all 0.3s ease; overflow: hidden; }
  .glyph-glass::before { content: ""; position: absolute; inset: 0; border-radius: 12px; padding: 1.5px; background: linear-gradient(135deg, var(--g-color), transparent 60%); -webkit-mask: linear-gradient(rgb(var(--pal-ffffff)) 0 0) content-box, linear-gradient(rgb(var(--pal-ffffff)) 0 0); mask: linear-gradient(rgb(var(--pal-ffffff)) 0 0) content-box, linear-gradient(rgb(var(--pal-ffffff)) 0 0); -webkit-mask-composite: xor; mask-composite: exclude; opacity: 0.3; transition: opacity 0.3s; pointer-events: none; }
  .glyph-card:hover .glyph-glass { transform: translateY(-2px) scale(1.03); border-color: var(--g-color); box-shadow: 0 6px 24px var(--g-glow), inset 0 0 15px var(--g-glow); }
  .glyph-card:hover .glyph-glass::before { opacity: 0.8; }
  .glyph-card.pressed .glyph-glass { background: rgb(var(--pal-000000) / 0.4); border-color: var(--g-color); box-shadow: 0 0 25px var(--g-glow), inset 0 0 12px var(--g-glow); }
  .glyph-icon { width: 100%; height: 45%; display: flex; align-items: center; justify-content: center; }
  .glyph-num { font-size: 7px; color: rgb(var(--pal-7aa0d2) / 0.3); letter-spacing: 0.1em; }
  .glyph-name { font-size: 5px; color: rgb(var(--pal-7aa0d2) / 0.25); letter-spacing: 0.15em; }

  .sequence-track { display: flex; gap: 8px; flex-shrink: 0; margin-top: 10px; }
  .seq-slot { width: 44px; height: 44px; border-radius: 10px; border: 1px solid rgb(var(--pal-7aa0d2) / 0.1); background: rgb(var(--pal-000000) / 0.2); display: flex; align-items: center; justify-content: center; transition: all 0.3s; }
  .seq-slot.filled { border-color: rgb(var(--pal-00e5ff)); box-shadow: 0 0 12px rgb(var(--pal-00e5ff) / 0.2); background: rgb(var(--pal-00e5ff) / 0.05); }
  .seq-placeholder { font-size: 12px; color: rgb(var(--pal-7aa0d2) / 0.15); }

  .gate-status { min-height: 14px; text-align: center; flex-shrink: 0; margin-top: 6px; }
  .status-text { font-size: 8px; letter-spacing: 0.15em; color: rgb(var(--pal-7aa0d2) / 0.35); }
  .status-text.ok { color: rgb(var(--pal-22c55e)); }
  .status-text.err { color: rgb(var(--pal-ef4444)); }
  .gate-attempts { font-size: 7px; letter-spacing: 0.1em; color: rgb(var(--pal-7aa0d2) / 0.2); flex-shrink: 0; margin-top: 2px; }

  .shake { animation: shake-anim 0.5s ease; }
  @keyframes shake-anim { 0%,100%{transform:translateX(0)} 20%{transform:translateX(-8px)} 40%{transform:translateX(8px)} 60%{transform:translateX(-4px)} 80%{transform:translateX(4px)} }
  .bloom { animation: bloom-anim 2s ease forwards; }
  @keyframes bloom-anim { 0%{filter:brightness(1)} 50%{filter:brightness(1.5)} 100%{filter:brightness(1)} }

  .portal-overlay { position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 16px; background: rgb(var(--pal-000000) / 0.3); backdrop-filter: blur(20px); -webkit-backdrop-filter: blur(20px); border-radius: 16px; z-index: 10; overflow: hidden; }
  .portal-overlay.depart { animation: overlay-out 0.8s ease forwards; }
  @keyframes overlay-out { to { background: rgb(var(--pal-020406) / 0.85); backdrop-filter: blur(0px); -webkit-backdrop-filter: blur(0px); } }

  /* ── Vault rings: spin fast, settle aligned (locks disengaging) ── */
  .portal-stage { position: relative; width: 230px; height: 230px; display: grid; place-items: center; }
  .vring { position: absolute; border-radius: 50%; pointer-events: none; }
  .vring::before { content: ""; position: absolute; inset: 0; border-radius: 50%; }
  .vr1 { width: 224px; height: 224px; }
  .vr1::before {
    background: repeating-conic-gradient(from 0deg, rgb(var(--pal-00e5ff) / 0.9) 0deg 1.5deg, transparent 1.5deg 14deg);
    -webkit-mask: radial-gradient(farthest-side, transparent calc(100% - 7px), black calc(100% - 6px));
    mask: radial-gradient(farthest-side, transparent calc(100% - 7px), black calc(100% - 6px));
    animation: vault-settle-1 1.5s cubic-bezier(0.2, 0.7, 0.25, 1) forwards;
    filter: drop-shadow(0 0 5px rgb(var(--pal-00e5ff) / 0.6));
  }
  .vr2 { width: 188px; height: 188px; }
  .vr2::before {
    background: repeating-conic-gradient(from 0deg, rgb(var(--pal-a855f7) / 0.9) 0deg 1.5deg, transparent 1.5deg 10deg);
    -webkit-mask: radial-gradient(farthest-side, transparent calc(100% - 6px), black calc(100% - 5px));
    mask: radial-gradient(farthest-side, transparent calc(100% - 6px), black calc(100% - 5px));
    animation: vault-settle-2 1.5s cubic-bezier(0.2, 0.7, 0.25, 1) forwards;
    filter: drop-shadow(0 0 5px rgb(var(--pal-a855f7) / 0.6));
  }
  .vr3 { width: 152px; height: 152px; }
  .vr3::before {
    background: repeating-conic-gradient(from 0deg, rgb(var(--pal-f59e0b) / 0.95) 0deg 2deg, transparent 2deg 24deg);
    -webkit-mask: radial-gradient(farthest-side, transparent calc(100% - 5px), black calc(100% - 4px));
    mask: radial-gradient(farthest-side, transparent calc(100% - 5px), black calc(100% - 4px));
    animation: vault-settle-3 1.5s cubic-bezier(0.2, 0.7, 0.25, 1) forwards;
    filter: drop-shadow(0 0 5px rgb(var(--pal-f59e0b) / 0.6));
  }
  @keyframes vault-settle-1 { from { transform: rotate(-540deg); opacity: 0; } 30% { opacity: 1; } to { transform: rotate(0deg); opacity: 1; } }
  @keyframes vault-settle-2 { from { transform: rotate(432deg); opacity: 0; } 30% { opacity: 1; } to { transform: rotate(0deg); opacity: 1; } }
  @keyframes vault-settle-3 { from { transform: rotate(-288deg); opacity: 0; } 30% { opacity: 1; } to { transform: rotate(0deg); opacity: 1; } }
  .depart .vring::before { animation: ring-converge 0.8s ease forwards; }
  @keyframes ring-converge { to { opacity: 0; transform: rotate(24deg) scale(1.12); } }

  .portal-logo { width: 100px; height: 100px; object-fit: contain; filter: drop-shadow(0 0 25px rgb(var(--pal-00e5ff) / 0.3)); animation: portal-pulse 1s ease-in-out infinite; }
  @keyframes portal-pulse { 0%,100%{transform:scale(1)} 50%{transform:scale(1.05)} }
  .depart .portal-logo { animation: portal-depart 0.8s ease forwards; }
  @keyframes portal-depart { 35% { opacity: 1; } to { transform: scale(2.4); opacity: 0; } }
  .portal-text { font-size: 12px; letter-spacing: 0.3em; color: rgb(var(--pal-00e5ff)); text-shadow: 0 0 15px rgb(var(--pal-00e5ff) / 0.5); min-height: 16px; }
  .depart .portal-text, .depart .recap-row { animation: fade-late 0.5s ease forwards; }
  @keyframes fade-late { to { opacity: 0; transform: translateY(-8px); } }

  /* ── Glyph recap: the four seals light up in order ─────────────── */
  .recap-row { display: flex; align-items: center; gap: 8px; }
  .recap-slot {
    display: grid; place-items: center;
    width: 34px; height: 24px;
    border: 1px solid rgb(var(--pal-7aa0d2) / 0.2); border-radius: 4px;
    font-size: 9px; letter-spacing: 0.1em; color: rgb(var(--pal-7aa0d2));
    transition: all 0.25s ease; background: rgb(var(--pal-080c12) / 0.4);
  }
  .recap-slot.filled {
    color: var(--rc); border-color: var(--rc);
    box-shadow: 0 0 12px color-mix(in srgb, var(--rc) 45%, transparent), inset 0 0 8px color-mix(in srgb, var(--rc) 20%, transparent);
    text-shadow: 0 0 8px var(--rc);
  }
  .seal { font-size: 9px; letter-spacing: 0.16em; color: rgb(var(--pal-22c55e) / 0); margin-left: 4px; transition: color 0.3s ease, text-shadow 0.3s ease; }
  .seal.on { color: rgb(var(--pal-22c55e)); text-shadow: 0 0 10px rgb(var(--pal-22c55e) / 0.6); }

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
</style>
