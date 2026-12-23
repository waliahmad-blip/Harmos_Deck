<script lang="ts">
  import ProvChip from "../../components/ProvChip.svelte";
  // ═════════════════════════════════════════════════════════════════════
  // SettingsPage — 5.4A "The Switchboard" (8/26 · #/bazar/settings)
  // Nine event lines run through a manual switchboard: a seated plug
  // means the dispatcher wakes you for that event; a pulled plug hangs
  // on its cord. The channel is the master line key; quiet hours are
  // the night bell. WhatsApp is the carrier — its credentials are a
  // Key Day matter, stated honestly.
  // Motifs unique to this screen: jack field, cord plugs, drooping
  // cables. Not the binding thread (W1), not the nav thread (shell).
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bzToken, errLine } from "../../lib/bazar.svelte";
  import ObserverVeil from "./ObserverVeil.svelte";

  const EVENTS = [
    { key: "deal_opened", label: "A deal room opens with you" },
    { key: "terms_agreed", label: "Terms agreed: the clock starts" },
    { key: "proof_sealed", label: "Payment proof sealed" },
    { key: "shipped", label: "Shipment tracking added" },
    { key: "delivered", label: "Delivery confirmed or claimed" },
    { key: "completed", label: "Deal completed" },
    { key: "disputed", label: "A dispute opens" },
    { key: "ruled", label: "The court rules" },
    { key: "message", label: "A room message arrives" },
  ] as const;

  let channel = $state("whatsapp");
  let enabled = $state<Record<string, boolean>>({});
  let quietFrom = $state("");
  let quietTo = $state("");
  let busy = $state(false);
  let err = $state("");
  let saved = $state(false);
  let loading = $state(true);
  // OBSERVER SEAM (phase 20): no token renders the page behind the veil
  // instead of bouncing to the phone gate.
  const observer = !bzToken();

  // How many lines are currently seated — the honest board total.
  const liveLines = $derived(EVENTS.filter((ev) => enabled[ev.key] !== false).length);

  onMount(async () => {
    const t = bzToken();
    if (!t) { loading = false; return; }  // observer: the veil stands in
    try {
      const me = await gateway.bazar.heraldMe(t);
      const prefs = (me.herald ?? me).notification_prefs ?? {};
      channel = prefs.channel ?? "whatsapp";
      for (const ev of EVENTS) {
        enabled[ev.key] = prefs.events?.[ev.key] !== false;
      }
      quietFrom = prefs.quiet_from ?? "";
      quietTo = prefs.quiet_to ?? "";
    } catch (e) {
      err = errLine(e);
      for (const ev of EVENTS) enabled[ev.key] = true;
    } finally {
      loading = false;
    }
  });

  function toggleLine(key: string): void {
    enabled[key] = !(enabled[key] !== false);
  }

  async function save(): Promise<void> {
    const t = bzToken();
    if (!t) { go("/bazar/enter"); return; }
    busy = true; err = ""; saved = false;
    try {
      await gateway.bazar.notifPrefs(t, {
        channel,
        events: enabled,
        quiet_from: quietFrom || undefined,
        quiet_to: quietTo || undefined,
      });
      saved = true;
    } catch (e) {
      err = errLine(e);
    } finally {
      busy = false;
    }
  }
</script>

<section class="bz-panel sw-panel">
  <h2 class="bz-title">THE SWITCHBOARD <ProvChip source={loading ? "sim" : err ? "mock" : "live"} /></h2>
