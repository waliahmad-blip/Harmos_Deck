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

  // Ready-made questions — ten starting points covering how to USE the
  // system and where to SEE results, in plain words. The revenue split is
  // deliberately not a headline chip: it lives in Machina §23, not here.
  const CHIPS = [
    "How do I use Harmos?",
    "How do I use the Bazar?",
    "Where do I see my receipts?",
    "What is the quorum?",
    "How does escrow settle?",
    "How do I verify an AI answer?",
    "What is a herald?",
    "What does SEALED mean?",
    "Is my data sent to the cloud?",
    "What do the LIVE and SIM labels mean?",
    "What is the cryptographic moat?",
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
            } else if (payload.error) {
              // HONESTY SEAM (phase 19): the gateway now names model faults
              // in-band ("model rejected 404: …", "uplink lost"). Show the
              // name — never swap in the generic silence line over a real
              // diagnosis. Setting text here also suppresses that fallback.
              msgs[idx] = { role: "a", text: `⚠ CORE FAULT — ${payload.error} · the gateway named it; check the gateway journal.` };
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

  // ESC leaves the chamber; opening probes the core and focuses the input
  function onGlobalKey(e: KeyboardEvent): void {
    if (e.key === "Escape" && open) open = false;
  }
  $effect(() => {
    window.addEventListener("keydown", onGlobalKey);
    return () => window.removeEventListener("keydown", onGlobalKey);
  });
  $effect(() => {
    if (open && status === "unknown") void probe();
  });
  // the chamber owns the screen while open — freeze the deck behind it
  $effect(() => {
    document.body.style.overflow = open ? "hidden" : "";
    return () => { document.body.style.overflow = ""; };
  });
</script>

<!-- floating action orb — hidden while the chamber is open -->
<button class="ha-fab" data-tour="agent" class:open onclick={toggle} aria-label={open ? "Close HARMOS agent" : "Ask HARMOS"} type="button">
  H
  <span class="ha-pulse" aria-hidden="true"></span>
</button>

{#if open}
  <section class="ha-panel" aria-label="Ask HARMOS — sovereign agent">
    <div class="ha-rings" aria-hidden="true"><i></i><i></i><i></i></div>
    <div class="ha-col">
      <header class="ha-head">
        <span class="ha-orb" aria-hidden="true">H</span>
        <div class="ha-titles">
          <h3>HARMOS <b>· SOVEREIGN AI</b></h3>
          <span class="ha-sub mono">SIXTEEN MODULES · ONE WITNESS</span>
        </div>
        <span class="ha-live mono" class:live={status === "live"} class:off={status === "offline"}>
          <i></i><span class="ha-live-txt">{status === "live" ? "LOCAL MODEL · LIVE" : status === "offline" ? "CORE OFFLINE" : "PROBING…"}</span>
        </span>
        <button class="ha-close" type="button" onclick={() => (open = false)} aria-label="Close HARMOS">✕</button>
      </header>

      <div class="ha-body" bind:this={bodyEl}>
        {#if msgs.length === 0}
          <div class="ha-hello">
            <p class="ha-hello-big">I am <b>HARMOS</b>.</p>
            <p>Ask me anything — how to use any module, how the Bazar works, where your receipts and results appear. I answer in plain words, step by step.</p>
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
    </div>
  </section>
{/if}

<style>
  .ha-fab {
    position: fixed; right: 24px; bottom: 24px; z-index: 260;
    width: 56px; height: 56px; border-radius: 50%;
    background: radial-gradient(circle at 32% 28%, rgb(var(--pal-0e2233)), rgb(var(--pal-071120)));
    border: 2px solid rgb(var(--pal-00e5ff)); color: rgb(var(--pal-00e5ff));
    font-size: 22px; font-weight: 900; font-family: inherit;
    cursor: pointer; display: flex; align-items: center; justify-content: center;
    box-shadow: 0 0 24px rgb(var(--pal-00e5ff) / 0.4), inset 0 0 14px rgb(var(--pal-00e5ff) / 0.22);
    transition: transform 0.2s ease, box-shadow 0.2s ease;
  }
  .ha-fab:hover { transform: translateY(-2px); box-shadow: 0 0 32px rgb(var(--pal-00e5ff) / 0.55), inset 0 0 14px rgb(var(--pal-00e5ff) / 0.3); }
  .ha-fab.open { display: none; }
  .ha-pulse {
    position: absolute; inset: -2px; border-radius: 50%;
    border: 2px solid rgb(var(--pal-00e5ff) / 0.45); pointer-events: none;
    animation: ha-pw 2.6s ease-out infinite;
  }
  @keyframes ha-pw { 0% { transform: scale(1); opacity: 0.8; } 100% { transform: scale(1.8); opacity: 0; } }

  /* ── Fullscreen chamber — opening HARMOS is an experience, not a widget ── */
  .ha-panel {
    position: fixed; inset: 0; z-index: 400;
    width: 100%; height: 100%; height: 100dvh;
    display: flex; flex-direction: column; overflow: hidden;
    background:
      radial-gradient(1100px 560px at 18% -8%, rgb(var(--pal-00e5ff) / 0.09), transparent 60%),
      radial-gradient(900px 520px at 86% 108%, rgb(var(--pal-a855f7) / 0.10), transparent 62%),
      radial-gradient(700px 380px at 50% 50%, rgb(var(--pal-10b981) / 0.04), transparent 70%),
      rgb(var(--pal-020406));
    animation: ha-in 0.32s ease both;
  }
  @keyframes ha-in { from { opacity: 0; transform: scale(1.02); } to { opacity: 1; transform: none; } }

  .ha-rings { position: absolute; inset: 0; pointer-events: none; overflow: hidden; }
  .ha-rings i {
    position: absolute; left: 50%; top: 42%; border-radius: 50%;
    border: 1px dashed rgb(var(--pal-00e5ff) / 0.10);
    transform: translate(-50%, -50%);
    animation: ha-spin 60s linear infinite;
  }
  .ha-rings i:nth-child(1) { width: 520px; height: 520px; }
  .ha-rings i:nth-child(2) { width: 760px; height: 760px; border-color: rgb(var(--pal-a855f7) / 0.08); animation-duration: 90s; animation-direction: reverse; }
  .ha-rings i:nth-child(3) { width: 1040px; height: 1040px; border-color: rgb(var(--pal-78aaff) / 0.05); animation-duration: 130s; }
  @keyframes ha-spin { to { transform: translate(-50%, -50%) rotate(360deg); } }

  .ha-col {
    position: relative; z-index: 1;
    width: min(780px, 100%); height: 100%; margin: 0 auto;
    display: flex; flex-direction: column;
  }

  .ha-head { display: flex; align-items: center; gap: 14px; padding: 18px 20px; border-bottom: 1px solid rgb(var(--pal-78aaff) / 0.14); }
  .ha-orb {
    flex: none; width: 46px; height: 46px; border-radius: 50%;
    display: flex; align-items: center; justify-content: center;
    background: radial-gradient(circle at 32% 28%, rgb(var(--pal-0e2233)), rgb(var(--pal-071120)));
    border: 2px solid rgb(var(--pal-00e5ff)); color: rgb(var(--pal-00e5ff));
    font-size: 19px; font-weight: 900;
    box-shadow: 0 0 22px rgb(var(--pal-00e5ff) / 0.4), inset 0 0 12px rgb(var(--pal-00e5ff) / 0.22);
  }
  .ha-titles { display: flex; flex-direction: column; gap: 3px; min-width: 0; }
  .ha-head h3 { font-size: 15px; letter-spacing: 0.14em; color: rgb(var(--pal-eaf4ff)); font-weight: 800; white-space: nowrap; }
  .ha-head h3 b { color: rgb(var(--pal-00e5ff)); }
  .ha-sub { font-size: 8px; letter-spacing: 0.24em; color: rgb(var(--pal-5f7ea3)); white-space: nowrap; }
  .ha-live { margin-left: auto; display: flex; align-items: center; gap: 6px; font-size: 8.5px; letter-spacing: 0.14em; color: rgb(var(--pal-5f7ea3)); white-space: nowrap; }
  .ha-live i { width: 7px; height: 7px; border-radius: 50%; background: rgb(var(--pal-5f7ea3)); }
  .ha-live.live { color: rgb(var(--pal-22c55e)); } .ha-live.live i { background: rgb(var(--pal-22c55e)); box-shadow: 0 0 8px rgb(var(--pal-22c55e)); animation: ha-blink 2.4s infinite; }
  .ha-live.off { color: rgb(var(--pal-f59e0b)); } .ha-live.off i { background: rgb(var(--pal-f59e0b)); box-shadow: 0 0 8px rgb(var(--pal-f59e0b)); }
  @keyframes ha-blink { 50% { opacity: 0.4; } }
  .ha-close {
    flex: none; width: 38px; height: 38px; border-radius: 50%; cursor: pointer;
    border: 1px solid rgb(var(--pal-78aaff) / 0.3); background: rgb(var(--pal-0a121e) / 0.6);
    color: rgb(var(--pal-9fc6ef)); font-size: 15px;
    display: flex; align-items: center; justify-content: center;
    transition: border-color 0.15s ease, color 0.15s ease;
  }
  .ha-close:hover { border-color: rgb(var(--pal-00e5ff)); color: rgb(var(--pal-d8f6ff)); }

  .ha-body { flex: 1; padding: 22px 20px; display: flex; flex-direction: column; gap: 12px; overflow-y: auto; }
  .ha-hello { margin: auto; max-width: 520px; text-align: center; }
  .ha-hello p { font-size: 13.5px; line-height: 1.7; color: rgb(var(--pal-b8d2ee)); margin-bottom: 12px; }
  .ha-hello b { color: rgb(var(--pal-00e5ff)); }
  .ha-hello-big { font-size: 26px !important; font-weight: 800; letter-spacing: 0.04em; color: rgb(var(--pal-eaf4ff)) !important; }
  .ha-honest { font-size: 9.5px !important; letter-spacing: 0.12em; color: rgb(var(--pal-5f7ea3)) !important; }

  .ha-m { max-width: 88%; padding: 11px 14px; border-radius: 6px; font-size: 13px; line-height: 1.6; white-space: pre-wrap; }
  .ha-u { align-self: flex-end; background: rgb(var(--pal-00e5ff) / 0.1); border: 1px solid rgb(var(--pal-00e5ff) / 0.3); color: rgb(var(--pal-d8f6ff)); }
  .ha-a { align-self: flex-start; background: rgb(var(--pal-a855f7) / 0.08); border: 1px solid rgb(var(--pal-a855f7) / 0.28); color: rgb(var(--pal-e4dcff)); }
  .ha-cursor { display: inline-block; width: 7px; height: 13px; background: rgb(var(--pal-a855f7)); vertical-align: -2px; animation: ha-blink 1s infinite; }

  .ha-chips { display: flex; gap: 8px; padding: 0 20px 12px; flex-wrap: wrap; justify-content: center; }
  .ha-chip { font-size: 10px; letter-spacing: 0.06em; padding: 8px 14px; border-radius: 5px; cursor: pointer;
    border: 1px solid rgb(var(--pal-78aaff) / 0.28); color: rgb(var(--pal-9fc6ef)); background: rgb(var(--pal-0a121e) / 0.6);
    transition: border-color 0.15s ease, color 0.15s ease; }
  .ha-chip:hover:not(:disabled) { border-color: rgb(var(--pal-00e5ff)); color: rgb(var(--pal-d8f6ff)); }
  .ha-chip:disabled { opacity: 0.45; cursor: default; }

  .ha-inbar { display: flex; align-items: center; gap: 10px; padding: 14px 20px calc(14px + env(safe-area-inset-bottom, 0px)); border-top: 1px solid rgb(var(--pal-78aaff) / 0.14); }
  .ha-in { flex: 1; font-size: 13.5px; color: rgb(var(--pal-eaf4ff)); background: transparent; border: none; outline: none; min-width: 0; }
  .ha-in::placeholder { color: rgb(var(--pal-6f8fb8)); }
  .ha-send { width: 38px; height: 38px; flex: none; border-radius: 6px; border: none; cursor: pointer;
    background: linear-gradient(135deg, rgb(var(--pal-00e5ff)), rgb(var(--pal-0aa8c0))); color: rgb(var(--pal-031018)); font-weight: 900;
    display: flex; align-items: center; justify-content: center; }
  .ha-send:disabled { opacity: 0.4; cursor: default; }
  .ha-src { padding: 0 20px calc(12px + env(safe-area-inset-bottom, 0px)); font-size: 8px; letter-spacing: 0.12em; color: rgb(var(--pal-4d6a8f)); text-align: center; }

  /* observer bar occupies the foot on hand-helds — keep the orb clear of
     its VERIFY button; on narrow screens the bar is centered and tall */
  @media (max-width: 1100px) {
    .ha-fab { bottom: 92px; }
  }
  @media (max-width: 767px) {
    .ha-fab { right: 14px; bottom: 92px; width: 52px; height: 52px; }
    .ha-head { padding: 14px 14px; gap: 10px; }
    .ha-head h3 { font-size: 12px; letter-spacing: 0.1em; }
    .ha-sub { display: none; }
    .ha-live-txt { display: none; }
    .ha-orb { width: 38px; height: 38px; font-size: 16px; }
    .ha-body { padding: 18px 14px; }
    .ha-chips { padding: 0 14px 10px; }
    .ha-inbar { padding: 12px 14px calc(12px + env(safe-area-inset-bottom, 0px)); }
  }
  @media (prefers-reduced-motion: reduce) {
    .ha-pulse, .ha-cursor, .ha-live.live i, .ha-rings i { animation: none; }
    .ha-panel { animation: none; }
  }
</style>
