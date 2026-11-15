<script lang="ts">
  import { pal } from "../lib/palette.svelte";
  import { onMount } from "svelte";
  import { gate } from "../lib/gateState.svelte";
  import ProofPanel from "./ProofPanel.svelte";

  // Eight movements (founder order, 2026-11-15): present tense, the complete
  // system. Operational status lives on each module's own screen, not here.
  const BEATS = [
    { kicker:"THE UNVERIFIED MACHINE", title:"Machines Act. Nobody Can Prove What They Did.", body:"Software spends money, books freight and accepts deliveries with no person in the loop. When it gets one wrong, nothing it leaves behind would satisfy a court, a regulator or a stranger. A log is a claim. HARMOS turns every machine action into evidence.", accent:"red" },
    { kicker:"THREE INDEPENDENT MINDS", title:"One Builds. One Challenges. One Guards.", body:"Harmos builds the action, Noorix challenges it and Aegis holds the veto. No mind approves its own work, so a consequential act reaches the world only after independent review.", accent:"cyan" },
    { kicker:"ML-DSA-87", title:"Every Decision Is Signed.", body:"Each act is signed with ML-DSA-87, the NIST FIPS 204 post-quantum signature standard, and chained to the act before it. Anyone holding the public key checks a signature without asking us.", accent:"violet" },
    { kicker:"SIXTEEN MODULES", title:"Sixteen Modules. One Evidence Layer.", body:"Synod deliberates. Oracle checks. Genesis isolates. Citadel keeps the keys. Conduit carries. Machina settles. Stamp binds a handoff. Fleet contains. Sentinel watches. Verdict judges, Custodian escrows, Herald carries reputation and Agora opens the API. Cockpit commands, Studio builds and Explorer audits.", accent:"amber" },
    { kicker:"SEALED RECEIPTS", title:"Every Act Leaves a Receipt.", body:"Each receipt is signed and folded into three domain-separated Merkle trees: a day tree of receipts, a checkpoint log of days and a registry of keys. Anyone walks a receipt from its leaf to the root and checks every step.", accent:"cyan" },
    { kicker:"ONE EVIDENCE LAYER", title:"Machines Pay. Goods Move.", body:"A payment between two machines and a crate crossing a port leave the same kind of evidence. Machina gives each machine an identity and a record it carries between counterparties. Stamp binds a physical handoff to the delivery it claims.", accent:"amber" },
    { kicker:"TRUST, AS A PRODUCT", title:"Even a Dispute Has a Court.", body:"Verdict checks a counterparty before you deal and rules on sealed evidence when a deal breaks. Custodian holds escrow behind threshold signatures. Herald carries a verified history across platforms. Agora opens all of it through one API. Patent pending: USPTO #63/915,788.", accent:"violet" },
    { kicker:"THE THRESHOLD", title:"Observation Is Free. Action Requires Verification.", body:"Every module is open to your eyes. The moment you act, HARMOS verifies you. That verification is not the wall around the product. It is the product.", accent:"white" },
  ];

  const MODULES = $derived([
    {id:"S",name:"Synod",color:pal("00e5ff")},{id:"O",name:"Oracle",color:pal("a855f7")},
    {id:"G",name:"Genesis",color:pal("f59e0b")},{id:"C",name:"Citadel",color:pal("00e5ff")},
    {id:"D",name:"Conduit",color:pal("a855f7")},{id:"M",name:"Machina",color:pal("f59e0b")},
    {id:"T",name:"Stamp",color:pal("00e5ff")},{id:"F",name:"Fleet",color:pal("a855f7")},
    {id:"N",name:"Sentinel",color:pal("ef4444")},{id:"V",name:"Verdict",color:pal("00e5ff")},
    {id:"U",name:"Custodian",color:pal("f59e0b")},{id:"H",name:"Herald",color:pal("a855f7")},
    {id:"A",name:"Agora",color:pal("22c55e")},
    {id:"◈",name:"Cockpit",color:pal("00e5ff")},{id:"⌘",name:"Studio",color:pal("f59e0b")},
    {id:"❖",name:"Explorer",color:pal("22c55e")},
  ]);

  let ready = $state(false);
  let beat = $state(0);
  let eyeOpen = $state(true);
  let teePhase = $state(0);
  let modulesLit = $state(0);
  // ── SCRAMBLE DECODE — module grid decrypts cell by cell ──────────
  // Unlit cells cycle cipher glyphs at 14fps; the frontier cell gets a
  // scanline sweep; when lit, the glyph locks onto its true letter.
  const GLYPHS = "01#%&$@*+!?ΞΔΨΦ§¶Ø";
  let decodeTick = $state(0);


  onMount(() => {
    ready = true;
    // 2026-11-15: a scripted boot log ("ML-DSA-87: keypair generated",
    // "Module_SYNOD: loaded", "Cryptographic boundary: sealed") printed here on
    // a timer. None of it reported anything. It is removed; the PROOF panel on
    // the right shows what the system actually measures.
    const eyeT = setInterval(()=>{eyeOpen=false;setTimeout(()=>eyeOpen=true,150)},4000);
    const teeT = setInterval(()=>teePhase=(teePhase+1)%4,1200);
    const modT = setInterval(()=>{if(modulesLit<MODULES.length)modulesLit++},300);
    const decT = setInterval(()=>decodeTick++,70);
    return ()=>{[eyeT,teeT,modT,decT].forEach(clearInterval)};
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
      <div class="modseq-wrap">
        <span class="mono modseq-label">THE SIXTEEN</span>
        <div class="modseq-grid">{#each MODULES as mod,i}<div class="modseq-item" class:lit={modulesLit>i} class:decoding={modulesLit===i} style="--m-color:{mod.color}"><span class="mono modseq-id">{modulesLit > i ? mod.id : GLYPHS[(decodeTick * 7 + i * 13) % GLYPHS.length]}</span></div>{/each}</div>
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
                  <circle cx="30" cy="30" r="22" fill="none" stroke={`${pal("00e5ff")}`} stroke-width="0.6" opacity="0.3"><animate attributeName="r" values="18;26;18" dur="2.5s" repeatCount="indefinite"/><animate attributeName="opacity" values="0.3;0.1;0.3" dur="2.5s" repeatCount="indefinite"/></circle>
                  <circle cx="30" cy="30" r="15" fill="none" stroke={`${pal("a855f7")}`} stroke-width="0.6" opacity="0.4"><animate attributeName="r" values="12;18;12" dur="2s" repeatCount="indefinite"/></circle>
                  <circle cx="30" cy="30" r="10" fill={`${pal("020406")}`} stroke={`${pal("f59e0b")}`} stroke-width="1.2" opacity="0.9"><animate attributeName="stroke-width" values="1.2;2;1.2" dur="3s" repeatCount="indefinite"/></circle>
                  <circle cx="30" cy="30" r="5" fill={`${pal("00e5ff")}`} opacity={eyeOpen?1:0.2}><animate attributeName="fill" values={`${pal("00e5ff")};${pal("a855f7")};${pal("f59e0b")};${pal("00e5ff")}`} dur="4s" repeatCount="indefinite"/></circle>
                  {#each [0,45,90,135,180,225,270,315] as angle}
                    <line x1="30" y1="30" x2="{30+Math.cos(angle*Math.PI/180)*28}" y2="{30+Math.sin(angle*Math.PI/180)*28}" stroke={`${pal("00e5ff")}`} stroke-width="0.4" opacity="0.15"><animate attributeName="opacity" values="0.15;0.5;0.15" dur="2s" repeatCount="indefinite" begin="{angle/360}s"/></line>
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
    </aside>
  </div>
  <footer class="boot-footer mono">HARMOS Q-DECK v3.0.0 &middot; ML-DSA-87 SIGNATURES &middot; USPTO #63/915,788</footer>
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


  .modseq-wrap { flex-shrink: 0; margin-top: 6px; }
  .modseq-label { font-size: 7px; letter-spacing: 0.15em; color: rgb(var(--pal-7aa0d2) / 0.3); margin-bottom: 3px; }
  .modseq-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 3px; }
  .modseq-item { background: rgb(var(--pal-000000) / 0.25); border: 1px dashed rgb(var(--pal-7aa0d2) / 0.14); border-radius: 4px; padding: 3px; text-align: center; transition: all 0.4s; position: relative; overflow: hidden; }
  .modseq-id { font-size: 10px; color: rgb(var(--pal-3a4a62)); display: block; }
  .modseq-item.decoding { border-style: solid; border-color: color-mix(in srgb, var(--m-color) 45%, transparent); }
  .modseq-item.decoding .modseq-id { color: color-mix(in srgb, var(--m-color) 70%, rgb(var(--pal-7aa0d2))); }
  .modseq-item.decoding::after { content: ""; position: absolute; inset: 0; background: linear-gradient(180deg, transparent 35%, color-mix(in srgb, var(--m-color) 22%, transparent) 50%, transparent 65%); animation: modscan 0.5s linear infinite; }
  @keyframes modscan { 0% { transform: translateY(-70%); } 100% { transform: translateY(70%); } }
  .modseq-item.lit { border-style: solid; border-color: var(--m-color); box-shadow: 0 0 8px var(--m-color); }
  .modseq-item.lit .modseq-id { color: var(--m-color); text-shadow: 0 0 8px var(--m-color); }

  /* CENTER */
  .center-stage { display: flex; align-items: center; justify-content: center; position: relative; cursor: pointer; min-height: 0; outline: none; }
  .center-panel { width: 100%; height: 100%; background: rgb(var(--pal-080c12) / 0.5); backdrop-filter: blur(16px); border: 1px solid rgb(var(--pal-7aa0d2) / 0.1); border-radius: 16px; display: flex; flex-direction: column; position: relative; overflow: hidden; }
  .orbit-border { position: absolute; inset: 0; border-radius: 16px; padding: 1.5px; background: conic-gradient(from 0deg, transparent 0%, rgb(var(--pal-00e5ff)) 25%, rgb(var(--pal-a855f7)) 50%, rgb(var(--pal-f59e0b)) 75%, transparent 100%); animation: orbit-spin 8s linear infinite; mask: linear-gradient(rgb(var(--pal-ffffff)) 0 0) content-box, linear-gradient(rgb(var(--pal-ffffff)) 0 0); -webkit-mask: linear-gradient(rgb(var(--pal-ffffff)) 0 0) content-box, linear-gradient(rgb(var(--pal-ffffff)) 0 0); mask-composite: exclude; -webkit-mask-composite: xor; pointer-events: none; }
  @keyframes orbit-spin { to{transform:rotate(360deg)} }
  .corner { position: absolute; width: 18px; height: 18px; pointer-events: none; z-index: 3; }
  .corner i { position: absolute; width: 10px; height: 1px; background: rgb(var(--pal-00e5ff) / 0.35); }
  .c-tl { top: 12px; left: 12px; } .c-tl i:first-child { top: 0; left: 0; } .c-tl i:last-child { top: 0; left: 0; width: 1px; height: 10px; }
  .c-tr { top: 12px; right: 12px; transform: rotate(90deg); } .c-bl { bottom: 12px; left: 12px; transform: rotate(270deg); } .c-br { bottom: 12px; right: 12px; transform: rotate(180deg); }
  .boot-vlabel { position: absolute; right: 12px; top: 50%; transform: translateY(-50%) rotate(90deg); font-size: 7px; letter-spacing: 0.35em; color: rgb(var(--pal-7aa0d2) / 0.15); pointer-events: none; z-index: 3; }

  .boot-inner { position: relative; z-index: 4; flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: space-between; padding: 18px; min-height: 0; overflow-y: auto; }
  .b-stage { position: relative; width: 100%; display: flex; align-items: center; justify-content: center; flex: 1; min-height: 0; }
  .logo-zone { position: relative; width: 160px; height: 160px; display: flex; align-items: center; justify-content: center; }
  .logo-zone.lit { animation: logo-bloom 2.5s ease both; }
  @keyframes logo-bloom { from{opacity:0;transform:scale(0.85)} to{opacity:1;transform:scale(1)} }
  .lz-floor { position: absolute; bottom: -12px; width: 120px; height: 10px; background: radial-gradient(ellipse, rgb(var(--pal-00e5ff) / 0.08), transparent 70%); border-radius: 50%; animation: floor-pulse 3s ease-in-out infinite; }
  @keyframes floor-pulse { 0%,100%{transform:scale(1);opacity:0.5} 50%{transform:scale(1.1);opacity:1} }
  .lg-refl { position: absolute; top: 10px; width: 120px; height: 120px; object-fit: contain; opacity: 0.06; transform: scaleY(-1); mask-image: linear-gradient(to bottom, rgb(var(--pal-000000) / 0.3), transparent); -webkit-mask-image: linear-gradient(to bottom, rgb(var(--pal-000000) / 0.3), transparent); pointer-events: none; }
  .lz-ring { position: absolute; width: 145px; height: 145px; border: 1px solid rgb(var(--pal-00e5ff) / 0.08); border-radius: 50%; animation: ring-spin 20s linear infinite; }
  @keyframes ring-spin { to{transform:rotate(360deg)} }
  .lz-dust { position: absolute; inset: -20%; pointer-events: none; }
  .lz-dust i { position: absolute; width: 1.5px; height: 1.5px; border-radius: 50%; background: rgb(var(--pal-00e5ff)); opacity: 0.3; }
  .lz-dust i:nth-child(1){top:20%;left:30%;animation:dust-drift 5s infinite} .lz-dust i:nth-child(2){top:40%;left:70%;animation:dust-drift 7s infinite} .lz-dust i:nth-child(3){top:60%;left:20%;animation:dust-drift 6s infinite} .lz-dust i:nth-child(4){top:80%;left:50%;animation:dust-drift 8s infinite} .lz-dust i:nth-child(5){top:30%;left:80%;animation:dust-drift 5.5s infinite} .lz-dust i:nth-child(6){top:70%;left:40%;animation:dust-drift 7.5s infinite}
  @keyframes dust-drift { 0%,100%{opacity:0;transform:translateY(0)} 50%{opacity:0.6;transform:translateY(-15px)} }
  .lg-base { width: 120px; height: 120px; object-fit: contain; position: relative; z-index: 2; filter: drop-shadow(0 0 20px rgb(var(--pal-00e5ff) / 0.15)); }
  .lg-ghost { position: absolute; width: 28px; height: 28px; border-radius: 50%; opacity: 0; filter: blur(8px); z-index: 1; }
  .g-c { background: rgb(var(--pal-00e5ff)); animation: ghost-orb 5s ease-in-out infinite; top: 8px; left: 8px; }
  .g-v { background: rgb(var(--pal-a855f7)); animation: ghost-orb 5s ease-in-out 1.6s infinite; top: 8px; right: 8px; }
  .g-a { background: rgb(var(--pal-f59e0b)); animation: ghost-orb 5s ease-in-out 3.3s infinite; bottom: 8px; left: 50%; transform: translateX(-50%); }
  @keyframes ghost-orb { 0%,100%{opacity:0;transform:scale(0.5)} 50%{opacity:0.5;transform:scale(1.2)} }
  .quantum-eye { position: absolute; top: 50%; left: 50%; transform: translate(-50%,-50%); width: 60px; height: 60px; z-index: 3; pointer-events: none; }
  .eye-svg { width: 100%; height: 100%; }
  .lg-sheen { position: absolute; top: 0; left: -100%; width: 50%; height: 100%; background: linear-gradient(90deg, transparent, rgb(var(--pal-ffffff) / 0.06), transparent); animation: sheen-sweep 5s ease-in-out infinite; z-index: 4; pointer-events: none; }
  @keyframes sheen-sweep { 0%,100%{left:-100%} 50%{left:150%} }
  .lz-sweep { position: absolute; inset: -10%; border-radius: 50%; border: 1px solid transparent; border-top-color: rgb(var(--pal-00e5ff) / 0.15); animation: sweep-rotate 4s linear infinite; pointer-events: none; }
  @keyframes sweep-rotate { to{transform:rotate(360deg)} }
  .lz-pulse { position: absolute; inset: -5%; border-radius: 50%; border: 1px solid rgb(var(--pal-00e5ff) / 0.06); animation: pulse-ring 3s ease-out infinite; pointer-events: none; }
  @keyframes pulse-ring { 0%{transform:scale(0.8);opacity:1} 100%{transform:scale(1.5);opacity:0} }
  .lz-shield { position: absolute; bottom: -6px; left: 50%; transform: translateX(-50%); width: 24px; height: 24px; color: rgb(var(--pal-7aa0d2) / 0.15); pointer-events: none; }
  .lz-spark { position: absolute; width: 2px; height: 2px; border-radius: 50%; background: rgb(var(--pal-00e5ff)); pointer-events: none; }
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
    .logo-zone { width: 110px; height: 110px; }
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
</style>
