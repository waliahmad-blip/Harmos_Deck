<script lang="ts">
  import { toSpeechText } from "../lib/speechText.js";
  // ═════════════════════════════════════════════════════════════════════
  // HarmosAgent — ASK Harmos · the sovereign agent dock
  // ─────────────────────────────────────────────────────────────────────
  // A floating dock on every surface: visitors talk to Harmos itself.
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
  // never swallows its clicks — talking to Harmos IS the demo.
  // USPTO Patent #63/915,788 · Three sovereigns. One quorum.
  // ═════════════════════════════════════════════════════════════════════
  import { AGENT_BASE } from "../lib/api";
  import { claimScreen, overlays } from "../lib/overlay.svelte";
  import { untrack } from "svelte";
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
    "How do I export a receipt for an audit or customs?",
    "Where do I see my receipts?",
    "How does the 2-of-3 approval quorum work?",
    "How do escrow payments settle and release?",
    "How do I verify an agent's action or output?",
    "What does Herald broadcast?",
    "What does SEALED mean?",
    "Is my data sent to the cloud?",
    "What do the LIVE and OFFLINE labels mean?",
    "Why does Harmos use post-quantum cryptography?",
    "Explain Harmos in one minute",
    "How do I independently verify a receipt?",
    "How does Harmos track physical shipments?",
    "What do Aegis and Noorix do?",
    "What happens if an agent disputes a transaction?",
    "How does the Bazar marketplace work?",
    "What does the proof panel show?",
    "How do I start my first verified action?",
  ];

  let open = $state(false);
  let voiceOn = $state(false);
  let voiceConsent = $state(readVoiceConsent());
  function readVoiceConsent(): boolean { try { return localStorage.getItem("harmos.voice.consent") === "1"; } catch { return false; } }
  function acceptVoice(): void { voiceConsent = true; voiceOn = true; try { localStorage.setItem("harmos.voice.consent", "1"); } catch { /* private */ } }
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

  // Citation markers like [1] are developer references; visitors never see them.
  // Answers reach the visitor as plain paragraphs: no markdown signs, no developer references.
  const visible = (s: string): string => s
    .replace(/\s*\[[^\]\n]{1,40}\]/g, "")
    .replace(/\s*\(\s*\)/g, "")
    .replace(/\*\*|__|`/g, "")
    .replace(/^\s*#{1,6}\s*/gm, "")
    .replace(/^\s*[-*•]\s+/gm, "")
    .replace(/\*/g, "");
  const paragraphs = (s: string): string[] => visible(s).split(/\n\s*\n/).map((p) => p.replace(/\s*\n\s*/g, " ").trim()).filter((p) => p.length > 0);
  const words = (s: string): string[] => s.split(/(\s+)/).filter((w) => w.length > 0);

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
      if (err.status === 429) return "RATE LIMITED: too many questions from this connection. Ask again in a minute.";
      if (err.status === 503) return "SOVEREIGN CORE OFFLINE: the presenter is not reachable from the gateway. I refuse to fake an answer.";
      if (err.status === 400 || err.status === 413) return "That request could not be completed. Please try again in a moment.";
      return "Something went wrong while I was preparing that answer. Please ask again.";
    }
    return "UPLINK LOST — the gateway did not answer. Nothing here is fabricated; when the presenter is reachable, this panel answers from it.";
  }

  // The speech is prepared before the text is shown, so words and voice start together.
  async function prepareSpeech(text: string): Promise<HTMLAudioElement | null> {
    try {
      const data = await readReply(await fetch(`${AGENT_BASE}/v1/presenter/speak`, {
        method: "POST", headers: JSON_HEADERS, body: JSON.stringify({ text: toSpeechText(text) }),
      }));
      const fmt = String(data.format ?? "mp3").toLowerCase();
      const mime = fmt === "wav" ? "audio/wav" : fmt === "ogg" ? "audio/ogg" : fmt === "flac" ? "audio/flac" : fmt === "aac" ? "audio/aac" : fmt === "webm" ? "audio/webm" : "audio/mpeg";
      const audio = new Audio(`data:${mime};base64,${String(data.audio_base64)}`);
      await new Promise<void>((resolve, reject) => {
        audio.oncanplaythrough = () => resolve();
        audio.onerror = () => reject(new Error("audio"));
        setTimeout(() => resolve(), 8000);
      });
      return audio;
    } catch {
      return null;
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
      say("SOVEREIGN CORE OFFLINE: the presenter is not reachable from this gateway. I refuse to fake an answer.");
      return;
    }
    busy = true;
    msgs = [...msgs, { role: "a", text: "" }];
    const idx = msgs.length - 1;
    scrollDown();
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
      const speech = voiceOn && voiceConsent ? await prepareSpeech(answer) : null;
      msgs[idx] = { role: "a", text: answer };
      if (speech) void speech.play().catch(() => undefined);
      else if (voiceOn && voiceConsent) say("Spoken answers are not available right now. The answer above is the text.");
    } catch (err) {
      if (err instanceof PresenterRefusal && err.status === 503) status = "offline";
      msgs[idx] = { role: "a", text: refusalText(err) };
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
    void ask(q, "asked in writing", true);
  }

  // Listening reads the microphone level. Speech starts the clock; three seconds of quiet after it sends the question.
  const SPEECH_LEVEL = 0.012;
  const PAUSE_MS = 3000;
  const NOTHING_MS = 8000;
  const LISTEN_MAX_MS = 45000;
  let level = $state(0);
  let bars = $state<number[]>(Array(20).fill(0));
  let meterRaf = 0;
  let audioCtx: AudioContext | null = null;
  let analyser: AnalyserNode | null = null;
  let discardRecording = false;
  let heardSpeech = false;
  let lastSpeechAt = 0;
  let listenStartedAt = 0;

  function stopMeter(): void {
    cancelAnimationFrame(meterRaf);
    void audioCtx?.close();
    audioCtx = null;
    analyser = null;
    level = 0;
    bars = Array(20).fill(0);
  }

  function runMeter(): void {
    if (!analyser) return;
    const td = new Float32Array(analyser.fftSize);
    const fd = new Uint8Array(analyser.frequencyBinCount);
    const tick = () => {
      if (!analyser) return;
      analyser.getFloatTimeDomainData(td);
      let sum = 0;
      for (const v of td) sum += v * v;
      const rms = Math.sqrt(sum / td.length);
      const now = performance.now();
      if (rms > SPEECH_LEVEL) { heardSpeech = true; lastSpeechAt = now; }
      level = Math.min(1, rms * 5);
      analyser.getByteFrequencyData(fd);
      bars = Array.from({ length: 20 }, (_, i) => fd[Math.floor((i / 20) * fd.length * 0.4)] / 255);
      if (heardSpeech && now - lastSpeechAt > PAUSE_MS) { stopVoice(); return; }
      if (!heardSpeech && now - listenStartedAt > NOTHING_MS) {
        discardRecording = true;
        stopVoice();
        say("I did not hear anything. Tap the mic and try again, or type your question.");
        return;
      }
      if (now - listenStartedAt > LISTEN_MAX_MS) { stopVoice(); return; }
      meterRaf = requestAnimationFrame(tick);
    };
    meterRaf = requestAnimationFrame(tick);
  }

  async function startVoice(): Promise<void> {
    if (busy || recording) return;
    if (!voiceConsent) { say("Voice requires your consent. Press ENABLE VOICE — microphone audio is transcribed on Harmos hardware and never retained; spoken answers are synthesised by Fish Audio."); return; }
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      say("Voice needs a secure connection. Open Harmos from this computer, or use the secure address, then try the mic again. You can type your question meanwhile.");
      return;
    }
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      say("MICROPHONE REFUSED: allow microphone access to ask aloud, or type your question.");
      return;
    }
    const parts: Blob[] = [];
    const rec = new MediaRecorder(stream);
    rec.ondataavailable = (e) => { if (e.data.size) parts.push(e.data); };
    rec.onstop = () => {
      stream.getTracks().forEach((track) => track.stop());
      if (discardRecording) { discardRecording = false; return; }
      void finishVoice(new Blob(parts, { type: rec.mimeType }));
    };
    audioCtx = new AudioContext();
    analyser = audioCtx.createAnalyser();
    analyser.fftSize = 1024;
    analyser.smoothingTimeConstant = 0.55;
    audioCtx.createMediaStreamSource(stream).connect(analyser);
    heardSpeech = false;
    listenStartedAt = performance.now();
    lastSpeechAt = listenStartedAt;
    recorder = rec;
    rec.start();
    recording = true;
    runMeter();
  }

  function stopVoice(): void {
    if (!recorder) return;
    recording = false;
    stopMeter();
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

  // Six slots in a formation. Each shows a question for 4–5 seconds, fades it out, then fades in another.
  const GHOST_SLOTS = 6;
  let ghostText = $state<(string | null)[]>(Array(GHOST_SLOTS).fill(null));
  let ghostPhase = $state<("in" | "out")[]>(Array(GHOST_SLOTS).fill("in"));
  let ghostTimers: ReturnType<typeof setTimeout>[] = [];
  const ghostJitter = (i: number) => ({ x: ((i * 37) % 7 - 3) * 2, y: ((i * 53) % 5 - 2) * 2 });

  function ghostLater(fn: () => void, ms: number): void {
    ghostTimers.push(setTimeout(fn, ms));
  }

  function showGhost(slot: number): void {
    if (!open) return;
    const shown = new Set(ghostText.filter((x): x is string => x !== null));
    const free = CHIPS.filter((c) => !shown.has(c));
    const pool = free.length ? free : CHIPS;
    ghostText[slot] = pool[Math.floor(Math.random() * pool.length)];
    ghostPhase[slot] = "in";
    ghostLater(() => {
      ghostPhase[slot] = "out";
      ghostLater(() => {
        ghostText[slot] = null;
        ghostLater(() => showGhost(slot), 700 + Math.random() * 900);
      }, 900);
    }, 4000 + Math.random() * 1000);
  }

  $effect(() => {
    if (!open) return;
    untrack(() => {
      for (let i = 0; i < GHOST_SLOTS; i++) ghostLater(() => showGhost(i), 300 + i * 420);
    });
    return () => {
      ghostTimers.forEach(clearTimeout);
      ghostTimers = [];
      ghostText = Array(GHOST_SLOTS).fill(null);
      ghostPhase = Array(GHOST_SLOTS).fill("in");
    };
  });

  // Keep the newest words in view as each reply arrives.
  $effect(() => {
    msgs.map((m) => m.text).join("\u0001");
    if (open) scrollDown();
  });

  // ESC leaves the chamber; opening probes the core and focuses the input
  function onGlobalKey(e: KeyboardEvent): void {
    if (e.key === "Escape" && open) open = false;
    if (e.key === "Enter" && recording) { e.preventDefault(); stopVoice(); }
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
    if (!open) return;
    return claimScreen();
  });
</script>

<!-- floating action orb — hidden while the chamber is open -->
<button class="ha-fab" data-tour="agent" class:open class:stowed={overlays.depth > 0 && !open} onclick={toggle} aria-label={open ? "Close Harmos agent" : "Ask Harmos"} type="button">
  H
  <span class="ha-pulse" aria-hidden="true"></span>
</button>

{#if open}
  <section class="ha-panel" aria-label="Ask Harmos — sovereign agent">
    <div class="ha-rings" aria-hidden="true"><i></i><i></i><i></i></div>
    <div class="ha-col">
      <header class="ha-head">
        <span class="ha-orb" class:listening={recording} style="--lvl:{level.toFixed(3)}" aria-hidden="true">H</span>
        <div class="ha-titles">
          <h3>Harmos <b>· SOVEREIGN AI</b></h3>
          <span class="ha-sub mono">EIGHTEEN PLANES · ONE WITNESS</span>
        </div>
        <span class="ha-live mono" class:live={status === "live"} class:off={status === "offline"}>
          <i></i><span class="ha-live-txt">{status === "live" ? "PRESENTER · LIVE" : status === "offline" ? "CORE OFFLINE" : "PROBING…"}</span>
        </span>
        {#if !voiceConsent}<p class="ha-consent mono">Enabling voice consents to: microphone audio transcribed on Harmos hardware (never retained) and spoken answers synthesised by Fish Audio.</p>{/if}
        <button class="ha-voice-toggle mono" class:off={!voiceOn} type="button" aria-pressed={voiceOn}
          onclick={() => (voiceConsent ? (voiceOn = !voiceOn) : acceptVoice())} aria-label={voiceConsent ? (voiceOn ? "Turn Harmos voice off" : "Turn Harmos voice on") : "Enable Harmos voice"}>
          <span class="ha-voice-orb" aria-hidden="true"><i></i><i></i><i></i></span>
          <span>{voiceConsent ? (voiceOn ? "VOICE ON" : "VOICE OFF") : "ENABLE VOICE"}</span>
        </button>
        <button class="ha-close" type="button" onclick={() => (open = false)} aria-label="Close Harmos">✕</button>
      </header>

      <div class="ha-body" bind:this={bodyEl}>
        {#if msgs.length === 0}
          <div class="ha-hello">
            <p class="ha-hello-big">I am <b>Harmos</b>.</p>
            <p>Ask me anything — how to use any module, how the Bazar works, where your receipts and results appear. I answer in plain words, step by step.</p>
            <p class="ha-honest mono">I answer from project docs via retrieval, on weights that never leave Harmos hardware. When I don't know, I say so.</p>
          </div>
        {/if}
        {#each msgs as m}
          <div class="ha-m {m.role === 'u' ? 'ha-u' : 'ha-a'}">{#if m.role === 'a' && m.text === '' && busy}<span class="ha-think" aria-live="polite"><i style="--i:0"></i><i style="--i:1"></i><i style="--i:2"></i><span class="ha-think-txt">Harmos is thinking</span></span>{:else if m.role === 'a'}{#each paragraphs(m.text) as para, pi}<p class="ha-p">{#each words(para) as w, i}{#if /\s/.test(w)}{w}{:else}<span class="ha-w" style="--i:{Math.min(pi * 14 + i, 70)}">{w}</span>{/if}{/each}</p>{/each}{:else}{m.text}{/if}{#if busy && m.role === 'a' && m === msgs[msgs.length-1] && m.text !== ''}<span class="ha-cursor"></span>{/if}</div>
        {/each}
      </div>

      <div class="ha-ghosts" aria-label="Suggested questions">
        {#each ghostText as q, i (i)}
          {#if q}
            <button class="ha-ghost mono {ghostPhase[i]}" type="button" disabled={busy}
              style="--jx:{ghostJitter(i).x}px; --jy:{ghostJitter(i).y}px" onclick={() => send(q)}>{q}</button>
          {:else}
            <span class="ha-ghost-slot" aria-hidden="true"></span>
          {/if}
        {/each}
      </div>

      <div class="ha-inbar">
        {#if recording}
          <div class="ha-wave" role="status" aria-label="Listening">{#each bars as b}<i style="--h:{Math.max(0.08, b)}"></i>{/each}</div>
        {:else}
          <input class="ha-in mono" bind:value={input} onkeydown={onKey}
            placeholder="ask Harmos anything…" aria-label="Message Harmos" />
        {/if}
        <button class="ha-mic" class:rec={recording} type="button" disabled={busy} style="--lvl:{level.toFixed(3)}"
          onclick={() => (recording ? stopVoice() : void startVoice())}
          aria-label={recording ? "Send what I said" : "Ask aloud"}>
          <span class="ha-ring r1"></span><span class="ha-ring r2"></span>
          <span class="ha-orb-core" aria-hidden="true">{#if recording}<b class="ha-stop"></b>{:else}<i></i><i></i><i></i><i></i>{/if}</span>
        </button>
        <button class="ha-send" type="button" disabled={busy || recording || !input.trim()} onclick={() => send()} aria-label="Send">➤</button>
      </div>
      <div class="ha-src mono">ANSWERS FROM PROJECT DOCS ONLY · LOCAL WEIGHTS · SPOKEN VOICE VIA AN EXTERNAL SERVICE</div>
    </div>
  </section>
{/if}

<style>
  .ha-fab {
    position: fixed; right: 24px; bottom: 24px; z-index: 9999;
    width: 56px; height: 56px; border-radius: 50%;
    background: radial-gradient(circle at 32% 28%, rgb(var(--pal-0e2233)), rgb(var(--pal-071120)));
    border: 2px solid rgb(var(--pal-00e5ff)); color: rgb(var(--pal-00e5ff));
    font-size: 22px; font-weight: 900; font-family: inherit;
    cursor: pointer; display: flex; align-items: center; justify-content: center;
    box-shadow: 0 0 24px rgb(var(--pal-00e5ff) / 0.4), inset 0 0 14px rgb(var(--pal-00e5ff) / 0.22);
    transition: transform 0.2s ease, box-shadow 0.2s ease, opacity 0.2s ease;
  }
  .ha-fab:hover { transform: translateY(-2px); box-shadow: 0 0 32px rgb(var(--pal-00e5ff) / 0.55), inset 0 0 14px rgb(var(--pal-00e5ff) / 0.3); }
  .ha-fab.open { display: none; }
  .ha-fab.stowed { opacity: 0; pointer-events: none; transform: scale(0.72) translateY(10px); }
  .ha-fab:focus-visible { outline: 2px solid rgb(var(--pal-00e5ff)); outline-offset: 3px; }
  @media (prefers-reduced-motion: reduce) {
    .ha-fab { transition-duration: 0.001ms; }
    .ha-fab.stowed { transform: none; }
  }
  .ha-pulse {
    position: absolute; inset: -2px; border-radius: 50%;
    border: 2px solid rgb(var(--pal-00e5ff) / 0.45); pointer-events: none;
    animation: ha-pw 2.6s ease-out infinite;
  }
  @keyframes ha-pw { 0% { transform: scale(1); opacity: 0.8; } 100% { transform: scale(1.8); opacity: 0; } }

  /* ── Fullscreen chamber — opening Harmos is an experience, not a widget ── */
  .ha-panel {
    position: fixed; inset: 0; z-index: 9998;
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
    width: 100%; height: 100%; margin: 0 auto;
    display: flex; flex-direction: column;
  }

  .ha-head { display: flex; align-items: center; gap: 14px; padding: 18px 28px; border-bottom: 1px solid rgb(var(--pal-78aaff) / 0.14); }
  .ha-voice-toggle { display: inline-flex; align-items: center; gap: 9px; padding: 7px 14px 7px 8px; border-radius: 999px; cursor: pointer;
    font-size: 10px; letter-spacing: 0.14em; color: rgb(var(--pal-e6edf4)); background: rgb(var(--pal-0b1119) / 0.7);
    border: 1px solid rgb(var(--pal-00e5ff) / 0.4); box-shadow: 0 0 18px rgb(var(--pal-00e5ff) / 0.18); transition: box-shadow 0.3s ease, border-color 0.3s ease; }
  .ha-voice-toggle.off { border-color: rgb(var(--pal-7aa0d2) / 0.25); box-shadow: none; color: rgb(var(--pal-7aa0d2)); }
  .ha-voice-orb { position: relative; width: 22px; height: 22px; border-radius: 50%; display: flex; align-items: center; justify-content: center; gap: 2px;
    background: conic-gradient(from 0deg, rgb(var(--pal-00e5ff)), rgb(var(--pal-a855f7)), rgb(var(--pal-f59e0b)), rgb(var(--pal-00e5ff))); animation: ha-spin 6s linear infinite; }
  .ha-voice-orb i { width: 2px; height: 10px; border-radius: 2px; background: rgb(var(--pal-020406)); animation: ha-bar 1s ease-in-out infinite; }
  .ha-voice-orb i:nth-child(2) { animation-delay: 0.2s; } .ha-voice-orb i:nth-child(3) { animation-delay: 0.4s; }
  .ha-voice-toggle.off .ha-voice-orb { animation-play-state: paused; filter: grayscale(1); opacity: 0.6; }
  .ha-voice-toggle.off .ha-voice-orb i { animation: none; height: 3px; }
  @keyframes ha-spin { to { transform: rotate(360deg); } }
  @keyframes ha-bar { 0%, 100% { height: 4px; } 50% { height: 13px; } }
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

  .ha-body { flex: 1; min-height: 0; padding: 26px 28px; display: flex; flex-direction: column; gap: 14px; overflow-y: auto; scroll-behavior: smooth; }
  .ha-body > * { width: 100%; max-width: 1040px; margin-left: auto; margin-right: auto; }
  .ha-hello { margin: auto; max-width: 520px; text-align: center; }
  .ha-hello p { font-size: 13.5px; line-height: 1.7; color: rgb(var(--pal-b8d2ee)); margin-bottom: 12px; }
  .ha-hello b { color: rgb(var(--pal-00e5ff)); }
  .ha-hello-big { font-size: 26px !important; font-weight: 800; letter-spacing: 0.04em; color: rgb(var(--pal-eaf4ff)) !important; }
  .ha-honest { font-size: 9.5px !important; letter-spacing: 0.12em; color: rgb(var(--pal-5f7ea3)) !important; }

  .ha-m { max-width: 88%; padding: 11px 14px; border-radius: 6px; font-size: 13px; line-height: 1.6; white-space: pre-wrap; }
  .ha-u { align-self: flex-end; background: rgb(var(--pal-00e5ff) / 0.1); border: 1px solid rgb(var(--pal-00e5ff) / 0.3); color: rgb(var(--pal-d8f6ff)); }
  .ha-a { align-self: flex-start; background: rgb(var(--pal-a855f7) / 0.08); border: 1px solid rgb(var(--pal-a855f7) / 0.28); color: rgb(var(--pal-e4dcff)); }
  .ha-cursor { display: inline-block; width: 7px; height: 13px; background: rgb(var(--pal-a855f7)); vertical-align: -2px; animation: ha-blink 1s infinite; }

  .ha-ghosts { flex: none; height: 176px; width: 100%; max-width: 1100px; margin: 0 auto; box-sizing: border-box;
    padding: 6px 28px 10px; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); grid-template-rows: 1fr 1fr; gap: 14px 24px; }
  .ha-ghost, .ha-ghost-slot { justify-self: center; align-self: center; }
  .ha-ghost { max-width: 100%; padding: 10px 18px; border-radius: 999px; cursor: pointer; font-size: 12px; line-height: 1.35; letter-spacing: 0.04em; text-align: center;
    color: rgb(var(--pal-e6edf4) / 0.92);
    background: linear-gradient(135deg, rgb(var(--pal-00e5ff) / 0.08), rgb(var(--pal-a855f7) / 0.07)), rgb(var(--pal-0a121e) / 0.55);
    border: 1px solid rgb(var(--pal-00e5ff) / 0.22); box-shadow: 0 0 22px rgb(var(--pal-00e5ff) / 0.08); backdrop-filter: blur(6px);
    transform: translate(var(--jx), var(--jy)); transition: border-color 0.25s ease, box-shadow 0.25s ease; }
  .ha-ghost:hover:not(:disabled) { border-color: rgb(var(--pal-00e5ff) / 0.7); color: rgb(var(--pal-d8f6ff)); box-shadow: 0 0 26px rgb(var(--pal-00e5ff) / 0.25); }
  .ha-ghost:disabled { opacity: 0.45; cursor: default; }
  .ha-ghost.in { animation: ghost-in 1s cubic-bezier(0.2, 0.7, 0.2, 1) both; }
  .ha-ghost.out { animation: ghost-out 0.9s ease both; pointer-events: none; }
  .ha-ghost-slot { width: 1px; height: 1px; }
  @keyframes ghost-in {
    0% { opacity: 0; filter: blur(12px); transform: translate(var(--jx), calc(var(--jy) + 14px)) scale(0.96); letter-spacing: 0.2em; }
    60% { opacity: 0.85; filter: blur(2px); }
    100% { opacity: 1; filter: blur(0); transform: translate(var(--jx), var(--jy)); letter-spacing: 0.04em; }
  }
  @keyframes ghost-out { to { opacity: 0; filter: blur(10px); transform: translate(var(--jx), calc(var(--jy) - 12px)) scale(1.03); } }

  .ha-inbar { display: flex; align-items: center; gap: 10px; padding: 14px 20px calc(14px + env(safe-area-inset-bottom, 0px)); border-top: 1px solid rgb(var(--pal-78aaff) / 0.14); }
  .ha-in { flex: 1; font-size: 13.5px; color: rgb(var(--pal-eaf4ff)); background: transparent; border: none; outline: none; min-width: 0; }
  .ha-in::placeholder { color: rgb(var(--pal-6f8fb8)); }
  .ha-send { width: 38px; height: 38px; flex: none; border-radius: 6px; border: none; cursor: pointer;
    background: linear-gradient(135deg, rgb(var(--pal-00e5ff)), rgb(var(--pal-0aa8c0))); color: rgb(var(--pal-031018)); font-weight: 900;
    display: flex; align-items: center; justify-content: center; }
  .ha-send:disabled { opacity: 0.4; cursor: default; }
  .ha-a .ha-w { display: inline-block; animation: ha-word-in 0.95s cubic-bezier(0.2, 0.7, 0.2, 1) both; animation-delay: calc(var(--i) * 55ms); }
  @keyframes ha-word-in {
    0% { opacity: 0; filter: blur(9px); transform: translateY(7px); text-shadow: 0 0 14px rgb(var(--pal-00e5ff) / 0.55); }
    55% { opacity: 0.85; text-shadow: 0 0 8px rgb(var(--pal-00e5ff) / 0.25); }
    100% { opacity: 1; filter: blur(0); transform: none; text-shadow: none; }
  }
  .ha-p { margin: 0 0 0.75em; }
  .ha-p:last-child { margin-bottom: 0; }
  .ha-think { display: inline-flex; align-items: center; gap: 9px; font-size: 11px; letter-spacing: 0.16em; text-transform: uppercase; }
  .ha-think i { width: 6px; height: 6px; border-radius: 50%; background: rgb(var(--pal-00e5ff)); box-shadow: 0 0 8px rgb(var(--pal-00e5ff) / 0.6);
    animation: ha-think 1.2s ease-in-out infinite; animation-delay: calc(var(--i) * 160ms); }
  .ha-think-txt { background: linear-gradient(90deg, rgb(var(--pal-7aa0d2)) 0%, rgb(var(--pal-e6edf4)) 50%, rgb(var(--pal-7aa0d2)) 100%);
    background-size: 220% 100%; -webkit-background-clip: text; background-clip: text; color: transparent; animation: ha-shimmer 2.2s linear infinite; }
  @keyframes ha-think { 0%, 100% { opacity: 0.25; transform: translateY(0); } 50% { opacity: 1; transform: translateY(-4px); } }
  @keyframes ha-shimmer { from { background-position: 220% 0; } to { background-position: -220% 0; } }
  @media (prefers-reduced-motion: reduce) {
    .ha-a .ha-w, .ha-think i, .ha-think-txt { animation: none; }
  }
  .ha-mic { position: relative; width: 44px; height: 44px; flex: none; border-radius: 50%; cursor: pointer; display: flex; align-items: center; justify-content: center;
    border: 1px solid rgb(var(--pal-78aaff) / 0.3); background: transparent; color: rgb(var(--pal-eaf4ff));
    display: flex; align-items: center; justify-content: center; }
  .ha-orb-core { position: relative; z-index: 1; width: 26px; height: 26px; border-radius: 50%; display: flex; align-items: center; justify-content: center; gap: 2px;
    background: conic-gradient(from 90deg, rgb(var(--pal-00e5ff)), rgb(var(--pal-a855f7)), rgb(var(--pal-f59e0b)), rgb(var(--pal-22c55e)), rgb(var(--pal-00e5ff)));
    animation: ha-spin 5s linear infinite; }
  .ha-orb-core i { width: 2.5px; height: 12px; border-radius: 2px; background: rgb(var(--pal-020406)); animation: ha-bar 0.9s ease-in-out infinite; }
  .ha-orb-core i:nth-child(2) { animation-delay: 0.15s; } .ha-orb-core i:nth-child(3) { animation-delay: 0.3s; } .ha-orb-core i:nth-child(4) { animation-delay: 0.45s; }
  .ha-orb-core .ha-stop { width: 9px; height: 9px; border-radius: 2px; background: rgb(var(--pal-020406)); }
  .ha-mic .ha-ring { position: absolute; inset: 0; border-radius: 50%; border: 1px solid rgb(var(--pal-00e5ff) / 0.45); opacity: 0; pointer-events: none; }
  .ha-mic.rec { border-color: var(--sc-tone-68-2); transform: scale(calc(1 + var(--lvl) * 0.14)); transition: transform 0.08s linear; }
  .ha-mic.rec .ha-orb-core { animation-duration: 1.6s; }
  .ha-mic.rec .ha-ring { border-color: var(--sc-tone-68-2); animation: ha-ripple 1.8s ease-out infinite; }
  .ha-mic.rec .ha-ring.r2 { animation-delay: 0.9s; }
  @keyframes ha-ripple { 0% { transform: scale(1); opacity: 0.85; } 100% { transform: scale(2.2); opacity: 0; } }
  .ha-wave { flex: 1; height: 36px; min-width: 0; display: flex; align-items: center; gap: 3px; }
  .ha-wave i { flex: 1; min-width: 2px; height: calc(var(--h) * 36px); border-radius: 2px;
    background: linear-gradient(180deg, rgb(var(--pal-00e5ff)), rgb(var(--pal-a855f7)));
    box-shadow: 0 0 8px rgb(var(--pal-00e5ff) / 0.45); transition: height 0.06s linear; }
  .ha-orb.listening { box-shadow: 0 0 calc(8px + var(--lvl) * 36px) rgb(var(--pal-00e5ff) / 0.7); }
  @media (prefers-reduced-motion: reduce) {
    .ha-mic .ha-ring { animation: none; }
    .ha-mic.rec { transition: none; transform: none; }
  }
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
    .ha-ghosts { height: 200px; grid-template-columns: repeat(2, minmax(0, 1fr)); padding: 6px 14px 10px; }
    .ha-ghost { font-size: 11px; }
    .ha-inbar { padding: 12px 14px calc(12px + env(safe-area-inset-bottom, 0px)); }
  }
  @media (prefers-reduced-motion: reduce) {
    .ha-pulse, .ha-cursor, .ha-live.live i, .ha-rings i { animation: none; }
    .ha-ghost.in, .ha-ghost.out { animation: none; }
    .ha-ghost.out { opacity: 0; }
    .ha-panel { animation: none; }
  }

  /* added from the Q-DECK design, rules not present in this file before */
  .ha-chips { display: flex; gap: 8px; padding: 0 20px 12px; flex-wrap: wrap; justify-content: center; }
  .ha-chip { font-size: 10px; letter-spacing: 0.06em; padding: 8px 14px; border-radius: 5px; cursor: pointer;
    border: 1px solid rgba(120,170,255,0.28); color: var(--sc-azure-78-2); background: rgba(10,18,30,0.6);
    transition: border-color 0.15s ease, color 0.15s ease; }
  .ha-chip:hover:not(:disabled) { border-color: var(--harmos); color: var(--sc-azure-92); }
  .ha-chip:disabled { opacity: 0.45; cursor: default; }
  .ha-consent { margin: 6px 0; padding: 8px 10px; border: 1px solid rgba(122,160,210,0.3); border-radius: 8px; color: var(--viz-6); font-size: 9px; letter-spacing: 0.06em; }

  /* reduced-motion guard */
  @media (prefers-reduced-motion: reduce) {
    .ha-voice-orb { animation: none; }
    .ha-voice-orb i { animation: none; }
    .ha-voice-toggle.off .ha-voice-orb i { animation: none; }
    .ha-orb-core { animation: none; }
    .ha-orb-core i { animation: none; }
    .ha-mic.rec .ha-ring { animation: none; }
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }

  input:focus-visible { outline: 2px solid var(--acc, #00e5ff); outline-offset: 1px; }

  /* A scroll container announces itself: thin themed rail, not a system bar. */
  .ha-body {
    scrollbar-width: thin;
    scrollbar-color: color-mix(in oklch, var(--ink) 24%, transparent) transparent;
  }
</style>
