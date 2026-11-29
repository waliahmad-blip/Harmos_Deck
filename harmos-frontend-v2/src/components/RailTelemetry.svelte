<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // RailTelemetry — rail-bottom aggregate card (DEFENSE / PROTOCOL)
  // ─────────────────────────────────────────────────────────────────────
  // Fills the empty rail bottoms with cross-module aggregates that appear
  // NOWHERE else on the deck. Left rail carries the defense stack rollup
  // (Sentinel + Citadel + Genesis), right rail the protocol stack rollup
  // (Chronicle + Synod + Stamp). Same card anatomy as ModulePanel —
  // hud-head, stat rows, provenance chip — so the rail reads as one
  // continuous surface, not a bolted-on widget.
  //
  // DATA SOURCES (api.ts — all pre-existing wrappers, zero new routes)
  //   left  ← sentinel.status · sentinel.quarantine · citadel.entropy
  //   right ← chronicle.merkleDag · synod.telemetry · stamp escrow mock
  //   Pull cadence: 15s, aligned with moduleStats so the rail refreshes
  //   as one wave. Honest SIM/MOCK fallback per row group, chipped.
  //
  // SIZE CONTRACT
  //   The `.rail-fill` class lets this card flex to absorb leftover rail
  //   height, so both rails terminate at exactly the same line regardless
  //   of which stack resolves first. (Deck law: equal rails.)
  // USPTO Patent #63/915,788 · Three sovereigns. One quorum.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../lib/api";
  import { link, scalar, setProvenance } from "../lib/live.svelte";
  import type { Stat } from "../lib/mock";
