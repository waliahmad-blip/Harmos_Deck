// Dead-man's-switch access. Both inputs are facts from the server:
//   is_owner        — GET /v1/auth/permissions (indexed DB check, not a role guess)
//   reason_code     — structured 403 detail on ping/rearm/configure
// `detail` is an OBJECT on these 403s; prose is never matched.
export type DmsReason = "realm_ownership_required" | "containment_override_required" | "";

export function accessFrom(p: unknown): { canContain: boolean; isOwner: boolean; showControls: boolean } {
  const o = (p && typeof p === "object" ? p : {}) as Record<string, unknown>;
  const perms = Array.isArray(o.effective_permissions) ? (o.effective_permissions as unknown[]) : [];
  const canContain = perms.includes("containment_override");
  const isOwner = o.is_owner === true;
  return { canContain, isOwner, showControls: canContain && isOwner };
}
function detailOf(err: unknown): unknown {
  const e = (err && typeof err === "object" ? err : {}) as Record<string, unknown>;
  if (e.detail !== undefined) return e.detail;
  const b = e.body;
  if (b && typeof b === "object" && "detail" in (b as Record<string, unknown>)) return (b as Record<string, unknown>).detail;
  return undefined;
}
export function reasonOf(err: unknown): DmsReason {
  const d = detailOf(err);
  if (d && typeof d === "object") {
    const c = (d as Record<string, unknown>).reason_code;
    if (c === "realm_ownership_required" || c === "containment_override_required") return c;
  }
  return "";
}
export function detailText(detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (detail && typeof detail === "object") {
    const inner = (detail as Record<string, unknown>).detail;
    if (typeof inner === "string" && inner.trim()) return inner;
    const code = (detail as Record<string, unknown>).reason_code;
    if (typeof code === "string" && code.trim()) return code;
  }
  return "";
}
export function refusalCopy(reason: DmsReason): { headline: string; detail: string } {
  if (reason === "realm_ownership_required")
    return { headline: "REALM OWNERSHIP REQUIRED", detail: "These controls answer to a tenant that owns a realm. Your tenant does not. Nothing was sent." };
  if (reason === "containment_override_required")
    return { headline: "CONTAINMENT OVERRIDE REQUIRED", detail: "Your role lacks the containment_override permission. Nothing was sent." };
  return { headline: "REFUSED", detail: "The gateway refused this control. Nothing was sent." };
}
