// Ask refusal extraction. The ask routes return a DICT detail:
//   {ok:false, error:"ask_internal_error", message:"...", context:{}}
// Passing that object to Error() renders "[object Object]". Extract the human
// sentence, and carry the machine code separately so callers never parse prose.
export function askRefusalText(raw: unknown, fallback: string): string {
  if (typeof raw === "string" && raw.trim()) return raw;
  if (raw && typeof raw === "object") {
    const o = raw as Record<string, unknown>;
    if (typeof o.message === "string" && o.message.trim()) return o.message;
    if (typeof o.detail === "string" && o.detail.trim()) return o.detail;
  }
  return fallback;
}
export function askReasonCode(raw: unknown): string {
  if (raw && typeof raw === "object") {
    const o = raw as Record<string, unknown>;
    if (typeof o.error === "string" && o.error.trim()) return o.error;
    if (typeof o.reason_code === "string" && o.reason_code.trim()) return o.reason_code;
  }
  return "";
}
