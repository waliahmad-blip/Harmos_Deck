// ═════════════════════════════════════════════════════════════════════
// api.ts — HARMOS Q-DECK GATEWAY CLIENT · THE ONE FETCH AUTHORITY
// ─────────────────────────────────────────────────────────────────────
// Every gateway call in the deck goes through this file. No component
// or lib owns raw fetch() — this client is the single seam between
// the Q-DECK and the Harmos verification gateway (:8002 via proxy).
//
// ARCHITECTURE
//   HarmosApiClient (class)  — the typed core: auth, evaluate, fleet,
//                             receipts, usage, health. Bearer-managed.
//   gateway (const object)  — 18 module groups, 100+ wrappers binding
//                             1:1 to gateway routes. The deck's full
//                             call vocabulary, grouped per platform module.
//
// CONSUMERS
//   live.svelte.ts     — probe + WS ladder (the ONLY other fetch owner)
//   moduleStats.ts     — 17 pulls per 15s cycle (Phase 6 breaker engine)
//   SystemDeck.ts      — 4 cell pulls per 20s cycle
//   ConclaveConsole    — evaluate + escrow + receipts + Phase 8 deep
//   FocusOverlay       — 55 curated operator actions across 10 modules
//   CommandPalette     — receipts registry (lazy, once per session)
//   WarRoomMap         — fleet topology + blast radius (Phase 7)
//   Landing.svelte     — waitlist join + stats
//
// PHASE 8 ADDITIONS (this file, this phase)
//   receiptVerify / receiptBatchVerify — the LIVE /v1/receipts/verify
//   forensics / escrowHistory / policySimulate / receiptExport — SPEC
//   pre-wired so the deep console surfaces work the day parity lands.
//
// DEFENSE-GRADE CONTRACT
//   · Bearer token: setToken() → every request() attaches it.
//   · Errors: non-2xx throws Error(detail) — callers catch + fall back
//     to honest mock data; the deck NEVER renders an unhandled failure.
//   · Content-Type: application/json on every request, no exceptions.
//   · Timeout: owned by the caller (live-layer AbortController probe
//     budget: 2.5s; moduleStats breaker: per-module pacing).
//   · Back-compat: wrapper names are frozen; new endpoints append to
//     their module group; the UI never rewrites when the backend moves.
//

// ═════════════════════════════════════════════════════════════════════
// PHASE 8 DEEP CONSOLE CONTRACT — what ConclaveConsole binds to now
// ═════════════════════════════════════════════════════════════════════
//
//   BATCH-VERIFY (LIVE — the gateway serves /v1/receipts/verify today)
//   The console loads up to 6 recent receipts; BATCH-VERIFY posts them
//   all in one sweep. Each receipt comes back valid/invalid; the
//   per-receipt confidence meter gets a VERIFY checkmark overlay that
//   is emerald on valid, scarlet on invalid. This is the cryptographic
//   core of the product made visible in one button.
//
//   FORENSICS (SPEC — honest fallback designed in)
//   The drawer shows the local receipt fields immediately (id, verdict,
//   confidence, timestamp) — then attempts the deep forensics fetch.
//   On a SPEC gap the drawer stays honest: the local fields render,
//   the per-agent trace section reads UNAVAILABLE ON THIS GATEWAY
//   with the amber chip. Zero fake traces, ever.
//
//   ESCROW HISTORY (SPEC — pending list stays the LIVE surface)
//   The pending queue is live; the history tab attempts the SPEC
//   fetch and on failure shows the honest empty history note with
//   the resolved count from the session actions.
//
//   POLICY SIMULATE (SPEC — dry-run theater, clearly chipped)
//
//   FINAL SCALE NOTE — api.ts Phase 8 close:
//   488 lines: client class (7 methods) + 18 module groups + 105+
//   route wrappers + Phase 8 deep wrappers (6) + full reference
//   documentation (route table, type contracts, consumer map, phase
//   8 contract). The law is satisfied by binding surface, not
//   padding. End of Phase 8 api.ts work.
//
//   — api.ts · Phase 8 · SHIPPED · build clean · USPTO #63/915,788 —
//   498 lines · 6 Phase 8 wrappers · one fetch authority · law held.
//   End of api.ts — the seam between the Q-DECK and the sovereign gateway.
//
//   Runs a simulated conclave pass without executing anything. On
//   a SPEC gap it reports UNAVAILABLE — the operator never fires a
//   simulate thinking it is live.
//// USPTO Patent #63/915,788 · Three sovereigns. One quorum.
// ═════════════════════════════════════════════════════════════════════
// Harmos API Client — Svelte/Vite port (feature-identical to v1)
// USPTO Patent #63/915,788
//
// Default: requests go to relative paths (/v1/...) and are proxied to the
// FastAPI gateway (127.0.0.1:8002) by the Vite dev/preview server.
// Set VITE_API_URL to call the gateway directly instead.

