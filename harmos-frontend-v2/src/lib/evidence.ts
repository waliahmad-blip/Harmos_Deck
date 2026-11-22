export type EvidenceLabel =
  | "MLDSA87"
  | "SHARED_SECRET_MAC"
  | "EXTERNAL_RECORDED"
  | "NONE"
  | "PROTOCOL_MANDATED";

export type RecordClass = "REAL" | "DEMONSTRATION";
export type KeyClass = "PROD" | "DEV" | "UNDECLARED";

/** The artifact declares its key class or the UI says it does not know.
 *  A badge must never assert PROD on an artifact that carries no class. */
export function declaredKeyClass(o: unknown): KeyClass {
  const v = (o as Record<string, unknown> | null)?.key_class;
  return v === "PROD" || v === "DEV" ? v : "UNDECLARED";
}
export type VerificationState = "unverified" | "verified" | "failed";
export type ReferenceStatus = "fresh" | "stale" | "unavailable";

export interface EvidenceBadgeProps {
  label: EvidenceLabel;
  recordClass: RecordClass;
  keyClass: KeyClass;
  verification: VerificationState;
}

export interface ReferenceChipProps {
  source: string;
  asOf: string;
  cadence: string;
  status: ReferenceStatus;
}
