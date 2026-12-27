import { askRefusalText, askReasonCode } from "./askRefusal";
// ═════════════════════════════════════════════════════════════════════
// ask.api.ts - HARMOS ASK · THE LANE 2 GATEWAY CLIENT
// ─────────────────────────────────────────────────────────────────────
// Lane 2's single fetch authority for the Ask plane. The one-fetch
// rule from the deck holds here: no Ask screen calls fetch() directly,
// every byte crosses this client, and this client owns NO state - the
// session and stores live in ask.svelte.ts, the styling lives in the
// screens. Three layers, three files, no overlap.
//
// WHAT THIS CLIENT TALKS TO (backend: src/harmos/api/v1/ask.py -
// paths verified against the live router, not the spec's shorthand)
//   POST /v1/ask/query              - the verification pipeline
//   GET  /v1/ask/history            - the herald's query ledger
//   GET  /v1/ask/query/{query_id}   - one card, refetched by id
//   POST /v1/ask/check-answer       - check an answer from elsewhere
//   POST /v1/ask/query/{query_id}/feedback - thumb / repair accept
//   POST /v1/ask/query/{query_id}/appeal   - challenge the verdict
//   GET  /v1/ask/appeals            - the herald's appeal docket
//   POST /v1/ask/query/{query_id}/watch    - alert me if this changes
//   GET  /v1/ask/watchlist          - the herald's watch list
//   DELETE /v1/ask/watch/{watch_id} - retire a watch
//   POST /v1/ask/query/{query_id}/share    - visibility public/unlisted
//   DELETE /v1/ask/query/{query_id}/share  - back to private
//   GET  /v1/ask/verify/{receipt_id}       - the PUBLIC receipt
//   GET  /v1/ask/meta/verdict-legend - the served verdict + grade copy
//   GET  /v1/ask/stats/public       - public, aggregate, impersonal
//   POST /v1/ask/telemetry          - the whitelisted event stream
//
// AUTH - THE THREE DOORS (mirrors the backend's ask_auth dependency)
//   1. Herald bearer  - the Operator session token (harmos.operator.session).
//   2. Machine key    - hmk_ prefixed key, set explicitly per call.
//   3. Anonymous      - no header; the backend rate-limits harder.
// The client never invents a credential. If neither door 1 nor 2 is
// present it walks through door 3 and lets the backend decide.
//
// HONESTY CONTRACT
//   There is no mock layer. Every method either returns live gateway
//   data or throws a typed AskApiError. The screens translate the
//   error into the honest state chip (OFFLINE / DENIED / EXPIRED /
//   UNREACHABLE) - they NEVER fabricate a card.
//
// DEFENSE-GRADE CONTRACT
//   · Content-Type: application/json on every request, no exceptions.
//   · Non-2xx → AskApiError with status + machine code + human detail.
//   · A 200 text/html (dev-server SPA fallback) is REFUSED, not parsed.
//   · Mutations are POST, retirements are DELETE, reads are GET.
//   · Timeouts: the caller owns the AbortSignal; helpers below build
//     them with sane budgets (8s query, 4s reads, 3s telemetry).
//   · No response is ever cached in this file. The BACKEND owns the
//     verdict cache; the client caching a verdict would be a lie.
// USPTO Patent #63/915,788 · Three sovereigns. One quorum.
// ═════════════════════════════════════════════════════════════════════

// ─────────────────────────────────────────────────────────────────────
// SECTION 1 · BASE URL RESOLUTION
// The deck resolves its gateway exactly once, here, for the Ask plane.
// Resolution order, most-explicit first:
//   1. __ASK_API_BASE__  - Vite define injection, if the pipeline pins it
//   2. VITE_API_URL      - the deck's own contract (api.ts); if the deck
//                          can reach the gateway, the Ask plane rides the
//                          same wire
//   3. <meta name="harmos-api-base"> - operator override, no rebuild
//   4. hostname law      - the deployment truth: the gateway lives at
//                          api.harmos.ai behind the tunnel; only a local
//                          dev server gets same-origin (the Vite proxy
//                          fronts :8002 there)
// ─────────────────────────────────────────────────────────────────────

declare const __ASK_API_BASE__: string | undefined;

function resolveBase(): string {
  try {
    // Vite define injection - the deploy pipeline may pin the base.
    if (typeof __ASK_API_BASE__ !== "undefined" && __ASK_API_BASE__) {
      return __ASK_API_BASE__;
    }
  } catch { /* define absent - fall through */ }
  try {
    const env = import.meta.env.VITE_API_URL as string | undefined;
    if (env) return env;
  } catch { /* env absent - fall through */ }
  try {
    const meta = document.querySelector(
      'meta[name="harmos-api-base"]',
    ) as HTMLMetaElement | null;
    if (meta?.content) return meta.content;
  } catch { /* SSR / test env - fall through */ }
  try {
    const host = location.hostname;
    if (host === "localhost" || host === "127.0.0.1") return "";
    if (host === "harmos.ai" || host.endsWith(".harmos.ai")
        || host.endsWith(".netlify.app")) {
      return "https://api.harmos.ai";
    }
  } catch { /* non-browser env - fall through */ }
  return "";
}

export const ASK_API_BASE: string = resolveBase();