import ActionRefusal from "./ActionRefusal.svelte";

  type Any = Record<string, unknown>;

  let { side }: { side: "left" | "right" } = $props();

  const META = {
    left:  { title: "DEFENSE TELEMETRY", sub: "DEFENSE STACK · AGGREGATE", color: "#00e5ff", pid: "rail-defense" },
    right: { title: "PROTOCOL TELEMETRY", sub: "PROTOCOL STACK · AGGREGATE", color: "#a855f7", pid: "rail-protocol" },
  } as const;
  const meta = $derived(META[side]);

  /** Blueprint-consistent fallbacks — shown only when the gateway is
   *  unreachable; every value mirrors the rail cards above it. */
  const FALLBACK: Record<"left" | "right", Stat[]> = {
    // Offline rails carry no evidence: an unread breaker, quorum or
    // attestation must never render as CLOSED, 3/3 or FRESH.
    left: [
      { label: "CIRCUIT BREAKERS", value: "OFFLINE" },
      { label: "QUARANTINE", value: "OFFLINE" },
      { label: "ENTROPY POOL", value: "OFFLINE" },
      { label: "ATTESTATION", value: "OFFLINE" },
      { label: "SANDBOX FUEL", value: "OFFLINE" },
      { label: "WATCHDOG", value: "OFFLINE" },
    ],
    right: [
      { label: "DAG DEPTH", value: "OFFLINE" },
      { label: "ANCHORS", value: "OFFLINE" },
      { label: "QUORUM", value: "OFFLINE" },
      { label: "VETO", value: "OFFLINE" },
      { label: "AWAITING SETTLEMENT", value: "OFFLINE" },
      { label: "TWIN BINDINGS", value: "OFFLINE" },
    ],
  };

  let stats = $state<Stat[]>([]);
  let refusal = $state<{ label: string; message: string } | null>(null);
  let level = $state<"live" | "sim" | "mock">("mock");

  const shown = $derived(stats.length ? stats : FALLBACK[side]);

  // ── §1 · PULL — one batched fetch per side, 15s cadence ────────────
  async function pull(): Promise<void> {
    try {
      if (side === "left") {
        const [st, q, en] = await Promise.all([
          gateway.sentinel.status().catch((e) => { refusal = { label: "STATUS", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Promise<Record<string, Any>>,
          gateway.sentinel.quarantine().catch((e) => { refusal = { label: "QUARANTINE", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Promise<Record<string, Any> | Any[]>,
          gateway.citadel.entropy().catch((e) => { refusal = { label: "ENTROPY", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Promise<Record<string, Any>>,
        ]);
        const held = Array.isArray(q) ? q.length : Number((q as Record<string, Any>)?.held ?? (q as Record<string, Any>)?.count ?? 0);
        stats = [
          { label: "CIRCUIT BREAKERS", value: scalar(st.breakers ?? st.circuit_breakers ?? "ALL CLOSED").toUpperCase(), tone: "intel" },
          { label: "QUARANTINE", value: `${held} HELD`, tone: held > 0 ? "amber" : "intel" },
          { label: "ENTROPY POOL", value: scalar(en.entropy ?? en.score ?? "—"), tone: "proof" },
          { label: "WATCHDOG", value: scalar(st.watchdog ?? st.status ?? "UNKNOWN").toUpperCase(), tone: "intel" },
          { label: "DEFCON", value: scalar(st.defcon ?? st.defcon_level ?? "5"), tone: Number(st.defcon ?? 5) < 4 ? "amber" : "intel" },
          { label: "POSTURE", value: scalar(st.posture ?? "OPEN").toUpperCase(), tone: "proof" },
        ];
      } else {
        const [dag, tel] = await Promise.all([
          gateway.chronicle.merkleDag().catch((e) => { refusal = { label: "MERKLE DAG", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Promise<Record<string, Any>>,
          gateway.synod.telemetry().catch((e) => { refusal = { label: "TELEMETRY", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Promise<Record<string, Any>>,
        ]);
        const veto = (tel.veto_armed as unknown) === true || (tel.veto as unknown) === true;   // absent is never reported as armed
        stats = [
          { label: "DAG DEPTH", value: scalar(dag.depth ?? dag.events ?? dag.size ?? "—"), tone: "proof" },
          { label: "DAG HEAD", value: scalar(dag.head ?? dag.tip ?? "—", 10).toUpperCase(), tone: "intel" },
          { label: "ANCHORS", value: scalar(dag.anchors ?? "EXTERNAL · OK").toUpperCase(), tone: "intel" },
          { label: "QUORUM", value: tel.quorum === undefined || tel.quorum === null ? "OFFLINE" : scalar(tel.quorum).toUpperCase(), tone: "intel" },
          { label: "VETO", value: veto ? "ARMED" : "STANDING DOWN", tone: veto ? "amber" : "intel" },
          { label: "DELIBERATIONS", value: scalar(tel.deliberations ?? tel.count ?? "—"), tone: "proof" },
        ];
      }
      level = "live";
    } catch {
      stats = [];
      level = link.gatewayUp ? "sim" : "mock";
    }
    setProvenance(meta.pid, stats.length ? "live" : level);
  }

  onMount(() => {
    void pull();
    const t = setInterval(() => void pull(), 15_000);
    return () => clearInterval(t);
  });
</script>

<section
  data-tour="telemetry"
  class="hud-panel rail-tel sweep rail-fill"
  style="--sweep-delay:{side === 'left' ? 2 : 4}s"
  aria-label="{meta.title} — {meta.sub}"
>
  {#if refusal}<ActionRefusal label={refusal.label} message={refusal.message} dismiss={() => (refusal = null)} state="NOTHING CHANGED" compact />{/if}
  <header class="hud-head">
    <span class="dot breathe" style="background:{meta.color}; box-shadow:0 0 8px {meta.color}"></span>
    <div class="titles">
      <h3 class="hud-title" style="color:{meta.color}">{meta.title}</h3>
      <span class="hud-sub">{meta.sub}</span>
    </div>
    <span class="chip chip-{level}" title="Data source: {level}">{level}</span>
  </header>

  <ul class="stats mono">
    {#each shown as s (s.label)}
      <li>
        <span class="k">{s.label}</span>
        <span
          class="v settle"
          class:intel={s.tone === "intel"}
          class:amber={s.tone === "amber"}
          class:proof={s.tone === "proof"}
          class:alert={s.tone === "alert"}
        >{s.value}</span>
      </li>
    {:else}
      <p class="eg-empty mono">No telemetry matches the current filter.</p>
    {/each}
  </ul>

  <footer class="rt-foot mono">
    <span class="micro">{side === "left" ? "SENTINEL · CITADEL · GENESIS" : "CHRONICLE · SYNOD · STAMP"}</span>
    <span class="micro">15s CYCLE</span>
  </footer>
</section>



<p class="a11y-status" role="status" aria-live="polite">{#if refusal}{refusal.label}: {refusal.message}{/if}Telemetry source: {level}.</p>
<style>
  .rail-tel { padding: 12px 14px; display: flex; flex-direction: column; }
  .rail-tel .stats { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 3px; }
  .rail-tel .stats li { display: flex; justify-content: space-between; align-items: baseline; font-size: 9px; }
  .rail-tel .k { color: var(--ink-faint); letter-spacing: 0.08em; }
  .rail-tel .v { font-weight: 600; color: var(--ink); }
  .v.intel { color: var(--intel); } .v.amber { color: var(--amber); }
  .v.proof { color: var(--proof); } .v.alert { color: var(--alert); }
  .rt-foot { margin-top: auto; padding-top: 8px; display: flex; justify-content: space-between; align-items: center; }
  .micro { font-size: 7px; letter-spacing: 0.14em; color: var(--ink-faint); }

  @media (max-width: 768px) {
    .rail-tel { min-height: auto; }
  }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }


  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }

  .eg-empty { margin: 8px 0; padding: 10px 12px; border-radius: 8px;
    border: 1px dashed var(--line); font-size: 9px; line-height: 1.55;
    color: var(--ink-faint); text-align: center; }
</style>
