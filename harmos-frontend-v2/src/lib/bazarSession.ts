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
  for (const fn of listeners) fn(current);
}

export function getBazarSession(): BazarSession | null {
  return current;
}

export function bazarAuthHeader(): Record<string, string> {
  if (!current) return {};
  if (Date.now() >= current.expiresAt) {
    setBazarSession(null);
    return {};
  }
  return { Authorization: `${current.tokenType} ${current.token}` };
}

export function subscribeBazarSession(fn: Listener): () => void {
  listeners.add(fn);
  fn(current);
  return () => listeners.delete(fn);
}

export function clearBazarSession(): void {
  setBazarSession(null);
}