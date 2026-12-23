<script lang="ts">
  import { pal } from "../../lib/palette.svelte";
  // ═════════════════════════════════════════════════════════════════════
  // AppealRoom → THE PETITION (screen 4.2A · #/bazar/appeal/:id)
  // ─────────────────────────────────────────────────────────────────────
  // One appeal per ruling, inside the window — written as a formal
  // petition:
  //
  //   · GROUNDS — stated in the petition's measured column, on the
  //     record, pointed at what the court missed.
  //   · THE SIGNATURE LINE — a literal line. HOLD the signet and your
  //     herald mark draws itself in one quill stroke; lift early and
  //     the stroke fades — a half-signed petition files nothing.
  //   · THE FOLD — filing folds the petition into thirds and carries
  //     it up to the bench of eight.
  //
  // Blind ballots: no ward sees another's vote before the seal.
  // The hold-to-sign gate is the honest weight of "one appeal, once" —
  // the button cannot be tapped by accident.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bzToken, errLine } from "../../lib/bazar.svelte";
  import ObserverVeil from "./ObserverVeil.svelte";

  let { id }: { id: string } = $props();

  let grounds = $state("");
  let busy = $state(false);
  let err = $state("");
  let errCode = $state("");
  let windowOpen = $state<boolean | null>(null);
  // OBSERVER SEAM (phase 20): no token renders the room behind the veil
  // instead of bouncing to the phone gate.
  const observer = !bzToken();

  // ── the signature: hold to draw the mark, lift early to lose it ────
  let signProgress = $state(0);      // 0..1 — the quill's travel
  let signed = $state(false);
  let holding = $state(false);
  let raf = 0;
  let fadeTimer: ReturnType<typeof setTimeout> | undefined;

  const HOLD_MS = 1100;              // one deliberate stroke
  const STROKE = 320;                // path length of the mark

  function signDown(): void {
    if (signed || busy || windowOpen === false) return;
    holding = true;
    if (fadeTimer) clearTimeout(fadeTimer);
    const t0 = performance.now() - signProgress * HOLD_MS;
    const tick = (t: number): void => {
      signProgress = Math.min(1, (t - t0) / HOLD_MS);
      if (signProgress >= 1) {
        signed = true; holding = false;
        return;
      }
      if (holding) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
  }

  function signUp(): void {
    if (!holding) return;
    holding = false;
    cancelAnimationFrame(raf);
    if (!signed) {
      // a half-drawn mark fades — nothing files on a flinch
      const decay = (): void => {
        signProgress = Math.max(0, signProgress - 0.04);
        if (signProgress > 0 && !signed && !holding) raf = requestAnimationFrame(decay);
      };
      raf = requestAnimationFrame(decay);
    }
  }

  onMount(() => {
    const t = bzToken();
    if (t) {
      // observer without a token: the veil stands in; nothing loads
      gateway.bazar.disputeRoom(t, id)
        .then((file) => { windowOpen = !!file.appeal_window_open; })
        .catch((e) => { err = errLine(e); });
    }
    return () => { cancelAnimationFrame(raf); if (fadeTimer) clearTimeout(fadeTimer); };
  });

  async function file_appeal(): Promise<void> {
    const t = bzToken();
    if (!t) { go("/bazar/enter"); return; }
    busy = true; err = ""; errCode = "";
    try {
      await gateway.bazar.disputeAppeal(t, id,
        grounds.trim() ? { grounds: grounds.trim() } : {});
      // the fold completes, then the route turns back to the file
      setTimeout(() => go(`/bazar/dispute/${id}`), 650);
    } catch (e) {
      err = errLine(e);
      errCode = (e as { code?: string }).code ?? "";
      busy = false;
    }
  }
</script>

<section class="bz-panel pn-panel" class:pn-folding={busy}>
  <span class="bz-state-chip" style="color:rgb(var(--pal-3080ff))">TIER-2 · THE SYNOD</span>
  <h2 class="bz-title bz-mt">THE PETITION</h2>
<p class="harmos-plain-sub" data-plain-subtitle="1">Add new evidence and request a fresh review.</p>

  <p class="bz-sub">The tier-1 ruling stands unless five of eight wards overturn it
    on blind ballots. You get one appeal — spend it on the record, not on heat.</p>

  {#if observer}
    <ObserverVeil
      plane="THE APPEAL DESK"
      what="One appeal per ruling, inside the window, party-only. Grounds stated on the record, signed, carried to the bench of eight."
      sees={[
        "Whether your appeal window is open: checked against the live file",
        "The grounds form: what the court missed, pointed at the record",
        "The bench's verdict path: blind ballots, quorum of five, sealed transcript",
      ]} />
  {:else}
  {#if windowOpen === false}
    <div class="bz-err">THE WINDOW HAS CLOSED — one appeal per ruling, inside the
      window. The tier-1 ruling is final and sealed.</div>
  {/if}

  <!-- the petition body: a measured column -->
  <div class="pn-body">
    <label class="bz-label" for="ar-grounds">GROUNDS — WHAT THE COURT MISSED</label>
    <textarea id="ar-grounds" class="bz-textarea pn-grounds" maxlength="1000"
              placeholder="Point at the record: which sealed page, which evidence ref, what the ruling misread."
              bind:value={grounds}></textarea>

    <!-- THE SIGNATURE LINE -->
    <div class="pn-signrow">
      <svg class="pn-mark" viewBox="0 0 360 60" aria-hidden="true">
        <!-- the herald mark: one quill stroke, drawn by the hold -->
        <path d="M14 44 C 60 10, 96 8, 122 34 S 176 58, 214 30 S 300 12, 346 38"
              fill="none" stroke={`var(--bz-gold, ${pal("f5f5f5")})`} stroke-width="2.4"
              stroke-linecap="round"
              stroke-dasharray={STROKE}
              stroke-dashoffset={STROKE * (1 - signProgress)} />
        <line x1="8" y1="52" x2="352" y2="52"
              stroke={`var(--bz-gold-line, ${pal("ffffff", 0.32)})`} stroke-width="1"/>
      </svg>
      <button class="pn-signet" class:pn-signed={signed}
              disabled={busy || windowOpen === false || signed}
              onpointerdown={signDown}
              onpointerup={signUp}
              onpointerleave={signUp}
              aria-label={signed ? "Signed" : "Hold to sign the petition"}>
        {signed ? "SIGNED" : holding ? "DRAWING…" : "HOLD TO SIGN"}
      </button>
    </div>
  </div>

  <div class="bz-row bz-mt">
    <button class="bz-btn danger" onclick={file_appeal}
            disabled={busy || windowOpen === false || !signed}>
      {busy ? "FOLDING THE PETITION…" : "FILE THE PETITION"}
    </button>
    <button class="bz-btn ghost" data-nav onclick={() => go(`/bazar/dispute/${id}`)}>BACK TO THE FILE</button>
  </div>
  {#if !signed && windowOpen !== false}
    <p class="pn-hint">A petition files only signed — hold the signet until the mark completes.</p>
  {/if}
  {#if err}
    <div class="bz-err">{err}
      {#if errCode === "appeal_window_closed"}<p style="margin:6px 0 0">The gateway confirms: the window is closed.</p>{/if}
    </div>
  {/if}
  {/if}
</section>

<section class="bz-panel bz-mt pn-panel">
  <h3 class="bz-title" style="font-size:12px">HOW THE BENCH DECIDES</h3>
  <div class="bz-grid three bz-mt">
    <div class="pn-law"><b>BLIND BALLOTS</b><p>No ward sees another's vote before the seal — no anchoring, no herd.</p></div>
    <div class="pn-law"><b>QUORUM OF FIVE</b><p>Five of eight must agree to overturn. Anything less and the ruling stands.</p></div>
    <div class="pn-law"><b>SEALED TRANSCRIPT</b><p>The deliberation hashes into the record — appeal math stays auditable as long as the log is retained.</p></div>
  </div>
</section>


<p class="a11y-status" role="status" aria-live="polite">{#if err}err{/if}</p>
<style>
  .pn-panel { max-width: 620px; margin-left: auto; margin-right: auto; border-color: rgb(var(--pal-3080ff) / 0.22); }

  /* the fold: the whole petition folds into thirds as it files */
  .pn-panel.pn-folding { transform: perspective(700px) rotateX(-64deg) scaleY(0.34); opacity: 0.55; 
    
    transform-origin: top center;
  }

  .pn-body { margin-top: 6px; }
  .pn-grounds { min-height: 120px; }

  /* the signature line */
  .pn-signrow {
    display: flex; align-items: flex-end; gap: 16px; margin-top: 16px;
  }
  .pn-mark { flex: 1; height: 60px; }
  .pn-signet {
    flex: none; cursor: pointer; font-family: var(--font-display);
    font-size: 9.5px; letter-spacing: 2px; font-weight: 600;
    padding: 10px 14px; border-radius: 3px;
    color: var(--bz-gold-ink, rgb(var(--pal-e8e8e8)));
    border: 2px solid var(--bz-gold-line-hi, rgb(var(--pal-ffffff) / 0.55));
    background: linear-gradient(180deg, rgb(var(--pal-ffffff) / 0.14), rgb(var(--pal-ffffff) / 0.05));
    box-shadow: 0 3px 0 var(--bz-gold-lo, rgb(var(--pal-6b6b6b)));
    user-select: none; touch-action: none;
    transition: opacity var(--silk-1) var(--silk-out);
  }
  .pn-signet:active { transform: translateY(2px); box-shadow: 0 1px 0 var(--bz-gold-lo, rgb(var(--pal-6b6b6b))); }
  .pn-signet:disabled { cursor: default; }
  .pn-signet.pn-signed { opacity: 0.85; border-color: var(--bz-gold, rgb(var(--pal-f5f5f5))); }
  .pn-hint { margin: 8px 0 0; font-size: 9.5px; letter-spacing: 1.4px; color: var(--dim); }

  .pn-law { font-size: 11.5px; color: var(--dim); line-height: 1.6; }
  .pn-law b { display: block; color: var(--ink); font-size: 10px; letter-spacing: 2px; margin-bottom: 6px; }
  .pn-law p { margin: 0; }

  @media (prefers-reduced-motion: reduce) {
  }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  button:hover:not(:disabled) { filter: brightness(1.09); }
  button:active:not(:disabled) { filter: brightness(.96); }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  textarea:focus-visible { outline: 2px solid var(--acc, #00e5ff); outline-offset: 1px; }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); clip-path: inset(50%); white-space: nowrap; }
</style>
