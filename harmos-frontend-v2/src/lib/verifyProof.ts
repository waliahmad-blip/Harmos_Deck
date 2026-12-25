// src/lib/verifyProof.ts
// Pure helpers behind the receipt proof chain. No DOM, no fetch, no api.ts.
//
// The browser cannot verify ML-DSA-87 (4,627-byte signatures against
// 2,592-byte public keys), so signature validity is reported by the
// backend; only the Merkle path is re-computed here, with WebCrypto.
// Every user-facing string in this module arrives through ChainCopy.

export const DOMAIN_LEAF = new TextEncoder().encode("harmos/merkle/leaf/v2-sha512\x00");
export const DOMAIN_NODE = new TextEncoder().encode("harmos/merkle/node/v2-sha512\x00");
export const DOMAIN_EMPTY = new TextEncoder().encode("harmos/merkle/empty/v2-sha512\x00");
export const SIG_HEX_LEN = 9254;
export const PK_HEX_LEN = 5184;

const DIGEST_BYTES = 64;
const REQUIRED_ALGORITHM = 'sha512';

/**
 * The digest algorithm a proof must declare before any fingerprint, path or
 * root is recomputed. An absent declaration is a refusal, never a default:
 * a proof that does not name its digest cannot be checked against one we
 * assumed on its behalf.
 */
export function algorithmAcceptable(algorithm: string | null | undefined): boolean {
  if (typeof algorithm !== 'string') return false;
  const token = algorithm.trim().toLowerCase();
  if (token.length === 0) return false;
  return token === REQUIRED_ALGORITHM;
}

/**
 * A declared algorithm that is not SHA-512 is a refusal: the recomputation
 * below is SHA-512 with fixed v2 domain tags, so a foreign declaration means
 * this verifier is being asked to check something it does not implement.
 *
 * An undeclared algorithm is not treated as agreement. The receipt schema
 * does not yet carry the field, so the binding rests on the fixed
 * harmos/merkle/leaf/v2-sha512 domain tag and the enforced 64-byte digest
 * width, and the step says so instead of claiming a declaration it never saw.
 */
export function algorithmForeign(algorithm: string | null | undefined): boolean {
  if (typeof algorithm !== 'string') return false;
  const token = algorithm.trim().toLowerCase();
  if (token.length === 0) return false;
  return token !== REQUIRED_ALGORITHM;
}

export const SIGNATURE_WIDTH_REFUSAL_DETAIL =
  'The signature or public key is not the exact ML-DSA-87 hex width this verifier requires, so the signature is refused before any verdict is reported.';

export const SIGNATURE_SERVER_ONLY_DETAIL =
  'The gateway reported this signature as verified. No signature or public key hex was supplied with the proof, so this browser did not check the ML-DSA-87 widths itself.';

export const ALGORITHM_UNDECLARED_DETAIL =
  'The receipt does not declare a digest algorithm. The path is recomputed with the fixed v2 SHA-512 domain tag and a 64-byte digest width, which is what binds it here.';

export function algorithmRefusalDetail(algorithm: string | null | undefined): string {
  if (typeof algorithm !== 'string' || algorithm.trim().length === 0) {
    return 'The proof does not declare a digest algorithm. Verification refuses rather than assuming one.';
  }
  return 'The proof declares digest algorithm ' + algorithm.trim() + '. This verifier recomputes SHA-512 only, so it refuses.';
}
const HEX_CHARS = '0123456789abcdef';

export type StepId = 'receipt' | 'signature' | 'fingerprint' | 'path' | 'root' | 'block';
export type StepState = 'done' | 'not-yet' | 'failed';
export type StepProvenance = 'local' | 'server';

export interface ChainStep {
  id: StepId;
  state: StepState;
  provenance: StepProvenance;
  detail: string;
}

export type AnchorState =
  | { kind: 'valid'; blockHeight: number }
  | { kind: 'pending' }
  | { kind: 'invalid'; failedStep: StepId }
  | { kind: 'unavailable'; reason: string };

