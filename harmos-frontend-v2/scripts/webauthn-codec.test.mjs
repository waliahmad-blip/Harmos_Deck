import test from "node:test";
import assert from "node:assert/strict";
import { b64uToBytes, bytesToB64u, bytesToHex, decodeRequestOptions, encodeAssertion } from "../src/lib/webauthnCodec.ts";

test("base64url round-trips every byte value", () => {
  const all = Uint8Array.from({ length: 256 }, (_, i) => i);
  assert.deepEqual(b64uToBytes(bytesToB64u(all)), all);
});

test("base64url carries no padding and no + or /", () => {
  const s = bytesToB64u(Uint8Array.from([251, 255, 190, 63]));
  assert.ok(!/[+/=]/.test(s), s);
  assert.deepEqual(b64uToBytes(s), Uint8Array.from([251, 255, 190, 63]));
});

test("an unpadded challenge decodes to the same bytes the server signed", () => {
  // py_webauthn emits unpadded base64url; a naive atob would throw or misalign.
  const raw = Uint8Array.from([1, 2, 3, 4, 5]);
  const wire = bytesToB64u(raw);
  assert.equal(wire.length % 4, 3); // 5 bytes -> 7 chars, so three past a quartet
  assert.deepEqual(b64uToBytes(wire), raw);
});

test("hex is what the backend looks the credential up by", () => {
  assert.equal(bytesToHex(Uint8Array.from([0, 15, 16, 255])), "000f10ff");
});

test("request options decode challenge and every allowCredentials id", () => {
  const ch = bytesToB64u(Uint8Array.from([9, 8, 7]));
  const id = bytesToB64u(Uint8Array.from([1, 2]));
  const o = decodeRequestOptions({ challenge: ch, allowCredentials: [{ id, type: "public-key" }], timeout: 60000 });
  assert.deepEqual(new Uint8Array(o.challenge), Uint8Array.from([9, 8, 7]));
  assert.deepEqual(new Uint8Array(o.allowCredentials[0].id), Uint8Array.from([1, 2]));
  assert.equal(o.timeout, 60000, "non-buffer fields survive untouched");
});

test("absent allowCredentials is tolerated, not invented", () => {
  const o = decodeRequestOptions({ challenge: bytesToB64u(Uint8Array.from([1])) });
  assert.deepEqual(o.allowCredentials, []);
});

test("the assertion encodes every buffer and keeps a null userHandle null", () => {
  const buf = (n) => Uint8Array.from([n]).buffer;
  const cred = {
    id: "abc", rawId: buf(1), type: "public-key",
    response: { clientDataJSON: buf(2), authenticatorData: buf(3), signature: buf(4), userHandle: null },
  };
  const e = encodeAssertion(cred);
  assert.equal(e.rawId, bytesToB64u(new Uint8Array([1])));
  assert.equal(e.response.userHandle, null);
  assert.equal(e.response.signature, bytesToB64u(new Uint8Array([4])));
});
