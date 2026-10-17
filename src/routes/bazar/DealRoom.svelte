<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // DealRoom — the notary room (12/26 · #/bazar/deal/:id)
  // Everything m08 renders in one call: deal, masked parties, listing,
  // latest proof/shipment/delivery, and the sealed timeline. The action
  // rail is state-driven — the room offers exactly what the current
  // state allows, nothing else:
  //   draft        → negotiate terms · seller AGREES · either CANCELS
  //   agreed       → buyer seals payment proof (DropZone → hash → PUT → seal)
  //   proof_sealed → seller ships (tracking) or delivers digital payload
  //   shipped      → buyer confirms receipt
  //   delivered    → inspection runs, then COMPLETED
  //   any live     → messages · verify-chain · evidence pack · DISPUTE
  // Harmos never touches the money — the room seals PROOFS.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bz, bzToken, fmtMoney, fmtTs, shortHash, shortId, errLine,
           DEAL_STATE_META, PAYMENT_METHODS } from "../../lib/bazar.svelte";
  import ObserverVeil from "./ObserverVeil.svelte";
  import DropZone from "./w/DropZone.svelte";
  import ChainRiver from "./w/ChainRiver.svelte";

  let { id }: { id: string } = $props();

  let room = $state<Record<string, any> | null>(null);
  let err = $state("");
  let loading = $state(true);
  // OBSERVER SEAM (phase 20): no token renders the plane behind the veil
  // instead of bouncing to the phone gate.
  const observer = !bzToken();
  let busy = $state(false);
  let actionErr = $state("");
  let actionOk = $state("");

  // terms / messages
  let termsNotes = $state("");
  let message = $state("");
  // proof
  let proofMethod = $state("bank_transfer");
  let proofAmount = $state("");
  let proofSealed = $state<{ file: File; sha256: string } | null>(null);
  let proofKey = $state("");
  // shipment / digital
  let courier = $state("");
  let tracking = $state("");
  let digitalNote = $state("");
  let digitalKey = $state("");
  // dispute
  let disputeOpen = $state(false);
  let disputeClaim = $state("");
  // chain
  let chainRunning = $state(false);
  let chainResults = $state<boolean[] | null>(null);
  let chainOk = $state<boolean | null>(null);

  const deal = $derived(room?.deal ?? {});
  const listing = $derived(room?.listing ?? {});
  const parties = $derived(room?.parties ?? {});
  const stateName = $derived(String(deal.state ?? "draft").toLowerCase());
  const meta = $derived(DEAL_STATE_META[stateName] ?? DEAL_STATE_META.draft);
  const myRole = $derived(room?.my_role ??
    ((bz.session?.herald as { herald_id?: string } | null)?.herald_id === deal.buyer_herald_id
      ? "buyer" : "seller"));
  const isBuyer = $derived(myRole === "buyer");
  const terminal = $derived(["completed", "cancelled", "resolved"].includes(stateName));
  const timeline = $derived((room?.timeline ?? room?.events ?? []) as
    { label?: string; event?: string; hash?: string; leaf_hash?: string; at?: number; created_at?: number }[]);

  const leaves = $derived(timeline.map((e) => ({
    label: (e.label ?? e.event ?? "event").toUpperCase().replace(/_/g, " "),
    hash: e.hash ?? e.leaf_hash,
    at: e.at ?? e.created_at,
  })));

  async function refresh(): Promise<void> {
    const t = bzToken();
    if (!t) { loading = false; return; }  // observer: the veil stands in
    try {
      room = await gateway.bazar.dealRoom(t, id);
      err = "";
    } catch (e) {
      err = errLine(e);
    } finally {
      loading = false;
    }
  }

  async function act(fn: () => Promise<unknown>, okMsg: string): Promise<void> {
    busy = true; actionErr = ""; actionOk = "";
    try {
      await fn();
      actionOk = okMsg;
      await refresh();
    } catch (e) {
      actionErr = errLine(e);
    } finally {
      busy = false;
    }
  }

  function needToken(): string | null {
    const t = bzToken();
    if (!t) go("/bazar/enter");
    return t;
  }

  const saveTerms = () => act(async () => {
    await gateway.bazar.dealTerms(needToken()!, id, { notes: termsNotes });
  }, "TERMS RE-SEALED — the other side sees exactly what changed.");

  const agree = () => act(async () => {
    await gateway.bazar.dealAgree(needToken()!, id);
  }, "AGREED — the ship-by clock is running.");

  async function onProofHashed(r: { file: File; sha256: string }): Promise<void> {
    const t = needToken(); if (!t) return;
    actionErr = "";
    try {
      const sign = await gateway.bazar.uploadSign(t, {
        filename: r.file.name, content_type: r.file.type || "application/octet-stream",
        byte_size: r.file.size, content_sha256: r.sha256,
      });
      await gateway.bazar.uploadPut(sign.upload_url, sign.headers ?? {}, r.file);
      proofKey = sign.key ?? sign.r2_key ?? "";
      proofSealed = r;
    } catch (e) {
      actionErr = errLine(e);
    }
  }

  const sealProof = () => act(async () => {
    if (!proofSealed) throw new Error("hash the proof file first — the dropzone above");
    await gateway.bazar.dealProof(needToken()!, id, {
      method: proofMethod,
      r2_key: proofKey || undefined,
      content_sha256: proofSealed.sha256,
      amount: proofAmount ? Number(proofAmount) : undefined,
      currency: deal.currency,
    });
  }, "PROOF SEALED — the seller is asked to acknowledge.");

  const ship = () => act(async () => {
    await gateway.bazar.dealShipment(needToken()!, id,
      { courier: courier.trim(), tracking_no: tracking.trim() });
  }, "TRACKING SEALED — the buyer watches the road now.");

  const deliverDigital = () => act(async () => {
    await gateway.bazar.dealDeliverDigital(needToken()!, id,
      { note: digitalNote.trim() || undefined, r2_key: digitalKey || undefined });
  }, "DIGITAL DELIVERY SEALED.");

  const confirm = () => act(async () => {
    await gateway.bazar.dealConfirm(needToken()!, id, {});
  }, "RECEIPT CONFIRMED — the deal completes and the Verdicts move.");

  const cancel = () => act(async () => {
    await gateway.bazar.dealCancel(needToken()!, id, {});
  }, "CANCELLED — sealed, like everything else.");

  const sendMessage = () => act(async () => {
    await gateway.bazar.dealMessage(needToken()!, id, { body: message });
    message = "";
  }, "");

  async function verifyChain(): Promise<void> {
    const t = needToken(); if (!t) return;
    chainRunning = true; chainResults = null; chainOk = null;
    try {
      const res = await gateway.bazar.dealVerifyChain(t, id);
      const checks = res.leaves ?? res.checks ?? [];
      const mapped: boolean[] = checks.map((c: any) => c.valid !== false);
      chainResults = mapped;
      chainOk = res.valid ?? res.chain_valid ?? mapped.every(Boolean);
    } catch (e) {
      chainOk = false;
      actionErr = errLine(e);
    } finally {
      // let the river finish its sweep visually
      setTimeout(() => { chainRunning = false; }, Math.min(3600, 240 + leaves.length * 220));
    }
  }

  async function exportEvidence(): Promise<void> {
    const t = needToken(); if (!t) return;
    try {
      const pack = await gateway.bazar.dealEvidence(t, id);
      const blob = new Blob([JSON.stringify(pack, null, 2)], { type: "application/json" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = `harmos-deal-${id.slice(0, 8)}-evidence.json`;
      a.click();
      URL.revokeObjectURL(a.href);
    } catch (e) {
      actionErr = errLine(e);
    }
  }

  const openDispute = () => act(async () => {
    const res = await gateway.bazar.dealDispute(needToken()!, id,
      { claim: disputeClaim.trim() }) as Record<string, any>;
    const disputeId = res.dispute?.dispute_id ?? res.dispute_id;
    disputeOpen = false;
    if (disputeId) go(`/bazar/dispute/${disputeId}`);
  }, "DISPUTE OPENED — the court has the file.");

  onMount(refresh);
</script>

{#if loading}
  <div class="bz-empty">STEPPING INTO THE ROOM…</div>
{:else if observer}
  <section class="bz-panel">
    <div class="bz-spread">
      <div>
        <span class="bz-state-chip" style="color:var(--intel)">NOTARY ROOM</span>
        <h2 class="bz-title bz-mt" style="font-size:18px">THE DEAL ROOM</h2>
      </div>
    </div>
    <ObserverVeil
      plane="THE DEAL ROOM"
      what="One room per deal — terms, masked parties, the state rail, and every proof sealed onto the chain as it happens. Harmos never touches the money; the room seals PROOFS."
      sees={[
        "The state rail — draft to completed — with the exact action the room waits for",
        "The sealed timeline, verifiable leaf by leaf with one click",
        "Room messages, the evidence pack, and the court door if it all goes wrong",
      ]} />
    <div class="bz-row bz-mt">
      <button class="bz-btn ghost" data-nav onclick={() => go("/bazar/deals")}>BACK TO THE INBOX</button>
    </div>
  </section>
{:else if err}
  <div class="bz-panel"><div class="bz-err">{err}</div>
    <button class="bz-btn ghost" data-nav onclick={() => go("/bazar/deals")}>BACK TO THE INBOX</button></div>
{:else}
  <div class="dr-head bz-panel">
    <div class="bz-spread">
      <div>
        <span class="bz-state-chip" style="color:{meta.color}">{meta.label}</span>
        <h2 class="bz-title bz-mt" style="font-size:18px">{listing.title ?? `Deal ${deal.deal_no ?? id.slice(0, 8)}`}</h2>
        <p class="bz-sub" style="margin:0">
          You are the <b style="color:var(--ink)">{myRole?.toUpperCase()}</b> ·
          room <span class="bz-hash">{id.slice(0, 12)}…</span>
        </p>
      </div>
      <div class="dr-price">{fmtMoney(deal.price ?? listing.price, deal.currency ?? listing.currency)}</div>
    </div>

    <!-- the state rail -->
    <div class="dr-rail" aria-label="Deal progress">
      {#each ["draft", "agreed", "proof_sealed", "shipped", "delivered", "completed"] as s (s)}
        {@const m = DEAL_STATE_META[s]}
        <div class="dr-step" class:done={meta.step > m.step} class:now={meta.step === m.step && !terminal}
             style="--sc:{m.color}">
          <span class="dr-dot"></span><span class="dr-step-label">{m.label}</span>
        </div>
      {/each}
    </div>
  </div>

  <div class="dr-grid">
    <div class="dr-main">
      <!-- THE ACTION RAIL — state-driven -->
      <section class="bz-panel">
        <h3 class="bz-title" style="font-size:12px">WHAT THIS ROOM WAITS FOR</h3>

        {#if terminal}
          <div class="bz-empty">THIS ROOM IS {meta.label} — the record below is final and sealed.</div>
        {:else if stateName === "draft"}
          <p class="dr-p">Terms are on the table. Edit them (every edit re-seals), then the
            <b> seller</b> agrees and the clock starts.</p>
          <label class="bz-label" for="dr-terms">TERMS & NOTES</label>
          <textarea id="dr-terms" class="bz-textarea" bind:value={termsNotes}
                    placeholder="Courier preference, license hints, handover notes — price and currency are the sealed manifest, not terms."></textarea>
          <div class="bz-row bz-mt">
            <button class="bz-btn ghost" onclick={saveTerms} disabled={busy || !termsNotes.trim()}>RE-SEAL TERMS</button>
            {#if !isBuyer}
              <button class="bz-btn" onclick={agree} disabled={busy}>AGREE — START THE CLOCK</button>
            {/if}
            <button class="bz-btn danger" onclick={cancel} disabled={busy}>CANCEL</button>
          </div>
        {:else if stateName === "agreed"}
          {#if isBuyer}
            <p class="dr-p">Move the money the way you both agreed — then <b>seal the proof</b>.
              Harmos never holds funds; the proof is what goes on the chain.</p>
            <div class="bz-grid two">
              <div>
                <label class="bz-label" for="dr-method">METHOD</label>
                <select id="dr-method" class="bz-select" bind:value={proofMethod}>
                  {#each PAYMENT_METHODS as m (m)}<option value={m}>{m.replace("_", " ").toUpperCase()}</option>{/each}
                </select>
              </div>
              <div>
                <label class="bz-label" for="dr-amount">AMOUNT SENT</label>
                <input id="dr-amount" class="bz-input" type="number" min="0" step="0.01" bind:value={proofAmount} />
              </div>
            </div>
            <span class="bz-label">THE PROOF — HASHED ON YOUR DEVICE FIRST</span>
            <DropZone hint="Drop the transfer receipt / photo of the handover"
                      onsealed={onProofHashed} />
            <button class="bz-btn bz-mt" onclick={sealProof} disabled={busy || !proofSealed}>
              {busy ? "SEALING…" : "SEAL THE PAYMENT PROOF"}
            </button>
          {:else}
            <div class="bz-empty">WAITING ON THE BUYER'S SEALED PROOF — you agreed; the ball is in their court.</div>
          {/if}
        {:else if stateName === "proof_sealed"}
          {#if !isBuyer}
            {#if String(listing.listing_type ?? "physical") === "digital"}
              <p class="dr-p">Proof acknowledged? Deliver the digital goods — the payload seals as its own leaf.</p>
              <label class="bz-label" for="dr-dnote">DELIVERY NOTE</label>
              <textarea id="dr-dnote" class="bz-textarea" bind:value={digitalNote}
                        placeholder="License key delivered via… / account transferred as…"></textarea>
              <button class="bz-btn bz-mt" onclick={deliverDigital} disabled={busy}>SEAL THE DIGITAL DELIVERY</button>
            {:else}
              <p class="dr-p">Proof acknowledged. <b>Ship the goods</b> — the tracking leaf seals onto the chain.</p>
              <div class="bz-grid two">
                <div>
                  <label class="bz-label" for="dr-courier">COURIER</label>
                  <input id="dr-courier" class="bz-input" placeholder="TCS / DHL / Leopard" bind:value={courier} />
                </div>
                <div>
                  <label class="bz-label" for="dr-track">TRACKING NO</label>
                  <input id="dr-track" class="bz-input" placeholder="PK123456789" bind:value={tracking} />
                </div>
              </div>
              <button class="bz-btn bz-mt" onclick={ship} disabled={busy || !courier.trim() || !tracking.trim()}>SEAL THE SHIPMENT</button>
            {/if}
          {:else}
            <div class="bz-empty">YOUR PROOF IS SEALED — waiting on the seller to ship or deliver.</div>
          {/if}
        {:else if stateName === "shipped"}
          {#if isBuyer}
            <p class="dr-p">The goods are on the road. When they arrive and pass your
              inspection window, <b>confirm receipt</b> — that seals the deal complete
              and moves both Verdicts.</p>
            <button class="bz-btn" onclick={confirm} disabled={busy}>CONFIRM RECEIPT — COMPLETE THE DEAL</button>
          {:else}
            <div class="bz-empty">SHIPPED AND SEALED — waiting on the buyer's confirmation.</div>
          {/if}
        {:else if stateName === "delivered"}
          {#if isBuyer}
            <p class="dr-p">Delivered. Inspect inside your window, then confirm.</p>
            <button class="bz-btn" onclick={confirm} disabled={busy}>CONFIRM — COMPLETE THE DEAL</button>
          {:else}
            <div class="bz-empty">DELIVERED — the buyer's inspection window is running.</div>
          {/if}
        {/if}

        {#if actionOk}<div class="bz-ok">{actionOk}</div>{/if}
        {#if actionErr}<div class="bz-err">{actionErr}</div>{/if}
      </section>

      <!-- THE SEALED TIMELINE -->
      <section class="bz-panel bz-mt">
        <div class="bz-spread">
          <h3 class="bz-title" style="font-size:12px">THE SEALED TIMELINE</h3>
          <div class="bz-row">
            <button class="bz-btn ghost" onclick={verifyChain} disabled={chainRunning || leaves.length === 0}>
              {chainRunning ? "VERIFYING…" : "VERIFY THE CHAIN"}
            </button>
            <button class="bz-btn ghost" onclick={exportEvidence}>EVIDENCE PACK</button>
          </div>
        </div>
        <ChainRiver {leaves} running={chainRunning} results={chainResults} />
        {#if chainOk === true}<div class="bz-ok">CHAIN VERIFIED — every leaf links to the one before it. Math, not promises.</div>{/if}
        {#if chainOk === false}<div class="bz-err">CHAIN BROKE — a leaf does not link. Export the evidence pack; this is exactly what it is for.</div>{/if}
      </section>
    </div>

    <div class="dr-side">
      <!-- PARTIES -->
      <section class="bz-panel">
        <h3 class="bz-title" style="font-size:12px">THE PARTIES — MASKED</h3>
        <dl class="bz-mt">
          <div class="bz-kv"><dt>BUYER</dt><dd>V{parties.buyer?.verdict_score ?? "—"} · {shortId(parties.buyer?.herald_id)}</dd></div>
          <div class="bz-kv"><dt>SELLER</dt><dd>V{parties.seller?.verdict_score ?? "—"} · {shortId(parties.seller?.herald_id)}</dd></div>
          <div class="bz-kv"><dt>OPENED</dt><dd>{fmtTs(deal.created_at)}</dd></div>
          {#if deal.ship_by}
            <div class="bz-kv"><dt>SHIP BY</dt><dd>{fmtTs(deal.ship_by)}</dd></div>
          {/if}
          {#if deal.chain_head}
            <div class="bz-kv"><dt>CHAIN HEAD</dt><dd class="bz-hash">{shortHash(deal.chain_head)}</dd></div>
          {/if}
        </dl>
        {#if listing.listing_id}
          <button class="bz-btn ghost bz-mt" data-nav onclick={() => go(`/bazar/listing/${listing.listing_id}`)}>THE SEALED MANIFEST</button>
        {/if}
      </section>

      <!-- ROOM MESSAGES -->
      <section class="bz-panel">
        <h3 class="bz-title" style="font-size:12px">ROOM MESSAGES</h3>
        <div class="dr-msgs">
          {#each (room?.messages ?? []) as m, i (i)}
            <div class="dr-msg" class:mine={m.herald_id === (bz.session?.herald as any)?.herald_id}>
              <span class="dr-msg-body">{m.body}</span>
              <span class="dr-msg-at">{fmtTs(m.at ?? m.created_at)}</span>
            </div>
          {:else}
            <p class="bz-dim" style="font-size:11px">No words yet — the chain remembers actions, this box carries talk.</p>
          {/each}
        </div>
        {#if !terminal}
          <div class="bz-row" style="margin-top:10px">
            <input class="bz-input" placeholder="Say it inside the room…" bind:value={message}
                   onkeydown={(e) => e.key === "Enter" && message.trim() && sendMessage()} />
            <button class="bz-btn cyan" onclick={sendMessage} disabled={busy || !message.trim()}>SEND</button>
          </div>
        {/if}
      </section>

      <!-- THE COURT DOOR -->
      {#if !terminal}
        <section class="bz-panel dr-court">
          <h3 class="bz-title" style="font-size:12px; color:var(--alert)">SOMETHING GONE WRONG?</h3>
          <p class="dr-p">Open a dispute and the court weighs the sealed record — the
            chain is the witness that cannot lie.</p>
          {#if !disputeOpen}
            <button class="bz-btn danger" onclick={() => (disputeOpen = true)}>OPEN A DISPUTE</button>
          {:else}
            <label class="bz-label" for="dr-claim">YOUR CLAIM — PUBLIC, LENGTH-CAPPED</label>
            <textarea id="dr-claim" class="bz-textarea" maxlength="560" bind:value={disputeClaim}
                      placeholder="What happened, in plain words. The record carries the rest."></textarea>
            <div class="bz-row bz-mt">
              <button class="bz-btn danger" onclick={openDispute} disabled={busy || !disputeClaim.trim()}>FILE IT WITH THE COURT</button>
              <button class="bz-btn ghost" onclick={() => (disputeOpen = false)}>STAND DOWN</button>
            </div>
          {/if}
        </section>
      {/if}
    </div>
  </div>
{/if}

<style>
  .dr-price { font-size: 24px; font-weight: 600; color: #f5c66b; }
  .dr-rail { display: flex; gap: 4px; margin-top: 16px; flex-wrap: wrap; }
  .dr-step { display: flex; align-items: center; gap: 6px; padding: 4px 8px; opacity: 0.4; }
  .dr-step.done { opacity: 0.85; }
  .dr-step.now { opacity: 1; }
  .dr-dot { width: 8px; height: 8px; border-radius: 50%; border: 1.5px solid var(--sc); }
  .dr-step.done .dr-dot, .dr-step.now .dr-dot { background: var(--sc); box-shadow: 0 0 8px var(--sc); }
  .dr-step-label { font-size: 8.5px; letter-spacing: 1.4px; color: var(--sc); }
  .dr-grid { display: grid; grid-template-columns: 1.7fr 1fr; gap: 16px; margin-top: 16px; }
  @media (max-width: 940px) { .dr-grid { grid-template-columns: 1fr; } }
  .dr-main, .dr-side { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
  .dr-p { font-size: 12.5px; color: var(--ink); line-height: 1.7; margin: 8px 0 12px; }
  .dr-msgs { display: flex; flex-direction: column; gap: 8px; max-height: 260px; overflow-y: auto; margin-top: 10px; }
  .dr-msg {
    background: rgba(255, 255, 255, 0.03); border: 1px solid var(--line);
    border-radius: 8px; padding: 8px 10px; display: flex; flex-direction: column; gap: 3px;
  }
  .dr-msg.mine { border-color: rgba(0, 229, 255, 0.25); }
  .dr-msg-body { font-size: 12px; color: var(--ink); line-height: 1.5; white-space: pre-wrap; }
  .dr-msg-at { font-size: 9px; color: var(--dim); }
  .dr-court { border-color: rgba(255, 92, 92, 0.25); }
</style>
