<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // SettingsPage — notification preferences (8/26 · #/bazar/settings)
  // The dispatcher (Drop 6) honors exactly what this page writes:
  // channel, which deal events wake you, and quiet hours. WhatsApp is
  // the carrier — its credentials are a Key Day matter, stated honestly.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bzToken, errLine } from "../../lib/bazar.svelte";
  import ObserverVeil from "./ObserverVeil.svelte";

  const EVENTS = [
    { key: "deal_opened", label: "A deal room opens with you" },
    { key: "terms_agreed", label: "Terms agreed — the clock starts" },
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

<section class="bz-panel sp-panel">
  <h2 class="bz-title">NOTIFICATIONS</h2>
  <p class="bz-sub">Deal events wake you over WhatsApp — once the dispatcher wires
    in (Drop 6) and the carrier keys land (Key Day). What you set here is stored
    now and honored the moment both exist.</p>

  {#if loading}
    <div class="bz-empty">READING YOUR PREFS…</div>
  {:else if observer}
    <ObserverVeil
      plane="NOTIFICATION PREFS"
      what="The dispatcher honors exactly what this page writes — channel, which deal events wake you, quiet hours. Stored now, live the moment the carrier keys land."
      sees={[
        "Channel choice — WhatsApp once its keys land, or silence",
        "Nine deal events, each switchable",
        "Quiet hours — the dispatcher defers, and the deferral is sealed too",
      ]} />
    <div class="bz-row bz-mt">
      <button class="bz-btn ghost" data-nav onclick={() => go("/bazar/me")}>BACK TO MY PASSPORT</button>
    </div>
  {:else}
    <span class="bz-label">CHANNEL</span>
    <div class="bz-row">
      {#each ["whatsapp", "none"] as ch (ch)}
        <button class="bz-chip" class:enter={channel === ch}
                onclick={() => (channel = ch)} style="cursor:pointer">
          {ch.toUpperCase()}{ch === "whatsapp" ? " · KEY DAY" : ""}
        </button>
      {/each}
    </div>

    <span class="bz-label">WHICH EVENTS WAKE YOU</span>
    <div class="sp-events">
      {#each EVENTS as ev (ev.key)}
        <label class="sp-event">
          <input type="checkbox" bind:checked={enabled[ev.key]} />
          <span>{ev.label}</span>
        </label>
      {/each}
    </div>

    <div class="bz-grid two">
      <div>
        <label class="bz-label" for="sp-qf">QUIET FROM (HH:MM)</label>
        <input id="sp-qf" class="bz-input" placeholder="22:00" bind:value={quietFrom} />
      </div>
      <div>
        <label class="bz-label" for="sp-qt">QUIET TO (HH:MM)</label>
        <input id="sp-qt" class="bz-input" placeholder="08:00" bind:value={quietTo} />
      </div>
    </div>

    <div class="bz-row bz-mt">
      <button class="bz-btn" onclick={save} disabled={busy}>{busy ? "SAVING…" : "SAVE THE PREFS"}</button>
      <button class="bz-btn ghost" data-nav onclick={() => go("/bazar/me")}>BACK TO MY PASSPORT</button>
    </div>
    {#if saved}<div class="bz-ok">SAVED — the dispatcher will honor this exactly.</div>{/if}
    {#if err}<div class="bz-err">{err}</div>{/if}
  {/if}
</section>

<style>
  .sp-panel { max-width: 620px; margin: 0 auto; }
  .sp-events { display: flex; flex-direction: column; gap: 8px; margin-top: 6px; }
  .sp-event {
    display: flex; gap: 10px; align-items: center; cursor: pointer;
    font-size: 12px; color: var(--ink);
    padding: 8px 10px; border: 1px solid var(--line); border-radius: 8px;
  }
  .sp-event input { accent-color: #f59e0b; }
</style>