export interface StepCopy {
  label: string;
  doneDetail: string;
  notYetDetail: string;
  failedDetail: string;
}

export interface ChainCopy {
  steps: Readonly<Record<StepId, StepCopy>>;
  stateLabel: Readonly<Record<StepState, string>>;
  provenanceLabel: Readonly<Record<StepProvenance, string>>;
  stoppedDetail: string;
  anchorReasons: Readonly<{
    noReceipt: string;
    signatureUnknown: string;
    pathNotComputed: string;
    rootMissing: string;
  }>;
}

export interface ChainInput {
  hasReceipt: boolean;
  digestAlgorithm?: string | null;
  signatureHex?: string | null;
  publicKeyHex?: string | null;
  signatureOk: boolean | null;
  fingerprint: string | null;
  pathChecked: boolean | null;
  root: string | null;
  blockHeight: number | null;
}

function hexNibble(code: number): number {
  if (code >= 48 && code <= 57) {
    return code - 48;
  }
  if (code >= 97 && code <= 102) {
    return code - 87;
  }
  if (code >= 65 && code <= 70) {
    return code - 55;
  }
  return -1;
}

function hexToBytes(hex: string): Uint8Array<ArrayBuffer> | null {
  if (hex.length === 0 || hex.length % 2 !== 0) {
    return null;
  }
  const out = new Uint8Array(hex.length / 2);
  for (let index = 0; index < hex.length; index += 2) {
    const high = hexNibble(hex.charCodeAt(index));
    const low = hexNibble(hex.charCodeAt(index + 1));
    if (high < 0 || low < 0) {
      return null;
    }
    out[index / 2] = (high << 4) | low;
  }
  return out;
}

function bytesToHex(bytes: Uint8Array): string {
  let hex = '';
  for (const byte of bytes) {
    hex += HEX_CHARS.charAt(byte >>> 4) + HEX_CHARS.charAt(byte & 0x0f);
  }
  return hex;
}

async function sha512(
  subtle: SubtleCrypto,
  data: Uint8Array<ArrayBuffer>,
): Promise<Uint8Array<ArrayBuffer>> {
  const digest = await subtle.digest('SHA-512', data);
  return new Uint8Array(digest);
}

function concatBytes(...parts: readonly Uint8Array<ArrayBuffer>[]): Uint8Array<ArrayBuffer> {
  let total = 0;
  for (const part of parts) total += part.length;
  const out = new Uint8Array(total);
  let offset = 0;
  for (const part of parts) { out.set(part, offset); offset += part.length; }
  return out;
}

function isHexOfLength(value: string, expectedLength: number): boolean {
  if (value.length !== expectedLength) {
    return false;
  }
  for (let index = 0; index < value.length; index += 1) {
    if (hexNibble(value.charCodeAt(index)) < 0) {
      return false;
    }
  }
  return true;
}

/**
 * Fills {token} placeholders in a copy string. Unknown tokens are left
 * untouched, so a copy typo can never blank out a message.
 */
export function interpolate(
  template: string,
  values: Readonly<Record<string, string>>,
): string {
  return template.replace(/\{(\w+)\}/g, (match: string, key: string): string => {
    const replacement = values[key];
    return replacement === undefined ? match : replacement;
  });
}

/**
 * The strongest local statement available about the signature: the browser
 * cannot verify ML-DSA-87, so this confirms only that the reported
 * signature and public key have the exact hex shapes HARMOS uses
 * (9,254 and 5,184 characters). It says nothing about validity.
 */
export function signatureLengthsValid(sigHex: string, pkHex: string): boolean {
  return isHexOfLength(sigHex, SIG_HEX_LEN) && isHexOfLength(pkHex, PK_HEX_LEN);
}

