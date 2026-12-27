<script lang="ts">
  import ProvChip from "../../components/ProvChip.svelte";
  // ═════════════════════════════════════════════════════════════════════
  // PublicReceipt - the verify page (Ask screen 5/6 · #/verify/:id)
  // ─────────────────────────────────────────────────────────────────────
  // The ONE public surface of the Ask plane. Anyone with the link -
  // no account, no session, no door - can check the three proofs:
  //
  //   1. SIGNATURE  - the receipt's PQC signature verifies
  //   2. CHAIN LINK - prev_hash matches the prior receipt's seal
  //   3. EVIDENCE   - the evidence root recomputes from the sources
  //
  // All three are reported SEPARATELY, never collapsed into one green
  // blob: a receipt that fails one check shows exactly which one.
  //
  // NEW MOTIF (deck-clean): THE OBSIDIAN MONOLITH - a tapered black
  // slab standing on a ground shadow, three runes carved down its
  // face, one per check. As the page paints, the runes IGNITE in
  // sequence top to bottom: a passing rune lights sapphire, a
  // failing one burns alert-red. If an appeal overturned the verdict
  // the monolith itself is CRACKED - a jagged fissure runs its full
  // height and bleeds red, pulsing: the stone records the correction
  // forever. No ring, no spokes, no gauge - the receipt is a monument.
  //
  // THE OVERTURN DOCTRINE
  //   If an appeal overturned this verdict, the page leads with the
  //   reversal. The chain never deletes - it corrects, and the
  //   correction is the loudest thing on the page.
  //
  // PRIVACY DOCTRINE
  //   The page shows hashes, verdict, domain, timestamps, checks. It
  //   NEVER shows the question text, the answer text, or the herald.
  //   A private receipt 404s for strangers - indistinguishable from
  //   a receipt that never existed.
  // ═════════════════════════════════════════════════════════════════════

  import { onMount } from "svelte";
  import RevocationGate from "../../components/RevocationGate.svelte";
  import { copyText } from "../../lib/ask.api";
  import {
    humanAge, loadReceipt, shortHash, stampUtc, verify,
    VERDICT_FACES,
  } from "../../lib/ask.svelte";

  interface Props {
    receiptId: string;
  }

  let { receiptId }: Props = $props();

  onMount(() => {
    void loadReceipt(receiptId);
  });

  // ── derived ───────────────────────────────────────────────────────
  const receipt = $derived(verify.receipt);
  const loading = $derived(verify.loading);
  const error = $derived(verify.error);

  interface ReceiptChecks {
    signature_valid?: boolean;
    chain_link_valid?: boolean;
    evidence_root_valid?: boolean;
    revocation_checked?: boolean;
    revocation_clear?: boolean;
    revocation_reason?: string;
  }

  const receiptChecks = $derived((receipt?.checks ?? {}) as unknown as ReceiptChecks);
  const revocationChecked = $derived(receiptChecks.revocation_checked === true);
  const revocationClear = $derived(receiptChecks.revocation_clear === true);
  const revocationReason = $derived(typeof receiptChecks.revocation_reason === "string" ? receiptChecks.revocation_reason : "");

  const face = $derived(
    receipt ? VERDICT_FACES[receipt.verdict_state] ?? null : null,
  );

  interface CheckRow {
    key: string;
    label: string;
    detail: string;
    ok: boolean;
  }

  const checks = $derived.by((): CheckRow[] => {
    if (!receipt) return [];
    return [
      {
        key: "sig",
        label: "SIGNATURE",
        detail: "The gateway attests this receipt's post-quantum signature verifies "
          + "against the signer's public key.",
        ok: receipt.checks.signature_valid,
      },
      {
        key: "chain",
        label: "CHAIN LINK",
        detail: "This receipt's prev_hash matches the seal of the "
          + "receipt before it: the sequence is unbroken.",
        ok: receipt.checks.chain_link_valid,
      },
      {
        key: "evidence",
        label: "EVIDENCE ROOT",
        detail: "The merkle root recomputes from the exact source "
          + "snippets the verdict was sealed with.",
        ok: receipt.checks.evidence_root_valid,
      },
    ];
  });

  const passCount = $derived(checks.filter((c) => c.ok).length);
  const allPass = $derived(checks.length === 3 && passCount === 3 && revocationChecked && revocationClear);

  // ── the monolith geometry ─────────────────────────────────────────
  // Three runes carved down the slab's face, one per check, igniting
  // in sequence (stagger = --rune-i × 0.45s). The crack path runs the
  // slab's full height and is drawn only when the verdict was
  // overturned - the fissure is the correction, carved in stone.
  const RUNE_Y = [58, 102, 146];

  function runeGlyph(key: string): string {
    switch (key) {
      case "sig": return "◈";
      case "chain": return "⛓";
      default: return "❖";
    }
  }

  // ── copy rows ─────────────────────────────────────────────────────
  let copiedKey = $state("");

  async function copyHash(key: string, value: string): Promise<void> {
    const ok = await copyText(value);
    if (ok) {
      copiedKey = key;
      setTimeout(() => (copiedKey = ""), 2000);
    }
  }

  /** One hash row: label, truncated hash, copy affordance. */
  interface HashRow {
    key: string;
    label: string;
    value: string;
    note: string;
  }

  const hashRows = $derived.by((): HashRow[] => {
    if (!receipt) return [];
    return [
      {
        key: "merkle",
        label: "MERKLE ROOT",
        value: receipt.merkle_root,
        note: "question + answer + evidence + previous seal, bound",
      },
      {
        key: "question",
        label: "QUESTION HASH",
        value: receipt.question_hash,
        note: "the question, hashed: the text itself stays private",
      },
      {
        key: "answer",
        label: "ANSWER HASH",
        value: receipt.answer_hash,
        note: "the answer as served, hashed",
      },
      {
        key: "evidence",
        label: "EVIDENCE ROOT",
        value: receipt.evidence_root,
        note: "merkle over the source snippet hashes",
      },
      {
        key: "prev",
        label: "PREV SEAL",
        value: receipt.prev_hash,
        note: "the receipt before this one: the chain's vertebra",
      },
    ];
  });
