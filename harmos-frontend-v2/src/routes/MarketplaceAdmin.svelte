<script lang="ts">
  import ProvChip from "../components/ProvChip.svelte";
  import { onMount, onDestroy } from "svelte";
  import { api } from "../lib/api";

  type RealmType = "P2P" | "B2B" | "B2C" | "C2C" | "B2B2C";
  type Any = Record<string, unknown>;
  interface Signer { key_id: string; public_key_hex: string; key_class: string; realm_scope: string }
  interface RegisterRes { realm_id: string; signer: Signer; delegation: { body: unknown; signature_hex: string }; seed_hex: string; created_at: string }
  interface VerifyRes { verified: boolean; key_id: string; public_key_hex: string; realm_id: string; checked_at: string; reason: string; reason_code?: string }

  const REALM_TYPES: RealmType[] = ["P2P", "B2B", "B2C", "C2C", "B2B2C"];
  const SWATCHES = ["#00e5ff", "#00bb7f", "#f59e0b", "#ff2d55", "#a855f7", "#7aa0d2"];
  const DEFAULT_CTX = "HARMOS-SIG-V2:marketplace:verify";

  let slug = $state("");
  let name = $state("");
  let realmType = $state<RealmType>("P2P");
  let tagline = $state("");
  let accent = $state("#00e5ff");
  let registering = $state(false);
  let regError = $state("");
  let slugTaken = $state(false);
  let reg = $state<RegisterRes | null>(null);
  let seedOpen = $state(false);
  let seedStored = $state(false);
  let copied = $state<string | null>(null);
  let retry = $state<{ seconds: number; run: () => void } | null>(null);

  let vKeyId = $state("");
  let vPayload = $state("");
  let vSig = $state("");
  let vCtx = $state(DEFAULT_CTX);
  let verifying = $state(false);
  let vError = $state("");
  let vRes = $state<VerifyRes | null>(null);

  let canRegister = $derived(slug.trim().length > 1 && name.trim().length > 1 && !registering);
  let canVerify = $derived(vKeyId.trim() !== "" && vPayload.trim() !== "" && vSig.trim() !== "" && !verifying);

  function statusOf(e: unknown): number { return typeof e === "object" && e !== null ? ((e as { status?: number }).status ?? 0) : 0; }
  function retrySecs(e: unknown): number {
    const n = typeof e === "object" && e !== null ? (e as { retryAfterS?: number | null }).retryAfterS : null;
    return typeof n === "number" && Number.isFinite(n) && n > 0 ? Math.ceil(n) : 30;
  }
  function msg(e: unknown, fallback: string): string { return e instanceof Error ? e.message : fallback; }

  async function copy(text: string, tag: string) {
    try { await navigator.clipboard.writeText(text); copied = tag; setTimeout(() => { if (copied === tag) copied = null; }, 1500); }
    catch { copied = null; }
  }

  async function register() {
    if (!canRegister) return;
    registering = true; regError = ""; slugTaken = false; retry = null;
    try {
      const res = await api.request<RegisterRes>("/v1/marketplace/register", {
        method: "POST",
        body: JSON.stringify({ slug: slug.trim(), name: name.trim(), realm_type: realmType, tagline: tagline.trim(), accent }),
      });
      reg = res; seedStored = false; seedOpen = true;
    } catch (e) {
      const s = statusOf(e);
      if (s === 409) { slugTaken = true; regError = "SLUG TAKEN — choose another; your other fields are kept."; }
      else if (s === 503) { retry = { seconds: retrySecs(e), run: () => void register() }; }
      else if (s === 401 || s === 403) { regError = "REGISTRATION DEMANDED SIGN-IN — this console requires an operator credential; nothing was created."; }
      else if (s === 422) { regError = "VALIDATION REFUSED — " + msg(e, "check slug, name and realm type."); }
      else { regError = "REGISTRATION REFUSED — " + msg(e, "the realm was not created."); }
    }
    registering = false;
  }

  async function verify() {
    if (!canVerify) return;
    verifying = true; vError = ""; vRes = null;
    try {
      vRes = await api.request<VerifyRes>("/v1/marketplace/verify", {
        method: "POST",
        body: JSON.stringify({ key_id: vKeyId.trim(), payload_b64: vPayload.trim(), signature_hex: vSig.trim(), context: vCtx.trim() || DEFAULT_CTX }),
      });
    } catch (e) {
      const s = statusOf(e);
      vError = s === 401 || s === 403
        ? "VERIFY ENDPOINT DEMANDED SIGN-IN — independent verification is unavailable, so nothing was checked."
        : "VERIFY REQUEST FAILED — " + msg(e, "the check could not run.");
    }
    verifying = false;
  }

  function reasonCopy(r: VerifyRes): string {
    switch (r.reason_code) {
      case "key_not_registered": return "KEY NOT REGISTERED";
      case "signer_not_active": return "SIGNER NOT ACTIVE";
      case "payload_malformed": return "MALFORMED PAYLOAD";
      case "signature_mismatch": return "SIGNATURE DOES NOT MATCH";
      case "verify_error": return "VERIFICATION ERROR";
      default: return r.reason ? r.reason.toUpperCase() : "SIGNATURE INVALID";
    }
  }
  function closeSeed() { if (seedStored) seedOpen = false; }
  // mk-countdown: 503 retryAfterS ticks live; interval cleared on destroy.
  let countdownTimer: ReturnType<typeof setInterval> | undefined;
  onMount(() => {
    countdownTimer = setInterval(() => { if (retry && retry.seconds > 0) retry.seconds -= 1; }, 1000);
  });
  onDestroy(() => { if (countdownTimer) clearInterval(countdownTimer); });
