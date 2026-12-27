<script lang="ts">
  import ProvChip from "../../components/ProvChip.svelte";
  // ═════════════════════════════════════════════════════════════════════
  // FoundRealm - 6.1A "The Charter Table" (17/26 · #/bazar/found)
  // Founding a realm is drafting a charter at the long table: each field
  // is an article of the charter, the slug engraves itself onto the
  // address plate as you type, and founding signs the genesis act with
  // a stroke that draws itself across the signature line.
  // Motifs unique to this screen: charter articles, engraved address
  // plate, self-drawing signature stroke. No arch, no seal ring, no
  // wax - a signature, not a stamp.
  // ═════════════════════════════════════════════════════════════════════
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bzToken, errLine } from "../../lib/bazar.svelte";

  let name = $state("");
  let slug = $state("");
  let slugTouched = false;
  let tagline = $state("");
  let feePct = $state("2.5");
  let busy = $state(false);
  let err = $state("");

  const slugOk = $derived(/^[a-z0-9][a-z0-9-]{1,40}$/.test(slug));

  function onName(): void {
    if (slugTouched) return;
    slug = name.toLowerCase().replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "").slice(0, 40);
  }

  async function found(): Promise<void> {
    const t = bzToken();
    if (!t) { go("/bazar/enter"); return; }
    busy = true; err = "";
    try {
      const res = await gateway.bazar.realmFound(t, {
        name: name.trim(), slug: slug.trim(),
        tagline: tagline.trim() || undefined,
        fee_pct: Number(feePct) || undefined,
      });
      go(`/bazar/realm/${res.slug ?? slug}/console`);
    } catch (e) {
      err = errLine(e);
    } finally {
      busy = false;
    }
  }
</script>

<section class="bz-panel ct-panel">
  <div class="ct-charter">
    <span class="ct-doccap">CHARTER OF FOUNDING · GENESIS ACT <ProvChip source={err ? "mock" : undefined} /></span>
    <h2 class="bz-title">FOUND A REALM</h2>