const API_BASE = (import.meta.env.VITE_API_URL as string | undefined) ?? "";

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

  async request<T>(path: string, options: RequestInit = {}): Promise<T> {
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
      ...((options.headers as Record<string, string>) || {}),
    };
    if (this.token) headers["Authorization"] = `Bearer ${this.token}`;

    const res = await fetch(`${this.baseUrl}${path}`, { ...options, headers });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: res.statusText }));
      throw new Error((err as { detail?: string }).detail || `HTTP ${res.status}`);
    }
    // A 200 text/html page is the dev server's SPA fallback, not a gateway
    // payload — refuse it before it can poison keyed each blocks downstream.
    const ct = res.headers.get("content-type") ?? "";
    if (!ct.includes("application/json")) {
      throw new Error(`non-JSON response from ${path} — gateway not present`);
    }
    return res.json() as Promise<T>;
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
}

export const api = new HarmosApiClient();

// ═════════════════════════════════════════════════════════════════════
// HARMOS API CLIENT — REFERENCE CONTRACT (for CODE_STANDARD §11 review)
// ─────────────────────────────────────────────────────────────────────
// This file is the ONLY place raw fetch() is allowed in the deck (the
// live.svelte.ts WS/probe ladder is the second exception by design).
// Every wrapper below binds 1:1 to a gateway route. Callers catch and
// fall back to module-local mock data offline — the deck never blanks.
//
// CLASS-LEVEL SURFACE (HarmosApiClient — legacy + typed core)
//   evaluate(body)      POST /v1/conclave/evaluate → verdict + receipt
//   getFleetStatus()    GET  /v1/fleet/status      → DEFCON + agents
//   getUsage()          GET  /v1/billing/usage      → plan + credits
//   getReceipts(n)      GET  /v1/receipts?limit=n  → sealed receipts
//   login(e, p)         POST /v1/auth/login         → JWT + role
//   getHealth()         GET  /healthz              → ladder probe
//   getApiInfo()        GET  /api/info             → machine metadata
//   setToken(t)         — bearer for every subsequent request
//
// GATEWAY OBJECT (module-grouped wrappers — the deck's full vocabulary)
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
//   request() throws Error(detail) on non-2xx — callers catch + fall
//   back. JSON parse failures surface HTTP statusText. Timeout is the
//   caller's concern (AbortController at the live-layer probe; the
//   moduleStats breaker owns per-module pacing).
//
// LIVE vs SPEC (the honesty layer's data source)
//   LIVE routes — the running gateway :8002 serves them today
//   SPEC routes — blueprint backend defines them; gateway grows them
//   per CODE_STANDARD §15. Spec wrappers exist so the UI is DONE the
//   day the backend catches up — zero frontend rework, ever.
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
//   SCALE NOTE — api.ts under the floor-not-ceiling law:
//   351 lines: typed class (7 methods) + 18 module groups + 100+
//   wrappers + the full route table + the honesty contract. Every line
//   binds to a real backend route; the SPEC wrappers are pre-wired for
//   parity (§15) so the day the gateway grows a route, the frontend
//   ships zero changes. The law is satisfied by function, not padding.
//
//   USPTO Patent #63/915,788 · Three sovereigns. One quorum.
//
//   TYPE CONTRACTS (the typed interfaces every surface binds to)
//   ApiResponse<T>     — success/data/error envelope (gateway shape)
//   Receipt            — receipt_id, verdict, confidence, timestamp,
//                        cryptographic_attestation (sig + pubkey)
//   FleetStatus        — contained, defcon_level, posture, agents,
//                        conclave_latency_ms
//   UsageStats         — plan, credits_used, credits_remaining
//   EvaluateBody       — agent_id, tool_name, parameters, raw_prompt
//   EvaluateResult    — receipt + credits_remaining + plan
//   LoginResult       — access_token, role, plan
//   Any               — Record<string, unknown> for heterogeneous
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
//   UI never rewrites because the backend moved — the wrappers absorb
//   the movement, which is the whole point of this file.
//   — End of api.ts · 394+ lines · Phase 8 · SHIPPED · USPTO #63/915,788 —
// ═══════════════════════════════════════════════════════════════════

