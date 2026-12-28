<script lang="ts">
  import { onMount } from "svelte";
  import { gateway } from "../lib/api";
  import ProvChip from "./ProvChip.svelte";

  type NodeKind = "canon" | "stub" | "internal";
  type FilterMode = "all" | "canon" | "stub" | "promoted";

  interface AstrolabeNode {
    id: string;
    level: number;
    index: number;
    hex: string;
    kind: NodeKind;
    promoted: boolean;
    hasPromotedAncestor: boolean;
    isRoot: boolean;
    parentId: string | null;
    leftChildId: string | null;
    rightChildId: string | null;
    receiptId: string | null;
    x: number;
    y: number;
    angleDeg: number;
    radius: number;
  }

  interface LadderStep {
    op: "LEAF" | "COMBINE" | "PROMOTE";
    level: number;
    inputs: string[];
    tag: string;
    computedHex: string;
    expectedHex: string;
    match: boolean;
    siblingNote: string;
  }

  interface LiveMerkleStatus {
    total_leaves?: number;
    merkle_root?: string | null;
    signer_public_key?: string | null;
  }

  const CX = 310;
  const CY = 310;
  const LEVEL_RADII = [238, 174, 118, 66, 0] as const;
  const DEGREE_TICKS = Array.from({ length: 72 }, (_, i) => i * 5);
  const CARDINAL_LABELS = [
    { deg: 0, text: "000°" },
    { deg: 90, text: "090°" },
    { deg: 180, text: "180°" },
    { deg: 270, text: "270°" },
  ] as const;

  let motionPaused = $state(false);
  let filterMode = $state<FilterMode>("all");
  let selectedLeafId = $state<string>("L0-0");
  let hoveredNode = $state<AstrolabeNode | null>(null);
  let tamperedLeafId = $state<string | null>(null);

  let provSource = $state<"live" | "error" | "mock">("mock");
  let statusDetail = $state("Awaiting GET /v1/merkle/status");
  let liveMeta = $state<LiveMerkleStatus>({ total_leaves: 0, merkle_root: null, signer_public_key: null });

  // Deterministic preview hex helper (purely visual until /v1/merkle/tree lands)
  function synthHash(seed: string): string {
    let h1 = 0x811c9dc5;
    let h2 = 0x9e3779b1;
    for (let i = 0; i < seed.length; i++) {
      const c = seed.charCodeAt(i);
      h1 = Math.imul(h1 ^ c, 0x01000193) >>> 0;
      h2 = Math.imul(h2 ^ (c + i), 0x85ebca6b) >>> 0;
    }
    const a = h1.toString(16).padStart(8, "0");
    const b = h2.toString(16).padStart(8, "0");
    const c = ((h1 ^ (h2 >>> 3)) >>> 0).toString(16).padStart(8, "0");
    const d = ((h2 ^ (h1 << 5)) >>> 0).toString(16).padStart(8, "0");
    return (a + b + c + d).slice(0, 24);
  }

  function polar(deg: number, r: number): { x: number; y: number } {
    const rad = ((deg - 90) * Math.PI) / 180;
    return { x: CX + Math.cos(rad) * r, y: CY + Math.sin(rad) * r };
  }

  function shortHex(hex: string | null | undefined, n = 8): string {
    if (!hex) return "--------";
    return hex.length > n * 2 ? hex.slice(0, n) + ".." + hex.slice(-4) : hex;
  }

  function buildConstellation(tamperedId: string | null, rootOverride: string | null): {
    nodes: AstrolabeNode[];
    byId: Record<string, AstrolabeNode>;
    root: AstrolabeNode;
    leaves: AstrolabeNode[];
    levels: number;
  } {
    // 11 leaves demonstrates canon, stub, and odd-leaf promotion cleanly
    const leafSpecs: Array<{ receiptId: string; kind: "canon" | "stub" }> = [
      { receiptId: "rcpt-01a", kind: "canon" },
      { receiptId: "rcpt-02b", kind: "canon" },
      { receiptId: "rcpt-03c", kind: "canon" },
      { receiptId: "rcpt-04d", kind: "stub" },
      { receiptId: "rcpt-05e", kind: "canon" },
      { receiptId: "rcpt-06f", kind: "canon" },
      { receiptId: "rcpt-07g", kind: "stub" },
      { receiptId: "rcpt-08h", kind: "canon" },
      { receiptId: "rcpt-09i", kind: "canon" },
      { receiptId: "rcpt-10j", kind: "canon" },
      { receiptId: "rcpt-11k", kind: "stub" },
    ];

    const nodes: AstrolabeNode[] = [];
    const byId: Record<string, AstrolabeNode> = {};
    let current: AstrolabeNode[] = leafSpecs.map((spec, i) => {
      const id = "L0-" + i;
      const angleDeg = (i / leafSpecs.length) * 360;
      const r = LEVEL_RADII[0];
      const pos = polar(angleDeg, r);
      const baseHex = synthHash("LEAF|" + spec.receiptId + "|" + spec.kind);
      const hex = tamperedId === id ? synthHash("TAMPERED|" + baseHex) : baseHex;
      const node: AstrolabeNode = {
        id,
        level: 0,
        index: i,
        hex,
        kind: spec.kind,
        promoted: false,
        hasPromotedAncestor: false,
        isRoot: false,
        parentId: null,
        leftChildId: null,
        rightChildId: null,
        receiptId: spec.receiptId,
        x: pos.x,
        y: pos.y,
        angleDeg,
        radius: r,
      };
      nodes.push(node);
      byId[id] = node;
      return node;
    });

    const leaves = [...current];
    let level = 1;
    while (current.length > 1) {
      const next: AstrolabeNode[] = [];
      const r = LEVEL_RADII[Math.min(level, LEVEL_RADII.length - 1)];
      for (let i = 0; i < current.length; i += 2) {
        const left = current[i];
        const right = i + 1 < current.length ? current[i + 1] : null;
        const id = "L" + level + "-" + (i / 2);
        const promoted = right === null;
        const angleDeg = right
          ? ((left.angleDeg + (right.angleDeg < left.angleDeg ? right.angleDeg + 360 : right.angleDeg)) / 2) % 360
          : left.angleDeg;
        const isFinal = current.length <= 2;
        const pos = isFinal ? { x: CX, y: CY } : polar(angleDeg, r);
        const hex =
          isFinal && rootOverride && !tamperedId
            ? rootOverride
            : promoted
              ? synthHash("PROMOTE|" + left.hex)
              : synthHash("COMBINE|" + left.hex + "|" + right.hex);

        const parent: AstrolabeNode = {
          id,
          level,
          index: i / 2,
          hex,
          kind: "internal",
          promoted,
          hasPromotedAncestor: false,
          isRoot: isFinal,
          parentId: null,
          leftChildId: left.id,
          rightChildId: right ? right.id : null,
          receiptId: null,
          x: pos.x,
          y: pos.y,
          angleDeg,
          radius: isFinal ? 0 : r,
        };
        left.parentId = id;
        if (right) right.parentId = id;
        nodes.push(parent);
        byId[id] = parent;
        next.push(parent);
      }
      current = next;
      level += 1;
    }

    const root = current[0];
    root.isRoot = true;
    root.x = CX;
    root.y = CY;
    root.radius = 0;

    // Mark nodes that lie below a promoted ancestor
    for (const n of nodes) {
      let cur: AstrolabeNode | undefined = n.parentId ? byId[n.parentId] : undefined;
      while (cur) {
        if (cur.promoted) {
          n.hasPromotedAncestor = true;
          break;
        }
        cur = cur.parentId ? byId[cur.parentId] : undefined;
      }
    }

    return { nodes, byId, root, leaves, levels: level };
  }

  const baselineTree = $derived.by(() =>
    buildConstellation(null, liveMeta.merkle_root ?? null)
  );
  const tree = $derived.by(() =>
    buildConstellation(tamperedLeafId, liveMeta.merkle_root ?? null)
  );

  const activeLeaf = $derived(tree.byId[selectedLeafId] ?? tree.leaves[0]);
  const inspectNode = $derived(hoveredNode ?? activeLeaf);

  const proofSet = $derived.by(() => {
    const pathIds = new Set<string>();
    const siblingIds = new Set<string>();
    const edgeKeys = new Set<string>();
    let cur: AstrolabeNode | undefined = activeLeaf;
    while (cur) {
      pathIds.add(cur.id);
      if (cur.parentId) {
        const parent: AstrolabeNode | undefined = tree.byId[cur.parentId];
        if (parent) {
          edgeKeys.add(cur.id + "->" + parent.id);
          const sibId = parent.leftChildId === cur.id ? parent.rightChildId : parent.leftChildId;
          if (sibId) {
            siblingIds.add(sibId);
            edgeKeys.add(sibId + "->" + parent.id);
          }
        }
        cur = parent;
      } else {
        break;
      }
    }
    return { pathIds, siblingIds, edgeKeys };
  });

  const ladderSteps = $derived.by((): LadderStep[] => {
    const steps: LadderStep[] = [];
    const baseLeaf = baselineTree.byId[activeLeaf.id];
    steps.push({
      op: "LEAF",
      level: 0,
      inputs: [activeLeaf.receiptId || activeLeaf.id],
      tag: "domain:leaf",
      computedHex: activeLeaf.hex,
      expectedHex: baseLeaf?.hex ?? activeLeaf.hex,
      match: activeLeaf.hex === (baseLeaf?.hex ?? activeLeaf.hex),
      siblingNote: activeLeaf.kind === "stub" ? "stub leaf anchored" : "canon receipt leaf",
    });

    let cur = activeLeaf;
    while (cur.parentId) {
      const parent: AstrolabeNode | undefined = tree.byId[cur.parentId];
      const baseParent: AstrolabeNode | undefined = baselineTree.byId[cur.parentId];
      if (!parent) break;
      const isLeft = parent.leftChildId === cur.id;
      const sibId = isLeft ? parent.rightChildId : parent.leftChildId;
      const sib = sibId ? tree.byId[sibId] : null;
      if (parent.promoted || !sib) {
        steps.push({
          op: "PROMOTE",
          level: parent.level,
          inputs: [shortHex(cur.hex, 6)],
          tag: "structural pass-through (no hash)",
          computedHex: parent.hex,
          expectedHex: baseParent?.hex ?? parent.hex,
          match: parent.hex === (baseParent?.hex ?? parent.hex),
          siblingNote: "odd node promoted up one ring",
        });
      } else {
        steps.push({
          op: "COMBINE",
          level: parent.level,
          inputs: isLeft
            ? [shortHex(cur.hex, 6), shortHex(sib.hex, 6)]
            : [shortHex(sib.hex, 6), shortHex(cur.hex, 6)],
          tag: "domain:combine",
          computedHex: parent.hex,
          expectedHex: baseParent?.hex ?? parent.hex,
          match: parent.hex === (baseParent?.hex ?? parent.hex),
          siblingNote: (isLeft ? "right" : "left") + " sibling " + (sib.receiptId || sib.id),
        });
      }
      cur = parent;
    }
    return steps;
  });

  const rootVerified = $derived(tree.root.hex === baselineTree.root.hex);

  function edgePath(child: AstrolabeNode, parent: AstrolabeNode): string {
    const mx = (child.x + parent.x) / 2;
    const my = (child.y + parent.y) / 2;
    const dx = mx - CX;
    const dy = my - CY;
    const pull = parent.isRoot ? 0.68 : 0.88;
    const cx = CX + dx * pull;
    const cy = CY + dy * pull;
    return `M ${child.x.toFixed(1)} ${child.y.toFixed(1)} Q ${cx.toFixed(1)} ${cy.toFixed(1)} ${parent.x.toFixed(1)} ${parent.y.toFixed(1)}`;
  }

  function isFilteredOut(n: AstrolabeNode): boolean {
    if (filterMode === "all" || n.isRoot) return false;
    if (filterMode === "canon") return n.kind !== "canon" && n.kind !== "internal";
    if (filterMode === "stub") return n.kind !== "stub";
    if (filterMode === "promoted") return !n.promoted && !n.hasPromotedAncestor;
    return false;
  }

  function selectLeaf(node: AstrolabeNode): void {
    if (node.level === 0) {
      selectedLeafId = node.id;
    }
  }

  function toggleTamper(): void {
    if (tamperedLeafId === activeLeaf.id) {
      tamperedLeafId = null;
    } else {
      tamperedLeafId = activeLeaf.id;
    }
  }

  function toggleMotion(): void {
    motionPaused = !motionPaused;
  }

  onMount(() => {
    let alive = true;
    (async () => {
      try {
        const data = (await gateway.conclave.merkleStatus()) as LiveMerkleStatus;
        if (!alive) return;
        liveMeta = data ?? {};
        if (typeof data?.merkle_root === "string" && data.merkle_root.length > 0) {
          provSource = "mock";
          statusDetail =
            "Preview mode · backend tree is in-memory/volatile (" +
            (data.total_leaves ?? 0) +
            " leaves) - not bound as committed root";
        } else {
          provSource = "mock";
          statusDetail = "Preview ring active · awaiting /v1/merkle/status";
        }
      } catch (e) {
        if (!alive) return;
        provSource = "error";
        statusDetail = e instanceof Error ? e.message : "gateway unreachable";
      }
    })();
    return () => {
      alive = false;
    };
  });
