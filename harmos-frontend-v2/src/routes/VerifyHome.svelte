<script lang="ts">
  // VERIFY — the public proof entry. A visitor names a receipt (or pastes
  // a portable bundle) and is taken to the monument page where signature,
  // chain link and evidence root are checked separately, in the browser.
  // No account, no session, no door. Private receipts 404 for strangers.
  import { go } from "../lib/router.svelte";

  let receiptId = $state("");
  let bundle = $state("");
  let err = $state("");
  let mode = $state<"id" | "bundle">("id");

  function verifyId(): void {
    const id = receiptId.trim();
    if (!id) { err = "Enter a receipt number to verify."; return; }
    err = "";
    go("/verify/" + encodeURIComponent(id));
  }
  function verifyBundle(): void {
    const raw = bundle.trim();
    if (!raw) { err = "Paste a portable receipt bundle (JSON)."; return; }
    try {
      const obj = JSON.parse(raw) as Record<string, unknown>;
      const id = String(obj.receipt_id ?? obj.receipt_number ?? obj.id ?? "").trim();
      if (!id) { err = "Bundle has no receipt_id / receipt_number / id field."; return; }
      err = "";
      go("/verify/" + encodeURIComponent(id));
    } catch {
      err = "That is not valid JSON. Paste the exported receipt bundle.";
    }
  }
  function onIdKey(e: KeyboardEvent): void { if (e.key === "Enter") verifyId(); }
</script>

