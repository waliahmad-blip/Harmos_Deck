// The passkey ceremony the deck describes in prose but never performed.
// begin -> navigator.credentials.get -> finish. Nothing is simulated: if the
// browser cannot do WebAuthn, or the principal has no credential, or the user
// dismisses the prompt, the caller is told exactly that and no session is made.
import { api } from "./api";
import { HarmosApiError } from "./apiError.js";
import { decodeRequestOptions, encodeAssertion, bytesToHex } from "./webauthnCodec";

export type PasskeyFailure = "unsupported" | "insecure" | "no-credential" | "cancelled" | "server" | "network";
export type PasskeyResult =
  | { ok: true; principalId: string; detail: Record<string, unknown> }
  | { ok: false; kind: PasskeyFailure; reason: string };

export function passkeysSupported(): boolean {
  return typeof window !== "undefined"
    && typeof window.PublicKeyCredential !== "undefined"
    && typeof navigator !== "undefined"
    && !!navigator.credentials?.get;
}

/** WebAuthn refuses to run on an insecure origin. Say so before the prompt fails. */
export function originIsUsable(): boolean {
  if (typeof location === "undefined") return false;
  return location.protocol === "https:" || ["localhost", "127.0.0.1", "[::1]"].includes(location.hostname);
}

const fail = (kind: PasskeyFailure, reason: string): PasskeyResult => ({ ok: false, kind, reason });

export async function signInWithPasskey(principalId: string): Promise<PasskeyResult> {
  const id = principalId.trim();
  if (!id) return fail("server", "A principal id is required.");
  if (!passkeysSupported()) return fail("unsupported", "This browser cannot perform a WebAuthn ceremony. Use a token sign-in instead.");
  if (!originIsUsable()) return fail("insecure", "Passkeys need HTTPS or localhost. This origin cannot run the ceremony.");

  let challengeId: string;
  let publicKey: PublicKeyCredentialRequestOptions;
  try {
    const r = await api.request<{ challenge_id: string; publicKey: Record<string, unknown> }>(
      "/v1/identity/login/begin", { method: "POST", body: JSON.stringify({ principal_id: id }) });
    if (!r?.challenge_id || !r?.publicKey) return fail("server", "The server did not issue a usable challenge.");
    challengeId = r.challenge_id;
    publicKey = decodeRequestOptions(r.publicKey);
  } catch (err) {
    if (err instanceof HarmosApiError) {
      const detail = err.message || "";
      if (/no live credential/i.test(detail)) {
        return fail("no-credential", `${id} has no registered passkey. Register one, or sign in with a token.`);
      }
      return fail("server", detail || `The server refused the ceremony (${err.status}).`);
    }
    return fail("network", `Could not reach the identity service (${err instanceof Error ? err.message : "no response"}).`);
  }

  let cred: PublicKeyCredential | null;
  try {
    cred = await navigator.credentials.get({ publicKey }) as PublicKeyCredential | null;
  } catch (err) {
    const name = err instanceof Error ? err.name : "";
    if (name === "NotAllowedError") return fail("cancelled", "The passkey prompt was dismissed or timed out. Nothing was signed.");
    if (name === "InvalidStateError") return fail("no-credential", "No matching passkey is present on this device.");
    return fail("unsupported", `The authenticator could not be used (${name || "unknown error"}).`);
  }
  if (!cred) return fail("cancelled", "No assertion was produced. Nothing was signed.");

  try {
    // The backend looks the credential up by its HEX id, while the browser
    // hands back base64url. Sending the wrong representation yields an opaque
    // "unknown credential", so the conversion is explicit.
    const detail = await api.request<Record<string, unknown>>("/v1/identity/login/finish", {
      method: "POST",
      body: JSON.stringify({
        challenge_id: challengeId,
        credential_id: bytesToHex(cred.rawId),
        credential: encodeAssertion(cred),
      }),
    });
    return { ok: true, principalId: id, detail: detail ?? {} };
  } catch (err) {
    if (err instanceof HarmosApiError) {
      const detail = err.message || "";
      return fail("server", detail || `The assertion was rejected (${err.status}).`);
    }
    return fail("network", "The assertion could not be delivered. No session was created.");
  }
}
