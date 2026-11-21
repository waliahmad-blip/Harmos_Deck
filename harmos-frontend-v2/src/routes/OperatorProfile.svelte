<script lang="ts">
  // OperatorProfile — MANAGE ACCESS · the post-login identity surface.
  // TOTP 2FA setup/verify (RFC 6238, SHA1 possession factor = PROTOCOL_MANDATED),
  // API-key vault (PROD/DEV class badges, raw key shown once), active sessions,
  // and ML-DSA-87 proof-of-possession agent attestation. Fail-closed: a 401
  // clears the bearer and this surface refuses until re-authentication.
  import { onMount } from "svelte";
  import { gateway, api } from "../lib/api";
  import { go } from "../lib/router.svelte";

  type Any = Record<string, unknown>;
  interface Me { tenant_id: string; role: string; plan: string; clearance: string; mfa_enabled: boolean; is_active: boolean; auth_method: string; elevated_clearance?: string; elevation_expires_in_seconds?: number }
  interface ApiKey { key_id: string; label: string; fingerprint: string; scopes: string[]; is_test: boolean; created_at: number; expires_at: number; last_used_at: number | null; is_active: boolean }
  interface Session { session_id: string; client_ip: string; user_agent: string; created_at: number; last_active_at: number; is_revoked: boolean }

  let me = $state<Me | null>(null);
  let keys = $state<ApiKey[]>([]);
  let sessions = $state<Session[]>([]);
  let loading = $state(true);
  let err = $state("");
  let expired = $state(false);

  let mfaSetup = $state<{ secret: string; otpauth_url: string; backup_codes: string[] } | null>(null);
  let mfaCode = $state("");
  let mfaBusy = $state(false);
  let mfaMsg = $state("");

  let keyLabel = $state("");
  let keyTest = $state(false);
  let newRawKey = $state("");
  let keyBusy = $state(false);
  let keyMsg = $state("");

  let popAgent = $state("");
  let popEnclave = $state("");
  let popNonce = $state("");
  let popPubkey = $state("");
  let popSig = $state("");
  let popMsg = $state("");
  let popBusy = $state(false);

  function fmtTs(t: number | null): string {
    if (!t) return "—";
    return new Date(t * 1000).toISOString().replace("T", " ").slice(0, 16);
  }

  async function loadAll(): Promise<void> {
    if (!api.hasToken()) { expired = true; loading = false; return; }
    loading = true; err = "";
    try {
      me = (await gateway.auth.me()) as unknown as Me;
      const k = (await gateway.auth.apiKeys()) as unknown;
      keys = Array.isArray(k) ? (k as ApiKey[]) : (((k as Any).keys ?? []) as ApiKey[]);
      const s = (await gateway.auth.sessions()) as Any;
      sessions = (s.sessions ?? []) as Session[];
    } catch (e) {
      if (!api.hasToken()) expired = true;
      else err = e instanceof Error ? e.message : "LOAD FAILED";
    } finally { loading = false; }
  }
  onMount(() => { void loadAll(); });

  async function setupMfa(): Promise<void> {
    mfaBusy = true; mfaMsg = "";
    try {
      const r = (await gateway.auth.mfaSetup()) as Any;
      mfaSetup = { secret: String(r.secret ?? ""), otpauth_url: String(r.otpauth_url ?? ""), backup_codes: (r.backup_codes ?? []) as string[] };
    } catch (e) { mfaMsg = e instanceof Error ? e.message : "MFA SETUP FAILED"; }
    finally { mfaBusy = false; }
  }
  async function verifyMfa(): Promise<void> {
    if (mfaCode.trim().length !== 6) return;
    mfaBusy = true; mfaMsg = "";
    try {
      await gateway.auth.mfaVerify({ code: mfaCode.trim() });
      mfaSetup = null; mfaCode = ""; mfaMsg = "MFA ACTIVE";
      await loadAll();
    } catch (e) { mfaMsg = e instanceof Error ? e.message : "MFA VERIFY FAILED"; }
    finally { mfaBusy = false; }
  }
  async function disableMfa(): Promise<void> {
    if (mfaCode.trim().length !== 6) { mfaMsg = "ENTER A CURRENT CODE TO DISABLE"; return; }
    mfaBusy = true; mfaMsg = "";
    try {
      await gateway.auth.mfaDisable({ code: mfaCode.trim() });
      mfaCode = ""; mfaMsg = "MFA DISABLED";
      await loadAll();
    } catch (e) { mfaMsg = e instanceof Error ? e.message : "MFA DISABLE FAILED"; }
    finally { mfaBusy = false; }
  }

  async function createKey(): Promise<void> {
    keyBusy = true; keyMsg = ""; newRawKey = "";
    try {
      const r = (await gateway.auth.createApiKey({ label: keyLabel.trim() || undefined, is_test: keyTest, scopes: ["all"] })) as Any;
      newRawKey = String(r.api_key ?? "");
      keyLabel = ""; keyMsg = "KEY CREATED — COPY IT NOW, IT IS SHOWN ONCE";
      await loadAll();
    } catch (e) { keyMsg = e instanceof Error ? e.message : "KEY CREATE FAILED"; }
    finally { keyBusy = false; }
  }
  async function rotateKey(id: string): Promise<void> {
    keyBusy = true; keyMsg = ""; newRawKey = "";
    try {
      const r = (await gateway.auth.apiKeysRotate(id)) as Any;
      newRawKey = String(r.api_key ?? r.raw_key ?? "");
      keyMsg = "KEY ROTATED — COPY THE NEW KEY NOW";
      await loadAll();
    } catch (e) { keyMsg = e instanceof Error ? e.message : "ROTATE FAILED"; }
    finally { keyBusy = false; }
  }
  async function deleteKey(id: string): Promise<void> {
    keyBusy = true; keyMsg = "";
    try { await gateway.auth.deleteApiKey(id); keyMsg = "KEY REVOKED"; await loadAll(); }
    catch (e) { keyMsg = e instanceof Error ? e.message : "REVOKE FAILED"; }
    finally { keyBusy = false; }
  }
  async function copyRaw(): Promise<void> {
    try { await navigator.clipboard.writeText(newRawKey); keyMsg = "COPIED"; } catch { keyMsg = "CLIPBOARD BLOCKED — SELECT AND COPY"; }
  }

  async function revokeSession(id: string): Promise<void> {
    err = "";
    try { await gateway.auth.deleteSession(id); await loadAll(); }
    catch (e) { err = e instanceof Error ? e.message : "REVOKE FAILED"; }
  }
  async function refreshSession(): Promise<void> {
    err = "";
    try {
      const r = (await gateway.auth.refresh()) as Any;
      if (r.access_token) api.setToken(String(r.access_token));
      await loadAll();
    } catch (e) { if (!api.hasToken()) expired = true; else err = e instanceof Error ? e.message : "REFRESH FAILED"; }
  }
  async function logoutAll(): Promise<void> {
    try { await gateway.auth.logoutAll(); } catch { /* token already revoked server-side */ }
    api.clearToken(); expired = true;
  }

  async function popAttest(): Promise<void> {
    if (popPubkey.trim().length !== 5184) { popMsg = "PUBLIC KEY MUST BE 5184 LOWERCASE HEX (ML-DSA-87)"; return; }
    popBusy = true; popMsg = "";
    try {
      const r = (await gateway.auth.agentAttest({ agent_id: popAgent.trim(), enclave_id: popEnclave.trim(), nonce: popNonce.trim(), public_key_hex: popPubkey.trim(), signature_hex: popSig.trim(), pqc_algorithm: "MLDSA87" })) as Any;
      popMsg = r.delegation_token || r.access_token ? "ATTESTED — EPHEMERAL DELEGATION ISSUED" : "ATTESTED";
    } catch (e) { popMsg = e instanceof Error ? e.message : "ATTESTATION REFUSED"; }
    finally { popBusy = false; }
  }
