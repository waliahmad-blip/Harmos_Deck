<script lang="ts">
  import { pal } from "../../lib/palette.svelte";
  // ═════════════════════════════════════════════════════════════════════
  // RealmStudio — 6.5A "The Engraver's Bench" (21/26 · #/bazar/realm/:slug/studio)
  // The owner's editor as a workbench: the law is engraved letter by
  // letter into the block, branding is enamel chosen from the pot, and
  // the tithe covenant is a die that strikes exactly once — the struck
  // face is law the realm page shows forever.
  // Motifs unique to this screen: engraved block face, enamel pot, the
  // one-way die strike. Not the notary press (W3) — that embosses paper;
  // this cuts metal.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bzToken, errLine } from "../../lib/bazar.svelte";
  import ObserverVeil from "./ObserverVeil.svelte";

  let { slug }: { slug: string } = $props();

  let rules = $state("");
  let brandColor = $state(pal("f59e0b"));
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
      brandColor = d.brand_color ?? pal("f59e0b");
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
      <h2 class="bz-title">THE ENGRAVER'S BENCH</h2>
      <p class="bz-sub">The owner's editor for <b class="bz-gold-text">{slug}</b> —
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
        <span class="bz-label">THE BLOCK — LAW EVERY MEMBER TRADES UNDER</span>
        <div class="eb-block">
          <textarea class="bz-textarea eb-cut" maxlength="4000" bind:value={rules}
                    aria-label="The realm's law"
                    placeholder="Inspection windows, courier preferences, what gets a member removed…"></textarea>
          <span class="eb-burin" class:eb-burin-live={busy === "rules"} aria-hidden="true"></span>
        </div>
        <button class="bz-btn bz-mt" onclick={saveRules} disabled={busy === "rules"}>
          {busy === "rules" ? "CUTTING…" : "CUT THE LAW INTO THE BLOCK"}
        </button>
      </div>

      <div>
        <span class="bz-label">THE ENAMEL — BRAND COLOR + TAGLINE</span>
        <div class="bz-row">
          <span class="eb-pot" style="--rc:{brandColor}">
            <input type="color" class="eb-pot-input" bind:value={brandColor} aria-label="Brand color" />
          </span>
          <input class="bz-input" maxlength="120" placeholder="Tagline" bind:value={tagline} />
        </div>
        <div class="eb-dip bz-mt" style="--rc:{brandColor}">
          <span class="bz-state-chip" style="color:var(--rc)">{slug.toUpperCase()}</span>
          <span class="eb-tag">{tagline || "Your tagline stands here"}</span>
          <span class="eb-dip-edge" aria-hidden="true"></span>
        </div>
        <button class="bz-btn bz-mt" onclick={saveBranding} disabled={busy === "brand"}>
          {busy === "brand" ? "FIRING…" : "FIRE THE ENAMEL"}
        </button>
      </div>
    </div>

    <hr class="bz-hr" />

    <!-- the one-way die -->
    <span class="bz-label">THE TITHE DIE — STRIKES ONCE, NEVER RECUT</span>
    {#if armed}
      <div class="eb-dieface bz-mt" aria-live="polite">
        <span class="eb-dieface-num">{feePct}%</span>
        <span class="eb-dieface-cap">PER SEALED DEAL · ARMED · PUBLIC FOREVER</span>
      </div>
    {:else if !armConfirm}
      <div class="bz-row" style="margin-top:8px">
        <input class="bz-input eb-fee" type="number" min="0" max="20" step="0.1"
               placeholder="2.5" bind:value={feePct} aria-label="Tithe percent" />
        <button class="bz-btn" onclick={() => (armConfirm = true)}
                disabled={!feePct || Number(feePct) < 0 || Number(feePct) > 20}>
          READY THE DIE
        </button>
      </div>
      <p class="eb-warn">Arming is a one-way sealed act. The covenant shows on your
        public realm page forever.</p>
    {:else}
      <div class="eb-anvil" class:eb-striking={busy === "arm"}>
        <div class="bz-err" style="margin:0">
          STRIKE <b>{feePct}%</b> PER SEALED DEAL INTO THE RECORD? It does not un-arm.
        </div>
        <div class="bz-row" style="margin-top:10px">
          <button class="bz-btn danger" onclick={arm} disabled={busy === "arm"}>
            {busy === "arm" ? "STRIKING…" : "STRIKE THE DIE"}
          </button>
          <button class="bz-btn ghost" onclick={() => (armConfirm = false)}>SET IT DOWN</button>
        </div>
      </div>
    {/if}
  {/if}
</section>

<style>
  /* ── the engraving block ─────────────────────────────────────────── */
  .eb-block { position: relative; }
  .eb-cut {
    min-height: 180px;
    background: linear-gradient(180deg, rgb(var(--pal-ffffff) / 0.025), rgb(var(--pal-ffffff) / 0.008));
    box-shadow: inset 0 2px 8px rgb(var(--pal-000000) / 0.55), inset 0 -1px 0 rgb(var(--pal-ffffff) / 0.04);
    border-color: var(--bz-gold-faint);
    text-shadow: 0 1px 0 rgb(var(--pal-000000) / 0.8);
  }
  .eb-cut:focus { border-color: var(--bz-gold-line); }
  .eb-burin {
    position: absolute; right: 10px; bottom: 10px;
    width: 22px; height: 2px; border-radius: 1px;
    background: var(--bz-gold-lo); transform: rotate(-32deg);
    opacity: 0.4; pointer-events: none;
  }
  .eb-burin-live {
    opacity: 1; background: var(--bz-gold);
    animation: eb-cut-move 0.9s var(--silk-in-out) infinite;
  }
  @keyframes eb-cut-move {
    0%, 100% { transform: rotate(-32deg) translateX(0); }
    50%      { transform: rotate(-32deg) translateX(-14px); }
  }

  /* ── the enamel pot + dip preview ────────────────────────────────── */
  .eb-pot {
    position: relative; width: 46px; height: 42px; flex: none;
    border: 1px solid var(--line); border-radius: 6px 6px 10px 10px;
    background:
      radial-gradient(ellipse 70% 45% at 50% 30%, var(--rc), transparent 75%),
      rgb(var(--pal-ffffff) / 0.02);
    overflow: hidden;
  }
  .eb-pot-input {
    position: absolute; inset: 0; width: 100%; height: 100%;
    opacity: 0; cursor: pointer;
  }
  .eb-dip {
    position: relative; overflow: hidden;
    border: 1px solid var(--line);
    border-radius: 10px; padding: 14px; display: flex; flex-direction: column; gap: 8px;
  }
  .eb-dip-edge {
    position: absolute; left: 0; right: 0; bottom: 0; height: 3px;
    background: linear-gradient(90deg, var(--rc), transparent 85%);
    opacity: 0.7;
  }
  .eb-tag { font-size: 12px; color: var(--ink); }

  /* ── the tithe die ───────────────────────────────────────────────── */
  .eb-fee { width: 120px; flex: none; }
  .eb-warn { font-size: 10.5px; color: var(--amber); margin: 8px 0 0; }
  .eb-anvil {
    margin-top: 8px; border: 1px dashed rgb(var(--pal-fb2c36) / 0.4);
    border-radius: 10px; padding: 14px;
  }
  .eb-striking { animation: eb-strike 0.5s var(--silk-in-out) infinite; }
  @keyframes eb-strike {
    0%, 100% { transform: translateY(0); }
    40%      { transform: translateY(3px); }
    60%      { transform: translateY(1px); }
  }
  .eb-dieface {
    display: inline-flex; flex-direction: column; align-items: center; gap: 4px;
    border: 2px solid var(--bz-gold-line); border-radius: 8px;
    background:
      radial-gradient(circle at 30% 25%, rgb(var(--pal-ffffff) / 0.14), transparent 60%),
      rgb(var(--pal-ffffff) / 0.02);
    box-shadow: var(--bz-shadow-gold);
    padding: 18px 30px;
    animation: eb-face-in var(--silk-3) var(--silk-spring) both;
  }
  @keyframes eb-face-in {
    from { transform: scale(1.25); opacity: 0; }
    to   { transform: scale(1);    opacity: 1; }
  }
  .eb-dieface-num {
    font-family: var(--font-mono); font-size: 26px; font-weight: 700;
    color: var(--bz-gold-ink);
  }
  .eb-dieface-cap { font-size: 7.5px; letter-spacing: 2.2px; color: var(--bz-gold-lo); }

  @media (prefers-reduced-motion: reduce) {
    .eb-burin-live, .eb-striking, .eb-dieface { animation: none; }
  }
</style>
