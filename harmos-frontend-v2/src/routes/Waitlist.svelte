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
    <a class="wl-back mono" href="#/landing" data-nav>← BACK TO HARMOS</a>
  </div>
</div>

<style>
  .wl-page { min-height: 100vh; display: flex; align-items: center; justify-content: center; background: #020406; padding: 24px; }
  .wl-card { width: 100%; max-width: 460px; border: 1px solid rgba(122,160,210,0.2); border-radius: 14px; background: rgba(6,10,16,0.9); padding: 28px; display: flex; flex-direction: column; gap: 10px; }
  .wl-k { color: #7aa0d2; font-size: 9px; letter-spacing: 0.2em; }
  .wl-title { color: #e8eef6; font-size: 24px; margin: 0; letter-spacing: 0.06em; }
  .wl-sub { color: #5f7ea3; font-size: 12px; margin: 0 0 8px; }
  .wl-l { color: #5f7ea3; font-size: 9px; letter-spacing: 0.14em; }
  .wl-input { background: #0a1018; border: 1px solid rgba(122,160,210,0.25); border-radius: 8px; color: #e8eef6; padding: 10px 12px; font-size: 12px; }
  .wl-btn { margin-top: 8px; background: #7aa0d2; color: #020406; border: none; border-radius: 8px; padding: 12px; font-size: 11px; letter-spacing: 0.14em; cursor: pointer; }
  .wl-btn:disabled { opacity: 0.5; cursor: default; }
  .wl-btn.ghost { background: transparent; color: #7aa0d2; border: 1px solid rgba(122,160,210,0.4); }
  .wl-err { color: #fca5a5; border: 1px solid rgba(239,68,68,0.5); background: rgba(239,68,68,0.08); border-radius: 8px; padding: 9px 11px; font-size: 10px; }
  .wl-ticket { display: flex; flex-direction: column; gap: 8px; border: 1px dashed rgba(122,160,210,0.3); border-radius: 10px; padding: 16px; }
  .wl-badge { align-self: flex-start; color: #020406; background: #7aa0d2; border-radius: 5px; padding: 3px 8px; font-size: 9px; letter-spacing: 0.16em; }
  .wl-row { display: flex; justify-content: space-between; gap: 12px; }
  .wl-v { color: #e8eef6; font-size: 11px; }
  .wl-note { color: #5f7ea3; font-size: 10px; margin: 4px 0 0; }
  .wl-back { color: #5f7ea3; font-size: 10px; letter-spacing: 0.12em; text-decoration: none; margin-top: 10px; }
</style>
