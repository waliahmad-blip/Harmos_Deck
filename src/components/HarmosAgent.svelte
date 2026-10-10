<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // HarmosAgent — ASK HARMOS · the sovereign agent dock
  // ─────────────────────────────────────────────────────────────────────
  // A floating dock on every surface: visitors talk to HARMOS itself.
  // Answers stream (SSE) from the gateway's /v1/agent/* endpoints, which
  // proxy the LOCAL model on Harmos-owned hardware — no cloud, ever.
  //
  // HONESTY CONTRACT (same law as PQC/zkML copy):
  //   · Header badge shows the real uplink state: LIVE / OFFLINE.
  //   · When the model is not deployed, the widget says so and refuses
  //     to improvise — a canned reply dressed as AI would break trust.
  //   · Footer states the knowledge source: project docs via RAG.
  //
  // GATE NOTE: mounted OUTSIDE .app-shell, so the observer gatekeeper
  // never swallows its clicks — talking to HARMOS IS the demo.
  // USPTO Patent #63/915,788 · Three sovereigns. One quorum.
  // ═════════════════════════════════════════════════════════════════════
  import { AGENT_BASE } from "../lib/api";

  interface Msg { role: "u" | "a"; text: string }

  const CHIPS = [
    "What is the quorum?",
    "Explain 70 / 20 / 10",
    "How does escrow settle?",
    "Is my data sent to the cloud?",
  ];

  let open = $state(false);
  let input = $state("");
  let busy = $state(false);
  let msgs = $state<Msg[]>([]);
  let status = $state<"unknown" | "live" | "offline">("unknown");
  let bodyEl = $state<HTMLElement | null>(null);

  async function probe(): Promise<void> {
    try {
      const r = await fetch(`${AGENT_BASE}/v1/agent/health`, { signal: AbortSignal.timeout(4000) });
      status = r.ok ? "live" : "offline";
    } catch {
      status = "offline";
    }
  }

  function toggle(): void {
    open = !open;
    if (open && status === "unknown") void probe();
  }

  function scrollDown(): void {
    requestAnimationFrame(() => { if (bodyEl) bodyEl.scrollTop = bodyEl.scrollHeight; });
  }

  async function send(text?: string): Promise<void> {
    const q = (text ?? input).trim();
    if (!q || busy) return;
    input = "";
    if (status !== "live") await probe();
    msgs = [...msgs, { role: "u", text: q }];
    scrollDown();
    if (status !== "live") {
      msgs = [...msgs, { role: "a", text: "SOVEREIGN CORE OFFLINE — the local model is not deployed on this gateway yet. I refuse to fake an answer. Check back once the operator brings the weights online." }];
      scrollDown();
      return;
    }
    busy = true;
    msgs = [...msgs, { role: "a", text: "" }];
    const idx = msgs.length - 1;
    scrollDown();
    try {
      const history = msgs.slice(0, idx).slice(-8).map((m) => ({
        role: m.role === "u" ? "user" : "assistant",
        content: m.text,
      }));
      const res = await fetch(`${AGENT_BASE}/v1/agent/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: q, history }),
      });
      if (!res.ok || !res.body) throw new Error(`agent ${res.status}`);
      const reader = res.body.getReader();
      const dec = new TextDecoder();
      let buf = "";
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        buf += dec.decode(value, { stream: true });
        const lines = buf.split("\n");
        buf = lines.pop() ?? "";
        for (const ln of lines) {
          const t = ln.trim();
          if (!t.startsWith("data:")) continue;
          try {
            const payload = JSON.parse(t.slice(5));
            if (payload.delta) {
              msgs[idx] = { role: "a", text: msgs[idx].text + payload.delta };
              scrollDown();
            }
          } catch { /* partial JSON line — next chunk completes it */ }
        }
      }
      if (!msgs[idx].text) msgs[idx] = { role: "a", text: "…the core returned silence. Re-ask, or check gateway logs." };
    } catch {
      status = "offline";
      msgs[idx] = { role: "a", text: "UPLINK LOST — the gateway did not answer. Nothing here is simulated; when the local model is reachable, this panel streams from it live." };
    } finally {
      busy = false;
      scrollDown();
    }
  }

  function onKey(e: KeyboardEvent): void {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); void send(); }
  }
</script>

<!-- floating action orb -->
<button class="ha-fab" class:open onclick={toggle} aria-label={open ? "Close HARMOS agent" : "Ask HARMOS"} type="button">
  {#if open}✕{:else}H{/if}
  <span class="ha-pulse" aria-hidden="true"></span>
</button>

{#if open}
  <section class="ha-panel" aria-label="Ask HARMOS — sovereign agent">
    <header class="ha-head">
      <h3>HARMOS <b>· SOVEREIGN AI</b></h3>
      <span class="ha-live mono" class:live={status === "live"} class:off={status === "offline"}>
        <i></i>{status === "live" ? "LOCAL MODEL · LIVE" : status === "offline" ? "CORE OFFLINE" : "PROBING…"}
      </span>
    </header>

    <div class="ha-body" bind:this={bodyEl}>
      {#if msgs.length === 0}
        <div class="ha-hello">
          <p>I am <b>HARMOS</b>. Ask me anything about this system — the thirteen modules, the quorum, the 70 / 20 / 10 split, the ledger.</p>
          <p class="ha-honest mono">I answer from project docs via retrieval, on weights that never leave Harmos hardware. When I don't know, I say so.</p>
        </div>
      {/if}
      {#each msgs as m}
        <div class="ha-m {m.role === 'u' ? 'ha-u' : 'ha-a'}">{m.text}{#if busy && m.role === 'a' && m === msgs[msgs.length-1]}<span class="ha-cursor"></span>{/if}</div>
      {/each}
    </div>

    <div class="ha-chips">
      {#each CHIPS as c}
        <button class="ha-chip mono" type="button" disabled={busy} onclick={() => void send(c)}>{c}</button>
      {/each}
    </div>

    <div class="ha-inbar">
      <input class="ha-in mono" bind:value={input} onkeydown={onKey}
        placeholder="ask HARMOS anything…" aria-label="Message HARMOS" />
      <button class="ha-send" type="button" disabled={busy || !input.trim()} onclick={() => void send()} aria-label="Send">➤</button>
    </div>
    <div class="ha-src mono">ANSWERS FROM PROJECT DOCS ONLY · NO CLOUD · LOCAL WEIGHTS</div>
  </section>
{/if}

<style>
  .ha-fab {
    position: fixed; right: 24px; bottom: 24px; z-index: 260;
    width: 56px; height: 56px; border-radius: 50%;
    background: radial-gradient(circle at 32% 28%, #0e2233, #071120);
    border: 2px solid #00e5ff; color: #00e5ff;
    font-size: 22px; font-weight: 900; font-family: inherit;
    cursor: pointer; display: flex; align-items: center; justify-content: center;
    box-shadow: 0 0 24px rgba(0,229,255,0.4), inset 0 0 14px rgba(0,229,255,0.22);
    transition: transform 0.2s ease, box-shadow 0.2s ease;
  }
  .ha-fab:hover { transform: translateY(-2px); box-shadow: 0 0 32px rgba(0,229,255,0.55), inset 0 0 14px rgba(0,229,255,0.3); }
  .ha-fab.open { border-color: #a855f7; color: #a855f7; box-shadow: 0 0 24px rgba(168,85,247,0.4); }
  .ha-pulse {
    position: absolute; inset: -2px; border-radius: 50%;
    border: 2px solid rgba(0,229,255,0.45); pointer-events: none;
    animation: ha-pw 2.6s ease-out infinite;
  }
  .ha-fab.open .ha-pulse { display: none; }
  @keyframes ha-pw { 0% { transform: scale(1); opacity: 0.8; } 100% { transform: scale(1.8); opacity: 0; } }

  .ha-panel {
    position: fixed; right: 24px; bottom: 94px; z-index: 260;
    width: 392px; max-width: calc(100vw - 24px); height: 560px; max-height: calc(100vh - 130px);
    display: flex; flex-direction: column; overflow: hidden;
    border: 1px solid rgba(120,170,255,0.18); border-radius: 8px;
    background: rgba(7,11,20,0.96); backdrop-filter: blur(10px);
    box-shadow: 0 18px 60px rgba(0,0,0,0.6), 0 0 30px rgba(0,229,255,0.06);
    animation: ha-in 0.28s ease both;
  }
  @keyframes ha-in { from { opacity: 0; transform: translateY(14px) scale(0.98); } to { opacity: 1; transform: none; } }

  .ha-head { display: flex; align-items: center; gap: 10px; padding: 13px 16px; border-bottom: 1px solid rgba(120,170,255,0.14); }
  .ha-head h3 { font-size: 13px; letter-spacing: 0.12em; color: #eaf4ff; font-weight: 800; }
  .ha-head h3 b { color: #00e5ff; }
  .ha-live { margin-left: auto; display: flex; align-items: center; gap: 6px; font-size: 8.5px; letter-spacing: 0.14em; color: #5f7ea3; }
  .ha-live i { width: 7px; height: 7px; border-radius: 50%; background: #5f7ea3; }
  .ha-live.live { color: #22c55e; } .ha-live.live i { background: #22c55e; box-shadow: 0 0 8px #22c55e; animation: ha-blink 2.4s infinite; }
  .ha-live.off { color: #f59e0b; } .ha-live.off i { background: #f59e0b; box-shadow: 0 0 8px #f59e0b; }
  @keyframes ha-blink { 50% { opacity: 0.4; } }

  .ha-body { flex: 1; padding: 16px; display: flex; flex-direction: column; gap: 12px; overflow-y: auto; }
  .ha-hello p { font-size: 12.5px; line-height: 1.6; color: #b8d2ee; margin-bottom: 10px; }
  .ha-hello b { color: #00e5ff; }
  .ha-honest { font-size: 9px !important; letter-spacing: 0.1em; color: #5f7ea3 !important; }

  .ha-m { max-width: 88%; padding: 10px 13px; border-radius: 6px; font-size: 12.5px; line-height: 1.55; white-space: pre-wrap; }
  .ha-u { align-self: flex-end; background: rgba(0,229,255,0.1); border: 1px solid rgba(0,229,255,0.3); color: #d8f6ff; }
  .ha-a { align-self: flex-start; background: rgba(168,85,247,0.08); border: 1px solid rgba(168,85,247,0.28); color: #e4dcff; }
  .ha-cursor { display: inline-block; width: 7px; height: 13px; background: #a855f7; vertical-align: -2px; animation: ha-blink 1s infinite; }

  .ha-chips { display: flex; gap: 8px; padding: 0 16px 12px; flex-wrap: wrap; }
  .ha-chip { font-size: 9.5px; letter-spacing: 0.06em; padding: 6px 11px; border-radius: 4px; cursor: pointer;
    border: 1px solid rgba(120,170,255,0.28); color: #9fc6ef; background: rgba(10,18,30,0.6);
    transition: border-color 0.15s ease, color 0.15s ease; }
  .ha-chip:hover:not(:disabled) { border-color: #00e5ff; color: #d8f6ff; }
  .ha-chip:disabled { opacity: 0.45; cursor: default; }

  .ha-inbar { display: flex; align-items: center; gap: 10px; padding: 12px 16px; border-top: 1px solid rgba(120,170,255,0.14); }
  .ha-in { flex: 1; font-size: 12px; color: #eaf4ff; background: transparent; border: none; outline: none; }
  .ha-in::placeholder { color: #6f8fb8; }
  .ha-send { width: 34px; height: 34px; border-radius: 5px; border: none; cursor: pointer;
    background: linear-gradient(135deg, #00e5ff, #0aa8c0); color: #031018; font-weight: 900;
    display: flex; align-items: center; justify-content: center; }
  .ha-send:disabled { opacity: 0.4; cursor: default; }
  .ha-src { padding: 0 16px 10px; font-size: 8px; letter-spacing: 0.12em; color: #4d6a8f; }

  @media (max-width: 767px) {
    .ha-fab { right: 14px; bottom: 14px; width: 52px; height: 52px; }
    .ha-panel { right: 12px; bottom: 78px; height: min(520px, calc(100vh - 110px)); }
  }
  @media (prefers-reduced-motion: reduce) {
    .ha-pulse, .ha-cursor, .ha-live.live i { animation: none; }
    .ha-panel { animation: none; }
  }
</style>
