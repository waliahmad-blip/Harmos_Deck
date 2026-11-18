<script lang="ts">
  import { onMount, onDestroy } from "svelte";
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
  <title>HARMOS — The Proof Forge</title>
</svelte:head>

<main class="forge-page">
  <header class="forge-head">
    <div>
      <p class="forge-kicker mono">PUBLIC CRYPTOGRAPHIC PRIMITIVE · NO ACCOUNT · NO SECRETS</p>
      <h1 class="font-display">THE PROOF FORGE</h1>
      <p class="forge-sub">SHA-512 crucible and live Merkle lattice. Every hex below is computed from the input you see.</p>
    </div>
    <nav class="forge-nav mono" aria-label="Proof Forge navigation">
      <a href="#/cockpit" data-nav>RETURN TO DECK ▸</a>
      <a href="#/ask" data-nav>ASK HARMOS ▸</a>
    </nav>
  </header>

  <section class="forge-grid">
    <article class="crucible glass" aria-labelledby="crucible-title">
      <div class="panel-head">
        <h2 id="crucible-title" class="font-display">THE CRUCIBLE</h2>
        <span class="algo-chip mono">SHA-512 · FIPS 180-4</span>
      </div>

      <label class="input-label mono" for="forge-input">INPUT BYTES</label>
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
              <h3 class="mono">INCLUSION PROOF · LEAF {selected}</h3>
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
              {proofResult === "idle" ? "UNVERIFIED — run the local verifier" : proofResult === "pass" ? "VERIFIED — root recomputes from this leaf" : "REFUSED — proof does not reach the root"}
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
  .forge-page {
    min-height: 100vh;
    padding: 34px clamp(18px, 4vw, 56px) 80px;
    background:
      radial-gradient(900px 480px at 18% -10%, rgb(var(--pal-3080ff) / 0.10), transparent 60%),
      radial-gradient(760px 420px at 88% 8%, rgb(var(--pal-4aeff7) / 0.08), transparent 62%),
      var(--bg-deep);
    color: var(--ink);
  }
  .forge-head { display: flex; justify-content: space-between; gap: 24px; align-items: flex-start; margin-bottom: 28px; }
  .forge-kicker { font-size: 9px; letter-spacing: 0.22em; color: var(--proof); margin-bottom: 8px; }
  h1 { font-size: clamp(26px, 4vw, 44px); letter-spacing: 0.08em; }
  .forge-sub { margin-top: 8px; color: var(--ink-dim); max-width: 620px; }
  .forge-nav { display: flex; gap: 12px; flex-wrap: wrap; }
  .forge-nav a { color: var(--ink-dim); text-decoration: none; border: 1px solid var(--line); padding: 7px 10px; border-radius: 7px; font-size: 9px; letter-spacing: 0.14em; transition: color 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease; }
  .forge-nav a:hover { color: var(--proof); border-color: var(--proof); box-shadow: 0 0 14px var(--proof-glow); }
  .forge-grid { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 22px; align-items: start; }
  .glass { background: var(--glass-bg); border: 1px solid var(--line); border-radius: 14px; padding: 20px; backdrop-filter: blur(var(--glass-blur)); box-shadow: 0 18px 48px rgb(var(--pal-000000) / 0.45); }
  .panel-head { display: flex; justify-content: space-between; align-items: center; gap: 12px; margin-bottom: 16px; }
  h2 { font-size: 15px; letter-spacing: 0.14em; }
  .algo-chip { font-size: 8.5px; letter-spacing: 0.14em; color: var(--proof); border: 1px solid var(--proof); padding: 4px 7px; border-radius: 999px; }
  .input-label { display: block; font-size: 9px; letter-spacing: 0.18em; color: var(--ink-faint); margin-bottom: 6px; }
  .forge-input { width: 100%; resize: vertical; background: var(--bg-raise); border: 1px solid var(--line); border-radius: 10px; color: var(--ink); padding: 12px; font-size: 12px; line-height: 1.6; transition: border-color 0.2s ease, box-shadow 0.2s ease; }
  .forge-input:focus { outline: none; border-color: var(--proof); box-shadow: 0 0 0 1px var(--proof), 0 0 24px var(--proof-glow); }
  .meta-row { display: flex; gap: 14px; flex-wrap: wrap; margin: 10px 0 14px; font-size: 9px; letter-spacing: 0.14em; color: var(--ink-faint); }
  .meta-row [data-kat="pass"] { color: var(--intel); }
  .meta-row [data-kat="fail"] { color: var(--alert); }
  .digest-chamber { border: 1px solid var(--line); border-radius: 12px; padding: 14px; background: radial-gradient(420px 180px at 50% 0%, rgb(var(--pal-4aeff7) / 0.08), transparent 70%), var(--bg-card); transition: border-color 0.3s ease, box-shadow 0.3s ease; }
  .digest-chamber.lit { border-color: var(--proof); box-shadow: inset 0 0 32px rgb(var(--pal-4aeff7) / 0.08), 0 0 24px var(--proof-glow); }
  .digest-grid { display: grid; grid-template-columns: repeat(32, minmax(0, 1fr)); gap: 3px 2px; font-size: 11px; }
  .digest-char { color: var(--ink-faint); transition: color 0.25s ease, text-shadow 0.25s ease; transition-delay: calc(var(--i) * 4ms); }
  .digest-chamber.lit .digest-char { color: var(--proof); text-shadow: 0 0 8px var(--proof-glow); }
  .action-row { display: flex; gap: 10px; flex-wrap: wrap; margin-top: 16px; }
  .forge-btn { font: inherit; font-size: 9px; letter-spacing: 0.16em; color: var(--ink-dim); background: var(--bg-raise); border: 1px solid var(--line-strong); border-radius: 8px; padding: 9px 12px; cursor: pointer; transition: color 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease, transform 0.2s ease; }
  .forge-btn:hover:not(:disabled) { color: var(--proof); border-color: var(--proof); box-shadow: 0 0 16px var(--proof-glow); transform: translateY(-1px); }
  .forge-btn:disabled { opacity: 0.45; cursor: not-allowed; }
  .forge-btn.primary { color: var(--bg-deep); background: linear-gradient(135deg, var(--proof), rgb(var(--pal-3080ff))); border-color: transparent; font-weight: 700; }
  .empty-lattice { display: grid; place-items: center; gap: 10px; text-align: center; padding: 42px 18px; border: 1px dashed var(--line-strong); border-radius: 12px; color: var(--ink-dim); }
  .empty-glyph { font-size: 30px; color: var(--proof); text-shadow: 0 0 18px var(--proof-glow); }
  .leaf-list { display: grid; gap: 8px; margin-bottom: 18px; }
  .leaf-row { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; gap: 10px; align-items: center; border: 1px solid var(--line); border-radius: 9px; padding: 8px; transition: border-color 0.2s ease, box-shadow 0.2s ease; }
  .leaf-row.selected { border-color: var(--proof); box-shadow: 0 0 14px var(--proof-glow); }
  .leaf-select { font: inherit; font-size: 9px; letter-spacing: 0.1em; color: var(--proof); background: transparent; border: none; cursor: pointer; text-align: left; }
  .leaf-text { color: var(--ink-dim); font-size: 11px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .leaf-remove { font: inherit; color: var(--ink-faint); background: transparent; border: 1px solid var(--line); border-radius: 6px; width: 24px; height: 24px; cursor: pointer; transition: color 0.2s ease, border-color 0.2s ease; }
  .leaf-remove:hover { color: var(--alert); border-color: var(--alert); }
  .lattice-tree { display: grid; gap: 18px; padding: 12px 0; }
  .lattice-level { position: relative; display: flex; flex-wrap: wrap; justify-content: center; gap: 8px; padding-bottom: 16px; }
  .lattice-level:not(:last-child)::after { content: ""; position: absolute; left: 50%; bottom: 0; width: 1px; height: 16px; background: linear-gradient(180deg, var(--proof), transparent); }
  .lattice-node { padding: 6px 8px; border-radius: 7px; border: 1px solid var(--line-strong); background: var(--bg-card); color: var(--ink-dim); font-size: 9px; letter-spacing: 0.08em; transition: transform 0.25s ease, border-color 0.25s ease, color 0.25s ease, box-shadow 0.25s ease; }
  .lattice-level[data-root="true"] .lattice-node { color: var(--proof); border-color: var(--proof); box-shadow: 0 0 18px var(--proof-glow); font-weight: 700; }
  .lattice-node.promoted { color: var(--amber); border-color: var(--amber); box-shadow: 0 0 14px var(--amber-glow); }
  .root-crown { display: grid; gap: 6px; border: 1px solid var(--proof); border-radius: 10px; padding: 12px; background: var(--proof-dim); }
  .root-crown span { font-size: 9px; letter-spacing: 0.2em; color: var(--proof); }
  .root-crown code { font-size: 10px; word-break: break-all; color: var(--ink); }
  .proof-panel { margin-top: 18px; border-top: 1px solid var(--line); padding-top: 16px; }
  .proof-panel h3 { font-size: 10px; letter-spacing: 0.16em; color: var(--ink-dim); }
  .proof-steps { display: grid; gap: 8px; margin: 12px 0; padding-left: 18px; }
  .proof-steps li { display: grid; gap: 4px; font-size: 9px; letter-spacing: 0.1em; color: var(--ink-dim); }
  .proof-steps code { font-size: 9px; word-break: break-all; color: var(--ink); }
  .promote { color: var(--amber); }
  .proof-result { font-size: 9px; letter-spacing: 0.14em; color: var(--ink-faint); }
  .proof-result[data-result="pass"] { color: var(--intel); }
  .proof-result[data-result="fail"] { color: var(--alert); }
  .forge-toast { position: fixed; left: 50%; bottom: 24px; transform: translateX(-50%); background: var(--bg-card); border: 1px solid var(--proof); color: var(--proof); padding: 9px 14px; border-radius: 999px; font-size: 9px; letter-spacing: 0.16em; box-shadow: 0 0 20px var(--proof-glow); z-index: 50; }
  @media (max-width: 900px) { .forge-grid { grid-template-columns: 1fr; } .forge-head { flex-direction: column; } }
  @media (max-width: 560px) { .digest-grid { grid-template-columns: repeat(16, minmax(0, 1fr)); } .forge-page { padding-bottom: 96px; } }
  @media (prefers-reduced-motion: reduce) { .forge-page *, .forge-page *::before, .forge-page *::after { transition: none !important; } }
</style>