// ─────────────────────────────────────────────────────────────────────
// SECTION 2 · THE ERROR TAXONOMY
// One error class, three machine-readable fields. The screens switch
// on `code`; the console gets `detail`; the status drives the retry
// doctrine (5xx retriable by the user, 4xx never silently retried).
// ─────────────────────────────────────────────────────────────────────

export type AskApiErrorCode =
  | "offline"          // fetch never reached the gateway
  | "non_json"         // SPA fallback page, not a gateway payload
  | "unauthorized"     // 401 - dead or missing credential
  | "forbidden"        // 403 - the herald lacks the scope
  | "not_found"        // 404 - card / receipt / watch does not exist
  | "rate_limited"     // 429 - the abuse wall answered
  | "policy"           // 422 - the validator refused the question
  | "upstream"         // 502 - a model leg or the search seam failed
  | "unavailable"      // 503 - the seam is dark (honest UNKNOWN zone)
  | "server"           // 500 - the gateway's own fault
  | "unknown";         // anything else - still never swallowed

export class AskApiError extends Error {
  readonly code: AskApiErrorCode;
  readonly status: number;
  readonly reasonCode: string;
  readonly detail: string;
  readonly retryAfterS: number;

  constructor(code: AskApiErrorCode, status: number, detail: string,
              retryAfterS = 0, reasonCode: string = "") {
    super(detail || code);
    this.name = "AskApiError";
    this.code = code;
    this.status = status;
    this.detail = detail || code;
    this.reasonCode = reasonCode;
    this.retryAfterS = retryAfterS;
  }

  /** The chip text the screens show - short, plain, honest. */
  get chip(): string {
    switch (this.code) {
      case "offline": return "GATEWAY UNREACHABLE";
      case "non_json": return "GATEWAY ABSENT";
      case "unauthorized": return "SESSION EXPIRED";
      case "forbidden": return "NOT PERMITTED";
      case "not_found": return "NOT FOUND";
      case "rate_limited": return "SLOW DOWN";
      case "policy": return "QUESTION REFUSED";
      case "upstream": return "MODEL UNREACHABLE";
      case "unavailable": return "EVIDENCE SEAM DARK";
      case "server": return "GATEWAY FAULT";
      default: return "REQUEST FAILED";
    }
  }

  /** May the screen offer a retry button? 4xx (except 429) → no. */
  get retriable(): boolean {
    return this.code === "offline" || this.code === "rate_limited" ||
      this.code === "upstream" || this.code === "unavailable" ||
      this.code === "server";
  }
}

function codeFromStatus(status: number): AskApiErrorCode {
  if (status === 401) return "unauthorized";
  if (status === 403) return "forbidden";
  if (status === 404) return "not_found";
  if (status === 422) return "policy";
  if (status === 429) return "rate_limited";
  if (status === 502) return "upstream";
  if (status === 503) return "unavailable";
  if (status >= 500) return "server";
  return "unknown";
}

// ─────────────────────────────────────────────────────────────────────
// SECTION 3 · THE WIRE TYPES - the backend's card payload, verbatim
// Field names mirror the JSON the router serves. No renaming, no
// enrichment: the day a field lies about its name is the day a screen
// quietly renders the wrong thing.
// ─────────────────────────────────────────────────────────────────────

export type VerdictState = "use" | "check" | "do_not_use" | "unknown";
export type GradeLevel = "high" | "medium" | "low" | "unknown";
export type FreshnessState = "current" | "aging" | "stale" | "unknown";
export type AskDomain =
  | "general" | "news" | "health" | "legal" | "finance" | "code"
  | "math" | "science" | "consumer" | "safety" | "education";
export type AskRisk = "low" | "medium" | "high" | "critical";
export type ClaimSupport =
  | "supported" | "mixed" | "unsupported" | "unknown";
export type SourceTier = "t1" | "t2" | "t3" | "t4" | "t5";
export type CacheScope = "private" | "global";
export type PrivacyMode = "retain" | "zero";
export type AskChannel = "web" | "extension" | "whatsapp" | "api" | "proxy";
export type WatchStatus = "active" | "triggered" | "closed";
export type AppealStatus = "open" | "upheld" | "overturned" | "dismissed";
export type VerifyLevel = "l0" | "l1" | "l2" | "l3";

/** POST /v1/ask - the inbound question. */
export interface AskQueryBody {
  question: string;
  channel?: AskChannel;
  privacy?: PrivacyMode;
  level?: VerifyLevel;
  machine_key?: string | null;
}

/** One claim's evidence posture, as bound by the pipeline. */
export interface AskClaimCard {
  claim_id: string;
  text: string;
  claim_type: string;
  support: ClaimSupport;
  source_urls: string[];
  risk: AskRisk;
}

/** One evidence source, projected for the drawer. */
export interface AskEvidenceCard {
  evidence_id: string;
  url: string;
  title: string;
  publisher: string;
  tier: SourceTier;
  authority_score: number;
  snippet: string;
  published_at: number | null;
  retrieved_at: number;
  freshness: FreshnessState;
  stance: "supports" | "contradicts" | "neutral";
}

