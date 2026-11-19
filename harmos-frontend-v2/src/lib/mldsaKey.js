export const MLDSA87_PUBLIC_KEY_HEX_LEN = 5184;
export const MLDSA87_SIGNATURE_HEX_LEN = 9254;

export function isMldsaPublicKeyHex(value) {
  return typeof value === "string" && /^[0-9a-f]{5184}$/.test(value);
}

export function isMldsaSignatureHex(value) {
  return typeof value === "string" && /^[0-9a-f]{9254}$/.test(value);
}

export function hexToBytes(hex) {
  if (typeof hex !== "string" || hex.length % 2 !== 0 || !/^[0-9a-fA-F]*$/.test(hex)) {
    throw new Error("invalid hex");
  }
  const out = new Uint8Array(hex.length / 2);
  for (let i = 0; i < out.length; i++) out[i] = parseInt(hex.slice(i * 2, i * 2 + 2), 16);
  return out;
}

export function bytesToBase64Url(bytes) {
  let base64;
  if (typeof btoa === "function") {
    let bin = "";
    for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
    base64 = btoa(bin);
  } else {
    base64 = Buffer.from(bytes).toString("base64");
  }
  return base64.replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

export function akpJwk(publicKeyHex) {
  if (!isMldsaPublicKeyHex(publicKeyHex)) {
    throw new Error("public_key_hex must be exactly 5184 lowercase hex (ML-DSA-87, FIPS 204)");
  }
  return { kty: "AKP", alg: "ML-DSA-87", pub: bytesToBase64Url(hexToBytes(publicKeyHex)) };
}
