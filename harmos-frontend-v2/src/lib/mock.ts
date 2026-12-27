// mock.ts - offline fallback snapshots per module.
// Values are blueprint-consistent placeholders shown ONLY when the
// gateway (:8002) is unreachable. Live data overrides when present.
// USPTO Patent #63/915,788

export interface Stat { label: string; value: string; tone?: "intel" | "amber" | "proof" | "alert"; }

export const MOCK_STATS: Record<string, Stat[]> = {
  // Offline placeholders carry NO evidence. A simulated row must never assert
  // an attestation, a signature count, a vote, a verification or a PQ label -
  // "OFFLINE" is the only honest offline value for a state we cannot read.
  genesis: [
    { label: "SANDBOXES", value: "OFFLINE" },
    { label: "WASM MODULES", value: "OFFLINE" },
    { label: "SYSCALL DENYLIST", value: "OFFLINE" },
  ],
  oracle: [
    { label: "RISK TIER", value: "OFFLINE" },
    { label: "DRIFT SCAN", value: "OFFLINE" },
    { label: "RAG CORPUS", value: "OFFLINE" },
  ],
  citadel: [
    { label: "ATTESTATION", value: "OFFLINE" },
    { label: "PCR 0-15", value: "OFFLINE" },
    { label: "PUF CHALLENGE", value: "OFFLINE" },
  ],
  core: [
    { label: "MLTA KERNEL", value: "OFFLINE" },
    { label: "MANIFEST HASH", value: "OFFLINE" },
    { label: "MERKLE ROOT", value: "OFFLINE" },
  ],
  sentinel: [
    { label: "CIRCUIT BREAKERS", value: "OFFLINE" },
    { label: "DEAD-MAN SWITCH", value: "PULSE UNVERIFIED", tone: "amber" },
    { label: "QUARANTINE", value: "OFFLINE" },
  ],
  stamp: [
    { label: "PHASE", value: "OFFLINE" },
    { label: "ESCROW 3-OF-4", value: "OFFLINE" },
    { label: "TWINS", value: "OFFLINE" },
  ],
  synod: [
    { label: "HARMOS", value: "OFFLINE" },
    { label: "WITNESS", value: "OFFLINE" },
    { label: "AEGIS", value: "OFFLINE" },
  ],
  chronicle: [
    { label: "DAG HEAD", value: "OFFLINE" },
    { label: "EVENTS 24H", value: "OFFLINE" },
    { label: "ANCHORS", value: "OFFLINE" },
  ],
  conduit: [
    { label: "PEERS", value: "OFFLINE" },
    { label: "PBFT ROUND", value: "OFFLINE" },
    { label: "CRDT LAG", value: "OFFLINE" },
  ],
  realm: [
    { label: "FLEET POSTURE", value: "OFFLINE" },
    { label: "ACTIVE AGENTS", value: "OFFLINE" },
    { label: "CONTAINMENT", value: "OFFLINE" },
  ],
  conclave: [
    { label: "PIPELINE", value: "WORKER→RED→COMP→REALITY→ARBITER" },
    { label: "ESCRW HITL QUEUE", value: "OFFLINE" },
    { label: "RECEIPTS", value: "OFFLINE" },
  ],
  verdict: [
    { label: "OPEN DISPUTES", value: "OFFLINE" },
    { label: "VERDICT CHAIN", value: "OFFLINE" },
    { label: "APPEALS", value: "OFFLINE" },
  ],
  custodian: [
    { label: "WALLETS", value: "OFFLINE" },
    { label: "HOLDS", value: "OFFLINE" },
    { label: "LEDGER CHAIN", value: "OFFLINE" },
  ],
  herald: [
    { label: "DELIVERY RATE", value: "OFFLINE" },
    { label: "SUBSCRIPTIONS", value: "OFFLINE" },
    { label: "DEAD-LETTER", value: "OFFLINE" },
  ],
  agora: [
    { label: "LISTINGS", value: "OFFLINE" },
    { label: "GMV", value: "OFFLINE" },
    { label: "DISPUTED", value: "OFFLINE" },
  ],
};

/** Phase strip for STAMP mission lifecycle. */
export const STAMP_PHASES = ["INITIATION", "VALIDATION", "EXECUTION", "SETTLEMENT"] as const;