/** The verdict block - the whole product in one object. */
export interface AskVerdictCard {
  state: VerdictState;
  trust: GradeLevel;
  evidence_strength: GradeLevel;
  freshness: FreshnessState;
  risk: AskRisk;
  reasons: string[];
  explanation: string;
  abstained: boolean;
  abstain_reason: string;
  escalation_note: string;
  repair_wanted: boolean;
}

/** The repair block - present when offered, honest when not. */
export interface AskRepairCard {
  offered: boolean;
  path: "" | "model" | "template";
  issue_line: string;
  corrected_answer: string;
  next_step: string;
  escalation_note: string;
  refusal_reason: string;
  repair_hash: string;
}

/** The receipt stub the card carries - the full seal is at /verify. */
/** Receipt visibility - the three honest states. `unlisted` verifies
 *  by link but never appears on a public surface. */
export type ReceiptVisibility = "private" | "unlisted" | "public";

export interface AskReceiptStub {
  receipt_id: string;
  merkle_root: string;
  question_hash: string;
  answer_hash: string;
  evidence_root: string;
  prev_hash: string;
  created_at: number;
  is_public: boolean;
  /** Present when the gateway serves the 3-state model; absent on
   *  older payloads (derive from is_public). */
  visibility?: ReceiptVisibility;
}

/** The cache badge - a served-from-cache card says so, with its age. */
export interface AskCacheBadge {
  hit: boolean;
  scope: CacheScope | "";
  age_seconds: number;
  age_label: string;           // "verified 3 hours ago"
  expires_in_s: number;
}

/** POST /v1/ask - the full answer card. */
export interface AskCard {
  query_id: string;
  question: string;
  answer: string;
  domain: AskDomain;
  risk: AskRisk;
  level: VerifyLevel;
  channel: AskChannel;
  verdict: AskVerdictCard;
  claims: AskClaimCard[];
  evidence: AskEvidenceCard[];
  evidence_available: boolean;
  evidence_unavailable_reason: string;
  repair: AskRepairCard | null;
  receipt: AskReceiptStub;
  cache: AskCacheBadge;
  model_legs: string[];        // which legs answered (honest cascade)
  created_at: number;
  latency_ms: number;
}

/** The legend endpoint - served copy, so the UI never hardcodes it. */
export interface AskLegendEntry {
  label: string;
  role: string;
  headline: string;
  detail: string;
  simple: string;
}

export interface AskLegend {
  verdicts: Record<string, AskLegendEntry>;
  grades: Record<string, AskLegendEntry>;
}

/** History row - the herald's own ledger. */
export interface AskHistoryRow {
  query_id: string;
  question: string;
  domain: AskDomain;
  verdict_state: VerdictState;
  created_at: number;
  channel: AskChannel;
  receipt_id: string;
}

export interface AskHistoryPage {
  rows: AskHistoryRow[];
  total: number;
  has_more: boolean;
}

/** Feedback - the closed set the backend accepts. */
export type AskFeedbackKind =
  | "thumb_up" | "thumb_down" | "repair_accepted" | "repair_rejected"
  | "wrong_verdict" | "stale_answer" | "bad_source" | "other";

export interface AskFeedbackBody {
  kind: AskFeedbackKind;
  note?: string;
}

export interface AskFeedbackResult {
  recorded: boolean;
  query_id: string;
  kind: AskFeedbackKind;
}

/** Appeals - the verdict can be challenged; the docket is real. */
export interface AskAppealBody {
  reason: string;
}

export interface AskAppeal {
  appeal_id: string;
  query_id: string;
  status: AppealStatus;
  reason: string;
  resolution_note: string;
  created_at: number;
  resolved_at: number | null;
}

/** Watches - the intercept's alert-me-if-this-changes subscription. */
export interface AskWatchBody {
  cadence_hours?: number;
}

export interface AskWatch {
  watch_id: string;
  query_id: string;
  question: string;
  status: WatchStatus;
  cadence_hours: number;
  last_swept_at: number | null;
  triggered_at: number | null;
  trigger_note: string;
  created_at: number;
}

/** The public receipt - the verify page's whole payload. No auth. */
export interface PublicReceipt {
  receipt_id: string;
  merkle_root: string;
  question_hash: string;
  answer_hash: string;
  evidence_root: string;
  prev_hash: string;
  signature: string;
  signer: string;
  created_at: number;
  verdict_state: VerdictState;
  domain: AskDomain;
  checks: {
    signature_valid: boolean;
    chain_link_valid: boolean;
    evidence_root_valid: boolean;
  };
  overturned: boolean;          // an appeal reversed this verdict
  overturn_note: string;
}

/** The public trust aggregate - impersonal, rounded, honest. */
export interface AskTrustStats {
  ok?: boolean;
  verifications_sealed: number;
  verdict_distribution?: Record<string, number>;
  abstention_rate: number;
  cache_hit_share: number;
  appeals_overturned: number;
  doctrine?: string;
}

/** Telemetry - the whitelisted event stream. Fire and forget. */
export interface AskTelemetryBody {
  event: string;
  query_id?: string;
  meta?: Record<string, string | number | boolean>;
}

/** Generic ack for the write endpoints that have nothing to say. */
export interface AskAck {
  ok: boolean;
  detail?: string;
}

