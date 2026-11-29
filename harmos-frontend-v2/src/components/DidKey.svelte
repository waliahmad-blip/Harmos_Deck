<script lang="ts">
  import { akpJwk, isMldsaPublicKeyHex, type AkpJwk } from "../lib/mldsaKey.js";

  interface Props {
    jwk?: { kty: string; alg: string; pub: string } | null;
    publicKeyHex?: string;
  }
  let { jwk = null, publicKeyHex = "" }: Props = $props();

  const resolved = $derived.by((): AkpJwk | null => {
    if (jwk && jwk.kty === "AKP" && jwk.alg === "ML-DSA-87" && typeof jwk.pub === "string" && jwk.pub) {
      return { kty: "AKP", alg: "ML-DSA-87", pub: jwk.pub };
    }
    if (isMldsaPublicKeyHex(publicKeyHex)) {
      try { return akpJwk(publicKeyHex); } catch { return null; }
    }
    return null;
  });

  let copied = $state(false);
  async function copyPub(): Promise<void> {
    if (!resolved) return;
    try { await navigator.clipboard.writeText(resolved.pub); copied = true; setTimeout(() => (copied = false), 1600); } catch { copied = false; }
  }
</script>

{#if resolved}
  <div class="did-key">
    <span class="dk-label mono">Verified Identity Key (DID) · ML-DSA-87 / FIPS 204</span>
    <div class="dk-jwk mono">
      <span>kty: {resolved.kty}</span>
      <span>alg: {resolved.alg}</span>
      <span class="dk-pub" title={resolved.pub}>pub: {resolved.pub.slice(0, 24)}…</span>
      <button class="dk-copy" type="button" onclick={copyPub}>{copied ? "COPIED ✓" : "COPY pub"}</button>
    </div>
  </div>
{:else}
  <div class="did-key none mono">NO VERIFIED IDENTITY KEY REGISTERED</div>
{/if}


<p class="a11y-status" role="status" aria-live="polite">{#if copied}Identifier copied.{/if}</p>
<style>
  .did-key { display: grid; gap: 6px; border: 1px solid var(--line-strong); border-radius: 8px; padding: 8px 10px; background: var(--bg-card); }
  .dk-label { font-size: 8px; letter-spacing: 0.16em; color: var(--proof); }
  .dk-jwk { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; font-size: 8px; color: var(--ink-dim); }
  .dk-pub { color: var(--ink); }
  .dk-copy { font: inherit; font-size: 7px; letter-spacing: 0.12em; color: var(--proof); background: transparent; border: 1px solid var(--proof); border-radius: 5px; padding: 3px 6px; cursor: pointer; }
  .did-key.none { color: var(--amber); border-color: var(--amber); border-style: dashed; font-size: 8px; letter-spacing: 0.14em; }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  button:hover:not(:disabled) { filter: brightness(1.09); }
  button:active:not(:disabled) { filter: brightness(.96); }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
