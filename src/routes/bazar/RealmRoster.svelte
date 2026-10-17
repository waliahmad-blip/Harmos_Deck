<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // RealmRoster — the owner's roster (20/26 · #/bazar/realm/:slug/roster)
  // Every member, their per-realm stats, and the four hammers — remove,
  // reinstate, set_role, verify_note. Drop 5 wires the last two for
  // real: owner-only role changes (the crown never moves), and console-
  // written verify notes into the column migration 0004 adds.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bzToken, fmtAgo, errLine, verdictColor } from "../../lib/bazar.svelte";
  import ObserverVeil from "./ObserverVeil.svelte";

  let { slug }: { slug: string } = $props();

  interface Member {
    herald_id: string; role: string; realm_deal_count: number;
    realm_vouch_count: number; is_active: boolean; joined_at?: number;
    verify_note?: string | null; verdict_score?: number; display_name?: string;
  }

  let members = $state<Member[]>([]);
  let total = $state(0);
  let page = $state(1);
  let roleFilter = $state("");
  let err = $state("");
  let loading = $state(true);
  // OBSERVER SEAM (phase 20): no token renders the plane behind the veil
  // instead of bouncing to the phone gate.
  const observer = !bzToken();
  let busyId = $state("");
  let rowMsg = $state<Record<string, string>>({});
  let rowErr = $state<Record<string, string>>({});
  let noteFor = $state("");
  let noteText = $state("");
  let reasonFor = $state("");
  let reasonText = $state("");
  let reasonAction = $state("");

  async function sweep(): Promise<void> {
    const t = bzToken();
    if (!t) { loading = false; return; }  // observer: the veil stands in
    loading = true; err = "";
    try {
      const res = await gateway.bazar.realmMembers(t, slug, {
        role: roleFilter || undefined, page, per_page: 25,
      });
      members = (res.items ?? res.members ?? []) as Member[];
      total = res.total ?? members.length;
    } catch (e) {
      err = errLine(e);
      members = [];
    } finally {
      loading = false;
    }
  }

  async function hammer(heraldId: string, action: string,
                        extra: Record<string, string> = {}): Promise<void> {
    const t = bzToken();
    if (!t) { go("/bazar/enter"); return; }
    busyId = heraldId;
    rowMsg = { ...rowMsg, [heraldId]: "" };
    rowErr = { ...rowErr, [heraldId]: "" };
    try {
      const res = await gateway.bazar.realmMemberAction(t, slug, heraldId,
        { action, ...extra });
      rowMsg = { ...rowMsg, [heraldId]:
        action === "set_role" ? `ROLE → ${res.role?.toUpperCase()}`
        : action === "verify_note" ? "NOTE PINNED"
        : `${action.toUpperCase()}D — sealed with the stated reason` };
      noteFor = ""; reasonFor = "";
      await sweep();
    } catch (e) {
      rowErr = { ...rowErr, [heraldId]: errLine(e) };
    } finally {
      busyId = "";
    }
  }

  onMount(sweep);
</script>

