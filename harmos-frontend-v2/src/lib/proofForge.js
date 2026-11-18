const encoder = new TextEncoder();

export const FORGE_LEAF_TAG = "HARMOS-PROOF-FORGE-LEAF/v2-sha512\0";
export const FORGE_NODE_TAG = "HARMOS-PROOF-FORGE-NODE/v2-sha512\0";

function subtle() {
  const c = globalThis.crypto;
  if (!c || !c.subtle) {
    throw new Error("WebCrypto SHA-512 is unavailable in this runtime");
  }
  return c.subtle;
}

export async function sha512(bytes) {
  const digest = await subtle().digest("SHA-512", bytes);
  return new Uint8Array(digest);
}

export function toHex(bytes) {
  let out = "";
  for (const b of bytes) out += b.toString(16).padStart(2, "0");
  return out;
}

export function fromHex(hex) {
  if (typeof hex !== "string" || hex.length % 2 !== 0 || !/^[0-9a-fA-F]*$/.test(hex)) {
    throw new Error("invalid hex");
  }
  const out = new Uint8Array(hex.length / 2);
  for (let i = 0; i < out.length; i++) {
    out[i] = parseInt(hex.slice(i * 2, i * 2 + 2), 16);
  }
  return out;
}

function concat(...parts) {
  let len = 0;
  for (const p of parts) len += p.length;
  const out = new Uint8Array(len);
  let off = 0;
  for (const p of parts) {
    out.set(p, off);
    off += p.length;
  }
  return out;
}

export async function leafDigest(text) {
  const payload = encoder.encode(text);
  if (payload.length > 0xffffffff) {
    throw new Error("leaf input exceeds 4 GiB length prefix");
  }
  const tag = encoder.encode(FORGE_LEAF_TAG);
  const len = new Uint8Array(4);
  new DataView(len.buffer).setUint32(0, payload.length, false);
  return sha512(concat(tag, len, payload));
}

export async function nodeDigest(left, right) {
  if (left.length !== 64 || right.length !== 64) {
    throw new Error("Merkle node children must be 64-byte SHA-512 digests");
  }
  const tag = encoder.encode(FORGE_NODE_TAG);
  return sha512(concat(tag, left, right));
}

export async function buildTree(inputs) {
  const leaves = await Promise.all(inputs.map((text) => leafDigest(text)));
  const levels = [leaves];
  while (levels[levels.length - 1].length > 1) {
    const current = levels[levels.length - 1];
    const next = [];
    for (let i = 0; i < current.length; i += 2) {
      if (i + 1 < current.length) {
        next.push(await nodeDigest(current[i], current[i + 1]));
      } else {
        next.push(current[i]);
      }
    }
    levels.push(next);
  }
  return { levels, root: levels[levels.length - 1][0] ?? null };
}

export function proofFor(levels, index) {
  if (!Number.isInteger(index) || index < 0 || levels.length === 0 || index >= levels[0].length) {
    throw new Error("leaf index out of range");
  }
  const proof = [];
  let idx = index;
  for (let level = 0; level < levels.length - 1; level++) {
    const nodes = levels[level];
    if (idx % 2 === 0) {
      if (idx + 1 < nodes.length) {
        proof.push({ hex: toHex(nodes[idx + 1]), position: "right" });
      } else {
        proof.push({ promote: true });
      }
    } else {
      proof.push({ hex: toHex(nodes[idx - 1]), position: "left" });
    }
    idx = Math.floor(idx / 2);
  }
  return proof;
}

export async function verifyProof(leafText, proof, rootHex) {
  try {
    let current = await leafDigest(leafText);
    for (const step of proof) {
      if (step.promote) continue;
      if (!step.hex || (step.position !== "left" && step.position !== "right")) return false;
      const sibling = fromHex(step.hex);
      current = step.position === "left"
        ? await nodeDigest(sibling, current)
        : await nodeDigest(current, sibling);
    }
    return toHex(current) === rootHex.toLowerCase();
  } catch {
    return false;
  }
}
