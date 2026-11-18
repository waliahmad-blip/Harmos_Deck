export type EvidenceLabel =
  | "MLDSA87"
  | "SHARED_SECRET_MAC"
  | "EXTERNAL_RECORDED"
  | "NONE"
  | "PROTOCOL_MANDATED";

export type RecordClass = "REAL" | "DEMONSTRATION";
export type KeyClass = "PROD" | "DEV";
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
