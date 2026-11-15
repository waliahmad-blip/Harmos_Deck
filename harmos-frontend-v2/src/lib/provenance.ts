// Provenance adapter (ledger D158 §5 and §7).
//
// Every value a proof screen renders carries where it came from:
//   live         the backend answered; this is real data as of `asOf`
//   sample       the backend did not answer; this is a typed, labelled fixture
//   unavailable  the backend answered that the value does not exist, with why
//
// Rules this module enforces:
//   · The real endpoint is always tried first. When it answers, the sample is
//     never used, so real data flows with no code change and the badge goes.
//   · A sample is never relabelled live. Components must render `source`.
//   · No randomness anywhere: a fixture is a constant.

export type Source = "live" | "sample" | "unavailable";

export interface Prov<T> {
  value: T | null;
  source: Source;
  asOf: string;
  reason: string | null;
}

export function live<T>(value: T, asOf?: string): Prov<T> {
  return { value, source: "live", asOf: asOf ?? new Date().toISOString(), reason: null };
}

export function unavailable<T>(reason: string): Prov<T> {
  return { value: null, source: "unavailable", asOf: new Date().toISOString(), reason };
}

/** Try the real fetch; on failure return the sample, labelled as such. */
export async function withProvenance<T>(
  fetcher: () => Promise<T>,
  sample: T,
  sampleAsOf: string,
  asOfOf?: (value: T) => string | undefined,
): Promise<Prov<T>> {
  try {
    const value = await fetcher();
    return live(value, asOfOf?.(value));
  } catch (err) {
    const why = err instanceof Error ? err.message : String(err);
    return { value: sample, source: "sample", asOf: sampleAsOf, reason: `backend unavailable (${why}); showing a labelled sample` };
  }
}

/** Human badge text; components show it next to every sourced value. */
export function badge(p: Pick<Prov<unknown>, "source">): string {
  return p.source === "live" ? "LIVE" : p.source === "sample" ? "SAMPLE — NOT REAL DATA" : "UNAVAILABLE";
}
