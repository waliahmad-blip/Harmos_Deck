<script lang="ts">
  import ProvChip from "../components/ProvChip.svelte";
  // OperatorProfile — MANAGE ACCESS · the post-login identity surface.
  // TOTP 2FA setup/verify (RFC 6238, SHA1 possession factor = PROTOCOL_MANDATED),
  // API-key vault (PROD/DEV class badges, raw key shown once), active sessions,
  // and ML-DSA-87 proof-of-possession agent attestation. Fail-closed: a 401
  // clears the bearer and this surface refuses until re-authentication.
  import { onMount } from "svelte";
  import { gateway, api } from "../lib/api";
  import { go } from "../lib/router.svelte";
  import { gate } from "../lib/gateState.svelte";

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
  let permissions = $state<string[]>([]);
  let auditRows = $state<Record<string, unknown>[]>([]);
  let oldPass = $state("");
  let newPass = $state("");
  let confirmPass = $state("");
  let revokeOthersOnChange = $state(true);
  let passMsg = $state("");
  let passErr = $state("");
  let passBusy = $state(false);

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

  async function loadExtras(): Promise<void> {
    try { const p = await gateway.auth.permissions(); const r = (p as Record<string, unknown>).permissions; permissions = Array.isArray(r) ? r.map(String) : []; } catch { permissions = []; }
    try { const a = await gateway.auth.auditLog(); const r = (a as Record<string, unknown>).events ?? (a as Record<string, unknown>).logs ?? []; auditRows = Array.isArray(r) ? (r as Record<string, unknown>[]).slice(0, 20) : []; } catch { auditRows = []; }
  }
  async function onChangePassword(e: Event): Promise<void> {
    e.preventDefault(); passErr = ""; passMsg = "";
    if (newPass !== confirmPass) { passErr = "New passwords do not match."; return; }
    passBusy = true;
    try {
      await gateway.auth.changePassword({ old_password: oldPass, new_password: newPass });
      oldPass = ""; newPass = ""; confirmPass = "";
      passMsg = "Password updated.";
      if (revokeOthersOnChange) { await gateway.auth.logoutAll({}).catch(() => undefined); passMsg += " All sessions revoked — sign in again."; }
    } catch (ex) { passErr = ex instanceof Error ? ex.message : "Password change failed."; }
    finally { passBusy = false; }
  }
  async function onSignOut(): Promise<void> {
    await gateway.auth.logout({}).catch(() => undefined);
    api.clearToken(); gate.unlocked = false; go("/auth");
  }

  onMount(() => { void loadExtras(); void loadAll(); });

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
      <h1 class="font-display">MANAGE <span class="spectral-text">ACCESS</span> <ProvChip source={loading ? "sim" : expired || err ? "mock" : "live"} /></h1>
