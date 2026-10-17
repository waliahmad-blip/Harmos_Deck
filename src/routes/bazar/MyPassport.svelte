<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // MyPassport — the m05/m15 self-view (6/26 · #/bazar/me)
  // The unmasked passport: it's yours. Seal quota, notification channel,
  // tier, the works — plus the doors to edit, settings, and the inbox.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bz, bzToken, fmtTs, errLine } from "../../lib/bazar.svelte";
  import VerdictBadge from "./w/VerdictBadge.svelte";
  import TrustTags from "./w/TrustTags.svelte";
  import ObserverVeil from "./ObserverVeil.svelte";

  interface Signal {
    notification_id: string; deal_id?: string | null; event_type: string;
    body: string; status: string; created_at?: number; sent_at?: number;
    receipt?: { echo?: boolean } | null;
  }

  // Phase 23 — herald machine keys (hmk_) for the public proxy plane.
  interface MachineKey {
    key_id: string; key_prefix: string; label: string; is_active: boolean;
    created_at?: number; last_used_at?: number;
    calls_total?: number; tokens_total?: number;
  }

  let me = $state<Record<string, any> | null>(null);
  let err = $state("");
  let loading = $state(true);
  let signals = $state<Signal[]>([]);
  let signalsErr = $state("");
  let keys = $state<MachineKey[]>([]);
  let keysErr = $state("");
  let keyLabel = $state("");
  let mintBusy = $state(false);
  let mintErr = $state("");
  let freshKey = $state("");      // shown ONCE, then cleared from state
  let freshCopied = $state(false);
  let revokeBusy = $state("");
  // OBSERVER SEAM (phase 20): no token renders the passport's frame behind
  // the veil instead of bouncing to the phone gate.
  const observer = !bzToken();

  const herald = $derived(me?.herald ?? me ?? {});

  // Drop 6: the signal log — what the marketplace told you and whether
  // it arrived. DROPPED rows are shown too: silence was a decision.
  const SIGNAL_META: Record<string, { label: string; color: string }> = {
    sent:     { label: "SENT",     color: "var(--seal)" },
    pending:  { label: "QUEUED",   color: "var(--intel)" },
    deferred: { label: "QUIET HOURS", color: "var(--amber)" },
    failed:   { label: "FAILED",   color: "var(--alert)" },
    dropped:  { label: "MUTED BY YOU", color: "var(--dim)" },
  };

  onMount(async () => {
    const t = bzToken();
    if (!t) { loading = false; return; }  // observer: the veil stands in
    try {
      me = await gateway.bazar.heraldMe(t);
    } catch (e) {
      err = errLine(e);
      loading = false;
      return;
    }
    loading = false;
    try {
      const res = await gateway.bazar.notifications(t, { limit: 10 });
      signals = (res.items ?? []) as Signal[];
    } catch (e) {
      signalsErr = errLine(e);
    }
    await loadKeys();
  });

  // ── Phase 23: machine keys for the public proxy ─────────────────────
  async function loadKeys(): Promise<void> {
    const t = bzToken();
    if (!t) return;
    try {
      const res = await gateway.proxy.keys(t);
      keys = (res.items ?? []) as MachineKey[];
    } catch (e) {
      keysErr = errLine(e);
    }
  }

  async function mintKey(): Promise<void> {
    const t = bzToken();
    if (!t || mintBusy) return;
    mintBusy = true; mintErr = ""; freshKey = ""; freshCopied = false;
    try {
      const res = await gateway.proxy.keyMint(t, keyLabel.trim() || "default");
      freshKey = String(res.api_key ?? "");
      keyLabel = "";
      await loadKeys();
    } catch (e) {
      mintErr = errLine(e);
    } finally {
      mintBusy = false;
    }
  }

  async function copyFreshKey(): Promise<void> {
    try {
      await navigator.clipboard.writeText(freshKey);
      freshCopied = true;
    } catch { /* clipboard denied — the text stays selectable */ }
  }

  function dismissFreshKey(): void {
    // The row stores only the digest — dismissing is safe; the key is
    // unrecoverable after this and the herald mints a new one if lost.
    freshKey = ""; freshCopied = false;
  }

  async function revokeKey(keyId: string): Promise<void> {
    const t = bzToken();
    if (!t || revokeBusy) return;
    revokeBusy = keyId;
    try {
      await gateway.proxy.keyRevoke(t, keyId);
      await loadKeys();
    } catch (e) {
      keysErr = errLine(e);
    } finally {
      revokeBusy = "";
    }
  }
