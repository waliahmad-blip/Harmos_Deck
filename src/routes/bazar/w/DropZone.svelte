<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // DropZone — proof sealing with a live hash ring (anim 4/5)
  // Drag a payment proof (or tap to pick). The ring sweeps as the
  // content SHA-256 is computed locally — the hash that will seal onto
  // the deal chain. Emits onsealed({ file, sha256 }) upward; the parent
  // owns the upload + proof call. Never fetches anything itself.
  // ═════════════════════════════════════════════════════════════════════
  let { accept = "image/*,application/pdf", hint = "Drop the payment proof here — or tap to choose",
        onsealed = (_: { file: File; sha256: string }) => {} }:
    { accept?: string; hint?: string;
      onsealed?: (r: { file: File; sha256: string }) => void } = $props();

  let over = $state(false);
  let hashing = $state(false);
  let done = $state<{ name: string; sha256: string; size: number } | null>(null);
  let err = $state("");
  let fileInput: HTMLInputElement | undefined = $state();

  async function seal(file: File): Promise<void> {
    err = ""; done = null; hashing = true;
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

<div class="dz" class:over class:hashing class:done={!!done}
     role="button" tabindex="0" aria-label="Proof dropzone"
     ondragover={(e) => { e.preventDefault(); over = true; }}
     ondragleave={() => (over = false)}
     ondrop={onDrop}
     onclick={() => fileInput?.click()}
     onkeydown={(e) => { if (e.key === "Enter" || e.key === " ") fileInput?.click(); }}>
  <input bind:this={fileInput} type="file" {accept} class="dz-file"
         onchange={(e) => {
           const f = (e.target as HTMLInputElement).files?.[0];
           if (f) seal(f);
         }} />
  <svg viewBox="0 0 96 96" width="46" height="46" aria-hidden="true" class="dz-ring-svg">
    <circle cx="48" cy="48" r="34" fill="none" stroke="var(--line)" stroke-width="3"/>
    <circle cx="48" cy="48" r="34" fill="none" stroke-width="3"
            class="dz-sweep" stroke={done ? "var(--seal)" : "var(--harmos)"} />
    <polygon points="48,36 60,43 60,57 48,64 36,57 36,43" fill="none"
             stroke={done ? "var(--seal)" : "var(--dim)"} stroke-width="2.5"/>
  </svg>
  {#if done}
    <div class="dz-done">
      <span class="dz-name">{done.name} · {(done.size / 1024).toFixed(0)} KB</span>
      <span class="dz-hash bz-hash">sha256 {done.sha256.slice(0, 16)}…{done.sha256.slice(-8)}</span>
      <span class="dz-sealed">CONTENT HASHED — READY TO SEAL</span>
    </div>
  {:else}
    <p class="dz-hint">{hashing ? "HASHING CONTENT…" : hint}</p>
    <p class="dz-sub">The hash is computed here, on your device — the file itself uploads next.</p>
  {/if}
  {#if err}<p class="dz-err">{err}</p>{/if}
</div>

<style>
  .dz {
    border: 1.5px dashed var(--line); border-radius: 12px;
    padding: 26px 18px; text-align: center; cursor: pointer;
    transition: border-color 0.2s, background 0.2s;
    display: flex; flex-direction: column; align-items: center; gap: 10px;
  }
  .dz:hover, .dz.over { border-color: rgba(0, 229, 255, 0.55); background: rgba(0, 229, 255, 0.04); }
  .dz.done { border-color: rgba(74, 239, 247, 0.45); border-style: solid; }
  .dz-file { display: none; }
  .dz-ring-svg { flex: none; }
  .dz-sweep {
    stroke-dasharray: 214; stroke-dashoffset: 214;
    transition: stroke-dashoffset 0.9s cubic-bezier(0.22, 1, 0.36, 1);
  }
  .dz.hashing .dz-sweep { animation: dz-spin 1s linear infinite; stroke-dashoffset: 60; }
  .dz.done .dz-sweep { stroke-dashoffset: 0; animation: none; }
  .dz-hint { margin: 0; font-size: 12px; letter-spacing: 1px; color: var(--ink); }
  .dz-sub { margin: 0; font-size: 10.5px; color: var(--dim); }
  .dz-done { display: flex; flex-direction: column; gap: 4px; align-items: center; }
  .dz-name { font-size: 12px; color: var(--ink); }
  .dz-hash { font-size: 10px; }
  .dz-sealed { font-size: 9px; letter-spacing: 2px; color: var(--seal); }
  .dz-err { margin: 0; font-size: 11px; color: var(--alert); }
  @keyframes dz-spin { to { transform: rotate(360deg); } }
  .dz.hashing .dz-ring-svg { animation: dz-spin 1.4s linear infinite; transform-origin: 50% 50%; }
  @media (prefers-reduced-motion: reduce) {
    .dz.hashing .dz-ring-svg, .dz.hashing .dz-sweep { animation: none; }
  }
</style>
