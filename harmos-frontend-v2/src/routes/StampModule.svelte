<script lang="ts">
  import ProvChip from "../components/ProvChip.svelte";
  import { onMount } from "svelte";
  import { declaredKeyClass } from "../lib/evidence";
  import SignInGate from "../components/SignInGate.svelte";
  import { gateway } from "../lib/api";
  import { HarmosApiError } from "../lib/apiError.js";
  import EvidenceBadge from "../components/EvidenceBadge.svelte";
  import { isMldsaPublicKeyHex } from "../lib/mldsaKey.js";
import ActionRefusal from "../components/ActionRefusal.svelte";

  type Any = Record<string, unknown>;
  interface Twin {
    twin_id: string; asset_name: string; asset_type: string; status: string;
    jurisdiction: string; owner_public_key: string; registered_at: string;
    attestation_signature?: string; puf_fingerprint?: string; metadata_hash?: string;
  }
  interface Escrow {
    escrow_id: string; twin_id: string; status: string; amount_usd: number;
    currency: string; buyer_pubkey: string; seller_pubkey: string;
    signatures_count: number; quorum_reached: boolean;
  }

  let twins = $state<Twin[]>([]);
  let refusal = $state<{ label: string; message: string } | null>(null);
  let escrows = $state<Escrow[]>([]);
  let pipeline = $state<Any | null>(null);
  let loading = $state(true);
  let twinsLive = $state(false);
  let escrowLive = $state(false);

  let assetName = $state("");
  let assetType = $state("PHYSICAL_COMMODITY");
  let ownerKey = $state("");
  let jurisdiction = $state("CH-ZURICH");
  let regMsg = $state("");
  let regBusy = $state(false);

  let escTwin = $state("");
  let escAmount = $state(0);
  let escBuyer = $state("");
  let escSeller = $state("");
  let escMsg = $state("");
  let escBusy = $state(false);

  let verifyMsg = $state<Record<string, string>>({});
  let verifyOk = $state<Record<string, boolean>>({});

  const ASSET_TYPES = ["PHYSICAL_COMMODITY", "LUXURY_COLLECTIBLE", "REAL_ESTATE_DEED", "SOVEREIGN_IP", "AI_DATASET_MODEL", "AEROSPACE_COMPONENT"];

  async function load(): Promise<void> {
    loading = true;
    try { const s = await gateway.stamp.status().catch((e) => { refusal = { label: "STATUS", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Any; pipeline = (s.pipeline_status ?? null) as Any; } catch { pipeline = null; }
    try { const t = await gateway.stamp.twins().catch((e) => { refusal = { label: "TWINS", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Any; twins = (t.twins ?? []) as Twin[]; twinsLive = true; } catch { twinsLive = false; }
    try { const c = await gateway.stamp.escrowList().catch((e) => { refusal = { label: "ESCROW LIST", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Any; escrows = (c.contracts ?? []) as Escrow[]; escrowLive = true; } catch { escrowLive = false; }
    loading = false;
  }

  async function registerTwin(): Promise<void> {
    regMsg = "";
    if (!assetName.trim()) { regMsg = "asset name required"; return; }
    if (!isMldsaPublicKeyHex(ownerKey)) { regMsg = "owner key must be exactly 5184 lowercase hex (ML-DSA-87)"; return; }
    regBusy = true;
    try {
      await gateway.stamp.createTwin({ asset_name: assetName.trim(), asset_type: assetType, owner_pubkey: ownerKey, jurisdiction }).catch((e) => { refusal = { label: "CREATE TWIN", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
      regMsg = "TWIN REGISTERED ✓"; assetName = ""; ownerKey = ""; await load();
    } catch (e) { regMsg = e instanceof HarmosApiError && e.status === 503 ? "Verification unavailable: verifier not qualified." : e instanceof Error ? e.message : "registration refused"; }
    regBusy = false;
  }

  async function verifyTwin(id: string): Promise<void> {
    try {
      const v = await gateway.stamp.verify(id).catch((e) => { refusal = { label: "VERIFY", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Any;
      const ok = v.is_valid === true && typeof v.digest_algorithm === "string" && v.digest_algorithm.length > 0;
      verifyOk = { ...verifyOk, [id]: ok };
      verifyMsg = { ...verifyMsg, [id]: ok ? "BINDING VALID ✓" : v.is_valid === true ? "REFUSED — digest_algorithm missing" : `INVALID — ${String(v.message ?? "")}` };
    } catch (e) {
      verifyOk = { ...verifyOk, [id]: false };
      verifyMsg = { ...verifyMsg, [id]: (e as { status?: number }).status === 401 ? "UNVERIFIED — SIGNED OUT, SIGN IN" : "UNVERIFIED — gateway unreachable" };
    }
  }

  async function createEscrow(): Promise<void> {
    escMsg = "";
    if (!escTwin.trim() || escAmount <= 0) { escMsg = "twin id + positive amount required"; return; }
    if (!isMldsaPublicKeyHex(escBuyer) || !isMldsaPublicKeyHex(escSeller)) { escMsg = "buyer and seller keys must be 5184 lowercase hex"; return; }
    escBusy = true;
    try {
      await gateway.stamp.escrowCreate({ twin_id: escTwin.trim(), amount_usd: escAmount, buyer_pubkey: escBuyer, seller_pubkey: escSeller }).catch((e) => { refusal = { label: "ESCROW CREATE", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
      escMsg = "ESCROW CREATED ✓"; escTwin = ""; escAmount = 0; escBuyer = ""; escSeller = ""; await load();
    } catch (e) { escMsg = e instanceof HarmosApiError && e.status === 503 ? "Escrow verification unavailable: verifier not qualified." : e instanceof Error ? e.message : "escrow refused"; }
    escBusy = false;
  }

  onMount(() => void load());
</script>

<div class="stamp-page">
  {#if refusal}<ActionRefusal label={refusal.label} message={refusal.message} dismiss={() => (refusal = null)} state="NOTHING CHANGED" />{/if}
  <SignInGate />
  <header class="st-header">
    <div class="st-badge mono">ATTESTATION <ProvChip source={loading ? "sim" : twinsLive ? "live" : "mock"} /></div>
    <h1 class="st-title font-display">Stamp</h1>
    <p class="st-desc">Bind physical shipments to tamper-evident tags and signed custody receipts. Digital twins of physical assets carry post-quantum ML-DSA-87 attestations and zero-custody multisig escrow.</p>
    <div class="st-status mono">
      {#if pipeline}<span class="st-live">PIPELINE LIVE</span>{:else}<span class="st-off">PIPELINE UNREACHABLE</span>{/if}
      <span>{twins.length} twins</span><span>{escrows.length} escrows</span>
    </div>
  </header>
<p class="harmos-plain-sub" data-plain-subtitle="1">Digital Seals (Stamp) — lock shipment details, documents, or photos with a timestamped seal.</p>


  <div class="st-grid">
    <section class="st-panel">
      <div class="st-panel-head">
        <h2 class="mono">DIGITAL TWINS</h2>
        <span class="st-src mono" class:live={twinsLive}>{twinsLive ? "LIVE" : "OFFLINE"}</span>
      </div>

      {#if loading}
        <div class="st-empty" aria-busy="true"><span class="st-cube spin" aria-hidden="true"></span><p>Reading the twin registry…</p></div>
      {:else if twins.length === 0}
        <div class="st-empty">
          <span class="st-cube" aria-hidden="true"><i></i><i></i><i></i></span>
          <p class="st-empty-title">No twins yet</p>
          <p class="st-empty-sub">Register the first physical asset. Its binding is signed with an ML-DSA-87 attestation (PUF fingerprint binding is IN BUILD).</p>
        </div>
      {:else}
        <div class="st-list">
          {#each twins as t (t.twin_id)}
            <div class="st-row">
              <div class="st-row-main">
                <span class="st-name">{t.asset_name}</span>
                <span class="st-id mono">{t.twin_id}</span>
                <span class="st-meta mono">{t.asset_type} · {t.jurisdiction} · {t.status}</span>
              </div>
              <div class="st-row-side">
                {#if t.attestation_signature && verifyOk[t.twin_id]}
                  <EvidenceBadge label="MLDSA87" recordClass="REAL" keyClass={declaredKeyClass(t)} verification="verified" />
                {:else}
                  <EvidenceBadge label="NONE" recordClass="REAL" keyClass={declaredKeyClass(t)} verification="unverified" />
                {/if}
                <button class="st-btn mono" type="button" onclick={() => verifyTwin(t.twin_id)}>VERIFY</button>
              </div>
              {#if verifyMsg[t.twin_id]}<p class="st-verify mono" class:ok={verifyOk[t.twin_id]}>{verifyMsg[t.twin_id]}</p>{/if}
            </div>
          {/each}
        </div>
      {/if}

      <div class="st-form">
        <h3 class="mono">REGISTER TWIN</h3>
        <input class="st-input mono" bind:value={assetName} placeholder="asset name" aria-label="asset name" />
        <select class="st-input mono" bind:value={assetType} aria-label="asset type">
          {#each ASSET_TYPES as a (a)}<option value={a}>{a}</option>{/each}
        </select>
        <input class="st-input mono" bind:value={jurisdiction} placeholder="jurisdiction" aria-label="jurisdiction" />
        <textarea class="st-input mono st-key" bind:value={ownerKey} placeholder="owner public key: 5184 lowercase hex (ML-DSA-87)" aria-label="owner public key"></textarea>
        <button class="st-btn primary mono" type="button" onclick={registerTwin} disabled={regBusy}>{regBusy ? "SEALING…" : "REGISTER TWIN"}</button>
        {#if regMsg}<p class="st-msg mono" class:ok={regMsg.includes("✓")}>{regMsg}</p>{/if}
      </div>
    </section>

    <section class="st-panel">
      <div class="st-panel-head">
        <h2 class="mono">MULTISIG ESCROW</h2>
        <span class="st-src mono" class:live={escrowLive}>{escrowLive ? "LIVE" : "OFFLINE"}</span>
      </div>

      {#if loading}
        <div class="st-empty" aria-busy="true"><span class="st-vault spin" aria-hidden="true"></span><p>Reading escrow contracts…</p></div>
      {:else if escrows.length === 0}
        <div class="st-empty">
          <span class="st-vault" aria-hidden="true"><i></i></span>
          <p class="st-empty-title">No escrow contracts</p>
          <p class="st-empty-sub">Open a zero-custody escrow against a twin. Funds release only when the buyer, seller, and attestor quorum signs.</p>
        </div>
      {:else}
        <div class="st-list">
          {#each escrows as c (c.escrow_id)}
            <div class="st-row">
              <div class="st-row-main">
                <span class="st-name mono">{c.escrow_id}</span>
                <span class="st-meta mono">twin {c.twin_id} · {c.status}</span>
              </div>
              <div class="st-row-side">
                <span class="st-amount mono">{c.amount_usd.toLocaleString()} {c.currency}</span>
                <span class="st-quorum mono" class:ok={c.quorum_reached}>{c.signatures_count} sigs · {c.quorum_reached ? "QUORUM ✓" : "PENDING"}</span>
              </div>
            </div>
          {:else}
      <div class="hx-empty mono">NO ESCROWS SERVED</div>
    {/each}
        </div>
      {/if}

      <div class="st-form">
        <h3 class="mono">OPEN ESCROW</h3>
        <input class="st-input mono" bind:value={escTwin} placeholder="twin id" aria-label="twin id" />
        <input class="st-input mono" type="number" min="1" bind:value={escAmount} placeholder="amount USD" aria-label="amount" />
        <textarea class="st-input mono st-key" bind:value={escBuyer} placeholder="buyer public key: 5184 hex" aria-label="buyer key"></textarea>
        <textarea class="st-input mono st-key" bind:value={escSeller} placeholder="seller public key: 5184 hex" aria-label="seller key"></textarea>
        <button class="st-btn primary mono" type="button" onclick={createEscrow} disabled={escBusy}>{escBusy ? "OPENING…" : "OPEN ESCROW"}</button>
        {#if escMsg}<p class="st-msg mono" class:ok={escMsg.includes("✓")}>{escMsg}</p>{/if}
      </div>
    </section>
  </div>
</div>


<p class="a11y-status" role="status" aria-live="polite">{#if loading}Loading…{:else}{#if twins.length}{twins.length} items loaded.{:else}No items.{/if}{/if}</p>
<style>
  .stamp-page { min-height: 100vh; padding: 30px clamp(16px, 4vw, 48px) 80px; background: radial-gradient(800px 400px at 20% -10%, rgb(var(--pal-3080ff) / 0.08), transparent 60%), var(--bg-deep); color: var(--ink); }
  .st-header { margin-bottom: 24px; }
  .st-badge { display: inline-block; font-size: 8px; letter-spacing: 0.22em; color: var(--proof); border: 1px solid var(--proof); padding: 4px 9px; border-radius: 999px; margin-bottom: 10px; }
  .st-title { font-size: clamp(24px, 4vw, 40px); letter-spacing: 0.08em; }
  .st-desc { color: var(--ink-dim); max-width: 640px; margin-top: 8px; }
  .st-status { display: flex; gap: 16px; margin-top: 12px; font-size: 9px; letter-spacing: 0.14em; color: var(--ink-faint); }
  .st-live { color: var(--intel); } .st-off { color: var(--amber); }
  .st-grid { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 20px; align-items: start; }
  .st-panel { background: var(--glass-bg); border: 1px solid var(--line); border-radius: 14px; padding: 18px; backdrop-filter: blur(var(--glass-blur)); }
  .st-panel-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 14px; }
  h2 { font-size: 13px; letter-spacing: 0.16em; }
  .st-src { font-size: 8px; letter-spacing: 0.14em; color: var(--amber); border: 1px solid var(--amber); padding: 3px 7px; border-radius: 999px; }
  .st-src.live { color: var(--intel); border-color: var(--intel); }
  .st-empty { display: grid; place-items: center; gap: 10px; text-align: center; padding: 36px 16px; border: 1px dashed var(--line-strong); border-radius: 12px; color: var(--ink-dim); }
  .st-empty-title { color: var(--ink); font-size: 13px; }
  .st-empty-sub { font-size: 11px; max-width: 320px; }
  .st-cube { position: relative; width: 46px; height: 46px; transform: rotate(45deg); border: 1px solid var(--proof); box-shadow: 0 0 18px var(--proof-glow); transition: transform 0.6s ease; }
  .st-cube i { position: absolute; inset: 6px; border: 1px solid rgb(var(--pal-4aeff7) / 0.4); }
  .st-cube i:nth-child(2) { inset: 12px; } .st-cube i:nth-child(3) { inset: 18px; background: var(--proof-dim); }
  .st-vault { position: relative; width: 46px; height: 46px; border-radius: 50%; border: 2px solid var(--amber); box-shadow: 0 0 18px var(--amber-glow); }
  .st-vault i { position: absolute; inset: 12px; border-radius: 50%; border: 1px solid var(--amber); }
  .spin { animation: none; opacity: 0.7; }
  .st-list { display: grid; gap: 10px; }
  .st-row { border: 1px solid var(--line); border-radius: 10px; padding: 12px; display: grid; gap: 8px; transition: border-color 0.2s ease, box-shadow 0.2s ease; }
  .st-row:hover { border-color: var(--proof); box-shadow: 0 0 14px var(--proof-glow); }
  .st-row-main { display: grid; gap: 3px; }
  .st-name { font-size: 13px; color: var(--ink); }
  .st-id { font-size: 8px; color: var(--ink-faint); }
  .st-meta { font-size: 8px; letter-spacing: 0.1em; color: var(--ink-dim); }
  .st-row-side { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
  .st-amount { font-size: 12px; color: var(--proof); }
  .st-quorum { font-size: 8px; letter-spacing: 0.12em; color: var(--amber); }
  .st-quorum.ok { color: var(--intel); }
  .st-verify { font-size: 8px; letter-spacing: 0.12em; color: var(--amber); }
  .st-verify.ok { color: var(--intel); }
  .st-btn { font: inherit; font-size: 8px; letter-spacing: 0.14em; color: var(--ink-dim); background: var(--bg-raise); border: 1px solid var(--line-strong); border-radius: 7px; padding: 7px 10px; cursor: pointer; transition: color 0.2s, border-color 0.2s, box-shadow 0.2s; }
  .st-btn:hover:not(:disabled) { color: var(--proof); border-color: var(--proof); box-shadow: 0 0 12px var(--proof-glow); }
  .st-btn:disabled { opacity: 0.5; cursor: not-allowed; }
  .st-btn.primary { color: var(--bg-deep); background: linear-gradient(135deg, var(--proof), rgb(var(--pal-3080ff))); border-color: transparent; font-weight: 700; }
  .st-form { margin-top: 16px; border-top: 1px solid var(--line); padding-top: 14px; display: grid; gap: 8px; }
  h3 { font-size: 9px; letter-spacing: 0.18em; color: var(--ink-faint); }
  .st-input { width: 100%; background: var(--bg-raise); border: 1px solid var(--line); border-radius: 8px; color: var(--ink); padding: 9px 11px; font-size: 11px; transition: border-color 0.2s, box-shadow 0.2s; }
  .st-input:focus { outline: none; border-color: var(--proof); box-shadow: 0 0 0 1px var(--proof); }
  .st-key { resize: vertical; min-height: 54px; font-size: 9px; word-break: break-all; }
  .st-msg { font-size: 9px; letter-spacing: 0.12em; color: var(--amber); }
  .st-msg.ok { color: var(--intel); }
  @media (max-width: 900px) { .st-grid { grid-template-columns: 1fr; } }
  @media (prefers-reduced-motion: reduce) { .stamp-page *, .stamp-page *::before, .stamp-page *::after { transition: none !important; } }
  /* ── honest empty state ── */
  .hx-empty { display:flex; align-items:center; justify-content:center; gap:7px;
    padding:16px 10px; font-size:8.5px; letter-spacing:0.18em; text-align:center;
    color:rgba(122,160,210,0.55); border:1px dashed rgba(122,160,210,0.22); border-radius:7px;
    background:repeating-linear-gradient(135deg, rgba(122,160,210,0.035) 0 6px, transparent 6px 12px); }

  /* reduced-motion guard */
  @media (prefers-reduced-motion: reduce) {
    .spin { animation: none; }
  }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
