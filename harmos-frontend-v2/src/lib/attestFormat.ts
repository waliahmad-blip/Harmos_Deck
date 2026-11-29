// Pure classification for hardware attestation. No imports, so it is unit
// tested under plain node. Nothing here upgrades a simulated device to silicon.

export const shortHex = (s: string | undefined, n = 16): string => {
  const v = String(s ?? "");
  return v.length > n ? `${v.slice(0, n)}…` : v;
};

/** A healthy status string is one the service actually declares as nominal. */
export function statusTone(s: string | undefined): "good" | "warn" | "bad" {
  const v = String(s ?? "").toUpperCase();
  if (!v) return "warn";
  if (v.includes("FAIL") || v.includes("ERROR") || v.includes("DEGRADED")) return "bad";
  if (v.includes("NOMINAL") || v.includes("HEALTHY") || v.includes("CALIBRATED")) return "good";
  return "warn";
}

/** An ideal PUF response is unbiased: half the bits set. Deviation from 0.5 is
 *  the bias, reported as a percentage of the full range. */
export function hammingBias(mean: number | undefined): number | null {
  if (typeof mean !== "number" || !Number.isFinite(mean)) return null;
  return Math.abs(mean - 0.5) * 100;
}

/** Intra-chip bitflip is instability: the same challenge answering differently. */
export function stabilityTone(pct: number | undefined): "good" | "warn" | "bad" {
  if (typeof pct !== "number" || !Number.isFinite(pct)) return "warn";
  if (pct < 5) return "good";
  if (pct < 15) return "warn";
  return "bad";
}

/** A deterministic glyph from a digest, so two identities differ at a glance. */
export function digestGlyph(hex: string | undefined, cells = 25): boolean[] {
  const s = String(hex ?? "").replace(/[^0-9a-f]/gi, "");
  if (s.length < 8) return [];
  const out: boolean[] = [];
  for (let i = 0; i < cells; i++) {
    const nib = parseInt(s[i % s.length] ?? "0", 16);
    out.push(((nib >> (i % 4)) & 1) === 1);
  }
  return out;
}

export function epochLabel(v: number | undefined): string {
  if (typeof v !== "number" || !Number.isFinite(v)) return "";
  const d = new Date(v * 1000);
  return Number.isFinite(d.getTime()) ? d.toISOString().replace("T", " ").slice(0, 19) + "Z" : "";
}
