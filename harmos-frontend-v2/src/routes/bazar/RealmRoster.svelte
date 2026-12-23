<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // RealmRoster — 6.4A "The Muster Roll" (20/26 · #/bazar/realm/:slug/roster)
  // Every member answers roll call: present souls carry a tally mark in
  // the margin, removed souls are struck through but never erased — the
  // roll is a record, not a rewrite. The owner's four hammers are ink
  // marks in the same margin: remove, reinstate, set_role, verify_note.
  // Motifs unique to this screen: margin tallies, struck names, ruled
  // roll lines. Not the ledger table (3.2A) — that is a two-page book
  // of entries; this is a single-column roll with a margin.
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
      <h2 class="bz-title">THE MUSTER ROLL</h2>
<p class="harmos-plain-sub" data-plain-subtitle="1">People participating in this community group.</p>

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
        "Pinned verify notes: the console's word on a herald, public to the owner",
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
    <div class="bz-empty">CALLING THE ROLL…</div>
  {:else if members.length === 0 && !err}
    <div class="bz-empty">NO MEMBERS UNDER THIS FILTER.</div>
  {:else}
    <div class="mr-roll">
      {#each members as m, i (m.herald_id)}
        <div class="mr-line" class:mr-struck={!m.is_active} style="--i:{i}">
          <!-- the margin: presence tally + role rank -->
          <div class="mr-margin" aria-hidden="true">
            {#if m.is_active}
              <svg class="mr-tally" viewBox="0 0 18 22">
                <path d="M 3 18 L 15 4" stroke="var(--bz-gold)" stroke-width="2"
                      stroke-linecap="round" fill="none" />
              </svg>
            {:else}
              <svg class="mr-tally" viewBox="0 0 18 22">
                <path d="M 3 4 L 15 18 M 15 4 L 3 18" stroke="var(--alert)"
                      stroke-width="1.6" stroke-linecap="round" fill="none" />
              </svg>
            {/if}
          </div>

          <div class="mr-body">
            <div class="mr-id">
              <button class="mr-name" data-nav onclick={() => go(`/bazar/herald/${m.herald_id}`)}>
                {m.display_name ?? `Herald ${m.herald_id.slice(0, 10)}`}
              </button>
              <span class="mr-sub">
                <span class="bz-state-chip" style="color:{m.role === 'owner' ? 'var(--bz-gold)' : m.role === 'moderator' ? 'var(--intel)' : 'var(--dim)'}">{m.role.toUpperCase()}</span>
                {#if m.verdict_score !== undefined}
                  <span style="color:{verdictColor(m.verdict_score)}; font-size:11px">V{m.verdict_score}</span>
                {/if}
                <span class="bz-dim" style="font-size:10px">joined {fmtAgo(m.joined_at)}</span>
              </span>
              {#if m.verify_note}
                <span class="mr-note">◈ {m.verify_note}</span>
              {/if}
            </div>
            <div class="mr-stats">
              <span>{m.realm_deal_count} deals</span>
              <span>{m.realm_vouch_count} vouches</span>
            </div>
            <div class="mr-actions">
              {#if m.role !== "owner" && m.is_active}
                <button class="bz-btn ghost mr-btn" disabled={busyId === m.herald_id}
                        onclick={() => hammer(m.herald_id, "set_role",
                          { role: m.role === "moderator" ? "member" : "moderator" })}>
                  {m.role === "moderator" ? "RELIEVE" : "MAKE MOD"}
                </button>
                <button class="bz-btn ghost mr-btn" disabled={busyId === m.herald_id}
                        onclick={() => { noteFor = noteFor === m.herald_id ? "" : m.herald_id; noteText = ""; }}>
                  NOTE
                </button>
                <button class="bz-btn danger mr-btn" disabled={busyId === m.herald_id}
                        onclick={() => { reasonFor = m.herald_id; reasonAction = "remove"; reasonText = ""; }}>
                  REMOVE
                </button>
              {:else if !m.is_active}
                <button class="bz-btn cyan mr-btn" disabled={busyId === m.herald_id}
                        onclick={() => { reasonFor = m.herald_id; reasonAction = "reinstate"; reasonText = ""; }}>
                  REINSTATE
                </button>
              {:else}
                <span class="bz-dim" style="font-size:9.5px; letter-spacing:1.5px">THE CROWN — UNTOUCHABLE</span>
              {/if}
            </div>

            {#if noteFor === m.herald_id}
              <div class="mr-inkbox">
                <input class="bz-input" maxlength="256" bind:value={noteText}
                       placeholder="Verify note: pinned to this roll line, public to the console" />
                <div class="bz-row" style="margin-top:8px">
                  <button class="bz-btn cyan mr-btn" disabled={!noteText.trim() || busyId === m.herald_id}
                          onclick={() => hammer(m.herald_id, "verify_note", { note: noteText.trim() })}>
                    PIN THE NOTE
                  </button>
                  <button class="bz-btn ghost mr-btn" onclick={() => (noteFor = "")}>CANCEL</button>
                </div>
              </div>
            {/if}
            {#if reasonFor === m.herald_id}
              <div class="mr-inkbox">
                <input class="bz-input" maxlength="256" bind:value={reasonText}
                       placeholder="Public reason: required, sealed into the record" />
                <div class="bz-row" style="margin-top:8px">
                  <button class="bz-btn danger mr-btn" disabled={!reasonText.trim() || busyId === m.herald_id}
                          onclick={() => hammer(m.herald_id, reasonAction, { note: reasonText.trim() })}>
                    {reasonAction === "remove" ? "STRIKE FROM THIS REALM" : "RESTORE THE PASSPORT"}
                  </button>
                  <button class="bz-btn ghost mr-btn" onclick={() => (reasonFor = "")}>CANCEL</button>
                </div>
              </div>
            {/if}

            {#if rowMsg[m.herald_id]}<div class="bz-ok" style="margin:8px 0 0">{rowMsg[m.herald_id]}</div>{/if}
            {#if rowErr[m.herald_id]}<div class="bz-err" style="margin:8px 0 0">{rowErr[m.herald_id]}</div>{/if}
          </div>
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


<p class="a11y-status" role="status" aria-live="polite">{#if err}err{/if}</p>
<style>
  /* ── the roll: margin + ruled lines ──────────────────────────────── */
  .mr-roll {
    display: flex; flex-direction: column;
    border: 1px solid var(--line); border-radius: 10px; overflow: hidden;
  }
  .mr-line { opacity: 1; transform: translateX(0); 
    display: grid; grid-template-columns: 34px 1fr;
    border-bottom: 1px solid rgb(var(--pal-ffffff) / 0.045);
    background: rgb(var(--pal-ffffff) / 0.012);
    
    
  }
  .mr-line:last-child { border-bottom: none; }
  .mr-margin {
    display: grid; place-items: center;
    border-right: 1px solid var(--bz-gold-faint);
    background: rgb(var(--pal-ffffff) / 0.025);
  }
  .mr-tally { width: 16px; height: 20px; }
  .mr-body { padding: 12px 14px; display: flex; flex-direction: column; gap: 8px; }
  .mr-struck .mr-body { opacity: 0.55; }
  .mr-struck .mr-name { text-decoration: line-through; text-decoration-color: var(--alert); }

  .mr-id { display: flex; flex-direction: column; gap: 5px; }
  .mr-name {
    background: none; border: none; padding: 0; cursor: pointer;
    color: var(--ink); font-family: inherit; font-size: 13px; text-align: left;
  }
  .mr-name:hover { color: var(--bz-gold-ink); }
  .mr-sub { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; }
  .mr-note { font-size: 10.5px; color: var(--seal); }
  .mr-stats { display: flex; gap: 14px; font-size: 10.5px; color: var(--dim); }
  .mr-actions { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
  .mr-btn { padding: 7px 12px; font-size: 9.5px; }
  .mr-inkbox { border-top: 1px dashed var(--bz-gold-faint); padding-top: 10px; }

  @media (prefers-reduced-motion: reduce) {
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
