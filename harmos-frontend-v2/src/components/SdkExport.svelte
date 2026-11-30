<script lang="ts">
  import { onDestroy } from "svelte";
  import { gateway } from "../lib/api";

  interface Leaf {
    path: string;
    type: string;
    value: string;
    size: number;
  }

  type Phase = "idle" | "loading" | "ready" | "refused";
  type Sort = "PATH" | "SIZE" | "TYPE";

  let open = $state(false);
  let phase = $state<Phase>("idle");
  let refusal = $state("");
  let payload = $state<unknown>(null);
  let leaves = $state<Leaf[]>([]);
  let fetchedAt = $state(0);
  let query = $state("");
  let typeFilter = $state("ALL");
  let sort = $state<Sort>("PATH");
  let wrap = $state(true);
  let raw = $state(false);
  let expanded = $state<Record<string, boolean>>({});
  let flash = $state("");
  let panelEl = $state<HTMLDivElement | null>(null);
  let flashTimer: ReturnType<typeof setTimeout> | undefined;


  function flatten(v: unknown, base: string, out: Leaf[], depth: number): void {
    if (depth > 10) {
      out.push({ path: base, type: "depth-limit", value: String(v), size: String(v).length });
      return;
    }
    if (Array.isArray(v)) {
      if (v.length === 0) {
        out.push({ path: base || "(root)", type: "array", value: "[]", size: 2 });
        return;
      }
      v.forEach((x, i) => flatten(x, `${base}[${i}]`, out, depth + 1));
      return;
    }
    if (v && typeof v === "object") {
      const rec = v as Record<string, unknown>;
      const keys = Object.keys(rec);
      if (keys.length === 0) {
        out.push({ path: base || "(root)", type: "object", value: "{}", size: 2 });
        return;
      }
      for (const k of keys) flatten(rec[k], base ? `${base}.${k}` : k, out, depth + 1);
      return;
    }
    const s = typeof v === "string" ? v : JSON.stringify(v);
    const text = s ?? "";
    out.push({
      path: base || "(root)",
      type: v === null ? "null" : typeof v,
      value: text,
      size: text.length,
    });
  }

  const shown = $derived(() => {
    const q = query.trim().toLowerCase();
    let out = leaves;
    if (q) out = out.filter((l) => l.path.toLowerCase().includes(q) || l.value.toLowerCase().includes(q));
    if (typeFilter !== "ALL") out = out.filter((l) => l.type === typeFilter);
    if (sort === "PATH") out = [...out].sort((a, b) => a.path.localeCompare(b.path));
    if (sort === "SIZE") out = [...out].sort((a, b) => b.size - a.size);
    if (sort === "TYPE") out = [...out].sort((a, b) => a.type.localeCompare(b.type) || a.path.localeCompare(b.path));
    return out;
  });

  const rows = $derived(shown());

  const types = $derived(() => {
    const s = new Set<string>();
    for (const l of leaves) s.add(l.type);
    return [...s].sort();
  });

  const typeList = $derived(types());

  const rawText = $derived(payload === null ? "" : JSON.stringify(payload, null, 2));

  const totalBytes = $derived(leaves.reduce((n, l) => n + l.size, 0));

  function say(msg: string): void {
    flash = msg;
    if (flashTimer) clearTimeout(flashTimer);
    flashTimer = setTimeout(() => (flash = ""), 2400);
  }

  async function load(): Promise<void> {
    phase = "loading";
    refusal = "";
    try {
      const d = await gateway.studio.exportSdk();
      payload = d;
      const out: Leaf[] = [];
      flatten(d, "", out, 0);
      leaves = out;
      fetchedAt = Date.now();
      phase = "ready";
    } catch (e) {
      payload = null;
      leaves = [];
      phase = "refused";
      refusal = e instanceof Error ? e.message : "The SDK export was refused.";
    }
  }

  function openPanel(): void {
    open = true;
    if (phase === "idle") void load();
  }

  async function copyText(text: string, label: string): Promise<void> {
    try {
      await navigator.clipboard.writeText(text);
      say(`${label} copied.`);
    } catch {
      say("Clipboard unavailable: use download instead.");
    }
  }

  function download(name: string, text: string, mime: string): void {
    const url = URL.createObjectURL(new Blob([text], { type: mime }));
    const a = document.createElement("a");
    a.href = url;
    a.download = name;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    say(`${name} downloaded.`);
  }

  function safeName(path: string): string {
    return path.replace(/[^a-zA-Z0-9._-]+/g, "_").replace(/^_+|_+$/g, "") || "value";
  }

  function toggle(path: string): void {
    expanded = { ...expanded, [path]: !expanded[path] };
  }

  function setAll(state: boolean): void {
    const next: Record<string, boolean> = {};
    for (const l of rows) next[l.path] = state;
    expanded = next;
    say(state ? "All entries expanded." : "All entries collapsed.");
  }

  function scrimClose(node: HTMLElement) {
    const onDown = (e: MouseEvent) => { if (e.target === node) open = false; };
    node.addEventListener("click", onDown);
    return { destroy() { node.removeEventListener("click", onDown); } };
  }

  function rowToggle(node: HTMLElement, params: { path: string }) {
    let p = params;
    const fn = () => toggle(p.path);
    node.addEventListener("click", fn);
    return {
      update(np: { path: string }) { p = np; },
      destroy() { node.removeEventListener("click", fn); },
    };
  }

  function onKey(e: KeyboardEvent): void {
    if (e.key === "Escape" && open) open = false;
  }

  $effect(() => {
    if (open && panelEl) queueMicrotask(() => panelEl?.focus());
  });

  onDestroy(() => {
    if (flashTimer) clearTimeout(flashTimer);
    window.removeEventListener("keydown", onKey);
  });
