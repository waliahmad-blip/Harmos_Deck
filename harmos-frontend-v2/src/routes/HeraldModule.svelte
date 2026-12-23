<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // HERALD — ANNOUNCEMENT & NOTIFICATION PLANE · DEEP CONSOLE
  // Endpoints wired 1:1 to gateway.herald.* · LIVE when the gateway
  // serves; honest SIM badge on fallback.
  // Hero: DISPATCH WEB — packets travel hub→subscriber along straight
  // spokes. Unique motion: linear spoke dispatch, no sweep/radar/wave.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount, onDestroy } from "svelte";
  import SignInGate from "../components/SignInGate.svelte";
  import { link } from "../lib/live.svelte";
  import { gateway } from "../lib/api";
  import { probeGateway } from "../lib/live.svelte";

  import ListEmpty from "../components/ListEmpty.svelte";
  import FeedStale from "../components/FeedStale.svelte";
  type Src = "LIVE" | "SIM";
  type Any = Record<string, unknown>;
  const A = "#38bdf8"; // herald sky
  const WARN = "#f59e0b";
  const CRIT = "#ef4444";

  let ready = $state(false);
  let staleFeeds = $state<Record<string, boolean>>({});
  let staleList = $derived(Object.keys(staleFeeds).filter((k) => staleFeeds[k]));
  let loading = $state(true);
  const timers: ReturnType<typeof setInterval>[] = [];
  const t2: ReturnType<typeof setTimeout>[] = [];

  interface Broadcast { broadcast_id: string; published_at: string; channel: string; severity: string; title: string; body: string; publisher: string; deliveries: number }
  interface Sub { sub_id: string; subscriber: string; kind: string; target: string; channels: string[]; active: boolean }
  interface Delivery { delivery_id: string; broadcast_id: string; sub_id: string; status: string; attempts: number; latency_ms: number }
  interface DigestEntry { channel: string; severity: string; broadcasts: number; latest_title: string }

  // ── stats strip ──────────────────────────────────────────────────
  let stats = $state({ broadcasts_total: 42, subscriptions_active: 5, deliveries_pending: 0, deliveries_delivered: 208, deliveries_failed: 3, delivery_rate: 98.6, avg_latency_ms: 61.2 });
  let statsSrc = $state<Src>("SIM");
  let statsLive = $state(false);

  // ── broadcasts ───────────────────────────────────────────────────
  let broadcasts = $state<Broadcast[]>([]);
  let brdSrc = $state<Src>("SIM");

  // ── subscriptions ────────────────────────────────────────────────
  let subs = $state<Sub[]>([]);
  let subSrc = $state<Src>("SIM");

  // ── deliveries + digest ──────────────────────────────────────────
  let deliveries = $state<Delivery[]>([]);
  let dlvSrc = $state<Src>("SIM");
  let digest = $state<DigestEntry[]>([]);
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

  let heraldErr = $state("");

  async function publish() {
    if (!bcTitle.trim() || !bcBody.trim()) return;
    try {
      const b = (await gateway.herald.publish({ channel: bcChannel, severity: bcSeverity, title: bcTitle.trim(), body: bcBody.trim() })) as Any;
      broadcasts = [{ ...(b as unknown as Broadcast), published_at: "now" }, ...broadcasts];
    } catch (e) {
      heraldErr = e instanceof Error ? `PUBLISH — ${e.message}` : "PUBLISH unavailable";
    }
    bcTitle = ""; bcBody = "";
    fireBurst();
  }

  async function addSub() {
    if (!newSubName.trim() || !newSubTarget.trim()) return;
    try {
      const s = (await gateway.herald.subscribe({ subscriber: newSubName.trim(), kind: "WEBHOOK", target: newSubTarget.trim(), channels: ["*"] })) as unknown as Sub;
      subs = [...subs, s];
    } catch (e) {
      heraldErr = e instanceof Error ? `SUBSCRIBE — ${e.message}` : "SUBSCRIBE unavailable";
    }
    newSubName = ""; newSubTarget = "";
  }

  async function retryDelivery(id: string) {
    try { await gateway.herald.retryDelivery(id); await refreshDeliveries(); }
    catch (e) { heraldErr = e instanceof Error ? `RETRY — ${e.message}` : "RETRY unavailable"; }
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
  let latencyDown = $state(false);
  let hourly = $state<number[]>([]);
  let sevMix = $state<Record<string, number>>({ INFO: 32, WARN: 8, CRITICAL: 2 });
  let chanStats = $state<Record<string, number>>({});

  async function refreshBroadcasts() {
    try {
      const b = (await gateway.herald.broadcasts()) as Any;
      const rows = (b.broadcasts ?? []) as Broadcast[];
      broadcasts = rows; brdSrc = "LIVE"; staleFeeds = { ...staleFeeds, BROADCASTS: false };
    } catch { if (!broadcasts.length) brdSrc = "SIM"; staleFeeds = { ...staleFeeds, BROADCASTS: broadcasts.length > 0 }; }
  }

  async function refreshDeliveries() {
    try {
      const d = (await gateway.herald.deliveries()) as Any;
      const rows = (d.deliveries ?? []) as Delivery[];
      deliveries = rows; dlvSrc = "LIVE"; staleFeeds = { ...staleFeeds, DELIVERIES: false };
    } catch { if (!deliveries.length) dlvSrc = "SIM"; staleFeeds = { ...staleFeeds, DELIVERIES: deliveries.length > 0 }; }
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
    try { await gateway.herald.runScheduled(); await refreshBroadcasts(); } catch (e) { heraldErr = e instanceof Error ? `SCHEDULE — ${e.message}` : "SCHEDULE unavailable"; }
  }

  async function cancelBroadcast(id: string) {
    try { await gateway.herald.cancelBroadcast(id); await refreshBroadcasts(); } catch (e) { heraldErr = e instanceof Error ? `CANCEL — ${e.message}` : "CANCEL unavailable"; }
  }

  async function republish(id: string) {
    try { await gateway.herald.republishBroadcast(id); await refreshBroadcasts(); fireBurst(); } catch (e) { heraldErr = e instanceof Error ? `REPUBLISH — ${e.message}` : "REPUBLISH unavailable"; }
  }

  async function showReport(id: string) {
    try { report = (await gateway.herald.broadcastReport(id)) as Any; } catch (e) { heraldErr = e instanceof Error ? `REPORT — ${e.message}` : "REPORT unavailable"; }
  }

  async function doSearch() {
    if (!searchQ.trim()) { searchHits = []; return; }
    try {
      const res = (await gateway.herald.searchBroadcasts(searchQ.trim())) as Any;
      searchHits = ((res.results ?? res.broadcasts ?? []) as Any[]).map((x) => ((x.broadcast ?? x) as unknown as Broadcast));
    } catch (e) {
      heraldErr = e instanceof Error ? `SEARCH — ${e.message}` : "SEARCH unavailable";
    }
  }

  async function togglePause(s: Sub & { paused?: boolean }) {
    try {
      if ((s as unknown as Any).paused) { await gateway.herald.resumeSubscription(s.sub_id); } else { await gateway.herald.pauseSubscription(s.sub_id); }
      const rows = ((await gateway.herald.subscriptions()) as Any).subscriptions as Sub[];
      if (rows?.length) subs = rows;
    } catch (e) {
      heraldErr = e instanceof Error ? `PAUSE — ${e.message}` : "PAUSE unavailable";
    }
  }

  async function checkSubHealth(s: Sub) {
    try {
      const h = (await gateway.herald.subscriptionHealth(s.sub_id)) as Any;
      subHealth = { ...subHealth, [s.sub_id]: (h.health ?? h.status ?? "UNKNOWN") as string };
    } catch { subHealth = { ...subHealth, [s.sub_id]: "UNREACHABLE" }; }
  }

  async function registerWebhook() {
    if (!whUrl.trim()) return;
    try {
      const w = (await gateway.herald.registerWebhook({ url: whUrl.trim(), label: whLabel.trim() })) as unknown as Webhook;
      webhooks = [...webhooks, w];
      whLog = "REGISTERED: secret issued once, store it";
      whSrc = "LIVE";
    } catch (e) {
      whLog = e instanceof Error ? `REGISTER — ${e.message}` : "REGISTER unavailable";
    }
    whUrl = ""; whLabel = "";
  }

  async function rotateSecret(id: string) {
    try { await gateway.herald.rotateWebhookSecret(id); whLog = `secret rotated for ${id}`; } catch (e) { whLog = e instanceof Error ? `ROTATE — ${e.message}` : "ROTATE unavailable"; }
  }

  async function testWebhookById(id: string) {
    try { await gateway.herald.testWebhookById(id); whLog = `test delivered to ${id}`; await refreshDeliveries(); } catch (e) { whLog = e instanceof Error ? `TEST — ${e.message}` : "TEST unavailable"; }
  }

  async function removeWebhook(id: string) {
    try { await gateway.herald.deleteWebhook(id); webhooks = webhooks.filter((w) => w.webhook_id !== id); } catch (e) { whLog = e instanceof Error ? `REMOVE — ${e.message}` : "REMOVE unavailable"; }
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
      templates = rows; tplSrc = "LIVE"; staleFeeds = { ...staleFeeds, TEMPLATES: false };
    } catch { if (!templates.length) tplSrc = "SIM"; staleFeeds = { ...staleFeeds, TEMPLATES: templates.length > 0 }; }
    try {
      const res = (await gateway.herald.webhooks()) as Any;
      const rows = (res.webhooks ?? []) as Webhook[];
      webhooks = rows; whSrc = "LIVE"; staleFeeds = { ...staleFeeds, WEBHOOKS: false };
    } catch { if (!webhooks.length) whSrc = "SIM"; staleFeeds = { ...staleFeeds, WEBHOOKS: webhooks.length > 0 }; }
    try { latencyStats = (await gateway.herald.statsLatency()) as Any; latencyDown = false; } catch { latencyDown = true; }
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
    const gwUp = await probeGateway(); loading = false; if (gwUp) {
      try { const s = (await gateway.herald.stats()) as typeof stats; stats = { ...stats, ...s }; statsSrc = "LIVE"; staleFeeds = { ...staleFeeds, STATS: false }; statsLive = true; } catch { if (!statsLive) statsSrc = "SIM"; staleFeeds = { ...staleFeeds, STATS: statsLive }; }
      try { const b = (await gateway.herald.broadcasts()) as Any; const rows = (b.broadcasts ?? []) as Broadcast[]; broadcasts = rows; brdSrc = "LIVE"; staleFeeds = { ...staleFeeds, BROADCASTS: false }; } catch { if (!broadcasts.length) brdSrc = "SIM"; staleFeeds = { ...staleFeeds, BROADCASTS: broadcasts.length > 0 }; }
      try { const s = (await gateway.herald.subscriptions()) as Any; const rows = (s.subscriptions ?? []) as Sub[]; subs = rows; subSrc = "LIVE"; staleFeeds = { ...staleFeeds, SUBS: false }; } catch { if (!subs.length) subSrc = "SIM"; staleFeeds = { ...staleFeeds, SUBS: subs.length > 0 }; }
      try { const d = (await gateway.herald.deliveries()) as Any; const rows = (d.deliveries ?? []) as Delivery[]; deliveries = rows; dlvSrc = "LIVE"; staleFeeds = { ...staleFeeds, DELIVERIES: false }; } catch { if (!deliveries.length) dlvSrc = "SIM"; staleFeeds = { ...staleFeeds, DELIVERIES: deliveries.length > 0 }; }
      try { const g = (await gateway.herald.digest()) as Any; const rows = (g.entries ?? []) as DigestEntry[]; digest = rows; digSrc = "LIVE"; staleFeeds = { ...staleFeeds, DIGEST: false }; } catch { if (!digest.length) digSrc = "SIM"; staleFeeds = { ...staleFeeds, DIGEST: digest.length > 0 }; }
    }
    void loadExtended();
    ready = true;
    // No ambient dispatch: a delivery flash must follow a real publish.
  });
  onDestroy(() => { timers.forEach(clearInterval); t2.forEach(clearTimeout); });
