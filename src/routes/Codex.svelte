<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // Codex — HARMOS Q-DECK OPERATOR'S GUIDE · Phase 14
  // ─────────────────────────────────────────────────────────────────────
  // The teaching surface. Seven chapters explain the entire deck — what
  // HARMOS is, how the conclave rules, how receipts prove, how to build
  // agents, what the HARMOS agent is, what live/mock means, and the
  // keyboard contract. Every chapter deep-links into the module it
  // teaches — the guide never just tells, it takes you there.
  //
  // READ PROGRESS: chapters you visit are marked read and persisted in
  // localStorage ("qdeck:codex-read"). The rail dots are honest — they
  // track where YOU have been, nothing else.
  //
  // USPTO Patent #63/915,788 · Three sovereigns. One quorum.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount, untrack } from "svelte";
  import { link, setProvenance } from "../lib/live.svelte";
  import { go, route } from "../lib/router.svelte";

  const level = $derived(link.gatewayUp ? "live" : "mock");
  $effect(() => { setProvenance("codex-page", level); });

  // ── §1 · CHAPTERS ────────────────────────────────────────────────────

  interface Chapter { id: string; num: string; title: string; }
  const CHAPTERS: Chapter[] = [
    { id: "orientation", num: "01", title: "ORIENTATION" },
    { id: "conclave",    num: "02", title: "THE CONCLAVE" },
    { id: "receipts",    num: "03", title: "RECEIPTS & PROOFS" },
    { id: "studio",      num: "04", title: "BUILDING AGENTS" },
    { id: "agent",       num: "05", title: "THE HARMOS AGENT" },
    { id: "livemock",    num: "06", title: "LIVE vs MOCK" },
    { id: "keyboard",    num: "07", title: "KEYBOARD & KEYS" },
  ];

  let active = $state<string>("orientation");

  const READ_KEY = "qdeck:codex-read";
  let readSet = $state<string[]>(loadRead());

  function loadRead(): string[] {
    try {
      const raw = localStorage.getItem(READ_KEY);
      return raw ? (JSON.parse(raw) as string[]) : [];
    } catch { return []; }
  }

  function selectChapter(id: string): void {
    active = id;
    if (!readSet.includes(id)) {
      readSet = [...readSet, id];
      try { localStorage.setItem(READ_KEY, JSON.stringify(readSet)); } catch { /* storage full — progress is a nicety, not a need */ }
    }
  }

  // ── §2 · MODULE ATLAS — every real route, hand-curated one-liners ────

  interface AtlasEntry { glyph: string; name: string; route: string; desc: string; }
  const ATLAS: AtlasEntry[] = [
    { glyph: "◈", name: "COCKPIT",   route: "/cockpit",   desc: "Mission control. Posture, live signals, the module grid." },
    { glyph: "⚖", name: "VERDICT",   route: "/verdict",   desc: "The Weighing. Watch the conclave deliberate and rule." },
    { glyph: "⌘", name: "STUDIO",    route: "/studio",    desc: "Build, test, deploy sovereign agents — live blueprint preview." },
    { glyph: "❖", name: "EXPLORER",  route: "/explorer",  desc: "The receipt ledger. Prove any action happened — or didn't." },
    { glyph: "◬", name: "SYNOD",     route: "/synod",     desc: "The tri-agent council: Harmos + Noorix + Aegis, 2-of-3 quorum." },
    { glyph: "⌬", name: "MACHINA",   route: "/machina",   desc: "Economics. Tiers, settlement, the sovereign fund." },
    { glyph: "✦", name: "AGORA",     route: "/agora",     desc: "The marketplace. Orders, escrow, settlement flows." },
    { glyph: "⛨", name: "CUSTODIAN", route: "/custodian", desc: "Treasury & escrow custody. Wallets, holds, payout schedules." },
    { glyph: "◉", name: "ORACLE",    route: "/oracle",    desc: "Semantic intel. Risk router, drift detection, RAG — and the knowledge board: click any two chips to trace the shortest circuit between concepts." },
    { glyph: "⎇", name: "GENESIS",   route: "/genesis",   desc: "Sandboxing. WASM sandboxes, syscall audits, fuel metering." },
    { glyph: "▣", name: "CITADEL",   route: "/citadel",   desc: "Hardware enclave. Attestation, PCR registers, PQ key vault." },
    { glyph: "⚠", name: "SENTINEL",  route: "/sentinel",  desc: "Threat defense. Watchdogs, circuit breakers, quarantine." },
    { glyph: "≋", name: "CONDUIT",   route: "/conduit",   desc: "P2P mesh. Noise-encrypted peers, CRDT delta sync." },
    { glyph: "✧", name: "STAMP",     route: "/stamp",     desc: "Trust protocol. Digital twins, threshold escrow, manifests." },
    { glyph: "⛁", name: "FLEET",     route: "/fleet",     desc: "Fleet posture. Models, compute, capacity at a glance." },
    { glyph: "✉", name: "HERALD",    route: "/herald",    desc: "Notification plane. Broadcasts, alerts, the message mesh." },
  ];

  // ── §3 · CONCLAVE PIPELINE (the visual every chapter shares) ─────────

  const PIPELINE = [
    { glyph: "⎇", name: "WORKER",     sub: "normalizes",   tone: "" },
    { glyph: "⚔", name: "RED TEAM",   sub: "attacks it",   tone: "v" },
    { glyph: "⚖", name: "COMPLIANCE", sub: "checks law",   tone: "a" },
    { glyph: "◉", name: "REALITY",    sub: "ground truth", tone: "" },
    { glyph: "◈", name: "ARBITER",    sub: "rules",        tone: "v" },
    { glyph: "✦", name: "RECEIPT",    sub: "ML-DSA-87",    tone: "g" },
  ];

  const TIERS = [
    { t: "T1", label: "LOW RISK",  desc: "Auto-approved by the conclave; no human in the loop.", cls: "intel" },
    { t: "T2", label: "MODERATE",  desc: "The conclave deliberates; may pause for review.", cls: "proof" },
    { t: "T3", label: "ELEVATED",  desc: "Always HITL escrow; 3-of-4 signatures to release.", cls: "amber" },
    { t: "T4", label: "CRITICAL",  desc: "Synod veto armed; Aegis can stop the action outright.", cls: "alert" },
  ];

  const KEYS = [
    { k: "ESC",      desc: "Leave any module — returns to the cockpit" },
    { k: "CTRL K",   desc: "Command palette — every page, module, action, receipt" },
    { k: "SPACE ×9", desc: "Skip the boot story instantly" },
    { k: "⏎",        desc: "Submit forms · open the focused receipt" },
    { k: "TAB",      desc: "Walk every control in order, always operable" },
  ];

  function onKey(e: KeyboardEvent): void {
    if (e.key === "Escape") { e.preventDefault(); go("/cockpit"); }
  }

  // Deep links: #/codex?ch=receipts opens that chapter directly (used by
  // the LEARN → links on Explorer, Studio, and friends). Reactive on the
  // raw hash so chapter links work even while already inside the Codex.
  $effect(() => {
    // Tracked dep: route.raw ONLY. `active` is read untracked — otherwise
    // an in-page chapter click would refire this effect and snap back.
    const m = route.raw.match(/[?&]ch=([a-z]+)/);
    if (m && CHAPTERS.some((c) => c.id === m[1])) selectChapter(m[1]);
    else if (untrack(() => active) !== "orientation") selectChapter("orientation"); // bare #/codex lands on chapter 01
  });

  // The chapter you land on counts as read.
  onMount(() => {
    if (!readSet.includes(active)) {
      readSet = [...readSet, active];
      try { localStorage.setItem(READ_KEY, JSON.stringify(readSet)); } catch { /* non-fatal */ }
    }
  });