/**
 * Re-computes the HARMOS v2 SHA-512 Merkle path from one receipt digest up
 * to the expected root using NUL-terminated domain tags (DOMAIN_LEAF / DOMAIN_NODE;
 * empty trees hash DOMAIN_EMPTY, never empty bytes).
 * HARMOS inclusion paths list each level's sibling hash with the running
 * digest always as the left operand.
 *
 * Returns null when this browser has no WebCrypto, meaning the
 * re-computation could not run — never a verdict about the receipt.
 * Returns false for malformed hex, a wrong digest length, or a sibling of
 * the wrong length.
 */
export async function verifyMerklePath(
  receiptDigestHex: string,
  pathHex: readonly string[],
  expectedRootHex: string,
): Promise<boolean | null> {
  const subtle = globalThis.crypto?.subtle ?? null;
  if (subtle === null) {
    return null;
  }
  const leaf = hexToBytes(receiptDigestHex);
  if (leaf === null || leaf.length !== DIGEST_BYTES) {
    return false;
  }
  const expectedRoot = hexToBytes(expectedRootHex);
  if (expectedRoot === null || expectedRoot.length !== DIGEST_BYTES) {
    return false;
  }
  const siblings: Uint8Array<ArrayBuffer>[] = [];
  for (const siblingHex of pathHex) {
    const sibling = hexToBytes(siblingHex);
    if (sibling === null || sibling.length !== DIGEST_BYTES) {
      return false;
    }
    siblings.push(sibling);
  }

  let current = await sha512(subtle, concatBytes(DOMAIN_LEAF, leaf));
  for (const sibling of siblings) {
    current = await sha512(
      subtle,
      concatBytes(DOMAIN_NODE, current, sibling),
    );
  }
  return bytesToHex(current) === expectedRootHex.toLowerCase();
}

function stepDetail(
  state: StepState,
  step: Readonly<StepCopy>,
  values?: Readonly<Record<string, string>>,
): string {
  const template =
    state === 'done'
      ? step.doneDetail
      : state === 'failed'
        ? step.failedDetail
        : step.notYetDetail;
  return values === undefined ? template : interpolate(template, values);
}

/**
 * Builds the six chain rows. A step whose predecessor failed is shown as
 * not checked (with the shared stopped detail) rather than pretending to
 * have run. The receipt, signature, fingerprint and block steps are
 * server-verdict steps; the path and root steps are what this browser
 * re-computes itself.
 */