<p class="harmos-plain-sub" data-plain-subtitle="1">Start a trusted trading circle in Notary with your own rules.</p>

    <p class="bz-sub">Your storefront, your rules, your tithe - inside Harmos law.
      The genesis act seals onto the ledger the moment you found it. Empty form creates nothing.</p>

    <div class="ct-article" style="--i:0">
      <span class="ct-artnum">ARTICLE I</span>
      <label class="bz-label" for="ct-name">THE REALM'S NAME</label>
      <input id="ct-name" class="bz-input" maxlength="60"
             placeholder="Lahore Refurbished Tech" bind:value={name} oninput={onName} />
    </div>

    <div class="ct-article" style="--i:1">
      <span class="ct-artnum">ARTICLE II</span>
      <label class="bz-label" for="ct-slug">THE ADDRESS - ENGRAVED AS YOU TYPE</label>
      <input id="ct-slug" class="bz-input" maxlength="40"
             placeholder="lahore-refurb-tech" bind:value={slug}
             oninput={() => (slugTouched = true)} />
      <div class="ct-plate" class:ct-plate-ok={slugOk}>
        <span class="ct-plate-pre">harmos.ai/#/bazar/realm/</span><b>{slug || "…"}</b>
        {#if slug && !slugOk}<span class="ct-plate-bad">NOT A VALID ADDRESS</span>{/if}
      </div>
    </div>

    <div class="ct-article" style="--i:2">
      <span class="ct-artnum">ARTICLE III</span>
      <label class="bz-label" for="ct-tag">THE TAGLINE</label>
      <input id="ct-tag" class="bz-input" maxlength="120"
             placeholder="Every laptop inspected, every deal sealed." bind:value={tagline} />
    </div>

    <div class="ct-article" style="--i:3">
      <span class="ct-artnum">ARTICLE IV</span>
      <label class="bz-label" for="ct-fee">THE TITHE - % PER SEALED DEAL</label>
      <input id="ct-fee" class="bz-input" type="number" min="0" max="20" step="0.1" bind:value={feePct} />
      <p class="ct-note">The tithe arms by covenant later (Realm Studio → Fees) - arming
        is a sealed act, and the covenant is public on your realm page.</p>
    </div>

    <!-- the signature line: the stroke draws itself while the act seals -->
    <div class="ct-signline">
      <svg class="ct-sign" viewBox="0 0 220 40" aria-hidden="true">
        <path class="ct-stroke" class:ct-stroke-go={busy}
              d="M 8 30 C 30 8, 44 34, 62 20 S 96 6, 116 24 S 160 32, 176 14 L 212 22"
              fill="none" />
        <line class="ct-rule" x1="4" y1="36" x2="216" y2="36" />
      </svg>
      <div class="bz-row" style="margin-top:4px">
        <button class="bz-btn" onclick={found} disabled={!slugOk || !name.trim() || busy}>
          {busy ? "SEALING THE GENESIS ACT…" : "SIGN & FOUND THE REALM"}
        </button>
        <button class="bz-btn ghost" data-nav onclick={() => go("/bazar/me")}>BACK TO MY PASSPORT</button>
      </div>
      {#if err}<div class="bz-err">{err}</div>{/if}
    </div>
  </div>
</section>

<section class="bz-panel bz-mt ct-panel">
  <h3 class="bz-title" style="font-size:12px">WHAT A REALM OWNER CAN - AND CANNOT</h3>
  <div class="bz-grid two bz-mt">
    <div class="ct-law"><b>CAN</b><p>Set rules and branding. Arm a tithe covenant. Moderate the roster - remove, reinstate, appoint moderators, pin verify notes. Watch the dispute monitor. Mint embed badges.</p></div>
    <div class="ct-law ct-law-never"><b>CANNOT - NOBODY CAN</b><p>Move a Verdict. Delete a deal. Reverse a ruling. Touch escrowed proofs. Moderation controls access; the chain controls truth. That line is the product.</p></div>
  </div>
</section>


<p class="a11y-status" role="status" aria-live="polite">{#if err}err{/if}</p>
<style>
  .ct-panel { max-width: 620px; margin-left: auto; margin-right: auto; }

  /* ── the charter document ────────────────────────────────────────── */
  .ct-charter {
    border-left: 2px solid var(--bz-gold-line);
    padding-left: 18px;
  }
  .ct-doccap {
    display: inline-block; font-size: 8px; letter-spacing: 2.6px;
    color: var(--bz-gold-lo); border: 1px solid var(--bz-gold-faint);
    border-radius: 4px; padding: 4px 8px; margin-bottom: 10px;
  }
  .ct-article { opacity: 1; transform: translateY(0); 
    position: relative; margin-top: 18px;
    
    
  }
  .ct-artnum {
    display: block; font-size: 7.5px; letter-spacing: 3px;
    color: var(--bz-gold-lo); margin-bottom: 2px;
  }
  .ct-note { font-size: 10.5px; color: var(--dim); line-height: 1.6; margin: 6px 0 0; }

  /* ── the engraved address plate ──────────────────────────────────── */
  .ct-plate {
    margin-top: 8px; display: flex; align-items: baseline; gap: 0;
    flex-wrap: wrap;
    border: 1px solid var(--line); border-radius: 6px;
    background: linear-gradient(180deg, rgb(var(--pal-ffffff) / 0.03), rgb(var(--pal-ffffff) / 0.008));
    box-shadow: inset 0 1px 0 rgb(var(--pal-ffffff) / 0.05), inset 0 -2px 4px rgb(var(--pal-000000) / 0.5);
    padding: 9px 12px; font-family: var(--font-mono);
    font-size: 11px; color: var(--dim);
    transition: border-color var(--silk-2) var(--silk-out),
                box-shadow var(--silk-2) var(--silk-out);
  }
  .ct-plate b { color: var(--bz-gold-ink); letter-spacing: 0.5px; }
  .ct-plate-ok {
    border-color: var(--bz-gold-line);
    box-shadow: inset 0 1px 0 rgb(var(--pal-ffffff) / 0.05), inset 0 -2px 4px rgb(var(--pal-000000) / 0.5),
                0 0 14px rgb(var(--pal-ffffff) / 0.12);
  }
  .ct-plate-bad {
    margin-left: auto; font-size: 8px; letter-spacing: 1.6px;
    color: var(--alert); font-weight: 600;
  }

  /* ── the signature line ──────────────────────────────────────────── */
  .ct-signline { margin-top: 22px; }
  .ct-sign { display: block; width: 220px; height: 40px; }
  .ct-rule { stroke: var(--bz-gold-faint); stroke-width: 1; }
  .ct-stroke {
    stroke: var(--bz-gold-ink); stroke-width: 1.8; stroke-linecap: round;
    stroke-dasharray: 300; stroke-dashoffset: 300;
  }

  /* ── the covenant columns ────────────────────────────────────────── */
  .ct-law { font-size: 11.5px; color: var(--dim); line-height: 1.7; }
  .ct-law b { display: block; color: var(--ink); font-size: 10px; letter-spacing: 2px; margin-bottom: 6px; }
  .ct-law-never b { color: var(--alert); }
  .ct-law p { margin: 0; }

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

  input:focus-visible { outline: 2px solid var(--acc, #00e5ff); outline-offset: 1px; }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); clip-path: inset(50%); white-space: nowrap; }
</style>