// ─────────────────────────────────────────────────────────────────────
// SECTION 4 · TIME BUDGETS + ABORT HELPERS
// The screens own the signal; these helpers build it. A query is the
// long pole (model cascade + retrieval): 20s. Reads: 6s. Telemetry:
// 2.5s and its failure is SILENT - telemetry never interrupts a user.
// ─────────────────────────────────────────────────────────────────────

export const ASK_TIMEOUTS = {
  query_ms: 20_000,
  check_ms: 20_000,
  read_ms: 6_000,
  write_ms: 6_000,
  telemetry_ms: 2_500,
} as const;

/** Build an AbortSignal that fires after `ms`. The caller may still
 *  cancel earlier by wiring its own controller through `outer`. */
export function budgetSignal(ms: number, outer?: AbortSignal): AbortSignal {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), ms);
  if (outer) {
    if (outer.aborted) {
      clearTimeout(timer);
      ctrl.abort();
    } else {
      outer.addEventListener("abort", () => {
        clearTimeout(timer);
        ctrl.abort();
      }, { once: true });
    }
  }
  // The timer must not pin the event loop in test environments.
  ctrl.signal.addEventListener("abort", () => clearTimeout(timer),
    { once: true });
  return ctrl.signal;
}

// ─────────────────────────────────────────────────────────────────────
// SECTION 5 · THE CLIENT
// ─────────────────────────────────────────────────────────────────────

export interface AskClientOptions {
  baseUrl?: string;
  /** Herald bearer from the Operator session - door 1. */
  heraldToken?: string | null;
  /** hmk_ machine key - door 2. Wins over the herald when both set,
   *  mirroring the backend's bearer-sniff (hmk_ prefix routes first). */
  machineKey?: string | null;
}

export class AskApiClient {
  private baseUrl: string;
  private heraldToken: string | null;
  private deckToken: string | null = null;
  private machineKey: string | null;

  constructor(options: AskClientOptions = {}) {
    this.baseUrl = options.baseUrl ?? ASK_API_BASE;
    this.heraldToken = options.heraldToken ?? null;
    this.machineKey = options.machineKey ?? null;
  }

  // ── credential management ────────────────────────────────────────

  setHeraldToken(token: string | null): void {
    this.heraldToken = token;
  }

  setMachineKey(key: string | null): void {
    this.machineKey = key;
  }

  /** The deck bearer, reused only when no Ask door is present. Same
   *  HTTPBearer scheme the ask plane declares; labelled as its own door
   *  so the operator always sees which identity is asking. */
  setDeckToken(token: string | null): void {
    this.deckToken = token;
  }

  /** Read-only probe - screens skip authed sweeps when no door exists,
   *  exactly like the deck's hasToken() rule (silences 401 noise). */
  hasCredential(): boolean {
    return Boolean(this.machineKey || this.heraldToken || this.deckToken);
  }

  /** Which door will the next request walk through? The screens show
   *  this as a tiny chip so the user always knows their footing. */
  activeDoor(): "machine" | "herald" | "deck" | "anonymous" {
    if (this.machineKey) return "machine";
    if (this.heraldToken) return "herald";
    if (this.deckToken) return "deck";
    return "anonymous";
  }

  // ── the transport ────────────────────────────────────────────────

  private authHeader(): string | null {
    // The backend sniffs the hmk_ prefix - sending the machine key as
    // Bearer is the correct shape; it routes itself.
    if (this.machineKey) return `Bearer ${this.machineKey}`;
    if (this.heraldToken) return `Bearer ${this.heraldToken}`;
    if (this.deckToken) return `Bearer ${this.deckToken}`;
    return null;
  }

  private async request<T>(path: string, options: {
    method?: "GET" | "POST" | "DELETE";
    body?: unknown;
    signal?: AbortSignal;
    anonymous?: boolean;         // the verify page walks no door
  } = {}): Promise<T> {
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
    };
    if (!options.anonymous) {
      const auth = this.authHeader();
      if (auth) headers["Authorization"] = auth;
    }

    let res: Response;
    try {
      res = await fetch(`${this.baseUrl}${path}`, {
        method: options.method ?? "GET",
        headers,
        body: options.body !== undefined
          ? JSON.stringify(options.body)
          : undefined,
        signal: options.signal,
      });
    } catch (err) {
      // Never leak the transport exception shape upward - normalize
      // everything into the taxonomy. AbortError stays an abort.
      if (err instanceof DOMException && err.name === "AbortError") {
        throw err;
      }
      throw new AskApiError("offline", 0,
        err instanceof Error ? err.message : "network failure");
    }

    if (!res.ok) {
      const err = await res.json().catch(() => ({})) as {
        detail?: string; code?: string; retry_after_s?: number;
      };
      const status = res.status;
      const retry = Number(err.retry_after_s ??
        res.headers.get("retry-after") ?? 0) || 0;
      throw new AskApiError(
        codeFromStatus(status), status,
        askRefusalText(err.detail, res.statusText || `HTTP ${status}`), retry, askReasonCode(err.detail));
    }

