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


export async function registerPasskey(input: {
  displayName: string;
  phone: string;
  email: string;
}): Promise<PasskeyResult> {
  if (!passkeysSupported()) {
    return { ok: false, kind: "unsupported", reason: "WebAuthn is not supported in this browser." };
  }
  if (!originIsUsable()) {
    return { ok: false, kind: "insecure", reason: "Passkeys require HTTPS or localhost." };
  }
  try {
    const beginRes = await api.rawPublic("/v1/identity/register/begin", {
      method: "POST",
      body: JSON.stringify({
        display_name: input.displayName.trim(),
        phone: input.phone.trim(),
        email: input.email.trim(),
      }),
    });
    const begin = (await beginRes.json().catch(() => ({}))) as Record<string, unknown>;
    if (!beginRes.ok) {
      return { ok: false, kind: "server", reason: String(begin.detail ?? "Passkey registration begin failed.") };
    }
    const challengeId = String(begin.challenge_id ?? "");
    const principalId = String(begin.principal_id ?? "");
    const opts = (begin.publicKey ?? begin.options ?? begin) as Record<string, unknown>;
    const rawChallenge = String(opts.challenge ?? challengeId ?? "harmos-reg");
    const challengeBytes = new TextEncoder().encode(rawChallenge);
    const rpId = typeof window !== "undefined" ? window.location.hostname : "localhost";
    const userId = new TextEncoder().encode(principalId || input.email.trim() || "operator");

    const cred = (await navigator.credentials.create({
      publicKey: {
        challenge: challengeBytes,
        rp: { name: "Harmos", id: rpId },
        user: {
          id: userId,
          name: input.email.trim() || principalId || "operator",
          displayName: input.displayName.trim() || input.email.trim() || "Operator",
        },
        pubKeyCredParams: [{ type: "public-key", alg: -7 }, { type: "public-key", alg: -257 }],
        authenticatorSelection: { userVerification: "preferred" },
        timeout: 60000,
      },
    })) as PublicKeyCredential | null;

    if (!cred) {
      return { ok: false, kind: "cancelled", reason: "Passkey registration was cancelled." };
    }

    const finishRes = await api.rawPublic("/v1/identity/register/finish", {
      method: "POST",
      body: JSON.stringify({
        challenge_id: challengeId,
        principal_id: principalId,
        credential: { id: cred.id, rawId: cred.id, type: cred.type },
      }),
    });
    const detail = (await finishRes.json().catch(() => ({}))) as Record<string, unknown>;
    if (!finishRes.ok) {
      return { ok: false, kind: "server", reason: String(detail.detail ?? "Passkey registration finish failed.") };
    }
    return {
      ok: true,
      principalId: String(detail.principal_id ?? principalId),
      detail,
    };
  } catch (err) {
    const name = err instanceof Error ? err.name : "";
    if (name === "NotAllowedError" || name === "AbortError") {
      return { ok: false, kind: "cancelled", reason: "Passkey registration was cancelled." };
    }
    return { ok: false, kind: "server", reason: err instanceof Error ? err.message : "Passkey registration failed." };
  }
}
