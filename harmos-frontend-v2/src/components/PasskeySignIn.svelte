<script lang="ts">
  // A real WebAuthn ceremony, with every refusal named. No spinner that lies
  // about progress: the three steps light only when each one actually happens.
  import SealEvent from "./SealEvent.svelte";
  import { signInWithPasskey, registerPasskey, passkeysSupported, originIsUsable, type PasskeyResult } from "../lib/passkey";

  let principal = $state("");
  let step = $state<"idle" | "challenge" | "touch" | "verify" | "done">("idle");
  let result = $state<PasskeyResult | null>(null);
  // The seal event this ceremony caused. No timestamp is invented: the service
  // stamps its own chain, and the browser clock is not evidence.
  const seal = $derived(result?.ok ? {
    event_type: "CREDENTIAL_USED",
    principal_id: result.principalId,
    credential_id: String(result.detail?.credential_id ?? "") || undefined,
    source: "ceremony" as const,
  } : null);
  let busy = $state(false);
  let enrollOpen = $state(false);
  let regName = $state("");
  let regPhone = $state("");
  let regEmail = $state("");
  let regBusy = $state(false);
  let regMsg = $state("");
  let regErr = $state("");

  const supported = $derived(passkeysSupported());
  const usable = $derived(originIsUsable());
  const blocked = $derived(!supported || !usable);

  const STEPS = [
    { key: "challenge", label: "CHALLENGE" },
    { key: "touch", label: "TOUCH" },
    { key: "verify", label: "VERIFY" },
  ] as const;

  async function onEnroll(e: Event): Promise<void> {
    e.preventDefault();
    if (regBusy) return;
    regBusy = true; regErr = ""; regMsg = "";
    const r = await registerPasskey({ displayName: regName, phone: regPhone, email: regEmail });
    if (r.ok) { regMsg = `Passkey enrolled for ${r.principalId || regEmail}.`; regName = ""; regPhone = ""; regEmail = ""; }
    else { regErr = r.reason; }
    regBusy = false;
  }

  const rank = (k: string) => ["idle", "challenge", "touch", "verify", "done"].indexOf(k);

  async function run(): Promise<void> {
    if (busy || blocked || !principal.trim()) return;
    busy = true; result = null; step = "challenge";
    // The prompt appears inside signInWithPasskey; the step advances to touch
    // on the next frame so the operator sees which stage is waiting on them.
    const advance = setTimeout(() => { if (step === "challenge") step = "touch"; }, 220);
    const r = await signInWithPasskey(principal);
    clearTimeout(advance);
    result = r;
    step = r.ok ? "done" : "idle";
    busy = false;
  }

  function onKey(e: KeyboardEvent): void { if (e.key === "Enter") void run(); }
</script>