<section class="bz-panel">
  <div class="bz-spread">
    <div>
      <h2 class="bz-title">THE ROSTER</h2>
      <p class="bz-sub">{total} souls under this realm's law. Access actions only —
        no hammer here touches a Verdict, a deal, or a ruling.</p>
    </div>
    <button class="bz-btn ghost" data-nav onclick={() => go(`/bazar/realm/${slug}/console`)}>THE CONSOLE</button>
  </div>

  {#if observer}
    <ObserverVeil
      plane="THE ROSTER"
      what="Every member of this realm, their per-realm stats, and the owner's four hammers — remove, reinstate, set_role, verify_note. Access actions only: no hammer here touches a Verdict, a deal, or a ruling."
      sees={[
        "The full member list with roles, Verdict scores, deals and vouches inside this realm",
        "Pinned verify notes — the console's word on a herald, public to the owner",
        "The honest count of souls under this realm's law",
      ]} />
  {:else}
  <div class="bz-row" style="margin-bottom:12px">
    {#each ["", "owner", "moderator", "member"] as r (r)}
      <button class="bz-chip" class:enter={roleFilter === r} style="cursor:pointer"
              onclick={() => { roleFilter = r; page = 1; sweep(); }}>
        {r === "" ? "ALL" : r.toUpperCase() + "S"}
      </button>
    {/each}
  </div>

  {#if err}<div class="bz-err">{err}</div>{/if}
  {#if loading}
    <div class="bz-empty">READING THE ROSTER…</div>
  {:else if members.length === 0 && !err}
    <div class="bz-empty">NO MEMBERS UNDER THIS FILTER.</div>
  {:else}
    <div class="rr-list">
      {#each members as m (m.herald_id)}
        <div class="rr-row" class:inactive={!m.is_active}>
          <div class="rr-id">
            <button class="rr-name" data-nav onclick={() => go(`/bazar/herald/${m.herald_id}`)}>
              {m.display_name ?? `Herald ${m.herald_id.slice(0, 10)}`}
            </button>
            <span class="rr-sub">
              <span class="bz-state-chip" style="color:{m.role === 'owner' ? '#f59e0b' : m.role === 'moderator' ? 'var(--intel)' : 'var(--dim)'}">{m.role.toUpperCase()}</span>
              {#if m.verdict_score !== undefined}
                <span style="color:{verdictColor(m.verdict_score)}; font-size:11px">V{m.verdict_score}</span>
              {/if}
              <span class="bz-dim" style="font-size:10px">joined {fmtAgo(m.joined_at)}</span>
            </span>
            {#if m.verify_note}
              <span class="rr-note">◈ {m.verify_note}</span>
            {/if}
          </div>
          <div class="rr-stats">
            <span>{m.realm_deal_count} deals</span>
            <span>{m.realm_vouch_count} vouches</span>
          </div>
          <div class="rr-actions">
            {#if m.role !== "owner" && m.is_active}
              <button class="bz-btn ghost rr-btn" disabled={busyId === m.herald_id}
                      onclick={() => hammer(m.herald_id, "set_role",
                        { role: m.role === "moderator" ? "member" : "moderator" })}>
                {m.role === "moderator" ? "RELIEVE" : "MAKE MOD"}
              </button>
              <button class="bz-btn ghost rr-btn" disabled={busyId === m.herald_id}
                      onclick={() => { noteFor = noteFor === m.herald_id ? "" : m.herald_id; noteText = ""; }}>
                NOTE
              </button>
              <button class="bz-btn danger rr-btn" disabled={busyId === m.herald_id}
                      onclick={() => { reasonFor = m.herald_id; reasonAction = "remove"; reasonText = ""; }}>
                REMOVE
              </button>
            {:else if !m.is_active}
              <button class="bz-btn cyan rr-btn" disabled={busyId === m.herald_id}
                      onclick={() => { reasonFor = m.herald_id; reasonAction = "reinstate"; reasonText = ""; }}>
                REINSTATE
              </button>
            {:else}
              <span class="bz-dim" style="font-size:9.5px; letter-spacing:1.5px">THE CROWN — UNTOUCHABLE</span>
            {/if}
          </div>

          {#if noteFor === m.herald_id}
            <div class="rr-notebox">
              <input class="bz-input" maxlength="256" bind:value={noteText}
                     placeholder="Verify note — pinned to this roster row, public to the console" />
              <div class="bz-row" style="margin-top:8px">
                <button class="bz-btn cyan rr-btn" disabled={!noteText.trim() || busyId === m.herald_id}
                        onclick={() => hammer(m.herald_id, "verify_note", { note: noteText.trim() })}>
                  PIN THE NOTE
                </button>
                <button class="bz-btn ghost rr-btn" onclick={() => (noteFor = "")}>CANCEL</button>
              </div>
            </div>
          {/if}
          {#if reasonFor === m.herald_id}
            <div class="rr-notebox">
              <input class="bz-input" maxlength="256" bind:value={reasonText}
                     placeholder="Public reason — required, sealed into the record" />
              <div class="bz-row" style="margin-top:8px">
                <button class="bz-btn danger rr-btn" disabled={!reasonText.trim() || busyId === m.herald_id}
                        onclick={() => hammer(m.herald_id, reasonAction, { note: reasonText.trim() })}>
                  {reasonAction === "remove" ? "REMOVE FROM THIS REALM" : "REINSTATE THE PASSPORT"}
                </button>
                <button class="bz-btn ghost rr-btn" onclick={() => (reasonFor = "")}>CANCEL</button>
              </div>
            </div>
          {/if}

          {#if rowMsg[m.herald_id]}<div class="bz-ok" style="margin:8px 0 0">{rowMsg[m.herald_id]}</div>{/if}
          {#if rowErr[m.herald_id]}<div class="bz-err" style="margin:8px 0 0">{rowErr[m.herald_id]}</div>{/if}
        </div>
      {/each}
    </div>

    <div class="bz-row bz-mt" style="justify-content:center">
      <button class="bz-btn ghost" disabled={page <= 1} onclick={() => { page -= 1; sweep(); }}>← PREV</button>
      <span class="bz-chip">PAGE {page}</span>
      <button class="bz-btn ghost" disabled={page * 25 >= total} onclick={() => { page += 1; sweep(); }}>NEXT →</button>
    </div>
  {/if}
  {/if}
</section>

<style>
  .rr-list { display: flex; flex-direction: column; gap: 10px; }
  .rr-row {
    border: 1px solid var(--line); border-radius: 10px; padding: 14px;
    background: rgba(255, 255, 255, 0.02);
    display: flex; flex-direction: column; gap: 8px;
  }
  .rr-row.inactive { opacity: 0.55; }
  .rr-id { display: flex; flex-direction: column; gap: 5px; }
  .rr-name {
    background: none; border: none; padding: 0; cursor: pointer;
    color: var(--ink); font-family: inherit; font-size: 13px; text-align: left;
  }
  .rr-name:hover { color: #f5c66b; }
  .rr-sub { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; }
  .rr-note { font-size: 10.5px; color: var(--seal); }
  .rr-stats { display: flex; gap: 14px; font-size: 10.5px; color: var(--dim); }
  .rr-actions { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
  .rr-btn { padding: 7px 12px; font-size: 9.5px; }
  .rr-notebox { border-top: 1px dashed var(--line); padding-top: 10px; }
</style>