</script>

<div class="verify-page">
  <!-- ── the masthead ──────────────────────────────────────────────── -->
  <header class="v-mast">
    <span class="v-mark" aria-hidden="true">◈</span>
    <h1>Harmos Receipt</h1>
    <span class="v-sub">public verification - no account needed <ProvChip source={loading ? "sim" : error ? "mock" : receipt ? "live" : "mock"} /></span>
  </header>
<p class="harmos-plain-sub harmos-plain-sub--compact" data-plain-subtitle="1">A clean, read-only link anyone can verify.</p>


  {#if receipt}
    <RevocationGate checked={revocationChecked} clear={revocationClear} reason={revocationReason} />
  {/if}

  {#if loading}
    <!-- ── the loading seal ────────────────────────────────────────── -->
    <div class="v-loading" role="status">
      <div class="load-slab" aria-hidden="true"></div>
      <span>checking the chain…</span>
    </div>
  {:else if error}
    <!-- ── the honest miss ─────────────────────────────────────────── -->
    <div class="v-miss glass-2" role="alert">
      <span class="miss-glyph" aria-hidden="true">◌</span>
      <h2>NOT VERIFIABLE</h2>
      <p>{error}</p>
      <p class="miss-hint">
        Receipts are private by default. If the owner published this
        one, check the link - one wrong character and the chain has
        nothing to say.
      </p>
    </div>
  {:else if receipt}
    <!-- ── the overturn banner - the loudest thing on the page ────── -->
    {#if receipt.overturned}
      <div class="overturn glass-2" role="alert">
        <span class="overturn-glyph" aria-hidden="true">⚖</span>
        <div>
          <h2>THIS VERDICT WAS OVERTURNED</h2>
          <p>
            An appeal reversed the verdict below.
            {#if receipt.overturn_note}
              Resolution: {receipt.overturn_note}
            {/if}
            The chain does not delete - it corrects. This page is the
            correction.
          </p>
        </div>
      </div>
    {/if}

    <!-- ── the seal ────────────────────────────────────────────────── -->
    <section class="seal-stage glass-2" aria-label="Verification checks">
      <div class="seal-wrap">
        <svg class="monolith" viewBox="0 0 200 204" role="img"
             aria-label="{passCount} of 3 checks passing">
          <defs>
            <linearGradient id="obsidian-face"
                            x1="0" y1="0" x2="1" y2="1">
              <stop offset="0" stop-color="#161d26" />
              <stop offset="0.55" stop-color="#0a0e14" />
              <stop offset="1" stop-color="#04060a" />
            </linearGradient>
          </defs>

          <!-- the ground shadow - the slab STANDS, it does not float -->
          <ellipse class="mono-shadow" cx="100" cy="188" rx="54" ry="6" />

          <!-- the slab - tapered obsidian, beveled edges -->
          <g class="slab" class:cracked={receipt.overturned}
             class:all-pass={allPass}>
            <path class="slab-face" d="M64 14 L136 14 L145 184 L55 184 Z" />
            <line class="slab-bevel" x1="136" y1="14" x2="145" y2="184" />
            <line class="slab-bevel left" x1="64" y1="14" x2="55" y2="184" />

            <!-- the three runes - one per check, igniting in sequence -->
            {#each checks as check, i}
              <g
                class="rune"
                class:rune-ok={check.ok}
                class:rune-bad={!check.ok}
                style="--rune-i: {i}"
              >
                <circle class="rune-carve" cx="100" cy={RUNE_Y[i]} r="15" />
                <text class="rune-glyph" x="100" y={RUNE_Y[i] + 5}
                      text-anchor="middle">{runeGlyph(check.key)}</text>
              </g>
            {:else}
              <p class="eg-empty mono">No check has run. Verification is an explicit action, not an assumption.</p>
            {/each}

            <!-- the crack - carved only when an appeal overturned the
                 verdict; the bleed pulses red continuously -->
            {#if receipt.overturned}
              <path
                class="crack"
                pathLength="100"
                d="M104 14 L94 48 L110 82 L92 118 L108 152 L97 184"
              />
              <path
                class="crack-bleed"
                pathLength="100"
                d="M104 14 L94 48 L110 82 L92 118 L108 152 L97 184"
              />
            {/if}
          </g>

          <!-- the count, engraved at the slab's foot -->
          <text x="100" y="199" class="mono-count" text-anchor="middle">
            {passCount}/3
          </text>
        </svg>

        <div class="seal-verdict">
          <span class="seal-state"
                style="color: var(--{face?.token ?? 'proof'})">
            {face?.label ?? "-"}
          </span>
          <span class="seal-domain">
            {receipt.domain.toUpperCase()} · SEALED
            {stampUtc(receipt.created_at)}
          </span>
          <span class="seal-id" title={receipt.receipt_id}>
            {receipt.receipt_id}
          </span>
        </div>
      </div>

      <!-- the check ledger -->
      <ul class="check-list">
        {#each checks as check, i}
          <li class="check-row"
              class:row-ok={check.ok}
              class:row-bad={!check.ok}
              style="--row-i: {i}">
            <span class="check-pip" aria-hidden="true">
              {check.ok ? "✓" : "✗"}
            </span>
            <div class="check-body">
              <span class="check-label">{check.label}</span>
              <span class="check-detail">{check.detail}</span>
            </div>
            <span class="check-state">
              {check.ok ? "VALID" : "FAILED"}
            </span>
          </li>
        {/each}
      </ul>
    </section>

    <!-- ── the hash ledger ─────────────────────────────────────────── -->
    <section class="hash-ledger glass-2" aria-label="Hashes">
      <h2>THE SEAL, FIELD BY FIELD</h2>
      <p class="ledger-note">
        Every field is a hash. The question and answer texts are never
        on this page - only their fingerprints. Verify by recomputing;
        trust by checking, not by believing.
      </p>
      <ul class="hash-list">
        {#each hashRows as row}
          <li class="hash-row">
            <div class="hash-info">
              <span class="hash-label">{row.label}</span>
              <span class="hash-note">{row.note}</span>
            </div>
            <code class="hash-value" title={row.value}>
              {shortHash(row.value, 12, 8)}
            </code>
            <button
              class="hash-copy"
              onclick={() => void copyHash(row.key, row.value)}
              aria-label="Copy {row.label}"
            >
              {copiedKey === row.key ? "✓" : "⎘"}
            </button>
          </li>
        {:else}
          <p class="eg-empty mono">No hashes were served for this receipt.</p>
        {/each}
      </ul>
      {#if receipt.signature}
        <div class="sig-row">
          <span class="hash-label">SIGNATURE</span>
          <code class="hash-value sig" title={receipt.signature}>
            {shortHash(receipt.signature, 16, 10)}
          </code>
          <span class="sig-by">
            by {receipt.signer || "the gateway signer"}
          </span>
        </div>
      {/if}
    </section>

    <!-- ── the doctrine footer ─────────────────────────────────────── -->
    <footer class="v-foot">
      <p>
        This page recomputes the proofs on every load. It shows three
        checks separately because a chain is only as honest as its
        weakest report. Sealed {humanAge(receipt.created_at)}.
      </p>
      <!-- the how-to-verify primer - for the reader who wants to
           recompute at home -->
      <details class="primer">
        <summary>HOW TO VERIFY THIS YOURSELF</summary>
        <ol class="primer-steps">
          <li>
            Hash the question text with SHA-256. It must equal the
            QUESTION HASH above. The text itself never leaves the
            owner's session - only its fingerprint is public.
          </li>
          <li>
            Hash the answer as served. It must equal the ANSWER HASH.
          </li>
          <li>
            Sort the source-snippet hashes, reduce pairwise, and the
            result must equal the EVIDENCE ROOT.
          </li>
          <li>
            Bind the four fields with the previous seal; the MERKLE
            ROOT above is that binding. One altered byte anywhere in
            the chain moves every root after it.
          </li>
          <li>
            The SIGNATURE is post-quantum (ML-DSA class). It proves
            the gateway sealed this receipt and no one else could
            have.
          </li>
        </ol>
        <p class="primer-note">
          If an appeal ever overturns this verdict, this page changes
          to say so - corrections are appended to the chain, never
          overwritten.
        </p>
      </details>
      <a class="foot-home" href="#/ask">ask something yourself →</a>
    </footer>
  {/if}
</div>

<style>
  /* ── the page ────────────────────────────────────────────────────── */
  .verify-page {
    min-height: 100dvh;
    max-width: 720px;
    margin: 0 auto;
    padding: 48px 20px 64px;
    display: flex;
    flex-direction: column;
    gap: 22px;
    background:
      radial-gradient(ellipse 60% 40% at 50% 0%,
        rgba(74, 239, 247, 0.05), transparent 70%);
  }

  /* ── the masthead ────────────────────────────────────────────────── */
  .v-mast {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 8px;
    text-align: center;
  }

  .v-mark {
    font-size: 26px;
    background: var(--spectrum);
    -webkit-background-clip: text;
    background-clip: text;
    color: transparent;
  }

  .v-mast h1 {
    margin: 0;
    font-family: var(--font-mono);
    font-size: 14px;
    font-weight: 700;
    letter-spacing: 0.34em;
    color: var(--ink);
  }

  .v-sub {
    font-family: var(--font-mono);
    font-size: 10px;
    letter-spacing: 0.14em;
    color: var(--ink-faint);
  }

  /* ── loading ─────────────────────────────────────────────────────── */
  .v-loading {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 16px;
    padding: 64px 0;
    font-family: var(--font-mono);
    font-size: 11px;
    letter-spacing: 0.18em;
    color: var(--ink-dim);
  }

  /* the loading slab - the monolith's ghost, breathing while the
     chain is checked. A slab, never a spinner. */
  .load-slab {
    width: 26px;
    height: 44px;
    border-radius: 3px;
    background: linear-gradient(160deg, var(--sc-azure-12), var(--sc-azure-3-5));
    border: 1px solid var(--line-strong);
    animation: slab-breathe 1.6s ease-in-out infinite;
  }

  @keyframes slab-breathe {
    0%, 100% { opacity: 0.4; box-shadow: none; }
    50% {
      opacity: 1;
      box-shadow: 0 0 16px rgba(74, 239, 247, 0.25);
    }
  }

  /* ── the honest miss ─────────────────────────────────────────────── */
  .v-miss {
    border: 1px solid var(--line);
    border-radius: 18px;
    padding: 40px 28px;
    text-align: center;
    display: flex;
    flex-direction: column;
    gap: 12px;
    align-items: center;
  }

  .miss-glyph {
    font-size: 30px;
    color: var(--ink-faint);
  }

  .v-miss h2 {
    margin: 0;
    font-family: var(--font-mono);
    font-size: 12px;
    letter-spacing: 0.26em;
    color: var(--ink);
  }

  .v-miss p {
    margin: 0;
    font-size: 13.5px;
    line-height: 1.65;
    color: var(--ink-dim);
    max-width: 46ch;
  }

  .miss-hint {
    font-size: 12px;
    color: var(--ink-faint);
  }

  /* ── the overturn banner ─────────────────────────────────────────── */
  .overturn {
    display: flex;
    gap: 16px;
    align-items: flex-start;
    border: 1px solid rgba(255, 77, 94, 0.5);
    border-radius: 16px;
    padding: 18px 20px;
    background: linear-gradient(
      160deg, rgba(40, 12, 18, 0.6), rgba(12, 6, 10, 0.8));
    animation: overturn-rise 0.5s ease both;
  }

  @keyframes overturn-rise {
    from { opacity: 0; transform: translateY(-8px); }
    to { opacity: 1; transform: translateY(0); }
  }

  .overturn-glyph {
    flex: none;
    font-size: 24px;
    color: var(--alert);
    text-shadow: 0 0 14px rgba(255, 77, 94, 0.5);
  }

  .overturn h2 {
    margin: 0 0 6px;
    font-family: var(--font-mono);
    font-size: 12px;
    letter-spacing: 0.2em;
    color: var(--alert);
  }

  .overturn p {
    margin: 0;
    font-size: 13px;
    line-height: 1.65;
    color: var(--ink-dim);
  }

  /* ── the seal stage ──────────────────────────────────────────────── */
  .seal-stage {
    border: 1px solid var(--line);
    border-radius: 20px;
    padding: 28px 22px 20px;
    display: flex;
    flex-direction: column;
    gap: 24px;
  }

  .seal-wrap {
    display: flex;
    align-items: center;
    gap: 26px;
    flex-wrap: wrap;
    justify-content: center;
  }

  /* ── THE OBSIDIAN MONOLITH - this page's signature ───────────────── */
  .monolith {
    width: 190px;
    height: 194px;
    flex: none;
    overflow: visible;
  }

  .mono-shadow {
    fill: #000;
    opacity: 0.55;
  }

  /* the slab - obsidian gradient face, faint bevels. When every check
     passes the face takes a thin sapphire rim-light: the monument
     glows only when it earns it. */
  .slab-face {
    fill: url(#obsidian-face);
    stroke: var(--line-strong);
    stroke-width: 1.2;
    transition: stroke 0.6s ease, filter 0.6s ease;
  }

  .slab.all-pass .slab-face {
    stroke: rgba(74, 239, 247, 0.55);
    filter: drop-shadow(0 0 10px rgba(74, 239, 247, 0.18));
  }

  .slab-bevel {
    stroke: rgba(232, 236, 241, 0.14);
    stroke-width: 1;
  }

  .slab-bevel.left {
    stroke: rgba(232, 236, 241, 0.06);
  }

  /* the tremor - one short shudder as the crack lands */
  .slab.cracked {
    transform-box: fill-box;
    transform-origin: center;
    animation: slab-tremor 0.6s ease 0.5s both;
  }

  @keyframes slab-tremor {
    0%, 100% { transform: translateX(0); }
    25% { transform: translateX(-1.6px); }
    55% { transform: translateX(1.2px); }
    80% { transform: translateX(-0.6px); }
  }

  /* the runes - carved faint, igniting in sequence. A passing rune
     lights sapphire; a failing one burns alert-red. The ignite is
     staggered by --rune-i so the checks read top to bottom, in the
     order the verifier runs them. */
  .rune {
    transform-box: fill-box;
    transform-origin: center;
  }

  .rune-carve {
    fill: rgba(232, 236, 241, 0.03);
    stroke: var(--line-strong);
    stroke-width: 1;
    opacity: 0.3;
    animation: rune-ignite 0.55s ease
      calc(0.35s + var(--rune-i) * 0.45s) both;
  }

  .rune-glyph {
    font-family: var(--font-mono);
    font-size: 15px;
    fill: var(--ink-faint);
    opacity: 0.3;
    animation: rune-ignite 0.55s ease
      calc(0.35s + var(--rune-i) * 0.45s) both;
  }

  @keyframes rune-ignite {
    0% { opacity: 0.1; transform: scale(0.8); }
    60% { opacity: 1; transform: scale(1.12); }
    100% { opacity: 1; transform: scale(1); }
  }

  .rune-ok .rune-carve {
    stroke: var(--intel);
    filter: drop-shadow(0 0 6px var(--intel-glow));
  }

  .rune-ok .rune-glyph {
    fill: var(--intel);
    filter: drop-shadow(0 0 5px var(--intel-glow));
  }

  .rune-bad .rune-carve {
    stroke: var(--alert);
    filter: drop-shadow(0 0 6px rgba(255, 77, 94, 0.5));
  }

  .rune-bad .rune-glyph {
    fill: var(--alert);
    filter: drop-shadow(0 0 5px rgba(255, 77, 94, 0.5));
  }

  /* the crack - the fissure draws itself down the slab, then the red
     bleed follows into it and pulses continuously. The chain does not
     delete; the stone records the correction. */
  .crack {
    fill: none;
    stroke: var(--sc-azure-1);
    stroke-width: 3.4;
    stroke-linejoin: round;
    stroke-dasharray: 100;
    stroke-dashoffset: 100;
    animation: crack-draw 0.8s cubic-bezier(0.5, 0, 0.6, 1) 0.4s forwards;
  }

  .crack-bleed {
    fill: none;
    stroke: var(--alert);
    stroke-width: 1.3;
    stroke-linejoin: round;
    stroke-dasharray: 100;
    stroke-dashoffset: 100;
    animation:
      crack-draw 0.8s cubic-bezier(0.5, 0, 0.6, 1) 0.55s forwards,
      bleed-pulse 2.6s ease-in-out 1.6s infinite;
    filter: drop-shadow(0 0 5px rgba(255, 77, 94, 0.6));
  }

  @keyframes crack-draw {
    to { stroke-dashoffset: 0; }
  }

  @keyframes bleed-pulse {
    0%, 100% { opacity: 0.55; }
    50% { opacity: 1; }
  }

  .mono-count {
    font-family: var(--font-mono);
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.18em;
    fill: var(--ink-dim);
  }

  .seal-verdict {
    display: flex;
    flex-direction: column;
    gap: 8px;
    min-width: 200px;
  }

  .seal-state {
    font-family: var(--font-mono);
    font-size: 22px;
    font-weight: 700;
    letter-spacing: 0.22em;
    text-shadow: 0 0 16px currentColor;
  }

  .seal-domain {
    font-family: var(--font-mono);
    font-size: 10px;
    letter-spacing: 0.14em;
    color: var(--ink-dim);
  }

  .seal-id {
    font-family: var(--font-mono);
    font-size: 10.5px;
    color: var(--proof);
    cursor: help;
  }

  /* ── the check ledger ────────────────────────────────────────────── */
  .check-list {
    margin: 0;
    padding: 0;
    list-style: none;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }

  .check-row {
    display: flex;
    align-items: flex-start;
    gap: 12px;
    padding: 12px 14px;
    border: 1px solid var(--line);
    border-radius: 12px;
    background: rgba(13, 21, 32, 0.45);
    animation: check-in 0.5s ease both;
    animation-delay: calc(var(--row-i, 0) * 140ms + 200ms);
  }

  @keyframes check-in {
    from { opacity: 0; transform: translateX(-8px); }
    to { opacity: 1; transform: translateX(0); }
  }

  .check-row.row-ok {
    border-left: 3px solid var(--intel);
  }

  .check-row.row-bad {
    border-left: 3px solid var(--alert);
    background: rgba(40, 12, 18, 0.35);
  }

  .check-pip {
    flex: none;
    width: 24px;
    height: 24px;
    display: grid;
    place-items: center;
    border-radius: 50%;
    font-size: 12px;
    font-weight: 700;
  }

  .row-ok .check-pip {
    color: var(--intel);
    border: 1px solid rgba(61, 240, 138, 0.5);
    background: var(--intel-dim);
  }

  .row-bad .check-pip {
    color: var(--alert);
    border: 1px solid rgba(255, 77, 94, 0.5);
    background: var(--alert-dim);
  }

  .check-body {
    flex: 1;
    display: flex;
    flex-direction: column;
    gap: 3px;
  }

  .check-label {
    font-family: var(--font-mono);
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.2em;
    color: var(--ink);
  }

  .check-detail {
    font-size: 12px;
    line-height: 1.55;
    color: var(--ink-dim);
  }

  .check-state {
    flex: none;
    font-family: var(--font-mono);
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 0.16em;
    margin-top: 3px;
  }

  .row-ok .check-state { color: var(--intel); }
  .row-bad .check-state { color: var(--alert); }

  /* ── the hash ledger ─────────────────────────────────────────────── */
  .hash-ledger {
    border: 1px solid var(--line);
    border-radius: 20px;
    padding: 22px;
    display: flex;
    flex-direction: column;
    gap: 14px;
  }

  .hash-ledger h2 {
    margin: 0;
    font-family: var(--font-mono);
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.26em;
    color: var(--ink-faint);
  }

  .ledger-note {
    margin: 0;
    font-size: 12.5px;
    line-height: 1.65;
    color: var(--ink-dim);
  }

  .hash-list {
    margin: 0;
    padding: 0;
    list-style: none;
    display: flex;
    flex-direction: column;
  }

  .hash-row {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 10px 0;
    border-top: 1px dashed var(--line-plain);
  }

  .hash-info {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 2px;
  }

  .hash-label {
    font-family: var(--font-mono);
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 0.18em;
    color: var(--ink);
  }

  .hash-note {
    font-size: 11px;
    color: var(--ink-faint);
  }

  .hash-value {
    font-family: var(--font-mono);
    font-size: 11px;
    color: var(--proof);
    background: var(--proof-dim);
    padding: 4px 8px;
    border-radius: 6px;
    cursor: help;
  }

  .hash-copy {
    flex: none;
    width: 30px;
    height: 30px;
    border-radius: 8px;
    border: 1px solid var(--line);
    background: transparent;
    color: var(--ink-dim);
    font-size: 13px;
    cursor: pointer;
    transition: all 0.2s ease;
  }

  .hash-copy:hover {
    color: var(--proof);
    border-color: var(--proof);
    box-shadow: 0 0 10px var(--proof-glow);
  }

  .sig-row {
    display: flex;
    align-items: center;
    gap: 12px;
    flex-wrap: wrap;
    padding-top: 12px;
    border-top: 1px solid var(--line-plain);
  }

  .hash-value.sig {
    color: var(--steel-violet);
    background: rgba(168, 85, 247, 0.1);
  }

  .sig-by {
    font-family: var(--font-mono);
    font-size: 9.5px;
    color: var(--ink-faint);
  }

  /* ── the footer ──────────────────────────────────────────────────── */
  .v-foot {
    display: flex;
    flex-direction: column;
    gap: 12px;
    align-items: center;
    text-align: center;
    padding-top: 8px;
  }

  .v-foot p {
    margin: 0;
    font-size: 12.5px;
    line-height: 1.7;
    color: var(--ink-faint);
    max-width: 52ch;
  }

  /* the primer - collapsed by default, plain when open */
  .primer {
    width: 100%;
    max-width: 560px;
    border: 1px solid var(--line);
    border-radius: 12px;
    padding: 10px 16px;
    text-align: left;
  }

  .primer summary {
    font-family: var(--font-mono);
    font-size: 9.5px;
    font-weight: 700;
    letter-spacing: 0.2em;
    color: var(--ink-dim);
    cursor: pointer;
    list-style-position: inside;
    transition: color 0.2s ease;
  }

  .primer summary:hover {
    color: var(--proof);
  }

  .primer[open] summary {
    color: var(--proof);
    margin-bottom: 10px;
  }

  .primer-steps {
    margin: 0;
    padding-left: 20px;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .primer-steps li {
    font-size: 12.5px;
    line-height: 1.65;
    color: var(--ink-dim);
  }

  .primer-note {
    margin: 12px 0 0;
    font-size: 12px;
    line-height: 1.6;
    color: var(--ink-faint);
    border-top: 1px dashed var(--line-plain);
    padding-top: 10px;
  }

  .foot-home {
    font-family: var(--font-mono);
    font-size: 11px;
    letter-spacing: 0.1em;
    color: var(--proof);
    text-decoration: none;
    border-bottom: 1px dashed rgba(74, 239, 247, 0.4);
    padding-bottom: 2px;
    transition: color 0.2s ease;
  }

  .foot-home:hover {
    color: var(--ink);
  }

  /* ── mobile ──────────────────────────────────────────────────────── */
  @media (max-width: 640px) {
    .verify-page {
      padding: 32px 14px 48px;
    }

    .seal-wrap {
      flex-direction: column;
      gap: 16px;
    }

    .seal-verdict {
      align-items: center;
      text-align: center;
    }

    .hash-row {
      flex-wrap: wrap;
    }

    .hash-value {
      order: 3;
      flex-basis: calc(100% - 44px);
      text-align: center;
    }
  }

  /* ── reduced motion: the monolith stands already-carved ──────────── */
  @media (prefers-reduced-motion: reduce) {
    .load-slab,
    .check-row,
    .overturn,
    .slab.cracked,
    .rune-carve,
    .rune-glyph {
      animation: none;
      opacity: 1;
    }

    .crack,
    .crack-bleed {
      animation: none;
      stroke-dashoffset: 0;
    }

    .crack-bleed {
      opacity: 0.9;
    }
  }

  /* ── print: the receipt is meant to be printable proof ───────────── */
  @media print {
    .verify-page {
      background: none;
      padding: 0;
    }

    .seal-stage,
    .hash-ledger {
      border: 1px solid #888;
      break-inside: avoid;
    }

    .foot-home,
    .hash-copy {
      display: none;
    }

    .rune-carve,
    .rune-glyph,
    .crack-bleed,
    .slab-face {
      filter: none;
    }

    .crack-bleed {
      stroke: #888;
    }
  }

  button:focus-visible, a:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  code { font-variant-numeric: tabular-nums; }

  a:hover { text-decoration-thickness: 2px; text-underline-offset: 3px; }

  .eg-empty { margin: 8px 0; padding: 10px 12px; border-radius: 8px;
    border: 1px dashed var(--line); font-size: 9px; line-height: 1.55;
    color: var(--ink-faint); text-align: center; }
</style>
