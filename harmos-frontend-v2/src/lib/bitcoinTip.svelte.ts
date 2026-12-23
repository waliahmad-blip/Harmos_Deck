// The Bitcoin network tip height.
//
// This figure belongs to Bitcoin, not to us: nothing HARMOS owns is anchored, so
// a height here must always be labelled as the network's tip. A failed read
// renders as unavailable rather than as a stale number, and a height that moves
// backwards is surfaced as a reorg instead of being quietly accepted.
import { api } from './api';

const ENDPOINT = 'https://mempool.space/api/blocks/tip/height';
const POLL_MS = 60000;
const TIMEOUT_MS = 8000;
const MAX_BACKOFF_MS = 300000;

export type TipState = 'idle' | 'live' | 'unreachable';

export const tip = $state({
  height: null as number | null,
  state: 'idle' as TipState,
  reason: '',
  lastLiveAt: null as number | null,
  reorg: false,
});

let timer: ReturnType<typeof setTimeout> | null = null;
let pollMs = POLL_MS;
let stopped = true;

async function readOnce(): Promise<number> {
  const controller = new AbortController();
  const deadline = setTimeout(() => controller.abort(), TIMEOUT_MS);
  try {
    const response = await api.fetchExternal(ENDPOINT, {
      signal: controller.signal,
      headers: { accept: 'text/plain' },
      cache: 'no-store',
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const body = (await response.text()).trim();
    if (body.length > 24) throw new Error('response too long to be a height');
    const height = Number.parseInt(body, 10);
    if (!Number.isInteger(height) || height <= 0) throw new Error('malformed height');
    return height;
  } finally {
    clearTimeout(deadline);
  }
}

function schedule(): void {
  if (stopped) return;
  if (timer !== null) clearTimeout(timer);
  timer = setTimeout(() => void cycle(), pollMs);
}

async function cycle(): Promise<void> {
  if (stopped) return;
  if (typeof document !== 'undefined' && document.hidden) {
    schedule();
    return;
  }
  try {
    const height = await readOnce();
    if (tip.height !== null && height < tip.height) {
      tip.reorg = true;
      tip.reason = `height went backwards from ${tip.height} to ${height}`;
      tip.state = 'unreachable';
      pollMs = POLL_MS;
      schedule();
      return;
    }
    tip.height = height;
    tip.state = 'live';
    tip.reason = '';
    tip.reorg = false;
    tip.lastLiveAt = Date.now();
    pollMs = POLL_MS;
  } catch (error) {
    tip.state = 'unreachable';
    tip.reason = error instanceof Error ? error.message : 'unknown failure';
    pollMs = Math.min(pollMs * 2, MAX_BACKOFF_MS);
  }
  schedule();
}

export function startTip(): void {
  if (!stopped) return;
  stopped = false;
  pollMs = POLL_MS;
  void cycle();
}

export function stopTip(): void {
  stopped = true;
  if (timer !== null) {
    clearTimeout(timer);
    timer = null;
  }
}