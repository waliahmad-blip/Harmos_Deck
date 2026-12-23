<script lang="ts">
  // Sign-in prompt shown whenever a protected flow requests authentication.
  // The retired 4-glyph keypad is no longer mounted here; canonical auth lives at #/auth.
  import { gate } from "../lib/gateState.svelte";
  import { go } from "../lib/router.svelte";

  function dismiss(): void {
    gate.lockOpen = false;
    gate.pendingClick = null;
  }

  function openSignIn(): void {
    gate.lockOpen = false;
    gate.pendingClick = null;
    go("/auth");
  }

  function onKey(e: KeyboardEvent): void {
    if (e.key === "Escape") dismiss();
  }
</script>

<svelte:window onkeydown={onKey} />

<div class="auth-modal-backdrop" role="dialog" aria-modal="true" aria-label="Sign in required">
  <div class="auth-modal hud-panel hud-in spectral-border">
    <span class="am-kicker mono">OPERATOR SESSION REQUIRED</span>
    <h2 class="am-title font-display">SIGN IN TO <span class="spectral-text">CONTINUE</span></h2>
    <p class="am-body">
      Browsing is open without a keypad lock. Protected mutations require a verified
      operator session from the canonical sign-in screen.
    </p>
    <div class="am-actions">
      <button data-nav type="button" class="btn-primary mono" onclick={openSignIn}>
        OPEN SIGN IN →
      </button>
      <button type="button" class="btn-ghost mono" onclick={dismiss}>
        CONTINUE BROWSING
      </button>
    </div>
  </div>
</div>

<style>
  .auth-modal-backdrop {
    position: fixed;
    inset: 0;
    z-index: 300;
    display: grid;
    place-items: center;
    padding: 20px;
    background: rgba(2, 4, 6, 0.78);
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
  }

  .auth-modal {
    width: min(460px, 100%);
    padding: 28px 30px;
    border-radius: 14px;
    display: flex;
    flex-direction: column;
    gap: 14px;
    background: linear-gradient(155deg, rgba(13, 21, 32, 0.96), rgba(7, 11, 18, 0.94));
  }

  .am-kicker { font-size: 9.5px; letter-spacing: 0.22em; color: var(--harmos); }
  .am-title { margin: 0; font-size: 22px; letter-spacing: 0.08em; color: var(--ink); }
  .am-body { margin: 0; font-size: 12.5px; line-height: 1.6; color: var(--ink-dim); }
  .am-actions { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 6px; }
  .am-actions button { flex: 1 1 160px; justify-content: center; }
  button:focus-visible { outline: 2px solid var(--harmos); outline-offset: 2px; }
  .mono { font-variant-numeric: tabular-nums; }
</style>
