// Pure boot-card classification. Dependency-free so plain `node --test` loads it.
// Doctrine: a sign-in requirement is NEVER an outage; a healthy gateway never
// renders OFFLINE; a card with no feed is a static surface, not "awaiting".
export type BootKind = "live" | "down" | "wait" | "none";
export interface BootDeps {
  hasStat: boolean; tripped: boolean; authRequired: boolean; gatewayUp: boolean;
}
export interface BootCard { kind: BootKind; label: string; detail: string; }

export function bootCard(key: string | null, d: BootDeps): BootCard {
  if (!key) return { kind: "none", label: "STATIC SURFACE", detail: "NO LIVE FEED" };
  if (d.hasStat) return { kind: "live", label: "LIVE", detail: "" };
  if (d.tripped) return { kind: "down", label: "DOWN", detail: "RECONNECTING" };
  if (!d.gatewayUp) return { kind: "down", label: "OFFLINE", detail: "OFFLINE (GATEWAY UNREACHABLE)" };
  if (d.authRequired) return { kind: "wait", label: "SIGN IN FOR LIVE", detail: "AUTHENTICATION REQUIRED" };
  return { kind: "wait", label: "READING", detail: "CONNECTING…" };
}
