<script lang="ts">
  import { onMount } from "svelte";
  import { gate } from "../lib/gateState.svelte";

  const BEATS = [
    { kicker:"THE UNVERIFIED MACHINE", title:"Machines Act. Nobody Can Prove It.", body:"AI agents are starting to spend, trade, and decide at machine speed. But when an agent moves your money, there is no receipt anyone can check — nothing a court, a regulator, or a stranger would accept. Today, trust between machines runs on promises. Promises don't settle.", accent:"red" },
    { kicker:"SEALED SOVEREIGNS", title:"Three Minds. One Will.", body:"Harmos never decides alone. Three independent minds — Harmos, Noorix and Aegis — review every consequential act: one builds, one challenges, one guards. Two of three must agree before anything moves, so no single failure — and no single mind — can betray you.", accent:"cyan" },
    { kicker:"POST-QUANTUM SECURE", title:"Attested. Verified. Immutable.", body:"Every decision is signed with post-quantum cryptography (ML-DSA-87) and anchored into a tamper-evident ledger. The keys live in a hardware-attested vault — open Citadel on the deck and verify a signature yourself. Proof you can touch, not a promise you have to trust.", accent:"violet" },
    { kicker:"THE SOVEREIGN DECK", title:"Sixteen Sovereign Modules. One Organism.", body:"Synod deliberates. Oracle perceives. Genesis builds. Citadel guards. Conduit transports. Machina trades. Stamp attests. Fleet executes. Sentinel defends. And the trust wing — Verdict, Custodian, Herald, Agora — sells certainty itself. Cockpit commands it all, Studio arms the builders, Explorer audits every act. Sixteen sovereigns, one will.", accent:"amber" },
    { kicker:"SEALED EVIDENCE", title:"Every Act Leaves a Seal.", body:"Every action returns a sealed receipt — signed, timestamped, anchored into the Chronicle ledger, a chain no one can quietly rewrite. Anyone can verify any receipt, forever — no account, no permission — and the Explorer walks the proof from leaf to root. Trust is not promised here. It is provable.", accent:"cyan" },
    { kicker:"THE MACHINE ECONOMY", title:"Agents Pay. Agents Earn.", body:"Machina gives every agent an identity and a reputation, then opens the market: agents buy and sell compute, storage and bandwidth on a live exchange. Payment channels settle in milliseconds, and bigger deals wait in escrow until the required signatures land. Machines settle with machines — no invoices, no chargebacks.", accent:"amber" },
    { kicker:"TRUST, AS A PRODUCT", title:"Even Disputes Have a Court.", body:"Verdict checks a counterparty before you deal — free. And when deals break, its court rules on sealed evidence: arbiters, citations, precedent, appeals. Custodian escrows funds behind 3-of-4 threshold signatures — simulated on this deck today; in production a licensed partner holds the funds, never us. Herald carries your verified history across platforms. Agora gives entire marketplaces trust as an API. Patent pending — USPTO #63/915,788.", accent:"violet" },
    { kicker:"THE THRESHOLD", title:"Walk the Deck. Touch Nothing.", body:"Every module is open to your eyes — live, breathing, unhidden. The moment you act, Harmos verifies you. That verification is not the wall around the product. It is the product.", accent:"white" },
  ];

  const MODULES = [
    {id:"S",name:"Synod",color:"#00e5ff"},{id:"O",name:"Oracle",color:"#a855f7"},
    {id:"G",name:"Genesis",color:"#f59e0b"},{id:"C",name:"Citadel",color:"#00e5ff"},
    {id:"D",name:"Conduit",color:"#a855f7"},{id:"M",name:"Machina",color:"#f59e0b"},
    {id:"T",name:"Stamp",color:"#00e5ff"},{id:"F",name:"Fleet",color:"#a855f7"},
    {id:"N",name:"Sentinel",color:"#ef4444"},{id:"V",name:"Verdict",color:"#00e5ff"},
    {id:"U",name:"Custodian",color:"#f59e0b"},{id:"H",name:"Herald",color:"#a855f7"},
    {id:"A",name:"Agora",color:"#22c55e"},
    {id:"◈",name:"Cockpit",color:"#00e5ff"},{id:"⌘",name:"Studio",color:"#f59e0b"},
    {id:"❖",name:"Explorer",color:"#22c55e"},
  ];

  let ready = $state(false);
  let beat = $state(0);
  let bootProgress = $state(0);
  let logLines = $state<string[]>(["HARMOS_KERNEL v3.0.0"]);
  let uptime = $state(0);
  let eyeOpen = $state(true);
  let teePhase = $state(0);
  let modulesLit = $state(0);
  let threatLevel = $state(1);
  // ── SCRAMBLE DECODE — module grid decrypts cell by cell ──────────
  // Unlit cells cycle cipher glyphs at 14fps; the frontier cell gets a
  // scanline sweep; when lit, the glyph locks onto its true letter.
  const GLYPHS = "01#%&$@*+!?ΞΔΨΦ§¶Ø";
  let decodeTick = $state(0);

  let liveCpu = $state(42);
  let liveMem = $state([65,82,45,90,73,58,88,70]);
  let liveNetIn = $state(12.4);
  let liveNetOut = $state(8.7);
  let liveBlock = $state(1249032);
  let liveLatency = $state(12);
  let hashShift = $state(0);
  let consensusFor = $state(97);

  // RIGHT PANEL LIVE
  let liveBtc = $state(67342.18), liveEth = $state(3421.67), liveHrm = $state(12.84);
  let liveSol = $state(142.35), liveAvax = $state(28.47), liveLink = $state(14.92);
  let liveDot = $state(4.18), liveAda = $state(0.35), liveMatic = $state(0.42);
  let liveArb = $state(0.58), liveOp = $state(1.32), liveAtom = $state(4.75), liveSui = $state(0.89);
  let liveReward = $state(2847.32), liveEpochBlocks = $state(1247);
  let tps = $state(1247), pendingTx = $state(847), peerCount = $state(147), gasPrice = $state(18.5);
  let firewallBlocks = $state(84732), failedAuth = $state(3), lastIntrusion = $state("NONE");
  let totalStaked = $state(28473291), inflation = $state(4.2), burnRate = $state(1274.5);
  let feeRevenue = $state(18472.33), stakingApr = $state(11.4), unbondingQueue = $state(42);
  let moduleHealth = $state([99,98,100,97,99,100,98,99,97,100,98,99,96,100,98,99]);
  let bridgeEth = $state({locked:124.5,pending:3,status:"ONLINE"});
  let bridgeSol = $state({locked:892.3,pending:7,status:"ONLINE"});
  let bridgeBtc = $state({locked:18.2,pending:1,status:"DEGRADED"});
  let votingPower = $state([45,32,23]);
  let delegationFlow = $state(1247), proposalQueue = $state(5);
  let tickerEvents = $state(["Block #1249032 minted by Harmos","Operator V7 joined consensus","Oracle ETH feed updated","Proposal #892 voting started"]);

  onMount(() => {
    ready = true;
    const logs = ["Loading sovereign modules...","TEE_SEV_SNP: attestation valid","ML-DSA-87: keypair generated","Ledger sync: connecting...","Genesis block: hash verified","Module_SYNOD: loaded","Module_ORACLE: loaded","Module_GENESIS: loaded","Module_CITADEL: loaded","Module_CONDUIT: loaded","Module_MACHINA: loaded","Module_STAMP: loaded","Module_FLEET: loaded","Module_SENTINEL: loaded","Module_VERDICT: loaded","Module_CUSTODIAN: loaded","Module_HERALD: loaded","Module_AGORA: loaded","Module_COCKPIT: loaded","Module_STUDIO: loaded","Module_EXPLORER: loaded","Network: 25 operators discovered","Consensus: 3/3 sovereigns aligned","Cryptographic boundary: sealed","Observer clearance: granted — actions require verification."];
    let li = 0;
    const logT = setInterval(()=>{if(li<logs.length){logLines=[...logLines,logs[li]];li++;bootProgress=Math.round((li/logs.length)*100)}else clearInterval(logT)},180);
    const upT = setInterval(()=>uptime++,1000);
    const eyeT = setInterval(()=>{eyeOpen=false;setTimeout(()=>eyeOpen=true,150)},4000);
    const teeT = setInterval(()=>teePhase=(teePhase+1)%4,1200);
    const modT = setInterval(()=>{if(modulesLit<MODULES.length)modulesLit++},300);
    const decT = setInterval(()=>decodeTick++,70);
    const threatT = setInterval(()=>{threatLevel=Math.max(1,Math.min(5,threatLevel+(Math.random()>0.7?(Math.random()>0.5?1:-1):0)))},2500);
    const cpuT = setInterval(()=>liveCpu=30+Math.round(Math.random()*50),800);
    const memT = setInterval(()=>liveMem=liveMem.map(()=>20+Math.round(Math.random()*75)),1200);
    const netT = setInterval(()=>{liveNetIn=+(8+Math.random()*8).toFixed(1);liveNetOut=+(5+Math.random()*6).toFixed(1)},900);
    const blockT = setInterval(()=>{liveBlock++;tps=800+Math.round(Math.random()*800)},3000);
    const latT = setInterval(()=>liveLatency=8+Math.round(Math.random()*16),600);
    const hashT = setInterval(()=>hashShift=(hashShift+1)%100,50);
    const consT = setInterval(()=>consensusFor=94+Math.round(Math.random()*5),5000);
    // RIGHT PANEL TIMERS
    const priceT = setInterval(()=>{
      liveBtc=+(liveBtc+(Math.random()-0.5)*250).toFixed(2);
      liveEth=+(liveEth+(Math.random()-0.5)*35).toFixed(2);
      liveHrm=+(liveHrm+(Math.random()-0.5)*0.8).toFixed(2);
      liveSol=+(liveSol+(Math.random()-0.5)*8).toFixed(2);
      liveAvax=+(liveAvax+(Math.random()-0.5)*2.5).toFixed(2);
      liveLink=+(liveLink+(Math.random()-0.5)*1.2).toFixed(2);
      liveDot=+(liveDot+(Math.random()-0.5)*0.4).toFixed(2);
      liveAda=+(liveAda+(Math.random()-0.5)*0.06).toFixed(3);
      liveMatic=+(liveMatic+(Math.random()-0.5)*0.08).toFixed(3);
      liveArb=+(liveArb+(Math.random()-0.5)*0.12).toFixed(3);
      liveOp=+(liveOp+(Math.random()-0.5)*0.25).toFixed(2);
      liveAtom=+(liveAtom+(Math.random()-0.5)*0.6).toFixed(2);
      liveSui=+(liveSui+(Math.random()-0.5)*0.15).toFixed(3);
    },300);
    const rewardT = setInterval(()=>liveReward+=0.01,1500);
    const epochT = setInterval(()=>{if(liveEpochBlocks>0)liveEpochBlocks--},4000);
    const netMT = setInterval(()=>{pendingTx=300+Math.round(Math.random()*1000);peerCount=120+Math.round(Math.random()*60);gasPrice=12+ +(Math.random()*20).toFixed(1)},1500);
    const secT = setInterval(()=>{firewallBlocks+=Math.round(Math.random()*30);failedAuth=Math.max(0,failedAuth+(Math.random()>0.9?1:Math.random()>0.95?-1:0));if(Math.random()>0.98)lastIntrusion=`PORT_SCAN_${Math.round(Math.random()*9999)}`},800);
    const econT = setInterval(()=>{totalStaked+=Math.round(Math.random()*50);inflation=+(3.8+Math.random()*1.5).toFixed(2);burnRate+=Math.round(Math.random()*5);feeRevenue+=Math.round(Math.random()*20);stakingApr=+(10+Math.random()*3).toFixed(1);unbondingQueue=Math.max(0,unbondingQueue+(Math.random()>0.7?(Math.random()>0.5?1:-1):0))},2000);
    const modHT = setInterval(()=>moduleHealth=moduleHealth.map(()=>95+Math.round(Math.random()*5)),3000);
    const bridgeT = setInterval(()=>{
      bridgeEth={...bridgeEth,locked:+(bridgeEth.locked+(Math.random()-0.5)*2).toFixed(1),pending:Math.max(0,bridgeEth.pending+(Math.random()>0.7?(Math.random()>0.5?1:-1):0))};
      bridgeSol={...bridgeSol,locked:+(bridgeSol.locked+(Math.random()-0.5)*5).toFixed(1)};
    },2500);
    const delT = setInterval(()=>delegationFlow+=Math.round(Math.random()*10),4000);
    const tickT = setInterval(()=>{
      const evs=[`Block #${liveBlock} finalized`,`Oracle BTC: $${liveBtc.toFixed(0)}`,`Operator V${Math.round(Math.random()*25)} heartbeat`,`Proposal #${890+Math.round(Math.random()*10)} queued`,`Firewall blocked ${Math.round(Math.random()*100)} packets`,`TEE attestation refreshed`,`Stake increased +${Math.round(Math.random()*500)} HRM`,`Cross-chain tx confirmed`];
      tickerEvents=[evs[Math.floor(Math.random()*evs.length)],...tickerEvents.slice(0,7)];
    },3500);
    return ()=>{[logT,upT,eyeT,teeT,modT,decT,threatT,cpuT,memT,netT,blockT,latT,hashT,consT,priceT,rewardT,epochT,netMT,secT,econT,modHT,bridgeT,delT,tickT].forEach(clearInterval)};
  });

  function next(){if(beat<BEATS.length-1)beat++}
  function prev(){if(beat>0)beat--}
  function gotoBeat(i:number){beat=i}
  function finish(){gate.phase="deck"}
  function replay(){beat=0}
  function handleKey(e:KeyboardEvent){if(e.code==="ArrowRight")next();else if(e.code==="ArrowLeft")prev();else if(e.code==="Space"||e.code==="Enter"){if(beat===BEATS.length-1)finish();else next()}else if(e.key.toLowerCase()==="r")replay()}

  const operators = Array.from({length:25},(_,i)=>({id:i,online:Math.random()>0.15}));
  function fmt(s:number){const m=Math.floor(s/60),sec=s%60;return `T+${String(m).padStart(2,"0")}:${String(sec).padStart(2,"0")}`}
  const threatLabels=["","NONE","LOW","ELEVATED","HIGH","CRITICAL"];
  const threatColors=["","#22c55e","#84cc16","#f59e0b","#ef4444","#dc2626"];
  const bridgeColor=(s:string)=>s==="ONLINE"?"#22c55e":s==="DEGRADED"?"#f59e0b":"#ef4444";
