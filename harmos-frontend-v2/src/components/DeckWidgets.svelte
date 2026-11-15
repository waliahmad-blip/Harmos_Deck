<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // DeckWidgets — the three orphaned HUD widgets, mounted and wired
  // ─────────────────────────────────────────────────────────────────────
  // ThreatRadar, ConsensusOrbital and ReceiptStream were imported by the
  // Cockpit for the abandoned .ui-float-stack overlay — it covered the
  // right rail, so they were never mounted. The stack is dead; the
  // widgets are not. They now live in the center column as a proper
  // three-across strip, each fed by its real endpoint family.
  //
  // ANIMATION LAW
  //   The widget internals — radar sweep wedge, orbiting council seats,
  //   receipt row cadence — are the ORIGINAL component animations,
  //   untouched. This strip only frames and feeds them.
  //
  // DATA SOURCES (pre-existing wrappers only)
  //   ThreatRadar      ← sentinel.status + sentinel.anomalies
  //   ConsensusOrbital ← synod.telemetry (veto armed state)
  //   ReceiptStream    ← conclave.receipts(8) — sealed receipt feed
  //   20s cadence; every widget keeps its own honest fallback content.
  // USPTO Patent #63/915,788 · Three sovereigns. One quorum.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import ThreatRadar from "./ThreatRadar.svelte";
  import ConsensusOrbital from "./ConsensusOrbital.svelte";
  import ReceiptStream from "./ReceiptStream.svelte";
  import { gateway } from "../lib/api";
  import { link, setProvenance } from "../lib/live.svelte";

  type Any = Record<string, unknown>;
  interface Blip { angle: number; dist: number; tone: "intel" | "amber" | "alert"; label: string; }

  let blips = $state<Blip[]>([]);
  let probes = $state("2 ACTIVE");
  let containment = $state("0");
  let perimeter = $state("GREEN");
  let radarLevel = $state<"live" | "sim" | "mock">("mock");

  let vetoReady = $state(true);
  let quorum = $state("3/3");
  let lastVerdict = $state("41s AGO");
  let orbitalLevel = $state<"live" | "sim" | "mock">("mock");

  let receipts = $state<{ id: string; hash: string; time: string; status: "sealed" | "pending" | "breach" }[]>([]);
  let sealed24h = $state("1,204");
  let receiptLevel = $state<"live" | "sim" | "mock">("mock");

  async function pullRadar(): Promise<void> {
    try {
      const [st, an] = await Promise.all([
        gateway.sentinel.status() as Promise<Any>,
        gateway.sentinel.anomalies().catch(() => null) as Promise<Any | Any[] | null>,
      ]);
      const anomalies = Array.isArray(an) ? an : Array.isArray((an as Any)?.anomalies) ? (an as Any).anomalies as Any[] : [];
      blips = anomalies.slice(0, 3).map((a: Any, i: number) => ({
        angle: (Number(a.angle) || 60 + i * 120) % 360,
        dist: Math.min(0.95, Math.max(0.25, Number(a.dist ?? a.severity ?? 0.6))),
        tone: String(a.severity ?? a.tone ?? "amber").toLowerCase().includes("crit") ? "alert" : i === 0 ? "amber" : "intel",
        label: String(a.label ?? a.kind ?? a.type ?? "ANOMALY").slice(0, 14).toUpperCase(),
      }));
      const q = Number(st.quarantine ?? st.quarantined ?? 0);
      containment = String(q);
      perimeter = q > 0 || String(st.posture ?? "").toLowerCase().includes("contain") ? "RAISED" : "GREEN";
      probes = String(st.probes ?? st.watchdogs ?? "2").toUpperCase() + (String(st.probes ?? "").match(/ACTIVE/i) ? "" : " ACTIVE");
      radarLevel = "live";
    } catch {
      blips = [];
      radarLevel = link.gatewayUp ? "sim" : "mock";
    }
    setProvenance("widget-radar", radarLevel);
  }

  async function pullOrbital(): Promise<void> {
    try {
      const tel = await gateway.synod.telemetry() as Any;
      vetoReady = Boolean(tel.veto_armed ?? tel.veto ?? true);
      quorum = String(tel.quorum ?? "3/3").toUpperCase();
      const ts = Number(tel.last_verdict_at ?? tel.last_verdict ?? 0);
      if (ts > 0) {
        const s = Math.max(0, Math.floor(Date.now() / 1000 - (ts > 1e12 ? ts / 1000 : ts)));
        lastVerdict = s < 60 ? `${s}s AGO` : `${Math.floor(s / 60)}m AGO`;
      }
      orbitalLevel = "live";
    } catch {
      orbitalLevel = link.gatewayUp ? "sim" : "mock";
    }
    setProvenance("widget-orbital", orbitalLevel);
  }

  async function pullReceipts(): Promise<void> {
    try {
      const raw = await gateway.conclave.receipts(8);
      const list = Array.isArray(raw) ? raw : ((raw as Any)?.receipts ?? []) as Any[];
      if (!list.length) throw new Error("empty");
      receipts = list.slice(0, 8).map((r: Any, i: number) => {
        const ts = Number(r.timestamp ?? 0);
        const d = ts > 0 ? new Date(ts > 1e12 ? ts : ts * 1000) : null;
        return {
          id: String(r.receipt_id ?? r.id ?? `r${i}`),
          hash: (() => {
            const sig = String((r.cryptographic_attestation as Any | undefined)?.signature ?? r.hash ?? r.receipt_id ?? "—");
            return sig.length > 10 ? sig.slice(0, 6) + "…" + sig.slice(-4) : sig;
          })(),
          time: d ? d.toISOString().slice(11, 19) + "Z" : "—",
          status: String(r.verdict ?? "sealed").toLowerCase().includes("pend") ? "pending" : "sealed",
        };
      });
      sealed24h = receipts.length.toLocaleString("en-US");
      receiptLevel = "live";
    } catch {
      receipts = [];
      receiptLevel = link.gatewayUp ? "sim" : "mock";
    }
    setProvenance("widget-receipts", receiptLevel);
  }

  onMount(() => {
    void pullRadar(); void pullOrbital(); void pullReceipts();
    const t = setInterval(() => { void pullRadar(); void pullOrbital(); void pullReceipts(); }, 20_000);
    return () => clearInterval(t);
  });
