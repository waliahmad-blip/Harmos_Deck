<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // RealmStudio — rules, branding, the tithe covenant (21/26)
  // #/bazar/realm/:slug/studio — the owner's editor. Rules and branding
  // re-seal on save; the tithe covenant ARMS once, publicly, and the
  // armed covenant is law the realm page shows forever.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bzToken, errLine } from "../../lib/bazar.svelte";
  import ObserverVeil from "./ObserverVeil.svelte";

  let { slug }: { slug: string } = $props();

  let rules = $state("");
  let brandColor = $state("#f59e0b");
  let tagline = $state("");
  let feePct = $state("");
  let armed = $state(false);
  let armConfirm = $state(false);
  let busy = $state("");
  let err = $state("");
  let ok = $state("");
  let loading = $state(true);
  // OBSERVER SEAM (phase 20): no token renders the plane behind the veil
  // instead of bouncing to the phone gate.
  const observer = !bzToken();

  onMount(async () => {
    const t = bzToken();
    if (!t) { loading = false; return; }  // observer: the veil stands in
    try {
      const r = await gateway.bazar.realmPage(slug);
      const d = r.realm ?? r;
      rules = d.rules ?? "";
      tagline = d.tagline ?? "";
      brandColor = d.brand_color ?? "#f59e0b";
      feePct = d.fee_pct != null ? String(d.fee_pct) : "";
      armed = !!d.fee_covenant_armed;
    } catch (e) {
      err = errLine(e);
    } finally {
      loading = false;
    }
  });

  async function saveRules(): Promise<void> {
    const t = bzToken(); if (!t) { go("/bazar/enter"); return; }
    busy = "rules"; err = ""; ok = "";
    try {
      await gateway.bazar.realmRules(t, slug, { rules });
      ok = "RULES RE-SEALED — the realm's law is on the record.";
    } catch (e) { err = errLine(e); } finally { busy = ""; }
  }

  async function saveBranding(): Promise<void> {
    const t = bzToken(); if (!t) { go("/bazar/enter"); return; }
    busy = "brand"; err = ""; ok = "";
    try {
      await gateway.bazar.realmBranding(t, slug,
        { brand_color: brandColor, tagline: tagline.trim() || undefined });
      ok = "BRANDING SEALED.";
    } catch (e) { err = errLine(e); } finally { busy = ""; }
  }

  async function arm(): Promise<void> {
    const t = bzToken(); if (!t) { go("/bazar/enter"); return; }
    busy = "arm"; err = ""; ok = "";
    try {
      await gateway.bazar.realmArmFees(t, slug, { fee_pct: Number(feePct) });
      armed = true; armConfirm = false;
      ok = `COVENANT ARMED — ${feePct}% per sealed deal, public forever.`;
    } catch (e) { err = errLine(e); } finally { busy = ""; }
  }
</script>

<section class="bz-panel">
  <div class="bz-spread">
    <div>
      <h2 class="bz-title">REALM STUDIO</h2>
      <p class="bz-sub">The owner's editor for <b style="color:#f5c66b">{slug}</b> —
        law, face, and tithe.</p>
    </div>
    <button class="bz-btn ghost" data-nav onclick={() => go(`/bazar/realm/${slug}/console`)}>THE CONSOLE</button>
  </div>

  {#if loading}
    <div class="bz-empty">OPENING THE STUDIO…</div>
  {:else if observer}
    <ObserverVeil
      plane="THE REALM STUDIO"
      what="The owner's editor — the realm's law, its face, and the tithe covenant. Rules and branding re-seal on save; the covenant ARMS once, publicly, and stands forever."
      sees={[
        "The rules editor — the law every member of this realm trades under",
        "Branding: the realm's color and tagline, previewed before it seals",
        "The tithe covenant — one-way, public, and never editable once armed",
      ]} />
  {:else}
    {#if err}<div class="bz-err">{err}</div>{/if}
    {#if ok}<div class="bz-ok">{ok}</div>{/if}

    <div class="bz-grid two">
      <div>
        <span class="bz-label">THE REALM'S LAW — RULES EVERY MEMBER TRADES UNDER</span>
        <textarea class="bz-textarea rs-rules" maxlength="4000" bind:value={rules}
                  placeholder="Inspection windows, courier preferences, what gets a member removed…"></textarea>
        <button class="bz-btn bz-mt" onclick={saveRules} disabled={busy === "rules"}>
          {busy === "rules" ? "SEALING…" : "SEAL THE RULES"}
        </button>
      </div>

      <div>
        <span class="bz-label">THE FACE — BRAND COLOR + TAGLINE</span>
        <div class="bz-row">
          <input type="color" class="rs-color" bind:value={brandColor} aria-label="Brand color" />
          <input class="bz-input" maxlength="120" placeholder="Tagline" bind:value={tagline} />
        </div>
        <div class="rs-preview bz-mt" style="--rc:{brandColor}">
          <span class="bz-state-chip" style="color:var(--rc)">{slug.toUpperCase()}</span>
          <span class="rs-tag">{tagline || "Your tagline stands here"}</span>
        </div>
        <button class="bz-btn bz-mt" onclick={saveBranding} disabled={busy === "brand"}>
          {busy === "brand" ? "SEALING…" : "SEAL THE BRANDING"}
        </button>
      </div>
    </div>

    <hr class="bz-hr" />

    <span class="bz-label">THE TITHE COVENANT</span>
    {#if armed}
      <div class="bz-ok" style="margin-top:8px">ARMED — {feePct}% of every sealed deal flows by
        covenant. Public, sealed, and not editable from anywhere.</div>
    {:else if !armConfirm}
      <div class="bz-row" style="margin-top:8px">
        <input class="bz-input rs-fee" type="number" min="0" max="20" step="0.1"
               placeholder="2.5" bind:value={feePct} />
        <button class="bz-btn" onclick={() => (armConfirm = true)}
                disabled={!feePct || Number(feePct) < 0 || Number(feePct) > 20}>
          ARM THE COVENANT
        </button>
      </div>
      <p class="rs-warn">Arming is a one-way sealed act. The covenant shows on your
        public realm page forever.</p>
    {:else}
      <div class="bz-err" style="margin-top:8px">
        ARM <b>{feePct}%</b> PER SEALED DEAL? This seals publicly and does not un-arm.
        <div class="bz-row" style="margin-top:10px">
          <button class="bz-btn danger" onclick={arm} disabled={busy === "arm"}>
            {busy === "arm" ? "ARMING…" : "YES — ARM IT"}
          </button>
          <button class="bz-btn ghost" onclick={() => (armConfirm = false)}>NOT YET</button>
        </div>
      </div>
    {/if}
  {/if}
</section>

<style>
  .rs-rules { min-height: 180px; }
  .rs-color {
    width: 52px; height: 42px; border: 1px solid var(--line); border-radius: 8px;
    background: none; cursor: pointer; padding: 2px; flex: none;
  }
  .rs-preview {
    border: 1px solid var(--line); border-top: 2px solid var(--rc);
    border-radius: 10px; padding: 14px; display: flex; flex-direction: column; gap: 8px;
  }
  .rs-tag { font-size: 12px; color: var(--ink); }
  .rs-fee { width: 120px; flex: none; }
  .rs-warn { font-size: 10.5px; color: var(--amber); margin: 8px 0 0; }
</style>
