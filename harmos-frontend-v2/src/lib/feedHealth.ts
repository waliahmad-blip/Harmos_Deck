export interface FeedRecord {
  key: string;
  label: string;
  ok: boolean;
  everServed: boolean;
  lastServedAt: number;
  lastAttemptAt: number;
  successes: number;
  failures: number;
  streak: number;
}

type Listener = (rows: FeedRecord[]) => void;

const feeds = new Map<string, FeedRecord>();
const listeners = new Set<Listener>();

function snapshot(): FeedRecord[] {
  return [...feeds.values()].sort((a, b) => a.label.localeCompare(b.label));
}

function notify(): void {
  const rows = snapshot();
  for (const fn of listeners) fn(rows);
}

export function reportFeed(key: string, ok: boolean, label?: string): void {
  const now = Date.now();
  const prev = feeds.get(key);
  const rec: FeedRecord = {
    key,
    label: label ?? prev?.label ?? key.replace(/[._]/g, " ").toUpperCase(),
    ok,
    everServed: (prev?.everServed ?? false) || ok,
    lastServedAt: ok ? now : (prev?.lastServedAt ?? 0),
    lastAttemptAt: now,
    successes: (prev?.successes ?? 0) + (ok ? 1 : 0),
    failures: (prev?.failures ?? 0) + (ok ? 0 : 1),
    streak: ok ? Math.max(0, prev?.streak ?? 0) + 1 : Math.min(0, prev?.streak ?? 0) - 1,
  };
  feeds.set(key, rec);
  notify();
}

export function getFeeds(): FeedRecord[] {
  return snapshot();
}

export function subscribeFeeds(fn: Listener): () => void {
  listeners.add(fn);
  fn(snapshot());
  return () => listeners.delete(fn);
}

export function resetFeedCounters(): void {
  for (const [k, r] of feeds) {
    feeds.set(k, { ...r, successes: 0, failures: 0, streak: 0 });
  }
  notify();
}

export function feedReport(): string {
  const rows = snapshot();
  if (rows.length === 0) return "No live feeds have reported.";
  const lines = rows.map((r) => {
    const served = r.lastServedAt === 0 ? "never" : new Date(r.lastServedAt).toISOString();
    return `${r.label}\t${r.ok ? "SERVING" : "UNREACHABLE"}\tlast served ${served}\tok ${r.successes}\tfailed ${r.failures}`;
  });
  return ["HARMOS FEED HEALTH", new Date().toISOString(), ...lines].join("\n");
}