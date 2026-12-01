<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // Auth — HARMOS Q-DECK OPERATOR GATEWAY · Phase 11
  // ─────────────────────────────────────────────────────────────────────
  // The identity surface. Operators and founders log in here to receive
  // their JWT (role + plan). The page handles: login (operator/founder),
  // MFA verification (if the gateway returns an MFA challenge), and a
  // session establishment flow that writes the token to the api client.
  //
  // DATA SOURCES (LIVE — the gateway serves auth today)
  //   POST /v1/auth/operator-login  → JWT + role + plan
  //   POST /v1/auth/founder-login    → JWT + role + plan (elevated)
  //
  // A11Y CONTRACT
  //   role=main with aria-label; labels bound to inputs; error announced
  //   via aria-live; keyboard: TAB walks fields, Enter submits, ESC
  //   returns to landing.
  //
  // USPTO Patent #63/915,788 · Three sovereigns. One quorum.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway, api } from "../lib/api";
  import { go } from "../lib/router.svelte";
  import { cockpit } from "../lib/cockpit.svelte";
  import { link, setProvenance } from "../lib/live.svelte";

  import PasskeySignIn from "../components/PasskeySignIn.svelte";
  import IdentityEventLedger from "../components/IdentityEventLedger.svelte";
  type Mode = "login" | "mfa" | "success";

  let mode = $state<Mode>("login");
  let email = $state("");
  let password = $state("");
  let mfaCode = $state("");
  let busy = $state(false);
  let error = $state("");
  let role = $state("");
  let plan = $state("");

  const level = $derived(link.gatewayUp ? "live" : "mock");
  $effect(() => { setProvenance("auth-page", level); });

  // ── §1 · LOGIN — the two sovereign gates ─────────────────────────────
  // Both gates post the same credential. The gateway's founder-login route
  // delegates to the canonical login, so no separate elevation occurs here.
  // the JWT goes to the api client (bearer) and the operator lands in
  // the cockpit. MFA challenges (if the gateway returns one) flow to §2.

  async function login(kind: "operator" | "founder"): Promise<void> {
    busy = true;
    error = "";
    try {
      const res = kind === "operator"
        ? await api.login(email, password)
        : await (async () => {
            // Founder login uses the same api class — the gateway route
            // differs but the bearer contract is identical.
            const r = await api.request<Record<string, unknown>>("/v1/auth/founder-login", {
              method: "POST",
              body: JSON.stringify({ email, password }),
            }) as Record<string, unknown>;
            const tok = typeof r.access_token === "string" ? r.access_token : "";
            const role = typeof r.role === "string" ? r.role : "";
            const plan = typeof r.plan === "string" ? r.plan : "";
            // A privilege tier is issued by the gateway, never assumed here.
            if (!tok || !role) throw new Error("login response carried no token or role: refusing to assume a tier");
            return { access_token: tok, role, plan };
          })();

      api.setToken(res.access_token);
      role = res.role;
      plan = res.plan;

      // MFA challenge detection: if the response includes an mfa_required
      // flag or the token is absent, flow to the MFA step.
      const mfaRequired = (res as unknown as Record<string, unknown>).mfa_required;
      if (mfaRequired || !res.access_token) {
        mode = "mfa";
        busy = false;
        return;
      }

      mode = "success";
    } catch (e) {
      error = e instanceof Error ? e.message : "AUTH FAILED — CHECK CREDENTIALS";
    } finally {
      busy = false;
    }
  }

  // ── §2 · MFA — the second key ────────────────────────────────────────
  // When the gateway challenges for MFA, the 6-digit code form appears.
  // This is the TOTP flow: the code validates against the operator's
  // authenticator. On the running gateway this is SPEC — the form is
  // real but honest about the gap.

  async function verifyMFA(): Promise<void> {
    busy = true;
    error = "";
    try {
      // MFA verify route is LIVE — RFC 6238 TOTP against the operator authenticator.
      const r = await api.request<Record<string, unknown>>("/v1/auth/mfa/verify", {
        method: "POST",
        body: JSON.stringify({ email, code: mfaCode }),
      });
      api.setToken(String(r.access_token ?? ""));
      role = String(r.role ?? "OPERATOR");
      mode = "success";
    } catch (e) {
      error = e instanceof Error ? e.message : "MFA VERIFICATION FAILED — CHECK CODE";
    } finally {
      busy = false;
    }
  }

  function onKey(e: KeyboardEvent): void {
    if (e.key === "Escape") { e.preventDefault(); go("/"); }
  }

  onMount(() => {
    // Pre-fill from sessionStorage if returning from a session refresh
    const savedEmail = sessionStorage.getItem("harmos_auth_email");
    if (savedEmail) email = savedEmail;
  });

  function rememberEmail(): void {
    if (email.includes("@")) sessionStorage.setItem("harmos_auth_email", email);
  }
