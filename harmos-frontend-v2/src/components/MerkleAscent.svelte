<script lang="ts">
  import { onMount } from "svelte";
  import * as THREE from "three";

  type NodeKind = "canon" | "stub";
  type FilterMode = "all" | "canon" | "stub" | "promoted";

  interface Receipt {
    id: string;
    digestHex: string;
    kind: NodeKind;
  }

  interface TNode {
    id: number;
    level: number;
    index: number;
    hex: string;
    promoted: boolean;
    hasPromotedAncestor: boolean;
    isRoot: boolean;
    parentId: number | null;
    leftChildId: number | null;
    rightChildId: number | null;
    x: number;
    y: number;
    z: number;
    kind: NodeKind | "internal";
    receipt: Receipt | null;
  }

  interface PyramidTree {
    nodes: TNode[];
    rootId: number;
    levels: number;
    levelYs: number[];
    levelCounts: number[];
    bottomY: number;
    topY: number;
    baseHalfW: number;
    baseHalfD: number;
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

  interface Ladder {
    receiptId: string;
    leafIndex: number;
    leafKind: NodeKind;
    steps: LadderStep[];
    rootComputedHex: string;
    rootExpectedHex: string;
    rootMatch: boolean;
    complete: boolean;
  }

  interface PulseSegment {
    from: THREE.Vector3;
    to: THREE.Vector3;
    broken: boolean;
    isSibling: boolean;
  }

  const LEAF_COUNT = 300;
  const SEED = 0x5f3a91;
  const DOMAIN_LEAF = "harmos/merkle/leaf/v2-sha512\u0000";
  const DOMAIN_NODE = "harmos/merkle/node/v2-sha512\u0000";
  const DOMAIN_LEAF_DISP = "harmos/merkle/leaf/v2-sha512\u2400";
  const DOMAIN_NODE_DISP = "harmos/merkle/node/v2-sha512\u2400";
  const ENC = new TextEncoder();

  // Authentic HARMOS.AI SUITE A v3.0.0 Material Palette
  const COLORS = {
    canon: 0xab5df7,       // Sovereign Amethyst
    stub: 0x646266,        // Raw Tungsten Slate
    internal: 0x454152,    // Dark Anodized Titanium
    promoted: 0xd4a017,    // Burnished 24k Gold Bypass
    root: 0xf0e9ff,        // Alabaster Quartz Apex
    pathTarget: 0xab5df7,  // Amethyst Proof Filament
    pathLeaf: 0xf0e9ff,    // Alabaster Target Die
    siblingGold: 0xd4a017, // 24k Gold Witness Filament
    tamperRed: 0xff5d5d,   // Crimson Integrity Fault
    dimNode: 0x16141c,     // Recessed Obsidian Die
    edgeBase: 0x2a2536,    // Hairline Titanium Bus
    edgeDim: 0x110f17,
  };

  function mulberry32(seed: number): () => number {
    let a = seed >>> 0;
    return () => {
      a = (a + 0x6d2b79f5) >>> 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function hexToBytes(hex: string): Uint8Array {
    const out = new Uint8Array(hex.length / 2);
    for (let i = 0; i < out.length; i++) {
      out[i] = parseInt(hex.slice(i * 2, i * 2 + 2), 16);
    }
    return out;
  }

  function bytesToHex(b: Uint8Array): string {
    let s = "";
    for (const v of b) s += v.toString(16).padStart(2, "0");
    return s;
  }

  function truncHex(hex: string, front = 16, back = 8): string {
    if (!hex) return "\u2014";
    if (hex.length <= front + back + 2) return hex;
    return hex.slice(0, front) + "\u2026" + hex.slice(-back);
  }

  const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));

  async function sha512Hex(parts: Uint8Array[]): Promise<string> {
    const subtle = globalThis.crypto?.subtle;
    if (!subtle) throw new Error("no-webcrypto");
    let len = 0;
    for (const p of parts) len += p.length;
    const buf = new Uint8Array(len);
    let o = 0;
    for (const p of parts) {
      buf.set(p, o);
      o += p.length;
    }
    return bytesToHex(new Uint8Array(await subtle.digest("SHA-512", buf as BufferSource)));
  }

  function generateReceipts(count: number, seed: number): Receipt[] {
    const rnd = mulberry32(seed);
    const makeNibbles = (n: number) => {
      let s = "";
      for (let i = 0; i < n; i++) s += ((rnd() * 16) | 0).toString(16);
      return s;
    };
    const out: Receipt[] = [];
    for (let i = 0; i < count; i++) {
      out.push({
        id: "rcpt_" + makeNibbles(8),
        digestHex: makeNibbles(128),
        kind: rnd() > 0.13 ? "canon" : "stub",
      });
    }
    return out;
  }

  function createSiliconWaferTextures(): { albedoMap: THREE.CanvasTexture; roughMap: THREE.CanvasTexture } {
    const size = 1024;
    const albedoCanvas = document.createElement("canvas");
    albedoCanvas.width = size;
    albedoCanvas.height = size;
    const ctx = albedoCanvas.getContext("2d")!;

    const roughCanvas = document.createElement("canvas");
    roughCanvas.width = size;
    roughCanvas.height = size;
    const rCtx = roughCanvas.getContext("2d")!;

    ctx.fillStyle = "#050609";
    ctx.fillRect(0, 0, size, size);
    rCtx.fillStyle = "#888888";
    rCtx.fillRect(0, 0, size, size);

    const step = size / 16;
    ctx.strokeStyle = "rgba(171, 93, 247, 0.16)";
    ctx.lineWidth = 1;
    rCtx.strokeStyle = "#333333";
    rCtx.lineWidth = 2;

    for (let i = 0; i <= 16; i++) {
      const p = i * step;
      ctx.beginPath();
      ctx.moveTo(p, 0);
      ctx.lineTo(p, size);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(0, p);
      ctx.lineTo(size, p);
      ctx.stroke();

      rCtx.beginPath();
      rCtx.moveTo(p, 0);
      rCtx.lineTo(p, size);
      rCtx.stroke();
      rCtx.beginPath();
      rCtx.moveTo(0, p);
      rCtx.lineTo(size, p);
      rCtx.stroke();
    }

    ctx.strokeStyle = "rgba(212, 160, 23, 0.48)";
    ctx.lineWidth = 3;
    ctx.strokeRect(18, 18, size - 36, size - 36);
    ctx.strokeStyle = "rgba(212, 160, 23, 0.24)";
    ctx.lineWidth = 1.5;
    ctx.strokeRect(42, 42, size - 84, size - 84);

    const corners = [
      [30, 30],
      [size - 30, 30],
      [30, size - 30],
      [size - 30, size - 30],
    ];
    ctx.strokeStyle = "#d4a017";
    ctx.lineWidth = 1.5;
    for (const [cx, cy] of corners) {
      ctx.beginPath();
      ctx.moveTo(cx - 8, cy);
      ctx.lineTo(cx + 8, cy);
      ctx.moveTo(cx, cy - 8);
      ctx.lineTo(cx, cy + 8);
      ctx.stroke();
    }

    const albedoMap = new THREE.CanvasTexture(albedoCanvas);
    albedoMap.anisotropy = 8;
    const roughMap = new THREE.CanvasTexture(roughCanvas);
    roughMap.anisotropy = 8;
    return { albedoMap, roughMap };
  }

  function layout3DPyramidTier(
    count: number,
    level: number,
    totalLevels: number,
    y: number,
    baseHalfW: number,
    baseHalfD: number
  ): Array<{ x: number; y: number; z: number }> {
    if (count <= 1 || level === totalLevels - 1) {
      return [{ x: 0, y, z: 0 }];
    }
    const progress = level / (totalLevels - 1);
    const scale = Math.pow(1 - progress, 0.8);
    const tierHalfW = Math.max(12, baseHalfW * scale);
    const tierHalfD = Math.max(12, baseHalfD * scale);

    const aspect = baseHalfW / Math.max(1, baseHalfD);
    const cols = Math.max(1, Math.round(Math.sqrt(count * aspect)));
    const rows = Math.max(1, Math.ceil(count / cols));

    const pts: Array<{ x: number; y: number; z: number }> = [];
    for (let i = 0; i < count; i++) {
      const r = Math.floor(i / cols);
      const c = i % cols;
      const itemsInRow = r === rows - 1 ? count - r * cols : cols;
      const u = itemsInRow <= 1 ? 0 : (c / (itemsInRow - 1)) * 2 - 1;
      const v = rows <= 1 ? 0 : (r / (rows - 1)) * 2 - 1;
      pts.push({
        x: u * tierHalfW,
        y,
        z: v * tierHalfD,
      });
    }
    return pts;
  }

  async function buildPyramidTree(receipts: Receipt[]): Promise<PyramidTree> {
    const nodes: TNode[] = [];
    let levelIds: number[] = [];

    const bottomY = -106;
    const topY = 128;
    const baseHalfW = 160;
    const baseHalfD = 130;
    const totalLevels = Math.ceil(Math.log2(receipts.length)) + 1;
    const levelSpacingY = (topY - bottomY) / (totalLevels - 1);

    const baseCoords = layout3DPyramidTier(receipts.length, 0, totalLevels, bottomY, baseHalfW, baseHalfD);

    for (let i = 0; i < receipts.length; i++) {
      const r = receipts[i];
      const hex = await sha512Hex([ENC.encode(DOMAIN_LEAF), hexToBytes(r.digestHex)]);
      const pt = baseCoords[i];
      nodes.push({
        id: nodes.length,
        level: 0,
        index: i,
        hex,
        promoted: false,
        hasPromotedAncestor: false,
        isRoot: false,
        parentId: null,
        leftChildId: null,
        rightChildId: null,
        x: pt.x,
        y: pt.y,
        z: pt.z,
        kind: r.kind,
        receipt: r,
      });
      levelIds.push(nodes.length - 1);
    }

    let lvl = 1;
    while (levelIds.length > 1) {
      const nextCount = Math.ceil(levelIds.length / 2);
      const stageY = bottomY + lvl * levelSpacingY;
      const tierCoords = layout3DPyramidTier(nextCount, lvl, totalLevels, stageY, baseHalfW, baseHalfD);

      const nextIds: number[] = [];
      for (let i = 0; i < levelIds.length; i += 2) {
        const lid = levelIds[i];
        const rid = i + 1 < levelIds.length ? levelIds[i + 1] : null;
        const left = nodes[lid];

        let hex: string;
        let promoted = false;
        if (rid !== null) {
          const right = nodes[rid];
          hex = await sha512Hex([ENC.encode(DOMAIN_NODE), hexToBytes(left.hex), hexToBytes(right.hex)]);
        } else {
          hex = left.hex;
          promoted = true;
        }

        const pt = tierCoords[nextIds.length];
        const nid = nodes.length;
        nodes.push({
          id: nid,
          level: lvl,
          index: nextIds.length,
          hex,
          promoted,
          hasPromotedAncestor: false,
          isRoot: false,
          parentId: null,
          leftChildId: lid,
          rightChildId: rid,
          x: pt.x,
          y: pt.y,
          z: pt.z,
          kind: "internal",
          receipt: null,
        });

        nodes[lid].parentId = nid;
        if (rid !== null) nodes[rid].parentId = nid;
        nextIds.push(nid);
      }

      levelIds = nextIds;
      lvl++;
    }

    const rootId = levelIds[0];
    nodes[rootId].isRoot = true;
    nodes[rootId].x = 0;
    nodes[rootId].z = 0;

    for (const n of nodes) {
      if (n.level !== 0) continue;
      let cur = n;
      while (cur.parentId !== null) {
        const p = nodes[cur.parentId];
        if (p.promoted) {
          n.hasPromotedAncestor = true;
          break;
        }
        cur = p;
      }
    }

    const levelYs = Array.from({ length: totalLevels }, (_, l) => bottomY + l * levelSpacingY);
    const levelCounts = Array.from({ length: totalLevels }, (_, l) => nodes.filter((n) => n.level === l).length);

    return {
      nodes,
      rootId,
      levels: totalLevels,
      levelYs,
      levelCounts,
      bottomY,
      topY,
      baseHalfW,
      baseHalfD,
    };
  }

  let container = $state<HTMLDivElement | null>(null);
  let fatalError = $state("");
  let stats = $state({ canon: 0, stub: 0, promoted: 0, leaves: 0, levels: 0, recomputed: false, webcrypto: true });
  let tree = $state.raw<PyramidTree | null>(null);

  let ladder = $state<Ladder | null>(null);
  let ladderBusy = $state(false);
  let selectedLeafId = $state<number | null>(null);
  let tamperedLeaf = $state(false);
  let scrubberMaxLevel = $state(9);
  let filterMode = $state<FilterMode>("all");
  let searchQuery = $state("");
  let showSpecStrip = $state(false);

  let census = $state<{ hex: string; canon: number; stub: number; isRoot: boolean; level: number } | null>(null);
  let hoverInfo = $state<{ x: number; y: number; lines: string[] } | null>(null);
  let activeRailSet = $state<Set<number>>(new Set());
  let autoOrbit = $state(true);
  let camTelemetry = $state("AZ 036\u00b0 \u00b7 EL 26\u00b0 \u00b7 100%");
  let toastMsg = $state("");

  let rootLabelEl = $state<HTMLDivElement | null>(null);
  let railEls = $state<HTMLDivElement[]>([]);

  let renderer: THREE.WebGLRenderer | null = null;
  const onContextMenu = (e: Event): void => e.preventDefault();
  let scene: THREE.Scene | null = null;
  let camera: THREE.PerspectiveCamera | null = null;
  let resizeObserver: ResizeObserver | null = null;
  let raf = 0;

  let meshCanon: THREE.InstancedMesh | null = null;
  let meshStub: THREE.InstancedMesh | null = null;
  let meshInternal: THREE.InstancedMesh | null = null;
  let rootPrismMesh: THREE.Mesh | null = null;
  let rootPrismMat: THREE.MeshStandardMaterial | null = null;
  let gimbalGold: THREE.Mesh | null = null;
  let gimbalAmethyst: THREE.Mesh | null = null;
  let edgeColorAttr: THREE.BufferAttribute | null = null;
  let conduitGroup: THREE.Group | null = null;
  let floorReticle: THREE.Mesh | null = null;
  let verticalLaserLine: THREE.Line | null = null;
  let streakPool: THREE.Mesh[] = [];

  let canonNodesList: TNode[] = [];
  let stubNodesList: TNode[] = [];
  let internalNodesList: TNode[] = [];
  let ambientPulseEdges: PulseSegment[] = [];
  let activePulseEdges: PulseSegment[] = [];

  const locByNodeId = new Map<number, { mesh: THREE.InstancedMesh; idx: number }>();
  const baseColorByNodeId = new Map<number, number>();
  const edgeIndexByChild = new Map<number, number>();

  let activeMode: "idle" | "hover" | "ladder" | "census" = "idle";
  let hoveredNodeId: number | null = null;
  let plinthTopY = -110.8;

  const orbitState = {
    theta: 0.62,
    phi: 1.12,
    radius: 420,
    target: new THREE.Vector3(0, 8, 0),
    targetTheta: 0.62,
    targetPhi: 1.12,
    targetRadius: 420,
    targetLook: new THREE.Vector3(0, 8, 0),
    isDragging: false,
    isPanning: false,
    moved: false,
    lastX: 0,
    lastY: 0,
    pinchDist: 0,
  };

  function showToast(msg: string) {
    toastMsg = msg;
    setTimeout(() => {
      if (toastMsg === msg) toastMsg = "";
    }, 1800);
  }

  function copyText(text: string, label = "HASH COPIED TO CLIPBOARD") {
    if (navigator.clipboard?.writeText) {
      navigator.clipboard.writeText(text).then(
        () => showToast(label),
        () => showToast("COPY UNAVAILABLE")
      );
      return;
    }
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    try {
      document.execCommand("copy");
      showToast(label);
    } catch {
      showToast("COPY UNAVAILABLE");
    }
    document.body.removeChild(ta);
  }

  function setCameraPreset(preset: "iso" | "side" | "top" | "apex") {
    if (preset === "iso") {
      orbitState.targetTheta = 0.62;
      orbitState.targetPhi = 1.12;
      orbitState.targetRadius = 420;
      orbitState.targetLook.set(0, 8, 0);
    } else if (preset === "side") {
      orbitState.targetTheta = 0.0;
      orbitState.targetPhi = 1.46;
      orbitState.targetRadius = 405;
      orbitState.targetLook.set(0, 10, 0);
    } else if (preset === "top") {
      orbitState.targetTheta = 0.0;
      orbitState.targetPhi = 0.18;
      orbitState.targetRadius = 445;
      orbitState.targetLook.set(0, 0, 0);
    } else if (preset === "apex") {
      orbitState.targetTheta = 0.78;
      orbitState.targetPhi = 1.14;
      orbitState.targetRadius = 195;
      orbitState.targetLook.set(0, 86, 0);
    }
  }

  function clearConduits() {
    if (!conduitGroup) return;
    while (conduitGroup.children.length > 0) {
      const c = conduitGroup.children[0] as THREE.Mesh;
      c.geometry?.dispose?.();
      (c.material as THREE.Material)?.dispose?.();
      conduitGroup.remove(c);
    }
  }

  function addOpticalFilament(from: THREE.Vector3, to: THREE.Vector3, radius: number, colorHex: number, opacity = 0.92) {
    if (!conduitGroup) return;
    const dir = new THREE.Vector3().subVectors(to, from);
    const len = dir.length();
    if (len < 0.001) return;
    const geo = new THREE.CylinderGeometry(radius, radius, len, 6, 1, false);
    const mat = new THREE.MeshBasicMaterial({
      color: colorHex,
      transparent: true,
      opacity,
    });
    const cyl = new THREE.Mesh(geo, mat);
    cyl.position.copy(from).addScaledVector(dir, 0.5);
    cyl.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.normalize());
    conduitGroup.add(cyl);
  }

  function setSpatialBeacon(node: TNode | null, colorHex = COLORS.siblingGold) {
    if (!floorReticle || !verticalLaserLine) return;
    if (!node) {
      floorReticle.visible = false;
      verticalLaserLine.visible = false;
      return;
    }
    floorReticle.position.set(node.x, plinthTopY, node.z);
    (floorReticle.material as THREE.MeshBasicMaterial).color.setHex(colorHex);
    floorReticle.visible = true;

    const posAttr = verticalLaserLine.geometry.getAttribute("position") as THREE.BufferAttribute;
    posAttr.setXYZ(0, node.x, plinthTopY, node.z);
    posAttr.setXYZ(1, node.x, node.y, node.z);
    posAttr.needsUpdate = true;
    (verticalLaserLine.material as THREE.LineBasicMaterial).color.setHex(colorHex);
    verticalLaserLine.visible = true;
  }

  function flushInstanceColors() {
    if (meshCanon?.instanceColor) meshCanon.instanceColor.needsUpdate = true;
    if (meshStub?.instanceColor) meshStub.instanceColor.needsUpdate = true;
    if (meshInternal?.instanceColor) meshInternal.instanceColor.needsUpdate = true;
  }

  function setNodeColor(nid: number, hexColor: number) {
    if (tree && nid === tree.rootId && rootPrismMat) {
      rootPrismMat.color.setHex(hexColor);
      return;
    }
    const loc = locByNodeId.get(nid);
    if (!loc) return;
    loc.mesh.setColorAt(loc.idx, new THREE.Color(hexColor));
  }

  function applyFilterView(mode: FilterMode) {
    filterMode = mode;
    if (!tree) return;
    if (activeMode === "ladder" || activeMode === "census") return;

    clearConduits();
    setSpatialBeacon(null);
    activeRailSet = new Set();

    if (mode === "all") {
      for (const [nid, loc] of locByNodeId.entries()) {
        const baseHex = baseColorByNodeId.get(nid) ?? COLORS.internal;
        loc.mesh.setColorAt(loc.idx, new THREE.Color(baseHex));
      }
      flushInstanceColors();
      if (rootPrismMat) rootPrismMat.color.setHex(COLORS.root);

      if (edgeColorAttr) {
        const arr = edgeColorAttr.array as Float32Array;
        const cBase = new THREE.Color(COLORS.edgeBase);
        for (let i = 0; i < arr.length; i += 6) {
          arr[i] = cBase.r;
          arr[i + 1] = cBase.g;
          arr[i + 2] = cBase.b;
          arr[i + 3] = cBase.r;
          arr[i + 4] = cBase.g;
          arr[i + 5] = cBase.b;
        }
        edgeColorAttr.needsUpdate = true;
      }
      activePulseEdges = ambientPulseEdges.slice();
      return;
    }

    const cDim = new THREE.Color(COLORS.dimNode);
    for (const [nid, loc] of locByNodeId.entries()) {
      const node = tree.nodes[nid];
      let keep = false;
      if (mode === "canon") keep = node.level === 0 && node.kind === "canon";
      else if (mode === "stub") keep = node.level === 0 && node.kind === "stub";
      else if (mode === "promoted") keep = node.promoted || node.hasPromotedAncestor;

      if (keep) {
        const col = mode === "promoted" && node.level === 0 ? COLORS.siblingGold : (baseColorByNodeId.get(nid) ?? COLORS.canon);
        loc.mesh.setColorAt(loc.idx, new THREE.Color(col));
      } else {
        loc.mesh.setColorAt(loc.idx, cDim);
      }
    }
    flushInstanceColors();
    if (rootPrismMat) rootPrismMat.color.setHex(mode === "promoted" ? COLORS.root : COLORS.dimNode);

    if (edgeColorAttr) {
      const arr = edgeColorAttr.array as Float32Array;
      const cEdgeDim = new THREE.Color(COLORS.edgeDim);
      const cEdgeGold = new THREE.Color(COLORS.siblingGold);
      for (const [childId, segIdx] of edgeIndexByChild.entries()) {
        const child = tree.nodes[childId];
        const parent = child.parentId !== null ? tree.nodes[child.parentId] : null;
        const isPromEdge = mode === "promoted" && Boolean(parent?.promoted);
        const col = isPromEdge ? cEdgeGold : cEdgeDim;
        const o = segIdx * 6;
        arr[o] = col.r;
        arr[o + 1] = col.g;
        arr[o + 2] = col.b;
        arr[o + 3] = col.r;
        arr[o + 4] = col.g;
        arr[o + 5] = col.b;
      }
      edgeColorAttr.needsUpdate = true;
    }
  }

  function restoreBaseColors() {
    applyFilterView(filterMode);
  }

  function paintChain(leafId: number, maxLevelLimit: number, isBroken: boolean, brokenFromLevel: number) {
    if (!tree) return;
    clearConduits();

    const cDimNode = new THREE.Color(COLORS.dimNode);
    for (const [, loc] of locByNodeId.entries()) {
      loc.mesh.setColorAt(loc.idx, cDimNode);
    }

    const pathChildren = new Set<number>();
    const siblingChildren = new Set<number>();
    const brokenChildren = new Set<number>();
    const newPulses: PulseSegment[] = [];

    let cur = tree.nodes[leafId];
    const beaconCol = isBroken ? COLORS.tamperRed : COLORS.siblingGold;
    setNodeColor(cur.id, isBroken ? COLORS.tamperRed : COLORS.pathLeaf);
    setSpatialBeacon(cur, beaconCol);

    const activeLevels = new Set<number>([0]);

    while (cur.parentId !== null) {
      const parent = tree.nodes[cur.parentId];
      if (parent.level > maxLevelLimit) break;

      activeLevels.add(parent.level);
      const stepBroken = isBroken && parent.level >= brokenFromLevel;

      const fromVec = new THREE.Vector3(cur.x, cur.y, cur.z);
      const toVec = new THREE.Vector3(parent.x, parent.y, parent.z);

      if (stepBroken) {
        brokenChildren.add(cur.id);
        setNodeColor(parent.id, COLORS.tamperRed);
        addOpticalFilament(fromVec, toVec, 0.38, COLORS.tamperRed, 0.95);
      } else {
        pathChildren.add(cur.id);
        setNodeColor(parent.id, parent.isRoot ? COLORS.root : COLORS.pathTarget);
        addOpticalFilament(fromVec, toVec, 0.36, COLORS.pathTarget, 0.95);
      }

      newPulses.push({
        from: fromVec,
        to: toVec,
        broken: stepBroken,
        isSibling: false,
      });

      if (!parent.promoted) {
        const sibId = parent.leftChildId === cur.id ? parent.rightChildId : parent.leftChildId;
        if (sibId !== null) {
          siblingChildren.add(sibId);
          setNodeColor(sibId, COLORS.siblingGold);
          const sibNode = tree.nodes[sibId];
          const sibFrom = new THREE.Vector3(sibNode.x, sibNode.y, sibNode.z);
          addOpticalFilament(sibFrom, toVec, 0.28, COLORS.siblingGold, 0.88);
          newPulses.push({
            from: sibFrom,
            to: toVec,
            broken: false,
            isSibling: true,
          });
        }
      }

      cur = parent;
    }

    flushInstanceColors();

    if (edgeColorAttr) {
      const arr = edgeColorAttr.array as Float32Array;
      const cPath = new THREE.Color(COLORS.pathTarget);
      const cSib = new THREE.Color(COLORS.siblingGold);
      const cBad = new THREE.Color(COLORS.tamperRed);
      const cDim = new THREE.Color(COLORS.edgeDim);

      for (const [childId, segIdx] of edgeIndexByChild.entries()) {
        const col = brokenChildren.has(childId)
          ? cBad
          : pathChildren.has(childId)
            ? cPath
            : siblingChildren.has(childId)
              ? cSib
              : cDim;
        const o = segIdx * 6;
        arr[o] = col.r;
        arr[o + 1] = col.g;
        arr[o + 2] = col.b;
        arr[o + 3] = col.r;
        arr[o + 4] = col.g;
        arr[o + 5] = col.b;
      }
      edgeColorAttr.needsUpdate = true;
    }

    activeRailSet = activeLevels;
    activePulseEdges = newPulses;
  }

  async function openProofLadder(leafId: number, forceTamper = false, levelLimit?: number) {
    if (!tree) return;
    const leaf = tree.nodes[leafId];
    if (!leaf || !leaf.receipt) return;

    const leafKind: NodeKind = leaf.receipt.kind;
    const effectiveMax = levelLimit ?? tree.levels - 1;

    activeMode = "ladder";
    selectedLeafId = leafId;
    tamperedLeaf = forceTamper;
    scrubberMaxLevel = effectiveMax;
    census = null;
    ladderBusy = true;

    try {
      let activeDigestHex = leaf.receipt.digestHex;
      if (forceTamper) {
        const firstNibble = parseInt(activeDigestHex[0], 16);
        const flipped = ((firstNibble ^ 0xf) & 0xf).toString(16);
        activeDigestHex = flipped + activeDigestHex.slice(1);
      }

      const steps: LadderStep[] = [];
      const recomputedLeafHex = await sha512Hex([ENC.encode(DOMAIN_LEAF), hexToBytes(activeDigestHex)]);
      const leafMatch = recomputedLeafHex === leaf.hex;
      steps.push({
        op: "LEAF",
        level: 0,
        siblingNote: leafKind.toUpperCase(),
        tag: DOMAIN_LEAF_DISP,
        inputs: [activeDigestHex],
        computedHex: recomputedLeafHex,
        expectedHex: leaf.hex,
        match: leafMatch,
      });

      let runningHex = recomputedLeafHex;
      let firstBrokenLevel = leafMatch ? Infinity : 0;
      let cur = leaf;

      while (cur.parentId !== null) {
        const parent = tree.nodes[cur.parentId];
        if (parent.promoted) {
          const match = runningHex === parent.hex;
          if (!match && firstBrokenLevel === Infinity) firstBrokenLevel = parent.level;
          steps.push({
            op: "PROMOTE",
            level: parent.level,
            siblingNote: "no sibling (odd node)",
            tag: "(no hash \u2014 odd node promoted, never duplicated)",
            inputs: [runningHex],
            computedHex: runningHex,
            expectedHex: parent.hex,
            match,
          });
        } else {
          const isLeft = parent.leftChildId === cur.id;
          const sibId = isLeft ? parent.rightChildId! : parent.leftChildId!;
          const sib = tree.nodes[sibId];
          const orderedParts = isLeft
            ? [hexToBytes(runningHex), hexToBytes(sib.hex)]
            : [hexToBytes(sib.hex), hexToBytes(runningHex)];
          const computedHex = await sha512Hex([ENC.encode(DOMAIN_NODE), ...orderedParts]);
          const match = computedHex === parent.hex;
          if (!match && firstBrokenLevel === Infinity) firstBrokenLevel = parent.level;

          steps.push({
            op: "COMBINE",
            level: parent.level,
            siblingNote: isLeft ? "sibling right" : "sibling left",
            tag: DOMAIN_NODE_DISP,
            inputs: isLeft ? [runningHex, sib.hex] : [sib.hex, runningHex],
            computedHex,
            expectedHex: parent.hex,
            match,
          });
          runningHex = computedHex;
        }
        cur = parent;
      }

      const root = tree.nodes[tree.rootId];
      const rootMatch = runningHex === root.hex;
      const isBroken = !rootMatch || firstBrokenLevel !== Infinity;

      ladder = {
        receiptId: leaf.receipt.id,
        leafIndex: leaf.index,
        leafKind,
        steps,
        rootComputedHex: runningHex,
        rootExpectedHex: root.hex,
        rootMatch,
        complete: !isBroken && rootMatch,
      };

      paintChain(leafId, effectiveMax, isBroken, firstBrokenLevel);
    } catch (e) {
      fatalError = "LADDER RECOMPUTE FAILED: " + String(e);
    }
    ladderBusy = false;
  }

  function stepLeaf(delta: number) {
    if (!tree) return;
    const currentIdx = selectedLeafId !== null ? tree.nodes[selectedLeafId].index : 0;
    const nextIdx = (currentIdx + delta + stats.leaves) % stats.leaves;
    const nextNode = tree.nodes[nextIdx];
    if (nextNode) void openProofLadder(nextNode.id, false);
  }

  function handleSearchSubmit(ev: Event) {
    ev.preventDefault();
    if (!tree) return;
    const q = searchQuery.trim().toLowerCase();
    if (!q) return;

    if (/^\d+$/.test(q)) {
      const idx = parseInt(q, 10);
      if (idx >= 0 && idx < stats.leaves) {
        void openProofLadder(tree.nodes[idx].id, false);
        return;
      }
    }

    const match = tree.nodes.find(
      (n) =>
        n.level === 0 &&
        (n.receipt?.id.toLowerCase().includes(q) || n.hex.toLowerCase().startsWith(q))
    );
    if (match) {
      void openProofLadder(match.id, false);
    } else {
      showToast("NO RECEIPT MATCHED QUERY");
    }
  }

  function inspectSubtree(nodeId: number) {
    if (!tree) return;
    const node = tree.nodes[nodeId];
    if (!node) return;

    clearConduits();
    activeMode = "census";
    selectedLeafId = null;
    ladder = null;

    const subNodes = new Set<number>([nodeId]);
    const subEdges = new Set<number>();
    let canon = 0;
    let stub = 0;

    const stack = [nodeId];
    while (stack.length > 0) {
      const cid = stack.pop()!;
      const cur = tree.nodes[cid];
      if (cur.level === 0) {
        if (cur.kind === "canon") canon++;
        else stub++;
      } else {
        if (cur.leftChildId !== null) {
          subNodes.add(cur.leftChildId);
          subEdges.add(cur.leftChildId);
          stack.push(cur.leftChildId);
        }
        if (cur.rightChildId !== null) {
          subNodes.add(cur.rightChildId);
          subEdges.add(cur.rightChildId);
          stack.push(cur.rightChildId);
        }
      }
    }

    const cDimNode = new THREE.Color(COLORS.dimNode);
    for (const [nid, loc] of locByNodeId.entries()) {
      if (nid === nodeId) {
        loc.mesh.setColorAt(loc.idx, new THREE.Color(COLORS.root));
      } else if (subNodes.has(nid)) {
        loc.mesh.setColorAt(loc.idx, new THREE.Color(baseColorByNodeId.get(nid) ?? COLORS.internal));
      } else {
        loc.mesh.setColorAt(loc.idx, cDimNode);
      }
    }
    flushInstanceColors();
    if (rootPrismMat) {
      rootPrismMat.color.setHex(subNodes.has(tree.rootId) ? COLORS.root : COLORS.dimNode);
    }

    if (edgeColorAttr) {
      const arr = edgeColorAttr.array as Float32Array;
      const cSubEdge = new THREE.Color(COLORS.canon);
      const cDimEdge = new THREE.Color(COLORS.edgeDim);
      for (const [childId, segIdx] of edgeIndexByChild.entries()) {
        const col = subEdges.has(childId) ? cSubEdge : cDimEdge;
        const o = segIdx * 6;
        arr[o] = col.r;
        arr[o + 1] = col.g;
        arr[o + 2] = col.b;
        arr[o + 3] = col.r;
        arr[o + 4] = col.g;
        arr[o + 5] = col.b;
      }
      edgeColorAttr.needsUpdate = true;
    }

    setSpatialBeacon(node, COLORS.siblingGold);
    activePulseEdges = [];
    streakPool.forEach((s) => (s.visible = false));
    activeRailSet = new Set([node.level]);

    census = {
      hex: node.hex,
      canon,
      stub,
      isRoot: node.isRoot,
      level: node.level,
    };
  }

  function clearSelectionToIdle() {
    activeMode = "idle";
    selectedLeafId = null;
    tamperedLeaf = false;
    ladder = null;
    census = null;
    restoreBaseColors();
  }

  function traceRandomCanon() {
    if (!canonNodesList.length) return;
    const pick = canonNodesList[Math.floor(Math.random() * canonNodesList.length)];
    void openProofLadder(pick.id, false);
  }

  function traceOddPromoteLeaf() {
    if (!tree) return;
    const promotedLeaves = tree.nodes.filter((n) => n.level === 0 && n.hasPromotedAncestor);
    const pool = promotedLeaves.length > 0 ? promotedLeaves : canonNodesList;
    if (!pool.length) return;
    const pick = pool[Math.floor(Math.random() * pool.length)];
    void openProofLadder(pick.id, false);
  }

  const raycaster = new THREE.Raycaster();
  const pointerNdc = new THREE.Vector2();

  function pickNode(clientX: number, clientY: number): TNode | null {
    if (!renderer || !camera || !tree) return null;
    const rect = renderer.domElement.getBoundingClientRect();
    pointerNdc.x = ((clientX - rect.left) / rect.width) * 2 - 1;
    pointerNdc.y = -((clientY - rect.top) / rect.height) * 2 + 1;
    raycaster.setFromCamera(pointerNdc, camera);

    if (rootPrismMesh) {
      const rootHits = raycaster.intersectObject(rootPrismMesh, false);
      if (rootHits.length > 0) return tree.nodes[tree.rootId];
    }

    const groups = [
      { mesh: meshCanon, list: canonNodesList },
      { mesh: meshStub, list: stubNodesList },
      { mesh: meshInternal, list: internalNodesList },
    ];

    let closestDist = Infinity;
    let hitNode: TNode | null = null;

    for (const g of groups) {
      if (!g.mesh) continue;
      const hits = raycaster.intersectObject(g.mesh, false);
      if (hits.length > 0 && hits[0].instanceId !== undefined) {
        if (hits[0].distance < closestDist) {
          closestDist = hits[0].distance;
          hitNode = g.list[hits[0].instanceId];
        }
      }
    }
    return hitNode;
  }

  function onPointerDown(ev: PointerEvent) {
    orbitState.isDragging = true;
    orbitState.isPanning = ev.button === 2 || ev.shiftKey;
    orbitState.moved = false;
    orbitState.lastX = ev.clientX;
    orbitState.lastY = ev.clientY;
  }

  function onPointerMove(ev: PointerEvent) {
    if (orbitState.isDragging) {
      const dx = ev.clientX - orbitState.lastX;
      const dy = ev.clientY - orbitState.lastY;
      orbitState.lastX = ev.clientX;
      orbitState.lastY = ev.clientY;
      if (Math.hypot(dx, dy) > 3) orbitState.moved = true;

      if (orbitState.isPanning) {
        const panScale = orbitState.radius * 0.0014;
        orbitState.targetLook.y = clamp(orbitState.targetLook.y + dy * panScale, -110, 135);
      } else {
        orbitState.targetTheta -= dx * 0.007;
        orbitState.targetPhi = clamp(orbitState.targetPhi - dy * 0.007, 0.12, Math.PI - 0.14);
      }
      return;
    }

    const hit = pickNode(ev.clientX, ev.clientY);
    if (!hit || !tree || !container) {
      hoveredNodeId = null;
      hoverInfo = null;
      if (activeMode === "hover") {
        activeMode = "idle";
        restoreBaseColors();
      }
      return;
    }

    const rect = container.getBoundingClientRect();
    const relX = ev.clientX - rect.left;
    const relY = ev.clientY - rect.top;

    hoveredNodeId = hit.id;
    hoverInfo = {
      x: Math.min(relX + 16, Math.max(16, rect.width - 235)),
      y: Math.max(16, Math.min(relY - 12, Math.max(16, rect.height - 110))),
      lines: [
        hit.level === 0
          ? `${hit.receipt?.id ?? ""} · #${hit.index}`
          : hit.isRoot
            ? "MERKLE ROOT · TIER " + hit.level
            : "INTERNAL · TIER " + hit.level,
        hit.level === 0
          ? hit.kind.toUpperCase() + (hit.hasPromotedAncestor ? " LEAF · PROMOTED PATH" : " LEAF")
          : hit.promoted
            ? "PROMOTED NODE (ODD)"
            : "COMBINER NODE",
        truncHex(hit.hex, 16, 8),
        hit.level === 0 ? "CLICK TO COMPUTE SHA-512 PROOF LADDER" : "CLICK TO INSPECT SUBTREE CENSUS",
      ],
    };

    if (activeMode === "idle" || activeMode === "hover") {
      activeMode = "hover";
      paintChain(hit.id, tree.levels - 1, false, Infinity);
    }
  }

  function onPointerUp(ev: PointerEvent) {
    const wasDragging = orbitState.isDragging;
    const wasMoved = orbitState.moved;
    orbitState.isDragging = false;
    orbitState.isPanning = false;

    if (wasDragging && !wasMoved) {
      const hit = pickNode(ev.clientX, ev.clientY);
      if (!hit) {
        clearSelectionToIdle();
      } else if (hit.level === 0) {
        void openProofLadder(hit.id, false);
      } else {
        inspectSubtree(hit.id);
      }
    }
  }

  function onPointerLeave() {
    orbitState.isDragging = false;
    hoveredNodeId = null;
    hoverInfo = null;
    if (activeMode === "hover") {
      activeMode = "idle";
      restoreBaseColors();
    }
  }

  function onWheel(ev: WheelEvent) {
    ev.preventDefault();
    const factor = ev.deltaY > 0 ? 1.09 : 0.91;
    orbitState.targetRadius = clamp(orbitState.targetRadius * factor, 115, 760);
  }

  function onTouchStart(ev: TouchEvent) {
    if (ev.touches.length === 2) {
      orbitState.pinchDist = Math.hypot(
        ev.touches[0].clientX - ev.touches[1].clientX,
        ev.touches[0].clientY - ev.touches[1].clientY
      );
    }
  }

  function onTouchMove(ev: TouchEvent) {
    if (ev.touches.length === 2 && orbitState.pinchDist > 0) {
      const dist = Math.hypot(
        ev.touches[0].clientX - ev.touches[1].clientX,
        ev.touches[0].clientY - ev.touches[1].clientY
      );
      const scale = orbitState.pinchDist / Math.max(1, dist);
      orbitState.targetRadius = clamp(orbitState.targetRadius * scale, 115, 760);
      orbitState.pinchDist = dist;
    }
  }

  function onKeyDown(ev: KeyboardEvent) {
    if (ev.target instanceof HTMLInputElement || ev.target instanceof HTMLTextAreaElement) return;
    if (!tree) return;
    if (ev.code === "Space") {
      ev.preventDefault();
      autoOrbit = !autoOrbit;
    } else if (ev.code === "Escape") {
      clearSelectionToIdle();
    } else if (ev.key === "r" || ev.key === "R") {
      setCameraPreset("iso");
      filterMode = "all";
      clearSelectionToIdle();
    } else if (ev.key === "[") {
      stepLeaf(-1);
    } else if (ev.key === "]") {
      stepLeaf(1);
    } else if ((ev.key === "t" || ev.key === "T") && selectedLeafId !== null) {
      void openProofLadder(selectedLeafId, !tamperedLeaf, scrubberMaxLevel);
    } else if (ev.code === "ArrowRight" && selectedLeafId !== null) {
      void openProofLadder(selectedLeafId, tamperedLeaf, Math.min(tree.levels - 1, scrubberMaxLevel + 1));
    } else if (ev.code === "ArrowLeft" && selectedLeafId !== null) {
      void openProofLadder(selectedLeafId, tamperedLeaf, Math.max(0, scrubberMaxLevel - 1));
    }
  }

  async function init() {
    const el = container;
    if (!el) return;

    if (!globalThis.crypto?.subtle) {
      stats.webcrypto = false;
      fatalError = "NO WEBCRYPTO \u2014 no verdict can be computed in this browser. Nothing is rendered as verified.";
      return;
    }

    const receipts = generateReceipts(LEAF_COUNT, SEED);
    let built: PyramidTree;
    try {
      built = await buildPyramidTree(receipts);
    } catch (e) {
      fatalError = "3D PYRAMID BUILD FAILED: " + String(e);
      return;
    }

    tree = built;
    scrubberMaxLevel = built.levels - 1;
    stats = {
      canon: receipts.filter((r) => r.kind === "canon").length,
      stub: receipts.filter((r) => r.kind === "stub").length,
      promoted: built.nodes.filter((n) => n.promoted).length,
      leaves: receipts.length,
      levels: built.levels,
      recomputed: true,
      webcrypto: true,
    };

    const W = el.clientWidth || 960;
    const H = el.clientHeight || 680;

    // A device with hardware acceleration disabled, a blocklisted GPU, or an
    // exhausted context pool throws here. That must degrade to the existing
    // fatal-error surface, never escape as an uncaught throw that kills the page.
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
    } catch (e) {
      fatalError = "WEBGL CONTEXT UNAVAILABLE - this browser or device cannot open a 3D context ("
        + (e instanceof Error ? e.message : String(e))
        + "). Enable hardware acceleration or use a WebGL-capable browser to view the ascent.";
      return;
    }
    renderer.setPixelRatio(Math.min(2, window.devicePixelRatio || 1));
    renderer.setSize(W, H);
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.18;
    renderer.domElement.style.touchAction = "none";
    el.appendChild(renderer.domElement);

    scene = new THREE.Scene();
    scene.background = new THREE.Color(0x020304);
    scene.fog = new THREE.FogExp2(0x020304, 0.00105);

    camera = new THREE.PerspectiveCamera(42, W / Math.max(1, H), 1, 2500);

    scene.add(new THREE.HemisphereLight(0xf0e9ff, 0x090a0f, 1.15));

    const keyLight = new THREE.DirectionalLight(0xffffff, 1.9);
    keyLight.position.set(220, 340, 260);
    scene.add(keyLight);

    const goldRimLight = new THREE.DirectionalLight(0xd4a017, 0.95);
    goldRimLight.position.set(260, 120, -240);
    scene.add(goldRimLight);

    const amethystRimLight = new THREE.DirectionalLight(0xab5df7, 1.1);
    amethystRimLight.position.set(-260, 150, -180);
    scene.add(amethystRimLight);

    const apexLight = new THREE.PointLight(0xf0e9ff, 1.8, 360);
    apexLight.position.set(0, built.topY + 14, 0);
    scene.add(apexLight);

    const { albedoMap, roughMap } = createSiliconWaferTextures();
    const plinthW = (built.baseHalfW + 22) * 2;
    const plinthD = (built.baseHalfD + 22) * 2;
    const plinthY = built.bottomY - 7;
    plinthTopY = plinthY + 2.2;

    const mainPlinth = new THREE.Mesh(
      new THREE.BoxGeometry(plinthW, 4, plinthD),
      new THREE.MeshStandardMaterial({
        map: albedoMap,
        roughnessMap: roughMap,
        roughness: 0.42,
        metalness: 0.65,
      })
    );
    mainPlinth.position.y = plinthY;
    scene.add(mainPlinth);

    const subPlinth = new THREE.Mesh(
      new THREE.BoxGeometry(plinthW + 24, 6, plinthD + 24),
      new THREE.MeshStandardMaterial({
        color: 0x0b0c10,
        roughness: 0.35,
        metalness: 0.85,
      })
    );
    subPlinth.position.y = plinthY - 5;
    scene.add(subPlinth);

    const goldBezel = new THREE.LineSegments(
      new THREE.EdgesGeometry(new THREE.BoxGeometry(plinthW + 1, 4.4, plinthD + 1)),
      new THREE.LineBasicMaterial({ color: 0xd4a017, transparent: true, opacity: 0.45 })
    );
    goldBezel.position.y = plinthY;
    scene.add(goldBezel);

    const bw = built.baseHalfW + 14;
    const bd = built.baseHalfD + 14;
    const ty = built.topY;
    const strutPts = [
      -bw, plinthTopY, -bd, 0, ty, 0,
       bw, plinthTopY, -bd, 0, ty, 0,
       bw, plinthTopY,  bd, 0, ty, 0,
      -bw, plinthTopY,  bd, 0, ty, 0,
    ];
    const strutGeo = new THREE.BufferGeometry();
    strutGeo.setAttribute("position", new THREE.Float32BufferAttribute(strutPts, 3));
    scene.add(
      new THREE.LineSegments(
        strutGeo,
        new THREE.LineBasicMaterial({ color: 0xd4a017, transparent: true, opacity: 0.24 })
      )
    );

    for (let lvl = 1; lvl < built.levels - 1; lvl++) {
      const p = lvl / (built.levels - 1);
      const s = Math.pow(1 - p, 0.8);
      const tw = (built.baseHalfW + 6) * s * 2;
      const td = (built.baseHalfD + 6) * s * 2;
      const plateEdge = new THREE.LineSegments(
        new THREE.EdgesGeometry(new THREE.BoxGeometry(tw, 0.6, td)),
        new THREE.LineBasicMaterial({
          color: lvl % 2 === 0 ? 0xab5df7 : 0x858483,
          transparent: true,
          opacity: 0.14,
        })
      );
      plateEdge.position.y = built.levelYs[lvl] - 2.2;
      scene.add(plateEdge);
    }

    const coneHeight = built.topY - plinthTopY;
    const coneRadius = Math.max(built.baseHalfW, built.baseHalfD) * 0.88;
    const lightConeGeo = new THREE.ConeGeometry(coneRadius, coneHeight, 4, 1, true);
    lightConeGeo.rotateY(Math.PI / 4);
    const lightCone = new THREE.Mesh(
      lightConeGeo,
      new THREE.MeshBasicMaterial({
        color: 0xab5df7,
        transparent: true,
        opacity: 0.024,
        side: THREE.DoubleSide,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
      })
    );
    lightCone.position.y = plinthTopY + coneHeight / 2;
    scene.add(lightCone);

    const edgePositions: number[] = [];
    const edgeColors: number[] = [];
    const cEdgeBase = new THREE.Color(COLORS.edgeBase);

    for (const n of built.nodes) {
      if (n.parentId === null) continue;
      const p = built.nodes[n.parentId];
      const segIdx = edgePositions.length / 6;
      edgePositions.push(n.x, n.y, n.z, p.x, p.y, p.z);
      edgeColors.push(cEdgeBase.r, cEdgeBase.g, cEdgeBase.b, cEdgeBase.r, cEdgeBase.g, cEdgeBase.b);
      edgeIndexByChild.set(n.id, segIdx);
    }

    const edgeGeo = new THREE.BufferGeometry();
    edgeGeo.setAttribute("position", new THREE.Float32BufferAttribute(edgePositions, 3));
    edgeColorAttr = new THREE.Float32BufferAttribute(edgeColors, 3);
    edgeGeo.setAttribute("color", edgeColorAttr);
    scene.add(
      new THREE.LineSegments(
        edgeGeo,
        new THREE.LineBasicMaterial({ vertexColors: true, transparent: true, opacity: 0.68 })
      )
    );

    conduitGroup = new THREE.Group();
    scene.add(conduitGroup);

    canonNodesList = built.nodes.filter((n) => n.level === 0 && n.kind === "canon");
    stubNodesList = built.nodes.filter((n) => n.level === 0 && n.kind === "stub");
    internalNodesList = built.nodes.filter((n) => n.level > 0 && !n.isRoot);

    const dieGeo = new THREE.CylinderGeometry(2.5, 3.0, 2.2, 8);
    const stubDieGeo = new THREE.CylinderGeometry(2.0, 2.2, 1.3, 6);
    const combinerGeo = new THREE.CylinderGeometry(2.3, 2.7, 2.4, 8);

    meshCanon = new THREE.InstancedMesh(
      dieGeo,
      new THREE.MeshStandardMaterial({
        roughness: 0.22,
        metalness: 0.55,
        emissive: new THREE.Color(0x2a0e4d),
        emissiveIntensity: 0.45,
      }),
      Math.max(1, canonNodesList.length)
    );
    meshStub = new THREE.InstancedMesh(
      stubDieGeo,
      new THREE.MeshStandardMaterial({ roughness: 0.72, metalness: 0.35 }),
      Math.max(1, stubNodesList.length)
    );
    meshInternal = new THREE.InstancedMesh(
      combinerGeo,
      new THREE.MeshStandardMaterial({ roughness: 0.3, metalness: 0.72 }),
      Math.max(1, internalNodesList.length)
    );

    const dummy = new THREE.Object3D();
    const populateMesh = (
      mesh: THREE.InstancedMesh,
      list: TNode[],
      getScale: (n: TNode) => number,
      getColor: (n: TNode) => number
    ) => {
      list.forEach((n, idx) => {
        const s = getScale(n);
        dummy.position.set(n.x, n.y, n.z);
        dummy.rotation.set(0, Math.PI / 8, 0);
        dummy.scale.set(s, s, s);
        dummy.updateMatrix();
        mesh.setMatrixAt(idx, dummy.matrix);
        const colHex = getColor(n);
        mesh.setColorAt(idx, new THREE.Color(colHex));
        locByNodeId.set(n.id, { mesh, idx });
        baseColorByNodeId.set(n.id, colHex);
      });
      mesh.instanceMatrix.needsUpdate = true;
      if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
    };

    populateMesh(meshCanon, canonNodesList, () => 1.0, () => COLORS.canon);
    populateMesh(meshStub, stubNodesList, () => 0.9, () => COLORS.stub);
    populateMesh(
      meshInternal,
      internalNodesList,
      (n) => (n.promoted ? 1.25 : 1.0),
      (n) => (n.promoted ? COLORS.promoted : COLORS.internal)
    );

    scene.add(meshCanon, meshStub, meshInternal);

    const rootNode = built.nodes[built.rootId];
    const rootGroup = new THREE.Group();
    rootGroup.position.set(rootNode.x, rootNode.y, rootNode.z);

    rootPrismMat = new THREE.MeshStandardMaterial({
      color: COLORS.root,
      roughness: 0.14,
      metalness: 0.35,
      emissive: new THREE.Color(0xab5df7),
      emissiveIntensity: 0.42,
    });
    rootPrismMesh = new THREE.Mesh(new THREE.OctahedronGeometry(6.8, 0), rootPrismMat);
    rootGroup.add(rootPrismMesh);

    gimbalGold = new THREE.Mesh(
      new THREE.TorusGeometry(11.5, 0.34, 12, 64),
      new THREE.MeshStandardMaterial({ color: 0xd4a017, roughness: 0.2, metalness: 0.92 })
    );
    gimbalGold.rotation.x = Math.PI / 2.4;
    rootGroup.add(gimbalGold);

    gimbalAmethyst = new THREE.Mesh(
      new THREE.TorusGeometry(14.5, 0.26, 12, 64),
      new THREE.MeshStandardMaterial({ color: 0xab5df7, roughness: 0.25, metalness: 0.85 })
    );
    gimbalAmethyst.rotation.y = Math.PI / 3;
    rootGroup.add(gimbalAmethyst);

    scene.add(rootGroup);

    const reticleGeo = new THREE.RingGeometry(6.5, 7.6, 4);
    reticleGeo.rotateZ(Math.PI / 4);
    floorReticle = new THREE.Mesh(
      reticleGeo,
      new THREE.MeshBasicMaterial({
        color: 0xd4a017,
        side: THREE.DoubleSide,
        transparent: true,
        opacity: 0.9,
      })
    );
    floorReticle.rotation.x = -Math.PI / 2;
    floorReticle.position.y = plinthTopY;
    floorReticle.visible = false;
    scene.add(floorReticle);

    const laserGeo = new THREE.BufferGeometry().setFromPoints([
      new THREE.Vector3(0, plinthTopY, 0),
      new THREE.Vector3(0, 0, 0),
    ]);
    verticalLaserLine = new THREE.Line(
      laserGeo,
      new THREE.LineBasicMaterial({ color: 0xd4a017, transparent: true, opacity: 0.55 })
    );
    verticalLaserLine.visible = false;
    scene.add(verticalLaserLine);

    const streakGeo = new THREE.CylinderGeometry(0.28, 0.28, 7.5, 6);
    streakPool = [];
    for (let p = 0; p < 22; p++) {
      const sMesh = new THREE.Mesh(
        streakGeo,
        new THREE.MeshBasicMaterial({ color: 0xab5df7, transparent: true, opacity: 0.92 })
      );
      sMesh.visible = false;
      scene.add(sMesh);
      streakPool.push(sMesh);
    }

    ambientPulseEdges = [];
    for (let i = 0; i < 12; i++) {
      const n = canonNodesList[(i * 21) % canonNodesList.length];
      if (n && n.parentId !== null) {
        const p = built.nodes[n.parentId];
        ambientPulseEdges.push({
          from: new THREE.Vector3(n.x, n.y, n.z),
          to: new THREE.Vector3(p.x, p.y, p.z),
          broken: false,
          isSibling: false,
        });
      }
    }
    activePulseEdges = ambientPulseEdges.slice();

    renderer.domElement.addEventListener("pointerdown", onPointerDown);
    renderer.domElement.addEventListener("pointermove", onPointerMove);
    renderer.domElement.addEventListener("pointerup", onPointerUp);
    renderer.domElement.addEventListener("pointerleave", onPointerLeave);
    renderer.domElement.addEventListener("wheel", onWheel, { passive: false });
    renderer.domElement.addEventListener("touchstart", onTouchStart, { passive: true });
    renderer.domElement.addEventListener("touchmove", onTouchMove, { passive: true });
    renderer.domElement.addEventListener("contextmenu", onContextMenu);
    window.addEventListener("keydown", onKeyDown);

    resizeObserver = new ResizeObserver(onResize);
    resizeObserver.observe(el);
    onResize();

    raf = requestAnimationFrame(loop);
  }

  function onResize() {
    if (!container || !renderer || !camera) return;
    const W = container.clientWidth || 960;
    const H = container.clientHeight || 680;
    camera.aspect = W / Math.max(1, H);
    camera.updateProjectionMatrix();
    renderer.setSize(W, H);
  }

  const projVec = new THREE.Vector3();
  const upAxis = new THREE.Vector3(0, 1, 0);
  const segDir = new THREE.Vector3();
  let clock = 0;
  let frameCount = 0;

  function worldToScreen(x: number, y: number, z: number): { x: number; y: number } {
    if (!camera || !container) return { x: 0, y: 0 };
    projVec.set(x, y, z).project(camera);
    const W = container.clientWidth || 1;
    const H = container.clientHeight || 1;
    return {
      x: (projVec.x * 0.5 + 0.5) * W,
      y: (-projVec.y * 0.5 + 0.5) * H,
    };
  }

  function loop() {
    raf = requestAnimationFrame(loop);
    if (!renderer || !scene || !camera || !tree) return;

    clock += 0.016;
    frameCount++;

    if (autoOrbit && !orbitState.isDragging && hoveredNodeId === null) {
      orbitState.targetTheta += 0.0018;
    }
    orbitState.theta += (orbitState.targetTheta - orbitState.theta) * 0.12;
    orbitState.phi += (orbitState.targetPhi - orbitState.phi) * 0.12;
    orbitState.radius += (orbitState.targetRadius - orbitState.radius) * 0.12;
    orbitState.target.lerp(orbitState.targetLook, 0.12);

    const sinPhi = Math.sin(orbitState.phi);
    camera.position.set(
      orbitState.target.x + orbitState.radius * sinPhi * Math.sin(orbitState.theta),
      orbitState.target.y + orbitState.radius * Math.cos(orbitState.phi),
      orbitState.target.z + orbitState.radius * sinPhi * Math.cos(orbitState.theta)
    );
    camera.lookAt(orbitState.target);

    if (frameCount % 6 === 0) {
      const deg = Math.round(((orbitState.theta * 180) / Math.PI) % 360);
      const az = deg < 0 ? deg + 360 : deg;
      const elDeg = Math.round(90 - (orbitState.phi * 180) / Math.PI);
      const zm = Math.round((420 / orbitState.radius) * 100);
      camTelemetry = "AZ " + String(az).padStart(3, "0") + "\u00b0 \u00b7 EL " + elDeg + "\u00b0 \u00b7 " + zm + "%";
    }

    if (rootPrismMesh) rootPrismMesh.rotation.y = clock * 0.28;
    if (gimbalGold) gimbalGold.rotation.z = clock * 0.22;
    if (gimbalAmethyst) gimbalAmethyst.rotation.x = -clock * 0.18;

    if (activePulseEdges.length > 0) {
      const segCount = activePulseEdges.length;
      const cycle = (clock * 1.35) % segCount;
      const activeIdx = Math.floor(cycle);
      const localT = cycle - activeIdx;

      streakPool.forEach((sMesh, idx) => {
        const segIdx = (activeIdx + idx) % segCount;
        const seg = activePulseEdges[segIdx];
        if (!seg || idx >= segCount) {
          sMesh.visible = false;
          return;
        }
        const t = idx === 0 ? localT : (localT + idx * 0.37) % 1;
        sMesh.position.lerpVectors(seg.from, seg.to, t);
        segDir.subVectors(seg.to, seg.from).normalize();
        sMesh.quaternion.setFromUnitVectors(upAxis, segDir);

        const colHex = seg.broken
          ? COLORS.tamperRed
          : seg.isSibling
            ? COLORS.siblingGold
            : COLORS.pathTarget;
        (sMesh.material as THREE.MeshBasicMaterial).color.setHex(colHex);
        sMesh.visible = true;
      });
    }

    if (rootLabelEl) {
      const rn = tree.nodes[tree.rootId];
      const p = worldToScreen(rn.x, rn.y + 18, rn.z);
      rootLabelEl.style.transform = `translate(${p.x.toFixed(1)}px, ${p.y.toFixed(1)}px) translate(-50%, -100%)`;
    }

    railEls.forEach((div, idx) => {
      if (!div || !tree) return;
      const p = worldToScreen(0, tree.levelYs[idx], 0);
      div.style.top = p.y.toFixed(1) + "px";
    });

    renderer.render(scene, camera);
  }

  function teardown() {
    cancelAnimationFrame(raf);
    resizeObserver?.disconnect();
    window.removeEventListener("keydown", onKeyDown);
    if (renderer) {
      renderer.domElement.removeEventListener("pointerdown", onPointerDown);
      renderer.domElement.removeEventListener("pointermove", onPointerMove);
      renderer.domElement.removeEventListener("pointerup", onPointerUp);
      renderer.domElement.removeEventListener("pointerleave", onPointerLeave);
      renderer.domElement.removeEventListener("wheel", onWheel);
      renderer.domElement.removeEventListener("touchstart", onTouchStart);
      renderer.domElement.removeEventListener("touchmove", onTouchMove);
      renderer.domElement.removeEventListener("contextmenu", onContextMenu);
      scene?.traverse((o: THREE.Object3D) => {
        const m = o as THREE.Mesh;
        m.geometry?.dispose?.();
        const mat = m.material;
        if (Array.isArray(mat)) mat.forEach((x) => x.dispose());
        else mat?.dispose?.();
      });
      renderer.dispose();
      renderer.domElement.remove();
    }
    renderer = null;
    scene = null;
    camera = null;
    tree = null;
    locByNodeId.clear();
    baseColorByNodeId.clear();
    edgeIndexByChild.clear();
  }

  onMount(() => {
    void init();
    return teardown;
  });
