<script lang="ts">
  import { api } from "../../lib/api";
  import { route } from "../../lib/router.svelte";
  import { onMount, onDestroy } from "svelte";
  import { setBazarSession, subscribeBazarSession, type BazarHerald } from "../../lib/bazarSession";
  import { COUNTRIES, flagOf, nameOf, searchCountries, matchDial } from "../../lib/countries";

  type Step = "phone" | "code" | "herald";
  type Delivery = "sent" | "unconfirmed" | "failed" | "not_configured" | "unknown";
  type PassState = "idle" | "working" | "linked" | "unavailable" | "refused";

  interface Challenge {
    delivery: Delivery;
    expiresInS: number;
    resendAfterS: number;
    attemptsAllowed: number;
    devNote: string;
  }



  const CODE_LEN = 6;

  let open = $state(false);
  let step = $state<Step>("phone");
  let country = $state("US");
  let national = $state("");
  let busy = $state(false);
  let refusal = $state("");
  let refusalKind = $state<"blocked" | "network" | "code" | "rate">("network");
  let challenge = $state<Challenge | null>(null);
  let digits = $state<string[]>(Array.from({ length: CODE_LEN }, () => ""));
  let attemptsLeft = $state(0);
  let expiresAt = $state(0);
  let resendAt = $state(0);
  let now = $state(Date.now());
  let herald = $state<BazarHerald | null>(null);
  let isNewHerald = $state(false);
  let becameOwner = $state(false);
  let passState = $state<PassState>("idle");
  let passNote = $state("");
  let principalId = $state("");
  let evidenceClass = $state("");
  let boxEls = $state<HTMLInputElement[]>([]);
  let panelEl = $state<HTMLDivElement | null>(null);
  let query = $state("");
  let listOpen = $state(false);
  let activeIdx = $state(0);
  let ticker: ReturnType<typeof setInterval> | undefined;
  let unsub: (() => void) | undefined;

  const dial = $derived("+" + (COUNTRIES.find((c) => c.iso === country)?.dial ?? "1"));
  const filtered = $derived(searchCountries(query));
  const cleanNational = $derived(national.replace(/[^\d]/g, ""));
  const e164 = $derived(dial + cleanNational);
  const phoneValid = $derived(cleanNational.length >= 6 && cleanNational.length <= 14);
  const codeComplete = $derived(digits.every((d) => d !== ""));
  const deliveryUnbacked = $derived(
    challenge !== null &&
    (challenge.delivery === "not_configured" || challenge.delivery === "failed") &&
    challenge.devNote === "",
  );
  const codeValue = $derived(digits.join(""));
  const secsLeft = $derived(Math.max(0, Math.ceil((expiresAt - now) / 1000)));
  const resendLeft = $derived(Math.max(0, Math.ceil((resendAt - now) / 1000)));
  const expired = $derived(step === "code" && expiresAt > 0 && secsLeft === 0);
  const expiryPct = $derived(
    challenge && challenge.expiresInS > 0
      ? Math.max(0, Math.min(1, secsLeft / challenge.expiresInS))
      : 0,
  );
  const verdictArc = $derived(
    herald ? Math.max(0, Math.min(100, herald.verdict)) : 0,
  );

  const DELIVERY_COPY: Record<Delivery, { label: string; body: string; tone: string }> = {
    sent: {
      label: "CODE DISPATCHED",
      body: "The challenge was handed to the delivery channel. Enter the six digits when they arrive.",
      tone: "ok",
    },
    unconfirmed: {
      label: "DELIVERY UNCONFIRMED",
      body: "The channel accepted the challenge but did not confirm receipt. Wait for the code, then resend if it never lands.",
      tone: "warn",
    },
    failed: {
      label: "DELIVERY FAILED",
      body: "The channel rejected the challenge. No code is in flight. Resend once the cooldown clears.",
      tone: "bad",
    },
    not_configured: {
      label: "CHANNEL NOT CONFIGURED",
      body: "This deployment has no delivery provider bound. No message was transmitted.",
      tone: "bad",
    },
    unknown: {
      label: "DELIVERY UNREPORTED",
      body: "The server did not report a delivery state. Nothing is claimed about transmission.",
      tone: "warn",
    },
  };

  function b64urlToBuf(s: string): ArrayBuffer {
    const pad = s.length % 4 === 0 ? "" : "=".repeat(4 - (s.length % 4));
    const bin = atob(s.replace(/-/g, "+").replace(/_/g, "/") + pad);
    const out = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
    return out.buffer;
  }

  function bufToB64url(b: ArrayBuffer | null): string {
    if (!b) return "";
    const bytes = new Uint8Array(b);
    let bin = "";
    for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
    return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  }

  async function call<T>(path: string, body: unknown): Promise<{ ok: boolean; status: number; data: T | null; text: string }> {
    try {
      const res = await api.rawPublic(path, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const raw = await res.text();
      let parsed: T | null = null;
      try {
        parsed = JSON.parse(raw) as T;
      } catch {
        parsed = null;
      }
      return { ok: res.ok, status: res.status, data: parsed, text: raw };
    } catch (e) {
      return { ok: false, status: 0, data: null, text: String(e) };
    }
  }

  function detailOf(data: unknown, fallback: string): string {
    if (data && typeof data === "object") {
      const d = (data as Record<string, unknown>).detail;
      if (typeof d === "string") return d;
      if (d && typeof d === "object") {
        const m = (d as Record<string, unknown>).message;
        if (typeof m === "string") return m;
      }
    }
    return fallback;
  }

  function comboOutside(node: HTMLElement) {
    const onDown = (e: PointerEvent) => {
      if (listOpen && e.target instanceof Node && !node.contains(e.target)) listOpen = false;
    };
    document.addEventListener("pointerdown", onDown);
    return { destroy() { document.removeEventListener("pointerdown", onDown); } };
  }

  function pickCountry(iso: string): void {
    country = iso;
    listOpen = false;
    query = "";
  }

  function comboKey(e: KeyboardEvent): void {
    if (e.key === "ArrowDown") { e.preventDefault(); listOpen = true; activeIdx = Math.min(filtered.length - 1, activeIdx + 1); }
    else if (e.key === "ArrowUp") { e.preventDefault(); activeIdx = Math.max(0, activeIdx - 1); }
    else if (e.key === "Enter" && listOpen && filtered[activeIdx]) { e.preventDefault(); pickCountry(filtered[activeIdx].iso); }
    else if (e.key === "Escape" && listOpen) { e.stopPropagation(); listOpen = false; }
  }

  function optPick(node: HTMLElement, params: { iso: string; i: number }) {
    let p = params;
    const click = () => pickCountry(p.iso);
    const move = () => (activeIdx = p.i);
    node.addEventListener("click", click);
    node.addEventListener("mouseenter", move);
    return {
      update(np: { iso: string; i: number }) { p = np; },
      destroy() { node.removeEventListener("click", click); node.removeEventListener("mouseenter", move); },
    };
  }

  $effect(() => {
    const v = national;
    if (!v.startsWith("+")) return;
    const d = v.replace(/[^\d]/g, "");
    const m = matchDial(d);
    if (m) { country = m.iso; national = d.slice(m.dial.length); }
    else { national = d; }
  });

  function openPanel(): void {
    open = true;
    refusal = "";
    if (herald) step = "herald";
    else if (step === "herald") step = "phone";
  }

  function scrimClose(node: HTMLElement) {
    const onBackdrop = (e: MouseEvent) => { if (e.target === node) closePanel(); };
    node.addEventListener("click", onBackdrop);
    return { destroy() { node.removeEventListener("click", onBackdrop); } };
  }

  function closePanel(): void {
    open = false;
  }

  // A #/bazar/join deep link opens admission directly. Without this the path
  // falls through BazarApp's parser to the Square with the panel shut.
  onMount(() => { if (route.path === "/bazar/join") openPanel(); });

  function onKey(e: KeyboardEvent): void {
    if (e.key === "Escape" && open) closePanel();
  }

  async function requestCode(): Promise<void> {
    if (!phoneValid || busy) return;
    busy = true;
    refusal = "";
    const r = await call<Record<string, unknown>>("/v1/bazar/auth/otp", {
      phone_e164: e164,
      country_hint: country,
    });
    busy = false;
    if (!r.ok || !r.data) {
      refusalKind = r.status === 451 ? "blocked" : r.status === 429 ? "rate" : "network";
      refusal =
        r.status === 451
          ? "This number's region is not supported for admission. No challenge was generated."
          : r.status === 429
            ? "Too many challenges for this number. Wait for the cooldown before requesting again."
            : detailOf(r.data, r.status === 0 ? "The gateway is unreachable. Nothing was requested." : "The challenge was refused.");
      return;
    }
    const d = r.data;
    const rawDelivery = typeof d.delivery === "string" ? d.delivery : "unknown";
    const known: Delivery[] = ["sent", "unconfirmed", "failed", "not_configured"];
    challenge = {
      delivery: (known as string[]).includes(rawDelivery) ? (rawDelivery as Delivery) : "unknown",
      expiresInS: typeof d.expires_in_s === "number" ? d.expires_in_s : 300,
      resendAfterS: typeof d.resend_after_s === "number" ? d.resend_after_s : 60,
      attemptsAllowed: typeof d.attempts_allowed === "number" ? d.attempts_allowed : 5,
      devNote: typeof d.dev_note === "string" ? d.dev_note : "",
    };
    attemptsLeft = challenge.attemptsAllowed;
    expiresAt = Date.now() + challenge.expiresInS * 1000;
    resendAt = Date.now() + challenge.resendAfterS * 1000;
    digits = Array.from({ length: CODE_LEN }, () => "");
    step = "code";
    queueMicrotask(() => boxEls[0]?.focus());
  }

  function setDigit(i: number, v: string): void {
    const clean = v.replace(/[^\d]/g, "");
    if (clean.length > 1) {
      const spread = clean.slice(0, CODE_LEN - i).split("");
      const next = [...digits];
      for (let k = 0; k < spread.length; k++) next[i + k] = spread[k];
      digits = next;
      const land = Math.min(CODE_LEN - 1, i + spread.length);
      boxEls[land]?.focus();
      return;
    }
    const next = [...digits];
    next[i] = clean;
    digits = next;
    if (clean && i < CODE_LEN - 1) boxEls[i + 1]?.focus();
  }

  function boxKey(i: number, e: KeyboardEvent): void {
    if (e.key === "Backspace" && !digits[i] && i > 0) {
      e.preventDefault();
      const next = [...digits];
      next[i - 1] = "";
      digits = next;
      boxEls[i - 1]?.focus();
    } else if (e.key === "ArrowLeft" && i > 0) {
      e.preventDefault();
      boxEls[i - 1]?.focus();
    } else if (e.key === "ArrowRight" && i < CODE_LEN - 1) {
      e.preventDefault();
      boxEls[i + 1]?.focus();
    } else if (e.key === "Enter" && codeComplete) {
      e.preventDefault();
      void verifyCode();
    }
  }

  async function verifyCode(): Promise<void> {
    if (!codeComplete || busy || expired || deliveryUnbacked) return;
    busy = true;
    refusal = "";
    const r = await call<Record<string, unknown>>("/v1/bazar/auth/otp/verify", {
      phone_e164: e164,
      code: codeValue,
    });
    busy = false;
    if (!r.ok || !r.data) {
      let remaining: number | null = null;
      if (r.data && typeof r.data === "object") {
        const det = (r.data as Record<string, unknown>).detail;
        if (det && typeof det === "object") {
          const ctx = (det as Record<string, unknown>).context;
          if (ctx && typeof ctx === "object") {
            const v = (ctx as Record<string, unknown>).attempts_remaining;
            if (typeof v === "number") remaining = v;
          }
        }
      }
      attemptsLeft = remaining !== null ? Math.max(0, remaining) : Math.max(0, attemptsLeft - 1);
      refusalKind = r.status === 429 ? "rate" : "code";
      refusal = detailOf(
        r.data,
        r.status === 0
          ? "The gateway is unreachable. The code was not checked."
          : attemptsLeft === 0
            ? "No attempts remain on this challenge. Request a new code."
            : "That code was refused.",
      );
      digits = Array.from({ length: CODE_LEN }, () => "");
      queueMicrotask(() => boxEls[0]?.focus());
      return;
    }
    const d = r.data;
    const token = typeof d.access_token === "string" ? d.access_token : "";
    const h = (d.herald ?? null) as BazarHerald | null;
    if (!token || !h) {
      refusalKind = "network";
      refusal = "The server returned no session. Admission is not claimed.";
      return;
    }
    isNewHerald = d.is_new_herald === true;
    becameOwner = d.became_realm_owner === true;
    herald = h;
    setBazarSession({
      token,
      tokenType: typeof d.token_type === "string" ? d.token_type : "bearer",
      expiresAt: Date.now() + (typeof d.expires_in_s === "number" ? d.expires_in_s : 0) * 1000,
      herald: h,
      isNewHerald,
      becameRealmOwner: becameOwner,
    });
    step = "herald";
    window.dispatchEvent(
      new CustomEvent("harmos:herald-admitted", { detail: { herald: h, isNewHerald, becameOwner } }),
    );
  }

  function backToPhone(): void {
    step = "phone";
    refusal = "";
    challenge = null;
    digits = Array.from({ length: CODE_LEN }, () => "");
  }

  let passName = $state("");
  async function enrollPasskey(): Promise<void> {
    if (passState === "working") return;
    if (typeof window === "undefined" || !window.PublicKeyCredential || !navigator.credentials) {
      passState = "unavailable";
      passNote = "This browser exposes no WebAuthn platform. Admission stands on the phone challenge.";
      return;
    }
    passState = "working";
    passNote = "";
    const begin = await call<Record<string, unknown>>("/v1/identity/register/begin", {
      display_name: passName.trim() || herald?.display_name || "Herald",
    });
    if (!begin.ok || !begin.data) {
      passState = "refused";
      passNote = detailOf(begin.data, "The registry refused to begin enrolment.");
      return;
    }
    const pk = (begin.data.publicKey ?? begin.data.public_key) as Record<string, unknown> | undefined;
    if (!pk) {
      passState = "refused";
      passNote = "The registry returned no credential options.";
      return;
    }
    try {
      const challengeStr = String(pk.challenge ?? "");
      const userId = (pk.user as Record<string, unknown> | undefined)?.id;
      const exclude = Array.isArray(pk.excludeCredentials) ? pk.excludeCredentials : [];
      const options: PublicKeyCredentialCreationOptions = {
        challenge: b64urlToBuf(challengeStr),
        rp: (pk.rp as PublicKeyCredentialRpEntity) ?? { name: "Harmos" },
        user: {
          id: b64urlToBuf(String(userId ?? "")),
          name: String((pk.user as Record<string, unknown> | undefined)?.name ?? "herald"),
          displayName: String((pk.user as Record<string, unknown> | undefined)?.displayName ?? "Herald"),
        },
        pubKeyCredParams: (pk.pubKeyCredParams as PublicKeyCredentialParameters[]) ?? [
          { type: "public-key", alg: -7 },
          { type: "public-key", alg: -8 },
        ],
        timeout: typeof pk.timeout === "number" ? pk.timeout : 60000,
        attestation: (pk.attestation as AttestationConveyancePreference) ?? "none",
        excludeCredentials: exclude.map((c) => {
          const rec = c as Record<string, unknown>;
          return { type: "public-key" as const, id: b64urlToBuf(String(rec.id ?? "")) };
        }),
      };
      const cred = (await navigator.credentials.create({ publicKey: options })) as PublicKeyCredential | null;
      if (!cred) {
        passState = "refused";
        passNote = "The authenticator returned no credential.";
        return;
      }
      const att = cred.response as AuthenticatorAttestationResponse;
      const finish = await call<Record<string, unknown>>("/v1/identity/register/finish", {
        challenge_id: begin.data.challenge_id ?? begin.data.challengeId ?? null,
        credential: {
          id: cred.id,
          rawId: bufToB64url(cred.rawId),
          type: cred.type,
          response: {
            clientDataJSON: bufToB64url(att.clientDataJSON),
            attestationObject: bufToB64url(att.attestationObject),
          },
        },
      });
      if (!finish.ok || !finish.data) {
        passState = "refused";
        passNote = detailOf(finish.data, "The registry refused the credential.");
        return;
      }
      principalId = String(finish.data.principal_id ?? finish.data.principalId ?? "");
      const ecRaw = finish.data.evidence_class ?? finish.data.evidenceClass ??
        ((finish.data.credential ?? null) as Record<string, unknown> | null)?.evidence_class;
      evidenceClass = typeof ecRaw === "string" && ecRaw ? ecRaw : "";
      passState = "linked";
      passNote = "Passkey bound to a principal. It does not open a session - your phone challenge remains the credential.";
    } catch (e) {
      passState = "refused";
      passNote = e instanceof Error && e.name === "NotAllowedError"
        ? "The authenticator prompt was dismissed. Nothing was bound."
        : "The authenticator could not complete enrolment.";
    }
  }

  function enterSquare(): void {
    open = false;
    window.dispatchEvent(new CustomEvent("harmos:square-refresh"));
  }

  $effect(() => {
    if (open && panelEl) queueMicrotask(() => panelEl?.focus());
  });

  onMount(() => {
    now = Date.now();
    ticker = setInterval(() => (now = Date.now()), 500);
    unsub = subscribeBazarSession((s) => {
      if (!s) return;
      herald = s.herald;
      isNewHerald = s.isNewHerald;
      becameOwner = s.becameRealmOwner;
      step = "herald";
    });
    window.addEventListener("keydown", onKey);
  });

  onDestroy(() => {
    if (ticker) clearInterval(ticker);
    if (unsub) unsub();
    window.removeEventListener("keydown", onKey);
  });
</script>

<button type="button" class="jn-launch" class:hidden={open} class:seated={herald !== null} onclick={openPanel} aria-label={herald ? "Review your Herald record" : "Join the Square"}>
  <span class="jn-launch-ring" aria-hidden="true"></span>
  <span class="jn-launch-h" aria-hidden="true">H</span>
  <span class="jn-launch-txt">{herald ? herald.herald_id : "JOIN THE SQUARE"}</span>
  {#if herald}<span class="jn-launch-v">{herald.verdict}</span>{/if}
</button>

{#if open}
  <div class="jn-scrim" role="presentation" use:scrimClose>
    <div
      class="jn-panel"
      role="dialog"
      aria-modal="true"
      aria-label="Member admission"
      tabindex="-1"
      bind:this={panelEl}
    >
      <span class="jn-tick jn-tl" aria-hidden="true"></span>
      <span class="jn-tick jn-tr" aria-hidden="true"></span>
      <span class="jn-tick jn-bl" aria-hidden="true"></span>
      <span class="jn-tick jn-br" aria-hidden="true"></span>

      <header class="jn-head">
        <div class="jn-eyebrow">
          <span class="jn-pulse" aria-hidden="true"></span>
          HARMOS BAZAR &middot; HERALD ADMISSION
        </div>
        <button type="button" class="jn-x" onclick={closePanel} aria-label="Close admission">
          <span aria-hidden="true">&#10005;</span>
        </button>
      </header>

      <ol class="jn-rail">
        <li class:done={step !== "phone"} class:active={step === "phone"}>
          <span class="jn-rail-n">1</span><span class="jn-rail-l">NUMBER</span>
        </li>
        <li class:done={step === "herald"} class:active={step === "code"}>
          <span class="jn-rail-n">2</span><span class="jn-rail-l">CHALLENGE</span>
        </li>
        <li class:active={step === "herald"}>
          <span class="jn-rail-n">3</span><span class="jn-rail-l">HERALD</span>
        </li>
      </ol>

      <div class="jn-body">
        {#if step === "phone"}
          <section class="jn-stage">
            <h2 class="jn-title">Take a seat on the Square</h2>
<p class="harmos-plain-sub" data-plain-subtitle="1">Verify your number once and create your Notary member card.</p>

            <p class="jn-lede">
              One number, one challenge, one Member. Your identity stays masked on the board until a
              deal opens - the ledger carries your record, not your name.
            </p>

            <label class="jn-lab" for="jn-country">REGION</label>
            <div class="jn-combo" use:comboOutside>
              <div class="jn-combo-field" class:open={listOpen}>
                <span class="jn-flag" aria-hidden="true">{flagOf(country)}</span>
                <input
                  id="jn-country"
                  class="jn-combo-input"
                  type="text"
                  role="combobox"
                  aria-expanded={listOpen}
                  aria-controls="jn-country-list"
                  aria-autocomplete="list"
                  aria-activedescendant={listOpen && filtered[activeIdx] ? "jn-ctry-" + filtered[activeIdx].iso : undefined}
                  autocomplete="off"
                  placeholder="Search country or dial code"
                  value={listOpen ? query : nameOf(country)}
                  onfocus={() => { listOpen = true; query = ""; activeIdx = 0; }}
                  oninput={(e) => { query = (e.currentTarget as HTMLInputElement).value; listOpen = true; activeIdx = 0; }}
                  onkeydown={comboKey}
                />
                <span class="jn-combo-dial">{dial}</span>
                <button type="button" class="jn-combo-tog" aria-label="Toggle country list" onclick={() => { listOpen = !listOpen; query = ""; activeIdx = 0; }}>
                  <span class="jn-selcaret" class:up={listOpen} aria-hidden="true"></span>
                </button>
              </div>
              {#if listOpen}
                <ul class="jn-combo-list" id="jn-country-list" role="listbox" aria-label="Country">
                  {#each filtered as c, i (c.iso)}
                    <li
                      id={"jn-ctry-" + c.iso}
                      role="option"
                      aria-selected={c.iso === country}
                      class="jn-combo-row"
                      class:active={i === activeIdx}
                      use:optPick={{ iso: c.iso, i }}
                    >
                      <span class="jn-flag" aria-hidden="true">{flagOf(c.iso)}</span>
                      <span class="jn-combo-name">{c.name}</span>
                      <span class="jn-combo-code">+{c.dial}</span>
                    </li>
                  {:else}
                    <li class="jn-combo-none">No match - type the full number with its + prefix instead.</li>
                  {/each}
                </ul>
              {/if}
            </div>

            <label class="jn-lab" for="jn-phone">NUMBER</label>
            <div class="jn-phone">
              <span class="jn-dial">{dial}</span>
              <input
                id="jn-phone"
                class="jn-input"
                type="tel"
                inputmode="numeric"
                autocomplete="tel-national"
                placeholder="555 010 0199"
                bind:value={national}
                onfocus={() => (listOpen = false)}
                onkeydown={(e) => { if (e.key === "Enter" && phoneValid) void requestCode(); }}
              />
            </div>

            <div class="jn-preview" class:ready={phoneValid}>
              <span class="jn-preview-k">CANONICAL</span>
              <code class="jn-preview-v">{phoneValid ? e164 : "-"}</code>
            </div>

            {#if refusal}
              <div class="jn-refuse jn-{refusalKind}" role="alert">
                <span class="jn-refuse-k">{refusalKind === "blocked" ? "REGION REFUSED" : refusalKind === "rate" ? "RATE LIMITED" : "NOT REQUESTED"}</span>
                <p class="jn-refuse-b">{refusal}</p>
              </div>
            {/if}

            <button type="button" class="jn-go" disabled={!phoneValid || busy} onclick={() => void requestCode()}>
              {#if busy}<span class="jn-spin" aria-hidden="true"></span>{/if}
              {busy ? "REQUESTING CHALLENGE" : "SEND CHALLENGE"}
            </button>
            <p class="jn-fine">Screened against supported regions before any code is generated.</p>
          </section>
        {:else if step === "code"}
          <section class="jn-stage">
            <h2 class="jn-title">Enter the six digits</h2>
            <p class="jn-lede">
              Sent to <code class="jn-inline">{e164}</code>.
              <button type="button" class="jn-link" onclick={backToPhone}>Change number</button>
            </p>

            {#if challenge}
              {@const dc = DELIVERY_COPY[challenge.delivery]}
              <div class="jn-delivery jn-tone-{dc.tone}" role="status" aria-live="polite">
                <span class="jn-delivery-dot" aria-hidden="true"></span>
                <div class="jn-delivery-txt">
                  <span class="jn-delivery-k">{dc.label}</span>
                  <p class="jn-delivery-b">{dc.body}</p>
                </div>
              </div>
              {#if challenge.devNote}
                <div class="jn-dev">
                  <span class="jn-dev-k">DEVELOPMENT ECHO &middot; NOT A DELIVERED MESSAGE</span>
                  <code class="jn-dev-v">{challenge.devNote}</code>
                </div>
              {/if}
            {/if}

            {#if deliveryUnbacked}
              <div class="jn-unbacked" role="alert">
                <span class="jn-unbacked-k">NO CODE IN FLIGHT</span>
                <p class="jn-unbacked-b">This deployment has no delivery provider bound, so no challenge was transmitted. Verification is closed rather than inviting a code that cannot arrive.</p>
              </div>
            {/if}
            <div class="jn-boxes" class:stale={expired}>
              {#each digits as d, i (i)}
                <input
                  class="jn-box"
                  class:filled={d !== ""}
                  type="text"
                  inputmode="numeric"
                  autocomplete="one-time-code"
                  maxlength={CODE_LEN}
                  aria-label="Digit {i + 1}"
                  value={d}
                  disabled={expired}
                  bind:this={boxEls[i]}
                  oninput={(e) => setDigit(i, (e.currentTarget as HTMLInputElement).value)}
                  onkeydown={(e) => boxKey(i, e)}
                />
              {/each}
            </div>

            <div class="jn-meters">
              <div class="jn-meter">
                <svg class="jn-ring" viewBox="0 0 36 36" aria-hidden="true">
                  <circle class="jn-ring-bg" cx="18" cy="18" r="15.5"></circle>
                  <circle
                    class="jn-ring-fg"
                    cx="18"
                    cy="18"
                    r="15.5"
                    stroke-dasharray="{97.4 * expiryPct} 97.4"
                  ></circle>
                </svg>
                <span class="jn-meter-v">{expired ? "EXPIRED" : `${secsLeft}s`}</span>
                <span class="jn-meter-k">CHALLENGE LIFE</span>
              </div>
              <div class="jn-meter">
                <div class="jn-pips" aria-hidden="true">
                  {#each Array.from({ length: challenge?.attemptsAllowed ?? 5 }) as _, i (i)}
                    <span class="jn-pip" class:used={i >= attemptsLeft}></span>
                  {/each}
                </div>
                <span class="jn-meter-v">{attemptsLeft}</span>
                <span class="jn-meter-k">ATTEMPTS LEFT</span>
              </div>
            </div>

            {#if refusal}
              <div class="jn-refuse jn-{refusalKind}" role="alert">
                <span class="jn-refuse-k">{expired ? "CHALLENGE EXPIRED" : refusalKind === "rate" ? "RATE LIMITED" : "CODE REFUSED"}</span>
                <p class="jn-refuse-b">{expired ? "This challenge is no longer live. Request a new code." : refusal}</p>
              </div>
            {/if}

            <button type="button" class="jn-go" disabled={!codeComplete || busy || expired || deliveryUnbacked} onclick={() => void verifyCode()}>
              {#if busy}<span class="jn-spin" aria-hidden="true"></span>{/if}
              {busy ? "VERIFYING" : "VERIFY & TAKE SEAT"}
            </button>

            <button type="button" class="jn-resend" disabled={resendLeft > 0 || busy} onclick={() => void requestCode()}>
              {resendLeft > 0 ? `RESEND IN ${resendLeft}s` : "RESEND CHALLENGE"}
            </button>
          </section>
        {:else if herald}
          <section class="jn-stage">
            <div class="jn-seal">
              <svg class="jn-dial" viewBox="0 0 120 120" aria-hidden="true">
                <circle class="jn-dial-bg" cx="60" cy="60" r="52"></circle>
                <circle
                  class="jn-dial-fg"
                  cx="60"
                  cy="60"
                  r="52"
                  stroke-dasharray="{326.7 * (verdictArc / 100)} 326.7"
                ></circle>
              </svg>
              <div class="jn-dial-mid">
                <span class="jn-dial-v">{herald.verdict}</span>
                <span class="jn-dial-k">VERDICT</span>
              </div>
            </div>

            <h2 class="jn-title jn-center">{herald.display_name}</h2>
            <code class="jn-hid">{herald.herald_id}</code>

            {#if becameOwner}
              <div class="jn-banner jn-owner" role="status">
                <span class="jn-banner-k">GENESIS OWNER</span>
                <p class="jn-banner-b">You are the first human on this ledger. Realm ownership was adopted to your Member.</p>
              </div>
            {:else if isNewHerald}
              <div class="jn-banner jn-new" role="status">
                <span class="jn-banner-k">HERALD MINTED</span>
                <p class="jn-banner-b">Your record opens at verdict {herald.verdict}, tier {herald.tier}. Keep your word and it climbs.</p>
              </div>
            {:else}
              <div class="jn-banner jn-return" role="status">
                <span class="jn-banner-k">WELCOME BACK</span>
                <p class="jn-banner-b">Your existing record was loaded. Nothing was reset.</p>
              </div>
            {/if}

            <div class="jn-stats">
              <div class="jn-stat"><span class="jn-stat-v">{herald.sealed_deals}</span><span class="jn-stat-k">SEALED DEALS</span></div>
              <div class="jn-stat"><span class="jn-stat-v">{herald.kept_word_pct}%</span><span class="jn-stat-k">KEPT WORD</span></div>
              <div class="jn-stat"><span class="jn-stat-v">{herald.vouches_received}</span><span class="jn-stat-k">VOUCHES</span></div>
              <div class="jn-stat"><span class="jn-stat-v">{herald.disputes_lost}</span><span class="jn-stat-k">DISPUTES LOST</span></div>
            </div>

            <div class="jn-pass">
              <div class="jn-pass-head">
                <span class="jn-pass-k">PASSKEY &middot; OPTIONAL</span>
                <span class="jn-pass-chip jn-pass-{passState}">
                  {passState === "linked" ? "BOUND" : passState === "working" ? "WORKING" : passState === "unavailable" ? "UNAVAILABLE" : passState === "refused" ? "REFUSED" : "NOT BOUND"}
                </span>
              </div>
              <p class="jn-pass-b">
                A passkey binds a device to a principal. It is a classical Passkey assertion and carries
                no post-quantum claim. Your phone challenge remains the credential that opens a session.
              </p>
              {#if passNote}<p class="jn-pass-note" role="status">{passNote}</p>{/if}
              {#if principalId}<code class="jn-hid jn-small">{principalId}</code>{/if}
              {#if passState === "linked"}
                <div class="jn-evid">
                  <span class="jn-evid-k">CREDENTIAL EVIDENCE CLASS</span>
                  <span class="jn-evid-v" class:unknown={evidenceClass === ""}>{evidenceClass || "UNVERIFIED"}</span>
                </div>
              {/if}
              <label class="jn-lab" for="jn-pass-name">DISPLAY NAME</label>
              <input id="jn-pass-name" class="jn-input" type="text" bind:value={passName} placeholder="Noor" maxlength="64" autocomplete="nickname" />
              <p class="dn-hint">The name shown on your passport and receipts. Any name - not an email, not verified.</p>
              <button type="button" class="jn-pass-go" disabled={passState === "working" || passState === "linked"} onclick={() => void enrollPasskey()}>
                {passState === "working" ? "AWAITING AUTHENTICATOR" : passState === "linked" ? "PASSKEY BOUND" : "BIND A PASSKEY"}
              </button>
            </div>

            <button type="button" class="jn-go" onclick={enterSquare}>ENTER THE SQUARE</button>
          </section>
        {/if}
      </div>
    </div>
  </div>
{/if}

<style>
  .jn-launch {
    position: fixed; right: 22px; bottom: 22px; z-index: 60;
    display: inline-flex; align-items: center; gap: 10px;
    padding: 11px 18px 11px 13px; border-radius: 999px; cursor: pointer;
    font-family: 'JetBrains Mono', ui-monospace, monospace; font-size: 10px; letter-spacing: .16em;
    color: var(--sc-tone-3); background: linear-gradient(135deg, var(--warn-hi) 0%, var(--aegis) 52%, var(--sc-tone-44) 100%);
    border: 1px solid rgba(253, 230, 138, .7);
    box-shadow: 0 10px 30px rgba(217, 119, 6, .34), inset 0 1px 0 rgba(255, 255, 255, .35);
    transition: transform .2s cubic-bezier(.2,.7,.2,1), box-shadow .2s ease, filter .2s ease;
  }
  .jn-launch:hover { transform: translateY(-2px); filter: saturate(1.12); box-shadow: 0 16px 40px rgba(217,119,6,.46), inset 0 1px 0 rgba(255,255,255,.45); }
  .jn-launch:active { transform: translateY(0); }
  .jn-launch:focus-visible { outline: none; box-shadow: 0 0 0 3px rgba(251,191,36,.35), 0 10px 30px rgba(217,119,6,.34); }
  .jn-launch.hidden { opacity: 0; pointer-events: none; transform: translateY(8px); }
  .jn-launch.seated { background: linear-gradient(135deg, var(--ok-mint) 0%, var(--ok-emerald) 52%, var(--sc-mint-30) 100%); border-color: rgba(167,243,208,.7); box-shadow: 0 10px 30px rgba(5,150,105,.34), inset 0 1px 0 rgba(255,255,255,.35); color: var(--sc-mint-5); }
  .jn-launch.seated:hover { box-shadow: 0 16px 40px rgba(5,150,105,.46), inset 0 1px 0 rgba(255,255,255,.45); }
  .jn-launch.seated .jn-launch-ring { border-color: rgba(52,211,153,.55); }
  .jn-launch.seated:focus-visible { box-shadow: 0 0 0 3px rgba(52,211,153,.35), 0 10px 30px rgba(5,150,105,.34); }
  .jn-launch-v { padding: 2px 7px; border-radius: 999px; font-size: 9px; font-weight: 700; letter-spacing: .04em; background: rgba(4,20,14,.28); border: 1px solid rgba(4,20,14,.22); font-variant-numeric: tabular-nums; }
  .jn-launch-h { font-size: 15px; font-weight: 700; letter-spacing: 0; line-height: 1; }
  .jn-launch-txt { font-weight: 600; }
  .jn-launch-ring { position: absolute; inset: -4px; border-radius: 999px; border: 1px solid rgba(251,191,36,.5); animation: jn-halo 2.8s ease-in-out infinite; pointer-events: none; }

  .jn-scrim {
    position: fixed; inset: 0; z-index: 90; display: grid; place-items: center; padding: 24px;
    background: radial-gradient(120% 90% at 50% 0%, rgba(30,18,4,.72) 0%, rgba(2,4,6,.9) 62%, rgba(1,2,3,.96) 100%);
    backdrop-filter: blur(7px); animation: jn-fade .22s ease both; overflow-y: auto;
    scrollbar-width: thin; scrollbar-color: rgba(251,191,36,.45) rgba(8,12,18,.6);
  }
  .jn-scrim::-webkit-scrollbar { width: 10px; }
  .jn-scrim::-webkit-scrollbar-track { background: rgba(8,12,18,.6); }
  .jn-scrim::-webkit-scrollbar-thumb { background: rgba(251,191,36,.4); border-radius: 6px; border: 2px solid rgba(8,12,18,.6); }
  .jn-scrim::-webkit-scrollbar-thumb:hover { background: rgba(251,191,36,.68); }

  .jn-panel {
    position: relative; width: min(540px, 100%); max-height: calc(100vh - 48px); overflow-y: auto;
    border-radius: 14px; border: 1px solid rgba(251,191,36,.26); border-left: 2px solid rgba(251,191,36,.7);
    background: linear-gradient(168deg, rgba(16,13,9,.98) 0%, rgba(8,11,16,.99) 48%, rgba(5,7,10,.99) 100%);
    box-shadow: 0 30px 90px rgba(0,0,0,.7), inset 0 1px 0 rgba(253,230,138,.1);
    animation: jn-rise .3s cubic-bezier(.2,.7,.2,1) both;
    scrollbar-width: thin; scrollbar-color: rgba(251,191,36,.4) transparent;
  }
  .jn-panel:focus { outline: none; }
  .jn-panel:focus-visible { outline: none; }
  .jn-panel::-webkit-scrollbar { width: 9px; }
  .jn-panel::-webkit-scrollbar-track { background: transparent; }
  .jn-panel::-webkit-scrollbar-thumb { background: rgba(251,191,36,.34); border-radius: 6px; }
  .jn-panel::-webkit-scrollbar-thumb:hover { background: rgba(251,191,36,.6); }

  .jn-tick { position: absolute; width: 11px; height: 11px; border: 1px solid rgba(251,191,36,.55); pointer-events: none; }
  .jn-tl { top: 8px; left: 8px; border-right: 0; border-bottom: 0; }
  .jn-tr { top: 8px; right: 8px; border-left: 0; border-bottom: 0; }
  .jn-bl { bottom: 8px; left: 8px; border-right: 0; border-top: 0; }
  .jn-br { bottom: 8px; right: 8px; border-left: 0; border-top: 0; }

  .jn-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 18px 20px 12px; }
  .jn-eyebrow { display: inline-flex; align-items: center; gap: 8px; font-family: 'JetBrains Mono', monospace; font-size: 8px; letter-spacing: .2em; color: rgba(251,191,36,.82); }
  .jn-pulse { width: 5px; height: 5px; border-radius: 50%; background: var(--ok-emerald); box-shadow: 0 0 8px rgba(52,211,153,.9); animation: jn-breathe 2.4s ease-in-out infinite; }
  .jn-x { width: 26px; height: 26px; display: grid; place-items: center; border-radius: 6px; cursor: pointer; font-size: 11px; color: rgba(200,222,248,.6); background: none; border: 1px solid rgba(122,160,210,.2); transition: color .16s ease, border-color .16s ease, background .16s ease, transform .12s ease; }
  .jn-x:hover { color: var(--bad-pale); border-color: rgba(248,113,113,.5); background: rgba(248,113,113,.08); }
  .jn-x:active { transform: translateY(1px); }
  .jn-x:focus-visible { outline: none; box-shadow: 0 0 0 2px rgba(251,191,36,.35); }

  .jn-rail { display: flex; gap: 6px; list-style: none; margin: 0; padding: 0 20px 14px; }
  .jn-rail li { flex: 1; display: flex; align-items: center; gap: 7px; padding: 7px 9px; border-radius: 7px; border: 1px solid rgba(122,160,210,.14); background: rgba(6,9,14,.6); transition: border-color .22s ease, background .22s ease; }
  .jn-rail li.active { border-color: rgba(251,191,36,.55); background: rgba(251,191,36,.08); }
  .jn-rail li.done { border-color: rgba(52,211,153,.4); background: rgba(52,211,153,.06); }
  .jn-rail-n { width: 16px; height: 16px; flex: none; display: grid; place-items: center; border-radius: 50%; font-family: 'JetBrains Mono', monospace; font-size: 8px; color: rgba(200,222,248,.7); border: 1px solid rgba(122,160,210,.3); }
  .jn-rail li.active .jn-rail-n { color: var(--sc-tone-3); background: var(--warn-hi); border-color: var(--warn-hi); }
  .jn-rail li.done .jn-rail-n { color: var(--sc-mint-7); background: var(--ok-emerald); border-color: var(--ok-emerald); }
  .jn-rail-l { font-family: 'JetBrains Mono', monospace; font-size: 7.5px; letter-spacing: .14em; color: rgba(168,200,240,.62); }
  .jn-rail li.active .jn-rail-l { color: rgba(253,230,138,.95); }

  .jn-body { padding: 4px 20px 22px; }
  .jn-stage { display: flex; flex-direction: column; gap: 11px; animation: jn-slide .26s cubic-bezier(.2,.7,.2,1) both; }
  .jn-title { margin: 0; font-size: 19px; line-height: 1.25; letter-spacing: -.01em; color: var(--sc-azure-97-2); font-weight: 600; }
  .jn-center { text-align: center; }
  .jn-lede { margin: 0; font-size: 11.5px; line-height: 1.65; color: rgba(168,200,240,.72); }
  .jn-inline { font-family: 'JetBrains Mono', monospace; font-size: 11px; color: rgba(253,230,138,.95); }
  .jn-link { background: none; border: 0; padding: 0 0 0 6px; cursor: pointer; font-family: inherit; font-size: 11px; color: rgba(96,165,250,.9); text-decoration: underline; text-underline-offset: 3px; transition: color .16s ease; }
  .jn-link:hover { color: var(--info-soft); }
  .jn-link:focus-visible { outline: none; box-shadow: 0 0 0 2px rgba(96,165,250,.4); border-radius: 3px; }

  .jn-lab { font-family: 'JetBrains Mono', monospace; font-size: 7.5px; letter-spacing: .18em; color: rgba(122,160,210,.65); margin-top: 3px; }
  .jn-combo { position: relative; }
  .jn-combo-field { display: flex; align-items: center; gap: 9px; padding: 0 8px 0 11px; border-radius: 8px; background: rgba(3,6,10,.85); border: 1px solid rgba(122,160,210,.22); transition: border-color .18s ease, box-shadow .18s ease; }
  .jn-combo-field:hover { border-color: rgba(251,191,36,.4); }
  .jn-combo-field.open, .jn-combo-field:focus-within { border-color: var(--warn-hi); box-shadow: 0 0 0 2px rgba(251,191,36,.22); }
  .jn-flag { font-size: 15px; line-height: 1; flex: none; }
  .jn-combo-input { flex: 1; min-width: 0; padding: 11px 0; border: 0; background: none; color: var(--sc-azure-97-2); font-family: inherit; font-size: 12px; }
  .jn-combo-input::placeholder { color: rgba(122,160,210,.45); }
  .jn-combo-input:focus { outline: none; }
  .jn-combo-dial { font-family: 'JetBrains Mono', monospace; font-size: 11px; color: rgba(253,230,138,.9); flex: none; font-variant-numeric: tabular-nums; }
  .jn-combo-tog { width: 24px; height: 24px; display: grid; place-items: center; flex: none; background: none; border: 0; border-radius: 5px; cursor: pointer; transition: background .16s ease; }
  .jn-combo-tog:hover { background: rgba(251,191,36,.12); }
  .jn-combo-tog:focus-visible { outline: none; box-shadow: 0 0 0 2px rgba(251,191,36,.35); }
  .jn-combo-list { position: absolute; z-index: 5; left: 0; right: 0; top: calc(100% + 5px); max-height: 232px; overflow-y: auto; margin: 0; padding: 5px; list-style: none; border-radius: 9px; border: 1px solid rgba(251,191,36,.3); background: rgba(6,9,14,.99); box-shadow: 0 18px 44px rgba(0,0,0,.6); animation: jn-slide .16s ease both; scrollbar-width: thin; scrollbar-color: rgba(251,191,36,.45) transparent; }
  .jn-combo-list::-webkit-scrollbar { width: 8px; }
  .jn-combo-list::-webkit-scrollbar-track { background: transparent; }
  .jn-combo-list::-webkit-scrollbar-thumb { background: rgba(251,191,36,.35); border-radius: 5px; }
  .jn-combo-list::-webkit-scrollbar-thumb:hover { background: rgba(251,191,36,.62); }
  .jn-combo-row { display: flex; align-items: center; gap: 9px; padding: 8px 9px; border-radius: 6px; cursor: pointer; transition: background .12s ease; }
  .jn-combo-row.active { background: rgba(251,191,36,.14); }
  .jn-combo-row[aria-selected="true"] { box-shadow: inset 2px 0 0 var(--warn-hi); }
  .jn-combo-name { flex: 1; min-width: 0; font-size: 11.5px; color: rgba(226,238,250,.92); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .jn-combo-code { font-family: 'JetBrains Mono', monospace; font-size: 10px; color: rgba(122,160,210,.75); flex: none; font-variant-numeric: tabular-nums; }
  .jn-combo-none { padding: 11px 9px; font-size: 10.5px; line-height: 1.55; color: rgba(251,191,36,.8); }
  .jn-selcaret.up { transform: rotate(180deg); }
  .jn-selwrap { position: relative; }
  .jn-sel { width: 100%; appearance: none; padding: 11px 34px 11px 12px; border-radius: 8px; cursor: pointer; font-family: inherit; font-size: 12px; color: var(--sc-azure-94); background: rgba(3,6,10,.85); border: 1px solid rgba(122,160,210,.22); transition: border-color .18s ease, box-shadow .18s ease; }
  .jn-sel:hover { border-color: rgba(251,191,36,.4); }
  .jn-sel:focus-visible { outline: none; border-color: var(--warn-hi); box-shadow: 0 0 0 2px rgba(251,191,36,.22); }
  .jn-selcaret { display: block; transition: transform .2s ease; width: 0; height: 0; border-left: 4px solid transparent; border-right: 4px solid transparent; border-top: 5px solid rgba(251,191,36,.75); pointer-events: none; }

  .jn-phone { display: flex; align-items: stretch; border-radius: 8px; overflow: hidden; border: 1px solid rgba(122,160,210,.22); background: rgba(3,6,10,.85); transition: border-color .18s ease, box-shadow .18s ease; }
  .jn-phone:focus-within { border-color: var(--warn-hi); box-shadow: 0 0 0 2px rgba(251,191,36,.22); }
  .jn-dial { display: grid; place-items: center; padding: 0 13px; font-family: 'JetBrains Mono', monospace; font-size: 12px; color: rgba(253,230,138,.95); background: rgba(251,191,36,.09); border-right: 1px solid rgba(251,191,36,.22); }
  .jn-input { flex: 1; min-width: 0; padding: 11px 12px; border: 0; background: none; color: var(--sc-azure-97-2); font-family: 'JetBrains Mono', monospace; font-size: 13px; letter-spacing: .06em; }
  .jn-input::placeholder { color: rgba(122,160,210,.4); letter-spacing: .04em; }
  .jn-input:focus { outline: none; }

  .jn-preview { display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 8px 11px; border-radius: 7px; border: 1px dashed rgba(122,160,210,.22); background: rgba(6,9,14,.5); transition: border-color .2s ease, background .2s ease; }
  .jn-preview.ready { border-color: rgba(52,211,153,.4); border-style: solid; background: rgba(52,211,153,.06); }
  .jn-preview-k { font-family: 'JetBrains Mono', monospace; font-size: 7px; letter-spacing: .18em; color: rgba(122,160,210,.6); }
  .jn-preview-v { font-family: 'JetBrains Mono', monospace; font-size: 12px; color: rgba(200,222,248,.9); font-variant-numeric: tabular-nums; }
  .jn-preview.ready .jn-preview-v { color: var(--ok-mint); }

  .jn-delivery { display: flex; gap: 10px; padding: 10px 12px; border-radius: 8px; border: 1px solid; background: rgba(6,9,14,.6); }
  .jn-delivery-dot { width: 6px; height: 6px; margin-top: 4px; flex: none; border-radius: 50%; animation: jn-breathe 2.2s ease-in-out infinite; }
  .jn-delivery-txt { display: flex; flex-direction: column; gap: 3px; }
  .jn-delivery-k { font-family: 'JetBrains Mono', monospace; font-size: 7.5px; letter-spacing: .16em; }
  .jn-delivery-b { margin: 0; font-size: 10.5px; line-height: 1.6; color: rgba(168,200,240,.75); }
  .jn-tone-ok { border-color: rgba(52,211,153,.4); }
  .jn-tone-ok .jn-delivery-dot { background: var(--ok-emerald); box-shadow: 0 0 8px rgba(52,211,153,.85); }
  .jn-tone-ok .jn-delivery-k { color: var(--ok-mint); }
  .jn-tone-warn { border-color: rgba(251,191,36,.42); }
  .jn-tone-warn .jn-delivery-dot { background: var(--warn-hi); box-shadow: 0 0 8px rgba(251,191,36,.85); }
  .jn-tone-warn .jn-delivery-k { color: var(--warn-soft); }
  .jn-tone-bad { border-color: rgba(248,113,113,.45); }
  .jn-tone-bad .jn-delivery-dot { background: var(--bad-soft); box-shadow: 0 0 8px rgba(248,113,113,.85); }
  .jn-tone-bad .jn-delivery-k { color: var(--bad-pale); }

  .jn-dev { display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 8px 11px; border-radius: 7px; border: 1px dashed rgba(167,139,250,.5); background: rgba(167,139,250,.08); }
  .jn-dev-k { font-family: 'JetBrains Mono', monospace; font-size: 6.5px; letter-spacing: .14em; color: rgba(196,181,253,.9); }
  .jn-dev-v { font-family: 'JetBrains Mono', monospace; font-size: 16px; letter-spacing: .3em; color: var(--sc-violet-92-2); font-variant-numeric: tabular-nums; }

  .jn-boxes { display: grid; grid-template-columns: repeat(6, 1fr); gap: 7px; }
  .jn-boxes.stale { opacity: .45; }
  .jn-box { width: 100%; min-width: 0; aspect-ratio: 1 / 1.15; text-align: center; border-radius: 8px; font-family: 'JetBrains Mono', monospace; font-size: 20px; color: var(--sc-azure-97-2); background: rgba(3,6,10,.85); border: 1px solid rgba(122,160,210,.22); transition: border-color .16s ease, box-shadow .16s ease, background .16s ease, transform .12s ease; }
  .jn-box:hover:not(:disabled) { border-color: rgba(251,191,36,.4); }
  .jn-box.filled { border-color: rgba(251,191,36,.6); background: rgba(251,191,36,.08); color: var(--warn-pale); }
  .jn-box:focus { outline: none; border-color: var(--warn-hi); box-shadow: 0 0 0 3px rgba(251,191,36,.22); transform: translateY(-1px); }
  .jn-box:disabled { cursor: not-allowed; }

  .jn-meters { display: grid; grid-template-columns: 1fr 1fr; gap: 9px; }
  .jn-meter { position: relative; display: flex; flex-direction: column; align-items: center; gap: 3px; padding: 11px 8px 9px; border-radius: 8px; border: 1px solid rgba(122,160,210,.16); background: rgba(6,9,14,.55); }
  .jn-ring { position: absolute; top: 7px; width: 30px; height: 30px; opacity: .3; transform: rotate(-90deg); }
  .jn-ring-bg { fill: none; stroke: rgba(122,160,210,.25); stroke-width: 2; }
  .jn-ring-fg { fill: none; stroke: var(--warn-hi); stroke-width: 2; stroke-linecap: round; transition: stroke-dasharray .5s linear; }
  .jn-meter-v { font-family: 'JetBrains Mono', monospace; font-size: 15px; color: var(--warn-pale); font-variant-numeric: tabular-nums; }
  .jn-meter-k { font-family: 'JetBrains Mono', monospace; font-size: 6.5px; letter-spacing: .16em; color: rgba(122,160,210,.6); }
  .jn-pips { display: flex; gap: 3px; height: 6px; align-items: center; }
  .jn-pip { width: 5px; height: 5px; border-radius: 50%; background: var(--ok-emerald); box-shadow: 0 0 5px rgba(52,211,153,.6); transition: background .2s ease, box-shadow .2s ease; }
  .jn-pip.used { background: rgba(122,160,210,.25); box-shadow: none; }

  .jn-refuse { padding: 10px 12px; border-radius: 8px; border-left: 2px solid; background: rgba(6,9,14,.7); animation: jn-slide .2s ease both; }
  .jn-refuse-k { display: block; font-family: 'JetBrains Mono', monospace; font-size: 7.5px; letter-spacing: .16em; margin-bottom: 3px; }
  .jn-refuse-b { margin: 0; font-size: 10.5px; line-height: 1.6; color: rgba(200,222,248,.8); }
  .jn-code, .jn-network { border-color: var(--bad-soft); border-top: 1px solid rgba(248,113,113,.25); border-right: 1px solid rgba(248,113,113,.25); border-bottom: 1px solid rgba(248,113,113,.25); }
  .jn-code .jn-refuse-k, .jn-network .jn-refuse-k { color: var(--bad-pale); }
  .jn-blocked, .jn-rate { border-color: var(--warn-hi); border-top: 1px solid rgba(251,191,36,.25); border-right: 1px solid rgba(251,191,36,.25); border-bottom: 1px solid rgba(251,191,36,.25); }
  .jn-blocked .jn-refuse-k, .jn-rate .jn-refuse-k { color: var(--warn-soft); }

  .jn-go { display: inline-flex; align-items: center; justify-content: center; gap: 9px; width: 100%; padding: 13px 16px; border-radius: 9px; cursor: pointer; font-family: 'JetBrains Mono', monospace; font-size: 10px; letter-spacing: .18em; font-weight: 600; color: var(--sc-tone-3); background: linear-gradient(135deg, var(--warn-hi), var(--aegis) 55%, var(--sc-tone-44)); border: 1px solid rgba(253,230,138,.6); box-shadow: 0 8px 24px rgba(217,119,6,.3), inset 0 1px 0 rgba(255,255,255,.32); transition: transform .16s cubic-bezier(.2,.7,.2,1), box-shadow .18s ease, filter .18s ease; }
  .jn-go:hover:not(:disabled) { transform: translateY(-2px); filter: saturate(1.1); box-shadow: 0 14px 34px rgba(217,119,6,.42), inset 0 1px 0 rgba(255,255,255,.4); }
  .jn-go:active:not(:disabled) { transform: translateY(0); }
  .jn-go:focus-visible { outline: none; box-shadow: 0 0 0 3px rgba(251,191,36,.35), 0 8px 24px rgba(217,119,6,.3); }
  .jn-go:disabled { cursor: not-allowed; filter: grayscale(.7) brightness(.62); box-shadow: none; }
  .jn-spin { width: 11px; height: 11px; border-radius: 50%; border: 2px solid rgba(10,7,4,.3); border-top-color: var(--sc-tone-3); animation: jn-rot .7s linear infinite; }

  .jn-resend, .jn-pass-go { width: 100%; padding: 10px 14px; border-radius: 8px; cursor: pointer; font-family: 'JetBrains Mono', monospace; font-size: 8.5px; letter-spacing: .16em; color: rgba(168,200,240,.85); background: none; border: 1px solid rgba(122,160,210,.25); transition: color .16s ease, border-color .16s ease, background .16s ease, transform .12s ease; }
  .jn-resend:hover:not(:disabled), .jn-pass-go:hover:not(:disabled) { color: var(--warn-pale); border-color: rgba(251,191,36,.5); background: rgba(251,191,36,.07); }
  .jn-resend:active:not(:disabled), .jn-pass-go:active:not(:disabled) { transform: translateY(1px); }
  .jn-resend:focus-visible, .jn-pass-go:focus-visible { outline: none; box-shadow: 0 0 0 2px rgba(251,191,36,.3); }
  .jn-resend:disabled, .jn-pass-go:disabled { cursor: not-allowed; opacity: .45; }
  .jn-fine { margin: 0; text-align: center; font-size: 9.5px; color: rgba(122,160,210,.55); }

  .jn-seal { position: relative; width: 118px; height: 118px; margin: 4px auto 0; }
  .jn-dial { width: 100%; height: 100%; transform: rotate(-90deg); }
  .jn-dial-bg { fill: none; stroke: rgba(122,160,210,.18); stroke-width: 5; }
  .jn-dial-fg { fill: none; stroke: url(#none); stroke: var(--warn-hi); stroke-width: 5; stroke-linecap: round; filter: drop-shadow(0 0 6px rgba(251,191,36,.55)); transition: stroke-dasharray .8s cubic-bezier(.2,.7,.2,1); }
  .jn-dial-mid { position: absolute; inset: 0; display: grid; place-content: center; text-align: center; gap: 2px; }
  .jn-dial-v { font-family: 'JetBrains Mono', monospace; font-size: 30px; color: var(--warn-pale); font-variant-numeric: tabular-nums; line-height: 1; }
  .jn-dial-k { font-family: 'JetBrains Mono', monospace; font-size: 6.5px; letter-spacing: .2em; color: rgba(122,160,210,.65); }
  .jn-hid { display: block; text-align: center; font-family: 'JetBrains Mono', monospace; font-size: 11px; letter-spacing: .12em; color: rgba(200,222,248,.85); }
  .jn-small { font-size: 9px; letter-spacing: .08em; word-break: break-all; }

  .jn-banner { padding: 10px 12px; border-radius: 8px; border: 1px solid; border-left-width: 2px; }
  .jn-banner-k { display: block; font-family: 'JetBrains Mono', monospace; font-size: 7.5px; letter-spacing: .18em; margin-bottom: 3px; }
  .jn-banner-b { margin: 0; font-size: 10.5px; line-height: 1.6; color: rgba(200,222,248,.8); }
  .jn-owner { border-color: rgba(251,191,36,.5); background: rgba(251,191,36,.08); }
  .jn-owner .jn-banner-k { color: var(--warn-soft); }
  .jn-new { border-color: rgba(52,211,153,.45); background: rgba(52,211,153,.07); }
  .jn-new .jn-banner-k { color: var(--ok-mint); }
  .jn-return { border-color: rgba(96,165,250,.42); background: rgba(96,165,250,.07); }
  .jn-return .jn-banner-k { color: var(--info-soft); }

  .jn-stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 7px; }
  .jn-stat { display: flex; flex-direction: column; align-items: center; gap: 3px; padding: 10px 5px; border-radius: 7px; border: 1px solid rgba(122,160,210,.16); background: rgba(6,9,14,.55); transition: border-color .18s ease, transform .18s ease; }
  .jn-stat:hover { border-color: rgba(251,191,36,.35); transform: translateY(-1px); }
  .jn-stat-v { font-family: 'JetBrains Mono', monospace; font-size: 15px; color: var(--sc-azure-94); font-variant-numeric: tabular-nums; }
  .jn-stat-k { font-family: 'JetBrains Mono', monospace; font-size: 6px; letter-spacing: .12em; color: rgba(122,160,210,.6); text-align: center; }

  .jn-pass { display: flex; flex-direction: column; gap: 8px; padding: 12px; border-radius: 9px; border: 1px solid rgba(167,139,250,.3); background: linear-gradient(160deg, rgba(167,139,250,.07), rgba(6,9,14,.6)); }
  .jn-pass-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
  .jn-pass-k { font-family: 'JetBrains Mono', monospace; font-size: 7.5px; letter-spacing: .16em; color: rgba(196,181,253,.9); }
  .jn-pass-chip { font-family: 'JetBrains Mono', monospace; font-size: 6.5px; letter-spacing: .12em; padding: 3px 7px; border-radius: 999px; border: 1px solid rgba(122,160,210,.3); color: rgba(168,200,240,.75); }
  .jn-pass-linked { border-color: rgba(52,211,153,.55); color: var(--ok-mint); background: rgba(52,211,153,.1); }
  .jn-pass-working { border-color: rgba(251,191,36,.55); color: var(--warn-soft); background: rgba(251,191,36,.1); }
  .jn-pass-refused, .jn-pass-unavailable { border-color: rgba(248,113,113,.5); color: var(--bad-pale); background: rgba(248,113,113,.08); }
  .jn-pass-b { margin: 0; font-size: 10px; line-height: 1.65; color: rgba(168,200,240,.72); }
  .jn-pass-note { margin: 0; font-size: 10px; line-height: 1.6; color: rgba(196,181,253,.92); }

  @keyframes jn-halo { 0%,100% { opacity: .35; transform: scale(1); } 50% { opacity: .9; transform: scale(1.04); } }
  @keyframes jn-breathe { 0%,100% { opacity: .45; } 50% { opacity: 1; } }
  @keyframes jn-rot { to { transform: rotate(360deg); } }
  @keyframes jn-fade { from { opacity: 0; } to { opacity: 1; } }
  @keyframes jn-rise { from { opacity: 0; transform: translateY(14px) scale(.985); } to { opacity: 1; transform: none; } }
  @keyframes jn-slide { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: none; } }

  @media (max-width: 560px) {
    .jn-launch { right: 14px; bottom: 14px; padding: 10px 14px 10px 11px; font-size: 9px; }
    .jn-scrim { padding: 12px; }
    .jn-panel { max-height: calc(100vh - 24px); }
    .jn-head, .jn-rail, .jn-body { padding-left: 14px; padding-right: 14px; }
    .jn-title { font-size: 17px; }
    .jn-rail-l { display: none; }
    .jn-rail li { justify-content: center; }
    .jn-box { font-size: 17px; }
    .jn-stats { grid-template-columns: repeat(2, 1fr); }
    .jn-dev-v { font-size: 14px; letter-spacing: .22em; }
  }

  @media (max-width: 560px) { .jn-combo-list { max-height: 188px; } .jn-combo-name { font-size: 11px; } }
  @media (prefers-reduced-motion: reduce) { .jn-combo-list { animation: none; } .jn-combo-field, .jn-combo-row, .jn-combo-tog, .jn-selcaret { transition: none; } }
  @media (prefers-reduced-motion: reduce) {
    .jn-launch-ring, .jn-pulse, .jn-delivery-dot { animation: none; opacity: .9; }
    .jn-scrim, .jn-panel, .jn-stage, .jn-refuse { animation: none; }
    .jn-spin { animation: none; border-top-color: rgba(10,7,4,.8); }
    .jn-launch, .jn-go, .jn-stat, .jn-box, .jn-x, .jn-resend, .jn-pass-go { transition: none; }
    .jn-launch:hover, .jn-go:hover:not(:disabled), .jn-stat:hover, .jn-box:focus { transform: none; }
    .jn-ring-fg, .jn-dial-fg { transition: none; }
  }

  .jn-unbacked { padding: 10px 12px; border-radius: 8px; border: 1px solid rgba(248,113,113,.34); border-left: 2px solid var(--bad-soft); background: rgba(248,113,113,.08); animation: jn-slide .2s ease both; }
  .jn-unbacked-k { display: block; font-family: 'JetBrains Mono', monospace; font-size: 7.5px; letter-spacing: .18em; color: var(--bad-pale); margin-bottom: 3px; }
  .jn-unbacked-b { margin: 0; font-size: 10.5px; line-height: 1.6; color: rgba(200,222,248,.82); }
  .jn-evid { display: flex; align-items: center; justify-content: space-between; gap: 9px; padding: 7px 10px; border-radius: 6px; border: 1px solid rgba(167,139,250,.32); background: rgba(167,139,250,.08); }
  .jn-evid-k { font-family: 'JetBrains Mono', monospace; font-size: 6.5px; letter-spacing: .14em; color: rgba(196,181,253,.85); }
  .jn-evid-v { font-family: 'JetBrains Mono', monospace; font-size: 8.5px; letter-spacing: .1em; padding: 3px 8px; border-radius: 999px; color: var(--sc-violet-92-2); border: 1px solid rgba(167,139,250,.5); background: rgba(167,139,250,.14); }
  .jn-evid-v.unknown { color: var(--bad-pale); border-color: rgba(248,113,113,.5); background: rgba(248,113,113,.1); }
  @media (prefers-reduced-motion: reduce) { .jn-unbacked { animation: none; } }

  /* Clear the bazar mobile mini bar (.sl-mini, fixed bottom 10px, <=900px). */
  @media (max-width: 900px) { .jn-launch { bottom: 62px; } }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }
.jn-input:focus-visible { outline: none; border-color: rgba(251,191,36,.6); box-shadow: 0 0 0 3px rgba(251,191,36,.15); }
@media (prefers-reduced-motion: reduce) { .jn-input { transition: none; } }
</style>