</script>

{#if loading}
  <div class="bz-empty">READING YOUR PASSPORT…</div>
{:else if observer}
  <div class="mp-grid">
    <section class="bz-panel">
      <h2 class="bz-title">MY PASSPORT</h2>
      <p class="bz-sub">The unmasked passport — Verdict score, seal quota, tier,
        kept-word rate. It is yours; observers see the door, not the herald.</p>
      <ObserverVeil
        plane="MY PASSPORT"
        what="Your herald identity unmasked: the Verdict badge, seal quota, kept-word rate, home realm — plus the doors to edit, settings, and the deal inbox."
        sees={[
          "Your Verdict badge and tier, live from the ledger",
          "Seal quota, kept-word rate, sealed deal count",
          "Your signal log — every marketplace message sealed, even the muted ones",
        ]} />
    </section>
    <div class="mp-side">
      <section class="bz-panel">
        <h3 class="bz-title" style="font-size:12px">HOW THE VERDICT MOVES</h3>
        <p class="mp-law">Sealed deals lift it. Lost disputes cut it. Vouches you hold
          pull it both ways. Nothing else touches it — not you, not a realm owner,
          not the platform. The chain decides.</p>
      </section>
    </div>
  </div>
{:else if err}
  <div class="bz-panel"><div class="bz-err">{err}</div></div>
{:else}
  <div class="mp-grid">
    <section class="bz-panel">
      <div class="mp-head">
        <VerdictBadge score={herald.verdict_score ?? null} label="YOUR VERDICT" size={118} />
        <div>
          <h2 class="bz-title" style="font-size:19px">{herald.display_name ?? "UNNAMED HERALD"}</h2>
          <p class="bz-sub" style="margin-bottom:8px">{herald.trade_focus ?? "Say what you trade — it travels with the passport."}</p>
          <div class="bz-row">
            <span class="bz-chip">TIER {herald.tier ?? 1}</span>
            <span class="bz-chip">{String(herald.status ?? "active").toUpperCase()}</span>
          </div>
          {#if herald.trust}
            <!-- phase 22 — your own tags, unflinching: what the square
                 shows a counterparty about you -->
            <div class="mp-trust"><TrustTags trust={herald.trust} /></div>
          {/if}
        </div>
      </div>
      <dl class="bz-mt">
        <div class="bz-kv"><dt>HERALD ID</dt><dd class="bz-hash">{herald.herald_id}</dd></div>
        <div class="bz-kv"><dt>PHONE</dt><dd>{herald.phone_masked ?? herald.phone_e164 ?? "—"}</dd></div>
        <div class="bz-kv"><dt>SEAL QUOTA</dt><dd>{herald.seal_quota_text ?? `${herald.free_seals_left ?? "—"} free seals left`}</dd></div>
        <div class="bz-kv"><dt>SEALED DEALS</dt><dd>{herald.deal_count ?? 0}</dd></div>
        <div class="bz-kv"><dt>KEPT WORD</dt><dd>{herald.kept_word_pct != null ? `${herald.kept_word_pct}%` : "—"}</dd></div>
        <div class="bz-kv"><dt>HOME REALM</dt><dd>{herald.home_realm_id ?? "genesis"}</dd></div>
        <div class="bz-kv"><dt>ON THE LEDGER SINCE</dt><dd>{fmtTs(herald.created_at)}</dd></div>
      </dl>
      <div class="bz-row bz-mt">
        <button class="bz-btn cyan" data-nav onclick={() => go("/bazar/me/edit")}>EDIT PROFILE</button>
        <button class="bz-btn ghost" data-nav onclick={() => go(`/bazar/herald/${herald.herald_id}`)}>SEE THE PUBLIC VIEW</button>
      </div>
    </section>

    <div class="mp-side">
      <section class="bz-panel">
        <h3 class="bz-title" style="font-size:12px">YOUR DESK</h3>
        <div class="mp-links">
          <button class="mp-link" data-nav onclick={() => go("/bazar/deals")}>DEAL INBOX <span>buying & selling</span></button>
          <button class="mp-link" data-nav onclick={() => go("/bazar/sell")}>POST A LISTING <span>to the square</span></button>
          <button class="mp-link" data-nav onclick={() => go("/bazar/settings")}>NOTIFICATIONS <span>channel & prefs</span></button>
          <button class="mp-link" data-nav onclick={() => go("/bazar/found")}>FOUND A REALM <span>your own law</span></button>
        </div>
      </section>
      <section class="bz-panel">
        <h3 class="bz-title" style="font-size:12px">HOW THE VERDICT MOVES</h3>
        <p class="mp-law">Sealed deals lift it. Lost disputes cut it. Vouches you hold
          pull it both ways. Nothing else touches it — not you, not a realm owner,
          not the platform. The chain decides.</p>
      </section>
      <section class="bz-panel">
        <h3 class="bz-title" style="font-size:12px">MACHINE KEYS — THE PUBLIC PROXY</h3>
        <p class="mp-law" style="margin-top:6px">hmk_ keys let your code call the
          OpenAI-compatible proxy (<span class="bz-hash">/v1/proxy/chat/completions</span>) —
          every call sealed with a receipt anyone can verify. The raw key is shown
          ONCE at mint; only its digest is stored.</p>

        {#if freshKey}
          <div class="mp-freshkey">
            <div class="mp-freshkey-warn">SHOWN ONCE — copy it now. It cannot be recovered.</div>
            <div class="mp-freshkey-row">
              <code class="mp-freshkey-val">{freshKey}</code>
              <button class="bz-btn" onclick={copyFreshKey}>{freshCopied ? "COPIED" : "COPY"}</button>
              <button class="bz-btn ghost" onclick={dismissFreshKey}>DONE</button>
            </div>
          </div>
        {/if}

        <div class="mp-keymint">
          <input class="bz-input" maxlength="80" placeholder="Key label (e.g. my-trading-bot)"
                 bind:value={keyLabel} />
          <button class="bz-btn cyan" onclick={mintKey} disabled={mintBusy}>
            {mintBusy ? "MINTING…" : "+ MINT A KEY"}
          </button>
        </div>
        {#if mintErr}<div class="bz-err">{mintErr}</div>{/if}

        {#if keysErr}
          <div class="bz-err" style="margin-top:10px">{keysErr}</div>
        {:else if keys.length === 0}
          <div class="bz-empty" style="padding:18px 10px">
            NO MACHINE KEYS — the first one opens the sealed proxy to your code.
          </div>
        {:else}
          <div class="mp-keys">
            {#each keys as k (k.key_id)}
              <div class="mp-key" class:mp-key-dead={!k.is_active}>
                <div class="mp-key-top">
                  <span class="bz-hash">{k.key_prefix}…</span>
                  <span class="mp-key-label">{k.label}</span>
                  <span class="mp-key-state" style="color:{k.is_active ? 'var(--seal)' : 'var(--alert)'}">
                    {k.is_active ? "LIVE" : "REVOKED"}
                  </span>
                </div>
                <div class="mp-key-meta">
                  {k.calls_total ?? 0} CALLS · {(k.tokens_total ?? 0).toLocaleString()} TOKENS
                  {#if k.last_used_at} · LAST {fmtTs(k.last_used_at)}{/if}
                </div>
                {#if k.is_active}
                  <button class="bz-btn ghost mp-key-revoke"
                          disabled={revokeBusy === k.key_id}
                          onclick={() => revokeKey(k.key_id)}>
                    {revokeBusy === k.key_id ? "REVOKING…" : "REVOKE"}
                  </button>
                {/if}
              </div>
            {/each}
          </div>
        {/if}
      </section>
      <section class="bz-panel">
        <h3 class="bz-title" style="font-size:12px">RECENT SIGNALS</h3>
        <p class="mp-law" style="margin-top:6px">What the marketplace told you — every
          signal sealed, even the ones your own prefs muted.</p>
        {#if signalsErr}
          <div class="bz-err" style="margin-top:10px">{signalsErr}</div>
        {:else if signals.length === 0}
          <div class="bz-empty" style="padding:22px 10px">
            NO SIGNALS YET — the first deal event on your rooms lands here.
          </div>
        {:else}
          <div class="mp-signals">
            {#each signals as s (s.notification_id)}
              {@const meta = SIGNAL_META[s.status] ?? { label: s.status.toUpperCase(), color: "var(--dim)" }}
              <button class="mp-signal" onclick={() => s.deal_id && go(`/bazar/deal/${s.deal_id}`)}>
                <div class="mp-signal-top">
                  <span class="mp-signal-status" style="color:{meta.color}">{meta.label}</span>
                  {#if s.receipt?.echo}<span class="mp-signal-echo">ECHO · DEV SENDER</span>{/if}
                  <span class="mp-signal-ts">{fmtTs(s.created_at)}</span>
                </div>
                <div class="mp-signal-body">{s.body}</div>
              </button>
            {/each}
          </div>
        {/if}
      </section>
    </div>
  </div>
{/if}

<style>
  .mp-grid { display: grid; grid-template-columns: 1.6fr 1fr; gap: 16px; }
  @media (max-width: 860px) { .mp-grid { grid-template-columns: 1fr; } }
  .mp-head { display: flex; gap: 18px; align-items: center; flex-wrap: wrap; }
  .mp-trust { margin-top: 8px; }
  .mp-side { display: flex; flex-direction: column; gap: 16px; }
  .mp-links { display: flex; flex-direction: column; gap: 8px; margin-top: 12px; }
  .mp-link {
    display: flex; justify-content: space-between; align-items: center; gap: 10px;
    background: rgba(255, 255, 255, 0.02); border: 1px solid var(--line);
    border-radius: 8px; padding: 12px 14px; cursor: pointer;
    color: var(--ink); font-family: inherit; font-size: 11.5px; letter-spacing: 1.5px;
    transition: border-color 0.2s, transform 0.15s;
  }
  .mp-link:hover { border-color: rgba(245, 158, 11, 0.4); transform: translateX(3px); }
  .mp-link span { font-size: 9.5px; color: var(--dim); letter-spacing: 0.8px; }
  .mp-law { font-size: 11.5px; color: var(--dim); line-height: 1.7; margin: 10px 0 0; }
  .mp-signals { display: flex; flex-direction: column; gap: 8px; margin-top: 12px; }
  .mp-signal {
    text-align: left; cursor: pointer; font-family: inherit;
    background: rgba(255, 255, 255, 0.02); border: 1px solid var(--line);
    border-radius: 8px; padding: 10px 12px; color: var(--ink);
    display: flex; flex-direction: column; gap: 5px;
    transition: border-color 0.2s;
  }
  .mp-signal:hover { border-color: rgba(245, 158, 11, 0.35); }
  .mp-signal-top { display: flex; gap: 10px; align-items: center; }
  .mp-signal-status { font-size: 8.5px; letter-spacing: 1.8px; font-weight: 600; }
  .mp-signal-echo { font-size: 8px; letter-spacing: 1.5px; color: var(--amber); }
  .mp-signal-ts { margin-left: auto; font-size: 9.5px; color: var(--dim); }
  .mp-signal-body { font-size: 11px; color: var(--dim); line-height: 1.55; }

  /* ── Phase 23: machine keys panel ─────────────────────────────── */
  .mp-keymint { display: flex; gap: 8px; margin-top: 12px; }
  .mp-keymint .bz-input { flex: 1; }
  .mp-keys { display: flex; flex-direction: column; gap: 8px; margin-top: 12px; }
  .mp-key {
    border: 1px solid var(--line); border-radius: 8px; padding: 10px 12px;
    background: rgba(255, 255, 255, 0.02);
  }
  .mp-key-dead { opacity: 0.55; }
  .mp-key-top { display: flex; gap: 10px; align-items: center; }
  .mp-key-label { font-size: 10px; color: var(--ink); letter-spacing: 0.5px; flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .mp-key-state { font-size: 8px; letter-spacing: 1.6px; font-weight: 600; }
  .mp-key-meta { font-size: 8.5px; letter-spacing: 1px; color: var(--dim); margin-top: 5px; }
  .mp-key-revoke { margin-top: 8px; font-size: 8px; padding: 4px 10px; }
  .mp-freshkey {
    margin-top: 12px; border: 1px solid rgba(245, 158, 11, 0.5);
    border-radius: 8px; padding: 10px 12px;
    background: rgba(245, 158, 11, 0.06);
  }
  .mp-freshkey-warn { font-size: 8.5px; letter-spacing: 1.6px; color: var(--amber); font-weight: 600; margin-bottom: 8px; }
  .mp-freshkey-row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
  .mp-freshkey-val {
    flex: 1; min-width: 200px; font-size: 11px; color: var(--ink);
    word-break: break-all; user-select: all;
  }
</style>
