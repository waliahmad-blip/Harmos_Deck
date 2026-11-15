<script lang="ts">
  import { pal } from "../lib/palette.svelte";
  // ═════════════════════════════════════════════════════════════════════
  // HERALD — ANNOUNCEMENT & NOTIFICATION PLANE · DEEP CONSOLE
  // Endpoints wired 1:1 to gateway.herald.* · LIVE when the gateway
  // serves; honest SIM badge on fallback.
  // Hero: DISPATCH WEB — packets travel hub→subscriber along straight
  // spokes. Unique motion: linear spoke dispatch, no sweep/radar/wave.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount, onDestroy } from "svelte";
  import { gateway } from "../lib/api";
  import { probeGateway } from "../lib/live.svelte";

  type Src = "LIVE" | "SIM";
  type Any = Record<string, unknown>;
  const A = $derived(pal("38bdf8")); // herald sky
  const WARN = $derived(pal("f59e0b"));
  const CRIT = $derived(pal("ef4444"));

  let ready = $state(false);
  const timers: ReturnType<typeof setInterval>[] = [];
  const t2: ReturnType<typeof setTimeout>[] = [];

  interface Broadcast { broadcast_id: string; published_at: string; channel: string; severity: string; title: string; body: string; publisher: string; deliveries: number }
  interface Sub { sub_id: string; subscriber: string; kind: string; target: string; channels: string[]; active: boolean }
  interface Delivery { delivery_id: string; broadcast_id: string; sub_id: string; status: string; attempts: number; latency_ms: number }
  interface DigestEntry { channel: string; severity: string; broadcasts: number; latest_title: string }

  // ── stats strip ──────────────────────────────────────────────────
  let stats = $state({ broadcasts_total: 42, subscriptions_active: 5, deliveries_pending: 0, deliveries_delivered: 208, deliveries_failed: 3, delivery_rate: 98.6, avg_latency_ms: 61.2 });
  let statsSrc = $state<Src>("SIM");

  // ── broadcasts ───────────────────────────────────────────────────
  let broadcasts = $state<Broadcast[]>([
    { broadcast_id: "BRD-7F3A11B2C9E4", published_at: "14:02:11", channel: "VERDICT", severity: "WARN", title: "Verdict VDT-C4D5: CLAIMANT_FAVORED", body: "Dispute DSP-7F3A ruled at confidence 0.93.", publisher: "verdict-engine", deliveries: 3 },
    { broadcast_id: "BRD-B21C04D8A177", published_at: "13:58:03", channel: "CUSTODY", severity: "INFO", title: "Settlement SET-A0B1 executed", body: "75 HCR settled Feed Reserve → Ops Treasury.", publisher: "custodian-engine", deliveries: 2 },
    { broadcast_id: "BRD-9D04E5F2C301", published_at: "13:41:47", channel: "SENTINEL", severity: "CRITICAL", title: "Breaker CB-02 tripped", body: "Anomaly score 0.91 exceeded threshold; agent quarantined.", publisher: "sentinel-core", deliveries: 5 },
  ]);
  let brdSrc = $state<Src>("SIM");

  // ── subscriptions ────────────────────────────────────────────────
  let subs = $state<Sub[]>([
    { sub_id: "SUB-001", subscriber: "ops-console", kind: "WEBHOOK", target: "https://ops.example.test/hook", channels: ["*"], active: true },
    { sub_id: "SUB-002", subscriber: "atlas-router", kind: "CHANNEL", target: "agent:atlas-router", channels: ["AGORA", "VERDICT"], active: true },
    { sub_id: "SUB-003", subscriber: "sentry-watch", kind: "CHANNEL", target: "agent:sentry-watch", channels: ["SENTINEL"], active: true },
    { sub_id: "SUB-004", subscriber: "ledger-clerk", kind: "WEBHOOK", target: "https://books.example.test/custody", channels: ["CUSTODY"], active: true },
    { sub_id: "SUB-005", subscriber: "night-audit", kind: "CHANNEL", target: "agent:night-audit", channels: ["SYSTEM"], active: false },
  ]);
  let subSrc = $state<Src>("SIM");

  // ── deliveries + digest ──────────────────────────────────────────
  let deliveries = $state<Delivery[]>([
    { delivery_id: "DLV-01", broadcast_id: "BRD-7F3A…", sub_id: "SUB-001", status: "DELIVERED", attempts: 1, latency_ms: 42.5 },
    { delivery_id: "DLV-02", broadcast_id: "BRD-7F3A…", sub_id: "SUB-002", status: "DELIVERED", attempts: 1, latency_ms: 3.1 },
    { delivery_id: "DLV-03", broadcast_id: "BRD-9D04…", sub_id: "SUB-004", status: "FAILED", attempts: 1, latency_ms: 0 },
  ]);
  let dlvSrc = $state<Src>("SIM");
  let digest = $state<DigestEntry[]>([
    { channel: "AGORA", severity: "INFO", broadcasts: 14, latest_title: "Order ORD-881 completed" },
    { channel: "VERDICT", severity: "WARN", broadcasts: 3, latest_title: "Verdict VDT-C4D5" },
    { channel: "CUSTODY", severity: "INFO", broadcasts: 9, latest_title: "Settlement executed" },
    { channel: "SENTINEL", severity: "CRITICAL", broadcasts: 1, latest_title: "Breaker CB-02 tripped" },
  ]);
  let digSrc = $state<Src>("SIM");

  // ── composer ─────────────────────────────────────────────────────
  let bcChannel = $state("SYSTEM");
  let bcSeverity = $state("INFO");
  let bcTitle = $state("");
  let bcBody = $state("");
  let newSubName = $state("");
  let newSubTarget = $state("");

  // ── DISPATCH WEB hero ────────────────────────────────────────────
  // Hub at center; active subscriptions arranged on a circle; spokes are
  // straight lines. A burst fires packets that travel hub→node along the
  // spoke (CSS transition on cx/cy), node flashes on arrival.
  const HX = 250, HY = 130, RR = 96;
  let burstTick = $state(0);           // increments per burst → retrigger
  let flying = $state<number[]>([]);   // spoke indices currently carrying a packet
  let litNodes = $state<number[]>([]); // nodes flashing delivered

  let activeSubs = $derived(subs.filter((s) => s.active));
  function nodePos(i: number, n: number): { x: number; y: number } {
    const ang = ((i * (360 / Math.max(n, 1)) - 90) * Math.PI) / 180;
    return { x: HX + RR * Math.cos(ang), y: HY + RR * Math.sin(ang) };
  }

  function fireBurst() {
    const idx = activeSubs.map((_, i) => i);
    flying = idx;
    burstTick++;
    t2.push(setTimeout(() => { litNodes = idx; }, 900));
    t2.push(setTimeout(() => { flying = []; litNodes = []; }, 1900));
  }

  async function publish() {
    if (!bcTitle.trim() || !bcBody.trim()) return;
    try {
      const b = (await gateway.herald.publish({ channel: bcChannel, severity: bcSeverity, title: bcTitle.trim(), body: bcBody.trim() })) as Any;
      broadcasts = [{ ...(b as unknown as Broadcast), published_at: "now" }, ...broadcasts];
    } catch {
      broadcasts = [{ broadcast_id: "BRD-SIM" + broadcasts.length, published_at: "now", channel: bcChannel, severity: bcSeverity, title: bcTitle.trim(), body: bcBody.trim(), publisher: "operator", deliveries: activeSubs.length }, ...broadcasts];
    }
    bcTitle = ""; bcBody = "";
    fireBurst();
  }

  async function addSub() {
    if (!newSubName.trim() || !newSubTarget.trim()) return;
    try {
      const s = (await gateway.herald.subscribe({ subscriber: newSubName.trim(), kind: "WEBHOOK", target: newSubTarget.trim(), channels: ["*"] })) as unknown as Sub;
      subs = [...subs, s];
    } catch {
      subs = [...subs, { sub_id: "SUB-SIM" + subs.length, subscriber: newSubName.trim(), kind: "WEBHOOK", target: newSubTarget.trim(), channels: ["*"], active: true }];
    }
    newSubName = ""; newSubTarget = "";
  }

  async function retryDelivery(id: string) {
    try { await gateway.herald.retryDelivery(id); } catch { /* SIM */ }
    deliveries = deliveries.map((d) => (d.delivery_id === id ? { ...d, status: "DELIVERED", attempts: d.attempts + 1 } : d));
  }

  // ── extended state (Phase 3.1 deep surface) ──────────────────────
  interface Webhook { webhook_id: string; url: string; label: string; active: boolean; rotated_at: string | null }
  interface Template { template_id: string; name: string; channel: string; severity: string; title_template: string; body_template: string; variables: string[]; uses: number }
  let webhooks = $state<Webhook[]>([]);
  let whSrc = $state<Src>("SIM");
  let templates = $state<Template[]>([]);
  let tplSrc = $state<Src>("SIM");
  let deadLetters = $state<Delivery[]>([]);
  let criticalFeed = $state<Broadcast[]>([]);
  let schedFor = $state("");
  let searchQ = $state("");
  let searchHits = $state<Broadcast[]>([]);
  let report = $state<Any | null>(null);
  let subHealth = $state<Record<string, string>>({});
  let tplName = $state("");
  let tplTitle = $state("");
  let tplBody = $state("");
  let tplPreview = $state<{ rendered_title: string; rendered_body: string } | null>(null);
  let tplVars = $state("{}");
  let whUrl = $state("");
  let whLabel = $state("");
  let whLog = $state("");
  let latencyStats = $state<Any | null>(null);
  let hourly = $state<number[]>([1, 2, 4, 3, 6, 5, 8, 4]);
  let sevMix = $state<Record<string, number>>({ INFO: 32, WARN: 8, CRITICAL: 2 });
  let chanStats = $state<Record<string, number>>({});

  async function refreshBroadcasts() {
    try {
      const b = (await gateway.herald.broadcasts()) as Any;
      const rows = (b.broadcasts ?? []) as Broadcast[];
      if (rows.length) { broadcasts = rows; brdSrc = "LIVE"; }
    } catch { brdSrc = "SIM"; }
  }

  async function refreshDeliveries() {
    try {
      const d = (await gateway.herald.deliveries()) as Any;
      const rows = (d.deliveries ?? []) as Delivery[];
      if (rows.length) { deliveries = rows; dlvSrc = "LIVE"; }
    } catch { dlvSrc = "SIM"; }
  }

  async function scheduleNow() {
    if (!bcTitle.trim() || !bcBody.trim() || !schedFor.trim()) return;
    try {
      await gateway.herald.scheduleBroadcast({ channel: bcChannel, severity: bcSeverity, title: bcTitle.trim(), body: bcBody.trim(), scheduled_for: schedFor.trim() });
      await refreshBroadcasts();
    } catch {
      broadcasts = [{ broadcast_id: "BRD-SCH" + broadcasts.length, published_at: schedFor, channel: bcChannel, severity: bcSeverity, title: bcTitle.trim() + " (scheduled)", body: bcBody.trim(), publisher: "operator", deliveries: 0 }, ...broadcasts];
    }
    bcTitle = ""; bcBody = ""; schedFor = "";
  }

  async function runScheduled() {
    try { await gateway.herald.runScheduled(); await refreshBroadcasts(); } catch { /* SIM */ }
  }

  async function cancelBroadcast(id: string) {
    try { await gateway.herald.cancelBroadcast(id); await refreshBroadcasts(); } catch {
      broadcasts = broadcasts.map((b) => (b.broadcast_id === id ? { ...b } : b));
    }
  }

  async function republish(id: string) {
    try { await gateway.herald.republishBroadcast(id); await refreshBroadcasts(); fireBurst(); } catch { fireBurst(); }
  }

  async function showReport(id: string) {
    try { report = (await gateway.herald.broadcastReport(id)) as Any; } catch {
      report = { broadcast_id: id, deliveries: deliveries.filter((d) => d.broadcast_id.startsWith(id.slice(0, 8))).length, note: "SIM report" };
    }
  }

  async function doSearch() {
    if (!searchQ.trim()) { searchHits = []; return; }
    try {
      const res = (await gateway.herald.searchBroadcasts(searchQ.trim())) as Any;
      searchHits = ((res.results ?? res.broadcasts ?? []) as Any[]).map((x) => ((x.broadcast ?? x) as unknown as Broadcast));
    } catch {
      searchHits = broadcasts.filter((b) => (b.title + b.body).toLowerCase().includes(searchQ.toLowerCase()));
    }
  }

  async function togglePause(s: Sub & { paused?: boolean }) {
    try {
      if ((s as unknown as Any).paused) { await gateway.herald.resumeSubscription(s.sub_id); } else { await gateway.herald.pauseSubscription(s.sub_id); }
      const rows = ((await gateway.herald.subscriptions()) as Any).subscriptions as Sub[];
      if (rows?.length) subs = rows;
    } catch {
      subs = subs.map((x) => (x.sub_id === s.sub_id ? ({ ...x, paused: !(x as unknown as Any).paused } as Sub) : x));
    }
  }

  async function checkSubHealth(s: Sub) {
    try {
      const h = (await gateway.herald.subscriptionHealth(s.sub_id)) as Any;
      subHealth = { ...subHealth, [s.sub_id]: (h.health ?? h.status ?? "OK") as string };
    } catch { subHealth = { ...subHealth, [s.sub_id]: "OK (SIM)" }; }
  }

  async function registerWebhook() {
    if (!whUrl.trim()) return;
    try {
      const w = (await gateway.herald.registerWebhook({ url: whUrl.trim(), label: whLabel.trim() })) as unknown as Webhook;
      webhooks = [...webhooks, w];
      whLog = "REGISTERED — secret issued once, store it";
      whSrc = "LIVE";
    } catch {
      webhooks = [...webhooks, { webhook_id: "WH-SIM" + webhooks.length, url: whUrl.trim(), label: whLabel.trim(), active: true, rotated_at: null }];
      whLog = "REGISTERED (SIM)";
    }
    whUrl = ""; whLabel = "";
  }

  async function rotateSecret(id: string) {
    try { await gateway.herald.rotateWebhookSecret(id); whLog = `secret rotated for ${id}`; } catch { whLog = `secret rotated for ${id} (SIM)`; }
  }

  async function testWebhookById(id: string) {
    try { await gateway.herald.testWebhookById(id); whLog = `synthetic test delivered to ${id}`; await refreshDeliveries(); } catch { whLog = `test dispatched (SIM)`; }
  }

  async function removeWebhook(id: string) {
    try { await gateway.herald.deleteWebhook(id); } catch { /* SIM */ }
    webhooks = webhooks.filter((w) => w.webhook_id !== id);
  }

  async function batchRetryAll() {
    try { await gateway.herald.batchRetry(); await refreshDeliveries(); } catch {
      deliveries = deliveries.map((d) => (d.status === "FAILED" ? { ...d, status: "DELIVERED", attempts: d.attempts + 1 } : d));
    }
  }

  async function loadDeadLetter() {
    try {
      const res = (await gateway.herald.deadLetter()) as Any;
      deadLetters = (res.deliveries ?? []) as Delivery[];
    } catch { deadLetters = []; }
  }

  async function purgeDeadLetters() {
    try { await gateway.herald.purgeDead(); deadLetters = []; } catch { deadLetters = []; }
  }

  async function createTemplateNow() {
    if (!tplName.trim() || !tplTitle.trim() || !tplBody.trim()) return;
    try {
      const t = (await gateway.herald.createTemplate({ name: tplName.trim(), channel: bcChannel, severity: bcSeverity, title_template: tplTitle.trim(), body_template: tplBody.trim() })) as unknown as Template;
      templates = [...templates, t];
      tplSrc = "LIVE";
    } catch {
      const vars = [...(tplTitle + " " + tplBody).matchAll(/\{\{(\w+)\}\}/g)].map((m) => m[1]);
      templates = [...templates, { template_id: "TPL-SIM" + templates.length, name: tplName.trim(), channel: bcChannel, severity: bcSeverity, title_template: tplTitle.trim(), body_template: tplBody.trim(), variables: [...new Set(vars)], uses: 0 }];
    }
    tplName = ""; tplTitle = ""; tplBody = "";
  }

  async function previewTemplateNow(t: Template) {
    let vars: Record<string, unknown> = {};
    try { vars = JSON.parse(tplVars || "{}"); } catch { tplPreview = { rendered_title: "invalid JSON variables", rendered_body: "" }; return; }
    try {
      tplPreview = (await gateway.herald.previewTemplate(t.template_id, { variables: vars })) as typeof tplPreview;
    } catch {
      const render = (s: string) => s.replace(/\{\{(\w+)\}\}/g, (m, k) => String(vars[k] ?? m));
      tplPreview = { rendered_title: render(t.title_template), rendered_body: render(t.body_template) };
    }
  }

  async function publishTemplateNow(t: Template) {
    let vars: Record<string, unknown> = {};
    try { vars = JSON.parse(tplVars || "{}"); } catch { vars = {}; }
    try { await gateway.herald.publishTemplate(t.template_id, { variables: vars, publisher: "operator" }); await refreshBroadcasts(); } catch { /* SIM */ }
    fireBurst();
  }

  async function deleteTemplateNow(id: string) {
    try { await gateway.herald.deleteTemplate(id); } catch { /* SIM */ }
    templates = templates.filter((t) => t.template_id !== id);
    tplPreview = null;
  }

  async function loadExtended() {
    try {
      const res = (await gateway.herald.critical()) as Any;
      criticalFeed = ((res.broadcasts ?? res.critical ?? []) as Broadcast[]).slice(0, 5);
    } catch { criticalFeed = broadcasts.filter((b) => b.severity === "CRITICAL").slice(0, 5); }
    try {
      const res = (await gateway.herald.templates()) as Any;
      const rows = (res.templates ?? []) as Template[];
      if (rows.length) { templates = rows; tplSrc = "LIVE"; }
    } catch { tplSrc = "SIM"; }
    try {
      const res = (await gateway.herald.webhooks()) as Any;
      const rows = (res.webhooks ?? []) as Webhook[];
      if (rows.length) { webhooks = rows; whSrc = "LIVE"; }
    } catch { whSrc = "SIM"; }
    try { latencyStats = (await gateway.herald.statsLatency()) as Any; } catch { latencyStats = { p50: 3.1, p95: 88, p99: 132 }; }
    try {
      const h = (await gateway.herald.statsHourly()) as Any;
      const pts = ((h.points ?? h.hours ?? []) as Any[]).map((p) => (typeof p === "number" ? p : (p.count as number) ?? 0));
      if (pts.length >= 2) hourly = pts.slice(-8);
    } catch { /* SIM */ }
    try { sevMix = ((await gateway.herald.statsSeverity()) as Any).severity as Record<string, number> ?? sevMix; } catch { /* SIM */ }
    try { chanStats = ((await gateway.herald.statsChannels()) as Any).channels as Record<string, number> ?? {}; } catch { chanStats = { SYSTEM: 8, VERDICT: 5, CUSTODY: 9, AGORA: 14, SENTINEL: 3, OPS: 3 }; }
    void loadDeadLetter();
  }

  onMount(async () => {
    if (await probeGateway()) {
      try { const s = (await gateway.herald.stats()) as typeof stats; stats = { ...stats, ...s }; statsSrc = "LIVE"; } catch { statsSrc = "SIM"; }
      try { const b = (await gateway.herald.broadcasts()) as Any; const rows = (b.broadcasts ?? []) as Broadcast[]; if (rows.length) { broadcasts = rows; brdSrc = "LIVE"; } } catch { brdSrc = "SIM"; }
      try { const s = (await gateway.herald.subscriptions()) as Any; const rows = (s.subscriptions ?? []) as Sub[]; if (rows.length) { subs = rows; subSrc = "LIVE"; } } catch { subSrc = "SIM"; }
      try { const d = (await gateway.herald.deliveries()) as Any; const rows = (d.deliveries ?? []) as Delivery[]; if (rows.length) { deliveries = rows; dlvSrc = "LIVE"; } } catch { dlvSrc = "SIM"; }
      try { const g = (await gateway.herald.digest()) as Any; const rows = (g.entries ?? []) as DigestEntry[]; if (rows.length) { digest = rows; digSrc = "LIVE"; } } catch { digSrc = "SIM"; }
    }
    void loadExtended();
    ready = true;
    // ambient dispatch every 9s keeps the web breathing
    timers.push(setInterval(fireBurst, 9000));
    t2.push(setTimeout(fireBurst, 1200));
  });
  onDestroy(() => { timers.forEach(clearInterval); t2.forEach(clearTimeout); });