</script>

<main class="op-page" role="application" aria-label="Harmos operator access management">
  <div class="op-card hud-panel hud-in spectral-border wipe-in">
    <div class="op-head">
      <h1 class="font-display">MANAGE <span class="spectral-text">ACCESS</span></h1>
      <button class="btn-ghost btn-sm" type="button" onclick={() => go("/cockpit")}>← Q-DECK</button>
    </div>

    {#if expired}
      <div class="op-expired" role="alert">
        <span class="op-exp-icon">⚠</span>
        <h2 class="font-display">SESSION EXPIRED</h2>
        <p class="mono text-dim">The bearer was refused (401) and cleared. This surface fails closed — re-authenticate to continue.</p>
        <button class="btn-ghost proof btn-sm" type="button" onclick={() => go("/auth")}>RE-AUTHENTICATE</button>
      </div>
    {:else if loading}
      <div class="op-loading mono">LOADING ACCESS PROFILE…</div>
    {:else}
      {#if err}<div class="op-err mono" role="alert">{err}</div>{/if}

      {#if me}
        <section class="op-section">
          <h2 class="op-title mono">OPERATOR PROFILE</h2>
          <div class="op-kv mono"><span>TENANT</span><b>{me.tenant_id}</b></div>
          <div class="op-kv mono"><span>ROLE</span><b class="text-proof">{me.role}</b></div>
          <div class="op-kv mono"><span>PLAN</span><b class="text-intel">{me.plan}</b></div>
          <div class="op-kv mono"><span>CLEARANCE</span><b>{me.clearance}</b></div>
          <div class="op-kv mono"><span>AUTH METHOD</span><b>{me.auth_method}</b></div>
          {#if me.elevated_clearance}<div class="op-kv mono"><span>ELEVATED</span><b class="text-proof">{me.elevated_clearance} · {me.elevation_expires_in_seconds}s</b></div>{/if}
          <div class="op-actions">
            <button class="btn-ghost btn-sm" type="button" onclick={refreshSession}>REFRESH SESSION</button>
            <button class="btn-ghost btn-sm op-danger" type="button" onclick={logoutAll}>LOG OUT ALL DEVICES</button>
          </div>
        </section>
      {/if}

      <section class="op-section">
        <h2 class="op-title mono">TWO-FACTOR · TOTP</h2>
        {#if me?.mfa_enabled}
          <div class="op-badge on mono">MFA ACTIVE · RFC 6238</div>
          <p class="mono text-faint">Enter a current code to disable.</p>
          <div class="op-row">
            <input class="field mono" type="text" bind:value={mfaCode} placeholder="000000" maxlength="6" inputmode="numeric" aria-label="current MFA code" />
            <button class="btn-ghost btn-sm op-danger" type="button" disabled={mfaBusy} onclick={disableMfa}>DISABLE</button>
          </div>
        {:else if mfaSetup}
          <p class="mono text-dim">Add this secret to your authenticator (SHA1 · 6 digits · 30s — the protocol-mandated possession factor), then verify to activate.</p>
          <div class="op-secret mono">{mfaSetup.secret}</div>
          <div class="op-url mono">{mfaSetup.otpauth_url}</div>
          <p class="mono text-faint">Recovery codes — shown once, store them now:</p>
          <div class="op-codes mono">{#each mfaSetup.backup_codes as c}<span>{c}</span>{/each}</div>
          <div class="op-row">
            <input class="field mono" type="text" bind:value={mfaCode} placeholder="000000" maxlength="6" inputmode="numeric" aria-label="MFA code" />
            <button class="btn-ghost proof btn-sm" type="button" disabled={mfaBusy || mfaCode.length !== 6} onclick={verifyMfa}>VERIFY + ACTIVATE</button>
          </div>
        {:else}
          <p class="mono text-faint">Protect this operator with a time-based second factor.</p>
          <button class="btn-ghost proof btn-sm" type="button" disabled={mfaBusy} onclick={setupMfa}>{mfaBusy ? "PREPARING…" : "SET UP TOTP"}</button>
        {/if}
        {#if mfaMsg}<div class="op-msg mono">{mfaMsg}</div>{/if}
      </section>

      <section class="op-section">
        <h2 class="op-title mono">API KEY VAULT</h2>
        {#if newRawKey}
          <div class="op-rawkey" role="alert">
            <span class="mono text-faint">SHOWN ONCE — STORE IT NOW</span>
            <code class="mono">{newRawKey}</code>
            <button class="btn-ghost btn-sm" type="button" onclick={copyRaw}>COPY</button>
          </div>
        {/if}
        <div class="op-row">
          <input class="field mono" type="text" bind:value={keyLabel} placeholder="key label" aria-label="key label" />
          <label class="op-check mono"><input type="checkbox" bind:checked={keyTest} /> DEV / TEST KEY</label>
          <button class="btn-ghost proof btn-sm" type="button" disabled={keyBusy} onclick={createKey}>{keyBusy ? "CREATING…" : "CREATE KEY"}</button>
        </div>
        {#if keyMsg}<div class="op-msg mono">{keyMsg}</div>{/if}
        <div class="op-list">
          {#each keys as k (k.key_id)}
            <div class="op-key mono">
              <span class="op-key-class" class:dev={k.is_test} class:prod={!k.is_test}>{k.is_test ? "DEV" : "PROD"}</span>
              <span class="op-key-label">{k.label}</span>
              <span class="op-key-fp">{k.fingerprint}</span>
              <span class="op-key-exp">exp {fmtTs(k.expires_at)}</span>
              <span class="op-key-ops">
                <button class="btn-ghost btn-sm" type="button" disabled={keyBusy} onclick={() => rotateKey(k.key_id)}>ROTATE</button>
                <button class="btn-ghost btn-sm op-danger" type="button" disabled={keyBusy} onclick={() => deleteKey(k.key_id)}>REVOKE</button>
              </span>
            </div>
          {:else}
            <div class="op-empty mono">No API keys yet.</div>
          {/each}
        </div>
        {#if keys.some((k) => k.is_test)}<div class="op-devwarn mono" role="alert">DEV KEYS PRESENT — TEST CLASS, NEVER PRODUCTION AUTHORITY.</div>{/if}
      </section>

      <section class="op-section">
        <h2 class="op-title mono">ACTIVE SESSIONS · {sessions.length}</h2>
        <div class="op-list">
          {#each sessions as s (s.session_id)}
            <div class="op-sess mono">
              <span>{s.client_ip}</span>
              <span class="op-sess-ua">{s.user_agent.slice(0, 40)}</span>
              <span class="op-sess-ts">active {fmtTs(s.last_active_at)}</span>
              <button class="btn-ghost btn-sm op-danger" type="button" onclick={() => revokeSession(s.session_id)}>REVOKE</button>
            </div>
          {:else}
            <div class="op-empty mono">No active sessions.</div>
          {/each}
        </div>
      </section>

      <section class="op-section">
        <h2 class="op-title mono">AGENT ATTESTATION · PROOF OF POSSESSION</h2>
        <p class="mono text-faint">Register an agent's ML-DSA-87 public key and a signature over agent:enclave:nonce. Key possession is proven; no hardware state is claimed.</p>
        <div class="op-grid">
          <input class="field mono" type="text" bind:value={popAgent} placeholder="agent id" aria-label="agent id" />
          <input class="field mono" type="text" bind:value={popEnclave} placeholder="enclave id" aria-label="enclave id" />
          <input class="field mono" type="text" bind:value={popNonce} placeholder="nonce" aria-label="nonce" />
        </div>
        <textarea class="field mono" bind:value={popPubkey} placeholder="ML-DSA-87 public key — 5184 lowercase hex" rows="2" aria-label="public key"></textarea>
        <textarea class="field mono" bind:value={popSig} placeholder="signature hex over agent:enclave:nonce" rows="2" aria-label="signature"></textarea>
        <button class="btn-ghost proof btn-sm" type="button" disabled={popBusy || popPubkey.length !== 5184} onclick={popAttest}>{popBusy ? "ATTESTING…" : "ATTEST AGENT"}</button>
        {#if popMsg}<div class="op-msg mono">{popMsg}</div>{/if}
      </section>
    {/if}

    <div class="op-foot mono">USPTO #63/915,788 · HARMOS Q-DECK · FAIL-CLOSED ACCESS</div>
  </div>
</main>

<style>
  /* ═══ THE ACCESS VAULT — OperatorProfile ═══ */
  .op-page { position: relative; min-height: 100vh; width: 100%; max-width: 1000px; margin: 0 auto;
    padding: clamp(18px,3vh,32px) clamp(16px,4vw,40px) 72px; color: #e8ecf1; z-index: 0; }
  .op-page::before { content: ""; position: fixed; inset: -20%; z-index: -2; pointer-events: none; filter: blur(95px); background:
    radial-gradient(36% 30% at 20% 20%, rgba(0,229,255,0.10), transparent 70%),
    radial-gradient(34% 28% at 82% 26%, rgba(168,85,247,0.08), transparent 70%),
    radial-gradient(40% 32% at 50% 96%, rgba(34,197,94,0.06), transparent 70%); }
  .op-page::after { content: ""; position: fixed; left: -20%; right: -20%; bottom: -6%; height: 42vh; z-index: -1; pointer-events: none;
    transform: perspective(340px) rotateX(62deg); transform-origin: bottom;
    background: linear-gradient(rgba(0,229,255,0.05) 1px, transparent 1px) 0 0 / 100% 34px,
                linear-gradient(90deg, rgba(0,229,255,0.05) 1px, transparent 1px) 0 0 / 34px 100%;
    mask-image: linear-gradient(to top, rgba(0,0,0,0.9), transparent 85%); -webkit-mask-image: linear-gradient(to top, rgba(0,0,0,0.9), transparent 85%);
    animation: op-floor 7s linear infinite; }
  @keyframes op-floor { to { background-position: 0 34px, 0 0; } }
  @keyframes op-ghost { 0% { opacity: 0; filter: blur(13px); transform: translateY(10px); } 60% { opacity: .72; filter: blur(4px); } 100% { opacity: 1; filter: blur(0); transform: none; } }
  @keyframes op-rise { from { opacity: 0; transform: translateY(7px); } to { opacity: 1; transform: none; } }
  @keyframes op-sheen { to { background-position: 220% 0; } }
  @keyframes op-pulse { 0%,100% { opacity: .62; } 50% { opacity: 1; } }
  @keyframes op-sweep { 0% { transform: translateX(-110%); } 100% { transform: translateX(210%); } }

  .mono { font-family: 'JetBrains Mono', monospace; }
  .font-display { font-family: 'Orbitron', sans-serif; }
  .text-dim { color: #9aa7b8; }
  .text-faint { color: rgba(122,160,210,0.55); }
  .text-proof { color: #4aeff7; }
  .text-intel { color: #4ade80; }
  .spectral-text { background: linear-gradient(92deg,#00e5ff,#a855f7,#f59e0b,#00e5ff); background-size: 220% 100%;
    -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent; animation: op-sheen 8s linear infinite; }

  /* ── vault shell ── */
  .op-card { position: relative; overflow: hidden; border-radius: 22px; padding: clamp(20px,3vw,30px);
    display: flex; flex-direction: column; gap: 20px; border: 1px solid rgba(103,232,249,0.18);
    background: linear-gradient(165deg, rgba(13,21,34,0.78), rgba(5,9,15,0.94)); backdrop-filter: blur(16px); -webkit-backdrop-filter: blur(16px);
    box-shadow: inset 0 0 56px rgba(0,0,0,0.4), 0 22px 60px rgba(0,0,0,0.45);
    animation: op-ghost 1s cubic-bezier(.2,.7,.1,1) both; }
  .op-card::before { content: ""; position: absolute; top: 0; left: 0; right: 0; height: 2px;
    background: linear-gradient(90deg, transparent, #00e5ff, #a855f7, #22c55e, transparent); opacity: .8; }
  .op-head { display: flex; align-items: center; justify-content: space-between; gap: 14px; flex-wrap: wrap; }
  .op-head h1 { margin: 0; font-size: clamp(22px,3.6vw,32px); letter-spacing: .05em; color: #f2f6fb; }

  /* ── controls ── */
  .btn-ghost { position: relative; font: inherit; font-family: 'JetBrains Mono', monospace; font-size: 9.5px; font-weight: 700; letter-spacing: .16em;
    color: #9fb3c8; background: rgba(8,12,18,0.6); border: 1px solid rgba(122,160,210,0.28); border-radius: 10px; padding: 9px 14px;
    cursor: pointer; transition: color .2s, border-color .2s, box-shadow .2s, transform .12s; white-space: nowrap; }
  .btn-ghost:hover:not(:disabled) { color: #4aeff7; border-color: rgba(74,239,247,0.55); box-shadow: 0 0 16px rgba(74,239,247,0.18); transform: translateY(-1px); }
  .btn-ghost:active:not(:disabled) { transform: translateY(0) scale(0.985); }
  .btn-ghost:focus-visible { outline: 2px solid rgba(103,232,249,0.7); outline-offset: 2px; }
  .btn-ghost:disabled { opacity: .42; cursor: not-allowed; }
  .btn-ghost.proof { color: #04121a; background: linear-gradient(90deg,#67e8f9,#00e5ff); border: none; box-shadow: 0 0 22px rgba(0,229,255,0.32); }
  .btn-ghost.proof:hover:not(:disabled) { box-shadow: 0 0 38px rgba(0,229,255,0.52); color: #04121a; }
  .btn-ghost.op-danger { color: #fca5a5; border-color: rgba(239,68,68,0.38); }
  .btn-ghost.op-danger:hover:not(:disabled) { color: #fecaca; border-color: rgba(239,68,68,0.7); box-shadow: 0 0 16px rgba(239,68,68,0.22); }
  .btn-sm { font-size: 9px; padding: 8px 12px; }
  .field { width: 100%; box-sizing: border-box; font: inherit; font-family: 'JetBrains Mono', monospace; font-size: 12px; color: #eef3f8;
    background: rgba(2,4,6,0.72); border: 1px solid rgba(122,160,210,0.22); border-radius: 11px; padding: 11px 13px; outline: none;
    caret-color: #67e8f9; transition: border-color .2s, box-shadow .2s, background .2s; }
  .field:hover:not(:focus) { border-color: rgba(122,160,210,0.38); }
  .field:focus { border-color: rgba(103,232,249,0.65); box-shadow: 0 0 0 3px rgba(0,229,255,0.12); background: rgba(2,6,10,0.85); }
  .field::placeholder { color: rgba(122,160,210,0.36); }
  .field::selection { background: rgba(0,229,255,0.28); }
  textarea.field { resize: vertical; line-height: 1.55; word-break: break-all; min-height: 62px; }

  /* ── states ── */
  .op-loading { padding: 40px 0; text-align: center; font-size: 11px; letter-spacing: .2em; color: #67e8f9; animation: op-pulse 1.6s ease-in-out infinite; }
  .op-err { color: #fca5a5; border: 1px solid rgba(239,68,68,0.45); background: rgba(239,68,68,0.09); border-radius: 12px; padding: 12px 14px; font-size: 11px; line-height: 1.55; animation: op-rise .3s ease both; }
  .op-expired { display: flex; flex-direction: column; align-items: center; text-align: center; gap: 12px; padding: 34px 22px;
    border: 1px solid rgba(239,68,68,0.45); border-radius: 18px; background: linear-gradient(160deg, rgba(32,12,15,0.7), rgba(6,9,15,0.9));
    box-shadow: inset 0 0 40px rgba(239,68,68,0.07); animation: op-rise .4s ease both; }
  .op-exp-icon { font-size: 34px; color: #f87171; filter: drop-shadow(0 0 14px rgba(239,68,68,0.6)); animation: op-pulse 2s ease-in-out infinite; }
  .op-expired h2 { margin: 0; font-size: 19px; letter-spacing: .1em; color: #fca5a5; }
  .op-expired p { margin: 0; font-size: 12px; line-height: 1.6; max-width: 46ch; }
  .op-msg { font-size: 10.5px; line-height: 1.5; color: #67e8f9; border: 1px solid rgba(103,232,249,0.32); background: rgba(0,229,255,0.07); border-radius: 10px; padding: 9px 12px; animation: op-rise .28s ease both; }

  /* ── sections ── */
  .op-section { display: flex; flex-direction: column; gap: 11px; padding-top: 18px; border-top: 1px solid rgba(122,160,210,0.12);
    animation: op-rise .5s cubic-bezier(.2,.7,.1,1) both; }
  .op-section:nth-of-type(1) { animation-delay: .06s; }
  .op-section:nth-of-type(2) { animation-delay: .12s; }
  .op-section:nth-of-type(3) { animation-delay: .18s; }
  .op-section:nth-of-type(4) { animation-delay: .24s; }
  .op-section:nth-of-type(5) { animation-delay: .30s; }
  .op-title { margin: 0; font-size: 10px; font-weight: 700; letter-spacing: .24em; color: #67e8f9; }
  .op-section p { margin: 0; font-size: 11.5px; line-height: 1.6; }
  .op-kv { display: flex; align-items: baseline; justify-content: space-between; gap: 14px; padding: 8px 6px; margin: 0 -6px;
    border-bottom: 1px dashed rgba(122,160,210,0.12); border-radius: 6px; font-size: 11px; transition: background .18s ease; }
  .op-kv:hover { background: rgba(103,232,249,0.045); }
  .op-kv span { color: rgba(122,160,210,0.6); font-size: 8.5px; letter-spacing: .18em; }
  .op-kv b { color: #eef3f8; font-weight: 600; text-align: right; word-break: break-all; font-variant-numeric: tabular-nums; }
  .op-actions { display: flex; gap: 9px; flex-wrap: wrap; margin-top: 6px; }
  .op-row { display: flex; gap: 9px; align-items: center; flex-wrap: wrap; }
  .op-row .field { flex: 1; min-width: 150px; }
  .op-grid { display: grid; grid-template-columns: repeat(3, minmax(0,1fr)); gap: 9px; }

  /* ── TOTP ── */
  .op-badge { align-self: flex-start; font-size: 9px; font-weight: 700; letter-spacing: .18em; padding: 6px 12px; border-radius: 999px;
    border: 1px solid rgba(122,160,210,0.3); color: #9fb3c8; }
  .op-badge.on { color: #4ade80; border-color: rgba(34,197,94,0.5); background: rgba(34,197,94,0.1); box-shadow: 0 0 16px rgba(34,197,94,0.2); }
  .op-secret { position: relative; overflow: hidden; font-size: 15px; letter-spacing: .22em; color: #e9f6ff; text-align: center; padding: 15px 14px; border-radius: 13px;
    border: 1px dashed rgba(103,232,249,0.45); background: radial-gradient(120% 130% at 50% 0%, rgba(0,229,255,0.10), transparent 62%), rgba(3,6,11,0.72);
    word-break: break-all; box-shadow: inset 0 0 26px rgba(0,229,255,0.07); }
  .op-secret::after { content: ""; position: absolute; inset: 0; width: 45%; pointer-events: none;
    background: linear-gradient(100deg, transparent, rgba(103,232,249,0.13), transparent); animation: op-sweep 3.6s ease-in-out infinite; }
  .op-url { font-size: 9.5px; color: rgba(122,160,210,0.6); word-break: break-all; line-height: 1.5; }
  .op-codes { display: grid; grid-template-columns: repeat(auto-fill, minmax(110px,1fr)); gap: 7px; }
  .op-codes span { font-size: 11px; text-align: center; color: #fbbf24; background: rgba(245,158,11,0.09);
    border: 1px solid rgba(245,158,11,0.35); border-radius: 9px; padding: 8px 6px; letter-spacing: .1em; font-variant-numeric: tabular-nums;
    transition: transform .16s ease, box-shadow .16s ease, border-color .16s ease; }
  .op-codes span:hover { transform: translateY(-2px); border-color: rgba(245,158,11,0.7); box-shadow: 0 0 14px rgba(245,158,11,0.22); }

  /* ── key vault ── */
  .op-rawkey { position: relative; overflow: hidden; display: flex; flex-direction: column; gap: 9px; padding: 15px 16px; border-radius: 14px;
    border: 1px solid rgba(245,158,11,0.55); background: linear-gradient(120deg, rgba(245,158,11,0.14), rgba(3,6,11,0.75));
    box-shadow: 0 0 26px rgba(245,158,11,0.2); animation: op-rise .35s ease both; }
  .op-rawkey::before { content: ""; position: absolute; top: 0; left: 0; right: 0; height: 1px;
    background: linear-gradient(90deg, transparent, #fbbf24, transparent); }
  .op-rawkey span { font-size: 8.5px; font-weight: 700; letter-spacing: .22em; color: #fbbf24; }
  .op-rawkey code { font-size: 11px; color: #fde68a; word-break: break-all; line-height: 1.55; font-variant-numeric: tabular-nums; }
  .op-rawkey .btn-ghost { align-self: flex-start; }
  .op-check { display: inline-flex; align-items: center; gap: 7px; font-size: 9px; letter-spacing: .14em; color: #9fb3c8; cursor: pointer; white-space: nowrap; transition: color .18s; }
  .op-check:hover { color: #fbbf24; }
  .op-check input { accent-color: #f59e0b; width: 15px; height: 15px; cursor: pointer; }
  .op-list { display: flex; flex-direction: column; gap: 8px; max-height: 320px; overflow-y: auto; padding-right: 4px;
    scrollbar-width: thin; scrollbar-color: rgba(103,232,249,0.45) transparent; }
  .op-list::-webkit-scrollbar { width: 8px; }
  .op-list::-webkit-scrollbar-track { background: rgba(0,229,255,0.06); border-radius: 4px; }
  .op-list::-webkit-scrollbar-thumb { background: rgba(103,232,249,0.42); border-radius: 4px; }
  .op-list::-webkit-scrollbar-thumb:hover { background: rgba(103,232,249,0.7); }
  .op-key { display: grid; grid-template-columns: auto minmax(0,1fr) auto auto auto; gap: 10px; align-items: center;
    padding: 11px 13px; border: 1px solid rgba(122,160,210,0.14); border-radius: 12px; background: rgba(13,21,32,0.5);
    transition: border-color .2s, box-shadow .2s, transform .16s; }
  .op-key:hover { border-color: rgba(103,232,249,0.35); box-shadow: 0 0 16px rgba(0,229,255,0.1); transform: translateX(-2px); }
  .op-key-class { font-size: 8px; font-weight: 700; letter-spacing: .16em; padding: 4px 9px; border-radius: 999px; }
  .op-key-class.prod { color: #4ade80; border: 1px solid rgba(34,197,94,0.5); background: rgba(34,197,94,0.11); box-shadow: 0 0 12px rgba(34,197,94,0.18); }
  .op-key-class.dev { color: #0a0410; background: linear-gradient(90deg,#fbbf24,#f59e0b); border: 1px solid transparent; box-shadow: 0 0 16px rgba(245,158,11,0.4); animation: op-pulse 2.4s ease-in-out infinite; }
  .op-key-label { font-size: 11.5px; color: #eef3f8; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .op-key-fp { font-size: 9.5px; color: #67e8f9; font-variant-numeric: tabular-nums; }
  .op-key-exp { font-size: 9px; color: rgba(122,160,210,0.55); white-space: nowrap; }
  .op-key-ops { display: flex; gap: 6px; }
  .op-empty { font-size: 11px; color: rgba(122,160,210,0.5); padding: 14px 4px; }
  .op-devwarn { font-size: 9.5px; font-weight: 700; letter-spacing: .14em; line-height: 1.5; color: #0a0410;
    background: linear-gradient(90deg,#fbbf24,#f59e0b); border-radius: 11px; padding: 11px 14px; box-shadow: 0 0 24px rgba(245,158,11,0.35); }

  /* ── sessions ── */
  .op-sess { display: grid; grid-template-columns: auto minmax(0,1fr) auto auto; gap: 10px; align-items: center;
    padding: 11px 13px; border: 1px solid rgba(122,160,210,0.14); border-radius: 12px; background: rgba(13,21,32,0.5); font-size: 10.5px; color: #c4d0de;
    transition: border-color .2s, transform .16s; }
  .op-sess:hover { border-color: rgba(103,232,249,0.3); transform: translateX(-2px); }
  .op-sess-ua { color: rgba(122,160,210,0.6); font-size: 9.5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .op-sess-ts { color: rgba(122,160,210,0.55); font-size: 9px; white-space: nowrap; font-variant-numeric: tabular-nums; }

  .op-foot { text-align: center; font-size: 8px; letter-spacing: .22em; color: rgba(122,160,210,0.38); padding-top: 16px; border-top: 1px solid rgba(122,160,210,0.1); }

  @media (max-width: 760px) {
    .op-grid { grid-template-columns: 1fr; }
    .op-key { grid-template-columns: auto minmax(0,1fr); row-gap: 8px; }
    .op-key-fp, .op-key-exp, .op-key-ops { grid-column: 1 / -1; }
    .op-sess { grid-template-columns: minmax(0,1fr) auto; row-gap: 6px; }
    .op-sess-ua, .op-sess-ts { grid-column: 1 / -1; }
    .op-card { padding: 18px; border-radius: 17px; }
    .op-kv { flex-direction: column; gap: 3px; }
    .op-kv b { text-align: left; }
  }
  @media (prefers-reduced-motion: reduce) {
    .op-card, .op-section, .op-loading, .op-exp-icon, .op-key-class.dev, .spectral-text, .op-page::after,
    .op-secret::after, .op-err, .op-msg, .op-rawkey, .op-expired { animation: none; }
    .op-card, .op-section, .op-err, .op-msg, .op-rawkey, .op-expired { opacity: 1; filter: none; transform: none; }
    .op-key:hover, .op-sess:hover, .op-codes span:hover, .btn-ghost:hover:not(:disabled) { transform: none; }
  }
</style>