</script>

<svelte:window onkeydown={onKey} />

<main class="codex" role="application" aria-label="The Codex — operator's guide">
  <div class="codex-wrap">
    <header class="codex-head">
      <div>
        <h1 class="font-display">THE <span class="spectral-text">CODEX</span></h1>
        <p class="mono text-faint">OPERATOR'S GUIDE · SEVEN CHAPTERS</p>
      </div>
      <span class="chip chip-{level}">{level}</span>
      <a class="btn-ghost btn-sm" href="#/cockpit">← COCKPIT</a>
    </header>

    <div class="codex-grid">
      <!-- ── CHAPTER RAIL ─────────────────────────────────────────────── -->
      <nav class="rail hud-panel" aria-label="Chapters">
        <h2 class="micro">CHAPTERS</h2>
        {#each CHAPTERS as ch (ch.id)}
          <button class="ch" class:on={active === ch.id} onclick={() => selectChapter(ch.id)}>
            <span class="ch-n font-display">{ch.num}</span>
            <span class="ch-t">{ch.title}</span>
            <span class="ch-dot" class:dim={!readSet.includes(ch.id)} aria-label={readSet.includes(ch.id) ? "read" : "unread"}></span>
          </button>
        {/each}
        <div class="rail-foot mono">READING TIME ≈ 6 MIN<br>EVERY CHAPTER LINKS INTO<br>THE MODULE IT TEACHES</div>
      </nav>

      <!-- ── CHAPTER BODY ─────────────────────────────────────────────── -->
      <div class="body-col">

        {#if active === "orientation"}
          <section class="chap hud-in">
            <div class="chap-k mono">CHAPTER 01 · ORIENTATION</div>
            <h2 class="font-display">ONE DECK. <span class="spectral-text">SIXTEEN INSTRUMENTS.</span></h2>
            <p class="chap-p">HARMOS is a sovereign AI operating deck: every action an agent takes is deliberated by a five-agent conclave, sealed into a cryptographic receipt, and anchored into a tamper-evident ledger. This chapter is the map — pick an instrument to enter it.</p>
          </section>

          <section class="flow hud-panel">
            <h3 class="micro">THE PIPELINE EVERY ACTION TRAVELS</h3>
            <div class="flow-track">
              <div class="flow-line" aria-hidden="true"></div>
              <div class="flow-pulse" aria-hidden="true"></div>
              {#each PIPELINE as n (n.name)}
                <div class="fnode {n.tone}">
                  <div class="glyph">{n.glyph}</div>
                  <div class="fn">{n.name}</div>
                  <div class="fs">{n.sub}</div>
                </div>
              {/each}
            </div>
          </section>

          <section class="atlas hud-panel">
            <h3 class="micro">THE DECK AT A GLANCE · CLICK TO ENTER</h3>
            <div class="atlas-grid">
              {#each ATLAS as m (m.route)}
                <a class="mod" href="#{m.route}">
                  <span class="enter mono">ENTER →</span>
                  <div class="mg">{m.glyph}</div>
                  <div class="mn font-display">{m.name}</div>
                  <div class="md">{m.desc}</div>
                </a>
              {/each}
            </div>
          </section>

        {:else if active === "conclave"}
          <section class="chap hud-in">
            <div class="chap-k mono">CHAPTER 02 · THE CONCLAVE</div>
            <h2 class="font-display">FIVE AGENTS. <span class="spectral-text">ONE VERDICT.</span></h2>
            <p class="chap-p">No single model is ever trusted alone. Every proposed action travels the pipeline: the Worker normalizes it, the Red Team attacks it, Compliance checks it against law, the Reality Checker validates it against live ground truth, and the Arbiter computes a weighted mathematical consensus — the confidence score you see on every receipt.</p>
          </section>
          <section class="flow hud-panel">
            <h3 class="micro">THE FIVE, IN ORDER</h3>
            <div class="flow-track">
              <div class="flow-line" aria-hidden="true"></div>
              <div class="flow-pulse" aria-hidden="true"></div>
              {#each PIPELINE as n (n.name)}
                <div class="fnode {n.tone}">
                  <div class="glyph">{n.glyph}</div>
                  <div class="fn">{n.name}</div>
                  <div class="fs">{n.sub}</div>
                </div>
              {/each}
            </div>
          </section>
          <section class="hud-panel chap-body">
            <h3 class="micro">VERDICT SEMANTICS</h3>
            <div class="fact-grid">
              <div class="fact"><span class="fact-h intel">APPROVED</span><p>The action executed. The receipt is proof it happened.</p></div>
              <div class="fact"><span class="fact-h amber">PAUSED</span><p>The conclave held it. Human-in-the-loop escrow required.</p></div>
              <div class="fact"><span class="fact-h amber">ESCROW</span><p>3-of-4 threshold signatures needed to release.</p></div>
              <div class="fact"><span class="fact-h alert">HALTED</span><p>The Synod vetoed. The action did NOT execute — and the refusal is receipted too.</p></div>
            </div>
            <p class="chap-p">Watch a live deliberation: <a class="inline-link" href="#/verdict">ENTER THE WEIGHING →</a></p>
          </section>

        {:else if active === "receipts"}
          <section class="chap hud-in">
            <div class="chap-k mono">CHAPTER 03 · RECEIPTS &amp; PROOFS</div>
            <h2 class="font-display">EVERY ACTION LEAVES <span class="spectral-text">A SEAL.</span></h2>
            <p class="chap-p">A receipt is a cryptographic artifact: a unique ID, the verdict, the Arbiter's confidence score, a timestamp, and an ML-DSA-87 post-quantum attestation. Receipts are appended to a Merkle-DAG — change any single leaf and the root changes, so history cannot be rewritten without detection.</p>
          </section>
          <section class="hud-panel chap-body">
            <h3 class="micro">HOW TO PROVE A RECEIPT</h3>
            <ol class="steps mono">
              <li>Open the <a class="inline-link" href="#/explorer">CHRONICLE EXPLORER</a> — the ledger lists every sealed receipt.</li>
              <li>Click any row — or any node on the LEDGER RIVER — to open its detail card.</li>
              <li>Press <b>PROVE INCLUSION</b>. The gateway walks the Merkle path from leaf to root and answers valid or not.</li>
              <li><span class="intel">✓ emerald</span> = the receipt is in the tamper-evident ledger. <span class="alert">✕ scarlet</span> = tampered, or never existed.</li>
            </ol>
            <p class="chap-p">This is the audit surface a regulator lands on: the product's core promise, made verifiable in one click.</p>
          </section>

        {:else if active === "studio"}
          <section class="chap hud-in">
            <div class="chap-k mono">CHAPTER 04 · BUILDING AGENTS</div>
            <h2 class="font-display">FROM NAME TO <span class="spectral-text">SOVEREIGN AGENT.</span></h2>
            <p class="chap-p">The Studio lifecycle: browse registered agents, create one with a name and purpose, watch the blueprint preview arm itself as you type, then EXECUTE — firing a real conclave deliberation that returns a real sealed verdict.</p>
          </section>
          <section class="hud-panel chap-body">
            <h3 class="micro">THE FOUR TIERS — KNOW BEFORE YOU DEPLOY</h3>
            <div class="fact-grid">
              {#each TIERS as t (t.t)}
                <div class="fact"><span class="fact-h {t.cls}">{t.t} · {t.label}</span><p>{t.desc}</p></div>
              {/each}
            </div>
            <p class="chap-p">The tier badge on every agent card tells you the risk level before you press execute. Build one now: <a class="inline-link" href="#/studio">ENTER THE STUDIO →</a></p>
          </section>

        {:else if active === "agent"}
          <section class="chap hud-in">
            <div class="chap-k mono">CHAPTER 05 · THE HARMOS AGENT</div>
            <h2 class="font-display">ASK THE DECK <span class="spectral-text">ITSELF.</span></h2>
            <p class="chap-p">The glowing <b>H</b> at the edge of every screen is HARMOS — the deck's own agent. Click it and the interface steps aside: a fullscreen presence that answers questions about the system, grounded in the indexed HARMOS documents.</p>
          </section>
          <section class="hud-panel chap-body">
            <h3 class="micro">THE HONESTY CONTRACT</h3>
            <ol class="steps mono">
              <li>The badge reads <span class="intel">LIVE</span> when the local model answers, <span class="amber">OFFLINE</span> when it cannot.</li>
              <li>OFFLINE means exactly that — the agent refuses to fake an answer.</li>
              <li>Answers cite the indexed documents; when the index is empty, it says so.</li>
              <li>The index is operator-owned: new documents join its knowledge by re-running the local ingest — HARMOS never reaches outside the machine to learn.</li>
              <li>ESC closes the presence and returns you to the deck.</li>
            </ol>
          </section>

        {:else if active === "livemock"}
          <section class="chap hud-in">
            <div class="chap-k mono">CHAPTER 06 · LIVE vs MOCK</div>
            <h2 class="font-display">THE DECK <span class="spectral-text">NEVER LIES.</span></h2>
            <p class="chap-p">Every page carries a provenance chip. <span class="intel">LIVE</span> means the gateway answered and the data on screen is real. <span class="amber">MOCK</span> means the gateway is unreachable — and the page shows an honest empty state instead of fabricated numbers.</p>
          </section>
          <section class="hud-panel chap-body">
            <h3 class="micro">HOW TO READ IT</h3>
            <ol class="steps mono">
              <li>Chip top-right of every module header: <b>live</b> or <b>mock</b>.</li>
              <li>Empty ledgers and dry rivers are honest absences — not bugs.</li>
              <li>SPEC markers mean the route is designed but the gateway does not serve it yet; the page is pre-wired for the day it does.</li>
              <li>If a number ever could be fake, the deck prefers to show nothing.</li>
            </ol>
          </section>

        {:else if active === "keyboard"}
          <section class="chap hud-in">
            <div class="chap-k mono">CHAPTER 07 · KEYBOARD &amp; KEYS</div>
            <h2 class="font-display">HANDS ON THE <span class="spectral-text">DECK.</span></h2>
            <p class="chap-p">Every surface is fully keyboard-operable. These are the keys that matter everywhere:</p>
          </section>
          <section class="hud-panel chap-body">
            <h3 class="micro">THE KEY CONTRACT</h3>
            <div class="key-list">
              {#each KEYS as key (key.k)}
                <div class="key-row"><span class="kbd-cap mono">{key.k}</span><span class="key-desc">{key.desc}</span></div>
              {/each}
            </div>
            <h3 class="micro" style="margin-top:18px">OBSERVER MODE</h3>
            <p class="chap-p">Until a device is trusted, the deck is open to the eyes and closed to the hands: navigation passes, but every action summons the sovereign lock. The amber covenant bar at the foot of the screen is the signature of that state. VERIFY is the door.</p>
          </section>
        {/if}

      </div>
    </div>
  </div>
</main>

<style>
  .codex { min-height: 100vh; padding: 24px; position: relative; z-index: 10; }
  .codex-wrap { max-width: 1200px; margin: 0 auto; display: flex; flex-direction: column; gap: 20px; }

  .codex-head { display: flex; align-items: center; gap: 14px; padding-bottom: 16px; border-bottom: 1px solid var(--line); }
  .codex-head h1 { font-size: 28px; margin: 0; letter-spacing: 0.08em; color: var(--ink); }
  .codex-head p { margin: 4px 0 0; font-size: 10px; letter-spacing: 0.2em; }
  .codex-head .chip { margin-left: auto; }

  .codex-grid { display: grid; grid-template-columns: 240px 1fr; gap: 18px; align-items: start; }

  /* ── rail ─────────────────────────────────────────────────────────── */
  .rail { padding: 14px; position: sticky; top: 20px; }
  .rail .micro { margin-bottom: 12px; }
  .ch {
    display: flex; align-items: center; gap: 10px; width: 100%;
    padding: 9px 10px; border-radius: 7px; border: 1px solid transparent;
    background: none; cursor: pointer; margin-bottom: 4px; text-align: left;
    transition: background 0.2s var(--ease-out), border-color 0.2s var(--ease-out);
  }
  .ch:hover { background: rgba(0,229,255,0.04); }
  .ch.on { background: rgba(0,229,255,0.07); border-color: rgba(0,229,255,0.3); }
  .ch-n { font-size: 9px; color: var(--ink-faint); width: 18px; }
  .ch.on .ch-n { color: var(--harmos); }
  .ch-t { font-family: var(--font-mono); font-size: 9.5px; letter-spacing: 0.1em; color: var(--ink-dim); }
  .ch.on .ch-t { color: var(--ink); }
  .ch-dot { margin-left: auto; width: 6px; height: 6px; border-radius: 50%; background: var(--intel); box-shadow: 0 0 6px rgba(61,240,138,0.6); flex: none; }
  .ch-dot.dim { background: var(--ink-faint); box-shadow: none; opacity: 0.4; }
  .rail-foot { margin-top: 14px; border-top: 1px dashed var(--line-plain); padding-top: 10px; font-size: 8px; color: var(--ink-faint); letter-spacing: 0.1em; line-height: 1.8; }

  /* ── chapter body ─────────────────────────────────────────────────── */
  .body-col { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
  .chap { animation: codex-rise 0.4s var(--ease-out) both; }
  .chap-k { font-size: 8.5px; letter-spacing: 0.24em; color: var(--harmos); margin-bottom: 6px; }
  .chap h2 { font-size: 22px; letter-spacing: 0.1em; color: var(--ink); margin: 0; }
  .chap-p { font-size: 11px; color: var(--ink-dim); margin: 8px 0 0; line-height: 1.75; max-width: 720px; }
  .chap-body { padding: 18px; animation: codex-rise 0.4s var(--ease-out) 0.08s both; }
  .chap-body .micro { margin-bottom: 12px; }

  .inline-link { color: var(--proof); text-decoration: none; border-bottom: 1px dashed rgba(74,239,247,0.4); }
  .inline-link:hover { border-bottom-style: solid; }
  .intel { color: var(--intel); }
  .amber { color: var(--amber); }
  .alert { color: var(--alert); }
  .proof { color: var(--proof); }

  /* ── pipeline strip ───────────────────────────────────────────────── */
  .flow { padding: 16px 14px 14px; animation: codex-rise 0.4s var(--ease-out) 0.05s both; }
  .flow .micro { margin-bottom: 14px; }
  .flow-track { position: relative; display: flex; align-items: center; justify-content: space-between; padding: 0 8px; }
  .flow-line { position: absolute; left: 30px; right: 30px; top: 19px; height: 1px; background: linear-gradient(90deg, rgba(0,229,255,0.08), rgba(0,229,255,0.45), rgba(168,85,247,0.45), rgba(245,158,11,0.15)); }
  .flow-pulse { position: absolute; top: 16px; left: 30px; width: 6px; height: 6px; border-radius: 50%; background: var(--harmos); box-shadow: 0 0 10px var(--harmos); animation: codex-travel 4s linear infinite; }
  @keyframes codex-travel { from { left: 30px; opacity: 0; } 8% { opacity: 1; } 92% { opacity: 1; } to { left: calc(100% - 36px); opacity: 0; } }
  .fnode { position: relative; z-index: 1; text-align: center; width: 92px; }
  .fnode .glyph { width: 38px; height: 38px; margin: 0 auto 6px; border-radius: 9px; border: 1px solid rgba(0,229,255,0.35); background: #04080c; display: flex; align-items: center; justify-content: center; font-size: 15px; color: var(--harmos); }
  .fnode.v .glyph { border-color: rgba(168,85,247,0.45); color: #a855f7; }
  .fnode.a .glyph { border-color: rgba(245,158,11,0.45); color: var(--amber); }
  .fnode.g .glyph { border-color: rgba(61,240,138,0.45); color: var(--intel); }
  .fnode .fn { font-family: var(--font-mono); font-size: 8px; letter-spacing: 0.1em; color: var(--ink-dim); }
  .fnode .fs { font-family: var(--font-mono); font-size: 7px; color: var(--ink-faint); margin-top: 2px; letter-spacing: 0.06em; }

  /* ── module atlas ─────────────────────────────────────────────────── */
  .atlas { padding: 16px; animation: codex-rise 0.4s var(--ease-out) 0.1s both; }
  .atlas .micro { margin-bottom: 12px; }
  .atlas-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 9px; }
  .mod {
    position: relative; display: block; text-decoration: none;
    border: 1px solid var(--line); border-radius: 8px; background: rgba(4,8,12,0.5);
    padding: 10px 11px; transition: border-color 0.2s var(--ease-out), transform 0.2s var(--ease-out), box-shadow 0.2s var(--ease-out);
  }
  .mod:hover { border-color: var(--harmos); transform: translateY(-2px); box-shadow: 0 6px 18px rgba(0,229,255,0.08); }
  .mod .mg { font-size: 14px; color: var(--harmos); margin-bottom: 5px; }
  .mod .mn { font-size: 9.5px; letter-spacing: 0.1em; color: var(--ink); }
  .mod .md { font-size: 8px; color: var(--ink-dim); margin-top: 4px; line-height: 1.55; letter-spacing: 0.03em; }
  .mod .enter { position: absolute; top: 9px; right: 10px; font-size: 8px; color: var(--harmos); opacity: 0; transition: opacity 0.2s; }
  .mod:hover .enter { opacity: 1; }

  /* ── facts / steps / keys ─────────────────────────────────────────── */
  .fact-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 10px; margin-bottom: 14px; }
  .fact { border: 1px solid var(--line-plain); border-radius: 6px; padding: 10px 12px; background: rgba(4,8,12,0.4); }
  .fact-h { font-family: var(--font-mono); font-size: 9px; letter-spacing: 0.14em; }
  .fact p { margin: 6px 0 0; font-size: 10px; color: var(--ink-dim); line-height: 1.6; }

  .steps { margin: 0 0 12px 18px; font-size: 10px; color: var(--ink-dim); line-height: 2; }
  .steps b { color: var(--ink); }

  .key-list { display: flex; flex-direction: column; gap: 8px; }
  .key-row { display: flex; align-items: center; gap: 12px; }
  .kbd-cap {
    min-width: 74px; text-align: center; padding: 5px 10px; font-size: 9px; letter-spacing: 0.1em;
    border: 1px solid var(--line); border-bottom-width: 2px; border-radius: 5px;
    background: rgba(4,8,12,0.7); color: var(--proof);
  }
  .key-desc { font-size: 10px; color: var(--ink-dim); }

  @keyframes codex-rise { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: translateY(0); } }

  @media (max-width: 900px) {
    .codex-grid { grid-template-columns: 1fr; }
    .rail { position: static; }
    .flow-track { flex-wrap: wrap; gap: 12px; justify-content: center; }
    .flow-line, .flow-pulse { display: none; }
  }
  @media (max-width: 768px) { .codex { padding: 14px; } }
  @media (prefers-reduced-motion: reduce) {
    .chap, .chap-body, .flow, .atlas { animation: none; }
    .flow-pulse { animation: none; opacity: 0; }
  }
  @media print { .rail, .codex-head .btn-ghost { display: none; } }
</style>

<!-- ═════════════════════════════════════════════════════════════════════
     Codex — PHASE 14 SECTION MAP
     ─────────────────────────────────────────────────────────────────
     SCRIPT: §1 chapters + read progress · §2 module atlas · §3 pipeline
     MARKUP: rail (chapters + read dots) · 7 chapter bodies · atlas ·
             flow strip · fact grids · steps · key contract
     DATA: none — the Codex teaches; it does not fetch. Provenance chip
           still reports live/mock so the lesson of chapter 06 is visible
           on the Codex itself.
     STATE: active chapter · readSet persisted in localStorage
     ROUTE: #/codex · ESC returns to cockpit · palette entry CODEX
     ─────────────────────────────────────────────────────────────────
     DESIGN LAW
       Every chapter links into the module it teaches — the guide never
       just tells, it takes you there. Read dots are honest: they track
       where the operator has been, nothing else. No fabricated content:
       tier semantics, verdict semantics, and the pipeline mirror the
       real conclave contract documented in Studio and Explorer.

     INTEGRATION POINTS
       · App.svelte route "/codex"
       · CommandPalette page entry CODEX
       · TopBar "? CODEX" link (cockpit chrome)
       · Explorer + Studio headers carry LEARN → deep links back here

     End of Codex · Phase 14 · USPTO #63/915,788 · Three sovereigns. One quorum.
     ═════════════════════════════════════════════════════════════════ -->
