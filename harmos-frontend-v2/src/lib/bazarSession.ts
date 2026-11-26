import { bzSignIn, bzSignOut } from "./bazar.svelte";

export interface BazarHerald {
  herald_id: string;
  display_name: string;
  verdict: number;
  tier: number;
  sealed_deals: number;
  disputes_lost: number;
  kept_word_pct: number;
  vouches_received: number;
  country_hint: string;
  display_currency: string;
  member_since: number;
}

export interface BazarSession {
  token: string;
  tokenType: string;
  expiresAt: number;
  herald: BazarHerald;
  isNewHerald: boolean;
  becameRealmOwner: boolean;
}

type Listener = (s: BazarSession | null) => void;

let current: BazarSession | null = null;
const listeners = new Set<Listener>();

export function setBazarSession(s: BazarSession | null): void {
  current = s;
  // One session, one writer. The Bazar screens read bz.session and the
  // persisted copy; a herald admitted through Join must land in both, or
  // the Bazar treats an admitted herald as a stranger.
  if (s) {
    const remainingS = Math.max(0, Math.floor((s.expiresAt - Date.now()) / 1000));
    bzSignIn(s.token, (s.herald as unknown as Record<string, unknown>) ?? null, remainingS);
  } else {
    bzSignOut();
  }
  for (const fn of listeners) fn(current);
}

export function getBazarSession(): BazarSession | null {
  return current;
}

export function subscribeBazarSession(fn: Listener): () => void {
  listeners.add(fn);
  fn(current);
  return () => listeners.delete(fn);
}

export function clearBazarSession(): void {
  setBazarSession(null);
}