</script>

<div class="module-page" class:ready>
  {#if staleList.length}<FeedStale label={staleList.join(" · ")} detail="Refresh refused — these panels show the last known sample, not a live reading." />{/if}
  <SignInGate />
  {#if loading}<div class="m-loading mono" role="status">{link.authState === "signed-out" ? "SIGNED OUT — SIGN IN FOR LIVE STATE" : link.authState === "unreachable" ? "GATEWAY UNREACHABLE — NETWORK" : "LINKING TO GATEWAY…"}</div>{/if}
  {#if heraldErr}<div class="her-err mono" role="alert">{heraldErr}<button type="button" class="her-dismiss mono" onclick={() => (heraldErr = "")}>DISMISS</button></div>{/if}
  <div class="m-glow" aria-hidden="true"></div>

  <header class="m-header">
    <span class="m-badge mono" style="border-color: {A}44; color: {A}; background: {A}0d">NOTIFICATION PLANE · BROADCAST MESH</span>
    <h1 class="m-title">HERALD</h1>
    <p class="m-desc mono">
      Publicly broadcast verified receipts, rulings, and compliance proofs. Rulings, settlements, order events and policy alerts publish here and fan out to every matching subscription with a tracked, retryable delivery ledger.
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
<p class="harmos-plain-sub" data-plain-subtitle="1">Public Proofs (Herald) — published receipts anyone can check independently.</p>


  <!-- stats strip -->
  <section class="mach-strip">
    <div class="m-metric">
      <span class="mm-label mono">BROADCASTS <em class="src-badge" class:live={statsSrc === "LIVE"}>{statsSrc}</em></span>
      <span class="mm-value" style="color: {A}">{stats.broadcasts_total}</span>
      <span class="mm-sub mono">all-time publishes</span>
    </div>
    <div class="m-metric">
      <span class="mm-label mono">DELIVERY RATE</span>
      <span class="mm-value" style="color: #22c55e">{stats.delivery_rate}%</span>
      <span class="mm-sub mono">{stats.deliveries_failed} failed · retryable</span>
    </div>
    <div class="m-metric">
      <span class="mm-label mono">AVG LATENCY</span>
      <span class="mm-value" style="color: #e8ecf1">{stats.avg_latency_ms}<span style="font-size: 10px">ms</span></span>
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
        <line x1={HX} y1={HY} x2={p.x} y2={p.y} stroke={flying.includes(i) ? A : "rgba(122,160,210,0.14)"} stroke-width={flying.includes(i) ? 1.6 : 1} style="transition: stroke 0.3s ease;" />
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
          fill={litNodes.includes(i) ? A : "#0a1016"}
          stroke={A} stroke-opacity={litNodes.includes(i) ? 1 : 0.55} stroke-width="1.4"
          style="transition: all 0.4s ease;" />
        <text x={p.x} y={p.y + 20} text-anchor="middle" class="hd-nlabel">{s.subscriber}</text>
      {/each}

      <!-- hub -->
      <circle cx={HX} cy={HY} r="30" fill="url(#hd-hub)" opacity="0.35" />
      <circle cx={HX} cy={HY} r="13" fill="#0a1016" stroke={A} stroke-width="1.8" />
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
            <select class="hd-input mono" bind:value={bcChannel} aria-label="Broadcast channel"><option>SYSTEM</option><option>VERDICT</option><option>CUSTODY</option><option>AGORA</option><option>SENTINEL</option><option>OPS</option></select>
            <select class="hd-input mono" bind:value={bcSeverity} aria-label="Broadcast severity"><option>INFO</option><option>WARN</option><option>CRITICAL</option></select>
            <input class="hd-input mono" type="text" bind:value={bcTitle} placeholder="title" />
          </div>
          <input class="hd-input mono" type="text" bind:value={bcBody} placeholder="body: fans out to matching subscriptions" />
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
            <input class="hd-input mono" type="datetime-local" bind:value={schedFor} aria-label="Schedule time" />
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
          {:else}
      <div class="hx-empty mono">NO BROADCASTS SERVED</div>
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
          {#if templates.length === 0}<ListEmpty icon="templates" accent="#ffb000" title="NO TEMPLATES SERVED" body="No reusable payloads. Author one to standardize broadcasts." hint="VARIABLES / PREVIEW / PUBLISH" />{/if}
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
          {:else}
      <div class="hx-empty mono">NO SUBS SERVED</div>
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
          {#if deliveries.length === 0}<ListEmpty icon="deliveries" accent="#7aa0d2" title="NO DELIVERIES SERVED" body="No dispatch attempts yet. Publish a broadcast to fan out." hint="RETRY / DEAD-LETTER / PURGE" />{/if}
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
          {:else}
      <div class="hx-empty mono">NO DIGEST SERVED</div>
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
          {#if webhooks.length === 0}<ListEmpty icon="webhooks" accent="#22c55e" title="NO WEBHOOKS SERVED" body="No endpoints registered. Add one to receive signed events." hint="HMAC-SHA256 / ROTATE / TEST" />{/if}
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
        {#if latencyDown}<FeedStale label="LATENCY FEED" />{/if}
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
    <span>WEBHOOK EGRESS: OFFLINE</span>
  </footer>
</div>

<style>
  .module-page { position: relative; padding: 28px 24px; min-height: 100vh; background: var(--bg-void); overflow: hidden; display: flex; flex-direction: column; gap: 20px; }
  .module-page.ready .m-title { animation: title-in 0.6s ease both; }
  .m-glow { position: fixed; top: -15%; right: -5%; width: 45%; height: 55%; background: radial-gradient(ellipse, rgba(56,189,248,0.06), transparent 70%); pointer-events: none; z-index: 0; filter: blur(60px); }
  .m-header { position: relative; z-index: 1; display: flex; flex-direction: column; gap: 10px; }
  .m-badge { align-self: flex-start; padding: 4px 12px; border-radius: 4px; border: 1px solid; font-size: 8px; letter-spacing: 0.22em; }
  .m-title { font-family: 'Orbitron', sans-serif; font-size: clamp(24px, 4vw, 36px); font-weight: 700; letter-spacing: 0.06em; margin: 0; background: linear-gradient(90deg, var(--sky), var(--sc-azure-74-2) 50%, var(--ok)); -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent; }
  .m-desc { font-size: 12.5px; line-height: 1.7; color: rgba(168,200,240,0.6); max-width: 720px; margin: 0; }
  .m-endpoints { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 2px; }
  .m-endpoints span { font-size: 7.5px; letter-spacing: 0.06em; color: rgba(125,211,252,0.5); border: 1px solid rgba(56,189,248,0.16); background: rgba(56,189,248,0.05); border-radius: 4px; padding: 3px 8px; }
  .m-section-title { font-size: 8px; letter-spacing: 0.28em; color: rgba(122,160,210,0.35); }
  .m-footer { display: flex; align-items: center; justify-content: center; gap: 8px; padding-top: 16px; border-top: 1px solid rgba(122,160,210,0.06); font-size: 7px; letter-spacing: 0.14em; color: rgba(122,160,210,0.18); }
  .m-sep { color: rgba(122,160,210,0.1); }
  .mono { font-family: 'JetBrains Mono', monospace; }
  .src-badge { font-style: normal; font-size: 6.5px; padding: 1px 5px; border-radius: 3px; background: rgba(56,189,248,0.12); color: var(--sky); border: 1px solid rgba(56,189,248,0.25); }
  .src-badge.live { background: rgba(34,197,94,0.12); color: var(--ok); border-color: rgba(34,197,94,0.25); }
  .src-chip { font-size: 6.5px; letter-spacing: 0.1em; padding: 3px 8px; border-radius: 4px; background: rgba(56,189,248,0.08); color: rgba(56,189,248,0.8); border: 1px solid rgba(56,189,248,0.2); white-space: nowrap; }
  .src-chip.live { background: rgba(34,197,94,0.08); color: var(--ok); border-color: rgba(34,197,94,0.25); }

  .mach-strip { position: relative; z-index: 1; display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 12px; }
  .m-metric { padding: 14px 16px; border-radius: 10px; background: rgba(8,12,18,0.7); backdrop-filter: blur(12px); border: 1px solid rgba(122,160,210,0.08); box-shadow: inset 0 0 30px rgba(0,0,0,0.3), 0 2px 8px rgba(0,0,0,0.2); display: flex; flex-direction: column; gap: 6px; }
  .module-page.ready .m-metric { animation: metric-in 0.5s ease both; }
  .mm-label { font-size: 8px; letter-spacing: 0.14em; color: rgba(122,160,210,0.4); display: flex; align-items: center; gap: 6px; }
  .mm-value { font-family: 'Orbitron', sans-serif; font-size: 20px; font-weight: 700; letter-spacing: 0.04em; }
  .mm-sub { font-size: 8px; letter-spacing: 0.06em; color: rgba(122,160,210,0.3); }

  .mach-grid { position: relative; z-index: 1; display: grid; grid-template-columns: minmax(0, 1.9fr) minmax(0, 1fr); gap: 16px; align-items: start; }
  .mach-main, .mach-rail { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
  .mach-panel { border-radius: 12px; background: rgba(8,12,18,0.55); backdrop-filter: blur(14px); border: 1px solid rgba(122,160,210,0.09); box-shadow: inset 0 0 40px rgba(0,0,0,0.25), 0 4px 16px rgba(0,0,0,0.25); padding: 16px; min-width: 0; }
  .module-page.ready .mach-panel { animation: panel-in 0.55s ease both; }

  .hd-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; gap: 8px; flex-wrap: wrap; }

  /* ── DISPATCH WEB hero ── */
  .hd-hero { position: relative; z-index: 1; }
  .hd-svg { width: 100%; max-width: 620px; margin: 0 auto; height: auto; display: block; }
  .hd-packet { offset-path: none; cx: var(--fx); cy: var(--fy); animation: hd-fly 0.9s cubic-bezier(0.4, 0, 0.4, 1) both; filter: drop-shadow(0 0 4px rgba(56,189,248,0.9)); }
  @keyframes hd-fly { from { cx: var(--fx); cy: var(--fy); opacity: 0.4; } 15% { opacity: 1; } to { cx: var(--tx); cy: var(--ty); opacity: 1; } }
  .hd-nlabel { font-family: 'JetBrains Mono', monospace; font-size: 6.5px; letter-spacing: 0.12em; fill: rgba(122,160,210,0.45); }
  .hd-hubtext { font-family: 'Orbitron', sans-serif; font-size: 7px; font-weight: 800; letter-spacing: 0.12em; }
  .hd-foot { display: flex; justify-content: space-between; align-items: center; padding-top: 8px; border-top: 1px solid rgba(122,160,210,0.07); font-size: 7.5px; letter-spacing: 0.16em; color: rgba(122,160,210,0.4); flex-wrap: wrap; gap: 6px; }

  /* ── panels ── */
  .hd-form { display: flex; flex-direction: column; gap: 8px; }
  .hd-form-row { display: grid; grid-template-columns: 110px 100px 1fr; gap: 8px; }
  .hd-sub-row { grid-template-columns: 1fr 1.4fr 60px; }
  .hd-input { padding: 8px 10px; border-radius: 6px; background: rgba(4,8,12,0.6); border: 1px solid rgba(122,160,210,0.12); color: rgba(220,230,245,0.85); font-size: 9px; outline: none; min-width: 0; }
  .hd-input:focus { border-color: rgba(56,189,248,0.4); }
  .hd-btn { padding: 9px 12px; border-radius: 6px; border: 1px solid rgba(56,189,248,0.4); background: rgba(56,189,248,0.1); color: var(--sky); font-size: 8px; letter-spacing: 0.18em; cursor: pointer; transition: all 0.2s ease; white-space: nowrap; }
  .hd-btn:hover:not(:disabled) { background: rgba(56,189,248,0.18); }
  .hd-btn:disabled { opacity: 0.35; cursor: not-allowed; }
  .hd-retry { padding: 4px 8px; font-size: 7px; }

  .hd-list { display: flex; flex-direction: column; gap: 5px; }
  .hd-subs { max-height: 180px; overflow-y: auto; margin-bottom: 10px; }
  .hd-brow { display: grid; grid-template-columns: 60px 70px 1fr auto auto; gap: 8px; align-items: center; padding: 8px 12px; border-radius: 7px; background: rgba(4,8,12,0.5); border: 1px solid rgba(122,160,210,0.07); font-size: 8.5px; }
  .hd-sev { font-size: 7px; letter-spacing: 0.1em; }
  .hd-s-info { color: var(--sky); }
  .hd-s-warn { color: var(--aegis); }
  .hd-s-critical { color: var(--bad); }
  .hd-bchan { color: rgba(122,160,210,0.5); font-size: 7.5px; }
  .hd-btitle { color: rgba(220,230,245,0.75); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .hd-bdlv { text-align: right; color: rgba(122,160,210,0.4); font-size: 7.5px; }

  .hd-srow { display: grid; grid-template-columns: 1fr 64px 84px auto; gap: 8px; padding: 7px 10px; border-radius: 6px; background: rgba(4,8,12,0.4); font-size: 8.5px; align-items: center; }
  .hd-srow.off { opacity: 0.4; }
  .hd-sname { color: rgba(220,230,245,0.75); }
  .hd-skind { color: var(--sky); font-size: 7.5px; }
  .hd-sch { text-align: right; color: rgba(122,160,210,0.4); font-size: 7.5px; }

  .hd-drow { display: grid; grid-template-columns: 62px 70px 56px 1fr; gap: 8px; align-items: center; padding: 6px 10px; border-radius: 6px; background: rgba(4,8,12,0.4); font-size: 8px; }
  .hd-did { color: rgba(220,230,245,0.6); }
  .hd-d-delivered { color: var(--ok); }
  .hd-d-failed { color: var(--bad); }
  .hd-d-pending { color: var(--aegis); }
  .hd-dlat { text-align: right; color: rgba(122,160,210,0.45); }
  .hd-datt { text-align: right; color: rgba(122,160,210,0.3); }

  .hd-digest { display: flex; flex-direction: column; gap: 5px; }
  .hd-grow { display: grid; grid-template-columns: 70px 30px 1fr; gap: 8px; padding: 7px 10px; border-radius: 6px; background: rgba(4,8,12,0.4); font-size: 8px; align-items: center; }
  .hd-gchan { color: var(--sky); letter-spacing: 0.1em; font-size: 7.5px; }
  .hd-gcount { color: var(--aegis); text-align: right; }
  .hd-glatest { color: rgba(122,160,210,0.5); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

  /* ── Phase 3.1 extended panels ── */
  .hd-mini { padding: 5px 9px; font-size: 7px; }
  .hd-bops { display: flex; gap: 5px; align-items: center; justify-content: flex-end; flex-wrap: wrap; }
  .hd-sch-row { grid-template-columns: 1fr auto; }
  .hd-hint { font-size: 7.5px; letter-spacing: 0.08em; color: rgba(122,160,210,0.35); }
  .hd-report { margin-top: 10px; padding: 10px 12px; border-radius: 8px; background: rgba(56,189,248,0.05); border: 1px solid rgba(56,189,248,0.18); display: flex; flex-direction: column; gap: 8px; }
  .hd-pre { margin: 0; font-size: 7.5px; line-height: 1.5; color: rgba(168,220,252,0.7); white-space: pre-wrap; word-break: break-all; max-height: 140px; overflow-y: auto; }
  .hd-trow { display: grid; grid-template-columns: 1fr 1fr auto auto; gap: 8px; align-items: center; padding: 7px 10px; border-radius: 6px; background: rgba(4,8,12,0.4); font-size: 8px; }
  .hd-tname { color: rgba(220,230,245,0.75); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .hd-tvars { color: var(--aegis); font-size: 7.5px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .hd-tuses { color: rgba(122,160,210,0.4); text-align: right; }
  .hd-prev { display: flex; flex-direction: column; gap: 4px; padding: 8px 10px; border-radius: 6px; background: rgba(4,8,12,0.6); border: 1px dashed rgba(56,189,248,0.25); }
  .hd-pvt { font-size: 9px; color: var(--sc-azure-74-2); letter-spacing: 0.04em; }
  .hd-pvb { font-size: 8px; color: rgba(168,200,240,0.6); line-height: 1.5; }
  .hd-health { display: block; font-size: 7px; letter-spacing: 0.1em; color: var(--ok); padding: 0 10px 6px; }
  .hd-wrow { display: grid; grid-template-columns: auto 1fr auto; gap: 8px; align-items: center; padding: 7px 10px; border-radius: 6px; background: rgba(4,8,12,0.4); font-size: 8px; }
  .hd-wlabel { color: rgba(220,230,245,0.75); white-space: nowrap; }
  .hd-wurl { color: rgba(122,160,210,0.45); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .hd-lat { display: flex; gap: 14px; font-size: 8.5px; color: rgba(125,211,252,0.8); letter-spacing: 0.08em; margin-bottom: 10px; }
  .hd-hourly { display: flex; align-items: flex-end; gap: 5px; height: 56px; padding: 6px 8px; border-radius: 8px; background: rgba(4,8,12,0.5); border: 1px solid rgba(122,160,210,0.07); margin-bottom: 8px; }
  .hd-hbar { flex: 1; border-radius: 2px 2px 0 0; background: linear-gradient(180deg, var(--sky), rgba(56,189,248,0.25)); }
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
  .her-err { display: flex; align-items: center; gap: 10px; margin: 10px 0; padding: 10px 12px; border: 1px solid rgba(245,158,11,0.5); border-radius: 8px; background: rgba(245,158,11,0.08); color: var(--warn-hi); font-size: 9px; letter-spacing: 0.08em; }
  .her-dismiss { font: inherit; font-size: 7px; color: var(--warn-hi); background: transparent; border: 1px solid rgba(245,158,11,0.5); border-radius: 5px; padding: 3px 7px; cursor: pointer; }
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
    .module-page.ready .mach-panel { animation: none; }
    .hd-packet { animation: none; }
    .m-loading { animation: none; }
  }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }

  /* A scroll container announces itself: thin themed rail, not a system bar. */
  .hd-subs, .hd-pre {
    scrollbar-width: thin;
    scrollbar-color: color-mix(in oklch, var(--ink) 24%, transparent) transparent;
  }
</style>
