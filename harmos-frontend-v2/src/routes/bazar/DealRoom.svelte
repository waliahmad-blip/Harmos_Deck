<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // DealRoom → THE LEDGER TABLE (screen 3.2A · #/bazar/deal/:id)
  // ─────────────────────────────────────────────────────────────────────
  // The notary room as a double-entry ledger spread across a desk:
  //
  //   · THE TWO PAGES — room talk inscribes itself where it belongs:
  //     your words on the left page, the counterparty's on the right,
  //     each entry writing itself in as it lands (staggered inscribe).
  //     The gutter between the pages is the room's spine.
  //   · THE DESK EDGE — the action rail is a row of brass stamps along
  //     the desk: the room offers exactly what the current state allows,
  //     and each stamp PRESSES when struck (translate + shadow, silk).
  //   · THE SPINE — the sealed timeline (W1 · the Binding Thread) runs
  //     beneath the pages, verifiable link by link.
  //
  // Everything m08 renders in one call: deal, masked parties, listing,
  // latest proof/shipment/delivery, and the sealed timeline:
  //   draft        → negotiate terms · seller AGREES · either CANCELS
  //   agreed       → buyer seals payment proof (Notary Press → hash → PUT → seal)
  //   proof_sealed → seller ships (tracking) or delivers digital payload
  //   shipped      → buyer confirms receipt
  //   delivered    → inspection runs, then COMPLETED
  //   any live     → messages · verify-chain · evidence pack · DISPUTE
  // Harmos never touches the money — the room seals PROOFS.
  // ═════════════════════════════════════════════════════════════════════
  import { onDestroy, onMount } from "svelte";
  import { declaredKeyClass, type KeyClass } from "../../lib/evidence";
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { bz, bzToken, fmtMoney, fmtTs, shortHash, shortId, errLine,
           DEAL_STATE_META, PAYMENT_METHODS } from "../../lib/bazar.svelte";
  import ObserverVeil from "./ObserverVeil.svelte";
  import DropZone from "./w/DropZone.svelte";
  import ChainRiver from "./w/ChainRiver.svelte";
  import EvidenceBadge from "../../components/EvidenceBadge.svelte";
