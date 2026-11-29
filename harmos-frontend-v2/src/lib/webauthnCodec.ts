// WebAuthn wire codec. py_webauthn speaks base64url JSON; the browser API speaks
// ArrayBuffers; the backend stores credential ids as hex. Three representations
// of the same bytes — every conversion is explicit here and unit tested, because
// a silent mix-up produces a ceremony that fails with an opaque server error.

// Backed by a plain ArrayBuffer, not ArrayBufferLike: the WebAuthn DOM types
// require BufferSource, which a possibly-shared buffer does not satisfy.
export function b64uToBytes(s: string): Uint8Array<ArrayBuffer> {
  const pad = s.length % 4 === 0 ? "" : "=".repeat(4 - (s.length % 4));
  const bin = atob(s.replace(/-/g, "+").replace(/_/g, "/") + pad);
  const out = new Uint8Array(new ArrayBuffer(bin.length));
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

export function bytesToB64u(b: ArrayBuffer | Uint8Array): string {
  const u = b instanceof Uint8Array ? b : new Uint8Array(b);
  let bin = "";
  for (const x of u) bin += String.fromCharCode(x);
  return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

export function bytesToHex(b: ArrayBuffer | Uint8Array): string {
  const u = b instanceof Uint8Array ? b : new Uint8Array(b);
  return Array.from(u, (x) => x.toString(16).padStart(2, "0")).join("");
}

/** The options the server sent, with every buffer field turned back into bytes. */
export function decodeRequestOptions(pk: Record<string, unknown>): PublicKeyCredentialRequestOptions {
  const o = pk as Record<string, unknown>;
  const allow = Array.isArray(o.allowCredentials) ? o.allowCredentials : [];
  return {
    ...o,
    challenge: b64uToBytes(String(o.challenge)),
    allowCredentials: allow.map((c) => {
      const d = c as Record<string, unknown>;
      // Built field by field: spreading an unknown record erases `type`, and a
      // descriptor without it is not a descriptor the browser will accept.
      const desc: PublicKeyCredentialDescriptor = {
        id: b64uToBytes(String(d.id)),
        type: (d.type ?? "public-key") as PublicKeyCredentialType,
      };
      if (Array.isArray(d.transports)) desc.transports = d.transports as AuthenticatorTransport[];
      return desc;
    }),
  } as PublicKeyCredentialRequestOptions;
}

/** The assertion, in the base64url JSON form py_webauthn verifies. */
export function encodeAssertion(cred: PublicKeyCredential): Record<string, unknown> {
  const r = cred.response as AuthenticatorAssertionResponse;
  return {
    id: cred.id,
    rawId: bytesToB64u(cred.rawId),
    type: cred.type,
    response: {
      clientDataJSON: bytesToB64u(r.clientDataJSON),
      authenticatorData: bytesToB64u(r.authenticatorData),
      signature: bytesToB64u(r.signature),
      userHandle: r.userHandle ? bytesToB64u(r.userHandle) : null,
    },
  };
}
