// Pure consensus arithmetic. No imports.

/** PBFT tolerates f = floor((n-1)/3) faulty replicas. One validator tolerates
 *  none — saying otherwise would sell a single node as fault-tolerant. */
export function bftTolerance(n: number | undefined): number {
  if (typeof n !== "number" || !Number.isFinite(n) || n < 1) return 0;
  return Math.floor((n - 1) / 3);
}

/** The smallest replica count that tolerates f faults. */
export function replicasFor(f: number): number {
  return 3 * Math.max(0, f) + 1;
}

export function quorumFraction(threshold: number | undefined, total: number | undefined): number | null {
  if (!total || total <= 0 || typeof threshold !== "number") return null;
  return Math.min(1, Math.max(0, threshold / total));
}

export function consensusClaim(n: number | undefined): string {
  const f = bftTolerance(n);
  if (!n || n < 1) return "No validators are registered.";
  if (f === 0) return `${n} validator${n === 1 ? "" : "s"} — tolerates no Byzantine faults. ${replicasFor(1)} are needed for f=1.`;
  return `${n} validators — tolerates ${f} Byzantine fault${f === 1 ? "" : "s"}.`;
}
