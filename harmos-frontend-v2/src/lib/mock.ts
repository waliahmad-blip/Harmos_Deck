// mock.ts — offline fallback snapshots per module.
// Values are blueprint-consistent placeholders shown ONLY when the
// gateway (:8002) is unreachable. Live data overrides when present.
// USPTO Patent #63/915,788

export interface Stat { label: string; value: string; tone?: "intel" | "amber" | "proof" | "alert"; }

export const MOCK_STATS: Record<string, Stat[]> = {
  // Offline placeholders carry NO evidence. A simulated row must never assert
  // an attestation, a signature count, a vote, a verification or a PQ label —
  // "NOT REPORTED" is the only honest offline value for a state we cannot read.
  genesis: [
    { label: "SANDBOXES", value: "NOT REPORTED" },
    { label: "WASM MODULES", value: "NOT REPORTED" },
    { label: "SYSCALL DENYLIST", value: "NOT REPORTED" },
  ],
  oracle: [
    { label: "RISK TIER", value: "NOT REPORTED" },
    { label: "DRIFT SCAN", value: "NOT REPORTED" },
    { label: "RAG CORPUS", value: "NOT REPORTED" },
  ],
  citadel: [
    { label: "ATTESTATION", value: "NOT REPORTED" },
    { label: "PCR 0-15", value: "NOT REPORTED" },
    { label: "PUF CHALLENGE", value: "NOT REPORTED" },
  ],
  core: [
    { label: "MLTA KERNEL", value: "NOT REPORTED" },
    { label: "MANIFEST HASH", value: "NOT REPORTED" },
    { label: "MERKLE ROOT", value: "NOT REPORTED" },
  ],
  sentinel: [
    { label: "CIRCUIT BREAKERS", value: "NOT REPORTED" },
    { label: "DEAD-MAN SWITCH", value: "PULSE UNVERIFIED", tone: "amber" },
    { label: "QUARANTINE", value: "NOT REPORTED" },
  ],
  stamp: [
    { label: "PHASE", value: "NOT REPORTED" },
    { label: "ESCROW 3-OF-4", value: "NOT REPORTED" },
    { label: "TWINS", value: "NOT REPORTED" },
  ],
  synod: [
    { label: "HARMOS", value: "NOT REPORTED" },
    { label: "NOORIX", value: "NOT REPORTED" },
    { label: "AEGIS", value: "NOT REPORTED" },
  ],
  chronicle: [
    { label: "DAG HEAD", value: "NOT REPORTED" },
    { label: "EVENTS 24H", value: "NOT REPORTED" },
    { label: "ANCHORS", value: "NOT REPORTED" },
  ],
  conduit: [
    { label: "PEERS", value: "NOT REPORTED" },
    { label: "PBFT ROUND", value: "NOT REPORTED" },
    { label: "CRDT LAG", value: "NOT REPORTED" },
  ],
  realm: [
    { label: "FLEET POSTURE", value: "NOT REPORTED" },
    { label: "ACTIVE AGENTS", value: "NOT REPORTED" },
    { label: "CONTAINMENT", value: "NOT REPORTED" },
  ],
  conclave: [
    { label: "PIPELINE", value: "WORKER→RED→COMP→REALITY→ARBITER" },
    { label: "ESCRW HITL QUEUE", value: "NOT REPORTED" },
    { label: "RECEIPTS", value: "NOT REPORTED" },
  ],
  verdict: [
    { label: "OPEN DISPUTES", value: "NOT REPORTED" },
    { label: "VERDICT CHAIN", value: "NOT REPORTED" },
    { label: "APPEALS", value: "NOT REPORTED" },
  ],
  custodian: [
    { label: "WALLETS", value: "NOT REPORTED" },
    { label: "HOLDS", value: "NOT REPORTED" },
    { label: "LEDGER CHAIN", value: "NOT REPORTED" },
  ],
  herald: [
    { label: "DELIVERY RATE", value: "NOT REPORTED" },
    { label: "SUBSCRIPTIONS", value: "NOT REPORTED" },
    { label: "DEAD-LETTER", value: "NOT REPORTED" },
  ],
  agora: [
    { label: "LISTINGS", value: "NOT REPORTED" },
    { label: "GMV", value: "NOT REPORTED" },
    { label: "DISPUTED", value: "NOT REPORTED" },
  ],
};

/** Phase strip for STAMP mission lifecycle. */
export const STAMP_PHASES = ["INITIATION", "VALIDATION", "EXECUTION", "SETTLEMENT"] as const;