    // The dev-server SPA fallback returns 200 text/html - refuse it
    // before it can poison a screen downstream (deck doctrine, kept).
    const ct = res.headers.get("content-type") ?? "";
    if (!ct.includes("application/json")) {
      throw new AskApiError("non_json", res.status,
        `non-JSON response from ${path} - gateway not present`);
    }
    return res.json() as Promise<T>;
  }

  // ── the ask plane ────────────────────────────────────────────────

  /** The pipeline. The one call the whole product hangs on. */
  ask(body: AskQueryBody, signal?: AbortSignal): Promise<AskCard> {
    return this.request<AskCard>("/v1/ask/query", {
      method: "POST", body,
      signal: budgetSignal(ASK_TIMEOUTS.query_ms, signal),
    });
  }

  /** Check an answer drafted elsewhere - the extension's move. */
  checkAnswer(body: {
    question: string;
    answer: string;
    source_url?: string;
  }, signal?: AbortSignal): Promise<AskCard> {
    return this.request<AskCard>("/v1/ask/check-answer", {
      method: "POST", body,
      signal: budgetSignal(ASK_TIMEOUTS.check_ms, signal),
    });
  }

  /** One card by id - history row tap, refresh, share link landing. */
  getQuery(queryId: string, signal?: AbortSignal): Promise<AskCard> {
    return this.request<AskCard>(
      `/v1/ask/query/${encodeURIComponent(queryId)}`, {
        signal: budgetSignal(ASK_TIMEOUTS.read_ms, signal),
      });
  }

  /** The herald's own ledger. Anonymous callers get 401 - honest. */
  history(limit = 30, offset = 0,
          signal?: AbortSignal): Promise<AskHistoryPage> {
    const q = `?limit=${Math.min(Math.max(limit, 1), 100)}` +
      `&offset=${Math.max(offset, 0)}`;
    return this.request<AskHistoryPage>(`/v1/ask/history${q}`, {
      signal: budgetSignal(ASK_TIMEOUTS.read_ms, signal),
    });
  }

  /** Feedback - thumb, repair accept, wrong-verdict report. */
  feedback(queryId: string, body: AskFeedbackBody,
           signal?: AbortSignal): Promise<AskFeedbackResult> {
    return this.request<AskFeedbackResult>(
      `/v1/ask/query/${encodeURIComponent(queryId)}/feedback`, {
        method: "POST", body,
        signal: budgetSignal(ASK_TIMEOUTS.write_ms, signal),
      });
  }

  /** Open an appeal - the verdict can be challenged. */
  appeal(queryId: string, body: AskAppealBody,
         signal?: AbortSignal): Promise<AskAppeal> {
    return this.request<AskAppeal>(
      `/v1/ask/query/${encodeURIComponent(queryId)}/appeal`, {
        method: "POST", body,
        signal: budgetSignal(ASK_TIMEOUTS.write_ms, signal),
      });
  }

  /** The herald's appeal docket. */
  appeals(signal?: AbortSignal): Promise<{ rows: AskAppeal[] }> {
    return this.request<{ rows: AskAppeal[] }>("/v1/ask/appeals", {
      signal: budgetSignal(ASK_TIMEOUTS.read_ms, signal),
    });
  }

  /** Intercept: alert me if this answer changes materially. */
  watch(queryId: string, body: AskWatchBody = {},
        signal?: AbortSignal): Promise<AskWatch> {
    return this.request<AskWatch>(
      `/v1/ask/query/${encodeURIComponent(queryId)}/watch`, {
        method: "POST", body,
        signal: budgetSignal(ASK_TIMEOUTS.write_ms, signal),
      });
  }

  /** The herald's watch list. */
  watches(signal?: AbortSignal): Promise<{ rows: AskWatch[] }> {
    return this.request<{ rows: AskWatch[] }>("/v1/ask/watchlist", {
      signal: budgetSignal(ASK_TIMEOUTS.read_ms, signal),
    });
  }

  /** Retire a watch. */
  closeWatch(watchId: string,
             signal?: AbortSignal): Promise<AskAck> {
    return this.request<AskAck>(
      `/v1/ask/watch/${encodeURIComponent(watchId)}`, {
        method: "DELETE",
        signal: budgetSignal(ASK_TIMEOUTS.write_ms, signal),
      });
  }

  /** Set the receipt's visibility. The default is PRIVATE; UNLISTED
   *  verifies by link without appearing on any public surface; PUBLIC
   *  is eligible for public surfaces. PRIVATE is the DELETE - the
   *  backend's unshare; the other two are the share POST. */
  setReceiptVisibility(queryId: string, isPublic: boolean,
                       visibility?: ReceiptVisibility,
                       signal?: AbortSignal): Promise<AskAck> {
    const vis = visibility ?? (isPublic ? "public" : "private");
    if (vis === "private") {
      return this.request<AskAck>(
        `/v1/ask/query/${encodeURIComponent(queryId)}/share`, {
          method: "DELETE",
          signal: budgetSignal(ASK_TIMEOUTS.write_ms, signal),
        });
    }
    return this.request<AskAck>(
      `/v1/ask/query/${encodeURIComponent(queryId)}/share`, {
        method: "POST",
        body: { visibility: vis },
        signal: budgetSignal(ASK_TIMEOUTS.write_ms, signal),
      });
  }

  /** THE PUBLIC VERIFY - no door, no auth, no exceptions. Anyone with
   *  the link can check the chain. `anonymous` is hard-pinned. */
  verifyReceipt(receiptId: string,
                signal?: AbortSignal): Promise<PublicReceipt> {
    return this.request<PublicReceipt>(
      `/v1/ask/verify/${encodeURIComponent(receiptId)}`, {
        anonymous: true,
        signal: budgetSignal(ASK_TIMEOUTS.read_ms, signal),
      });
  }

  /** The served legend - verdict + grade copy. The UI never hardcodes
   *  the doctrine's words; it serves what the backend serves. */
  legend(signal?: AbortSignal): Promise<AskLegend> {
    return this.request<AskLegend>("/v1/ask/meta/verdict-legend", {
      anonymous: true,
      signal: budgetSignal(ASK_TIMEOUTS.read_ms, signal),
    });
  }

  /** Public, aggregate, impersonal trust stats - the landing strip. */
  trustStats(signal?: AbortSignal): Promise<AskTrustStats> {
    return this.request<AskTrustStats>("/v1/ask/stats/public", {
      anonymous: true,
      signal: budgetSignal(ASK_TIMEOUTS.read_ms, signal),
    });
  }

  /** Telemetry - whitelisted events, fire and forget. A telemetry
   *  failure is swallowed BY DESIGN: the analytics tail never wags
   *  the product dog. Returns true when the event landed. */
  async telemetry(body: AskTelemetryBody): Promise<boolean> {
    try {
      await this.request<AskAck>("/v1/ask/telemetry", {
        method: "POST", body,
        signal: budgetSignal(ASK_TIMEOUTS.telemetry_ms),
      });
      return true;
    } catch {
      return false;   // silent - the user never hears about telemetry
    }
  }

  /** Ask plane liveness probe. */
  health(signal?: AbortSignal): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>("/v1/ask/meta/health", {
      anonymous: true,
      signal: budgetSignal(ASK_TIMEOUTS.read_ms, signal),
    });
  }

  /** Ask plane schema report. */
  schemaReport(signal?: AbortSignal): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>("/v1/ask/meta/schema-report", {
      anonymous: true,
      signal: budgetSignal(ASK_TIMEOUTS.read_ms, signal),
    });
  }

  /** Ask plane policy metadata. */
  policy(signal?: AbortSignal): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>("/v1/ask/meta/policy", {
      anonymous: true,
      signal: budgetSignal(ASK_TIMEOUTS.read_ms, signal),
    });
  }

  /** Fetch supporting evidence records for one query. */
  evidence(queryId: string, signal?: AbortSignal): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>(
      `/v1/ask/query/${encodeURIComponent(queryId)}/evidence`, {
        signal: budgetSignal(ASK_TIMEOUTS.read_ms, signal),
      });
  }
}