</script>

<div class="q-asc" bind:this={container}>
  <div class="studio-vignette" aria-hidden="true"></div>

  <header class="q-topbar">
    <div class="q-hud q-frame">
      <div class="eyebrow">
        <span class="dot" class:warn={!stats.webcrypto}></span>
        HARMOS.AI SUITE A v3.0.0 &middot; MERKLE PROOF ASCENT &middot; SHA-512
      </div>
      <div class="stats">
        {#if fatalError}
          <span class="bad">{fatalError}</span>
        {:else if stats.recomputed}
          <span>{stats.leaves} LEAVES</span><span class="sep">&middot;</span>
          <span class="canon">{stats.canon} CANON</span><span class="sep">&middot;</span>
          <span class="stub">{stats.stub} STUB</span><span class="sep">&middot;</span>
          <span class="gold">{stats.promoted} PROMOTED</span><span class="sep">&middot;</span>
          <span>{stats.levels} TIERS</span><span class="sep">&middot;</span>
          <span class="ok">ROOT RECOMPUTED IN-SESSION &check;</span>
        {:else}
          <span>INITIALIZING 300-LEAF ARCHITECTURAL PYRAMID&hellip;</span>
        {/if}
      </div>
      <div class="hint">
        DRAG: ORBIT &middot; RIGHT-DRAG: PAN &middot; CLICK DIE: PROOF LADDER / SUBTREE CENSUS &middot; [SPACE] ORBIT [&larr;/&rarr;] SCRUB [ / ] LEAF [T] TAMPER
      </div>
      {#if showSpecStrip}
        <div class="spec-bar">
          <span>LEAF TAG: <b>{DOMAIN_LEAF_DISP}</b></span>
          <span>NODE TAG: <b>{DOMAIN_NODE_DISP}</b></span>
          <span>ARITY: <b>BINARY &middot; ODD-PROMOTE (NO DUP)</b></span>
          <span>CHECKPOINT: <b>ML-DSA-87 (FIPS 204)</b></span>
        </div>
      {/if}
    </div>

    <div class="right-controls">
      <form class="search-box" onsubmit={handleSearchSubmit}>
        <input
          type="text"
          placeholder="FIND RCPT_ / #0..299"
          bind:value={searchQuery}
          aria-label="Find receipt by ID, hash prefix, or leaf index"
        />
        <button type="submit">GO</button>
      </form>

      <div class="cam-bar">
        <button type="button" onclick={() => setCameraPreset("iso")}>ISO 3D</button>
        <button type="button" onclick={() => setCameraPreset("side")}>ELEVATION</button>
        <button type="button" onclick={() => setCameraPreset("top")}>PLAN</button>
        <button type="button" onclick={() => setCameraPreset("apex")}>APEX</button>
        <button type="button" class="gold" onclick={() => (autoOrbit = !autoOrbit)}>
          ORBIT: {autoOrbit ? "ON" : "OFF"}
        </button>
        <button type="button" onclick={() => (showSpecStrip = !showSpecStrip)}>
          SPEC
        </button>
        <button
          type="button"
          onclick={() => {
            setCameraPreset("iso");
            filterMode = "all";
            clearSelectionToIdle();
          }}
        >
          RESET
        </button>
      </div>
    </div>
  </header>

  {#if tree && stats.recomputed}
    <div
      class="root-label q-frame"
      bind:this={rootLabelEl}
      role="button"
      tabindex="0"
      onclick={() => tree && inspectSubtree(tree.rootId)}
      onkeydown={(e) => e.key === "Enter" && tree && inspectSubtree(tree.rootId)}
    >
      <div class="rl-title">VERIFICATION CORE &middot; MERKLE ROOT &middot; SHA-512</div>
      <div class="rl-hex" title={tree.nodes[tree.rootId].hex}>{truncHex(tree.nodes[tree.rootId].hex, 18, 10)}</div>
      <div class="rl-anchor">
        tamper-evident only &mdash; anchoring comes from ML-DSA-87 checkpoint signature + external rail
      </div>
    </div>

    {#each Array.from({ length: stats.levels }, (_, i) => i) as lvl, i}
      <div class="rail" class:active={activeRailSet.has(lvl)} bind:this={railEls[i]}>
        {lvl === 0
          ? "RECEIPTS " + stats.leaves
          : lvl === stats.levels - 1
            ? "ROOT APEX"
            : "TIER " + lvl + " \u00b7 " + Math.ceil(stats.leaves / 2 ** lvl)}
      </div>
    {/each}
  {/if}

  {#if hoverInfo}
    <div class="hover-tip q-frame" style="transform: translate({hoverInfo.x}px, {hoverInfo.y}px)">
      <div class="ht-1">{hoverInfo.lines[0]}</div>
      <div class="ht-2">{hoverInfo.lines[1]}</div>
      <div class="ht-3">{hoverInfo.lines[2]}</div>
      <div class="ht-4">{hoverInfo.lines[3]}</div>
    </div>
  {/if}

  {#if toastMsg}
    <div class="toast">{toastMsg}</div>
  {/if}

  <footer class="q-bottombar">
    <div class="telemetry-strip">
      <span class="ivory">{camTelemetry}</span>
      <span class="sep">|</span>
      <button type="button" class="filter-btn" class:active={filterMode === "all"} onclick={() => applyFilterView("all")}>ALL</button>
      <button type="button" class="filter-btn" class:active={filterMode === "canon"} onclick={() => applyFilterView("canon")}>
        <i class="sw canon-bg"></i>CANON
      </button>
      <button type="button" class="filter-btn" class:active={filterMode === "stub"} onclick={() => applyFilterView("stub")}>
        <i class="sw stub-bg"></i>STUB
      </button>
      <button type="button" class="filter-btn" class:active={filterMode === "promoted"} onclick={() => applyFilterView("promoted")}>
        <i class="sw gold-bg"></i>PROMOTED
      </button>
    </div>

    <nav class="action-strip" aria-label="Cryptographic Proof Triggers">
      <button type="button" onclick={() => stepLeaf(-1)} title="Previous Leaf ([)">&larr;</button>
      <button type="button" class="primary" onclick={traceRandomCanon}>TRACE CANON LEAF</button>
      <button type="button" onclick={() => stepLeaf(1)} title="Next Leaf (])">&rarr;</button>
      <button type="button" class="gold" onclick={traceOddPromoteLeaf}>ODD PROMOTE PATH</button>
      <button type="button" onclick={() => tree && inspectSubtree(tree.rootId)}>ROOT CENSUS</button>
    </nav>

    <div class="modules-strip">
      <span class="gold">Q-MODULES</span>
      <span>S</span><span>O</span><span>G</span><span>C</span><span>D</span><span>M</span><span>T</span><span>F</span>
      <span>N</span><span>V</span><span>U</span><span>H</span><span>A</span><span class="canon">&#9672;</span><span>&#8984;</span><span>&#10070;</span>
    </div>
  </footer>

  {#if census}
    <aside class="drawer census q-frame">
      <div class="d-head">
        <span class="d-title">
          {census.isRoot ? "MERKLE ROOT \u00b7 TIER " + census.level : "SUBTREE CENSUS \u00b7 TIER " + census.level}
        </span>
        <button type="button" class="btn-sm" onclick={clearSelectionToIdle}>CLOSE</button>
      </div>

      <div class="hex-box">
        <span class="hex-val" title={census.hex}>{truncHex(census.hex, 18, 8)}</span>
        <button type="button" class="btn-copy" onclick={() => census && copyText(census.hex)}>COPY</button>
      </div>

      <div class="c-grid">
        <div class="c-card canon-card">
          <div class="c-lbl">CANON LEAVES</div>
          <div class="c-val canon">{census.canon}</div>
        </div>
        <div class="c-card stub-card">
          <div class="c-lbl">STUB LEAVES</div>
          <div class="c-val stub">{census.stub}</div>
        </div>
      </div>

      <div class="c-note">
        {census.isRoot
          ? `Internal nodes are never signed. Trust derives from recomputation of all ${census.canon + census.stub} descendant leaves.`
          : `Subtree spans ${census.canon + census.stub} descendant leaves across lower pyramid tiers.`}
      </div>
    </aside>
  {/if}

  {#if ladder || ladderBusy}
    <aside class="drawer ladder q-frame">
      <div class="d-head">
        <div>
          <div class="d-title">PROOF LADDER &middot; SHA-512</div>
          {#if ladder}
            <div class="l-rcpt">
              {ladder.receiptId} <span class="idx-tag">#{ladder.leafIndex}</span>
              <span class="badge {ladder.leafKind}">{ladder.leafKind}</span>
            </div>
          {/if}
        </div>
        <div class="d-actions">
          {#if ladder}
            <button
              type="button"
              class="btn-sm gold"
              onclick={() =>
                ladder &&
                copyText(
                  JSON.stringify({ schema: "harmos.merkle.proof.v2-sha512", ...ladder }, null, 2),
                  "PROOF JSON COPIED TO CLIPBOARD"
                )}
            >
              JSON
            </button>
          {/if}
          <button type="button" class="btn-sm" onclick={clearSelectionToIdle}>CLOSE</button>
        </div>
      </div>

      {#if ladderBusy}
        <div class="l-busy">RECOMPUTING 3D PATH IN-BROWSER&hellip;</div>
      {:else if ladder}
        {#if ladder.leafKind === "stub"}
          <div class="l-stubnote">
            STUB LEAF &mdash; legacy placeholder. Inclusion verifies mathematically; no signature claim.
          </div>
        {/if}

        <div class="controls-box">
          <div class="ctrl-row">
            <span class="ctrl-lbl">ELEVATION SCRUBBER</span>
            <span class="ctrl-val">
              {scrubberMaxLevel === stats.levels - 1 ? "ALL TIERS (0 \u2192 APEX)" : "UP TO TIER " + scrubberMaxLevel}
            </span>
          </div>
          <input
            type="range"
            min="0"
            max={Math.max(0, stats.levels - 1)}
            value={scrubberMaxLevel}
            oninput={(e) => {
              const lvl = parseInt((e.currentTarget as HTMLInputElement).value, 10);
              if (selectedLeafId !== null) void openProofLadder(selectedLeafId, tamperedLeaf, lvl);
            }}
          />
          <div class="ctrl-row border-top">
            <span class="ctrl-lbl">INTEGRITY STRESS-TEST:</span>
            <button
              type="button"
              class={tamperedLeaf ? "btn-restore" : "btn-tamper"}
              onclick={() =>
                selectedLeafId !== null && void openProofLadder(selectedLeafId, !tamperedLeaf, scrubberMaxLevel)}
            >
              {tamperedLeaf ? "RESTORE CLEAN LEAF" : "FLIP LEAF BIT"}
            </button>
          </div>
        </div>

        <ol>
          {#each ladder.steps as st}
            <li class:ok={st.match} class:bad={!st.match} class:dimmed={st.level > scrubberMaxLevel}>
              <div class="s-op">
                <span>
                  <span class="op" class:promote={st.op === "PROMOTE"}>{st.op}</span> &middot; tier {st.level}
                </span>
                <span class="s-note">{st.siblingNote}</span>
              </div>
              <div class="s-tag">{st.tag}</div>
              {#each st.inputs as inp, idx}
                <button
                  type="button"
                  class="s-in hash-copy"
                  title="Click to copy full 128-hex digest"
                  onclick={() => copyText(inp, "COPIED 128-HEX INPUT DIGEST")}
                >
                  in[{idx}]: {truncHex(inp, 14, 6)}
                </button>
              {/each}
              <button
                type="button"
                class="s-out hash-copy"
                title="Click to copy full 128-hex digest"
                onclick={() => copyText(st.computedHex, "COPIED 128-HEX COMPUTED DIGEST")}
              >
                computed: {truncHex(st.computedHex, 14, 6)}
              </button>
              <div class="s-exp">
                <button
                  type="button"
                  class="hash-copy"
                  title="Click to copy full 128-hex digest"
                  onclick={() => copyText(st.expectedHex, "COPIED 128-HEX EXPECTED DIGEST")}
                >
                  expected: {truncHex(st.expectedHex, 14, 6)}
                </button>
                <b>{st.match ? "\u2713" : "\u2717"}</b>
              </div>
            </li>
          {/each}
        </ol>

        <div class="l-root" class:ok={ladder.rootMatch && ladder.complete} class:bad={!ladder.rootMatch || !ladder.complete}>
          <div class="r-top">
            <span>ROOT COMPARE</span>
            <b>{ladder.rootMatch && ladder.complete ? "MATCH \u2713" : "MISMATCH \u2717"}</b>
          </div>
          <button
            type="button"
            class="s-out hash-copy"
            onclick={() => ladder && copyText(ladder.rootComputedHex, "COPIED COMPUTED ROOT DIGEST")}
          >
            computed: {truncHex(ladder.rootComputedHex, 16, 8)}
          </button>
          <button
            type="button"
            class="s-exp hash-copy"
            onclick={() => ladder && copyText(ladder.rootExpectedHex, "COPIED EXPECTED ROOT DIGEST")}
          >
            expected: {truncHex(ladder.rootExpectedHex, 16, 8)}
          </button>
        </div>

        {#if ladder.complete}
          <div class="l-verdict ok">
            INCLUSION VERIFIED &mdash; recomputed in this session. No signature claim on internal nodes.
          </div>
        {:else}
          <div class="l-verdict bad">
            PROOF BROKEN &mdash; tampered leaf digest diverged at Tier 0 and invalidated the Root.
          </div>
        {/if}
      {/if}
    </aside>
  {/if}
</div>



<p class="a11y-status" role="status" aria-live="polite">{#if fatalError}{fatalError}{/if}</p>
<style>
  .q-asc {
    position: relative;
    width: 100%;
    height: 100%;
    min-height: 680px;
    overflow: hidden;
    isolation: isolate;
    background: var(--sc-azure-1);
    color: var(--sc-violet-93);
    font-family: "IBM Plex Mono", ui-monospace, SFMono-Regular, Menlo, monospace;
    font-variant-numeric: tabular-nums;
    user-select: none;
  }
  .q-asc * {
    box-sizing: border-box;
    border-radius: 0px;
  }
  .studio-vignette {
    position: absolute;
    inset: 0;
    z-index: 2;
    pointer-events: none;
    background:
      radial-gradient(65% 58% at 50% 46%, rgba(171, 93, 247, 0.04) 0%, rgba(2, 3, 4, 0) 70%),
      radial-gradient(100% 100% at 50% 50%, rgba(2, 3, 4, 0) 48%, rgba(2, 3, 4, 0.86) 100%);
  }
  .q-frame::before,
  .q-frame::after {
    content: "";
    position: absolute;
    width: 7px;
    height: 7px;
    pointer-events: none;
    border-color: rgba(212, 160, 23, 0.72);
    border-style: solid;
  }
  .q-frame::before {
    top: -1px;
    left: -1px;
    border-width: 1px 0 0 1px;
  }
  .q-frame::after {
    bottom: -1px;
    right: -1px;
    border-width: 0 1px 1px 0;
  }
  .q-topbar {
    position: absolute;
    top: 12px;
    left: 12px;
    right: 12px;
    z-index: 20;
    display: flex;
    flex-wrap: wrap;
    align-items: flex-start;
    justify-content: space-between;
    gap: 8px;
    pointer-events: none;
  }
  .q-hud {
    position: relative;
    pointer-events: auto;
    display: flex;
    flex-direction: column;
    gap: 5px;
    background: rgba(2, 3, 4, 0.92);
    border: 1px solid rgba(171, 93, 247, 0.35);
    backdrop-filter: blur(10px);
    padding: 10px 14px;
  }
  .eyebrow {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 9.5px;
    font-weight: 600;
    letter-spacing: 0.24em;
    text-transform: uppercase;
    color: var(--violet);
  }
  .dot {
    width: 6px;
    height: 6px;
    background: var(--sc-mint-67);
  }
  .dot.warn {
    background: var(--gold);
  }
  .stats {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    font-size: 9.5px;
    letter-spacing: 0.08em;
    color: rgba(233, 229, 243, 0.65);
  }
  .sep {
    color: rgba(233, 229, 243, 0.22);
  }
  .canon {
    color: var(--violet);
    font-weight: 600;
  }
  .stub {
    color: var(--sc-slate-52);
  }
  .gold {
    color: var(--gold);
  }
  .ivory {
    color: var(--violet-pale);
  }
  .ok {
    color: var(--sc-mint-67);
    font-weight: 600;
  }
  .bad {
    color: var(--sc-tone-68);
    font-weight: 600;
  }
  .hint {
    font-size: 8.5px;
    letter-spacing: 0.12em;
    color: rgba(233, 229, 243, 0.38);
  }
  .spec-bar {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    padding-top: 5px;
    margin-top: 2px;
    border-top: 1px solid rgba(255, 255, 255, 0.1);
    font-size: 8px;
    letter-spacing: 0.1em;
    color: rgba(233, 229, 243, 0.55);
  }
  .spec-bar b {
    color: var(--violet-pale);
    font-weight: 600;
  }
  .right-controls {
    pointer-events: auto;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
  }
  .search-box {
    display: flex;
    align-items: center;
    background: rgba(2, 3, 4, 0.92);
    border: 1px solid rgba(171, 93, 247, 0.4);
    backdrop-filter: blur(10px);
  }
  .search-box input {
    font: inherit;
    font-size: 8.5px;
    letter-spacing: 0.14em;
    color: var(--violet-pale);
    background: transparent;
    border: none;
    outline: none;
    padding: 7px 9px;
    width: 155px;
  }
  .search-box button {
    font: inherit;
    font-size: 8.5px;
    letter-spacing: 0.18em;
    color: var(--gold);
    background: rgba(212, 160, 23, 0.12);
    border: none;
    border-left: 1px solid rgba(171, 93, 247, 0.35);
    padding: 7px 9px;
    cursor: pointer;
  }
  .cam-bar {
    display: flex;
    align-items: center;
    background: rgba(2, 3, 4, 0.92);
    border: 1px solid rgba(255, 255, 255, 0.12);
    backdrop-filter: blur(10px);
  }
  .cam-bar button {
    font: inherit;
    font-size: 8.5px;
    letter-spacing: 0.18em;
    text-transform: uppercase;
    color: rgba(233, 229, 243, 0.78);
    background: transparent;
    border: none;
    border-right: 1px solid rgba(255, 255, 255, 0.1);
    padding: 7px 9px;
    cursor: pointer;
  }
  .cam-bar button:last-child {
    border-right: none;
  }
  .cam-bar button:hover {
    background: rgba(171, 93, 247, 0.2);
    color: var(--violet-pale);
  }
  .cam-bar button.gold {
    color: var(--gold);
  }
  .root-label {
    position: absolute;
    left: 0;
    top: 0;
    z-index: 7;
    pointer-events: auto;
    text-align: center;
    will-change: transform;
    cursor: pointer;
    background: rgba(2, 3, 4, 0.92);
    border: 1px solid rgba(212, 160, 23, 0.45);
    backdrop-filter: blur(8px);
    padding: 6px 14px;
  }
  .rl-title {
    font-size: 8.5px;
    font-weight: 600;
    letter-spacing: 0.24em;
    color: var(--gold);
  }
  .rl-hex {
    font-size: 11px;
    font-weight: 600;
    color: var(--violet-pale);
    margin: 2px 0;
  }
  .rl-anchor {
    font-size: 8px;
    color: rgba(233, 229, 243, 0.45);
    max-width: 290px;
    line-height: 1.3;
  }
  .rail {
    position: absolute;
    left: 14px;
    z-index: 6;
    transform: translateY(-50%);
    font-size: 8.5px;
    letter-spacing: 0.2em;
    color: rgba(233, 229, 243, 0.3);
    pointer-events: none;
    white-space: nowrap;
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .rail::before {
    content: "";
    display: inline-block;
    width: 10px;
    height: 1px;
    background: rgba(133, 132, 131, 0.38);
  }
  .rail.active {
    color: var(--violet-pale);
  }
  .rail.active::before {
    width: 20px;
    background: var(--gold);
  }
  .hover-tip {
    position: absolute;
    left: 0;
    top: 0;
    z-index: 25;
    pointer-events: none;
    background: rgba(2, 3, 4, 0.94);
    border: 1px solid rgba(171, 93, 247, 0.55);
    backdrop-filter: blur(8px);
    padding: 8px 11px;
    min-width: 215px;
  }
  .ht-1 {
    font-size: 10px;
    font-weight: 600;
    color: var(--violet-pale);
  }
  .ht-2 {
    font-size: 8.5px;
    letter-spacing: 0.2em;
    color: var(--gold);
    margin-top: 2px;
  }
  .ht-3 {
    font-size: 9px;
    color: rgba(233, 229, 243, 0.75);
    margin-top: 2px;
  }
  .ht-4 {
    font-size: 8px;
    color: var(--violet);
    border-top: 1px solid rgba(255, 255, 255, 0.1);
    padding-top: 4px;
    margin-top: 4px;
  }
  .toast {
    position: absolute;
    bottom: 56px;
    left: 50%;
    transform: translateX(-50%);
    z-index: 40;
    background: rgba(2, 3, 4, 0.95);
    border: 1px solid rgba(212, 160, 23, 0.6);
    color: var(--violet-pale);
    padding: 6px 14px;
    font-size: 9.5px;
    letter-spacing: 0.16em;
  }
  .q-bottombar {
    position: absolute;
    bottom: 12px;
    left: 12px;
    right: 12px;
    z-index: 20;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    pointer-events: none;
  }
  .telemetry-strip,
  .modules-strip {
    pointer-events: auto;
    display: flex;
    align-items: center;
    gap: 8px;
    background: rgba(2, 3, 4, 0.92);
    border: 1px solid rgba(255, 255, 255, 0.12);
    backdrop-filter: blur(10px);
    padding: 5px 10px;
    font-size: 8.5px;
    letter-spacing: 0.16em;
    color: rgba(233, 229, 243, 0.65);
  }
  .modules-strip {
    gap: 6px;
    color: rgba(233, 229, 243, 0.45);
  }
  .filter-btn {
    font: inherit;
    font-size: 8px;
    letter-spacing: 0.16em;
    color: rgba(233, 229, 243, 0.6);
    background: transparent;
    border: 1px solid transparent;
    padding: 2px 6px;
    cursor: pointer;
    display: inline-flex;
    align-items: center;
  }
  .filter-btn.active {
    color: var(--violet-pale);
    border-color: rgba(171, 93, 247, 0.55);
    background: rgba(171, 93, 247, 0.15);
  }
  .sw {
    display: inline-block;
    width: 7px;
    height: 7px;
    margin-right: 5px;
  }
  .canon-bg {
    background: var(--violet);
  }
  .stub-bg {
    background: var(--sc-slate-52);
  }
  .gold-bg {
    background: var(--gold);
  }
  .action-strip {
    pointer-events: auto;
    display: flex;
    align-items: center;
    background: rgba(2, 3, 4, 0.94);
    border: 1px solid rgba(171, 93, 247, 0.4);
    backdrop-filter: blur(10px);
  }
  .action-strip button {
    font: inherit;
    font-size: 9px;
    letter-spacing: 0.18em;
    text-transform: uppercase;
    color: rgba(233, 229, 243, 0.85);
    background: transparent;
    border: none;
    border-right: 1px solid rgba(171, 93, 247, 0.3);
    padding: 8px 11px;
    cursor: pointer;
  }
  .action-strip button:last-child {
    border-right: none;
  }
  .action-strip button.primary {
    background: rgba(171, 93, 247, 0.16);
    color: var(--violet-pale);
    font-weight: 600;
  }
  .action-strip button.gold {
    color: var(--gold);
    font-weight: 600;
  }
  .action-strip button:hover {
    background: rgba(171, 93, 247, 0.28);
  }
  .drawer {
    position: absolute;
    right: 12px;
    top: 64px;
    z-index: 30;
    background: rgba(2, 3, 4, 0.95);
    border: 1px solid rgba(171, 93, 247, 0.5);
    backdrop-filter: blur(12px);
    padding: 14px;
    font-size: 8.5px;
    letter-spacing: 0.06em;
  }
  .census {
    width: 280px;
  }
  .ladder {
    bottom: 56px;
    width: 345px;
    display: flex;
    flex-direction: column;
  }
  .d-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding-bottom: 8px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.1);
  }
  .d-title {
    font-size: 9.5px;
    font-weight: 600;
    letter-spacing: 0.22em;
    color: var(--violet);
  }
  .d-actions {
    display: flex;
    gap: 6px;
  }
  .btn-sm,
  .btn-copy,
  .btn-tamper,
  .btn-restore {
    font: inherit;
    font-size: 8px;
    letter-spacing: 0.18em;
    text-transform: uppercase;
    padding: 3px 8px;
    cursor: pointer;
    background: transparent;
    border: 1px solid rgba(171, 93, 247, 0.45);
    color: var(--violet);
  }
  .btn-sm.gold,
  .btn-copy {
    border-color: rgba(212, 160, 23, 0.45);
    color: var(--gold);
  }
  .btn-tamper {
    border-color: rgba(255, 93, 93, 0.5);
    background: rgba(255, 93, 93, 0.15);
    color: var(--sc-tone-68);
    font-weight: 600;
  }
  .btn-restore {
    border-color: rgba(110, 231, 160, 0.5);
    background: rgba(110, 231, 160, 0.15);
    color: var(--sc-mint-67);
    font-weight: 600;
  }
  .hex-box {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    background: rgba(255, 255, 255, 0.03);
    border: 1px solid rgba(255, 255, 255, 0.1);
    padding: 6px 9px;
    margin: 10px 0;
  }
  .hex-val {
    color: var(--violet-pale);
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .c-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
    margin-bottom: 10px;
  }
  .c-card {
    padding: 8px;
    border: 1px solid rgba(255, 255, 255, 0.14);
    background: rgba(255, 255, 255, 0.02);
  }
  .canon-card {
    border-color: rgba(171, 93, 247, 0.35);
    background: rgba(171, 93, 247, 0.08);
  }
  .c-lbl {
    font-size: 8px;
    letter-spacing: 0.16em;
    color: rgba(233, 229, 243, 0.6);
  }
  .c-val {
    font-size: 14px;
    font-weight: 700;
    margin-top: 3px;
  }
  .c-note {
    color: rgba(233, 229, 243, 0.5);
    line-height: 1.55;
  }
  .l-rcpt {
    font-size: 10.5px;
    font-weight: 600;
    color: var(--violet-pale);
    margin-top: 3px;
  }
  .idx-tag {
    color: rgba(233, 229, 243, 0.45);
    font-size: 9px;
  }
  .badge {
    margin-left: 6px;
    padding: 1px 6px;
    font-size: 8px;
    text-transform: uppercase;
  }
  .badge.canon {
    background: rgba(171, 93, 247, 0.2);
    color: var(--violet);
  }
  .badge.stub {
    background: rgba(255, 255, 255, 0.1);
    color: var(--sc-slate-52);
  }
  .l-stubnote {
    margin-top: 8px;
    padding: 6px 8px;
    background: rgba(212, 160, 23, 0.1);
    border: 1px solid rgba(212, 160, 23, 0.4);
    color: var(--gold);
    line-height: 1.5;
  }
  .controls-box {
    margin-top: 8px;
    padding: 8px;
    background: rgba(255, 255, 255, 0.02);
    border: 1px solid rgba(255, 255, 255, 0.1);
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .ctrl-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }
  .ctrl-row.border-top {
    padding-top: 6px;
    border-top: 1px solid rgba(255, 255, 255, 0.1);
  }
  .ctrl-lbl {
    font-size: 8px;
    letter-spacing: 0.16em;
    color: rgba(233, 229, 243, 0.55);
  }
  .ctrl-val {
    font-size: 8px;
    font-weight: 600;
    color: var(--gold);
  }
  .controls-box input[type="range"] {
    width: 100%;
    accent-color: var(--violet);
    cursor: pointer;
  }
  .ladder ol {
    list-style: none;
    margin: 8px 0;
    padding: 0 4px 0 0;
    flex: 1;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .ladder li {
    border: 1px solid rgba(255, 255, 255, 0.14);
    padding: 7px 8px;
    line-height: 1.6;
  }
  .ladder li.ok {
    border-color: rgba(110, 231, 160, 0.35);
    background: rgba(110, 231, 160, 0.03);
  }
  .ladder li.bad {
    border-color: rgba(255, 93, 93, 0.65);
    background: rgba(255, 93, 93, 0.08);
  }
  .ladder li.dimmed {
    opacity: 0.3;
  }
  .s-op {
    display: flex;
    justify-content: space-between;
    font-weight: 600;
  }
  .s-op .op {
    color: var(--violet);
    letter-spacing: 0.14em;
  }
  .s-op .op.promote {
    color: var(--gold);
  }
  .s-note,
  .s-tag {
    color: rgba(233, 229, 243, 0.45);
    word-break: break-all;
  }
  .hash-copy {
    display: block;
    width: 100%;
    text-align: left;
    font: inherit;
    font-size: 8.5px;
    color: rgba(233, 229, 243, 0.78);
    background: transparent;
    border: none;
    padding: 0;
    cursor: pointer;
  }
  .hash-copy:hover {
    color: var(--violet-pale);
    text-decoration: underline;
  }
  .s-exp {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
  }
  .s-exp b {
    color: var(--sc-mint-67);
  }
  li.bad .s-exp b,
  .l-root.bad b {
    color: var(--sc-tone-68);
  }
  .l-root {
    border: 1px solid rgba(255, 255, 255, 0.15);
    padding: 8px;
    line-height: 1.6;
    margin-bottom: 6px;
  }
  .l-root.ok {
    border-color: rgba(110, 231, 160, 0.45);
    background: rgba(110, 231, 160, 0.1);
  }
  .l-root.bad {
    border-color: rgba(255, 93, 93, 0.65);
    background: rgba(255, 93, 93, 0.15);
  }
  .r-top {
    display: flex;
    justify-content: space-between;
    font-weight: 600;
  }
  .l-verdict {
    line-height: 1.5;
  }
  .l-verdict.ok {
    color: var(--sc-mint-67);
  }
  .l-verdict.bad {
    color: var(--sc-tone-68);
  }

  button:focus-visible, [role="button"]:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  input:focus-visible { outline: 2px solid var(--acc, #00e5ff); outline-offset: 1px; }

  /* A scroll container announces itself: thin themed rail, not a system bar. */
  .ladder ol {
    scrollbar-width: thin;
    scrollbar-color: color-mix(in oklch, var(--ink) 24%, transparent) transparent;
  }


  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
