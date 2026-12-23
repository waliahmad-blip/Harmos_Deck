<script lang="ts">
  import { onDestroy } from "svelte";
  // DropZone → THE NOTARY PRESS (SHA-512 wire conversion)
  // The file lands on the press bed, the plate lowers, and the real
  // 128-hex SHA-512 content hash embosses character by character.
  // The emitted property is still named sha256 because the wire field
  // names content_sha256/payload_sha256 are legacy; the VALUE is SHA-512.
  let { accept = "image/*,application/pdf", hint = "Lay the payment proof on the press: or tap to choose",
        onsealed = (_: { file: File; sha256: string }) => {} }:
    { accept?: string; hint?: string;
      onsealed?: (r: { file: File; sha256: string }) => void } = $props();

  let over = $state(false);
  let hashing = $state(false);
  let done = $state<{ name: string; sha512: string; size: number } | null>(null);
  let err = $state("");
  let fileInput: HTMLInputElement | undefined = $state();
  let reveal = $state(0);
  let copied = $state(false);
  let revealTimer: ReturnType<typeof setInterval> | undefined;
  let copyTimer: ReturnType<typeof setTimeout> | undefined;

  function stopTimers(): void {
    if (revealTimer) clearInterval(revealTimer);
    if (copyTimer) clearTimeout(copyTimer);
  }

  async function seal(file: File): Promise<void> {
    err = ""; done = null; hashing = true; reveal = 0; copied = false;
    stopTimers();
    try {
      const buf = await file.arrayBuffer();
      const digest = await crypto.subtle.digest("SHA-512", buf);
      const sha512 = Array.from(new Uint8Array(digest))
        .map((b) => b.toString(16).padStart(2, "0")).join("");
      done = { name: file.name, sha512, size: file.size };
      onsealed({ file, sha256: sha512 });
      revealTimer = setInterval(() => {
        reveal += 1;
        if (reveal >= 128) {
          if (revealTimer) clearInterval(revealTimer);
          hashing = false;
        }
      }, 8);
    } catch (e) {
      err = e instanceof Error ? e.message : "hashing failed";
      hashing = false;
    }
  }

  async function copyHash(): Promise<void> {
    if (!done) return;
    try {
      await navigator.clipboard.writeText(done.sha512);
      copied = true;
      if (copyTimer) clearTimeout(copyTimer);
      copyTimer = setTimeout(() => (copied = false), 1800);
    } catch {
      err = "clipboard refused";
    }
  }

  function onDrop(e: DragEvent): void {
    e.preventDefault();
    over = false;
    const f = e.dataTransfer?.files?.[0];
    if (f) void seal(f);
  }

  onDestroy(stopTimers);
</script>