</script>

<section data-tour="widgets" class="widgets" aria-label="Deck widgets — live">
  <div class="w-head mono">
    <span class="wh-label">DECK WIDGETS</span>
    <span class="wh-count">3 LIVE SURFACES</span>
  </div>
  <div class="w-strip">
    <!-- THREAT RADAR — original sweep animation, live sentinel feed -->
    <div class="w-cell">
      <div class="w-frame hud-panel">
        <div class="w-top">
          <ThreatRadar {blips} />
        </div>
        <ul class="w-stats mono">
          <li><span class="k">PROBES</span><span class="v intel">{probes}</span></li>
          <li><span class="k">CONTAINMENT</span><span class="v" class:amber={containment !== "0"} class:intel={containment === "0"}>{containment}</span></li>
          <li><span class="k">PERIMETER</span><span class="v" class:amber={perimeter !== "GREEN"} class:intel={perimeter === "GREEN"}>{perimeter}</span></li>
        </ul>
        <span class="chip chip-{radarLevel} w-chip" title="Data source: {radarLevel}">{radarLevel}</span>
      </div>
    </div>

    <!-- CONSENSUS ORBITAL — original orbiting seats, live synod state -->
    <div class="w-cell">
      <div class="w-frame hud-panel">
        <header class="hud-head">
          <span class="dot breathe" style="background:var(--noorix); box-shadow:0 0 8px var(--noorix)"></span>
          <div class="titles">
            <h3 class="hud-title" style="color:var(--noorix-ink)">CONSENSUS ORBITAL</h3>
            <span class="hud-sub">SYNOD QUORUM</span>
          </div>
          <span class="chip chip-{orbitalLevel}" title="Data source: {orbitalLevel}">{orbitalLevel}</span>
        </header>
        <div class="w-orb">
          <ConsensusOrbital {vetoReady} />
        </div>
        <ul class="w-stats mono">
          <li><span class="k">QUORUM</span><span class="v intel">{quorum}</span></li>
          <li><span class="k">LAST VERDICT</span><span class="v proof">{lastVerdict}</span></li>
          <li><span class="k">VETO</span><span class="v" class:amber={vetoReady} class:intel={!vetoReady}>{vetoReady ? "ARMED" : "STANDING DOWN"}</span></li>
        </ul>
      </div>
    </div>

    <!-- RECEIPT STREAM — original scroll cadence, live receipt feed -->
    <div class="w-cell">
      <div class="w-frame hud-panel">
        <div class="w-top">
          <ReceiptStream receipts={receipts.length ? receipts : undefined} />
        </div>
        <ul class="w-stats mono">
          <li><span class="k">SEALED THIS PULL</span><span class="v proof">{sealed24h}</span></li>
          <li><span class="k">CHAIN</span><span class="v intel">MERKLE-LINKED</span></li>
        </ul>
        <span class="chip chip-{receiptLevel} w-chip" title="Data source: {receiptLevel}">{receiptLevel}</span>
      </div>
    </div>
  </div>
</section>

<style>
  .widgets { width: 100%; display: flex; flex-direction: column; gap: 6px; }

  .w-head { display: flex; justify-content: space-between; align-items: center; padding: 0 4px; }
  .wh-label { font-size: 8px; letter-spacing: 0.28em; color: rgb(var(--pal-7aa0d2) / 0.35); }
  .wh-count { font-size: 8px; letter-spacing: 0.14em; color: rgb(var(--pal-7aa0d2) / 0.25); }

  .w-strip { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }
  .w-cell { min-width: 0; }

  .w-frame { position: relative; padding: 12px 14px; height: 100%; display: flex; flex-direction: column; gap: 10px; }
  .w-top { display: flex; justify-content: center; }
  .w-top :global(.threat-radar),
  .w-top :global(.receipt-stream) { width: 100%; border: none; background: transparent; backdrop-filter: none; box-shadow: none; padding: 0; }

  .w-orb { display: flex; justify-content: center; padding: 8px 0 4px; }

  .w-stats { list-style: none; margin: auto 0 0; padding: 8px 0 0; border-top: 1px dashed rgb(var(--pal-7aa0d2) / 0.1); display: flex; flex-direction: column; gap: 3px; }
  .w-stats li { display: flex; justify-content: space-between; font-size: 8.5px; }
  .k { color: var(--ink-faint); letter-spacing: 0.08em; }
  .v { font-weight: 600; color: var(--ink); }
  .v.intel { color: var(--intel); } .v.amber { color: var(--amber); } .v.proof { color: var(--proof); }

  .w-chip { position: absolute; top: 12px; right: 12px; }

  @media (max-width: 1199px) { .w-strip { grid-template-columns: 1fr; } }
  @media (max-width: 768px) { .w-frame { padding: 10px 12px; } }
</style>
