<script lang="ts">
  // The boot sequence's PROOF panel (ledger D158 §7). Every card shows where its
  // value came from: LIVE (with its time), UNAVAILABLE (with the reason) or
  // SAMPLE (the route was unreachable). Animation is motion only; no value is
  // ever animated into existence.
  import { onMount } from "svelte";
  import type { Action } from "svelte/action";
  import { badge, type Prov } from "../lib/provenance";
  import { loadProofSummary, type Field, type ProofSummary } from "../lib/proof";

  let p = $state<Prov<ProofSummary> | null>(null);
  let now = $state(Date.now());
  let polledAt = $state(Date.now());
  async function poll(): Promise<void> {
    try {
      p = await loadProofSummary();
    } catch {
      // Keep last known provenance summary on transient network failure.
    } finally {
      polledAt = Date.now();
    }
  }
  onMount(() => {
    void poll();
    const pollT = setInterval(poll, 15_000);
    const tickT = setInterval(() => (now = Date.now()), 1000);
    return () => { clearInterval(pollT); clearInterval(tickT); };
  });

  const s = $derived(p?.value ?? null);
  const short = (h: string | null | undefined, n = 12) => (h ? `${h.slice(0, n)}…` : "none");
  const src = (f: Field<unknown> | undefined) => (p?.source === "sample" ? "sample" : f?.source ?? "unavailable");
  const age = (iso: string) => {
    const ms = now - Date.parse(iso);
    if (!Number.isFinite(ms) || ms < 0) return iso;
    const h = Math.floor(ms / 3_600_000), m = Math.floor((ms % 3_600_000) / 60_000);
    return h ? `${h} h ${m} min ago` : `${m} min ago`;
  };
  const pct = (a: number, b: number) => (b > 0 ? Math.min(1, Math.max(0, a / b)) : 0);
  const ledgerTotal = (r: Record<string, number>) => Object.values(r).reduce((a, b) => a + b, 0);

  // Each value resolves character by character from noise when it loads or changes.
  const decodeText: Action<HTMLElement, string> = (node, target) => {
    const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
    let raf = 0;
    const run = (to: string) => {
      cancelAnimationFrame(raf);
      if (reduce) { node.textContent = to; return; }
      const t0 = performance.now();
      const step = (t: number) => {
        const k = Math.min(1, (t - t0) / 800);
        const locked = Math.floor(k * to.length);
        node.textContent = [...to].map((c, i) =>
          i < locked || !/[A-Za-z0-9]/.test(c) ? c : "0123456789abcdef"[Math.floor(Math.random() * 16)]).join("");
        if (k < 1) raf = requestAnimationFrame(step); else node.textContent = to;
      };
      raf = requestAnimationFrame(step);
    };
    run(target);
    return { update: run, destroy: () => cancelAnimationFrame(raf) };
  };

  // Counts up to the live value; the displayed number is always the measured one at the end.
  const countUp: Action<HTMLElement, number> = (node, target) => {
    const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
    let raf = 0;
    const run = (to: number) => {
      cancelAnimationFrame(raf);
      if (reduce || !Number.isFinite(to)) { node.textContent = String(to); return; }
      const t0 = performance.now();
      const step = (t: number) => {
        const k = Math.min(1, (t - t0) / 700);
        node.textContent = String(Math.round(to * (1 - Math.pow(1 - k, 3))));
        if (k < 1) raf = requestAnimationFrame(step);
      };
      raf = requestAnimationFrame(step);
    };
    run(target);
    return { update: run, destroy: () => cancelAnimationFrame(raf) };
  };
</script>