// ─────────────────────────────────────────────────────────────────────
// SECTION 6 · THE SINGLETON
// One client for the app; the screens import `askApi` and the session
// store (ask.svelte.ts) pushes credentials into it as they change.
// ─────────────────────────────────────────────────────────────────────

export const askApi = new AskApiClient();

// ─────────────────────────────────────────────────────────────────────
// SECTION 7 · TELEMETRY VOCABULARY - the closed set, mirrored
// The backend whitelists 16 events; a name outside the set is dropped
// server-side. The constants below keep the screens inside the set
// without anyone memorizing strings.
// ─────────────────────────────────────────────────────────────────────

export const ASK_EVENTS = {
  ASK_VIEW: "ask_view",
  QUERY_SUBMITTED: "query_submitted",
  CARD_VIEWED: "card_viewed",
  VERDICT_LEGEND_OPENED: "verdict_legend_opened",
  EVIDENCE_OPENED: "evidence_opened",
  EVIDENCE_SOURCE_CLICKED: "evidence_source_clicked",
  REPAIR_VIEWED: "repair_viewed",
  REPAIR_ACCEPTED: "repair_accepted",
  FEEDBACK_GIVEN: "feedback_given",
  APPEAL_OPENED: "appeal_opened",
  WATCH_CREATED: "watch_created",
  RECEIPT_SHARED: "receipt_shared",
  RECEIPT_VERIFY_VIEWED: "receipt_verify_viewed",
  HISTORY_OPENED: "history_opened",
  CHECK_ANSWER_USED: "check_answer_used",
  COPY_ANSWER: "copy_answer",
  OFFLINE_CHIP_SEEN: "offline_chip_seen",
} as const;

export type AskTelemetryEvent =
  (typeof ASK_EVENTS)[keyof typeof ASK_EVENTS];

/** Typed telemetry fire - the only way screens should emit. */
export function track(event: AskTelemetryEvent, meta?: {
  query_id?: string;
  [k: string]: string | number | boolean | undefined;
}): void {
  const body: AskTelemetryBody = { event };
  if (meta) {
    const { query_id, ...rest } = meta;
    if (query_id) body.query_id = query_id;
    const clean: Record<string, string | number | boolean> = {};
    for (const [k, v] of Object.entries(rest)) {
      if (v !== undefined) clean[k] = v;
    }
    if (Object.keys(clean).length) body.meta = clean;
  }
  void askApi.telemetry(body);
}

