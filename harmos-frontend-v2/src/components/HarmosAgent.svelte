<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // HarmosAgent — ASK HARMOS · the sovereign agent dock
  // ─────────────────────────────────────────────────────────────────────
  // A floating dock on every surface: visitors talk to HARMOS itself.
  // Answers come from the presenter (loopback-only) through the gateway's
  // /v1/presenter/* proxy. Speech in is transcribed on Harmos hardware;
  // speech out is synthesised by Fish Audio (D157) and says so in the footer.
  //
  // HONESTY CONTRACT (same law as PQC/zkML copy):
  //   · Header badge shows the real uplink state: LIVE / OFFLINE.
  //   · When the presenter is not reachable, the widget says so and refuses
  //     to improvise — a canned reply dressed as AI would break trust.
  //   · Footer states the knowledge source and where the voice goes.
  //
  // GATE NOTE: mounted OUTSIDE .app-shell, so the observer gatekeeper
  // never swallows its clicks — talking to HARMOS IS the demo.
  // USPTO Patent #63/915,788 · Three sovereigns. One quorum.
  // ═════════════════════════════════════════════════════════════════════
  import { AGENT_BASE } from "../lib/api";
  import { toAsrWav, toBase64 } from "../lib/voice_wav";

  interface Msg { role: "u" | "a"; text: string }

  class PresenterRefusal extends Error {
    status: number;
    constructor(status: number, message: string) {
      super(message);
      this.status = status;
    }
  }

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
  let recording = $state(false);
  let msgs = $state<Msg[]>([]);
  let status = $state<"unknown" | "live" | "offline">("unknown");
  let bodyEl = $state<HTMLElement | null>(null);
  let recorder: MediaRecorder | null = null;
  const sessionId = Array.from(crypto.getRandomValues(new Uint8Array(12)),
    (b) => b.toString(16).padStart(2, "0")).join("");

  const JSON_HEADERS = { "Content-Type": "application/json" };

  async function readReply(res: Response): Promise<Record<string, unknown>> {
    const data = (await res.json().catch(() => ({}))) as Record<string, unknown>;
    if (!res.ok) throw new PresenterRefusal(res.status, String(data.detail ?? data.error ?? ""));
    return data;
  }

  async function probe(): Promise<void> {
    try {
      const r = await fetch(`${AGENT_BASE}/v1/presenter/health`, { signal: AbortSignal.timeout(4000) });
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

  function say(text: string): void {
    msgs = [...msgs, { role: "a", text }];
    scrollDown();
  }

  function refusalText(err: unknown): string {
    if (err instanceof PresenterRefusal) {
      if (err.status === 429) return "RATE LIMITED — too many questions from this connection. Ask again in a minute.";
      if (err.status === 503) return "SOVEREIGN CORE OFFLINE — the presenter is not reachable from the gateway. I refuse to fake an answer.";
      if (err.status === 400 || err.status === 413) return `⚠ ${err.message || "the presenter refused that request"}`;
      return `⚠ CORE FAULT — ${err.message || `the gateway answered ${err.status}`} · the gateway named it; check the gateway journal.`;
    }
    return "UPLINK LOST — the gateway did not answer. Nothing here is simulated; when the presenter is reachable, this panel answers from it.";
  }

  async function speakAnswer(text: string): Promise<void> {
    try {
      const data = await readReply(await fetch(`${AGENT_BASE}/v1/presenter/speak`, {
        method: "POST", headers: JSON_HEADERS, body: JSON.stringify({ text }),
      }));
      await new Audio(`data:audio/mpeg;base64,${String(data.audio_base64)}`).play();
    } catch (err) {
      const why = err instanceof PresenterRefusal ? err.message : "the speech route did not answer";
      say(`⚠ VOICE OUT — ${why}. The answer above is the text.`);
    }
  }

  type Pending = { q: string; modality: "asked aloud" | "asked in writing"; aloud: boolean };
  let askerName = $state("");
  let awaitingName = $state<Pending | null>(null);
  const NAME_PROMPT = /may I ask your name/i;

  async function ask(q: string, modality: "asked aloud" | "asked in writing", aloud: boolean,
                     asName = "", record = true): Promise<void> {
    if (record) msgs = [...msgs, { role: "u", text: q }];
    if (status !== "live") await probe();
    if (status !== "live") {
      say("SOVEREIGN CORE OFFLINE — the presenter is not deployed on this gateway yet. I refuse to fake an answer. Check back once the operator brings it online.");
      return;
    }
    busy = true;
    try {
      const data = await readReply(await fetch(`${AGENT_BASE}/v1/presenter/ask`, {
        method: "POST",
        headers: JSON_HEADERS,
        body: JSON.stringify({ question: q, modality, persona: "harmos", session_id: sessionId, asker_name: asName || askerName }),
      }));
      const answer = String(data.answer ?? "").trim() || "…the core returned silence. Re-ask, or check presenter logs.";
      if (asName) askerName = asName;
      if (!askerName && NAME_PROMPT.test(answer)) awaitingName = { q, modality, aloud };
      else awaitingName = null;
      say(answer);
      if (aloud) await speakAnswer(answer);
    } catch (err) {
      if (err instanceof PresenterRefusal && err.status === 503) status = "offline";
      say(refusalText(err));
    } finally {
      busy = false;
      scrollDown();
    }
  }

  async function giveName(name: string): Promise<void> {
    const pending = awaitingName;
    if (!pending) return;
    awaitingName = null;
    msgs = [...msgs, { role: "u", text: name }];
    scrollDown();
    await ask(pending.q, pending.modality, pending.aloud, name, false);
  }

  function send(text?: string): void {
    const q = (text ?? input).trim();
    if (!q || busy || recording) return;
    input = "";
    if (awaitingName) { void giveName(q); return; }
    void ask(q, "asked in writing", false);
  }

  async function startVoice(): Promise<void> {
    if (busy || recording) return;
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      say("VOICE UNAVAILABLE — this browser cannot record audio here. Type your question instead.");
      return;
    }
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      say("MICROPHONE REFUSED — allow microphone access to ask aloud, or type your question.");
      return;
    }
    const parts: Blob[] = [];
    const rec = new MediaRecorder(stream);
    rec.ondataavailable = (e) => { if (e.data.size) parts.push(e.data); };
    rec.onstop = () => {
      stream.getTracks().forEach((track) => track.stop());
      void finishVoice(new Blob(parts, { type: rec.mimeType }));
    };
    recorder = rec;
    rec.start();
    recording = true;
  }

  function stopVoice(): void {
    if (!recorder) return;
    recording = false;
    recorder.stop();
    recorder = null;
  }

  async function finishVoice(blob: Blob): Promise<void> {
    busy = true;
    try {
      const wav = await toAsrWav(blob);
      const data = await readReply(await fetch(`${AGENT_BASE}/v1/presenter/transcribe`, {
        method: "POST",
        headers: JSON_HEADERS,
        body: JSON.stringify({ audio_base64: toBase64(wav) }),
      }));
      busy = false;
      const heard = String(data.text ?? "").trim();
      if (!heard) {
        say("I did not catch that. Try again, or type your question.");
        return;
      }
      if (awaitingName) { await giveName(heard); return; }
      await ask(heard, "asked aloud", true);
    } catch (err) {
      busy = false;
      say(err instanceof PresenterRefusal
        ? refusalText(err)
        : "I could not read that recording. Try again, or type your question.");
    }
  }

  function onKey(e: KeyboardEvent): void {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); }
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
  // closing the chamber releases the microphone
  $effect(() => {
    if (!open && recording) stopVoice();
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
        <button class="ha-mic" class:rec={recording} type="button" disabled={busy}
          onclick={() => (recording ? stopVoice() : void startVoice())}
          aria-label={recording ? "Stop and ask" : "Ask aloud"}>{recording ? "■" : "🎙"}</button>
        <button class="ha-send" type="button" disabled={busy || recording || !input.trim()} onclick={() => send()} aria-label="Send">➤</button>
      </div>
      <div class="ha-src mono">ANSWERS FROM PROJECT DOCS ONLY · LOCAL WEIGHTS · SPOKEN VOICE VIA AN EXTERNAL SERVICE</div>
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
  .ha-mic { width: 38px; height: 38px; flex: none; border-radius: 6px; cursor: pointer; font-size: 15px;
    border: 1px solid rgb(var(--pal-78aaff) / 0.3); background: transparent; color: rgb(var(--pal-eaf4ff));
    display: flex; align-items: center; justify-content: center; }
  .ha-mic.rec { border-color: #ff5e7e; color: #ff5e7e; }
  .ha-mic:disabled { opacity: 0.4; cursor: default; }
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
