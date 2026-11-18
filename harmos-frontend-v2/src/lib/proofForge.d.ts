export const FORGE_LEAF_TAG: string;
export const FORGE_NODE_TAG: string;
export interface MerkleTree {
  levels: Uint8Array[][];
  root: Uint8Array | null;
}
export interface ProofStep {
  promote?: boolean;
  hex?: string;
  position?: "left" | "right";
}
export function sha512(bytes: Uint8Array): Promise<Uint8Array>;
export function toHex(bytes: Uint8Array): string;
export function fromHex(hex: string): Uint8Array;
export function leafDigest(text: string): Promise<Uint8Array>;
export function nodeDigest(left: Uint8Array, right: Uint8Array): Promise<Uint8Array>;
export function buildTree(inputs: string[]): Promise<MerkleTree>;
export function proofFor(levels: Uint8Array[][], index: number): ProofStep[];
export function verifyProof(leafText: string, proof: ProofStep[], rootHex: string): Promise<boolean>;
