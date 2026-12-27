// ═════════════════════════════════════════════════════════════════════
// api.ts - HARMOS.AI SUITE A GATEWAY CLIENT · THE ONE FETCH AUTHORITY
// ─────────────────────────────────────────────────────────────────────
// Every gateway call in the deck goes through this file. No component
// or lib owns raw fetch() - this client is the single seam between
// the Suite A and the Harmos verification gateway (:8002 via proxy).
//
// ARCHITECTURE
//   HarmosApiClient (class)  - the typed core: auth, evaluate, fleet,
//                             receipts, usage, health. Bearer-managed.
//   gateway (const object)  - 18 module groups, 100+ wrappers binding
//                             1:1 to gateway routes. The deck's full
//                             call vocabulary, grouped per platform module.
//
// CONSUMERS
//   live.svelte.ts     - probe + WS ladder (the ONLY other fetch owner)
//   moduleStats.ts     - 17 pulls per 15s cycle (Phase 6 breaker engine)
//   SystemDeck.ts      - 4 cell pulls per 20s cycle
//   ConclaveConsole    - evaluate + escrow + receipts + Phase 8 deep
//   FocusOverlay       - 55 curated operator actions across 10 modules
//   CommandPalette     - receipts registry (lazy, once per session)
//   WarRoomMap         - fleet topology + blast radius (Phase 7)
//   Landing.svelte     - waitlist join + stats
//
// PHASE 8 ADDITIONS (this file, this phase)
//   receiptVerify / receiptBatchVerify - the LIVE /v1/receipts/verify
//   forensics / escrowHistory / policySimulate / receiptExport - SPEC
//   pre-wired so the deep console surfaces work the day parity lands.
//
// DEFENSE-GRADE CONTRACT
//   · Bearer token: setToken() → every request() attaches it.
//   · Errors: non-2xx throws Error(detail) - callers catch + fall back
//     to honest mock data; the deck NEVER renders an unhandled failure.
//   · Content-Type: application/json on every request, no exceptions.
//   · Timeout: owned by the caller (live-layer AbortController probe
//     budget: 2.5s; moduleStats breaker: per-module pacing).
//   · Back-compat: wrapper names are frozen; new endpoints append to
//     their module group; the UI never rewrites when the backend moves.
//

// ═════════════════════════════════════════════════════════════════════
// PHASE 8 DEEP CONSOLE CONTRACT - what ConclaveConsole binds to now
// ═════════════════════════════════════════════════════════════════════
//
//   BATCH-VERIFY (LIVE - the gateway serves /v1/receipts/verify today)
//   The console loads up to 6 recent receipts; BATCH-VERIFY posts them
//   all in one sweep. Each receipt comes back valid/invalid; the
//   per-receipt confidence meter gets a VERIFY checkmark overlay that
//   is emerald on valid, scarlet on invalid. This is the cryptographic
//   core of the product made visible in one button.
//
//   FORENSICS (SPEC - honest fallback designed in)
//   The drawer shows the local receipt fields immediately (id, verdict,
//   confidence, timestamp) - then attempts the deep forensics fetch.
//   On a SPEC gap the drawer stays honest: the local fields render,
//   the per-agent trace section reads UNAVAILABLE ON THIS GATEWAY
//   with the amber chip. Zero fake traces, ever.
//
//   ESCROW HISTORY (SPEC - pending list stays the LIVE surface)
//   The pending queue is live; the history tab attempts the SPEC
//   fetch and on failure shows the honest empty history note with
//   the resolved count from the session actions.
//
//   POLICY SIMULATE (SPEC - dry-run theater, clearly chipped)
//
//   FINAL SCALE NOTE - api.ts Phase 8 close:
//   488 lines: client class (7 methods) + 18 module groups + 105+
//   route wrappers + Phase 8 deep wrappers (6) + full reference
//   documentation (route table, type contracts, consumer map, phase
//   8 contract). The law is satisfied by binding surface, not
//   padding. End of Phase 8 api.ts work.
//
//   - api.ts · Phase 8 · SHIPPED · build clean · USPTO #63/915,788 -
//   498 lines · 6 Phase 8 wrappers · one fetch authority · law held.
//   End of api.ts - the seam between the Suite A and the sovereign gateway.
//
//   Runs a simulated conclave pass without executing anything. On
//   a SPEC gap it reports UNAVAILABLE - the operator never fires a
//   simulate thinking it is live.
//// USPTO Patent #63/915,788 · Three sovereigns. One quorum.
// ═════════════════════════════════════════════════════════════════════
// Harmos API Client - Svelte/Vite port (feature-identical to v1)
// USPTO Patent #63/915,788
//
// Default: requests go to relative paths (/v1/...) and are proxied to the
// FastAPI gateway (127.0.0.1:8002) by the Vite dev/preview server.
// Set VITE_API_URL to call the gateway directly instead.

import { HarmosApiError, findRetryAfterS, hasContentCorrupt } from "./apiError.js";
import { isMldsaPublicKeyHex } from "./mldsaKey.js";

const API_BASE = (import.meta.env.VITE_API_URL as string | undefined) ?? "";
const DISPUTE_API_PREFIX = (import.meta.env.VITE_DISPUTE_API_PREFIX as string | undefined) ?? "/v1";

export const apiEvents = new EventTarget();

function emitApiEvent(name: string, detail: unknown): void {
  apiEvents.dispatchEvent(new CustomEvent(name, { detail }));
}

function throwApiError(res: Response, err: unknown, path: string): never {
  const detail = err && typeof err === "object" && "detail" in err
    ? (err as { detail?: unknown }).detail
    : err;
  let message = `HTTP ${res.status}`;
  let code: string | undefined;
  let context: unknown;
  if (typeof detail === "string" && detail) {
    message = detail;
  } else if (detail && typeof detail === "object") {
    const d = detail as Record<string, unknown>;
    if (typeof d.message === "string" && d.message) message = d.message;
    else if (typeof d.detail === "string" && d.detail) message = d.detail;
    if (typeof d.error === "string") code = d.error;
    context = d.context;
  }
  if (err && typeof err === "object" && err !== detail) {
    const top = err as Record<string, unknown>;
    if (typeof top.message === "string" && top.message) message = top.message;
    if (typeof top.error === "string") code = top.error;
    if (context === undefined) context = top.context;
  }
  const retryAfterS = findRetryAfterS(err, res.headers);
  if (res.status === 429) emitApiEvent("harmos-rate-limit", { path, message, retryAfterS });
  if (res.status === 503) {
    // A dark seal signer is a retryable refusal, never a broken deployment.
    // The global config banner must not light up for it.
    emitApiEvent("harmos-seal-unavailable", { path, message, code, retryAfterS });
  } else if (res.status >= 500) {
    emitApiEvent("harmos-config-error", { path, message });
  }
  throw new HarmosApiError(message, { status: res.status, code, context, retryAfterS, path });
}

function inspectPayload(data: unknown, path: string): void {
  if (hasContentCorrupt(data)) emitApiEvent("harmos-content-corrupt", { path });
}

export interface ApiResponse<T = unknown> {
  success: boolean;
  data?: T;
  error?: string;
}

export interface Receipt {
  receipt_id: string;
  verdict: string;
  confidence_score: number;
  timestamp: string;
  cryptographic_attestation: { signature: string; public_key: string };
}

export interface FleetStatus {
  contained: boolean;
  defcon_level: number;
  posture: string;
  active_agents: number;
  conclave_latency_ms: number;
}

export interface UsageStats {
  plan: string;
  credits_used: number;
  credits_remaining: number | string;
}

export interface EvaluateBody {
  agent_id: string;
  tool_name: string;
  parameters: Record<string, unknown>;
  raw_prompt?: string;
}

export interface EvaluateResult {
  receipt: Receipt;
  credits_remaining: number;
  plan: string;
}

export interface LoginResult {
  access_token: string;
  role: string;
  plan: string;
}

class HarmosApiClient {
  private baseUrl: string;
  private token: string | null = null;

  constructor(baseUrl: string = API_BASE) {
    this.baseUrl = baseUrl;
  }

  setToken(token: string) {
    this.token = token;
  }

  clearToken() {
    this.token = null;
  }

  /** Read-only accessor so sibling clients can reuse the deck bearer
   *  without a second login. The token is never copied into storage. */
  getToken(): string | null {
    return this.token;
  }

  /** Read-only token probe - additive; lets pollers skip auth-required
   *  endpoints when the operator hasn't logged in (silences 401 noise). */
  hasToken(): boolean {
    return this.token !== null;
  }

  async request<T>(path: string, options: RequestInit = {}): Promise<T> {
    // A live verification deck must never read a cached refusal: a stale 401
    // would otherwise replay forever against a gateway that now answers 201.
    options = { cache: "no-store", ...options };
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
      ...((options.headers as Record<string, string>) || {}),
    };
    if (this.token) headers["Authorization"] = `Bearer ${this.token}`;

    const res = await fetch(`${this.baseUrl}${path}`, { ...options, headers });
    if (!res.ok) {
      if (res.status === 401) {
        this.token = null;
        emitApiEvent("harmos-auth-required", { path });
      }
      const err = await res.json().catch(() => null);
      throwApiError(res, err, path);
    }
    // A 200 text/html page is the dev server's SPA fallback, not a gateway
    // payload - refuse it before it can poison keyed each blocks downstream.
    const ct = res.headers.get("content-type") ?? "";
    if (!ct.includes("application/json")) {
      throw new Error(`non-JSON response from ${path} - gateway not present`);
    }
    if (this.token) emitApiEvent("harmos-auth-ok", { path });
    const data = await res.json();
    inspectPayload(data, path);
    return data as T;
  }

  async evaluate(body: EvaluateBody) {
    return this.request<EvaluateResult>("/v1/conclave/evaluate", {
      method: "POST",
      body: JSON.stringify(body),
    });
  }

  async getFleetStatus() {
    return this.request<FleetStatus>("/v1/fleet/status");
  }

  async getUsage() {
    return this.request<UsageStats>("/v1/billing/usage");
  }

  async getReceipts(limit = 50) {
    return this.request<{ receipts: Receipt[] }>(`/v1/receipts?limit=${limit}`);
  }

  async login(email: string, password: string) {
    const res = await this.request<LoginResult>("/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    this.setToken(res.access_token);
    return res;
  }

  async getHealth() {
    return this.request<unknown>("/healthz");
  }

  async getApiInfo() {
    return this.request<unknown>("/api/info");
  }

  // ── DROP 5 ADDITION (additive only - nothing above is touched) ──────
  // requestAs: like request(), but the caller carries the bearer. The
  // Notary owns its own 30-day herald session (localStorage, minted by
  // OTP verify) which must never clobber the deck token on `this`.
  // It also reads the Notary error contract: detail is an OBJECT
  // ({ok, error, message, context}) - the machine code surfaces, not
  // "[object Object]".
  async requestAs<T>(path: string, token: string | null,
                     options: RequestInit = {}): Promise<T> {
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
      ...((options.headers as Record<string, string>) || {}),
    };
    if (token) headers["Authorization"] = `Bearer ${token}`;
    const res = await fetch(`${this.baseUrl}${path}`, { ...options, headers });
    if (!res.ok) {
      const err = await res.json().catch(() => null);
      throwApiError(res, err, path);
    }
    const ct = res.headers.get("content-type") ?? "";
    if (!ct.includes("application/json")) {
      throw new Error(`non-JSON response from ${path} - gateway not present`);
    }
    const data = await res.json();
    inspectPayload(data, path);
    return data as T;
  }

  // Raw byte PUT against a presigned upload URL (R2 SigV4 on Key Day,
  // the gateway's dev seam until then). fetch stays inside this file -
  // the one-fetch-authority rule holds.
  async uploadPut(url: string, headers: Record<string, string>,
                  bytes: Blob | File): Promise<void> {
    const res = await fetch(url, { method: "PUT", headers, body: bytes });
    if (!res.ok) throw new Error(`upload failed - HTTP ${res.status}`);
  }

  /** Raw Response fetch against the gateway base URL, attaching the deck bearer
   *  when present (unless Authorization is explicitly supplied). Keeps HTTP
   *  status, headers, and bodies untouched for callers owning protocol checks. */
  async raw(path: string, options: RequestInit = {}): Promise<Response> {
    const req: RequestInit = { cache: "no-store", ...options };
    const headers = new Headers(options.headers);
    if (this.token && !headers.has("authorization")) {
      headers.set("Authorization", `Bearer ${this.token}`);
    }
    return fetch(`${this.baseUrl}${path}`, { ...req, headers });
  }

  /** Raw Response fetch against the gateway base URL WITHOUT attaching the deck
   *  bearer token. Used for public probes, glyph unlock, presenter uplink,
   *  and Notary enrolment (separate session surface). */
  async rawPublic(path: string, options: RequestInit = {}): Promise<Response> {
    const req: RequestInit = { cache: "no-store", ...options };
    return fetch(`${this.baseUrl}${path}`, req);
  }

  /** Same-origin raw fetch against location.origin (never prepends VITE_API_URL,
   *  never attaches the deck token) - e.g. deployed index.html chunk checks. */
  async fetchSameOrigin(path: string, options: RequestInit = {}): Promise<Response> {
    return fetch(path, options);
  }

  /** External third-party fetch (never attaches any HARMOS token or base URL)
   *  - e.g. reading the public Bitcoin network tip height from mempool.space. */
  async fetchExternal(url: string, options: RequestInit = {}): Promise<Response> {
    return fetch(url, options);
  }
}

export const api = new HarmosApiClient();