</script>

<svelte:window onkeydown={onKey} />

<button type="button" class="sx-launch" class:hidden={open} onclick={openPanel} aria-label="Export the agent SDK">
  <span class="sx-launch-mark" aria-hidden="true">&#123;&#125;</span>
  <span class="sx-launch-txt">EXPORT SDK</span>
</button>

{#if open}
  <div class="sx-scrim" role="presentation" use:scrimClose>
    <div class="sx-panel" role="dialog" aria-modal="true" aria-label="SDK export" tabindex="-1" bind:this={panelEl}>
      <span class="sx-tick sx-tl" aria-hidden="true"></span>
      <span class="sx-tick sx-tr" aria-hidden="true"></span>
      <span class="sx-tick sx-bl" aria-hidden="true"></span>
      <span class="sx-tick sx-br" aria-hidden="true"></span>

      <header class="sx-head">
        <div class="sx-head-l">
          <span class="sx-eyebrow"><span class="sx-pulse" aria-hidden="true"></span>HARMOS STUDIO · CLIENT ARTIFACT</span>
          <h2 class="sx-title">SDK Export</h2>
          <code class="sx-endpoint">GET /v1/studio/export-sdk</code>
        </div>
        <button type="button" class="sx-x" onclick={() => (open = false)} aria-label="Close SDK export"><span aria-hidden="true">&#10005;</span></button>
      </header>

      <div class="sx-stats">
        <div class="sx-stat"><b>{leaves.length}</b><span>ENTRIES</span></div>
        <div class="sx-stat"><b>{totalBytes.toLocaleString()}</b><span>CHARACTERS</span></div>
        <div class="sx-stat"><b>{rows.length}</b><span>IN VIEW</span></div>
        <div class="sx-stat"><b>{fetchedAt === 0 ? "—" : new Date(fetchedAt).toLocaleTimeString()}</b><span>FETCHED</span></div>
      </div>

      <div class="sx-controls">
        <div class="sx-ctl sx-wide">
          <label class="sx-lab" for="sx-q">SEARCH PATHS AND CONTENT</label>
          <input id="sx-q" class="sx-input" type="search" placeholder="filter by key or value" spellcheck="false" bind:value={query} />
        </div>
        <div class="sx-ctl">
          <label class="sx-lab" for="sx-type">TYPE</label>
          <div class="sx-selwrap">
            <select id="sx-type" class="sx-sel" bind:value={typeFilter}>
              <option value="ALL">All types</option>
              {#each typeList as t (t)}<option value={t}>{t}</option>{/each}
            </select>
            <span class="sx-caret" aria-hidden="true"></span>
          </div>
        </div>
        <div class="sx-ctl">
          <label class="sx-lab" for="sx-sort">SORT</label>
          <div class="sx-selwrap">
            <select id="sx-sort" class="sx-sel" bind:value={sort}>
              <option value="PATH">Path</option>
              <option value="SIZE">Largest first</option>
              <option value="TYPE">Type</option>
            </select>
            <span class="sx-caret" aria-hidden="true"></span>
          </div>
        </div>
        <div class="sx-ctl sx-toggles">
          <button type="button" class="sx-tog" class:on={wrap} onclick={() => (wrap = !wrap)} aria-pressed={wrap}>WRAP</button>
          <button type="button" class="sx-tog" class:on={raw} onclick={() => (raw = !raw)} aria-pressed={raw}>{raw ? "RAW JSON" : "TREE"}</button>
        </div>
        <div class="sx-acts">
          <button type="button" class="sx-act" onclick={() => setAll(true)}>EXPAND ALL</button>
          <button type="button" class="sx-act" onclick={() => setAll(false)}>COLLAPSE</button>
          <button type="button" class="sx-act" onclick={() => void load()} disabled={phase === "loading"}>{phase === "loading" ? "FETCHING…" : "REFRESH"}</button>
          <button type="button" class="sx-act" onclick={() => void copyText(rawText, "Payload")} disabled={phase !== "ready"}>COPY ALL</button>
          <button type="button" class="sx-act sx-primary" onclick={() => download(`harmos-sdk-${Date.now()}.json`, rawText, "application/json")} disabled={phase !== "ready"}>DOWNLOAD</button>
        </div>
      </div>

      {#if flash}<div class="sx-flash" role="status">{flash}</div>{/if}

      <div class="sx-body">
        {#if phase === "loading"}
          <div class="sx-state">
            <span class="sx-spin" aria-hidden="true"></span>
            <span class="sx-state-k">FETCHING ARTIFACT</span>
            <p class="sx-state-b">Requesting the export from the studio plane.</p>
          </div>
        {:else if phase === "refused"}
          <div class="sx-refuse" role="alert">
            <span class="sx-refuse-k">NOT EXPORTED</span>
            <p class="sx-refuse-b">{refusal}</p>
            <p class="sx-refuse-n">Nothing is shown in place of the artifact. Authenticate, then refresh.</p>
            <button type="button" class="sx-act sx-primary" onclick={() => void load()}>RETRY</button>
          </div>
        {:else if raw}
          <pre class="sx-raw" class:wrap>{rawText}</pre>
        {:else}
          <div class="sx-tree">
            {#each rows as l (l.path)}
              <article class="sx-leaf" class:open={expanded[l.path]}>
                <div class="sx-leaf-head" use:rowToggle={{ path: l.path }}>
                  <span class="sx-chev" class:open={expanded[l.path]} aria-hidden="true"></span>
                  <code class="sx-path">{l.path}</code>
                  <span class="sx-type sx-t-{l.type}">{l.type}</span>
                  <span class="sx-size">{l.size.toLocaleString()}</span>
                </div>
                {#if expanded[l.path]}
                  <div class="sx-leaf-body">
                    <pre class="sx-value" class:wrap>{l.value}</pre>
                    <div class="sx-leaf-acts">
                      <button type="button" class="sx-mini" onclick={() => void copyText(l.value, l.path)}>COPY</button>
                      <button type="button" class="sx-mini" onclick={() => download(safeName(l.path) + ".txt", l.value, "text/plain")}>SAVE</button>
                    </div>
                  </div>
                {:else}
                  <p class="sx-preview" class:wrap>{l.value.slice(0, 120)}{l.value.length > 120 ? "…" : ""}</p>
                {/if}
              </article>
            {:else}
              <div class="sx-state">
                <span class="sx-state-k">NO ENTRIES MATCH</span>
                <p class="sx-state-b">
                  {leaves.length === 0
                    ? "The export returned no content."
                    : "Every entry is filtered out. Clear the search or widen the type filter."}
                </p>
              </div>
            {/each}
          </div>
        {/if}
      </div>

      <footer class="sx-foot">
        <span>Rendered from the server's response only. Absent fields are never substituted.</span>
      </footer>
    </div>
  </div>
{/if}

<style>
  .sx-launch {
    position: fixed; right: 22px; bottom: 22px; z-index: 57;
    display: inline-flex; align-items: center; gap: 9px;
    padding: 10px 16px; border-radius: 999px; cursor: pointer;
    font-family: 'JetBrains Mono', ui-monospace, monospace; font-size: 9.5px; letter-spacing: .16em; font-weight: 600;
    color: var(--sc-violet-97);
    background: linear-gradient(138deg, rgba(88,28,135,.96), rgba(49,16,86,.98));
    border: 1px solid rgba(167,139,250,.62);
    box-shadow: 0 10px 28px rgba(76,29,149,.42), inset 0 1px 0 rgba(196,181,253,.28);
    transition: transform .2s cubic-bezier(.2,.7,.2,1), box-shadow .2s ease, border-color .2s ease, opacity .2s ease;
  }
  .sx-launch:hover { transform: translateY(-2px); border-color: rgba(196,181,253,.9); box-shadow: 0 16px 40px rgba(76,29,149,.55), 0 0 22px rgba(167,139,250,.24); }
  .sx-launch:active { transform: translateY(0); }
  .sx-launch:focus-visible { outline: none; box-shadow: 0 0 0 3px rgba(167,139,250,.35), 0 10px 28px rgba(76,29,149,.42); }
  .sx-launch.hidden { opacity: 0; pointer-events: none; transform: translateY(8px); }
  .sx-launch-mark { font-size: 12px; letter-spacing: -.06em; color: var(--sc-violet-85-2); }

  .sx-scrim {
    position: fixed; inset: 0; z-index: 93; display: grid; place-items: center; padding: 24px;
    background: radial-gradient(120% 90% at 70% 0%, rgba(30,12,54,.78) 0%, rgba(4,3,10,.93) 62%, rgba(2,1,5,.97) 100%);
    backdrop-filter: blur(7px); animation: sx-fade .22s ease both; overflow-y: auto;
    scrollbar-width: thin; scrollbar-color: rgba(167,139,250,.45) rgba(9,7,16,.7);
  }
  .sx-scrim::-webkit-scrollbar { width: 10px; }
  .sx-scrim::-webkit-scrollbar-track { background: rgba(9,7,16,.7); }
  .sx-scrim::-webkit-scrollbar-thumb { background: rgba(167,139,250,.42); border-radius: 6px; border: 2px solid rgba(9,7,16,.7); }
  .sx-scrim::-webkit-scrollbar-thumb:hover { background: rgba(167,139,250,.72); }

  .sx-panel {
    position: relative; width: min(760px, 100%); max-height: calc(100vh - 48px); display: flex; flex-direction: column;
    border-radius: 14px; border: 1px solid rgba(167,139,250,.28); border-left: 2px solid rgba(167,139,250,.75);
    background: linear-gradient(168deg, rgba(16,10,26,.99) 0%, rgba(9,7,16,.99) 52%, rgba(5,4,10,.99) 100%);
    box-shadow: 0 32px 96px rgba(0,0,0,.78), inset 0 1px 0 rgba(196,181,253,.1);
    animation: sx-rise .3s cubic-bezier(.2,.7,.2,1) both; overflow: hidden;
  }
  .sx-panel:focus, .sx-panel:focus-visible { outline: none; }
  .sx-tick { position: absolute; width: 11px; height: 11px; border: 1px solid rgba(167,139,250,.5); pointer-events: none; }
  .sx-tl { top: 8px; left: 8px; border-right: 0; border-bottom: 0; }
  .sx-tr { top: 8px; right: 8px; border-left: 0; border-bottom: 0; }
  .sx-bl { bottom: 8px; left: 8px; border-right: 0; border-top: 0; }
  .sx-br { bottom: 8px; right: 8px; border-left: 0; border-top: 0; }

  .sx-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; padding: 18px 20px 12px; }
  .sx-head-l { display: flex; flex-direction: column; gap: 5px; min-width: 0; }
  .sx-eyebrow { display: inline-flex; align-items: center; gap: 8px; font-family: 'JetBrains Mono', monospace; font-size: 7.5px; letter-spacing: .2em; color: rgba(196,181,253,.88); }
  .sx-pulse { width: 5px; height: 5px; border-radius: 50%; background: var(--violet-mid); box-shadow: 0 0 8px rgba(167,139,250,.95); animation: sx-breathe 2.1s ease-in-out infinite; }
  .sx-title { margin: 0; font-size: 20px; font-weight: 600; letter-spacing: -.01em; color: var(--sc-violet-97-2); }
  .sx-endpoint { font-family: 'JetBrains Mono', monospace; font-size: 9.5px; letter-spacing: .07em; color: rgba(168,200,240,.7); }
  .sx-x { width: 26px; height: 26px; flex: none; display: grid; place-items: center; border-radius: 6px; cursor: pointer; font-size: 11px; color: rgba(210,200,240,.65); background: none; border: 1px solid rgba(167,139,250,.24); transition: color .16s ease, border-color .16s ease, background .16s ease, transform .12s ease; }
  .sx-x:hover { color: var(--bad-pale); border-color: rgba(248,113,113,.5); background: rgba(248,113,113,.08); }
  .sx-x:active { transform: translateY(1px); }
  .sx-x:focus-visible { outline: none; box-shadow: 0 0 0 2px rgba(167,139,250,.4); }

  .sx-stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 7px; padding: 0 20px 12px; }
  .sx-stat { display: flex; flex-direction: column; align-items: center; gap: 2px; padding: 9px 4px; border-radius: 8px; border: 1px solid rgba(167,139,250,.18); background: rgba(12,9,20,.62); transition: transform .18s ease, border-color .18s ease; }
  .sx-stat:hover { transform: translateY(-1px); border-color: rgba(167,139,250,.42); }
  .sx-stat b { font-family: 'JetBrains Mono', monospace; font-size: 14px; color: var(--sc-violet-92-2); font-variant-numeric: tabular-nums; line-height: 1.2; }
  .sx-stat span { font-family: 'JetBrains Mono', monospace; font-size: 6px; letter-spacing: .13em; color: rgba(168,160,200,.7); }

  .sx-controls { display: grid; grid-template-columns: 1fr 1fr; gap: 10px 12px; padding: 12px; margin: 0 20px; border-radius: 10px; border: 1px solid rgba(167,139,250,.22); border-left: 2px solid rgba(167,139,250,.6); background: linear-gradient(152deg, rgba(167,139,250,.07), rgba(10,8,18,.72)); }
  .sx-ctl { display: flex; flex-direction: column; gap: 5px; min-width: 0; }
  .sx-wide { grid-column: 1 / -1; }
  .sx-lab { font-family: 'JetBrains Mono', monospace; font-size: 7px; letter-spacing: .17em; color: rgba(168,160,200,.78); }
  .sx-input { width: 100%; padding: 9px 11px; border-radius: 7px; font-family: inherit; font-size: 11.5px; color: var(--sc-violet-96); background: rgba(4,3,9,.88); border: 1px solid rgba(167,139,250,.24); transition: border-color .18s ease, box-shadow .18s ease; }
  .sx-input::placeholder { color: rgba(150,140,185,.5); }
  .sx-input:hover { border-color: rgba(167,139,250,.45); }
  .sx-input:focus { outline: none; border-color: var(--violet-mid); box-shadow: 0 0 0 2px rgba(167,139,250,.24); }
  .sx-selwrap { position: relative; }
  .sx-sel { width: 100%; appearance: none; padding: 9px 30px 9px 11px; border-radius: 7px; cursor: pointer; font-family: inherit; font-size: 11.5px; color: var(--sc-violet-96); background: rgba(4,3,9,.88); border: 1px solid rgba(167,139,250,.24); transition: border-color .18s ease, box-shadow .18s ease; }
  .sx-sel:hover { border-color: rgba(167,139,250,.45); }
  .sx-sel:focus-visible { outline: none; border-color: var(--violet-mid); box-shadow: 0 0 0 2px rgba(167,139,250,.24); }
  .sx-caret { position: absolute; right: 12px; top: 50%; transform: translateY(-30%); width: 0; height: 0; border-left: 4px solid transparent; border-right: 4px solid transparent; border-top: 5px solid rgba(167,139,250,.8); pointer-events: none; }
  .sx-toggles { flex-direction: row; gap: 7px; align-items: flex-end; }
  .sx-tog { flex: 1; padding: 9px 8px; border-radius: 7px; cursor: pointer; font-family: 'JetBrains Mono', monospace; font-size: 7.5px; letter-spacing: .13em; color: rgba(210,200,240,.85); background: rgba(4,3,9,.7); border: 1px solid rgba(167,139,250,.26); transition: color .16s ease, border-color .16s ease, background .16s ease, transform .12s ease; }
  .sx-tog:hover { color: var(--sc-violet-92-2); border-color: rgba(167,139,250,.55); }
  .sx-tog:active { transform: translateY(1px); }
  .sx-tog:focus-visible { outline: none; box-shadow: 0 0 0 2px rgba(167,139,250,.35); }
  .sx-tog.on { color: var(--sc-violet-9); background: linear-gradient(135deg, var(--sc-violet-85-2), var(--violet-mid)); border-color: rgba(196,181,253,.85); font-weight: 600; }
  .sx-acts { grid-column: 1 / -1; display: flex; flex-wrap: wrap; gap: 7px; }
  .sx-act { flex: 1 1 auto; padding: 9px 10px; border-radius: 7px; cursor: pointer; font-family: 'JetBrains Mono', monospace; font-size: 7.5px; letter-spacing: .14em; color: rgba(230,224,255,.92); background: rgba(167,139,250,.1); border: 1px solid rgba(167,139,250,.34); transition: background .16s ease, border-color .16s ease, transform .12s ease, color .16s ease; }
  .sx-act:hover:not(:disabled) { background: rgba(167,139,250,.2); border-color: rgba(167,139,250,.7); color: var(--sc-violet-97-2); }
  .sx-act:active:not(:disabled) { transform: translateY(1px); }
  .sx-act:focus-visible { outline: none; box-shadow: 0 0 0 2px rgba(167,139,250,.38); }
  .sx-act:disabled { opacity: .42; cursor: not-allowed; }
  .sx-primary { background: linear-gradient(135deg, var(--violet-mid), var(--sc-violet-58)); border-color: rgba(196,181,253,.7); color: var(--sc-violet-8); font-weight: 700; }
  .sx-primary:hover:not(:disabled) { background: linear-gradient(135deg, var(--sc-violet-85-2), var(--sc-violet-66)); color: var(--sc-violet-6); }

  .sx-flash { margin: 10px 20px 0; padding: 8px 11px; border-radius: 7px; border-left: 2px solid var(--ok-emerald); background: rgba(52,211,153,.09); font-family: 'JetBrains Mono', monospace; font-size: 9px; letter-spacing: .05em; color: rgba(167,243,208,.95); animation: sx-slide .2s ease both; }

  .sx-body { flex: 1; min-height: 120px; overflow-y: auto; padding: 12px 20px 4px; scrollbar-width: thin; scrollbar-color: rgba(167,139,250,.42) transparent; }
  .sx-body::-webkit-scrollbar { width: 9px; }
  .sx-body::-webkit-scrollbar-track { background: rgba(12,9,20,.5); border-radius: 5px; }
  .sx-body::-webkit-scrollbar-thumb { background: rgba(167,139,250,.36); border-radius: 5px; }
  .sx-body::-webkit-scrollbar-thumb:hover { background: rgba(167,139,250,.68); }

  .sx-state { display: flex; flex-direction: column; align-items: center; gap: 7px; padding: 30px 16px; text-align: center; border-radius: 10px; border: 1px dashed rgba(167,139,250,.3); background: rgba(167,139,250,.04); }
  .sx-state-k { font-family: 'JetBrains Mono', monospace; font-size: 8px; letter-spacing: .2em; color: rgba(196,181,253,.9); }
  .sx-state-b { margin: 0; max-width: 400px; font-size: 10.5px; line-height: 1.65; color: rgba(190,182,220,.78); }
  .sx-spin { width: 20px; height: 20px; border-radius: 50%; border: 2px solid rgba(167,139,250,.25); border-top-color: var(--violet-mid); animation: sx-rot .8s linear infinite; }

  .sx-refuse { padding: 16px; border-radius: 10px; border: 1px solid rgba(248,113,113,.34); border-left: 2px solid var(--bad-soft); background: rgba(248,113,113,.07); animation: sx-slide .2s ease both; }
  .sx-refuse-k { display: block; font-family: 'JetBrains Mono', monospace; font-size: 8px; letter-spacing: .2em; color: var(--bad-pale); margin-bottom: 6px; }
  .sx-refuse-b { margin: 0 0 6px; font-size: 11.5px; line-height: 1.6; color: rgba(235,225,250,.9); }
  .sx-refuse-n { margin: 0 0 11px; font-size: 10px; line-height: 1.6; color: rgba(190,182,220,.72); }

  .sx-raw, .sx-value { margin: 0; padding: 12px; border-radius: 8px; border: 1px solid rgba(167,139,250,.2); background: rgba(3,2,7,.9); font-family: 'JetBrains Mono', monospace; font-size: 10.5px; line-height: 1.65; color: var(--sc-violet-89); overflow-x: auto; white-space: pre; scrollbar-width: thin; scrollbar-color: rgba(167,139,250,.4) transparent; }
  .sx-raw.wrap, .sx-value.wrap { white-space: pre-wrap; word-break: break-word; overflow-x: hidden; }
  .sx-raw::-webkit-scrollbar, .sx-value::-webkit-scrollbar { height: 8px; width: 8px; }
  .sx-raw::-webkit-scrollbar-thumb, .sx-value::-webkit-scrollbar-thumb { background: rgba(167,139,250,.35); border-radius: 5px; }
  .sx-raw::-webkit-scrollbar-thumb:hover, .sx-value::-webkit-scrollbar-thumb:hover { background: rgba(167,139,250,.65); }

  .sx-tree { display: flex; flex-direction: column; gap: 6px; }
  .sx-leaf { border-radius: 8px; border: 1px solid rgba(167,139,250,.16); border-left: 2px solid rgba(167,139,250,.4); background: rgba(12,9,20,.6); overflow: hidden; transition: border-color .16s ease, background .16s ease; animation: sx-slide .18s ease both; }
  .sx-leaf:hover { border-color: rgba(167,139,250,.4); }
  .sx-leaf.open { border-left-color: var(--violet-mid); background: rgba(167,139,250,.06); }
  .sx-leaf-head { display: flex; align-items: center; gap: 9px; padding: 9px 11px; cursor: pointer; }
  .sx-chev { width: 0; height: 0; flex: none; border-top: 4px solid transparent; border-bottom: 4px solid transparent; border-left: 5px solid rgba(196,181,253,.8); transition: transform .18s ease; }
  .sx-chev.open { transform: rotate(90deg); }
  .sx-path { flex: 1; min-width: 0; font-family: 'JetBrains Mono', monospace; font-size: 10px; letter-spacing: .04em; color: rgba(238,232,255,.95); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .sx-type { flex: none; padding: 2px 7px; border-radius: 999px; font-family: 'JetBrains Mono', monospace; font-size: 6.5px; letter-spacing: .11em; border: 1px solid rgba(167,139,250,.4); color: var(--sc-violet-85-2); background: rgba(167,139,250,.1); }
  .sx-t-string { border-color: rgba(52,211,153,.45); color: var(--ok-mint); background: rgba(52,211,153,.1); }
  .sx-t-number { border-color: rgba(0,229,255,.45); color: var(--acc-soft); background: rgba(0,229,255,.1); }
  .sx-t-boolean { border-color: rgba(251,191,36,.45); color: var(--warn-soft); background: rgba(251,191,36,.1); }
  .sx-t-null, .sx-t-depth-limit { border-color: rgba(248,113,113,.45); color: var(--bad-pale); background: rgba(248,113,113,.1); }
  .sx-size { flex: none; font-family: 'JetBrains Mono', monospace; font-size: 8.5px; color: rgba(168,160,200,.7); font-variant-numeric: tabular-nums; }
  .sx-preview { margin: 0; padding: 0 11px 9px 25px; font-family: 'JetBrains Mono', monospace; font-size: 9.5px; line-height: 1.55; color: rgba(178,170,210,.72); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .sx-preview.wrap { white-space: normal; word-break: break-word; }
  .sx-leaf-body { padding: 0 11px 11px 25px; display: flex; flex-direction: column; gap: 8px; }
  .sx-leaf-acts { display: flex; gap: 6px; }
  .sx-mini { padding: 6px 11px; border-radius: 6px; cursor: pointer; font-family: 'JetBrains Mono', monospace; font-size: 7px; letter-spacing: .14em; color: rgba(226,218,250,.9); background: rgba(167,139,250,.12); border: 1px solid rgba(167,139,250,.34); transition: background .15s ease, border-color .15s ease, transform .1s ease; }
  .sx-mini:hover { background: rgba(167,139,250,.24); border-color: rgba(167,139,250,.7); }
  .sx-mini:active { transform: translateY(1px); }
  .sx-mini:focus-visible { outline: none; box-shadow: 0 0 0 2px rgba(167,139,250,.4); }

  .sx-foot { padding: 10px 20px 16px; margin-top: 8px; border-top: 1px solid rgba(167,139,250,.14); font-size: 8.5px; line-height: 1.6; color: rgba(168,160,200,.66); }

  @keyframes sx-breathe { 0%,100% { opacity: .45; } 50% { opacity: 1; } }
  @keyframes sx-rot { to { transform: rotate(360deg); } }
  @keyframes sx-fade { from { opacity: 0; } to { opacity: 1; } }
  @keyframes sx-rise { from { opacity: 0; transform: translateY(14px) scale(.985); } to { opacity: 1; transform: none; } }
  @keyframes sx-slide { from { opacity: 0; transform: translateY(5px); } to { opacity: 1; transform: none; } }

  @media (max-width: 700px) {
    .sx-scrim { padding: 12px; }
    .sx-panel { max-height: calc(100vh - 24px); }
    .sx-head, .sx-stats, .sx-body, .sx-foot { padding-left: 14px; padding-right: 14px; }
    .sx-controls { margin: 0 14px; grid-template-columns: 1fr; }
    .sx-flash { margin-left: 14px; margin-right: 14px; }
    .sx-stats { grid-template-columns: repeat(2, 1fr); }
    .sx-title { font-size: 17px; }
    .sx-size { display: none; }
  }
  @media (max-width: 900px) { .sx-launch { right: 14px; bottom: 62px; } }

  @media (prefers-reduced-motion: reduce) {
    .sx-pulse { animation: none; opacity: .95; }
    .sx-spin { animation: none; border-top-color: rgba(167,139,250,.85); }
    .sx-scrim, .sx-panel, .sx-leaf, .sx-flash, .sx-refuse { animation: none; }
    .sx-launch, .sx-stat, .sx-tog, .sx-act, .sx-mini, .sx-x, .sx-sel, .sx-input, .sx-leaf, .sx-chev { transition: none; }
    .sx-launch:hover, .sx-stat:hover, .sx-tog:active, .sx-act:active:not(:disabled), .sx-mini:active, .sx-x:active { transform: none; }
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }
</style>