</script>

<section class="mk" style="--mk-accent: {accent}">
  <div class="mk-bg" aria-hidden="true"></div>
  <header class="mk-head">
    <div class="mk-eyebrow mono">HARMOS · MARKETPLACE <ProvChip /></div>
    <h1 class="mk-title">Realm signing console</h1>
    <p class="mk-lede">Register a realm, custody its signing seed, and verify any receipt independently. ML-DSA-87 · SHA-512 · context-bound signatures.</p>
  </header>
<p class="harmos-plain-sub" data-plain-subtitle="1">Review listings, set guardrails, and manage marketplace trading rules.</p>


  {#if retry}
    <div class="mk-retry mono" role="alert" aria-live="assertive">
      <span class="mk-retry-dot" aria-hidden="true"></span>
      <span class="mk-retry-text">SEAL SIGNER UNAVAILABLE — REGISTRATION WAS REFUSED, NOT COMMITTED · RETRY ({retry.seconds}s)</span>
      <button type="button" class="mk-retry-btn mono" onclick={() => { const r = retry; retry = null; r?.run(); }}>RETRY</button>
      <button type="button" class="mk-retry-dismiss mono" onclick={() => (retry = null)} aria-label="Dismiss">DISMISS</button>
    </div>
  {/if}

  <div class="mk-grid">
    <form class="mk-panel" onsubmit={(e) => { e.preventDefault(); void register(); }}>
      <div class="mk-panel-head"><span class="mk-dot" aria-hidden="true"></span><h2 class="mk-h2 mono">REGISTER A REALM</h2></div>
      <label class="mk-field"><span class="mk-label mono">SLUG</span>
        <input class="mk-input mono" class:mk-bad={slugTaken} bind:value={slug} placeholder="acme-market" autocomplete="off" spellcheck="false" />
      </label>
      <label class="mk-field"><span class="mk-label mono">NAME</span>
        <input class="mk-input mono" bind:value={name} placeholder="Acme Market" autocomplete="off" />
      </label>
      <div class="mk-field"><span class="mk-label mono">REALM TYPE</span>
        <div class="mk-seg" role="radiogroup" aria-label="Realm type">
          {#each REALM_TYPES as rt}
            <button type="button" role="radio" aria-checked={realmType === rt} class="mk-seg-btn mono" class:mk-on={realmType === rt} onclick={() => (realmType = rt)}>{rt}</button>
          {/each}
        </div>
      </div>
      <label class="mk-field"><span class="mk-label mono">TAGLINE <em>optional</em></span>
        <input class="mk-input mono" bind:value={tagline} placeholder="Verified goods, sealed receipts" autocomplete="off" />
      </label>
      <div class="mk-field"><span class="mk-label mono">ACCENT</span>
        <div class="mk-swatches">
          {#each SWATCHES as sw}
            <button type="button" class="mk-swatch" class:mk-on={accent === sw} style="--sw: {sw}" aria-label="Accent {sw}" aria-pressed={accent === sw} onclick={() => (accent = sw)}></button>
          {/each}
          <input type="color" class="mk-color" bind:value={accent} aria-label="Custom accent" />
        </div>
      </div>
      {#if regError}<div class="mk-err mono" role="alert" aria-live="assertive">{regError}</div>{/if}
      <button type="submit" class="mk-cta mono" disabled={!canRegister}>
        {registering ? "REGISTERING…" : "REGISTER REALM"}
      </button>
      {#if registering}<div class="mk-load" aria-hidden="true"></div>{/if}
      <p class="mk-note">The signing seed is shown once. Harmos stores only the public key.</p>
    </form>

    <form class="mk-panel" onsubmit={(e) => { e.preventDefault(); void verify(); }}>
      <div class="mk-panel-head"><span class="mk-dot mk-dot-v" aria-hidden="true"></span><h2 class="mk-h2 mono">VERIFY A RECEIPT</h2></div>
      <label class="mk-field"><span class="mk-label mono">KEY ID</span>
        <input class="mk-input mono" bind:value={vKeyId} placeholder="key_…" autocomplete="off" spellcheck="false" />
      </label>
      <label class="mk-field"><span class="mk-label mono">PAYLOAD (BASE64)</span>
        <textarea class="mk-input mk-area mono" bind:value={vPayload} placeholder="eyJvcmRlciI6…" spellcheck="false"></textarea>
      </label>
      <label class="mk-field"><span class="mk-label mono">SIGNATURE (HEX · 9254)</span>
        <textarea class="mk-input mk-area mono" bind:value={vSig} placeholder="ML-DSA-87 signature hex" spellcheck="false"></textarea>
      </label>
      <label class="mk-field"><span class="mk-label mono">CONTEXT</span>
        <input class="mk-input mono" bind:value={vCtx} spellcheck="false" />
      </label>
      {#if vError}<div class="mk-err mono" role="alert" aria-live="assertive">{vError}</div>{/if}
      <button type="submit" class="mk-cta mk-cta-v mono" disabled={!canVerify}>
        {verifying ? "VERIFYING…" : "VERIFY SIGNATURE"}
      </button>

      {#if verifying}<div class="mk-load mk-load-v" aria-hidden="true"></div>{/if}
      {#if vRes}
        <div class="mk-verdict mono" class:mk-ok={vRes.verified} class:mk-no={!vRes.verified} role="status" aria-live="polite">
          <div class="mk-verdict-head">{vRes.verified ? "SIGNATURE VALID" : reasonCopy(vRes)}</div>
          <div class="mk-verdict-sub">{vRes.verified ? "Verified under the registered key." : "Checked against the registered public key below."}</div>
          <div class="mk-kv"><span>REALM</span><b>{vRes.realm_id || "—"}</b></div>
          <div class="mk-kv"><span>KEY</span><b>{vRes.key_id || "—"}</b></div>
          <div class="mk-kv"><span>CHECKED</span><b>{vRes.checked_at || "—"}</b></div>
          {#if vRes.public_key_hex}
            <div class="mk-pub"><span class="mk-label mono">PUBLIC KEY</span>
              <code class="mk-code">{vRes.public_key_hex.slice(0, 64)}…</code>
              <button type="button" class="mk-mini mono" onclick={() => copy(vRes?.public_key_hex ?? "", "vpk")}>{copied === "vpk" ? "COPIED" : "COPY"}</button>
            </div>
          {/if}
        </div>
      {:else}
        <div class="mk-idle mono">No receipt checked yet. Any party can verify without trusting Harmos.</div>
      {/if}
    </form>
  </div>

  {#if reg && !seedOpen}
    <div class="mk-result mono">
      <div class="mk-panel-head"><span class="mk-dot mk-dot-ok" aria-hidden="true"></span><h2 class="mk-h2 mono">REALM REGISTERED</h2></div>
      <div class="mk-kv"><span>REALM ID</span><b>{reg.realm_id}</b><button type="button" class="mk-mini mono" onclick={() => copy(reg?.realm_id ?? "", "rid")}>{copied === "rid" ? "COPIED" : "COPY"}</button></div>
      <div class="mk-kv"><span>KEY ID</span><b>{reg.signer.key_id}</b><button type="button" class="mk-mini mono" onclick={() => copy(reg?.signer.key_id ?? "", "kid")}>{copied === "kid" ? "COPIED" : "COPY"}</button></div>
      <div class="mk-kv"><span>KEY CLASS</span><b>{reg.signer.key_class}</b></div>
      <div class="mk-pub"><span class="mk-label mono">PUBLIC KEY</span><code class="mk-code">{reg.signer.public_key_hex.slice(0, 64)}…</code><button type="button" class="mk-mini mono" onclick={() => copy(reg?.signer.public_key_hex ?? "", "pk")}>{copied === "pk" ? "COPIED" : "COPY"}</button></div>
      <div class="mk-pub"><span class="mk-label mono">DELEGATION SIG</span><code class="mk-code">{reg.delegation.signature_hex.slice(0, 64)}…</code><button type="button" class="mk-mini mono" onclick={() => copy(reg?.delegation.signature_hex ?? "", "ds")}>{copied === "ds" ? "COPIED" : "COPY"}</button></div>
    </div>
  {/if}
</section>

{#if seedOpen && reg}
  <div class="mk-veil" role="dialog" aria-modal="true" aria-label="Signing seed — shown once">
    <div class="mk-seed">
      <div class="mk-seed-glow" aria-hidden="true"></div>
      <div class="mk-seed-eyebrow mono">SHOWN ONCE · NEVER AGAIN</div>
      <h2 class="mk-seed-title">This is your signing seed.</h2>
      <p class="mk-seed-warn">Store it in your vault. Harmos never shows it again. Losing it requires re-registration.</p>
      <div class="mk-seed-box">
        <code class="mk-seed-hex mono">{reg.seed_hex}</code>
        <button type="button" class="mk-seed-copy mono" onclick={() => copy(reg?.seed_hex ?? "", "seed")}>{copied === "seed" ? "COPIED ✓" : "COPY SEED"}</button>
      </div>
      <label class="mk-seed-confirm">
        <input type="checkbox" bind:checked={seedStored} />
        <span>I have stored the seed in my vault.</span>
      </label>
      <button type="button" class="mk-seed-done mono" disabled={!seedStored} onclick={closeSeed}>ENTER CONSOLE</button>
    </div>
  </div>
{/if}

<style>
  .mk { position: relative; max-width: 1180px; margin: 0 auto; padding: 30px 22px 60px; color: rgb(var(--pal-ffffff) / 0.92); }
  .mk-bg { position: absolute; inset: 0; z-index: -1; pointer-events: none;
    background:
      radial-gradient(60% 40% at 12% 0%, color-mix(in srgb, var(--mk-accent) 14%, transparent), transparent 60%),
      radial-gradient(50% 40% at 92% 8%, rgb(var(--pal-a855f7) / 0.10), transparent 60%),
      radial-gradient(70% 50% at 50% 110%, rgb(var(--pal-00bb7f) / 0.07), transparent 60%); }
  .mk-head { margin-bottom: 20px; animation: mk-rise .4s cubic-bezier(.2,.7,.2,1) both; }
  .mk-eyebrow { font-size: 10px; letter-spacing: .26em; color: var(--mk-accent); }
  .mk-title { margin: 6px 0 8px; font-size: 30px; font-weight: 800; letter-spacing: -.01em;
    background: linear-gradient(92deg, rgb(var(--pal-ffffff)), color-mix(in srgb, var(--mk-accent) 70%, rgb(var(--pal-ffffff))));
    -webkit-background-clip: text; background-clip: text; color: transparent; }
  .mk-lede { max-width: 64ch; margin: 0; font-size: 13px; line-height: 1.6; color: rgb(var(--pal-7aa0d2) / 0.92); }
  .mk-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; align-items: start; }
  .mk-panel { display: flex; flex-direction: column; gap: 13px; padding: 20px; border-radius: var(--r-xl, 14px);
    border: 1px solid rgb(var(--pal-ffffff) / 0.09);
    background: linear-gradient(180deg, rgb(var(--pal-ffffff) / 0.035), rgb(var(--pal-000000) / 0.16));
    box-shadow: 0 18px 50px rgb(var(--pal-000000) / 0.34); animation: mk-rise .45s cubic-bezier(.2,.7,.2,1) both; }
  .mk-panel:nth-child(2) { animation-delay: .06s; }
  .mk-panel-head { display: flex; align-items: center; gap: 9px; }
  .mk-dot { width: 8px; height: 8px; border-radius: 50%; background: var(--mk-accent); box-shadow: 0 0 10px var(--mk-accent); }
  .mk-dot-v { background: rgb(var(--pal-a855f7)); box-shadow: 0 0 10px rgb(var(--pal-a855f7)); }
  .mk-dot-ok { background: rgb(var(--pal-00bb7f)); box-shadow: 0 0 10px rgb(var(--pal-00bb7f)); }
  .mk-h2 { margin: 0; font-size: 12px; font-weight: 700; letter-spacing: .18em; }
  .mk-field { display: flex; flex-direction: column; gap: 6px; }
  .mk-label { font-size: 9.5px; letter-spacing: .16em; color: rgb(var(--pal-7aa0d2) / 0.95); }
  .mk-label em { font-style: normal; opacity: .6; letter-spacing: .08em; }
  .mk-input { width: 100%; box-sizing: border-box; padding: 10px 12px; font-size: 12.5px; color: rgb(var(--pal-ffffff) / 0.95);
    background: rgb(var(--pal-000000) / 0.28); border: 1px solid rgb(var(--pal-ffffff) / 0.12); border-radius: var(--r-md, 4px);
    transition: border-color .16s ease, box-shadow .16s ease, background .16s ease; }
  .mk-input::placeholder { color: rgb(var(--pal-7aa0d2) / 0.45); }
  .mk-input:hover { border-color: rgb(var(--pal-ffffff) / 0.22); }
  .mk-input:focus-visible { outline: none; border-color: var(--mk-accent); box-shadow: 0 0 0 3px color-mix(in srgb, var(--mk-accent) 26%, transparent); }
  .mk-bad { border-color: rgb(var(--pal-ef4444)) !important; box-shadow: 0 0 0 3px rgb(var(--pal-ef4444) / 0.22); }
  .mk-area { min-height: 74px; resize: vertical; line-height: 1.5; }
  .mk-seg { display: flex; flex-wrap: wrap; gap: 6px; }
  .mk-seg-btn { padding: 7px 11px; font-size: 10.5px; letter-spacing: .1em; cursor: pointer; color: rgb(var(--pal-7aa0d2) / 0.95);
    background: rgb(var(--pal-000000) / 0.24); border: 1px solid rgb(var(--pal-ffffff) / 0.12); border-radius: var(--r-full, 999px);
    transition: transform .12s ease, border-color .16s ease, color .16s ease, background .16s ease; }
  .mk-seg-btn:hover { transform: translateY(-1px); border-color: rgb(var(--pal-ffffff) / 0.3); color: rgb(var(--pal-ffffff)); }
  .mk-seg-btn:focus-visible { outline: 2px solid var(--mk-accent); outline-offset: 2px; }
  .mk-on { color: rgb(var(--pal-000000) / 0.85); background: var(--mk-accent); border-color: var(--mk-accent); font-weight: 700; }
  .mk-swatches { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .mk-swatch { width: 26px; height: 26px; border-radius: 50%; cursor: pointer; background: var(--sw);
    border: 2px solid transparent; box-shadow: 0 0 0 1px rgb(var(--pal-ffffff) / 0.16); transition: transform .12s ease, box-shadow .16s ease; }
  .mk-swatch:hover { transform: scale(1.12); }
  .mk-swatch:focus-visible { outline: 2px solid rgb(var(--pal-ffffff)); outline-offset: 2px; }
  .mk-swatch.mk-on { box-shadow: 0 0 0 2px rgb(var(--pal-ffffff)), 0 0 12px var(--sw); }
  .mk-color { width: 30px; height: 30px; padding: 0; border: 1px solid rgb(var(--pal-ffffff) / 0.2); border-radius: var(--r-md, 4px); background: none; cursor: pointer; }
  .mk-err { padding: 9px 12px; font-size: 10.5px; letter-spacing: .06em; color: rgb(var(--pal-ff4d5e)); border-radius: var(--r-md, 4px);
    border: 1px solid rgb(var(--pal-ef4444) / 0.4); background: rgb(var(--pal-ef4444) / 0.1); }
  .mk-cta { margin-top: 2px; padding: 12px 16px; font-size: 12px; font-weight: 700; letter-spacing: .14em; cursor: pointer; color: rgb(var(--pal-000000) / 0.85);
    background: linear-gradient(92deg, var(--mk-accent), color-mix(in srgb, var(--mk-accent) 60%, rgb(var(--pal-ffffff))));
    border: none; border-radius: var(--r-md, 4px); transition: transform .12s ease, filter .16s ease, box-shadow .16s ease;
    box-shadow: 0 8px 24px color-mix(in srgb, var(--mk-accent) 30%, transparent); }
  .mk-cta:hover:not(:disabled) { transform: translateY(-1px); filter: brightness(1.08); }
  .mk-cta:active:not(:disabled) { transform: translateY(0); }
  .mk-cta:focus-visible { outline: 2px solid rgb(var(--pal-ffffff)); outline-offset: 2px; }
  .mk-cta:disabled { opacity: .45; cursor: not-allowed; box-shadow: none; }
  .mk-cta-v { background: linear-gradient(92deg, rgb(var(--pal-a855f7)), color-mix(in srgb, rgb(var(--pal-a855f7)) 60%, rgb(var(--pal-ffffff)))); box-shadow: 0 8px 24px rgb(var(--pal-a855f7) / 0.3); }
  .mk-note { margin: 0; font-size: 10.5px; line-height: 1.5; color: rgb(var(--pal-7aa0d2) / 0.75); }
  .mk-idle { padding: 14px; font-size: 11px; line-height: 1.5; color: rgb(var(--pal-7aa0d2) / 0.8); border: 1px dashed rgb(var(--pal-ffffff) / 0.14); border-radius: var(--r-md, 4px); }
  .mk-verdict { display: flex; flex-direction: column; gap: 7px; padding: 14px; border-radius: var(--r-md, 4px); animation: mk-rise .3s ease both; }
  .mk-ok { border: 1px solid rgb(var(--pal-00bb7f) / 0.5); background: rgb(var(--pal-00bb7f) / 0.1); }
  .mk-no { border: 1px solid rgb(var(--pal-ef4444) / 0.5); background: rgb(var(--pal-ef4444) / 0.1); }
  .mk-verdict-head { font-size: 13px; font-weight: 800; letter-spacing: .12em; }
  .mk-ok .mk-verdict-head { color: rgb(var(--pal-22c55e)); }
  .mk-no .mk-verdict-head { color: rgb(var(--pal-ff4d5e)); }
  .mk-verdict-sub { font-size: 10.5px; color: rgb(var(--pal-7aa0d2) / 0.9); }
  .mk-kv { display: flex; align-items: center; gap: 10px; font-size: 11px; }
  .mk-kv span { min-width: 74px; font-size: 9px; letter-spacing: .14em; color: rgb(var(--pal-7aa0d2) / 0.8); }
  .mk-kv b { font-weight: 600; color: rgb(var(--pal-ffffff) / 0.92); word-break: break-all; }
  .mk-pub { display: flex; align-items: center; gap: 9px; flex-wrap: wrap; }
  .mk-code { font-size: 10.5px; color: rgb(var(--pal-ffffff) / 0.85); background: rgb(var(--pal-000000) / 0.3); padding: 4px 8px; border-radius: var(--r-sm, 3px); word-break: break-all; }
  .mk-mini { padding: 4px 9px; font-size: 9px; letter-spacing: .1em; cursor: pointer; color: rgb(var(--pal-7aa0d2)); background: none; border: 1px solid rgb(var(--pal-ffffff) / 0.18); border-radius: var(--r-sm, 3px); transition: color .14s ease, border-color .14s ease; }
  .mk-mini:hover { color: rgb(var(--pal-ffffff)); border-color: rgb(var(--pal-ffffff) / 0.4); }
  .mk-mini:focus-visible { outline: 2px solid var(--mk-accent); outline-offset: 2px; }
  .mk-result { margin-top: 18px; display: flex; flex-direction: column; gap: 9px; padding: 18px; border-radius: var(--r-xl, 14px);
    border: 1px solid rgb(var(--pal-00bb7f) / 0.35); background: linear-gradient(180deg, rgb(var(--pal-00bb7f) / 0.07), rgb(var(--pal-000000) / 0.16)); animation: mk-rise .4s ease both; }
  .mk-retry { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin: 0 0 16px; padding: 10px 13px; font-size: 10.5px; letter-spacing: .06em;
    color: rgb(var(--pal-ffb000)); border: 1px solid rgb(var(--pal-f59e0b) / 0.45); border-radius: var(--r-md, 4px);
    background: linear-gradient(90deg, rgb(var(--pal-f59e0b) / 0.13), rgb(var(--pal-f59e0b) / 0.04)); animation: mk-rise .24s ease both; }
  .mk-retry-dot { width: 7px; height: 7px; border-radius: 50%; background: rgb(var(--pal-ffb000)); box-shadow: 0 0 8px rgb(var(--pal-ffb000)); animation: mk-pulse 1.8s ease-in-out infinite; }
  .mk-retry-text { flex: 1 1 260px; min-width: 0; line-height: 1.5; }
  .mk-retry-btn, .mk-retry-dismiss { padding: 5px 11px; font-size: 10px; letter-spacing: .08em; cursor: pointer; border-radius: var(--r-sm, 3px); transition: background .14s ease, transform .12s ease; }
  .mk-retry-btn { color: rgb(var(--pal-ffd977)); background: rgb(var(--pal-f59e0b) / 0.18); border: 1px solid rgb(var(--pal-f59e0b) / 0.6); }
  .mk-retry-btn:hover { background: rgb(var(--pal-f59e0b) / 0.32); transform: translateY(-1px); }
  .mk-retry-dismiss { color: rgb(var(--pal-7aa0d2)); background: none; border: 1px solid rgb(var(--pal-7aa0d2) / 0.35); }
  .mk-retry-btn:focus-visible, .mk-retry-dismiss:focus-visible { outline: 2px solid rgb(var(--pal-00e5ff)); outline-offset: 2px; }
  .mk-veil { position: fixed; inset: 0; z-index: 90; display: grid; place-items: center; padding: 22px;
    background: rgb(var(--pal-000000) / 0.78); backdrop-filter: blur(7px); animation: mk-fade .22s ease both; }
  .mk-seed { position: relative; width: min(620px, 100%); box-sizing: border-box; padding: 30px 28px; overflow: hidden;
    border-radius: var(--r-xl, 14px); border: 1px solid rgb(var(--pal-f59e0b) / 0.5);
    background: linear-gradient(180deg, rgb(var(--pal-ffffff) / 0.05), rgb(var(--pal-000000) / 0.4));
    box-shadow: 0 30px 90px rgb(var(--pal-000000) / 0.6); animation: mk-rise .3s cubic-bezier(.2,.7,.2,1) both; }
  .mk-seed-glow { position: absolute; inset: -40% -20% auto; height: 200px; pointer-events: none;
    background: radial-gradient(50% 60% at 50% 40%, rgb(var(--pal-f59e0b) / 0.22), transparent 70%); filter: blur(8px); }
  .mk-seed-eyebrow { position: relative; font-size: 10px; letter-spacing: .26em; color: rgb(var(--pal-ffb000)); }
  .mk-seed-title { position: relative; margin: 8px 0 6px; font-size: 23px; font-weight: 800; }
  .mk-seed-warn { position: relative; margin: 0 0 16px; font-size: 12.5px; line-height: 1.6; color: rgb(var(--pal-ffd977) / 0.92); }
  .mk-seed-box { position: relative; display: flex; align-items: center; gap: 10px; padding: 13px; border-radius: var(--r-md, 4px);
    border: 1px solid rgb(var(--pal-f59e0b) / 0.4); background: rgb(var(--pal-000000) / 0.4); }
  .mk-seed-hex { flex: 1; min-width: 0; font-size: 12px; line-height: 1.5; word-break: break-all; color: rgb(var(--pal-ffffff) / 0.95); }
  .mk-seed-copy { flex: none; padding: 9px 13px; font-size: 10.5px; font-weight: 700; letter-spacing: .1em; cursor: pointer; color: rgb(var(--pal-000000) / 0.85);
    background: rgb(var(--pal-ffb000)); border: none; border-radius: var(--r-sm, 3px); transition: transform .12s ease, filter .14s ease; }
  .mk-seed-copy:hover { transform: translateY(-1px); filter: brightness(1.08); }
  .mk-seed-copy:focus-visible { outline: 2px solid rgb(var(--pal-ffffff)); outline-offset: 2px; }
  .mk-seed-confirm { position: relative; display: flex; align-items: center; gap: 10px; margin: 16px 0 14px; font-size: 12.5px; cursor: pointer; color: rgb(var(--pal-ffffff) / 0.9); }
  .mk-seed-confirm input { width: 17px; height: 17px; accent-color: rgb(var(--pal-ffb000)); cursor: pointer; }
  .mk-seed-done { position: relative; width: 100%; padding: 12px; font-size: 12px; font-weight: 700; letter-spacing: .14em; cursor: pointer; color: rgb(var(--pal-000000) / 0.85);
    background: linear-gradient(92deg, rgb(var(--pal-00bb7f)), rgb(var(--pal-22c55e))); border: none; border-radius: var(--r-md, 4px); transition: transform .12s ease, filter .14s ease; }
  .mk-seed-done:hover:not(:disabled) { transform: translateY(-1px); filter: brightness(1.07); }
  .mk-seed-done:disabled { opacity: .4; cursor: not-allowed; }
  .mk-seed-done:focus-visible { outline: 2px solid rgb(var(--pal-ffffff)); outline-offset: 2px; }
  .mk-area::-webkit-scrollbar, .mk-seed-hex::-webkit-scrollbar { width: 8px; height: 8px; }
  .mk-area::-webkit-scrollbar-track, .mk-seed-hex::-webkit-scrollbar-track { background: rgb(var(--pal-000000) / 0.3); }
  .mk-area::-webkit-scrollbar-thumb, .mk-seed-hex::-webkit-scrollbar-thumb { background: color-mix(in srgb, var(--mk-accent) 50%, transparent); border-radius: 4px; }
  .mk-area::-webkit-scrollbar-thumb:hover, .mk-seed-hex::-webkit-scrollbar-thumb:hover { background: var(--mk-accent); }
  @keyframes mk-rise { from { opacity: 0; transform: translateY(9px); } to { opacity: 1; transform: none; } }
  @keyframes mk-fade { from { opacity: 0; } to { opacity: 1; } }
  @keyframes mk-pulse { 0%,100% { opacity: 1; } 50% { opacity: .35; } }
  @media (max-width: 900px) { .mk-grid { grid-template-columns: 1fr; } .mk-title { font-size: 25px; } }
  @media (max-width: 620px) { .mk { padding: 22px 14px 46px; } .mk-panel { padding: 16px; } .mk-title { font-size: 22px; } .mk-seed { padding: 22px 18px; } .mk-seed-title { font-size: 19px; } }
  @media (prefers-reduced-motion: reduce) {
    .mk-head, .mk-panel, .mk-result, .mk-retry, .mk-veil, .mk-seed, .mk-verdict { animation-duration: .001ms; }
    .mk-retry-dot { animation: none; }
    .mk-cta:hover:not(:disabled), .mk-seg-btn:hover, .mk-swatch:hover, .mk-seed-copy:hover, .mk-seed-done:hover:not(:disabled), .mk-retry-btn:hover { transform: none; }
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  code, .mono { font-variant-numeric: tabular-nums; }
.mk-load { height: 3px; border-radius: 2px; overflow: hidden; background: rgb(var(--pal-ffffff) / 0.08); position: relative; }
.mk-load::after { content: ""; position: absolute; inset: 0; background: linear-gradient(90deg, transparent, var(--mk-accent), transparent); animation: mk-scan 1.1s linear infinite; }
.mk-load-v::after { background: linear-gradient(90deg, transparent, rgb(var(--pal-a855f7)), transparent); }
@keyframes mk-scan { from { transform: translateX(-100%); } to { transform: translateX(100%); } }
@media (prefers-reduced-motion: reduce) { .mk-load::after { animation: none; } }
</style>
