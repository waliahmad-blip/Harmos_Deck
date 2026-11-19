export const MLDSA87_PUBLIC_KEY_HEX_LEN: number;
export const MLDSA87_SIGNATURE_HEX_LEN: number;
export interface AkpJwk { kty: "AKP"; alg: "ML-DSA-87"; pub: string; }
export function isMldsaPublicKeyHex(value: unknown): boolean;
export function isMldsaSignatureHex(value: unknown): boolean;
export function hexToBytes(hex: string): Uint8Array;
export function bytesToBase64Url(bytes: Uint8Array): string;
export function akpJwk(publicKeyHex: string): AkpJwk;
