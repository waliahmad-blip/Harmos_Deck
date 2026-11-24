// HARMOS epoch-log consistency verifier.
// Mirrors src/harmos/lib/epoch.py::verify_consistency byte-for-byte:
//   _node_hash(l, r) = SHA-512(0x01 || l || r)
//   old root implicit on the wire iff old_size is a power of two
//   orientation re-derived from (old_size, new_size) alone
// Returns null only when this browser has no WebCrypto: never a verdict.
// Returns false for any malformed input, impossible size, or failed fold.

export const NODE_PREFIX = 0x01;
export const DIGEST_BYTES = 64;
const HEX_CHARS = 128;
const MAX_BITOPS_SIZE = 0x7fffffff;

function hexToBytes(hex: string): Uint8Array | null {
  if (typeof hex !== "string" || hex.length !== HEX_CHARS) return null;
  if (!/^[0-9a-fA-F]+$/.test(hex)) return null;
  const out = new Uint8Array(DIGEST_BYTES);
  for (let i = 0; i < DIGEST_BYTES; i++) out[i] = parseInt(hex.slice(i * 2, i * 2 + 2), 16);
  return out;
}

function bytesToHex(bytes: Uint8Array): string {
  let s = "";
  for (const b of bytes) s += b.toString(16).padStart(2, "0");
  return s;
}

async function nodeHash(
  subtle: SubtleCrypto,
  left: Uint8Array,
  right: Uint8Array,
): Promise<Uint8Array> {
  const buf = new Uint8Array(1 + left.length + right.length);
  buf[0] = NODE_PREFIX;
  buf.set(left, 1);
  buf.set(right, 1 + left.length);
  return new Uint8Array(await subtle.digest("SHA-512", buf as BufferSource));
}

export async function verifyConsistency(
  oldSize: number,
  newSize: number,
  oldRootHex: string,
  newRootHex: string,
  pathHex: readonly string[],
): Promise<boolean | null> {
  const subtle: SubtleCrypto | null = globalThis.crypto?.subtle ?? null;
  if (subtle === null) return null;
  try {
    if (!Number.isInteger(oldSize) || !Number.isInteger(newSize)) return false;
    if (oldSize < 1 || newSize < 1 || oldSize > newSize) return false;
    if (oldSize > MAX_BITOPS_SIZE || newSize > MAX_BITOPS_SIZE) return false;
    const oldDigest = hexToBytes(oldRootHex);
    const newDigest = hexToBytes(newRootHex);
    if (oldDigest === null || newDigest === null) return false;
    const nodes: Uint8Array[] = [];
    for (const h of pathHex) {
      const b = hexToBytes(h);
      if (b === null) return false;
      nodes.push(b);
    }
    if (oldSize === newSize) {
      return nodes.length === 0 && bytesToHex(oldDigest) === bytesToHex(newDigest);
    }
    if (nodes.length === 0) return false;
    const oldIsPowerOfTwo = (oldSize & (oldSize - 1)) === 0;
    const proof: Uint8Array[] = oldIsPowerOfTwo ? [oldDigest, ...nodes] : nodes.slice();
    let first = oldSize - 1;
    let last = newSize - 1;
    while (first & 1) {
      first >>= 1;
      last >>= 1;
    }
    let oldRunning = proof[0];
    let newRunning = proof[0];
    for (let i = 1; i < proof.length; i++) {
      const node = proof[i];
      if (last === 0) return false;
      if ((first & 1) === 1 || first === last) {
        oldRunning = await nodeHash(subtle, node, oldRunning);
        newRunning = await nodeHash(subtle, node, newRunning);
        while (first !== 0 && (first & 1) === 0) {
          first >>= 1;
          last >>= 1;
        }
      } else {
        newRunning = await nodeHash(subtle, newRunning, node);
      }
      first >>= 1;
      last >>= 1;
    }
    return (
      last === 0 &&
      bytesToHex(oldRunning) === bytesToHex(oldDigest) &&
      bytesToHex(newRunning) === bytesToHex(newDigest)
    );
  } catch {
    return false;
  }
}
