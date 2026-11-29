/**
 * feedStatus — honest status descriptors for feed-backed and signed-quote surfaces.
 *
 * Dependency-free by contract: zero imports, no Svelte, no api client, so plain
 * `node --test` loads this file directly. Two source-level ratchets in
 * tests/feed-status.test.mjs lock the no-import rule and the no-hex rule
 * (palette lives in semantic CSS tokens only, never here).
 *
 * Doctrine encoded here:
 *  - `seed` is never presented as `live`; unknown is never presented as either.
 *  - `unsigned` is never presented as attested; `signed` is never presented as
 *    locally VERIFIED — verification is a separate local recomputation.
 *  - Every descriptor carries `announce` for role="status" / aria-live="polite"
 *    so colour is never the only signal.
 */

export type StatusTone = 'ok' | 'warn' | 'neutral';

export interface StatusDescriptor {
  /** Normalized machine code — also usable as a data-status CSS hook. */
  readonly code: string;
  /** Semantic tone key; maps to palette tokens in CSS. Never a colour value. */
  readonly tone: StatusTone;
  /** Short badge label. */
  readonly label: string;
  /** One honest sentence: what this status means for the reader. */
  readonly detail: string;
  /** Full announcement text for assistive tech. Always non-empty. */
  readonly announce: string;
}

export interface FeedHealthDescriptor {
  readonly badge: StatusDescriptor;
  readonly upstream: string | null;
  readonly count: number | null;
  readonly summary: string;
  readonly announce: string;
}

const REASON_MAX = 200;
const UPSTREAM_MAX = 120;

function cleanText(value: unknown, max: number): string | null {
  if (typeof value !== 'string') return null;
  const stripped = value.replace(/[\u0000-\u001f\u007f]/g, ' ').replace(/\s+/g, ' ').trim();
  if (stripped.length === 0) return null;
  return stripped.length > max ? stripped.slice(0, max - 1) + '…' : stripped;
}

/**
 * Classify a server-reported feed mode. Exact lowercase match only:
 * anything else (including 'LIVE', 'live ', null, numbers) is unknown.
 * A server `reason` is surfaced verbatim (cleaned, capped), never invented.
 */
export function describeFeedMode(mode: unknown, reason?: unknown): StatusDescriptor {
  const why = cleanText(reason, REASON_MAX);
  const suffix = why === null ? '' : ` Reported reason: ${why}`;
  if (mode === 'live') {
    const detail = 'Fetched from the upstream source. Items are sealed on arrival.' + suffix;
    return Object.freeze({ code: 'live', tone: 'ok', label: 'Live feed', detail, announce: `Feed mode: live. ${detail}` });
  }
  if (mode === 'seed') {
    const detail = 'Upstream fetch is not active. Showing bundled seed items — this is not a live feed.' + suffix;
    return Object.freeze({ code: 'seed', tone: 'warn', label: 'Seed data', detail, announce: `Feed mode: seed. ${detail}` });
  }
  const detail = 'The server did not report a feed mode. Treat freshness as unknown.' + suffix;
  return Object.freeze({ code: 'unknown', tone: 'neutral', label: 'Feed mode unreported', detail, announce: `Feed mode: unknown. ${detail}` });
}

/**
 * Classify a server-reported quote signature status. `signed` means the issuer
 * signed it — it does NOT mean this browser verified it. `unsigned` is an
 * honest indicative-only quote, never dressed up as attested.
 */
export function describeSignatureStatus(status: unknown): StatusDescriptor {
  if (status === 'signed') {
    const detail = 'The issuer signed this quote. The signature has not been verified in your browser.';
    return Object.freeze({ code: 'signed', tone: 'ok', label: 'Signed', detail, announce: `Signature status: signed. ${detail}` });
  }
  if (status === 'unsigned') {
    const detail = 'Signer unavailable. This quote is indicative only and carries no signature.';
    return Object.freeze({ code: 'unsigned', tone: 'warn', label: 'Unsigned', detail, announce: `Signature status: unsigned. ${detail}` });
  }
  const detail = 'The server did not report a signature status. Do not treat this quote as attested.';
  return Object.freeze({ code: 'unreported', tone: 'neutral', label: 'Signature unreported', detail, announce: `Signature status: unreported. ${detail}` });
}

/**
 * Parse a /v1/oracle/news/health payload defensively. Missing or malformed
 * fields render as honest unknowns; a count of 0 is reported as 0, not hidden.
 */
export function describeFeedHealth(payload: unknown): FeedHealthDescriptor {
  let mode: unknown;
  let reason: unknown;
  let upstream: string | null = null;
  let count: number | null = null;
  if (typeof payload === 'object' && payload !== null && !Array.isArray(payload)) {
    const rec = payload as Record<string, unknown>;
    mode = rec['feed_mode'];
    reason = rec['reason'];
    upstream = cleanText(rec['upstream'], UPSTREAM_MAX);
    const c = rec['count'];
    if (typeof c === 'number' && Number.isInteger(c) && c >= 0) count = c;
  }
  const badge = describeFeedMode(mode, reason);
  const parts: string[] = [badge.label];
  parts.push(count === null ? 'item count unreported' : `${count} item${count === 1 ? '' : 's'}`);
  parts.push(upstream === null ? 'upstream unreported' : `upstream: ${upstream}`);
  const summary = parts.join(' · ');
  return Object.freeze({ badge, upstream, count, summary, announce: `${badge.announce} ${summary}.` });
}
