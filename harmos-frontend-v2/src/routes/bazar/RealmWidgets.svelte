<script lang="ts">
  import ProvChip from "../../components/ProvChip.svelte";
  // ═════════════════════════════════════════════════════════════════════
  // RealmWidgets — 6.6A "The Medal Mint" (23/26 · #/bazar/realm/:slug/widgets)
  // Mint a badge key, carry the realm's sealed trust onto any website.
  // The mint strikes a blank into a medal: the key is its face, the
  // snippet its ribbon. The badge payload is public by design
  // (GET /v1/bazar/w/:key) — this page mints, previews the payload,
  // and hands over the snippet.
  // Motifs unique to this screen: the mint press stroke, the milled
  // medal edge, the ribbon. Not the brass embosser (W6) — that grades
  // a Verdict; this strikes a badge.
  // ═════════════════════════════════════════════════════════════════════
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bzToken, fmtTs, errLine } from "../../lib/bazar.svelte";

  let { slug }: { slug: string } = $props();

  let label = $state("");
  let busy = $state(false);
  let err = $state("");
  let minted = $state<Record<string, any> | null>(null);
  let preview = $state<Record<string, any> | null>(null);
  let copied = $state(false);

  const embedKey = $derived(minted?.embed_key ?? minted?.key ?? "");
  const snippet = $derived(embedKey
    ? `<script src="https://harmos.ai/embed/badge.js" data-harmos-realm="${embedKey}" async><\/script>`
    : "");

  async function mint(): Promise<void> {
    const t = bzToken();
    if (!t) { go("/bazar/enter"); return; }
    busy = true; err = ""; minted = null; preview = null;
    try {
      minted = await gateway.bazar.realmMintWidget(t, slug,
        label.trim() ? { label: label.trim() } : {});
      if (embedKeySoon()) {
        preview = await gateway.bazar.badgePayload(embedKeySoon());
      }
    } catch (e) {
      err = errLine(e);
    } finally {
      busy = false;
    }
  }

  function embedKeySoon(): string {
    return minted?.embed_key ?? minted?.key ?? "";
  }

  async function copySnippet(): Promise<void> {
    try {
      await navigator.clipboard.writeText(snippet);
      copied = true;
      setTimeout(() => (copied = false), 1800);
    } catch { copied = false; }
  }
</script>

<section class="bz-panel">
  <div class="bz-spread">
    <div>
      <h2 class="bz-title">THE MEDAL MINT <ProvChip source={err ? "mock" : undefined} /></h2>
