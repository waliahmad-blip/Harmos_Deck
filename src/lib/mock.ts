// mock.ts — offline fallback snapshots per module.
// Values are blueprint-consistent placeholders shown ONLY when the
// gateway (:8002) is unreachable. Live data overrides when present.
// USPTO Patent #63/915,788

export interface Stat { label: string; value: string; tone?: "intel" | "amber" | "proof" | "alert"; }

export const MOCK_STATS: Record<string, Stat[]> = {
  genesis: [
    { label: "SANDBOXES", value: "3 ACTIVE", tone: "intel" },
    { label: "WASM MODULES", value: "7 SEALED", tone: "proof" },
    { label: "SYSCALL DENYLIST", value: "3 BLOCKED", tone: "amber" },
  ],
  oracle: [
    { label: "RISK TIER", value: "T2 — ELEVATED", tone: "amber" },
    { label: "DRIFT SCAN", value: "CLEAN", tone: "intel" },
    { label: "RAG CORPUS", value: "SYNCED", tone: "proof" },
  ],
  citadel: [
    { label: "ATTESTATION", value: "FRESH · SNP", tone: "intel" },
    { label: "PCR 0-15", value: "SEALED", tone: "proof" },
    { label: "PUF CHALLENGE", value: "NOMINAL", tone: "intel" },
  ],
  core: [
    { label: "MLTA KERNEL", value: "UPTIME 99.97%", tone: "intel" },
    { label: "MANIFEST HASH", value: "VERIFIED", tone: "proof" },
    { label: "MERKLE ROOT", value: "0x9F…C2", tone: "intel" },
  ],
  sentinel: [
    { label: "CIRCUIT BREAKERS", value: "ALL CLOSED", tone: "intel" },
    { label: "DEAD-MAN SWITCH", value: "ARMED", tone: "amber" },
    { label: "QUARANTINE", value: "0 AGENTS", tone: "intel" },
  ],
  stamp: [
    { label: "PHASE", value: "VALIDATION", tone: "proof" },
    { label: "ESCROW 3-OF-4", value: "2 SIGNED", tone: "amber" },
    { label: "TWINS", value: "12 BOUND", tone: "intel" },
  ],
  synod: [
    { label: "HARMOS", value: "AFFIRM #00E5FF", tone: "proof" },
    { label: "NOORIX", value: "AFFIRM #A855F7", tone: "proof" },
    { label: "AEGIS", value: "OBSERVING · VETO READY", tone: "amber" },
  ],
  chronicle: [
    { label: "DAG HEAD", value: "0x7A…11", tone: "proof" },
    { label: "EVENTS 24H", value: "1,204 SEALED", tone: "intel" },
    { label: "ANCHORS", value: "EXTERNAL · OK", tone: "intel" },
  ],
  conduit: [
    { label: "PEERS", value: "8 NOISE-LINKED", tone: "intel" },
    { label: "PBFT ROUND", value: "4,412 · CONSISTENT", tone: "proof" },
    { label: "CRDT LAG", value: "12ms", tone: "intel" },
  ],
  realm: [
    { label: "FLEET POSTURE", value: "DEFCON 5", tone: "intel" },
    { label: "ACTIVE AGENTS", value: "20/20", tone: "intel" },
    { label: "CONTAINMENT", value: "OPEN", tone: "proof" },
  ],
  conclave: [
    { label: "PIPELINE", value: "WORKER→RED→COMP→REALITY→ARBITER", tone: "proof" },
    { label: "ESCRW HITL QUEUE", value: "1 PENDING", tone: "amber" },
    { label: "RECEIPTS", value: "ML-DSA-87", tone: "intel" },
  ],
  verdict: [
    { label: "OPEN DISPUTES", value: "3", tone: "amber" },
    { label: "VERDICT CHAIN", value: "SEALED · 41", tone: "proof" },
    { label: "APPEALS", value: "1 PENDING", tone: "intel" },
  ],
  custodian: [
    { label: "WALLETS", value: "4 ACTIVE", tone: "intel" },
    { label: "HOLDS", value: "6 ESCROWED", tone: "amber" },
    { label: "LEDGER CHAIN", value: "VALID", tone: "proof" },
  ],
  herald: [
    { label: "DELIVERY RATE", value: "98.6%", tone: "intel" },
    { label: "SUBSCRIPTIONS", value: "5 ACTIVE", tone: "intel" },
    { label: "DEAD-LETTER", value: "0 QUEUED", tone: "proof" },
  ],
  agora: [
    { label: "LISTINGS", value: "6 ACTIVE", tone: "intel" },
    { label: "GMV", value: "1,480 HCR", tone: "proof" },
    { label: "DISPUTED", value: "2 → VERDICT", tone: "amber" },
  ],
};

/** Phase strip for STAMP mission lifecycle. */
export const STAMP_PHASES = ["INITIATION", "VALIDATION", "EXECUTION", "SETTLEMENT"] as const;
