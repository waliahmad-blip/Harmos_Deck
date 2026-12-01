<script lang="ts">
  import { onDestroy } from "svelte";
  import { gateway } from "../lib/api";
import ActionRefusal from "./ActionRefusal.svelte";

  type Phase = "idle" | "working" | "ready" | "refused";
  interface Leaf { path: string; type: string; value: string }
  interface Inspected {
    capability_id: string;
    realm_id: string;
    purpose: string;
    expires_at: string;
    consumed: boolean;
  }

  let realmId = $state("");
  let refusal = $state<{ label: string; message: string } | null>(null);
  let purpose = $state("ADMIT");
  let customPurpose = $state("");
  let ttl = $state(900);
  let capId = $state("");

  let mintPhase = $state<Phase>("idle");
  let mintRefusal = $state("");
  let mintLeaves = $state<Leaf[]>([]);
  let mintedId = $state("");

  let inspectPhase = $state<Phase>("idle");
  let inspectRefusal = $state("");
  let inspected = $state<Inspected | null>(null);

  let consumePhase = $state<Phase>("idle");
  let consumeRefusal = $state("");
  let consumedBy = $state("");
  let consumedAt = $state("");

  let now = $state(Date.now());
  let flash = $state("");
  let showMintRaw = $state(false);
  let ticker: ReturnType<typeof setInterval> | undefined;
  let flashTimer: ReturnType<typeof setTimeout> | undefined;

  const PURPOSES = ["ADMIT", "LIST", "SETTLE", "ATTEST", "CUSTOM"];

  const effectivePurpose = $derived(purpose === "CUSTOM" ? customPurpose.trim() : purpose);
  const realmValid = $derived(realmId.trim().length > 0 && realmId.trim().length <= 128);
  const purposeValid = $derived(effectivePurpose.length > 0);
  const ttlValid = $derived(Number.isFinite(ttl) && ttl >= 30 && ttl <= 86400);
  const canMint = $derived(realmValid && purposeValid && ttlValid && mintPhase !== "working");
  const capIdValid = $derived(capId.trim().length > 0);
  const canInspect = $derived(capIdValid && inspectPhase !== "working");
  const canConsume = $derived(
    capIdValid && realmValid && consumePhase !== "working" && !(inspected?.consumed ?? false),
  );

  function flatten(v: unknown, base: string, out: Leaf[], depth: number): void {
    if (depth > 8) {
      out.push({ path: base, type: "depth-limit", value: String(v) });
      return;
    }
    if (Array.isArray(v)) {
      if (v.length === 0) { out.push({ path: base || "(root)", type: "array", value: "[]" }); return; }
      v.forEach((x, i) => flatten(x, `${base}[${i}]`, out, depth + 1));
      return;
    }
    if (v && typeof v === "object") {
      const rec = v as Record<string, unknown>;
      const keys = Object.keys(rec);
      if (keys.length === 0) { out.push({ path: base || "(root)", type: "object", value: "{}" }); return; }
      for (const k of keys) flatten(rec[k], base ? `${base}.${k}` : k, out, depth + 1);
      return;
    }
    const s = typeof v === "string" ? v : JSON.stringify(v);
    out.push({ path: base || "(root)", type: v === null ? "null" : typeof v, value: s ?? "" });
  }

  function parseWhen(v: string): number {
    if (!v) return 0;
    const n = Number(v);
    if (Number.isFinite(n) && n > 0) return n > 1e12 ? n : n * 1000;
    const t = Date.parse(v);
    return Number.isFinite(t) ? t : 0;
  }

  const expiryMs = $derived(inspected ? parseWhen(inspected.expires_at) : 0);
  const remaining = $derived(expiryMs === 0 ? null : expiryMs - now);
  const expired = $derived(remaining !== null && remaining <= 0);

  function countdown(ms: number | null): string {
    if (ms === null) return "UNAVAILABLE";
    if (ms <= 0) return "EXPIRED";
    const s = Math.floor(ms / 1000);
    const h = Math.floor(s / 3600);
    const m = Math.floor((s % 3600) / 60);
    const sec = s % 60;
    if (h > 0) return `${h}h ${m}m ${sec}s`;
    if (m > 0) return `${m}m ${sec}s`;
    return `${sec}s`;
  }

  function ttlLabel(s: number): string {
    if (s < 60) return `${s} seconds`;
    if (s < 3600) return `${Math.round(s / 60)} minutes`;
    return `${(s / 3600).toFixed(1)} hours`;
  }

  function say(msg: string): void {
    flash = msg;
    if (flashTimer) clearTimeout(flashTimer);
    flashTimer = setTimeout(() => (flash = ""), 2600);
  }

  async function copyText(text: string, label: string): Promise<void> {
    try {
      await navigator.clipboard.writeText(text);
      say(`${label} copied.`);
    } catch {
      say("Clipboard blocked: select the text instead.");
    }
  }

  async function mint(): Promise<void> {
    if (!canMint) return;
    mintPhase = "working";
    mintRefusal = "";
    mintLeaves = [];
    mintedId = "";
    try {
      const d = await gateway.identity.mintCapability({
        realm_id: realmId.trim(),
        purpose: effectivePurpose,
        ttl_seconds: Math.round(ttl),
      }).catch((e) => { refusal = { label: "MINT CAPABILITY", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
      const out: Leaf[] = [];
      flatten(d, "", out, 0);
      mintLeaves = out;
      const rec = (d ?? {}) as Record<string, unknown>;
      const id = rec.capability_id ?? rec.id ?? "";
      mintedId = typeof id === "string" ? id : "";
      if (mintedId) capId = mintedId;
      mintPhase = "ready";
      say("Capability minted.");
    } catch (e) {
      mintPhase = "refused";
      mintRefusal = e instanceof Error ? e.message : "The mint was refused.";
    }
  }

  async function inspect(): Promise<void> {
    if (!canInspect) return;
    inspectPhase = "working";
    inspectRefusal = "";
    inspected = null;
    try {
      const d = (await gateway.identity.capability(capId.trim()).catch((e) => { refusal = { label: "CAPABILITY", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; })) as Record<string, unknown>;
      inspected = {
        capability_id: String(d.capability_id ?? ""),
        realm_id: String(d.realm_id ?? ""),
        purpose: String(d.purpose ?? ""),
        expires_at: d.expires_at === undefined || d.expires_at === null ? "" : String(d.expires_at),
        consumed: d.consumed === true,
      };
      inspectPhase = "ready";
    } catch (e) {
      inspectPhase = "refused";
      inspectRefusal = e instanceof Error ? e.message : "The capability was not served.";
    }
  }

  async function consume(): Promise<void> {
    if (!canConsume) return;
    consumePhase = "working";
    consumeRefusal = "";
    consumedBy = "";
    consumedAt = "";
    try {
      const d = (await gateway.identity.consumeCapability(capId.trim(), realmId.trim()).catch((e) => { refusal = { label: "CONSUME CAPABILITY", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; })) as Record<string, unknown>;
      consumedBy = String(d.consumed_by ?? "");
      consumedAt = d.consumed_at === undefined || d.consumed_at === null ? "" : String(d.consumed_at);
      consumePhase = "ready";
      if (inspected) inspected = { ...inspected, consumed: true };
      say("Capability spent. It cannot be used again.");
    } catch (e) {
      consumePhase = "refused";
      consumeRefusal = e instanceof Error ? e.message : "The consumption was refused.";
    }
  }

  function resetAll(): void {
    mintPhase = "idle"; mintRefusal = ""; mintLeaves = []; mintedId = "";
    inspectPhase = "idle"; inspectRefusal = ""; inspected = null;
    consumePhase = "idle"; consumeRefusal = ""; consumedBy = ""; consumedAt = "";
    say("Console cleared.");
  }

  ticker = setInterval(() => (now = Date.now()), 1000);
  onDestroy(() => {
    if (ticker) clearInterval(ticker);
    if (flashTimer) clearTimeout(flashTimer);
  });
</script>

<section class="cc" aria-label="Capability console">
  {#if refusal}<ActionRefusal label={refusal.label} message={refusal.message} dismiss={() => (refusal = null)} state="NOTHING CHANGED" compact />{/if}
  <header class="cc-head">
    <div class="cc-head-l">
      <span class="cc-eyebrow"><span class="cc-pulse" aria-hidden="true"></span>SOVEREIGN ADMISSION INSTRUMENT</span>
      <h3 class="cc-title">Capabilities</h3>
      <p class="cc-lede">Mint a single-use instrument, inspect its standing, and spend it once. Spending is irreversible and bound to the authenticated principal.</p>
    </div>
    <button type="button" class="cc-reset" onclick={resetAll}>CLEAR</button>
  </header>

  {#if flash}<div class="cc-flash" role="status">{flash}</div>{/if}

  <div class="cc-grid">
    <div class="cc-card">
      <div class="cc-card-head"><span class="cc-step">01</span><h4 class="cc-card-title">Mint</h4></div>

      <div class="cc-field">
        <label class="cc-lab" for="cc-realm">REALM ID <b class:bad={!realmValid && realmId.length > 0}>{realmId.trim().length}/128</b></label>
        <input id="cc-realm" class="cc-input" class:ok={realmValid} type="text" maxlength="128" placeholder="realm identifier" spellcheck="false" bind:value={realmId} />
      </div>

      <div class="cc-field">
        <label class="cc-lab" for="cc-purpose">PURPOSE</label>
        <div class="cc-selwrap">
          <select id="cc-purpose" class="cc-sel" bind:value={purpose}>
            {#each PURPOSES as p (p)}<option value={p}>{p}</option>{/each}
          </select>
          <span class="cc-caret" aria-hidden="true"></span>
        </div>
        {#if purpose === "CUSTOM"}
          <input class="cc-input cc-sub" type="text" placeholder="custom purpose" spellcheck="false" bind:value={customPurpose} />
        {/if}
      </div>

      <div class="cc-field">
        <label class="cc-lab" for="cc-ttl">LIFETIME <b>{ttlLabel(ttl)}</b></label>
        <input id="cc-ttl" class="cc-range" type="range" min="30" max="86400" step="30" bind:value={ttl} />
        <div class="cc-presets">
          <button type="button" class="cc-pre" class:on={ttl === 300} onclick={() => (ttl = 300)}>5m</button>
          <button type="button" class="cc-pre" class:on={ttl === 900} onclick={() => (ttl = 900)}>15m</button>
          <button type="button" class="cc-pre" class:on={ttl === 3600} onclick={() => (ttl = 3600)}>1h</button>
          <button type="button" class="cc-pre" class:on={ttl === 86400} onclick={() => (ttl = 86400)}>24h</button>
        </div>
      </div>

      <button type="button" class="cc-go" onclick={() => void mint()} disabled={!canMint}>
        {mintPhase === "working" ? "MINTING…" : "MINT CAPABILITY"}
      </button>

      {#if mintPhase === "refused"}
        <div class="cc-refuse" role="alert"><span class="cc-refuse-k">NOT MINTED</span><p class="cc-refuse-b">{mintRefusal}</p></div>
      {/if}

      {#if mintPhase === "ready"}
        <div class="cc-minted">
          {#if mintedId}
            <div class="cc-idrow">
              <code class="cc-id">{mintedId}</code>
              <button type="button" class="cc-mini" onclick={() => void copyText(mintedId, "Capability id")}>COPY</button>
            </div>
          {/if}
          <button type="button" class="cc-toggle" class:on={showMintRaw} onclick={() => (showMintRaw = !showMintRaw)} aria-pressed={showMintRaw}>
            {showMintRaw ? "HIDE FIELDS" : `SHOW ALL FIELDS (${mintLeaves.length})`}
          </button>
          {#if showMintRaw}
            <div class="cc-leaves">
              {#each mintLeaves as l (l.path)}
                <div class="cc-leaf"><code class="cc-leaf-k">{l.path}</code><span class="cc-leaf-t">{l.type}</span><code class="cc-leaf-v">{l.value}</code></div>
              {:else}
                <div class="cc-empty"><span class="cc-empty-k">NO FIELDS RETURNED</span></div>
              {/each}
            </div>
          {/if}
        </div>
      {/if}
    </div>

    <div class="cc-card">
      <div class="cc-card-head"><span class="cc-step">02</span><h4 class="cc-card-title">Inspect</h4></div>

      <div class="cc-field">
        <label class="cc-lab" for="cc-cap">CAPABILITY ID</label>
        <input id="cc-cap" class="cc-input" class:ok={capIdValid} type="text" placeholder="capability identifier" spellcheck="false" bind:value={capId} />
      </div>

      <button type="button" class="cc-go cc-go-alt" onclick={() => void inspect()} disabled={!canInspect}>
        {inspectPhase === "working" ? "READING…" : "INSPECT STANDING"}
      </button>

      {#if inspectPhase === "refused"}
        <div class="cc-refuse" role="alert"><span class="cc-refuse-k">NOT SERVED</span><p class="cc-refuse-b">{inspectRefusal}</p></div>
      {/if}

      {#if inspected}
        <div class="cc-standing" class:spent={inspected.consumed} class:dead={expired && !inspected.consumed}>
          <div class="cc-verdict">
            <span class="cc-dot" aria-hidden="true"></span>
            <b>{inspected.consumed ? "ALREADY SPENT" : expired ? "EXPIRED" : "UNSPENT"}</b>
          </div>
          <dl class="cc-facts">
            <div class="cc-fact"><dt>REALM</dt><dd>{inspected.realm_id || "--"}</dd></div>
            <div class="cc-fact"><dt>PURPOSE</dt><dd>{inspected.purpose || "--"}</dd></div>
            <div class="cc-fact"><dt>EXPIRES</dt><dd>{inspected.expires_at || "--"}</dd></div>
            <div class="cc-fact"><dt>REMAINING</dt><dd class:warn={expired}>{countdown(remaining)}</dd></div>
          </dl>
        </div>
      {:else if inspectPhase === "idle"}
        <div class="cc-empty">
          <span class="cc-empty-k">NO CAPABILITY LOADED</span>
          <p class="cc-empty-b">Mint one, or paste an identifier to read its standing. Inspection is public and needs no session.</p>
        </div>
      {/if}
    </div>

    <div class="cc-card">
      <div class="cc-card-head"><span class="cc-step">03</span><h4 class="cc-card-title">Spend</h4></div>

      <p class="cc-note">Consumption binds the instrument to your authenticated principal and the realm above. One use only — a spent capability is refused permanently.</p>

      <button type="button" class="cc-go cc-go-danger" onclick={() => void consume()} disabled={!canConsume}>
        {consumePhase === "working" ? "SPENDING…" : "SPEND ONCE"}
      </button>

      {#if inspected?.consumed && consumePhase !== "ready"}
        <div class="cc-refuse" role="status"><span class="cc-refuse-k">ALREADY SPENT</span><p class="cc-refuse-b">This instrument has been consumed. Spending is disabled.</p></div>
      {/if}

      {#if consumePhase === "refused"}
        <div class="cc-refuse" role="alert"><span class="cc-refuse-k">NOT SPENT</span><p class="cc-refuse-b">{consumeRefusal}</p></div>
      {/if}

      {#if consumePhase === "ready"}
        <div class="cc-receipt">
          <span class="cc-receipt-k">CONSUMPTION RECORDED</span>
          <dl class="cc-facts">
            <div class="cc-fact"><dt>CONSUMED BY</dt><dd>{consumedBy || "--"}</dd></div>
            <div class="cc-fact"><dt>CONSUMED AT</dt><dd>{consumedAt || "--"}</dd></div>
          </dl>
        </div>
      {:else if consumePhase === "idle" && !inspected?.consumed}
        <div class="cc-empty">
          <span class="cc-empty-k">NOTHING SPENT</span>
          <p class="cc-empty-b">Load a capability and confirm its realm before spending.</p>
        </div>
      {/if}
    </div>
  </div>
</section>

<style>
  .cc { display: flex; flex-direction: column; gap: 12px; padding: 18px; border-radius: 13px; border: 1px solid rgba(251,191,36,.22); border-left: 2px solid rgba(251,191,36,.68); background: linear-gradient(162deg, rgba(30,22,6,.72) 0%, rgba(12,10,6,.86) 55%, rgba(6,6,8,.92) 100%); box-shadow: inset 0 1px 0 rgba(251,191,36,.1); }
  .cc-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 14px; }
  .cc-head-l { display: flex; flex-direction: column; gap: 5px; min-width: 0; }
  .cc-eyebrow { display: inline-flex; align-items: center; gap: 8px; font-family: 'JetBrains Mono', ui-monospace, monospace; font-size: 7.5px; letter-spacing: .2em; color: rgba(252,211,77,.88); }
  .cc-pulse { width: 5px; height: 5px; border-radius: 50%; background: var(--warn-hi); box-shadow: 0 0 8px rgba(251,191,36,.95); animation: cc-breathe 2.4s ease-in-out infinite; }
  .cc-title { margin: 0; font-size: 19px; font-weight: 600; letter-spacing: -.01em; color: var(--sc-tone-94); }
  .cc-lede { margin: 0; max-width: 620px; font-size: 11px; line-height: 1.65; color: rgba(214,203,178,.78); }
  .cc-reset { flex: none; padding: 8px 13px; border-radius: 7px; cursor: pointer; font-family: 'JetBrains Mono', monospace; font-size: 7.5px; letter-spacing: .15em; color: rgba(226,214,188,.85); background: rgba(251,191,36,.08); border: 1px solid rgba(251,191,36,.3); transition: background .16s ease, border-color .16s ease, color .16s ease, transform .12s ease; }
  .cc-reset:hover { background: rgba(251,191,36,.18); border-color: rgba(251,191,36,.62); color: var(--sc-tone-89); }
  .cc-reset:active { transform: translateY(1px); }
  .cc-reset:focus-visible { outline: none; box-shadow: 0 0 0 2px rgba(251,191,36,.38); }

  .cc-flash { padding: 9px 12px; border-radius: 8px; border-left: 2px solid var(--ok-emerald); background: rgba(52,211,153,.09); font-family: 'JetBrains Mono', monospace; font-size: 9.5px; letter-spacing: .05em; color: rgba(167,243,208,.95); animation: cc-slide .2s ease both; }

  .cc-grid { display: grid; grid-template-columns: repeat(3, minmax(0,1fr)); gap: 12px; }
  .cc-card { display: flex; flex-direction: column; gap: 11px; padding: 14px; border-radius: 10px; border: 1px solid rgba(251,191,36,.16); background: rgba(8,8,11,.62); transition: border-color .2s ease, transform .2s ease; }
  .cc-card:hover { border-color: rgba(251,191,36,.34); }
  .cc-card-head { display: flex; align-items: center; gap: 9px; }
  .cc-step { display: grid; place-items: center; width: 22px; height: 22px; flex: none; border-radius: 6px; font-family: 'JetBrains Mono', monospace; font-size: 8.5px; color: var(--warn-soft); background: rgba(251,191,36,.12); border: 1px solid rgba(251,191,36,.34); }
  .cc-card-title { margin: 0; font-size: 13px; font-weight: 600; letter-spacing: .01em; color: var(--sc-tone-92); }

  .cc-field { display: flex; flex-direction: column; gap: 5px; }
  .cc-lab { display: flex; align-items: center; justify-content: space-between; gap: 8px; font-family: 'JetBrains Mono', monospace; font-size: 7px; letter-spacing: .17em; color: rgba(190,178,152,.8); }
  .cc-lab b { font-size: 9.5px; letter-spacing: .04em; color: var(--warn-soft); font-variant-numeric: tabular-nums; }
  .cc-lab b.bad { color: var(--bad-pale); }
  .cc-input { width: 100%; padding: 9px 11px; border-radius: 7px; font-family: inherit; font-size: 11.5px; color: var(--sc-tone-92-2); background: rgba(3,3,5,.88); border: 1px solid rgba(251,191,36,.22); transition: border-color .18s ease, box-shadow .18s ease; }
  .cc-input::placeholder { color: rgba(160,150,128,.5); }
  .cc-input:hover { border-color: rgba(251,191,36,.42); }
  .cc-input:focus { outline: none; border-color: var(--warn-hi); box-shadow: 0 0 0 2px rgba(251,191,36,.22); }
  .cc-input.ok { border-color: rgba(52,211,153,.5); }
  .cc-sub { margin-top: 6px; }
  .cc-selwrap { position: relative; }
  .cc-sel { width: 100%; appearance: none; padding: 9px 30px 9px 11px; border-radius: 7px; cursor: pointer; font-family: inherit; font-size: 11.5px; color: var(--sc-tone-92-2); background: rgba(3,3,5,.88); border: 1px solid rgba(251,191,36,.22); transition: border-color .18s ease, box-shadow .18s ease; }
  .cc-sel:hover { border-color: rgba(251,191,36,.42); }
  .cc-sel:focus-visible { outline: none; border-color: var(--warn-hi); box-shadow: 0 0 0 2px rgba(251,191,36,.22); }
  .cc-caret { position: absolute; right: 12px; top: 50%; transform: translateY(-30%); width: 0; height: 0; border-left: 4px solid transparent; border-right: 4px solid transparent; border-top: 5px solid rgba(251,191,36,.8); pointer-events: none; }
  .cc-range { -webkit-appearance: none; appearance: none; width: 100%; height: 4px; border-radius: 3px; background: linear-gradient(90deg, rgba(52,211,153,.7), rgba(251,191,36,.8) 55%, rgba(248,113,113,.7)); cursor: pointer; }
  .cc-range::-webkit-slider-thumb { -webkit-appearance: none; width: 14px; height: 14px; border-radius: 50%; background: var(--warn-hi); border: 2px solid rgba(10,8,4,.9); box-shadow: 0 0 9px rgba(251,191,36,.8); cursor: grab; transition: transform .14s ease, box-shadow .14s ease; }
  .cc-range::-webkit-slider-thumb:hover { transform: scale(1.18); box-shadow: 0 0 15px rgba(251,191,36,1); }
  .cc-range::-moz-range-thumb { width: 12px; height: 12px; border-radius: 50%; background: var(--warn-hi); border: 2px solid rgba(10,8,4,.9); cursor: grab; }
  .cc-range:focus-visible { outline: none; box-shadow: 0 0 0 3px rgba(251,191,36,.3); }
  .cc-presets { display: flex; gap: 5px; margin-top: 7px; }
  .cc-pre { flex: 1; padding: 6px 4px; border-radius: 6px; cursor: pointer; font-family: 'JetBrains Mono', monospace; font-size: 8px; letter-spacing: .1em; color: rgba(214,203,178,.82); background: rgba(3,3,5,.7); border: 1px solid rgba(251,191,36,.2); transition: color .15s ease, border-color .15s ease, background .15s ease, transform .1s ease; }
  .cc-pre:hover { color: var(--warn-soft); border-color: rgba(251,191,36,.5); }
  .cc-pre:active { transform: translateY(1px); }
  .cc-pre:focus-visible { outline: none; box-shadow: 0 0 0 2px rgba(251,191,36,.35); }
  .cc-pre.on { color: var(--sc-tone-6); background: linear-gradient(135deg, var(--warn-soft), var(--warn-hi)); border-color: rgba(252,211,77,.85); font-weight: 700; }

  .cc-go { padding: 11px 12px; border-radius: 8px; cursor: pointer; font-family: 'JetBrains Mono', monospace; font-size: 8.5px; letter-spacing: .16em; font-weight: 700; color: var(--sc-tone-6); background: linear-gradient(135deg, var(--warn-soft), var(--aegis)); border: 1px solid rgba(252,211,77,.7); box-shadow: 0 5px 16px rgba(180,120,10,.28); transition: transform .16s cubic-bezier(.2,.7,.2,1), box-shadow .16s ease, filter .16s ease; }
  .cc-go:hover:not(:disabled) { transform: translateY(-2px); box-shadow: 0 9px 24px rgba(180,120,10,.4); filter: brightness(1.06); }
  .cc-go:active:not(:disabled) { transform: translateY(0); }
  .cc-go:focus-visible { outline: none; box-shadow: 0 0 0 3px rgba(251,191,36,.36), 0 5px 16px rgba(180,120,10,.28); }
  .cc-go:disabled { opacity: .4; cursor: not-allowed; box-shadow: none; }
  .cc-go-alt { background: linear-gradient(135deg, var(--acc-soft), var(--sc-azure-43)); border-color: rgba(103,232,249,.7); color: var(--sc-azure-6); box-shadow: 0 5px 16px rgba(8,120,140,.28); }
  .cc-go-alt:hover:not(:disabled) { box-shadow: 0 9px 24px rgba(8,120,140,.4); }
  .cc-go-alt:focus-visible { box-shadow: 0 0 0 3px rgba(103,232,249,.36), 0 5px 16px rgba(8,120,140,.28); }
  .cc-go-danger { background: linear-gradient(135deg, var(--bad-pale), var(--sc-tone-51)); border-color: rgba(252,165,165,.7); color: var(--sc-tone-6-2); box-shadow: 0 5px 16px rgba(150,20,20,.3); }
  .cc-go-danger:hover:not(:disabled) { box-shadow: 0 9px 24px rgba(150,20,20,.42); }
  .cc-go-danger:focus-visible { box-shadow: 0 0 0 3px rgba(252,165,165,.36), 0 5px 16px rgba(150,20,20,.3); }

  .cc-note { margin: 0; font-size: 10px; line-height: 1.65; color: rgba(200,188,164,.74); }

  .cc-refuse { padding: 10px 12px; border-radius: 8px; border: 1px solid rgba(248,113,113,.32); border-left: 2px solid var(--bad-soft); background: rgba(248,113,113,.07); animation: cc-slide .2s ease both; }
  .cc-refuse-k { display: block; font-family: 'JetBrains Mono', monospace; font-size: 7.5px; letter-spacing: .18em; color: var(--bad-pale); margin-bottom: 4px; }
  .cc-refuse-b { margin: 0; font-size: 10.5px; line-height: 1.6; color: rgba(230,218,196,.88); }

  .cc-minted { display: flex; flex-direction: column; gap: 8px; animation: cc-slide .22s ease both; }
  .cc-idrow { display: flex; align-items: center; gap: 7px; padding: 8px 10px; border-radius: 7px; border: 1px solid rgba(52,211,153,.34); background: rgba(52,211,153,.07); }
  .cc-id { flex: 1; min-width: 0; font-family: 'JetBrains Mono', monospace; font-size: 10px; color: var(--ok-mint); word-break: break-all; }
  .cc-mini { flex: none; padding: 6px 10px; border-radius: 6px; cursor: pointer; font-family: 'JetBrains Mono', monospace; font-size: 7px; letter-spacing: .14em; color: rgba(226,214,188,.9); background: rgba(251,191,36,.12); border: 1px solid rgba(251,191,36,.32); transition: background .15s ease, border-color .15s ease, transform .1s ease; }
  .cc-mini:hover { background: rgba(251,191,36,.24); border-color: rgba(251,191,36,.66); }
  .cc-mini:active { transform: translateY(1px); }
  .cc-mini:focus-visible { outline: none; box-shadow: 0 0 0 2px rgba(251,191,36,.4); }
  .cc-toggle { padding: 7px 10px; border-radius: 6px; cursor: pointer; font-family: 'JetBrains Mono', monospace; font-size: 7px; letter-spacing: .14em; color: rgba(214,203,178,.85); background: rgba(3,3,5,.7); border: 1px solid rgba(251,191,36,.24); transition: color .15s ease, border-color .15s ease, background .15s ease; }
  .cc-toggle:hover { color: var(--warn-soft); border-color: rgba(251,191,36,.55); }
  .cc-toggle:focus-visible { outline: none; box-shadow: 0 0 0 2px rgba(251,191,36,.35); }
  .cc-toggle.on { color: var(--sc-tone-6); background: rgba(252,211,77,.85); border-color: rgba(252,211,77,.9); font-weight: 700; }
  .cc-leaves { display: flex; flex-direction: column; gap: 4px; max-height: 210px; overflow-y: auto; padding-right: 4px; scrollbar-width: thin; scrollbar-color: rgba(251,191,36,.4) transparent; }
  .cc-leaves::-webkit-scrollbar { width: 8px; }
  .cc-leaves::-webkit-scrollbar-track { background: rgba(8,8,11,.5); border-radius: 4px; }
  .cc-leaves::-webkit-scrollbar-thumb { background: rgba(251,191,36,.34); border-radius: 4px; }
  .cc-leaves::-webkit-scrollbar-thumb:hover { background: rgba(251,191,36,.66); }
  .cc-leaf { display: grid; grid-template-columns: 1fr auto; gap: 3px 8px; padding: 7px 9px; border-radius: 6px; border: 1px solid rgba(251,191,36,.14); background: rgba(3,3,5,.6); transition: border-color .15s ease; }
  .cc-leaf:hover { border-color: rgba(251,191,36,.34); }
  .cc-leaf-k { font-family: 'JetBrains Mono', monospace; font-size: 9px; color: rgba(240,228,204,.92); word-break: break-all; }
  .cc-leaf-t { font-family: 'JetBrains Mono', monospace; font-size: 6.5px; letter-spacing: .1em; color: var(--warn-soft); align-self: start; }
  .cc-leaf-v { grid-column: 1 / -1; font-family: 'JetBrains Mono', monospace; font-size: 9px; line-height: 1.55; color: rgba(190,178,152,.8); word-break: break-all; }

  .cc-standing { display: flex; flex-direction: column; gap: 9px; padding: 11px; border-radius: 9px; border: 1px solid rgba(52,211,153,.3); border-left: 2px solid var(--ok-emerald); background: rgba(52,211,153,.06); animation: cc-slide .22s ease both; }
  .cc-standing.spent { border-color: rgba(248,113,113,.34); border-left-color: var(--bad-soft); background: rgba(248,113,113,.07); }
  .cc-standing.dead { border-color: rgba(251,191,36,.34); border-left-color: var(--warn-hi); background: rgba(251,191,36,.07); }
  .cc-verdict { display: inline-flex; align-items: center; gap: 8px; font-family: 'JetBrains Mono', monospace; font-size: 9px; letter-spacing: .16em; color: var(--ok-mint); }
  .cc-standing.spent .cc-verdict { color: var(--bad-pale); }
  .cc-standing.dead .cc-verdict { color: var(--warn-soft); }
  .cc-dot { width: 7px; height: 7px; border-radius: 50%; background: currentColor; box-shadow: 0 0 9px currentColor; animation: cc-breathe 2s ease-in-out infinite; }
  .cc-facts { display: flex; flex-direction: column; gap: 5px; margin: 0; }
  .cc-fact { display: flex; align-items: baseline; justify-content: space-between; gap: 10px; }
  .cc-fact dt { font-family: 'JetBrains Mono', monospace; font-size: 6.5px; letter-spacing: .14em; color: rgba(190,178,152,.72); flex: none; }
  .cc-fact dd { margin: 0; font-family: 'JetBrains Mono', monospace; font-size: 9.5px; color: rgba(244,234,212,.94); text-align: right; word-break: break-all; font-variant-numeric: tabular-nums; }
  .cc-fact dd.warn { color: var(--warn-soft); }

  .cc-receipt { display: flex; flex-direction: column; gap: 8px; padding: 11px; border-radius: 9px; border: 1px solid rgba(167,139,250,.32); border-left: 2px solid var(--violet-mid); background: rgba(167,139,250,.07); animation: cc-slide .22s ease both; }
  .cc-receipt-k { font-family: 'JetBrains Mono', monospace; font-size: 7.5px; letter-spacing: .18em; color: var(--sc-violet-85-2); }

  .cc-empty { padding: 16px 12px; text-align: center; border-radius: 9px; border: 1px dashed rgba(251,191,36,.26); background: rgba(251,191,36,.04); }
  .cc-empty-k { display: block; font-family: 'JetBrains Mono', monospace; font-size: 7.5px; letter-spacing: .18em; color: rgba(252,211,77,.85); margin-bottom: 5px; }
  .cc-empty-b { margin: 0 auto; max-width: 300px; font-size: 10px; line-height: 1.6; color: rgba(200,188,164,.74); }

  @keyframes cc-breathe { 0%,100% { opacity: .45; } 50% { opacity: 1; } }
  @keyframes cc-slide { from { opacity: 0; transform: translateY(5px); } to { opacity: 1; transform: none; } }

  @media (max-width: 1100px) { .cc-grid { grid-template-columns: 1fr 1fr; } }
  @media (max-width: 720px) {
    .cc { padding: 14px; }
    .cc-grid { grid-template-columns: 1fr; }
    .cc-head { flex-direction: column; align-items: stretch; }
    .cc-title { font-size: 17px; }
    .cc-fact { flex-direction: column; gap: 2px; }
    .cc-fact dd { text-align: left; }
  }

  @media (prefers-reduced-motion: reduce) {
    .cc-pulse, .cc-dot { animation: none; opacity: .95; }
    .cc-flash, .cc-refuse, .cc-minted, .cc-standing, .cc-receipt { animation: none; }
    .cc-card, .cc-reset, .cc-pre, .cc-go, .cc-mini, .cc-toggle, .cc-leaf, .cc-input, .cc-sel, .cc-range::-webkit-slider-thumb { transition: none; }
    .cc-reset:active, .cc-pre:active, .cc-go:hover:not(:disabled), .cc-go:active:not(:disabled), .cc-mini:active, .cc-range::-webkit-slider-thumb:hover { transform: none; }
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }
</style>