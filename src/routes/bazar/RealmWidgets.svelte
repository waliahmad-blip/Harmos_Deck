<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // RealmWidgets — embed badges (23/26 · #/bazar/realm/:slug/widgets)
  // Mint a badge key, carry the realm's sealed trust onto any website.
  // The badge payload is public by design (GET /v1/bazar/w/:key) — this
  // page mints, previews the payload, and hands over the snippet.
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
      <h2 class="bz-title">EMBED BADGES</h2>
      <p class="bz-sub">Carry <b style="color:#f5c66b">{slug}</b>'s sealed trust onto
        any site. The badge reads a public payload — sealed numbers, nothing else.</p>
    </div>
    <button class="bz-btn ghost" data-nav onclick={() => go(`/bazar/realm/${slug}/console`)}>THE CONSOLE</button>
  </div>

  <label class="bz-label" for="rw-label">BADGE LABEL — WHICH SURFACE THIS IS FOR</label>
  <input id="rw-label" class="bz-input" maxlength="60"
         placeholder="Storefront footer · docs site · marketplace profile" bind:value={label} />
  <button class="bz-btn bz-mt" onclick={mint} disabled={busy}>
    {busy ? "MINTING…" : "MINT A BADGE KEY"}
  </button>
  {#if err}<div class="bz-err">{err}</div>{/if}

  {#if minted}
    <div class="bz-ok">KEY MINTED — <span class="bz-hash">{embedKey}</span></div>

    <span class="bz-label">THE SNIPPET</span>
    <pre class="rw-snippet">{snippet}</pre>
    <div class="bz-row">
      <button class="bz-btn cyan" onclick={copySnippet}>{copied ? "COPIED" : "COPY THE SNIPPET"}</button>
      {#if minted.created_at}<span class="bz-dim" style="font-size:10px">minted {fmtTs(minted.created_at)}</span>{/if}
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

<style>
  .rw-snippet {
    background: rgba(0, 0, 0, 0.35); border: 1px solid var(--line);
    border-radius: 8px; padding: 12px; font-size: 10.5px; color: var(--harmos);
    overflow-x: auto; white-space: pre-wrap; word-break: break-all;
    font-family: ui-monospace, monospace;
  }
</style>
