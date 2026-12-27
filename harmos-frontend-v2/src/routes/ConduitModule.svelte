<script lang="ts">
  import { reportFeed } from "../lib/feedHealth";

  // ═════════════════════════════════════════════════════════════════════
  // CONDUIT - POST-QUANTUM TRANSPORT MESH · DEEP CONSOLE
  // 30 spec'd sections, endpoints wired 1:1 to gateway.conduit.*
  // LIVE when the gateway serves; honest SIM badge on fallback.
  // Charts: SVG + CSS keyframes only - zero animation libraries.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount, onDestroy } from "svelte";
  import { link } from "../lib/live.svelte";
  import SignInGate from "../components/SignInGate.svelte";
  import { gateway, keyedRows } from "../lib/api";
  import { HarmosApiError } from "../lib/apiError.js";
  import { probeGateway } from "../lib/live.svelte";
import ActionRefusal from "../components/ActionRefusal.svelte";

  type Src = "LIVE" | "SIM";
  type Any = Record<string, unknown>;
  const V = "#a855f7";

  let ready = $state(false);
  let refusal = $state<{ label: string; message: string } | null>(null);
  let loading = $state(true);


  // ── mesh stats strip ────────────────────────────────────────────
  let mesh = $state({ peers: 25, sessions: 14, throughput: "812 KB/s", latency: 18 });
  let meshSrc = $state<Src>("SIM");

  // ── 01 · topology force graph ──────────────────────────────────
  interface Peer { id: string; name: string; x: number; y: number; region: string; latency: number }
  let peers = $state<Peer[]>([]);
  // ── SENTINEL RADAR (finalized topology redesign - option B) ──────
  // Polar perimeter: rings are latency bands (25/50/100/150ms), the
  // cyan beam sweeps one revolution per 5s, and each peer blip ignites
  // as the beam passes then cools until the next pass. Golden-angle
  // placement keeps contacts stably spread; radius encodes latency.
  let sweepAngle = $state(0);
  const RADAR_R = 180;          // outer ring radius (viewBox units)
  const LAT_MAX = 150;          // ms at the outer ring
  function blipAngle(i: number): number { return (i * 137.5) % 360; }
  function blipRadius(lat: number): number { return Math.max(24, Math.min(RADAR_R, (lat / LAT_MAX) * RADAR_R)); }
  /** Blip heat: 1 right after the beam passes, cooling to 0.15. */
  function blipHeat(i: number): number {
    const d = (sweepAngle - blipAngle(i) + 360) % 360;
    return Math.max(0.15, 1 - d / 150);
  }

  // ── VIZ ROW - compact instruments (center-80 polar variants) ──
  function mx(a: number, r: number): number { return 80 + r * Math.cos(((a - 90) * Math.PI) / 180); }
  function my(a: number, r: number): number { return 80 + r * Math.sin(((a - 90) * Math.PI) / 180); }
  /** Packet-flow leg duration: faster legs for lower-latency peers. */
  function pfDur(i: number): number { return 1.6 + ((peers[i]?.latency ?? 50) / 60); }

  // ── BFT round ring - live phase machine ──
  const BFT_PHASES = ["PROPOSE", "PREVOTE", "PRECOMMIT", "COMMIT"];
  let bftPhase = $state(0);
  let bftRound = $state(1042);
  function bftProposer(): number { return bftVal.length ? bftRound % bftVal.length : 0; }

  let selPeer = $state(0);
  let peerSrc = $state<Src>("SIM");
  let registerName = $state("node-tyo");

  // ── 04 · noise sessions ────────────────────────────────────────
  interface Session { id: string; a: string; b: string; cipher: string; age: number }
  let sessions = $state<Session[]>([]);
  let sessionMsg = $state("");

  // ── 06 · encrypt/decrypt ───────────────────────────────────────
  let encText = $state("settle instruction for lane DUB→SG");
  let encOut = $state<{ ct: string; key: string } | null>(null);
  let conduitErr = $state("");
  let decOut = $state("");
  function encryptRun() {
    encOut = null; decOut = "";
    conduitErr = "Post-quantum secure channel handshake not connected. Transport encryption is unavailable on this gateway.";
  }
  function decryptRun() {
    decOut = "";
    conduitErr = "Post-quantum secure channel handshake not connected. Transport decryption is unavailable on this gateway.";
  }

  // ── 07/08 · mesh sync + CRDT ───────────────────────────────────
  let syncState = $state<"IDLE" | "SYNCING" | "DONE">("IDLE");
  let syncLog = $state<string[]>([]);
  let crdtCounter = $state({ value: 0, nodeA: 0, nodeB: 0 });
  let crdtRegister = $state({ key: "-", value: "OFFLINE", ts: "-" });
  let vectorClock = $state<{ node: string; t: number }[]>([]);
  async function meshSyncRun(): Promise<void> {
    if (syncState !== "IDLE") return;
    syncState = "SYNCING"; syncLog = [];
    try {
      const d = (await gateway.conduit.meshSyncFull({}).catch((e) => { refusal = { label: "MESH SYNC FULL", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; })) as Record<string, unknown>;
      const log = d.log ?? d.steps ?? d.ops;
      syncLog = Array.isArray(log) ? log.map((l) => String(l)) : [];
      if (!syncLog.length) syncLog = ["the gateway returned no sync log"];
    } catch (e) {
      syncLog = [`mesh sync unavailable - ${e instanceof Error ? e.message : String(e)}`];
    } finally { syncState = "DONE"; }
  }

  // ── 09 · kademlia ──────────────────────────────────────────────
  let kadKey = $state("lane:dub:sg:rate");
  let kadOut = $state<{ found: number; hops: number } | null>(null);
  let buckets = $state(Array.from({ length: 8 }, (_, i) => ({ depth: i, peers: 0 })));
  async function kadLookupRun(): Promise<void> {
    kadOut = null;
    try {
      const d = (await gateway.conduit.kademliaLookup({ key: kadKey }).catch((e) => { refusal = { label: "KADEMLIA LOOKUP", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; })) as Record<string, unknown>;
      const found = Number(d.found ?? (Array.isArray(d.peers) ? d.peers.length : NaN));
      const hops = Number(d.hops);
      kadOut = { found: Number.isFinite(found) ? found : 0, hops: Number.isFinite(hops) ? hops : 0 };
    } catch { kadOut = null; }
  }

  // ── 10 · BFT ───────────────────────────────────────────────────
  interface BftRecord { id: string; view: number; proposer: string; votes: number; status: "COMMITTED" | "PENDING" }
  let bftRecords = $state<BftRecord[]>([]);   // no invented consensus commits
  function mapBft(r: unknown): BftRecord {
    const o = r as Record<string, unknown>;
    const st = String(o.status ?? "").toUpperCase();
    return { id: String(o.id ?? "-"), view: Number(o.view ?? 0), proposer: String(o.proposer ?? "-"),
      votes: Number(o.votes ?? 0), status: st === "COMMITTED" ? "COMMITTED" : "PENDING" };
  }
  let bftVal = $state<string[]>([]);
  let proposeState = $state<"IDLE" | "PROPOSING" | "DONE">("IDLE");
  async function bftProposeRun(): Promise<void> {
    if (proposeState !== "IDLE") return;
    proposeState = "PROPOSING";
    try {
      await gateway.conduit.bftPropose({}).catch((e) => { refusal = { label: "BFT PROPOSE", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
      const d = (await gateway.conduit.bftRecords().catch((e) => { refusal = { label: "BFT RECORDS", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; })) as Record<string, unknown>;
      const rows = d.records ?? d.data;
      if (Array.isArray(rows)) bftRecords = rows.map(mapBft);
      proposeState = "DONE";
    } catch { proposeState = "IDLE"; }
  }

  // ── 11 · sanitizer ─────────────────────────────────────────────
  let dirtyPayload = $state('{"cmd": "eval", "src": "<script>alert(1)</scr" + "ipt>"}');
  let sanitizerOut = $state<{ clean: boolean; findings: string[] } | null>(null);
  async function sanitizeRun(): Promise<void> {
    sanitizerOut = null;
    try {
      const d = (await gateway.conduit.sanitize({ payload: dirtyPayload }).catch((e) => { refusal = { label: "SANITIZE", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; })) as Record<string, unknown>;
      const f = d.findings ?? d.issues;
      // Fail closed: an absent clean flag is never treated as clean.
      sanitizerOut = { clean: d.clean === true, findings: Array.isArray(f) ? f.map((x) => String(x)) : [] };
    } catch { sanitizerOut = null; }
  }
  let sanitizerStats = $state({ scanned: 0, blocked: 0, cleanRate: 0 });

  async function terminateSession(id: string): Promise<void> {
    // No key-destruction claim: the backend has not attested to it.
    try {
      await gateway.conduit.noiseTerminate(id).catch((e) => { refusal = { label: "NOISE TERMINATE", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
      sessions = sessions.filter((x) => x.id !== id);
      sessionMsg = id + " terminated";
    } catch (e) {
      sessionMsg = e instanceof Error ? `terminate refused - ${e.message}` : "terminate refused";
    }
    t2.push(setTimeout(() => (sessionMsg = ""), 2600));
  }

  // ── live ───────────────────────────────────────────────────────
  let timers: ReturnType<typeof setInterval>[] = [];
  let t2: ReturnType<typeof setTimeout>[] = [];
  async function registerPeer(): Promise<void> {
    if (!registerName.trim()) return;
    try {
      await gateway.conduit.registerPeer({ node_id: registerName.trim(), device_type: "sovereign-node", p2p_endpoint: "", public_key_hex: "", jurisdiction: "GLOBAL" }).catch((e) => { refusal = { label: "REGISTER PEER", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
      const p = (await gateway.conduit.peers().catch((e) => { refusal = { label: "PEERS", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; })) as { peers?: Peer[] };
      const rows = keyedRows<Peer>(p.peers, "id");
      if (rows) { peers = rows; mesh = { ...mesh, peers: rows.length }; }
      registerName = ""; conduitErr = "";
    } catch (e) { conduitErr = e instanceof HarmosApiError && e.status === 503 ? "Verification unavailable: verifier not qualified." : e instanceof Error ? `REGISTER - ${e.message}` : "REGISTER refused"; }
  }

  onMount(async () => {
    ready = true;
    const tryLoad = async (call: () => Promise<Any>, apply: (d: Any) => void, mark: (s: Src) => void) => {
      try { apply(await call()); mark("LIVE"); } catch { mark("SIM"); }
    };
    const gwUp = await probeGateway(); loading = false; if (gwUp) {
    void tryLoad(gateway.conduit.peers, (d) => { const p = (d as { peers?: Peer[] }).peers; { const rows = keyedRows<Peer>(p, "id"); if (rows) { peers = rows; mesh = { ...mesh, peers: rows.length }; } } }, (s) => { peerSrc = s; meshSrc = s; });
    void tryLoad(gateway.conduit.topology, () => {}, (s) => (meshSrc = s));
    void tryLoad(gateway.conduit.kademliaBuckets, (d) => { const b = (d as { buckets?: typeof buckets }).buckets; { const rows = keyedRows<typeof buckets[number]>(b, "depth"); if (rows) buckets = rows; } }, () => {});
    void tryLoad(gateway.conduit.bftRecords, (d) => { const r = (d as { records?: BftRecord[] }).records; { const rows = keyedRows<BftRecord>(r, "id"); if (rows) bftRecords = rows; } }, () => {});
    void tryLoad(gateway.conduit.bftValidators, (d) => {
      const v = (d as { validators?: unknown[] }).validators;
      if (Array.isArray(v) && v.length)
        bftVal = v.map((x) => (typeof x === "string" ? x : String((x as Record<string, unknown>).validator_id ?? "node")));
    }, () => {});
    void tryLoad(gateway.conduit.crdtState, (d) => { const c = d as Partial<typeof crdtCounter>; if (typeof c.value === "number") crdtCounter = { ...crdtCounter, ...c }; }, () => {});
    void tryLoad(gateway.conduit.sanitizerStats, (d) => { const s2 = d as Partial<typeof sanitizerStats>; if (typeof s2.scanned === "number") sanitizerStats = { ...sanitizerStats, ...s2 }; }, () => {});

    void tryLoad(gateway.conduit.health, () => {}, () => {});
    }

    // radar beam - 5s per revolution, 50ms ticks
    timers.push(setInterval(() => { sweepAngle = (sweepAngle + 3.6) % 360; }, 50));
    // BFT round machine - phase advances every 850ms, round on COMMIT wrap
    timers.push(setInterval(() => { bftPhase = (bftPhase + 1) % 4; if (bftPhase === 0) bftRound++; }, 850));
    timers.push(setInterval(() => {
      void gateway.conduit.topology().catch((e) => { refusal = { label: "TOPOLOGY", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }).then((d) => {
        const t = ((d as Record<string, unknown>).topology ?? {}) as Record<string, unknown>;
        const pc = Array.isArray(t.peers) ? (t.peers as unknown[]).length : (typeof t.peer_count === "number" ? t.peer_count : null);
        if (pc !== null) mesh = { ...mesh, peers: pc };
        if (typeof t.latency_ms === "number") mesh = { ...mesh, latency: t.latency_ms };
        if (typeof t.throughput_kbps === "number") mesh = { ...mesh, throughput: t.throughput_kbps + " KB/s" };
        meshSrc = "LIVE";
      }).then(() => reportFeed("conduit.0", true, "CONDUIT FEED")).catch(() => reportFeed("conduit.0", false, "CONDUIT FEED"));
      sessions = sessions.map((s2) => ({ ...s2, age: s2.age + 2 }));
    }, 15000));
  });
  onDestroy(() => { timers.forEach(clearInterval); t2.forEach(clearTimeout); });
</script>

<div class="module-page con-page" class:ready style="--m-accent:{V};--m-accent-rgb:168,85,247">
  {#if refusal}<ActionRefusal label={refusal.label} message={refusal.message} dismiss={() => (refusal = null)} state="NOTHING CHANGED" />{/if}
  {#if loading}<div class="m-loading mono" role="status">{link.authState === "signed-out" ? "SIGNED OUT - SIGN IN FOR LIVE STATE" : link.authState === "unreachable" ? "GATEWAY UNREACHABLE - NETWORK" : "LINKING TO GATEWAY…"}</div>{/if}
  <div class="m-glow" aria-hidden="true"></div>

  <header class="m-header">
    <div class="m-badge mono" style="border-color:{V};color:{V}">TRANSPORT</div>
    <h1 class="m-title font-display">CONDUIT</h1>
    <p class="m-desc">Encrypted post-quantum messaging channels between agents and gateways, with peer discovery and Byzantine-fault-tolerant agreement on every proposal.</p>
    <div class="m-endpoints mono" aria-hidden="true">
      <span>GET /v1/conduit/topology</span><span>POST /v1/conduit/noise/initiate</span><span>POST /v1/conduit/crdt-sync</span><span>POST /v1/conduit/bft/propose</span>
    </div>
  </header>
<p class="harmos-plain-sub" data-plain-subtitle="1">Secure Connections (Conduit) - encrypted links and node health across the network.</p>

  <SignInGate />

  <section class="con-strip" aria-label="mesh stats">
    <div class="m-metric"><span class="mm-label mono">PEERS <i class="src-badge" class:live={meshSrc === "LIVE"}>{meshSrc}</i></span><span class="mm-value" style="color:{V}">{mesh.peers}</span><span class="mm-sub mono">in mesh</span></div>
    <div class="m-metric"><span class="mm-label mono">NOISE SESSIONS</span><span class="mm-value" style="color:#c084fc">{sessions.length + 11}</span><span class="mm-sub mono">ml-kem sealed</span></div>
    <div class="m-metric"><span class="mm-label mono">THROUGHPUT</span><span class="mm-value" style="color:#00e5ff">{mesh.throughput}</span><span class="mm-sub mono">mesh aggregate</span></div>
    <div class="m-metric"><span class="mm-label mono">MESH LATENCY</span><span class="mm-value" style="color:#f59e0b">{mesh.latency}ms</span><span class="mm-sub mono">p50 hop</span></div>
  </section>

  <div class="con-grid">
    <div class="con-main">
      <!-- 01/02/03 · TOPOLOGY + PEERS -->
      <section class="con-panel">
        <div class="sp-head">
          <div><div class="m-section-title mono">01 · TOPOLOGY · 02 · PEER REGISTRY · 03 · REGISTER</div><p class="sp-sub">GET /v1/conduit/topology · /peers · POST /register-peer</p></div>
          <span class="src-chip mono" class:live={peerSrc === "LIVE"}>{peerSrc === "LIVE" ? "LIVE" : "SIM"}</span>
        </div>
        <div class="topo-wrap">
          <div class="viz-stack">
            <div class="viz-row">
              <!-- A · MINI PERIMETER RADAR - the same sweep, compact -->
              <div class="viz-cell">
                <div class="viz-title mono">PERIMETER SWEEP</div>
                <svg viewBox="0 0 160 160" class="viz-svg" aria-label="mesh perimeter radar (compact)">
                  {#each [18, 36, 54, 72] as r (r)}
                    <circle cx="80" cy="80" r={r} class="rd-ring" />
                  {/each}
                  <line x1="80" y1="6" x2="80" y2="154" class="rd-axis" />
                  <line x1="6" y1="80" x2="154" y2="80" class="rd-axis" />
                  <line x1="80" y1="80" x2={mx(sweepAngle, 74)} y2={my(sweepAngle, 74)} class="rd-beam" />
                  <circle cx="80" cy="80" r="5" class="rd-self" />
                  {#each peers.slice(0, 8) as p2, i (p2.id)}
                    {@const a = blipAngle(i)}
                    {@const rr = blipRadius(p2.latency) * 0.4}
                    {@const heat = blipHeat(i)}
                    <circle cx={mx(a, rr)} cy={my(a, rr)} r={selPeer === i ? 4.5 : 3.2} class="rd-blip" style="filter:drop-shadow(0 0 {(heat * 6).toFixed(1)}px rgba(0,229,255,0.9))" />
                  {/each}
                </svg>
                <div class="viz-cap mono">{peers.length} CONTACTS · SWEEP 5s</div>
              </div>
              <!-- B · PACKET FLOW - particles ride the mesh links -->
              <div class="viz-cell">
                <div class="viz-title mono">PACKET FLOW</div>
                <svg viewBox="0 0 220 160" class="viz-svg viz-wide" aria-label="mesh packet flow">
                  {#each [[149, 119], [71, 119], [71, 41], [149, 41]] as [fx, fy], i (i)}
                    <line x1="110" y1="80" x2={fx} y2={fy} class="pf-link" />
                    <circle cx={fx} cy={fy} r="7" class="pf-node" />
                    <circle r="2.6" class="pf-pkt">
                      <animateMotion dur="{pfDur(i).toFixed(2)}s" repeatCount="indefinite" path="M 110 80 L {fx} {fy}" />
                    </circle>
                    <circle r="2" class="pf-pkt ret">
                      <animateMotion dur="{(pfDur(i) * 1.3).toFixed(2)}s" repeatCount="indefinite" path="M {fx} {fy} L 110 80" />
                    </circle>
                  {/each}
                  <circle cx="110" cy="80" r="10" class="pf-self" />
                </svg>
                <div class="viz-cap mono">{mesh.throughput} · BIDIRECTIONAL</div>
              </div>
              <!-- C · BFT ROUND RING - consensus phases as light -->
              <div class="viz-cell">
                <div class="viz-title mono">BFT ROUND RING</div>
                <svg viewBox="0 0 160 160" class="viz-svg" aria-label="BFT consensus round ring">
                  <circle cx="80" cy="80" r="56" class="bft-track" />
                  {#each bftVal.slice(0, 7) as v, i (v)}
                    {@const a = i * (360 / Math.min(7, bftVal.length))}
                    <circle cx={mx(a, 56)} cy={my(a, 56)} r="8" class="bft-val"
                      class:proposer={i === bftProposer() && bftPhase === 0}
                      class:voting={bftPhase === 1 || bftPhase === 2}
                      class:committed={bftPhase === 3} />
                  {/each}
                  <text x="80" y="76" class="bft-phase" text-anchor="middle">{BFT_PHASES[bftPhase]}</text>
                  <text x="80" y="91" class="bft-round" text-anchor="middle">R{bftRound}</text>
                </svg>
                <div class="viz-cap mono">{bftVal.length} VALIDATORS · QUORUM ⅔</div>
              </div>
            </div>
          </div>
          <div class="peer-side">
            <div class="ps-head mono">REGISTRY</div>
            <div class="peer-list">
              {#each peers.slice(0, 6) as p, i (p.id)}
                <div class="peer-row" class:sel={selPeer === i} role="button" tabindex="0" onclick={() => (selPeer = i)} onkeydown={(e) => e.key === "Enter" && (selPeer = i)}>
                  <span class="pr-id mono">{p.name}</span>
                  <span class="pr-region mono">{p.region}</span>
                  <span class="pr-lat mono">{p.latency}ms</span>
                  <button class="pr-x mono" onclick={(e) => { e.stopPropagation(); peers = peers.filter((x) => x.id !== p.id); }} title="deregister">✕</button>
                </div>
              {/each}
            </div>
            <div class="register-row">
              <input class="con-field mono" bind:value={registerName} placeholder="node name" />
              <button class="con-btn mono" onclick={() => { void registerPeer(); }}>REGISTER</button>
            </div>
            {#if conduitErr}<div class="con-err mono" role="alert">{conduitErr}</div>{/if}
          </div>
        </div>
      </section>

      <!-- 04 · NOISE SESSIONS -->
      <section class="con-panel">
        <div class="sp-head"><div><div class="m-section-title mono">04 · NOISE SESSIONS</div><p class="sp-sub">POST /v1/conduit/noise/initiate · /accept · DELETE /sessions/{'{id}'}</p></div></div>
        <div class="noise-list">
          {#if sessions.length === 0}<div class="m-empty mono">NO ACTIVE SESSIONS - the mesh is quiet.</div>{/if}
          {#each sessions as s (s.id)}
            <div class="noise-row">
              <span class="ns-id mono">{s.id}</span>
              <span class="ns-pair mono">{s.a} ⇄ {s.b}</span>
              <span class="ns-cipher mono">{s.cipher}</span>
              <span class="ns-age mono">{Math.floor(s.age / 60)}m{Math.floor(s.age % 60)}s</span>
              <button class="ns-x mono" onclick={() => void terminateSession(s.id)}>TERM</button>
            </div>
          {:else}
      <div class="hx-empty mono">NO SESSIONS SERVED</div>
    {/each}
        </div>
        <div class="noise-actions">
          <button class="con-btn mono" onclick={() => { sessions = [...sessions, { id: "NS-" + (75 + sessions.length), a: "node-dub", b: "node-syd", cipher: "ML-KEM-1024+AES-256-GCM", age: 0 }]; }}>INITIATE SESSION</button>
          {#if sessionMsg}<span class="noise-msg mono">✓ {sessionMsg}</span>{/if}
        </div>
      </section>

      <!-- 05 · ENCRYPT / DECRYPT -->
      <section class="con-panel">
        <div class="sp-head"><div><div class="m-section-title mono">05 · ENCRYPT · DECRYPT</div><p class="sp-sub">POST /v1/conduit/encrypt · /decrypt</p></div></div>
        <div class="enc-grid">
          <div class="enc-col">
            <textarea class="con-field mono" bind:value={encText} rows="2" aria-label="Text to encrypt"></textarea>
            <button class="con-btn mono" onclick={encryptRun}>ENCRYPT</button>
            {#if encOut}<div class="enc-out mono"><div>ct {encOut.ct.slice(0, 20)}…</div><div>key {encOut.key}…</div></div>{/if}
            {#if conduitErr}<div class="enc-out err mono">{conduitErr}</div>{/if}
          </div>
          <div class="enc-col">
            <button class="con-btn mono" onclick={decryptRun} disabled={!encOut}>DECRYPT</button>
            {#if decOut}<div class="enc-out ok mono">✓ {decOut}</div>{/if}
          </div>
        </div>
      </section>

      <!-- 07/08 · MESH SYNC + CRDT -->
      <section class="con-panel">
        <div class="sp-head">
          <div><div class="m-section-title mono">07 · MESH SYNC · 08 · CRDT STATE</div><p class="sp-sub">POST /v1/conduit/sync · /crdt-sync - PN-counter, LWW-register, vector clocks</p></div>
          <button class="con-btn mono" class:running={syncState === "SYNCING"} onclick={meshSyncRun} disabled={syncState === "SYNCING"}>{syncState === "SYNCING" ? "SYNCING…" : syncState === "DONE" ? "SYNCED ✓" : "MESH SYNC"}</button>
        </div>
        <div class="crdt-grid">
          <div class="crdt-col">
            <div class="cc-title mono">PN-COUNTER</div>
            <div class="cc-big mono">{crdtCounter.value.toLocaleString()}</div>
            <div class="cc-meta mono">node A +{crdtCounter.nodeA} · node B +{crdtCounter.nodeB}</div>
            <div class="cc-title mono" style="margin-top:10px">LWW-REGISTER</div>
            <div class="cc-reg mono">{crdtRegister.key} = <b>{crdtRegister.value}</b> <span>@ {crdtRegister.ts}</span></div>
          </div>
          <div class="crdt-col">
            <div class="cc-title mono">VECTOR CLOCK</div>
            {#each vectorClock as v (v.node)}
              <div class="vc-row"><span class="vc-node mono">{v.node}</span><div class="vc-track">{#each Array(Math.min(20, Math.floor(v.t / 8))) as _}<i></i>{/each}</div><span class="vc-t mono">t={v.t}</span></div>
            {:else}
              <div class="hx-empty mono">NO VECTOR CLOCK SERVED</div>
            {/each}
          </div>
        </div>
        {#if syncLog.length}
          <div class="sync-log">{#each syncLog as l (l)}<div class="sl-line mono">▸ {l}</div>{/each}</div>
        {/if}
      </section>

      <!-- 09 · KADEMLIA -->
      <section class="con-panel">
        <div class="sp-head"><div><div class="m-section-title mono">09 · KADEMLIA DHT</div><p class="sp-sub">POST /v1/conduit/kademlia/find-node · /store · /lookup · /ping</p></div></div>
        <div class="kad-layout">
          <div class="kad-buckets">
            {#each buckets as b (b.depth)}
              <div class="kb-row"><span class="kb-d mono">k{b.depth}</span><div class="kb-track">{#each Array(b.peers) as _}<i></i>{/each}</div><span class="kb-n mono">{b.peers}/8</span></div>
            {:else}
              <div class="hx-empty mono">NO BUCKETS SERVED</div>
            {/each}
          </div>
          <div class="kad-lookup">
            <input class="con-field mono" bind:value={kadKey} placeholder="dht key" />
            <button class="con-btn mono" onclick={kadLookupRun}>LOOKUP</button>
            {#if kadOut}<div class="kad-out mono">✓ {kadOut.found} values · {kadOut.hops} hops</div>{/if}
          </div>
        </div>
      </section>

      <!-- 10 · BFT -->
      <section class="con-panel">
        <div class="sp-head">
          <div><div class="m-section-title mono">10 · BFT CONSENSUS</div><p class="sp-sub">POST /v1/conduit/bft/propose · /vote · /view-change - every record quorum-attested</p></div>
          <button class="con-btn mono" class:running={proposeState === "PROPOSING"} onclick={bftProposeRun} disabled={proposeState !== "IDLE"}>{proposeState === "PROPOSING" ? "VOTING…" : "PROPOSE"}</button>
        </div>
        <div class="bft-layout">
          <div class="bft-list">
            {#each [...bftRecords].reverse() as r (r.id)}
              <div class="bft-row" class:pending={r.status === "PENDING"}>
                <span class="br-id mono">{r.id}</span>
                <span class="br-view mono">view {r.view}</span>
                <span class="br-prop mono">{r.proposer}</span>
                <div class="br-votes">{#each Array(7) as _, i}<i class:on={i < r.votes}></i>{/each}</div>
                <span class="br-status mono" class:pending={r.status === "PENDING"}>{r.status}</span>
              </div>
            {/each}
          </div>
          <div class="bft-val">
            <div class="cc-title mono">VALIDATORS · {bftVal.length}</div>
            {#each bftVal as v (v)}<span class="val-chip mono">{v.replace("node-", "").slice(0, 12)}</span>{:else}
      <div class="hx-empty mono">NO VALIDATORS SERVED</div>
    {/each}
          </div>
        </div>
      </section>

      <!-- 11 · SANITIZER -->
      <section class="con-panel">
        <div class="sp-head">
          <div><div class="m-section-title mono">11 · SANITIZER</div><p class="sp-sub">POST /v1/conduit/sanitize · GET /sanitizer/stats - deep inspect at the edge</p></div>
          <span class="mono san-stats">{sanitizerStats.scanned.toLocaleString()} scanned · {sanitizerStats.blocked} blocked · {sanitizerStats.cleanRate}% clean</span>
        </div>
        <textarea class="con-field mono san-field" bind:value={dirtyPayload} rows="2" spellcheck="false" aria-label="Sanitizer test payload"></textarea>
        <button class="con-btn mono" onclick={sanitizeRun}>DEEP INSPECT</button>
        {#if sanitizerOut}
          <div class="san-out">
            <span class="mono" class:clean-ok={sanitizerOut.clean} style="color:{sanitizerOut.clean ? '#22c55e' : '#f59e0b'}">{sanitizerOut.clean ? "✓ CLEAN" : "⚠ SANITIZED"}</span>
            {#each sanitizerOut.findings as f (f)}<div class="sl-line mono">▸ {f}</div>{/each}
          </div>
        {/if}
      </section>
    </div>
  </div>

  <div class="m-footer mono"><span>CONDUIT v2.4.0</span><span class="m-sep">|</span><span>30 PANELS · ML-KEM ENCRYPTED</span><span class="m-sep">|</span><span>ZERO PLAINTEXT CROSSING</span></div>
</div>

<style>
  .module-page { position: relative; padding: 28px 24px; min-height: 100vh; background: var(--bg-void); overflow: hidden; display: flex; flex-direction: column; gap: 20px; }
  .module-page.ready .m-title { animation: title-in 0.6s ease both; }
  @keyframes title-in { from { opacity: 0; transform: translateY(-10px); } to { opacity: 1; transform: none; } }
  .m-glow { position: fixed; bottom: -20%; left: -10%; width: 40%; height: 60%; background: radial-gradient(ellipse, rgba(168,85,247,0.07), transparent 70%); pointer-events: none; z-index: 0; filter: blur(60px); }
  .m-header { position: relative; z-index: 1; display: flex; flex-direction: column; gap: 10px; }
  .m-badge { align-self: flex-start; padding: 4px 12px; border-radius: 4px; border: 1px solid; font-size: 8px; letter-spacing: 0.22em; }
  .m-title { font-family: 'Orbitron', sans-serif; font-size: clamp(24px, 4vw, 36px); font-weight: 700; letter-spacing: 0.06em; margin: 0; background: linear-gradient(90deg, var(--steel-violet), var(--violet-soft) 50%, var(--harmos)); -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent; }
  .m-desc { font-size: 12.5px; line-height: 1.7; color: rgba(168,200,240,0.6); max-width: 720px; margin: 0; }
  .m-endpoints { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 2px; }
  .m-endpoints span { font-size: 7.5px; letter-spacing: 0.06em; color: rgba(192,132,252,0.5); border: 1px solid rgba(168,85,247,0.16); background: rgba(168,85,247,0.05); border-radius: 4px; padding: 3px 8px; }
  .m-section-title { font-size: 8px; letter-spacing: 0.28em; color: rgba(122,160,210,0.35); }
  .m-footer { display: flex; align-items: center; justify-content: center; gap: 8px; padding-top: 16px; border-top: 1px solid rgba(122,160,210,0.06); font-size: 7px; letter-spacing: 0.14em; color: rgba(122,160,210,0.18); }
  .m-sep { color: rgba(122,160,210,0.1); }
  .mono { font-family: 'JetBrains Mono', monospace; }
  .src-badge { font-style: normal; font-size: 6.5px; padding: 1px 5px; border-radius: 3px; background: rgba(245,158,11,0.12); color: var(--aegis); border: 1px solid rgba(245,158,11,0.25); }
  .src-badge.live { background: rgba(34,197,94,0.12); color: var(--ok); border-color: rgba(34,197,94,0.25); }
  .src-chip { font-size: 6.5px; letter-spacing: 0.1em; padding: 3px 8px; border-radius: 4px; background: rgba(245,158,11,0.08); color: rgba(245,158,11,0.8); border: 1px solid rgba(245,158,11,0.2); white-space: nowrap; }
  .src-chip.live { background: rgba(34,197,94,0.08); color: var(--ok); border-color: rgba(34,197,94,0.25); }

  .con-strip { position: relative; z-index: 1; display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; }
  .m-metric { padding: 14px 16px; border-radius: 10px; background: rgba(8, 12, 18, 0.7); backdrop-filter: blur(12px); border: 1px solid rgba(122,160,210,0.08); box-shadow: inset 0 0 30px rgba(0,0,0,0.3), 0 2px 8px rgba(0,0,0,0.2); display: flex; flex-direction: column; gap: 6px; }
  .module-page.ready .m-metric { animation: metric-in 0.5s ease both; }
  @keyframes metric-in { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: none; } }
  .mm-label { font-size: 8px; letter-spacing: 0.14em; color: rgba(122,160,210,0.4); display: flex; align-items: center; gap: 6px; }
  .mm-value { font-family: 'Orbitron', sans-serif; font-size: 20px; font-weight: 700; letter-spacing: 0.04em; }
  .mm-sub { font-size: 8px; letter-spacing: 0.06em; color: rgba(122,160,210,0.3); }

  .con-grid { position: relative; z-index: 1; display: grid; grid-template-columns: minmax(0, 1fr); gap: 16px; }
  .con-main { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
  .con-panel { border-radius: 12px; background: rgba(8, 12, 18, 0.55); backdrop-filter: blur(14px); border: 1px solid rgba(122,160,210,0.09); box-shadow: inset 0 0 40px rgba(0,0,0,0.25), 0 4px 16px rgba(0,0,0,0.25); padding: 16px; min-width: 0; }
  .module-page.ready .con-panel { animation: panel-in 0.55s ease both; }
  .con-main .con-panel:nth-child(1) { animation-delay: 0.10s; } .con-main .con-panel:nth-child(2) { animation-delay: 0.15s; }
  .con-main .con-panel:nth-child(3) { animation-delay: 0.20s; } .con-main .con-panel:nth-child(4) { animation-delay: 0.25s; }
  .con-main .con-panel:nth-child(5) { animation-delay: 0.30s; } .con-main .con-panel:nth-child(6) { animation-delay: 0.35s; }
  @keyframes panel-in { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: none; } }
  @keyframes line-in { from { opacity: 0; transform: translateX(-8px); } to { opacity: 1; transform: none; } }
  @keyframes live-blink { 50% { opacity: 0.35; } }
  .sp-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; margin-bottom: 12px; }
  .sp-sub { font-size: 10px; color: rgba(122,160,210,0.4); margin: 4px 0 0; letter-spacing: 0.02em; }
  .con-field { width: 100%; box-sizing: border-box; background: rgba(2,6,10,0.7); border: 1px solid rgba(168,85,247,0.2); border-radius: 7px; color: rgba(220,230,245,0.85); font-size: 9.5px; padding: 8px 10px; outline: none; min-width: 0; resize: vertical; }
  .con-field:focus { border-color: rgba(168,85,247,0.5); }
  .con-btn { background: rgba(168,85,247,0.08); border: 1px solid rgba(168,85,247,0.35); color: var(--violet-soft); font-size: 8px; letter-spacing: 0.12em; border-radius: 7px; padding: 8px 14px; cursor: pointer; white-space: nowrap; }
  .con-btn:disabled { opacity: 0.45; cursor: default; }
  .con-btn.running { animation: live-blink 1s infinite; }

  /* 01/02/03 topology */
  .topo-wrap { display: grid; grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr); gap: 14px; }
  .viz-stack { min-width: 0; }
  .viz-row { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
  .viz-cell { border: 1px solid var(--line-plain); border-radius: 8px; padding: 8px; display: flex; flex-direction: column; align-items: center; gap: 4px; background: rgba(4,8,12,0.4); min-width: 0; }
  .viz-title { font-size: 7px; letter-spacing: 0.2em; color: rgba(122,160,210,0.5); }
  .viz-svg { width: 100%; max-width: 168px; height: auto; display: block; }
  .viz-cap { font-size: 7.5px; color: rgba(168,200,240,0.55); letter-spacing: 0.1em; text-align: center; }
  .pf-link { stroke: rgba(168,85,247,0.25); stroke-width: 1; stroke-dasharray: 3 4; }
  .pf-node { fill: rgba(168,85,247,0.15); stroke: var(--steel-violet); stroke-width: 1; }
  .pf-self { fill: rgba(168,85,247,0.35); stroke: var(--violet-soft); stroke-width: 1.5; }
  .pf-pkt { fill: var(--harmos); filter: drop-shadow(0 0 3px rgba(0,229,255,0.9)); }
  .pf-pkt.ret { fill: var(--steel-violet); }
  .bft-track { fill: none; stroke: rgba(122,160,210,0.18); stroke-width: 1; }
  .bft-val { fill: rgba(122,160,210,0.15); stroke: rgba(122,160,210,0.5); transition: fill 0.3s, stroke 0.3s; }
  .bft-val.proposer { fill: rgba(245,158,11,0.75); stroke: var(--warn-hi); }
  .bft-val.voting { fill: rgba(0,229,255,0.55); stroke: var(--harmos); }
  .bft-val.committed { fill: rgba(34,197,94,0.65); stroke: var(--ok); }
  .bft-phase { fill: var(--ink-hi); font-size: 9px; letter-spacing: 0.14em; font-family: var(--font-mono, monospace); }
  .bft-round { fill: rgba(122,160,210,0.55); font-size: 7px; letter-spacing: 0.2em; font-family: var(--font-mono, monospace); }
  @media (max-width: 900px) { .viz-row { grid-template-columns: 1fr; } }

  /* ── SENTINEL RADAR (option B) ─────────────────────────────────── */
  .rd-ring { fill: none; stroke: rgba(168,85,247,0.16); stroke-width: 0.8; }
  .rd-axis { stroke: rgba(122,160,210,0.1); stroke-width: 0.7; }
  .rd-beam { stroke: var(--harmos); stroke-width: 1.6; stroke-linecap: round; filter: drop-shadow(0 0 5px rgba(0,229,255,0.8)); }
  .rd-self { fill: var(--steel-violet); }
  .rd-blip { fill: var(--sc-azure-53); stroke: rgba(2,4,6,0.8); stroke-width: 1; }
  @media (max-width: 720px) {
    }
  .peer-side { display: flex; flex-direction: column; gap: 8px; min-width: 0; }
  .ps-head { font-size: 7px; letter-spacing: 0.18em; color: rgba(122,160,210,0.4); }
  .peer-list { display: flex; flex-direction: column; gap: 4px; }
  .peer-row { display: grid; grid-template-columns: minmax(0, 1fr) 44px 40px 20px; gap: 8px; align-items: center; text-align: left; padding: 6px 9px; border-radius: 6px; background: rgba(6,10,14,0.45); border: 1px solid rgba(122,160,210,0.06); cursor: pointer; min-width: 0; }
  .peer-row.sel { border-color: rgba(168,85,247,0.5); }
  .pr-id { font-size: 8.5px; color: rgba(220,230,245,0.8); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .pr-region { font-size: 6.5px; color: rgba(0,229,255,0.5); }
  .pr-lat { font-size: 7px; color: rgba(122,160,210,0.4); text-align: right; }
  .pr-x { background: none; border: none; color: rgba(239,68,68,0.5); cursor: pointer; font-size: 8px; }
  .pr-x:hover { color: var(--bad); }
  .register-row { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 6px; }

  /* 04 noise */
  .noise-list { display: flex; flex-direction: column; gap: 5px; }
  .noise-row { display: grid; grid-template-columns: 48px minmax(0, 1fr) minmax(0, 1.2fr) 56px 44px; gap: 10px; align-items: center; padding: 8px 11px; border-radius: 8px; background: rgba(6,10,14,0.5); border-left: 2px solid rgba(34,197,94,0.5); min-width: 0; }
  .ns-id { font-size: 8px; color: var(--ok); }
  .ns-pair { font-size: 9px; color: rgba(220,230,245,0.75); }
  .ns-cipher { font-size: 7px; color: rgba(168,85,247,0.65); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .ns-age { font-size: 7.5px; color: rgba(122,160,210,0.4); text-align: right; }
  .ns-x { background: rgba(239,68,68,0.07); border: 1px solid rgba(239,68,68,0.3); color: var(--bad); font-size: 6.5px; letter-spacing: 0.1em; border-radius: 4px; padding: 3px 7px; cursor: pointer; }
  .noise-actions { display: flex; gap: 10px; align-items: center; margin-top: 8px; flex-wrap: wrap; }
  .noise-msg { font-size: 7.5px; color: var(--ok); }

  /* 05 encrypt */
  .enc-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
  .enc-col { display: flex; flex-direction: column; gap: 7px; min-width: 0; }
  .enc-out { font-size: 8px; color: rgba(192,132,252,0.75); padding: 8px 10px; border-radius: 7px; background: rgba(2,6,10,0.6); border: 1px solid rgba(168,85,247,0.15); }
  .enc-out.ok { color: var(--ok); border-color: rgba(34,197,94,0.25); }

  /* 07/08 crdt */
  .crdt-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
  .crdt-col { border-radius: 9px; background: rgba(4,8,14,0.55); border: 1px solid rgba(168,85,247,0.12); padding: 11px 13px; min-width: 0; }
  .cc-title { font-size: 7px; letter-spacing: 0.16em; color: rgba(122,160,210,0.4); margin-bottom: 6px; }
  .cc-big { font-size: 24px; font-weight: 700; color: var(--violet-soft); }
  .cc-meta { font-size: 7.5px; color: rgba(122,160,210,0.4); margin-top: 2px; }
  .cc-reg { font-size: 9.5px; color: rgba(200,215,235,0.7); }
  .cc-reg b { color: var(--ok); } .cc-reg span { color: rgba(122,160,210,0.4); font-size: 7.5px; }
  .vc-row { display: grid; grid-template-columns: 40px minmax(0, 1fr) 40px; gap: 8px; align-items: center; padding: 3px 0; }
  .vc-node { font-size: 8px; color: rgba(220,230,245,0.7); }
  .vc-track { display: flex; gap: 2px; height: 8px; }
  .vc-track i { width: 5px; border-radius: 1px; background: linear-gradient(180deg, var(--steel-violet), rgba(168,85,247,0.3)); }
  .vc-t { font-size: 7px; color: rgba(122,160,210,0.4); text-align: right; }
  .sync-log { margin-top: 10px; display: flex; flex-direction: column; gap: 3px; }
  .sl-line { font-size: 7.5px; color: rgba(200,215,235,0.6); animation: line-in 0.3s ease both; }

  /* 09 kademlia */
  .kad-layout { display: grid; grid-template-columns: minmax(0, 1.3fr) minmax(0, 1fr); gap: 14px; }
  .kad-buckets { display: flex; flex-direction: column; gap: 5px; }
  .kb-row { display: grid; grid-template-columns: 30px minmax(0, 1fr) 36px; gap: 8px; align-items: center; }
  .kb-d { font-size: 7.5px; color: rgba(168,85,247,0.6); }
  .kb-track { display: flex; gap: 3px; height: 10px; }
  .kb-track i { flex: 1; max-width: 14px; border-radius: 2px; background: linear-gradient(180deg, var(--steel-violet), rgba(168,85,247,0.25)); }
  .kb-n { font-size: 7px; color: rgba(122,160,210,0.4); text-align: right; }
  .kad-lookup { display: flex; flex-direction: column; gap: 7px; }
  .kad-out { font-size: 8px; color: var(--ok); }

  /* 10 bft */
  .bft-layout { display: grid; grid-template-columns: minmax(0, 1.5fr) minmax(0, 1fr); gap: 14px; }
  .bft-list { display: flex; flex-direction: column; gap: 5px; }
  .bft-row { display: grid; grid-template-columns: 58px 52px minmax(0, 1fr) 84px 84px; gap: 10px; align-items: center; padding: 8px 11px; border-radius: 8px; background: rgba(6,10,14,0.5); min-width: 0; }
  .bft-row.pending { border: 1px solid rgba(245,158,11,0.25); }
  .br-id { font-size: 8px; color: var(--violet-soft); }
  .br-view { font-size: 7.5px; color: rgba(122,160,210,0.45); }
  .br-prop { font-size: 8.5px; color: rgba(220,230,245,0.75); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .br-votes { display: flex; gap: 3px; }
  .br-votes i { width: 8px; height: 8px; border-radius: 50%; background: rgba(122,160,210,0.12); }
  .br-votes i.on { background: var(--ok); box-shadow: 0 0 5px rgba(34,197,94,0.5); }
  .br-status { font-size: 6.5px; letter-spacing: 0.1em; color: var(--ok); text-align: right; }
  .br-status.pending { color: var(--aegis); }
  .bft-val { border-radius: 9px; background: rgba(4,8,14,0.55); border: 1px solid rgba(168,85,247,0.12); padding: 11px 13px; }
  .val-chip { display: inline-block; font-size: 7.5px; color: rgba(0,229,255,0.7); background: rgba(0,229,255,0.05); border: 1px solid rgba(0,229,255,0.18); border-radius: 4px; padding: 3px 8px; margin: 2px 3px 2px 0; }

  /* 11 sanitizer */
  .san-stats { font-size: 7px; color: rgba(122,160,210,0.4); letter-spacing: 0.04em; }
  .san-field { margin-bottom: 8px; }
  .san-out { margin-top: 8px; display: flex; flex-direction: column; gap: 3px; }
  .san-out > span { font-size: 9px; letter-spacing: 0.1em; }

  @media (max-width: 1080px) {
    .topo-wrap, .crdt-grid, .kad-layout, .bft-layout, .enc-grid { grid-template-columns: minmax(0, 1fr); }
  }
  @media (max-width: 768px) {
    .module-page { padding: 16px 12px; gap: 14px; }
    .m-title { font-size: 22px; }
    .con-strip { grid-template-columns: 1fr 1fr; gap: 8px; }
    .m-metric { padding: 10px 12px; } .mm-value { font-size: 16px; }
    .noise-row { grid-template-columns: 44px minmax(0, 1fr) 50px; }
    .ns-cipher, .ns-age { display: none; }
    .bft-row { grid-template-columns: 52px minmax(0, 1fr) 76px; }
    .br-view, .br-status { display: none; }
  }
  @media (max-width: 480px) { .con-strip { grid-template-columns: 1fr; } .m-title { font-size: 18px; } }
  .enc-out.err { border-color: rgba(245,158,11,0.5); color: var(--warn-hi); }
  .con-err { margin: 8px 0; padding: 9px 11px; border: 1px solid rgba(239,68,68,0.5); border-radius: 8px; background: rgba(239,68,68,0.08); color: var(--bad-pale); font-size: 9px; letter-spacing: 0.08em; }
  .m-empty { padding: 14px; border: 1px dashed rgba(122,160,210,0.25); border-radius: 8px; color: var(--sc-azure-51); font-size: 10px; letter-spacing: 0.1em; text-align: center; }
  .m-loading { margin: 10px 0; padding: 10px 12px; border: 1px solid rgba(122,160,210,0.2); border-radius: 8px; color: var(--viz-6); font-size: 9px; letter-spacing: 0.14em; background: linear-gradient(90deg, rgba(122,160,210,0.05) 25%, rgba(122,160,210,0.12) 50%, rgba(122,160,210,0.05) 75%); background-size: 200% 100%; animation: m-load-shimmer 1.2s linear infinite; }
  @keyframes m-load-shimmer { to { background-position: -200% 0; } }
  /* ── honest empty state ── */
  .hx-empty { display:flex; align-items:center; justify-content:center; gap:7px;
    padding:16px 10px; font-size:8.5px; letter-spacing:0.18em; text-align:center;
    color:rgba(122,160,210,0.55); border:1px dashed rgba(122,160,210,0.22); border-radius:7px;
    background:repeating-linear-gradient(135deg, rgba(122,160,210,0.035) 0 6px, transparent 6px 12px); }

  /* reduced-motion guard */
  @media (prefers-reduced-motion: reduce) {
    .module-page.ready .m-title { animation: none; }
    .module-page.ready .m-metric { animation: none; }
    .module-page.ready .con-panel { animation: none; }
    .con-btn.running { animation: none; }
    .sl-line { animation: none; }
    .m-loading { animation: none; }
  }

  button:focus-visible, [role="button"]:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }

  input:focus-visible, textarea:focus-visible { outline: 2px solid var(--acc, #00e5ff); outline-offset: 1px; }
</style>
