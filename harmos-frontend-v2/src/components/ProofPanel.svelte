<script lang="ts">
  // The boot sequence's PROOF panel (ledger D158 §7). Every row shows where its
  // value came from: LIVE (with its time), UNAVAILABLE (with the reason) or
  // SAMPLE (the route was unreachable). Nothing here is animated data.
  import { onMount } from "svelte";
  import { badge, type Prov } from "../lib/provenance";
  import { loadProofSummary, type Field, type ProofSummary } from "../lib/proof";

  let p = $state<Prov<ProofSummary> | null>(null);
  onMount(() => { void loadProofSummary().then((v) => (p = v)); });

  const s = $derived(p?.value ?? null);
  const short = (h: string | null | undefined, n = 12) => (h ? `${h.slice(0, n)}…` : "none");
  const src = (f: Field<unknown> | undefined) => (p?.source === "sample" ? "sample" : f?.source ?? "unavailable");
  const age = (iso: string) => {
    const ms = Date.now() - Date.parse(iso);
    if (!Number.isFinite(ms) || ms < 0) return iso;
    const h = Math.floor(ms / 3_600_000), m = Math.floor((ms % 3_600_000) / 60_000);
    return h ? `${h} h ${m} min ago` : `${m} min ago`;
  };
</script>

<div class="pp" aria-labelledby="pp-h">
  <div class="pp-head">
    <span id="pp-h" class="mono pp-title">PROOF</span>
    {#if p}<span class="mono pp-badge" data-source={p.source} title={p.reason ?? ""}>{badge(p)}</span>{/if}
  </div>
  {#if p?.source === "sample"}
    <p class="pp-note">The proof service did not answer ({p.reason}). Values below are a labelled sample, not this system.</p>
  {/if}
  {#if s}
    {#snippet row(label: string, f: Field<unknown> | undefined, text: string)}
      <div class="pp-row" data-source={src(f)}>
        <dt class="mono">{label}</dt>
        <dd>{#if f?.value === null || f?.value === undefined}<span class="pp-un">unavailable — {f?.reason ?? "no value"}</span>{:else}{text}{/if}
          <span class="mono pp-src">{src(f) === "live" ? `live · ${age(f!.asOf)}` : src(f)}</span></dd>
      </div>
    {/snippet}
    <dl class="pp-list">
      {@render row("RECEIPT LEDGER", s.ledger_counts, s.ledger_counts.value ? Object.entries(s.ledger_counts.value).map(([k, v]) => `${k.replace(/_/g, " ")} ${v}`).join(" · ") : "")}
      {@render row("EPOCH DAY", s.epoch_day, String(s.epoch_day.value ?? ""))}
      {@render row("DAY ROOT", s.roots.day, s.roots.day.value ? `${short(s.roots.day.value.root)} · ${s.roots.day.value.size} leaves` : "")}
      {@render row("CHECKPOINT ROOT", s.roots.checkpoint, s.roots.checkpoint.value ? `${short(s.roots.checkpoint.value.root)} · ${s.roots.checkpoint.value.size} days` : "")}
      {@render row("REGISTRY ROOT", s.roots.registry, "")}
      {@render row("SIGNATURE", s.signature, s.signature.value ? `${s.signature.value.algorithm ?? "ML-DSA-87"} self-test ${s.signature.value.selftest_verified ? "verified" : "not verified"} · key ${short(s.signature.value.fingerprint, 10)}` : "")}
      {@render row("LATEST RECEIPT", s.latest_receipt, s.latest_receipt.value ? `${s.latest_receipt.value.receipt_id}: leaf → day root ${s.latest_receipt.value.day.verified ? "✓" : "✗"} → checkpoint ${s.latest_receipt.value.checkpoint.verified ? "✓" : "✗"}` : "")}
      {@render row("BATTERY", s.battery, s.battery.value ? `${s.battery.value.scripts_exit_0}/${s.battery.value.scripts_total} scripts exit 0 · dossiers ${s.battery.value.dossiers_pass}/${s.battery.value.dossiers_total}` : "")}
      {@render row("BACKEND SUITE", s.suite, s.suite.value?.summary ?? "")}
      {@render row("MODEL FLEET", s.model_fleet, s.model_fleet.value ? `${s.model_fleet.value.length} local models · ${[...new Set(s.model_fleet.value.map((m) => m.family).filter(Boolean))].join(", ")}` : "")}
      {@render row("BUILDER", s.builder, s.builder.value ? `HEAD ${short(s.builder.value.head, 7)} · ${s.builder.value.tracked_files} files · ${s.builder.value.t3_status} · C21 ${s.builder.value.c21_lift.startsWith("SUSPENDED") ? "lift suspended" : "lift in force"}` : "")}
      {@render row("WIRE V2", s.wire_v2, s.wire_v2.value?.rulings ? `rulings prepared ${s.wire_v2.value.rulings.prepared}/${s.wire_v2.value.rulings.total} · recorded ${s.wire_v2.value.rulings_recorded_with_ledger_d_number} · §9 open ${s.wire_v2.value.section9?.needs ?? "?"} · ${s.wire_v2.value.frozen ? "frozen" : "not frozen"}` : "")}
    </dl>
  {:else}
    <p class="pp-note" aria-busy="true">Reading the proof service…</p>
  {/if}
</div>

<style>
  .pp { display: flex; flex-direction: column; gap: 8px; min-height: 0; overflow-y: auto; color: var(--ink); }
  .pp-head { display: flex; align-items: center; gap: 8px; padding-bottom: 6px; border-bottom: 1px solid var(--line); }
  .pp-title { font-size: 10px; letter-spacing: 0.25em; color: var(--ink-dim); flex: 1; }
  .pp-badge { font-size: 9px; letter-spacing: 0.1em; padding: 1px 6px; border-radius: 3px; border: 1px solid var(--line); }
  .pp-badge[data-source="live"] { color: var(--intel); }
  .pp-badge[data-source="sample"] { color: var(--amber); border-color: var(--amber); }
  .pp-note { font-size: 11px; color: var(--ink-dim); margin: 0; }
  .pp-list { margin: 0; display: grid; gap: 8px; }
  .pp-row { display: grid; gap: 2px; animation: pf-value-settle var(--d-4) var(--ease-out) both; }
  .pp-row dt { font-size: 9px; letter-spacing: 0.18em; color: var(--ink-dim); }
  .pp-row dd { margin: 0; font-size: 11px; line-height: 1.45; overflow-wrap: anywhere; }
  .pp-row[data-source="sample"] dd { color: var(--amber); }
  .pp-un { color: var(--ink-dim); }
  .pp-src { display: block; font-size: 9px; color: var(--ink-faint); letter-spacing: 0.06em; }
  @keyframes pf-value-settle { from { opacity: 0; } to { opacity: 1; } }
  @media (prefers-reduced-motion: reduce) { .pp-row { animation: none; } }
</style>
