<script lang="ts">
  import ProvChip from "../../components/ProvChip.svelte";
  import { pal } from "../../lib/palette.svelte";
  // ═════════════════════════════════════════════════════════════════════
  // EnterGate - THE ADMISSION DESK (family 1A · screen #/bazar/enter)
  // ─────────────────────────────────────────────────────────────────────
  // The Notary's front door, redesigned under the Ticker Exchange
  // doctrine:
  //
  //   · THE PRINT LINE - the six-digit WhatsApp code is a ticker rail
  //     carrying six quote cells. Empty cells sit raised and dim; each
  //     digit you type prints its cell down onto the line with a
  //     silk-spring drop and inks it white. Paste distributes across
  //     the rail. Backspace on an empty cell retreats to the one before.
  //     The rail is six real inputs - keyboard, paste and autofill all
  //     stay honest.
  //
  //   · THE HANDOFF - stepping from phone to code slides the step panels
  //     sideways (silk-in-out), like the tape rolling to the next line.
  //     The panels are keyed on the step so the motion restarts cleanly.
  //
  //   · THE SWEEP - a successful verify drops every cell at once and a
  //     white sheen crosses the rail before the route changes. Cosmetic
  //     only: the session is already sealed by the gateway at that point.
  //
  // CONTRACT (unchanged): two steps, phone → WhatsApp OTP → bearer
  // session via gateway.bazar.otpRequest / otpVerify. The WhatsApp seam
  // is a KEY DAY integration: until the WHATSAPP_* vars land, the
  // request answers 503 integration_not_configured and the gate says
  // exactly that - never a pretend code field.
  // USPTO Patent #63/915,788 · Three sovereigns. One quorum.
  // ═════════════════════════════════════════════════════════════════════
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bzSignIn, errLine } from "../../lib/bazar.svelte";

  let phone = $state("");
  let digits: string[] = $state(["", "", "", "", "", ""]);
  let step = $state<"phone" | "code">("phone");
  let busy = $state(false);
  let err = $state("");
  let errCode = $state("");
  let devHint = $state("");
  let entered = $state(false); // the sweep - verified, routing now

  let ringEls: HTMLInputElement[] = [];

  const phoneOk = $derived(/^\+[1-9]\d{6,14}$/.test(phone.trim()));
  const code = $derived(digits.join(""));
  const codeOk = $derived(code.trim().length > 0);

  function focusRing(i: number): void {
    const el = ringEls[i];
    if (el) { el.focus(); el.select(); }
  }

  function onRingInput(i: number, e: Event): void {
    const el = e.currentTarget as HTMLInputElement;
    const v = el.value.replace(/\D/g, "");
    if (v.length > 1) { distribute(i, v); return; } // fast type / IME burst
    digits[i] = v;
    el.value = v; // one-way rail: the DOM always echoes state, never leads it
    if (v && i < 5) focusRing(i + 1);
  }

  /** Paste or burst-typing distributes digits across the rail. */
  function distribute(i: number, v: string): void {
    const ds = v.replace(/\D/g, "").split("");
    for (let k = 0; k < ds.length && i + k < 6; k++) {
      digits[i + k] = ds[k];
      const el = ringEls[i + k];
      if (el) el.value = ds[k];
    }
    const next = Math.min(i + ds.length, 5);
    focusRing(next);
  }

  function onRingPaste(i: number, e: ClipboardEvent): void {
    e.preventDefault();
    distribute(i, e.clipboardData?.getData("text") ?? "");
  }

  function onRingKeydown(i: number, e: KeyboardEvent): void {
    if (e.key === "Backspace" && !digits[i] && i > 0) {
      e.preventDefault();
      digits[i - 1] = "";
      focusRing(i - 1);
    } else if (e.key === "ArrowLeft" && i > 0) {
      e.preventDefault(); focusRing(i - 1);
    } else if (e.key === "ArrowRight" && i < 5) {
      e.preventDefault(); focusRing(i + 1);
    } else if (e.key === "Enter" && codeOk && !busy) {
      void verify();
    }
  }

  async function requestOtp(): Promise<void> {
    busy = true; err = ""; errCode = "";
    try {
      await gateway.bazar.otpRequest(phone.trim());
      step = "code";
      setTimeout(() => focusRing(0), 120); // after the handoff settles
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
      entered = true;
      // The sweep is cosmetic; the session is already sealed. Give the
      // rail its moment, then route on the gateway's own flags.
      const dest = res.became_realm_owner ? "/bazar/realm/genesis/console"
        : res.is_new_human ? "/bazar/me"
        : "/bazar/deals";
      setTimeout(() => go(dest), 620);
    } catch (e) {
      err = errLine(e);
    } finally {
      busy = false;
    }
  }
