// Harmos AI — TypeScript SDK v2.0
// USPTO Patent #63/915,788
// Zero-trust execution verification for autonomous AI agents.

export interface EvaluateRequest {
  agent_id: string;
  tool_name: string;
  parameters: Record<string, unknown>;
  raw_prompt?: string;
}

export interface Receipt {
  receipt_id: string;
  agent_id: string;
  verdict: string;
  confidence_score: number;
  timestamp: string;
  action: Record<string, unknown>;
  manifest_hash: string;
  merkle_root: string;
  nonce: string;
  cryptographic_attestation: {
    signature: string;
    public_key: string;
  };
}

export interface EvaluateResponse {
  success: boolean;
  receipt: Receipt;
  trace?: Record<string, unknown>;
  credits_remaining: number;
  plan: string;
}

export interface FleetStatus {
  contained: boolean;
  quarantined: boolean;
  defcon_level: number;
  posture: string;
  active_agents: number;
}

export interface UsageStats {
  tenant_id: string;
  plan: string;
  credits_used: number;
  credits_remaining: number | string;
}

export interface PricingPlan {
  name: string;
  price_usd: number | string;
  credits: number | string;
  overage: boolean;
}

export interface CreateAgentRequest {
  name: string;
  callsign: string;
  archetype?: string;
  tier?: string;
  description?: string;
  system_prompt?: string;
  model_provider?: string;
  temperature?: number;
  tools?: Array<Record<string, unknown>>;
  guardrails?: Record<string, unknown>;
}