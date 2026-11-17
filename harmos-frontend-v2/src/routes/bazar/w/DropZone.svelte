<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // DropZone → THE NOTARY PRESS (W3 · batch 8 full replacement)
  // ─────────────────────────────────────────────────────────────────────
  // Proof sealing as a letterpress: the file lands on the press bed,
  // the plate LOWERS (--silk-in), and the SHA-256 embosses itself
  // character by character into the face — the same content hash that
  // seals onto the deal chain. Sealed = the proof lifts out wearing
  // the embossed face.
  //
  //   idle     — the open bed, dashed press outline, hint engraved
  //   hashing  — the plate is down; hash characters emboss in sequence
  //   done     — plate rises; the sealed card sits on the bed, hash on
  //
  // The hash is still computed here, on the device — the press is the
  // metaphor, the crypto is real. Emits onsealed({ file, sha256 })
  // upward; the parent owns upload + the proof call. No ring sweep,
  // no spinning hex — the old DropZone motion vocabulary is retired.
  // ═════════════════════════════════════════════════════════════════════
  let { accept = "image/*,application/pdf", hint = "Lay the payment proof on the press — or tap to choose",
        onsealed = (_: { file: File; sha256: string }) => {} }:
    { accept?: string; hint?: string;
      onsealed?: (r: { file: File; sha256: string }) => void } = $props();

  let over = $state(false);
  let hashing = $state(false);
  let done = $state<{ name: string; sha256: string; size: number } | null>(null);
  let err = $state("");
  let fileInput: HTMLInputElement | undefined = $state();

  // emboss reveal: characters of the hash appear one by one while the
  // plate is down (hashing) — capped so long hashes still finish fast.
  const shown = $state({ n: 0 });
  $effect(() => {
    if (!hashing) return;
    shown.n = 0;
    const t = setInterval(() => { shown.n += 1; }, 18);
    return () => clearInterval(t);
  });

  async function seal(file: File): Promise<void> {
    err = ""; done = null; hashing = true; shown.n = 0;
    try {
      const buf = await file.arrayBuffer();
      const digest = await crypto.subtle.digest("SHA-256", buf);
      const sha256 = Array.from(new Uint8Array(digest))
        .map((b) => b.toString(16).padStart(2, "0")).join("");
      done = { name: file.name, sha256, size: file.size };
      onsealed({ file, sha256 });
    } catch (e) {
      err = e instanceof Error ? e.message : "hashing failed";
    } finally {
      hashing = false;
    }
  }

  function onDrop(e: DragEvent): void {
    e.preventDefault();
    over = false;
    const f = e.dataTransfer?.files?.[0];
    if (f) seal(f);
  }
</script>

<div class="np" class:over class:hashing class:done={!!done}
     role="button" tabindex="0" aria-label="Proof notary press"
     ondragover={(e) => { e.preventDefault(); over = true; }}
     ondragleave={() => (over = false)}
     ondrop={onDrop}
     onclick={() => fileInput?.click()}
     onkeydown={(e) => { if (e.key === "Enter" || e.key === " ") fileInput?.click(); }}>
  <input bind:this={fileInput} type="file" {accept} class="np-file"
         onchange={(e) => {
           const f = (e.target as HTMLInputElement).files?.[0];
           if (f) seal(f);
         }} />

  <!-- the press: bed + lowering plate -->
  <div class="np-press" aria-hidden="true">
    <div class="np-plate"></div>
    <div class="np-bed">
      <div class="np-sheet" class:np-sheet-done={!!done}>
        {#if done}
          <span class="np-emboss bz-hash">{done.sha256.slice(0, 16)}</span>
        {:else if hashing}
          <span class="np-emboss bz-hash">{"✳".repeat(Math.min(16, shown.n))}</span>
        {/if}
      </div>
    </div>
  </div>

  {#if done}
    <div class="np-done">
      <span class="np-name">{done.name} · {(done.size / 1024).toFixed(0)} KB</span>
      <span class="np-hash bz-hash">sha256 {done.sha256.slice(0, 16)}…{done.sha256.slice(-8)}</span>
      <span class="np-sealed">EMBOSSED — READY TO SEAL</span>
    </div>
  {:else}
    <p class="np-hint">{hashing ? "THE PLATE IS DOWN — EMBOSSING…" : hint}</p>
    <p class="np-sub">The hash is computed here, on your device — the file itself uploads next.</p>
  {/if}
  {#if err}<p class="np-err">{err}</p>{/if}
</div>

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

  /* ── the press mechanism ──────────────────────────────────────────── */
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
  .np.hashing .np-plate { transform: translateY(34px); }      /* the plate lowers onto the sheet */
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
    transform: translateY(-3px);                 /* the sealed proof lifts out */
    border-color: var(--bz-gold-line, rgb(var(--pal-ffffff) / 0.32));
    box-shadow: 0 3px 10px rgb(var(--pal-000000) / 0.4), inset 0 0 0 1px var(--bz-gold-faint, rgb(var(--pal-ffffff) / 0.07));
  }
  .np-emboss {
    font-size: 9px; letter-spacing: 2px; color: var(--bz-gold-ink, rgb(var(--pal-e8e8e8)));
    text-shadow: 0 1px 0 rgb(var(--pal-000000) / 0.6);   /* incised, not glowing */
  }

  .np-hint { margin: 0; font-size: 12px; letter-spacing: 1px; color: var(--ink); }
  .np-sub { margin: 0; font-size: 10.5px; color: var(--dim); }
  .np-done { display: flex; flex-direction: column; gap: 4px; align-items: center; }
  .np-name { font-size: 12px; color: var(--ink); }
  .np-hash { font-size: 10px; }
  .np-sealed { font-size: 9px; letter-spacing: 2px; color: var(--bz-gold-ink, rgb(var(--pal-e8e8e8))); }
  .np-err { margin: 0; font-size: 11px; color: var(--alert); }

  @media (prefers-reduced-motion: reduce) {
    .np-plate, .np-sheet { transition: none; }
  }
</style>
