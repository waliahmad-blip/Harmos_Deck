<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // FlagDetail — 7.3A "The Glass-Box Hammer" (26/26)
  // #/bazar/sentinel/flags/:id — one file, and the one hammer, mounted
  // behind glass like the emergency tool it is. Reading the file costs
  // nothing; reaching for the hammer LIFTS the glass first, and the
  // swing is the resolve — written exactly once, never reopened.
  // Acting routes to real access mechanics — passport suspension,
  // roster closure — never to a Verdict.
  // Motifs unique to this screen: the glass case, the lifting pane,
  // the falling hammer. No gavel block — this hammer hangs on a wall.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bzToken, fmtTs, shortHash, errLine, FLAG_SEVERITY_COLORS }
    from "../../lib/bazar.svelte";
  import ObserverVeil from "./ObserverVeil.svelte";

  let { id }: { id: string } = $props();

  let flag = $state<Record<string, any> | null>(null);
  let err = $state("");
  let denied = $state(false);
  let loading = $state(true);
  // OBSERVER SEAM (phase 20): no token renders the plane behind the veil
  // instead of bouncing to the phone gate.
  const observer = !bzToken();
  let reason = $state("");
  let busy = $state(false);
  let actErr = $state("");
  let actOk = $state("");
  let confirmAction = $state("");

  const isOpen = $derived(flag?.status === "open");

  onMount(async () => {
    const t = bzToken();
    if (!t) { loading = false; return; }  // observer: the veil stands in
    try {
      const res = await gateway.bazar.sentinelFlag(t, id);
      flag = res.flag ?? res;
    } catch (e) {
      err = errLine(e);
      denied = (e as { status?: number }).status === 403;
    } finally {
      loading = false;
    }
  });

  async function resolve(action: "dismiss" | "act"): Promise<void> {
    const t = bzToken(); if (!t) { go("/bazar/enter"); return; }
    busy = true; actErr = ""; actOk = "";
    try {
      await gateway.bazar.sentinelFlagAction(t, id,
        { action, reason: reason.trim() });
      actOk = action === "dismiss"
        ? "DISMISSED: on the record, with your reason."
        : "ACTED: the hammer fell where the file said. Resolved exactly once.";
      confirmAction = "";
      const res = await gateway.bazar.sentinelFlag(t, id);
      flag = res.flag ?? res;
    } catch (e) {
      actErr = errLine(e);
    } finally {
      busy = false;
    }
  }
</script>

