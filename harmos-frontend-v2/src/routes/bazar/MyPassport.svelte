<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // MyPassport — 5.1A "The Open Passport" (6/26 · #/bazar/me)
  // A booklet lying open on the counter: identity foil-stamped on the
  // left page, live counters on the right — seal quota as punched visa
  // boxes. The desk doors ride as index tabs protruding from the page
  // edge, the way a well-used passport carries its own bookmarks.
  // Motifs unique to this screen: foil double-rule, punched visa boxes,
  // protruding edge tabs. No arch, no thread, no stitches, no ledger
  // gutter — this is a passport, not the deal ledger.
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

  // Visa boxes: one punched square per free seal left, capped at a dozen
  // on the page — the honest count stays in the caption either way.
  const quotaBoxes = $derived(
    Math.max(0, Math.min(12, Number(herald.free_seals_left ?? 0))));

  // The desk doors as page-edge index tabs.
  const TABS = [
    { label: "DEALS",    hint: "buying & selling",    dest: "/bazar/deals" },
    { label: "POST",     hint: "to the square",       dest: "/bazar/sell" },
    { label: "NOTIFY",   hint: "channel & prefs",     dest: "/bazar/settings" },
    { label: "REALM",    hint: "found your own",      dest: "/bazar/found" },
    { label: "EDIT",     hint: "the passport face",   dest: "/bazar/me/edit" },
  ] as const;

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
  <div class="pp-grid">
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
    <div class="pp-side">
      <section class="bz-panel">
        <h3 class="bz-title" style="font-size:12px">HOW THE VERDICT MOVES</h3>
        <p class="pp-law">Sealed deals lift it. Lost disputes cut it. Vouches you hold
          pull it both ways. Nothing else touches it — not you, not a realm owner,
          not the platform. The chain decides.</p>
      </section>
    </div>
  </div>
{:else if err}
  <div class="bz-panel"><div class="bz-err">{err}</div></div>
{:else}
  <!-- ── the open booklet ─────────────────────────────────────────── -->
  <div class="pp-bookwrap">
    <div class="pp-book">
      <div class="pp-spread">
        <!-- left page: the identity, foil-stamped -->
        <div class="pp-page pp-page-l">
          <div class="pp-foil">
            <div class="pp-head">
              <VerdictBadge score={herald.verdict_score ?? null} label="YOUR VERDICT" size={118} />
              <div>
                <h2 class="bz-title" style="font-size:19px">{herald.display_name ?? "UNNAMED HERALD"}</h2>
                <p class="bz-sub" style="margin-bottom:8px">{herald.trade_focus ?? "Say what you trade — it travels with the passport."}</p>
                <div class="bz-row">
                  <span class="bz-chip">TIER {herald.tier ?? 1}</span>
                  <span class="bz-chip">{String(herald.status ?? "active").toUpperCase()}</span>
                </div>
                {#if herald.trust}
                  <div class="pp-trust"><TrustTags trust={herald.trust} /></div>
                {/if}
              </div>
            </div>
            <dl class="bz-mt">
              <div class="bz-kv"><dt>HERALD ID</dt><dd class="bz-hash">{herald.herald_id}</dd></div>
              <div class="bz-kv"><dt>PHONE</dt><dd>{herald.phone_masked ?? herald.phone_e164 ?? "—"}</dd></div>
              <div class="bz-kv"><dt>HOME REALM</dt><dd>{herald.home_realm_id ?? "genesis"}</dd></div>
              <div class="bz-kv"><dt>ON THE LEDGER SINCE</dt><dd>{fmtTs(herald.created_at)}</dd></div>
            </dl>
            <div class="bz-row bz-mt">
              <button class="bz-btn ghost" data-nav onclick={() => go(`/bazar/herald/${herald.herald_id}`)}>SEE THE PUBLIC VIEW</button>
            </div>
          </div>
        </div>

        <div class="pp-seam" aria-hidden="true"></div>

        <!-- right page: the counters, quota punched as visa boxes -->
        <div class="pp-page pp-page-r">
          <span class="bz-label">SEAL QUOTA</span>
          <div class="pp-quota">
            {#each Array(quotaBoxes) as _, i (i)}
              <span class="pp-vbox" style="--i:{i}">✦</span>
            {/each}
            {#if quotaBoxes === 0}
              <span class="pp-vbox-empty">NONE LEFT — seals are earned, not bought</span>
            {/if}
          </div>
          <p class="pp-quota-cap">{herald.seal_quota_text ?? `${herald.free_seals_left ?? "—"} free seals left`}</p>

          <dl class="bz-mt">
            <div class="bz-kv"><dt>SEALED DEALS</dt><dd>{herald.deal_count ?? 0}</dd></div>
            <div class="bz-kv"><dt>KEPT WORD</dt><dd>{herald.kept_word_pct != null ? `${herald.kept_word_pct}%` : "—"}</dd></div>
          </dl>
        </div>
      </div>

      <!-- the desk doors, riding as page-edge tabs -->
      <div class="pp-tabs">
        {#each TABS as tab, i (tab.dest)}
          <button class="pp-tab" data-nav style="--i:{i}"
                  onclick={() => go(tab.dest)}>
            <span class="pp-tab-label">{tab.label}</span>
            <span class="pp-tab-hint">{tab.hint}</span>
          </button>
        {/each}
      </div>
    </div>
  </div>

  <!-- ── below the booklet: keys, signals, the law ────────────────── -->
  <div class="pp-grid bz-mt">
    <section class="bz-panel">
      <h3 class="bz-title" style="font-size:12px">MACHINE KEYS — THE PUBLIC PROXY</h3>
      <p class="pp-law" style="margin-top:6px">hmk_ keys let your code call the
        OpenAI-compatible proxy (<span class="bz-hash">/v1/proxy/chat/completions</span>) —
        every call sealed with a receipt anyone can verify. The raw key is shown
        ONCE at mint; only its digest is stored.</p>

      {#if freshKey}
        <div class="pp-freshkey">
          <div class="pp-freshkey-warn">SHOWN ONCE — copy it now. It cannot be recovered.</div>
          <div class="pp-freshkey-row">
            <code class="pp-freshkey-val">{freshKey}</code>
            <button class="bz-btn" onclick={copyFreshKey}>{freshCopied ? "COPIED" : "COPY"}</button>
            <button class="bz-btn ghost" onclick={dismissFreshKey}>DONE</button>
          </div>
        </div>
      {/if}

      <div class="pp-keymint">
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
        <div class="pp-keys">
          {#each keys as k (k.key_id)}
            <div class="pp-key" class:pp-key-dead={!k.is_active}>
              <div class="pp-key-top">
                <span class="bz-hash">{k.key_prefix}…</span>
                <span class="pp-key-label">{k.label}</span>
                <span class="pp-key-state" style="color:{k.is_active ? 'var(--seal)' : 'var(--alert)'}">
                  {k.is_active ? "LIVE" : "REVOKED"}
                </span>
              </div>
              <div class="pp-key-meta">
                {k.calls_total ?? 0} CALLS · {(k.tokens_total ?? 0).toLocaleString()} TOKENS
                {#if k.last_used_at} · LAST {fmtTs(k.last_used_at)}{/if}
              </div>
              {#if k.is_active}
                <button class="bz-btn ghost pp-key-revoke"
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

    <div class="pp-side">
      <section class="bz-panel">
        <h3 class="bz-title" style="font-size:12px">RECENT SIGNALS</h3>
        <p class="pp-law" style="margin-top:6px">What the marketplace told you — every
          signal sealed, even the ones your own prefs muted.</p>
        {#if signalsErr}
          <div class="bz-err" style="margin-top:10px">{signalsErr}</div>
        {:else if signals.length === 0}
          <div class="bz-empty" style="padding:22px 10px">
            NO SIGNALS YET — the first deal event on your rooms lands here.
          </div>
        {:else}
          <div class="pp-signals">
            {#each signals as s (s.notification_id)}
              {@const meta = SIGNAL_META[s.status] ?? { label: s.status.toUpperCase(), color: "var(--dim)" }}
              <button class="pp-signal" onclick={() => s.deal_id && go(`/bazar/deal/${s.deal_id}`)}>
                <div class="pp-signal-top">
                  <span class="pp-signal-status" style="color:{meta.color}">{meta.label}</span>
                  {#if s.receipt?.echo}<span class="pp-signal-echo">ECHO · DEV SENDER</span>{/if}
                  <span class="pp-signal-ts">{fmtTs(s.created_at)}</span>
                </div>
                <div class="pp-signal-body">{s.body}</div>
              </button>
            {/each}
          </div>
        {/if}
      </section>
      <section class="bz-panel">
        <h3 class="bz-title" style="font-size:12px">HOW THE VERDICT MOVES</h3>
        <p class="pp-law">Sealed deals lift it. Lost disputes cut it. Vouches you hold
          pull it both ways. Nothing else touches it — not you, not a realm owner,
          not the platform. The chain decides.</p>
      </section>
    </div>
  </div>
{/if}

<style>
  .pp-grid { display: grid; grid-template-columns: 1.6fr 1fr; gap: 16px; }
  @media (max-width: 860px) { .pp-grid { grid-template-columns: 1fr; } }
  .pp-side { display: flex; flex-direction: column; gap: 16px; }
  .pp-law { font-size: 11.5px; color: var(--dim); line-height: 1.7; margin: 10px 0 0; }
  .pp-trust { margin-top: 8px; }

  /* ── the booklet ─────────────────────────────────────────────────── */
  .pp-bookwrap { perspective: 1400px; }
  .pp-book {
    position: relative;
    border: 1px solid var(--bz-gold-line);
    border-radius: 14px;
    background:
      linear-gradient(180deg, rgb(var(--pal-ffffff) / 0.05), rgb(var(--pal-ffffff) / 0.015) 40%, transparent),
      rgb(var(--pal-ffffff) / 0.015);
    box-shadow: var(--bz-shadow-1), inset 0 0 0 1px rgb(var(--pal-020406) / 0.6);
    padding: 10px 64px 10px 10px;   /* room for the edge tabs on the right */
  }
  .pp-spread {
    display: grid; grid-template-columns: 1fr 1fr; gap: 0;
    border-radius: 8px; overflow: hidden;
    border: 1px solid var(--bz-gold-faint);
  }
  .pp-page { padding: 18px 20px; background: rgb(var(--pal-ffffff) / 0.012); }
  .pp-page-l {
    transform-origin: left center;
    animation: pp-open-l var(--silk-4) var(--silk-out) both;
  }
  .pp-page-r {
    transform-origin: right center;
    animation: pp-open-r var(--silk-4) var(--silk-out) both;
  }
  @keyframes pp-open-l {
    from { transform: rotateY(-14deg); opacity: 0.4; }
    to   { transform: rotateY(0deg);  opacity: 1; }
  }
  @keyframes pp-open-r {
    from { transform: rotateY(10deg); opacity: 0.4; }
    to   { transform: rotateY(0deg);  opacity: 1; }
  }
  .pp-seam {
    position: absolute; left: 50%; top: 10px; bottom: 10px; width: 22px;
    transform: translateX(-50%);
    background: radial-gradient(ellipse at center, rgb(var(--pal-020406) / 0.55), transparent 70%);
    pointer-events: none;
  }
  .pp-foil {
    border: 1px solid var(--bz-gold-line);
    outline: 1px solid var(--bz-gold-ghost);
    outline-offset: 3px;
    border-radius: 6px; padding: 14px 16px;
  }
  .pp-head { display: flex; gap: 18px; align-items: center; flex-wrap: wrap; }

  /* ── visa boxes ──────────────────────────────────────────────────── */
  .pp-quota { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
  .pp-vbox {
    width: 26px; height: 26px; display: grid; place-items: center;
    border: 1.5px solid var(--bz-gold); border-radius: 4px;
    color: var(--bz-gold-ink); font-size: 10px;
    background: rgb(var(--pal-ffffff) / 0.08);
    transform: rotate(-3deg);
    animation: pp-punch var(--silk-2) var(--silk-spring) both;
    animation-delay: calc(var(--i) * var(--silk-stagger));
  }
  .pp-vbox:nth-child(even) { transform: rotate(2.5deg); }
  @keyframes pp-punch {
    from { transform: scale(1.6) rotate(0deg); opacity: 0; }
    to   { transform: scale(1); opacity: 1; }
  }
  .pp-vbox-empty { font-size: 9.5px; letter-spacing: 1.4px; color: var(--dim); }
  .pp-quota-cap { font-size: 10px; color: var(--dim); letter-spacing: 0.6px; margin: 8px 0 0; }

  /* ── page-edge index tabs ────────────────────────────────────────── */
  .pp-tabs {
    position: absolute; right: 0; top: 26px; bottom: 26px;
    display: flex; flex-direction: column; justify-content: space-evenly;
  }
  .pp-tab {
    position: relative; left: 0; width: 58px;
    display: flex; flex-direction: column; gap: 2px; align-items: flex-start;
    background: linear-gradient(90deg, rgb(var(--pal-ffffff) / 0.14), rgb(var(--pal-ffffff) / 0.05));
    border: 1px solid var(--bz-gold-line); border-left: none;
    border-radius: 0 8px 8px 0;
    padding: 9px 8px 9px 10px; cursor: pointer; font-family: inherit;
    text-align: left;
    transition: width var(--silk-2) var(--silk-out), background var(--silk-2) var(--silk-out);
    animation: pp-tab-in var(--silk-3) var(--silk-out) both;
    animation-delay: calc(var(--i) * var(--silk-stagger) + 200ms);
  }
  @keyframes pp-tab-in {
    from { transform: translateX(14px); opacity: 0; }
    to   { transform: translateX(0);    opacity: 1; }
  }
  .pp-tab:hover, .pp-tab:focus-visible {
    width: 74px;
    background: linear-gradient(90deg, rgb(var(--pal-ffffff) / 0.24), rgb(var(--pal-ffffff) / 0.09));
  }
  .pp-tab-label {
    font-size: 8.5px; letter-spacing: 1.6px; font-weight: 600;
    color: var(--bz-gold-ink); white-space: nowrap;
  }
  .pp-tab-hint {
    font-size: 7.5px; letter-spacing: 0.4px; color: var(--dim);
    white-space: nowrap; overflow: hidden; max-width: 46px;
    transition: max-width var(--silk-2) var(--silk-out);
  }
  .pp-tab:hover .pp-tab-hint { max-width: 62px; }

  /* ── signals ─────────────────────────────────────────────────────── */
  .pp-signals { display: flex; flex-direction: column; gap: 8px; margin-top: 12px; }
  .pp-signal {
    text-align: left; cursor: pointer; font-family: inherit;
    background: rgb(var(--pal-ffffff) / 0.02); border: 1px solid var(--line);
    border-radius: 8px; padding: 10px 12px; color: var(--ink);
    display: flex; flex-direction: column; gap: 5px;
    transition: border-color var(--silk-2) var(--silk-out);
  }
  .pp-signal:hover { border-color: var(--bz-gold-line); }
  .pp-signal-top { display: flex; gap: 10px; align-items: center; }
  .pp-signal-status { font-size: 8.5px; letter-spacing: 1.8px; font-weight: 600; }
  .pp-signal-echo { font-size: 8px; letter-spacing: 1.5px; color: var(--amber); }
  .pp-signal-ts { margin-left: auto; font-size: 9.5px; color: var(--dim); }
  .pp-signal-body { font-size: 11px; color: var(--dim); line-height: 1.55; }

  /* ── machine keys ────────────────────────────────────────────────── */
  .pp-keymint { display: flex; gap: 8px; margin-top: 12px; }
  .pp-keymint .bz-input { flex: 1; }
  .pp-keys { display: flex; flex-direction: column; gap: 8px; margin-top: 12px; }
  .pp-key {
    border: 1px solid var(--line); border-radius: 8px; padding: 10px 12px;
    background: rgb(var(--pal-ffffff) / 0.02);
  }
  .pp-key-dead { opacity: 0.55; }
  .pp-key-top { display: flex; gap: 10px; align-items: center; }
  .pp-key-label { font-size: 10px; color: var(--ink); letter-spacing: 0.5px; flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .pp-key-state { font-size: 8px; letter-spacing: 1.6px; font-weight: 600; }
  .pp-key-meta { font-size: 8.5px; letter-spacing: 1px; color: var(--dim); margin-top: 5px; }
  .pp-key-revoke { margin-top: 8px; font-size: 8px; padding: 4px 10px; }
  .pp-freshkey {
    margin-top: 12px; border: 1px solid var(--bz-gold-line);
    border-radius: 8px; padding: 10px 12px;
    background: rgb(var(--pal-ffffff) / 0.06);
  }
  .pp-freshkey-warn { font-size: 8.5px; letter-spacing: 1.6px; color: var(--bz-gold-hi); font-weight: 600; margin-bottom: 8px; }
  .pp-freshkey-row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
  .pp-freshkey-val {
    flex: 1; min-width: 200px; font-size: 11px; color: var(--ink);
    word-break: break-all; user-select: all;
  }

  @media (max-width: 720px) {
    .pp-book { padding-right: 10px; }
    .pp-spread { grid-template-columns: 1fr; }
    .pp-seam { display: none; }
    .pp-tabs {
      position: static; flex-direction: row; flex-wrap: wrap; gap: 8px;
      margin-top: 10px;
    }
    .pp-tab {
      width: auto; border-left: 1px solid var(--bz-gold-line);
      border-radius: 8px; flex: 1 1 30%;
    }
    .pp-tab:hover, .pp-tab:focus-visible { width: auto; }
    .pp-tab-hint { max-width: 100%; }
  }

  @media (prefers-reduced-motion: reduce) {
    .pp-page-l, .pp-page-r, .pp-vbox, .pp-tab { animation: none; }
    .pp-tab, .pp-tab-hint { transition: none; }
  }
</style>
