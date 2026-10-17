<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // EnterGate — the Bazar front door (screen 2/26 · #/bazar/enter)
  // Two steps: phone → WhatsApp OTP → bearer session. The WhatsApp seam
  // is a KEY DAY integration: until the four WHATSAPP_* vars land in the
  // gateway's env, the OTP request answers 503 integration_not_configured
  // and this gate says exactly that — honestly, by name, never a pretend
  // code field that goes nowhere.
  // ═════════════════════════════════════════════════════════════════════
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bzSignIn, errLine } from "../../lib/bazar.svelte";

  let phone = $state("");
  let code = $state("");
  let step = $state<"phone" | "code">("phone");
  let busy = $state(false);
  let err = $state("");
  let errCode = $state("");
  let devHint = $state("");

  const phoneOk = $derived(/^\+[1-9]\d{6,14}$/.test(phone.trim()));

  async function requestOtp(): Promise<void> {
    busy = true; err = ""; errCode = "";
    try {
      await gateway.bazar.otpRequest(phone.trim());
      step = "code";
    } catch (e) {
      err = errLine(e);
      errCode = (e as { code?: string }).code ?? "";
      const ctx = (e as { context?: { missing?: string[] } }).context;
      if (ctx?.missing?.length) {
        devHint = `Gateway reports missing env: ${ctx.missing.join(", ")}`;
      }
    } finally {
      busy = false;
    }
  }

  async function verify(): Promise<void> {
    busy = true; err = "";
    try {
      const res = await gateway.bazar.otpVerify(phone.trim(), code.trim());
      bzSignIn(res.access_token, res.herald ?? null, res.expires_in_s);
      // The funnel routes on the flags the gateway returns.
      if (res.became_realm_owner) go("/bazar/realm/genesis/console");
      else if (res.is_new_human) go("/bazar/me");
      else go("/bazar/deals");
    } catch (e) {
      err = errLine(e);
    } finally {
      busy = false;
    }
  }
</script>

<section class="bz-panel eg-panel">
  <h2 class="bz-title">ENTER THE BAZAR</h2>
  <p class="bz-sub">One phone number, one herald passport, one Verdict score that
    follows you across every realm. The code arrives over WhatsApp; the session
    lasts thirty days on this device.</p>

  {#if step === "phone"}
    <label class="bz-label" for="eg-phone">PHONE — INTERNATIONAL FORMAT</label>
    <input id="eg-phone" class="bz-input" placeholder="+92 300 1234567 → +923001234567"
           bind:value={phone} onkeydown={(e) => e.key === "Enter" && phoneOk && requestOtp()} />
    <p class="eg-hint">E.164: a plus, the country code, the number. No spaces.</p>
    <div class="bz-row bz-mt">
      <button class="bz-btn" onclick={requestOtp} disabled={!phoneOk || busy}>
        {busy ? "ASKING THE GATEWAY…" : "SEND THE CODE"}
      </button>
      <button class="bz-btn ghost" data-nav onclick={() => go("/bazar")}>BACK TO THE SQUARE</button>
    </div>
  {:else}
    <label class="bz-label" for="eg-code">THE SIX DIGITS</label>
    <input id="eg-code" class="bz-input eg-code" placeholder="••••••" maxlength="8"
           bind:value={code} onkeydown={(e) => e.key === "Enter" && code.trim() && verify()} />
    <div class="bz-row bz-mt">
      <button class="bz-btn" onclick={verify} disabled={!code.trim() || busy}>
        {busy ? "VERIFYING…" : "VERIFY & ENTER"}
      </button>
      <button class="bz-btn ghost" onclick={() => { step = "phone"; err = ""; }}>WRONG NUMBER</button>
    </div>
  {/if}

  {#if err}
    <div class="bz-err">
      {err}
      {#if errCode === "integration_not_configured"}
        <p class="eg-keyday">The WhatsApp seam is a <b>Key Day</b> integration — the
          gateway is up, honest, and waiting for its credentials. Looking around the
          square needs no code; only acting does.</p>
        {#if devHint}<p class="eg-dev bz-hash">{devHint}</p>{/if}
      {/if}
    </div>
  {/if}
</section>

<section class="bz-panel bz-mt">
  <h3 class="bz-title" style="font-size:12px">WHAT THE CODE BUYS YOU</h3>
  <div class="bz-grid three bz-mt">
    <div class="eg-law"><b>A PASSPORT</b><p>Your herald ID and Verdict score (born at 50) — masked to strangers, yours to show.</p></div>
    <div class="eg-law"><b>DEAL ROOMS</b><p>Open rooms, seal payment proofs, ship, confirm — every step a merkle leaf.</p></div>
    <div class="eg-law"><b>A VOICE THAT MATTERS</b><p>Vouch for others, found a realm, stand in the court. Reputation is the only currency that compounds.</p></div>
  </div>
</section>

<style>
  .eg-panel { max-width: 560px; margin: 0 auto; }
  .eg-hint { font-size: 10.5px; color: var(--dim); margin: 6px 0 0; }
  .eg-code { letter-spacing: 8px; font-size: 20px; text-align: center; }
  .eg-keyday { margin: 8px 0 0; }
  .eg-dev { margin: 8px 0 0; font-size: 10.5px; }
  .eg-law { font-size: 11.5px; color: var(--dim); line-height: 1.6; }
  .eg-law b { display: block; color: var(--ink); font-size: 10px; letter-spacing: 2px; margin-bottom: 6px; }
  .eg-law p { margin: 0; }
</style>