<p class="harmos-plain-sub" data-plain-subtitle="1">Quick stats and live status cards for this community.</p>

      <p class="bz-sub">Carry <b class="bz-gold-text">{slug}</b>'s sealed trust onto
        any site. The badge reads a public payload — sealed numbers, nothing else.</p>
    </div>
    <button class="bz-btn ghost" data-nav onclick={() => go(`/bazar/realm/${slug}/console`)}>THE CONSOLE</button>
  </div>

  <!-- the press: blank in, medal out -->
  <div class="mm-press" class:mm-pressing={busy}>
    <span class="mm-ram" aria-hidden="true"></span>
    {#if minted && embedKey}
      <div class="mm-medal" aria-hidden="true">
        <span class="mm-medal-face">⌘</span>
      </div>
    {:else}
      <div class="mm-blank" aria-hidden="true"></div>
    {/if}
    <span class="mm-anvil" aria-hidden="true"></span>
  </div>

  <label class="bz-label" for="mm-label">BADGE LABEL — WHICH SURFACE THIS IS FOR</label>
  <input id="mm-label" class="bz-input" maxlength="60"
         placeholder="Storefront footer · docs site · marketplace profile" bind:value={label} />
  <button class="bz-btn bz-mt" onclick={mint} disabled={busy}>
    {busy ? "STRIKING…" : "STRIKE A BADGE KEY"}
  </button>
  {#if err}<div class="bz-err">{err}</div>{/if}

  {#if minted}
    <div class="bz-ok">KEY STRUCK — <span class="bz-hash">{embedKey}</span></div>

    <!-- the medal's ribbon: the snippet it carries -->
    <span class="bz-label">THE RIBBON — YOUR SNIPPET</span>
    <div class="mm-ribbon">
      <pre class="mm-snippet">{snippet}</pre>
    </div>
    <div class="bz-row">
      <button class="bz-btn cyan" onclick={copySnippet}>{copied ? "COPIED" : "COPY THE SNIPPET"}</button>
      {#if minted.created_at}<span class="bz-dim" style="font-size:10px">struck {fmtTs(minted.created_at)}</span>{/if}
    </div>

    {#if preview}
      <span class="bz-label">WHAT THE BADGE SAYS — THE PUBLIC PAYLOAD, LIVE</span>
      <dl class="bz-mt">
        {#each Object.entries(preview) as [k, v] (k)}
          <div class="bz-kv"><dt>{k.toUpperCase().replace(/_/g, " ")}</dt>
            <dd>{typeof v === "object" ? JSON.stringify(v) : String(v)}</dd></div>
        {/each}
      </dl>
    {/if}
  {/if}
</section>

<section class="bz-panel bz-mt">
  <h3 class="bz-title" style="font-size:12px">WHY A BADGE IS SAFE TO SHOW</h3>
  <p class="bz-sub" style="margin-bottom:0">The payload carries sealed numbers —
    deal counts, dispute record, the tithe covenant — and nothing that identifies
    a person. Anyone can read it; nobody can forge it, because it is the ledger
    answering, not an image you made.</p>
</section>


<p class="a11y-status" role="status" aria-live="polite">{#if err}err{/if}</p>
<style>
  /* ── the mint press ──────────────────────────────────────────────── */
  .mm-press {
    position: relative; height: 150px; margin: 16px 0 20px;
    display: grid; place-items: center;
    border: 1px solid var(--line); border-radius: 10px;
    background:
      linear-gradient(180deg, rgb(var(--pal-ffffff) / 0.02), rgb(var(--pal-ffffff) / 0.005));
    overflow: hidden;
  }
  .mm-ram {
    position: absolute; top: 0; left: 50%; transform: translateX(-50%);
    width: 54px; height: 34px;
    background: linear-gradient(180deg, var(--bz-gold-lo), rgb(var(--pal-020406) / 0.9));
    border: 1px solid var(--bz-gold-faint); border-top: none;
    border-radius: 0 0 6px 6px;
  }
  .mm-anvil {
    position: absolute; bottom: 0; left: 50%; transform: translateX(-50%);
    width: 90px; height: 12px;
    background: rgb(var(--pal-ffffff) / 0.05);
    border: 1px solid var(--line); border-bottom: none;
    border-radius: 6px 6px 0 0;
  }
  .mm-blank {
    width: 56px; height: 56px; border-radius: 50%;
    background: radial-gradient(circle at 34% 30%, rgb(var(--pal-ffffff) / 0.14), rgb(var(--pal-ffffff) / 0.03));
    border: 1px solid var(--line);
  }
  .mm-medal { transform: scale(1);    opacity: 1; 
    width: 72px; height: 72px; border-radius: 50%;
    display: grid; place-items: center;
    background:
      radial-gradient(circle at 32% 28%, var(--bz-gold-hi), var(--bz-gold) 45%, var(--bz-gold-lo) 90%);
    border: 3px dashed rgb(var(--pal-020406) / 0.45);   /* the milled edge */
    outline: 2px solid var(--bz-gold-line); outline-offset: 2px;
    box-shadow: var(--bz-shadow-gold-hi);
    
  }
  .mm-medal-face {
    font-size: 22px; font-weight: 700; color: rgb(var(--pal-020406) / 0.75);
    text-shadow: 0 1px 0 rgb(var(--pal-ffd977) / 0.6);
  }

  /* ── the ribbon ──────────────────────────────────────────────────── */
  .mm-ribbon {
    border-left: 3px solid var(--bz-gold-line);
    border-radius: 0 8px 8px 0; overflow: hidden;
  }
  .mm-snippet {
    margin: 0; background: rgb(var(--pal-000000) / 0.35);
    border: 1px solid var(--line); border-left: none;
    border-radius: 0 8px 8px 0; padding: 12px;
    font-size: 10.5px; color: var(--harmos);
    overflow-x: auto; white-space: pre-wrap; word-break: break-all;
    font-family: var(--font-mono);
  }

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

  /* A scroll container announces itself: thin themed rail, not a system bar. */
  .mm-snippet {
    scrollbar-width: thin;
    scrollbar-color: color-mix(in oklch, var(--ink) 24%, transparent) transparent;
  }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); clip-path: inset(50%); white-space: nowrap; }
</style>
