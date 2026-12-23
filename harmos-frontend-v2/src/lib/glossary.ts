/**
 * The tooltip layer of the plain-language contract.
 *
 * A screen shows a term, a reader points at it, and this file supplies the two sentences
 * they get. That two-sentence budget is the design rather than a length guideline: a
 * definition that needs a third sentence needs a page instead, and a tooltip that swells
 * into a paragraph is usually a sign the screen is explaining too much at once.
 *
 * Every entry carries a `limit`, because a short definition is precisely the kind of text
 * that gets overheard as a stronger claim than it is. The field is optional in the type
 * and populated on all seven entries below, which is deliberate: an entry has to earn the
 * right to omit it, and none of these has.
 *
 * `term` is the technical name and is the key components look up. `plain` is the same idea
 * in the words a screen is allowed to render, and it is the second lookup key, so a
 * component holding either the engineering name or the plain phrasing can resolve the
 * entry. Both lookups compare after collapsing whitespace and folding case, and both
 * return `undefined` rather than guessing.
 *
 * The module imports nothing and has no side effects beyond building its two lookup maps.
 */

export interface GlossaryEntry {
  readonly term: string;
  readonly plain: string;
  readonly definition: string;
  readonly limit?: string;
}

export const glossary = [
  {
    term: "Quantum-proof digital signature",
    plain: "Signature that tomorrow's computers cannot forge",
    definition:
      "ML-DSA-87, the Module-Lattice-Based Digital Signature Algorithm at its highest parameter set, is a signature standard the US National Institute of Standards and Technology published as FIPS 204, short for Federal Information Processing Standard 204. Forging one is designed to stay out of reach of computers that do not exist yet, and each receipt carries one so a reader can confirm who signed it and that the file has not changed since.",
    limit:
      "This protects the signature on a receipt, not the batch arithmetic that a conservation proof checks.",
  },
  {
    term: "Tamper-proof master fingerprint",
    plain: "One short code for a whole day of receipts",
    definition:
      "Every receipt issued on a day is folded together into a single short code, known as a Merkle root after the tree of hashes that produces it. Alter one receipt and the code no longer matches, which is what lets the code be published in the clear and still be worth comparing.",
    limit:
      "The word tamper-proof describes the code, not the traffic: it shows a set of receipts has not changed since publication, and says nothing about whether the amounts in them are real.",
  },
  {
    term: "Locked into Bitcoin",
    plain: "Written into Bitcoin's public record",
    definition:
      "Once a day, that day's fingerprint is written into the OP_RETURN field of a Bitcoin transaction, the field Bitcoin reserves for a short note of arbitrary data, the name standing for operation return. From then on the fingerprint sits in a record nobody can rewrite, and reading it back requires no trust in us at all.",
    limit:
      "The daily fingerprint is what goes into Bitcoin; individual receipts stay with their holders and are never written to the chain.",
  },
  {
    term: "Zero-knowledge proof",
    plain: "Proof the totals are right without showing the amounts",
    definition:
      "A proof that a set of payments adds up to a stated total while revealing none of the individual amounts. The arithmetic runs in a proving system called halo2 over the BN254 curve, a 254-bit elliptic curve named for Barreto and Naehrig, with KZG commitments, Kate, Zaverucha and Goldberg, fixing the setup in advance so that anyone can check the result.",
    limit:
      "The mathematics underneath is not post-quantum, and we say so wherever this proof is shown. It covers a two-input total at scale 2^8 today; the three-flow version (IN BUILD) that also subtracts fees is not built and is not claimed.",
  },
  {
    term: "Pending confirmation",
    plain: "Waiting for a Bitcoin block",
    definition:
      "The receipt has been handed to two independent timestamp services, each of which records that it existed at a particular moment. Neither has produced a Bitcoin block naming it yet, and a wait of a few hours is the ordinary case rather than a fault.",
    limit:
      "A receipt in this state has no block behind it yet, so it does not carry the permanence that a confirmed receipt carries.",
  },
  {
    term: "Key fingerprint",
    plain: "Short name for a signing key",
    definition:
      "A short string derived from a signing key, built so that two different keys give two strings with nothing in common. Two people can read their fingerprints to each other and settle, by eye, whether they are holding the same key.",
    limit:
      "Matching fingerprints show two people hold the same key; they say nothing about who that key belongs to or whether its owner should be trusted.",
  },
  {
    term: "Receipt",
    plain: "The signed record of one transaction",
    definition:
      "The signed record of a single transaction: what was agreed, who signed it, and the day the record closed. Anyone can check one against Bitcoin without an account with us and without asking us for permission.",
    limit:
      "A receipt is evidence that a record was made and kept; it is not evidence that a delivery happened or that a promise was kept.",
  },
] as const satisfies readonly GlossaryEntry[];

