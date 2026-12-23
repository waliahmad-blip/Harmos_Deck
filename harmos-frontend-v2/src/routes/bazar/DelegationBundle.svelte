<script lang="ts">
  import ProvChip from "../../components/ProvChip.svelte";
  // AUTHORIZED SIGNERS — public delegated signer records from the gateway.
  // HONESTY: this client pins no Genesis root, so it can never claim the
  // delegation is verified. It shows the records and says the root is not
  // pinned here. The endpoint does not serve the root; pinning is out of band.
  import { onMount } from "svelte";
  import { gateway } from "../../lib/api";

  type Rec = Record<string, unknown>;
  interface Signer {
    key_id: string; key_class: string; realm: string; sequence: number;
    valid_from: string; valid_until: string; status: string;
    public_key_hex: string; signature_hex: string; body_json: string;
  }

  let rows = $state<Signer[]>([]);
  let loading = $state(true);
  let err = $state("");
  let retryAt = $state(0);
  let nowTs = $state(Date.now());
  let tick: ReturnType<typeof setInterval> | null = null;

  const retryIn = $derived(Math.max(0, Math.ceil((retryAt - nowTs) / 1000)));
  const limited = $derived(retryIn > 0);

  function s(v: unknown, fb = "—"): string {
    return v === null || v === undefined || v === "" ? fb : String(v);
  }
  function tail(v: unknown): string {
    const h = String(v ?? "");
    return h.length > 20 ? `${h.slice(0, 10)}…${h.slice(-8)}` : (h || "—");
  }

  function onRate(e: Event): void {
    const d = (e as CustomEvent).detail as { retryAfterS?: number } | undefined;
    const secs = Number(d?.retryAfterS ?? 60);
    retryAt = Date.now() + (Number.isFinite(secs) && secs > 0 ? secs : 60) * 1000;
  }

  async function load(): Promise<void> {
    if (limited) return;
    loading = true; err = "";
    try {
      const r = (await gateway.bazar.signers()) as Rec;
      const list = (r.signers ?? r.records ?? r.delegations ?? []) as unknown[];
      rows = (Array.isArray(list) ? list : []).map((x) => {
        const o = x as Rec;
        return {
          key_id: s(o.key_id),
          key_class: s(o.key_class ?? o.keyclass),
          realm: s(o.realm_scope ?? o.realm ?? o.scope),
          sequence: Number(o.sequence ?? o.seq ?? 0),
          valid_from: s(o.valid_from ?? o.not_before),
          valid_until: s(o.valid_until ?? o.not_after ?? o.expires_at),
          status: s(o.status),
          public_key_hex: String(o.public_key_hex ?? o.public_key ?? ""),
          signature_hex: String(o.delegation_signature_hex ?? o.signature_hex ?? o.signature ?? ""),
          body_json: String(o.delegation_body_json ?? o.body_json ?? ""),
        };
      });
      retryAt = 0;
    } catch (e) {
      const msg = e instanceof Error ? e.message : String(e);
      if (/429|rate/i.test(msg)) {
        if (!retryAt) retryAt = Date.now() + 60_000;
        err = "rate limited: 60 requests per minute per tenant (per IP when signed out)";
      } else {
        err = msg || "the signer bundle did not answer";
      }
      rows = [];
    } finally { loading = false; }
  }

  onMount(() => {
    window.addEventListener("harmos-rate-limit", onRate as EventListener);
    tick = setInterval(() => (nowTs = Date.now()), 1000);
    void load();
    return () => {
      window.removeEventListener("harmos-rate-limit", onRate as EventListener);
      if (tick) clearInterval(tick);
    };
  });
</script>

<section class="db-panel" aria-label="Delegated signers">
  <header class="db-head">
    <div>
      <h3 class="db-title">DELEGATED SIGNERS <ProvChip source={loading ? "sim" : err ? "mock" : "live"} /></h3>
      <span class="db-sub">GET /v1/bazar/signers · public · 60/min/IP</span>
    </div>
    <button class="db-btn" type="button" onclick={() => void load()} disabled={loading || limited}>
      {limited ? `RETRY IN ${retryIn}s` : loading ? "LOADING…" : "REFRESH"}
    </button>
  </header>
