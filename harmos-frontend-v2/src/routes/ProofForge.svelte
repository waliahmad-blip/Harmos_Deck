<script lang="ts">
  import { gateway } from "../lib/api";
  import ProvChip from "../components/ProvChip.svelte";
  import { onMount, onDestroy } from "svelte";
  import SignInGate from "../components/SignInGate.svelte";
  import {
    sha512, toHex, leafDigest, buildTree, proofFor, verifyProof,
    type MerkleTree, type ProofStep,
  } from "../lib/proofForge.js";

  const EMPTY_SHA512 = "cf83e1357eefb8bdf1542850d66d8007d620e4050b5715dc83f4a921d36ce9ce47d0d13c5d85f2b0ff8318d2877eec2f63b931bd47417a81a538327af927da3e";

  let input = $state("");
  let digest = $state("");
  let lit = $state(false);
  let forging = $state(false);
  let kat = $state<"pending" | "pass" | "fail">("pending");
  let toast = $state("");
  let leaves = $state<{ id: number; text: string; hex: string }[]>([]);
  let nextId = $state(1);
  let tree = $state<MerkleTree | null>(null);
  let selected = $state<number | null>(null);
  let proof = $state<ProofStep[] | null>(null);
  let proofResult = $state<"idle" | "pass" | "fail">("idle");
  let forgeSource = $state<"live" | "sim" | "mock">("sim");
  let forgeBusy = $state(false);
  let forgeErr = $state("");
  let liveTreeInfo = $state("");

  onMount(() => {
    void (async () => {
      forgeBusy = true;
      forgeErr = "";
      try {
        const [sRes, tRes] = await Promise.allSettled([
          gateway.proof.summary(),
          gateway.trees.list(),
        ]);
        const okCount = (sRes.status === "fulfilled" ? 1 : 0) + (tRes.status === "fulfilled" ? 1 : 0);
        if (okCount > 0) {
          forgeSource = "live";
          liveTreeInfo = tRes.status === "fulfilled" ? "Live ledger trees reachable." : "Proof summary reachable.";
          if (okCount < 2) forgeErr = "One live proof probe did not answer.";
        } else {
          forgeSource = "mock";
          forgeErr = "Gateway unreachable — sandbox below stays local only.";
        }
      } catch (e) {
        forgeSource = "mock";
        forgeErr = e instanceof Error ? e.message : "Could not check live ledger status.";
      } finally {
        forgeBusy = false;
      }
    })();
  });

  let forgeTimer: ReturnType<typeof setTimeout> | undefined;
  let toastTimer: ReturnType<typeof setTimeout> | undefined;

  const byteCount = $derived(new TextEncoder().encode(input).length);
  const displayLevels = $derived.by(() => {
    if (!tree) return [];
    return tree.levels.map((nodes, li) => ({ nodes, li })).reverse();
  });
  const promoted = $derived.by(() => {
    const set = new Set<string>();
    if (!tree) return set;
    for (let i = 0; i < tree.levels.length - 1; i++) {
      const level = tree.levels[i];
      if (level.length % 2 === 1) set.add(toHex(level[level.length - 1]));
    }
    return set;
  });
  const rootHex = $derived(tree && tree.root ? toHex(tree.root) : "");
  const levelCount = $derived(tree ? tree.levels.length : 0);

  function flash(message: string): void {
    toast = message;
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(() => (toast = ""), 2200);
  }

  async function forge(): Promise<void> {
    forging = true;
    lit = false;
    try {
      const bytes = new TextEncoder().encode(input);
      digest = toHex(await sha512(bytes));
      lit = true;
    } catch {
      digest = "";
      flash("WEB_CRYPTO UNAVAILABLE");
    } finally {
      forging = false;
    }
  }

  function onInput(): void {
    if (forgeTimer) clearTimeout(forgeTimer);
    forgeTimer = setTimeout(() => void forge(), 120);
  }

  async function copyDigest(): Promise<void> {
    if (!digest) return;
    try {
      await navigator.clipboard.writeText(digest);
      flash("DIGEST COPIED");
    } catch {
      flash("COPY REFUSED");
    }
  }

  async function rebuild(): Promise<void> {
    tree = await buildTree(leaves.map((leaf) => leaf.text));
    if (selected !== null && selected >= leaves.length) {
      selected = null;
      proof = null;
      proofResult = "idle";
    }
  }

  async function addLeaf(): Promise<void> {
    const text = input.trim();
    if (!text) {
      flash("ENTER INPUT FIRST");
      return;
    }
    const hex = toHex(await leafDigest(text));
    leaves = [...leaves, { id: nextId, text, hex }];
    nextId += 1;
    input = "";
    await rebuild();
    void forge();
    flash("LEAF SEALED");
  }

  async function removeLeaf(id: number): Promise<void> {
    leaves = leaves.filter((leaf) => leaf.id !== id);
    selected = null;
    proof = null;
    proofResult = "idle";
    await rebuild();
  }

  function selectLeaf(index: number): void {
    if (!tree) return;
    selected = index;
    proof = proofFor(tree.levels, index);
    proofResult = "idle";
  }

  async function runProof(): Promise<void> {
    if (selected === null || !proof || !tree || !tree.root) return;
    const ok = await verifyProof(leaves[selected].text, proof, toHex(tree.root));
    proofResult = ok ? "pass" : "fail";
  }

  onMount(() => {
    void (async () => {
      try {
        kat = toHex(await sha512(new Uint8Array())) === EMPTY_SHA512 ? "pass" : "fail";
      } catch {
        kat = "fail";
      }
      await forge();
    })();
  });

  onDestroy(() => {
    if (forgeTimer) clearTimeout(forgeTimer);
    if (toastTimer) clearTimeout(toastTimer);
  });
</script>

<svelte:head>
  <title>Harmos | Proof Forge</title>
</svelte:head>

