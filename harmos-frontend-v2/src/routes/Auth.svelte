<script lang="ts">
  // Auth — Harmos Operator Gateway (canonical JWT + MFA + Passkey + Ledger).
  // Adapts the orbital vault rings and 12 geometric glyphs from GateLock as
  // live state-reactive graphics (no separate keypad gate or client bypass).
  import { onMount } from "svelte";
  import { api } from "../lib/api";
  import { gate } from "../lib/gateState.svelte";
  import { go } from "../lib/router.svelte";
  import { link, setProvenance } from "../lib/live.svelte";

  import PasskeySignIn from "../components/PasskeySignIn.svelte";
  import IdentityEventLedger from "../components/IdentityEventLedger.svelte";

  type Mode = "login" | "mfa" | "forgot" | "reset" | "success";

  interface GlyphSpec {
    id: number;
    name: string;
    shape:
      | "cross"
      | "diamond"
      | "hexagon"
      | "circle"
      | "star"
      | "triangle"
      | "square"
      | "ring"
      | "bolt"
      | "diamond2"
      | "chevron"
      | "eye";
    rgb: string;
  }

  const GLYPHS: readonly GlyphSpec[] = [
    { id: 0, name: "AETHER", shape: "cross", rgb: "0, 229, 255" },
    { id: 1, name: "NEXUS", shape: "diamond", rgb: "168, 85, 247" },
    { id: 2, name: "PRISM", shape: "hexagon", rgb: "245, 158, 11" },
    { id: 3, name: "VORTEX", shape: "circle", rgb: "255, 77, 94" },
    { id: 4, name: "SEED", shape: "star", rgb: "61, 240, 138" },
    { id: 5, name: "CIPHER", shape: "triangle", rgb: "59, 130, 246" },
    { id: 6, name: "SHARD", shape: "square", rgb: "236, 72, 153" },
    { id: 7, name: "FLUX", shape: "ring", rgb: "249, 115, 22" },
    { id: 8, name: "ZENITH", shape: "bolt", rgb: "20, 184, 166" },
    { id: 9, name: "ECHO", shape: "diamond2", rgb: "139, 92, 246" },
    { id: 10, name: "WRAITH", shape: "chevron", rgb: "6, 182, 212" },
    { id: 11, name: "OMEGA", shape: "eye", rgb: "244, 63, 94" },
  ];

  const VAULT_STEPS = [
    "Identity entered",
    "Passphrase armed",
    "Gateway handshake",
    "MFA verified",
    "Session sealed",
  ];

  let mode = $state<Mode>("login");
  let email = $state("");
  let password = $state("");
  let mfaCode = $state("");
  let busy = $state(false);
  let error = $state("");
  let role = $state("");
  let plan = $state("");
  let resetEmail = $state("");
  let resetSent = $state(false);
  let resetToken = $state("");
  let newPassword = $state("");
  let confirmPassword = $state("");
  let resetDone = $state(false);

  const level = $derived(link.gatewayUp ? "live" : "mock");
  $effect(() => {
    setProvenance("auth-page", level);
  });

  const emailReady = $derived(email.trim().includes("@") && email.trim().length >= 5);
  const passReady = $derived(password.length >= 4);

  const stage = $derived.by(() => {
    if (mode === "success") return 5;
    if (mode === "mfa") return 4;
    if (busy) return 3;
    if (passReady) return 2;
    if (emailReady) return 1;
    return 0;
  });

  const vaultState = $derived.by(() => {
    if (mode === "success") return "sealed";
    if (error) return "alert";
    if (mode === "mfa") return "mfa";
    if (busy) return "verifying";
    if (emailReady || passReady) return "armed";
    return "idle";
  });

  const litCount = $derived.by(() => {
    if (mode === "success") return 12;
    if (mode === "mfa") return 9;
    if (busy) return 8;
    if (emailReady && passReady) return 6;
    if (emailReady) return 3;
    return 1;
  });

  const stageLabel = $derived.by(() => {
    if (mode === "success") return "SESSION SEALED";
    if (error) return "AUTH REFUSED";
    if (mode === "mfa") return "SECOND FACTOR";
    if (busy) return "VERIFYING";
    if (emailReady && passReady) return "READY TO SIGN";
    if (emailReady) return "AWAITING PASSPHRASE";
    return "AWAITING IDENTITY";
  });

  const tokenPresent = $derived(mode === "success" || api.hasToken());

  async function login(kind: "operator" | "founder"): Promise<void> {
    busy = true;
    error = "";
    try {
      const res =
        kind === "operator"
          ? await api.login(email, password)
          : await (async () => {
              const r = (await api.request<Record<string, unknown>>("/v1/auth/founder-login", {
                method: "POST",
                body: JSON.stringify({ email, password }),
              })) as Record<string, unknown>;
              const tok = typeof r.access_token === "string" ? r.access_token : "";
              const rRole = typeof r.role === "string" ? r.role : "";
              const rPlan = typeof r.plan === "string" ? r.plan : "";
              if (!tok || !rRole) {
                throw new Error("login response carried no token or role: refusing to assume a tier");
              }
              return { access_token: tok, role: rRole, plan: rPlan };
            })();

      const mfaRequired = Boolean((res as unknown as Record<string, unknown>).mfa_required);
      if (mfaRequired) {
        api.clearToken();
        gate.unlocked = false;
        mode = "mfa";
        return;
      }
      if (!res.access_token || !res.role) {
        throw new Error("login response carried no token or role: refusing to assume a tier");
      }

      api.setToken(res.access_token);
      gate.unlocked = true;
      role = res.role;
      plan = res.plan;
      mode = "success";
    } catch (e) {
      error = e instanceof Error ? e.message : "AUTH FAILED — CHECK CREDENTIALS";
    } finally {
      busy = false;
    }
  }

  async function verifyMFA(): Promise<void> {
    busy = true;
    error = "";
    try {
      const r = await api.request<Record<string, unknown>>("/v1/auth/mfa/verify", {
        method: "POST",
        body: JSON.stringify({ email, code: mfaCode }),
      });
      const tok = typeof r.access_token === "string" ? r.access_token : "";
      const rRole = typeof r.role === "string" ? r.role : "";
      const rPlan = typeof r.plan === "string" ? r.plan : "";
      if (!tok || !rRole) {
        throw new Error("MFA response carried no token or role: refusing to establish a session");
      }
      api.setToken(tok);
      gate.unlocked = true;
      role = rRole;
      plan = rPlan;
      mode = "success";
    } catch (e) {
      error = e instanceof Error ? e.message : "MFA VERIFICATION FAILED — CHECK CODE";
    } finally {
      busy = false;
    }
  }


  const passwordStrength = $derived.by(() => {
    const p = newPassword;
    if (!p) return { label: "NONE", score: 0 };
    let s = 0;
    if (p.length >= 10) s++;
    if (/[A-Z]/.test(p) && /[a-z]/.test(p)) s++;
    if (/\d/.test(p)) s++;
    if (/[^A-Za-z0-9]/.test(p)) s++;
    return { label: ["WEAK", "FAIR", "GOOD", "STRONG", "SEALED"][s] ?? "WEAK", score: s };
  });
  function extractAndStripResetToken(): string {
    if (typeof window === "undefined") return "";
    const h = window.location.hash || "";
    const qIdx = h.indexOf("?");
    if (qIdx >= 0) {
      const sp = new URLSearchParams(h.slice(qIdx + 1));
      const tok = (sp.get("token") || "").trim();
      if (tok) {
        sp.delete("token");
        window.history.replaceState(null, "", h.slice(0, qIdx) + (sp.toString() ? "?" + sp.toString() : ""));
        return tok;
      }
    }
    return "";
  }
  async function requestPasswordReset(): Promise<void> {
    busy = true; error = ""; resetSent = false;
    try { await api.request("/v1/auth/password-reset/request", { method: "POST", body: JSON.stringify({ email: resetEmail.trim() }) }); }
    catch {}
    finally { resetSent = true; busy = false; }
  }
  async function confirmPasswordReset(): Promise<void> {
    error = "";
    if (!resetToken.trim()) { error = "Reset token missing. Open the reset link from your inbox."; return; }
    if (newPassword !== confirmPassword) { error = "Passwords do not match."; return; }
    busy = true;
    try {
      await api.request("/v1/auth/password-reset/confirm", { method: "POST", body: JSON.stringify({ token: resetToken.trim(), new_password: newPassword }) });
      resetDone = true; resetToken = ""; newPassword = ""; confirmPassword = ""; mode = "login";
    } catch (e) { error = e instanceof Error ? e.message : "Password reset failed."; }
    finally { busy = false; }
  }

  function signOutReset(): void {
    api.clearToken();
    gate.unlocked = false;
    mode = "login";
    password = "";
    mfaCode = "";
    role = "";
    plan = "";
    error = "";
  }

  function onKey(e: KeyboardEvent): void {
    if (e.key === "Escape") {
      e.preventDefault();
      go("/");
    }
  }

  onMount(() => {
    const savedEmail = sessionStorage.getItem("harmos_auth_email");
    if (savedEmail) email = savedEmail;
    const tok = extractAndStripResetToken();
    if (tok) { resetToken = tok; mode = "reset"; }
    else if (typeof window !== "undefined" && window.location.hash.startsWith("#/reset-password")) { mode = "reset"; }
    else if (api.hasToken()) { gate.unlocked = true; mode = "success"; }
  });

  function rememberEmail(): void {
    if (email.includes("@")) sessionStorage.setItem("harmos_auth_email", email);
  }