<p class="harmos-plain-sub" data-plain-subtitle="1">Choose alerts, privacy controls, and display options.</p>

  <p class="bz-sub">Deal events wake you over WhatsApp — once the dispatcher wires
    in (Drop 6) and the carrier keys land (Key Day). What you set here is stored
    now and honored the moment both exist.</p>

  {#if loading}
    <div class="bz-empty">LOADING PREFERENCES...</div>
  {:else if observer}
    <ObserverVeil
      plane="NOTIFICATION PREFS"
      what="The dispatcher honors exactly what this page writes: channel, which deal events wake you, quiet hours. Stored now, live the moment the carrier keys land."
      sees={[
        "Channel choice: WhatsApp once its keys land, or silence",
        "Nine deal events, each switchable",
        "Quiet hours: the dispatcher defers, and the deferral is sealed too",
      ]} />
    <div class="bz-row bz-mt">
      <button class="bz-btn ghost" data-nav onclick={() => go("/bazar/me")}>BACK TO MY PASSPORT</button>
    </div>
  {:else}
    <!-- master line key: the channel -->
    <span class="bz-label">MASTER LINE</span>
    <div class="bz-row">
      {#each ["whatsapp", "none"] as ch (ch)}
        <button class="sw-linekey" class:sw-linekey-on={channel === ch}
                onclick={() => (channel = ch)}>
          <span class="sw-linekey-slot" aria-hidden="true"></span>
          {ch.toUpperCase()}{ch === "whatsapp" ? " · KEY DAY" : ""}
        </button>
      {/each}
    </div>

    <!-- the jack field: one plug per event line -->
    <div class="sw-boardhead">
      <span class="bz-label" style="margin:0">EVENT LINES</span>
      <span class="sw-count">{liveLines} OF {EVENTS.length} LINES SEATED</span>
    </div>
    <div class="sw-board">
      {#each EVENTS as ev, i (ev.key)}
        {@const on = enabled[ev.key] !== false}
        <div class="sw-line" style="--i:{i}">
          <span class="sw-jack" class:sw-jack-live={on} aria-hidden="true"></span>
          <button class="sw-linerow" aria-pressed={on}
                  onclick={() => toggleLine(ev.key)}>
            <span class="sw-linelabel">{ev.label}</span>
            <span class="sw-plugwrap" aria-hidden="true">
              {#if on}
                <svg class="sw-cord" viewBox="0 0 60 26" preserveAspectRatio="none">
                  <path d="M 58 4 C 40 26, 22 26, 4 6" fill="none"
                        stroke="var(--bz-gold-line)" stroke-width="1.6" />
                </svg>
              {:else}
                <svg class="sw-cord" viewBox="0 0 60 26" preserveAspectRatio="none">
                  <path d="M 58 4 C 46 22, 34 24, 26 20" fill="none"
                        stroke="var(--bz-gold-ghost)" stroke-width="1.4"
                        stroke-dasharray="3 3" />
                </svg>
              {/if}
              <span class="sw-plug" class:sw-plug-out={!on}></span>
            </span>
          </button>
        </div>
      {/each}
    </div>

    <!-- the night bell -->
    <span class="bz-label">NIGHT BELL — QUIET HOURS (HH:MM)</span>
    <div class="bz-grid two">
      <div>
        <label class="bz-label" for="sw-qf">QUIET FROM</label>
        <input id="sw-qf" class="bz-input" placeholder="22:00" bind:value={quietFrom} />
      </div>
      <div>
        <label class="bz-label" for="sw-qt">QUIET TO</label>
        <input id="sw-qt" class="bz-input" placeholder="08:00" bind:value={quietTo} />
      </div>
    </div>

    <div class="bz-row bz-mt">
      <button class="bz-btn" onclick={save} disabled={busy}>{busy ? "SAVING…" : "SAVE THE BOARD"}</button>
      <button class="bz-btn ghost" data-nav onclick={() => go("/bazar/me")}>BACK TO MY PASSPORT</button>
    </div>
    {#if saved}<div class="bz-ok">SAVED — the dispatcher will honor this exactly.</div>{/if}
    {#if err}<div class="bz-err">{err}</div>{/if}
  {/if}
</section>


<p class="a11y-status" role="status" aria-live="polite">{#if err}err{/if}</p>
<style>
  .sw-panel { max-width: 620px; margin: 0 auto; }

  /* ── master line keys ────────────────────────────────────────────── */
  .sw-linekey {
    display: inline-flex; align-items: center; gap: 8px;
    background: rgb(var(--pal-ffffff) / 0.02); border: 1px solid var(--line);
    border-radius: 8px; padding: 9px 14px; cursor: pointer;
    color: var(--dim); font-family: inherit;
    font-size: 10px; letter-spacing: 1.6px; font-weight: 600;
    transition: border-color var(--silk-2) var(--silk-out),
                color var(--silk-2) var(--silk-out);
  }
  .sw-linekey-on {
    border-color: var(--bz-gold-line); color: var(--bz-gold-ink);
    background: rgb(var(--pal-ffffff) / 0.06);
  }
  .sw-linekey-slot {
    width: 14px; height: 5px; border-radius: 3px;
    background: var(--line); transition: background var(--silk-2) var(--silk-out),
                transform var(--silk-2) var(--silk-spring);
  }
  .sw-linekey-on .sw-linekey-slot { background: var(--bz-gold); transform: rotate(90deg); }

  /* ── the jack field ──────────────────────────────────────────────── */
  .sw-boardhead {
    display: flex; justify-content: space-between; align-items: baseline;
    margin-top: 18px;
  }
  .sw-count { font-family: var(--font-mono); font-size: 8.5px; letter-spacing: 1.6px; color: var(--dim); }
  .sw-board {
    margin-top: 8px; border: 1px solid var(--line); border-radius: 10px;
    overflow: hidden;
  }
  .sw-line { opacity: 1; transform: translateX(0); 
    display: grid; grid-template-columns: 26px 1fr; align-items: stretch;
    border-bottom: 1px solid rgb(var(--pal-ffffff) / 0.04);
    
    
  }
  .sw-line:last-child { border-bottom: none; }
  .sw-jack {
    align-self: center; justify-self: center;
    width: 12px; height: 12px; border-radius: 50%;
    border: 1.5px solid var(--bz-gold-ghost);
    background: rgb(var(--pal-020406) / 0.7);
    transition: border-color var(--silk-2) var(--silk-out),
                box-shadow var(--silk-2) var(--silk-out);
  }
  .sw-jack-live {
    border-color: var(--bz-gold);
    box-shadow: 0 0 8px rgb(var(--pal-ffffff) / 0.35), inset 0 0 3px rgb(var(--pal-ffffff) / 0.5);
  }
  .sw-linerow {
    display: flex; align-items: center; gap: 10px;
    background: transparent; border: none; cursor: pointer;
    font-family: inherit; padding: 11px 14px 11px 4px; text-align: left;
    color: var(--ink); font-size: 11.5px;
  }
  .sw-linerow:hover { background: rgb(var(--pal-ffffff) / 0.03); }
  .sw-linelabel { flex: 1; }
  .sw-plugwrap {
    position: relative; width: 60px; height: 26px; flex: none;
  }
  .sw-cord { position: absolute; inset: 0; width: 100%; height: 100%; }
  .sw-plug {
    position: absolute; right: 0; top: 1px;
    width: 8px; height: 8px; border-radius: 2px;
    background: var(--bz-gold);
    box-shadow: 0 0 6px rgb(var(--pal-ffffff) / 0.4);
    transition: transform var(--silk-2) var(--silk-spring),
                background var(--silk-2) var(--silk-out),
                box-shadow var(--silk-2) var(--silk-out);
  }
  .sw-plug-out {
    transform: translate(-18px, 14px) rotate(24deg);
    background: var(--bz-gold-ghost); box-shadow: none;
  }

  @media (prefers-reduced-motion: reduce) {
    .sw-jack, .sw-plug, .sw-linekey, .sw-linekey-slot { transition: none; }
  }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  input:focus-visible { outline: 2px solid var(--acc, #00e5ff); outline-offset: 1px; }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); clip-path: inset(50%); white-space: nowrap; }
</style>
