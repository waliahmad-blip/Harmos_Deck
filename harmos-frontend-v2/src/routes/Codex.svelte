<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // Codex - HARMOS.AI Suite A OPERATOR'S GUIDE · Phase 15
  // ─────────────────────────────────────────────────────────────────────
  // Two modes. THE GUIDE: seven chapters teach the whole deck - what
  // Harmos is, how approvals work, how receipts prove, how to build
  // agents, what the Harmos agent is, what live/mock means, the keyboard
  // contract. THE REFERENCE: every numbered panel on every module page,
  // documented in four parts (what / see / do / provenance), searchable,
  // deep-linkable (#/codex?m=oracle&p=11), numbered exactly as on the
  // page it describes. Both modes link into the modules they teach.
  //
  // READ PROGRESS: chapters you visit are marked read and persisted in
  // localStorage ("harmos:codex-read"). The rail dots are honest - they
  // track where YOU have been, nothing else.
  //
  // USPTO Patent #63/915,788 · Three sovereigns. One quorum.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount, tick, untrack } from "svelte";
  import { link, setProvenance } from "../lib/live.svelte";
  import { go, route } from "../lib/router.svelte";
  import { REFERENCE, type ModuleRef, type PanelRef } from "../lib/codex-ref";

  const level = $derived(link.gatewayUp ? "live" : "mock");
  $effect(() => { setProvenance("codex-page", level); });

  // ── §1 · CHAPTERS ────────────────────────────────────────────────────

  interface Chapter { id: string; num: string; title: string; }
  const CHAPTERS: Chapter[] = [
    { id: "orientation", num: "01", title: "ORIENTATION" },
    { id: "conclave",    num: "02", title: "THE CONCLAVE" },
    { id: "receipts",    num: "03", title: "RECEIPTS & PROOFS" },
    { id: "studio",      num: "04", title: "BUILDING AGENTS" },
    { id: "agent",       num: "05", title: "THE Harmos AGENT" },
    { id: "livemock",    num: "06", title: "LIVE vs MOCK" },
    { id: "keyboard",    num: "07", title: "KEYBOARD & KEYS" },
    { id: "moat",        num: "08", title: "THE CRYPTOGRAPHIC MOAT" },
  ];

  let active = $state<string>("orientation");

  const READ_KEY = "harmos:codex-read";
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
      try { localStorage.setItem(READ_KEY, JSON.stringify(readSet)); } catch { /* storage full - progress is a nicety, not a need */ }
    }
  }

  // ── §2 · MODULE ATLAS - every real route, hand-curated one-liners ────

  interface AtlasEntry { glyph: string; name: string; route: string; desc: string; }
  const ATLAS: AtlasEntry[] = [
    { glyph: "◈", name: "COCKPIT",   route: "/cockpit",   desc: "Mission control. Posture, live signals, the module grid." },
    { glyph: "⚖", name: "VERDICT",   route: "/verdict",   desc: "The Weighing. Watch the conclave deliberate and rule." },
    { glyph: "⌘", name: "STUDIO",    route: "/studio",    desc: "Build, test, deploy sovereign agents: live blueprint preview." },
    { glyph: "❖", name: "EXPLORER",  route: "/explorer",  desc: "The receipt ledger. Prove any action happened: or didn't." },
    { glyph: "◬", name: "SYNOD",     route: "/synod",     desc: "Three-agent review: Harmos + Witness + Aegis, two-of-three approval." },
    { glyph: "⌬", name: "MACHINA",   route: "/machina",   desc: "Economics. Tiers, settlement, the sovereign fund." },
    { glyph: "◇", name: "BAZAR",     route: "/bazar",     desc: "Human marketplace. Listings, deals, escrow, disputes." },
    { glyph: "✦", name: "AGORA",     route: "/agora",     desc: "Agent service marketplace. Orders, escrow, settlement flows." },
    { glyph: "⛨", name: "CUSTODIAN", route: "/custodian", desc: "Treasury & escrow custody. Wallets, holds, payout schedules." },
    { glyph: "◉", name: "ORACLE",    route: "/oracle",    desc: "Semantic intel. Risk router, drift detection, RAG: and the knowledge board: click any two chips to trace the shortest circuit between concepts." },
    { glyph: "⎇", name: "GENESIS",   route: "/genesis",   desc: "Process isolation today (WASM runtime IN BUILD), syscall audits, fuel metering." },
    { glyph: "▣", name: "CITADEL",   route: "/citadel",   desc: "Hardware enclave. Attestation, PCR registers, PQ key vault." },
    { glyph: "⚠", name: "SENTINEL",  route: "/sentinel",  desc: "Safety monitoring. Alerts, automatic stops, and account holds." },
    { glyph: "≋", name: "CONDUIT",   route: "/conduit",   desc: "P2P mesh. Noise-encrypted peers, CRDT delta sync." },
    { glyph: "✧", name: "STAMP",     route: "/stamp",     desc: "Trust protocol. Digital twins, threshold escrow, manifests." },
    { glyph: "⛁", name: "FLEET",     route: "/fleet",     desc: "Fleet posture. Models, compute, capacity at a glance." },
    { glyph: "✉", name: "HERALD",    route: "/herald",    desc: "Public proofs and alerts. Published verification records and notices." },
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
    { t: "T4", label: "CRITICAL",  desc: "Review veto armed; Aegis can stop the action before it runs.", cls: "alert" },
  ];

  const KEYS = [
    { k: "ESC",      desc: "Leave any module: returns to the cockpit" },
    { k: "CTRL K",   desc: "Command palette: every page, module, action, receipt" },
    { k: "SPACE ×9", desc: "Skip the boot story instantly" },
    { k: "⏎",        desc: "Submit forms · open the focused receipt" },
    { k: "TAB",      desc: "Walk every control in order, always operable" },
  ];

  function onKey(e: KeyboardEvent): void {
    if (e.key === "Escape") { e.preventDefault(); go("/cockpit"); }
  }

  // ── §4 · REFERENCE MODE - the component encyclopedia ───────────────
  // Every panel on every module, four parts each, numbered exactly as on
  // the page it documents. Deep links: #/codex?m=oracle&p=11 flashes
  // panel 11 inside the Oracle anatomy. The rail search sweeps every
  // word of every entry across every module.

  type Mode = "guide" | "ref";
  let mode = $state<Mode>("guide");
  let refSel = $state<string | null>(null); // module id · null = index
  let refQ = $state<string>("");

  const EXPLORED_KEY = "harmos:codex-ref-explored";
  let exploredSet = $state<string[]>(loadExplored());

  function loadExplored(): string[] {
    try {
      const raw = localStorage.getItem(EXPLORED_KEY);
      return raw ? (JSON.parse(raw) as string[]) : [];
    } catch { return []; }
  }

  function selectModule(id: string): void {
    refSel = id;
    if (!exploredSet.includes(id)) {
      exploredSet = [...exploredSet, id];
      try { localStorage.setItem(EXPLORED_KEY, JSON.stringify(exploredSet)); } catch { /* nicety, not a need */ }
    }
  }

  // Rail lists every real module; REFERENCE content joins by route.
  interface RailModule { glyph: string; name: string; route: string; ref: ModuleRef | null; }
  const railModules: RailModule[] = ATLAS.map((a) => ({
    glyph: a.glyph, name: a.name, route: a.route,
    ref: REFERENCE.find((r) => r.route === a.route) ?? null,
  }));

  const totalPanels = REFERENCE.reduce((n, m) => n + m.panels.length, 0);

  interface RefHit { module: ModuleRef; panel: PanelRef; }
  const refHits = $derived.by((): RefHit[] => {
    const q = refQ.trim().toLowerCase();
    if (!q) return [];
    const hits: RefHit[] = [];
    for (const m of REFERENCE)
      for (const p of m.panels)
        if (`${m.name} ${p.num} ${p.title} ${p.what} ${p.see} ${p.act} ${p.src}`.toLowerCase().includes(q))
          hits.push({ module: m, panel: p });
    return hits;
  });

  const entryAnchor = (num: string): string => num.split("·")[0].trim();

  // Scroll to a panel entry and flash it. p may be any number the entry
  // carries ("09 · 11" answers both p=09 and p=11).
  async function flashEntry(p: string): Promise<void> {
    await tick();
    const mod = REFERENCE.find((r) => r.id === refSel);
    const entry = mod?.panels.find((e) => e.num.split("·").map((s) => s.trim()).includes(p));
    if (!entry) return;
    const el = document.getElementById(`ref-p-${entryAnchor(entry.num)}`);
    if (!el) return;
    el.scrollIntoView({ behavior: "smooth", block: "start" });
    el.classList.add("flash");
    setTimeout(() => el.classList.remove("flash"), 2400);
  }

  function jumpTo(hit: RefHit): void {
    refQ = "";
    selectModule(hit.module.id);
    flashEntry(entryAnchor(hit.panel.num));
  }

  // Deep links: #/codex?ch=receipts opens a Guide chapter; #/codex?m=oracle
  // (&p=11) opens a Reference anatomy (and flashes a panel). Reactive on
  // the raw hash so links work even while already inside the Codex.
  $effect(() => {
    // Tracked dep: route.raw ONLY. `active`/`refSel` are read untracked -
    // otherwise an in-page click would refire this effect and snap back.
    const raw = route.raw;
    const mm = raw.match(/[?&]m=([a-z]+)/);
    const mp = raw.match(/[?&]p=(\d+)/);
    const mc = raw.match(/[?&]ch=([a-z]+)/);
    if (mm && REFERENCE.some((r) => r.id === mm[1])) {
      mode = "ref";
      refQ = "";
      selectModule(mm[1]);
      if (mp) flashEntry(mp[1]);
      return;
    }
    if (mc && CHAPTERS.some((c) => c.id === mc[1])) { mode = "guide"; selectChapter(mc[1]); }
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

<main class="codex" role="application" aria-label="The Codex - operator's guide">
  <div class="codex-wrap">
    <header class="codex-head">
      <div>
        <h1 class="font-display">THE <span class="spectral-text">CODEX</span></h1>
        <p class="mono text-faint">PLATFORM RULES · CRYPTOGRAPHIC STANDARDS · COMPLIANCE REFERENCE</p>
      </div>
      <div class="mode-switch mono" role="tablist" aria-label="Codex mode">
        <button class="ms-btn" class:on={mode === "guide"} role="tab" aria-selected={mode === "guide"} onclick={() => (mode = "guide")}>THE GUIDE</button>
        <button class="ms-btn" class:on={mode === "ref"} role="tab" aria-selected={mode === "ref"} onclick={() => (mode = "ref")}>THE REFERENCE</button>
      </div>
      <span class="chip chip-{level}">{level}</span>
    </header>
<p class="harmos-plain-sub" data-plain-subtitle="1">Plain-English guide to every check, status badge, and technical term.</p>


    <div class="codex-grid">
      <!-- ── CHAPTER / MODULE RAIL ─────────────────────────────────── -->
      {#if mode === "guide"}
        <nav class="rail hud-panel" aria-label="Chapters">
          <h2 class="micro">CHAPTERS</h2>
          {#each CHAPTERS as ch (ch.id)}
            <button class="ch" class:on={active === ch.id} onclick={() => selectChapter(ch.id)}>
              <span class="ch-n font-display">{ch.num}</span>
              <span class="ch-t">{ch.title}</span>
              <span class="ch-dot" class:dim={!readSet.includes(ch.id)} aria-label={readSet.includes(ch.id) ? "read" : "unread"}></span>
            </button>
          {/each}
          <div class="rail-foot mono">THE GUIDE ≈ 6 MIN<br>THE REFERENCE = LOOK IT UP<br>EVERY ENTRY LINKS INTO<br>THE MODULE IT TEACHES</div>
        </nav>
      {:else}
        <nav class="rail hud-panel" aria-label="Reference modules">
          <h2 class="micro">MODULES</h2>
          <input class="ref-search mono" bind:value={refQ} placeholder="SEARCH PANELS…" aria-label="Search every reference entry" />
          <button class="ch" class:on={refSel === null && !refQ.trim()} onclick={() => { refSel = null; refQ = ""; }}>
            <span class="ch-n font-display">∴</span>
            <span class="ch-t">INDEX &amp; GRAMMAR</span>
          </button>
          {#each railModules as m (m.route)}
            <button class="ch" class:on={refSel === m.ref?.id} disabled={!m.ref} onclick={() => { if (m.ref) { refQ = ""; selectModule(m.ref.id); } }}>
              <span class="ch-n font-display">{m.glyph}</span>
              <span class="ch-t">{m.name}</span>
              {#if m.ref}
                <span class="ch-count mono">{m.ref.panels.length}</span>
                <span class="ch-dot" class:dim={!exploredSet.includes(m.ref.id)} aria-label={exploredSet.includes(m.ref.id) ? "explored" : "unexplored"}></span>
              {:else}
                <span class="ref-soon mono">SOON</span>
              {/if}
            </button>
          {/each}
          <div class="rail-foot mono">{totalPanels} PANELS DOCUMENTED<br>NUMBERS MATCH THE PAGE<br>THEY DESCRIBE</div>
        </nav>
      {/if}

      <!-- ── CHAPTER BODY ─────────────────────────────────────────────── -->
      <div class="body-col">

        {#if mode === "guide"}
        {#if active === "orientation"}
          <section class="chap hud-in">
            <div class="chap-k mono">CHAPTER 01 · ORIENTATION</div>
            <h2 class="font-display">ONE DECK. <span class="spectral-text">SIXTEEN INSTRUMENTS.</span></h2>
            <p class="chap-p">Harmos is a verification console for people (on Notary) and AI agents (on Mandate): sensitive actions are reviewed by the three-agent council (Harmos, Witness, and Aegis), sealed into a signed receipt, and linked into a tamper-evident log. This chapter is the map - pick a tool to open it.</p>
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
            <div class="chap-k mono">CHAPTER 02 · REVIEW & APPROVAL</div>
            <h2 class="font-display">FIVE AGENTS. <span class="spectral-text">ONE VERDICT.</span></h2>
            <p class="chap-p">No single model is ever trusted alone. Every proposed action travels the pipeline: the Worker normalizes it, the Red Team attacks it, Compliance checks it against law, the Reality Checker validates it against live ground truth, and the Arbiter computes a weighted mathematical consensus - the confidence score you see on every receipt.</p>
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
              <div class="fact"><span class="fact-h amber">PAUSED</span><p>The review council held it until a person approves release in escrow.</p></div>
              <div class="fact"><span class="fact-h amber">ESCROW</span><p>3-of-4 threshold signatures needed to release.</p></div>
              <div class="fact"><span class="fact-h alert">HALTED</span><p>Aegis vetoed it. The action did NOT run - and the refusal is recorded as a receipt too.</p></div>
            </div>
            <p class="chap-p">Watch a live deliberation: <a class="inline-link" href="#/verdict">ENTER THE WEIGHING →</a></p>
          </section>

        {:else if active === "receipts"}
          <section class="chap hud-in">
            <div class="chap-k mono">CHAPTER 03 · RECEIPTS &amp; PROOFS</div>
            <h2 class="font-display">EVERY ACTION LEAVES <span class="spectral-text">A SEAL.</span></h2>
            <p class="chap-p">A receipt is a cryptographic artifact: a unique ID, the verdict, the Arbiter's confidence score, a timestamp, and an ML-DSA-87 post-quantum attestation. Receipts are appended to a Merkle-DAG - change any single leaf and the root changes, so history cannot be rewritten without detection.</p>
          </section>
          <section class="hud-panel chap-body">
            <h3 class="micro">HOW TO PROVE A RECEIPT</h3>
            <ol class="steps mono">
              <li>Open the <a class="inline-link" href="#/explorer">CHRONICLE EXPLORER</a> - the ledger lists every sealed receipt.</li>
              <li>Click any row - or any node on the LEDGER RIVER - to open its detail card.</li>
              <li>Press <b>PROVE INCLUSION</b>. The gateway walks the Merkle path from leaf to root and answers valid or not.</li>
              <li><span class="intel">✓ emerald</span> = the receipt is in the tamper-evident ledger. <span class="alert">✕ scarlet</span> = tampered, or never existed.</li>
            </ol>
            <p class="chap-p">This is the audit surface a regulator lands on: the product's core promise, made verifiable in one click.</p>
          </section>

        {:else if active === "studio"}
          <section class="chap hud-in">
            <div class="chap-k mono">CHAPTER 04 · BUILDING AGENTS</div>
            <h2 class="font-display">FROM NAME TO <span class="spectral-text">SOVEREIGN AGENT.</span></h2>
            <p class="chap-p">The Studio workflow: browse registered agents, create one with a name and purpose, check the live rule preview as you type, then run it to get a signed review decision.</p>
          </section>
          <section class="hud-panel chap-body">
            <h3 class="micro">THE FOUR TIERS - KNOW BEFORE YOU DEPLOY</h3>
            <div class="fact-grid">
              {#each TIERS as t (t.t)}
                <div class="fact"><span class="fact-h {t.cls}">{t.t} · {t.label}</span><p>{t.desc}</p></div>
              {/each}
            </div>
            <p class="chap-p">The tier badge on every agent card tells you the risk level before you press execute. Build one now: <a class="inline-link" href="#/studio">ENTER THE STUDIO →</a></p>
          </section>

        {:else if active === "agent"}
          <section class="chap hud-in">
            <div class="chap-k mono">CHAPTER 05 · THE Harmos AGENT</div>
            <h2 class="font-display">ASK THE DECK <span class="spectral-text">ITSELF.</span></h2>
            <p class="chap-p">The glowing <b>H</b> at the edge of every screen is Harmos - the deck's own agent. Click it and the interface steps aside: a fullscreen presence that answers questions about the system, grounded in the indexed Harmos documents.</p>
          </section>
          <section class="hud-panel chap-body">
            <h3 class="micro">THE HONESTY CONTRACT</h3>
            <ol class="steps mono">
              <li>The badge reads <span class="intel">LIVE</span> when the local model answers, <span class="amber">OFFLINE</span> when it cannot.</li>
              <li>OFFLINE means exactly that - the agent refuses to fake an answer.</li>
              <li>Answers cite the indexed documents; when the index is empty, it says so.</li>
              <li>The index is operator-owned: new documents join its knowledge by re-running the local ingest - Harmos never reaches outside the machine to learn.</li>
              <li>ESC closes the presence and returns you to the deck.</li>
            </ol>
          </section>

        {:else if active === "livemock"}
          <section class="chap hud-in">
            <div class="chap-k mono">CHAPTER 06 · LIVE vs MOCK</div>
            <h2 class="font-display">THE DECK <span class="spectral-text">NEVER LIES.</span></h2>
            <p class="chap-p">Every page carries a provenance chip. <span class="intel">LIVE</span> means the gateway answered and the data on screen is real. <span class="amber">MOCK</span> means the gateway is unreachable - and the page shows an honest empty state instead of fabricated numbers.</p>
          </section>
          <section class="hud-panel chap-body">
            <h3 class="micro">HOW TO READ IT</h3>
            <ol class="steps mono">
              <li>Chip top-right of every module header: <b>live</b> or <b>mock</b>.</li>
              <li>Empty ledgers and dry rivers are honest absences - not bugs.</li>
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

        {:else if active === "moat"}
          <section class="chap hud-in">
            <div class="chap-k mono">CHAPTER 08 · THE CRYPTOGRAPHIC MOAT</div>
            <h2 class="font-display">PROOF BEATS <span class="spectral-text">PROMISE.</span></h2>
            <p class="chap-p">Three levels make the ledger absolute - not "we track agent actions," but the immutable cryptographic layer for machine truth. Each level is enforced in the ledger, not promised in a deck.</p>
          </section>
          <section class="hud-panel chap-body">
            <h3 class="micro">LEVEL 1 · PRE-FLIGHT - EPISTEMIC VETOING </h3>
            <p class="chap-p">Before an answer exists, the wards classify whether the question is knowable at all. Temporally impossible, ambiguous, or unsupported questions meet a sealed Epistemic Veto - and the model is cryptographically rewarded for refusing, never forced to guess. The "I don't know" protocol: intellectual honesty, enforced before the GPU spins up.</p>
            <h3 class="micro" style="margin-top:16px">LEVEL 2 · DATA-LINEAGE - RAG-CONTEXT HASHING </h3>
            <p class="chap-p">Retrieved context is hashed and bound into the answer's receipt before the model speaks. When an answer fails, the ledger proves forensically whether the model hallucinated - or the retrieval pipeline fed it poison. The blame game ends in math.</p>
            <h3 class="micro" style="margin-top:16px">LEVEL 3 · INFERENCE - zkML PROVENANCE </h3>
            <p class="chap-p">Verifiable inference checks aim to link an answer to the exact model and weights that produced it (IN BUILD). The shipped conservation proof checks arithmetic totals only and does not claim lattice hardness; ML-DSA-87 protects receipt signatures separately.</p>
            <p class="chap-p" style="margin-top:14px">Every level composes finalized post-quantum primitives. Proof beats promise.</p>
          </section>
        {/if}

        {:else}
        <!-- ── REFERENCE MODE ───────────────────────────────────────── -->
        {#if refQ.trim()}
          <section class="chap hud-in">
            <div class="chap-k mono">REFERENCE SEARCH</div>
            <h2 class="font-display">{refHits.length} <span class="spectral-text">{refHits.length === 1 ? "MATCH" : "MATCHES"}</span></h2>
            <p class="chap-p">{refHits.length ? "Click a result to open its module at that exact panel." : `Nothing in the reference matches “${refQ.trim()}” - yet.`}</p>
          </section>
          {#each refHits as h (h.module.id + ":" + h.panel.num)}
            <button class="ref-hit hud-panel" onclick={() => jumpTo(h)}>
              <span class="rh-loc mono">{h.module.glyph} {h.module.name} · {h.panel.num}</span>
              <span class="rh-title font-display">{h.panel.title}</span>
              <span class="rh-what">{h.panel.what}</span>
              <span class="enter mono">OPEN →</span>
            </button>
          {/each}

        {:else if refSel === null}
          <section class="chap hud-in">
            <div class="chap-k mono">THE REFERENCE</div>
            <h2 class="font-display">EVERY PANEL. <span class="spectral-text">DECODED.</span></h2>
            <p class="chap-p">Every numbered panel on every module page, in four parts: what it is, what the visuals mean, what you can do with it, and where the data comes from. Entry numbers match the numbers printed on the panels themselves - 23 · TOPOLOGY here is 23 · TOPOLOGY on the Oracle page. Pick a module from the rail, or search everything at once.</p>
          </section>
          <section class="hud-panel chap-body">
            <h3 class="micro">THE ANIMATION GRAMMAR - READ ANY PAGE IN SIX RULES</h3>
            <div class="fact-grid">
              <div class="fact"><span class="fact-h intel">● PULSES</span><p>A dot riding a line is live data in flight - a packet, a current, a request. No pulse, no flow.</p></div>
              <div class="fact"><span class="fact-h" style="color:var(--harmos)">- CYAN</span><p>The system at work: links, flows, normal operation.</p></div>
              <div class="fact"><span class="fact-h amber">- AMBER</span><p>Attention: elevated risk, slow latency, a paused action - or the path you selected.</p></div>
              <div class="fact"><span class="fact-h alert">- SCARLET</span><p>Breach, halt, failure. Scarlet never decorates - it always means something.</p></div>
              <div class="fact"><span class="fact-h proof">◌ RINGS</span><p>Gauges and quorums. A filling ring is progress toward a threshold: signatures, capacity, consensus.</p></div>
              <div class="fact"><span class="fact-h" style="color:var(--ink-dim)">╌ DASHED</span><p>A dashed line is a logical flow; a solid line is structural. All motion freezes for reduced-motion users.</p></div>
            </div>
          </section>
          <section class="atlas hud-panel">
            <h3 class="micro">PICK A MODULE · {totalPanels} PANELS DOCUMENTED</h3>
            <div class="atlas-grid">
              {#each railModules as m (m.route)}
                {#if m.ref}
                  <button class="mod ref-mod" onclick={() => m.ref && selectModule(m.ref.id)}>
                    <span class="enter mono">OPEN →</span>
                    <div class="mg">{m.glyph}</div>
                    <div class="mn font-display">{m.name}</div>
                    <div class="md">{m.ref.panels.length} entries · panels {m.ref.panels[0].num} – {m.ref.panels[m.ref.panels.length - 1].num}</div>
                  </button>
                {:else}
                  <div class="mod pending" aria-disabled="true">
                    <div class="mg">{m.glyph}</div>
                    <div class="mn font-display">{m.name}</div>
                    <div class="md">Anatomy in progress - the module itself is live.</div>
                  </div>
                {/if}
              {/each}
            </div>
          </section>

        {:else}
          {@const mod = REFERENCE.find((r) => r.id === refSel)}
          {#if mod}
            <section class="chap hud-in">
              <div class="chap-k mono">REFERENCE · {mod.route.toUpperCase()}</div>
              <h2 class="font-display">{mod.glyph} <span class="spectral-text">{mod.name}</span></h2>
              <p class="chap-p">{mod.thesis}</p>
              <p class="chap-p"><a class="inline-link" href="#{mod.route}">ENTER {mod.name} →</a> · {mod.panels.length} entries · numbered exactly as on the page</p>
            </section>
            {#each mod.panels as p (p.num)}
              <section class="ref-entry hud-panel" id="ref-p-{entryAnchor(p.num)}">
                <div class="re-head">
                  <span class="re-num mono">{p.num}</span>
                  <h3 class="re-title font-display">{p.title}</h3>
                </div>
                <div class="re-grid">
                  <div class="re-row"><span class="re-k mono">WHAT IT IS</span><p>{p.what}</p></div>
                  <div class="re-row"><span class="re-k mono">WHAT YOU SEE</span><p>{p.see}</p></div>
                  <div class="re-row"><span class="re-k mono">WHAT YOU CAN DO</span><p>{p.act}</p></div>
                  <div class="re-row"><span class="re-k mono">PROVENANCE</span><p class="re-src mono">{p.src}</p></div>
                </div>
              </section>
            {/each}
          {/if}
        {/if}
        {/if}

      </div>
    </div>
  </div>
</main>


<p class="a11y-status" role="status" aria-live="polite">Reading {active}.</p>
<style>
  .codex { min-height: 100vh; padding: 24px; position: relative; z-index: 10; }
  .codex-wrap { max-width: 1200px; margin: 0 auto; display: flex; flex-direction: column; gap: 20px; }

  .codex-head { display: flex; align-items: center; gap: 14px; padding-bottom: 16px; border-bottom: 1px solid var(--line); flex-wrap: wrap; }
  .codex-head h1 { font-size: 28px; margin: 0; letter-spacing: 0.08em; color: var(--ink); }
  .codex-head p { margin: 4px 0 0; font-size: 10px; letter-spacing: 0.2em; }
  .codex-head .chip { margin-left: auto; }

  /* ── mode switch ────────────────────────────────────────────────── */
  .mode-switch { display: flex; border: 1px solid var(--line); border-radius: 7px; overflow: hidden; }
  .ms-btn {
    padding: 7px 14px; font-size: 8.5px; letter-spacing: 0.16em; cursor: pointer;
    background: none; border: none; color: var(--ink-faint); font-family: var(--font-mono);
    transition: background 0.2s var(--ease-out), color 0.2s var(--ease-out);
  }
  .ms-btn + .ms-btn { border-left: 1px solid var(--line); }
  .ms-btn:hover { color: var(--ink-dim); }
  .ms-btn.on { background: rgba(0,229,255,0.08); color: var(--harmos); }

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
  /* Chapter 08 - moat state chips: honest build state, shown in public */
  .moat-state { font-size: 7px; letter-spacing: 0.18em; padding: 2px 7px; border-radius: 4px; margin-left: 8px; vertical-align: 1px; }
  .ms-build { color: var(--intel); border: 1px solid rgba(74,239,247,0.35); }
  .ms-design { color: var(--ink-faint); border: 1px solid rgba(122,160,210,0.25); }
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
  .fnode .glyph { width: 38px; height: 38px; margin: 0 auto 6px; border-radius: 9px; border: 1px solid rgba(0,229,255,0.35); background: var(--sc-azure-3-4); display: flex; align-items: center; justify-content: center; font-size: 15px; color: var(--harmos); }
  .fnode.v .glyph { border-color: rgba(168,85,247,0.45); color: var(--steel-violet); }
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

  /* ── reference mode ─────────────────────────────────────────────── */
  .ref-search {
    width: 100%; margin-bottom: 10px; padding: 8px 10px; font-size: 9px; letter-spacing: 0.12em;
    background: rgba(4,8,12,0.7); border: 1px solid var(--line); border-radius: 6px;
    color: var(--ink); outline: none; transition: border-color 0.2s var(--ease-out);
  }
  .ref-search::placeholder { color: var(--ink-faint); }
  .ref-search:focus { border-color: rgba(0,229,255,0.45); }
  .ch-count { margin-left: auto; font-size: 8px; color: var(--ink-faint); }
  .ch-count + .ch-dot { margin-left: 6px; }
  .ref-soon { margin-left: auto; font-size: 7px; letter-spacing: 0.14em; color: var(--ink-faint); opacity: 0.55; }
  .ch:disabled { cursor: default; opacity: 0.45; }
  .ch:disabled:hover { background: none; }

  .ref-hit {
    position: relative; display: flex; flex-direction: column; gap: 5px; width: 100%;
    padding: 13px 15px; text-align: left; cursor: pointer; font: inherit;
    transition: border-color 0.2s var(--ease-out), transform 0.2s var(--ease-out);
    animation: codex-rise 0.4s var(--ease-out) both;
  }
  .ref-hit:hover { border-color: var(--harmos); transform: translateY(-2px); }
  .ref-hit .rh-loc { font-size: 8px; letter-spacing: 0.18em; color: var(--harmos); }
  .ref-hit .rh-title { font-size: 13px; letter-spacing: 0.08em; color: var(--ink); }
  .ref-hit .rh-what { font-size: 10px; color: var(--ink-dim); line-height: 1.6; }
  .ref-hit .enter { position: absolute; top: 12px; right: 13px; font-size: 8px; color: var(--harmos); opacity: 0; transition: opacity 0.2s; }
  .ref-hit:hover .enter { opacity: 1; }

  button.ref-mod { font: inherit; text-align: left; cursor: pointer; width: 100%; }
  .mod.pending { opacity: 0.4; }
  .mod.pending:hover { border-color: var(--line); transform: none; box-shadow: none; }

  .ref-entry { padding: 16px 18px; animation: codex-rise 0.4s var(--ease-out) both; scroll-margin-top: 20px; }
  .re-head { display: flex; align-items: baseline; gap: 12px; padding-bottom: 10px; margin-bottom: 12px; border-bottom: 1px dashed var(--line-plain); }
  .re-num { font-size: 9px; letter-spacing: 0.18em; color: var(--harmos); flex: none; }
  .re-title { margin: 0; font-size: 13px; letter-spacing: 0.1em; color: var(--ink); }
  .re-grid { display: flex; flex-direction: column; gap: 9px; }
  .re-row { display: grid; grid-template-columns: 118px 1fr; gap: 12px; align-items: baseline; }
  .re-k { font-size: 7.5px; letter-spacing: 0.22em; color: var(--ink-faint); padding-top: 1px; }
  .re-row p { margin: 0; font-size: 10px; color: var(--ink-dim); line-height: 1.65; }
  .re-src { color: var(--proof) !important; font-size: 8.5px !important; letter-spacing: 0.04em; }

  .ref-entry.flash { animation: ref-flash 2.4s var(--ease-out); }
  @keyframes ref-flash {
    0%, 45% { border-color: var(--harmos); box-shadow: 0 0 0 1px rgba(0,229,255,0.5), 0 0 28px rgba(0,229,255,0.18); }
    100% { border-color: var(--line); box-shadow: none; }
  }

  @keyframes codex-rise { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: translateY(0); } }

  @media (max-width: 900px) {
    .codex-grid { grid-template-columns: 1fr; }
    .rail { position: static; }
    .flow-track { flex-wrap: wrap; gap: 12px; justify-content: center; }
    .flow-line, .flow-pulse { display: none; }
  }
  @media (max-width: 768px) {
    .codex { padding: 14px; }
    .re-row { grid-template-columns: 1fr; gap: 3px; }
  }
  @media (prefers-reduced-motion: reduce) {
    .chap, .chap-body, .flow, .atlas, .ref-entry, .ref-hit { animation: none; }
    .flow-pulse { animation: none; opacity: 0; }
    .ref-entry.flash { animation: none; border-color: var(--harmos); box-shadow: 0 0 0 1px rgba(0,229,255,0.5); }
  }
  @media print { .rail, .codex-head .btn-ghost { display: none; } }

  button:focus-visible, a:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }

  input:focus-visible { outline: 2px solid var(--acc, #00e5ff); outline-offset: 1px; }

  a:hover { text-decoration-thickness: 2px; text-underline-offset: 3px; }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>

<!-- ═════════════════════════════════════════════════════════════════════
     Codex - PHASE 15 SECTION MAP
     ─────────────────────────────────────────────────────────────────
     SCRIPT: §1 chapters + read progress · §2 module atlas · §3 pipeline
             · §4 reference mode (search, explored dots, deep links)
     MARKUP: mode switch · guide rail / module rail · 7 chapter bodies ·
             reference index + animation grammar · module anatomies ·
             search results
     DATA: codex-ref.ts - the panel encyclopedia. Numbers mirror the
           numbered sections inside the modules themselves.
     STATE: mode · active chapter · readSet + exploredSet in localStorage
     ROUTE: #/codex · ?ch=<chapter> · ?m=<module>&p=<panel> · ESC cockpit
     ─────────────────────────────────────────────────────────────────
     DESIGN LAW
       Every chapter links into the module it teaches - the guide never
       just tells, it takes you there. Read dots are honest: they track
       where the operator has been, nothing else. Reference numbers are
       anchors, not decoration: they match the module markup so docs and
       UI cannot drift apart. No fabricated content.

     INTEGRATION POINTS
       · App.svelte route "/codex"
       · CommandPalette page entry CODEX
       · TopBar "? CODEX" link (cockpit chrome)
       · Explorer + Studio headers carry LEARN → deep links back here
       · lib/codex-ref.ts - reference content (panels per module)

     End of Codex · Phase 15 · USPTO #63/915,788 · Three sovereigns. One quorum.
     ═════════════════════════════════════════════════════════════════ -->