<p class="harmos-plain-sub" data-plain-subtitle="1">Manage your permissions, active devices, API keys, password, and recent activity.</p>

      <button data-nav class="btn-ghost btn-sm" type="button" onclick={() => go("/cockpit")}>← Q-DECK</button>
    </div>

    {#if expired}
      <div class="op-expired" role="alert">
        <span class="op-exp-icon">⚠</span>
        <h2 class="font-display">SESSION EXPIRED</h2>
        <p class="mono text-dim">The bearer was refused (401) and cleared. This surface fails closed — re-authenticate to continue.</p>
        <button data-nav class="btn-ghost proof btn-sm" type="button" onclick={() => go("/auth")}>RE-AUTHENTICATE</button>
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
        <textarea class="field mono" bind:value={popPubkey} placeholder="ML-DSA-87 public key: 5184 lowercase hex" rows="2" aria-label="public key"></textarea>
        <textarea class="field mono" bind:value={popSig} placeholder="signature hex over agent:enclave:nonce" rows="2" aria-label="signature"></textarea>
        <button class="btn-ghost proof btn-sm" type="button" disabled={popBusy || popPubkey.length !== 5184} onclick={popAttest}>{popBusy ? "ATTESTING…" : "ATTEST AGENT"}</button>
        {#if popMsg}<div class="op-msg mono">{popMsg}</div>{/if}
      </section>
    {/if}

    <div class="op-foot mono">USPTO #63/915,788 · HARMOS Q-DECK · FAIL-CLOSED ACCESS</div>
  
    <section class="op-section">
      <h2 class="op-title mono">PERMISSIONS & SESSION</h2>
      <div class="op-kv mono"><span>SCOPES</span><b>{permissions.length ? permissions.join(", ") : "none reported"}</b></div>
      <button type="button" class="btn-ghost btn-sm" onclick={() => void onSignOut()}>SIGN OUT</button>
    </section>
    <section class="op-section">
      <h2 class="op-title mono">CHANGE PASSWORD</h2>
      <form class="op-form" onsubmit={onChangePassword}>
        <input class="field mono" type="password" bind:value={oldPass} placeholder="Current password" autocomplete="current-password" required />
        <input class="field mono" type="password" bind:value={newPass} placeholder="New password" autocomplete="new-password" required />
        <input class="field mono" type="password" bind:value={confirmPass} placeholder="Confirm new password" autocomplete="new-password" required />
        <label class="mono"><input type="checkbox" bind:checked={revokeOthersOnChange} /> Revoke sessions on change</label>
        {#if passErr}<div class="op-err mono" role="alert">{passErr}</div>{/if}
        {#if passMsg}<div class="op-ok mono" role="status">{passMsg}</div>{/if}
        <button type="submit" class="btn-primary btn-sm" disabled={passBusy}>{passBusy ? "SAVING…" : "UPDATE PASSWORD"}</button>
      </form>
    </section>
    <section class="op-section">
      <h2 class="op-title mono">AUDIT LOG ({auditRows.length})</h2>
      {#if auditRows.length === 0}<p class="mono text-faint">No audit entries returned.</p>
      {:else}<ul class="op-audit mono">{#each auditRows as row, idx (idx)}<li>{String(row.action ?? row.event_type ?? "EVENT")} · {String(row.timestamp ?? row.created_at ?? "")}</li>{/each}</ul>{/if}
    </section>
</div>
</main>


<p class="a11y-status" role="status" aria-live="polite">{#if err}err{/if}</p>
<style>
  /* ═══ THE ACCESS VAULT — Flagship Sovereign Custody Stylesheet ═══ */
  .op-page {
    position: relative;
    min-height: 100vh;
    width: 100%;
    max-width: 1080px;
    margin: 0 auto;
    padding: clamp(18px, 2.8vh, 30px) clamp(16px, 3.8vw, 44px) 76px;
    background:
      /* Concentric optical calibration rings & central meridian */
      radial-gradient(circle at 50% 34%, transparent 290px, rgba(103, 232, 249, 0.045) 291px, transparent 292px),
      radial-gradient(circle at 50% 34%, transparent 430px, rgba(168, 85, 247, 0.035) 431px, transparent 432px),
      linear-gradient(rgba(103, 232, 249, 0.03), rgba(103, 232, 249, 0.03)) 50% 0 / 1px 100% no-repeat;
    color: var(--ink-hi);
    z-index: 0;
  }

  /* Deep void cyan-violet-emerald aurora field */
  .op-page::before {
    content: "";
    position: fixed;
    inset: -20%;
    z-index: -2;
    pointer-events: none;
    filter: blur(95px);
    background:
      radial-gradient(38% 30% at 18% 20%, rgba(0, 229, 255, 0.12), transparent 70%),
      radial-gradient(34% 28% at 84% 24%, rgba(168, 85, 247, 0.10), transparent 70%),
      radial-gradient(40% 32% at 50% 95%, rgba(34, 197, 94, 0.07), transparent 70%);
  }

  /* Perspective cyber-grid substrate floor — continuous with Threshold */
  .op-page::after {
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
    animation: op-floor 7s linear infinite;
  }

  @keyframes op-floor {
    to { background-position: 0 34px, 0 0; }
  }

  @keyframes op-enter {
    from { opacity: 0; transform: translateY(10px); }
    to { opacity: 1; transform: none; }
  }

  @keyframes op-beam {
    0% { background-position: 0% 50%; }
    100% { background-position: 200% 50%; }
  }

  @keyframes op-pulse {
    0%, 100% { opacity: 0.55; }
    50% { opacity: 1; }
  }

  .mono { font-family: 'JetBrains Mono', monospace; }
  .font-display { font-family: 'Orbitron', sans-serif; }
  .text-dim { color: var(--sc-slate-66); }
  .text-faint { color: rgba(148, 182, 226, 0.56); }
  .text-proof { color: var(--acc-soft); }
  .text-intel { color: var(--ok-soft); }

  .spectral-text {
    background: linear-gradient(92deg, var(--acc-soft), var(--harmos) 35%, var(--violet-soft) 68%, var(--ok-soft), var(--acc-soft));
    background-size: 220% 100%;
    -webkit-background-clip: text;
    background-clip: text;
    -webkit-text-fill-color: transparent;
    animation: op-beam 9s linear infinite;
  }

  /* ── milled-obsidian custody vault chassis ── */
  .op-card {
    position: relative;
    overflow: hidden;
    border-radius: 22px;
    padding: clamp(20px, 3vw, 30px) clamp(20px, 3vw, 30px) 34px;
    display: flex;
    flex-direction: column;
    gap: 18px;
    border: 1px solid rgba(103, 232, 249, 0.28);
    background:
      /* Viewfinder corner brackets */
      linear-gradient(rgba(103, 232, 249, 0.65), rgba(103, 232, 249, 0.65)) 10px 10px / 10px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.65), rgba(103, 232, 249, 0.65)) 10px 10px / 1.5px 10px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.65), rgba(103, 232, 249, 0.65)) calc(100% - 10px) 10px / 10px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.65), rgba(103, 232, 249, 0.65)) calc(100% - 10px) 10px / 1.5px 10px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.65), rgba(103, 232, 249, 0.65)) 10px calc(100% - 10px) / 10px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.65), rgba(103, 232, 249, 0.65)) 10px calc(100% - 10px) / 1.5px 10px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.65), rgba(103, 232, 249, 0.65)) calc(100% - 10px) calc(100% - 10px) / 10px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.65), rgba(103, 232, 249, 0.65)) calc(100% - 10px) calc(100% - 10px) / 1.5px 10px no-repeat,
      radial-gradient(85% 38% at 50% 0%, rgba(0, 229, 255, 0.1), transparent 72%),
      linear-gradient(168deg, rgba(13, 21, 34, 0.92), rgba(5, 9, 15, 0.98));
    backdrop-filter: blur(18px);
    -webkit-backdrop-filter: blur(18px);
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.13),
      inset 0 0 0 1px rgba(255, 255, 255, 0.03),
      inset 0 0 46px rgba(0, 0, 0, 0.45),
      0 26px 66px rgba(0, 0, 0, 0.58);
    animation: op-enter 0.45s cubic-bezier(0.22, 1, 0.36, 1) both;
  }

  /* Animated multi-wavelength top spectral beam */
  .op-card::before {
    content: "";
    position: absolute;
    top: 0;
    left: 24px;
    right: 24px;
    height: 1.5px;
    background: linear-gradient(90deg, transparent, var(--harmos), var(--noorix), var(--ok), var(--harmos), transparent);
    background-size: 200% 100%;
    opacity: 0.9;
    animation: op-beam 7s linear infinite;
  }

  /* Engraved bottom subsystem watermark */
  .op-card::after {
    content: "CHAMBER 05 // OPERATOR CUSTODY VAULT · v3.0";
    position: absolute;
    bottom: 9px;
    right: 26px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 6.5px;
    letter-spacing: 0.2em;
    color: rgba(148, 182, 226, 0.42);
    pointer-events: none;
  }

  .op-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 14px;
    flex-wrap: wrap;
    padding-bottom: 14px;
    border-bottom: 1px solid rgba(122, 160, 210, 0.14);
  }

  .op-head h1 {
    margin: 0;
    font-size: clamp(22px, 3.5vw, 32px);
    letter-spacing: 0.05em;
    color: var(--sc-azure-98);
  }

  /* ── keycap-beveled triggers & recessed fields ── */
  .btn-ghost {
    position: relative;
    overflow: hidden;
    font: inherit;
    font-family: 'JetBrains Mono', monospace;
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 0.16em;
    color: var(--sc-azure-75);
    background: rgba(6, 11, 18, 0.86);
    border: 1px solid rgba(122, 160, 210, 0.28);
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.08),
      inset 0 -1px 0 rgba(0, 0, 0, 0.5);
    border-radius: 10px;
    padding: 9px 14px;
    cursor: pointer;
    transition: border-color 0.2s ease, color 0.2s ease, box-shadow 0.2s ease, transform 0.15s ease, background 0.2s ease;
    white-space: nowrap;
  }

  .btn-ghost:hover:not(:disabled),
  .btn-ghost:focus-visible:not(:disabled) {
    outline: none;
    color: var(--acc-soft);
    border-color: rgba(103, 232, 249, 0.6);
    background: rgba(10, 18, 30, 0.94);
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.14),
      0 0 18px rgba(0, 229, 255, 0.22);
    transform: translateY(-1px);
  }

  .btn-ghost:active:not(:disabled) {
    transform: translateY(1px) scale(0.985);
  }

  .btn-ghost:disabled {
    opacity: 0.4;
    cursor: not-allowed;
  }

  .btn-ghost.proof {
    color: var(--bg-abyss);
    background: linear-gradient(90deg, var(--sc-azure-82), var(--acc-soft), var(--harmos));
    border: none;
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.48),
      0 6px 24px rgba(0, 229, 255, 0.34);
  }

  .btn-ghost.proof::after {
    content: "";
    position: absolute;
    inset: 0;
    background: linear-gradient(110deg, transparent 25%, rgba(255, 255, 255, 0.48) 50%, transparent 75%);
    transform: translateX(-120%);
    transition: transform 0.55s ease;
    pointer-events: none;
  }

  .btn-ghost.proof:hover:not(:disabled)::after {
    transform: translateX(120%);
  }

  .btn-ghost.proof:hover:not(:disabled),
  .btn-ghost.proof:focus-visible:not(:disabled) {
    box-shadow: 0 10px 38px rgba(0, 229, 255, 0.52);
    color: var(--bg-abyss);
    filter: brightness(1.05);
  }

  .btn-ghost.op-danger {
    color: var(--bad-pale);
    border-color: rgba(239, 68, 68, 0.4);
    background: rgba(28, 10, 14, 0.74);
  }

  .btn-ghost.op-danger:hover:not(:disabled),
  .btn-ghost.op-danger:focus-visible:not(:disabled) {
    color: var(--sc-tone-89-2);
    border-color: rgba(239, 68, 68, 0.74);
    background: rgba(239, 68, 68, 0.15);
    box-shadow: 0 0 18px rgba(239, 68, 68, 0.26);
  }

  .btn-sm {
    font-size: 8.5px;
    padding: 8px 12px;
  }

  .field {
    width: 100%;
    box-sizing: border-box;
    font: inherit;
    font-family: 'JetBrains Mono', monospace;
    font-size: 12px;
    color: var(--ink-white);
    background: rgba(2, 4, 8, 0.88);
    border: 1px solid rgba(122, 160, 210, 0.24);
    box-shadow: inset 0 2px 10px rgba(0, 0, 0, 0.56);
    border-radius: 11px;
    padding: 11px 14px;
    outline: none;
    transition: border-color 0.2s ease, box-shadow 0.2s ease, background 0.2s ease;
  }

  .field:not(:placeholder-shown) {
    border-color: rgba(103, 232, 249, 0.4);
    background: rgba(3, 7, 13, 0.92);
  }

  .field:focus {
    border-color: var(--harmos);
    box-shadow:
      inset 0 2px 10px rgba(0, 0, 0, 0.56),
      0 0 0 3px rgba(0, 229, 255, 0.14);
  }

  .field::placeholder {
    color: rgba(148, 182, 226, 0.36);
  }

  textarea.field {
    resize: vertical;
    line-height: 1.55;
    word-break: break-all;
    scrollbar-width: thin;
    scrollbar-color: rgba(103, 232, 249, 0.35) transparent;
  }

  textarea.field::-webkit-scrollbar,
  .op-list::-webkit-scrollbar {
    width: 6px;
  }

  textarea.field::-webkit-scrollbar-thumb,
  .op-list::-webkit-scrollbar-thumb {
    background: rgba(103, 232, 249, 0.35);
    border-radius: 999px;
  }

  /* ── system states ── */
  .op-loading {
    padding: 44px 0;
    text-align: center;
    font-size: 10.5px;
    letter-spacing: 0.22em;
    color: var(--acc-soft);
    animation: op-pulse 1.6s ease-in-out infinite;
  }

  .op-err {
    display: flex;
    flex-direction: column;
    gap: 4px;
    color: var(--bad-pale);
    border: 1px solid rgba(239, 68, 68, 0.46);
    border-left: 3px solid var(--bad);
    background:
      repeating-linear-gradient(
        -45deg,
        rgba(239, 68, 68, 0.05) 0 4px,
        transparent 4px 10px
      ),
      rgba(239, 68, 68, 0.1);
    border-radius: 12px;
    padding: 12px 14px;
    font-size: 10.5px;
    line-height: 1.55;
    animation: op-enter 0.3s ease both;
  }

  .op-err::before {
    content: "⚠ VAULT FAULT";
    font-size: 7.5px;
    font-weight: 700;
    letter-spacing: 0.2em;
    color: var(--bad-soft);
  }

  .op-expired {
    position: relative;
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    gap: 12px;
    padding: 36px 24px;
    border: 1px solid rgba(239, 68, 68, 0.48);
    border-radius: 18px;
    background:
      linear-gradient(rgba(248, 113, 113, 0.58), rgba(248, 113, 113, 0.58)) 9px 9px / 8px 1.5px no-repeat,
      linear-gradient(rgba(248, 113, 113, 0.58), rgba(248, 113, 113, 0.58)) 9px 9px / 1.5px 8px no-repeat,
      linear-gradient(rgba(248, 113, 113, 0.58), rgba(248, 113, 113, 0.58)) calc(100% - 9px) 9px / 8px 1.5px no-repeat,
      linear-gradient(rgba(248, 113, 113, 0.58), rgba(248, 113, 113, 0.58)) calc(100% - 9px) 9px / 1.5px 8px no-repeat,
      linear-gradient(rgba(248, 113, 113, 0.58), rgba(248, 113, 113, 0.58)) 9px calc(100% - 9px) / 8px 1.5px no-repeat,
      linear-gradient(rgba(248, 113, 113, 0.58), rgba(248, 113, 113, 0.58)) 9px calc(100% - 9px) / 1.5px 8px no-repeat,
      linear-gradient(rgba(248, 113, 113, 0.58), rgba(248, 113, 113, 0.58)) calc(100% - 9px) calc(100% - 9px) / 8px 1.5px no-repeat,
      linear-gradient(rgba(248, 113, 113, 0.58), rgba(248, 113, 113, 0.58)) calc(100% - 9px) calc(100% - 9px) / 1.5px 8px no-repeat,
      repeating-linear-gradient(
        -45deg,
        rgba(239, 68, 68, 0.045) 0 4px,
        transparent 4px 10px
      ),
      linear-gradient(160deg, rgba(32, 12, 15, 0.8), rgba(5, 8, 14, 0.95));
  }

  .op-exp-icon {
    font-size: 34px;
    color: var(--bad-soft);
    filter: drop-shadow(0 0 14px rgba(239, 68, 68, 0.6));
  }

  .op-expired h2 {
    margin: 0;
    font-size: 19px;
    letter-spacing: 0.1em;
    color: var(--bad-pale);
  }

  .op-expired p {
    margin: 0;
    font-size: 12px;
    line-height: 1.6;
    max-width: 46ch;
  }

  .op-msg {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    font-size: 10px;
    letter-spacing: 0.06em;
    line-height: 1.5;
    color: var(--acc-soft);
    border: 1px solid rgba(103, 232, 249, 0.36);
    background: rgba(0, 229, 255, 0.08);
    border-radius: 10px;
    padding: 9px 13px;
    animation: op-enter 0.28s ease both;
  }

  .op-msg::before {
    content: "◈";
    font-size: 10px;
    color: var(--harmos);
  }

  /* ── staggered modular custody sub-chambers ── */
  .op-section {
    display: flex;
    flex-direction: column;
    gap: 12px;
    padding: 18px 20px;
    border-radius: 16px;
    background:
      radial-gradient(75% 45% at 0% 0%, rgba(0, 229, 255, 0.045), transparent 70%),
      rgba(3, 6, 11, 0.68);
    border: 1px solid rgba(122, 160, 210, 0.15);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.05);
    transition: border-color 0.25s ease, box-shadow 0.25s ease;
    animation: op-enter 0.45s cubic-bezier(0.22, 1, 0.36, 1) both;
  }

  .op-section:nth-of-type(1) { animation-delay: 0.04s; }
  .op-section:nth-of-type(2) { animation-delay: 0.09s; }
  .op-section:nth-of-type(3) { animation-delay: 0.14s; }
  .op-section:nth-of-type(4) { animation-delay: 0.19s; }
  .op-section:nth-of-type(5) { animation-delay: 0.24s; }

  .op-section:hover,
  .op-section:focus-within {
    border-color: rgba(103, 232, 249, 0.32);
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.08),
      0 10px 28px rgba(0, 0, 0, 0.32);
  }

  .op-title {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    margin: 0;
    font-size: 9.5px;
    font-weight: 700;
    letter-spacing: 0.24em;
    color: var(--acc-soft);
    padding-bottom: 9px;
    border-bottom: 1px solid rgba(122, 160, 210, 0.11);
  }

  .op-title::before {
    content: "◈";
    font-size: 9.5px;
    color: var(--harmos);
    filter: drop-shadow(0 0 6px rgba(0, 229, 255, 0.55));
  }

  .op-section p {
    margin: 0;
    font-size: 11.5px;
    line-height: 1.62;
  }

  .op-kv {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 14px;
    padding: 7px 4px;
    border-bottom: 1px dashed rgba(122, 160, 210, 0.14);
    font-size: 11px;
  }

  .op-kv span {
    color: rgba(148, 182, 226, 0.66);
    font-size: 8px;
    font-weight: 700;
    letter-spacing: 0.18em;
  }

  .op-kv b {
    color: var(--sc-azure-98);
    font-weight: 600;
    text-align: right;
    word-break: break-all;
    font-variant-numeric: tabular-nums;
    padding: 3.5px 9.5px;
    border-radius: 7px;
    background: rgba(2, 4, 8, 0.82);
    border: 1px solid rgba(122, 160, 210, 0.18);
  }

  .op-actions {
    display: flex;
    gap: 9px;
    flex-wrap: wrap;
    margin-top: 4px;
  }

  .op-row {
    display: flex;
    gap: 9px;
    align-items: center;
    flex-wrap: wrap;
  }

  .op-row .field {
    flex: 1;
    min-width: 150px;
  }

  .op-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 9px;
  }

  /* ── TOTP possession factor ── */
  .op-badge {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    align-self: flex-start;
    font-size: 8.5px;
    font-weight: 700;
    letter-spacing: 0.18em;
    padding: 6px 12px;
    border-radius: 999px;
    border: 1px solid rgba(122, 160, 210, 0.28);
    background: rgba(4, 8, 14, 0.8);
    color: var(--sc-azure-70);
  }

  .op-badge::before {
    content: "";
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: rgba(122, 160, 210, 0.45);
  }

  .op-badge.on {
    color: var(--ok-soft);
    border-color: rgba(34, 197, 94, 0.52);
    background: rgba(34, 197, 94, 0.12);
    box-shadow: 0 0 18px rgba(34, 197, 94, 0.24);
  }

  .op-badge.on::before {
    background: var(--ok);
    box-shadow: 0 0 8px var(--ok);
    animation: op-pulse 2s ease-in-out infinite;
  }

  .op-secret {
    position: relative;
    font-size: 15px;
    font-weight: 700;
    letter-spacing: 0.22em;
    color: var(--sc-azure-97-3);
    text-align: center;
    padding: 25px 16px 16px;
    border-radius: 13px;
    border: 1px dashed rgba(103, 232, 249, 0.48);
    background:
      linear-gradient(rgba(103, 232, 249, 0.55), rgba(103, 232, 249, 0.55)) 7px 7px / 7px 1px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.55), rgba(103, 232, 249, 0.55)) 7px 7px / 1px 7px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.55), rgba(103, 232, 249, 0.55)) calc(100% - 7px) calc(100% - 7px) / 7px 1px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.55), rgba(103, 232, 249, 0.55)) calc(100% - 7px) calc(100% - 7px) / 1px 7px no-repeat,
      repeating-linear-gradient(
        -45deg,
        rgba(103, 232, 249, 0.028) 0 4px,
        transparent 4px 10px
      ),
      radial-gradient(120% 130% at 50% 0%, rgba(0, 229, 255, 0.12), transparent 64%),
      rgba(2, 4, 8, 0.88);
    word-break: break-all;
    box-shadow: inset 0 0 30px rgba(0, 229, 255, 0.09);
  }

  .op-secret::before {
    content: "TOTP SEED // SECRET KEY";
    position: absolute;
    top: 7px;
    left: 14px;
    font-size: 6.5px;
    letter-spacing: 0.2em;
    color: rgba(103, 232, 249, 0.65);
  }

  .op-url {
    font-size: 9.5px;
    color: rgba(148, 182, 226, 0.64);
    word-break: break-all;
    line-height: 1.5;
    padding: 8px 11px;
    border-radius: 9px;
    background: rgba(2, 4, 8, 0.74);
    border: 1px solid rgba(122, 160, 210, 0.14);
  }

  .op-codes {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(114px, 1fr));
    gap: 7px;
  }

  .op-codes span {
    font-size: 11px;
    font-weight: 700;
    text-align: center;
    color: var(--warn-pale);
    background:
      repeating-linear-gradient(
        -45deg,
        rgba(245, 158, 11, 0.045) 0 3px,
        transparent 3px 8px
      ),
      rgba(245, 158, 11, 0.095);
    border: 1px solid rgba(245, 158, 11, 0.38);
    border-radius: 9px;
    padding: 8px 6px;
    letter-spacing: 0.11em;
    font-variant-numeric: tabular-nums;
    transition: border-color 0.2s ease, transform 0.15s ease, box-shadow 0.2s ease;
  }

  .op-codes span:hover {
    border-color: var(--warn-hi);
    box-shadow: 0 0 14px rgba(245, 158, 11, 0.24);
    transform: translateY(-1px);
  }

  /* ── key vault & shown-once custody alert ── */
  .op-rawkey {
    position: relative;
    display: flex;
    flex-direction: column;
    gap: 9px;
    padding: 16px 18px;
    border-radius: 14px;
    border: 1px solid rgba(245, 158, 11, 0.56);
    border-left: 3px solid var(--aegis);
    background:
      repeating-linear-gradient(
        -45deg,
        rgba(245, 158, 11, 0.045) 0 4px,
        transparent 4px 10px
      ),
      linear-gradient(120deg, rgba(245, 158, 11, 0.16), rgba(3, 6, 11, 0.9));
    box-shadow: 0 0 30px rgba(245, 158, 11, 0.24);
    animation: op-enter 0.35s cubic-bezier(0.22, 1, 0.36, 1) both;
  }

  .op-rawkey span {
    font-size: 8px;
    font-weight: 700;
    letter-spacing: 0.22em;
    color: var(--warn-hi);
  }

  .op-rawkey code {
    font-size: 11px;
    color: var(--sc-tone-89);
    background: rgba(2, 4, 8, 0.82);
    border: 1px solid rgba(245, 158, 11, 0.3);
    border-radius: 8px;
    padding: 8px 11px;
    word-break: break-all;
    line-height: 1.55;
  }

  .op-rawkey .btn-ghost {
    align-self: flex-start;
  }

  .op-check {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    font-size: 8.5px;
    font-weight: 700;
    letter-spacing: 0.15em;
    color: var(--sc-azure-77);
    padding: 8px 12px;
    border-radius: 10px;
    border: 1px solid rgba(122, 160, 210, 0.22);
    background: rgba(4, 8, 14, 0.8);
    cursor: pointer;
    white-space: nowrap;
    transition: border-color 0.2s ease, color 0.2s ease;
  }

  .op-check:hover,
  .op-check:focus-within {
    border-color: rgba(245, 158, 11, 0.48);
    color: var(--warn-pale);
  }

  .op-check input {
    accent-color: var(--aegis);
    width: 14px;
    height: 14px;
    cursor: pointer;
  }

  .op-list {
    display: flex;
    flex-direction: column;
    gap: 8px;
    max-height: 320px;
    overflow-y: auto;
    padding-right: 4px;
    scrollbar-width: thin;
    scrollbar-color: rgba(103, 232, 249, 0.35) transparent;
  }

  .op-key {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) auto auto auto;
    gap: 10px;
    align-items: center;
    padding: 11px 14px;
    border: 1px solid rgba(122, 160, 210, 0.16);
    border-left: 2.5px solid rgba(103, 232, 249, 0.45);
    border-radius: 12px;
    background: rgba(5, 9, 16, 0.82);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.045);
    transition: border-color 0.2s ease, box-shadow 0.2s ease, background 0.2s ease, transform 0.18s ease;
  }

  .op-key:hover {
    border-color: rgba(103, 232, 249, 0.48);
    border-left-color: var(--harmos);
    background: rgba(8, 14, 24, 0.92);
    box-shadow: 0 6px 20px rgba(0, 0, 0, 0.35);
    transform: translateX(3px);
  }

  .op-key-class {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    font-size: 7.5px;
    font-weight: 700;
    letter-spacing: 0.16em;
    padding: 4px 9px;
    border-radius: 999px;
  }

  .op-key-class.prod {
    color: var(--ok-soft);
    border: 1px solid rgba(34, 197, 94, 0.5);
    background: rgba(34, 197, 94, 0.12);
    box-shadow: 0 0 12px rgba(34, 197, 94, 0.2);
  }

  .op-key-class.prod::before {
    content: "";
    width: 5px;
    height: 5px;
    border-radius: 50%;
    background: var(--ok);
    box-shadow: 0 0 6px var(--ok);
  }

  .op-key-class.dev {
    color: var(--sc-tone-2);
    background: linear-gradient(90deg, var(--warn-soft), var(--aegis));
    border: none;
    box-shadow: 0 0 16px rgba(245, 158, 11, 0.4);
  }

  .op-key-label {
    font-size: 11.5px;
    font-weight: 600;
    color: var(--ink-white);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .op-key-fp {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    font-size: 9.5px;
    color: var(--acc-soft);
    background: rgba(0, 229, 255, 0.08);
    border: 1px solid rgba(0, 229, 255, 0.22);
    border-radius: 6px;
    padding: 3px 8px;
    font-variant-numeric: tabular-nums;
  }

  .op-key-fp::before {
    content: "FP";
    font-size: 7px;
    letter-spacing: 0.14em;
    color: rgba(148, 182, 226, 0.66);
    padding-right: 4px;
    border-right: 1px solid rgba(103, 232, 249, 0.22);
  }

  .op-key-exp {
    font-size: 8.5px;
    color: rgba(148, 182, 226, 0.6);
    white-space: nowrap;
    font-variant-numeric: tabular-nums;
  }

  .op-key-ops {
    display: flex;
    gap: 6px;
  }

  .op-empty {
    font-size: 11px;
    color: rgba(148, 182, 226, 0.58);
    padding: 14px 16px;
    border-radius: 11px;
    border: 1px dashed rgba(122, 160, 210, 0.18);
    background: rgba(2, 4, 8, 0.6);
  }

  .op-devwarn {
    display: flex;
    flex-direction: column;
    gap: 3px;
    font-size: 9.5px;
    font-weight: 700;
    letter-spacing: 0.13em;
    line-height: 1.5;
    color: var(--warn-pale);
    border: 1px solid rgba(245, 158, 11, 0.52);
    border-left: 3px solid var(--aegis);
    background:
      repeating-linear-gradient(
        -45deg,
        rgba(245, 158, 11, 0.06) 0 4px,
        transparent 4px 10px
      ),
      rgba(245, 158, 11, 0.12);
    border-radius: 11px;
    padding: 11px 14px;
    box-shadow: 0 0 22px rgba(245, 158, 11, 0.22);
  }

  .op-devwarn::before {
    content: "⚠ DEV CREDENTIAL PRESENT";
    font-size: 7.5px;
    letter-spacing: 0.2em;
    color: var(--warn-hi);
  }

  /* ── active custody sessions ── */
  .op-sess {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) auto auto;
    gap: 10px;
    align-items: center;
    padding: 11px 14px;
    border: 1px solid rgba(122, 160, 210, 0.16);
    border-left: 2.5px solid rgba(34, 197, 94, 0.48);
    border-radius: 12px;
    background: rgba(5, 9, 16, 0.82);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.045);
    font-size: 10.5px;
    color: var(--sc-azure-84);
    transition: border-color 0.2s ease, box-shadow 0.2s ease, background 0.2s ease, transform 0.18s ease;
  }

  .op-sess:hover {
    border-color: rgba(34, 197, 94, 0.46);
    border-left-color: var(--ok);
    background: rgba(8, 14, 24, 0.92);
    box-shadow: 0 6px 20px rgba(0, 0, 0, 0.35);
    transform: translateX(3px);
  }

  .op-sess-ua {
    color: rgba(148, 182, 226, 0.64);
    font-size: 9.5px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .op-sess-ts {
    color: rgba(148, 182, 226, 0.6);
    font-size: 8.5px;
    white-space: nowrap;
    font-variant-numeric: tabular-nums;
  }

  .op-foot {
    text-align: center;
    font-size: 8px;
    letter-spacing: 0.22em;
    color: rgba(148, 182, 226, 0.46);
    padding-top: 14px;
    border-top: 1px solid rgba(122, 160, 210, 0.1);
  }

  /* ── responsive ── */
  @media (max-width: 760px) {
    .op-grid { grid-template-columns: 1fr; }
    .op-key { grid-template-columns: auto minmax(0, 1fr); row-gap: 8px; }
    .op-key-fp, .op-key-exp, .op-key-ops { grid-column: 1 / -1; }
    .op-sess { grid-template-columns: minmax(0, 1fr) auto; row-gap: 6px; }
    .op-sess-ua, .op-sess-ts { grid-column: 1 / -1; }
    .op-card { padding: 18px 18px 32px; border-radius: 18px; }
    .op-section { padding: 14px 15px; }
  }

  /* ── reduced motion ── */
  @media (prefers-reduced-motion: reduce) {
    .op-card, .op-card::before, .spectral-text, .op-loading, .op-section, .op-err, .op-msg, .op-rawkey, .op-badge.on::before, .op-page::after {
      animation: none;
    }
    .op-card, .op-section, .op-err, .op-msg, .op-rawkey {
      opacity: 1;
      transform: none;
    }
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  input:focus-visible, textarea:focus-visible { outline: 2px solid var(--acc, #00e5ff); outline-offset: 1px; }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); clip-path: inset(50%); white-space: nowrap; }
.op-ok{color:var(--intel);font-size:11px}.op-audit{list-style:none;padding:0;margin:0;display:grid;gap:4px;font-size:10.5px}
</style>
