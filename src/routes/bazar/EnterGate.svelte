<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // EnterGate — THE CURTAIN GATE (family 1A · screen #/bazar/enter)
  // ─────────────────────────────────────────────────────────────────────
  // The Bazar's front door, redesigned under the Curtain Rise doctrine:
  //
  //   · THE RAIL OF RINGS — the six-digit WhatsApp code is a curtain
  //     rail carrying six rings. Empty rings hang raised and dim; each
  //     digit you type lowers its ring with a silk-spring drop and fills
  //     it gold. Paste distributes across the rail. Backspace on an
  //     empty ring retreats to the one before. The rail is six real
  //     inputs — keyboard, paste and autofill all stay honest.
  //
  //   · THE PARTING — stepping from phone to code parts the step panels
  //     sideways (silk-in-out), the way the floor's own curtain parts.
  //     The panels are keyed on the step so the motion restarts cleanly.
  //
  //   · THE SWEEP — a successful verify drops every ring at once and a
  //     gold sheen crosses the rail before the route changes. Cosmetic
  //     only: the session is already sealed by the gateway at that point.
  //
  // CONTRACT (unchanged): two steps, phone → WhatsApp OTP → bearer
  // session via gateway.bazar.otpRequest / otpVerify. The WhatsApp seam
  // is a KEY DAY integration: until the WHATSAPP_* vars land, the
  // request answers 503 integration_not_configured and the gate says
  // exactly that — never a pretend code field.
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
  let entered = $state(false); // the sweep — verified, routing now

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
      setTimeout(() => focusRing(0), 120); // after the parting settles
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
    <!-- the Caravan Arch, door-sized — the same threshold the chrome carries -->
    <svg class="eg-arch" viewBox="0 0 64 64" width="46" height="46" aria-hidden="true">
      <defs>
        <linearGradient id="egGold" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stop-color="#ffd977"/>
          <stop offset="0.5" stop-color="#f0b429"/>
          <stop offset="1" stop-color="#9a6a0a"/>
        </linearGradient>
      </defs>
      <path d="M10 56 L10 30 Q10 10 32 10 Q54 10 54 30 L54 56"
            fill="none" stroke="url(#egGold)" stroke-width="4" stroke-linecap="round"/>
      <path d="M18 56 L18 32 Q18 18 32 18 Q46 18 46 32 L46 56"
            fill="none" stroke="url(#egGold)" stroke-width="1.4" opacity="0.5"/>
      <line x1="4" y1="56" x2="60" y2="56" stroke="url(#egGold)" stroke-width="3"
            stroke-linecap="round" opacity="0.9"/>
      <g class="eg-lantern">
        <line x1="32" y1="10" x2="32" y2="20" stroke="#f0b429" stroke-width="1.2" opacity="0.8"/>
        <circle cx="32" cy="24" r="4" fill="none" stroke="#00e5ff" stroke-width="1.6"/>
        <circle class="eg-lantern-core" cx="32" cy="24" r="1.8" fill="#00e5ff"/>
      </g>
    </svg>
    <div>
      <h2 class="bz-title">ENTER <span class="bz-gold-text">THE BAZAR</span></h2>
      <p class="bz-sub" style="margin-bottom:0">One phone number, one herald passport, one
        Verdict score that follows you across every realm. The code arrives over WhatsApp;
        the session lasts thirty days on this device.</p>
    </div>
  </div>

  {#key step}
    <div class="eg-step" class:parted={step === "code"}>
      {#if step === "phone"}
        <label class="bz-label" for="eg-phone">PHONE — INTERNATIONAL FORMAT</label>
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
        <span class="bz-label">THE SIX DIGITS — FROM WHATSAPP</span>
        <!-- THE RAIL OF RINGS — six rings on one rail; each digit lowers
             its ring and fills it gold. Six real inputs: paste, arrows,
             backspace and Enter all behave as the rail suggests. -->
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
            {entered ? "THE CURTAIN RISES…" : busy ? "VERIFYING…" : "VERIFY & ENTER"}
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
    <div class="eg-law">
      <svg viewBox="0 0 32 32" width="22" height="22" aria-hidden="true">
        <rect x="7" y="4" width="18" height="24" rx="2.5" fill="none"
              stroke="var(--bz-gold)" stroke-width="1.8"/>
        <line x1="11" y1="11" x2="21" y2="11" stroke="var(--harmos)" stroke-width="1.6"/>
        <line x1="11" y1="16" x2="21" y2="16" stroke="var(--dim)" stroke-width="1.3"/>
        <line x1="11" y1="21" x2="17" y2="21" stroke="var(--dim)" stroke-width="1.3"/>
      </svg>
      <b>A PASSPORT</b>
      <p>Your herald ID and Verdict score (born at 50) — masked to strangers, yours to show.</p>
    </div>
    <div class="eg-law">
      <svg viewBox="0 0 32 32" width="22" height="22" aria-hidden="true">
        <circle cx="12" cy="16" r="7" fill="none" stroke="var(--bz-gold)" stroke-width="1.8"/>
        <circle cx="20" cy="16" r="7" fill="none" stroke="var(--harmos)" stroke-width="1.8"/>
      </svg>
      <b>DEAL ROOMS</b>
      <p>Open rooms, seal payment proofs, ship, confirm — every step a merkle leaf.</p>
    </div>
    <div class="eg-law">
      <svg viewBox="0 0 32 32" width="22" height="22" aria-hidden="true">
        <path d="M8 18 Q8 10 16 10 Q24 10 24 18" fill="none" stroke="var(--bz-gold)" stroke-width="1.8" stroke-linecap="round"/>
        <path d="M11 20 Q11 14 16 14 Q21 14 21 20" fill="none" stroke="var(--harmos)" stroke-width="1.5" stroke-linecap="round"/>
        <circle cx="16" cy="22" r="1.8" fill="var(--seal)"/>
      </svg>
      <b>A VOICE THAT MATTERS</b>
      <p>Vouch for others, found a realm, stand in the court. Reputation is the only currency that compounds.</p>
    </div>
  </div>
</section>

<style>
  .eg-panel { max-width: 600px; margin: 0 auto; }

  /* ── HERO — the arch, door-sized, with the swaying lantern ────────── */
  .eg-hero { display: flex; gap: 16px; align-items: flex-start; margin-bottom: 8px; }
  .eg-arch { flex: 0 0 auto; margin-top: 2px; }
  .eg-lantern {
    transform-box: fill-box;
    transform-origin: 50% 0%;
    animation: eg-lantern-sway 5.2s var(--silk-drift) infinite;
  }
  .eg-lantern-core { animation: eg-lantern-glow 2.6s var(--silk-in-out) infinite; }
  @keyframes eg-lantern-sway {
    0%, 100% { transform: rotate(-3deg); }
    50% { transform: rotate(3deg); }
  }
  @keyframes eg-lantern-glow {
    0%, 100% { opacity: 0.65; }
    50% { opacity: 1; }
  }

  /* ── THE PARTING — each step enters from its own side of the curtain ─ */
  .eg-step { animation: eg-step-in-l var(--silk-3) var(--silk-out) both; }
  .eg-step.parted { animation-name: eg-step-in-r; }
  @keyframes eg-step-in-l {
    0% { opacity: 0; transform: translateX(-30px); }
    100% { opacity: 1; transform: translateX(0); }
  }
  @keyframes eg-step-in-r {
    0% { opacity: 0; transform: translateX(30px); }
    100% { opacity: 1; transform: translateX(0); }
  }

  .eg-hint { font-size: 10.5px; color: var(--dim); margin: 8px 0 0; }
  .eg-phone { font-family: var(--font-mono); letter-spacing: 1.5px; }
  .eg-keyday { margin: 8px 0 0; }
  .eg-dev { margin: 8px 0 0; font-size: 10.5px; }

  /* ── THE RAIL OF RINGS ────────────────────────────────────────────── */
  .rail { position: relative; margin-top: 10px; padding: 4px 6px 0; }
  .rail-bar {
    position: relative; height: 3px; border-radius: 2px; overflow: hidden;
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
    margin-top: -3px; /* rings hang FROM the rail */
  }
  .ring-thread {
    width: 1.5px; height: 10px;
    background: linear-gradient(180deg, var(--bz-gold-line), transparent);
    transition: height var(--silk-2) var(--silk-spring),
                background var(--silk-2) var(--silk-out);
  }
  .ring-slot.filled .ring-thread {
    height: 18px;
    background: linear-gradient(180deg, var(--bz-gold), var(--bz-gold-line));
  }
  .ring {
    width: 44px; height: 44px; border-radius: 50%;
    background: rgba(255, 255, 255, 0.02);
    border: 1.5px solid var(--line);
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
    transform: translateY(6px); /* the ring drops as the digit lands */
    border-color: var(--bz-gold);
    background: var(--bz-gold-faint);
    color: var(--bz-gold-ink);
    box-shadow: var(--bz-shadow-gold);
  }
  .rail.entered .ring {
    border-color: var(--bz-gold-hi);
    color: var(--bz-gold-hi);
    background: var(--bz-gold-glow);
  }
  .ring:disabled { opacity: 0.85; }

  /* ── WHAT THE CODE BUYS — three gold-edged tiles ──────────────────── */
  .eg-law {
    font-size: 11.5px; color: var(--dim); line-height: 1.6;
    padding: 14px; border-radius: 10px;
    border: 1px solid var(--line);
    background: linear-gradient(180deg, var(--bz-gold-ghost), transparent 55%);
    transition: border-color var(--silk-1) var(--silk-out),
                transform var(--silk-1) var(--silk-out);
  }
  .eg-law:hover { border-color: var(--bz-gold-line); transform: translateY(-2px); }
  .eg-law svg { display: block; margin-bottom: 8px; }
  .eg-law b {
    display: block; color: var(--ink); font-family: var(--font-display);
    font-size: 10px; letter-spacing: 2px; margin-bottom: 6px;
  }
  .eg-law p { margin: 0; }

  /* ── REDUCED MOTION — the gate without the theatre ────────────────── */
  @media (prefers-reduced-motion: reduce) {
    .eg-step { animation-duration: var(--silk-1); animation-timing-function: ease-out; }
    .eg-lantern, .eg-lantern-core { animation: none; }
    .rail.entered .rail-sheen { animation: none; opacity: 0; }
    .ring, .ring-thread { transition: none; }
  }

  @media (max-width: 560px) {
    .eg-hero { gap: 12px; }
    .eg-arch { width: 36px; height: 36px; }
    .ring { width: 40px; height: 40px; font-size: 15px; }
    .rail-rings { max-width: 320px; }
  }
</style>
