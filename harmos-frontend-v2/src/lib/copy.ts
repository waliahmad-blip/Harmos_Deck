/**
 * The vocabulary contract for Harmos.
 *
 * Every user-facing string in the product lives here. Components import from this file
 * instead of writing English inline, which is what lets the plain-language gate in CI
 * check the whole product at once, and what keeps a retired claim from surviving in one
 * forgotten corner of a screen.
 *
 * Four rules bind this file.
 *
 * 1. Tokens, not concatenation. Where a value is injected, the string carries a {token}
 *    and `interpolate` below fills it. No component assembles a sentence from fragments,
 *    because fragments do not survive translation, printing, or a judge reading aloud.
 * 2. Provenance is never merged. A value our servers asserted and a value your browser
 *    recomputed are labelled differently, every time. The third label exists because
 *    reading a number out of Bitcoin is neither of those two, and wearing either badge
 *    for it would be a small lie told in a place where small lies are expensive.
 * 3. The slogan is gated. `brand.slogan` may render when Bitcoin anchoring is live;
 *    until then the product speaks with `brand.sloganInterim`. A component that picks a
 *    slogan by default, rather than by live state, has picked the wrong one.
 * 4. Names in code are not names on a screen. Routes, APIs, database fields and patent
 *    filings keep the codenames in `codename.display`. The strings change, nothing else.
 *
 * Readonly here is the type-level guarantee that `as const` buys: a write to any nested
 * field is a compile error, and there is no code path anywhere that writes to this object.
 */