</script>

<section class="bz-panel gold eg-panel">
  <div class="eg-hero">
    <!-- the quote mark, desk-sized - the same glyph the chrome carries -->
    <svg class="eg-mark" viewBox="0 0 64 64" width="46" height="46" aria-hidden="true">
      <line x1="6" y1="54" x2="58" y2="54" stroke={`${pal("f5f5f5")}`} stroke-width="3" stroke-linecap="round"/>
      <rect x="12" y="34" width="7" height="14" fill={`${pal("8f8f8f")}`}/>
      <rect x="27" y="24" width="7" height="24" fill={`${pal("c9c9c9")}`}/>
      <rect x="42" y="12" width="7" height="36" fill={`${pal("ffffff")}`}/>
      <circle class="eg-tick-core" cx="45.5" cy="12" r="3" fill={`${pal("00bb7f")}`}/>
    </svg>
    <div>
      <h2 class="bz-title">ENTER <span class="bz-gold-text">THE BAZAR</span> <ProvChip source={err ? "mock" : undefined} /></h2>
<p class="harmos-plain-sub" data-plain-subtitle="1">Sign in to Notary to buy, sell, message, and protect your trades.</p>

      <p class="bz-sub" style="margin-bottom:0">One phone number, one member card, one
        Verdict score that follows you across every realm. The code arrives over WhatsApp;
        the session lasts thirty days on this device.</p>
    </div>
  </div>

  {#key step}
    <div class="eg-step" class:parted={step === "code"}>
      {#if step === "phone"}
        <label class="bz-label" for="eg-phone">PHONE - INTERNATIONAL FORMAT</label>
        <input id="eg-phone" class="bz-input eg-phone" placeholder="+923001234567"
               bind:value={phone} autocomplete="tel" inputmode="tel"
               onkeydown={(e) => e.key === "Enter" && phoneOk && !busy && requestOtp()} />
        <p class="eg-hint">E.164: a plus, the country code, the number. No spaces.</p>
        <div class="bz-row bz-mt">
          <button class="bz-btn" onclick={requestOtp} disabled={!phoneOk || busy}>
            {busy ? "ASKING THE GATEWAY…" : "SEND THE CODE"}
          </button>
          <button class="bz-btn ghost" data-nav onclick={() => go("/bazar")}>BACK TO THE SQUARE</button>
        </div>
      {:else}
        <span class="bz-label">THE SIX DIGITS - FROM WHATSAPP</span>
        <!-- THE PRINT LINE - six quote cells on one rail; each digit
             prints its cell onto the line and inks it white. Six real
             inputs: paste, arrows, backspace and Enter all behave as
             the rail suggests. -->
        <div class="rail" class:entered role="group" aria-label="Six digit code">
          <div class="rail-bar" aria-hidden="true"><span class="rail-sheen"></span></div>
          <div class="rail-rings">
            {#each digits as d, i (i)}
              <div class="ring-slot" class:filled={!!d}>
                <span class="ring-thread" aria-hidden="true"></span>
                <input
                  class="ring"
                  bind:this={ringEls[i]}
                  value={digits[i]}
                  inputmode="numeric"
                  autocomplete={i === 0 ? "one-time-code" : "off"}
                  maxlength="6"
                  aria-label={`digit ${i + 1}`}
                  disabled={busy || entered}
                  oninput={(e) => onRingInput(i, e)}
                  onpaste={(e) => onRingPaste(i, e)}
                  onkeydown={(e) => onRingKeydown(i, e)}
                />
              </div>
            {/each}
          </div>
        </div>
        <p class="eg-hint">The code is six digits. Paste works anywhere on the rail.</p>
        <div class="bz-row bz-mt">
          <button class="bz-btn" onclick={verify} disabled={!codeOk || busy || entered}>
            {entered ? "THE FLOOR OPENS…" : busy ? "VERIFYING…" : "VERIFY & ENTER"}
          </button>
          <button class="bz-btn ghost" onclick={() => { step = "phone"; err = ""; digits = ["", "", "", "", "", ""]; }}>
            WRONG NUMBER
          </button>
        </div>
      {/if}
    </div>
  {/key}

  {#if err}
    <div class="bz-err">
      {err}
      {#if errCode === "integration_not_configured"}
        <p class="eg-keyday">The WhatsApp seam is a <b>Key Day</b> integration - the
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
    <div class="eg-law">
      <svg viewBox="0 0 32 32" width="22" height="22" aria-hidden="true">
        <rect x="7" y="4" width="18" height="24" rx="2.5" fill="none"
              stroke="var(--bz-gold)" stroke-width="1.8"/>
        <line x1="11" y1="11" x2="21" y2="11" stroke="var(--seal)" stroke-width="1.6"/>
        <line x1="11" y1="16" x2="21" y2="16" stroke="var(--dim)" stroke-width="1.3"/>
        <line x1="11" y1="21" x2="17" y2="21" stroke="var(--dim)" stroke-width="1.3"/>
      </svg>
      <b>A PASSPORT</b>
      <p>Your member ID and Verdict score (born at 50) - masked to strangers, yours to show.</p>
    </div>
    <div class="eg-law">
      <svg viewBox="0 0 32 32" width="22" height="22" aria-hidden="true">
        <circle cx="12" cy="16" r="7" fill="none" stroke="var(--bz-gold)" stroke-width="1.8"/>
        <circle cx="20" cy="16" r="7" fill="none" stroke="var(--seal)" stroke-width="1.8"/>
      </svg>
      <b>DEAL ROOMS</b>
      <p>Open rooms, seal payment proofs, ship, confirm - every step is cryptographically sealed into the ledger.</p>
    </div>
    <div class="eg-law">
      <svg viewBox="0 0 32 32" width="22" height="22" aria-hidden="true">
        <path d="M8 18 Q8 10 16 10 Q24 10 24 18" fill="none" stroke="var(--bz-gold)" stroke-width="1.8" stroke-linecap="round"/>
        <path d="M11 20 Q11 14 16 14 Q21 14 21 20" fill="none" stroke="var(--seal)" stroke-width="1.5" stroke-linecap="round"/>
        <circle cx="16" cy="22" r="1.8" fill="var(--seal)"/>
      </svg>
      <b>A VOICE THAT MATTERS</b>
      <p>Vouch for others, found a realm, stand in the court. Reputation is the only currency that compounds.</p>
    </div>
  </div>
</section>


<p class="a11y-status" role="status" aria-live="polite">{#if err}err{/if}</p>
<style>
  .eg-panel { width: 100%; }

  /* ── HERO - the quote mark, desk-sized, with the pulsing tick ─────── */
  .eg-hero { display: flex; gap: 16px; align-items: flex-start; margin-bottom: 8px; }
  .eg-mark { flex: 0 0 auto; margin-top: 2px; }
  .eg-tick-core { animation: eg-tick-pulse 2.6s var(--silk-in-out) infinite; }
  @keyframes eg-tick-pulse {
    0%, 100% { opacity: 0.55; }
    50% { opacity: 1; }
  }

  /* ── THE HANDOFF - each step slides in from its own side of the tape ─ */
  .eg-step { opacity: 1; transform: translateX(0);   }

  .eg-hint { font-size: 10.5px; color: var(--dim); margin: 8px 0 0; }
  .eg-phone { font-family: var(--font-mono); letter-spacing: 1.5px; }
  .eg-keyday { margin: 8px 0 0; }
  .eg-dev { margin: 8px 0 0; font-size: 10.5px; }

  /* ── THE PRINT LINE ───────────────────────────────────────────────── */
  .rail { position: relative; margin-top: 10px; padding: 4px 6px 0; }
  .rail-bar {
    position: relative; height: 2px; overflow: hidden;
    background: linear-gradient(90deg,
      transparent, var(--bz-gold-line) 8%, var(--bz-gold-line) 92%, transparent);
  }
  .rail-sheen {
    position: absolute; top: 0; bottom: 0; width: 26%; left: -30%;
    background: linear-gradient(90deg,
      transparent, var(--bz-gold-hi), transparent);
    opacity: 0;
  }
  .rail.entered .rail-sheen {
    opacity: 1;
    animation: rail-sweep var(--silk-3) var(--silk-in-out) both;
  }
  @keyframes rail-sweep {
    0% { left: -30%; }
    100% { left: 104%; }
  }

  .rail-rings {
    display: flex; justify-content: space-between;
    max-width: 380px; margin: 0 auto; padding: 0 4px;
  }
  .ring-slot {
    display: flex; flex-direction: column; align-items: center;
    margin-top: -2px; /* cells hang FROM the print line */
  }
  .ring-thread {
    width: 1px; height: 10px;
    background: linear-gradient(180deg, var(--bz-gold-line), transparent);
    transition: height var(--silk-2) var(--silk-spring),
                background var(--silk-2) var(--silk-out);
  }
  .ring-slot.filled .ring-thread {
    height: 18px;
    background: linear-gradient(180deg, var(--bz-gold), var(--bz-gold-line));
  }
  .ring {
    width: 44px; height: 44px; border-radius: 6px;
    background: rgb(var(--pal-ffffff) / 0.02);
    border: 1px solid var(--line);
    color: var(--ink); caret-color: var(--bz-gold);
    font-family: var(--font-mono); font-size: 17px; text-align: center;
    outline: none;
    transform: translateY(0);
    transition: transform var(--silk-2) var(--silk-spring),
                border-color var(--silk-1) var(--silk-out),
                background var(--silk-2) var(--silk-out),
                box-shadow var(--silk-1) var(--silk-out),
                color var(--silk-1) var(--silk-out);
  }
  .ring:focus {
    border-color: var(--bz-gold-line-hi);
    box-shadow: 0 0 0 3px var(--bz-gold-faint);
  }
  .ring-slot.filled .ring {
    transform: translateY(6px); /* the cell prints down as the digit lands */
    border-color: var(--bz-gold);
    background: var(--bz-gold-faint);
    color: var(--bz-gold-ink);
    box-shadow: var(--bz-shadow-gold);
  }
  .rail.entered .ring {
    border-color: var(--seal);
    color: var(--seal);
    background: rgb(var(--pal-00bb7f) / 0.07);
  }
  .ring:disabled { opacity: 0.85; }

  /* ── WHAT THE CODE BUYS - three hairline tiles ────────────────────── */
  .eg-law {
    font-size: 11.5px; color: var(--dim); line-height: 1.6;
    padding: 14px; border-radius: 6px;
    border: 1px solid var(--line);
    background: linear-gradient(180deg, var(--bz-gold-ghost), transparent 55%);
    transition: border-color var(--silk-1) var(--silk-out),
                transform var(--silk-1) var(--silk-out);
  }
  .eg-law:hover { border-color: var(--bz-gold-line-hi); transform: translateY(-2px); }
  .eg-law svg { display: block; margin-bottom: 8px; }
  .eg-law b {
    display: block; color: var(--ink); font-family: var(--font-display);
    font-size: 10px; letter-spacing: 2px; margin-bottom: 6px;
  }
  .eg-law p { margin: 0; }

  /* ── REDUCED MOTION - the desk without the theatre ────────────────── */
  @media (prefers-reduced-motion: reduce) {
    .eg-step { animation-duration: var(--silk-1); animation-timing-function: ease-out; }
    .eg-tick-core { animation: none; }
    .rail.entered .rail-sheen { animation: none; opacity: 0; }
    .ring, .ring-thread { transition: none; }
  }

  @media (max-width: 560px) {
    .eg-hero { gap: 12px; }
    .eg-mark { width: 36px; height: 36px; }
    .ring { width: 40px; height: 40px; font-size: 15px; }
    .rail-rings { max-width: 320px; }
  }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  input:focus-visible { outline: 2px solid var(--acc, #00e5ff); outline-offset: 1px; }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); clip-path: inset(50%); white-space: nowrap; }
</style>