</script>

<svelte:window onkeydown={handleKey}/>

<div class="boot-terminal" class:ready>
  <div class="scan-line"></div>
  <div class="quantum-field"></div>
  <div class="boot-grid">
    <!-- LEFT -->
    <aside class="boot-panel boot-left">
      <div class="panel-header"><span class="pulse-dot"></span><span class="mono panel-title">SYSTEM INITIALIZATION</span><span class="mono panel-version">v3.0.0</span></div>
      <div class="boot-log">
        {#each logLines as line,i}<div class="log-line"><span class="mono log-time">{fmt(Math.min(i,uptime))}</span>{line}</div>{/each}
        <div class="log-cursor">_</div>
      </div>
      <div class="boot-progress-wrap">
        <span class="mono progress-label">BOOT</span>
        <div class="progress-track"><div class="progress-fill" style="width:{bootProgress}%"></div></div>
        <span class="mono progress-val">{bootProgress}%</span>
      </div>
      <div class="spark-wrap">
        <span class="mono spark-label">CPU {liveCpu}%</span>
        <svg viewBox="0 0 200 40" class="spark-svg" preserveAspectRatio="none">
          <polyline points="0,35 20,28 40,32 60,18 80,25 100,12 120,20 140,8 160,15 180,5 200,10" fill="none" stroke="#00e5ff" stroke-width="1.5" opacity="0.8"/>
          <circle cx="190" cy="10" r="2" fill="#00e5ff"><animate attributeName="opacity" values="1;0.3;1" dur="0.5s" repeatCount="indefinite"/></circle>
        </svg>
      </div>
      <div class="mem-wrap">
        <span class="mono mem-label">MEMORY</span>
        <div class="mem-bars">{#each liveMem as pct}<div class="mem-bar"><div class="mem-bar-fill" style="height:{pct}%;background:hsl({200+pct},80%,{40+pct/3}%)"></div></div>{/each}</div>
      </div>
      <div class="net-wrap">
        <span class="mono net-label">NETWORK</span>
        <div class="net-counters">
          <div class="net-in"><span class="mono net-dir">IN</span><span class="mono net-val" style="color:#22c55e">{liveNetIn.toFixed(1)} MB/s</span></div>
          <div class="net-out"><span class="mono net-dir">OUT</span><span class="mono net-val" style="color:#00e5ff">{liveNetOut.toFixed(1)} MB/s</span></div>
        </div>
      </div>
      <div class="threat-wrap">
        <span class="mono threat-label">THREAT LEVEL</span>
        <div class="threat-segments">{#each [1,2,3,4,5] as lvl}<div class="threat-seg" class:active={threatLevel>=lvl} style="--seg-color:{threatColors[lvl]}"></div>{/each}</div>
        <span class="mono threat-val" style="color:{threatColors[threatLevel]}">{threatLabels[threatLevel]}</span>
      </div>
      <div class="op-wrap">
        <span class="mono op-label">OPERATORS ({operators.filter(o=>o.online).length}/25)</span>
        <div class="op-grid">{#each operators as op}<div class="op-dot" class:online={op.online}></div>{/each}</div>
      </div>
      <div class="map-wrap">
        <span class="mono map-label">GLOBAL NODES</span>
        <svg viewBox="0 0 200 60" class="map-svg">
          <rect x="0" y="0" width="200" height="60" fill="none" stroke="rgba(122,160,210,0.08)" rx="4"/>
          <circle cx="40" cy="20" r="1.5" fill="#22c55e" opacity="0.6"><animate attributeName="opacity" values="0.3;1;0.3" dur="1.5s" repeatCount="indefinite"/></circle>
          <circle cx="55" cy="16" r="1.5" fill="#22c55e" opacity="0.6"><animate attributeName="opacity" values="0.3;1;0.3" dur="2.1s" repeatCount="indefinite"/></circle>
          <circle cx="85" cy="18" r="1.5" fill="#22c55e" opacity="0.6"><animate attributeName="opacity" values="0.3;1;0.3" dur="1.8s" repeatCount="indefinite"/></circle>
          <circle cx="100" cy="24" r="1.5" fill="#22c55e" opacity="0.6"><animate attributeName="opacity" values="0.3;1;0.3" dur="2.3s" repeatCount="indefinite"/></circle>
          <circle cx="120" cy="16" r="1.5" fill="#22c55e" opacity="0.6"><animate attributeName="opacity" values="0.3;1;0.3" dur="1.7s" repeatCount="indefinite"/></circle>
          <circle cx="135" cy="20" r="1.5" fill="#a855f7" opacity="0.5"><animate attributeName="opacity" values="0.2;0.7;0.2" dur="2.2s" repeatCount="indefinite"/></circle>
          <circle cx="160" cy="26" r="1.5" fill="#a855f7" opacity="0.5"><animate attributeName="opacity" values="0.2;0.7;0.2" dur="2.5s" repeatCount="indefinite"/></circle>
          <circle cx="175" cy="22" r="1.5" fill="#a855f7" opacity="0.5"><animate attributeName="opacity" values="0.2;0.7;0.2" dur="1.9s" repeatCount="indefinite"/></circle>
          <circle cx="85" cy="38" r="1.5" fill="#f59e0b" opacity="0.5"><animate attributeName="opacity" values="0.2;0.7;0.2" dur="2.4s" repeatCount="indefinite"/></circle>
          <circle cx="130" cy="36" r="1.5" fill="#f59e0b" opacity="0.5"><animate attributeName="opacity" values="0.2;0.7;0.2" dur="2.7s" repeatCount="indefinite"/></circle>
          <circle cx="100" cy="24" r="4" fill="none" stroke="#00e5ff" stroke-width="0.5" opacity="0.3"><animate attributeName="r" values="2;8;2" dur="3s" repeatCount="indefinite"/></circle>
        </svg>
      </div>
      <div class="modseq-wrap">
        <span class="mono modseq-label">MODULE LOAD</span>
        <div class="modseq-grid">{#each MODULES as mod,i}<div class="modseq-item" class:lit={modulesLit>i} class:decoding={modulesLit===i} style="--m-color:{mod.color}"><span class="mono modseq-id">{modulesLit > i ? mod.id : GLYPHS[(decodeTick * 7 + i * 13) % GLYPHS.length]}</span></div>{/each}</div>
      </div>
      <div class="hash-wrap">
        <span class="mono hash-label">HASH #{liveBlock}</span>
        <span class="mono hash-scroll" style="transform:translateX(-{hashShift*2}px)">7a3f...9e2b...c481...d5f7...8a91...b3c4...2e8f...a1c3...d9b2...e4f1...</span>
      </div>
    </aside>
    <!-- CENTER -->
    <section class="center-stage" onclick={()=>ready?(beat===BEATS.length-1?finish():next()):null} onkeydown={(e)=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();ready?(beat===BEATS.length-1?finish():next()):null;}}} role="button" tabindex="0">
      <div class="center-panel">
        <div class="orbit-border"></div>
        <div class="corner c-tl"><i></i></div><div class="corner c-tr"><i></i></div><div class="corner c-bl"><i></i></div><div class="corner c-br"><i></i></div>
        <div class="boot-vlabel mono">SEAL ASSEMBLY</div>
        <div class="boot-inner" onclick={(e)=>e.stopPropagation()} role="presentation">
          <div class="b-stage">
            <div class="logo-zone b{beat}" class:lit={ready}>
              <span class="lz-floor"></span>
              <img class="lg-refl" src="/harmos-logo.png" alt=""/>
              <span class="lz-ring"></span>
              <span class="lz-dust"><i></i><i></i><i></i><i></i><i></i><i></i></span>
              <img class="lg-base" src="/harmos-logo.png" alt="Harmos"/>
              <span class="lg-ghost g-c"></span><span class="lg-ghost g-v"></span><span class="lg-ghost g-a"></span>
              <div class="quantum-eye">
                <svg viewBox="0 0 60 60" class="eye-svg">
                  <circle cx="30" cy="30" r="22" fill="none" stroke="#00e5ff" stroke-width="0.6" opacity="0.3"><animate attributeName="r" values="18;26;18" dur="2.5s" repeatCount="indefinite"/><animate attributeName="opacity" values="0.3;0.1;0.3" dur="2.5s" repeatCount="indefinite"/></circle>
                  <circle cx="30" cy="30" r="15" fill="none" stroke="#a855f7" stroke-width="0.6" opacity="0.4"><animate attributeName="r" values="12;18;12" dur="2s" repeatCount="indefinite"/></circle>
                  <circle cx="30" cy="30" r="10" fill="#020406" stroke="#f59e0b" stroke-width="1.2" opacity="0.9"><animate attributeName="stroke-width" values="1.2;2;1.2" dur="3s" repeatCount="indefinite"/></circle>
                  <circle cx="30" cy="30" r="5" fill="#00e5ff" opacity={eyeOpen?1:0.2}><animate attributeName="fill" values="#00e5ff;#a855f7;#f59e0b;#00e5ff" dur="4s" repeatCount="indefinite"/></circle>
                  {#each [0,45,90,135,180,225,270,315] as angle}
                    <line x1="30" y1="30" x2="{30+Math.cos(angle*Math.PI/180)*28}" y2="{30+Math.sin(angle*Math.PI/180)*28}" stroke="#00e5ff" stroke-width="0.4" opacity="0.15"><animate attributeName="opacity" values="0.15;0.5;0.15" dur="2s" repeatCount="indefinite" begin="{angle/360}s"/></line>
                  {/each}
                </svg>
              </div>
              <span class="lg-sheen"></span><span class="lz-sweep"></span><span class="lz-pulse"></span>
              <span class="lz-shield"><svg viewBox="0 0 48 48" width="100%" height="100%"><polygon points="24,4 42,13 42,35 24,44 6,35 6,13" fill="none" stroke="currentColor" stroke-width="1.2"/></svg></span>
              <span class="lz-spark sa"></span><span class="lz-spark sb"></span>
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
              <h1 class="b-title font-display">{BEATS[beat].title}</h1>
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
    <!-- RIGHT PANEL — PACKED + SCROLLABLE -->
    <aside class="boot-panel boot-right">
      <div class="panel-header">
        <span class="pulse-dot"></span>
        <span class="mono panel-title">SOVEREIGN CONCLAVE</span>
        <span class="mono panel-consensus">3/3</span>
      </div>
      <div class="right-scroll">
        <!-- CONSENSUS -->
        <div class="section">
          <span class="mono section-label">CONSENSUS</span>
          <div class="tally-bars"><div class="tally-for" style="width:{consensusFor}%"></div><div class="tally-against" style="width:{100-consensusFor}%"></div></div>
          <span class="mono tally-val">{consensusFor}% FOR &middot; {100-consensusFor}% AGAINST</span>
        </div>
        <!-- BLOCK -->
        <div class="section">
          <span class="mono section-label">BLOCK PROPOSER</span>
          <span class="mono prop-name" style="color:#00e5ff">Harmos &middot; Engineer</span>
          <span class="mono prop-block">#{liveBlock} &middot; {liveLatency}ms latency</span>
        </div>
        <!-- STAKE -->
        <div class="section">
          <span class="mono section-label">STAKE DISTRIBUTION</span>
          <div class="stake-bars">
            <div class="stake-item"><div class="stake-bar" style="height:{votingPower[0]}%;background:#00e5ff"></div><span class="mono stake-name">H {votingPower[0]}%</span></div>
            <div class="stake-item"><div class="stake-bar" style="height:{votingPower[1]}%;background:#a855f7"></div><span class="mono stake-name">N {votingPower[1]}%</span></div>
            <div class="stake-item"><div class="stake-bar" style="height:{votingPower[2]}%;background:#f59e0b"></div><span class="mono stake-name">A {votingPower[2]}%</span></div>
          </div>
        </div>
        <!-- VALIDATORS -->
        <div class="section">
          <span class="mono section-label">VALIDATORS</span>
          <div class="val-dots">
            <div class="val-dot" style="background:#00e5ff;box-shadow:0 0 8px #00e5ff"><span class="mono val-dot-label">H</span></div>
            <div class="val-dot" style="background:#a855f7;box-shadow:0 0 8px #a855f7"><span class="mono val-dot-label">N</span></div>
            <div class="val-dot" style="background:#f59e0b;box-shadow:0 0 8px #f59e0b"><span class="mono val-dot-label">A</span></div>
            <div class="val-dot" style="background:#22c55e;box-shadow:0 0 8px #22c55e"><span class="mono val-dot-label">V4</span></div>
            <div class="val-dot" style="background:#22c55e;box-shadow:0 0 8px #22c55e"><span class="mono val-dot-label">V5</span></div>
          </div>
        </div>
        <!-- REWARD -->
        <div class="section">
          <span class="mono section-label">REWARD ACCRUAL</span>
          <span class="mono reward-val" style="color:#f59e0b"><span class="reward-tick">&#10022;</span> {liveReward.toFixed(2)} HRM</span>
          <span class="mono reward-sub">APR {stakingApr}% &middot; Unbonding: {unbondingQueue}</span>
        </div>
        <!-- ECONOMICS -->
        <div class="section">
          <span class="mono section-label">ECONOMICS</span>
          <div class="eco-grid">
            <div class="eco-item"><span class="mono eco-label">STAKED</span><span class="mono eco-val">{(totalStaked/1e6).toFixed(2)}M</span></div>
            <div class="eco-item"><span class="mono eco-label">INFLATION</span><span class="mono eco-val">{inflation}%</span></div>
            <div class="eco-item"><span class="mono eco-label">BURN</span><span class="mono eco-val">{burnRate.toFixed(0)}/hr</span></div>
            <div class="eco-item"><span class="mono eco-label">FEES 24H</span><span class="mono eco-val">{feeRevenue.toFixed(0)}</span></div>
          </div>
        </div>
        <!-- PROPOSALS -->
        <div class="section">
          <span class="mono section-label">ACTIVE PROPOSALS ({proposalQueue})</span>
          <div class="propq-list">
            <div class="propq-item"><span class="mono propq-id">#892</span><span class="propq-title">Expand operator set to 50</span><span class="mono propq-votes">67%</span></div>
            <div class="propq-item"><span class="mono propq-id">#893</span><span class="propq-title">Enable cross-chain oracle v3</span><span class="mono propq-votes">81%</span></div>
            <div class="propq-item"><span class="mono propq-id">#894</span><span class="propq-title">TEE v3 attestation upgrade</span><span class="mono propq-votes">92%</span></div>
            <div class="propq-item"><span class="mono propq-id">#895</span><span class="propq-title">Slash inactive operator #12</span><span class="mono propq-votes">45%</span></div>
            <div class="propq-item"><span class="mono propq-id">#896</span><span class="propq-title">Add Solana oracle feed</span><span class="mono propq-votes">73%</span></div>
          </div>
        </div>
        <!-- ORACLE FEEDS 13 PAIRS -->
        <div class="section">
          <span class="mono section-label">ORACLE FEEDS</span>
          <div class="oracle-feeds">
            <div class="oracle-feed"><span class="mono oracle-pair">BTC/USD</span><span class="mono oracle-price" style="color:#f59e0b">${liveBtc.toFixed(2)}</span></div>
            <div class="oracle-feed"><span class="mono oracle-pair">ETH/USD</span><span class="mono oracle-price" style="color:#a855f7">${liveEth.toFixed(2)}</span></div>
            <div class="oracle-feed"><span class="mono oracle-pair">SOL/USD</span><span class="mono oracle-price" style="color:#22c55e">${liveSol.toFixed(2)}</span></div>
            <div class="oracle-feed"><span class="mono oracle-pair">AVAX/USD</span><span class="mono oracle-price" style="color:#ef4444">${liveAvax.toFixed(2)}</span></div>
            <div class="oracle-feed"><span class="mono oracle-pair">LINK/USD</span><span class="mono oracle-price" style="color:#3b82f6">${liveLink.toFixed(2)}</span></div>
            <div class="oracle-feed"><span class="mono oracle-pair">DOT/USD</span><span class="mono oracle-price" style="color:#ec4899">${liveDot.toFixed(2)}</span></div>
            <div class="oracle-feed"><span class="mono oracle-pair">ADA/USD</span><span class="mono oracle-price" style="color:#06b6d4">${liveAda.toFixed(3)}</span></div>
            <div class="oracle-feed"><span class="mono oracle-pair">MATIC/USD</span><span class="mono oracle-price" style="color:#8b5cf6">${liveMatic.toFixed(3)}</span></div>
            <div class="oracle-feed"><span class="mono oracle-pair">ARB/USD</span><span class="mono oracle-price" style="color:#10b981">${liveArb.toFixed(3)}</span></div>
            <div class="oracle-feed"><span class="mono oracle-pair">OP/USD</span><span class="mono oracle-price" style="color:#f43f5e">${liveOp.toFixed(2)}</span></div>
            <div class="oracle-feed"><span class="mono oracle-pair">ATOM/USD</span><span class="mono oracle-price" style="color:#6366f1">${liveAtom.toFixed(2)}</span></div>
            <div class="oracle-feed"><span class="mono oracle-pair">SUI/USD</span><span class="mono oracle-price" style="color:#14b8a6">${liveSui.toFixed(3)}</span></div>
            <div class="oracle-feed"><span class="mono oracle-pair">HRM/USD</span><span class="mono oracle-price" style="color:#00e5ff">${liveHrm.toFixed(2)}</span></div>
          </div>
        </div>
        <!-- NETWORK -->
        <div class="section">
          <span class="mono section-label">NETWORK</span>
          <div class="net-grid">
            <div class="net-item"><span class="mono net-label2">TPS</span><span class="mono net-val2" style="color:#00e5ff">{tps}</span></div>
            <div class="net-item"><span class="mono net-label2">PENDING</span><span class="mono net-val2">{pendingTx}</span></div>
            <div class="net-item"><span class="mono net-label2">PEERS</span><span class="mono net-val2">{peerCount}</span></div>
            <div class="net-item"><span class="mono net-label2">GAS</span><span class="mono net-val2">{gasPrice.toFixed(1)} gwei</span></div>
          </div>
        </div>
        <!-- SECURITY -->
        <div class="section">
          <span class="mono section-label">SECURITY</span>
          <div class="sec-list">
            <div class="sec-row"><span class="mono sec-name">FIREWALL</span><span class="mono sec-stat" style="color:#22c55e">{firewallBlocks.toLocaleString()} blocks</span></div>
            <div class="sec-row"><span class="mono sec-name">FAILED AUTH</span><span class="mono sec-stat" style="color:{failedAuth>0?'#f59e0b':'#22c55e'}">{failedAuth}</span></div>
            <div class="sec-row"><span class="mono sec-name">LAST EVENT</span><span class="mono sec-stat" style="color:{lastIntrusion==='NONE'?'#22c55e':'#ef4444'}">{lastIntrusion}</span></div>
          </div>
        </div>
        <!-- MODULE HEALTH -->
        <div class="section">
          <span class="mono section-label">MODULE HEALTH</span>
          <div class="mod-health">
            {#each MODULES as mod,i}
              <div class="mh-item"><span class="mono mh-id">{mod.id}</span><div class="mh-bar"><div class="mh-fill" style="width:{moduleHealth[i]}%;background:{mod.color}"></div></div><span class="mono mh-pct">{moduleHealth[i]}%</span></div>
            {/each}
          </div>
        </div>
        <!-- BRIDGES -->
        <div class="section">
          <span class="mono section-label">CROSS-CHAIN BRIDGES</span>
          <div class="bridge-list">
            <div class="bridge-row"><span class="bridge-dot" style="background:{bridgeColor(bridgeEth.status)}"></span><span class="mono bridge-name">Ethereum</span><span class="mono bridge-val">{bridgeEth.locked.toFixed(1)} ETH &middot; {bridgeEth.pending} pending</span></div>
            <div class="bridge-row"><span class="bridge-dot" style="background:{bridgeColor(bridgeSol.status)}"></span><span class="mono bridge-name">Solana</span><span class="mono bridge-val">{bridgeSol.locked.toFixed(1)} SOL &middot; {bridgeSol.pending} pending</span></div>
            <div class="bridge-row"><span class="bridge-dot" style="background:{bridgeColor(bridgeBtc.status)}"></span><span class="mono bridge-name">Bitcoin</span><span class="mono bridge-val">{bridgeBtc.locked.toFixed(1)} BTC &middot; {bridgeBtc.pending} pending</span></div>
          </div>
        </div>
        <!-- EPOCH -->
        <div class="section">
          <span class="mono section-label">GOVERNANCE EPOCH 247</span>
          <div class="epoch-bar"><div class="epoch-fill" style="width:{((1247-liveEpochBlocks)/1247)*100}%"></div></div>
          <span class="mono epoch-sub">Blocks remaining: {liveEpochBlocks} &middot; Delegation flow: +{delegationFlow} HRM</span>
        </div>
        <!-- LIVE TICKER -->
        <div class="section ticker-section">
          <span class="mono section-label">LIVE EVENTS</span>
          <div class="ticker-wrap">
            {#each tickerEvents as ev,i}
              <div class="ticker-line" style="opacity:{1-i*0.12}"><span class="mono ticker-dot" style="color:{i===0?'#00e5ff':'rgba(122,160,210,0.3)'}">&#9654;</span><span class="mono ticker-text">{ev}</span></div>
            {/each}
          </div>
        </div>
      </div>
    </aside>
  </div>
  <footer class="boot-footer mono">HARMOS Q-DECK v3.0.0 &middot; POST-QUANTUM SECURE &middot; SEV-SNP ATTESTED &middot; BLOCK #{liveBlock}</footer>
</div>
<style>
  :global(body) { margin: 0; padding: 0; overflow: hidden; }
  .boot-terminal { position: fixed; inset: 0; background: #020406; display: flex; flex-direction: column; z-index: 200; overflow: hidden; }
  .scan-line { position: absolute; top: 0; left: 0; right: 0; height: 2px; background: linear-gradient(90deg, transparent, rgba(0,229,255,0.2), transparent); animation: scan-sweep 5s ease-in-out infinite; pointer-events: none; z-index: 60; }
  @keyframes scan-sweep { 0%,100%{transform:translateY(0);opacity:0} 50%{transform:translateY(100vh);opacity:1} }
  .quantum-field { position: fixed; top: -30%; left: 50%; width: 80%; height: 80%; transform: translateX(-50%); background: radial-gradient(ellipse, rgba(0,229,255,0.03), transparent 70%); pointer-events: none; filter: blur(100px); z-index: 0; }

  .boot-grid { display: grid; grid-template-columns: minmax(280px, 22vw) 1fr minmax(280px, 22vw); gap: 8px; flex: 1; padding: 8px; align-items: stretch; position: relative; z-index: 5; min-height: 0; }

  .boot-panel { background: rgba(8, 12, 18, 0.6); backdrop-filter: blur(12px); border: 1px solid rgba(122,160,210,0.08); border-radius: 10px; padding: 12px; display: flex; flex-direction: column; overflow: hidden; box-shadow: inset 0 0 30px rgba(0,0,0,0.3); min-height: 0; }
  .panel-header { display: flex; align-items: center; gap: 8px; padding-bottom: 6px; border-bottom: 1px solid rgba(122,160,210,0.08); flex-shrink: 0; }
  .panel-title { font-size: 8px; letter-spacing: 0.25em; color: rgba(122,160,210,0.35); flex: 1; }
  .panel-version { font-size: 7px; color: rgba(122,160,210,0.25); }
  .panel-consensus { font-size: 8px; color: #22c55e; }
  .pulse-dot { width: 6px; height: 6px; border-radius: 50%; background: #22c55e; box-shadow: 0 0 8px #22c55e; animation: pulse-beat 1.5s ease-in-out infinite; flex-shrink: 0; }
  @keyframes pulse-beat { 0%,100%{opacity:1} 50%{opacity:0.3} }

  /* LEFT */
  .boot-left { justify-content: space-between; }
  .boot-log { background: rgba(0,0,0,0.25); border: 1px solid rgba(122,160,210,0.06); border-radius: 6px; padding: 8px; flex: 1; overflow-y: auto; font-family: 'JetBrains Mono', monospace; font-size: 8.5px; line-height: 1.8; color: rgba(168,200,240,0.55); min-height: 0; }
  .log-line { animation: log-in 0.3s ease both; }
  @keyframes log-in { from{opacity:0;transform:translateX(-6px)} to{opacity:1;transform:none} }
  .log-time { color: rgba(122,160,210,0.3); margin-right: 8px; }
  .log-cursor { animation: blink 0.8s step-end infinite; color: #00e5ff; }
  @keyframes blink { 50%{opacity:0} }

  .boot-progress-wrap { display: grid; grid-template-columns: 30px 1fr 30px; align-items: center; gap: 6px; flex-shrink: 0; margin-top: 6px; }
  .progress-label { font-size: 7px; letter-spacing: 0.15em; color: rgba(122,160,210,0.3); }
  .progress-track { height: 3px; border-radius: 2px; background: rgba(122,160,210,0.06); overflow: hidden; }
  .progress-fill { height: 100%; border-radius: 2px; background: linear-gradient(90deg, #00e5ff, #a855f7); transition: width 0.3s; }
  .progress-val { font-size: 7px; color: rgba(122,160,210,0.3); text-align: right; }

  .spark-wrap { display: flex; flex-direction: column; gap: 3px; flex-shrink: 0; margin-top: 6px; }
  .spark-label { font-size: 7px; letter-spacing: 0.15em; color: rgba(122,160,210,0.3); }
  .spark-svg { width: 100%; height: 24px; }

  .mem-wrap { flex-shrink: 0; margin-top: 6px; }
  .mem-label { font-size: 7px; letter-spacing: 0.15em; color: rgba(122,160,210,0.3); margin-bottom: 3px; }
  .mem-bars { display: flex; gap: 3px; height: 24px; align-items: flex-end; }
  .mem-bar { flex: 1; background: rgba(122,160,210,0.06); border-radius: 2px; height: 100%; position: relative; overflow: hidden; }
  .mem-bar-fill { position: absolute; bottom: 0; left: 0; right: 0; border-radius: 2px; transition: height 0.5s; }

  .net-wrap { flex-shrink: 0; margin-top: 6px; }
  .net-label { font-size: 7px; letter-spacing: 0.15em; color: rgba(122,160,210,0.3); margin-bottom: 3px; }
  .net-counters { display: flex; gap: 6px; }
  .net-in,.net-out { flex: 1; background: rgba(0,0,0,0.2); border-radius: 4px; padding: 3px 5px; }
  .net-dir { font-size: 6px; color: rgba(122,160,210,0.25); display: block; margin-bottom: 1px; }
  .net-val { font-size: 8px; }

  .threat-wrap { flex-shrink: 0; margin-top: 6px; }
  .threat-label { font-size: 7px; letter-spacing: 0.15em; color: rgba(122,160,210,0.3); margin-bottom: 3px; }
  .threat-segments { display: flex; gap: 3px; height: 4px; }
  .threat-seg { flex: 1; border-radius: 2px; background: rgba(122,160,210,0.08); transition: all 0.5s; }
  .threat-seg.active { background: var(--seg-color); box-shadow: 0 0 6px var(--seg-color); }
  .threat-val { font-size: 8px; margin-top: 2px; }

  .op-wrap { flex-shrink: 0; margin-top: 6px; }
  .op-label { font-size: 7px; letter-spacing: 0.15em; color: rgba(122,160,210,0.3); margin-bottom: 3px; }
  .op-grid { display: grid; grid-template-columns: repeat(5, 1fr); gap: 6px; justify-items: center; }
  .op-dot { width: 6px; height: 6px; border-radius: 50%; background: rgba(122,160,210,0.12); transition: all 0.3s; }
  .op-dot.online { background: #22c55e; box-shadow: 0 0 4px rgba(34,197,94,0.4); }

  .map-wrap { flex-shrink: 0; margin-top: 6px; }
  .map-label { font-size: 7px; letter-spacing: 0.15em; color: rgba(122,160,210,0.3); margin-bottom: 3px; }
  .map-svg { width: 100%; height: 44px; border-radius: 4px; background: rgba(0,0,0,0.15); }

  .modseq-wrap { flex-shrink: 0; margin-top: 6px; }
  .modseq-label { font-size: 7px; letter-spacing: 0.15em; color: rgba(122,160,210,0.3); margin-bottom: 3px; }
  .modseq-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 3px; }
  .modseq-item { background: rgba(0,0,0,0.25); border: 1px dashed rgba(122,160,210,0.14); border-radius: 4px; padding: 3px; text-align: center; transition: all 0.4s; position: relative; overflow: hidden; }
  .modseq-id { font-size: 10px; color: #3a4a62; display: block; }
  .modseq-item.decoding { border-style: solid; border-color: color-mix(in srgb, var(--m-color) 45%, transparent); }
  .modseq-item.decoding .modseq-id { color: color-mix(in srgb, var(--m-color) 70%, #7aa0d2); }
  .modseq-item.decoding::after { content: ""; position: absolute; inset: 0; background: linear-gradient(180deg, transparent 35%, color-mix(in srgb, var(--m-color) 22%, transparent) 50%, transparent 65%); animation: modscan 0.5s linear infinite; }
  @keyframes modscan { 0% { transform: translateY(-70%); } 100% { transform: translateY(70%); } }
  .modseq-item.lit { border-style: solid; border-color: var(--m-color); box-shadow: 0 0 8px var(--m-color); }
  .modseq-item.lit .modseq-id { color: var(--m-color); text-shadow: 0 0 8px var(--m-color); }

  .hash-wrap { flex-shrink: 0; margin-top: 6px; overflow: hidden; }
  .hash-label { font-size: 6px; letter-spacing: 0.1em; color: rgba(122,160,210,0.2); display: block; margin-bottom: 1px; }
  .hash-scroll { font-size: 7px; color: rgba(122,160,210,0.2); white-space: nowrap; display: block; }

  /* CENTER */
  .center-stage { display: flex; align-items: center; justify-content: center; position: relative; cursor: pointer; min-height: 0; outline: none; }
  .center-panel { width: 100%; height: 100%; background: rgba(8, 12, 18, 0.5); backdrop-filter: blur(16px); border: 1px solid rgba(122,160,210,0.1); border-radius: 16px; display: flex; flex-direction: column; position: relative; overflow: hidden; }
  .orbit-border { position: absolute; inset: 0; border-radius: 16px; padding: 1.5px; background: conic-gradient(from 0deg, transparent 0%, #00e5ff 25%, #a855f7 50%, #f59e0b 75%, transparent 100%); animation: orbit-spin 8s linear infinite; mask: linear-gradient(#fff 0 0) content-box, linear-gradient(#fff 0 0); -webkit-mask: linear-gradient(#fff 0 0) content-box, linear-gradient(#fff 0 0); mask-composite: exclude; -webkit-mask-composite: xor; pointer-events: none; }
  @keyframes orbit-spin { to{transform:rotate(360deg)} }
  .corner { position: absolute; width: 18px; height: 18px; pointer-events: none; z-index: 3; }
  .corner i { position: absolute; width: 10px; height: 1px; background: rgba(0,229,255,0.35); }
  .c-tl { top: 12px; left: 12px; } .c-tl i:first-child { top: 0; left: 0; } .c-tl i:last-child { top: 0; left: 0; width: 1px; height: 10px; }
  .c-tr { top: 12px; right: 12px; transform: rotate(90deg); } .c-bl { bottom: 12px; left: 12px; transform: rotate(270deg); } .c-br { bottom: 12px; right: 12px; transform: rotate(180deg); }
  .boot-vlabel { position: absolute; right: 12px; top: 50%; transform: translateY(-50%) rotate(90deg); font-size: 7px; letter-spacing: 0.35em; color: rgba(122,160,210,0.15); pointer-events: none; z-index: 3; }

  .boot-inner { position: relative; z-index: 4; flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: space-between; padding: 18px; min-height: 0; overflow-y: auto; }
  .b-stage { position: relative; width: 100%; display: flex; align-items: center; justify-content: center; flex: 1; min-height: 0; }
  .logo-zone { position: relative; width: 160px; height: 160px; display: flex; align-items: center; justify-content: center; }
  .logo-zone.lit { animation: logo-bloom 2.5s ease both; }
  @keyframes logo-bloom { from{opacity:0;transform:scale(0.85)} to{opacity:1;transform:scale(1)} }
  .lz-floor { position: absolute; bottom: -12px; width: 120px; height: 10px; background: radial-gradient(ellipse, rgba(0,229,255,0.08), transparent 70%); border-radius: 50%; animation: floor-pulse 3s ease-in-out infinite; }
  @keyframes floor-pulse { 0%,100%{transform:scale(1);opacity:0.5} 50%{transform:scale(1.1);opacity:1} }
  .lg-refl { position: absolute; top: 10px; width: 120px; height: 120px; object-fit: contain; opacity: 0.06; transform: scaleY(-1); mask-image: linear-gradient(to bottom, rgba(0,0,0,0.3), transparent); -webkit-mask-image: linear-gradient(to bottom, rgba(0,0,0,0.3), transparent); pointer-events: none; }
  .lz-ring { position: absolute; width: 145px; height: 145px; border: 1px solid rgba(0,229,255,0.08); border-radius: 50%; animation: ring-spin 20s linear infinite; }
  @keyframes ring-spin { to{transform:rotate(360deg)} }
  .lz-dust { position: absolute; inset: -20%; pointer-events: none; }
  .lz-dust i { position: absolute; width: 1.5px; height: 1.5px; border-radius: 50%; background: #00e5ff; opacity: 0.3; }
  .lz-dust i:nth-child(1){top:20%;left:30%;animation:dust-drift 5s infinite} .lz-dust i:nth-child(2){top:40%;left:70%;animation:dust-drift 7s infinite} .lz-dust i:nth-child(3){top:60%;left:20%;animation:dust-drift 6s infinite} .lz-dust i:nth-child(4){top:80%;left:50%;animation:dust-drift 8s infinite} .lz-dust i:nth-child(5){top:30%;left:80%;animation:dust-drift 5.5s infinite} .lz-dust i:nth-child(6){top:70%;left:40%;animation:dust-drift 7.5s infinite}
  @keyframes dust-drift { 0%,100%{opacity:0;transform:translateY(0)} 50%{opacity:0.6;transform:translateY(-15px)} }
  .lg-base { width: 120px; height: 120px; object-fit: contain; position: relative; z-index: 2; filter: drop-shadow(0 0 20px rgba(0,229,255,0.15)); }
  .lg-ghost { position: absolute; width: 28px; height: 28px; border-radius: 50%; opacity: 0; filter: blur(8px); z-index: 1; }
  .g-c { background: #00e5ff; animation: ghost-orb 5s ease-in-out infinite; top: 8px; left: 8px; }
  .g-v { background: #a855f7; animation: ghost-orb 5s ease-in-out 1.6s infinite; top: 8px; right: 8px; }
  .g-a { background: #f59e0b; animation: ghost-orb 5s ease-in-out 3.3s infinite; bottom: 8px; left: 50%; transform: translateX(-50%); }
  @keyframes ghost-orb { 0%,100%{opacity:0;transform:scale(0.5)} 50%{opacity:0.5;transform:scale(1.2)} }
  .quantum-eye { position: absolute; top: 50%; left: 50%; transform: translate(-50%,-50%); width: 60px; height: 60px; z-index: 3; pointer-events: none; }
  .eye-svg { width: 100%; height: 100%; }
  .lg-sheen { position: absolute; top: 0; left: -100%; width: 50%; height: 100%; background: linear-gradient(90deg, transparent, rgba(255,255,255,0.06), transparent); animation: sheen-sweep 5s ease-in-out infinite; z-index: 4; pointer-events: none; }
  @keyframes sheen-sweep { 0%,100%{left:-100%} 50%{left:150%} }
  .lz-sweep { position: absolute; inset: -10%; border-radius: 50%; border: 1px solid transparent; border-top-color: rgba(0,229,255,0.15); animation: sweep-rotate 4s linear infinite; pointer-events: none; }
  @keyframes sweep-rotate { to{transform:rotate(360deg)} }
  .lz-pulse { position: absolute; inset: -5%; border-radius: 50%; border: 1px solid rgba(0,229,255,0.06); animation: pulse-ring 3s ease-out infinite; pointer-events: none; }
  @keyframes pulse-ring { 0%{transform:scale(0.8);opacity:1} 100%{transform:scale(1.5);opacity:0} }
  .lz-shield { position: absolute; bottom: -6px; left: 50%; transform: translateX(-50%); width: 24px; height: 24px; color: rgba(122,160,210,0.15); pointer-events: none; }
  .lz-spark { position: absolute; width: 2px; height: 2px; border-radius: 50%; background: #00e5ff; pointer-events: none; }
  .sa { top: 20%; left: 20%; animation: spark-fly 3s ease-in-out infinite; } .sb { bottom: 20%; right: 20%; animation: spark-fly 4s ease-in-out 1s infinite; }
  @keyframes spark-fly { 0%,100%{opacity:0;transform:scale(0)} 50%{opacity:0.8;transform:scale(1.5)} }

  .tee-viz { position: absolute; top: 18%; right: 12%; width: 60px; height: 60px; display: flex; align-items: center; justify-content: center; }
  .tee-ring { position: absolute; width: 100%; height: 100%; border: 1px solid rgba(0,229,255,0.1); border-radius: 50%; opacity: 0; }
  .tee-ring.phase { animation: tee-expand 1.5s ease-out forwards; }
  @keyframes tee-expand { from{transform:scale(0.5);opacity:0.6} to{transform:scale(1.8);opacity:0} }
  .tee-core { width: 32px; height: 32px; color: #00e5ff; opacity: 0; transform: scale(0.5); }
  .tee-core.phase { animation: tee-pop 0.5s ease forwards; }
  @keyframes tee-pop { to{opacity:1;transform:scale(1)} }

  .b-tray { text-align: center; width: 100%; max-width: 480px; flex-shrink: 0; }
  .b-kicker { font-size: 7px; letter-spacing: 0.35em; color: #00e5ff; display: block; margin-bottom: 10px; }
  .b-title { font-size: clamp(22px, 3vw, 36px); margin: 0 0 12px; letter-spacing: 0.05em; line-height: 1.15; }
  .b-body { font-size: clamp(11px, 1.2vw, 13px); color: rgba(168,200,240,0.55); line-height: 1.6; max-width: 400px; margin: 0 auto; }
  .module-preview { display: flex; flex-wrap: wrap; justify-content: center; gap: 5px; margin-top: 14px; }
  .mp-item { display: flex; flex-direction: column; align-items: center; gap: 2px; padding: 5px 8px; background: rgba(0,0,0,0.25); border: 1px solid rgba(122,160,210,0.06); border-radius: 6px; opacity: 0.35; transition: all 0.4s; min-width: 50px; }
  .mp-item.lit { opacity: 1; animation: mp-chase 3.6s ease-in-out infinite; animation-delay: var(--chase-delay, 0s); }
  /* mp-chase — a single glow travels chip to chip, left to right, in a
     loop (one-by-one ignition, never all at once). Unique to the boot
     story: no other surface in the project uses a traveling accent glow. */
  @keyframes mp-chase {
    0%, 100% { border-color: rgba(122,160,210,0.14); box-shadow: none; }
    5% { border-color: var(--mp-color); box-shadow: 0 0 14px var(--mp-color), inset 0 0 6px color-mix(in srgb, var(--mp-color) 25%, transparent); }
    13% { border-color: rgba(122,160,210,0.14); box-shadow: none; }
  }
  .mp-id { font-size: 11px; color: var(--mp-color); } .mp-name { font-size: 6px; color: rgba(122,160,210,0.4); }

  /* short viewports: keep the tray, chips and body from colliding */
  @media (max-height: 820px) {
    .logo-zone { width: 110px; height: 110px; }
    .b-title { font-size: clamp(18px, 2.4vw, 26px); margin-bottom: 8px; }
    .b-body { font-size: 11px; line-height: 1.45; }
    .module-preview { margin-top: 8px; }
    .b-actions { margin-top: 8px; }
    .b-kicker { margin-bottom: 6px; }
  }

  .b-actions { margin-top: 14px; flex-shrink: 0; }
  .cta-glass { position: relative; background: rgba(0,229,255,0.08); border: 1px solid rgba(0,229,255,0.2); border-radius: 8px; padding: 10px 28px; color: #00e5ff; font-size: 11px; letter-spacing: 0.2em; cursor: pointer; overflow: hidden; transition: all 0.3s; }
  .cta-glass:hover { background: rgba(0,229,255,0.15); border-color: rgba(0,229,255,0.4); box-shadow: 0 0 30px rgba(0,229,255,0.15); }
  .cta-glow { position: absolute; inset: 0; background: radial-gradient(circle at center, rgba(0,229,255,0.15), transparent 70%); opacity: 0; transition: opacity 0.3s; }
  .cta-glass:hover .cta-glow { opacity: 1; }
  .b-progress { font-size: 8px; color: rgba(122,160,210,0.25); }

  .b-nav { display: flex; align-items: center; gap: 10px; margin-top: 12px; flex-shrink: 0; }
  .b-arrow { width: 30px; height: 30px; border-radius: 6px; border: 1px solid rgba(122,160,210,0.1); background: rgba(0,0,0,0.2); color: rgba(168,200,240,0.5); font-size: 14px; cursor: pointer; transition: all 0.2s; }
  .b-arrow:hover:not(:disabled) { border-color: #00e5ff; color: #00e5ff; }
  .b-arrow:disabled { opacity: 0.2; cursor: not-allowed; }
  .b-dots { display: flex; gap: 6px; }
  .b-dot { width: 7px; height: 7px; border-radius: 50%; border: none; background: rgba(122,160,210,0.15); cursor: pointer; transition: all 0.3s; }
  .b-dot.lit { background: #00e5ff; box-shadow: 0 0 8px #00e5ff; }
  .b-dot.done { background: rgba(0,229,255,0.4); }
  .b-replay { width: 30px; height: 30px; border-radius: 6px; border: 1px solid rgba(122,160,210,0.1); background: rgba(0,0,0,0.2); color: rgba(168,200,240,0.4); font-size: 12px; cursor: pointer; transition: all 0.2s; }
  .b-replay:hover { border-color: #a855f7; color: #a855f7; }
  .b-skip { font-size: 7px; color: rgba(122,160,210,0.2); margin-top: 8px; }
  .kbd-legend { display: flex; align-items: center; gap: 6px; margin-top: 6px; flex-shrink: 0; }
  .kbd-key { display: inline-block; padding: 2px 6px; border-radius: 3px; border: 1px solid rgba(122,160,210,0.12); background: rgba(0,0,0,0.2); font-size: 7px; color: rgba(122,160,210,0.3); }
  .kbd-desc { font-size: 7px; color: rgba(122,160,210,0.2); }

  /* RIGHT PANEL — SCROLLABLE */
  .right-scroll { flex: 1; overflow-y: auto; display: flex; flex-direction: column; gap: 8px; padding-right: 4px; }
  .right-scroll::-webkit-scrollbar { width: 3px; }
  .right-scroll::-webkit-scrollbar-track { background: transparent; }
  .right-scroll::-webkit-scrollbar-thumb { background: rgba(122,160,210,0.15); border-radius: 2px; }

  .section { display: flex; flex-direction: column; gap: 3px; padding: 6px 0; border-bottom: 1px solid rgba(122,160,210,0.05); }
  .section-label { font-size: 7px; letter-spacing: 0.2em; color: rgba(122,160,210,0.3); margin-bottom: 2px; }

  .tally-bars { display: flex; height: 4px; border-radius: 2px; overflow: hidden; background: rgba(122,160,210,0.06); }
  .tally-for { background: linear-gradient(90deg, #22c55e, #00e5ff); transition: width 0.5s; }
  .tally-against { background: rgba(239,68,68,0.3); transition: width 0.5s; }
  .tally-val { font-size: 7px; color: rgba(122,160,210,0.25); margin-top: 2px; }

  .prop-name { font-size: 9px; display: block; }
  .prop-block { font-size: 7px; color: rgba(122,160,210,0.25); display: block; margin-top: 1px; }

  .stake-bars { display: flex; gap: 6px; height: 28px; align-items: flex-end; }
  .stake-item { flex: 1; display: flex; flex-direction: column; align-items: center; gap: 2px; }
  .stake-bar { width: 100%; border-radius: 2px; transition: height 0.5s; }
  .stake-name { font-size: 6px; color: rgba(122,160,210,0.25); }

  .val-dots { display: flex; gap: 6px; }
  .val-dot { width: 18px; height: 18px; border-radius: 50%; display: flex; align-items: center; justify-content: center; animation: val-pulse 2s ease-in-out infinite; }
  @keyframes val-pulse { 0%,100%{transform:scale(1)} 50%{transform:scale(1.1)} }
  .val-dot-label { font-size: 6px; color: #fff; text-shadow: 0 0 4px rgba(0,0,0,0.5); }

  .reward-val { font-size: 11px; display: block; }
  .reward-tick { color: #f59e0b; margin-right: 4px; }
  .reward-sub { font-size: 7px; color: rgba(122,160,210,0.25); display: block; margin-top: 1px; }

  .eco-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 3px; }
  .eco-item { display: flex; justify-content: space-between; background: rgba(0,0,0,0.15); border-radius: 3px; padding: 3px 5px; }
  .eco-label { font-size: 6px; color: rgba(122,160,210,0.25); }
  .eco-val { font-size: 8px; color: rgba(168,200,240,0.6); }

  .propq-list { display: flex; flex-direction: column; gap: 2px; }
  .propq-item { display: flex; gap: 6px; align-items: center; background: rgba(0,0,0,0.12); border-radius: 3px; padding: 3px 5px; }
  .propq-id { font-size: 7px; color: #a855f7; flex-shrink: 0; }
  .propq-title { font-size: 8px; color: rgba(168,200,240,0.5); flex: 1; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .propq-votes { font-size: 7px; color: #22c55e; flex-shrink: 0; }

  .oracle-feeds { display: flex; flex-direction: column; gap: 1px; }
  .oracle-feed { display: flex; justify-content: space-between; padding: 2px 4px; border-radius: 2px; }
  .oracle-feed:nth-child(odd) { background: rgba(0,0,0,0.08); }
  .oracle-pair { font-size: 7px; color: rgba(122,160,210,0.3); }
  .oracle-price { font-size: 8px; }

  .net-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 3px; }
  .net-item { display: flex; justify-content: space-between; background: rgba(0,0,0,0.15); border-radius: 3px; padding: 3px 5px; }
  .net-label2 { font-size: 6px; color: rgba(122,160,210,0.25); }
  .net-val2 { font-size: 8px; color: rgba(168,200,240,0.6); }

  .sec-list { display: flex; flex-direction: column; gap: 2px; }
  .sec-row { display: flex; justify-content: space-between; padding: 2px 4px; }
  .sec-name { font-size: 7px; color: rgba(122,160,210,0.3); }
  .sec-stat { font-size: 8px; }

  .mod-health { display: flex; flex-direction: column; gap: 3px; }
  .mh-item { display: flex; align-items: center; gap: 6px; }
  .mh-id { font-size: 8px; width: 12px; text-align: center; }
  .mh-bar { flex: 1; height: 3px; background: rgba(122,160,210,0.08); border-radius: 2px; overflow: hidden; }
  .mh-fill { height: 100%; border-radius: 2px; transition: width 0.5s; }
  .mh-pct { font-size: 7px; color: rgba(122,160,210,0.3); width: 22px; text-align: right; }

  .bridge-list { display: flex; flex-direction: column; gap: 2px; }
  .bridge-row { display: flex; align-items: center; gap: 6px; padding: 2px 4px; }
  .bridge-dot { width: 5px; height: 5px; border-radius: 50%; flex-shrink: 0; }
  .bridge-name { font-size: 7px; color: rgba(122,160,210,0.35); width: 50px; }
  .bridge-val { font-size: 7px; color: rgba(168,200,240,0.4); }

  .epoch-bar { height: 3px; background: rgba(122,160,210,0.06); border-radius: 2px; overflow: hidden; }
  .epoch-fill { height: 100%; background: linear-gradient(90deg, #00e5ff, #a855f7); border-radius: 2px; transition: width 0.5s; }
  .epoch-sub { font-size: 7px; color: rgba(122,160,210,0.25); margin-top: 2px; }

  .ticker-wrap { display: flex; flex-direction: column; gap: 2px; }
  .ticker-line { display: flex; align-items: center; gap: 5px; padding: 1px 4px; }
  .ticker-dot { font-size: 6px; flex-shrink: 0; }
  .ticker-text { font-size: 7px; color: rgba(168,200,240,0.45); }

  .boot-footer { font-size: 7px; color: rgba(122,160,210,0.2); text-align: center; padding: 6px; letter-spacing: 0.15em; flex-shrink: 0; border-top: 1px solid rgba(122,160,210,0.05); }

  /* RESPONSIVE */
  @media (max-width: 1100px) { .boot-grid { grid-template-columns: 1fr; } .boot-left,.boot-right { display: none; } .center-panel { height: 100vh; } }
</style>
