// feed.ts — Q-DECK telemetry ticker.
// Honest offline notice only. No fabricated telemetry, no fake PQ evidence.
// Real events arrive from the gateway event stream; when it is unreachable
// the ticker shows a single offline notice rather than invented seals.

export type Token = "ORACLE_SYNC_OK" | "CITADEL_ACTIVE" | "CORE_UPTIME" | "CHRONICLE_LOG" | "LATENCY";

export interface FeedEvent {
  token: Token;
  text: string;
  ok: boolean;
  t: number;
}

export function offlineEvent(): FeedEvent {
  return {
    token: "LATENCY",
    text: "telemetry offline — gateway unreachable, no live event stream",
    ok: false,
    t: Date.now(),
  };
}