{#snippet card(i: number, tone: string, label: string, f: Field<unknown> | undefined, body: import("svelte").Snippet)}
  <article class="pp-card" data-source={src(f)} data-tone={tone} style="--i:{i}">
    <header class="pp-card-h">
      <span class="pp-dot" aria-hidden="true"></span>
      <h3 class="mono">{label}</h3>
      <span class="mono pp-src">{src(f) === "live" ? `live · ${age(f!.asOf)}` : src(f)}</span>
    </header>
    {#if f?.value === null || f?.value === undefined}
      <p class="pp-un">unavailable — {f?.reason ?? "no value"}</p>
    {:else}
      {@render body()}
    {/if}
  </article>
{/snippet}

<div class="pp" aria-labelledby="pp-h">
  <div class="pp-head">
    <span class="pp-beacon" data-source={p?.source ?? "loading"} aria-hidden="true"><i></i></span>
    <span id="pp-h" class="mono pp-title">PROOF</span>
    {#if p}<span class="mono pp-badge" data-source={p.source} title={p.reason ?? ""}>{badge(p)}</span>{/if}
    <span class="mono pp-poll">polled {Math.max(0, Math.round((now - polledAt) / 1000))}s ago</span>
  </div>
  {#if p?.source === "sample"}
    <p class="pp-note">The proof service did not answer ({p.reason}). Values below are a labelled sample, not this system.</p>
  {/if}

  {#if s}
    {#snippet ledgerBody()}
      {@const counts = s.ledger_counts.value ?? {}}
      <div class="pp-chips">
        {#each Object.entries(counts) as [k, v]}
          <span class="pp-chip" class:zero={v === 0}><b use:countUp={v}>{v}</b>{k.replace(/_/g, " ")}</span>
        {/each}
      </div>
      <p class="pp-sum">{ledgerTotal(counts)} records across {Object.keys(counts).length} ledgers</p>
    {/snippet}

    <section class="pp-list">
      {@render card(0, "cyan", "SAVED RECEIPTS", s.ledger_counts, ledgerBody)}

      {#snippet epochBody()}
        <p class="pp-big mono"><span use:decodeText={String(s.epoch_day.value)}>{s.epoch_day.value}</span></p>
      {/snippet}
      {@render card(1, "violet", "BATCH DAY", s.epoch_day, epochBody)}



      {#snippet dayBody()}
        <p class="pp-hash mono" title={s.roots.day.value?.root ?? ""}><span use:decodeText={short(s.roots.day.value?.root, 18)}>{short(s.roots.day.value?.root, 18)}</span></p>
        <p class="pp-sum">{s.roots.day.value?.size ?? 0} leaves</p>
      {/snippet}
      {@render card(2, "violet", "DAILY CHECKSUM", s.roots.day, dayBody)}



      {#snippet cpBody()}
        <p class="pp-hash mono" title={s.roots.checkpoint.value?.root ?? ""}><span use:decodeText={short(s.roots.checkpoint.value?.root, 18)}>{short(s.roots.checkpoint.value?.root, 18)}</span></p>
        <p class="pp-sum">{s.roots.checkpoint.value?.size ?? 0} days</p>
      {/snippet}
      {@render card(3, "violet", "CHECKPOINT", s.roots.checkpoint, cpBody)}



      {#snippet regBody()}
        {@const reg = s.roots.registry.value as { root?: string | null; size?: number } | null}
        {#if reg?.root}
          <p class="pp-hash mono" title={reg.root}><span use:decodeText={short(reg.root, 18)}>{short(reg.root, 18)}</span></p>
          <p class="pp-sum">{reg.size ?? 0} leaves · 0x00 leaf / 0x01 internal</p>
          <p class="pp-sum mono">ML-DSA-87 root signature · pinned out of band</p>
        {:else}
          <p class="pp-un">{s.roots.registry.reason ?? "unavailable"}</p>
        {/if}
      {/snippet}
      {@render card(4, "amber", "RECORD INDEX", s.roots.registry, regBody)}



      {#snippet sigBody()}
        {@const sg = s.signature.value}
        <p class="pp-sig"><span class="pp-tick" data-ok={sg?.selftest_verified ? "1" : "0"}>{sg?.selftest_verified ? "✓" : "!"}</span>
          {sg?.algorithm ?? "ALGORITHM UNAVAILABLE"} self-test {sg?.selftest_verified ? "verified" : "not verified"}</p>
        <p class="pp-sum mono">key {short(sg?.fingerprint, 16)}</p>
      {/snippet}
      {@render card(5, "emerald", "DIGITAL SIGNATURE", s.signature, sigBody)}

      {#snippet latestBody()}
        {@const lr = s.latest_receipt.value}
        <p class="pp-sum mono">{lr?.receipt_id}</p>
        <div class="pp-steps">
          <span class="pp-step" data-ok={lr?.day.verified ? "1" : "0"}>leaf</span>
          <span class="pp-arrow" aria-hidden="true"></span>
          <span class="pp-step" data-ok={lr?.day.verified ? "1" : "0"}>day root</span>
          <span class="pp-arrow" aria-hidden="true"></span>
          <span class="pp-step" data-ok={lr?.checkpoint.verified ? "1" : "0"}>checkpoint</span>
        </div>
      {/snippet}
      {@render card(6, "emerald", "LATEST RECEIPT", s.latest_receipt, latestBody)}

      {#snippet batteryBody()}
        {@const b = s.battery.value}
        <div class="pp-meter"><span>scripts exit 0</span><b>{b?.scripts_exit_0}/{b?.scripts_total}</b>
          <i style="--pct:{pct(b?.scripts_exit_0 ?? 0, b?.scripts_total ?? 0)}"></i></div>
        <div class="pp-meter"><span>dossiers pass</span><b>{b?.dossiers_pass}/{b?.dossiers_total}</b>
          <i style="--pct:{pct(b?.dossiers_pass ?? 0, b?.dossiers_total ?? 0)}"></i></div>
      {/snippet}
      {@render card(7, "cyan", "SYSTEM CHECKS", s.battery, batteryBody)}



      {#snippet suiteBody()}
        {@const u = s.suite.value}
        <p class="pp-sum">{u?.summary}</p>
        {#if u?.passed !== undefined && u?.failed !== undefined}
          <div class="pp-meter"><span>passed</span><b>{u.passed}/{u.passed + u.failed}</b>
            <i style="--pct:{pct(u.passed, u.passed + u.failed)}"></i></div>
        {/if}
      {/snippet}
      {@render card(8, "cyan", "SERVER TESTS", s.suite, suiteBody)}



      {#snippet fleetBody()}
        <p class="pp-big mono"><span use:countUp={s.model_fleet.value?.count ?? 0}>{s.model_fleet.value?.count ?? 0}</span><small> local models</small></p>
        <p class="pp-sum">serving the answer path on this node</p>
      {/snippet}
      {@render card(9, "violet", "AI MODELS", s.model_fleet, fleetBody)}



      {#snippet builderBody()}
        {@const bd = s.builder.value}
        <p class="pp-hash mono">HEAD {short(bd?.head, 9)} · {bd?.tracked_files} files</p>
        <p class="pp-sum">{bd?.t3_status} · Consensus threshold {bd?.c21_lift}</p>
      {/snippet}
      {@render card(10, "amber", "BUILD INFO", s.builder, builderBody)}



      {#snippet wireBody()}
        {@const w = s.wire_v2.value}
        {#if w?.rulings}
          <div class="pp-meter"><span>rulings prepared</span><b>{w.rulings.prepared}/{w.rulings.total}</b>
            <i class="amber" style="--pct:{pct(w.rulings.prepared, w.rulings.total)}"></i></div>
        {/if}
        <p class="pp-sum">{w?.rulings_recorded_with_ledger_d_number ?? ""}</p>
      {/snippet}
      {@render card(11, "amber", "FORMAT V2", s.wire_v2, wireBody)}


    </section>
  {:else}
    <div class="pp-skel" aria-busy="true" aria-label="Reading the proof service">
      {#each [0, 1, 2, 3] as n}<span style="--i:{n}"></span>{/each}
    </div>
  {/if}
</div>


<p class="a11y-status" role="status" aria-live="polite">{#if p}Proof source: {p.source}.{#if p.reason} {p.reason}{/if}{/if}</p>
<style>
  .pp { display: flex; flex-direction: column; gap: 10px; min-height: 0; overflow-y: auto; color: var(--ink); padding-right: 2px; }
  .pp-head { display: flex; align-items: center; gap: 8px; padding-bottom: 8px; border-bottom: 1px solid var(--line); }
  .pp-title { font-size: 10px; letter-spacing: 0.25em; color: var(--ink-dim); flex: 1; }
  .pp-badge { font-size: 9px; letter-spacing: 0.1em; padding: 1px 6px; border-radius: 3px; border: 1px solid var(--line); }
  .pp-badge[data-source="live"] { color: var(--intel); border-color: var(--intel); }
  .pp-badge[data-source="sample"] { color: var(--amber); border-color: var(--amber); }
  .pp-note { font-size: 11px; color: var(--amber); margin: 0; }
  .pp-poll { font-size: 8px; letter-spacing: 0.08em; color: var(--ink-faint); }

  .pp-beacon { position: relative; width: 8px; height: 8px; flex: none; }
  .pp-beacon i { position: absolute; inset: 0; border-radius: 50%; background: rgb(var(--pal-7aa0d2)); }
  .pp-beacon[data-source="live"] i { background: var(--intel); box-shadow: 0 0 8px var(--intel-glow); }
  .pp-beacon[data-source="live"]::after, .pp-beacon[data-source="live"] i::after {
    content: ""; position: absolute; inset: -4px; border-radius: 50%; border: 1px solid var(--intel);
    animation: pp-ping 2.2s var(--ease-out) infinite;
  }
  .pp-beacon[data-source="sample"] i { background: var(--amber); }

  .pp-list { display: grid; gap: 8px; position: relative; padding-left: 10px; }
  .pp-list::before { content: ""; position: absolute; left: 3px; top: 6px; bottom: 6px; width: 1px; background: linear-gradient(180deg, transparent, rgb(var(--pal-00e5ff) / 0.35), rgb(var(--pal-a855f7) / 0.35), transparent); }
  .pp-list::after { content: ""; position: absolute; left: 1px; width: 5px; height: 5px; border-radius: 50%; background: rgb(var(--pal-00e5ff)); box-shadow: 0 0 10px rgb(var(--pal-00e5ff)); animation: pp-travel 4.5s linear infinite; }
  .pp-card {
    position: relative; padding: 9px 10px 10px 12px; border-radius: 6px; overflow: hidden;
    background: var(--bg-card); border: 1px solid var(--line);
    animation: pp-print 0.8s var(--ease-out) both; animation-delay: calc(var(--i) * 110ms);
  }
  .pp-card::before { content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 2px; background: var(--tone); }
  .pp-card[data-tone="cyan"] { --tone: rgb(var(--pal-00e5ff)); }
  .pp-card[data-tone="violet"] { --tone: rgb(var(--pal-a855f7)); }
  .pp-card[data-tone="amber"] { --tone: var(--amber); }
  .pp-card[data-tone="emerald"] { --tone: var(--intel); }
  .pp-card[data-source="sample"] { border-style: dashed; border-color: var(--amber); }
  .pp-card[data-source="unavailable"] { opacity: 0.8; }
  .pp-card-h { display: flex; align-items: center; gap: 6px; margin-bottom: 6px; }
  .pp-card-h h3 { margin: 0; font-size: 9px; font-weight: 600; letter-spacing: 0.18em; color: var(--ink-dim); flex: 1; }
  .pp-dot { width: 5px; height: 5px; border-radius: 50%; background: var(--tone); box-shadow: 0 0 6px var(--tone); }
  .pp-card[data-source="live"] .pp-dot { animation: pp-beat 2.4s ease-in-out infinite; }
  @keyframes pp-beat { 0%, 100% { opacity: 0.45; transform: scale(0.85); } 50% { opacity: 1; transform: scale(1.25); } }
  .pp-src { font-size: 8px; letter-spacing: 0.08em; color: var(--ink-faint); white-space: nowrap; }
  .pp-card[data-source="live"] .pp-src { color: var(--intel); }

  .pp-un { margin: 0; font-size: 10.5px; line-height: 1.45; color: var(--ink-dim); }
  .pp-sum { margin: 4px 0 0; font-size: 10.5px; color: var(--ink-dim); line-height: 1.4; }
  .pp-big { margin: 0; font-size: 22px; font-weight: 700; letter-spacing: 0.02em; color: var(--ink); }
  .pp-big small { font-size: 10px; font-weight: 400; color: var(--ink-dim); margin-left: 4px; }
  .pp-hash { margin: 0; font-size: 11px; color: rgb(var(--pal-00e5ff)); overflow-wrap: anywhere; }
  .pp-sig { margin: 0; font-size: 11px; display: flex; align-items: center; gap: 6px; }
  .pp-tick { display: inline-grid; place-items: center; width: 14px; height: 14px; border-radius: 50%; font-size: 9px; color: var(--bg); background: var(--intel); }
  .pp-tick[data-ok="0"] { background: var(--amber); }

  .pp-chips { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 2px; }
  .pp-chip { font-size: 9.5px; padding: 2px 6px; border-radius: 3px; border: 1px solid rgb(var(--pal-00e5ff) / 0.35); color: var(--ink-dim); letter-spacing: 0.04em; }
  .pp-chip b { color: rgb(var(--pal-00e5ff)); font-weight: 700; margin-right: 4px; }
  .pp-chip.zero { opacity: 0.5; }

  .pp-steps { display: flex; align-items: center; gap: 4px; margin-top: 6px; flex-wrap: wrap; }
  .pp-step { font-size: 9px; letter-spacing: 0.06em; padding: 2px 6px; border-radius: 3px; border: 1px solid var(--line); color: var(--ink-dim); }
  .pp-step[data-ok="1"] { color: var(--intel); border-color: var(--intel); background: var(--intel-dim); }
  .pp-step[data-ok="0"] { color: var(--amber); border-color: var(--amber); }
  .pp-arrow { width: 12px; height: 1px; background: var(--line); position: relative; }
  .pp-arrow::after { content: ""; position: absolute; right: -1px; top: -2px; border-left: 4px solid var(--ink-faint); border-top: 2.5px solid transparent; border-bottom: 2.5px solid transparent; }

  .pp-meter { display: grid; grid-template-columns: 1fr auto; gap: 2px 8px; margin-top: 6px; font-size: 9.5px; color: var(--ink-dim); letter-spacing: 0.04em; }
  .pp-meter b { color: var(--ink); font-weight: 600; }
  .pp-meter i { grid-column: 1 / -1; height: 3px; border-radius: 2px; background: rgb(var(--pal-7aa0d2) / 0.15); position: relative; overflow: hidden; }
  .pp-meter i::after {
    content: ""; position: absolute; inset: 0; background: rgb(var(--pal-00e5ff));
    transform-origin: left; transform: scaleX(var(--pct, 0));
    animation: pp-fill 1.1s var(--ease-out) both; animation-delay: 0.35s;
    box-shadow: 0 0 8px rgb(var(--pal-00e5ff) / 0.5);
  }
  .pp-meter i.amber::after { background: var(--amber); box-shadow: 0 0 8px var(--amber-glow); }

  .pp-skel { display: grid; gap: 8px; }
  .pp-skel span {
    height: 58px; border-radius: 6px; border: 1px solid var(--line);
    background: linear-gradient(90deg, transparent, rgb(var(--pal-7aa0d2) / 0.08), transparent) var(--bg-card);
    background-size: 200% 100%; animation: pp-shimmer 1.6s linear infinite; animation-delay: calc(var(--i) * 120ms);
  }

  .pp-card { background: linear-gradient(135deg, color-mix(in srgb, var(--tone) 16%, transparent), rgb(var(--pal-080c12) / 0.7) 62%); border-color: color-mix(in srgb, var(--tone) 38%, transparent); box-shadow: inset 0 0 18px color-mix(in srgb, var(--tone) 10%, transparent); transition: transform 0.3s var(--ease-out), box-shadow 0.3s var(--ease-out); }
  .pp-card:hover { transform: translateY(-1px); box-shadow: inset 0 0 18px color-mix(in srgb, var(--tone) 14%, transparent), 0 6px 18px color-mix(in srgb, var(--tone) 18%, transparent); }
  .pp-card::after { content: ""; position: absolute; inset: 0; background: linear-gradient(100deg, transparent 30%, color-mix(in srgb, var(--tone) 28%, transparent) 50%, transparent 70%); transform: translateX(-120%); animation: pp-sheen 1.6s var(--ease-out) calc(var(--i) * 70ms + 0.3s) 1 both; pointer-events: none; }
  .pp-card-h h3 { color: var(--tone); }
  .pp-card[data-source="live"] .pp-src { background: color-mix(in srgb, var(--intel) 18%, transparent); padding: 1px 5px; border-radius: 3px; }
  .pp-big { color: var(--tone); text-shadow: 0 0 14px color-mix(in srgb, var(--tone) 45%, transparent); }
  .pp-hash { color: var(--tone); }
  .pp-chip { border-color: color-mix(in srgb, var(--tone) 45%, transparent); }
  .pp-chip b { color: var(--tone); }
  .pp-meter i { background: color-mix(in srgb, var(--tone) 18%, transparent); }
  .pp-meter i::after { background: var(--tone); box-shadow: 0 0 10px color-mix(in srgb, var(--tone) 60%, transparent); }
  .pp-card[data-tone="cyan"] .pp-big, .pp-card[data-tone="cyan"] .pp-hash { color: rgb(var(--pal-00e5ff)); }

  @keyframes pp-sheen { to { transform: translateX(120%); } }
  @keyframes pp-print { from { clip-path: inset(0 100% 0 0); opacity: 0.4; transform: translateX(16px); } 60% { opacity: 1; } to { clip-path: inset(0 0 0 0); opacity: 1; transform: none; } }
  @keyframes pp-travel { from { top: 0; opacity: 0; } 10%, 90% { opacity: 1; } to { top: 100%; opacity: 0; } }
  @keyframes pp-fill { from { transform: scaleX(0); } }
  @keyframes pp-shimmer { from { background-position: 200% 0; } to { background-position: -200% 0; } }
  @keyframes pp-ping { 0% { transform: scale(0.8); opacity: 0.9; } 100% { transform: scale(2.4); opacity: 0; } }

  @media (prefers-reduced-motion: reduce) {
    .pp-card, .pp-meter i::after, .pp-skel span, .pp-beacon::after, .pp-beacon i::after, .pp-list::after, .pp-card[data-source="live"] .pp-dot { animation: none; }
    .pp-list::after { display: none; }
    .pp-meter i::after { transform: scaleX(var(--pct, 0)); }
  }

  /* reduced-motion guard */
  @media (prefers-reduced-motion: reduce) {
    .pp-beacon[data-source="live"]::after { animation: none; }
    .pp-beacon[data-source="live"] i::after { animation: none; }
    .pp-card::after { animation: none; }
  }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
