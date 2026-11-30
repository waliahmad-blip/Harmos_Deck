// Pure refusal classification for WebAuthn ceremonies. Dependency-free: plain
// `node --test` loads it. A refusal is never rendered as success, and a stale
// 401 is named as stale state — not as a wrong display name.
export interface Refusal {
  code: string; headline: string; detail: string; action: string;
  retryable: boolean; announce: string;
}
function mk(code: string, headline: string, detail: string, action: string, retryable: boolean): Refusal {
  return { code, headline, detail, action, retryable, announce: headline + ". " + detail };
}
export function ceremonyRefusal(status: unknown, detail?: unknown): Refusal {
  const n = typeof status === "number" ? status : Number(status);
  const served = typeof detail === "string" && detail.trim() ? detail.trim().slice(0, 240) : "";
  if (n === 401) return mk("stale_state", "Browser state is stale",
    "The gateway refused this ceremony. Reload so the page picks up the current build, then try again. Your display name was not the problem.",
    "RELOAD & RETRY", true);
  if (n === 409) return mk("already_registered", "Already registered",
    served || "This device or identity already holds a credential. Sign in instead of enroling again.",
    "SIGN IN", false);
  if (n === 422) return mk("invalid_input", "Check the form",
    served || "The gateway rejected the submitted fields. A display name is required; phone and email are optional.",
    "EDIT FIELDS", false);
  if (n === 503) return mk("signer_unavailable", "Signer unavailable",
    served || "The signing service is not ready. Nothing was recorded. Try again shortly.",
    "RETRY", true);
  if (!Number.isFinite(n) || n === 0) return mk("unreachable", "Gateway unreachable",
    "No response from the gateway. Nothing was recorded. Check the connection and retry.",
    "RETRY", true);
  if (n >= 500) return mk("server_error", "Gateway error",
    served || ("The gateway failed with HTTP " + n + ". Nothing was recorded."), "RETRY", true);
  return mk("refused", "Refused by the gateway",
    served || ("The gateway refused this ceremony with HTTP " + n + "."), "RETRY", false);
}
