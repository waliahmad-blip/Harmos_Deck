<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // AppealRoom — carry it to the Synod (14/26 · #/bazar/appeal/:id)
  // One appeal per ruling, inside the window, party-only. This room is
  // the vow: state your grounds, sign, and the bench of eight takes the
  // file. Blind ballots — no ward sees another's vote before the seal.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bzToken, errLine } from "../../lib/bazar.svelte";
  import ObserverVeil from "./ObserverVeil.svelte";

  let { id }: { id: string } = $props();

  let grounds = $state("");
  let busy = $state(false);
  let err = $state("");
  let errCode = $state("");
  let windowOpen = $state<boolean | null>(null);
  // OBSERVER SEAM (phase 20): no token renders the room behind the veil
  // instead of bouncing to the phone gate.
  const observer = !bzToken();

  onMount(async () => {
    const t = bzToken();
    if (!t) { return; }  // observer: the veil stands in
    try {
      const file = await gateway.bazar.disputeRoom(t, id);
      windowOpen = !!file.appeal_window_open;
    } catch (e) {
      err = errLine(e);
    }
  });

  async function file_appeal(): Promise<void> {
    const t = bzToken();
    if (!t) { go("/bazar/enter"); return; }
    busy = true; err = ""; errCode = "";
    try {
      await gateway.bazar.disputeAppeal(t, id,
        grounds.trim() ? { grounds: grounds.trim() } : {});
      go(`/bazar/dispute/${id}`);
    } catch (e) {
      err = errLine(e);
      errCode = (e as { code?: string }).code ?? "";
    } finally {
      busy = false;
    }
  }
</script>

<section class="bz-panel ar-panel">
  <span class="bz-state-chip" style="color:var(--alert)">TIER-2 · THE SYNOD</span>
  <h2 class="bz-title bz-mt">APPEAL THE RULING</h2>
  <p class="bz-sub">The tier-1 ruling stands unless five of eight wards overturn it
    on blind ballots. You get one appeal — spend it on the record, not on heat.</p>

  {#if observer}
    <ObserverVeil
      plane="THE APPEAL DESK"
      what="One appeal per ruling, inside the window, party-only. Grounds stated on the record, signed, carried to the bench of eight."
      sees={[
        "Whether your appeal window is open — checked against the live file",
        "The grounds form — what the court missed, pointed at the record",
        "The bench's verdict path: blind ballots, quorum of five, sealed transcript",
      ]} />
  {:else}
  {#if windowOpen === false}
    <div class="bz-err">THE WINDOW HAS CLOSED — one appeal per ruling, inside the
      window. The tier-1 ruling is final and sealed.</div>
  {/if}

  <label class="bz-label" for="ar-grounds">GROUNDS — WHAT THE COURT MISSED</label>
  <textarea id="ar-grounds" class="bz-textarea" maxlength="1000"
            placeholder="Point at the record: which sealed leaf, which evidence ref, what the ruling misread."
            bind:value={grounds}></textarea>

  <div class="bz-row bz-mt">
    <button class="bz-btn danger" onclick={file_appeal}
            disabled={busy || windowOpen === false}>
      {busy ? "CARRYING IT UP…" : "FILE THE APPEAL"}
    </button>
    <button class="bz-btn ghost" data-nav onclick={() => go(`/bazar/dispute/${id}`)}>BACK TO THE FILE</button>
  </div>
  {#if err}
    <div class="bz-err">{err}
      {#if errCode === "appeal_window_closed"}<p style="margin:6px 0 0">The gateway confirms: the window is closed.</p>{/if}
    </div>
  {/if}
  {/if}
</section>

<section class="bz-panel bz-mt ar-panel">
  <h3 class="bz-title" style="font-size:12px">HOW THE BENCH DECIDES</h3>
  <div class="bz-grid three bz-mt">
    <div class="ar-law"><b>BLIND BALLOTS</b><p>No ward sees another's vote before the seal — no anchoring, no herd.</p></div>
    <div class="ar-law"><b>QUORUM OF FIVE</b><p>Five of eight must agree to overturn. Anything less and the ruling stands.</p></div>
    <div class="ar-law"><b>SEALED TRANSCRIPT</b><p>The deliberation hashes into the record — appeal math is auditable forever.</p></div>
  </div>
</section>

<style>
  .ar-panel { max-width: 620px; margin-left: auto; margin-right: auto; }
  .ar-law { font-size: 11.5px; color: var(--dim); line-height: 1.6; }
  .ar-law b { display: block; color: var(--ink); font-size: 10px; letter-spacing: 2px; margin-bottom: 6px; }
  .ar-law p { margin: 0; }
</style>
