// Seal events as the UI can honestly know them. The identity service appends
// CREDENTIAL_USED through SealWriter, but no read endpoint exposes seal_events,
// so an event observed at the ceremony is labelled as such — never as a ledger read.

export type SealSource = "ceremony" | "ledger";

export interface SealEvent {
  event_type: string;
  actor_id?: string;
  credential_id?: string;
  principal_id?: string;
  occurred_at?: number | string;
  payload_hash?: string;
  prev_hash?: string;
  source: SealSource;
}

export function eventTone(t: string): "good" | "warn" | "bad" | "info" {
  const v = String(t ?? "").toUpperCase();
  if (v.includes("REVOK") || v.includes("FAIL") || v.includes("DENIED")) return "bad";
  if (v.includes("REGISTER") || v.includes("ISSUED") || v.includes("CREATED")) return "info";
  if (v.includes("USED") || v.includes("VERIFIED") || v.includes("SEALED")) return "good";
  return "warn";
}

/** CREDENTIAL_USED is an assertion counter advancing, not a new credential. */
export function eventMeaning(t: string): string {
  switch (String(t ?? "").toUpperCase()) {
    case "CREDENTIAL_USED":
      return "A passkey assertion was verified and the credential's signature counter advanced.";
    case "CREDENTIAL_REGISTERED":
      return "A new public-key credential was bound to this principal.";
    case "CREDENTIAL_REVOKED":
      return "This credential can no longer authenticate.";
    default:
      return "A state transition was sealed by the issuing service.";
  }
}

export const shortId = (s: string | undefined, n = 20): string => {
  const v = String(s ?? "");
  return v.length > n ? `${v.slice(0, n)}…` : v;
};

export function sealAge(v: number | string | undefined, now = Date.now()): string {
  if (v === undefined || v === null || v === "") return "";
  const ms = typeof v === "number" ? v * 1000 : Date.parse(v);
  if (!Number.isFinite(ms)) return "";
  const s = Math.max(0, Math.round((now - ms) / 1000));
  if (s < 60) return `${s}s ago`;
  if (s < 3600) return `${Math.floor(s / 60)}m ago`;
  return `${Math.floor(s / 3600)}h ago`;
}
