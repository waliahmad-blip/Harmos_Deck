// Harmos AI — TypeScript SDK Client
// USPTO Patent #63/915,788
import type {
  EvaluateRequest, EvaluateResponse,
  FleetStatus, UsageStats, PricingPlan, Receipt,
  CreateAgentRequest,
} from "./types";

export class HarmosGateway {
  private baseUrl: string;
  private apiKey: string | null = null;
  private token: string | null = null;
  public lastReceiptId: string | null = null;

  private version: string;

  constructor(config: { origin?: string; apiKey?: string; version?: string } = {}) {
    this.baseUrl = config.origin || "http://127.0.0.1:8002";
    this.version = config.version || "v1";
    if (config.apiKey) this.apiKey = config.apiKey;
  }

  private v(path: string): string {
    return `/${this.version}${path}`;
  }

  private async request<T>(path: string, options: RequestInit = {}): Promise<T> {
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
      ...(options.headers as Record<string, string> || {}),
    };
    if (this.token) headers["Authorization"] = `Bearer ${this.token}`;
    if (this.apiKey) headers["X-Harmos-API-Key"] = this.apiKey;

    const res = await fetch(`${this.baseUrl}${path}`, { ...options, headers });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
    return data as T;
  }

  // ── Auth ──────────────────────────────────────────
  async login(email: string, password: string) {
    const res = await this.request<{ access_token: string; refresh_token: string; role: string; plan: string }>(this.v("/auth/login"), {
      method: "POST", body: JSON.stringify({ email, password }),
    });
    this.token = res.access_token;
    return res;
  }

  // ── Core: Conclave Evaluation ─────────────────────
  async evaluate(params: EvaluateRequest): Promise<EvaluateResponse> {
    const res = await this.request<EvaluateResponse>(this.v("/conclave/evaluate"), {
      method: "POST", body: JSON.stringify(params),
    });
    this.lastReceiptId = res.receipt.receipt_id;
    return res;
  }

  // ── Receipts ──────────────────────────────────────
  async getReceipts(limit = 50, verdict?: string) {
    const q = new URLSearchParams({ limit: String(limit) });
    if (verdict) q.set("verdict", verdict);
    return this.request<{ count: number; receipts: Receipt[] }>(this.v(`/receipts?${q}`));
  }

  async getReceipt(receiptId: string) {
    return this.request<Receipt>(this.v(`/receipts/${receiptId}`));
  }

  async verifyReceipt(receipt: Record<string, unknown>) {
    return this.request<{ verified: boolean; details: Record<string, unknown> }>(this.v("/receipts/verify"), {
      method: "POST", body: JSON.stringify({ receipt }),
    });
  }

  // ── Synod ─────────────────────────────────────────
  async synodDeliberate(params: { agent_id: string; tool_name: string; parameters: Record<string, unknown>; raw_prompt?: string }) {
    return this.request(this.v("/synod/deliberate"), { method: "POST", body: JSON.stringify(params) });
  }

  // ── Fleet ─────────────────────────────────────────
  async getFleetStatus() { return this.request<FleetStatus>(this.v("/fleet/status")); }
  async setFleetContainment(contained: boolean, reason?: string) {
    return this.request(this.v("/fleet/containment"), { method: "POST", body: JSON.stringify({ contained, reason }) });
  }

  // ── Billing & Usage ───────────────────────────────
  async getUsage() { return this.request<UsageStats>(this.v("/billing/usage")); }
  async getPlans() { return this.request<{ plans: Record<string, PricingPlan> }>(this.v("/billing/plans")); }

  // ── Studio ────────────────────────────────────────
  async getStudioAgents(tier?: string) {
    const q = tier ? `?tier=${tier}` : "";
    return this.request(this.v(`/studio/agents${q}`));
  }

  async createAgent(agent: CreateAgentRequest) {
    return this.request(this.v("/studio/agents"), { method: "POST", body: JSON.stringify(agent) });
  }

  async executeAgent(agentId: string, params: { prompt?: string; tool_name?: string; parameters?: Record<string, unknown>; scenario?: string }) {
    return this.request(this.v(`/studio/agents/${agentId}/execute`), { method: "POST", body: JSON.stringify(params) });
  }

  async generateAgentSDK(agentId: string) {
    return this.request<{ python: string; typescript: string }>(this.v(`/studio/agents/${agentId}/sdk`));
  }

  // ── Waitlist ──────────────────────────────────────
  async joinWaitlist(email: string, organization = "") {
    return this.request(this.v("/waitlist/join"), { method: "POST", body: JSON.stringify({ email, organization }) });
  }

  // ── Chronicle ─────────────────────────────────────
  async getChronicleChannels() { return this.request(this.v("/chronicle/channels")); }
  async getChannelEvents(channel: string, limit = 50) { return this.request(this.v(`/chronicle/channels/${channel}?limit=${limit}`)); }

  // ── Stamp ─────────────────────────────────────────
  async registerTwin(params: { asset_name: string; asset_type: string; puf_fingerprint: string; owner_pubkey: string; metadata?: Record<string, unknown> }) {
    return this.request(this.v("/stamp/twins"), { method: "POST", body: JSON.stringify(params) });
  }

  // ── Machina ───────────────────────────────────────
  async registerPassport(params: { agent_id: string; operator_entity: string; public_key_hex: string; capabilities?: string[] }) {
    return this.request(this.v("/machina/passports/register"), { method: "POST", body: JSON.stringify(params) });
  }

  async submitExchangeOrder(params: { agent_did: string; resource_type: string; side: "BID" | "ASK"; price: number; quantity: number }) {
    return this.request(this.v("/machina/exchange/order"), { method: "POST", body: JSON.stringify(params) });
  }

  // ── Health ────────────────────────────────────────
  async health() { return this.request("/healthz"); }
  async info() { return this.request("/api/info"); }
}