<div class="np" class:over class:hashing class:done={!!done}
     role="button" tabindex="0" aria-label="Proof notary press"
     ondragover={(e) => { e.preventDefault(); over = true; }}
     ondragleave={() => (over = false)}
     ondrop={onDrop}
     onclick={() => fileInput?.click()}
     onkeydown={(e) => { if (e.key === "Enter" || e.key === " ") fileInput?.click(); }} title="Drag and drop photos, receipts, or screenshots." data-plain-subtitle="1">
  <input bind:this={fileInput} type="file" {accept} class="np-file"
         onchange={(e) => {
           const f = (e.target as HTMLInputElement).files?.[0];
           if (f) void seal(f);
         }} />

  <div class="np-press" aria-hidden="true">
    <div class="np-plate"></div>
    <div class="np-bed">
      <div class="np-sheet" class:np-sheet-done={!!done}>
        {#if done}
          <span class="np-emboss bz-hash">{done.sha512.slice(0, Math.min(16, reveal))}</span>
        {:else if hashing}
          <span class="np-emboss bz-hash">✳✳✳</span>
        {/if}
      </div>
    </div>
  </div>

  {#if done}
    <div class="np-done">
      <span class="np-name">{done.name} · {(done.size / 1024).toFixed(0)} KB</span>
      <span class="np-algo mono">Local SHA-512 Fingerprint (FIPS 180-4)</span>
      <div class="np-full-hash bz-hash" aria-label="Full SHA-512 content hash">
        {#each done.sha512.split("") as ch, i (i)}
          <span class:lit={i < reveal}>{ch}</span>
        {/each}
      </div>
      <div class="np-actions">
        <button class="np-copy mono" type="button" onclick={(e) => { e.stopPropagation(); void copyHash(); }}>
          {copied ? "COPIED ✓" : "COPY FULL HASH"}
        </button>
        <span class="np-sealed">{hashing ? "EMBOSSING…" : "EMBOSSED — READY TO SEAL"}</span>
      </div>
    </div>
  {:else}
    <p class="np-hint">{hashing ? "THE PLATE IS DOWN — EMBOSSING…" : hint}</p>
    <p class="np-sub">Your file's SHA-512 fingerprint is generated locally on your device before upload begins.</p>
  {/if}
  {#if err}<p class="np-err">{err}</p>{/if}
</div>


<p class="a11y-status" role="status" aria-live="polite">{#if err}err{/if}</p>
<style>
  .np {
    border: 1.5px dashed var(--line); border-radius: 12px;
    padding: 24px 18px; text-align: center; cursor: pointer;
    transition: border-color var(--silk-1, 160ms) var(--silk-out, ease-out),
                background var(--silk-1, 160ms) var(--silk-out, ease-out);
    display: flex; flex-direction: column; align-items: center; gap: 12px;
  }
  .np:hover, .np.over {
    border-color: var(--bz-gold-line-hi, rgb(var(--pal-ffffff) / 0.55));
    background: var(--bz-gold-ghost, rgb(var(--pal-ffffff) / 0.035));
  }
  .np.done { border-color: var(--bz-gold-line, rgb(var(--pal-ffffff) / 0.32)); border-style: solid; }
  .np-file { display: none; }
  .np-press { position: relative; width: 150px; height: 74px; }
  .np-plate {
    position: absolute; left: 8px; right: 8px; top: 0; height: 16px;
    border-radius: 3px;
    background: linear-gradient(180deg,
      var(--bz-gold-hi, rgb(var(--pal-ffffff))), var(--bz-gold, rgb(var(--pal-f5f5f5))) 55%, var(--bz-gold-lo, rgb(var(--pal-6b6b6b))));
    box-shadow: 0 2px 8px rgb(var(--pal-000000) / 0.5);
    transform: translateY(0);
    transition: transform var(--silk-2, 320ms) var(--silk-in, ease-in);
  }
  .np.hashing .np-plate { transform: translateY(34px); }
  .np.done .np-plate { transform: translateY(0); transition-timing-function: var(--silk-out, ease-out); }
  .np-bed {
    position: absolute; left: 0; right: 0; bottom: 0; height: 44px;
    border: 1px solid var(--line); border-radius: 4px;
    background: rgb(var(--pal-ffffff) / 0.02);
    display: flex; align-items: center; justify-content: center;
  }
  .np-sheet {
    width: 118px; height: 32px; border-radius: 2px;
    background: rgb(var(--pal-ffffff) / 0.04);
    border: 1px solid rgb(var(--pal-ffffff) / 0.07);
    display: flex; align-items: center; justify-content: center;
    transition: transform var(--silk-2, 320ms) var(--silk-spring, ease),
                border-color var(--silk-2, 320ms) var(--silk-out, ease-out);
  }
  .np-sheet-done {
    transform: translateY(-3px);
    border-color: var(--bz-gold-line, rgb(var(--pal-ffffff) / 0.32));
    box-shadow: 0 3px 10px rgb(var(--pal-000000) / 0.4), inset 0 0 0 1px var(--bz-gold-faint, rgb(var(--pal-ffffff) / 0.07));
  }
  .np-emboss {
    font-size: 9px; letter-spacing: 2px; color: var(--bz-gold-ink, rgb(var(--pal-e8e8e8)));
    text-shadow: 0 1px 0 rgb(var(--pal-000000) / 0.6);
  }
  .np-hint { margin: 0; font-size: 12px; letter-spacing: 1px; color: var(--ink); }
  .np-sub { margin: 0; font-size: 10.5px; color: var(--dim); }
  .np-done { display: flex; flex-direction: column; gap: 8px; align-items: center; width: 100%; }
  .np-name { font-size: 12px; color: var(--ink); }
  .np-algo { font-size: 8px; letter-spacing: 0.18em; color: var(--bz-gold-ink, rgb(var(--pal-e8e8e8))); border: 1px solid var(--bz-gold-line, rgb(var(--pal-ffffff) / 0.32)); padding: 3px 7px; border-radius: 999px; }
  .np-full-hash { display: grid; grid-template-columns: repeat(32, minmax(0, 1fr)); gap: 1px 2px; width: 100%; max-width: 420px; font-size: 9px; line-height: 1.4; }
  .np-full-hash span { color: rgb(var(--pal-ffffff) / 0.18); transition: color 0.15s ease, text-shadow 0.15s ease; }
  .np-full-hash span.lit { color: var(--bz-gold-ink, rgb(var(--pal-e8e8e8))); text-shadow: 0 0 6px rgb(var(--pal-ffffff) / 0.25); }
  .np-actions { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; justify-content: center; }
  .np-copy { font: inherit; font-size: 8px; letter-spacing: 0.16em; color: var(--ink); background: rgb(var(--pal-ffffff) / 0.04); border: 1px solid var(--bz-gold-line, rgb(var(--pal-ffffff) / 0.32)); border-radius: 6px; padding: 6px 9px; cursor: pointer; transition: border-color 0.2s ease, box-shadow 0.2s ease; }
  .np-copy:hover { border-color: var(--bz-gold-line-hi, rgb(var(--pal-ffffff) / 0.55)); box-shadow: 0 0 12px rgb(var(--pal-ffffff) / 0.15); }
  .np-sealed { font-size: 9px; letter-spacing: 2px; color: var(--bz-gold-ink, rgb(var(--pal-e8e8e8))); }
  .np-err { margin: 0; font-size: 11px; color: var(--alert); }
  @media (max-width: 560px) { .np-full-hash { grid-template-columns: repeat(16, minmax(0, 1fr)); } }
  @media (prefers-reduced-motion: reduce) { .np-plate, .np-sheet, .np-full-hash span { transition: none; } }

  button:focus-visible, [role="button"]:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }

  input:focus-visible { outline: 2px solid var(--acc, #00e5ff); outline-offset: 1px; }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); clip-path: inset(50%); white-space: nowrap; }
</style>