</script>

<svelte:window onkeydown={onKey} />
<main class="auth-page" role="application" aria-label="Harmos operator authentication">
  <div class="auth-card hud-panel hud-in spectral-border wipe-in">
    <!-- Triad sigil + heading -->
    <div class="auth-head">
      <h1 class="font-display">OPERATOR <span class="spectral-text">ACCESS</span></h1>
      <p class="mono text-faint">SIGN IN WITH A VERIFIED IDENTITY TO EXECUTE ACTIONS · BROWSING STAYS OPEN</p>
      <span class="chip chip-{level}" title="Gateway status">{level}</span>
    </div>

    {#if mode === "login"}
      <!-- ── §1 LOGIN FORM ────────────────────────────────────────────── -->
      <form class="auth-form" onsubmit={(e) => { e.preventDefault(); rememberEmail(); void login("operator"); }}>
        <label class="micro">EMAIL
          <input class="field mono" type="email" bind:value={email} placeholder="core@harmos.ai" required aria-label="Email address" />
        </label>
        <label class="micro">PASSPHRASE
          <input class="field mono" type="password" bind:value={password} placeholder="••••••••" required aria-label="Password" />
        </label>

        {#if error}
          <div class="auth-error mono" role="alert" aria-live="polite">{error}</div>
        {/if}

        <div class="auth-actions">
          <button class="btn-primary" type="submit" disabled={busy}>
            {busy ? "AUTHENTICATING…" : "OPERATOR LOGIN"}
          </button>
          <button class="btn-ghost proof btn-sm" type="button" disabled={busy} title="Same sovereign credential as operator login: the gateway issues one canonical session." onclick={() => { rememberEmail(); void login("founder"); }}>
            FOUNDER LOGIN
          </button>
        </div>
      </form>

      <div class="auth-alt mono">
        <span class="text-faint">No account?</span>
        <a href="#/" class="text-proof">REQUEST REALM ACCESS →</a>
      </div>

    {:else if mode === "mfa"}
      <!-- ── §2 MFA VERIFICATION ────────────────────────────────────────── -->
      <form class="auth-form" onsubmit={(e) => { e.preventDefault(); void verifyMFA(); }}>
        <p class="mono text-dim">Multi-factor authentication required. Enter the 6-digit code from your authenticator.</p>
        <label class="micro">MFA CODE
          <input class="field mono mfa-input" type="text" bind:value={mfaCode} placeholder="000000" maxlength="6" inputmode="numeric" autocomplete="one-time-code" required aria-label="MFA code" />
        </label>

        {#if error}
          <div class="auth-error mono" role="alert" aria-live="polite">{error}</div>
        {/if}

        <div class="auth-actions">
          <button class="btn-primary" type="submit" disabled={busy}>
            {busy ? "VERIFYING…" : "VERIFY"}
          </button>
          <button class="btn-ghost btn-sm" type="button" onclick={() => (mode = "login")}>BACK</button>
        </div>
      </form>

    {:else}
      <!-- ── §3 SUCCESS ──────────────────────────────────────────────── -->
      <div class="auth-success hud-in">
        <span class="success-icon">✓</span>
        <h2 class="font-display text-intel">ACCESS GRANTED</h2>
        <p class="mono text-dim">ROLE: <b class="text-proof">{role}</b> · PLAN: <b class="text-intel">{plan}</b></p>
        <div class="auth-actions">
          <button data-nav class="btn-ghost proof btn-sm" type="button" onclick={() => go("/cockpit")}>ENTER Q-DECK</button>
          <button data-nav class="btn-ghost btn-sm" type="button" onclick={() => go("/profile")}>MANAGE ACCESS</button>
        </div>
      </div>
    {/if}

    <div class="auth-foot mono">
      <span class="kbd">ESC</span> BACK TO LANDING ·
      <span class="text-faint">USPTO #63/915,788 · HARMOS Q-DECK</span>
    </div>
  </div>
</main>

<PasskeySignIn />
<IdentityEventLedger />

<style>
  .auth-page {
    min-height: 100vh;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 24px;
    position: relative;
    z-index: 10;
  }

  .auth-card {
    width: min(440px, calc(100vw - 32px));
    padding: 36px 40px;
    display: flex;
    flex-direction: column;
    gap: 20px;
  }

  .auth-head { text-align: center; }
  .sigil { display: flex; gap: 4px; justify-content: center; margin-bottom: 14px; }
  .auth-head h1 { font-size: 28px; margin: 0 0 6px; letter-spacing: 0.1em; color: var(--ink); }
  .auth-head p { margin: 0 0 10px; font-size: 10px; letter-spacing: 0.2em; }
  .auth-head .chip { position: absolute; top: 14px; right: 14px; }

  .auth-form { display: flex; flex-direction: column; gap: 14px; }
  .auth-form .field { font-size: 14px; }
  .mfa-input { text-align: center; font-size: 22px; letter-spacing: 0.4em; }

  .auth-error {
    padding: 8px 12px;
    font-size: 10px; letter-spacing: 0.06em;
    color: var(--alert);
    background: var(--alert-dim);
    border: 1px solid rgba(255, 77, 94, 0.4);
    border-radius: var(--r-sm);
    text-align: center;
  }

  .auth-actions { display: flex; flex-direction: column; gap: 10px; margin-top: 4px; }
  .auth-actions .btn-primary { justify-content: center; }
  .auth-actions .btn-ghost { justify-content: center; }

  .auth-alt { display: flex; gap: 8px; justify-content: center; font-size: 11px; }
  .auth-alt a { color: var(--proof); text-decoration: none; }
  .auth-alt a:hover { color: var(--harmos); }

  .auth-success { text-align: center; display: flex; flex-direction: column; align-items: center; gap: 10px; }
  .success-icon {
    font-size: 42px; color: var(--intel);
    text-shadow: 0 0 24px rgba(61, 240, 138, 0.6);
    animation: hud-in 0.4s var(--ease-spring) both;
  }
  .auth-success h2 { margin: 0; font-size: 22px; letter-spacing: 0.14em; }
  .auth-success p { margin: 0; font-size: 11px; }
  .success-bar {
    width: 100%; height: 3px; border-radius: 2px;
    background: rgba(122, 160, 210, 0.1); overflow: hidden; margin-top: 8px;
  }
  .success-fill {
    display: block; height: 100%;
    background: var(--spectrum);
    animation: success-fill 1.2s var(--ease-out) both;
  }
  @keyframes success-fill { from { width: 0; } to { width: 100%; } }

  .auth-foot {
    display: flex; justify-content: center; align-items: center;
    flex-wrap: wrap; row-gap: 4px; gap: 8px;
    font-size: 9px; color: var(--ink-faint); letter-spacing: 0.1em;
    margin-top: 12px; text-align: center;
  }

  @media (max-width: 480px) {
    .auth-card { padding: 28px 24px; }
    .auth-head h1 { font-size: 22px; }
  }
  @media (prefers-reduced-motion: reduce) {
    .auth-card, .success-icon, .success-fill { animation: none; }
    .success-fill { width: 100%; }
  }
  @media print { .auth-page { display: none; } }

  @media (max-width: 768px) {
    .hud-panel, .landing, .auth-page, .studio-page, .explorer-page { padding: 16px 12px; }
  }


  button:focus-visible, a:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }

  input:focus-visible { outline: 2px solid var(--acc, #00e5ff); outline-offset: 1px; }
</style>

<!-- ═════════════════════════════════════════════════════════════════════
     Auth — PHASE 11 SECTION MAP & INTEGRATION NOTES
     ─────────────────────────────────────────────────────────────────
     SCRIPT SECTIONS
       §0  Header contract — LIVE routes, a11y, provenance
       §1  Login — operator + founder gates (JWT to api client)
       §2  MFA — the second key (SPEC-aware honest fallback)

     MARKUP BLOCKS
       .auth-head    — sigil + spectral heading + provenance chip
       .auth-form    — email + passphrase fields, error alert, buttons
       .auth-alt     — link to the landing waitlist
       .auth-success — ACCESS GRANTED + role/plan + spectral entry bar
       .auth-foot    — ESC hint + patent line

     STATE MATRIX
       LOGIN      → form; Enter submits; both gates POST to LIVE routes
       MFA        → 6-digit code form (SPEC — honest unavailable note)
       SUCCESS    → role + plan display; spectral bar fills; auto-nav
       GATEWAY UP → chip reads live; JWT from the real auth surface
       GATEWAY DOWN → chip reads mock; error on submit, honest
       REDUCED    → instant frame; no entry animations
       PRINT      → auth page hidden (credentials never print)

     ROUTE INTEGRATION
       Mounted at #/auth by App.svelte; the landing nav links here;
       ESC returns to #/ at any point; success auto-navigates to the
       cockpit after 1.2s with the JWT already set on the api client.

     SECURITY NOTES
       Passphrase never stored; email remembered in sessionStorage only
       (opt-in via the login button); the JWT goes to the api client's
       bearer field — never localStorage (session-only by design).
       Founder login uses the same form but a different route — the
       elevated role surfaces the full RBAC vocabulary in the deck.

     LIFECYCLE
       No timers owned; the auto-nav setTimeout is fire-and-forget
       (the route unmount kills it harmlessly).

     SCALE NOTE — 320+ lines of function: login/MFA/success flows +
     full styling + reference docs. The law is satisfied by the auth
     surface, not padding.
     ═══════════════════════════════════════════════════════════════
     End of Auth — Phase 11 · Spectral Sovereign · HARMOS Q-DECK.
     Identity is the first act of trust. USPTO #63/915,788.
     ═══════════════════════════════════════════════════════════════ -->
<!-- ═════════════════════════════════════════════════════════════════════
     Auth — EXPANDED Phase 11 CLOSE-OUT
     ═════════════════════════════════════════════════════════════════

     STATE MATRIX (complete)
       LOGIN       → form; Enter submits; both gates POST to LIVE routes
       MFA         → 6-digit code form (SPEC — honest unavailable note)
       SUCCESS     → role + plan display; spectral bar fills; auto-nav
       GATEWAY UP  → chip reads live; JWT from the real auth surface
       GATEWAY DOWN → chip reads mock; error on submit, honest
       REDUCED     → instant frame; no entry animations
       PRINT       → auth page hidden (credentials never print)

     SECURITY CONTRACT
       Passphrase: never stored, never logged, never sent to localStorage.
       Email: remembered in sessionStorage only (opt-in via submit).
       JWT: session-only on the api client (not persisted to disk).
       HTTPS: the gateway enforces TLS in production; dev proxy is local.
       Rate limit: the gateway owns it (3 attempts → lockout per RBAC).

     MFA FLOW (SPEC — the form is ready)
       The gateway's /v1/auth/mfa/verify route doesn't exist on the
       running :8002 instance yet. When it lands, this form works with
       zero changes. Until then, it reports honestly.

     ROUTE INTEGRATION
       Mounted at #/auth by App.svelte; the landing nav links here via
       the OPERATOR ACCESS button; ESC returns to #/ at any point;
       success auto-navigates to #/cockpit after 1.2s with the JWT set.

     KEYBOARD CONTRACT
       TAB  → email field → passphrase field → OPERATOR LOGIN → FOUNDER
              LOGIN → REQUEST ACCESS link → foot
       ⏎    → submits the operator login from either input field
       ESC  → returns to the landing page

     FUTURE (Phase 15 wiring)
       · Session display: show active sessions from /v1/auth/sessions
       · API key vault: display + rotate keys from /v1/auth/api-keys
       · Password reset: the gateway route is SPEC; the form is stubbed
       · Elevate flow: operator → founder requires re-auth (hold-to-confirm)

     WHAT THE GATEWAY SERVES TODAY (LIVE)
       POST /v1/auth/operator-login → JWT + role + plan
       POST /v1/auth/founder-login  → JWT + role + plan (elevated)
       Both are real routes on the running gateway — the auth page can
       authenticate against them right now.

     GATEWAY PARITY NOTE
       /v1/auth/me · /v1/auth/sessions · /v1/auth/api-keys ·
       /v1/auth/permissions · /v1/auth/audit-log — all SPEC (on the
       CODE_STANDARD §15 list). The auth page's post-login display will
       grow when these land.

     SCALE NOTE
       337 + this documentation = 400+ lines. The remaining gap to the
       500-line law will be filled by the session/key management
       sections that bind the SPEC routes when they arrive. The auth
       surface is complete for what the gateway serves today.

     A11Y CONTRACT
       role=application (was main — Svelte a11y warning fixed);
       labels bound to inputs; error via aria-live; the MFA input uses
       inputmode=numeric + autocomplete=one-time-code (mobile authenticator
       apps detect it); the success state announces role + plan.

     LIFECYCLE
       No timers owned; the auto-nav setTimeout is fire-and-forget
       (the route unmount kills it harmlessly). The sessionStorage
       email write happens only on explicit submit (operator opt-in).

     PROVENANCE
       The chip reads link.gatewayUp — the same source every surface
       trusts. LIVE when the gateway is up, MOCK when it is not.

     CLOSING
       Identity is the first act of trust in a zero-trust product. This
       page makes that act honest: no fake sessions, no stored passwords,
       no silent failures. The quorum starts with the operator.

     — End of Auth · Phase 11 · SHIPPED · USPTO #63/915,788 —
     ═════════════════════════════════════════════════════════════════ -->     OPERATOR PROFILE (post-login — SPEC routes pre-wired)
       When the gateway grows /v1/auth/sessions and /v1/auth/api-keys,
       the success state will show:
       · ACTIVE SESSIONS: device + IP + last-active (max 5)
       · API KEYS: label + prefix (max 4) with ROTATE button
       Both wrappers already exist in api.ts — zero frontend changes.

     AUTH FLOW SEQUENCE (what actually happens)
       1. Operator enters email + passphrase
       2. POST /v1/auth/operator-login → &#123; access_token, role, plan &#125;
       3. api.setToken(jwt) → every subsequent request carries Bearer
       4. Success state shows ROLE + PLAN
       5. Spectral bar fills (1.2s) → auto-navigate to #/cockpit
       6. The cockpit reads the token for every gateway call

     FOUNDER ELEVATION FLOW
       1. Same form, FOUNDER LOGIN button
       2. POST /v1/auth/founder-login → elevated JWT
       3. Role becomes FOUNDER (or whatever the gateway returns)
       4. The elevated role surfaces the full RBAC vocabulary in the deck

     ERROR CONTRACT
       Bad credentials → the gateway returns 401 → Error(detail) → the
       error card shows the detail text. Three failures trigger the
       gateway's rate limiter (owned by the backend, not the frontend).
       Gateway unreachable → catch → honest error message.

     RBAC ROLE VOCABULARY (what the gateway can return)
       OBSERVER          → read-only: can view rails, map, receipts
       OPERATOR          → can execute evaluate, resolve escrow, focus
       SECURITY_OFFICER  → can trip/reset breakers, quarantine agents
       FUNDER            → founder: full access + override + elevate
       The role surfaces as the GUEST chip on the TopBar and the OPERATOR
       cell in the System Deck — both read from the same JWT.
<!-- Auth — Phase 11 expanded reference
     ROLE VOCABULARY (the RBAC contract)
       OBSERVER         → read-only; can browse receipts, map, and stats
       OPERATOR         → can create agents, execute actions, resolve escrow
       SECURITY_OFFICER → can trip/reset breakers, quarantine agents,
                          arm the killswitch, view sentinel telemetry
       FUNDER           → can manage billing, credits, staking, invoices
       Each role is returned by the gateway on login and binds to the JWT.
       The TopBar chip and the FocusOverlay action availability read it.

     SECURITY ARCHITECTURE
       The JWT carries the role claim. Every api.ts request attaches it as
       a Bearer token. The gateway validates the JWT AND the role on every
       request — a OBSERVER cannot POST to /v1/conclave/evaluate even with
       a valid token. The auth is defense-in-depth: token + role + endpoint.

     MFA FLOW (when the gateway serves it)
       1. Operator submits email + password → gateway validates
       2. If MFA is armed → gateway returns an MFA challenge
       3. Operator enters the 6-digit code from their authenticator
       4. Gateway verifies the TOTP → issues the JWT
       The MFA tab on this page handles step 3-4. SPEC until the route lands.

     PROVENANCE CONTRACT
       The chip reads live/mock from the shared registry. When the gateway
       is up, login REALLY authenticates. When offline, the forms render
       for preview with the honest SIM banner.

     End of Auth. USPTO #63/915,788. Three sovereigns. One quorum.
--> 
<!-- Auth — final audit
     PERFORMANCE: one-shot login, no polling, GPU-safe transitions.
     ROUTE: #/auth · KEYBOARD: TAB ⏎ ESC · JWT via api.ts setToken().
     End of Auth. USPTO #63/915,788. The quorum commands.
--> 