<main class="forge-page">
  <SignInGate />
  <header class="forge-head">
    <div>
      <p class="forge-kicker mono">PUBLIC CRYPTOGRAPHIC PRIMITIVE · NO ACCOUNT · NO SECRETS <ProvChip source={forgeSource} title={forgeErr || liveTreeInfo || undefined} /></p>
      <h1 class="font-display">CREATE & CHECK A PROOF</h1>
      <p class="forge-live mono" role="status">{forgeBusy ? "Checking live ledger status…" : forgeErr ? forgeErr : liveTreeInfo}</p>
      <p class="forge-sub">Generate exportable cryptographic proof bundles for auditors and customs. Every hex below is computed from the input you see, in your own browser.</p>
    </div>
    <nav class="forge-nav mono" aria-label="Proof Forge navigation">
      <a href="#/cockpit" data-nav>BACK TO OVERVIEW ▸</a>
      <a href="#/ask" data-nav>ASK Harmos ▸</a>
    </nav>
  </header>
<p class="harmos-plain-sub" data-plain-subtitle="1">Create a shareable, tamper-evident proof file right in your browser.</p>


  <section class="forge-grid">
    <article class="crucible glass" aria-labelledby="crucible-title">
      <div class="panel-head">
        <h2 id="crucible-title" class="font-display">CHECK TEXT OR FILE</h2>
        <span class="algo-chip mono">SHA-512 · FIPS 180-4</span>
      </div>

      <label class="input-label mono" for="forge-input">TEXT OR FILE DATA</label>
      <textarea
        id="forge-input"
        class="forge-input mono"
        rows="5"
        placeholder="Type anything. The digest forges live."
        bind:value={input}
        oninput={onInput}
      ></textarea>

      <div class="meta-row mono">
        <span>{byteCount} bytes</span>
        <span data-kat={kat}>KAT {kat.toUpperCase()}</span>
        <span>{forging ? "FORGING…" : "REAL-TIME"}</span>
      </div>

      <div class="digest-chamber" class:lit aria-busy={forging} aria-label="SHA-512 digest">
        <div class="digest-grid mono">
          {#each digest.split("") as ch, i (i)}
            <span class="digest-char" style="--i:{i}">{ch}</span>
          {/each}
        </div>
      </div>

      <div class="action-row">
        <button class="forge-btn mono" type="button" onclick={copyDigest} disabled={!digest}>COPY 128-HEX</button>
        <button class="forge-btn primary mono" type="button" onclick={addLeaf}>SEAL AS MERKLE LEAF ▸</button>
      </div>
    </article>

    <article class="lattice glass" aria-labelledby="lattice-title">
      <div class="panel-head">
        <h2 id="lattice-title" class="font-display">THE CRYSTAL LATTICE</h2>
        <span class="algo-chip mono">ODD-NODE PROMOTION · NEVER DUPLICATION</span>
      </div>

      {#if leaves.length === 0}
        <div class="empty-lattice">
          <span class="empty-glyph" aria-hidden="true">❖</span>
          <p>Add the first leaf. The lattice grows from real SHA-512, upward to a single root.</p>
        </div>
      {:else}
        <div class="leaf-list">
          {#each leaves as leaf, i (leaf.id)}
            <div class="leaf-row" class:selected={selected === i}>
              <button class="leaf-select mono" type="button" onclick={() => selectLeaf(i)}>
                LEAF {i} · {leaf.hex.slice(0, 12)}…
              </button>
              <span class="leaf-text">{leaf.text}</span>
              <button class="leaf-remove mono" type="button" onclick={() => void removeLeaf(leaf.id)} aria-label="Remove leaf {i}">✕</button>
            </div>
          {/each}
        </div>

        <div class="lattice-tree" aria-label="Merkle tree levels">
          {#each displayLevels as { nodes, li } (li)}
            <div class="lattice-level" data-root={li === levelCount - 1}>
              {#each nodes as node, ni (toHex(node))}
                <span
                  class="lattice-node mono"
                  class:promoted={promoted.has(toHex(node)) && li > 0}
                  title={toHex(node)}
                >
                  {toHex(node).slice(0, 10)}…
                </span>
              {/each}
            </div>
          {/each}
        </div>

        {#if rootHex}
          <div class="root-crown">
            <span class="mono">ROOT</span>
            <code class="mono">{rootHex}</code>
          </div>
        {/if}

        {#if proof && selected !== null}
          <div class="proof-panel">
            <div class="panel-head">
              <h3 class="mono">LOG CHECK · LEAF {selected}</h3>
              <button class="forge-btn mono" type="button" onclick={runProof}>VERIFY LOCALLY</button>
            </div>
            <ol class="proof-steps mono">
              {#each proof as step, i (i)}
                <li>
                  {#if step.promote}
                    <span class="promote">PROMOTED · no sibling · odd leaf rises unchanged</span>
                  {:else}
                    <span>{step.position?.toUpperCase()} SIBLING</span>
                    <code>{step.hex}</code>
                  {/if}
                </li>
              {/each}
            </ol>
            <p class="proof-result mono" data-result={proofResult}>
              {proofResult === "idle" ? "UNVERIFIED · run the local verifier" : proofResult === "pass" ? "VERIFIED · root recomputes from this leaf" : "REFUSED · proof does not reach the root"}
            </p>
          </div>
        {/if}
      {/if}
    </article>
  </section>

  {#if toast}
    <div class="forge-toast mono" role="status">{toast}</div>
  {/if}
</main>

<style>
  /* ═══ THE CRYSTAL FORGE — High-Craft Cryptographic Instrument Stylesheet ═══ */
  .forge-page {
    position: relative;
    min-height: 100vh;
    width: 100%;
    max-width: 1320px;
    margin: 0 auto;
    padding: clamp(16px, 2.6vh, 28px) clamp(16px, 3.6vw, 48px) 76px;
    display: flex;
    flex-direction: column;
    gap: clamp(16px, 2.4vh, 24px);
    color: var(--ink-hi);
    z-index: 0;
  }

  /* Deep void violet-cyan aurora field */
  .forge-page::before {
    content: "";
    position: fixed;
    inset: -20%;
    z-index: -2;
    pointer-events: none;
    filter: blur(95px);
    background:
      radial-gradient(38% 30% at 18% 20%, rgba(168, 85, 247, 0.13), transparent 70%),
      radial-gradient(34% 28% at 84% 24%, rgba(192, 132, 252, 0.09), transparent 70%),
      radial-gradient(42% 34% at 50% 95%, rgba(0, 229, 255, 0.07), transparent 70%);
  }

  /* Perspective cyber-grid substrate floor — continuous with Threshold */
  .forge-page::after {
    content: "";
    position: fixed;
    left: -20%;
    right: -20%;
    bottom: -6%;
    height: 44vh;
    z-index: -1;
    pointer-events: none;
    transform: perspective(340px) rotateX(62deg);
    transform-origin: bottom;
    background:
      linear-gradient(rgba(168, 85, 247, 0.05) 1px, transparent 1px) 0 0 / 100% 34px,
      linear-gradient(90deg, rgba(168, 85, 247, 0.05) 1px, transparent 1px) 0 0 / 34px 100%;
    mask-image: linear-gradient(to top, rgba(0, 0, 0, 0.9), transparent 85%);
    -webkit-mask-image: linear-gradient(to top, rgba(0, 0, 0, 0.9), transparent 85%);
    animation: forge-floor 7s linear infinite;
  }

  @keyframes forge-floor {
    to { background-position: 0 34px, 0 0; }
  }

  .mono { font-family: 'JetBrains Mono', monospace; }
  .font-display { font-family: 'Orbitron', sans-serif; }

  @keyframes forge-enter {
    from { opacity: 0; transform: translateY(8px); }
    to { opacity: 1; transform: none; }
  }

  /* ── architectural HUD header ── */
  .forge-head {
    position: relative;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 18px;
    flex-wrap: wrap;
    padding: 18px 24px;
    border-radius: 20px;
    border: 1px solid rgba(168, 85, 247, 0.28);
    background:
      linear-gradient(rgba(192, 132, 252, 0.6), rgba(192, 132, 252, 0.6)) 10px 10px / 9px 1.5px no-repeat,
      linear-gradient(rgba(192, 132, 252, 0.6), rgba(192, 132, 252, 0.6)) 10px 10px / 1.5px 9px no-repeat,
      linear-gradient(rgba(192, 132, 252, 0.6), rgba(192, 132, 252, 0.6)) calc(100% - 10px) 10px / 9px 1.5px no-repeat,
      linear-gradient(rgba(192, 132, 252, 0.6), rgba(192, 132, 252, 0.6)) calc(100% - 10px) 10px / 1.5px 9px no-repeat,
      linear-gradient(rgba(192, 132, 252, 0.6), rgba(192, 132, 252, 0.6)) 10px calc(100% - 10px) / 9px 1.5px no-repeat,
      linear-gradient(rgba(192, 132, 252, 0.6), rgba(192, 132, 252, 0.6)) 10px calc(100% - 10px) / 1.5px 9px no-repeat,
      linear-gradient(rgba(192, 132, 252, 0.6), rgba(192, 132, 252, 0.6)) calc(100% - 10px) calc(100% - 10px) / 9px 1.5px no-repeat,
      linear-gradient(rgba(192, 132, 252, 0.6), rgba(192, 132, 252, 0.6)) calc(100% - 10px) calc(100% - 10px) / 1.5px 9px no-repeat,
      radial-gradient(65% 80% at 15% 0%, rgba(168, 85, 247, 0.13), transparent 70%),
      linear-gradient(168deg, rgba(18, 13, 30, 0.9), rgba(5, 8, 15, 0.98));
    backdrop-filter: blur(18px);
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.12),
      inset 0 0 0 1px rgba(255, 255, 255, 0.025),
      inset 0 0 40px rgba(0, 0, 0, 0.4),
      0 22px 54px rgba(0, 0, 0, 0.54);
    animation: forge-enter 0.45s cubic-bezier(0.22, 1, 0.36, 1) both;
  }

  .forge-head::before {
    content: "";
    position: absolute;
    top: 0;
    left: 24px;
    right: 24px;
    height: 1.5px;
    background: linear-gradient(90deg, transparent, var(--noorix), var(--violet-soft), var(--harmos), transparent);
    opacity: 0.85;
  }

  .forge-kicker {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    margin: 0 0 6px;
    font-size: 8.5px;
    letter-spacing: 0.3em;
    color: var(--violet-soft);
  }

  .forge-kicker::before {
    content: "◈";
    font-size: 9px;
    filter: drop-shadow(0 0 6px rgba(192, 132, 252, 0.6));
  }

  .forge-head h1 {
    margin: 0;
    font-size: clamp(24px, 3.8vw, 42px);
    letter-spacing: 0.04em;
    line-height: 1.06;
    background: linear-gradient(92deg, var(--sc-violet-95), var(--violet-soft) 45%, var(--acc-soft));
    -webkit-background-clip: text;
    background-clip: text;
    -webkit-text-fill-color: transparent;
  }

  .forge-sub {
    margin: 7px 0 0;
    font-size: 13px;
    line-height: 1.58;
    color: var(--sc-slate-66);
    max-width: 60ch;
  }

  .forge-nav {
    display: flex;
    flex-direction: column;
    gap: 8px;
    flex: none;
  }

  .forge-nav a {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    font-size: 8.5px;
    font-weight: 700;
    letter-spacing: 0.16em;
    color: var(--info-soft);
    text-decoration: none;
    background: rgba(6, 10, 18, 0.85);
    border: 1px solid rgba(168, 85, 247, 0.3);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.07);
    border-radius: 999px;
    padding: 8px 15px;
    transition: border-color 0.2s ease, color 0.2s ease, box-shadow 0.2s ease, transform 0.15s ease;
    white-space: nowrap;
  }

  .forge-nav a:hover,
  .forge-nav a:focus-visible {
    outline: none;
    color: var(--sc-violet-95);
    border-color: var(--violet-soft);
    box-shadow: 0 0 18px rgba(168, 85, 247, 0.28);
    transform: translateY(-1px);
  }

  /* ── two-chamber stage ── */
  .forge-grid {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
    gap: 22px;
    align-items: start;
  }

  .crucible,
  .lattice {
    position: relative;
    overflow: hidden;
    border-radius: 22px;
    padding: 22px 24px 28px;
    display: flex;
    flex-direction: column;
    gap: 15px;
    border: 1px solid rgba(168, 85, 247, 0.26);
    background:
      linear-gradient(rgba(192, 132, 252, 0.58), rgba(192, 132, 252, 0.58)) 10px 10px / 9px 1.5px no-repeat,
      linear-gradient(rgba(192, 132, 252, 0.58), rgba(192, 132, 252, 0.58)) 10px 10px / 1.5px 9px no-repeat,
      linear-gradient(rgba(192, 132, 252, 0.58), rgba(192, 132, 252, 0.58)) calc(100% - 10px) 10px / 9px 1.5px no-repeat,
      linear-gradient(rgba(192, 132, 252, 0.58), rgba(192, 132, 252, 0.58)) calc(100% - 10px) 10px / 1.5px 9px no-repeat,
      linear-gradient(rgba(192, 132, 252, 0.58), rgba(192, 132, 252, 0.58)) 10px calc(100% - 10px) / 9px 1.5px no-repeat,
      linear-gradient(rgba(192, 132, 252, 0.58), rgba(192, 132, 252, 0.58)) 10px calc(100% - 10px) / 1.5px 9px no-repeat,
      linear-gradient(rgba(192, 132, 252, 0.58), rgba(192, 132, 252, 0.58)) calc(100% - 10px) calc(100% - 10px) / 9px 1.5px no-repeat,
      linear-gradient(rgba(192, 132, 252, 0.58), rgba(192, 132, 252, 0.58)) calc(100% - 10px) calc(100% - 10px) / 1.5px 9px no-repeat,
      radial-gradient(85% 45% at 50% 0%, rgba(168, 85, 247, 0.1), transparent 72%),
      linear-gradient(168deg, rgba(17, 13, 29, 0.9), rgba(5, 8, 15, 0.98));
    backdrop-filter: blur(18px);
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.12),
      inset 0 0 0 1px rgba(255, 255, 255, 0.025),
      inset 0 0 42px rgba(0, 0, 0, 0.42),
      0 24px 58px rgba(0, 0, 0, 0.56);
    animation: forge-enter 0.5s cubic-bezier(0.22, 1, 0.36, 1) 0.06s both;
  }

  .lattice {
    animation-delay: 0.12s;
  }

  .crucible::before,
  .lattice::before {
    content: "";
    position: absolute;
    top: 0;
    left: 24px;
    right: 24px;
    height: 1.5px;
    background: linear-gradient(90deg, transparent, var(--noorix), var(--violet-soft), var(--acc-soft), transparent);
    opacity: 0.85;
  }

  /* Engraved bottom subsystem watermarks */
  .crucible::after,
  .lattice::after {
    position: absolute;
    bottom: 8px;
    right: 24px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 6.5px;
    letter-spacing: 0.2em;
    color: rgba(148, 182, 226, 0.38);
    pointer-events: none;
  }

  .crucible::after {
    content: "CHAMBER 01 // DIGEST CRUCIBLE";
  }

  .lattice::after {
    content: "CHAMBER 02 // INCLUSION LATTICE";
  }

  .panel-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    flex-wrap: wrap;
    padding-bottom: 12px;
    border-bottom: 1px solid rgba(168, 85, 247, 0.15);
  }

  .panel-head h2 {
    margin: 0;
    font-size: 16px;
    letter-spacing: 0.07em;
    color: var(--sc-azure-98);
    text-shadow: 0 0 20px rgba(168, 85, 247, 0.38);
  }

  .panel-head h3 {
    margin: 0;
    font-size: 9.5px;
    font-weight: 700;
    letter-spacing: 0.2em;
    color: var(--violet-soft);
  }

  .algo-chip {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 8px;
    font-weight: 700;
    letter-spacing: 0.16em;
    color: var(--sc-violet-92);
    border: 1px solid rgba(192, 132, 252, 0.44);
    background: rgba(168, 85, 247, 0.13);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.09);
    border-radius: 999px;
    padding: 5px 11px;
    white-space: nowrap;
  }

  .algo-chip::before {
    content: "";
    width: 5px;
    height: 5px;
    border-radius: 50%;
    background: var(--violet-soft);
    box-shadow: 0 0 7px var(--violet-soft);
  }

  /* ── crucible input & telemetry ── */
  .input-label {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 8px;
    font-weight: 700;
    letter-spacing: 0.22em;
    color: rgba(148, 182, 226, 0.72);
  }

  .input-label::before {
    content: "◈";
    font-size: 8.5px;
    color: var(--violet-soft);
  }

  .forge-input {
    width: 100%;
    box-sizing: border-box;
    font-size: 13.5px;
    line-height: 1.6;
    color: var(--ink-white);
    background: rgba(2, 4, 8, 0.86);
    border: 1px solid rgba(168, 85, 247, 0.26);
    box-shadow: inset 0 2px 12px rgba(0, 0, 0, 0.55);
    border-radius: 13px;
    padding: 14px 16px;
    resize: vertical;
    outline: none;
    transition: border-color 0.2s ease, box-shadow 0.2s ease;
    scrollbar-width: thin;
    scrollbar-color: rgba(168, 85, 247, 0.45) transparent;
  }

  .forge-input:focus {
    border-color: var(--violet-soft);
    box-shadow:
      inset 0 2px 12px rgba(0, 0, 0, 0.55),
      0 0 0 3px rgba(168, 85, 247, 0.14);
  }

  .forge-input::placeholder {
    color: rgba(148, 182, 226, 0.36);
  }

  .forge-input::-webkit-scrollbar,
  .leaf-list::-webkit-scrollbar,
  .lattice-tree::-webkit-scrollbar,
  .proof-steps::-webkit-scrollbar {
    width: 6px;
  }

  .forge-input::-webkit-scrollbar-thumb,
  .leaf-list::-webkit-scrollbar-thumb,
  .lattice-tree::-webkit-scrollbar-thumb,
  .proof-steps::-webkit-scrollbar-thumb {
    background: rgba(168, 85, 247, 0.44);
    border-radius: 999px;
  }

  .meta-row {
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
    align-items: center;
    font-size: 8.5px;
    letter-spacing: 0.13em;
    color: rgba(148, 182, 226, 0.68);
    font-variant-numeric: tabular-nums;
  }

  .meta-row > span {
    padding: 4.5px 9.5px;
    border-radius: 7px;
    background: rgba(3, 6, 11, 0.78);
    border: 1px solid rgba(122, 160, 210, 0.15);
  }

  .meta-row [data-kat] {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-weight: 700;
  }

  .meta-row [data-kat]::before {
    content: "";
    width: 5px;
    height: 5px;
    border-radius: 50%;
    background: currentColor;
    box-shadow: 0 0 7px currentColor;
  }

  .meta-row [data-kat="pass"] {
    color: var(--ok-soft);
    border-color: rgba(34, 197, 94, 0.38);
    background: rgba(34, 197, 94, 0.09);
  }

  .meta-row [data-kat="fail"] {
    color: var(--bad-pale);
    border-color: rgba(239, 68, 68, 0.4);
    background: rgba(239, 68, 68, 0.1);
  }

  .meta-row [data-kat="pending"] {
    color: var(--warn-hi);
    border-color: rgba(245, 158, 11, 0.38);
    background: rgba(245, 158, 11, 0.09);
  }

  /* ── 512-bit phosphor hex register ── */
  .digest-chamber {
    position: relative;
    border-radius: 15px;
    padding: 27px 14px 14px;
    border: 1px solid rgba(168, 85, 247, 0.24);
    background:
      linear-gradient(rgba(192, 132, 252, 0.48), rgba(192, 132, 252, 0.48)) 7px 7px / 7px 1px no-repeat,
      linear-gradient(rgba(192, 132, 252, 0.48), rgba(192, 132, 252, 0.48)) 7px 7px / 1px 7px no-repeat,
      linear-gradient(rgba(192, 132, 252, 0.48), rgba(192, 132, 252, 0.48)) calc(100% - 7px) calc(100% - 7px) / 7px 1px no-repeat,
      linear-gradient(rgba(192, 132, 252, 0.48), rgba(192, 132, 252, 0.48)) calc(100% - 7px) calc(100% - 7px) / 1px 7px no-repeat,
      radial-gradient(120% 130% at 50% 0%, rgba(168, 85, 247, 0.12), transparent 62%),
      rgba(3, 6, 11, 0.86);
    box-shadow: inset 0 0 28px rgba(0, 0, 0, 0.5);
    transition: border-color 0.3s ease, box-shadow 0.3s ease;
    min-height: 98px;
  }

  .digest-chamber::before {
    content: "OFFSET 0x00..3F";
    position: absolute;
    top: 8px;
    left: 16px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 6.5px;
    letter-spacing: 0.18em;
    color: rgba(148, 182, 226, 0.46);
    pointer-events: none;
  }

  .digest-chamber::after {
    content: "SHA-512 // 512-BIT PHOSPHOR REGISTER";
    position: absolute;
    top: 8px;
    right: 12px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 6.5px;
    letter-spacing: 0.18em;
    color: rgba(192, 132, 252, 0.6);
    pointer-events: none;
  }

  .digest-chamber.lit {
    border-color: rgba(192, 132, 252, 0.62);
    box-shadow:
      inset 0 0 30px rgba(168, 85, 247, 0.14),
      0 0 34px rgba(168, 85, 247, 0.26);
  }

  .digest-grid {
    display: grid;
    grid-template-columns: repeat(32, minmax(0, 1fr));
    gap: 3px 2px;
    font-size: 10.5px;
    font-variant-numeric: tabular-nums;
  }

  /* Calm, instantaneous register illumination with nibble hover inspection */
  .digest-char {
    text-align: center;
    padding: 2px 0;
    border-radius: 3px;
    color: var(--sc-violet-95);
    background: rgba(168, 85, 247, 0.065);
    border: 1px solid rgba(168, 85, 247, 0.12);
    text-shadow: 0 0 8px rgba(192, 132, 252, 0.55);
    transition: color 0.15s ease, background 0.15s ease, border-color 0.15s ease;
    cursor: default;
  }

  .digest-char:nth-child(8n) {
    border-right-color: rgba(103, 232, 249, 0.36);
  }

  .digest-char:hover {
    color: var(--acc-soft);
    background: rgba(0, 229, 255, 0.18);
    border-color: rgba(0, 229, 255, 0.55);
  }

  /* ── tactile keycap action buttons ── */
  .action-row {
    display: flex;
    gap: 10px;
    flex-wrap: wrap;
  }

  .forge-btn {
    font: inherit;
    font-family: 'JetBrains Mono', monospace;
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 0.16em;
    color: var(--sc-violet-85);
    background: rgba(168, 85, 247, 0.09);
    border: 1px solid rgba(168, 85, 247, 0.44);
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.09),
      inset 0 -1px 0 rgba(0, 0, 0, 0.5);
    border-radius: 10px;
    padding: 10px 15px;
    cursor: pointer;
    transition: border-color 0.2s ease, box-shadow 0.2s ease, transform 0.15s ease, background 0.2s ease;
  }

  .forge-btn:hover:not(:disabled),
  .forge-btn:focus-visible:not(:disabled) {
    outline: none;
    border-color: var(--violet-soft);
    background: rgba(168, 85, 247, 0.17);
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.14),
      0 0 18px rgba(168, 85, 247, 0.28);
    transform: translateY(-1px);
  }

  .forge-btn:active:not(:disabled) {
    transform: translateY(1px) scale(0.985);
  }

  .forge-btn:disabled {
    opacity: 0.38;
    cursor: not-allowed;
  }

  .forge-btn.primary {
    color: var(--sc-violet-4);
    background: linear-gradient(90deg, var(--sc-violet-92), var(--violet-soft), var(--noorix));
    border: none;
    box-shadow: 0 8px 26px rgba(168, 85, 247, 0.38);
  }

  .forge-btn.primary:hover:not(:disabled),
  .forge-btn.primary:focus-visible:not(:disabled) {
    box-shadow: 0 12px 36px rgba(168, 85, 247, 0.56);
    filter: brightness(1.06);
  }

  /* ── merkle lattice chamber ── */
  .empty-lattice {
    position: relative;
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    gap: 13px;
    padding: 40px 20px 36px;
    border-radius: 16px;
    border: 1px dashed rgba(168, 85, 247, 0.28);
    background:
      linear-gradient(rgba(192, 132, 252, 0.45), rgba(192, 132, 252, 0.45)) 8px 8px / 8px 1.5px no-repeat,
      linear-gradient(rgba(192, 132, 252, 0.45), rgba(192, 132, 252, 0.45)) 8px 8px / 1.5px 8px no-repeat,
      linear-gradient(rgba(192, 132, 252, 0.45), rgba(192, 132, 252, 0.45)) calc(100% - 8px) calc(100% - 8px) / 8px 1.5px no-repeat,
      linear-gradient(rgba(192, 132, 252, 0.45), rgba(192, 132, 252, 0.45)) calc(100% - 8px) calc(100% - 8px) / 1.5px 8px no-repeat,
      radial-gradient(circle at 50% 38%, rgba(168, 85, 247, 0.1), rgba(3, 6, 11, 0.78));
  }

  .empty-lattice::before {
    content: "LATTICE STANDBY // AWAITING LEAVES";
    font-family: 'JetBrains Mono', monospace;
    font-size: 7px;
    font-weight: 700;
    letter-spacing: 0.22em;
    color: rgba(192, 132, 252, 0.56);
  }

  .empty-glyph {
    position: relative;
    width: 66px;
    height: 66px;
    display: grid;
    place-items: center;
    border-radius: 50%;
    border: 1px solid rgba(192, 132, 252, 0.36);
    background: radial-gradient(circle, rgba(168, 85, 247, 0.18), rgba(4, 6, 12, 0.94));
    font-size: 32px;
    color: var(--sc-violet-92);
    filter: drop-shadow(0 0 14px rgba(168, 85, 247, 0.45));
  }

  .empty-glyph::before {
    content: "";
    position: absolute;
    inset: -6px;
    border-radius: 50%;
    border: 1px dashed rgba(192, 132, 252, 0.28);
    pointer-events: none;
  }

  .empty-lattice p {
    margin: 0;
    font-size: 13px;
    line-height: 1.62;
    color: var(--sc-slate-66);
    max-width: 40ch;
  }

  .leaf-list {
    display: flex;
    flex-direction: column;
    gap: 8px;
    max-height: 220px;
    overflow-y: auto;
    padding-right: 4px;
    scrollbar-width: thin;
    scrollbar-color: rgba(168, 85, 247, 0.45) transparent;
  }

  .leaf-row {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) auto;
    gap: 10px;
    align-items: center;
    border: 1px solid rgba(122, 160, 210, 0.16);
    border-left: 2.5px solid rgba(168, 85, 247, 0.45);
    border-radius: 11px;
    padding: 9px 11px;
    background: rgba(5, 9, 16, 0.8);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.04);
    transition: border-color 0.2s ease, box-shadow 0.2s ease, background 0.2s ease;
  }

  .leaf-row.selected {
    border-color: rgba(192, 132, 252, 0.68);
    border-left-color: var(--violet-soft);
    background: linear-gradient(95deg, rgba(168, 85, 247, 0.16), rgba(6, 10, 18, 0.92));
    box-shadow: 0 0 20px rgba(168, 85, 247, 0.22);
  }

  .leaf-select {
    font: inherit;
    font-family: 'JetBrains Mono', monospace;
    font-size: 8.5px;
    font-weight: 700;
    letter-spacing: 0.12em;
    color: var(--sc-violet-95);
    background: rgba(168, 85, 247, 0.15);
    border: 1px solid rgba(192, 132, 252, 0.38);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.08);
    border-radius: 8px;
    padding: 6px 10px;
    cursor: pointer;
    transition: border-color 0.2s ease, box-shadow 0.2s ease, transform 0.15s ease;
    white-space: nowrap;
  }

  .leaf-select:hover,
  .leaf-select:focus-visible {
    outline: none;
    border-color: var(--violet-soft);
    box-shadow: 0 0 12px rgba(168, 85, 247, 0.32);
    transform: translateY(-1px);
  }

  .leaf-select:active {
    transform: translateY(1px) scale(0.985);
  }

  .leaf-text {
    font-size: 12px;
    color: var(--sc-azure-84);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .leaf-remove {
    font: inherit;
    font-size: 13px;
    color: var(--sc-azure-68);
    background: rgba(6, 11, 18, 0.84);
    border: 1px solid rgba(122, 160, 210, 0.22);
    border-radius: 7px;
    width: 26px;
    height: 26px;
    display: grid;
    place-items: center;
    cursor: pointer;
    transition: color 0.2s ease, border-color 0.2s ease;
  }

  .leaf-remove:hover,
  .leaf-remove:focus-visible {
    outline: none;
    color: var(--bad-pale);
    border-color: rgba(239, 68, 68, 0.52);
  }

  /* Calibrated Merkle Topology Viewport */
  .lattice-tree {
    position: relative;
    display: flex;
    flex-direction: column;
    gap: 12px;
    padding: 27px 14px 14px;
    border-radius: 15px;
    border: 1px solid rgba(168, 85, 247, 0.24);
    background:
      linear-gradient(rgba(192, 132, 252, 0.48), rgba(192, 132, 252, 0.48)) 7px 7px / 7px 1px no-repeat,
      linear-gradient(rgba(192, 132, 252, 0.48), rgba(192, 132, 252, 0.48)) 7px 7px / 1px 7px no-repeat,
      linear-gradient(rgba(192, 132, 252, 0.48), rgba(192, 132, 252, 0.48)) calc(100% - 7px) calc(100% - 7px) / 7px 1px no-repeat,
      linear-gradient(rgba(192, 132, 252, 0.48), rgba(192, 132, 252, 0.48)) calc(100% - 7px) calc(100% - 7px) / 1px 7px no-repeat,
      repeating-linear-gradient(90deg, rgba(168, 85, 247, 0.04) 0 1px, transparent 1px 38px),
      repeating-linear-gradient(0deg, rgba(168, 85, 247, 0.04) 0 1px, transparent 1px 28px),
      radial-gradient(110% 120% at 50% 100%, rgba(168, 85, 247, 0.12), transparent 64%),
      rgba(3, 6, 11, 0.85);
    box-shadow: inset 0 0 28px rgba(0, 0, 0, 0.5);
    max-height: 300px;
    overflow-y: auto;
    scrollbar-width: thin;
    scrollbar-color: rgba(168, 85, 247, 0.45) transparent;
  }

  .lattice-tree::after {
    content: "MERKLE TOPOLOGY // BINARY LATTICE";
    position: absolute;
    top: 8px;
    right: 12px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 6.5px;
    letter-spacing: 0.18em;
    color: rgba(192, 132, 252, 0.6);
    pointer-events: none;
  }

  .lattice-level {
    position: relative;
    display: flex;
    flex-wrap: wrap;
    gap: 7px;
    justify-content: center;
    padding: 6px 0;
    border-bottom: 1px dashed rgba(168, 85, 247, 0.16);
  }

  /* Vertical optical spine stem between binary tree tiers */
  .lattice-level:not(:first-child)::before {
    content: "";
    position: absolute;
    top: -11px;
    left: 50%;
    width: 1px;
    height: 11px;
    background: linear-gradient(180deg, rgba(192, 132, 252, 0.55), rgba(168, 85, 247, 0.18));
    pointer-events: none;
  }

  .lattice-level[data-root="true"] {
    border-bottom: none;
    padding-top: 8px;
  }

  .lattice-node {
    font-size: 9px;
    letter-spacing: 0.05em;
    color: var(--sc-violet-95);
    background: rgba(168, 85, 247, 0.15);
    border: 1px solid rgba(192, 132, 252, 0.42);
    border-radius: 8px;
    padding: 5px 9px;
    cursor: help;
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.09),
      0 0 12px rgba(168, 85, 247, 0.18);
    transition: border-color 0.2s ease, box-shadow 0.2s ease, transform 0.15s ease;
    font-variant-numeric: tabular-nums;
  }

  .lattice-node:hover {
    border-color: var(--sc-violet-92);
    box-shadow: 0 0 18px rgba(192, 132, 252, 0.4);
    transform: translateY(-1px);
  }

  .lattice-node.promoted {
    color: var(--warn-pale);
    background: rgba(245, 158, 11, 0.13);
    border-color: rgba(245, 158, 11, 0.54);
    border-style: dashed;
    box-shadow: 0 0 12px rgba(245, 158, 11, 0.24);
  }

  .lattice-level[data-root="true"] .lattice-node {
    color: var(--sc-violet-4);
    background: linear-gradient(90deg, var(--sc-violet-95), var(--violet-soft), var(--noorix));
    border: none;
    font-weight: 700;
    padding: 6px 13px;
    box-shadow: 0 0 28px rgba(168, 85, 247, 0.56);
  }

  .lattice-level[data-root="true"] .lattice-node::before {
    content: "◈ ROOT · ";
    font-size: 8px;
    letter-spacing: 0.12em;
  }

  /* Security-hatched Merkle Root Crown Plate */
  .root-crown {
    display: flex;
    align-items: center;
    gap: 11px;
    flex-wrap: wrap;
    padding: 13px 15px;
    border-radius: 14px;
    border: 1px solid rgba(192, 132, 252, 0.48);
    background:
      repeating-linear-gradient(
        -45deg,
        rgba(192, 132, 252, 0.035) 0 4px,
        transparent 4px 10px
      ),
      linear-gradient(120deg, rgba(168, 85, 247, 0.17), rgba(3, 6, 11, 0.9));
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.09),
      0 0 28px rgba(168, 85, 247, 0.22);
  }

  .root-crown > span {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 8.5px;
    font-weight: 700;
    letter-spacing: 0.24em;
    color: var(--sc-violet-95);
  }

  .root-crown > span::before {
    content: "";
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: var(--violet-soft);
    box-shadow: 0 0 8px var(--violet-soft);
  }

  .root-crown code {
    font-size: 10px;
    color: var(--acc-soft);
    background: rgba(2, 4, 8, 0.76);
    border: 1px solid rgba(103, 232, 249, 0.24);
    border-radius: 7px;
    padding: 4px 8px;
    word-break: break-all;
    line-height: 1.5;
    font-variant-numeric: tabular-nums;
  }

  /* ── inclusion proof verification dossier ── */
  .proof-panel {
    display: flex;
    flex-direction: column;
    gap: 12px;
    padding: 16px;
    border-radius: 15px;
    border: 1px solid rgba(122, 160, 210, 0.18);
    background: rgba(3, 6, 11, 0.78);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.05);
  }

  .proof-steps {
    list-style: none;
    counter-reset: proof-step;
    margin: 0;
    padding: 0 4px 0 0;
    display: flex;
    flex-direction: column;
    gap: 9px;
    max-height: 210px;
    overflow-y: auto;
    scrollbar-width: thin;
    scrollbar-color: rgba(168, 85, 247, 0.45) transparent;
  }

  .proof-steps li {
    position: relative;
    counter-increment: proof-step;
    padding-left: 34px;
    font-size: 10px;
    line-height: 1.52;
    color: var(--sc-azure-77);
  }

  .proof-steps li::before {
    content: counter(proof-step, decimal-leading-zero);
    position: absolute;
    left: 0;
    top: 1px;
    width: 24px;
    padding: 1.5px 0;
    text-align: center;
    border-radius: 5px;
    font-size: 8px;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
    letter-spacing: 0.08em;
    color: var(--sc-violet-92);
    background: rgba(168, 85, 247, 0.16);
    border: 1px solid rgba(192, 132, 252, 0.36);
  }

  .proof-steps code {
    display: block;
    font-size: 9px;
    color: var(--sc-violet-85);
    background: rgba(168, 85, 247, 0.08);
    border: 1px solid rgba(168, 85, 247, 0.22);
    border-radius: 6px;
    padding: 4px 8px;
    word-break: break-all;
    margin-top: 4px;
  }

  .proof-steps .promote {
    color: var(--warn-hi);
    font-style: italic;
  }

  .proof-result {
    display: flex;
    flex-direction: column;
    gap: 4px;
    margin: 0;
    font-size: 9.5px;
    font-weight: 700;
    letter-spacing: 0.11em;
    padding: 11px 14px;
    border-radius: 11px;
    line-height: 1.52;
  }

  .proof-result::before {
    font-size: 7.5px;
    letter-spacing: 0.2em;
  }

  .proof-result[data-result="idle"] {
    color: var(--warn-hi);
    background: rgba(245, 158, 11, 0.09);
    border: 1px solid rgba(245, 158, 11, 0.36);
  }

  .proof-result[data-result="idle"]::before {
    content: "◇ AWAITING PROOF SELECTION";
    color: var(--warn-soft);
  }

  .proof-result[data-result="pass"] {
    color: var(--ok-soft);
    background:
      repeating-linear-gradient(
        -45deg,
        rgba(34, 197, 94, 0.05) 0 4px,
        transparent 4px 10px
      ),
      rgba(34, 197, 94, 0.11);
    border: 1px solid rgba(34, 197, 94, 0.44);
    border-left: 3px solid var(--ok);
    box-shadow: 0 0 22px rgba(34, 197, 94, 0.18);
  }

  .proof-result[data-result="pass"]::before {
    content: "◈ INCLUSION VERIFIED · ROOT MATCH";
    color: var(--sc-mint-73);
  }

  .proof-result[data-result="fail"] {
    color: var(--bad-pale);
    background:
      repeating-linear-gradient(
        -45deg,
        rgba(239, 68, 68, 0.05) 0 4px,
        transparent 4px 10px
      ),
      rgba(239, 68, 68, 0.12);
    border: 1px solid rgba(239, 68, 68, 0.46);
    border-left: 3px solid var(--bad);
  }

  .proof-result[data-result="fail"]::before {
    content: "⚠ PROOF MISMATCH · TAMPER DETECTED";
    color: var(--bad-soft);
  }

  /* ── toast ── */
  .forge-toast {
    position: fixed;
    left: 50%;
    bottom: 24px;
    transform: translateX(-50%);
    z-index: 50;
    background: rgba(5, 8, 15, 0.96);
    border: 1px solid rgba(192, 132, 252, 0.64);
    color: var(--sc-violet-95);
    padding: 11px 18px;
    border-radius: 999px;
    font-size: 8.5px;
    font-weight: 700;
    letter-spacing: 0.18em;
    box-shadow: 0 12px 32px rgba(0, 0, 0, 0.64), 0 0 28px rgba(168, 85, 247, 0.4);
    backdrop-filter: blur(12px);
    animation: toast-pop 0.28s cubic-bezier(0.22, 1, 0.36, 1) both;
  }

  @keyframes toast-pop {
    from { opacity: 0; transform: translateX(-50%) translateY(8px); }
    to { opacity: 1; transform: translateX(-50%) translateY(0); }
  }

  /* ── responsive ── */
  @media (max-width: 960px) {
    .forge-grid { grid-template-columns: 1fr; }
    .forge-head { flex-direction: column; align-items: flex-start; }
    .forge-nav { flex-direction: row; flex-wrap: wrap; }
  }

  @media (max-width: 560px) {
    .digest-grid { grid-template-columns: repeat(16, minmax(0, 1fr)); font-size: 10px; }
    .forge-page { padding-bottom: 92px; }
    .crucible, .lattice { padding: 16px 16px 26px; border-radius: 18px; }
    .leaf-text { display: none; }
    .forge-nav a { font-size: 8px; padding: 7px 11px; }
  }

  /* ── reduced motion ── */
  @media (prefers-reduced-motion: reduce) {
    .forge-head, .crucible, .lattice, .forge-page::after, .forge-toast { animation: none; }
    .forge-head, .crucible, .lattice { opacity: 1; transform: none; }
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }
  .forge-live { margin: 4px 0 6px; font-size: 10px; letter-spacing: 0.08em; color: var(--ink-faint); }
</style>
