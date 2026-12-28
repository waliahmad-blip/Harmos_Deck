import { api } from "./api";

export type AppStage = "boot" | "gateway" | "sector" | "console";

const IDLE_TIMEOUT_MS = 15 * 60 * 1000;

export const gate = $state({
  unlocked: false,
  lockOpen: false,
  phase: "bastion" as string,
  stage: "boot" as AppStage,
  sessionFingerprint: "" as string,
  verifiedAtUtc: "" as string,
  lastActivityMs: Date.now(),
});

let idleTimer: ReturnType<typeof setInterval> | null = null;

export async function fingerprintToken(raw: string): Promise<string> {
  try {
    if (typeof crypto !== "undefined" && crypto.subtle) {
      const bytes = new TextEncoder().encode(raw);
      const digest = await crypto.subtle.digest("SHA-256", bytes);
      return Array.from(new Uint8Array(digest))
        .slice(0, 4)
        .map((b) => b.toString(16).padStart(2, "0"))
        .join("")
        .toUpperCase();
    }
  } catch {
    // fallback below
  }
  return "RAM-ONLY";
}

export function touchOperatorActivity(): void {
  gate.lastActivityMs = Date.now();
}

export function zeroizeOperatorSession(): void {
  api.clearToken();
  gate.unlocked = false;
  gate.sessionFingerprint = "";
  gate.verifiedAtUtc = "";
}

export function startIdleWatchdog(): () => void {
  if (typeof window === "undefined") return () => {};
  const bump = () => {
    if (gate.unlocked) gate.lastActivityMs = Date.now();
  };
  window.addEventListener("pointerdown", bump, { passive: true });
  window.addEventListener("keydown", bump, { passive: true });
  if (idleTimer) clearInterval(idleTimer);
  idleTimer = setInterval(() => {
    if (gate.unlocked && Date.now() - gate.lastActivityMs > IDLE_TIMEOUT_MS) {
      zeroizeOperatorSession();
      gate.lockOpen = true;
    }
  }, 30_000);
  return () => {
    window.removeEventListener("pointerdown", bump);
    window.removeEventListener("keydown", bump);
    if (idleTimer) {
      clearInterval(idleTimer);
      idleTimer = null;
    }
  };
}