</script>

<svelte:window onkeydown={onKey} />

<main class="auth-page" aria-label="Harmos operator authentication">
  <div class="auth-backdrop" aria-hidden="true">
    <div class="auth-aurora a1"></div>
    <div class="auth-aurora a2"></div>
    <div class="auth-grid-floor"></div>
    <div class="auth-scan"></div>
  </div>

  <div class="auth-shell">
    <header class="auth-topbar hud-in">
      <div class="top-left">
        <button data-nav type="button" class="nav-pill mono" onclick={() => go("/")}>← PORTAL</button>
        <button data-nav type="button" class="nav-pill mono" onclick={() => go("/modules")}>☰ DIRECTORY</button>
      </div>
      <div class="top-right">
        <span class="chip chip-{level}" data-prov={level} title="Gateway reachability">
          {level === "live" ? "LIVE GATEWAY" : "OFFLINE · NO MOCK DATA"}
        </span>
      </div>
    </header>

    <section class="auth-stage" data-vault={vaultState}>
      <aside class="vault-chamber hud-panel hud-in" aria-label="Visual authentication status">
        <div class="vault-head mono">
          <span class="vault-kicker">CRYPTOGRAPHIC ACCESS CHAMBER</span>
          <span class="vault-state-pill st-{vaultState}">
            <span class="vs-dot breathe" aria-hidden="true"></span>
            {stageLabel}
          </span>
        </div>

        <div class="orb-stage" aria-hidden="true">
          <div class="orb-halo"></div>
          <div class="orb-ring r1"></div>
          <div class="orb-ring r2"></div>
          <div class="orb-ring r3"></div>

          <div class="glyph-orbit">
            {#each GLYPHS as g, idx (g.id)}
              <span
                class="glyph-node"
                class:lit={idx < litCount}
                style="--angle: {idx * 30}deg; --g-rgb: {g.rgb}"
                title={g.name}
              >
                <svg viewBox="0 0 48 48" class="glyph-svg">
                  {#if g.shape === "cross"}
                    <line x1="24" y1="8" x2="24" y2="40" stroke="currentColor" stroke-width="3" stroke-linecap="round" />
                    <line x1="8" y1="24" x2="40" y2="24" stroke="currentColor" stroke-width="3" stroke-linecap="round" />
                  {:else if g.shape === "diamond"}
                    <polygon points="24,6 42,24 24,42 6,24" fill="none" stroke="currentColor" stroke-width="2.5" />
                  {:else if g.shape === "hexagon"}
                    <polygon points="24,4 42,13 42,35 24,44 6,35 6,13" fill="none" stroke="currentColor" stroke-width="2.5" />
                  {:else if g.shape === "circle"}
                    <circle cx="24" cy="24" r="16" fill="none" stroke="currentColor" stroke-width="2.5" />
                  {:else if g.shape === "star"}
                    <polygon points="24,4 29,18 44,18 32,27 36,42 24,33 12,42 16,27 4,18 19,18" fill="none" stroke="currentColor" stroke-width="2" />
                  {:else if g.shape === "triangle"}
                    <polygon points="24,6 42,40 6,40" fill="none" stroke="currentColor" stroke-width="2.5" />
                  {:else if g.shape === "square"}
                    <rect x="8" y="8" width="32" height="32" rx="4" fill="none" stroke="currentColor" stroke-width="2.5" />
                  {:else if g.shape === "ring"}
                    <circle cx="24" cy="24" r="16" fill="none" stroke="currentColor" stroke-width="2.5" />
                    <circle cx="24" cy="24" r="8" fill="none" stroke="currentColor" stroke-width="2" />
                  {:else if g.shape === "bolt"}
                    <polygon points="26,4 14,26 22,26 18,44 34,20 26,20" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linejoin="round" />
                  {:else if g.shape === "diamond2"}
                    <polygon points="24,4 44,24 24,44 4,24" fill="none" stroke="currentColor" stroke-width="2.5" />
                    <line x1="24" y1="12" x2="24" y2="36" stroke="currentColor" stroke-width="1.5" />
                    <line x1="12" y1="24" x2="36" y2="24" stroke="currentColor" stroke-width="1.5" />
                  {:else if g.shape === "chevron"}
                    <polyline points="12,16 24,8 36,16" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" />
                    <polyline points="12,32 24,40 36,32" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" />
                  {:else}
                    <ellipse cx="24" cy="24" rx="18" ry="12" fill="none" stroke="currentColor" stroke-width="2.5" />
                    <circle cx="24" cy="24" r="6" fill="currentColor" />
                  {/if}
                </svg>
              </span>
            {/each}
          </div>

          <div class="orb-core">
            <img src="/harmos-logo.png" alt="Harmos" class="core-logo" />
          </div>
        </div>

        <ol class="vault-steps mono" aria-label="Authentication progress">
          {#each VAULT_STEPS as label, i (label)}
            <li class:done={stage > i + 1 || (mode === "success" && i === 4)} class:active={stage === i + 1 && mode !== "success"}>
              <span class="step-idx">{String(i + 1).padStart(2, "0")}</span>
              <span>{label}</span>
            </li>
          {/each}
        </ol>

        <div class="vault-telemetry mono">
          <div class="vt-cell">
            <span class="vt-k">LINK</span>
            <strong class="vt-v" class:ok={link.gatewayUp}>{link.gatewayUp ? "REACHABLE" : "OFFLINE"}</strong>
          </div>
          <div class="vt-cell">
            <span class="vt-k">RTT</span>
            <strong class="vt-v">{link.gatewayUp && link.latencyMs ? `${link.latencyMs}ms` : "—"}</strong>
          </div>
          <div class="vt-cell">
            <span class="vt-k">TOKEN</span>
            <strong class="vt-v" class:ok={tokenPresent}>{tokenPresent ? "IN MEMORY" : "NONE"}</strong>
          </div>
        </div>
      </aside>

      <div class="auth-card hud-panel hud-in spectral-border wipe-in">
        <div class="auth-head">
          <span class="auth-eyebrow mono">SINGLE CANONICAL SIGN-IN</span>
          <h1 class="font-display">OPERATOR <span class="spectral-text">ACCESS</span></h1>
<p class="harmos-plain-sub" data-plain-subtitle="1">Sign in with your password, passkey, or 2-step code — or reset a forgotten password.</p>

          <p class="mono text-faint">
            Sign in with your verified credentials to receive a session token.
            Browsing the directory and public proofs stays open.
          </p>
        </div>

        {#if mode === "login"}
          <form
            class="auth-form"
            onsubmit={(e) => {
              e.preventDefault();
              rememberEmail();
              void login("operator");
            }}
          >
            <label class="micro">EMAIL
              <input
                class="field mono"
                type="email"
                bind:value={email}
                placeholder="core@harmos.ai"
                autocomplete="username"
                required
                aria-label="Email address"
              />
            </label>
            <label class="micro">PASSPHRASE
              <input
                class="field mono"
                type="password"
                bind:value={password}
                placeholder="••••••••"
                autocomplete="current-password"
                required
                aria-label="Password"
              />
            </label>

            {#if error}
              <div class="auth-error mono" role="alert" aria-live="polite">{error}</div>
            {/if}

            <div class="auth-actions">
              <button class="btn-primary" type="submit" disabled={busy}>
                {busy ? "AUTHENTICATING…" : "OPERATOR LOGIN"}
              </button>
              <button
                class="btn-ghost proof btn-sm"
                type="button"
                disabled={busy}
                title="Uses the canonical founder login route on the gateway."
                onclick={() => {
                  rememberEmail();
                  void login("founder");
                }}
              >
                FOUNDER LOGIN
              </button>
            </div>
          </form>

          {#if resetDone}<div class="auth-notice mono" role="status">Password updated. Sign in with your new passphrase.</div>{/if}
          <div class="auth-alt mono">
            <button type="button" class="alt-link mono" onclick={() => { mode = "forgot"; error = ""; resetSent = false; resetEmail = email; }}>FORGOT PASSWORD</button>
            <span class="text-faint">·</span>
            <button type="button" class="alt-link mono" onclick={() => { mode = "reset"; error = ""; }}>HAVE A RESET TOKEN</button>
            <span class="text-faint">·</span>
            <button data-nav type="button" class="alt-link mono" onclick={() => go("/waitlist")}>JOIN WAITLIST →</button>
          </div>
        {:else if mode === "mfa"}
          <form
            class="auth-form"
            onsubmit={(e) => {
              e.preventDefault();
              void verifyMFA();
            }}
          >
            <p class="mono text-dim mfa-copy">
              Multi-factor authentication required. Enter the 6-digit code from your authenticator app.
            </p>
            <label class="micro">MFA CODE
              <input
                class="field mono mfa-input"
                type="text"
                bind:value={mfaCode}
                placeholder="000000"
                maxlength="6"
                inputmode="numeric"
                autocomplete="one-time-code"
                required
                aria-label="MFA code"
              />
            </label>

            {#if error}
              <div class="auth-error mono" role="alert" aria-live="polite">{error}</div>
            {/if}

            <div class="auth-actions">
              <button class="btn-primary" type="submit" disabled={busy}>
                {busy ? "VERIFYING…" : "VERIFY CODE"}
              </button>
              <button class="btn-ghost btn-sm" type="button" onclick={() => { mode = "login"; error = ""; }}>
                BACK
              </button>
            </div>
          </form>
        {:else if mode === "forgot"}
          <form class="auth-form" onsubmit={(e) => { e.preventDefault(); void requestPasswordReset(); }}>
            <p class="mono text-dim mfa-copy">Request a time-bounded reset link. For privacy, the response does not reveal whether an account exists.</p>
            <label class="micro">ACCOUNT EMAIL<input class="field mono" type="email" bind:value={resetEmail} placeholder="core@harmos.ai" required aria-label="Reset email" /></label>
            {#if resetSent}<div class="auth-notice mono" role="status">If the account exists, check your inbox for reset instructions.</div>{/if}
            <div class="auth-actions">
              <button class="btn-primary" type="submit" disabled={busy}>{busy ? "SENDING…" : "SEND RESET REQUEST"}</button>
              <button class="btn-ghost btn-sm" type="button" onclick={() => { mode = "login"; error = ""; }}>BACK TO SIGN IN</button>
            </div>
          </form>
        {:else if mode === "reset"}
          <form class="auth-form" onsubmit={(e) => { e.preventDefault(); void confirmPasswordReset(); }}>
            <p class="mono text-dim mfa-copy">Tokens are stripped from the URL bar on load. Enter your new passphrase twice.</p>
            <label class="micro">RESET TOKEN<input class="field mono" type="text" bind:value={resetToken} placeholder="Paste reset token" autocomplete="off" required aria-label="Reset token" /></label>
            <label class="micro">NEW PASSPHRASE<input class="field mono" type="password" bind:value={newPassword} autocomplete="new-password" required aria-label="New password" /></label>
            <div class="pw-meter mono" aria-live="polite">STRENGTH: <b>{passwordStrength.label}</b> ({passwordStrength.score}/4)</div>
            <label class="micro">CONFIRM PASSPHRASE<input class="field mono" type="password" bind:value={confirmPassword} autocomplete="new-password" required aria-label="Confirm new password" /></label>
            {#if error}<div class="auth-error mono" role="alert" aria-live="polite">{error}</div>{/if}
            <div class="auth-actions">
              <button class="btn-primary" type="submit" disabled={busy}>{busy ? "UPDATING…" : "RESET PASSWORD"}</button>
              <button class="btn-ghost btn-sm" type="button" onclick={() => { mode = "login"; error = ""; }}>BACK TO SIGN IN</button>
            </div>
          </form>
        {:else}
          <div class="auth-success hud-in">
            <span class="success-icon" aria-hidden="true">✓</span>
            <h2 class="font-display text-intel">SESSION ACTIVE</h2>
            <p class="mono text-dim">
              ROLE: <b class="text-proof">{role || "SESSION PRESENT"}</b>
              {#if plan} · PLAN: <b class="text-intel">{plan}</b>{/if}
            </p>
            <div class="success-bar" aria-hidden="true">
              <span class="success-fill"></span>
            </div>
            <div class="auth-actions wide">
              <button data-nav class="btn-primary" type="button" onclick={() => go("/cockpit")}>
                ENTER Q-DECK
              </button>
              <button data-nav class="btn-ghost proof btn-sm" type="button" onclick={() => go("/profile")}>
                MANAGE KEYS & SESSIONS
              </button>
              <button data-nav class="btn-ghost btn-sm" type="button" onclick={() => go("/modules")}>
                OPEN DIRECTORY
              </button>
              <button class="btn-ghost btn-sm danger-soft" type="button" onclick={signOutReset}>
                SIGN OUT
              </button>
            </div>
          </div>
        {/if}

        <div class="auth-foot mono">
          <span class="kbd">ESC</span> RETURN TO PORTAL ·
          <span class="text-faint">Session bearer stays in memory only</span>
        </div>
      </div>
    </section>

    <section class="auth-companion" aria-label="Passkey sign-in and credential ledger">
      <PasskeySignIn />
      <IdentityEventLedger />
    </section>
  </div>
</main>

<style>
  .auth-page {
    position: relative;
    min-height: 100vh;
    width: 100%;
    padding: 28px clamp(16px, 4vw, 48px) 108px;
    background: var(--bg);
    color: var(--ink);
    overflow-x: hidden;
  }

  .auth-backdrop {
    position: fixed;
    inset: 0;
    pointer-events: none;
    overflow: hidden;
    z-index: 0;
  }

  .auth-aurora {
    position: absolute;
    border-radius: 50%;
    filter: blur(92px);
    opacity: 0.16;
  }

  .auth-aurora.a1 {
    width: 50vw;
    height: 44vw;
    top: -16vw;
    left: -12vw;
    background: radial-gradient(circle, var(--harmos), transparent 70%);
    animation: aurora-a 26s ease-in-out infinite;
  }

  .auth-aurora.a2 {
    width: 46vw;
    height: 42vw;
    bottom: -18vw;
    right: -12vw;
    background: radial-gradient(circle, var(--noorix), transparent 70%);
    animation: aurora-b 30s ease-in-out infinite;
  }

  .auth-grid-floor {
    position: absolute;
    left: -25%;
    right: -25%;
    bottom: -10%;
    height: 44vh;
    background-image:
      linear-gradient(to right, rgba(122, 160, 210, 0.08) 1px, transparent 1px),
      linear-gradient(to bottom, rgba(122, 160, 210, 0.08) 1px, transparent 1px);
    background-size: 46px 46px;
    transform: perspective(400px) rotateX(62deg);
    mask-image: linear-gradient(to top, rgba(0, 0, 0, 0.55), transparent 82%);
    -webkit-mask-image: linear-gradient(to top, rgba(0, 0, 0, 0.55), transparent 82%);
  }

  .auth-scan {
    position: absolute;
    inset: 0;
    background: linear-gradient(to bottom, transparent, rgba(0, 229, 255, 0.04) 50%, transparent);
    animation: sweep-down 10s linear infinite;
  }

  .auth-shell {
    position: relative;
    z-index: 1;
    max-width: 1180px;
    margin: 0 auto;
    display: flex;
    flex-direction: column;
    gap: 20px;
  }

  .auth-topbar {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
  }

  .top-left,
  .top-right {
    display: flex;
    align-items: center;
    gap: 8px;
  }

  .nav-pill {
    padding: 7px 12px;
    border-radius: 8px;
    border: 1px solid var(--line);
    background: rgba(11, 17, 25, 0.8);
    color: var(--ink-dim);
    font-size: 10px;
    letter-spacing: 0.16em;
    cursor: pointer;
    transition: color 0.18s ease, border-color 0.18s ease, transform 0.18s ease;
  }

  .nav-pill:hover {
    color: var(--harmos);
    border-color: rgba(0, 229, 255, 0.45);
    transform: translateY(-1px);
  }

  .auth-stage {
    --vault-rgb: 0, 229, 255;
    display: grid;
    grid-template-columns: minmax(0, 1.05fr) minmax(340px, 0.95fr);
    gap: 20px;
    align-items: stretch;
  }

  .auth-stage[data-vault="armed"] { --vault-rgb: 168, 85, 247; }
  .auth-stage[data-vault="verifying"] { --vault-rgb: 74, 239, 247; }
  .auth-stage[data-vault="mfa"] { --vault-rgb: 245, 158, 11; }
  .auth-stage[data-vault="sealed"] { --vault-rgb: 61, 240, 138; }
  .auth-stage[data-vault="alert"] { --vault-rgb: 255, 77, 94; }

  .vault-chamber {
    padding: 24px 26px;
    border-radius: 16px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 20px;
    background:
      radial-gradient(circle at 50% 44%, rgba(var(--vault-rgb), 0.11), transparent 60%),
      linear-gradient(155deg, rgba(13, 21, 32, 0.88), rgba(7, 11, 18, 0.86));
    border: 1px solid rgba(var(--vault-rgb), 0.25);
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    transition: border-color 0.35s ease;
  }

  .vault-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
  }

  .vault-kicker {
    font-size: 9.5px;
    letter-spacing: 0.22em;
    color: var(--ink-faint);
  }

  .vault-state-pill {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 4px 10px;
    border-radius: 999px;
    font-size: 9px;
    letter-spacing: 0.16em;
    color: rgb(var(--vault-rgb));
    border: 1px solid rgba(var(--vault-rgb), 0.42);
    background: rgba(var(--vault-rgb), 0.1);
  }

  .vs-dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: currentColor;
    box-shadow: 0 0 8px currentColor;
  }

  .orb-stage {
    position: relative;
    width: min(320px, 76vw);
    aspect-ratio: 1;
    margin: 4px auto;
    display: grid;
    place-items: center;
  }

  .orb-halo {
    position: absolute;
    inset: 14%;
    border-radius: 50%;
    background: radial-gradient(circle, rgba(var(--vault-rgb), 0.18), transparent 70%);
    filter: blur(16px);
    transition: background 0.4s ease;
  }

  .orb-ring {
    position: absolute;
    border-radius: 50%;
    pointer-events: none;
  }

  .orb-ring.r1 {
    inset: 2%;
    background: repeating-conic-gradient(
      from 0deg,
      rgba(0, 229, 255, 0.72) 0deg 2deg,
      transparent 2deg 15deg
    );
    mask: radial-gradient(farthest-side, transparent calc(100% - 6px), rgba(0, 0, 0, 1) calc(100% - 5px));
    -webkit-mask: radial-gradient(farthest-side, transparent calc(100% - 6px), rgba(0, 0, 0, 1) calc(100% - 5px));
    animation: spin 46s linear infinite;
  }

  .orb-ring.r2 {
    inset: 14%;
    background: repeating-conic-gradient(
      from 0deg,
      rgba(168, 85, 247, 0.72) 0deg 1.8deg,
      transparent 1.8deg 12deg
    );
    mask: radial-gradient(farthest-side, transparent calc(100% - 5px), rgba(0, 0, 0, 1) calc(100% - 4px));
    -webkit-mask: radial-gradient(farthest-side, transparent calc(100% - 5px), rgba(0, 0, 0, 1) calc(100% - 4px));
    animation: spin 32s linear infinite reverse;
  }

  .orb-ring.r3 {
    inset: 28%;
    background: repeating-conic-gradient(
      from 0deg,
      rgba(var(--vault-rgb), 0.85) 0deg 2.5deg,
      transparent 2.5deg 24deg
    );
    mask: radial-gradient(farthest-side, transparent calc(100% - 4px), rgba(0, 0, 0, 1) calc(100% - 3px));
    -webkit-mask: radial-gradient(farthest-side, transparent calc(100% - 4px), rgba(0, 0, 0, 1) calc(100% - 3px));
    animation: spin 20s linear infinite;
  }

  .auth-stage[data-vault="verifying"] .orb-ring.r1 { animation-duration: 5s; }
  .auth-stage[data-vault="verifying"] .orb-ring.r2 { animation-duration: 3.5s; }
  .auth-stage[data-vault="verifying"] .orb-ring.r3 { animation-duration: 2.2s; }

  .glyph-orbit {
    position: absolute;
    inset: 0;
    animation: spin 72s linear infinite;
  }

  .glyph-node {
    position: absolute;
    top: 50%;
    left: 50%;
    width: 28px;
    height: 28px;
    margin: -14px 0 0 -14px;
    display: grid;
    place-items: center;
    border-radius: 8px;
    color: rgba(122, 160, 210, 0.34);
    background: rgba(7, 11, 18, 0.84);
    border: 1px solid rgba(122, 160, 210, 0.16);
    transform: rotate(var(--angle)) translateY(-136px) rotate(calc(var(--angle) * -1));
    transition: color 0.3s ease, border-color 0.3s ease, box-shadow 0.3s ease;
  }

  .glyph-node.lit {
    color: rgb(var(--g-rgb));
    border-color: rgba(var(--g-rgb), 0.65);
    box-shadow: 0 0 14px rgba(var(--g-rgb), 0.36);
  }

  .glyph-svg {
    width: 17px;
    height: 17px;
  }

  .orb-core {
    position: relative;
    z-index: 2;
    width: 82px;
    height: 82px;
    border-radius: 50%;
    overflow: hidden;
    display: grid;
    place-items: center;
    color: rgb(var(--vault-rgb));
    background: radial-gradient(circle, rgba(var(--vault-rgb), 0.16), rgba(7, 11, 18, 0.94));
    border: 1px solid rgba(var(--vault-rgb), 0.55);
    box-shadow:
      0 0 34px rgba(var(--vault-rgb), 0.28),
      inset 0 0 22px rgba(var(--vault-rgb), 0.14);
    transition: color 0.3s ease, border-color 0.3s ease, box-shadow 0.3s ease;
  }

  .core-logo {
    width: 68px;
    height: 68px;
    object-fit: contain;
    border-radius: 50%;
    -webkit-mask-image: radial-gradient(closest-side, rgba(0, 0, 0, 1) 72%, transparent 100%);
    mask-image: radial-gradient(closest-side, rgba(0, 0, 0, 1) 72%, transparent 100%);
    filter: drop-shadow(0 0 10px rgba(var(--vault-rgb), 0.6));
  }

  .vault-steps {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(128px, 1fr));
    gap: 6px;
  }

  .vault-steps li {
    display: flex;
    align-items: center;
    gap: 7px;
    padding: 6px 8px;
    border-radius: 6px;
    border: 1px solid rgba(122, 160, 210, 0.12);
    background: rgba(7, 11, 18, 0.56);
    font-size: 9.5px;
    letter-spacing: 0.06em;
    color: var(--ink-faint);
    transition: color 0.25s ease, border-color 0.25s ease;
  }

  .vault-steps li.active {
    color: rgb(var(--vault-rgb));
    border-color: rgba(var(--vault-rgb), 0.45);
  }

  .vault-steps li.done {
    color: var(--intel);
    border-color: rgba(61, 240, 138, 0.32);
  }

  .step-idx { opacity: 0.65; }

  .vault-telemetry {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 8px;
    padding-top: 12px;
    border-top: 1px solid var(--line);
  }

  .vt-cell { display: flex; flex-direction: column; gap: 2px; }
  .vt-k { font-size: 8.5px; letter-spacing: 0.18em; color: var(--ink-faint); }
  .vt-v { font-size: 11px; letter-spacing: 0.08em; color: var(--ink-dim); }
  .vt-v.ok { color: var(--intel); }

  .auth-card {
    padding: 34px 36px;
    border-radius: 16px;
    display: flex;
    flex-direction: column;
    justify-content: center;
    gap: 20px;
    background: linear-gradient(160deg, rgba(13, 21, 32, 0.92), rgba(7, 11, 18, 0.9));
    backdrop-filter: blur(16px);
    -webkit-backdrop-filter: blur(16px);
  }

  .auth-head { text-align: left; }
  .auth-eyebrow {
    display: block;
    font-size: 9.5px;
    letter-spacing: 0.22em;
    color: var(--harmos);
    margin-bottom: 8px;
  }
  .auth-head h1 {
    font-size: clamp(24px, 2.8vw, 32px);
    margin: 0 0 8px;
    letter-spacing: 0.08em;
    color: var(--ink);
  }
  .auth-head p { margin: 0; font-size: 11px; line-height: 1.6; letter-spacing: 0.04em; }

  .auth-form { display: flex; flex-direction: column; gap: 14px; }
  .auth-form .field { font-size: 14px; margin-top: 6px; }
  .mfa-copy { font-size: 11.5px; line-height: 1.55; margin: 0; }
  .mfa-input { text-align: center; font-size: 22px; letter-spacing: 0.4em; }

  .auth-error {
    padding: 10px 12px;
    font-size: 10.5px;
    letter-spacing: 0.06em;
    color: var(--alert);
    background: var(--alert-dim);
    border: 1px solid rgba(255, 77, 94, 0.42);
    border-radius: var(--r-sm);
    text-align: center;
  }

  .auth-actions { display: flex; flex-direction: column; gap: 10px; margin-top: 4px; }
  .auth-actions.wide { width: 100%; }
  .auth-actions .btn-primary,
  .auth-actions .btn-ghost { justify-content: center; }

  .danger-soft { color: var(--alert); border-color: rgba(255, 77, 94, 0.35); }

  .auth-alt {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    justify-content: center;
    align-items: center;
    font-size: 10.5px;
  }

  .alt-link {
    background: transparent;
    border: none;
    color: var(--proof);
    font-size: 10.5px;
    letter-spacing: 0.1em;
    cursor: pointer;
    padding: 0;
  }

  .alt-link:hover {
    color: var(--harmos);
    text-decoration: underline;
    text-underline-offset: 3px;
  }

  .auth-success {
    text-align: center;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 12px;
  }

  .success-icon {
    width: 56px;
    height: 56px;
    border-radius: 50%;
    display: grid;
    place-items: center;
    font-size: 28px;
    color: var(--intel);
    border: 1px solid rgba(61, 240, 138, 0.5);
    background: rgba(61, 240, 138, 0.1);
    box-shadow: 0 0 28px rgba(61, 240, 138, 0.3);
    animation: hud-in 0.4s var(--ease-spring) both;
  }

  .auth-success h2 { margin: 0; font-size: 22px; letter-spacing: 0.14em; }
  .auth-success p { margin: 0; font-size: 11px; }

  .success-bar {
    width: 100%;
    height: 3px;
    border-radius: 2px;
    background: rgba(122, 160, 210, 0.12);
    overflow: hidden;
  }

  .success-fill {
    display: block;
    height: 100%;
    width: 100%;
    background: var(--spectrum);
    animation: shimmer-x 1.4s ease-out both;
  }

  .auth-foot {
    display: flex;
    justify-content: center;
    align-items: center;
    flex-wrap: wrap;
    row-gap: 4px;
    gap: 8px;
    font-size: 9px;
    color: var(--ink-faint);
    letter-spacing: 0.1em;
    padding-top: 8px;
    border-top: 1px solid rgba(122, 160, 210, 0.1);
    text-align: center;
  }

  .auth-companion {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 20px;
    align-items: start;
  }

  button:focus-visible,
  a:focus-visible,
  input:focus-visible {
    outline: 2px solid var(--harmos);
    outline-offset: 2px;
  }

  button:disabled { opacity: 0.45; cursor: not-allowed; filter: none; }
  .mono { font-variant-numeric: tabular-nums; }

  @media (max-width: 940px) {
    .auth-stage,
    .auth-companion { grid-template-columns: 1fr; }
    .orb-stage { width: min(260px, 74vw); }
    .glyph-node { transform: rotate(var(--angle)) translateY(-110px) rotate(calc(var(--angle) * -1)); }
  }

  @media (max-width: 480px) {
    .auth-card,
    .vault-chamber { padding: 22px 18px; }
    .orb-stage { width: 224px; }
    .glyph-node {
      width: 24px;
      height: 24px;
      margin: -12px 0 0 -12px;
      transform: rotate(var(--angle)) translateY(-94px) rotate(calc(var(--angle) * -1));
    }
    .glyph-svg { width: 14px; height: 14px; }
  }

  @media (prefers-reduced-motion: reduce) {
    .auth-aurora,
    .auth-scan,
    .orb-ring,
    .glyph-orbit,
    .vs-dot,
    .success-icon,
    .success-fill,
    .auth-card,
    .vault-chamber,
    .auth-topbar {
      animation: none !important;
      transition: none !important;
    }
  }

  @media print { .auth-page { display: none; } }
.auth-notice{padding:9px 12px;font-size:10.5px;color:var(--intel);background:rgba(61,240,138,.08);border:1px solid rgba(61,240,138,.35);border-radius:var(--r-sm);text-align:center}.pw-meter{font-size:9.5px;letter-spacing:.14em;color:var(--ink-faint)}.pw-meter b{color:var(--proof)}
</style>
