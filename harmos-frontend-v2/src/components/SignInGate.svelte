<script lang="ts">
  import { api } from "../lib/api";
  import { auth } from "../lib/live.svelte";
  import { go } from "../lib/router.svelte";

  // A 401 is a sign-in requirement, never an outage and never a licence to
  // show sample data. This gate renders until credentials are present.
  const needsSignIn = $derived(auth.required || !api.hasToken());
  const reason = $derived(auth.required
    ? `protected route returned 401${auth.lastPath ? ` · ${auth.lastPath}` : ""}`
    : "no session credentials in this browser");
  function goSignIn(): void { go("/auth"); }
</script>

{#if needsSignIn}
  <div class="sig-gate" role="status" aria-live="polite">
    <span class="sig-lock" aria-hidden="true">
      <svg viewBox="0 0 24 24" width="15" height="15">
        <rect x="5" y="10.5" width="14" height="9.5" rx="2.2" fill="none" stroke="currentColor" stroke-width="1.6"/>
        <path d="M8.4 10.5V7.9a3.6 3.6 0 0 1 7.2 0v2.6" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>
        <circle cx="12" cy="15.2" r="1.35" fill="currentColor"/>
      </svg>
    </span>
    <div class="sig-body">
      <span class="sig-t mono">SIGN IN TO VIEW LIVE STATE</span>
      <span class="sig-s mono">{reason}</span>
      <span class="sig-n mono">sample data is never substituted for a protected read</span>
    </div>
    <button class="sig-btn mono" type="button" onclick={goSignIn}>SIGN IN</button>
  </div>
{/if}

<style>
  .sig-gate {
    display: flex; align-items: center; gap: 11px; margin: 8px 0 12px;
    padding: 10px 13px; border-radius: 9px;
    background: linear-gradient(180deg, rgba(30,22,6,0.72), rgba(18,14,6,0.55));
    border: 1px solid rgba(245,158,11,0.3); border-left: 2px solid var(--aegis);
    box-shadow: inset 0 0 18px rgba(245,158,11,0.06);
    animation: sig-in 320ms cubic-bezier(0.22,1,0.36,1) both;
  }
  @keyframes sig-in { from { opacity: 0; transform: translateY(-4px); } to { opacity: 1; transform: none; } }
  .sig-lock {
    display: grid; place-items: center; width: 28px; height: 28px; flex-shrink: 0;
    border-radius: 7px; color: var(--aegis);
    background: radial-gradient(circle at 50% 40%, rgba(245,158,11,0.18), transparent 70%);
    border: 1px solid rgba(245,158,11,0.28);
    animation: sig-breathe 2.8s ease-in-out infinite;
  }
  @keyframes sig-breathe { 0%,100% { box-shadow: 0 0 0 0 rgba(245,158,11,0); } 50% { box-shadow: 0 0 10px 0 rgba(245,158,11,0.22); } }
  .sig-body { display: flex; flex-direction: column; gap: 2px; min-width: 0; flex: 1; }
  .sig-t { font-size: 9.6px; letter-spacing: 0.2em; color: var(--warn-hi); }
  .sig-s { font-size: 8px; letter-spacing: 0.06em; color: rgba(245,158,11,0.72); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .sig-n { font-size: 7.4px; letter-spacing: 0.1em; color: rgba(122,160,210,0.55); font-style: italic; }
  .sig-btn {
    flex-shrink: 0; font-size: 8.6px; letter-spacing: 0.18em; cursor: pointer;
    padding: 6px 12px; border-radius: 6px; color: var(--sc-azure-6-3); background: var(--aegis);
    border: 1px solid var(--warn-hi); transition: transform 160ms ease, box-shadow 160ms ease, background 160ms ease;
  }
  .sig-btn:hover { background: var(--warn-hi); transform: translateY(-1px); box-shadow: 0 4px 14px rgba(245,158,11,0.28); }
  .sig-btn:active { transform: translateY(0); }
  .sig-btn:focus-visible { outline: 2px solid var(--warn-hi); outline-offset: 2px; }
  @media (max-width: 640px) {
    .sig-gate { flex-wrap: wrap; }
    .sig-btn { width: 100%; }
  }
  @media (prefers-reduced-motion: reduce) {
    .sig-gate, .sig-lock { animation: none; }
    .sig-btn { transition: none; }
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }
</style>