export function buildChain(input: ChainInput, copy: ChainCopy): ChainStep[] {
  const steps: ChainStep[] = [];
  let blocked = false;

  const receiptState: StepState = input.hasReceipt ? 'done' : 'failed';
  steps.push({
    id: 'receipt',
    state: receiptState,
    provenance: 'server',
    detail: stepDetail(receiptState, copy.steps.receipt),
  });
  blocked = blocked || receiptState === 'failed';

  const sigHexPresent = typeof input.signatureHex === 'string' && input.signatureHex.length > 0;
  const pkHexPresent = typeof input.publicKeyHex === 'string' && input.publicKeyHex.length > 0;
  const sigLocal = sigHexPresent && pkHexPresent;
  const sigWidthsOk = sigLocal
    ? signatureLengthsValid(input.signatureHex as string, input.publicKeyHex as string)
    : null;
  const signatureState: StepState = blocked
    ? 'not-yet'
    : sigWidthsOk === false
      ? 'failed'
      : input.signatureOk === true
        ? 'done'
        : input.signatureOk === false
          ? 'failed'
          : 'not-yet';
  steps.push({
    id: 'signature',
    state: signatureState,
    provenance: 'server',
    detail: blocked
      ? copy.stoppedDetail
      : sigWidthsOk === false
        ? SIGNATURE_WIDTH_REFUSAL_DETAIL
        : signatureState === 'done' && !sigLocal
          ? SIGNATURE_SERVER_ONLY_DETAIL
          : stepDetail(signatureState, copy.steps.signature),
  });
  blocked = blocked || signatureState === 'failed';

  const algoOk = algorithmAcceptable(input.digestAlgorithm);
  const algoUndeclared = !algoOk && !algorithmForeign(input.digestAlgorithm);
  const fingerprintState: StepState = blocked
    ? 'not-yet'
    : algorithmForeign(input.digestAlgorithm)
      ? 'failed'
      : input.fingerprint === null
        ? 'failed'
        : 'done';
  steps.push({
    id: 'fingerprint',
    state: fingerprintState,
    provenance: 'server',
    detail: algorithmForeign(input.digestAlgorithm)
      ? algorithmRefusalDetail(input.digestAlgorithm)
      : blocked
        ? copy.stoppedDetail
        : fingerprintState === 'done' && algoUndeclared
          ? ALGORITHM_UNDECLARED_DETAIL
          : stepDetail(fingerprintState, copy.steps.fingerprint, {
              fingerprint: input.fingerprint ?? '',
            }),
  });
  blocked = blocked || fingerprintState === 'failed';

  const pathState: StepState = blocked
    ? 'not-yet'
    : input.pathChecked === true
      ? 'done'
      : input.pathChecked === false
        ? 'failed'
        : 'not-yet';
  steps.push({
    id: 'path',
    state: pathState,
    provenance: 'local',
    detail: blocked ? copy.stoppedDetail : stepDetail(pathState, copy.steps.path),
  });
  blocked = blocked || pathState === 'failed';

  const rootState: StepState = blocked
    ? 'not-yet'
    : input.pathChecked === true && input.root !== null
      ? 'done'
      : 'not-yet';
  steps.push({
    id: 'root',
    state: rootState,
    provenance: 'local',
    detail: blocked
      ? copy.stoppedDetail
      : stepDetail(rootState, copy.steps.root, {
          root: input.root === null ? '' : input.root.slice(0, 16),
        }),
  });

  // No block yet means "not yet confirmed in a Bitcoin block" — a normal
  // waiting state, never a failure, so this step has no failed branch.
  const blockState: StepState = blocked
    ? 'not-yet'
    : input.blockHeight === null
      ? 'not-yet'
      : 'done';
  steps.push({
    id: 'block',
    state: blockState,
    provenance: 'server',
    detail: blocked
      ? copy.stoppedDetail
      : stepDetail(blockState, copy.steps.block, {
          blockHeight: input.blockHeight === null ? '' : String(input.blockHeight),
        }),
  });

  return steps;
}

/**
 * Turns the chain input into the overall anchor verdict. Checks run in the
 * same order as the chain rows, so the step named on invalid always
 * matches the row shown as failed.
 */
export function resolveAnchorState(input: ChainInput, copy: ChainCopy): AnchorState {
  if (input.hasReceipt && algorithmForeign(input.digestAlgorithm)) {
    return { kind: 'invalid', failedStep: 'fingerprint' };
  }
  if (!input.hasReceipt) {
    return { kind: 'unavailable', reason: copy.anchorReasons.noReceipt };
  }
  if (input.signatureOk === false) {
    return { kind: 'invalid', failedStep: 'signature' };
  }
  if (input.fingerprint === null) {
    return { kind: 'invalid', failedStep: 'fingerprint' };
  }
  if (input.pathChecked === false) {
    return { kind: 'invalid', failedStep: 'path' };
  }
  if (input.pathChecked === null) {
    return { kind: 'unavailable', reason: copy.anchorReasons.pathNotComputed };
  }
  if (input.signatureOk === null) {
    return { kind: 'unavailable', reason: copy.anchorReasons.signatureUnknown };
  }
  if (input.root === null) {
    return { kind: 'unavailable', reason: copy.anchorReasons.rootMissing };
  }
  if (input.blockHeight === null) {
    return { kind: 'pending' };
  }
  return { kind: 'valid', blockHeight: input.blockHeight };
}
