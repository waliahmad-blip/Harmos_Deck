import type { SuiteRouteId } from "./harmosSuiteA";

export interface EndpointSpec {
  method: "GET" | "POST" | "DELETE";
  path: string;
  auth: "none_observed" | "bearer_session" | "get_db" | "hygiene";
  purpose: string;
}

export const SUITE_API_ENDPOINTS: Record<SuiteRouteId, readonly EndpointSpec[]> = {
  citadel: [
    { method: "GET", path: "/v1/kun/claim-status", auth: "none_observed", purpose: "KUN-2000 dev status & obligations" },
    { method: "GET", path: "/v1/citadel/health", auth: "none_observed", purpose: "Citadel telemetry" },
    { method: "GET", path: "/v1/citadel/diagnostics", auth: "none_observed", purpose: "Enclave & TPM posture" },
    { method: "GET", path: "/v1/conclave/health", auth: "get_db", purpose: "Conclave Merkle/signer health" },
    { method: "GET", path: "/v1/synod/health", auth: "none_observed", purpose: "Synod evaluations & root" },
    { method: "GET", path: "/v1/oracle/health", auth: "none_observed", purpose: "Oracle & zero-egress status" },
    { method: "GET", path: "/v1/sentinel/health", auth: "none_observed", purpose: "Sentinel subsystem health" },
    { method: "GET", path: "/v1/chronicle/health", auth: "none_observed", purpose: "Chronicle subsystem health" },
    { method: "GET", path: "/healthz", auth: "bearer_session", purpose: "Default-deny health check" },
  ],
  witness: [
    { method: "GET", path: "/v1/sentinel/anomalies/events", auth: "none_observed", purpose: "Anomaly event feed" },
    { method: "GET", path: "/v1/sentinel/quarantine", auth: "none_observed", purpose: "Quarantined agents" },
    { method: "GET", path: "/v1/sentinel/containment/history", auth: "none_observed", purpose: "Containment history" },
    { method: "POST", path: "/v1/citadel/pcr/verify-replay", auth: "none_observed", purpose: "PCR replay check" },
    { method: "GET", path: "/v1/identity/events", auth: "none_observed", purpose: "Identity events" },
    { method: "GET", path: "/v1/chronicle/events", auth: "none_observed", purpose: "Chronicle events" },
  ],
  intercept: [
    { method: "GET", path: "/v1/auth/me", auth: "bearer_session", purpose: "Caller identity" },
    { method: "GET", path: "/v1/auth/permissions", auth: "bearer_session", purpose: "Caller permissions" },
    { method: "GET", path: "/v1/policies", auth: "get_db", purpose: "Policies & ceilings" },
    { method: "POST", path: "/v1/policies/simulate", auth: "none_observed", purpose: "Policy simulation" },
    { method: "GET", path: "/v1/auth/api-keys", auth: "bearer_session", purpose: "API key inventory" },
    { method: "POST", path: "/v1/citadel/rotate-keys", auth: "none_observed", purpose: "Key rotation" },
    { method: "GET", path: "/v1/citadel/zeroize/status", auth: "none_observed", purpose: "Tamper/zeroize state" },
    { method: "GET", path: "/v1/verify/verify/revocation-status", auth: "none_observed", purpose: "Revocation status" },
  ],
  mandate: [
    { method: "POST", path: "/v1/citadel/seal", auth: "none_observed", purpose: "Envelope sealing" },
    { method: "POST", path: "/v1/citadel/sealed/validate", auth: "none_observed", purpose: "PCR envelope validation" },
    { method: "POST", path: "/v1/citadel/pqc/verify", auth: "none_observed", purpose: "PQC signature verify" },
    { method: "POST", path: "/v1/oracle/egress/validate", auth: "none_observed", purpose: "Egress validation" },
    { method: "GET", path: "/v1/conduit/topology", auth: "none_observed", purpose: "Adapter/conduit topology" },
    { method: "GET", path: "/v1/conclave/forensics/{receipt_id}", auth: "none_observed", purpose: "Forensic trace" },
  ],
  notary: [
    { method: "POST", path: "/v1/receipts/verify", auth: "none_observed", purpose: "Receipt verification" },
    { method: "POST", path: "/v1/receipts/batch-verify", auth: "none_observed", purpose: "Batch receipt verification" },
    { method: "GET", path: "/v1/receipts/{receipt_id}/merkle-proof", auth: "get_db", purpose: "Merkle inclusion proof" },
    { method: "GET", path: "/v1/receipts/{receipt_id}/export", auth: "get_db", purpose: "Receipt certificate export" },
    { method: "GET", path: "/v1/ask/verify/{receipt_id}", auth: "hygiene", purpose: "Public ask receipt check" },
    { method: "POST", path: "/v1/synod/transcripts/verify", auth: "none_observed", purpose: "Transcript verification" },
  ],
} as const;

export const SUITE_MISSING_ENDPOINTS: Record<SuiteRouteId, readonly string[]> = {
  citadel: ["/v1/assurance/gate", "/v1/system/health", "/v1/authority/state"],
  witness: ["/v1/vigil/refusals"],
  intercept: ["/v1/authority/state"],
  mandate: ["/api/proof/summary", "/api/proof/verify", "/v1/pipeline/metrics"],
  notary: ["/v1/receipts/latest", "client-side zero-backend offline verifier"],
} as const;