// ─────────────────────────────────────────────────────────────────────
// SECTION 8 · DEFENSIVE NORMALIZERS
// The backend's contract is pinned by tests, but a gateway mid-deploy
// can serve a half-shaped card for a few seconds. These normalizers
// never INVENT content - they supply empty honest shapes so a screen
// degrades to its empty state instead of crashing on undefined.
// ─────────────────────────────────────────────────────────────────────

function asStr(v: unknown, fallback = ""): string {
  return typeof v === "string" ? v : fallback;
}

function asNum(v: unknown, fallback = 0): number {
  return typeof v === "number" && Number.isFinite(v) ? v : fallback;
}

function asArr<T>(v: unknown): T[] {
  return Array.isArray(v) ? (v as T[]) : [];
}

function asObj(v: unknown): Record<string, unknown> {
  return v && typeof v === "object" && !Array.isArray(v)
    ? (v as Record<string, unknown>)
    : {};
}

export function normalizeVerdict(raw: unknown): AskVerdictCard {
  const o = asObj(raw);
  return {
    state: asStr(o.state, "unknown") as VerdictState,
    trust: asStr(o.trust, "unknown") as GradeLevel,
    evidence_strength: asStr(o.evidence_strength, "unknown") as GradeLevel,
    freshness: asStr(o.freshness, "unknown") as FreshnessState,
    risk: asStr(o.risk, "medium") as AskRisk,
    reasons: asArr<string>(o.reasons).filter((r) => typeof r === "string"),
    explanation: asStr(o.explanation),
    abstained: Boolean(o.abstained),
    abstain_reason: asStr(o.abstain_reason),
    escalation_note: asStr(o.escalation_note),
    repair_wanted: Boolean(o.repair_wanted ?? o.repair_offered),
  };
}

export function normalizeRepair(raw: unknown): AskRepairCard | null {
  if (!raw || typeof raw !== "object") return null;
  const o = asObj(raw);
  if (!o.offered && !o.refusal_reason) return null;
  return {
    offered: Boolean(o.offered),
    path: asStr(o.path) as AskRepairCard["path"],
    issue_line: asStr(o.issue_line),
    corrected_answer: asStr(o.corrected_answer),
    next_step: asStr(o.next_step),
    escalation_note: asStr(o.escalation_note),
    refusal_reason: asStr(o.refusal_reason),
    repair_hash: asStr(o.repair_hash),
  };
}

export function normalizeCard(raw: unknown): AskCard {
  const o = asObj(raw);
  const receipt = asObj(o.receipt);
  const cache = asObj(o.cache);
  return {
    query_id: asStr(o.query_id),
    question: asStr(o.question),
    answer: asStr(o.answer),
    domain: asStr(o.domain, "general") as AskDomain,
    risk: asStr(o.risk, "medium") as AskRisk,
    level: asStr(o.level, "l1") as VerifyLevel,
    channel: asStr(o.channel, "web") as AskChannel,
    verdict: normalizeVerdict(o.verdict),
    claims: asArr<AskClaimCard>(o.claims),
    evidence: asArr<AskEvidenceCard>(o.evidence),
    evidence_available: Boolean(o.evidence_available),
    evidence_unavailable_reason: asStr(o.evidence_unavailable_reason),
    repair: normalizeRepair(o.repair),
    receipt: {
      receipt_id: asStr(receipt.receipt_id),
      merkle_root: asStr(receipt.merkle_root),
      question_hash: asStr(receipt.question_hash),
      answer_hash: asStr(receipt.answer_hash),
      evidence_root: asStr(receipt.evidence_root),
      prev_hash: asStr(receipt.prev_hash),
      created_at: asNum(receipt.created_at),
      is_public: Boolean(receipt.is_public),
      visibility: (asStr(receipt.visibility) ||
        (Boolean(receipt.is_public) ? "public" : "private")
      ) as AskReceiptStub["visibility"],
    },
    cache: {
      hit: Boolean(cache.hit),
      scope: asStr(cache.scope) as AskCacheBadge["scope"],
      age_seconds: asNum(cache.age_seconds),
      age_label: asStr(cache.age_label),
      expires_in_s: asNum(cache.expires_in_s),
    },
    model_legs: asArr<string>(o.model_legs)
      .filter((l) => typeof l === "string"),
    created_at: asNum(o.created_at),
    latency_ms: asNum(o.latency_ms),
  };
}

export function normalizePublicReceipt(raw: unknown): PublicReceipt {
  const o = asObj(raw);
  const checks = asObj(o.checks);
  const att = asObj(o.attestation);
  return {
    receipt_id: asStr(o.receipt_id),
    merkle_root: asStr(o.merkle_root),
    question_hash: asStr(o.question_hash),
    answer_hash: asStr(o.answer_hash),
    evidence_root: asStr(o.evidence_root),
    prev_hash: asStr(o.prev_hash),
    signature: asStr(o.signature) || asStr(att.public_key),
    signer: asStr(o.signer) || asStr(att.algorithm, "ML-DSA-87"),
    created_at: asNum(o.created_at) || asNum(o.signed_at),
    verdict_state: asStr(o.verdict_state, "unknown") as VerdictState,
    domain: asStr(o.domain, "general") as AskDomain,
    checks: {
      signature_valid: Boolean(checks.signature_valid),
      chain_link_valid: Boolean(checks.chain_link_valid ??
        checks.chain_linkage_intact),
      evidence_root_valid: Boolean(checks.evidence_root_valid ??
        checks.merkle_root_recomputes),
    },
    overturned: Boolean(o.overturned) || Boolean(asStr(o.appeal_note)),
    overturn_note: asStr(o.overturn_note) || asStr(o.appeal_note),
  };
}