export const copy = {
  /**
   * Brand surface. The only screen that renders both definitions is the About page;
   * everything else pulls one of them.
   */
  brand: {
    name: "Harmos",
    definitionShort:
      "The receipt system for the machine economy. A receipt records what was agreed and when, for software buying from software and for goods moving from a warehouse to a port to a shop.",
    definitionLong:
      "Harmos issues a receipt for a transaction and makes it hold. The receipt records what was agreed, who agreed to it, and the day the record closed. It reads the same whether both sides were software agents settling in milliseconds or a crate of goods waiting at a customs desk. Anyone holding the receipt can check it without asking us for anything.",
    slogan: "AI spends. Bitcoin remembers. Harmos proves it.",
    sloganInterim: "AI acts. The world verifies.",
    sloganGate: {
      liveCondition: "live Bitcoin anchoring",
      note: "Render the slogan when anchoring is live, and the interim line until then. The slogan describes a chain that has to exist before it can be said.",
    },
  },

  /**
   * Verify surface. Pulls from this group and nowhere else, so the screen carries one
   * technical vocabulary rather than three.
   */
  verify: {
    title: "Check a receipt",
    intro:
      "Six checks run in order. Each one carries a note saying where its answer came from, so you can tell what our servers told you apart from what your own browser worked out.",
    stepsHeading: "What was checked",
    runAgain: "Check again",
    provenance: {
      server: "checked by Harmos servers",
      browser: "re-computed in your browser",
      bitcoin: "read from Bitcoin's public record by your browser",
    },
    steps: [
      {
        id: "receipt",
        label: "Your receipt",
        claim: "browser",
        detail:
          "The file you were given, opened from your own device. Its fingerprint is worked out on this device, not fetched from anywhere.",
      },
      {
        id: "signature",
        label: "Signature",
        claim: "server",
        detail:
          "A digital signature over the receipt's exact contents. Change one character anywhere in the receipt and this check fails.",
      },
      {
        id: "keyFingerprint",
        label: "Key fingerprint",
        claim: "browser",
        detail:
          "A short string worked out from the signing key. Two different keys produce two unrelated strings, so this one can be compared by eye.",
      },
      {
        id: "merklePath",
        label: "Route into the daily record",
        claim: "browser",
        detail:
          "A short list of values that lets this page rebuild the daily fingerprint from your receipt alone, without taking our word for the result.",
      },
      {
        id: "epochRoot",
        label: "The day, in one string",
        claim: "browser",
        detail:
          "Every receipt issued that day, folded into a single short string. Yours is inside it, and the rebuild above is how you know.",
      },
      {
        id: "anchor",
        label: "Bitcoin block number",
        claim: "bitcoin",
        detail:
          "The number of the Bitcoin block that holds the daily fingerprint. This page reads that number from Bitcoin, not from us.",
      },
    ],
    summary: {
      verified:
        "This receipt sits inside the daily fingerprint {root}, recorded in Bitcoin block {height}.",
      standfirst: "Everything above adds up to that sentence. Nothing above adds up to more than it.",
    },
  },

  /**
   * Ask surface. The page that answers a question about a receipt, and the page that
   * has to admit the edges of the answer.
   */
  ask: {
    title: "What a receipt can answer",
    intro:
      "A receipt answers a small set of questions well. It is worth being precise about which ones, because the gaps are as useful as the answers.",
    provesHeading: "What the receipt shows",
    proves: [
      "That these exact details were signed with the key named in the receipt.",
      "That the receipt was part of a daily fingerprint before a named Bitcoin block, and that the block is still there.",
    ],
    doesNotProveHeading: "What the receipt cannot show",
    doesNotProve: [
      "That the goods arrived, or arrived in the condition described.",
      "That the price was fair, or that either party had the right to trade.",
      "That the person holding a key is the person the key is named after.",
    ],
    caveat: "A receipt is evidence of a record, not of a promise kept.",
  },

  /**
   * Status surface. Three states, and the pending one is the normal one on the day a
   * receipt is issued. It has to read as waiting, never as damage.
   */
  status: {
    pending: {
      label: "Not yet in a block",
      detail:
        "Your receipt has been filed with two independent timestamp services. Neither has confirmed it in a Bitcoin block yet. This normally takes a few hours.",
      reassurance:
        "Nothing has failed. A receipt in this state is waiting, not broken, and nothing about it needs doing from your side.",
      next: "You can close this page. The proof stays with the receipt and will name the block once one confirms it.",
    },
    confirmed: {
      label: "In Bitcoin",
      detail:
        "Recorded in Bitcoin block {height}. The block sits in Bitcoin's public chain, where anyone can read it without us.",
      next: "Keep the receipt file. It carries the route to that block, so a reader years from now can follow it without needing us to still be around.",
    },
    unavailable: {
      label: "Check could not run",
      detail:
        "This check did not run just now. That points at our service or at your connection, and it says nothing about the receipt.",
      next: "Try again in a few minutes. A check that did not run cannot lower the standing of a receipt.",
    },
  },

  /**
   * Error surface. Each entry says what happened, then what to do about it. The order of
   * those two halves is the same in every entry on purpose.
   */
  errors: {
    receiptNotFound: {
      what: "We have no record of a receipt with that id.",
      next: "Check that you pasted the whole id and that you are looking at the right day. If someone sent you this receipt, ask them to send the file again rather than retyping it.",
    },
    signatureMismatch: {
      what:
        "The signature does not match the key the receipt carries. Either the file was changed after signing, or it was damaged on the way to you.",
      next: "Go back to the file you were originally given and check that one. If the original fails the same way, do not act on this receipt, and tell whoever issued it that their signature does not verify.",
    },
    fingerprintMismatch: {
      what:
        "This receipt does not belong to the daily fingerprint it names. A receipt can be genuine and still sit under a different day.",
      next: "Look at the day the receipt names and check it against the day you were told about. If the days agree and this still appears, treat the receipt as outside that day's record.",
    },
    unreadable: {
      what:
        "This file could not be read as a receipt. It may not be a receipt at all, or it may have been cut short when it was copied.",
      next: "Open the file you were originally given and try that one. If it still cannot be read, ask the sender for a fresh copy instead of working from a screenshot or pasted text.",
    },
  },

  /**
   * Demo surface. Applied by the shell to every screen whose values were written by hand.
   */
  demo: {
    label: "Demo data (no live backend)",
    banner:
      "Sample data, written by hand for this demonstration. Nothing on this screen was signed, issued, or anchored.",
    note: "The flow is real. The values are illustrations of it.",
  },

  /**
   * Codename surface. These keys are the permanent engineering names. They are what a
   * route, an API path, a database column and a patent exhibit will still say in ten
   * years; the display strings are what a person reads, and they are free to change.
   */
  codename: {
    rule: "A key below is never rendered. A reader sees the display string or sees nothing.",
    missing:
      "One codename in the settlement flow has no display string here and must never reach a screen. If a route asks for it, that screen is showing something it should not.",
    display: {
      "Review Board": "Independent Review Panel",
      "Safety Check": "Checks Before Anything Moves",
      "Safe Workspace": "Private Workspace",
      "The Digital Vault": "Document Safe",
      "Master Fingerprint": "Daily Fingerprint",
      "Automatic Safety Guard": "Automatic Guard Rails",
      "Dispute Resolution": "Resolving a Disagreement",
      "Payment Protection": "Payment Held Until Delivery",
      "Proof of Physical Delivery": "Proof the Goods Arrived",
      "The Permanent Record": "The Record That Outlasts Us",
      "Agent Banking & Identity": "Accounts and Identity for AI Agents",
      "The Marketplace": "Where Buyers and Sellers Meet",
    },
  },

  /**
   * Technical surface. The left-hand term is the engineering name and is never rendered.
   * The scope line is the part that keeps each display honest, and it is not optional:
   * a display rendered outside its scope is a claim we did not make.
   */
  technical: {
    rule: "The term is what engineers call it. The display is what a person reads. The scope is where the display is true.",
    signatureScheme: {
      term: "ML-DSA-87",
      display: "quantum-proof digital signature",
      scope: "The signature attached to a receipt.",
    },
    merkleRoot: {
      term: "Merkle root",
      display: "tamper-proof master fingerprint",
      scope: "The single value standing for every receipt issued on a day.",
    },
    anchoring: {
      term: "Bitcoin anchoring",
      display: "locked into Bitcoin's public record — permanent, independent of us",
      scope:
        "The daily value, never an individual receipt. A receipt sits inside the record; the receipt itself is not written there.",
    },
    postQuantum: {
      term: "post-quantum",
      display: "quantum-proof security, safe even against tomorrow's supercomputers",
      scope:
        "The signature layer, and nothing else. The conservation proof is not post-quantum and is never described as such on any screen.",
    },
  },
} as const;

export type Copy = typeof copy;
export type Codename = keyof Copy["codename"]["display"];
export type VerifyStep = Copy["verify"]["steps"][number];
export type ProvenanceClaim = VerifyStep["claim"];
export type InterpolationValues = Readonly<Record<string, string | number>>;

/**
 * The single function in this file, and the reason no component joins sentence halves
 * together. Callers pass the whole template as written above plus the values named in
 * its tokens; a missing value throws rather than rendering a stray brace on a page that
 * somebody might later read into evidence.
 */
export function interpolate(template: string, values: InterpolationValues): string {
  return template.replace(/\{([a-zA-Z][a-zA-Z0-9_]*)\}/g, (_match: string, token: string): string => {
    const value = values[token];
    if (value === undefined) {
      throw new Error(`copy: template "${template}" needs a value for {${token}}`);
    }
    return String(value);
  });
}