{#if loading}
  <div class="bz-empty">PULLING THE FILE…</div>
{:else if observer}
  <section class="bz-panel">
    <span class="bz-state-chip" style="color:var(--alert)">MODERATION FILE</span>
    <h2 class="bz-title bz-mt" style="font-size:17px">THE FLAG FILE</h2>
<p class="harmos-plain-sub" data-plain-subtitle="1">See what was flagged, why, and take action.</p>

    <ObserverVeil
      plane="THE FLAG FILE"
      what="One file, and the one hammer. The full flag plus its resolution: acting resolves EXACTLY once, and the hammer routes to real access mechanics, never to a Verdict."
      sees={[
        "The full file: severity, subject, dedupe key, structured evidence",
        "The resolution record, written once and final",
        "The one hammer: dismiss or act, with a public sealed reason",
      ]} />
    <div class="bz-row bz-mt">
      <button class="bz-btn ghost" data-nav onclick={() => go("/bazar/sentinel/flags")}>BACK TO THE CABINET</button>
    </div>
  </section>
{:else if err}
  <div class="bz-panel">
    <div class="bz-err">{#if denied}<b>SENTINEL-ONLY FILE.</b> {/if}{err}</div>
    <button class="bz-btn ghost" data-nav onclick={() => go("/bazar/sentinel/flags")}>BACK TO THE CABINET</button>
  </div>
{:else if flag}
  <div class="gb-grid">
    <section class="bz-panel">
      <div class="bz-spread">
        <span class="bz-state-chip"
              style="color:{FLAG_SEVERITY_COLORS[flag.severity] ?? 'var(--dim)'}">
          {String(flag.severity ?? "").toUpperCase()} SEVERITY
        </span>
        <span class="bz-state-chip"
              style="color:{isOpen ? 'var(--amber)' : 'var(--seal)'}">
          {String(flag.status ?? "").toUpperCase()}
        </span>
      </div>
      <h2 class="bz-title bz-mt" style="font-size:17px">
        {String(flag.category ?? "").replace(/_/g, " ").toUpperCase()}
      </h2>
      {#if flag.summary}<p class="gb-summary">{flag.summary}</p>{/if}

      <dl class="bz-mt">
        <div class="bz-kv"><dt>FLAG</dt><dd class="bz-hash">{flag.flag_id}</dd></div>
        <div class="bz-kv"><dt>SUBJECT HERALD</dt>
          <dd>{#if flag?.herald_id}<button class="gb-link" data-nav onclick={() => go(`/bazar/herald/${flag?.herald_id}`)}>{flag?.herald_id}</button>{:else}PLATFORM-SCOPED{/if}</dd></div>
        <div class="bz-kv"><dt>REALM</dt><dd>{flag.realm_id ?? "platform-wide"}</dd></div>
        <div class="bz-kv"><dt>RAISED BY</dt><dd>{flag.raised_by ?? "the ward layer"}</dd></div>
        <div class="bz-kv"><dt>DEDUPE KEY</dt><dd class="bz-hash">{shortHash(flag.dedupe_key, 14)}</dd></div>
        <div class="bz-kv"><dt>RAISED</dt><dd>{fmtTs(flag.created_at)}</dd></div>
        <div class="bz-kv"><dt>LAST TOUCHED</dt><dd>{fmtTs(flag.updated_at)}</dd></div>
      </dl>

      {#if flag.evidence?.length}
        <span class="bz-label">STRUCTURED EVIDENCE — REFS, NOT ACCUSATIONS</span>
        <div class="gb-ev">
          {#each flag.evidence as ev, i (i)}
            <div class="gb-ev-row">
              <span class="bz-chip">{String(ev.kind ?? "ref").toUpperCase()}</span>
              <span class="bz-hash">{shortHash(ev.ref ?? ev.hash ?? "", 18)}</span>
              {#if ev.at}<span class="bz-dim" style="font-size:10px">{fmtTs(ev.at)}</span>{/if}
            </div>
          {/each}
        </div>
      {/if}

      {#if !isOpen}
        <hr class="bz-hr" />
        <span class="bz-label">RESOLUTION — WRITTEN ONCE, FINAL</span>
        <dl>
          <div class="bz-kv"><dt>RESOLVED AS</dt><dd>{String(flag.status).toUpperCase()}</dd></div>
          <div class="bz-kv"><dt>BY</dt><dd>{flag.resolved_by ?? "—"}</dd></div>
          <div class="bz-kv"><dt>AT</dt><dd>{fmtTs(flag.resolved_at)}</dd></div>
          <div class="bz-kv"><dt>REASON</dt><dd>{flag.resolution_reason ?? "—"}</dd></div>
        </dl>
      {/if}
    </section>

    {#if isOpen}
      <section class="bz-panel gb-case" class:gb-glass-up={!!confirmAction}>
        <!-- the case: glass pane over the hammer -->
        <div class="gb-case-top">
          <h3 class="bz-title" style="font-size:12px; color:var(--alert)">THE ONE HAMMER</h3>
          <div class="gb-hammer" class:gb-hammer-fallen={busy} aria-hidden="true">
            <span class="gb-hammer-head"></span>
            <span class="gb-hammer-haft"></span>
          </div>
        </div>
        <div class="gb-glass" aria-hidden="true">
          <span class="gb-glare gb-glare-a"></span>
          <span class="gb-glare gb-glare-b"></span>
          <span class="gb-glass-note">LIFT ONLY WITH A REASON</span>
        </div>

        <p class="gb-p">Resolving writes once and never reopens. <b>Dismiss</b> says
          the record does not support the file. <b>Act</b> routes to real access
          mechanics — suspension, roster closure — never to a Verdict.</p>

        <label class="bz-label" for="gb-reason">PUBLIC REASON — REQUIRED, SEALED</label>
        <textarea id="gb-reason" class="bz-textarea" maxlength="500"
                  placeholder="Why, in plain words. This goes on the permanent record."
                  bind:value={reason}></textarea>

        {#if !confirmAction}
          <div class="bz-row bz-mt">
            <button class="bz-btn ghost" disabled={!reason.trim()}
                    onclick={() => (confirmAction = "dismiss")}>LIFT THE GLASS — DISMISS</button>
            <button class="bz-btn danger" disabled={!reason.trim()}
                    onclick={() => (confirmAction = "act")}>LIFT THE GLASS — ACT</button>
          </div>
        {:else}
          <div class="bz-err bz-mt">
            {confirmAction === "act"
              ? "ACT: route this file to real access mechanics? There is no reopen."
              : "DISMISS: close this file as unsupported? There is no reopen."}
            <div class="bz-row" style="margin-top:10px">
              <button class="bz-btn danger" onclick={() => resolve(confirmAction as "act" | "dismiss")}
                      disabled={busy}>
                {busy ? "THE HAMMER FALLS…" : "SWING IT"}
              </button>
              <button class="bz-btn ghost" onclick={() => (confirmAction = "")} disabled={busy}>LOWER THE GLASS</button>
            </div>
          </div>
        {/if}

        {#if actOk}<div class="bz-ok">{actOk}</div>{/if}
        {#if actErr}<div class="bz-err">{actErr}</div>{/if}
      </section>
    {/if}
  </div>
{/if}


<p class="a11y-status" role="status" aria-live="polite">{#if err}err{/if}</p>
<style>
  .gb-grid { display: grid; grid-template-columns: 1.5fr 1fr; gap: 16px; align-items: start; }
  @media (max-width: 900px) { .gb-grid { grid-template-columns: 1fr; } }
  .gb-summary { font-size: 13px; line-height: 1.7; color: var(--ink); margin: 8px 0 0; }
  .gb-link {
    background: none; border: none; padding: 0; cursor: pointer;
    color: var(--harmos); font-family: var(--font-mono); font-size: 11px;
  }
  .gb-ev { display: flex; flex-direction: column; gap: 6px; }
  .gb-ev-row {
    display: flex; gap: 10px; align-items: center; flex-wrap: wrap;
    padding: 8px 10px; border: 1px solid var(--line); border-radius: 8px;
  }

  /* ── the glass case ──────────────────────────────────────────────── */
  .gb-case {
    position: relative; overflow: hidden;
    border-color: rgb(var(--pal-ff5c5c) / 0.3);
    position: sticky; top: 84px;
  }
  .gb-case-top {
    display: flex; justify-content: space-between; align-items: center; gap: 12px;
  }
  .gb-glass {
    position: absolute; inset: 0; z-index: 2; pointer-events: none;
    background: linear-gradient(180deg, rgb(var(--pal-b4c8dc) / 0.045), rgb(var(--pal-b4c8dc) / 0.015));
    border: 1px solid rgb(var(--pal-b4c8dc) / 0.14);
    border-radius: inherit;
    transform: translateY(0);
    transition: transform var(--silk-4) var(--silk-out);
    display: grid; place-items: end center; padding-bottom: 12px;
  }
  .gb-glass-up .gb-glass { transform: translateY(calc(-100% - 2px)); }
  .gb-glare {
    position: absolute; top: -20%; bottom: -20%; width: 42px;
    background: linear-gradient(90deg, transparent, rgb(var(--pal-dcebff) / 0.06), transparent);
    transform: rotate(14deg);
  }
  .gb-glare-a { left: 18%; }
  .gb-glare-b { left: 58%; width: 18px; }
  .gb-glass-note {
    font-size: 7.5px; letter-spacing: 2.6px; color: rgb(var(--pal-b4c8dc) / 0.5);
    font-weight: 600;
  }

  /* ── the hammer ──────────────────────────────────────────────────── */
  .gb-hammer {
    position: relative; width: 44px; height: 40px; flex: none;
    transform-origin: 80% 85%;
    transform: rotate(-24deg);
    transition: transform var(--silk-3) var(--silk-out);
  }
  .gb-glass-up .gb-hammer { transform: rotate(-44deg); }
  .gb-hammer-fallen { transform: rotate(38deg);  }
  .gb-hammer-head {
    position: absolute; top: 2px; right: 0;
    width: 22px; height: 13px; border-radius: 3px;
    background: linear-gradient(180deg, var(--bz-gold-lo), rgb(var(--pal-020406) / 0.9));
    border: 1px solid rgb(var(--pal-ff5c5c) / 0.35);
  }
  .gb-hammer-haft {
    position: absolute; top: 12px; right: 16px;
    width: 4px; height: 26px; border-radius: 2px;
    background: linear-gradient(90deg, rgb(var(--pal-ffffff) / 0.5), rgb(var(--pal-ffffff) / 0.2));
    transform: rotate(28deg); transform-origin: top center;
  }

  .gb-p { font-size: 12px; color: var(--ink); line-height: 1.7; margin: 14px 0 6px; }

  @media (prefers-reduced-motion: reduce) {
    .gb-glass, .gb-hammer { transition: none; }
  }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  button:hover:not(:disabled) { filter: brightness(1.09); }
  button:active:not(:disabled) { filter: brightness(.96); }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  textarea:focus-visible { outline: 2px solid var(--acc, #00e5ff); outline-offset: 1px; }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); clip-path: inset(50%); white-space: nowrap; }
</style>
