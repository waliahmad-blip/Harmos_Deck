/** Harmos marketplace SDK. */

export { DEFAULT_CONTEXT, HarmosClient } from "./client.js";
export type {
  HarmosClientOptions,
  RegisterArgs,
  VerifyArgs,
} from "./client.js";
export {
  HarmosAuthError,
  HarmosConflictError,
  HarmosError,
  HarmosUnavailableError,
  HarmosValidationError,
} from "./errors.js";
export type {
  Delegation,
  RegisterRequest,
  RegisterResponse,
  RealmType,
  Signer,
  VerifyRequest,
  VerifyResponse,
} from "./models.js";

export const VERSION = "0.1.0";
