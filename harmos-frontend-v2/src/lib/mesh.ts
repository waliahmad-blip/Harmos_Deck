import { withProvenance, type Prov } from "./provenance";
import { api } from "./api";

export interface BftStatus {
  current_view?: number; primary_leader_id?: string; quorum_threshold?: number;
  total_validators?: number; validators?: Record<string, unknown>[];
}
export interface KademliaBuckets {
  local_node_id?: string; total_contacts?: number; k_size?: number;
  buckets?: Record<string, unknown>[];
}
export interface CrdtState {
  lamport_clock?: number; or_set_active_elements?: number; pn_counter_keys?: number;
  lww_register_keys?: number; total_operations_logged?: number;
}

const AS_OF = "2026-11-15T00:00:00+00:00";
export const loadBft = (): Promise<Prov<BftStatus>> =>
  withProvenance(() => api.request<BftStatus>("/v1/conduit/bft/validators"), {}, AS_OF, (v) => String(v.current_view ?? ""));
export const loadKademlia = (): Promise<Prov<KademliaBuckets>> =>
  withProvenance(() => api.request<KademliaBuckets>("/v1/conduit/kademlia/buckets"), {}, AS_OF, (v) => String(v.total_contacts ?? ""));
export const loadCrdt = (): Promise<Prov<CrdtState>> =>
  withProvenance(() => api.request<CrdtState>("/v1/conduit/crdt/state"), {}, AS_OF, (v) => String(v.lamport_clock ?? ""));
