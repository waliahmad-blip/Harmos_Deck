/** Exceptions the SDK throws. Each carries the HTTP status and the body. */

export class HarmosError extends Error {
  readonly status: number | null;
  readonly body: unknown;

  constructor(message: string, status: number | null = null, body: unknown = null) {
    super(message);
    this.name = "HarmosError";
    this.status = status;
    this.body = body;
  }
}

/** 401/403 — the credential is missing, invalid, or lacks the scope. */
export class HarmosAuthError extends HarmosError {
  constructor(message: string, status: number | null = null, body: unknown = null) {
    super(message, status, body);
    this.name = "HarmosAuthError";
  }
}

/** 409 — the resource already exists (duplicate slug, duplicate tenant). */
export class HarmosConflictError extends HarmosError {
  constructor(message: string, status: number | null = null, body: unknown = null) {
    super(message, status, body);
    this.name = "HarmosConflictError";
  }
}

/** 422 — the request body failed validation. */
export class HarmosValidationError extends HarmosError {
  constructor(message: string, status: number | null = null, body: unknown = null) {
    super(message, status, body);
    this.name = "HarmosValidationError";
  }
}

/** 503 — the signer is unavailable. Retry after `retryAfterS`. */
export class HarmosUnavailableError extends HarmosError {
  readonly retryAfterS: number | null;

  constructor(
    message: string,
    status: number | null = null,
    body: unknown = null,
    retryAfterS: number | null = null,
  ) {
    super(message, status, body);
    this.name = "HarmosUnavailableError";
    this.retryAfterS = retryAfterS;
  }
}
