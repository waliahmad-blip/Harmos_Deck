// ═════════════════════════════════════════════════════════════════════
// trustGate — the trusted-device seal, single source of truth.
// Shared by GateLock (the unlock path) and App.svelte (returning
// operators on a sealed machine skip story + observer mode entirely).
// The sovereign sequence fingerprint lives ONLY here and in GateLock's
// runtime check — it is never rendered in the UI, never documented.
// ═════════════════════════════════════════════════════════════════════

const TRUST_KEY = "harmos.trusted-device";
const TRUST_VERSION = 1;
const SEQUENCE_FINGERPRINT = [0, 4, 8, 11];

function trustSig(host: string): string {
  const s = `${SEQUENCE_FINGERPRINT.join("-")}::${host}::HARMOS`;
  let h = 5381;
  for (let i = 0; i < s.length; i++) h = ((h << 5) + h + s.charCodeAt(i)) >>> 0;
  return h.toString(16).padStart(8, "0");
}

export function readTrust(): boolean {
  try {
    const raw = localStorage.getItem(TRUST_KEY);
    if (!raw) return false;
    const rec = JSON.parse(raw);
    return rec.v === TRUST_VERSION && rec.host === location.hostname && rec.sig === trustSig(location.hostname);
  } catch {
    return false;
  }
}

export function sealTrust(): void {
  try {
    localStorage.setItem(TRUST_KEY, JSON.stringify({
      v: TRUST_VERSION,
      host: location.hostname,
      sig: trustSig(location.hostname),
      sealedAt: Date.now(),
    }));
  } catch {
    /* private mode / blocked storage — lock simply won't persist */
  }
}