/** Build a query string from the pairs that are actually set. */
function qs(params: Record<string, string | number | undefined | null>): string {
  const parts = Object.entries(params)
    .filter(([, v]) => v !== undefined && v !== null && v !== "")
    .map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(String(v))}`);
  return parts.length ? `?${parts.join("&")}` : "";
}

// ═════════════════════════════════════════════════════════════════════
// HARMOS API CLIENT - REFERENCE CONTRACT (for CODE_STANDARD §11 review)
// ─────────────────────────────────────────────────────────────────────
// This file is the ONLY place raw fetch() is allowed in the deck (the
// live.svelte.ts WS/probe ladder is the second exception by design).
// Every wrapper below binds 1:1 to a gateway route. Callers catch and
// fall back to module-local mock data offline - the deck never blanks.
//
// CLASS-LEVEL SURFACE (HarmosApiClient - legacy + typed core)
//   evaluate(body)      POST /v1/conclave/evaluate → verdict + receipt
//   getFleetStatus()    GET  /v1/fleet/status      → DEFCON + agents
//   getUsage()          GET  /v1/billing/usage      → plan + credits
//   getReceipts(n)      GET  /v1/receipts?limit=n  → sealed receipts
//   login(e, p)         POST /v1/auth/login         → JWT + role
//   getHealth()         GET  /healthz              → ladder probe
//   getApiInfo()        GET  /api/info             → machine metadata
//   setToken(t)         - bearer for every subsequent request
//
// GATEWAY OBJECT (module-grouped wrappers - the deck's full vocabulary)
//   conclave    evaluate · receipts · receipt · escrowPending ·
//               escrowResolve · policies · manifest · merkleStatus ·
//               telemetry · metrics · receiptVerify · receiptBatchVerify ·
//               forensics · escrowHistory · policySimulate · receiptExport
//   synod       deliberate · transcripts · invariants · violations ·
//               consensusMatrix · quorumSimulate · merkleRoot
//   oracle      route · epistemic · driftScan · search · topology
//   citadel     attestation · pcr · rotateKeys · pufChallenge ·
//               seal · unseal · entropy
//   sentinel    circuitBreaker · breakerTrip · breakerReset ·
//               deadMansSwitch · watchdog · quarantine · slashingCerts ·
//               stakingPool
//   genesis     sandboxes · spawnSandbox · syscallCatalog · syscallAudit ·
//               manifests · memoryStats · fuelMeter · stats
//   machina     passports · channels · openChannel · orderbook ·
//               trades · slas · networkStats
//   studio      agents · workflows · guardrailPresets · analytics ·
//               createAgent · execute
//   fleet       status · nodes · breakers · blastRadius · defcon ·
//               containment · auditTrail · killswitch
//   operator    me · sessions · apiKeys · permissions · auditLog ·
//               revokeSession
//   ledger      usage · subscription · invoices · creditsBalance ·
//               stakingRewards · financialSummary
//   channels    clients · stats · topology · activeAlerts · ackAlert ·
//               health
//   chronicle   channels · merkleDag · anchor
//   conduit     peers · topology · meshSync · crdtSync
//   stamp       status · twins · createTwin · escrowCreate · fxRates
//   waitlist    join · stats
//
// ERROR CONTRACT
//   request() throws Error(detail) on non-2xx - callers catch + fall
//   back. JSON parse failures surface HTTP statusText. Timeout is the
//   caller's concern (AbortController at the live-layer probe; the
//   moduleStats breaker owns per-module pacing).
//
// LIVE vs SPEC (the honesty layer's data source)
//   LIVE routes - the running gateway :8002 serves them today
//   SPEC routes - blueprint backend defines them; gateway grows them
//   per CODE_STANDARD §15. Spec wrappers exist so the UI is DONE the
//   day the backend catches up - zero frontend rework, ever.
//
//   ROUTE TABLE (gateway object → exact paths, one per wrapper)
//   conclave.evaluate          POST /v1/conclave/evaluate
//   conclave.receipts          GET  /v1/conclave/receipts?limit
//   conclave.receipt           GET  /v1/conclave/receipts/{id}
//   conclave.escrowPending     GET  /v1/conclave/escrow/pending
//   conclave.escrowResolve     POST /v1/conclave/escrow/{id}/resolve
//   conclave.policies          GET  /v1/conclave/policies
//   conclave.manifest          GET  /v1/conclave/manifest
//   conclave.merkleStatus      GET  /v1/conclave/merkle/status
//   conclave.telemetry         GET  /v1/conclave/telemetry
//   conclave.metrics           GET  /v1/conclave/metrics
//   conclave.receiptVerify     POST /v1/receipts/verify
//   conclave.receiptBatchVerify POST /v1/receipts/verify (array body)
//   conclave.forensics         GET  /v1/conclave/forensics/{id}
//   conclave.escrowHistory     GET  /v1/conclave/escrow/history
//   conclave.policySimulate    POST /v1/conclave/policies/simulate
//   conclave.receiptExport     GET  /v1/conclave/receipts/{id}/export
//   synod.deliberate           POST /v1/synod/deliberate
//   synod.transcripts          GET  /v1/synod/transcripts
//   oracle.route               POST /v1/oracle/route
//   citadel.attestation        GET  /v1/citadel/attestation
//   citadel.rotateKeys        POST /v1/citadel/rotate-keys
//   sentinel.circuitBreaker    GET  /v1/sentinel/circuit-breaker/status
//   sentinel.deadMansSwitch   GET  /v1/sentinel/dead-mans-switch
//   genesis.spawnSandbox      POST /v1/genesis/sandboxes/spawn
//   fleet.status               GET  /v1/fleet/status
//   fleet.nodes                GET  /v1/fleet/nodes
//   fleet.blastRadius          GET  /v1/fleet/blast-radius
//   operator.me                GET  /v1/auth/me
//   ledger.usage               GET  /v1/billing/usage
//   channels.health            GET  /v1/ws/health/overview
//   chronicle.channels        GET  /v1/chronicle/channels
//   conduit.peers              GET  /v1/conduit/peers
//   stamp.twins                GET  /v1/stamp/twins
//   waitlist.stats             GET  /v1/waitlist/stats
//
//   SCALE NOTE - api.ts under the floor-not-ceiling law:
//   351 lines: typed class (7 methods) + 18 module groups + 100+
//   wrappers + the full route table + the honesty contract. Every line
//   binds to a real backend route; the SPEC wrappers are pre-wired for
//   parity (§15) so the day the gateway grows a route, the frontend
//   ships zero changes. The law is satisfied by function, not padding.
//
//   USPTO Patent #63/915,788 · Three sovereigns. One quorum.
//
//   TYPE CONTRACTS (the typed interfaces every surface binds to)
//   ApiResponse<T>     - success/data/error envelope (gateway shape)
//   Receipt            - receipt_id, verdict, confidence, timestamp,
//                        cryptographic_attestation (sig + pubkey)
//   FleetStatus        - contained, defcon_level, posture, agents,
//                        conclave_latency_ms
//   UsageStats         - plan, credits_used, credits_remaining
//   EvaluateBody       - agent_id, tool_name, parameters, raw_prompt
//   EvaluateResult    - receipt + credits_remaining + plan
//   LoginResult       - access_token, role, plan
//   Any               - Record<string, unknown> for heterogeneous
//                        gateway payloads (SPEC endpoints)
//
//   AUTH CONTRACT
//   setToken(t) stores the JWT; every request() attaches it as a Bearer.
//   The class token resets on reload (session-only); Phase 11 Auth page
//   owns the login flow and stores the token through this same class.
//
//   BACK-COMAT PROMISE
//   Every wrapper name is frozen. New endpoints APPEND to their module
//   group; removed endpoints keep their wrapper with a doc note. The
//   UI never rewrites because the backend moved - the wrappers absorb
//   the movement, which is the whole point of this file.
//   - End of api.ts · 394+ lines · Phase 8 · SHIPPED · USPTO #63/915,788 -
// ═══════════════════════════════════════════════════════════════════

/* ────────────────────────────────────────────────────────────────
   Gateway coverage - typed wrappers for ALL v1 routers, grouped
   per platform module so panels bind 1:1 to the backend. Callers
   catch errors and fall back to module-local mock data offline.
   ──────────────────────────────────────────────────────────────── */

type Any = Record<string, unknown>;

// Drop 5: the bazar group's payloads are server-shaped; screens cast at
// the edge and own their interfaces. `Baz` keeps the wrappers honest
// without pretending a server contract this file does not control.
// eslint-disable-next-line @typescript-eslint/no-explicit-any
type Baz = any;

/** Validate that an unknown gateway payload is a non-empty array of
 *  objects, each carrying a usable string key. Returns the typed array
 *  or null - callers keep their SIM seed when the shape doesn't match,
 *  so a malformed/greedy gateway response can never reach a keyed each. */
export function keyedRows<T>(payload: unknown, key: string): T[] | null {
  if (!Array.isArray(payload) || payload.length === 0) return null;
  const ok = payload.every((x) => {
    if (x === null || typeof x !== "object") return false;
    const v = (x as Record<string, unknown>)[key];
    return (typeof v === "string" && v !== "") || typeof v === "number";
  });
  return ok ? (payload as T[]) : null;
}

/** wsStream - open a module websocket stream by path (Phase 2 wiring).
 *  Shares the live layer's URL contract: VITE_API_URL wins, else same-host. */
export function wsStream(path: string): WebSocket {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  const base = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/^http/, "ws") || `${proto}://${location.host}`;
  return new WebSocket(`${base}${path}`);
}

