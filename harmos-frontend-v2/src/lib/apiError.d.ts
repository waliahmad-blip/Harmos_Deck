export interface ApiErrorMeta {
  status?: number;
  code?: string;
  context?: unknown;
  retryAfterS?: number | null;
  path?: string;
}
export class HarmosApiError extends Error {
  status: number;
  code?: string;
  context?: unknown;
  retryAfterS: number | null;
  path: string;
  constructor(message: string, meta?: ApiErrorMeta);
}
export function findRetryAfterS(payload: unknown, headers?: Headers | Record<string, string> | null): number | null;
export function hasContentCorrupt(payload: unknown): boolean;
