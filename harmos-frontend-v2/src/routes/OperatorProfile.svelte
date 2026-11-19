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
  .op-page { min-height: 100vh; display: flex; align-items: flex-start; justify-content: center; padding: 40px 18px; background: #020406; }
  .op-card { width: 100%; max-width: 760px; padding: 28px; display: flex; flex-direction: column; gap: 20px; }
  .op-head { display: flex; align-items: center; justify-content: space-between; gap: 14px; }
  .op-head h1 { font-size: 26px; margin: 0; }
  .op-section { border: 1px solid rgba(122,160,210,0.14); border-radius: 12px; padding: 18px; display: flex; flex-direction: column; gap: 10px; }
  .op-title { font-size: 11px; letter-spacing: 0.16em; color: #78aaff; margin: 0 0 4px; }
  .op-kv { display: flex; justify-content: space-between; gap: 12px; font-size: 11px; color: #5f7ea3; }
  .op-kv b { color: #e8ecf1; }
  .op-actions { display: flex; gap: 10px; flex-wrap: wrap; margin-top: 6px; }
  .op-row { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; }
  .op-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }
  .field { background: rgba(2,4,6,0.6); border: 1px solid rgba(122,160,210,0.2); border-radius: 8px; color: #e8ecf1; padding: 9px 11px; font-size: 12px; width: 100%; }
  .op-row .field { flex: 1; min-width: 120px; }
  .op-check { display: inline-flex; align-items: center; gap: 6px; font-size: 10px; color: #fbbf24; letter-spacing: 0.08em; }
  .op-badge { font-size: 10px; letter-spacing: 0.12em; padding: 5px 10px; border-radius: 6px; width: fit-content; }
  .op-badge.on { color: #22c55e; border: 1px solid rgba(34,197,94,0.5); background: rgba(34,197,94,0.08); }
  .op-secret { font-size: 15px; letter-spacing: 0.18em; color: #00e5ff; background: rgba(0,229,255,0.06); border: 1px solid rgba(0,229,255,0.3); border-radius: 8px; padding: 10px; word-break: break-all; }
  .op-url { font-size: 9px; color: #5f7ea3; word-break: break-all; }
  .op-codes { display: grid; grid-template-columns: repeat(5, 1fr); gap: 6px; font-size: 11px; color: #fbbf24; }
  .op-codes span { border: 1px solid rgba(245,158,11,0.3); border-radius: 5px; padding: 4px; text-align: center; }
  .op-msg { font-size: 10px; color: #78aaff; letter-spacing: 0.06em; }
  .op-err { font-size: 10px; color: #fca5a5; border: 1px solid rgba(239,68,68,0.5); border-radius: 8px; padding: 9px 11px; background: rgba(239,68,68,0.08); }
  .op-rawkey { display: flex; flex-direction: column; gap: 7px; border: 1px solid rgba(245,158,11,0.5); border-radius: 8px; padding: 12px; background: rgba(245,158,11,0.06); }
  .op-rawkey code { font-size: 11px; color: #fbbf24; word-break: break-all; }
  .op-list { display: flex; flex-direction: column; gap: 7px; }
  .op-key, .op-sess { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; font-size: 10px; border: 1px solid rgba(122,160,210,0.12); border-radius: 8px; padding: 8px 10px; }
  .op-key-class { font-size: 9px; letter-spacing: 0.1em; padding: 2px 7px; border-radius: 5px; }
  .op-key-class.prod { color: #22c55e; border: 1px solid rgba(34,197,94,0.5); }
  .op-key-class.dev { color: #fbbf24; border: 1px solid rgba(245,158,11,0.6); background: rgba(245,158,11,0.1); }
  .op-key-label { color: #e8ecf1; }
  .op-key-fp, .op-key-exp, .op-sess-ua, .op-sess-ts { color: #5f7ea3; }
  .op-key-ops { margin-left: auto; display: flex; gap: 6px; }
  .op-sess button { margin-left: auto; }
  .op-devwarn { font-size: 9px; letter-spacing: 0.08em; color: #fbbf24; border: 1px solid rgba(245,158,11,0.5); border-radius: 7px; padding: 7px 10px; background: rgba(245,158,11,0.08); }
  .op-empty { font-size: 10px; color: #5f7ea3; padding: 10px; border: 1px dashed rgba(122,160,210,0.2); border-radius: 8px; }
  .op-expired { display: flex; flex-direction: column; align-items: center; gap: 12px; text-align: center; padding: 30px 16px; border: 1px solid rgba(239,68,68,0.5); border-radius: 12px; background: rgba(239,68,68,0.06); }
  .op-exp-icon { font-size: 34px; color: #ef4444; }
  .op-expired h2 { margin: 0; color: #fca5a5; }
  .op-loading { font-size: 11px; color: #5f7ea3; letter-spacing: 0.12em; padding: 20px; }
  .op-danger { color: #fca5a5 !important; border-color: rgba(239,68,68,0.5) !important; }
  .op-foot { font-size: 8px; letter-spacing: 0.12em; color: #3a4a5f; text-align: center; }
  @media (max-width: 620px) { .op-grid { grid-template-columns: 1fr; } .op-codes { grid-template-columns: repeat(2, 1fr); } }
</style>