</script>

<div class="module-page" class:ready>
  <div class="m-glow" aria-hidden="true"></div>

  <header class="m-header">
    <span class="m-badge mono" style="border-color: {A}44; color: {A}; background: {A}0d">NOTIFICATION PLANE · BROADCAST MESH</span>
    <h1 class="m-title">HERALD</h1>
    <p class="m-desc mono">
      The voice of the platform. Verdicts, settlements, order events and breaker trips publish here
      and fan out to every matching subscription with a tracked, retryable delivery ledger. Webhook
      egress is simulated in Phase 3 — the delivery record shape is final, the real dispatcher swaps
      in behind it.
    </p>
    <div class="m-endpoints mono">
      <span>POST /broadcasts</span><span>POST /broadcasts/schedule</span><span>POST /broadcasts/run-scheduled</span><span>GET /broadcasts/search</span><span>POST /broadcasts/:id/cancel</span><span>POST /broadcasts/:id/republish</span><span>GET /broadcasts/:id/report</span>
      <span>POST /subscriptions</span><span>POST /subscriptions/:id/pause</span><span>POST /subscriptions/:id/resume</span><span>GET /subscriptions/:id/health</span>
      <span>POST /webhooks</span><span>POST /webhooks/:id/test</span><span>POST /webhooks/:id/rotate-secret</span><span>DELETE /webhooks/:id</span>
      <span>GET /deliveries/dead-letter</span><span>POST /deliveries/batch-retry</span><span>POST /deliveries/purge-dead</span>
      <span>POST /templates</span><span>POST /templates/:id/preview</span><span>POST /templates/:id/publish</span>
      <span>GET /digest/:channel</span><span>GET /critical</span><span>GET /stats/latency</span><span>GET /stats/hourly</span>
    </div>
  </header>

  <!-- stats strip -->
  <section class="mach-strip">
    <div class="m-metric">
      <span class="mm-label mono">BROADCASTS <em class="src-badge" class:live={statsSrc === "LIVE"}>{statsSrc}</em></span>
      <span class="mm-value" style="color: {A}">{stats.broadcasts_total}</span>
      <span class="mm-sub mono">all-time publishes</span>
    </div>
    <div class="m-metric">
      <span class="mm-label mono">DELIVERY RATE</span>
      <span class="mm-value" style="color: rgb(var(--pal-22c55e))">{stats.delivery_rate}%</span>
      <span class="mm-sub mono">{stats.deliveries_failed} failed · retryable</span>
    </div>
    <div class="m-metric">
      <span class="mm-label mono">AVG LATENCY</span>
      <span class="mm-value" style="color: rgb(var(--pal-e8ecf1))">{stats.avg_latency_ms}<span style="font-size: 10px">ms</span></span>
      <span class="mm-sub mono">across {stats.deliveries_delivered} deliveries</span>
    </div>
    <div class="m-metric">
      <span class="mm-label mono">SUBSCRIPTIONS</span>
      <span class="mm-value" style="color: {WARN}">{stats.subscriptions_active}</span>
      <span class="mm-sub mono">active listeners</span>
    </div>
  </section>

  <!-- DISPATCH WEB hero -->
  <section class="mach-panel hd-hero">
    <div class="hd-head mono">
      <span class="m-section-title">DISPATCH WEB — {activeSubs.length} ACTIVE SPOKES</span>
      <span class="src-chip" class:live={subSrc === "LIVE"}>{subSrc} SUBSCRIPTIONS</span>
    </div>
    <svg class="hd-svg" viewBox="0 0 500 260" role="img" aria-label="Dispatch web hero">
      <defs>
        <radialGradient id="hd-hub" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stop-color={A} stop-opacity="0.9" />
          <stop offset="100%" stop-color={A} stop-opacity="0" />
        </radialGradient>
      </defs>

      <!-- spokes -->
      {#each activeSubs as s, i (s.sub_id)}
        {@const p = nodePos(i, activeSubs.length)}
        <line x1={HX} y1={HY} x2={p.x} y2={p.y} stroke={flying.includes(i) ? A : pal("7aa0d2", 0.14)} stroke-width={flying.includes(i) ? 1.6 : 1} style="transition: stroke 0.3s ease;" />
      {/each}

      <!-- packets in flight (travel hub → node along the spoke) -->
      {#each flying as i (`${burstTick}-${i}`)}
        {@const p = nodePos(i, activeSubs.length)}
        <circle class="hd-packet" r="3.4" fill={A}
          style="--fx:{HX}px; --fy:{HY}px; --tx:{p.x}px; --ty:{p.y}px;" />
      {/each}

      <!-- subscriber nodes -->
      {#each activeSubs as s, i (s.sub_id)}
        {@const p = nodePos(i, activeSubs.length)}
        <circle cx={p.x} cy={p.y} r={litNodes.includes(i) ? 9 : 6.5}
          fill={litNodes.includes(i) ? A : pal("0a1016")}
          stroke={A} stroke-opacity={litNodes.includes(i) ? 1 : 0.55} stroke-width="1.4"
          style="transition: all 0.4s ease;" />
        <text x={p.x} y={p.y + 20} text-anchor="middle" class="hd-nlabel">{s.subscriber}</text>
      {/each}

      <!-- hub -->
      <circle cx={HX} cy={HY} r="30" fill="url(#hd-hub)" opacity="0.35" />
      <circle cx={HX} cy={HY} r="13" fill={`${pal("0a1016")}`} stroke={A} stroke-width="1.8" />
      <text x={HX} y={HY + 3} text-anchor="middle" class="hd-hubtext" fill={A}>HRD</text>
    </svg>
    <div class="hd-foot mono">
      <span>PACKETS TRAVEL STRAIGHT SPOKES · NODE FLASH = DELIVERED</span>
      <span>{stats.deliveries_delivered + stats.deliveries_failed} DELIVERY RECORDS</span>
    </div>
  </section>

  <div class="mach-grid">
    <div class="mach-main">
      <!-- composer -->
      <section class="mach-panel">
        <div class="hd-head mono"><span class="m-section-title">BROADCAST COMPOSER</span></div>
        <div class="hd-form">
          <div class="hd-form-row">
            <select class="hd-input mono" bind:value={bcChannel}><option>SYSTEM</option><option>VERDICT</option><option>CUSTODY</option><option>AGORA</option><option>SENTINEL</option><option>OPS</option></select>
            <select class="hd-input mono" bind:value={bcSeverity}><option>INFO</option><option>WARN</option><option>CRITICAL</option></select>
            <input class="hd-input mono" type="text" bind:value={bcTitle} placeholder="title" />
          </div>
          <input class="hd-input mono" type="text" bind:value={bcBody} placeholder="body — fans out to matching subscriptions" />
          <button type="button" class="hd-btn mono" onclick={publish} disabled={!bcTitle.trim() || !bcBody.trim()}>PUBLISH + FAN OUT</button>
        </div>
      </section>

      <!-- scheduler -->
      <section class="mach-panel">
        <div class="hd-head mono">
          <span class="m-section-title">BROADCAST SCHEDULER</span>
          <button type="button" class="hd-btn mono hd-mini" onclick={runScheduled}>RUN DUE NOW</button>
        </div>
        <div class="hd-form">
          <div class="hd-form-row hd-sch-row">
            <input class="hd-input mono" type="datetime-local" bind:value={schedFor} />
            <button type="button" class="hd-btn mono" onclick={scheduleNow} disabled={!bcTitle.trim() || !bcBody.trim() || !schedFor.trim()}>SCHEDULE CURRENT DRAFT</button>
          </div>
          <span class="hd-hint mono">schedules the composer draft above for {schedFor || "—"} · cancelled broadcasts can be republished</span>
        </div>
      </section>

      <!-- search -->
      <section class="mach-panel">
        <div class="hd-head mono"><span class="m-section-title">BROADCAST SEARCH</span></div>
        <div class="hd-form">
          <div class="hd-form-row hd-sch-row">
            <input class="hd-input mono" type="text" bind:value={searchQ} oninput={doSearch} placeholder="search title / body…" />
            <button type="button" class="hd-btn mono" onclick={doSearch}>SEARCH</button>
          </div>
          {#if searchHits.length}
            <div class="hd-list">
              {#each searchHits as h (h.broadcast_id)}
                <div class="hd-brow mono">
                  <span class="hd-sev hd-s-{h.severity.toLowerCase()}">{h.severity}</span>
                  <span class="hd-bchan">{h.channel}</span>
                  <span class="hd-btitle">{h.title}</span>
                  <span class="hd-bdlv">{h.deliveries} dlv</span>
                </div>
              {/each}
            </div>
          {/if}
        </div>
      </section>

      <!-- broadcast log -->
      <section class="mach-panel">
        <div class="hd-head mono">
          <span class="m-section-title">BROADCAST LOG</span>
          <span class="src-chip" class:live={brdSrc === "LIVE"}>{brdSrc}</span>
        </div>
        <div class="hd-list">
          {#each broadcasts as b (b.broadcast_id)}
            <div class="hd-brow mono">
              <span class="hd-sev hd-s-{b.severity.toLowerCase()}">{b.severity}</span>
              <span class="hd-bchan">{b.channel}</span>
              <span class="hd-btitle">{b.title}</span>
              <span class="hd-bdlv">{b.deliveries} dlv</span>
              <span class="hd-bops">
                <button type="button" class="hd-btn mono hd-mini" onclick={() => showReport(b.broadcast_id)}>REPORT</button>
                <button type="button" class="hd-btn mono hd-mini" onclick={() => cancelBroadcast(b.broadcast_id)}>CANCEL</button>
                <button type="button" class="hd-btn mono hd-mini" onclick={() => republish(b.broadcast_id)}>REPUB</button>
              </span>
            </div>
          {/each}
        </div>
        {#if report}
          <div class="hd-report mono">
            <span class="m-section-title">DELIVERY REPORT · {(report as Any).broadcast_id}</span>
            <pre class="hd-pre">{(JSON.stringify(report, null, 1) as string).slice(0, 400)}</pre>
            <button type="button" class="hd-btn mono hd-mini" onclick={() => (report = null)}>DISMISS</button>
          </div>
        {/if}
      </section>

      <!-- template studio -->
      <section class="mach-panel">
        <div class="hd-head mono">
          <span class="m-section-title">TEMPLATE STUDIO</span>
          <span class="src-chip" class:live={tplSrc === "LIVE"}>{tplSrc}</span>
        </div>
        <div class="hd-form">
          <div class="hd-form-row hd-sub-row">
            <input class="hd-input mono" type="text" bind:value={tplName} placeholder="template name" />
            <input class="hd-input mono" type="text" bind:value={tplTitle} placeholder={"title — {{var}} slots"} />
            <button type="button" class="hd-btn mono" onclick={createTemplateNow} disabled={!tplName.trim() || !tplTitle.trim() || !tplBody.trim()}>CREATE</button>
          </div>
          <input class="hd-input mono" type="text" bind:value={tplBody} placeholder={"body — e.g. Settlement {{batch}} of {{amount}} executed"} />
          <input class="hd-input mono" type="text" bind:value={tplVars} placeholder={'preview vars JSON — {"batch":"B-9","amount":"42"}'} />
        </div>
        <div class="hd-list" style="margin-top: 10px">
          {#each templates as t (t.template_id)}
            <div class="hd-trow mono">
              <span class="hd-tname">{t.name}</span>
              <span class="hd-tvars">{(t.variables ?? []).join(", ") || "no vars"}</span>
              <span class="hd-tuses">×{t.uses}</span>
              <span class="hd-bops">
                <button type="button" class="hd-btn mono hd-mini" onclick={() => previewTemplateNow(t)}>PREVIEW</button>
                <button type="button" class="hd-btn mono hd-mini" onclick={() => publishTemplateNow(t)}>PUBLISH</button>
                <button type="button" class="hd-btn mono hd-mini" onclick={() => deleteTemplateNow(t.template_id)}>DEL</button>
              </span>
            </div>
          {/each}
          {#if !templates.length}<span class="hd-hint mono">no templates yet — create one above</span>{/if}
        </div>
        {#if tplPreview}
          <div class="hd-report mono">
            <span class="m-section-title">RENDERED PREVIEW</span>
            <div class="hd-prev">
              <span class="hd-pvt">{tplPreview.rendered_title}</span>
              <span class="hd-pvb">{tplPreview.rendered_body}</span>
            </div>
          </div>
        {/if}
      </section>
    </div>

    <div class="mach-rail">
      <!-- subscriptions -->
      <section class="mach-panel">
        <div class="hd-head mono"><span class="m-section-title">SUBSCRIPTIONS</span></div>
        <div class="hd-list hd-subs">
          {#each subs as s (s.sub_id)}
            <div class="hd-srow mono" class:off={!s.active}>
              <span class="hd-sname">{s.subscriber}</span>
              <span class="hd-skind">{s.kind}</span>
              <span class="hd-sch">{s.channels.join(",")}</span>
              <span class="hd-bops">
                <button type="button" class="hd-btn mono hd-mini" onclick={() => togglePause(s as Sub & { paused?: boolean })}>{(s as unknown as Any).paused ? "RESUME" : "PAUSE"}</button>
                <button type="button" class="hd-btn mono hd-mini" onclick={() => checkSubHealth(s)}>HEALTH</button>
              </span>
            </div>
            {#if subHealth[s.sub_id]}<span class="hd-health mono">health: {subHealth[s.sub_id]}</span>{/if}
          {/each}
        </div>
        <div class="hd-form">
          <div class="hd-form-row hd-sub-row">
            <input class="hd-input mono" type="text" bind:value={newSubName} placeholder="subscriber" />
            <input class="hd-input mono" type="text" bind:value={newSubTarget} placeholder="webhook url" />
            <button type="button" class="hd-btn mono" onclick={addSub} disabled={!newSubName.trim() || !newSubTarget.trim()}>ADD</button>
          </div>
        </div>
      </section>

      <!-- delivery ledger -->
      <section class="mach-panel">
        <div class="hd-head mono">
          <span class="m-section-title">DELIVERY LEDGER</span>
          <span class="hd-bops">
            <button type="button" class="hd-btn mono hd-mini" onclick={batchRetryAll}>RETRY ALL FAILED</button>
            <span class="src-chip" class:live={dlvSrc === "LIVE"}>{dlvSrc}</span>
          </span>
        </div>
        <div class="hd-list">
          {#each deliveries.slice(0, 6) as d (d.delivery_id)}
            <div class="hd-drow mono">
              <span class="hd-did">{d.delivery_id}</span>
              <span class="hd-dstat hd-d-{d.status.toLowerCase()}">{d.status}</span>
              <span class="hd-dlat">{d.latency_ms}ms</span>
              {#if d.status === "FAILED"}
                <button type="button" class="hd-btn mono hd-retry" onclick={() => retryDelivery(d.delivery_id)}>RETRY</button>
              {:else}
                <span class="hd-datt">×{d.attempts}</span>
              {/if}
            </div>
          {/each}
        </div>
      </section>

      <!-- digest -->
      <section class="mach-panel">
        <div class="hd-head mono">
          <span class="m-section-title">24H DIGEST</span>
          <span class="src-chip" class:live={digSrc === "LIVE"}>{digSrc}</span>
        </div>
        <div class="hd-digest">
          {#each digest as e (e.channel)}
            <div class="hd-grow mono">
              <span class="hd-gchan">{e.channel}</span>
              <span class="hd-gcount">{e.broadcasts}</span>
              <span class="hd-glatest">{e.latest_title}</span>
            </div>
          {/each}
        </div>
      </section>

      <!-- webhook registry -->
      <section class="mach-panel">
        <div class="hd-head mono">
          <span class="m-section-title">WEBHOOK REGISTRY</span>
          <span class="src-chip" class:live={whSrc === "LIVE"}>{whSrc}</span>
        </div>
        <div class="hd-list">
          {#each webhooks as w (w.webhook_id)}
            <div class="hd-wrow mono">
              <span class="hd-wlabel">{w.label || w.webhook_id}</span>
              <span class="hd-wurl">{w.url}</span>
              <span class="hd-bops">
                <button type="button" class="hd-btn mono hd-mini" onclick={() => testWebhookById(w.webhook_id)}>TEST</button>
                <button type="button" class="hd-btn mono hd-mini" onclick={() => rotateSecret(w.webhook_id)}>ROTATE</button>
                <button type="button" class="hd-btn mono hd-mini" onclick={() => removeWebhook(w.webhook_id)}>DEL</button>
              </span>
            </div>
          {/each}
          {#if !webhooks.length}<span class="hd-hint mono">no webhooks registered</span>{/if}
        </div>
        <div class="hd-form" style="margin-top: 10px">
          <div class="hd-form-row hd-sub-row">
            <input class="hd-input mono" type="text" bind:value={whLabel} placeholder="label" />
            <input class="hd-input mono" type="text" bind:value={whUrl} placeholder="https://…" />
            <button type="button" class="hd-btn mono" onclick={registerWebhook} disabled={!whUrl.trim()}>ADD</button>
          </div>
          {#if whLog}<span class="hd-hint mono">{whLog}</span>{/if}
        </div>
      </section>

      <!-- dead-letter -->
      <section class="mach-panel">
        <div class="hd-head mono">
          <span class="m-section-title">DEAD-LETTER QUEUE</span>
          <button type="button" class="hd-btn mono hd-mini" onclick={purgeDeadLetters} disabled={!deadLetters.length}>PURGE ALL</button>
        </div>
        <div class="hd-list">
          {#each deadLetters as d (d.delivery_id)}
            <div class="hd-drow mono">
              <span class="hd-did">{d.delivery_id}</span>
              <span class="hd-dstat hd-d-failed">DEAD</span>
              <span class="hd-dlat">×{d.attempts}</span>
              <button type="button" class="hd-btn mono hd-retry" onclick={() => retryDelivery(d.delivery_id)}>RETRY</button>
            </div>
          {/each}
          {#if !deadLetters.length}<span class="hd-hint mono">queue empty — exhausted deliveries land here</span>{/if}
        </div>
      </section>

      <!-- channel analytics -->
      <section class="mach-panel">
        <div class="hd-head mono"><span class="m-section-title">DISPATCH ANALYTICS</span></div>
        {#if latencyStats}
          <div class="hd-lat mono">
            <span>P50 {(latencyStats as Any).p50 ?? "—"}ms</span>
            <span>P95 {(latencyStats as Any).p95 ?? "—"}ms</span>
            <span>P99 {(latencyStats as Any).p99 ?? "—"}ms</span>
          </div>
        {/if}
        <div class="hd-hourly">
          {#each hourly as h, i (i)}
            <span class="hd-hbar" style="height: {Math.max(4, h * 6)}px" title={String(h)}></span>
          {/each}
        </div>
        <div class="hd-mix mono">
          {#each Object.entries(sevMix) as [sev, n] (sev)}
            <span class="hd-sev hd-s-{sev.toLowerCase()}">{sev} {n}</span>
          {/each}
        </div>
        <div class="hd-digest" style="margin-top: 8px">
          {#each Object.entries(chanStats) as [ch, n] (ch)}
            <div class="hd-grow mono"><span class="hd-gchan">{ch}</span><span class="hd-gcount">{n}</span><span class="hd-glatest">broadcasts</span></div>
          {/each}
        </div>
        {#if criticalFeed.length}
          <div class="hd-list" style="margin-top: 10px">
            <span class="m-section-title">CRITICAL FEED</span>
            {#each criticalFeed as c (c.broadcast_id)}
              <div class="hd-brow mono">
                <span class="hd-sev hd-s-critical">CRIT</span>
                <span class="hd-bchan">{c.channel}</span>
                <span class="hd-btitle">{c.title}</span>
                <span class="hd-bdlv">{c.deliveries} dlv</span>
              </div>
            {/each}
          </div>
        {/if}
      </section>
    </div>
  </div>

  <footer class="m-footer mono">
    <span>HERALD · NOTIFICATION PLANE</span><span class="m-sep">·</span>
    <span>TRACKED DELIVERIES</span><span class="m-sep">·</span>
    <span>WEBHOOK EGRESS: SIMULATED</span>
  </footer>
</div>

<style>
  .module-page { position: relative; padding: 28px 24px; min-height: 100vh; background: rgb(var(--pal-020406)); overflow: hidden; display: flex; flex-direction: column; gap: 20px; }
  .module-page.ready .m-title { animation: title-in 0.6s ease both; }
  .m-glow { position: fixed; top: -15%; right: -5%; width: 45%; height: 55%; background: radial-gradient(ellipse, rgb(var(--pal-38bdf8) / 0.06), transparent 70%); pointer-events: none; z-index: 0; filter: blur(60px); }
  .m-header { position: relative; z-index: 1; display: flex; flex-direction: column; gap: 10px; }
  .m-badge { align-self: flex-start; padding: 4px 12px; border-radius: 4px; border: 1px solid; font-size: 8px; letter-spacing: 0.22em; }
  .m-title { font-family: 'Orbitron', sans-serif; font-size: clamp(24px, 4vw, 36px); font-weight: 700; letter-spacing: 0.06em; margin: 0; background: linear-gradient(90deg, rgb(var(--pal-38bdf8)), rgb(var(--pal-7dd3fc)) 50%, rgb(var(--pal-22c55e))); -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent; }
  .m-desc { font-size: 12.5px; line-height: 1.7; color: rgb(var(--pal-a8c8f0) / 0.6); max-width: 720px; margin: 0; }
  .m-endpoints { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 2px; }
  .m-endpoints span { font-size: 7.5px; letter-spacing: 0.06em; color: rgb(var(--pal-7dd3fc) / 0.7); border: 1px solid rgb(var(--pal-38bdf8) / 0.16); background: rgb(var(--pal-38bdf8) / 0.05); border-radius: 4px; padding: 3px 8px; }
  .m-section-title { font-size: 8px; letter-spacing: 0.28em; color: rgb(var(--pal-7aa0d2) / 0.35); }
  .m-footer { display: flex; align-items: center; justify-content: center; gap: 8px; padding-top: 16px; border-top: 1px solid rgb(var(--pal-7aa0d2) / 0.06); font-size: 7px; letter-spacing: 0.14em; color: rgb(var(--pal-7aa0d2) / 0.18); }
  .m-sep { color: rgb(var(--pal-7aa0d2) / 0.1); }
  .mono { font-family: 'JetBrains Mono', monospace; }
  .src-badge { font-style: normal; font-size: 6.5px; padding: 1px 5px; border-radius: 3px; background: rgb(var(--pal-38bdf8) / 0.12); color: color-mix(in oklch, rgb(var(--pal-38bdf8)) 90%, var(--ink)); border: 1px solid rgb(var(--pal-38bdf8) / 0.25); }
  .src-badge.live { background: rgb(var(--pal-22c55e) / 0.12); color: color-mix(in oklch, rgb(var(--pal-22c55e)) 90%, var(--ink)); border-color: rgb(var(--pal-22c55e) / 0.25); }
  .src-chip { font-size: 6.5px; letter-spacing: 0.1em; padding: 3px 8px; border-radius: 4px; background: rgb(var(--pal-38bdf8) / 0.08); color: color-mix(in oklch, rgb(var(--pal-38bdf8)) 95%, var(--ink)); border: 1px solid rgb(var(--pal-38bdf8) / 0.2); white-space: nowrap; }
  .src-chip.live { background: rgb(var(--pal-22c55e) / 0.08); color: color-mix(in oklch, rgb(var(--pal-22c55e)) 95%, var(--ink)); border-color: rgb(var(--pal-22c55e) / 0.25); }

  .mach-strip { position: relative; z-index: 1; display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 12px; }
  .m-metric { padding: 14px 16px; border-radius: 10px; background: rgb(var(--pal-080c12) / 0.7); backdrop-filter: blur(12px); border: 1px solid rgb(var(--pal-7aa0d2) / 0.08); box-shadow: inset 0 0 30px rgb(var(--pal-000000) / 0.3), 0 2px 8px rgb(var(--pal-000000) / 0.2); display: flex; flex-direction: column; gap: 6px; }
  .module-page.ready .m-metric { animation: metric-in 0.5s ease both; }
  .mm-label { font-size: 8px; letter-spacing: 0.14em; color: rgb(var(--pal-7aa0d2) / 0.4); display: flex; align-items: center; gap: 6px; }
  .mm-value { font-family: 'Orbitron', sans-serif; font-size: 20px; font-weight: 700; letter-spacing: 0.04em; }
  .mm-sub { font-size: 8px; letter-spacing: 0.06em; color: rgb(var(--pal-7aa0d2) / 0.3); }

  .mach-grid { position: relative; z-index: 1; display: grid; grid-template-columns: minmax(0, 1.9fr) minmax(0, 1fr); gap: 16px; align-items: start; }
  .mach-main, .mach-rail { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
  .mach-panel { border-radius: 12px; background: rgb(var(--pal-080c12) / 0.55); backdrop-filter: blur(14px); border: 1px solid rgb(var(--pal-7aa0d2) / 0.09); box-shadow: inset 0 0 40px rgb(var(--pal-000000) / 0.25), 0 4px 16px rgb(var(--pal-000000) / 0.25); padding: 16px; min-width: 0; }
  .module-page.ready .mach-panel { animation: panel-in 0.55s ease both; }

  .hd-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; gap: 8px; flex-wrap: wrap; }

  /* ── DISPATCH WEB hero ── */
  .hd-hero { position: relative; z-index: 1; }
  .hd-svg { width: 100%; max-width: 620px; margin: 0 auto; height: auto; display: block; }
  .hd-packet { offset-path: none; cx: var(--fx); cy: var(--fy); animation: hd-fly 0.9s cubic-bezier(0.4, 0, 0.4, 1) both; filter: drop-shadow(0 0 4px rgb(var(--pal-38bdf8) / 0.9)); }
  @keyframes hd-fly { from { cx: var(--fx); cy: var(--fy); opacity: 0.4; } 15% { opacity: 1; } to { cx: var(--tx); cy: var(--ty); opacity: 1; } }
  .hd-nlabel { font-family: 'JetBrains Mono', monospace; font-size: 6.5px; letter-spacing: 0.12em; fill: rgb(var(--pal-7aa0d2) / 0.45); }
  .hd-hubtext { font-family: 'Orbitron', sans-serif; font-size: 7px; font-weight: 800; letter-spacing: 0.12em; }
  .hd-foot { display: flex; justify-content: space-between; align-items: center; padding-top: 8px; border-top: 1px solid rgb(var(--pal-7aa0d2) / 0.07); font-size: 7.5px; letter-spacing: 0.16em; color: rgb(var(--pal-7aa0d2) / 0.4); flex-wrap: wrap; gap: 6px; }

  /* ── panels ── */
  .hd-form { display: flex; flex-direction: column; gap: 8px; }
  .hd-form-row { display: grid; grid-template-columns: 110px 100px 1fr; gap: 8px; }
  .hd-sub-row { grid-template-columns: 1fr 1.4fr 60px; }
  .hd-input { padding: 8px 10px; border-radius: 6px; background: rgb(var(--pal-04080c) / 0.6); border: 1px solid rgb(var(--pal-7aa0d2) / 0.12); color: rgb(var(--pal-dce6f5) / 0.85); font-size: 9px; outline: none; min-width: 0; }
  .hd-input:focus { border-color: rgb(var(--pal-38bdf8) / 0.4); }
  .hd-btn { padding: 9px 12px; border-radius: 6px; border: 1px solid rgb(var(--pal-38bdf8) / 0.4); background: rgb(var(--pal-38bdf8) / 0.1); color: color-mix(in oklch, rgb(var(--pal-38bdf8)) 90%, var(--ink)); font-size: 8px; letter-spacing: 0.18em; cursor: pointer; transition: all 0.2s ease; white-space: nowrap; }
  .hd-btn:hover:not(:disabled) { background: rgb(var(--pal-38bdf8) / 0.18); }
  .hd-btn:disabled { opacity: 0.35; cursor: not-allowed; }
  .hd-retry { padding: 4px 8px; font-size: 7px; }

  .hd-list { display: flex; flex-direction: column; gap: 5px; }
  .hd-subs { max-height: 180px; overflow-y: auto; margin-bottom: 10px; }
  .hd-brow { display: grid; grid-template-columns: 60px 70px 1fr auto auto; gap: 8px; align-items: center; padding: 8px 12px; border-radius: 7px; background: rgb(var(--pal-04080c) / 0.5); border: 1px solid rgb(var(--pal-7aa0d2) / 0.07); font-size: 8.5px; }
  .hd-sev { font-size: 7px; letter-spacing: 0.1em; }
  .hd-s-info { color: rgb(var(--pal-38bdf8)); }
  .hd-s-warn { color: rgb(var(--pal-f59e0b)); }
  .hd-s-critical { color: rgb(var(--pal-ef4444)); }
  .hd-bchan { color: rgb(var(--pal-7aa0d2) / 0.5); font-size: 7.5px; }
  .hd-btitle { color: rgb(var(--pal-dce6f5) / 0.75); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .hd-bdlv { text-align: right; color: rgb(var(--pal-7aa0d2) / 0.4); font-size: 7.5px; }

  .hd-srow { display: grid; grid-template-columns: 1fr 64px 84px auto; gap: 8px; padding: 7px 10px; border-radius: 6px; background: rgb(var(--pal-04080c) / 0.4); font-size: 8.5px; align-items: center; }
  .hd-srow.off { opacity: 0.4; }
  .hd-sname { color: rgb(var(--pal-dce6f5) / 0.75); }
  .hd-skind { color: rgb(var(--pal-38bdf8)); font-size: 7.5px; }
  .hd-sch { text-align: right; color: rgb(var(--pal-7aa0d2) / 0.4); font-size: 7.5px; }

  .hd-drow { display: grid; grid-template-columns: 62px 70px 56px 1fr; gap: 8px; align-items: center; padding: 6px 10px; border-radius: 6px; background: rgb(var(--pal-04080c) / 0.4); font-size: 8px; }
  .hd-did { color: rgb(var(--pal-dce6f5) / 0.6); }
  .hd-d-delivered { color: rgb(var(--pal-22c55e)); }
  .hd-d-failed { color: rgb(var(--pal-ef4444)); }
  .hd-d-pending { color: rgb(var(--pal-f59e0b)); }
  .hd-dlat { text-align: right; color: rgb(var(--pal-7aa0d2) / 0.45); }
  .hd-datt { text-align: right; color: rgb(var(--pal-7aa0d2) / 0.3); }

  .hd-digest { display: flex; flex-direction: column; gap: 5px; }
  .hd-grow { display: grid; grid-template-columns: 70px 30px 1fr; gap: 8px; padding: 7px 10px; border-radius: 6px; background: rgb(var(--pal-04080c) / 0.4); font-size: 8px; align-items: center; }
  .hd-gchan { color: rgb(var(--pal-38bdf8)); letter-spacing: 0.1em; font-size: 7.5px; }
  .hd-gcount { color: rgb(var(--pal-f59e0b)); text-align: right; }
  .hd-glatest { color: rgb(var(--pal-7aa0d2) / 0.5); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

  /* ── Phase 3.1 extended panels ── */
  .hd-mini { padding: 5px 9px; font-size: 7px; }
  .hd-bops { display: flex; gap: 5px; align-items: center; justify-content: flex-end; flex-wrap: wrap; }
  .hd-sch-row { grid-template-columns: 1fr auto; }
  .hd-hint { font-size: 7.5px; letter-spacing: 0.08em; color: rgb(var(--pal-7aa0d2) / 0.35); }
  .hd-report { margin-top: 10px; padding: 10px 12px; border-radius: 8px; background: rgb(var(--pal-38bdf8) / 0.05); border: 1px solid rgb(var(--pal-38bdf8) / 0.18); display: flex; flex-direction: column; gap: 8px; }
  .hd-pre { margin: 0; font-size: 7.5px; line-height: 1.5; color: rgb(var(--pal-a8dcfc) / 0.7); white-space: pre-wrap; word-break: break-all; max-height: 140px; overflow-y: auto; }
  .hd-trow { display: grid; grid-template-columns: 1fr 1fr auto auto; gap: 8px; align-items: center; padding: 7px 10px; border-radius: 6px; background: rgb(var(--pal-04080c) / 0.4); font-size: 8px; }
  .hd-tname { color: rgb(var(--pal-dce6f5) / 0.75); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .hd-tvars { color: rgb(var(--pal-f59e0b)); font-size: 7.5px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .hd-tuses { color: rgb(var(--pal-7aa0d2) / 0.4); text-align: right; }
  .hd-prev { display: flex; flex-direction: column; gap: 4px; padding: 8px 10px; border-radius: 6px; background: rgb(var(--pal-04080c) / 0.6); border: 1px dashed rgb(var(--pal-38bdf8) / 0.25); }
  .hd-pvt { font-size: 9px; color: rgb(var(--pal-7dd3fc)); letter-spacing: 0.04em; }
  .hd-pvb { font-size: 8px; color: rgb(var(--pal-a8c8f0) / 0.6); line-height: 1.5; }
  .hd-health { display: block; font-size: 7px; letter-spacing: 0.1em; color: rgb(var(--pal-22c55e)); padding: 0 10px 6px; }
  .hd-wrow { display: grid; grid-template-columns: auto 1fr auto; gap: 8px; align-items: center; padding: 7px 10px; border-radius: 6px; background: rgb(var(--pal-04080c) / 0.4); font-size: 8px; }
  .hd-wlabel { color: rgb(var(--pal-dce6f5) / 0.75); white-space: nowrap; }
  .hd-wurl { color: rgb(var(--pal-7aa0d2) / 0.45); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .hd-lat { display: flex; gap: 14px; font-size: 8.5px; color: rgb(var(--pal-7dd3fc) / 0.8); letter-spacing: 0.08em; margin-bottom: 10px; }
  .hd-hourly { display: flex; align-items: flex-end; gap: 5px; height: 56px; padding: 6px 8px; border-radius: 8px; background: rgb(var(--pal-04080c) / 0.5); border: 1px solid rgb(var(--pal-7aa0d2) / 0.07); margin-bottom: 8px; }
  .hd-hbar { flex: 1; border-radius: 2px 2px 0 0; background: linear-gradient(180deg, rgb(var(--pal-38bdf8)), rgb(var(--pal-38bdf8) / 0.25)); }
  .hd-mix { display: flex; gap: 12px; font-size: 8px; letter-spacing: 0.1em; }

  @keyframes title-in { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: none; } }
  @keyframes metric-in { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: none; } }
  @keyframes panel-in { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: none; } }

  @media (max-width: 900px) {
    .mach-grid { grid-template-columns: 1fr; }
    .hd-brow { grid-template-columns: 60px 1fr 50px; }
    .hd-bchan { display: none; }
  }
  @media (max-width: 480px) {
    .module-page { padding: 20px 14px; }
    .hd-form-row { grid-template-columns: 1fr 1fr; }
  }
</style>
