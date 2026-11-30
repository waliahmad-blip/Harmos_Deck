<script lang="ts">
  import { pal } from "../lib/palette.svelte";
  import { onMount } from "svelte";
  import { gate } from "../lib/gateState.svelte";
  import { link, startLive } from "../lib/live.svelte";
  import { liveStats, moduleHealth, moduleAuth, primaryTrendLabel, startModuleStats, statHistory } from "../lib/moduleStats.svelte";
  import { bootCard } from "../lib/bootState";
  import ProofPanel from "./ProofPanel.svelte";
  import BootStatusPanel from "./BootStatusPanel.svelte";

  // Nine movements (founder order, 2026-11-15; the status movement was added later): present tense, the complete
  // system. Operational status lives on each module's own screen, not here.
  const BEATS = [
    { kicker:"THE PROBLEM", title:"Agents Now Spend Money. Who Checks Them?", body:"Autonomous agents place orders, pay invoices, and book freight without a human in the loop. When a transaction fails, an agent's internal log is just an unverified claim. Neither a court, an insurer, nor a customs officer can prove what actually happened.", accent:"red" },
    { kicker:"THE PLATFORM", title:"The Court, Notary, and Escrow for Machine Deals", body:"Harmos is the independent verification layer for autonomous commerce. Every material action produces a cryptographically signed receipt, linked into a tamper-evident ledger that any counterparty or regulator can audit without asking us for permission.", accent:"cyan" },
    { kicker:"HOW TRUST WORKS", title:"Independent Checks Before Anything Executes", body:"No single system acts unchecked. Harmos drafts the action, Noorix stress-tests it for flaws, and Aegis enforces hard safety and compliance rules. Execution requires a two-of-three majority, and Aegis holds an absolute veto to block any non-compliant action before it leaves the system.", accent:"violet" },
    { kicker:"SIGNED, NOT ASSERTED", title:"Proof Built to Outlast Quantum Computing", body:"Every receipt is sealed using ML-DSA-87, a NIST-standardized post-quantum signature algorithm. Any auditor, court, or counterparty with the public key can independently verify a receipt's authenticity today and decades from now.", accent:"amber" },
    { kicker:"PHYSICAL GOODS", title:"Physical Goods, Digital Proof", body:"A shipping container crossing a port generates the same verifiable proof as a wire transfer. Stamp binds each shipment to a tamper-evident physical tag and seals every custody handoff as a signed receipt.", accent:"cyan" },
    { kicker:"GLOBAL SUPPLY CHAIN", title:"Cross-Border Trade, Sealed End to End", body:"Every transfer across ports, customs brokers, and freight carriers is recorded as a signed receipt. A complete, verifiable chain of custody travels with the cargo from factory floor to final destination.", accent:"amber" },
    { kicker:"PAYMENTS BETWEEN MACHINES", title:"Automated Escrow for Autonomous Trade", body:"Orders placed on Agora lock funds in escrow through Custodian, while Machina verifies each agent's identity and settlement authority. Funds release automatically only when signed delivery or completion receipts satisfy the contract terms.", accent:"violet" },
    { kicker:"INDEPENDENTLY VERIFIABLE", title:"Independently Verifiable by Design", body:"Every receipt is cryptographically signed, chained, and anchored to independent external ledgers so its timestamp and integrity can never be altered retroactively. Every view clearly labels its data source, allowing you to audit the entire record without trusting Harmos.", accent:"cyan" },
    { kicker:"OBSERVE FREE, ACT VERIFIED", title:"Inspect Openly. Act With Verified Identity.", body:"Anyone can inspect receipts, ledgers, and module activity without signing in. Actions that commit funds, authorize withdrawals, or bind a counterparty require a verified cryptographic identity and full policy approval.", accent:"white" },
    { kicker:"START HERE", title:"Check a Receipt Yourself, Right Now", body:"Open the public verifier, paste any Harmos receipt, and confirm its post-quantum signature and timestamp in your own browser. Nothing is uploaded and no account is needed. Export the result as a proof bundle for an auditor, an insurer, or a customs officer.", accent:"white" },
  ];

  // key = the status engine's pull id (moduleStats PULLS); null = no pull exists
  const MODULES = $derived([
    {id:"S",name:"Synod",key:"synod",role:"POLICY & RULES",color:pal("00e5ff")},
    {id:"O",name:"Oracle",key:"oracle",role:"DATA FEEDS",color:pal("a855f7")},
    {id:"G",name:"Genesis",key:"genesis",role:"ISSUANCE",color:pal("f59e0b")},
    {id:"C",name:"Citadel",key:"citadel",role:"KEY VAULT",color:pal("00e5ff")},
    {id:"D",name:"Conduit",key:"conduit",role:"SECURE CHANNELS",color:pal("a855f7")},
    {id:"M",name:"Machina",key:"machina",role:"IDENTITY & SETTLEMENT",color:pal("f59e0b")},
    {id:"T",name:"Stamp",key:"stamp",role:"CARGO SEALING",color:pal("00e5ff")},
    {id:"F",name:"Fleet",key:"realm",role:"AGENT CONTROLS",color:pal("a855f7")},
    {id:"N",name:"Sentinel",key:"sentinel",role:"MONITORING",color:pal("ef4444")},
    {id:"V",name:"Verdict",key:"verdict",role:"DISPUTES",color:pal("00e5ff")},
    {id:"U",name:"Custodian",key:"custodian",role:"ESCROW",color:pal("f59e0b")},
    {id:"H",name:"Herald",key:"herald",role:"PUBLIC PROOFS",color:pal("a855f7")},
    {id:"A",name:"Agora",key:"agora",role:"MARKETPLACE",color:pal("22c55e")},
    {id:"◈",name:"Cockpit",key:"core",role:"OPERATIONS",color:pal("00e5ff")},
    {id:"⌘",name:"Studio",key:"studio",role:"CONTRACT BUILDER",color:pal("f59e0b")},
    {id:"❖",name:"Explorer",key:"conclave",role:"RECEIPT LEDGER",color:pal("22c55e")},
  ]);

  let ready = $state(false);
  let now = $state(Date.now());
  let sweep = $state(0);
  let beat = $state(0);
  let teePhase = $state(0);
  let modulesLit = $state(0);
  // ── SCRAMBLE DECODE — module grid decrypts cell by cell ──────────
  // Unlit cells cycle cipher glyphs at 14fps; the frontier cell gets a
  // scanline sweep; when lit, the glyph locks onto its true letter.
  const GLYPHS = "01#%&$@*+!?ΞΔΨΦ§¶Ø";
  let decodeTick = $state(0);


  type ModState = { kind: string; label: string; detail: string; pts: string; ago: string };
  function sparkPts(vals: number[]): string {
    if (vals.length < 2) return "";
    const lo = Math.min(...vals), hi = Math.max(...vals), span = hi - lo || 1;
    return vals.map((v, i) => `${((i / (vals.length - 1)) * 60).toFixed(1)},${(13 - ((v - lo) / span) * 11).toFixed(1)}`).join(" ");
  }
  function modState(key: string | null): ModState {
    const none = { pts: "", ago: "" };
    const first = key ? liveStats[key]?.[0] : undefined;
    const base = bootCard(key, {
      hasStat: !!first,
      tripped: !!moduleHealth[key ?? ""]?.tripped,
      authRequired: !!moduleAuth[key ?? ""],
      gatewayUp: link.gatewayUp,
    });
    if (base.kind === "live" && first && key) {
      const label = primaryTrendLabel(key);
      const series = label ? (statHistory[key]?.[label] ?? []) : [];
      const lastOk = moduleHealth[key]?.lastOk ?? 0;
      const ago = lastOk ? `${Math.max(0, Math.round((now - lastOk) / 1000))}s ago` : "";
      return { kind: "live", label: "LIVE", detail: `${first.label} ${first.value}`, pts: sparkPts(series), ago };
    }
    return { ...base, ...none };
  }
  const liveCount = $derived(MODULES.filter((m) => modState(m.key).kind === "live").length);

  onMount(() => {
    ready = true;
    const stopLive = startLive();
    const stopStats = startModuleStats();
    const nowT = setInterval(() => (now = Date.now()), 1000);
    const sweepT = setInterval(() => sweep++, 940);
    // 2026-11-15: a scripted boot log ("ML-DSA-87: keypair generated",
    // "Module_SYNOD: loaded", "Cryptographic boundary: sealed") printed here on
    // a timer. None of it reported anything. It is removed; the PROOF panel on
    // the right shows what the system actually measures.
    const teeT = setInterval(()=>teePhase=(teePhase+1)%4,1200);
    const modT = setInterval(()=>{if(modulesLit<MODULES.length)modulesLit++},300);
    const decT = setInterval(()=>decodeTick++,70);
    return ()=>{[teeT,modT,decT,nowT,sweepT].forEach(clearInterval); stopStats(); stopLive()};
  });

  function next(){if(beat<BEATS.length-1)beat++}
  function prev(){if(beat>0)beat--}
  function gotoBeat(i:number){beat=i}
  function finish(){gate.phase="deck"}
  function replay(){beat=0}
  function handleKey(e:KeyboardEvent){if(e.code==="ArrowRight")next();else if(e.code==="ArrowLeft")prev();else if(e.code==="Space"||e.code==="Enter"){if(beat===BEATS.length-1)finish();else next()}else if(e.key.toLowerCase()==="r")replay()}