export type GlossaryEntryFromList = (typeof glossary)[number];
export type GlossaryTerm = GlossaryEntryFromList["term"];
export type GlossaryPlain = GlossaryEntryFromList["plain"];

/** Collapse runs of whitespace and fold case, so a label and its source text compare equal. */
function normalize(value: string): string {
  return value.replace(/\s+/g, " ").trim().toLowerCase();
}

const byTerm: ReadonlyMap<string, GlossaryEntry> = new Map(
  glossary.map((entry): [string, GlossaryEntry] => [normalize(entry.term), entry]),
);

const byPlain: ReadonlyMap<string, GlossaryEntry> = new Map(
  glossary.map((entry): [string, GlossaryEntry] => [normalize(entry.plain), entry]),
);

/** Resolve an entry from the technical name a component carries. */
export function entryForTerm(term: string): GlossaryEntry | undefined {
  return byTerm.get(normalize(term));
}

/** Resolve an entry from the plain phrase a screen renders. */
export function entryForPlain(plain: string): GlossaryEntry | undefined {
  return byPlain.get(normalize(plain));
}

/** Resolve an entry from either key, for callers that do not know which one they hold. */
export function findGlossaryEntry(termOrPlain: string): GlossaryEntry | undefined {
  const key = normalize(termOrPlain);
  return byTerm.get(key) ?? byPlain.get(key);
}

/**
 * Return the ways this data breaks its own rules, for a test or a CI gate to assert is empty.
 *
 * The sentence counter splits on a full stop, question mark or exclamation mark followed by
 * whitespace or the end of the string. Nothing in the data above trips it, and if someone
 * adds an abbreviation or a decimal number the count goes wrong loudly instead of quietly
 * letting a third sentence through.
 */
export function glossaryProblems(): readonly string[] {
  const problems: string[] = [];
  const terms = new Map<string, string>();
  const plains = new Map<string, string>();

  for (const entry of glossary) {
    const termKey = normalize(entry.term);
    const plainKey = normalize(entry.plain);

    const earlierTerm = terms.get(termKey);
    if (earlierTerm !== undefined) {
      problems.push(`duplicate term: ${entry.term} collides with ${earlierTerm}`);
    }
    terms.set(termKey, entry.term);

    const earlierPlain = plains.get(plainKey);
    if (earlierPlain !== undefined) {
      problems.push(`duplicate plain phrase: ${entry.plain} collides with ${earlierPlain}`);
    }
    plains.set(plainKey, entry.plain);

    const crossKey = terms.get(plainKey);
    if (crossKey !== undefined && crossKey !== entry.term) {
      problems.push(
        `plain phrase of ${entry.term} is also the term ${crossKey}, so lookup in either direction is ambiguous`,
      );
    }

    if (entry.limit === undefined || entry.limit.trim() === "") {
      problems.push(`${entry.term}: no limit stated`);
    }

    const sentences = entry.definition
      .trim()
      .split(/[.!?](?:\s|$)/)
      .filter((part): boolean => part.trim() !== "").length;
    if (sentences > 2) {
      problems.push(`${entry.term}: definition runs to ${sentences} sentences, budget is two`);
    }
  }

  return problems;
}