<div class="vh" data-theme="dark">
  <div class="vh-aurora" aria-hidden="true"></div>
  <div class="vh-drift" aria-hidden="true">
    {#each Array(12) as _, i}
      <i style="--dx:{(i * 149) % 100}vw; --dy:{(i * 233) % 100}vh; --dd:{(i % 6) * 1.3}s; --ds:{3 + (i % 4)}s"></i>
    {/each}
  </div>

  <header class="vh-top">
    <button class="vh-back mono" data-nav onclick={() => go("/")} type="button">← GATES</button>
    <span class="vh-brand font-display">HARMOS <span class="vh-accent">VERIFY</span></span>
    <span class="vh-tag mono">PUBLIC · NO SIGNUP</span>
  </header>

  <main class="vh-main">
    <div class="vh-intro">
      <span class="vh-kicker mono">THE PROOF MONUMENT</span>
      <h1 class="vh-title font-display">VERIFY A RECEIPT</h1>
      <p class="vh-sub">Three checks, reported separately — never one green blob. A receipt that fails one shows exactly which.</p>
      <div class="vh-checks">
        <span class="vh-check mono"><i style="--c:#00e5ff"></i>SIGNATURE · ML-DSA-87</span>
        <span class="vh-check mono"><i style="--c:#a855f7"></i>CHAIN LINK · prev_hash</span>
        <span class="vh-check mono"><i style="--c:#f59e0b"></i>EVIDENCE · root recompute</span>
      </div>
    </div>

    <section class="vh-card" aria-label="Verify a receipt">
      <div class="vh-tabs" role="tablist">
        <button class="vh-tab mono" class:on={mode === "id"} role="tab" aria-selected={mode === "id"} onclick={() => { mode = "id"; err = ""; }} type="button">BY RECEIPT NUMBER</button>
        <button class="vh-tab mono" class:on={mode === "bundle"} role="tab" aria-selected={mode === "bundle"} onclick={() => { mode = "bundle"; err = ""; }} type="button">PASTE BUNDLE</button>
      </div>

      {#if mode === "id"}
        <label class="vh-label mono" for="vh-id">RECEIPT NUMBER</label>
        <input id="vh-id" class="vh-input mono" type="text" bind:value={receiptId} onkeydown={onIdKey}
               placeholder="e.g. HRM-2026-000123" autocomplete="off" spellcheck="false" />
        <button class="vh-go font-display" onclick={verifyId} type="button">VERIFY <span class="vh-arr">→</span></button>
      {:else}
        <label class="vh-label mono" for="vh-bundle">PORTABLE RECEIPT BUNDLE (JSON)</label>
        <textarea id="vh-bundle" class="vh-textarea mono" bind:value={bundle} rows="6"
                  placeholder={'{\n  "receipt_id": "HRM-2026-000123",\n  ...\n}'} spellcheck="false"></textarea>
        <button class="vh-go font-display" onclick={verifyBundle} type="button">VERIFY BUNDLE <span class="vh-arr">→</span></button>
      {/if}

      {#if err}<p class="vh-err mono" role="alert">{err}</p>{/if}
      <p class="vh-note mono">The receipt's question and answer text are never shown here — only hashes, verdict, timestamps and the three checks. A private receipt is indistinguishable from one that never existed.</p>
    </section>
  </main>

  <footer class="vh-foot">
    <span class="vh-foot-line mono">SECRETLESS · VERIFIES FROM PUBLIC FIELDS ALONE</span>
    <button class="vh-waitlist mono" data-nav onclick={() => go("/waitlist")} type="button">JOIN THE WAITLIST →</button>
  </footer>
</div>

<style>
  .vh { position: relative; min-height: 100vh; background: #020406; color: #e8ecf1; overflow-x: hidden; display: flex; flex-direction: column; align-items: center; gap: clamp(18px, 3vh, 34px); padding: 18px clamp(16px, 4vw, 56px) 16px; z-index: 0; }
  .vh-aurora { position: fixed; inset: -20%; pointer-events: none; z-index: 0; filter: blur(90px); background:
    radial-gradient(36% 30% at 22% 24%, rgba(103,232,249,0.10), transparent 70%),
    radial-gradient(34% 28% at 80% 30%, rgba(168,85,247,0.08), transparent 70%); }
  .vh-drift { position: fixed; inset: 0; pointer-events: none; z-index: 0; }
  .vh-drift i { position: absolute; left: var(--dx); top: var(--dy); width: 2px; height: 2px; border-radius: 50%; background: rgba(140,200,255,0.5); box-shadow: 0 0 6px rgba(103,232,249,0.6); animation: vh-rise var(--ds) linear infinite; animation-delay: var(--dd); opacity: 0; }
  @keyframes vh-rise { 0% { transform: translateY(0); opacity: 0; } 12% { opacity: 0.8; } 88% { opacity: 0.5; } 100% { transform: translateY(-42vh); opacity: 0; } }
  .vh > *:not(.vh-aurora):not(.vh-drift) { position: relative; z-index: 2; }
  .mono { font-family: 'JetBrains Mono', monospace; }
  .font-display { font-family: 'Orbitron', sans-serif; }

  .vh-top { width: 100%; max-width: 880px; display: flex; align-items: center; justify-content: space-between; gap: 12px; }
  .vh-back { font: inherit; font-size: 10px; letter-spacing: 0.18em; color: #7aa0d2; background: transparent; border: 1px solid rgba(122,160,210,0.3); border-radius: 999px; padding: 6px 14px; cursor: pointer; transition: border-color 0.2s, color 0.2s; }
  .vh-back:hover { border-color: rgba(103,232,249,0.5); color: #67e8f9; }
  .vh-brand { font-size: 15px; font-weight: 700; letter-spacing: 0.08em; }
  .vh-accent { color: #67e8f9; }
  .vh-tag { font-size: 8px; letter-spacing: 0.2em; color: #4ade80; border: 1px solid rgba(34,197,94,0.3); border-radius: 999px; padding: 4px 10px; }

  .vh-main { width: 100%; max-width: 880px; flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: clamp(22px, 4vh, 40px); }
  .vh-intro { text-align: center; display: flex; flex-direction: column; align-items: center; gap: 12px; animation: vh-in 0.7s cubic-bezier(0.2,0.7,0.1,1) both; }
  .vh-kicker { font-size: 10px; letter-spacing: 0.32em; color: #67e8f9; }
  .vh-title { font-size: clamp(28px, 5vw, 50px); margin: 0; letter-spacing: 0.03em; }
  .vh-sub { font-size: 13px; line-height: 1.6; color: #9aa7b8; margin: 0; max-width: 56ch; }
  .vh-checks { display: flex; flex-wrap: wrap; gap: 10px; justify-content: center; margin-top: 4px; }
  .vh-check { display: inline-flex; align-items: center; gap: 7px; font-size: 8.5px; letter-spacing: 0.14em; color: #9aa7b8; border: 1px solid rgba(122,160,210,0.15); border-radius: 999px; padding: 5px 12px; background: rgba(8,12,18,0.6); }
  .vh-check i { width: 7px; height: 7px; border-radius: 50%; background: var(--c); box-shadow: 0 0 8px var(--c); }

  .vh-card { width: 100%; max-width: 620px; display: flex; flex-direction: column; gap: 12px; padding: 26px 26px 22px; border-radius: 18px;
    background: linear-gradient(160deg, rgba(14,22,34,0.72), rgba(7,11,18,0.92)); border: 1px solid rgba(103,232,249,0.18); backdrop-filter: blur(14px);
    box-shadow: inset 0 0 34px rgba(0,0,0,0.3), 0 10px 30px rgba(0,0,0,0.35); animation: vh-in 0.7s cubic-bezier(0.2,0.7,0.1,1) 0.12s both; }
  @keyframes vh-in { from { opacity: 0; transform: translateY(16px); } to { opacity: 1; transform: none; } }
  .vh-tabs { display: flex; gap: 8px; }
  .vh-tab { flex: 1; font: inherit; font-size: 9px; letter-spacing: 0.16em; color: #7f8ea1; background: rgba(8,12,18,0.6); border: 1px solid rgba(122,160,210,0.15); border-radius: 9px; padding: 9px 10px; cursor: pointer; transition: all 0.2s; }
  .vh-tab.on { color: #67e8f9; border-color: rgba(103,232,249,0.5); background: rgba(103,232,249,0.08); }
  .vh-label { font-size: 8.5px; letter-spacing: 0.2em; color: rgba(122,160,210,0.6); }
  .vh-input, .vh-textarea { width: 100%; font: inherit; font-size: 13px; color: #e8ecf1; background: rgba(2,4,6,0.7); border: 1px solid rgba(122,160,210,0.2); border-radius: 10px; padding: 13px 14px; outline: none; transition: border-color 0.2s, box-shadow 0.2s; box-sizing: border-box; }
  .vh-textarea { resize: vertical; line-height: 1.5; }
  .vh-input:focus, .vh-textarea:focus { border-color: rgba(103,232,249,0.6); box-shadow: 0 0 0 3px rgba(103,232,249,0.12); }
  .vh-input::placeholder, .vh-textarea::placeholder { color: rgba(122,160,210,0.35); }
  .vh-go { align-self: flex-start; font: inherit; font-size: 13px; font-weight: 700; letter-spacing: 0.18em; color: #04121a; background: linear-gradient(90deg, #67e8f9, #00e5ff); border: none; border-radius: 10px; padding: 13px 28px; cursor: pointer; display: inline-flex; align-items: center; gap: 8px; box-shadow: 0 0 24px rgba(103,232,249,0.35); transition: transform 0.2s, box-shadow 0.2s; }
  .vh-go:hover { transform: translateY(-2px); box-shadow: 0 0 40px rgba(103,232,249,0.55); }
  .vh-arr { transition: transform 0.2s; }
  .vh-go:hover .vh-arr { transform: translateX(4px); }
  .vh-err { font-size: 10px; letter-spacing: 0.08em; color: #fca5a5; border: 1px solid rgba(239,68,68,0.4); background: rgba(239,68,68,0.08); border-radius: 8px; padding: 9px 12px; margin: 0; }
  .vh-note { font-size: 9px; line-height: 1.6; letter-spacing: 0.04em; color: rgba(122,160,210,0.5); margin: 4px 0 0; }

  .vh-foot { width: 100%; max-width: 880px; display: flex; align-items: center; justify-content: space-between; gap: 12px; padding-top: 8px; border-top: 1px solid rgba(122,160,210,0.08); }
  .vh-foot-line { font-size: 8px; letter-spacing: 0.2em; color: rgba(122,160,210,0.4); }
  .vh-waitlist { font: inherit; font-size: 9px; letter-spacing: 0.18em; color: #7aa0d2; background: transparent; border: 1px solid rgba(122,160,210,0.3); border-radius: 999px; padding: 6px 14px; cursor: pointer; transition: border-color 0.2s, color 0.2s; }
  .vh-waitlist:hover { border-color: rgba(103,232,249,0.5); color: #67e8f9; }

  @media (max-width: 560px) { .vh-top { flex-wrap: wrap; } .vh-foot { flex-direction: column; align-items: flex-start; gap: 8px; } .vh-tag { display: none; } }
  @media (prefers-reduced-motion: reduce) { .vh-intro, .vh-card, .vh-drift i { animation: none; } }
</style>