</script>

<svelte:window onkeydown={handleKey}/>

<div class="boot-terminal" class:ready>
  <div class="scan-line"></div>
  <div class="quantum-field"></div>
  <div class="boot-grid">
    <!-- LEFT -->
    <aside class="boot-panel boot-left">
      <div class="panel-header"><span class="mono panel-title">MODULE INDEX</span><span class="mono panel-version">16</span></div>
      <ul class="mseq-list" aria-label="Module status">
        {#each MODULES as mod, i}
          {@const st = modState(mod.key)}
          <li class="mseq-row {st.kind}" style="--m-color:{mod.color};--i:{i}">
            <span class="mono mseq-glyph">{mod.id}</span>
            <span class="mseq-name"><b class="mono">{mod.name}</b><small class="mono">{mod.role}</small></span>
            <span class="mono mseq-chip">{st.label}</span>
            {#key st.detail}<span class="mono mseq-val">{st.detail}</span>{/key}
            {#if st.ago}<span class="mono mseq-ago">{st.ago}</span>{/if}
            {#if st.pts}<svg class="mseq-spark" viewBox="0 0 60 14" preserveAspectRatio="none" aria-hidden="true"><polyline points={st.pts}/></svg>{/if}
          </li>
        {/each}
      </ul>
      <div class="pulse-wrap">
        <div class="pulse-head mono"><span>THE SIXTEEN</span><b>{liveCount}/16 LIVE</b></div>
        <div class="pulse-grid">
          {#each MODULES as mod, i}
            {@const st = modState(mod.key)}
            <div class="pulse-cell {st.kind}" class:sweep={sweep % MODULES.length === i} style="--m-color:{mod.color}" title="{mod.name} · {st.label}">
              <span class="mono pc-id">{mod.id}</span>
              <i class="pc-ring" aria-hidden="true"></i>
            </div>
          {/each}
        </div>
        <div class="pulse-foot mono">PULL CYCLE · 15 S · {sweep % MODULES.length + 1}/16</div>
      </div>
    </aside>
    <!-- CENTER -->
    <section class="center-stage" onclick={()=>ready?(beat===BEATS.length-1?finish():next()):null} onkeydown={(e)=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();ready?(beat===BEATS.length-1?finish():next()):null;}}} role="button" tabindex="0">
      <div class="center-panel">
        <div class="corner c-tl"><i></i></div><div class="corner c-tr"><i></i></div><div class="corner c-bl"><i></i></div><div class="corner c-br"><i></i></div>
        <div class="boot-vlabel mono">SEAL ASSEMBLY</div>
        <div class="boot-inner" onclick={(e)=>e.stopPropagation()} role="presentation">
          <div class="b-stage">
            <div class="logo-zone b{beat}">
                <svg class="alt-rays" viewBox="0 0 340 340" aria-hidden="true">
                  {#each Array.from({ length: 48 }, (_, k) => k) as k}
                    {@const a = (k / 48) * Math.PI * 2}
                    {@const r2 = 128 + ((k * 37) % 5) * 8}
                    <line class="ray-base" x1={170 + Math.cos(a) * 60} y1={170 + Math.sin(a) * 60} x2={170 + Math.cos(a) * r2} y2={170 + Math.sin(a) * r2} />
                    <line class="ray c{k % 3}" style="--k:{k}" x1={170 + Math.cos(a) * 60} y1={170 + Math.sin(a) * 60} x2={170 + Math.cos(a) * r2} y2={170 + Math.sin(a) * r2} />
                  {/each}
                  <circle class="halo-ring" cx="170" cy="170" r="112" />
                  <g class="orbit">
                    {#each Array.from({ length: 12 }, (_, k) => k) as k}
                      {@const a = (k / 12) * Math.PI * 2}
                      <circle class="orbit-dot" cx={170 + Math.cos(a) * 142} cy={170 + Math.sin(a) * 142} r="1.6" />
                    {/each}
                  </g>
                  <circle class="core" cx="170" cy="170" r="5" />
                </svg>
              <img class="lg-base" src="/harmos-logo.png" alt="Harmos"/>
            </div>
          </div>
          {#if beat===2}
            <div class="tee-viz">
              <div class="tee-ring" class:phase={teePhase>=0}></div>
              <div class="tee-ring" class:phase={teePhase>=1} style="animation-delay:0.2s"></div>
              <div class="tee-ring" class:phase={teePhase>=2} style="animation-delay:0.4s"></div>
              <div class="tee-core" class:phase={teePhase>=3}><svg viewBox="0 0 24 24" width="100%" height="100%"><path d="M12 2L4 7v10l8 5 8-5V7l-8-5z" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M12 7l-4 2.5v5L12 17l4-2.5v-5L12 7z" fill="none" stroke="currentColor" stroke-width="1"/></svg></div>
            </div>
          {/if}
          <div class="b-tray">
            <div class="beat">
              <span class="b-kicker mono">{BEATS[beat].kicker}</span>
              {#key beat}<h1 class="b-title font-display bt-move">{BEATS[beat].title}</h1>{/key}
              <p class="b-body">{BEATS[beat].body}</p>
            </div>
            {#if beat===3}
              <div class="module-preview">{#each MODULES as mod,i}<div class="mp-item" class:lit={modulesLit>i} style="--mp-color:{mod.color};--chase-delay:{i*0.45}s"><span class="mono mp-id">{mod.id}</span><span class="mono mp-name">{mod.name}</span></div>{/each}</div>
            {/if}
          </div>
          <div class="b-actions">
            {#if beat===BEATS.length-1}
              <button class="cta-glass" onclick={finish} type="button"><span class="cta-glow"></span><span class="cta-text mono">&#9654; ENTER AS OBSERVER</span></button>
            {:else}
              <span class="b-progress mono">Movement {beat+1} of {BEATS.length}</span>
            {/if}
          </div>
          <div class="b-nav" onclick={(e)=>e.stopPropagation()} role="presentation">
            <button class="b-arrow mono" onclick={prev} disabled={beat===0} type="button" aria-label="Previous">&#8592;</button>
            <div class="b-dots">{#each BEATS as _,i}<button class="b-dot" class:lit={i===beat} class:done={i<beat} onclick={()=>gotoBeat(i)} type="button" aria-label="Go to slide {i+1}"></button>{/each}</div>
            <button class="b-arrow mono" onclick={next} disabled={beat===BEATS.length-1} type="button" aria-label="Next">&#8594;</button>
            <button class="b-replay mono" onclick={replay} type="button" aria-label="Replay">&#8635;</button>
          </div>
          <span class="b-skip mono">&#8592; &#8594; NAVIGATE &middot; R REPLAY &middot; CLICK ADVANCE</span>
          <div class="kbd-legend mono">
            <span class="kbd-key">&#8592;</span><span class="kbd-key">&#8594;</span><span class="kbd-desc">Navigate</span>
            <span class="kbd-key">SPACE</span><span class="kbd-desc">Advance</span>
            <span class="kbd-key">R</span><span class="kbd-desc">Replay</span>
          </div>
        </div>
      </div>
    </section>
    <!-- RIGHT: the PROOF panel — measured values with provenance, not a ticker -->
    <aside class="boot-panel boot-right" aria-label="Proof">
      <ProofPanel />
      <BootStatusPanel />
    </aside>
  </div>
  <footer class="boot-footer mono">Harmos Q-DECK v3.0.0</footer>
</div>
<style>
  :global(body) { margin: 0; padding: 0; overflow: hidden; }
  .bt-move { animation: bt-move-in var(--d-5) var(--ease-out) both; }
  @keyframes bt-move-in { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: none; } }
  @media (prefers-reduced-motion: reduce) { .bt-move { animation: none; } }
  .boot-terminal { position: fixed; inset: 0; background: rgb(var(--pal-020406)); display: flex; flex-direction: column; z-index: 200; overflow: hidden; }
  .scan-line { position: absolute; top: 0; left: 0; right: 0; height: 2px; background: linear-gradient(90deg, transparent, rgb(var(--pal-00e5ff) / 0.2), transparent); animation: scan-sweep 5s ease-in-out infinite; pointer-events: none; z-index: 60; }
  @keyframes scan-sweep { 0%,100%{transform:translateY(0);opacity:0} 50%{transform:translateY(100vh);opacity:1} }
  .quantum-field { position: fixed; top: -30%; left: 50%; width: 80%; height: 80%; transform: translateX(-50%); background: radial-gradient(ellipse, rgb(var(--pal-00e5ff) / 0.03), transparent 70%); pointer-events: none; filter: blur(100px); z-index: 0; }

  .boot-grid { display: grid; grid-template-columns: minmax(280px, 22vw) 1fr minmax(280px, 22vw); gap: 8px; flex: 1; padding: 8px; align-items: stretch; position: relative; z-index: 5; min-height: 0; }

  .boot-panel { background: rgb(var(--pal-080c12) / 0.6); backdrop-filter: blur(12px); border: 1px solid rgb(var(--pal-7aa0d2) / 0.08); border-radius: 10px; padding: 12px; display: flex; flex-direction: column; overflow: hidden; box-shadow: inset 0 0 30px rgb(var(--pal-000000) / 0.3); min-height: 0; }
  .panel-header { display: flex; align-items: center; gap: 8px; padding-bottom: 6px; border-bottom: 1px solid rgb(var(--pal-7aa0d2) / 0.08); flex-shrink: 0; }
  .panel-title { font-size: 8px; letter-spacing: 0.25em; color: rgb(var(--pal-7aa0d2) / 0.35); flex: 1; }
  .panel-version { font-size: 7px; color: rgb(var(--pal-7aa0d2) / 0.25); }
  @keyframes pulse-beat { 0%,100%{opacity:1} 50%{opacity:0.3} }

  /* LEFT */
  .boot-left { justify-content: space-between; }
  @keyframes log-in { from{opacity:0;transform:translateX(-6px)} to{opacity:1;transform:none} }
  @keyframes blink { 50%{opacity:0} }


  .mseq-list { list-style: none; margin: 8px 0 0; padding: 0; display: grid; gap: 3px; flex: 1; min-height: 0; overflow-y: auto; }
  .mseq-row { display: grid; grid-template-columns: 22px 1fr auto; grid-template-areas: "g n c" "g v v"; column-gap: 8px; row-gap: 1px; align-items: center; padding: 5px 7px; border-radius: 5px; border: 1px solid rgb(var(--pal-7aa0d2) / 0.1); background: rgb(var(--pal-000000) / 0.2); animation: mseq-in 0.5s var(--ease-out) both; animation-delay: calc(var(--i) * 45ms); }
  .mseq-glyph { grid-area: g; font-size: 12px; text-align: center; color: var(--m-color); text-shadow: 0 0 8px var(--m-color); }
  .mseq-name { grid-area: n; display: flex; align-items: baseline; gap: 6px; min-width: 0; }
  .mseq-name b { font-size: 10px; font-weight: 600; letter-spacing: 0.08em; color: rgb(var(--pal-eaf4ff)); }
  .mseq-name small { font-size: 7.5px; letter-spacing: 0.12em; color: rgb(var(--pal-6f8fb8)); }
  .mseq-chip { grid-area: c; font-size: 8px; letter-spacing: 0.1em; padding: 1px 5px; border-radius: 3px; border: 1px solid currentColor; }
  .mseq-val { grid-area: v; font-size: 9px; color: rgb(var(--pal-6f8fb8)); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .mseq-row.live { border-color: rgb(var(--pal-33ff66) / 0.35); }
  .mseq-row.live .mseq-chip { color: rgb(var(--pal-33ff66)); box-shadow: 0 0 8px rgb(var(--pal-33ff66) / 0.35); }
  .mseq-row.live .mseq-val { color: rgb(var(--pal-eaf4ff)); }
  .mseq-row.wait .mseq-chip { color: rgb(var(--pal-78aaff)); animation: mseq-blink 1.1s ease-in-out infinite; }
  .mseq-row.down .mseq-chip { color: var(--aegis); }
  .mseq-row.none { opacity: 0.55; }
  .mseq-row { grid-template-columns: 22px 1fr 64px; grid-template-areas: "g n c" "g v s"; }
  .mseq-ago { grid-area: s; font-size: 8px; color: rgb(var(--pal-6f8fb8)); text-align: right; }
  .mseq-val { grid-area: v; animation: mseq-flash 0.9s var(--ease-out); }
  .mseq-spark { grid-area: s; width: 100%; height: 14px; overflow: visible; }
  .mseq-spark polyline { fill: none; stroke: var(--m-color); stroke-width: 1.2; vector-effect: non-scaling-stroke; filter: drop-shadow(0 0 3px var(--m-color)); stroke-dasharray: 200; stroke-dashoffset: 200; animation: mseq-draw 1.2s var(--ease-out) forwards; }
  @keyframes mseq-flash { 0% { color: rgb(var(--pal-33ff66)); text-shadow: 0 0 6px rgb(var(--pal-33ff66) / 0.6); } 100% { color: rgb(var(--pal-6f8fb8)); text-shadow: none; } }
  @keyframes mseq-draw { to { stroke-dashoffset: 0; } }
  .mseq-row.live .mseq-val { animation: none; }
  .pulse-wrap { flex-shrink: 0; margin-top: 8px; padding-top: 8px; border-top: 1px solid rgb(var(--pal-7aa0d2) / 0.1); }
  .pulse-head { display: flex; justify-content: space-between; font-size: 8px; letter-spacing: 0.15em; color: rgb(var(--pal-7aa0d2) / 0.55); margin-bottom: 6px; }
  .pulse-head b { color: rgb(var(--pal-33ff66)); font-weight: 600; text-shadow: 0 0 8px rgb(var(--pal-33ff66) / 0.5); }
  .pulse-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 5px; }
  .pulse-cell { position: relative; aspect-ratio: 1.6; display: grid; place-items: center; border-radius: 5px; border: 1px dashed rgb(var(--pal-7aa0d2) / 0.16); background: rgb(var(--pal-000000) / 0.25); transition: transform 0.35s var(--ease-out), border-color 0.35s, background 0.35s, box-shadow 0.35s; }
  .pc-id { font-size: 11px; color: rgb(var(--pal-3a4a62)); }
  .pc-ring { position: absolute; inset: 3px; border-radius: 4px; border: 1px solid transparent; pointer-events: none; }
  .pulse-cell.live { border-style: solid; border-color: color-mix(in srgb, var(--m-color) 55%, transparent); }
  .pulse-cell.live .pc-id { color: var(--m-color); text-shadow: 0 0 8px var(--m-color); }
  .pulse-cell.wait { border-color: rgb(var(--pal-78aaff) / 0.4); animation: mseq-blink 1.2s ease-in-out infinite; }
  .pulse-cell.down { border-style: solid; border-color: rgb(245 158 11 / 0.55); }
  .pulse-cell.down .pc-id { color: var(--aegis); }
  .pulse-cell.sweep { transform: scale(1.07); background: color-mix(in srgb, var(--m-color) 14%, rgb(var(--pal-000000) / 0.25)); }
  .pulse-cell.sweep .pc-ring { border-color: var(--m-color); animation: pc-ping 0.94s var(--ease-out) 1 forwards; }
  .pulse-foot { margin-top: 6px; font-size: 7.5px; letter-spacing: 0.12em; color: rgb(var(--pal-6f8fb8)); text-align: center; }
  @keyframes pc-ping { 0% { transform: scale(0.9); opacity: 1; } 100% { transform: scale(1.5); opacity: 0; } }
  .mseq-row.none .mseq-chip { color: rgb(var(--pal-6f8fb8)); }
  @keyframes mseq-in { from { opacity: 0; transform: translateX(-6px); } to { opacity: 1; transform: none; } }
  @keyframes mseq-blink { 50% { opacity: 0.35; } }
  @media (prefers-reduced-motion: reduce) { .mseq-row, .mseq-row.wait .mseq-chip { animation: none; } }
  @keyframes modscan { 0% { transform: translateY(-70%); } 100% { transform: translateY(70%); } }

  /* CENTER */
  .center-stage { display: flex; align-items: center; justify-content: center; position: relative; cursor: pointer; min-height: 0; outline: none; }
  .center-panel { width: 100%; height: 100%; background: rgb(var(--pal-080c12) / 0.5); backdrop-filter: blur(16px); border: 1px solid rgb(var(--pal-7aa0d2) / 0.1); border-radius: 16px; display: flex; flex-direction: column; position: relative; overflow: hidden; }
  .corner { position: absolute; width: 18px; height: 18px; pointer-events: none; z-index: 3; }
  .corner i { position: absolute; width: 10px; height: 1px; background: rgb(var(--pal-00e5ff) / 0.35); }
  .c-tl { top: 12px; left: 12px; } .c-tl i:first-child { top: 0; left: 0; } .c-tl i:last-child { top: 0; left: 0; width: 1px; height: 10px; }
  .c-tr { top: 12px; right: 12px; transform: rotate(90deg); } .c-bl { bottom: 12px; left: 12px; transform: rotate(270deg); } .c-br { bottom: 12px; right: 12px; transform: rotate(180deg); }
  .boot-vlabel { position: absolute; right: 12px; top: 50%; transform: translateY(-50%) rotate(90deg); font-size: 7px; letter-spacing: 0.35em; color: rgb(var(--pal-7aa0d2) / 0.15); pointer-events: none; z-index: 3; }

  .boot-inner { position: relative; z-index: 4; flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: space-between; padding: 18px; min-height: 0; overflow-y: auto; }
  .b-stage { position: relative; width: 100%; display: flex; align-items: center; justify-content: center; flex: 1; min-height: 0; }
  .logo-zone { position: relative; width: 340px; height: 340px; display: flex; align-items: center; justify-content: center; }
  .lg-base { width: 250px; height: 250px; object-fit: contain; position: relative; z-index: 2; filter: none; box-shadow: none;
    -webkit-mask-image: radial-gradient(closest-side, #000 72%, transparent 100%);
    mask-image: radial-gradient(closest-side, #000 72%, transparent 100%);
    animation: logo-rise 1.6s cubic-bezier(0.2, 0.7, 0.1, 1) both; }
  .alt-rays { position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible; pointer-events: none; z-index: 1; }
  .alt-rays .ray-base { stroke: rgb(var(--pal-00e5ff) / 0.08); stroke-width: 1; }
  .alt-rays .ray { fill: none; stroke-width: 1.3; stroke-linecap: round; stroke-dasharray: 34 600; stroke-dashoffset: 34; opacity: 0;
    animation: ray-travel 3.2s cubic-bezier(0.3, 0.1, 0.3, 1) infinite; animation-delay: calc(1.4s + var(--k) * 55ms); }
  .alt-rays .ray.c0 { stroke: rgb(var(--pal-00e5ff)); }
  .alt-rays .ray.c1 { stroke: rgb(var(--pal-a855f7)); }
  .alt-rays .ray.c2 { stroke: var(--amber); }
  .alt-rays .halo-ring { fill: none; stroke: rgb(var(--pal-7aa0d2) / 0.22); stroke-width: 1; stroke-dasharray: 2 6;
    transform-box: fill-box; transform-origin: center; animation: alt-spin 26s linear infinite; }
  .alt-rays .orbit { transform-box: fill-box; transform-origin: center; animation: alt-spin 18s linear infinite reverse; }
  .alt-rays .orbit-dot { fill: rgb(var(--pal-00e5ff)); opacity: 0.55; }
  .alt-rays .core { fill: rgb(var(--pal-e6edf4)); transform-box: fill-box; transform-origin: center; animation: alt-core 2.4s ease-in-out infinite; }
  @keyframes logo-rise { from { opacity: 0; transform: translateY(12px) scale(0.92); filter: blur(10px); } 60% { opacity: 1; filter: blur(0); } to { opacity: 1; transform: none; } }
  @keyframes ray-travel { 0% { stroke-dashoffset: 34; opacity: 0; } 12% { opacity: 1; } 80% { opacity: 0.8; } 100% { stroke-dashoffset: -170; opacity: 0; } }
  @keyframes alt-spin { to { transform: rotate(360deg); } }
  @keyframes alt-core { 0%, 100% { transform: scale(1); opacity: 0.85; } 50% { transform: scale(1.6); opacity: 1; } }
  @media (max-width: 720px) {
    .logo-zone { width: 250px; height: 250px; }
    .lg-base { width: 180px; height: 180px; }
  }
  @media (prefers-reduced-motion: reduce) {
    .lg-base, .alt-rays .ray, .alt-rays .halo-ring, .alt-rays .orbit, .alt-rays .core { animation: none; }
    .alt-rays .ray { opacity: 0.5; stroke-dashoffset: 0; }
  }
  .g-c { background: rgb(var(--pal-00e5ff)); animation: ghost-orb 5s ease-in-out infinite; top: 8px; left: 8px; }
  .g-v { background: rgb(var(--pal-a855f7)); animation: ghost-orb 5s ease-in-out 1.6s infinite; top: 8px; right: 8px; }
  .g-a { background: rgb(var(--pal-f59e0b)); animation: ghost-orb 5s ease-in-out 3.3s infinite; bottom: 8px; left: 50%; transform: translateX(-50%); }
  @keyframes ghost-orb { 0%,100%{opacity:0;transform:scale(0.5)} 50%{opacity:0.5;transform:scale(1.2)} }
  .eye-svg { width: 100%; height: 100%; }
  .sa { top: 20%; left: 20%; animation: spark-fly 3s ease-in-out infinite; } .sb { bottom: 20%; right: 20%; animation: spark-fly 4s ease-in-out 1s infinite; }
  @keyframes spark-fly { 0%,100%{opacity:0;transform:scale(0)} 50%{opacity:0.8;transform:scale(1.5)} }

  .tee-viz { position: absolute; top: 18%; right: 12%; width: 60px; height: 60px; display: flex; align-items: center; justify-content: center; }
  .tee-ring { position: absolute; width: 100%; height: 100%; border: 1px solid rgb(var(--pal-00e5ff) / 0.1); border-radius: 50%; opacity: 0; }
  .tee-ring.phase { animation: tee-expand 1.5s ease-out forwards; }
  @keyframes tee-expand { from{transform:scale(0.5);opacity:0.6} to{transform:scale(1.8);opacity:0} }
  .tee-core { width: 32px; height: 32px; color: rgb(var(--pal-00e5ff)); opacity: 0; transform: scale(0.5); }
  .tee-core.phase { animation: tee-pop 0.5s ease forwards; }
  @keyframes tee-pop { to{opacity:1;transform:scale(1)} }

  .b-tray { text-align: center; width: 100%; max-width: 480px; flex-shrink: 0; }
  .b-kicker { font-size: 7px; letter-spacing: 0.35em; color: rgb(var(--pal-00e5ff)); display: block; margin-bottom: 10px; }
  .b-title { font-size: clamp(22px, 3vw, 36px); margin: 0 0 12px; letter-spacing: 0.05em; line-height: 1.15; }
  .b-body { font-size: clamp(11px, 1.2vw, 13px); color: rgb(var(--pal-a8c8f0) / 0.55); line-height: 1.6; max-width: 400px; margin: 0 auto; }
  .module-preview { display: flex; flex-wrap: wrap; justify-content: center; gap: 5px; margin-top: 14px; }
  .mp-item { display: flex; flex-direction: column; align-items: center; gap: 2px; padding: 5px 8px; background: rgb(var(--pal-000000) / 0.25); border: 1px solid rgb(var(--pal-7aa0d2) / 0.06); border-radius: 6px; opacity: 0.35; transition: all 0.4s; min-width: 50px; }
  .mp-item.lit { opacity: 1; animation: mp-chase 3.6s ease-in-out infinite; animation-delay: var(--chase-delay, 0s); }
  /* mp-chase — a single glow travels chip to chip, left to right, in a
     loop (one-by-one ignition, never all at once). Unique to the boot
     story: no other surface in the project uses a traveling accent glow. */
  @keyframes mp-chase {
    0%, 100% { border-color: rgb(var(--pal-7aa0d2) / 0.14); box-shadow: none; }
    5% { border-color: var(--mp-color); box-shadow: 0 0 14px var(--mp-color), inset 0 0 6px color-mix(in srgb, var(--mp-color) 25%, transparent); }
    13% { border-color: rgb(var(--pal-7aa0d2) / 0.14); box-shadow: none; }
  }
  .mp-id { font-size: 11px; color: var(--mp-color); } .mp-name { font-size: 6px; color: rgb(var(--pal-7aa0d2) / 0.4); }

  /* short viewports: keep the tray, chips and body from colliding */
  @media (max-height: 820px) {
    .b-title { font-size: clamp(18px, 2.4vw, 26px); margin-bottom: 8px; }
    .b-body { font-size: 11px; line-height: 1.45; }
    .module-preview { margin-top: 8px; }
    .b-actions { margin-top: 8px; }
    .b-kicker { margin-bottom: 6px; }
  }

  .b-actions { margin-top: 14px; flex-shrink: 0; }
  .cta-glass { position: relative; background: rgb(var(--pal-00e5ff) / 0.08); border: 1px solid rgb(var(--pal-00e5ff) / 0.2); border-radius: 8px; padding: 10px 28px; color: rgb(var(--pal-00e5ff)); font-size: 11px; letter-spacing: 0.2em; cursor: pointer; overflow: hidden; transition: all 0.3s; }
  .cta-glass:hover { background: rgb(var(--pal-00e5ff) / 0.15); border-color: rgb(var(--pal-00e5ff) / 0.4); box-shadow: 0 0 30px rgb(var(--pal-00e5ff) / 0.15); }
  .cta-glow { position: absolute; inset: 0; background: radial-gradient(circle at center, rgb(var(--pal-00e5ff) / 0.15), transparent 70%); opacity: 0; transition: opacity 0.3s; }
  .cta-glass:hover .cta-glow { opacity: 1; }
  .b-progress { font-size: 8px; color: rgb(var(--pal-7aa0d2) / 0.25); }

  .b-nav { display: flex; align-items: center; gap: 10px; margin-top: 12px; flex-shrink: 0; }
  .b-arrow { width: 30px; height: 30px; border-radius: 6px; border: 1px solid rgb(var(--pal-7aa0d2) / 0.1); background: rgb(var(--pal-000000) / 0.2); color: rgb(var(--pal-a8c8f0) / 0.7); font-size: 14px; cursor: pointer; transition: all 0.2s; }
  .b-arrow:hover:not(:disabled) { border-color: rgb(var(--pal-00e5ff)); color: rgb(var(--pal-00e5ff)); }
  .b-arrow:disabled { opacity: 0.2; cursor: not-allowed; }
  .b-dots { display: flex; gap: 6px; }
  .b-dot { width: 7px; height: 7px; border-radius: 50%; border: none; background: rgb(var(--pal-7aa0d2) / 0.15); cursor: pointer; transition: all 0.3s; }
  .b-dot.lit { background: rgb(var(--pal-00e5ff)); box-shadow: 0 0 8px rgb(var(--pal-00e5ff)); }
  .b-dot.done { background: rgb(var(--pal-00e5ff) / 0.4); }
  .b-replay { width: 30px; height: 30px; border-radius: 6px; border: 1px solid rgb(var(--pal-7aa0d2) / 0.1); background: rgb(var(--pal-000000) / 0.2); color: rgb(var(--pal-a8c8f0) / 0.7); font-size: 12px; cursor: pointer; transition: all 0.2s; }
  .b-replay:hover { border-color: rgb(var(--pal-a855f7)); color: rgb(var(--pal-a855f7)); }
  .b-skip { font-size: 7px; color: rgb(var(--pal-7aa0d2) / 0.2); margin-top: 8px; }
  .kbd-legend { display: flex; align-items: center; gap: 6px; margin-top: 6px; flex-shrink: 0; }
  .kbd-key { display: inline-block; padding: 2px 6px; border-radius: 3px; border: 1px solid rgb(var(--pal-7aa0d2) / 0.12); background: rgb(var(--pal-000000) / 0.2); font-size: 7px; color: rgb(var(--pal-7aa0d2) / 0.95); }
  .kbd-desc { font-size: 7px; color: rgb(var(--pal-7aa0d2) / 0.2); }


  .boot-footer { font-size: 7px; color: rgb(var(--pal-7aa0d2) / 0.2); text-align: center; padding: 6px; letter-spacing: 0.15em; flex-shrink: 0; border-top: 1px solid rgb(var(--pal-7aa0d2) / 0.05); }

  /* RESPONSIVE */
  @media (max-width: 1100px) { .boot-grid { grid-template-columns: 1fr; } .boot-left,.boot-right { display: none; } .center-panel { height: 100vh; } }

  /* reduced-motion: every animated selector, enumerated from source */
  @media (prefers-reduced-motion: reduce) {
    .bt-move { animation: none; }
    .scan-line { animation: none; }
    .mseq-row { animation: none; }
    .mseq-row.wait .mseq-chip { animation: none; }
    .mseq-val { animation: none; }
    .mseq-spark polyline { animation: none; }
    .mseq-row.live .mseq-val { animation: none; }
    .pulse-cell.wait { animation: none; }
    .pulse-cell.sweep .pc-ring { animation: none; }
    .lg-base { animation: none; }
    .alt-rays .ray { animation: none; }
    .alt-rays .halo-ring { animation: none; }
    .alt-rays .orbit { animation: none; }
    .alt-rays .core { animation: none; }
    .g-c { animation: none; }
    .g-v { animation: none; }
    .g-a { animation: none; }
    .sa { animation: none; }
    .sb { animation: none; }
    .tee-ring.phase { animation: none; }
    .tee-core.phase { animation: none; }
    .mp-item.lit { animation: none; }
  }

  /* keyboard focus — the boot stage and its nav are real controls */
  .center-stage:focus-visible,
  .b-arrow:focus-visible,
  .b-dot:focus-visible,
  .b-replay:focus-visible {
    outline: 2px solid currentColor;
    outline-offset: 3px;
    border-radius: 3px;
  }
  .b-arrow:active:not(:disabled),
  .b-replay:active { transform: translateY(1px); }
  .b-arrow:disabled { opacity: 0.32; cursor: default; }
  @media (prefers-reduced-motion: reduce) {
    .b-arrow:active:not(:disabled), .b-replay:active { transform: none; }
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }

  /* A scroll container announces itself: thin themed rail, not a system bar. */
  .mseq-list, .boot-inner {
    scrollbar-width: thin;
    scrollbar-color: color-mix(in oklch, var(--ink) 24%, transparent) transparent;
  }
</style>
