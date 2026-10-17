<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // FoundRealm — your own law (17/26 · #/bazar/found)
  // A realm is a sovereign storefront: your rules, your branding, your
  // tithe — and the court holding the line over all of it. Founding
  // seals the genesis act of the realm onto the ledger.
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

<section class="bz-panel fr-panel">
  <h2 class="bz-title">FOUND A REALM</h2>
  <p class="bz-sub">Your storefront, your rules, your tithe — inside Harmos law.
    The genesis act seals onto the ledger the moment you found it.</p>

  <label class="bz-label" for="fr-name">REALM NAME</label>
  <input id="fr-name" class="bz-input" maxlength="60"
         placeholder="Lahore Refurbished Tech" bind:value={name} oninput={onName} />

  <label class="bz-label" for="fr-slug">THE SLUG — YOUR ADDRESS ON THE FLOOR</label>
  <input id="fr-slug" class="bz-input" maxlength="40"
         placeholder="lahore-refurb-tech" bind:value={slug}
         oninput={() => (slugTouched = true)} />
  <p class="fr-addr">harmos.ai/#/bazar/realm/<b>{slug || "…"}</b></p>

  <label class="bz-label" for="fr-tag">TAGLINE</label>
  <input id="fr-tag" class="bz-input" maxlength="120"
         placeholder="Every laptop inspected, every deal sealed." bind:value={tagline} />

  <label class="bz-label" for="fr-fee">REALM TITHE — % PER SEALED DEAL</label>
  <input id="fr-fee" class="bz-input" type="number" min="0" max="20" step="0.1" bind:value={feePct} />
  <p class="fr-note">The tithe arms by covenant later (Realm Studio → Fees) — arming
    is a sealed act, and the covenant is public on your realm page.</p>

  <div class="bz-row bz-mt">
    <button class="bz-btn" onclick={found} disabled={!slugOk || !name.trim() || busy}>
      {busy ? "SEALING THE GENESIS ACT…" : "FOUND THE REALM"}
    </button>
    <button class="bz-btn ghost" data-nav onclick={() => go("/bazar/me")}>BACK TO MY PASSPORT</button>
  </div>
  {#if err}<div class="bz-err">{err}</div>{/if}
</section>

<section class="bz-panel bz-mt fr-panel">
  <h3 class="bz-title" style="font-size:12px">WHAT A REALM OWNER CAN — AND CANNOT</h3>
  <div class="bz-grid two bz-mt">
    <div class="fr-law"><b>CAN</b><p>Set rules and branding. Arm a tithe covenant. Moderate the roster — remove, reinstate, appoint moderators, pin verify notes. Watch the dispute monitor. Mint embed badges.</p></div>
    <div class="fr-law"><b>CANNOT — NOBODY CAN</b><p>Move a Verdict. Delete a deal. Reverse a ruling. Touch escrowed proofs. Moderation controls access; the chain controls truth. That line is the product.</p></div>
  </div>
</section>

<style>
  .fr-panel { max-width: 620px; margin-left: auto; margin-right: auto; }
  .fr-addr { font-size: 10.5px; color: var(--dim); margin: 6px 0 0; }
  .fr-addr b { color: #f5c66b; }
  .fr-note { font-size: 10.5px; color: var(--dim); line-height: 1.6; margin: 6px 0 0; }
  .fr-law { font-size: 11.5px; color: var(--dim); line-height: 1.7; }
  .fr-law b { display: block; color: var(--ink); font-size: 10px; letter-spacing: 2px; margin-bottom: 6px; }
  .fr-law p { margin: 0; }
</style>