<section class="pk" aria-label="Sign in with a passkey">
  <header class="pk-head">
    <span class="pk-mark" aria-hidden="true">⬡</span>
    <div>
      <h3 class="pk-title">PASSKEY</h3>
      <p class="pk-sub">A device-bound WebAuthn assertion. Classical, not post-quantum — the seal it produces is.</p>
    </div>
  </header>

  {#if blocked}
    <p class="pk-block">
      {#if !supported}This browser cannot perform a WebAuthn ceremony.{:else}Passkeys require HTTPS or localhost.{/if}
      Token sign-in remains available.
    </p>
  {:else}
    <div class="pk-row">
      <label class="pk-field">
        <span class="pk-label mono">PRINCIPAL</span>
        <input class="pk-input mono" bind:value={principal} onkeydown={onKey}
          placeholder="HRM-01" autocomplete="username webauthn" spellcheck="false"
          aria-label="Principal id" disabled={busy} />
      </label>
      <button type="button" class="pk-go" onclick={run} disabled={busy || !principal.trim()}>
        {busy ? "WAITING…" : "SIGN IN"}
      </button>
    </div>

    <ol class="pk-steps" aria-label="Ceremony progress">
      {#each STEPS as s, i (s.key)}
        <li class="pk-step" class:on={rank(step) >= rank(s.key) && step !== "idle"}
            class:done={step === "done"} style="--i:{i}">
          <i class="pk-dot" aria-hidden="true"></i><span class="mono">{s.label}</span>
        </li>
      {/each}
    </ol>

    {#if step === "touch"}
      <p class="pk-wait mono" role="status">Touch your authenticator. Nothing is signed until you do.</p>
    {/if}

    {#if result}
      <p class="pk-result mono" class:ok={result.ok} role="status">
        {#if result.ok}
          ✓ Assertion verified for {result.principalId}. The credential's sign counter advanced.
        {:else}
          ✗ {result.reason}
        {/if}
      </p>
    {/if}
  {/if}

  {#if seal}<SealEvent event={seal} />{/if}

  <div class="pk-enroll-wrap">
    <button type="button" class="pk-enroll-toggle mono" onclick={() => (enrollOpen = !enrollOpen)}>
      {enrollOpen ? "HIDE ADD PASSKEY" : "+ ADD A PASSKEY"}
    </button>
    {#if enrollOpen}
      <form class="pk-enroll-form" onsubmit={onEnroll}>
        <input class="pk-in mono" type="text" bind:value={regName} placeholder="Display name" required />
        <input class="pk-in mono" type="tel" bind:value={regPhone} placeholder="+923001234567" required />
        <input class="pk-in mono" type="email" bind:value={regEmail} placeholder="operator@harmos.ai" required />
        <button type="submit" class="pk-go mono" disabled={regBusy || blocked}>{regBusy ? "ENROLLING…" : "REGISTER PASSKEY"}</button>
        {#if regErr}<p class="pk-err mono" role="alert">{regErr}</p>{/if}
        {#if regMsg}<p class="pk-ok mono" role="status">{regMsg}</p>{/if}
      </form>
    {/if}
  </div>
</section>

<style>
  .pk { border: 1px solid var(--line); border-radius: 12px; padding: 14px 16px;
    background:
      radial-gradient(120% 90% at 100% 0%, color-mix(in oklch, var(--acc, #00e5ff) 7%, transparent), transparent 60%),
      color-mix(in oklch, var(--ink) 3%, transparent); }
  .pk-head { display: flex; gap: 11px; align-items: flex-start; margin-bottom: 12px; }
  .pk-mark { flex: none; font-size: 19px; line-height: 1; color: var(--acc, #00e5ff);
    text-shadow: 0 0 14px color-mix(in oklch, var(--acc, #00e5ff) 55%, transparent); }
  .pk-title { margin: 0; font: 700 11px/1 var(--mono, monospace); letter-spacing: .26em; color: var(--ink); }
  .pk-sub { margin: 5px 0 0; font-size: 10px; line-height: 1.5; color: var(--ink-dim); max-width: 46ch; }
  .pk-block { margin: 0; font-size: 10px; line-height: 1.55; color: var(--amber);
    border-left: 2px solid var(--amber); padding-left: 10px; }
  .pk-row { display: flex; gap: 9px; align-items: flex-end; flex-wrap: wrap; }
  .pk-field { flex: 1 1 190px; display: flex; flex-direction: column; gap: 5px; }
  .pk-label { font-size: 8px; letter-spacing: .2em; color: var(--ink-dim); }
  .pk-input { width: 100%; padding: 8px 10px; border-radius: 7px; font-size: 12px;
    color: var(--ink); background: color-mix(in oklch, var(--ink) 6%, transparent);
    border: 1px solid var(--line); }
  .pk-input::placeholder { color: color-mix(in oklch, var(--ink-dim) 65%, transparent); }
  .pk-input:focus-visible, .pk-go:focus-visible { outline: 2px solid var(--acc, #00e5ff); outline-offset: 2px; }
  .pk-go:disabled { opacity: .45; cursor: not-allowed; filter: none; }
  .pk-go { flex: none; padding: 9px 16px; border-radius: 7px; cursor: pointer;
    font: 700 9px/1 var(--mono, monospace); letter-spacing: .18em;
    color: var(--sc-azure-6-2); background: linear-gradient(135deg, var(--acc, #00e5ff), var(--proof));
    border: 0; transition: filter .15s ease, transform .15s ease; }
  .pk-go:hover:not(:disabled) { transform: translateY(-1px); }
  .pk-steps { list-style: none; display: flex; gap: 7px; margin: 12px 0 0; padding: 0; flex-wrap: wrap; }
  .pk-step { display: flex; align-items: center; gap: 5px; padding: 4px 9px; border-radius: 999px;
    border: 1px solid var(--line); font-size: 8px; letter-spacing: .16em; color: var(--ink-dim);
    transition: color .2s ease, border-color .2s ease, background .2s ease; }
  .pk-dot { width: 5px; height: 5px; border-radius: 50%; background: var(--ink-dim); transition: background .2s ease; }
  .pk-step.on { color: var(--acc, #00e5ff); border-color: color-mix(in oklch, var(--acc, #00e5ff) 50%, transparent);
    background: color-mix(in oklch, var(--acc, #00e5ff) 9%, transparent); }
  .pk-step.on .pk-dot { background: var(--acc, #00e5ff); animation: pk-pulse 1.3s ease-in-out infinite; }
  .pk-step.done { color: var(--ok, #3ddc97); border-color: color-mix(in oklch, var(--ok, #3ddc97) 50%, transparent); }
  .pk-step.done .pk-dot { background: var(--ok, #3ddc97); animation: none; }
  .pk-wait { margin: 10px 0 0; font-size: 9.5px; color: var(--acc, #00e5ff); }
  .pk-result { margin: 10px 0 0; font-size: 9.5px; line-height: 1.55; color: var(--bad, #ff5d6c);
    border-left: 2px solid var(--bad, #ff5d6c); padding-left: 10px; }
  .pk-result.ok { color: var(--ok, #3ddc97); border-left-color: var(--ok, #3ddc97); }
  @keyframes pk-pulse { 0%,100% { opacity: .4; transform: scale(.8); } 50% { opacity: 1; transform: scale(1.25); } }
  @media (max-width: 620px) { .pk-go { flex: 1 1 100%; } }
  @media (prefers-reduced-motion: reduce) {
    .pk-step.on .pk-dot { animation: none; }
    .pk-go:hover:not(:disabled) { transform: none; }
  }
.pk-enroll-wrap{margin-top:10px;border-top:1px solid var(--line);padding-top:8px}.pk-enroll-toggle{background:transparent;border:1px solid var(--line);border-radius:6px;color:var(--proof);font-size:9.5px;letter-spacing:.14em;padding:5px 10px;cursor:pointer}.pk-enroll-form{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}.pk-ok{margin:4px 0 0;font-size:10px;color:var(--intel)}
</style>