</script>

<section
  class="ma-shell hud-panel proof glass-2 edge-hl"
  class:motion-paused={motionPaused}
  class:tampered={!rootVerified}
  aria-label="Celestial Astrolabe Merkle Proof Ring"
>
  <span class="eh-t" aria-hidden="true"></span>
  <span class="eh-b" aria-hidden="true"></span>

  <header class="ma-head">
    <div class="ma-heading">
      <div class="ma-pill mono">
        <ProvChip source={provSource} title={statusDetail} />
        <span>MERKLE ASTROLABE · GET /v1/merkle/status</span>
      </div>
      <h2 class="hud-title font-display">RADIAL CONSTELLATION PROOF RING</h2>
      <p>Select any outer receipt star to trace its curved sibling proof path inward to the root core.</p>
    </div>

    <div class="ma-controls mono">
      <div class="ma-filters" role="group" aria-label="Filter constellation nodes">
        {#each ["all", "canon", "stub", "promoted"] as m}
          <button
            type="button"
            class="ma-chip"
            class:active={filterMode === m}
            onclick={() => (filterMode = m as FilterMode)}
          >
            {m.toUpperCase()}
          </button>
        {/each}
      </div>
      <button type="button" class="ma-chip tamper" class:active={tamperedLeafId === activeLeaf.id} onclick={toggleTamper}>
        {tamperedLeafId === activeLeaf.id ? "RESTORE LEAF" : "SIMULATE TAMPER"}
      </button>
      <button type="button" class="ma-chip" onclick={toggleMotion} aria-pressed={motionPaused}>
        {motionPaused ? "RESUME MOTION" : "PAUSE MOTION"}
      </button>
    </div>
  </header>

  <div class="ma-body">
    <!-- LEFT: CELESTIAL ASTROLABE STAGE -->
    <div class="ma-stage">
      <div class="ma-rail-top mono">
        <span>AZIMUTH {inspectNode.angleDeg.toFixed(1)}°</span>
        <span>RING {inspectNode.level}/{tree.levels - 1}</span>
        <span>ROOT {rootVerified ? "LOCKED" : "MISMATCH"}</span>
      </div>

      <svg viewBox="0 0 620 620" class="ma-svg" role="img" aria-label="Interactive radial Merkle tree constellation">
        <defs>
          <radialGradient id="ma-core-halo" cx="50%" cy="50%" r="50%">
            <stop offset="0" stop-color={rootVerified ? "rgb(var(--pal-00e5ff))" : "rgb(var(--pal-ef4444))"} stop-opacity="0.34" />
            <stop offset="0.55" stop-color={rootVerified ? "rgb(var(--pal-3df08a))" : "rgb(var(--pal-f59e0b))"} stop-opacity="0.08" />
            <stop offset="1" stop-color="rgb(var(--pal-000000))" stop-opacity="0" />
          </radialGradient>
          <filter id="ma-glow" x="-40%" y="-40%" width="180%" height="180%">
            <feGaussianBlur stdDeviation="3.2" result="blur" />
            <feMerge><feMergeNode in="blur" /><feMergeNode in="SourceGraphic" /></feMerge>
          </filter>
        </defs>

        <!-- Atmospheric center halo -->
        <circle cx={CX} cy={CY} r="170" fill="url(#ma-core-halo)" class="ma-core-halo" />

        <!-- Rotating outer degree bezel -->
        <g class="ma-bezel-orbit">
          <circle cx={CX} cy={CY} r="276" class="ma-ring outer-bezel" />
          {#each DEGREE_TICKS as deg}
            {@const inner = deg % 30 === 0 ? 264 : deg % 15 === 0 ? 269 : 272}
            {@const p1 = polar(deg, inner)}
            {@const p2 = polar(deg, 276)}
            <line x1={p1.x} y1={p1.y} x2={p2.x} y2={p2.y} class="ma-tick" class:major={deg % 30 === 0} />
          {/each}
          {#each CARDINAL_LABELS as lbl}
            {@const p = polar(lbl.deg, 294)}
            <text x={p.x} y={p.y + 3} text-anchor="middle" class="ma-deg-label">{lbl.text}</text>
          {/each}
        </g>

        <!-- Counter-rotating inner calibration reticle -->
        <g class="ma-reticle-counter">
          <circle cx={CX} cy={CY} r="94" class="ma-ring reticle" />
          <line x1={CX - 108} y1={CY} x2={CX - 82} y2={CY} class="ma-crosshair" />
          <line x1={CX + 82} y1={CY} x2={CX + 108} y2={CY} class="ma-crosshair" />
          <line x1={CX} y1={CY - 108} x2={CX} y2={CY - 82} class="ma-crosshair" />
          <line x1={CX} y1={CY + 82} x2={CX} y2={CY + 108} class="ma-crosshair" />
        </g>

        <!-- Concentric orbital proof rings -->
        {#each LEVEL_RADII.slice(0, tree.levels - 1) as r, idx}
          <circle cx={CX} cy={CY} r={r} class="ma-ring orbit" class:leaf-ring={idx === 0} />
        {/each}

        <!-- Curved sibling & proof-path edges -->
        <g class="ma-edges">
          {#each tree.nodes as n}
            {#if n.parentId && tree.byId[n.parentId]}
              {@const parent = tree.byId[n.parentId]}
              {@const key = n.id + "->" + parent.id}
              {@const inProof = proofSet.edgeKeys.has(key)}
              {@const isTamperEdge = !rootVerified && proofSet.pathIds.has(n.id)}
              <path
                d={edgePath(n, parent)}
                class="ma-edge"
                class:active={inProof}
                class:tamper={isTamperEdge}
                class:dimmed={isFilteredOut(n) && !inProof}
              />
              {#if inProof}
                <path
                  d={edgePath(n, parent)}
                  class="ma-edge-pulse"
                  class:tamper={isTamperEdge}
                  filter="url(#ma-glow)"
                />
              {/if}
            {/if}
          {/each}
        </g>

        <!-- Constellation star nodes -->
        <g class="ma-nodes">
          {#each tree.nodes as n}
            {@const inPath = proofSet.pathIds.has(n.id)}
            {@const isSib = proofSet.siblingIds.has(n.id)}
            {@const isSelected = n.id === activeLeaf.id}
            {@const isTampered = n.id === tamperedLeafId}
            {@const muted = isFilteredOut(n) && !inPath && !isSib}
            <g
              transform={`translate(${n.x.toFixed(1)} ${n.y.toFixed(1)})`}
              class="ma-node"
              class:clickable={n.level === 0}
              class:muted
              role={n.level === 0 ? "button" : undefined}
              tabindex={n.level === 0 ? 0 : undefined}
              aria-label={n.level === 0 ? "Select leaf " + (n.receiptId || n.id) : undefined}
              onclick={() => selectLeaf(n)}
              onkeydown={(e) => {
                if (n.level === 0 && (e.key === "Enter" || e.key === " ")) {
                  e.preventDefault();
                  selectLeaf(n);
                }
              }}
              onmouseenter={() => (hoveredNode = n)}
              onmouseleave={() => (hoveredNode = null)}
            >
              {#if n.isRoot}
                <circle r="24" class="ma-root-ring" class:tamper={!rootVerified} />
                <polygon
                  points="0,-16 14,-8 14,8 0,16 -14,8 -14,-8"
                  class="ma-root-core"
                  class:tamper={!rootVerified}
                  filter="url(#ma-glow)"
                />
                <circle r="4.5" class="ma-root-dot" />
              {:else if n.level === 0}
                {#if isSelected || isTampered}
                  <circle r="13" class="ma-star-halo" class:tamper={isTampered} />
                {/if}
                <circle
                  r={isSelected ? 7 : isSib ? 6 : 5}
                  class="ma-star"
                  class:canon={n.kind === "canon"}
                  class:stub={n.kind === "stub"}
                  class:active={inPath}
                  class:sibling={isSib}
                  class:tamper={isTampered}
                  filter={inPath || isSelected ? "url(#ma-glow)" : undefined}
                />
                {#if isSelected || n.index % 2 === 0}
                  <text y="19" text-anchor="middle" class="ma-star-label" class:active={isSelected}>
                    {n.receiptId?.replace("rcpt-", "")}
                  </text>
                {/if}
              {:else}
                <polygon
                  points="0,-6 6,0 0,6 -6,0"
                  class="ma-junction"
                  class:promoted={n.promoted}
                  class:active={inPath}
                  class:sibling={isSib}
                  class:tamper={!rootVerified && inPath}
                  filter={inPath ? "url(#ma-glow)" : undefined}
                />
              {/if}
            </g>
          {/each}
        </g>
      </svg>

      <div class="ma-rail-bot mono">
        <span><i class="dot canon"></i>CANON LEAF</span>
        <span><i class="dot stub"></i>STUB LEAF</span>
        <span><i class="dot promo"></i>PROMOTED</span>
        <span><i class="dot proof"></i>PROOF PATH</span>
        <span><i class="dot tamper"></i>TAMPERED</span>
      </div>
    </div>

    <!-- RIGHT: TELEMETRY & PROOF LADDER -->
    <aside class="ma-inspector">
      <div class="ma-card mono">
        <div class="ma-card-kicker">
          <span>INSPECTED NODE</span>
          <span class:text-intel={rootVerified} class:text-red={!rootVerified}>
            {inspectNode.isRoot ? "MERKLE ROOT" : inspectNode.level === 0 ? inspectNode.kind.toUpperCase() + " LEAF" : inspectNode.promoted ? "PROMOTED NODE" : "INTERNAL HASH"}
          </span>
        </div>
        <div class="ma-card-id font-display">{inspectNode.receiptId || inspectNode.id}</div>
        <div class="ma-hash-box">{shortHex(inspectNode.hex, 12)}</div>
        <div class="ma-kv-grid">
          <div><span>ROOT HEX</span><strong>{shortHex(tree.root.hex, 8)}</strong></div>
          <div><span>TOTAL LEAVES</span><strong>{liveMeta.total_leaves ?? "PENDING API"}</strong></div>
          <div><span>SIGNER KEY</span><strong>{liveMeta.signer_public_key ? shortHex(liveMeta.signer_public_key, 6) : "PENDING API"}</strong></div>
          <div><span>PROOF STATE</span><strong class:text-intel={rootVerified} class:text-red={!rootVerified}>{rootVerified ? "VERIFIED" : "MISMATCH"}</strong></div>
        </div>
      </div>

      <div class="ma-ladder">
        <div class="ma-card-kicker mono">
          <span>INCLUSION LADDER · {activeLeaf.receiptId}</span>
          <span>{ladderSteps.length} STEPS</span>
        </div>
        <ol class="ma-steps mono">
          {#each ladderSteps as step}
            <li class="ma-step" class:mismatch={!step.match}>
              <div class="ma-step-top">
                <span class="ma-op">{step.op} · R{step.level}</span>
                <span class:text-intel={step.match} class:text-red={!step.match}>
                  {step.match ? "MATCH" : "MISMATCH"}
                </span>
              </div>
              <div class="ma-step-hex">{shortHex(step.computedHex, 10)}</div>
              <div class="ma-step-note">{step.siblingNote} · {step.tag}</div>
            </li>
          {/each}
        </ol>
      </div>

      <div class="ma-note mono">
        {provSource === "live"
          ? "Root hash synced from /v1/merkle/status. Per-leaf proof ladder awaits /v1/merkle/proof/{receipt_id}."
          : statusDetail + ". Preview ring renders deterministic local geometry until backend endpoints land."}
      </div>
    </aside>
  </div>
</section>

<style>
  .ma-shell {
    position: relative;
    overflow: hidden;
    padding: 1.2rem 1.3rem;
    display: flex;
    flex-direction: column;
    gap: 1rem;
    font-variant-numeric: tabular-nums;
  }

  .ma-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: flex-start;
    gap: 0.85rem;
  }

  .ma-heading {
    display: flex;
    flex-direction: column;
    gap: 0.25rem;
    min-width: 0;
  }

  .ma-heading p {
    margin: 0;
    color: var(--ink-dim);
    font-size: 0.78rem;
    line-height: 1.45;
  }

  .ma-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.48rem;
    font-size: 0.66rem;
    letter-spacing: 0.08em;
    color: var(--proof);
  }

  .ma-controls {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.4rem;
  }

  .ma-filters {
    display: inline-flex;
    flex-wrap: wrap;
    gap: 0.28rem;
  }

  .ma-chip {
    min-height: 30px;
    padding: 0.28rem 0.56rem;
    border-radius: 5px;
    border: 1px solid rgb(var(--pal-223048));
    background: rgb(var(--pal-05070c) / 0.72);
    color: var(--ink-dim);
    font-size: 0.58rem;
    letter-spacing: 0.08em;
    cursor: pointer;
    transition: border-color 160ms ease, color 160ms ease, background 160ms ease;
  }

  .ma-chip:hover {
    color: var(--ink);
    border-color: rgb(var(--pal-4aeff7) / 0.58);
  }

  .ma-chip.active {
    color: var(--proof);
    border-color: rgb(var(--pal-00e5ff) / 0.75);
    background: rgb(var(--pal-00e5ff) / 0.12);
  }

  .ma-chip.tamper.active {
    color: rgb(var(--pal-ef4444));
    border-color: rgb(var(--pal-ef4444) / 0.8);
    background: rgb(var(--pal-ef4444) / 0.12);
  }

  .ma-body {
    display: grid;
    grid-template-columns: minmax(0, 1.3fr) minmax(300px, 0.82fr);
    gap: 1rem;
    align-items: stretch;
  }

  .ma-stage {
    display: flex;
    flex-direction: column;
    border: 1px solid rgb(var(--pal-223048));
    border-radius: 10px;
    background: radial-gradient(circle at center, rgb(var(--pal-080e16) / 0.92), rgb(var(--pal-020406) / 0.98));
    overflow: hidden;
  }

  .ma-rail-top,
  .ma-rail-bot {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 0.5rem 0.9rem;
    padding: 0.48rem 0.78rem;
    font-size: 0.56rem;
    letter-spacing: 0.08em;
    color: var(--ink-faint);
  }

  .ma-rail-top {
    border-bottom: 1px solid rgb(var(--pal-223048));
  }

  .ma-rail-bot {
    border-top: 1px solid rgb(var(--pal-223048));
    justify-content: flex-start;
  }

  .ma-rail-bot span {
    display: inline-flex;
    align-items: center;
    gap: 0.34rem;
  }

  .dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    display: inline-block;
  }
  .dot.canon { background: rgb(var(--pal-00e5ff)); }
  .dot.stub { background: rgb(var(--pal-94a3b8)); }
  .dot.promo { background: rgb(var(--pal-f59e0b)); }
  .dot.proof { background: rgb(var(--pal-3df08a)); }
  .dot.tamper { background: rgb(var(--pal-ef4444)); }

  .ma-svg {
    width: 100%;
    max-width: 600px;
    height: auto;
    display: block;
    margin: 0 auto;
    padding: 0.4rem;
  }

  .ma-core-halo {
    transform-origin: 310px 310px;
    animation: ma-core-breathe 4.4s ease-in-out infinite;
    pointer-events: none;
  }

  .ma-bezel-orbit {
    transform-origin: 310px 310px;
    animation: ma-astrolabe-orbit 96s linear infinite;
  }

  .ma-reticle-counter {
    transform-origin: 310px 310px;
    animation: ma-astrolabe-counter 64s linear infinite;
  }

  .ma-ring {
    fill: none;
  }
  .ma-ring.outer-bezel {
    stroke: rgb(var(--pal-4aeff7) / 0.2);
    stroke-width: 1;
    stroke-dasharray: 4 6;
  }
  .ma-ring.reticle {
    stroke: rgb(var(--pal-f59e0b) / 0.25);
    stroke-width: 1;
    stroke-dasharray: 2 5;
  }
  .ma-ring.orbit {
    stroke: rgb(var(--pal-223048) / 0.9);
    stroke-width: 1;
  }
  .ma-ring.leaf-ring {
    stroke: rgb(var(--pal-00e5ff) / 0.28);
    stroke-dasharray: 3 4;
  }

  .ma-tick {
    stroke: rgb(var(--pal-94a3b8) / 0.28);
    stroke-width: 0.9;
  }
  .ma-tick.major {
    stroke: rgb(var(--pal-4aeff7) / 0.65);
    stroke-width: 1.4;
  }
  .ma-crosshair {
    stroke: rgb(var(--pal-f59e0b) / 0.42);
    stroke-width: 1;
  }
  .ma-deg-label {
    fill: rgb(var(--pal-94a3b8) / 0.65);
    font-family: monospace;
    font-size: 8.5px;
    letter-spacing: 0.08em;
  }

  .ma-edge {
    fill: none;
    stroke: rgb(var(--pal-3a4a62) / 0.52);
    stroke-width: 1.1;
    transition: opacity 220ms ease, stroke 220ms ease;
  }
  .ma-edge.dimmed { opacity: 0.14; }
  .ma-edge.active {
    stroke: rgb(var(--pal-3df08a) / 0.6);
    stroke-width: 1.8;
  }
  .ma-edge.tamper {
    stroke: rgb(var(--pal-ef4444) / 0.72);
  }

  .ma-edge-pulse {
    fill: none;
    stroke: rgb(var(--pal-3df08a));
    stroke-width: 2.2;
    stroke-linecap: round;
    stroke-dasharray: 10 14;
    animation: ma-proof-pulse 2.2s linear infinite;
    pointer-events: none;
  }
  .ma-edge-pulse.tamper {
    stroke: rgb(var(--pal-ef4444));
  }

  .ma-node {
    transition: opacity 200ms ease;
  }
  .ma-node.clickable {
    cursor: pointer;
    outline: none;
  }
  .ma-node.muted { opacity: 0.2; }

  .ma-root-ring {
    fill: none;
    stroke: rgb(var(--pal-00e5ff) / 0.55);
    stroke-width: 1.2;
    stroke-dasharray: 4 3;
  }
  .ma-root-ring.tamper {
    stroke: rgb(var(--pal-ef4444) / 0.8);
  }
  .ma-root-core {
    fill: rgb(var(--pal-05070c) / 0.92);
    stroke: rgb(var(--pal-00e5ff));
    stroke-width: 2;
  }
  .ma-root-core.tamper {
    stroke: rgb(var(--pal-ef4444));
  }
  .ma-root-dot {
    fill: rgb(var(--pal-ffffff));
  }

  .ma-star-halo {
    fill: rgb(var(--pal-3df08a) / 0.16);
    stroke: rgb(var(--pal-3df08a) / 0.7);
    stroke-width: 1;
  }
  .ma-star-halo.tamper {
    fill: rgb(var(--pal-ef4444) / 0.2);
    stroke: rgb(var(--pal-ef4444));
  }
  .ma-star.canon {
    fill: rgb(var(--pal-00e5ff));
    stroke: rgb(var(--pal-05070c));
    stroke-width: 1.4;
  }
  .ma-star.stub {
    fill: rgb(var(--pal-94a3b8));
    stroke: rgb(var(--pal-05070c));
    stroke-width: 1.4;
  }
  .ma-star.sibling {
    fill: rgb(var(--pal-4aeff7));
    stroke: rgb(var(--pal-3df08a));
    stroke-width: 1.6;
  }
  .ma-star.active {
    fill: rgb(var(--pal-3df08a));
  }
  .ma-star.tamper {
    fill: rgb(var(--pal-ef4444));
  }

  .ma-star-label {
    fill: rgb(var(--pal-94a3b8));
    font-family: monospace;
    font-size: 8px;
  }
  .ma-star-label.active {
    fill: rgb(var(--pal-3df08a));
    font-weight: 700;
  }

  .ma-junction {
    fill: rgb(var(--pal-080e16));
    stroke: rgb(var(--pal-4aeff7) / 0.65);
    stroke-width: 1.3;
  }
  .ma-junction.promoted {
    stroke: rgb(var(--pal-f59e0b));
    fill: rgb(var(--pal-f59e0b) / 0.25);
  }
  .ma-junction.sibling {
    stroke: rgb(var(--pal-4aeff7));
  }
  .ma-junction.active {
    fill: rgb(var(--pal-3df08a) / 0.35);
    stroke: rgb(var(--pal-3df08a));
  }
  .ma-junction.tamper {
    fill: rgb(var(--pal-ef4444) / 0.35);
    stroke: rgb(var(--pal-ef4444));
  }

  .ma-inspector {
    display: flex;
    flex-direction: column;
    gap: 0.78rem;
    min-width: 0;
  }

  .ma-card,
  .ma-ladder {
    border: 1px solid rgb(var(--pal-223048));
    border-radius: 8px;
    background: rgb(var(--pal-05070c) / 0.72);
    padding: 0.85rem 0.95rem;
    display: flex;
    flex-direction: column;
    gap: 0.55rem;
  }

  .ma-card-kicker {
    display: flex;
    justify-content: space-between;
    gap: 0.5rem;
    font-size: 0.58rem;
    letter-spacing: 0.09em;
    color: var(--ink-faint);
  }

  .ma-card-id {
    font-size: 1.15rem;
    font-weight: 800;
    color: var(--ink);
  }

  .ma-hash-box {
    padding: 0.42rem 0.56rem;
    border: 1px solid rgb(var(--pal-223048));
    border-radius: 5px;
    background: rgb(var(--pal-020406) / 0.9);
    color: var(--proof);
    font-size: 0.66rem;
    overflow-wrap: anywhere;
  }

  .ma-kv-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 0.45rem;
  }
  .ma-kv-grid div {
    display: flex;
    flex-direction: column;
    gap: 0.14rem;
    padding-top: 0.35rem;
    border-top: 1px solid rgb(var(--pal-223048) / 0.75);
  }
  .ma-kv-grid span {
    font-size: 0.52rem;
    color: var(--ink-faint);
  }
  .ma-kv-grid strong {
    font-size: 0.64rem;
    color: var(--ink);
    overflow-wrap: anywhere;
  }

  .ma-ladder {
    flex: 1;
    min-height: 0;
  }

  .ma-steps {
    list-style: none;
    margin: 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: 0.45rem;
    max-height: 280px;
    overflow-y: auto;
  }

  .ma-step {
    padding: 0.48rem 0.6rem;
    border: 1px solid rgb(var(--pal-223048));
    border-left: 2px solid rgb(var(--pal-3df08a));
    border-radius: 5px;
    background: rgb(var(--pal-020406) / 0.72);
    display: flex;
    flex-direction: column;
    gap: 0.18rem;
  }
  .ma-step.mismatch {
    border-left-color: rgb(var(--pal-ef4444));
    background: rgb(var(--pal-ef4444) / 0.08);
  }

  .ma-step-top {
    display: flex;
    justify-content: space-between;
    font-size: 0.58rem;
    font-weight: 700;
  }
  .ma-op {
    color: var(--ink);
  }
  .ma-step-hex {
    font-size: 0.6rem;
    color: var(--proof);
  }
  .ma-step-note {
    font-size: 0.54rem;
    color: var(--ink-faint);
  }

  .ma-note {
    padding: 0.52rem 0.7rem;
    border: 1px dashed rgb(var(--pal-223048));
    border-radius: 6px;
    font-size: 0.58rem;
    line-height: 1.48;
    color: var(--ink-dim);
  }

  .text-red {
    color: rgb(var(--pal-ef4444));
  }

  .motion-paused *,
  .motion-paused *::before,
  .motion-paused *::after {
    animation-play-state: paused !important;
  }

  @keyframes ma-astrolabe-orbit {
    to { transform: rotate(360deg); }
  }
  @keyframes ma-astrolabe-counter {
    to { transform: rotate(-360deg); }
  }
  @keyframes ma-proof-pulse {
    to { stroke-dashoffset: -48; }
  }
  @keyframes ma-core-breathe {
    0%, 100% { transform: scale(0.92); opacity: 0.65; }
    50% { transform: scale(1.06); opacity: 1; }
  }

  @media (max-width: 1024px) {
    .ma-body {
      grid-template-columns: 1fr;
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .ma-shell *,
    .ma-shell *::before,
    .ma-shell *::after {
      animation: none !important;
      transition-duration: 0.01ms !important;
    }
  }
</style>