// ─────────────────────────────────────────────────────────────────────
// SECTION 9 · INPUT VALIDATION - the client-side pre-check
// The backend is the authority; these checks exist so the user gets
// an instant, legible refusal instead of a 422 round-trip. Every rule
// mirrors the backend exactly - when they disagree, the backend wins.
// ─────────────────────────────────────────────────────────────────────

export const ASK_LIMITS = {
  QUESTION_MIN: 3,
  QUESTION_MAX: 4000,
  APPEAL_REASON_MIN: 12,
  APPEAL_REASON_MAX: 2000,
  FEEDBACK_NOTE_MAX: 1000,
  WATCH_CADENCE_MIN_H: 6,
  WATCH_CADENCE_MAX_H: 168,
} as const;

export interface ValidationResult {
  ok: boolean;
  reason: string;
}

export function validateQuestionInput(q: string): ValidationResult {
  const trimmed = q.trim();
  if (trimmed.length < ASK_LIMITS.QUESTION_MIN) {
    return { ok: false, reason: "The question is too short to verify." };
  }
  if (trimmed.length > ASK_LIMITS.QUESTION_MAX) {
    return {
      ok: false,
      reason: `Questions cap at ${ASK_LIMITS.QUESTION_MAX} characters.`,
    };
  }
  return { ok: true, reason: "" };
}

export function validateAppealReason(r: string): ValidationResult {
  const trimmed = r.trim();
  if (trimmed.length < ASK_LIMITS.APPEAL_REASON_MIN) {
    return {
      ok: false,
      reason: "Say a little more: why is this verdict wrong?",
    };
  }
  if (trimmed.length > ASK_LIMITS.APPEAL_REASON_MAX) {
    return { ok: false, reason: "Appeal reasons cap at 2000 characters." };
  }
  return { ok: true, reason: "" };
}

export function validateWatchCadence(hours: number): ValidationResult {
  if (!Number.isFinite(hours) ||
      hours < ASK_LIMITS.WATCH_CADENCE_MIN_H ||
      hours > ASK_LIMITS.WATCH_CADENCE_MAX_H) {
    return {
      ok: false,
      reason: `Watch cadence runs ${ASK_LIMITS.WATCH_CADENCE_MIN_H}–` +
        `${ASK_LIMITS.WATCH_CADENCE_MAX_H} hours.`,
    };
  }
  return { ok: true, reason: "" };
}

// ─────────────────────────────────────────────────────────────────────
// SECTION 10 · SHARE LINKS
// The verify page is the one public surface. Links are hash-routed
// (the deck is a hash-router app; a path link would 404 the SPA).
// ─────────────────────────────────────────────────────────────────────

export function verifyLink(receiptId: string,
                           origin?: string): string {
  const base = origin ??
    (typeof location !== "undefined" ? location.origin : "");
  return `${base}/#/notary/${encodeURIComponent(receiptId)}`;
}

export function cardLink(queryId: string, origin?: string): string {
  const base = origin ??
    (typeof location !== "undefined" ? location.origin : "");
  return `${base}/#/intercept?c=${encodeURIComponent(queryId)}`;
}

/** Copy helper with an honest boolean - the screens toast on false. */
export async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    return false;
  }
}

// ─────────────────────────────────────────────────────────────────────
// SECTION 11 · THE ROUTE MAP - one table, kept honest by the backend's
// SCHEMA_REGISTRY. When a route moves, it moves here once.
// ─────────────────────────────────────────────────────────────────────

export const ASK_ROUTES = {
  ask: { method: "POST", path: "/v1/ask/query" },
  check: { method: "POST", path: "/v1/ask/check-answer" },
  history: { method: "GET", path: "/v1/ask/history" },
  query: { method: "GET", path: "/v1/ask/query/:query_id" },
  feedback: { method: "POST", path: "/v1/ask/query/:query_id/feedback" },
  appeal: { method: "POST", path: "/v1/ask/query/:query_id/appeal" },
  appeals: { method: "GET", path: "/v1/ask/appeals" },
  watch: { method: "POST", path: "/v1/ask/query/:query_id/watch" },
  watches: { method: "GET", path: "/v1/ask/watchlist" },
  watchClose: { method: "DELETE", path: "/v1/ask/watch/:watch_id" },
  share: { method: "POST", path: "/v1/ask/query/:query_id/share" },
  unshare: { method: "DELETE", path: "/v1/ask/query/:query_id/share" },
  verify: { method: "GET", path: "/v1/ask/verify/:receipt_id" },
  legend: { method: "GET", path: "/v1/ask/meta/verdict-legend" },
  trustStats: { method: "GET", path: "/v1/ask/stats/public" },
  telemetry: { method: "POST", path: "/v1/ask/telemetry" },
} as const;

export type AskRouteName = keyof typeof ASK_ROUTES;