import ActionRefusal from "../../components/ActionRefusal.svelte";

  let { id }: { id: string } = $props();

  let room = $state<Record<string, any> | null>(null);
  let refusal = $state<{ label: string; message: string; retry?: () => void } | null>(null);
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
  let chainBrokenSeq = $state<number | null>(null);
  let chainEvidence = $state<{ signed: number; legacy: number; label: "MLDSA87" | "NONE"; freshness: string; keyClass: KeyClass } | null>(null);

  const deal = $derived(room?.deal ?? {});
  const listing = $derived(room?.listing ?? {});
  const parties = $derived(room?.parties ?? {});
  const stateName = $derived(String(deal.state ?? "draft").toLowerCase());
  const meta = $derived(DEAL_STATE_META[stateName] ?? DEAL_STATE_META.draft);
  const myHerald = $derived((bz.session?.herald as { herald_id?: string } | null)?.herald_id);
  const myRole = $derived(room?.my_role ??
    (myHerald === deal.buyer_herald_id ? "buyer" : "seller"));
  const isBuyer = $derived(myRole === "buyer");
  const terminal = $derived(["completed", "cancelled", "resolved"].includes(stateName));
  const timeline = $derived((room?.timeline ?? room?.events ?? []) as
    { label?: string; event?: string; hash?: string; leaf_hash?: string; at?: number; created_at?: number;
      signature_hex?: string; signer_key_id?: string; envelope_version?: number; digest_algorithm?: string; key_class?: string }[]);

  const leaves = $derived(timeline.map((e) => ({
    label: (e.label ?? e.event ?? "event").toUpperCase().replace(/_/g, " "),
    hash: e.hash ?? e.leaf_hash,
    at: e.at ?? e.created_at,
    signed: !!(e.signature_hex && e.signature_hex.length > 0),
  })));

  // THE TWO PAGES — room talk split by hand, each side in room order
  const messages = $derived((room?.messages ?? []) as
    { herald_id?: string; body?: string; at?: number; created_at?: number }[]);
  const myWords = $derived(messages.filter((m) => m.herald_id === myHerald));
  const theirWords = $derived(messages.filter((m) => m.herald_id !== myHerald));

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
      if (/provision|signer/i.test(actionErr)) actionErr = `SIGNING KEY NOT PROVISIONED — ${actionErr}`;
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
    try {
      await gateway.bazar.dealTerms(needToken()!, id, { notes: termsNotes });
      refusal = null;
    } catch (e) {
      refusal = { label: "TERMS", message: e instanceof Error ? e.message : "The gateway refused this write." };
    }
  }, "TERMS RE-SEALED: the other side sees exactly what changed.");

  const agree = () => act(async () => {
    try {
      await gateway.bazar.dealAgree(needToken()!, id);
      refusal = null;
    } catch (e) {
      refusal = { label: "AGREEMENT", message: e instanceof Error ? e.message : "The gateway refused this write." };
    }
  }, "AGREED: the ship-by clock is running.");

  async function onProofHashed(r: { file: File; sha256: string }): Promise<void> {
    const t = needToken(); if (!t) return;
    actionErr = "";
    try {
      const sign = await gateway.bazar.uploadSign(t, {
        filename: r.file.name, content_type: r.file.type || "application/octet-stream",
        byte_size: r.file.size, content_sha256: r.sha256, // legacy wire name; value is 128-hex SHA-512
      }).catch((e) => { refusal = { label: "UPLOAD SIGN", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
      await gateway.bazar.uploadPut(sign.upload_url, sign.headers ?? {}, r.file).catch((e) => { refusal = { label: "UPLOAD", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
      proofKey = sign.key ?? sign.r2_key ?? "";
      proofSealed = r;
    } catch (e) {
      actionErr = errLine(e);
    }
  }

  const sealProof = () => act(async () => {
    if (!proofSealed) throw new Error("hash the proof file first: the press above");
    try {
      await gateway.bazar.dealProof(needToken()!, id, {
      method: proofMethod,
      r2_key: proofKey || undefined,
      content_sha256: proofSealed.sha256, // legacy wire name; value is 128-hex SHA-512
      amount: proofAmount ? Number(proofAmount) : undefined,
      currency: deal.currency,
    });
      refusal = null;
    } catch (e) {
      refusal = { label: "PROOF", message: e instanceof Error ? e.message : "The gateway refused this write." };
    }
  }, "PROOF SEALED: the seller is asked to acknowledge.");

  const ship = () => act(async () => {
    try {
      await gateway.bazar.dealShipment(needToken()!, id,
      { courier: courier.trim(), tracking_no: tracking.trim() });
      refusal = null;
    } catch (e) {
      function again() {
        void (async () => {
          try { await gateway.bazar.dealShipment(needToken()!, id,
      { courier: courier.trim(), tracking_no: tracking.trim() }); refusal = null; }
          catch (e2) { refusal = { label: "SHIPMENT", message: e2 instanceof Error ? e2.message : "The gateway refused this write.", retry: again }; }
        })();
      }
      refusal = { label: "SHIPMENT", message: e instanceof Error ? e.message : "The gateway refused this write.", retry: again };
    }
  }, "TRACKING SEALED: the buyer watches the road now.");

  const deliverDigital = () => act(async () => {
    try {
      await gateway.bazar.dealDeliverDigital(needToken()!, id,
      { note: digitalNote.trim() || undefined, r2_key: digitalKey || undefined });
      refusal = null;
    } catch (e) {
      function again() {
        void (async () => {
          try { await gateway.bazar.dealDeliverDigital(needToken()!, id,
      { note: digitalNote.trim() || undefined, r2_key: digitalKey || undefined }); refusal = null; }
          catch (e2) { refusal = { label: "DIGITAL DELIVERY", message: e2 instanceof Error ? e2.message : "The gateway refused this write.", retry: again }; }
        })();
      }
      refusal = { label: "DIGITAL DELIVERY", message: e instanceof Error ? e.message : "The gateway refused this write.", retry: again };
    }
  }, "DIGITAL DELIVERY SEALED.");

  const confirm = () => act(async () => {
    try {
      await gateway.bazar.dealConfirm(needToken()!, id, {});
      refusal = null;
    } catch (e) {
      function again() {
        void (async () => {
          try { await gateway.bazar.dealConfirm(needToken()!, id, {}); refusal = null; }
          catch (e2) { refusal = { label: "CONFIRM", message: e2 instanceof Error ? e2.message : "The gateway refused this write.", retry: again }; }
        })();
      }
      refusal = { label: "CONFIRM", message: e instanceof Error ? e.message : "The gateway refused this write.", retry: again };
    }
  }, "RECEIPT CONFIRMED: the deal completes and the Verdicts move.");

  const cancel = () => act(async () => {
    try {
      await gateway.bazar.dealCancel(needToken()!, id, {});
      refusal = null;
    } catch (e) {
      refusal = { label: "CANCELLATION", message: e instanceof Error ? e.message : "The gateway refused this write." };
    }
  }, "CANCELLED: sealed, like everything else.");

  const sendMessage = () => act(async () => {
    try {
      await gateway.bazar.dealMessage(needToken()!, id, { body: message });
      refusal = null;
    } catch (e) {
      refusal = { label: "MESSAGE", message: e instanceof Error ? e.message : "The gateway refused this write." };
    }
    message = "";
  }, "");

  async function verifyChain(): Promise<void> {
    const t = needToken(); if (!t) return;
    chainRunning = true; chainResults = null; chainOk = null; chainBrokenSeq = null; chainEvidence = null;
    try {
      const res = await gateway.bazar.dealVerifyChain(t, id).catch((e) => { refusal = { label: "CHAIN VERIFY", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Record<string, any>;
      const verified = res.verified === true && typeof res.digest_algorithm === "string" && res.digest_algorithm.length > 0;
      const headMatch = res.head_matches_projection !== false;
      const brokenSeq = typeof res.first_broken_seq === "number" ? res.first_broken_seq : null;
      chainBrokenSeq = brokenSeq;
      chainResults = leaves.map((_, i) => brokenSeq == null ? verified : (i + 1) < brokenSeq);
      chainOk = verified && headMatch;
      const signed = typeof res.signed_events === "number" ? res.signed_events : 0;
      const legacy = typeof res.legacy_unsigned_events === "number" ? res.legacy_unsigned_events : 0;
      const label = res.evidence_label === "MLDSA87" && verified && legacy === 0 ? "MLDSA87" : "NONE";
      const freshness = typeof res.freshness === "string" ? res.freshness : "unestablished";
      chainEvidence = { signed, legacy, label, freshness, keyClass: declaredKeyClass(res) };
    } catch (e) {
      chainOk = false;
      chainResults = leaves.map(() => false);
      actionErr = errLine(e);
    } finally {
      setTimeout(() => { chainRunning = false; }, Math.min(3600, 240 + leaves.length * 220));
    }
  }

  async function exportEvidence(): Promise<void> {
    const t = needToken(); if (!t) return;
    try {
      const pack = await gateway.bazar.dealEvidence(t, id).catch((e) => { refusal = { label: "EVIDENCE", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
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
      { claim: disputeClaim.trim() }).catch((e) => { refusal = { label: "DISPUTE", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Record<string, any>;
    const disputeId = res.dispute?.dispute_id ?? res.dispute_id;
    disputeOpen = false;
    if (disputeId) go(`/bazar/dispute/${disputeId}`);
  }, "DISPUTE OPENED: the court has the file.");


  // The tree/deal is not static. Poll on an interval, but never while the tab is
  // hidden: a background tab must not spend the tenant's rate budget, and a
  // returning tab re-reads immediately so it never shows a stale state as current.
  let pollTimer: ReturnType<typeof setInterval> | null = null;
  function startPolling(): void {
    if (pollTimer !== null) return;
    pollTimer = setInterval(() => { if (!document.hidden) void refresh(); }, 30000);
  }
  function stopPolling(): void {
    if (pollTimer !== null) { clearInterval(pollTimer); pollTimer = null; }
  }
  function onVisibility(): void {
    if (document.hidden) { stopPolling(); return; }
    void refresh();
    startPolling();
  }

  onMount(() => {
    void refresh();
    startPolling();
    document.addEventListener("visibilitychange", onVisibility);
  });
  onDestroy(() => {
    stopPolling();
    document.removeEventListener("visibilitychange", onVisibility);
  });
</script>

{#if loading}
  <div class="bz-empty">OPENING THE LEDGER…</div>
    {#if refusal}<ActionRefusal label={refusal.label} message={refusal.message} dismiss={() => (refusal = null)} retry={refusal.retry} />{/if}
{:else if observer}
  <section class="bz-panel">
    <div class="bz-spread">
      <div>
        <span class="bz-state-chip" style="color:var(--intel)">NOTARY ROOM</span>
        <h2 class="bz-title bz-mt" style="font-size:18px">THE LEDGER TABLE</h2>
<p class="harmos-plain-sub" data-plain-subtitle="1">Agree on terms, track payment, and keep a shared record of the trade.</p>

      </div>
    </div>
    <ObserverVeil
      plane="THE DEAL ROOM"
      what="One room per deal — terms, masked parties, the state rail, and every proof sealed onto the chain as it happens. Harmos never touches the money; the room seals PROOFS."
      sees={[
        "The state rail: draft to completed: with the exact action the room waits for",
        "The sealed timeline, verifiable link by link with one click",
        "Room messages, the evidence pack, and the court door if it all goes wrong",
      ]} />
    <div class="bz-row bz-mt">
      <button class="bz-btn ghost" data-nav onclick={() => go("/bazar/deals")}>BACK TO THE PIGEONHOLES</button>
    </div>
  </section>
{:else if err}
  <div class="bz-panel"><div class="bz-err">{err}</div>
    <button class="bz-btn ghost" data-nav onclick={() => go("/bazar/deals")}>BACK TO THE PIGEONHOLES</button></div>
{:else}
  <!-- the blotter: what this deal is, and what the room waits for -->
  <div class="lt-head bz-panel">
    <div class="bz-spread">
      <div>
        <span class="bz-state-chip" style="color:{meta.color}">{meta.label}</span>
        <h2 class="bz-title bz-mt" style="font-size:18px">{listing.title ?? `Deal ${deal.deal_no ?? id.slice(0, 8)}`}</h2>
        <p class="bz-sub" style="margin:0">
          You are the <b style="color:var(--ink)">{myRole?.toUpperCase()}</b> ·
          room <span class="bz-hash" title={id}>{id.slice(0, 12)}…</span>
        </p>
      </div>
      <div class="lt-price">{fmtMoney(deal.price ?? listing.price, deal.currency ?? listing.currency)}</div>
    </div>

    <!-- the state rail — ledger tabs along the blotter's edge -->
    <div class="lt-rail" aria-label="Deal progress">
      {#each ["draft", "agreed", "proof_sealed", "shipped", "delivered", "completed"] as s (s)}
        {@const m = DEAL_STATE_META[s]}
        <div class="lt-step" class:done={meta.step > m.step} class:now={meta.step === m.step && !terminal}
             style="--sc:{m.color}">
          <span class="lt-tab"></span><span class="lt-step-label">{m.label}</span>
        </div>
      {/each}
    </div>
  </div>

  <div class="lt-atomic mono">Atomic · DB-enforced. This lock prevents duplicate execution; it is not a cryptographic proof.</div>

  <div class="lt-grid">
    <div class="lt-main">
      <!-- THE DESK EDGE — state-driven brass stamps -->
      <section class="bz-panel lt-edge">
        <h3 class="bz-title" style="font-size:12px">THE DESK EDGE — WHAT THIS ROOM WAITS FOR</h3>

        {#if terminal}
          <div class="bz-empty">THIS ROOM IS {meta.label} — the record below is final and sealed.</div>
        {:else if stateName === "draft"}
          <p class="lt-p">Terms are on the table. Edit them (every edit re-seals), then the
            <b> seller</b> agrees and the clock starts.</p>
          <label class="bz-label" for="dr-terms">TERMS & NOTES</label>
          <textarea id="dr-terms" class="bz-textarea" bind:value={termsNotes}
                    placeholder="Courier preference, license hints, handover notes: price and currency are the sealed manifest, not terms."></textarea>
          <div class="bz-row bz-mt">
            <button class="lt-stamp ghost" onclick={saveTerms} disabled={busy || !termsNotes.trim()}>RE-SEAL TERMS</button>
            {#if !isBuyer}
              <button class="lt-stamp" onclick={agree} disabled={busy}>AGREE — START THE CLOCK</button>
            {/if}
            <button class="lt-stamp danger" onclick={cancel} disabled={busy}>CANCEL</button>
          </div>
        {:else if stateName === "agreed"}
          {#if isBuyer}
            <p class="lt-p">Move the money the way you both agreed — then <b>seal the proof</b>.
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
            <DropZone hint="Lay the transfer receipt / photo of the handover on the press"
                      onsealed={onProofHashed} />
            <button class="lt-stamp bz-mt" onclick={sealProof} disabled={busy || !proofSealed}>
              {busy ? "PRESSING…" : "SEAL THE PAYMENT PROOF"}
            </button>
          {:else}
            <div class="bz-empty">WAITING ON THE BUYER'S SEALED PROOF — you agreed; the ball is in their court.</div>
          {/if}
        {:else if stateName === "proof_sealed"}
          {#if !isBuyer}
            {#if String(listing.listing_type ?? "physical") === "digital"}
              <p class="lt-p">Proof acknowledged? Deliver the digital goods — the payload seals as its own page.</p>
              <label class="bz-label" for="dr-dnote">DELIVERY NOTE</label>
              <textarea id="dr-dnote" class="bz-textarea" bind:value={digitalNote}
                        placeholder="License key delivered via… / account transferred as…"></textarea>
              <button class="lt-stamp bz-mt" onclick={deliverDigital} disabled={busy}>SEAL THE DIGITAL DELIVERY</button>
            {:else}
              <p class="lt-p">Proof acknowledged. <b>Ship the goods</b> — the tracking entry binds onto the spine.</p>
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
              <button class="lt-stamp bz-mt" onclick={ship} disabled={busy || !courier.trim() || !tracking.trim()}>SEAL THE SHIPMENT</button>
            {/if}
          {:else}
            <div class="bz-empty">YOUR PROOF IS SEALED — waiting on the seller to ship or deliver.</div>
          {/if}
        {:else if stateName === "shipped"}
          {#if isBuyer}
            <p class="lt-p">The goods are on the road. When they arrive and pass your
              inspection window, <b>confirm receipt</b> — that seals the deal complete
              and moves both Verdicts.</p>
            <button class="lt-stamp" onclick={confirm} disabled={busy}>CONFIRM RECEIPT — COMPLETE THE DEAL</button>
          {:else}
            <div class="bz-empty">SHIPPED AND SEALED — waiting on the buyer's confirmation.</div>
          {/if}
        {:else if stateName === "delivered"}
          {#if isBuyer}
            <p class="lt-p">Delivered. Inspect inside your window, then confirm.</p>
            <button class="lt-stamp" onclick={confirm} disabled={busy}>CONFIRM — COMPLETE THE DEAL</button>
          {:else}
            <div class="bz-empty">DELIVERED — the buyer's inspection window is running.</div>
          {/if}
        {/if}

        {#if actionOk}<div class="bz-ok">{actionOk}</div>{/if}
        {#if actionErr}<div class="bz-err">{actionErr}</div>{/if}
      </section>

      <!-- THE TWO PAGES — the ledger spread, talk inscribed by hand -->
      <section class="bz-panel bz-mt lt-book">
        <h3 class="bz-title" style="font-size:12px">THE ROOM, IN TWO HANDS</h3>
        <div class="lt-pages">
          <div class="lt-page lt-page-l">
            <div class="lt-page-head">YOUR HAND</div>
            {#each myWords as m, i (i)}
              <div class="lt-entry" style="--i:{i}">
                <span class="lt-entry-body">{m.body}</span>
                <span class="lt-entry-at">{fmtTs(m.at ?? m.created_at)}</span>
              </div>
            {:else}
              <p class="bz-dim lt-page-empty">Your pen has not touched the page yet.</p>
            {/each}
          </div>
          <div class="lt-gutter" aria-hidden="true"></div>
          <div class="lt-page lt-page-r">
            <div class="lt-page-head">THEIR HAND</div>
            {#each theirWords as m, i (i)}
              <div class="lt-entry" style="--i:{i}">
                <span class="lt-entry-body">{m.body}</span>
                <span class="lt-entry-at">{fmtTs(m.at ?? m.created_at)}</span>
              </div>
            {:else}
              <p class="bz-dim lt-page-empty">Nothing from across the desk yet.</p>
            {/each}
          </div>
        </div>
        {#if !terminal}
          <div class="bz-row" style="margin-top:12px">
            <input class="bz-input" placeholder="Write it into the ledger…" bind:value={message}
                   onkeydown={(e) => e.key === "Enter" && message.trim() && sendMessage()} />
            <button class="lt-stamp cyan" onclick={sendMessage} disabled={busy || !message.trim()}>INSCRIBE</button>
          </div>
        {/if}
      </section>

      <!-- THE SPINE — the sealed timeline -->
      <section class="bz-panel bz-mt">
        <div class="bz-spread">
          <h3 class="bz-title" style="font-size:12px">THE SPINE — SEALED TIMELINE</h3>
          <div class="bz-row">
            <button class="bz-btn ghost" onclick={verifyChain} disabled={chainRunning || leaves.length === 0}>
              {chainRunning ? "TUGGING THE THREAD…" : "TUG THE THREAD"}
            </button>
            <button class="bz-btn ghost" onclick={exportEvidence}>EVIDENCE PACK</button>
          </div>
        </div>
        <ChainRiver {leaves} running={chainRunning} results={chainResults} />
        <div class="lt-evidence">
          {#if chainEvidence}
            <EvidenceBadge label={chainEvidence.label} recordClass="REAL" keyClass={chainEvidence.keyClass} verification={chainEvidence.label === "MLDSA87" ? "verified" : "unverified"} />
            <span class="lt-evnote mono">{chainEvidence.signed} signed · {chainEvidence.legacy} unsigned (legacy) · freshness {chainEvidence.freshness === "unestablished" ? "not established" : chainEvidence.freshness}.</span>
            {#if chainEvidence.legacy > 0}<span class="bz-legacy mono">unsigned (legacy) — {chainEvidence.legacy} pre-7c event(s) carry evidence NONE.</span>{/if}
          {:else}
            <EvidenceBadge label="NONE" recordClass="REAL" keyClass="UNDECLARED" verification="unverified" />
            <span class="lt-evnote mono">Tug the thread to verify the signed event chain; evidence renders only on real verification.</span>
          {/if}
        </div>
        {#if chainOk === true}<div class="bz-ok">BINDING HOLDS — event-chain tamper-evidence verified. Not freshness, not rollback-proof; anchor checkpoints bind the latest head.</div>{/if}
        {#if chainOk === false}<div class="bz-err">A STITCH SNAPPED{chainBrokenSeq != null ? ` at sequence ${chainBrokenSeq}` : ""} — fail-closed, never green. Export the evidence pack; this is exactly what it is for.</div>{/if}
      </section>
    </div>

    <div class="lt-side">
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
            <div class="bz-kv"><dt>SPINE HEAD</dt><dd class="bz-hash">{shortHash(deal.chain_head)}</dd></div>
          {/if}
        </dl>
        {#if listing.listing_id}
          <button class="bz-btn ghost bz-mt" data-nav onclick={() => go(`/bazar/listing/${listing.listing_id}`)}>THE SEALED MANIFEST</button>
        {/if}
      </section>

      <!-- THE COURT DOOR -->
      {#if !terminal}
        <section class="bz-panel lt-court">
          <h3 class="bz-title" style="font-size:12px; color:var(--alert)">SOMETHING GONE WRONG?</h3>
          <p class="lt-p">Open a dispute and the court weighs the sealed record — the
            chain is the witness that cannot lie.</p>
          {#if !disputeOpen}
            <button class="lt-stamp danger" onclick={() => (disputeOpen = true)}>OPEN A DISPUTE</button>
          {:else}
            <label class="bz-label" for="dr-claim">YOUR CLAIM — PUBLIC, LENGTH-CAPPED</label>
            <textarea id="dr-claim" class="bz-textarea" maxlength="560" bind:value={disputeClaim}
                      placeholder="What happened, in plain words. The record carries the rest."></textarea>
            <div class="bz-row bz-mt">
              <button class="lt-stamp danger" onclick={openDispute} disabled={busy || !disputeClaim.trim()}>FILE IT WITH THE COURT</button>
              <button class="lt-stamp ghost" onclick={() => (disputeOpen = false)}>STAND DOWN</button>
            </div>
          {/if}
        </section>
      {/if}
    </div>
  </div>
{/if}


<p class="a11y-status" role="status" aria-live="polite">{#if err}err{/if}</p>
<style>
  .lt-price { font-size: 24px; font-weight: 600; color: var(--bz-gold-ink, rgb(var(--pal-e8e8e8))); }

  /* ── the state rail as ledger tabs ────────────────────────────────── */
  .lt-rail { display: flex; gap: 4px; margin-top: 16px; flex-wrap: wrap; }
  .lt-step { display: flex; align-items: center; gap: 6px; padding: 4px 8px; opacity: 0.4; }
  .lt-step.done { opacity: 0.85; }
  .lt-step.now { opacity: 1; }
  .lt-tab {
    width: 10px; height: 10px; border: 1.5px solid var(--sc);
    clip-path: polygon(0 0, 100% 0, 100% 70%, 50% 100%, 0 70%);  /* a bookmark tab, not a dot */
  }
  .lt-step.done .lt-tab, .lt-step.now .lt-tab { background: var(--sc); }
  .lt-step-label { font-size: 8.5px; letter-spacing: 1.4px; color: var(--sc); }

  .lt-grid { display: grid; grid-template-columns: 1.7fr 1fr; gap: 16px; margin-top: 16px; }
  @media (max-width: 940px) { .lt-grid { grid-template-columns: 1fr; } }
  .lt-main, .lt-side { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
  .lt-p { font-size: 12.5px; color: var(--ink); line-height: 1.7; margin: 8px 0 12px; }

  /* ── THE DESK EDGE — brass stamps ─────────────────────────────────── */
  .lt-stamp {
    display: inline-flex; align-items: center; justify-content: center; gap: 8px;
    font-family: var(--font-display); font-size: 10.5px; letter-spacing: 2px; font-weight: 600;
    padding: 10px 18px; cursor: pointer;
    color: var(--bz-gold-ink, rgb(var(--pal-e8e8e8)));
    border: 2px solid var(--bz-gold-line-hi, rgb(var(--pal-ffffff) / 0.55));
    border-radius: 3px;
    background:
      linear-gradient(180deg, rgb(var(--pal-ffffff) / 0.14), rgb(var(--pal-ffffff) / 0.05));
    box-shadow: 0 3px 0 var(--bz-gold-lo, rgb(var(--pal-6b6b6b))), 0 5px 12px rgb(var(--pal-000000) / 0.4);
    transition: transform var(--silk-1) var(--silk-out),
                box-shadow var(--silk-1) var(--silk-out),
                opacity var(--silk-1) var(--silk-out);
  }
  .lt-stamp:hover:not(:disabled) { transform: translateY(-1px); box-shadow: 0 4px 0 var(--bz-gold-lo, rgb(var(--pal-6b6b6b))), var(--bz-shadow-gold, 0 4px 26px rgb(var(--pal-ffffff) / 0.14)); }
  .lt-stamp:active:not(:disabled) {
    transform: translateY(2px);              /* the press lands */
    box-shadow: 0 1px 0 var(--bz-gold-lo, rgb(var(--pal-6b6b6b))), 0 2px 6px rgb(var(--pal-000000) / 0.4);
  }
  .lt-stamp:disabled { opacity: 0.4; cursor: not-allowed; }
  .lt-stamp.cyan {
    border-color: rgb(var(--pal-00e5ff) / 0.45); color: var(--harmos);
    background: linear-gradient(180deg, rgb(var(--pal-00e5ff) / 0.1), rgb(var(--pal-00e5ff) / 0.03));
    box-shadow: 0 3px 0 rgb(var(--pal-005a64) / 0.9), 0 5px 12px rgb(var(--pal-000000) / 0.4);
  }
  .lt-stamp.danger {
    border-color: rgb(var(--pal-ff5c5c) / 0.45); color: var(--alert);
    background: linear-gradient(180deg, rgb(var(--pal-ff5c5c) / 0.09), rgb(var(--pal-ff5c5c) / 0.03));
    box-shadow: 0 3px 0 rgb(var(--pal-781e1e) / 0.9), 0 5px 12px rgb(var(--pal-000000) / 0.4);
  }
  .lt-stamp.ghost {
    border-color: var(--line); color: var(--dim); background: none;
    box-shadow: 0 3px 0 rgb(var(--pal-3c4048) / 0.9), 0 5px 12px rgb(var(--pal-000000) / 0.35);
  }
  .lt-stamp.ghost:hover:not(:disabled) { color: var(--ink); }

  /* ── THE TWO PAGES ────────────────────────────────────────────────── */
  .lt-pages { display: grid; grid-template-columns: 1fr 14px 1fr; gap: 0; margin-top: 12px; }
  @media (max-width: 640px) { .lt-pages { grid-template-columns: 1fr; } .lt-gutter { display: none; } }
  .lt-page {
    min-height: 130px; max-height: 260px; overflow-y: auto;
    padding: 10px 12px;
    background: linear-gradient(180deg, rgb(var(--pal-ffffff) / 0.02), rgb(var(--pal-ffffff) / 0.006));
    border: 1px solid var(--line);
  }
  .lt-page-l { border-radius: 8px 2px 2px 8px; }
  .lt-page-r { border-radius: 2px 8px 8px 2px; }
  @media (max-width: 640px) {
    .lt-page-l { border-radius: 8px 8px 2px 2px; }
    .lt-page-r { border-radius: 2px 2px 8px 8px; }
  }
  .lt-gutter {
    background: linear-gradient(90deg,
      rgb(var(--pal-000000) / 0.55), rgb(var(--pal-000000) / 0.15) 50%, rgb(var(--pal-000000) / 0.55));
  }
  .lt-page-head {
    font-size: 8.5px; letter-spacing: 2.2px; color: var(--bz-gold-ink, rgb(var(--pal-e8e8e8)));
    padding-bottom: 6px; margin-bottom: 8px;
    border-bottom: 1px solid var(--bz-gold-line, rgb(var(--pal-ffffff) / 0.32));
  }
  .lt-entry { opacity: 1; transform: translateX(0); 
    display: flex; flex-direction: column; gap: 3px;
    padding: 7px 9px; margin-bottom: 7px;
    border-left: 2px solid var(--bz-gold-line, rgb(var(--pal-ffffff) / 0.32));
    background: rgb(var(--pal-ffffff) / 0.02);
    /* the inscription — each entry writes itself in as it lands */
    
    
  }
  .lt-page-r .lt-entry { border-left: none; border-right: 2px solid var(--bz-gold-line, rgb(var(--pal-ffffff) / 0.32)); text-align: right; }
  .lt-entry-body { font-size: 12px; color: var(--ink); line-height: 1.5; white-space: pre-wrap; }
  .lt-entry-at { font-size: 9px; color: var(--dim); }
  .lt-page-empty { font-size: 11px; padding: 8px 2px; }

  .lt-court { border-color: rgb(var(--pal-ff5c5c) / 0.25); }

  @media (prefers-reduced-motion: reduce) {
    .lt-stamp { transition: opacity var(--silk-1) ease-out; }
  }
  .lt-atomic { margin: 10px 0 0; font-size: 9px; letter-spacing: 0.1em; color: var(--ink-dim); border: 1px solid var(--line); border-radius: 7px; padding: 7px 10px; }
  .lt-evidence { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin: 10px 0; }
  .lt-evnote { font-size: 8px; letter-spacing: 0.06em; color: var(--ink-faint); }
  .bz-legacy { display: inline-block; margin-top: 6px; padding: 4px 8px; border: 1px solid rgba(245,158,11,0.5); border-radius: 6px; background: rgba(245,158,11,0.08); color: var(--warn-hi); font-size: 9px; letter-spacing: 0.08em; }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }

  input:focus-visible, textarea:focus-visible, select:focus-visible { outline: 2px solid var(--acc, #00e5ff); outline-offset: 1px; }

  /* A scroll container announces itself: thin themed rail, not a system bar. */
  .lt-page {
    scrollbar-width: thin;
    scrollbar-color: color-mix(in oklch, var(--ink) 24%, transparent) transparent;
  }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); clip-path: inset(50%); white-space: nowrap; }
</style>
