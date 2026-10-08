// feed.ts — Q-DECK telemetry ticker.
// RESTRICTED to blueprint-backed tokens only:
//   ORACLE_SYNC_OK · CITADEL_ACTIVE · CORE_UPTIME · CHRONICLE_LOG · LATENCY ms
// USPTO Patent #63/915,788

export type Token = "ORACLE_SYNC_OK" | "CITADEL_ACTIVE" | "CORE_UPTIME" | "CHRONICLE_LOG" | "LATENCY";

export interface FeedEvent {
  token: Token;
  text: string;
  ok: boolean;
  t: number;
}

const RECEIPT_WORDS = [
  "ML-DSA-87 sealed",
  "merkle-dag appended",
  "inclusion proof anchored",
  "receipt chain extended",
  "DAG head advanced",
];

function pick<T>(arr: readonly T[]): T {
  return arr[Math.floor(Math.random() * arr.length)];
}

export function randomEvent(): FeedEvent {
  const t = Date.now();
  const latency = (2.4 + Math.random() * 6).toFixed(1);
  const uptime = (99.95 + Math.random() * 0.049).toFixed(3);
  const id = Math.random().toString(16).slice(2, 8).toUpperCase();

  switch (Math.floor(Math.random() * 5)) {
    case 0:
      return { token: "ORACLE_SYNC_OK", text: `4-tier router nominal · drift-scan clean · ${latency}ms`, ok: true, t };
    case 1:
      return { token: "CITADEL_ACTIVE", text: "enclave attestation fresh · PQ keys sealed · PUF nominal", ok: true, t };
    case 2:
      return { token: "CORE_UPTIME", text: `kernel ${uptime}% · manifest hash verified`, ok: true, t };
    case 3:
      return { token: "CHRONICLE_LOG", text: `rcpt 0x${id} · ${pick(RECEIPT_WORDS)}`, ok: true, t };
    default:
      return { token: "LATENCY", text: `gateway round-trip ${latency}ms · quorum 2-of-3`, ok: true, t };
  }
}
