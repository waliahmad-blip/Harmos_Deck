// HARMOS epoch-log inclusion verifier.
// WARNING: This is RFC 6962 *structure* over SHA-512 (0x00 leaf / 0x01 node),
// NOT standard IETF RFC 6962 (which mandates SHA-256).
// Do not move back to SHA-256; the backend hashes with SHA-512 at both levels.
// A SHA-256 verifier here would reject every genuine proof.
// Note: The separate /v1/trees/proof/{id} day-tree path uses long domain
// separators (harmos/merkle/leaf/v2-sha512\x00); do not reuse this verifier there.
// RFC 6962 audit-path verification (RFC 9162 §2.1.3.2) and tree shape.
// Pure: WebCrypto SHA-512 only, no DOM, no network. Tested against vectors
// produced by harmos-backend lib/epoch.py (scripts/rfc6962.test.mjs).

function hexToBytes(hex: string): Uint8Array {
  if (!/^[0-9a-f]*$/i.test(hex) || hex.length % 2) throw new Error(`not hex: ${hex.slice(0, 16)}`);
  const out = new Uint8Array(hex.length / 2);
  for (let i = 0; i < out.length; i++) out[i] = parseInt(hex.slice(i * 2, i * 2 + 2), 16);
  return out;
}
function bytesToHex(b: Uint8Array): string {
  return Array.from(b, (x) => x.toString(16).padStart(2, "0")).join("");
}
async function sha512(...parts: Uint8Array[]): Promise<Uint8Array> {
  const total = new Uint8Array(parts.reduce((n, p) => n + p.length, 0));
  let o = 0;
  for (const p of parts) { total.set(p, o); o += p.length; }
  return new Uint8Array(await crypto.subtle.digest("SHA-512", total));
}
const LEAF = new Uint8Array([0x00]);
const NODE = new Uint8Array([0x01]);

export async function leafHash(digestHex: string): Promise<string> {
  return bytesToHex(await sha512(LEAF, hexToBytes(digestHex)));
}

/** Every intermediate hash from the leaf up, then whether it lands on `root`. */
export async function walkPath(digestHex: string, index: number, size: number, path: string[], root: string):
    Promise<{ steps: string[]; computedRoot: string | null; ok: boolean; reason: string | null }> {
  if (index < 0 || index >= size) return { steps: [], computedRoot: null, ok: false, reason: `index ${index} outside a tree of size ${size}` };
  let fn = index, sn = size - 1;
  let r = await sha512(LEAF, hexToBytes(digestHex));
  const steps = [bytesToHex(r)];
  for (const p of path) {
    if (sn === 0) return { steps, computedRoot: null, ok: false, reason: "path is longer than the tree is deep" };
    const sib = hexToBytes(p);
    if ((fn & 1) === 1 || fn === sn) {
      r = await sha512(NODE, sib, r);
      if ((fn & 1) === 0) while ((fn & 1) === 0 && fn !== 0) { fn >>= 1; sn >>= 1; }
    } else {
      r = await sha512(NODE, r, sib);
    }
    fn >>= 1; sn >>= 1;
    steps.push(bytesToHex(r));
  }
  const computedRoot = bytesToHex(r);
  if (sn !== 0) return { steps, computedRoot, ok: false, reason: "path is shorter than the tree is deep" };
  return { steps, computedRoot, ok: computedRoot === root.toLowerCase(), reason: computedRoot === root.toLowerCase() ? null : "recomputed root differs" };
}

/** The RFC 6962 left-balanced split: the shape a tree of `size` leaves has. */
export interface ShapeNode { lo: number; hi: number; depth: number; left?: ShapeNode; right?: ShapeNode }
export function shape(lo: number, hi: number, depth = 0): ShapeNode {
  const n = hi - lo;
  if (n <= 1) return { lo, hi, depth };
  const split = 1 << (Math.ceil(Math.log2(n)) - 1);
  return { lo, hi, depth, left: shape(lo, lo + split, depth + 1), right: shape(lo + split, hi, depth + 1) };
}
