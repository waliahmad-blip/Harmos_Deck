/** Wire models for the Harmos marketplace API.
 *
 * These mirror the backend's Pydantic schemas exactly. A field added on the
 * server without a matching field here is a version skew the SDK reports
 * rather than silently drops.
 */

export type RealmType = "P2P" | "B2B" | "B2C" | "C2C" | "B2B2C";

export interface Signer {
  key_id: string;
  public_key_hex: string;
  key_class: string;
  realm_scope: string;
}

export interface Delegation {
  body: string;
  signature_hex: string;
}

export interface RegisterRequest {
  slug: string;
  name: string;
  realm_type: RealmType;
  tagline?: string;
  accent?: string;
}

export interface RegisterResponse {
  realm_id: string;
  signer: Signer;
  delegation: Delegation;
  seed_hex: string;
  created_at: number;
}

export interface VerifyRequest {
  key_id: string;
  payload_b64: string;
  signature_hex: string;
  context?: string;
}

export interface VerifyResponse {
  verified: boolean;
  key_id: string;
  public_key_hex: string;
  realm_id: string | null;
  checked_at: number;
  reason: string;
  reason_code: string;
}