<p class="harmos-plain-sub" data-plain-subtitle="1">Give a helper limited access without sharing your password.</p>


  <div class="db-rootnote" role="note">
    <span class="db-dot" aria-hidden="true"></span>
    <span>
      <b>delegation present; root not pinned in this client</b> — this endpoint does not
      serve the Genesis root. Verification requires a root you pinned yourself, out of band.
    </span>
  </div>

  {#if err}
    <div class="db-err" role="alert">{err}{#if limited} · retry available in {retryIn}s{/if}</div>
  {/if}

  {#if loading && rows.length === 0}
    <div class="db-empty">Loading signer records…</div>
  {:else if rows.length === 0}
    <div class="db-empty">No delegated signer records were served.</div>
  {:else}
    <ul class="db-list">
      {#each rows as r (r.key_id)}
        <li class="db-row">
          <div class="db-rowtop">
            <span class="db-kid">{r.key_id}</span>
            <span class="db-class" data-class={r.key_class.toLowerCase()}>{r.key_class.toUpperCase()}</span>
            <span class="db-status">{r.status.toUpperCase()}</span>
          </div>
          <div class="db-kv"><span>REALM</span><b>{r.realm}</b></div>
          <div class="db-kv"><span>SEQUENCE</span><b>{r.sequence}</b></div>
          <div class="db-kv"><span>VALID</span><b>{r.valid_from} → {r.valid_until}</b></div>
          <div class="db-kv"><span>PUBKEY</span><b class="db-hash" title={r.public_key_hex}>{tail(r.public_key_hex)}</b></div>
          <div class="db-kv"><span>SIGNATURE</span><b class="db-hash" title={r.signature_hex}>{tail(r.signature_hex)}</b></div>
          <div class="db-kv"><span>SIGNED BODY</span><b class="db-body" title={r.body_json}>{r.body_json ? tail(r.body_json) : "—"}</b></div>
          <div class="db-unverified">signature present · not verified here</div>
        </li>
      {/each}
    </ul>
  {/if}
</section>


<p class="a11y-status" role="status" aria-live="polite">{#if err}err{/if}</p>
<style>
  .db-panel { display: flex; flex-direction: column; gap: 12px; padding: 16px 18px; border-radius: 14px;
    border: 1px solid rgba(122,160,210,0.16); background: linear-gradient(165deg, rgba(13,21,34,0.6), rgba(5,9,15,0.9)); }
  .db-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
  .db-title { margin: 0; font-family: 'JetBrains Mono', monospace; font-size: 11px; font-weight: 700; letter-spacing: 0.2em; color: var(--ink-hi); }
  .db-sub { display: block; margin-top: 4px; font-family: 'JetBrains Mono', monospace; font-size: 8px; letter-spacing: 0.12em; color: rgba(122,160,210,0.55); }
  .db-btn { font: inherit; font-family: 'JetBrains Mono', monospace; font-size: 9px; font-weight: 700; letter-spacing: 0.14em;
    color: var(--acc-soft); background: transparent; border: 1px solid rgba(103,232,249,0.4); border-radius: 8px; padding: 8px 13px; cursor: pointer; transition: all 0.2s; }
  .db-btn:hover:not(:disabled) { box-shadow: 0 0 14px rgba(0,229,255,0.22); border-color: var(--acc-soft); }
  .db-btn:disabled { opacity: 0.45; cursor: not-allowed; }
  .db-rootnote { display: flex; gap: 10px; align-items: flex-start; padding: 11px 13px; border-radius: 10px;
    border: 1px solid rgba(245,158,11,0.4); background: rgba(245,158,11,0.08);
    font-size: 11px; line-height: 1.55; color: var(--sc-tone-75); }
  .db-rootnote b { color: var(--warn-hi); }
  .db-dot { flex: none; width: 7px; height: 7px; margin-top: 5px; border-radius: 50%; background: var(--aegis); box-shadow: 0 0 8px rgba(245,158,11,0.7); }
  .db-err { font-family: 'JetBrains Mono', monospace; font-size: 9.5px; line-height: 1.5; color: var(--bad-pale);
    border: 1px solid rgba(239,68,68,0.45); background: rgba(239,68,68,0.08); border-radius: 9px; padding: 9px 12px; }
  .db-empty { font-family: 'JetBrains Mono', monospace; font-size: 10px; color: rgba(122,160,210,0.5); padding: 16px 4px; }
  .db-list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 9px; }
  .db-row { display: flex; flex-direction: column; gap: 5px; padding: 12px 14px; border-radius: 11px;
    border: 1px solid rgba(122,160,210,0.14); background: rgba(13,21,32,0.5); }
  .db-rowtop { display: flex; align-items: center; gap: 9px; flex-wrap: wrap; margin-bottom: 3px; }
  .db-kid { font-family: 'JetBrains Mono', monospace; font-size: 10.5px; color: var(--ink-hi); word-break: break-all; }
  .db-class, .db-status { font-family: 'JetBrains Mono', monospace; font-size: 7.5px; font-weight: 700; letter-spacing: 0.14em; padding: 3px 8px; border-radius: 999px; }
  .db-class { color: var(--ok-soft); border: 1px solid rgba(34,197,94,0.45); background: rgba(34,197,94,0.1); }
  .db-class[data-class="dev"], .db-class[data-class="test"] { color: var(--sc-violet-4-2); background: linear-gradient(90deg,var(--warn-hi),var(--aegis)); border-color: transparent; }
  .db-status { color: var(--sc-azure-70); border: 1px solid rgba(122,160,210,0.3); }
  .db-kv { display: flex; justify-content: space-between; gap: 12px; font-family: 'JetBrains Mono', monospace; font-size: 9.5px; }
  .db-kv span { color: rgba(122,160,210,0.55); font-size: 7.5px; letter-spacing: 0.16em; }
  .db-kv b { color: var(--sc-azure-82-2); font-weight: 600; text-align: right; word-break: break-all; }
  .db-hash { color: var(--acc-soft) !important; font-variant-numeric: tabular-nums; cursor: help; }
  .db-body { color: var(--sc-azure-70) !important; font-size: 9px; cursor: help; }
  .db-unverified { margin-top: 4px; font-family: 'JetBrains Mono', monospace; font-size: 7.5px; letter-spacing: 0.12em; color: var(--warn-hi); }
  @media (max-width: 560px) { .db-panel { padding: 13px; } .db-kv { flex-direction: column; gap: 2px; } .db-kv b { text-align: left; } }

  /* Reduced motion: durations collapse rather than vanish, so animationend
     still fires and nothing that waits on it hangs. */
  @media (prefers-reduced-motion: reduce) {
    *, *::before, *::after {
      animation-duration: .001ms !important;
      animation-iteration-count: 1 !important;
      transition-duration: .001ms !important;
      scroll-behavior: auto !important;
    }
  }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); clip-path: inset(50%); white-space: nowrap; }
</style>