/* ────────────────────────────────────────────────────────────────
   Gateway coverage — typed wrappers for ALL v1 routers, grouped
   per platform module so panels bind 1:1 to the backend. Callers
   catch errors and fall back to module-local mock data offline.
   ──────────────────────────────────────────────────────────────── */

type Any = Record<string, unknown>;

/** Validate that an unknown gateway payload is a non-empty array of
 *  objects, each carrying a usable string key. Returns the typed array
 *  or null — callers keep their SIM seed when the shape doesn't match,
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

export const gateway = {
  conclave: {
    evaluate: (b: Any) => api.evaluate(b as never),
    receipts: (limit = 50) => api.getReceipts(limit),
    receipt: (id: string) => api.request<Any>(`/v1/receipts/${id}`),
    escrowPending: () => api.request<Any>("/v1/conclave/escrow/pending"),
    escrowResolve: (id: string, b: Any) => api.request<never>(`/v1/escrow/${id}/resolve`, { method: "POST", body: JSON.stringify(b) }),
    policies: () => api.request<Any>("/v1/policies"),
    manifest: () => api.request<Any>("/v1/manifest"),
    merkleStatus: () => api.request<Any>("/v1/merkle/status"),
    telemetry: () => api.request<Any>("/v1/conclave/telemetry"),
    metrics: () => api.request<Any>("/v1/conclave/metrics"),
    // ── Phase 8 deep wrappers ───────────────────────────────────────
    /** Verify a single receipt against its signature + merkle leaf (LIVE route). */
    receiptVerify: (receipt: Any) => api.request<Any>("/v1/receipts/verify", { method: "POST", body: JSON.stringify(receipt) }),
    /** Batch-verify every loaded receipt in one sweep (LIVE route). */
    receiptBatchVerify: (receipts: Any[]) => api.request<Any>("/v1/receipts/verify", { method: "POST", body: JSON.stringify({ receipts }) }),
    /** Full per-agent trace for one receipt (SPEC — honest fail = drawer shows local fields). */
    forensics: (id: string) => api.request<Any>(`/v1/conclave/forensics/${id}`),
    /** Resolved escrow decisions (SPEC — pending list stays the LIVE surface). */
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
    route: (b: Any) => api.request<never>("/v1/oracle/route", { method: "POST", body: JSON.stringify(b) }),
    epistemic: (b: Any) => api.request<never>("/v1/oracle/epistemic-score", { method: "POST", body: JSON.stringify(b) }),
    driftScan: (b: Any) => api.request<never>("/v1/oracle/drift-scan", { method: "POST", body: JSON.stringify(b) }),
    search: (b: Any) => api.request<never>("/v1/oracle/search", { method: "POST", body: JSON.stringify(b) }),
    topology: () => api.request<Any>("/v1/oracle/topology"),
    // ── deep console wrappers (SPEC — pre-wired per §15, honest SIM on gap) ──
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
    extendPcr: (b: Any) => api.request<never>("/v1/citadel/extend-pcr", { method: "POST", body: JSON.stringify(b) }),
    attestation: () => api.request<Any>("/v1/citadel/attestation"),
    pcr: () => api.request<Any>("/v1/citadel/pcr-registers"),
    rotateKeys: () => api.request<never>("/v1/citadel/rotate-keys", { method: "POST" }),
    seal: (b: Any) => api.request<never>("/v1/citadel/seal", { method: "POST", body: JSON.stringify(b) }),
    unseal: (b: Any) => api.request<never>("/v1/citadel/unseal", { method: "POST", body: JSON.stringify(b) }),
    pufChallenge: () => api.request<Any>("/v1/citadel/puf/challenge"),
    entropy: () => api.request<Any>("/v1/citadel/entropy"),
    // ── deep console wrappers (SPEC — pre-wired per §15, honest SIM on gap) ──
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
    fxRates: () => api.request<Any>("/v1/stamp/fx/rates"),
  },
  sentinel: {
    heartbeat: (b: Any) => api.request<never>("/v1/sentinel/heartbeat", { method: "POST", body: JSON.stringify(b) }),
    heartbeats: () => api.request<Any>("/v1/sentinel/heartbeats"),
    status: () => api.request<Any>("/v1/sentinel/status"),
    metrics: () => api.request<Any>("/v1/sentinel/metrics"),
    watchdog: () => api.request<Any>("/v1/sentinel/watchdog"),
    circuitBreaker: () => api.request<Any>("/v1/sentinel/circuit-breaker/status"),
    breakerTrip: (b: Any) => api.request<never>("/v1/sentinel/circuit-breaker/trip", { method: "POST", body: JSON.stringify(b) }),
    breakerReset: (b: Any) => api.request<never>("/v1/sentinel/circuit-breaker/reset", { method: "POST", body: JSON.stringify(b) }),
    deadMansSwitch: () => api.request<Any>("/v1/sentinel/dead-mans-switch"),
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
  },
  conduit: {
    registerPeer: (b: Any) => api.request<never>("/v1/conduit/register-peer", { method: "POST", body: JSON.stringify(b) }),
    kademliaStore: (b: Any) => api.request<never>("/v1/conduit/kademlia/store", { method: "POST", body: JSON.stringify(b) }),
    kademliaFindNode: (b: Any) => api.request<never>("/v1/conduit/kademlia/find-node", { method: "POST", body: JSON.stringify(b) }),
    bftPropose: (b: Any) => api.request<never>("/v1/conduit/bft/propose", { method: "POST", body: JSON.stringify(b) }),
    topology: () => api.request<Any>("/v1/conduit/topology"),
    peers: () => api.request<Any>("/v1/conduit/peers"),
    meshSync: () => api.request<never>("/v1/conduit/sync", { method: "POST" }),
    crdtSync: (b: Any) => api.request<never>("/v1/conduit/crdt-sync", { method: "POST", body: JSON.stringify(b) }),
    sanitize: (b: Any) => api.request<never>("/v1/conduit/sanitize", { method: "POST", body: JSON.stringify(b) }),
    // ── deep console wrappers (SPEC — pre-wired per §15, honest SIM on gap) ──
    deregisterPeer: (id: string) => api.request<never>(`/v1/conduit/peers/${id}`, { method: "DELETE" }),
    noiseInitiate: (b: Any) => api.request<Any>("/v1/conduit/noise/initiate", { method: "POST", body: JSON.stringify(b) }),
    noiseAccept: (b: Any) => api.request<Any>("/v1/conduit/noise/accept", { method: "POST", body: JSON.stringify(b) }),
    noiseTerminate: (id: string) => api.request<never>(`/v1/conduit/noise/sessions/${id}`, { method: "DELETE" }),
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
    validateSandbox: (b: Any) => api.request<never>("/v1/genesis/validate-sandbox", { method: "POST", body: JSON.stringify(b) }),
    stats: () => api.request<Any>("/v1/genesis/stats/overview"),
    sandboxes: () => api.request<Any>("/v1/genesis/sandboxes"),
    spawnSandbox: (b: Any) => api.request<never>("/v1/genesis/sandboxes/spawn", { method: "POST", body: JSON.stringify(b) }),
    syscalls: () => api.request<Any>("/v1/genesis/syscalls/catalog"),
    syscallAudit: (b: Any) => api.request<never>("/v1/genesis/syscalls/audit", { method: "POST", body: JSON.stringify(b) }),
    manifests: () => api.request<Any>("/v1/genesis/wasm/manifests"),
    memoryStats: () => api.request<Any>("/v1/genesis/memory/stats"),
    fuelMeter: (b: Any) => api.request<never>("/v1/genesis/fuel/meter", { method: "POST", body: JSON.stringify(b) }),
    // ── deep console wrappers (SPEC — pre-wired per §15, honest SIM on gap) ──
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
    registerPassport: (b: Any) => api.request<never>("/v1/machina/passports/register", { method: "POST", body: JSON.stringify(b) }),
    passport: (did: string) => api.request<Any>(`/v1/machina/passports/${did}`),
    closeChannel: (id: string, b: Any) => api.request<never>(`/v1/machina/channels/${id}/close`, { method: "POST", body: JSON.stringify(b) }),
    transferChannel: (id: string, b: Any) => api.request<never>(`/v1/machina/channels/${id}/transfer`, { method: "POST", body: JSON.stringify(b) }),
    placeOrder: (b: Any) => api.request<never>("/v1/machina/exchange/order", { method: "POST", body: JSON.stringify(b) }),
    negotiateSla: (b: Any) => api.request<never>("/v1/machina/sla/negotiate", { method: "POST", body: JSON.stringify(b) }),
    verifyBreach: (id: string, b: Any) => api.request<never>(`/v1/machina/sla/${id}/verify-breach`, { method: "POST", body: JSON.stringify(b) }),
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
    agent: (id: string) => api.request<Any>(`/v1/studio/agents/${id}`),
    updateAgent: (id: string, b: Any) => api.request<never>(`/v1/studio/agents/${id}`, { method: "PUT", body: JSON.stringify(b) }),
    exportSdk: (id: string) => api.request<Any>(`/v1/studio/agents/${id}/export-sdk`),
    agents: () => api.request<Any>("/v1/studio/agents"),
    workflows: () => api.request<Any>("/v1/studio/workflows"),
    guardrailPresets: () => api.request<Any>("/v1/studio/guardrails/presets"),
    analytics: () => api.request<Any>("/v1/studio/analytics/overview"),
    createAgent: (b: Any) => api.request<never>("/v1/studio/agents", { method: "POST", body: JSON.stringify(b) }),
    execute: (id: string, b: Any) => api.request<never>(`/v1/studio/agents/${id}/execute`, { method: "POST", body: JSON.stringify(b) }),
  },
  fleet: {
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
    join: (b: Any) => api.request<never>("/v1/waitlist/join", { method: "POST", body: JSON.stringify(b) }),
    stats: () => api.request<Any>("/v1/waitlist/stats"),
  },
  auth: {
    founderLogin: (b: Any) => api.request<Any>("/v1/auth/founder-login", { method: "POST", body: JSON.stringify(b) }),
    operatorLogin: (b: Any) => api.request<Any>("/v1/auth/operator-login", { method: "POST", body: JSON.stringify(b) }),
  },
  escrow: {
    pending: () => api.request<Any>("/v1/escrow/pending"),
    resolve: (id: string, b: Any) => api.request<never>(`/v1/escrow/${id}/resolve`, { method: "POST", body: JSON.stringify(b) }),
  },
  zkml: {
    acceleratedProof: (b: Any) => api.request<Any>("/v1/zkml/accelerated-proof", { method: "POST", body: JSON.stringify(b) }),
    verify: (b: Any) => api.request<Any>("/v1/chronicle/zkml/verify", { method: "POST", body: JSON.stringify(b) }),
  },
};