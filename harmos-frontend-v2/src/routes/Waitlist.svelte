<script lang="ts">
  // WAITLIST — public early-access clearance. Honest enqueued ticket; no PQ-signature claim.
  import { api } from "../lib/api";
  let email = $state("");
  let org = $state("");
  let busy = $state(false);
  let err = $state("");
  let ticket = $state<{ ticket_id: string; referral_code: string; priority_score: number; organization: string } | null>(null);
  async function join(): Promise<void> {
    if (!email.trim() || busy) return;
    busy = true; err = "";
    try {
      const r = (await api.request("/v1/waitlist/join", { method: "POST", body: JSON.stringify({ email: email.trim(), organization: org.trim() || undefined }) })) as Record<string, unknown>;
      ticket = { ticket_id: String(r.ticket_id ?? ""), referral_code: String(r.referral_code ?? ""), priority_score: Number(r.priority_score ?? 0), organization: String(r.organization ?? "Independent") };
    } catch (e) {
      err = e instanceof Error ? e.message : "The waitlist did not answer. Try again.";
    } finally { busy = false; }
  }
  function copyRef(): void { if (ticket) void navigator.clipboard?.writeText(ticket.referral_code); }
</script>

<div class="wl-page">
  <div class="wl-card">
    <span class="wl-k mono">EARLY ACCESS</span>
    <h1 class="wl-title font-display">JOIN THE WAITLIST</h1>
    <p class="wl-sub">Reserve your place in the sovereign receipt economy. One clearance ticket per email.</p>
    {#if ticket}
      <div class="wl-ticket">
        <span class="wl-badge mono">ENQUEUED</span>
        <div class="wl-row"><span class="wl-l mono">TICKET</span><span class="wl-v mono">{ticket.ticket_id}</span></div>
        <div class="wl-row"><span class="wl-l mono">ORG</span><span class="wl-v">{ticket.organization}</span></div>
        <div class="wl-row"><span class="wl-l mono">PRIORITY</span><span class="wl-v mono">{ticket.priority_score}</span></div>
        <div class="wl-row"><span class="wl-l mono">REFERRAL</span><span class="wl-v mono">{ticket.referral_code}</span></div>
        <button class="wl-btn ghost mono" type="button" onclick={copyRef}>COPY REFERRAL CODE</button>
        <p class="wl-note">Share your referral code to move up the queue. Your ticket is sealed server-side; keep the id.</p>
      </div>
    {:else}
      <label class="wl-l mono" for="wl-email">EMAIL</label>
      <input id="wl-email" class="wl-input mono" type="email" bind:value={email} placeholder="you@organization.com" />
      <label class="wl-l mono" for="wl-org">ORGANIZATION (OPTIONAL)</label>
      <input id="wl-org" class="wl-input mono" bind:value={org} placeholder="Independent" />
      {#if err}<div class="wl-err mono" role="alert">{err}</div>{/if}
      <button class="wl-btn mono" type="button" disabled={busy || !email.trim()} onclick={() => void join()}>{busy ? "SEALING…" : "REQUEST CLEARANCE"}</button>
    {/if}
    <a class="wl-back mono" href="#/" data-nav>← BACK TO HARMOS</a>
  </div>
</div>

<style>
  /* ═══ CLEARANCE PASS — Milled-Obsidian Sovereign Credential Stylesheet ═══ */
  .wl-page {
    position: relative;
    min-height: 100vh;
    display: flex;
    align-items: center;
    justify-content: center;
    background: #020406;
    color: #e8ecf1;
    padding: clamp(20px, 4vh, 40px) 20px;
    overflow-x: hidden;
    z-index: 0;
  }

  /* Deep void cyan-violet-amber aurora field */
  .wl-page::before {
    content: "";
    position: fixed;
    inset: -20%;
    z-index: -2;
    pointer-events: none;
    filter: blur(95px);
    background:
      radial-gradient(38% 30% at 20% 22%, rgba(0, 229, 255, 0.12), transparent 70%),
      radial-gradient(34% 28% at 82% 26%, rgba(168, 85, 247, 0.10), transparent 70%),
      radial-gradient(40% 32% at 50% 94%, rgba(245, 158, 11, 0.06), transparent 70%);
  }

  /* Perspective cyber-grid substrate floor — continuous with Threshold */
  .wl-page::after {
    content: "";
    position: fixed;
    left: -20%;
    right: -20%;
    bottom: -6%;
    height: 44vh;
    z-index: -1;
    pointer-events: none;
    transform: perspective(340px) rotateX(62deg);
    transform-origin: bottom;
    background:
      linear-gradient(rgba(0, 229, 255, 0.048) 1px, transparent 1px) 0 0 / 100% 34px,
      linear-gradient(90deg, rgba(0, 229, 255, 0.048) 1px, transparent 1px) 0 0 / 34px 100%;
    mask-image: linear-gradient(to top, rgba(0, 0, 0, 0.9), transparent 85%);
    -webkit-mask-image: linear-gradient(to top, rgba(0, 0, 0, 0.9), transparent 85%);
    animation: wl-floor 7s linear infinite;
  }

  @keyframes wl-floor {
    to { background-position: 0 34px, 0 0; }
  }

  @keyframes wl-enter {
    from { opacity: 0; transform: translateY(10px); }
    to { opacity: 1; transform: none; }
  }

  .mono { font-family: 'JetBrains Mono', monospace; }
  .font-display { font-family: 'Orbitron', sans-serif; }

  /* ── milled-obsidian clearance pass chassis ── */
  .wl-card {
    position: relative;
    overflow: hidden;
    width: 100%;
    max-width: 500px;
    border-radius: 22px;
    padding: 28px 28px 30px;
    display: flex;
    flex-direction: column;
    gap: 11px;
    border: 1px solid rgba(103, 232, 249, 0.26);
    background:
      /* Viewfinder corner brackets */
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) 10px 10px / 10px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) 10px 10px / 1.5px 10px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) calc(100% - 10px) 10px / 10px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) calc(100% - 10px) 10px / 1.5px 10px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) 10px calc(100% - 10px) / 10px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) 10px calc(100% - 10px) / 1.5px 10px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) calc(100% - 10px) calc(100% - 10px) / 10px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) calc(100% - 10px) calc(100% - 10px) / 1.5px 10px no-repeat,
      radial-gradient(85% 45% at 50% 0%, rgba(0, 229, 255, 0.1), transparent 72%),
      linear-gradient(168deg, rgba(13, 21, 34, 0.9), rgba(5, 9, 15, 0.98));
    backdrop-filter: blur(18px);
    -webkit-backdrop-filter: blur(18px);
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.12),
      inset 0 0 0 1px rgba(255, 255, 255, 0.025),
      inset 0 0 44px rgba(0, 0, 0, 0.44),
      0 26px 64px rgba(0, 0, 0, 0.58);
    animation: wl-enter 0.45s cubic-bezier(0.22, 1, 0.36, 1) both;
  }

  /* Top multi-wavelength spectral beam */
  .wl-card::before {
    content: "";
    position: absolute;
    top: 0;
    left: 24px;
    right: 24px;
    height: 1.5px;
    background: linear-gradient(90deg, transparent, #00e5ff, #a855f7, #f59e0b, transparent);
    opacity: 0.85;
  }

  /* Engraved bottom subsystem watermark */
  .wl-card::after {
    content: "GATE 00 // SOVEREIGN CLEARANCE PASS";
    position: absolute;
    bottom: 9px;
    right: 24px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 6.5px;
    letter-spacing: 0.2em;
    color: rgba(148, 182, 226, 0.4);
    pointer-events: none;
  }

  .wl-k {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    color: #67e8f9;
    font-size: 8.5px;
    font-weight: 700;
    letter-spacing: 0.3em;
  }

  .wl-k::before {
    content: "◈";
    font-size: 9px;
    filter: drop-shadow(0 0 6px rgba(103, 232, 249, 0.6));
  }

  .wl-title {
    margin: 0;
    font-size: clamp(24px, 4.4vw, 34px);
    letter-spacing: 0.04em;
    line-height: 1.08;
    background: linear-gradient(92deg, #f8fafc, #67e8f9 48%, #c084fc);
    -webkit-background-clip: text;
    background-clip: text;
    -webkit-text-fill-color: transparent;
  }

  .wl-sub {
    color: #9aa7b8;
    font-size: 13px;
    line-height: 1.6;
    margin: 0 0 10px;
    padding-bottom: 12px;
    border-bottom: 1px solid rgba(122, 160, 210, 0.12);
  }

  .wl-l {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    color: rgba(148, 182, 226, 0.72);
    font-size: 8px;
    font-weight: 700;
    letter-spacing: 0.2em;
    margin-top: 2px;
  }

  .wl-l::before {
    content: "◈";
    font-size: 8px;
    color: #67e8f9;
    opacity: 0.85;
  }

  .wl-input {
    width: 100%;
    box-sizing: border-box;
    background: rgba(2, 4, 8, 0.86);
    border: 1px solid rgba(122, 160, 210, 0.24);
    box-shadow: inset 0 2px 10px rgba(0, 0, 0, 0.52);
    border-radius: 12px;
    color: #f1f5f9;
    padding: 13px 15px;
    font-size: 13px;
    outline: none;
    transition: border-color 0.2s ease, box-shadow 0.2s ease;
  }

  .wl-input:focus {
    border-color: #00e5ff;
    box-shadow:
      inset 0 2px 10px rgba(0, 0, 0, 0.52),
      0 0 0 3px rgba(0, 229, 255, 0.13);
  }

  .wl-input::placeholder {
    color: rgba(148, 182, 226, 0.36);
  }

  /* ── keycap-beveled action triggers ── */
  .wl-btn {
    position: relative;
    overflow: hidden;
    margin-top: 10px;
    font: inherit;
    font-family: 'JetBrains Mono', monospace;
    font-size: 10.5px;
    font-weight: 700;
    letter-spacing: 0.18em;
    color: #031018;
    background: linear-gradient(90deg, #a5f3fc, #67e8f9, #00e5ff);
    border: none;
    border-radius: 12px;
    padding: 14px 16px;
    cursor: pointer;
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.45),
      0 8px 28px rgba(0, 229, 255, 0.34);
    transition: transform 0.15s ease, box-shadow 0.2s ease, opacity 0.2s ease, filter 0.2s ease;
  }

  .wl-btn::after {
    content: "";
    position: absolute;
    inset: 0;
    background: linear-gradient(110deg, transparent 25%, rgba(255, 255, 255, 0.45) 50%, transparent 75%);
    transform: translateX(-120%);
    transition: transform 0.55s ease;
    pointer-events: none;
  }

  .wl-btn:hover:not(:disabled)::after {
    transform: translateX(120%);
  }

  .wl-btn:hover:not(:disabled),
  .wl-btn:focus-visible:not(:disabled) {
    outline: none;
    transform: translateY(-1.5px);
    box-shadow: 0 12px 40px rgba(0, 229, 255, 0.52);
    filter: brightness(1.05);
  }

  .wl-btn:active:not(:disabled) {
    transform: translateY(1px) scale(0.985);
  }

  .wl-btn:disabled {
    opacity: 0.4;
    cursor: not-allowed;
    box-shadow: none;
  }

  .wl-btn.ghost {
    background: rgba(6, 11, 18, 0.84);
    color: #67e8f9;
    border: 1px solid rgba(103, 232, 249, 0.4);
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.07),
      inset 0 -1px 0 rgba(0, 0, 0, 0.48);
  }

  .wl-btn.ghost::after {
    display: none;
  }

  .wl-btn.ghost:hover:not(:disabled),
  .wl-btn.ghost:focus-visible:not(:disabled) {
    border-color: #00e5ff;
    background: rgba(0, 229, 255, 0.1);
    box-shadow: 0 0 20px rgba(0, 229, 255, 0.24);
    filter: none;
  }

  /* ── security-hatched error callout ── */
  .wl-err {
    display: flex;
    flex-direction: column;
    gap: 4px;
    color: #fca5a5;
    border: 1px solid rgba(239, 68, 68, 0.46);
    border-left: 3px solid #ef4444;
    background:
      repeating-linear-gradient(
        -45deg,
        rgba(239, 68, 68, 0.05) 0 4px,
        transparent 4px 10px
      ),
      rgba(239, 68, 68, 0.1);
    border-radius: 11px;
    padding: 11px 14px;
    font-size: 10px;
    line-height: 1.52;
  }

  .wl-err::before {
    content: "⚠ CLEARANCE REJECTED";
    font-size: 7.5px;
    font-weight: 700;
    letter-spacing: 0.2em;
    color: #f87171;
  }

  /* ── perforated security-hatched clearance credential ── */
  .wl-ticket {
    position: relative;
    display: flex;
    flex-direction: column;
    gap: 10px;
    margin-top: 4px;
    border: 1px dashed rgba(103, 232, 249, 0.46);
    border-radius: 16px;
    padding: 20px 20px 18px;
    background:
      repeating-linear-gradient(
        -45deg,
        rgba(103, 232, 249, 0.028) 0 4px,
        transparent 4px 10px
      ),
      radial-gradient(120% 130% at 50% 0%, rgba(0, 229, 255, 0.11), transparent 64%),
      rgba(3, 6, 11, 0.84);
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.07),
      inset 0 0 30px rgba(0, 229, 255, 0.07);
    animation: wl-enter 0.4s cubic-bezier(0.22, 1, 0.36, 1) both;
  }

  /* Perforated semicircular ticket notches */
  .wl-ticket::before,
  .wl-ticket::after {
    content: "";
    position: absolute;
    top: 50%;
    width: 15px;
    height: 15px;
    border-radius: 50%;
    background: #03060b;
    border: 1px dashed rgba(103, 232, 249, 0.46);
    transform: translateY(-50%);
  }

  .wl-ticket::before { left: -8.5px; }
  .wl-ticket::after { right: -8.5px; }

  .wl-badge {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    align-self: flex-start;
    color: #4ade80;
    background: rgba(34, 197, 94, 0.12);
    border: 1px solid rgba(34, 197, 94, 0.45);
    border-radius: 999px;
    padding: 5px 13px;
    font-size: 8.5px;
    font-weight: 700;
    letter-spacing: 0.2em;
    box-shadow: 0 0 18px rgba(34, 197, 94, 0.22);
  }

  .wl-badge::before {
    content: "";
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: #22c55e;
    box-shadow: 0 0 8px #22c55e;
  }

  .wl-row {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 14px;
    padding: 8px 4px;
    border-bottom: 1px dashed rgba(122, 160, 210, 0.14);
  }

  .wl-row:last-of-type {
    border-bottom: none;
  }

  .wl-v {
    color: #f8fafc;
    font-size: 11.5px;
    font-weight: 600;
    text-align: right;
    word-break: break-all;
    font-variant-numeric: tabular-nums;
  }

  .wl-note {
    color: rgba(148, 182, 226, 0.62);
    font-size: 9.5px;
    line-height: 1.62;
    margin: 6px 0 0;
    padding-top: 10px;
    border-top: 1px solid rgba(122, 160, 210, 0.12);
  }

  /* ── tactile return pill ── */
  .wl-back {
    align-self: flex-start;
    margin-top: 14px;
    color: #8aa8cf;
    font-size: 8.5px;
    font-weight: 700;
    letter-spacing: 0.18em;
    text-decoration: none;
    background: rgba(6, 11, 18, 0.82);
    border: 1px solid rgba(122, 160, 210, 0.28);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.06);
    border-radius: 999px;
    padding: 8px 15px;
    transition: border-color 0.2s ease, color 0.2s ease, box-shadow 0.2s ease, transform 0.15s ease;
  }

  .wl-back:hover,
  .wl-back:focus-visible {
    outline: none;
    color: #67e8f9;
    border-color: rgba(103, 232, 249, 0.58);
    box-shadow: 0 0 18px rgba(0, 229, 255, 0.22);
    transform: translateY(-1px);
  }

  .wl-back:active {
    transform: translateY(1px) scale(0.985);
  }

  @media (max-width: 520px) {
    .wl-card { padding: 22px 18px 28px; border-radius: 18px; }
    .wl-ticket { padding: 16px 14px; }
    .wl-row { flex-direction: column; gap: 3px; }
    .wl-v { text-align: left; }
  }

  @media (prefers-reduced-motion: reduce) {
    .wl-card, .wl-ticket, .wl-page::after { animation: none; }
    .wl-card, .wl-ticket { opacity: 1; transform: none; }
  }
</style>
