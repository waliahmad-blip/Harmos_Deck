// trustGate — server-verified trusted-device pass. The sovereign sequence
// lives ONLY on the server (Argon2id). The client holds a server-issued,
// signed, expiring, revocable device pass — never the answer.
import { AGENT_BASE } from "./api";

const TRUST_KEY = "harmos.trusted-device";
const DEVICE_KEY = "harmos.device-id";

export function deviceId(): string {
  try {
    let d = localStorage.getItem(DEVICE_KEY);
    if (!d) {
      d = Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, "0")).join("");
      localStorage.setItem(DEVICE_KEY, d);
    }
    return d;
  } catch { return "device-anonymous"; }
}

export function sealTrust(pass: string): void { try { localStorage.setItem(TRUST_KEY, pass); } catch { /* private */ } }
export function clearTrust(): void { try { localStorage.removeItem(TRUST_KEY); } catch { /* private */ } }

export async function checkTrust(): Promise<boolean> {
  try {
    const pass = localStorage.getItem(TRUST_KEY);
    if (!pass) return false;
    const r = await fetch(`${AGENT_BASE}/v1/auth/glyph/check`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ device_pass: pass }) });
    if (!r.ok) { clearTrust(); return false; }
    const d = (await r.json()) as { trusted?: boolean };
    if (d.trusted !== true) { clearTrust(); return false; }
    return true;
  } catch { return false; }
}
