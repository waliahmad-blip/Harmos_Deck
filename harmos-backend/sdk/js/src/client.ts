/** Harmos marketplace client.
 *
 * Two operations, both public:
 *
 *   registerMarketplace(...)  -> POST /v1/marketplace/register
 *   verify(...)               -> POST /v1/marketplace/verify
 *
 * The verify call needs no auth and no trust in Harmos: it returns whether a
 * signature verifies under a registered public key. `verified: false` is a
 * result, not an error — the HTTP status is 200 either way.
 */

import {
  HarmosAuthError,
  HarmosConflictError,
  HarmosError,
  HarmosUnavailableError,
  HarmosValidationError,
} from "./errors.js";
import type {
  RegisterResponse,
  RealmType,
  VerifyResponse,
} from "./models.js";

export const DEFAULT_CONTEXT = "HARMOS-SIG-V2:marketplace:verify";

export interface HarmosClientOptions {
  baseUrl?: string;
  apiKey?: string;
  timeoutMs?: number;
  fetch?: typeof fetch;
}

export interface RegisterArgs {
  slug: string;
  name: string;
  realmType: RealmType;
  tagline?: string;
  accent?: string;
}

export interface VerifyArgs {
  keyId: string;
  payload: Uint8Array | string;
  signatureHex: string;
  context?: string;
}

function toBase64(payload: Uint8Array | string): string {
  const bytes =
    typeof payload === "string" ? new TextEncoder().encode(payload) : payload;

  if (typeof Buffer !== "undefined") {
    return Buffer.from(bytes).toString("base64");
  }
  // Browser: build the binary string in chunks to avoid stack overflow.
  let binary = "";
  const chunk = 0x8000;
  for (let i = 0; i < bytes.length; i += chunk) {
    binary += String.fromCharCode(...bytes.subarray(i, i + chunk));
  }
  return btoa(binary);
}

export class HarmosClient {
  private readonly baseUrl: string;
  private readonly apiKey: string | undefined;
  private readonly timeoutMs: number;
  private readonly fetchImpl: typeof fetch;

  constructor(options: HarmosClientOptions = {}) {
    this.baseUrl = (options.baseUrl ?? "https://api.harmos.ai").replace(/\/+$/, "");
    this.apiKey = options.apiKey;
    this.timeoutMs = options.timeoutMs ?? 30_000;
    this.fetchImpl = options.fetch ?? globalThis.fetch;
    if (typeof this.fetchImpl !== "function") {
      throw new HarmosError("no fetch available — pass options.fetch");
    }
  }

  private headers(auth: boolean): Record<string, string> {
    const h: Record<string, string> = {
      "Content-Type": "application/json",
      "User-Agent": "harmos-sdk-js/0.1.0",
    };
    if (auth) {
      if (!this.apiKey) {
        throw new HarmosAuthError("this call needs an apiKey");
      }
      h["X-Harmos-API-Key"] = this.apiKey;
    }
    return h;
  }

  private async post(
    path: string,
    body: unknown,
    auth: boolean,
  ): Promise<Response> {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), this.timeoutMs);
    try {
      return await this.fetchImpl(`${this.baseUrl}${path}`, {
        method: "POST",
        headers: this.headers(auth),
        body: JSON.stringify(body),
        signal: controller.signal,
      });
    } finally {
      clearTimeout(timer);
    }
  }

  private async raiseFor(response: Response): Promise<void> {
    if (response.status < 400) return;

    let body: unknown;
    try {
      body = await response.json();
    } catch {
      body = await response.text();
    }

    const detail =
      typeof body === "object" && body !== null && "detail" in body
        ? (body as { detail: unknown }).detail
        : body;
    const message = `${response.status}: ${String(detail)}`;

    if (response.status === 401 || response.status === 403) {
      throw new HarmosAuthError(message, response.status, body);
    }
    if (response.status === 409) {
      throw new HarmosConflictError(message, response.status, body);
    }
    if (response.status === 422) {
      throw new HarmosValidationError(message, response.status, body);
    }
    if (response.status === 503) {
      const retry = response.headers.get("Retry-After");
      throw new HarmosUnavailableError(
        message,
        response.status,
        body,
        retry ? Number(retry) : null,
      );
    }
    throw new HarmosError(message, response.status, body);
  }

  /** Register a marketplace realm. Needs a herald session (apiKey).
   *
   * The returned `seed_hex` is shown exactly once. The server stores only the
   * public key; the private key never leaves the caller.
   */
  async registerMarketplace(args: RegisterArgs): Promise<RegisterResponse> {
    const body: Record<string, unknown> = {
      slug: args.slug,
      name: args.name,
      realm_type: args.realmType,
    };
    if (args.tagline !== undefined) body["tagline"] = args.tagline;
    if (args.accent !== undefined) body["accent"] = args.accent;

    const response = await this.post("/v1/marketplace/register", body, true);
    await this.raiseFor(response);
    return (await response.json()) as RegisterResponse;
  }

  /** Verify a signature under a registered public key. No auth.
   *
   * `verified: false` is a result, not an error. The HTTP status is 200 either
   * way, and `reason_code` names why when it is false.
   */
  async verify(args: VerifyArgs): Promise<VerifyResponse> {
    const body = {
      key_id: args.keyId,
      payload_b64: toBase64(args.payload),
      signature_hex: args.signatureHex,
      context: args.context ?? DEFAULT_CONTEXT,
    };

    const response = await this.post("/v1/marketplace/verify", body, false);
    await this.raiseFor(response);
    return (await response.json()) as VerifyResponse;
  }
}