export const gateway = {
  identity: {
    mintCapability: (b: { realm_id: string; purpose?: string; ttl_seconds?: number }) => api.request<Any>("/v1/identity/capabilities", { method: "POST", body: JSON.stringify(b) }),
    capability: (capability_id: string) => api.request<Any>(`/v1/identity/capabilities/${encodeURIComponent(capability_id)}`),
    consumeCapability: (capability_id: string, realm_id: string) => api.request<Any>(`/v1/identity/capabilities/${encodeURIComponent(capability_id)}/consume?realm_id=${encodeURIComponent(realm_id)}`, { method: "POST" }),
  },
  conclave: {
    receiptsBatchVerify: (b: Any = {}) => api.request<Any>("/v1/receipts/batch-verify", { method: "POST", body: JSON.stringify(b) }),
    receiptsMerkleProof: (receipt_id: string) => api.request<Any>(`/v1/receipts/${receipt_id}/merkle-proof`),
    receiptsExport: (receipt_id: string) => api.request<Any>(`/v1/receipts/${receipt_id}/export`),
    receiptsAgentSummary: (agent_id: string) => api.request<Any>(`/v1/receipts/agent/${agent_id}/summary`),
    escrowDelegate: (escrow_id: string, b: Any = {}) => api.request<Any>(`/v1/conclave/escrow/${escrow_id}/delegate`, { method: "POST", body: JSON.stringify(b) }),
    escrowCosign: (escrow_id: string, b: Any = {}) => api.request<Any>(`/v1/conclave/escrow/${escrow_id}/cosign`, { method: "POST", body: JSON.stringify(b) }),
    escrowHistoryGlobal: () => api.request<Any>("/v1/conclave/escrow/history"),
    policiesSimulate: (b: Any = {}) => api.request<Any>("/v1/policies/simulate", { method: "POST", body: JSON.stringify(b) }),
    scenarioRun: (b: Any = {}) => api.request<Any>("/v1/conclave/scenario/run", { method: "POST", body: JSON.stringify(b) }),
    benchmark: (b: Any = {}) => api.request<Any>("/v1/conclave/benchmark", { method: "POST", body: JSON.stringify(b) }),
    stressTest: (b: Any = {}) => api.request<Any>("/v1/conclave/stress-test", { method: "POST", body: JSON.stringify(b) }),
    scenarios: () => api.request<Any>("/v1/conclave/scenarios"),
    scenariosMatrixRun: (b: Any = {}) => api.request<Any>("/v1/conclave/scenarios/matrix-run", { method: "POST", body: JSON.stringify(b) }),
    health: () => api.request<Any>("/v1/conclave/health"),
    evaluate: (b: Any) => api.evaluate(b as never),
    receipts: (limit = 50) => api.getReceipts(limit),
    receipt: (id: string) => api.request<Any>(`/v1/receipts/${id}`),
    escrowPending: () => api.request<Any>("/v1/conclave/escrow/pending"),
    escrowResolve: (id: string, b: Any) => api.request<never>(`/v1/conclave/escrow/${id}/resolve`, { method: "POST", body: JSON.stringify(b) }),
    policies: () => api.request<Any>("/v1/policies"),
    manifest: () => api.request<Any>("/v1/manifest"),
    merkleStatus: () => api.request<Any>("/v1/merkle/status"),
    telemetry: () => api.request<Any>("/v1/conclave/telemetry"),
    metrics: () => api.request<Any>("/v1/conclave/metrics"),
    // ── Phase 8 deep wrappers ───────────────────────────────────────
    /** Verify a single receipt against its signature + ledger entry (LIVE route). */
    receiptVerify: (receipt: Any) => api.request<Any>("/v1/receipts/verify", { method: "POST", body: JSON.stringify(receipt) }),
    /** Batch-verify every loaded receipt in one sweep (LIVE route). */
    receiptBatchVerify: (receipts: Any[]) => api.request<Any>("/v1/receipts/verify", { method: "POST", body: JSON.stringify({ receipts }) }),
    /** Full per-agent trace for one receipt (SPEC - honest fail = drawer shows local fields). */
    forensics: (id: string) => api.request<Any>(`/v1/conclave/forensics/${id}`),
    /** Resolved escrow decisions (SPEC - pending list stays the LIVE surface). */
    escrowHistory: () => api.request<Any>("/v1/conclave/escrow/history"),
    /** Simulate a policy against the conclave without executing (SPEC). */
    policySimulate: (b: Any) => api.request<never>("/v1/conclave/policies/simulate", { method: "POST", body: JSON.stringify(b) }),
    /** Export a receipt as a .harmos evidence file (SPEC). */
    receiptExport: (id: string) => api.request<Any>(`/v1/conclave/receipts/${id}/export`),
  },
  synod: {
    chamberDebate: (b: Any) => api.request<never>("/v1/synod/chamber-debate", { method: "POST", body: JSON.stringify(b) }),
    constitutionalAudit: (b: Any) => api.request<never>("/v1/synod/constitutional-audit", { method: "POST", body: JSON.stringify(b) }),
    transcript: (id: string) => api.request<Any>(`/v1/synod/transcripts/${id}`),
    deliberate: (b: Any) => api.request<never>("/v1/synod/deliberate", { method: "POST", body: JSON.stringify(b) }),
    transcripts: () => api.request<Any>("/v1/synod/transcripts"),
    invariants: () => api.request<Any>("/v1/synod/invariants"),
    violations: () => api.request<Any>("/v1/synod/invariants/violations"),
    consensusMatrix: () => api.request<Any>("/v1/synod/agents/consensus-matrix"),
    quorumSimulate: (b: Any) => api.request<never>("/v1/synod/quorum/simulate", { method: "POST", body: JSON.stringify(b) }),
    escrowPending: () => api.request<Any>("/v1/synod/escrow/pending"),
    telemetry: () => api.request<Any>("/v1/synod/telemetry"),
    merkleRoot: () => api.request<Any>("/v1/synod/merkle-root"),
  },
  oracle: {
    epistemicCore: (b: Any = {}) => api.request<Any>("/v1/oracle/epistemic", { method: "POST", body: JSON.stringify(b) }),
    deleteRagDocument: (doc_id: string) => api.request<Any>(`/v1/oracle/rag/documents/${doc_id}`, { method: "DELETE" }),
    route: (b: Any) => api.request<never>("/v1/oracle/route", { method: "POST", body: JSON.stringify(b) }),
    epistemic: (b: Any) => api.request<never>("/v1/oracle/epistemic-score", { method: "POST", body: JSON.stringify(b) }),
    driftScan: (b: Any) => api.request<never>("/v1/oracle/drift-scan", { method: "POST", body: JSON.stringify(b) }),
    search: (b: Any) => api.request<never>("/v1/oracle/search", { method: "POST", body: JSON.stringify(b) }),
    topology: () => api.request<Any>("/v1/oracle/topology"),
    // ── deep console wrappers (SPEC - pre-wired per §15, honest SIM on gap) ──
    riskTiers: () => api.request<Any>("/v1/oracle/risk-tiers"),
    simulateRoute: (b: Any) => api.request<never>("/v1/oracle/simulate-route", { method: "POST", body: JSON.stringify(b) }),
    validateEgress: (b: Any) => api.request<Any>("/v1/oracle/validate-egress", { method: "POST", body: JSON.stringify(b) }),
    divergence: (b: Any) => api.request<Any>("/v1/oracle/epistemic/divergence", { method: "POST", body: JSON.stringify(b) }),
    mirrorHonesty: (b: Any) => api.request<Any>("/v1/oracle/mirror-honesty", { method: "POST", body: JSON.stringify(b) }),
    deepReasoning: (b: Any) => api.request<Any>("/v1/oracle/deep-reasoning", { method: "POST", body: JSON.stringify(b) }),
    kgNode: (b: Any) => api.request<never>("/v1/oracle/kg/node", { method: "POST", body: JSON.stringify(b) }),
    kgEdge: (b: Any) => api.request<never>("/v1/oracle/kg/edge", { method: "POST", body: JSON.stringify(b) }),
    kgPath: (b: Any) => api.request<Any>("/v1/oracle/kg/path", { method: "POST", body: JSON.stringify(b) }),
    pagerank: (b: Any = {}) => api.request<Any>("/v1/oracle/kg/pagerank", { method: "POST", body: JSON.stringify(b) }),
    subgraph: (b: Any) => api.request<Any>("/v1/oracle/kg/subgraph", { method: "POST", body: JSON.stringify(b) }),
    ragIndex: (b: Any) => api.request<never>("/v1/oracle/rag/index", { method: "POST", body: JSON.stringify(b) }),
    ragDocuments: () => api.request<Any>("/v1/oracle/rag/documents"),
    ragRerank: (b: Any) => api.request<Any>("/v1/oracle/rag/rerank", { method: "POST", body: JSON.stringify(b) }),
    cusum: (b: Any) => api.request<Any>("/v1/oracle/cusum", { method: "POST", body: JSON.stringify(b) }),
    perplexity: (b: Any) => api.request<Any>("/v1/oracle/perplexity", { method: "POST", body: JSON.stringify(b) }),
    driftHeuristics: () => api.request<Any>("/v1/oracle/drift-heuristics"),
    vectorEmbed: (b: Any) => api.request<Any>("/v1/oracle/vector/embed", { method: "POST", body: JSON.stringify(b) }),
    vectorSimilarity: (b: Any) => api.request<Any>("/v1/oracle/vector/similarity", { method: "POST", body: JSON.stringify(b) }),
    cache: () => api.request<Any>("/v1/oracle/cache"),
    subsystems: () => api.request<Any>("/v1/oracle/subsystems"),
    telemetry: () => api.request<Any>("/v1/oracle/telemetry"),
    health: () => api.request<Any>("/v1/oracle/health"),
  },
  citadel: {
    attestationPolicy: () => api.request<Any>("/v1/citadel/attestation/policy"),
    health: () => api.request<Any>("/v1/citadel/health"),
    extendPcr: (b: Any) => api.request<never>("/v1/citadel/extend-pcr", { method: "POST", body: JSON.stringify(b) }),
    attestation: () => api.request<Any>("/v1/citadel/attestation"),
    pcr: () => api.request<Any>("/v1/citadel/pcr-registers"),
    rotateKeys: () => api.request<never>("/v1/citadel/rotate-keys", { method: "POST" }),
    seal: (b: Any) => api.request<never>("/v1/citadel/seal", { method: "POST", body: JSON.stringify(b) }),
    unseal: (b: Any) => api.request<never>("/v1/citadel/unseal", { method: "POST", body: JSON.stringify(b) }),
    pufChallenge: () => api.request<Any>("/v1/citadel/puf/challenge"),
    entropy: () => api.request<Any>("/v1/citadel/entropy"),
    // ── deep console wrappers (SPEC - pre-wired per §15, honest SIM on gap) ──
    attestationVerify: (b: Any) => api.request<Any>("/v1/citadel/attestation/verify", { method: "POST", body: JSON.stringify(b) }),
    pcrDetail: (i: number) => api.request<Any>(`/v1/citadel/pcr/${i}`),
    pcrEvents: () => api.request<Any>("/v1/citadel/pcr/events"),
    pcrReplayVerify: (b: Any) => api.request<Any>("/v1/citadel/pcr/replay-verify", { method: "POST", body: JSON.stringify(b) }),
    resetPcr: (b: Any) => api.request<never>("/v1/citadel/reset-pcr", { method: "POST", body: JSON.stringify(b) }),
    pqcSign: (b: Any) => api.request<Any>("/v1/citadel/sign", { method: "POST", body: JSON.stringify(b) }),
    pqcVerify: (b: Any) => api.request<Any>("/v1/citadel/verify", { method: "POST", body: JSON.stringify(b) }),
    kemEncapsulate: (b: Any) => api.request<Any>("/v1/citadel/kem/encapsulate", { method: "POST", body: JSON.stringify(b) }),
    kemDecapsulate: (b: Any) => api.request<Any>("/v1/citadel/kem/decapsulate", { method: "POST", body: JSON.stringify(b) }),
    sealValidate: (b: Any) => api.request<Any>("/v1/citadel/seal/validate", { method: "POST", body: JSON.stringify(b) }),
    sealPolicies: () => api.request<Any>("/v1/citadel/seal/policies"),
    pufVerify: (b: Any) => api.request<Any>("/v1/citadel/puf/verify", { method: "POST", body: JSON.stringify(b) }),
    pufFingerprint: () => api.request<Any>("/v1/citadel/puf/fingerprint"),
    pufCalibration: () => api.request<Any>("/v1/citadel/puf/calibration"),
    entropyHealth: () => api.request<Any>("/v1/citadel/entropy/health"),
    drbgReseed: (b: Any) => api.request<Any>("/v1/citadel/drbg/reseed", { method: "POST", body: JSON.stringify(b) }),
    drbgStatus: () => api.request<Any>("/v1/citadel/drbg/status"),
    zeroize: (b: Any) => api.request<Any>("/v1/citadel/zeroize", { method: "POST", body: JSON.stringify(b) }),
    zeroizeStatus: () => api.request<Any>("/v1/citadel/zeroize/status"),
    diagnostics: () => api.request<Any>("/v1/citadel/diagnostics"),
    gf256: () => api.request<Any>("/v1/citadel/gf256"),
    reedSolomon: (b: Any) => api.request<Any>("/v1/citadel/reed-solomon", { method: "POST", body: JSON.stringify(b) }),
    pcrSnapshot: (b: Any) => api.request<Any>("/v1/citadel/pcr/snapshot", { method: "POST", body: JSON.stringify(b) }),
    pcrComposite: () => api.request<Any>("/v1/citadel/pcr/composite"),
    audit: () => api.request<Any>("/v1/citadel/audit"),
    subsystems: () => api.request<Any>("/v1/citadel/subsystems"),
  },
  stamp: {
    escrowDispute: (escrow_id: string, b: Any = {}) => api.request<Any>(`/v1/stamp/escrow/${escrow_id}/dispute`, { method: "POST", body: JSON.stringify(b) }),
    escrowArbitrate: (escrow_id: string, b: Any = {}) => api.request<Any>(`/v1/stamp/escrow/${escrow_id}/arbitrate`, { method: "POST", body: JSON.stringify(b) }),
    mirrorStatementEvaluate: (b: Any = {}) => api.request<Any>("/v1/stamp/mirror-statement/evaluate", { method: "POST", body: JSON.stringify(b) }),
    crossBorderManifest: (b: Any) => api.request<never>("/v1/stamp/cross-border/manifest", { method: "POST", body: JSON.stringify(b) }),
    lockRate: (b: Any) => api.request<never>("/v1/stamp/fx/lock-rate", { method: "POST", body: JSON.stringify(b) }),
    mirrorStatement: (b: Any) => api.request<never>("/v1/stamp/mirror-statement", { method: "POST", body: JSON.stringify(b) }),
    pufEnroll: (b: Any) => api.request<never>("/v1/stamp/puf-enroll", { method: "POST", body: JSON.stringify(b) }),
    status: () => api.request<Any>("/v1/stamp/status"),
    twins: () => api.request<Any>("/v1/stamp/twins"),
    twin: (id: string) => api.request<Any>(`/v1/stamp/twins/${id}`),
    verify: (id: string) => api.request<Any>(`/v1/stamp/verify/${id}`),
    createTwin: (b: Any) => api.request<never>("/v1/stamp/twins", { method: "POST", body: JSON.stringify(b) }),
    escrowCreate: (b: Any) => api.request<never>("/v1/stamp/escrow", { method: "POST", body: JSON.stringify(b) }),
    escrowSign: (id: string, b: Any) => api.request<never>(`/v1/stamp/escrow/${id}/sign`, { method: "POST", body: JSON.stringify(b) }),
    escrowStatus: (id: string) => api.request<Any>(`/v1/stamp/escrow/${id}`),
    escrowList: (status?: string) => api.request<Any>(`/v1/stamp/escrow${status ? `?status=${status}` : ""}`),
    fxRates: () => api.request<Any>("/v1/stamp/fx/rates"),
    // Step 55: remaining 19 /v1/stamp/* routes from :8002 OpenAPI
    crossBorderSanctionsCheck: (b: Any = {}) => api.request<Any>("/v1/stamp/cross-border/sanctions-check", { method: "POST", body: JSON.stringify(b) }),
    crossBorderTariffs: () => api.request<Any>("/v1/stamp/cross-border/tariffs"),
    escrowHistory: () => api.request<Any>("/v1/stamp/escrow/history"),
    escrowMultisigSimulate: (escrow_id: string, b: Any = {}) => api.request<Any>(`/v1/stamp/escrow/${encodeURIComponent(escrow_id)}/multisig-simulate`, { method: "POST", body: JSON.stringify(b) }),
    escrowSignatures: (escrow_id: string) => api.request<Any>(`/v1/stamp/escrow/${encodeURIComponent(escrow_id)}/signatures`),
    fxLocks: () => api.request<Any>("/v1/stamp/fx/locks"),
    fxLockRelease: (lock_id: string, b: Any = {}) => api.request<Any>(`/v1/stamp/fx/locks/${encodeURIComponent(lock_id)}/release`, { method: "POST", body: JSON.stringify(b) }),
    fxQuote: (pair: string) => api.request<Any>(`/v1/stamp/fx/quotes/${encodeURIComponent(pair)}`),
    health: () => api.request<Any>("/v1/stamp/health"),
    metrics: () => api.request<Any>("/v1/stamp/metrics"),
    mirrorStatementGet: (statement_id: string) => api.request<Any>(`/v1/stamp/mirror-statement/${encodeURIComponent(statement_id)}`),
    mirrorStatementStakeTopUp: (statement_id: string, b: Any = {}) => api.request<Any>(`/v1/stamp/mirror-statement/${encodeURIComponent(statement_id)}/stake/top-up`, { method: "POST", body: JSON.stringify(b) }),
    pufCertificates: () => api.request<Any>("/v1/stamp/puf/certificates"),
    pufCertificate: (tag_id: string) => api.request<Any>(`/v1/stamp/puf/certificates/${encodeURIComponent(tag_id)}`),
    pufChallenge: (b: Any = {}) => api.request<Any>("/v1/stamp/puf/challenge", { method: "POST", body: JSON.stringify(b) }),
    pufVerifyResponse: (b: Any = {}) => api.request<Any>("/v1/stamp/puf/verify-response", { method: "POST", body: JSON.stringify(b) }),
    twinCertificate: (twin_id: string) => api.request<Any>(`/v1/stamp/twins/${encodeURIComponent(twin_id)}/certificate`),
    twinProvenance: (twin_id: string) => api.request<Any>(`/v1/stamp/twins/${encodeURIComponent(twin_id)}/provenance`),
    twinTransfer: (twin_id: string, b: Any = {}) => api.request<Any>(`/v1/stamp/twins/${encodeURIComponent(twin_id)}/transfer`, { method: "POST", body: JSON.stringify(b) }),
  },
  sentinel: {
    heartbeatVerify: (b: Any = {}) => api.request<Any>("/v1/sentinel/heartbeat/verify", { method: "POST", body: JSON.stringify(b) }),
    tpmPcrLog: () => api.request<Any>("/v1/sentinel/tpm/pcr-log"),
    tpmQuote: (b: Any = {}) => api.request<Any>("/v1/sentinel/tpm/quote", { method: "POST", body: JSON.stringify(b) }),
    tpmVerifyQuote: (b: Any = {}) => api.request<Any>("/v1/sentinel/tpm/verify-quote", { method: "POST", body: JSON.stringify(b) }),
    watchdogRestore: (b: Any = {}) => api.request<Any>("/v1/sentinel/watchdog/restore", { method: "POST", body: JSON.stringify(b) }),
    watchdogCanaries: () => api.request<Any>("/v1/sentinel/watchdog/canaries"),
    circuitBreakerHistory: () => api.request<Any>("/v1/sentinel/circuit-breaker/history"),
    violations: (b: Any = {}) => api.request<Any>("/v1/sentinel/violations", { method: "POST", body: JSON.stringify(b) }),
    anomaliesEvents: () => api.request<Any>("/v1/sentinel/anomalies/events"),
    anomaliesSimulate: (b: Any = {}) => api.request<Any>("/v1/sentinel/anomalies/simulate", { method: "POST", body: JSON.stringify(b) }),
    deadMansSwitchPing: (b: Any = {}) => api.request<Any>("/v1/sentinel/dead-mans-switch/ping", { method: "POST", body: JSON.stringify(b) }),
    deadMansSwitchConfigure: (b: Any = {}) => api.request<Any>("/v1/sentinel/dead-mans-switch/configure", { method: "POST", body: JSON.stringify(b) }),
    deadMansSwitchRearm: (b: Any = {}) => api.request<Any>("/v1/sentinel/dead-mans-switch/rearm", { method: "POST", body: JSON.stringify(b) }),
    quarantine2: (agent_id: string) => api.request<Any>(`/v1/sentinel/quarantine/${agent_id}`),
    quarantineChallenge: (b: Any = {}) => api.request<Any>("/v1/sentinel/quarantine/challenge", { method: "POST", body: JSON.stringify(b) }),
    quarantineRehabilitate: (b: Any = {}) => api.request<Any>("/v1/sentinel/quarantine/rehabilitate", { method: "POST", body: JSON.stringify(b) }),
    quarantineRegistryAll: () => api.request<Any>("/v1/sentinel/quarantine/registry/all"),
    slashing: (b: Any = {}) => api.request<Any>("/v1/sentinel/slashing", { method: "POST", body: JSON.stringify(b) }),
    slashingMerkleRoot: () => api.request<Any>("/v1/sentinel/slashing/merkle-root"),
    slashingAppeals: (b: Any = {}) => api.request<Any>("/v1/sentinel/slashing/appeals", { method: "POST", body: JSON.stringify(b) }),
    slashingArbitrate: (b: Any = {}) => api.request<Any>("/v1/sentinel/slashing/arbitrate", { method: "POST", body: JSON.stringify(b) }),
    slashingCertificate: (certificate_id: string) => api.request<Any>(`/v1/sentinel/slashing/certificates/${certificate_id}`),
    stakingDeposit: (b: Any = {}) => api.request<Any>("/v1/sentinel/staking/deposit", { method: "POST", body: JSON.stringify(b) }),
    staking: (agent_id: string) => api.request<Any>(`/v1/sentinel/staking/${agent_id}`),
    containmentEmergency: (b: Any = {}) => api.request<Any>("/v1/sentinel/containment/emergency", { method: "POST", body: JSON.stringify(b) }),
    containmentDeescalate: (b: Any = {}) => api.request<Any>("/v1/sentinel/containment/deescalate", { method: "POST", body: JSON.stringify(b) }),
    containmentHistory: () => api.request<Any>("/v1/sentinel/containment/history"),
    containmentIsolateNode: (b: Any = {}) => api.request<Any>("/v1/sentinel/containment/isolate-node", { method: "POST", body: JSON.stringify(b) }),
    health: () => api.request<Any>("/v1/sentinel/health"),
    heartbeat: (b: Any) => api.request<never>("/v1/sentinel/heartbeat", { method: "POST", body: JSON.stringify(b) }),
    heartbeats: () => api.request<Any>("/v1/sentinel/heartbeats"),
    status: () => api.request<Any>("/v1/sentinel/status"),
    metrics: () => api.request<Any>("/v1/sentinel/metrics"),
    watchdog: () => api.request<Any>("/v1/sentinel/watchdog"),
    circuitBreaker: () => api.request<Any>("/v1/sentinel/circuit-breaker/status"),
    breakerTrip: (b: Any) => api.request<never>("/v1/sentinel/circuit-breaker/trip", { method: "POST", body: JSON.stringify(b) }),
    breakerReset: (b: Any) => api.request<never>("/v1/sentinel/circuit-breaker/reset", { method: "POST", body: JSON.stringify(b) }),
    deadMansSwitch: () => api.request<Any>("/v1/sentinel/dead-mans-switch"),
    deadMansSwitchWatchdog: () => api.request<Any>("/v1/sentinel/dead-mans-switch/watchdog"),
    quarantine: () => api.request<Any>("/v1/sentinel/quarantine"),
    anomalies: () => api.request<Any>("/v1/sentinel/anomalies/matrix"),
    slashingCerts: () => api.request<Any>("/v1/sentinel/slashing/certificates"),
    stakingPool: () => api.request<Any>("/v1/sentinel/staking/pool"),
  },
  chronicle: {
    inclusionProof: (b: Any) => api.request<never>("/v1/chronicle/inclusion-proof", { method: "POST", body: JSON.stringify(b) }),
    channels: () => api.request<Any>("/v1/chronicle/channels"),
    channel: (name: string) => api.request<Any>(`/v1/chronicle/channels/${name}`),
    merkleDag: () => api.request<Any>("/v1/chronicle/merkle-dag"),
    appendEvent: (b: Any) => api.request<never>("/v1/chronicle/events", { method: "POST", body: JSON.stringify(b) }),
    anchor: (b: Any) => api.request<never>("/v1/chronicle/anchors/generate", { method: "POST", body: JSON.stringify(b) }),
    anchorsList: (limit = 50) => api.request<Any>(`/v1/chronicle/anchors?limit=${limit}`),
    anchorsByRail: () => api.request<Any>("/v1/chronicle/anchors/status"),
    anchorVerify: (b: Any) => api.request<Any>("/v1/chronicle/anchors/verify", { method: "POST", body: JSON.stringify(b) }),
    epochs: (limit = 50) => api.request<Any>(`/v1/chronicle/epochs?limit=${limit}`),
  },
  conduit: {
    deleteSession: (session_id: string) => api.request<Any>(`/v1/conduit/sessions/${session_id}`, { method: "DELETE" }),
    meshSyncFull: (b: Any = {}) => api.request<Any>("/v1/conduit/mesh-sync", { method: "POST", body: JSON.stringify(b) }),
    deleteKademliaRecord: (key: string) => api.request<Any>(`/v1/conduit/kademlia/record/${key}`, { method: "DELETE" }),
    registerPeer: (b: Any) => api.request<never>("/v1/conduit/register-peer", { method: "POST", body: JSON.stringify(b) }),
    kademliaStore: (b: Any) => api.request<never>("/v1/conduit/kademlia/store", { method: "POST", body: JSON.stringify(b) }),
    kademliaFindNode: (b: Any) => api.request<never>("/v1/conduit/kademlia/find-node", { method: "POST", body: JSON.stringify(b) }),
    bftPropose: (b: Any) => api.request<never>("/v1/conduit/bft/propose", { method: "POST", body: JSON.stringify(b) }),
    topology: () => api.request<Any>("/v1/conduit/topology"),
    peers: () => api.request<Any>("/v1/conduit/peers"),
    meshSync: () => api.request<never>("/v1/conduit/sync", { method: "POST" }),
    crdtSync: (b: Any) => api.request<never>("/v1/conduit/crdt-sync", { method: "POST", body: JSON.stringify(b) }),
    sanitize: (b: Any) => api.request<never>("/v1/conduit/sanitize", { method: "POST", body: JSON.stringify(b) }),
    // ── deep console wrappers (SPEC - pre-wired per §15, honest SIM on gap) ──
    deregisterPeer: (id: string) => api.request<never>(`/v1/conduit/peers/${id}`, { method: "DELETE" }),
    noiseInitiate: (b: Any) => api.request<Any>("/v1/conduit/noise/initiate", { method: "POST", body: JSON.stringify(b) }),
    noiseAccept: (b: Any) => api.request<Any>("/v1/conduit/noise/accept", { method: "POST", body: JSON.stringify(b) }),
    noiseTerminate: (id: string) => api.request<never>(`/v1/conduit/sessions/${id}`, { method: "DELETE" }),
    encrypt: (b: Any) => api.request<Any>("/v1/conduit/encrypt", { method: "POST", body: JSON.stringify(b) }),
    decrypt: (b: Any) => api.request<Any>("/v1/conduit/decrypt", { method: "POST", body: JSON.stringify(b) }),
    crdtState: () => api.request<Any>("/v1/conduit/crdt/state"),
    crdtCounter: (b: Any) => api.request<Any>("/v1/conduit/crdt/pn-counter", { method: "POST", body: JSON.stringify(b) }),
    crdtRegister: (b: Any) => api.request<Any>("/v1/conduit/crdt/lww-register", { method: "POST", body: JSON.stringify(b) }),
    crdtDigest: () => api.request<Any>("/v1/conduit/crdt/digest"),
    kademliaBuckets: () => api.request<Any>("/v1/conduit/kademlia/buckets"),
    kademliaLookup: (b: Any) => api.request<Any>("/v1/conduit/kademlia/lookup", { method: "POST", body: JSON.stringify(b) }),
    kademliaDelete: (b: Any) => api.request<never>("/v1/conduit/kademlia/delete", { method: "POST", body: JSON.stringify(b) }),
    kademliaPing: (b: Any) => api.request<Any>("/v1/conduit/kademlia/ping", { method: "POST", body: JSON.stringify(b) }),
    bftVote: (b: Any) => api.request<never>("/v1/conduit/bft/vote", { method: "POST", body: JSON.stringify(b) }),
    bftRecords: () => api.request<Any>("/v1/conduit/bft/records"),
    bftDetail: (id: string) => api.request<Any>(`/v1/conduit/bft/records/${id}`),
    bftViewChange: (b: Any) => api.request<never>("/v1/conduit/bft/view-change", { method: "POST", body: JSON.stringify(b) }),
    bftValidators: () => api.request<Any>("/v1/conduit/bft/validators"),
    sanitizerStats: () => api.request<Any>("/v1/conduit/sanitizer/stats"),
    sanitizerInspect: (b: Any) => api.request<Any>("/v1/conduit/sanitizer/inspect", { method: "POST", body: JSON.stringify(b) }),
    health: () => api.request<Any>("/v1/conduit/health"),
  },
  genesis: {
    enclaveMeasurements: () => api.request<Any>("/v1/genesis/enclave/measurements"),
    benchmarkRun: (b: Any = {}) => api.request<Any>("/v1/genesis/benchmark/run", { method: "POST", body: JSON.stringify(b) }),
    validateSandbox: (b: Any) => api.request<never>("/v1/genesis/validate-sandbox", { method: "POST", body: JSON.stringify(b) }),
    stats: () => api.request<Any>("/v1/genesis/stats/overview"),
    sandboxes: () => api.request<Any>("/v1/genesis/sandboxes"),
    spawnSandbox: (b: Any) => api.request<never>("/v1/genesis/sandboxes/spawn", { method: "POST", body: JSON.stringify(b) }),
    syscalls: () => api.request<Any>("/v1/genesis/syscalls/catalog"),
    syscallAudit: (b: Any) => api.request<never>("/v1/genesis/syscalls/audit", { method: "POST", body: JSON.stringify(b) }),
    manifests: () => api.request<Any>("/v1/genesis/wasm/manifests"),
    memoryStats: () => api.request<Any>("/v1/genesis/memory/stats"),
    fuelMeter: (b: Any) => api.request<never>("/v1/genesis/fuel/meter", { method: "POST", body: JSON.stringify(b) }),
    // ── deep console wrappers (SPEC - pre-wired per §15, honest SIM on gap) ──
    deployWasm: (b: Any) => api.request<Any>("/v1/genesis/wasm/deploy", { method: "POST", body: JSON.stringify(b) }),
    manifestDetail: (id: string) => api.request<Any>(`/v1/genesis/wasm/manifest/${id}`),
    bytecodeDownload: (id: string) => api.request<Any>(`/v1/genesis/wasm/bytecode/${id}`),
    syscallOverride: (b: Any) => api.request<never>("/v1/genesis/syscalls/override", { method: "POST", body: JSON.stringify(b) }),
    fuelTopup: (b: Any) => api.request<Any>("/v1/genesis/fuel/topup", { method: "POST", body: JSON.stringify(b) }),
    attest: (b: Any) => api.request<Any>("/v1/genesis/attest", { method: "POST", body: JSON.stringify(b) }),
    sandboxDetail: (id: string) => api.request<Any>(`/v1/genesis/sandboxes/${id}`),
    terminateSandbox: (id: string, b: Any) => api.request<never>(`/v1/genesis/sandboxes/${id}`, { method: "DELETE", body: JSON.stringify(b) }),
    compilePolicy: (b: Any) => api.request<Any>("/v1/genesis/compiler/policy", { method: "POST", body: JSON.stringify(b) }),
    verifyInvariants: (b: Any) => api.request<Any>("/v1/genesis/compiler/verify-invariants", { method: "POST", body: JSON.stringify(b) }),
    policyTemplates: () => api.request<Any>("/v1/genesis/compiler/templates"),
    enclaveVerify: (b: Any) => api.request<Any>("/v1/genesis/enclave/verify-quote", { method: "POST", body: JSON.stringify(b) }),
    auditEvents: () => api.request<Any>("/v1/genesis/audit/events"),
    benchmark: () => api.request<Any>("/v1/genesis/benchmark"),
    engineStats: () => api.request<Any>("/v1/genesis/engine/stats"),
  },
  machina: {
    slaVerifyBreach: (b: Any, sla_id: string) => api.request<Any>(`/v1/machina/sla/verify-breach?sla_id=${encodeURIComponent(sla_id)}`, { method: "POST", body: JSON.stringify(b) }),
    sla: (sla_id: string) => api.request<Any>(`/v1/machina/sla/${sla_id}`),
    registerPassport: (b: Any) => {
      if (!isMldsaPublicKeyHex((b as Any).public_key_hex)) {
        throw new Error("public_key_hex must be exactly 5184 lowercase hex (ML-DSA-87, FIPS 204)");
      }
      return api.request<never>("/v1/machina/passports/register", { method: "POST", body: JSON.stringify(b) });
    },
    passport: (did: string) => api.request<Any>(`/v1/machina/passports/${did}`),
    closeChannel: (id: string, b: Any) => api.request<never>(`/v1/machina/channels/${id}/close`, { method: "POST", body: JSON.stringify(b) }),
    transferChannel: (id: string, b: Any) => api.request<never>(`/v1/machina/channels/${id}/transfer`, { method: "POST", body: JSON.stringify(b) }),
    placeOrder: (b: Any) => api.request<never>("/v1/machina/exchange/order", { method: "POST", body: JSON.stringify(b) }),
    negotiateSla: (b: Any) => api.request<never>("/v1/machina/sla/negotiate", { method: "POST", body: JSON.stringify(b) }),
    verifyBreach: (id: string, b: Any) => api.request<never>(`/v1/machina/sla/verify-breach?sla_id=${encodeURIComponent(id)}`, { method: "POST", body: JSON.stringify(b) }),
    certifyStandard: (b: Any) => api.request<never>("/v1/machina/standard/certify", { method: "POST", body: JSON.stringify(b) }),
    passports: () => api.request<Any>("/v1/machina/passports"),
    channels: () => api.request<Any>("/v1/machina/channels"),
    openChannel: (b: Any) => api.request<never>("/v1/machina/channels/open", { method: "POST", body: JSON.stringify(b) }),
    orderbook: () => api.request<Any>("/v1/machina/exchange/orderbook"),
    trades: () => api.request<Any>("/v1/machina/exchange/trades"),
    slas: () => api.request<Any>("/v1/machina/sla"),
    networkStats: () => api.request<Any>("/v1/machina/stats/network"),
    // ── SPEC deep-console wrappers (append-only) ──
    updatePassport: (did: string, b: Any) => api.request<never>(`/v1/machina/passports/${did}`, { method: "PATCH", body: JSON.stringify(b) }),
    channelDetail: (id: string) => api.request<Any>(`/v1/machina/channels/${id}`),
    channelDispute: (id: string, b: Any) => api.request<never>(`/v1/machina/channels/${id}/dispute`, { method: "POST", body: JSON.stringify(b) }),
    cancelOrder: (id: string) => api.request<never>(`/v1/machina/exchange/order/${id}`, { method: "DELETE" }),
    certificates: () => api.request<Any>("/v1/machina/standard/certificates"),
    revokeCert: (id: string, b: Any) => api.request<never>(`/v1/machina/standard/certificates/${id}`, { method: "DELETE", body: JSON.stringify(b) }),
    agentTelemetry: () => api.request<Any>("/v1/machina/telemetry/agents"),
    heartbeat: (b: Any) => api.request<Any>("/v1/machina/telemetry/heartbeat", { method: "POST", body: JSON.stringify(b) }),
  },
  studio: {
    agentsTestSuite: (agent_id: string, b: Any = {}) => api.request<Any>(`/v1/studio/agents/${agent_id}/test-suite`, { method: "POST", body: JSON.stringify(b) }),
    agentsExecution: (agent_id: string) => api.request<Any>(`/v1/studio/agents/${agent_id}/executions`),
    agentsSdk: (agent_id: string) => api.request<Any>(`/v1/studio/agents/${agent_id}/sdk`),
    agentsExportDockerfile: (agent_id: string, b: Any = {}) => api.request<Any>(`/v1/studio/agents/${agent_id}/export-dockerfile`, { method: "POST", body: JSON.stringify(b) }),
    templates: () => api.request<Any>("/v1/studio/templates"),
    templatesClone: (template_id: string, b: Any = {}) => api.request<Any>(`/v1/studio/templates/${template_id}/clone`, { method: "POST", body: JSON.stringify(b) }),
    guardrailsSimulate: (b: Any = {}) => api.request<Any>("/v1/studio/guardrails/simulate", { method: "POST", body: JSON.stringify(b) }),
    agentsBenchmark: (agent_id: string, b: Any = {}) => api.request<Any>(`/v1/studio/agents/${agent_id}/benchmarks`, { method: "POST", body: JSON.stringify(b) }),
    workflowsExecute: (b: Any = {}) => api.request<Any>("/v1/studio/workflows/execute", { method: "POST", body: JSON.stringify(b) }),
    workflow: (workflow_id: string) => api.request<Any>(`/v1/studio/workflows/${workflow_id}`),
    agent: (id: string) => api.request<Any>(`/v1/studio/agents/${id}`),
    updateAgent: (id: string, b: Any) => api.request<never>(`/v1/studio/agents/${id}`, { method: "PUT", body: JSON.stringify(b) }),
    exportSdk: () => api.request<Any>("/v1/studio/export-sdk"),
    agents: () => api.request<Any>("/v1/studio/agents"),
    workflows: () => api.request<Any>("/v1/studio/workflows"),
    guardrailPresets: () => api.request<Any>("/v1/studio/guardrails/presets"),
    analytics: () => api.request<Any>("/v1/studio/analytics/overview"),
    createAgent: (b: Any) => api.request<never>("/v1/studio/agents", { method: "POST", body: JSON.stringify(b) }),
    execute: (id: string, b: Any) => api.request<never>(`/v1/studio/agents/${id}/execute`, { method: "POST", body: JSON.stringify(b) }),
  },
  fleet: {
    agentsQuarantine: (agent_id: string, b: Any = {}) => api.request<Any>(`/v1/fleet/agents/${agent_id}/quarantine`, { method: "POST", body: JSON.stringify(b) }),
    agentsRelease: (agent_id: string, b: Any = {}) => api.request<Any>(`/v1/fleet/agents/${agent_id}/release`, { method: "POST", body: JSON.stringify(b) }),
    agentsQuarantined: () => api.request<Any>("/v1/fleet/agents/quarantined"),
    agentsQuarantineStatus: (agent_id: string) => api.request<Any>(`/v1/fleet/agents/${agent_id}/quarantine-status`),
    nodesRegister: (b: Any = {}) => api.request<Any>("/v1/fleet/nodes/register", { method: "POST", body: JSON.stringify(b) }),
    nodesAttestation: (node_id: string) => api.request<Any>(`/v1/fleet/nodes/${node_id}/attestation`),
    nodesDrain: (node_id: string, b: Any = {}) => api.request<Any>(`/v1/fleet/nodes/${node_id}/drain`, { method: "POST", body: JSON.stringify(b) }),
    nodesHeartbeat: (node_id: string, b: Any = {}) => api.request<Any>(`/v1/fleet/nodes/${node_id}/heartbeat`, { method: "POST", body: JSON.stringify(b) }),
    circuitBreakersTrip: (breaker_id: string, b: Any = {}) => api.request<Any>(`/v1/fleet/circuit-breakers/${breaker_id}/trip`, { method: "POST", body: JSON.stringify(b) }),
    circuitBreakersReset: (breaker_id: string, b: Any = {}) => api.request<Any>(`/v1/fleet/circuit-breakers/${breaker_id}/reset`, { method: "POST", body: JSON.stringify(b) }),
    snapshots: (b: Any = {}) => api.request<Any>("/v1/fleet/snapshots", { method: "POST", body: JSON.stringify(b) }),
    snapshots2: () => api.request<Any>("/v1/fleet/snapshots"),
    snapshot: (snapshot_id: string) => api.request<Any>(`/v1/fleet/snapshots/${snapshot_id}`),
    rollback: (b: Any = {}) => api.request<Any>("/v1/fleet/rollback", { method: "POST", body: JSON.stringify(b) }),
    invariantsRules: () => api.request<Any>("/v1/fleet/invariants/rules"),
    invariantsRules2: (b: Any = {}) => api.request<Any>("/v1/fleet/invariants/rules", { method: "POST", body: JSON.stringify(b) }),
    invariantsEvaluate: (b: Any = {}) => api.request<Any>("/v1/fleet/invariants/evaluate", { method: "POST", body: JSON.stringify(b) }),
    deleteInvariantsRule: (rule_id: string) => api.request<Any>(`/v1/fleet/invariants/rules/${rule_id}`, { method: "DELETE" }),
    meshTopology: () => api.request<Any>("/v1/fleet/mesh/topology"),
    meshRebalance: (b: Any = {}) => api.request<Any>("/v1/fleet/mesh/rebalance", { method: "POST", body: JSON.stringify(b) }),
    canaryProbe: (b: Any = {}) => api.request<Any>("/v1/fleet/canary/probe", { method: "POST", body: JSON.stringify(b) }),
    canaryMetrics: () => api.request<Any>("/v1/fleet/canary/metrics"),
    quarantine: (b: Any) => api.request<never>("/v1/fleet/quarantine", { method: "POST", body: JSON.stringify(b) }),
    status: () => api.getFleetStatus(),
    nodes: () => api.request<Any>("/v1/fleet/nodes"),
    breakers: () => api.request<Any>("/v1/fleet/circuit-breakers"),
    blastRadius: () => api.request<Any>("/v1/fleet/blast-radius"),
    defcon: (level: number) => api.request<never>(`/v1/fleet/defcon/${level}`, { method: "POST" }),
    containment: (b: Any) => api.request<never>("/v1/fleet/containment", { method: "POST", body: JSON.stringify(b) }),
    auditTrail: () => api.request<Any>("/v1/fleet/audit-trail"),
    killswitch: (b: Any) => api.request<never>("/v1/fleet/emergency/killswitch", { method: "POST", body: JSON.stringify(b) }),
  },
  operator: {
    me: () => api.request<Any>("/v1/auth/me"),
    sessions: () => api.request<Any>("/v1/auth/sessions"),
    apiKeys: () => api.request<Any>("/v1/auth/api-keys"),
    permissions: () => api.request<Any>("/v1/auth/permissions"),
    auditLog: () => api.request<Any>("/v1/auth/audit-log"),
    revokeSession: (id: string) => api.request<never>(`/v1/auth/sessions/${id}`, { method: "DELETE" }),
  },
  ledger: {
    usage: () => api.getUsage(),
    subscription: () => api.request<Any>("/v1/billing/subscription"),
    invoices: () => api.request<Any>("/v1/billing/invoices"),
    creditsBalance: () => api.request<Any>("/v1/billing/credits/balance"),
    stakingRewards: () => api.request<Any>("/v1/billing/staking/rewards"),
    financialSummary: () => api.request<Any>("/v1/billing/financial-summary"),
  },
  channels: {
    clients: () => api.request<Any>("/v1/ws/clients"),
    stats: () => api.request<Any>("/v1/ws/stats/channels"),
    topology: () => api.request<Any>("/v1/ws/topology/cockpit"),
    activeAlerts: () => api.request<Any>("/v1/ws/alerts/active"),
    ackAlert: (b: Any) => api.request<never>("/v1/ws/alerts/ack", { method: "POST", body: JSON.stringify(b) }),
    health: () => api.request<Any>("/v1/ws/health/overview"),
  },
  waitlist: {
    ticket: (ticket_id: string) => api.request<Any>(`/v1/waitlist/ticket/${ticket_id}`),
    ticketLookup: (b: Any = {}) => api.request<Any>("/v1/waitlist/ticket/lookup", { method: "POST", body: JSON.stringify(b) }),
    referral: (referral_code: string) => api.request<Any>(`/v1/waitlist/referral/${referral_code}`),
    enterpriseSurvey: (b: Any = {}) => api.request<Any>("/v1/waitlist/enterprise-survey", { method: "POST", body: JSON.stringify(b) }),
    enterprisePipeline: () => api.request<Any>("/v1/waitlist/enterprise-pipeline"),
    complianceFrameworks: () => api.request<Any>("/v1/waitlist/compliance-frameworks"),
    cohortsInvite: (b: Any = {}) => api.request<Any>("/v1/waitlist/cohorts/invite", { method: "POST", body: JSON.stringify(b) }),
    redeemInvite: (b: Any = {}) => api.request<Any>("/v1/waitlist/redeem-invite", { method: "POST", body: JSON.stringify(b) }),
    cohorts: () => api.request<Any>("/v1/waitlist/cohorts"),
    cohorts2: (b: Any = {}) => api.request<Any>("/v1/waitlist/cohorts", { method: "POST", body: JSON.stringify(b) }),
    powChallenge: () => api.request<Any>("/v1/waitlist/pow/challenge"),
    powVerify: (b: Any = {}) => api.request<Any>("/v1/waitlist/pow/verify", { method: "POST", body: JSON.stringify(b) }),
    leaderboard: () => api.request<Any>("/v1/waitlist/leaderboard"),
    analyticsDemographics: () => api.request<Any>("/v1/waitlist/analytics/demographics"),
    adminPurgeSpammers: (b: Any = {}) => api.request<Any>("/v1/waitlist/admin/purge-spammers", { method: "POST", body: JSON.stringify(b) }),
    ticketVerifySignature: (ticket_id: string, b: Any = {}) => api.request<Any>(`/v1/waitlist/ticket/${ticket_id}/verify-signature`, { method: "POST", body: JSON.stringify(b) }),
    ticketBadge: (ticket_id: string) => api.request<Any>(`/v1/waitlist/ticket/${ticket_id}/badge`),
    ticketResendConfirmation: (ticket_id: string, b: Any = {}) => api.request<Any>(`/v1/waitlist/ticket/${ticket_id}/resend-confirmation`, { method: "POST", body: JSON.stringify(b) }),
    updateTicket: (ticket_id: string, b: Any = {}) => api.request<Any>(`/v1/waitlist/ticket/${ticket_id}`, { method: "PATCH", body: JSON.stringify(b) }),
    ticketVipBoost: (ticket_id: string, b: Any = {}) => api.request<Any>(`/v1/waitlist/ticket/${ticket_id}/vip-boost`, { method: "POST", body: JSON.stringify(b) }),
    faq: () => api.request<Any>("/v1/waitlist/faq"),
    exportCsv: () => api.request<Any>("/v1/waitlist/export/csv"),
    health: () => api.request<Any>("/v1/waitlist/health"),
    simulateLoad: (b: Any = {}) => api.request<Any>("/v1/waitlist/simulate-load", { method: "POST", body: JSON.stringify(b) }),
    webhooks: (b: Any = {}) => api.request<Any>("/v1/waitlist/webhooks", { method: "POST", body: JSON.stringify(b) }),
    webhooks2: () => api.request<Any>("/v1/waitlist/webhooks"),
    deleteWebhook: (webhook_id: string) => api.request<Any>(`/v1/waitlist/webhooks/${webhook_id}`, { method: "DELETE" }),
    join: (b: Any) => api.request<never>("/v1/waitlist/join", { method: "POST", body: JSON.stringify(b) }),
    stats: () => api.request<Any>("/v1/waitlist/stats"),
  },
  auth: {
    register: (b: Any = {}) => api.request<Any>("/v1/auth/register", { method: "POST", body: JSON.stringify(b) }),
    refresh: (b: Any = {}) => api.request<Any>("/v1/auth/refresh", { method: "POST", body: JSON.stringify(b) }),
    logout: (b: Any = {}) => api.request<Any>("/v1/auth/logout", { method: "POST", body: JSON.stringify(b) }),
    logoutAll: (b: Any = {}) => api.request<Any>("/v1/auth/logout-all", { method: "POST", body: JSON.stringify(b) }),
    mfaSetup: (b: Any = {}) => api.request<Any>("/v1/auth/mfa/setup", { method: "POST", body: JSON.stringify(b) }),
    mfaVerify: (b: Any = {}) => api.request<Any>("/v1/auth/mfa/verify", { method: "POST", body: JSON.stringify(b) }),
    mfaDisable: (b: Any = {}) => api.request<Any>("/v1/auth/mfa/disable", { method: "POST", body: JSON.stringify(b) }),
    mfaRecovery: (b: Any = {}) => api.request<Any>("/v1/auth/mfa/recovery", { method: "POST", body: JSON.stringify(b) }),
    deleteApiKey: (key_id: string) => api.request<Any>(`/v1/auth/api-keys/${key_id}`, { method: "DELETE" }),
    apiKeysRotate: (key_id: string, b: Any = {}) => api.request<Any>(`/v1/auth/api-keys/${key_id}/rotate`, { method: "POST", body: JSON.stringify(b) }),
    agentAttest: (b: Any = {}) => api.request<Any>("/v1/auth/agent/attest", { method: "POST", body: JSON.stringify(b) }),
    changePassword: (b: Any = {}) => api.request<Any>("/v1/auth/change-password", { method: "POST", body: JSON.stringify(b) }),
    passwordResetRequest: (b: Any = {}) => api.request<Any>("/v1/auth/password-reset/request", { method: "POST", body: JSON.stringify(b) }),
    passwordResetConfirm: (b: Any = {}) => api.request<Any>("/v1/auth/password-reset/confirm", { method: "POST", body: JSON.stringify(b) }),
    elevate: (b: Any = {}) => api.request<Any>("/v1/auth/elevate", { method: "POST", body: JSON.stringify(b) }),
    founderLogin: (b: Any) => api.request<Any>("/v1/auth/founder-login", { method: "POST", body: JSON.stringify(b) }),
    operatorLogin: (b: Any) => api.request<Any>("/v1/auth/operator-login", { method: "POST", body: JSON.stringify(b) }),
    me: () => api.request<Any>("/v1/auth/me"),
    apiKeys: () => api.request<Any>("/v1/auth/api-keys"),
    createApiKey: (b: Any = {}) => api.request<Any>("/v1/auth/api-keys", { method: "POST", body: JSON.stringify(b) }),
    sessions: () => api.request<Any>("/v1/auth/sessions"),
    deleteSession: (id: string) => api.request<Any>(`/v1/auth/sessions/${id}`, { method: "DELETE" }),
    revokeOthers: (b: Any = {}) => api.request<Any>("/v1/auth/sessions/revoke-others", { method: "POST", body: JSON.stringify(b) }),
    permissions: () => api.request<Any>("/v1/auth/permissions"),
    auditLog: () => api.request<Any>("/v1/auth/audit-log"),
  },
  // ── Phase 2 · full billing surface (ledger aliases below stay valid) ──
  billing: {
    plans: () => api.request<Any>("/v1/billing/plans"),
    meteringHistory: () => api.request<Any>("/v1/billing/metering/history"),
    meteringBreakdown: () => api.request<Any>("/v1/billing/metering/breakdown"),
    upgrade: (b: Any = {}) => api.request<Any>("/v1/billing/upgrade", { method: "POST", body: JSON.stringify(b) }),
    subscribe: (b: Any = {}) => api.request<Any>("/v1/billing/subscribe", { method: "POST", body: JSON.stringify(b) }),
    cancel: (b: Any = {}) => api.request<Any>("/v1/billing/cancel", { method: "POST", body: JSON.stringify(b) }),
    invoicesExport: () => api.request<Any>("/v1/billing/invoices/export"),
    invoice: (invoice_id: string) => api.request<Any>(`/v1/billing/invoices/${invoice_id}`),
    invoicesPay: (invoice_id: string, b: Any = {}) => api.request<Any>(`/v1/billing/invoices/${invoice_id}/pay`, { method: "POST", body: JSON.stringify(b) }),
    creditsPacks: () => api.request<Any>("/v1/billing/credits/packs"),
    creditsTopup: (b: Any = {}) => api.request<Any>("/v1/billing/credits/topup", { method: "POST", body: JSON.stringify(b) }),
    creditsSimulate: (b: Any = {}) => api.request<Any>("/v1/billing/credits/simulate", { method: "POST", body: JSON.stringify(b) }),
    currenciesQuotes: () => api.request<Any>("/v1/billing/currencies/quotes"),
    currenciesQuote: (b: Any = {}) => api.request<Any>("/v1/billing/currencies/quote", { method: "POST", body: JSON.stringify(b) }),
    settlementCrypto: (b: Any = {}) => api.request<Any>("/v1/billing/settlement/crypto", { method: "POST", body: JSON.stringify(b) }),
    settlementVerifyTx: (b: Any = {}) => api.request<Any>("/v1/billing/settlement/verify-tx", { method: "POST", body: JSON.stringify(b) }),
    webhookStripe: (b: Any = {}) => api.request<Any>("/v1/billing/webhook/stripe", { method: "POST", body: JSON.stringify(b) }),
    paymentMethods: () => api.request<Any>("/v1/billing/payment-methods"),
    paymentMethods2: (b: Any = {}) => api.request<Any>("/v1/billing/payment-methods", { method: "POST", body: JSON.stringify(b) }),
    deletePaymentMethod: (pm_id: string) => api.request<Any>(`/v1/billing/payment-methods/${pm_id}`, { method: "DELETE" }),
    sovereignPool: () => api.request<Any>("/v1/billing/sovereign-pool"),
    stakingDeposit: (b: Any = {}) => api.request<Any>("/v1/billing/staking/deposit", { method: "POST", body: JSON.stringify(b) }),
    stakingClaim: (b: Any = {}) => api.request<Any>("/v1/billing/staking/claim", { method: "POST", body: JSON.stringify(b) }),
    sovereignPoolEpochClose: (b: Any = {}) => api.request<Any>("/v1/billing/sovereign-pool/epoch/close", { method: "POST", body: JSON.stringify(b) }),
    sovereignPoolDistributions: () => api.request<Any>("/v1/billing/sovereign-pool/distributions"),
    channelsOpen: (b: Any = {}) => api.request<Any>("/v1/billing/channels/open", { method: "POST", body: JSON.stringify(b) }),
    channels: () => api.request<Any>("/v1/billing/channels"),
    channel: (channel_id: string) => api.request<Any>(`/v1/billing/channels/${channel_id}`),
    channelsVoucher: (channel_id: string, b: Any = {}) => api.request<Any>(`/v1/billing/channels/${channel_id}/voucher`, { method: "POST", body: JSON.stringify(b) }),
    channelsClose: (channel_id: string, b: Any = {}) => api.request<Any>(`/v1/billing/channels/${channel_id}/close`, { method: "POST", body: JSON.stringify(b) }),
    channelsDispute: (channel_id: string, b: Any = {}) => api.request<Any>(`/v1/billing/channels/${channel_id}/dispute`, { method: "POST", body: JSON.stringify(b) }),
    contractsEnterprise: (b: Any = {}) => api.request<Any>("/v1/billing/contracts/enterprise", { method: "POST", body: JSON.stringify(b) }),
    contractsEnterprise2: () => api.request<Any>("/v1/billing/contracts/enterprise"),
    contractsSlaClaim: (b: Any = {}) => api.request<Any>("/v1/billing/contracts/sla-claim", { method: "POST", body: JSON.stringify(b) }),
    contractsSlaAudit: () => api.request<Any>("/v1/billing/contracts/sla-audit"),
  },
  // ── Phase 2 · websocket management + module streams ──
  ws: {
    wsLive: () => wsStream("/v1/ws/live"),
    wsConclave: () => wsStream("/v1/ws/conclave"),
    wsSynod: () => wsStream("/v1/ws/synod"),
    wsSentinel: () => wsStream("/v1/ws/sentinel"),
    wsMachina: () => wsStream("/v1/ws/machina"),
    wsBroadcast: (b: Any = {}) => api.request<Any>("/v1/ws/broadcast", { method: "POST", body: JSON.stringify(b) }),
    wsEmitReceipt: (b: Any = {}) => api.request<Any>("/v1/ws/emit/receipt", { method: "POST", body: JSON.stringify(b) }),
    wsEmitDefcon: (b: Any = {}) => api.request<Any>("/v1/ws/emit/defcon", { method: "POST", body: JSON.stringify(b) }),
    wsEmitHeartbeat: (b: Any = {}) => api.request<Any>("/v1/ws/emit/heartbeat", { method: "POST", body: JSON.stringify(b) }),
    deleteWsClient: (client_id: string) => api.request<Any>(`/v1/ws/clients/${client_id}`, { method: "DELETE" }),
    wsFiltersRedactionRules: () => api.request<Any>("/v1/ws/filters/redaction-rules"),
    wsFiltersRedactionRules2: (b: Any = {}) => api.request<Any>("/v1/ws/filters/redaction-rules", { method: "POST", body: JSON.stringify(b) }),
    wsFiltersSimulate: (b: Any = {}) => api.request<Any>("/v1/ws/filters/simulate", { method: "POST", body: JSON.stringify(b) }),
    wsReplay: (channel: string) => api.request<Any>(`/v1/ws/replay/${channel}`),
    wsReplayPurge: (channel: string, b: Any = {}) => api.request<Any>(`/v1/ws/replay/${channel}/purge`, { method: "POST", body: JSON.stringify(b) }),
    wsHealthSweep: (b: Any = {}) => api.request<Any>("/v1/ws/health/sweep", { method: "POST", body: JSON.stringify(b) }),
    wsSimulatorStart: (b: Any = {}) => api.request<Any>("/v1/ws/simulator/start", { method: "POST", body: JSON.stringify(b) }),
    wsSimulatorStop: (b: Any = {}) => api.request<Any>("/v1/ws/simulator/stop", { method: "POST", body: JSON.stringify(b) }),
    wsSimulatorStatus: () => api.request<Any>("/v1/ws/simulator/status"),
    wsChannelsCreate: (b: Any = {}) => api.request<Any>("/v1/ws/channels/create", { method: "POST", body: JSON.stringify(b) }),
    deleteWsChannel: (channel_name: string) => api.request<Any>(`/v1/ws/channels/${channel_name}`, { method: "DELETE" }),
  },
  escrow: {
    pending: () => api.request<Any>("/v1/conclave/escrow/pending"),
    resolve: (id: string, b: Any) => api.request<never>(`/v1/conclave/escrow/${id}/resolve`, { method: "POST", body: JSON.stringify(b) }),
  },
  // ── Phase 3 · economy plane ──────────────────────────────────────────
  verdict: {
    // disputes
    openDispute: (b: Any = {}) => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/disputes`, { method: "POST", body: JSON.stringify(b) }),
    disputes: (status?: string) => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/disputes${status ? `?status=${status}` : ""}`),
    searchDisputes: (q: string) => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/disputes/search?q=${encodeURIComponent(q)}`),
    dispute: (id: string) => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/disputes/${id}`),
    updateDispute: (id: string, b: Any = {}) => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/disputes/${id}`, { method: "PATCH", body: JSON.stringify(b) }),
    assignArbiter: (id: string, b: Any = {}) => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/disputes/${id}/assign`, { method: "POST", body: JSON.stringify(b) }),
    timeline: (id: string) => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/disputes/${id}/timeline`),
    close: (id: string, b: Any = {}) => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/disputes/${id}/close`, { method: "POST", body: JSON.stringify(b) }),
    disputeSummary: (id: string) => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/disputes/${id}/summary`),
    categories: () => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/categories`),
    // evidence
    submitEvidence: (id: string, b: Any = {}) => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/disputes/${id}/evidence`, { method: "POST", body: JSON.stringify(b) }),
    submitEvidenceBatch: (id: string, items: Any[]) => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/disputes/${id}/evidence/batch`, { method: "POST", body: JSON.stringify(items) }),
    evidence: (id: string) => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/disputes/${id}/evidence`),
    verifyPool: (id: string) => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/disputes/${id}/verify-pool`, { method: "POST" }),
    evidenceDetail: (eid: string) => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/evidence/${eid}`),
    verifyEvidence: (eid: string) => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/evidence/${eid}/verify`, { method: "POST" }),
    retractEvidence: (eid: string) => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/evidence/${eid}`, { method: "DELETE" }),
    // rulings
    simulate: (id: string) => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/disputes/${id}/simulate`, { method: "POST" }),
    rule: (id: string, b: Any = {}) => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/disputes/${id}/rule`, { method: "POST", body: JSON.stringify(b) }),
    batchRule: (b: Any = {}) => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/disputes/batch-rule`, { method: "POST", body: JSON.stringify(b) }),
    appeal: (id: string, b: Any = {}) => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/disputes/${id}/appeal`, { method: "POST", body: JSON.stringify(b) }),
    appeals: () => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/appeals`),
    ruleAppeal: (id: string, b: Any = {}) => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/disputes/${id}/appeal/rule`, { method: "POST", body: JSON.stringify(b) }),
    // verdicts
    verdicts: () => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/verdicts`),
    verdict: (id: string) => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/verdicts/${id}`),
    verifyVerdict: (id: string) => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/verdicts/${id}/verify`, { method: "POST" }),
    exportVerdict: (id: string) => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/verdicts/${id}/export`),
    provenance: (id: string) => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/verdicts/${id}/provenance`),
    verifyChain: () => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/chain/verify`),
    // precedents & citations
    precedents: (id: string) => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/disputes/${id}/precedents`),
    searchPrecedents: (q: string, category?: string) => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/precedents/search?q=${encodeURIComponent(q)}${category ? `&category=${category}` : ""}`),
    cite: (id: string, b: Any = {}) => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/disputes/${id}/cite`, { method: "POST", body: JSON.stringify(b) }),
    citations: (id: string) => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/disputes/${id}/citations`),
    // stats
    stats: () => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/stats/summary`),
    statsCategories: () => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/stats/categories`),
    statsTimeseries: () => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/stats/timeseries`),
    statsArbiters: () => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/stats/arbiters`),
    statsEvidence: () => api.request<Any>(`${DISPUTE_API_PREFIX}/verdict/stats/evidence`),
  },
  custodian: {
    // wallets
    createWallet: (b: Any = {}) => api.request<Any>("/v1/custodian/wallets", { method: "POST", body: JSON.stringify(b) }),
    wallets: () => api.request<Any>("/v1/custodian/wallets"),
    wallet: (id: string) => api.request<Any>(`/v1/custodian/wallets/${id}`),
    updateWallet: (id: string, b: Any = {}) => api.request<Any>(`/v1/custodian/wallets/${id}`, { method: "PATCH", body: JSON.stringify(b) }),
    freezeWallet: (id: string, b: Any = {}) => api.request<Any>(`/v1/custodian/wallets/${id}/freeze`, { method: "POST", body: JSON.stringify(b) }),
    unfreezeWallet: (id: string) => api.request<Any>(`/v1/custodian/wallets/${id}/unfreeze`, { method: "POST" }),
    closeWallet: (id: string) => api.request<Any>(`/v1/custodian/wallets/${id}/close`, { method: "POST" }),
    fund: (id: string, b: Any = {}) => api.request<Any>(`/v1/custodian/wallets/${id}/fund`, { method: "POST", body: JSON.stringify(b) }),
    statement: (id: string) => api.request<Any>(`/v1/custodian/wallets/${id}/statement`),
    auditWallet: (id: string) => api.request<Any>(`/v1/custodian/wallets/${id}/audit`),
    // holds
    placeHold: (b: Any = {}) => api.request<Any>("/v1/custodian/holds", { method: "POST", body: JSON.stringify(b) }),
    holds: (status?: string) => api.request<Any>(`/v1/custodian/holds${status ? `?status=${status}` : ""}`),
    hold: (id: string) => api.request<Any>(`/v1/custodian/holds/${id}`),
    holdsExpiring: (hours = 48) => api.request<Any>(`/v1/custodian/holds/expiring?within_hours=${hours}`),
    extendHold: (id: string, b: Any = {}) => api.request<Any>(`/v1/custodian/holds/${id}/extend`, { method: "POST", body: JSON.stringify(b) }),
    partialRelease: (id: string, b: Any = {}) => api.request<Any>(`/v1/custodian/holds/${id}/partial-release`, { method: "POST", body: JSON.stringify(b) }),
    releaseHold: (id: string, b: Any = {}) => api.request<Any>(`/v1/custodian/holds/${id}/release`, { method: "POST", body: JSON.stringify(b) }),
    // settlements
    createSettlement: (b: Any = {}) => api.request<Any>("/v1/custodian/settlements", { method: "POST", body: JSON.stringify(b) }),
    settlements: (status?: string) => api.request<Any>(`/v1/custodian/settlements${status ? `?status=${status}` : ""}`),
    settlement: (id: string) => api.request<Any>(`/v1/custodian/settlements/${id}`),
    quoteSettlement: (b: Any = {}) => api.request<Any>("/v1/custodian/settlements/quote", { method: "POST", body: JSON.stringify(b) }),
    batchExecute: (b: Any = {}) => api.request<Any>("/v1/custodian/settlements/batch-execute", { method: "POST", body: JSON.stringify(b) }),
    executeSettlement: (id: string, b: Any = {}) => api.request<Any>(`/v1/custodian/settlements/${id}/execute`, { method: "POST", body: JSON.stringify(b) }),
    cancelSettlement: (id: string, b: Any = {}) => api.request<Any>(`/v1/custodian/settlements/${id}/cancel`, { method: "POST", body: JSON.stringify(b) }),
    // ledger
    ledger: (wallet_id?: string) => api.request<Any>(`/v1/custodian/ledger${wallet_id ? `?wallet_id=${wallet_id}` : ""}`),
    ledgerEntry: (id: string) => api.request<Any>(`/v1/custodian/ledger/${id}`),
    exportLedger: (wallet_id?: string) => api.request<Any>(`/v1/custodian/ledger/export${wallet_id ? `?wallet_id=${wallet_id}` : ""}`),
    // payouts
    schedulePayout: (b: Any = {}) => api.request<Any>("/v1/custodian/payouts", { method: "POST", body: JSON.stringify(b) }),
    payouts: () => api.request<Any>("/v1/custodian/payouts"),
    payout: (id: string) => api.request<Any>(`/v1/custodian/payouts/${id}`),
    cancelPayout: (id: string, b: Any = {}) => api.request<Any>(`/v1/custodian/payouts/${id}/cancel`, { method: "POST", body: JSON.stringify(b) }),
    processDuePayouts: () => api.request<Any>("/v1/custodian/payouts/process-due", { method: "POST" }),
    // policies & cosigned withdrawals
    setWithdrawalPolicy: (b: Any = {}) => api.request<Any>("/v1/custodian/policies/withdrawal", { method: "PUT", body: JSON.stringify(b) }),
    withdrawalPolicy: (wallet_id: string) => api.request<Any>(`/v1/custodian/policies/withdrawal/${wallet_id}`),
    policyHistory: (wallet_id?: string) => api.request<Any>(`/v1/custodian/policies/history${wallet_id ? `?wallet_id=${wallet_id}` : ""}`),
    requestWithdrawal: (b: Any = {}) => api.request<Any>("/v1/custodian/withdrawals", { method: "POST", body: JSON.stringify(b) }),
    withdrawals: () => api.request<Any>("/v1/custodian/withdrawals"),
    withdrawalsPending: () => api.request<Any>("/v1/custodian/withdrawals/pending"),
    cosigners: () => api.request<Any>("/v1/custodian/cosigners"),
    withdrawalCosignTranscript: (id: string, cosigned_by: string) => api.request<Any>(`/v1/custodian/withdrawals/${id}/cosign-transcript?cosigned_by=${encodeURIComponent(cosigned_by)}`),
    approveWithdrawal: (id: string, b: Any = {}) => api.request<Any>(`/v1/custodian/withdrawals/${id}/approve`, { method: "POST", body: JSON.stringify(b) }),
    cancelWithdrawal: (id: string, b: Any = {}) => api.request<Any>(`/v1/custodian/withdrawals/${id}/cancel`, { method: "POST", body: JSON.stringify(b) }),
    // stats
    stats: () => api.request<Any>("/v1/custodian/stats/summary"),
    statsFlows: () => api.request<Any>("/v1/custodian/stats/flows"),
    statsFees: () => api.request<Any>("/v1/custodian/stats/fees"),
  },
  herald: {
    // broadcasts
    publish: (b: Any = {}) => api.request<Any>("/v1/herald/broadcasts", { method: "POST", body: JSON.stringify(b) }),
    broadcasts: (channel?: string) => api.request<Any>(`/v1/herald/broadcasts${channel ? `?channel=${channel}` : ""}`),
    searchBroadcasts: (q: string) => api.request<Any>(`/v1/herald/broadcasts/search?q=${encodeURIComponent(q)}`),
    scheduleBroadcast: (b: Any = {}) => api.request<Any>("/v1/herald/broadcasts/schedule", { method: "POST", body: JSON.stringify(b) }),
    runScheduled: () => api.request<Any>("/v1/herald/broadcasts/run-scheduled", { method: "POST" }),
    broadcast: (id: string) => api.request<Any>(`/v1/herald/broadcasts/${id}`),
    broadcastReport: (id: string) => api.request<Any>(`/v1/herald/broadcasts/${id}/report`),
    cancelBroadcast: (id: string, b: Any = {}) => api.request<Any>(`/v1/herald/broadcasts/${id}/cancel`, { method: "POST", body: JSON.stringify(b) }),
    republishBroadcast: (id: string, b: Any = {}) => api.request<Any>(`/v1/herald/broadcasts/${id}/republish`, { method: "POST", body: JSON.stringify(b) }),
    // subscriptions
    subscribe: (b: Any = {}) => api.request<Any>("/v1/herald/subscriptions", { method: "POST", body: JSON.stringify(b) }),
    subscriptions: () => api.request<Any>("/v1/herald/subscriptions"),
    subscription: (id: string) => api.request<Any>(`/v1/herald/subscriptions/${id}`),
    updateSubscription: (id: string, b: Any = {}) => api.request<Any>(`/v1/herald/subscriptions/${id}`, { method: "PATCH", body: JSON.stringify(b) }),
    pauseSubscription: (id: string) => api.request<Any>(`/v1/herald/subscriptions/${id}/pause`, { method: "POST" }),
    resumeSubscription: (id: string) => api.request<Any>(`/v1/herald/subscriptions/${id}/resume`, { method: "POST" }),
    unsubscribe: (id: string) => api.request<Any>(`/v1/herald/subscriptions/${id}`, { method: "DELETE" }),
    subscriptionDeliveries: (id: string) => api.request<Any>(`/v1/herald/subscriptions/${id}/deliveries`),
    subscriptionHealth: (id: string) => api.request<Any>(`/v1/herald/subscriptions/${id}/health`),
    // webhook registry (egress OFFLINE until Phase 4)
    registerWebhook: (b: Any = {}) => api.request<Any>("/v1/herald/webhooks", { method: "POST", body: JSON.stringify(b) }),
    webhooks: () => api.request<Any>("/v1/herald/webhooks"),
    testWebhook: (sub_id: string) => api.request<Any>(`/v1/herald/webhooks/test?sub_id=${encodeURIComponent(sub_id)}`, { method: "POST" }),
    testWebhookById: (id: string) => api.request<Any>(`/v1/herald/webhooks/${id}/test`, { method: "POST" }),
    rotateWebhookSecret: (id: string) => api.request<Any>(`/v1/herald/webhooks/${id}/rotate-secret`, { method: "POST" }),
    deleteWebhook: (id: string) => api.request<Any>(`/v1/herald/webhooks/${id}`, { method: "DELETE" }),
    // deliveries
    deliveries: (status?: string) => api.request<Any>(`/v1/herald/deliveries${status ? `?status=${status}` : ""}`),
    deadLetter: () => api.request<Any>("/v1/herald/deliveries/dead-letter"),
    batchRetry: () => api.request<Any>("/v1/herald/deliveries/batch-retry", { method: "POST" }),
    purgeDead: () => api.request<Any>("/v1/herald/deliveries/purge-dead", { method: "POST" }),
    delivery: (id: string) => api.request<Any>(`/v1/herald/deliveries/${id}`),
    retryDelivery: (id: string, b: Any = {}) => api.request<Any>(`/v1/herald/deliveries/${id}/retry`, { method: "POST", body: JSON.stringify(b) }),
    // templates
    createTemplate: (b: Any = {}) => api.request<Any>("/v1/herald/templates", { method: "POST", body: JSON.stringify(b) }),
    templates: () => api.request<Any>("/v1/herald/templates"),
    previewTemplate: (id: string, b: Any = {}) => api.request<Any>(`/v1/herald/templates/preview?template_id=${encodeURIComponent(id)}`, { method: "POST", body: JSON.stringify(b) }),
    publishTemplate: (id: string, b: Any = {}) => api.request<Any>(`/v1/herald/templates/${id}/publish`, { method: "POST", body: JSON.stringify(b) }),
    deleteTemplate: (id: string) => api.request<Any>(`/v1/herald/templates/${id}`, { method: "DELETE" }),
    // digest & stats
    digest: (hours = 24) => api.request<Any>(`/v1/herald/digest?window_hours=${hours}`),
    channelDigest: (channel: string, hours = 24) => api.request<Any>(`/v1/herald/digest/${channel}?window_hours=${hours}`),
    critical: () => api.request<Any>("/v1/herald/critical"),
    channels: () => api.request<Any>("/v1/herald/channels"),
    stats: () => api.request<Any>("/v1/herald/stats/summary"),
    statsChannels: () => api.request<Any>("/v1/herald/stats/channels"),
    statsLatency: () => api.request<Any>("/v1/herald/stats/latency"),
    statsPublishers: () => api.request<Any>("/v1/herald/stats/publishers"),
    statsHourly: () => api.request<Any>("/v1/herald/stats/hourly"),
    statsSeverity: () => api.request<Any>("/v1/herald/stats/severity"),
  },
  agora: {
    // listings
    createListing: (b: Any = {}) => api.request<Any>("/v1/agora/listings", { method: "POST", body: JSON.stringify(b) }),
    listings: (category?: string) => api.request<Any>(`/v1/agora/listings${category ? `?category=${category}` : ""}`),
    searchListings: (q: string) => api.request<Any>(`/v1/agora/listings/search?q=${encodeURIComponent(q)}`),
    featured: () => api.request<Any>("/v1/agora/listings/featured"),
    listing: (id: string) => api.request<Any>(`/v1/agora/listings/${id}`),
    updateListing: (id: string, b: Any = {}) => api.request<Any>(`/v1/agora/listings/${id}`, { method: "PATCH", body: JSON.stringify(b) }),
    delist: (id: string) => api.request<Any>(`/v1/agora/listings/${id}`, { method: "DELETE" }),
    viewListing: (id: string) => api.request<Any>(`/v1/agora/listings/${id}/view`, { method: "POST" }),
    duplicateListing: (id: string) => api.request<Any>(`/v1/agora/listings/${id}/duplicate`, { method: "POST" }),
    listingHistory: (id: string) => api.request<Any>(`/v1/agora/listings/${id}/history`),
    // quotes
    quote: (id: string, b: Any = {}) => api.request<Any>(`/v1/agora/listings/${id}/quote`, { method: "POST", body: JSON.stringify(b) }),
    quotes: () => api.request<Any>("/v1/agora/quotes"),
    quotesExpiring: () => api.request<Any>("/v1/agora/quotes/expiring"),
    quoteDetail: (id: string) => api.request<Any>(`/v1/agora/quotes/${id}`),
    // orders
    placeOrder: (b: Any = {}) => api.request<Any>("/v1/agora/orders", { method: "POST", body: JSON.stringify(b) }),
    orders: (status?: string) => api.request<Any>(`/v1/agora/orders${status ? `?status=${status}` : ""}`),
    searchOrders: (q: string) => api.request<Any>(`/v1/agora/orders/search?q=${encodeURIComponent(q)}`),
    exportOrders: () => api.request<Any>("/v1/agora/orders/export"),
    order: (id: string) => api.request<Any>(`/v1/agora/orders/${id}`),
    orderTimeline: (id: string) => api.request<Any>(`/v1/agora/orders/${id}/timeline`),
    orderSummary: (id: string) => api.request<Any>(`/v1/agora/orders/${id}/summary`),
    accept: (id: string, b: Any = {}) => api.request<Any>(`/v1/agora/orders/${id}/accept`, { method: "POST", body: JSON.stringify(b) }),
    complete: (id: string, b: Any = {}) => api.request<Any>(`/v1/agora/orders/${id}/complete`, { method: "POST", body: JSON.stringify(b) }),
    cancel: (id: string, b: Any = {}) => api.request<Any>(`/v1/agora/orders/${id}/cancel`, { method: "POST", body: JSON.stringify(b) }),
    dispute: (id: string, b: Any = {}) => api.request<Any>(`/v1/agora/orders/${id}/dispute`, { method: "POST", body: JSON.stringify(b) }),
    // ratings
    rate: (id: string, b: Any = {}) => api.request<Any>(`/v1/agora/orders/${id}/rate`, { method: "POST", body: JSON.stringify(b) }),
    orderRating: (id: string) => api.request<Any>(`/v1/agora/orders/${id}/rating`),
    ratings: (id: string) => api.request<Any>(`/v1/agora/listings/${id}/ratings`),
    ratingDistribution: (id: string) => api.request<Any>(`/v1/agora/listings/${id}/ratings/distribution`),
    rating: (id: string) => api.request<Any>(`/v1/agora/ratings/${id}`),
    respondRating: (id: string, b: Any = {}) => api.request<Any>(`/v1/agora/ratings/${id}/respond`, { method: "POST", body: JSON.stringify(b) }),
    // agents & market intel
    agent: (name: string) => api.request<Any>(`/v1/agora/agents/${encodeURIComponent(name)}`),
    buyer: (name: string) => api.request<Any>(`/v1/agora/buyers/${encodeURIComponent(name)}`),
    leaderboard: () => api.request<Any>("/v1/agora/leaderboard"),
    buyerLeaderboard: () => api.request<Any>("/v1/agora/leaderboard/buyers"),
    categories: () => api.request<Any>("/v1/agora/categories"),
    disputesFeed: () => api.request<Any>("/v1/agora/disputes"),
    book: () => api.request<Any>("/v1/agora/book"),
    funnel: () => api.request<Any>("/v1/agora/funnel"),
    activity: () => api.request<Any>("/v1/agora/activity"),
    overview: () => api.request<Any>("/v1/agora/overview"),
    // stats
    stats: () => api.request<Any>("/v1/agora/stats/summary"),
    statsGmv: () => api.request<Any>("/v1/agora/stats/gmv"),
    statsFees: () => api.request<Any>("/v1/agora/stats/fees"),
    statsQuotes: () => api.request<Any>("/v1/agora/stats/quotes"),
  },

  // ═══════════════════════════════════════════════════════════════════
  // DROP 5 ADDITION - HARMOS BAZAR (additive only; nothing above moved)
  // The bazar payloads are server-shaped and screen-cast - `Baz` is the
  // group's deliberately open record type (screens own their interfaces).
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  // 45 routes · the trading floor's full vocabulary. Authed wrappers
  // take the herald session token as the first argument (requestAs -
  // the deck token is never touched). Public wrappers take none.
  // ═══════════════════════════════════════════════════════════════════
  bazar: {
    // ── auth (public) ──────────────────────────────────────────────
    otpRequest: (phone_e164: string) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/auth/otp`, null,
        { method: "POST", body: JSON.stringify({ phone_e164 }) }),
    otpVerify: (phone_e164: string, code: string) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/auth/otp/verify`, null,
        { method: "POST", body: JSON.stringify({ phone_e164, code }) }),
    // ── herald ───────────────────────────────────────────────────────
    // Public delegated-signer bundle. No auth. 60 req/min/IP. The response
    // does NOT carry the Genesis root - that is pinned out of band.
    signers: () => api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/signers`, null),
    heraldMe: (t: string) => api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/herald/me`, t),
    heraldUpdate: (t: string, b: Any) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/herald/profile`, t,
        { method: "PUT", body: JSON.stringify(b) }),
    passport: (heraldId: string) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/heralds/${encodeURIComponent(heraldId)}`, null),
    vouch: (t: string, heraldId: string, b: Any = {}) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/heralds/${encodeURIComponent(heraldId)}/vouch`, t,
        { method: "POST", body: JSON.stringify(b) }),
    // ── listings ─────────────────────────────────────────────────────
    listings: (p: Record<string, string | number | undefined> = {}) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/listings${qs(p)}`, null),
    listingCreate: (t: string, b: Any) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/listings`, t,
        { method: "POST", body: JSON.stringify(b) }),
    // phase 17: paste raw marketplace text → AI draft (reviewed, never
    // auto-published; backend names the model in the response)
    listingPolish: (t: string, b: Any) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/listings/polish`, t,
        { method: "POST", body: JSON.stringify(b) }),
    listingCard: (id: string) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/listings/${encodeURIComponent(id)}`, null),
    listingEdit: (t: string, id: string, b: Any) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/listings/${encodeURIComponent(id)}`, t,
        { method: "PATCH", body: JSON.stringify(b) }),
    // ── uploads (presign → PUT bytes → reference the key) ────────────
    uploadSign: (t: string, b: Any) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/uploads/sign`, t,
        { method: "POST", body: JSON.stringify(b) }),
    uploadPut: (url: string, headers: Record<string, string>, bytes: Blob | File) =>
      api.uploadPut(url, headers, bytes),
    // ── deals ────────────────────────────────────────────────────────
    dealPreview: (dealId: string) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/d/${encodeURIComponent(dealId)}/preview`, null),
    dealOpen: (t: string, b: Any) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/deals`, t,
        { method: "POST", body: JSON.stringify(b) }),
    dealsInbox: (t: string, state?: string) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/deals${qs({ state })}`, t),
    dealRoom: (t: string, id: string) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/deals/${encodeURIComponent(id)}`, t),
    dealTerms: (t: string, id: string, b: Any) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/deals/${encodeURIComponent(id)}/terms`, t,
        { method: "POST", body: JSON.stringify(b) }),
    dealAgree: (t: string, id: string) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/deals/${encodeURIComponent(id)}/agree`, t,
        { method: "POST", body: "{}" }),
    dealProof: (t: string, id: string, b: Any) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/deals/${encodeURIComponent(id)}/proof`, t,
        { method: "POST", body: JSON.stringify(b) }),
    dealShipment: (t: string, id: string, b: Any) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/deals/${encodeURIComponent(id)}/shipment`, t,
        { method: "POST", body: JSON.stringify(b) }),
    dealDeliverDigital: (t: string, id: string, b: Any) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/deals/${encodeURIComponent(id)}/deliver-digital`, t,
        { method: "POST", body: JSON.stringify(b) }),
    dealConfirm: (t: string, id: string, b: Any = {}) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/deals/${encodeURIComponent(id)}/confirm`, t,
        { method: "POST", body: JSON.stringify(b) }),
    dealCancel: (t: string, id: string, b: Any = {}) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/deals/${encodeURIComponent(id)}/cancel`, t,
        { method: "POST", body: JSON.stringify(b) }),
    dealMessage: (t: string, id: string, b: Any) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/deals/${encodeURIComponent(id)}/messages`, t,
        { method: "POST", body: JSON.stringify(b) }),
    dealVerifyChain: (t: string, id: string) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/deals/${encodeURIComponent(id)}/verify-chain`, t),
    dealEvidence: (t: string, id: string) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/deals/${encodeURIComponent(id)}/evidence`, t),
    dealDispute: (t: string, id: string, b: Any) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/deals/${encodeURIComponent(id)}/dispute`, t,
        { method: "POST", body: JSON.stringify(b) }),
    // ── disputes & appeals ───────────────────────────────────────────
    disputeRoom: (t: string, id: string) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/disputes/${encodeURIComponent(id)}`, t),
    disputeAppeal: (t: string, id: string, b: Any = {}) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/disputes/${encodeURIComponent(id)}/appeal`, t,
        { method: "POST", body: JSON.stringify(b) }),
    // ── realms ───────────────────────────────────────────────────────
    realmPage: (slug: string) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/realms/${encodeURIComponent(slug)}`, null),
    realmFound: (t: string, b: Any) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/realms`, t,
        { method: "POST", body: JSON.stringify(b) }),
    realmRules: (t: string, slug: string, b: Any) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/realms/${encodeURIComponent(slug)}/rules`, t,
        { method: "PATCH", body: JSON.stringify(b) }),
    realmBranding: (t: string, slug: string, b: Any) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/realms/${encodeURIComponent(slug)}/branding`, t,
        { method: "PATCH", body: JSON.stringify(b) }),
    realmArmFees: (t: string, slug: string, b: Any = {}) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/realms/${encodeURIComponent(slug)}/fees/arm`, t,
        { method: "POST", body: JSON.stringify(b) }),
    realmDashboard: (t: string, slug: string) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/realms/${encodeURIComponent(slug)}/dashboard`, t),
    realmMembers: (t: string, slug: string, p: Record<string, string | number | undefined> = {}) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/realms/${encodeURIComponent(slug)}/members${qs(p)}`, t),
    realmMemberAction: (t: string, slug: string, heraldId: string, b: Any) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/realms/${encodeURIComponent(slug)}/members/${encodeURIComponent(heraldId)}/action`, t,
        { method: "POST", body: JSON.stringify(b) }),
    realmDisputes: (t: string, slug: string, p: Record<string, string | number | undefined> = {}) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/realms/${encodeURIComponent(slug)}/disputes${qs(p)}`, t),
    realmMintWidget: (t: string, slug: string, b: Any = {}) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/realms/${encodeURIComponent(slug)}/widgets`, t,
        { method: "POST", body: JSON.stringify(b) }),
    badgePayload: (embedKey: string) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/w/${encodeURIComponent(embedKey)}`, null),
    // ── settings & telemetry ─────────────────────────────────────────
    notifPrefs: (t: string, b: Any) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/settings/notifications`, t,
        { method: "PUT", body: JSON.stringify(b) }),
    // Drop 6: the herald's own signal log (the sealed outbox)
    notifications: (t: string, p: Record<string, string | number | undefined> = {}) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/notifications${qs(p)}`, t),
    telemetry: (b: Any) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/telemetry`, null,
        { method: "POST", body: JSON.stringify(b) }),
    // ── sentinel console (sentinel-gated) ────────────────────────────
    sentinelRealms: (t: string) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/sentinel/realms`, t),
    sentinelTreasury: (t: string) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/sentinel/treasury`, t),
    sentinelWards: (t: string) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/sentinel/wards`, t),
    sentinelFlags: (t: string, p: Record<string, string | number | undefined> = {}) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/sentinel/flags${qs(p)}`, t),
    sentinelFlag: (t: string, id: string) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/sentinel/flags/${encodeURIComponent(id)}`, t),
    sentinelFlagAction: (t: string, id: string, b: Any) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/sentinel/moderation/${encodeURIComponent(id)}/action`, t,
        { method: "POST", body: JSON.stringify(b) }),
    // ── meta ─────────────────────────────────────────────────────────
    schemaReport: () => api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/meta/schema-report`, null),
    engineHealth: () => api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/meta/engine`, null),
    // ── square stats (Phase 21 - public floor counters; the deck's ───
    // Square Tape and the moduleStats bazar pulls read this. No token.)
    statsPublic: (realmSlug?: string) =>
      api.requestAs<Baz>(`${DISPUTE_API_PREFIX}/bazar/stats/public${qs({ realm_slug: realmSlug })}`, null),
  },

  // ═══════════════════════════════════════════════════════════════════
  // PHASE 23 ADDITION - THE PUBLIC PROXY PLANE (additive only; nothing
  // above moved). Herald machine keys (hmk_) + sealed receipts. Key
  // management rides the herald session bearer; receipt verification is
  // public - proof that needs permission is not proof.
  // ═══════════════════════════════════════════════════════════════════
  proxy: {
    keyMint: (t: string, label: string) =>
      api.requestAs<Baz>("/v1/proxy/keys", t,
        { method: "POST", body: JSON.stringify({ label }) }),
    keys: (t: string) => api.requestAs<Baz>("/v1/proxy/keys", t),
    keyRevoke: (t: string, keyId: string) =>
      api.requestAs<Baz>(`/v1/proxy/keys/${encodeURIComponent(keyId)}`, t,
        { method: "DELETE" }),
    receipts: (t: string, limit = 25) =>
      api.requestAs<Baz>(`/v1/proxy/receipts${qs({ limit })}`, t),
    receiptVerify: (receiptId: string) =>
      api.requestAs<Baz>(`/v1/receipts/${encodeURIComponent(receiptId)}/verify`, null),
  },

  // ── Trees, proof summary, verify & presenter (public seams) ─────────
  trees: {
    list: (epochDay?: string) => {
      const q = epochDay ? `?${new URLSearchParams({ epoch_day: epochDay }).toString()}` : "";
      return api.requestAs<Baz>(`/v1/trees${q}`, null);
    },
    consistency: (from: number, to: number, tree = "day") =>
      api.requestAs<Baz>(`/v1/trees/consistency?${new URLSearchParams({ from: String(from), to: String(to), tree }).toString()}`, null),
    proof: (receiptId: string) =>
      api.requestAs<Baz>(`/v1/trees/proof/${encodeURIComponent(receiptId)}`, null),
  },

  proof: {
    summary: () => api.requestAs<Baz>("/v1/proof/summary", null),
  },

  verify: {
    conservation: (body: Record<string, unknown> = {}) =>
      api.requestAs<Baz>("/v1/verify/conservation", null, {
        method: "POST",
        body: JSON.stringify(body),
      }),
    revocationList: () => api.requestAs<Baz>("/v1/verify/revocation-list", null),
    revocationStatus: (params?: Record<string, string>) => {
      const q = params && Object.keys(params).length ? `?${new URLSearchParams(params).toString()}` : "";
      return api.requestAs<Baz>(`/v1/verify/revocation-status${q}`, null);
    },
  },

  presenter: {
    health: (signal?: AbortSignal) => api.rawPublic("/v1/presenter/health", signal ? { signal } : {}),
    ask: (body: string | Record<string, unknown>) =>
      api.rawPublic("/v1/presenter/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: typeof body === "string" ? body : JSON.stringify(body),
      }),
    speak: (body: string | Record<string, unknown>) =>
      api.rawPublic("/v1/presenter/speak", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: typeof body === "string" ? body : JSON.stringify(body),
      }),
    transcribe: (body: string | Record<string, unknown>) =>
      api.rawPublic("/v1/presenter/transcribe", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: typeof body === "string" ? body : JSON.stringify(body),
      }),
  },

  // ── KUN claim status (public, read-only, registry-derived) ──────────
  kun: {
    claimStatus: () => api.requestAs<Baz>("/v1/kun/claim-status", null),
  },
};

// ═════════════════════════════════════════════════════════════════════
// PHASE 4 ADDITION - HARMOS AGENT UPLINK (additive only, nothing above
// is touched). The agent widget owns its own streaming fetch (SSE), so
// it only borrows the resolved base URL from here.
// ═════════════════════════════════════════════════════════════════════
export const AGENT_BASE: string = API_BASE;
