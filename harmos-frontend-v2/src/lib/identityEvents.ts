// Pure identity-event ledger core. Dependency-free: plain node --test loads it.
// Doctrine: a ledger read is provable ("ledger"); a live ceremony observation is
// "ceremony" and is never re-read. Unknown event_type is a 422 ERROR, never an
// empty list. Pagination is keyset (before_seq), never offset.
export interface IdentityEvent {
  event_type: string; object_type: string; object_id: string; credential_id: string;
  principal_id: string; occurred_at: number; payload_hash: string; prev_hash: string;
  leaf_hash: string; event_sequence: number; global_seq: number; source: string;
}
export interface EventsPage { count: number; source: string; next_before_seq: number | null; events: IdentityEvent[]; }

export function eventsQuery(o: { eventType?: string; limit?: number; beforeSeq?: number | null }): string {
  const p = new URLSearchParams();
  if (o.eventType) p.set("event_type", o.eventType);
  p.set("limit", String(o.limit ?? 20));
  if (typeof o.beforeSeq === "number" && Number.isFinite(o.beforeSeq)) p.set("before_seq", String(o.beforeSeq));
  return "/v1/identity/events?" + p.toString();
}
export function hasMore(page: EventsPage | null): boolean {
  return !!page && typeof page.next_before_seq === "number" && Number.isFinite(page.next_before_seq);
}
export function sourceBadge(source: unknown): { label: string; tone: "ok" | "warn"; detail: string; announce: string } {
  const s = String(source ?? "").toLowerCase();
  if (s === "ledger") return { label: "LEDGER", tone: "ok", detail: "Read from seal_events — provable.", announce: "Source: ledger, provable." };
  if (s === "ceremony") return { label: "CEREMONY", tone: "warn", detail: "Observed live at the ceremony; never re-read.", announce: "Source: ceremony, observed live." };
  return { label: "UNDECLARED", tone: "warn", detail: "The payload did not declare its source.", announce: "Source: undeclared." };
}
export function eventsRefusal(status: unknown): { code: string; headline: string; detail: string; retryable: boolean } {
  const n = typeof status === "number" ? status : Number(status);
  if (n === 401 || n === 403) return { code: "sign_in", headline: "SIGN IN TO READ YOUR LEDGER", detail: "Identity events require your credential. Nothing was read.", retryable: false };
  if (n === 422) return { code: "bad_type", headline: "UNKNOWN EVENT TYPE", detail: "The gateway rejected the event type. This is an error, not an empty ledger.", retryable: false };
  if (n === 503) return { code: "unavailable", headline: "LEDGER UNAVAILABLE", detail: "The event store did not answer. Nothing was read.", retryable: true };
  if (!Number.isFinite(n) || n === 0) return { code: "unreachable", headline: "GATEWAY UNREACHABLE", detail: "No response. Nothing was read.", retryable: true };
  return { code: "refused", headline: "LEDGER READ REFUSED", detail: "The gateway refused with HTTP " + n + ". Nothing was read.", retryable: false };
}
export function shortHash(h: unknown): string {
  const s = typeof h === "string" ? h : "";
  return s.length > 16 ? s.slice(0, 16) + "…" : s || "—";
}
