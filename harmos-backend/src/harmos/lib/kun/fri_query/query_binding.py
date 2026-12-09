"""
Link 7: FRI Query Binding and Soundness Amplification Processor

Implements FRI query binding mechanism with soundness amplification
through multiple independent query rounds. Each query binds to previous
protocol steps via Fiat-Shamir transcript, ensuring consistency across
domain folding and interpolation layers.

Soundness amplification achieved through:
- Multiple independent query indices per proof
- Merkle authentication path verification
- Consistency checks across folded layers
- Domain folding verification with challenge binding
"""

from typing import NamedTuple, List, Optional, Tuple
from dataclasses import dataclass
import hashlib

from harmos.lib.kun.merkle_auth.path_verification import (
    AuthenticationPath,
    MerkleTreeProcessor,
    TreePurpose,
    compute_merkle_root_ds,
)

class QueryIndex(NamedTuple):
    """Query index with binding to previous protocol steps"""
    index: int                    # Query position in domain
    layer_indices: List[int]      # Indices at each FRI layer
    merkle_paths: List[bytes]    # Authentication paths for each layer
    leaf_values: List[bytes]     # Leaf values being authenticated
    challenge_binding: bytes     # Fiat-Shamir binding to previous challenges
    fold_groups: Optional[List[List[bytes]]] = None  # f-ary child groups per layer (tree mode; group[j] folds to leaf[j+1])

class QueryBatch(NamedTuple):
    """Batch of query indices with collective soundness amplification"""
    queries: List[QueryIndex]    # Individual query indices
    soundness_parameter: int     # Number of queries (lambda parameter)
    domain_size: int            # Initial domain size
    folding_steps: int          # Number of FRI folding rounds

@dataclass
class QueryVerificationResult:
    """Result of query verification with detailed failure information"""
    is_valid: bool              # Overall verification result
    failed_indices: List[int]   # Indices of failed queries
    failure_reasons: List[str]  # Reasons for each failure
    soundness_achieved: float   # Actual soundness achieved

def generate_query_indices(
    domain_size: int,
    soundness_parameter: int,
    folding_steps: int,
    transcript_state: bytes
) -> QueryBatch:
    """
    Generate query indices with proper Fiat-Shamir binding
    
    Args:
        domain_size: Size of initial FRI domain
        soundness_parameter: Number of queries (lambda)
        folding_steps: Number of FRI folding rounds
        transcript_state: Current Fiat-Shamir transcript state
    
    Returns:
        QueryBatch with properly bound query indices
    """
    queries = []
    
    # Derive query indices from transcript state
    for i in range(soundness_parameter):
        # Bind query to transcript state to prevent adversarial selection
        query_seed = hashlib.sha256()
        query_seed.update(transcript_state)
        query_seed.update(b"query_index_derivation")
        query_seed.update(i.to_bytes(4, byteorder='big'))
        seed_bytes = query_seed.digest()
        
        # Generate index within domain bounds
        index = int.from_bytes(seed_bytes[:8], byteorder='big') % domain_size
        
        # Scaffold responses (Link-7 scope, provenance pinned 2026-12-09):
        # layer_indices above are genuinely seed-bound (FS domain reduction);
        # the path/leaf digests below are DETERMINISTIC STAND-INS derived
        # from the query index -- NOT commitments. Real Merkle openings are
        # authenticated by merkle_auth (Link 8) and enforced by
        # tests/test_kun_fri_query_binding.py + test_kun_fri_query_enforcement.py.
        # These stand-ins exist so amplification counting and index binding
        # are exercisable end-to-end without a live tree; wiring them to
        # verifier-side real walks landed 2026-12-09 (founder Option B ruling);
# prover-side tree mode landed same day (founder Option A ruling) via
# generate_bound_queries_with_trees / process_queries(layer_leaves=...).
# THIS stand-in path is now TEST-ONLY SCAFFOLDING: production callers
# must supply real layer data. Outstanding obligation: the batched/
# recursion lineage does not yet feed layer data into Link 7 (recorded
# in HANDOFF) — until then Link 7 stays a parallel scaffold, wired
# honestly but not production-active.
        layer_indices = [index // (2 ** j) for j in range(folding_steps)]
        merkle_paths = [hashlib.sha256(f"path_{i}_{j}".encode()).digest() 
                       for j in range(folding_steps)]
        leaf_values = [hashlib.sha256(f"leaf_{i}_{j}".encode()).digest() 
                      for j in range(folding_steps)]
        
        # Challenge binding ensures query consistency with protocol
        binding_hash = hashlib.sha256()
        binding_hash.update(transcript_state)
        binding_hash.update(b"query_binding")
        binding_hash.update(index.to_bytes(4, byteorder='big'))
        challenge_binding = binding_hash.digest()
        
        query_index = QueryIndex(
            index=index,
            layer_indices=layer_indices,
            merkle_paths=merkle_paths,
            leaf_values=leaf_values,
            challenge_binding=challenge_binding
        )
        queries.append(query_index)
    
    return QueryBatch(
        queries=queries,
        soundness_parameter=soundness_parameter,
        domain_size=domain_size,
        folding_steps=folding_steps
    )

def generate_bound_queries_with_trees(
    domain_size: int,
    soundness_parameter: int,
    folding_steps: int,
    transcript_state: bytes,
    layer_leaves: List[List[bytes]],
    fold_factor: int = 2,
    fold_fn=None,
) -> tuple:
    """Tree mode (founder Option A ruling, 2026-12-09; production
    activation 2026-12-09): REAL Merkle openings + f-ary group fold.

    Builds one domain-separated Merkle tree per layer (Link-8 machinery,
    8-A DS symmetry), publishes compute_merkle_root_ds roots, and fills
    each QueryIndex with REAL leaf values, REAL authentication paths,
    and the f-ary CHILD GROUPS whose fold must equal the next layer's
    leaf (pair/group-opening semantics — the honest strengthening of
    the single-leaf scaffold check).

    Contract:
    - fold_factor f >= 2; domain_size divisible by f**j for every layer j.
    - layer_leaves[j] must hold exactly domain_size // f**j leaves.
    - fold_fn(group: List[bytes], layer_idx: int) -> bytes: the caller's
      fold over byte-encoded groups (production adapters close over the
      real _fold + per-round alphas). When supplied, verify_query_consistency
      checks fold_fn(group_j, j) == leaf_{j+1} — production fold semantics.
      When None, the scaffold single-leaf check applies (test-only).
    - Returns (query_batch, ds_roots, auth_paths).

    Prover obligation (HANDOFF 2026-12-09): ACTIVATED — the batched
    lineage's val_levels feed layer_leaves via the _enc byte adapter
    (see tests/test_kun_link7_production_activation.py for the
    end-to-end real-proof wiring).
    """
    if fold_factor < 2:
        raise ValueError("fold_factor must be >= 2")
    if domain_size < fold_factor:
        raise ValueError("domain_size too small for fold_factor")
    for j in range(folding_steps):
        if domain_size % (fold_factor ** j):
            raise ValueError(
                "domain_size %d not divisible by %d**%d"
                % (domain_size, fold_factor, j))
    if len(layer_leaves) != folding_steps:
        raise ValueError(
            "need exactly folding_steps layers, got %d" % len(layer_leaves))

    proc = MerkleTreeProcessor(TreePurpose.FRI_LAYER)
    ds_roots = []
    for j, layer in enumerate(layer_leaves):
        expected = domain_size // (fold_factor ** j)
        if len(layer) != expected:
            raise ValueError(
                "layer %d must have %d leaves, got %d"
                % (j, expected, len(layer)))
        ds_roots.append(
            compute_merkle_root_ds(list(layer), TreePurpose.FRI_LAYER))

    queries = []
    auth_paths = []
    for i in range(soundness_parameter):
        # FS index derivation — identical to generate_query_indices (pinned)
        query_seed = hashlib.sha256()
        query_seed.update(transcript_state)
        query_seed.update(b"query_index_derivation")
        query_seed.update(i.to_bytes(4, byteorder='big'))
        seed_bytes = query_seed.digest()
        index = int.from_bytes(seed_bytes[:8], byteorder='big') % domain_size

        binding_hash = hashlib.sha256()
        binding_hash.update(transcript_state)
        binding_hash.update(b"query_binding")
        binding_hash.update(index.to_bytes(4, byteorder='big'))
        challenge_binding = binding_hash.digest()

        layer_indices = [index // (fold_factor ** j)
                         for j in range(folding_steps)]

        leaves = []
        path_material = []
        per_query_paths = []
        for j in range(folding_steps):
            idx_j = layer_indices[j]
            leaf = layer_leaves[j][idx_j]
            ap = proc.generate_authentication_path(
                idx_j, leaf, list(layer_leaves[j]), ds_roots[j])
            leaves.append(leaf)
            path_material.append(
                b"".join(s.hash_value for s in ap.siblings))
            per_query_paths.append(ap)

        # f-ary child groups: group[j] = the fold_factor children at
        # layer j parenting leaf_{j+1} (positions idx_{j+1}*f .. +f).
        fold_groups = []
        for j in range(folding_steps - 1):
            idx_next = layer_indices[j + 1]
            base = idx_next * fold_factor
            fold_groups.append(
                list(layer_leaves[j][base:base + fold_factor]))

        queries.append(QueryIndex(
            index=index,
            layer_indices=layer_indices,
            merkle_paths=path_material,
            leaf_values=leaves,
            challenge_binding=challenge_binding,
            fold_groups=fold_groups,
        ))
        auth_paths.append(per_query_paths)

    batch = QueryBatch(
        queries=queries,
        soundness_parameter=soundness_parameter,
        domain_size=domain_size,
        folding_steps=folding_steps,
    )
    return batch, ds_roots, auth_paths


def verify_query_consistency(
    query_batch: QueryBatch,
    merkle_roots: List[bytes],
    folding_challenges: List[bytes],
    transcript_state: Optional[bytes] = None,
    auth_paths: Optional[List[List[AuthenticationPath]]] = None,
    fold_fn=None,
) -> QueryVerificationResult:
    """Verify query consistency across FRI layers.

    Modes (Link-7<->8 honesty upgrade 2026-12-09; production activation
    2026-12-09):

    - REAL MODE (auth_paths supplied): every (query, layer) path is
      verified with merkle_auth's full sibling-walk, the walked leaf
      must equal the query's claimed leaf, and the path's root must
      equal the published layer root.

    - GROUP-FOLD MODE (fold_fn supplied + queries carry fold_groups):
      the folding check upgrades from the single-leaf scaffold fold to
      the f-ary group semantics — fold_fn(group_j, j) must equal
      leaf_{j+1}. This is the production fold shape (real FRI folds
      groups of children, not single leaves). folding_challenges are
      unused in this path (the fold_fn closure carries the per-round
      challenges); they remain for the legacy path.

    - LEGACY MODE (neither supplied): single-digest binding check +
      scaffold single-leaf fold — retained for pinned callers,
      documented as scaffold semantics.

    Challenge binding: when transcript_state is supplied the binding is
    RECOMPUTED per the generation derivation; otherwise the legacy
    length sanity check applies.
    """
    failed_indices = []
    failure_reasons = []
    valid_count = 0

    for idx, query in enumerate(query_batch.queries):
        try:
            merkle_ok = True

            if (auth_paths is not None
                    and idx < len(auth_paths)
                    and auth_paths[idx] is not None):
                paths_for_query = auth_paths[idx]
                if len(paths_for_query) != len(merkle_roots):
                    merkle_ok = False
                    failed_indices.append(idx)
                    failure_reasons.append(
                        "auth path set incomplete: %d paths for %d layers"
                        % (len(paths_for_query), len(merkle_roots))
                    )
                else:
                    for layer_idx, ap in enumerate(paths_for_query):
                        processor = MerkleTreeProcessor(ap.purpose)
                        res = processor.verify_authentication_path(ap)
                        if not res.is_valid:
                            merkle_ok = False
                            failed_indices.append(idx)
                            failure_reasons.append(
                                "Layer %d real Merkle walk failed: %s"
                                % (layer_idx, res.failure_reason)
                            )
                            break
                        if ap.leaf_value != query.leaf_values[layer_idx]:
                            merkle_ok = False
                            failed_indices.append(idx)
                            failure_reasons.append(
                                "Layer %d walked leaf != claimed query leaf"
                                % layer_idx
                            )
                            break
                        if ap.root_commitment != merkle_roots[layer_idx]:
                            merkle_ok = False
                            failed_indices.append(idx)
                            failure_reasons.append(
                                "Layer %d path root != published layer root"
                                % layer_idx
                            )
                            break
            else:
                # Legacy single-digest binding check (documented stand-in
                # scheme; NOT a Merkle tree walk -- see docstring).
                for layer_idx, (path, root) in enumerate(
                        zip(query.merkle_paths, merkle_roots)):
                    computed_root = hashlib.sha256(
                        path + query.leaf_values[layer_idx]
                    ).digest()
                    if computed_root != root:
                        merkle_ok = False
                        failed_indices.append(idx)
                        failure_reasons.append(
                            "Layer %d Merkle verification failed" % layer_idx
                        )
                        break

            if not merkle_ok:
                continue

            fold_ok = True
            if fold_fn is not None and query.fold_groups is not None:
                # GROUP-FOLD MODE: production f-ary semantics.
                for fold_idx, group in enumerate(query.fold_groups):
                    expected = fold_fn(group, fold_idx)
                    if expected != query.leaf_values[fold_idx + 1]:
                        fold_ok = False
                        failed_indices.append(idx)
                        failure_reasons.append(
                            "Group fold failed at layer %d (f-ary)" % fold_idx
                        )
                        break
            else:
                # LEGACY single-leaf scaffold fold.
                for fold_idx in range(len(folding_challenges) - 1):
                    expected_next = _compute_folded_value(
                        query.leaf_values[fold_idx],
                        folding_challenges[fold_idx]
                    )
                    if expected_next != query.leaf_values[fold_idx + 1]:
                        fold_ok = False
                        failed_indices.append(idx)
                        failure_reasons.append(
                            "Folding consistency failed at layer %d" % fold_idx
                        )
                        break
            if not fold_ok:
                continue

            if _verify_challenge_binding(
                    query.challenge_binding, query.index, transcript_state):
                valid_count += 1
            else:
                failed_indices.append(idx)
                failure_reasons.append("Challenge binding verification failed")

        except Exception as e:
            failed_indices.append(idx)
            failure_reasons.append("Exception during verification: %s" % str(e))

    total_queries = len(query_batch.queries)
    soundness_achieved = valid_count / total_queries if total_queries > 0 else 0.0
    is_valid = len(failed_indices) == 0 and valid_count >= query_batch.soundness_parameter * 0.8

    return QueryVerificationResult(
        is_valid=is_valid,
        failed_indices=failed_indices,
        failure_reasons=failure_reasons,
        soundness_achieved=soundness_achieved
    )


def _compute_folded_value(value: bytes, challenge: bytes) -> bytes:
    """Compute folded value based on FRI folding formula"""
    # Simplified folding computation - real implementation would be more complex
    folder = hashlib.sha256()
    folder.update(value)
    folder.update(challenge)
    folder.update(b"fold_operation")
    return folder.digest()

def _verify_challenge_binding(
    binding: bytes,
    index: int,
    transcript_state: Optional[bytes] = None,
) -> bool:
    """Verify challenge binding integrity.

    REAL MODE (transcript_state given): recompute the Fiat-Shamir binding
    exactly as generate_query_indices derives it --
    sha256(transcript_state || b"query_binding" || index_le32) -- and
    require byte equality. Tampered or replayed bindings fail.

    LEGACY MODE (transcript_state None): length sanity only (32-byte
    digest). Retained for pinned callers predating the Link-7<->8 honesty
    upgrade; superseded wherever transcript_state is available."""
    if transcript_state is None:
        return len(binding) == 32  # legacy sanity check (documented)
    recompute = hashlib.sha256()
    recompute.update(transcript_state)
    recompute.update(b"query_binding")
    recompute.update(index.to_bytes(4, byteorder="big"))
    return recompute.digest() == binding


# Factory function for creating query processors
def create_fri_query_processor(
    domain_size: int,
    soundness_parameter: int,
    folding_steps: int
) -> 'FRIQueryProcessor':
    """
    Factory function for creating FRI query processors
    
    Args:
        domain_size: Size of initial FRI domain
        soundness_parameter: Number of queries for soundness amplification
        folding_steps: Number of FRI folding rounds
    
    Returns:
        Configured FRIQueryProcessor instance
    """
    return FRIQueryProcessor(
        domain_size=domain_size,
        soundness_parameter=soundness_parameter,
        folding_steps=folding_steps
    )

class FRIQueryProcessor:
    """Main FRI Query Processor for binding and verification"""
    
    def __init__(
        self,
        domain_size: int,
        soundness_parameter: int,
        folding_steps: int
    ):
        self.domain_size = domain_size
        self.soundness_parameter = soundness_parameter
        self.folding_steps = folding_steps
        self.min_soundness_threshold = 0.8  # Require 80% success rate
    
    def process_queries(
        self,
        transcript_state: bytes,
        merkle_roots: List[bytes],
        folding_challenges: List[bytes],
        layer_leaves: Optional[List[List[bytes]]] = None,
        fold_factor: int = 2,
        fold_fn=None,
    ) -> QueryVerificationResult:
        """
        Process FRI queries with full binding and verification.

        Tree mode (Option A; production activation): pass layer_leaves
        (+ optionally fold_factor/fold_fn) to run REAL Merkle openings
        and the f-ary group-fold check against freshly built DS trees;
        the caller's published merkle_roots must equal the computed DS
        roots or the result is rejected with a named reason. Legacy
        stand-in mode (layer_leaves omitted) is test-only scaffolding.

        Returns:
            QueryVerificationResult with complete validation results
        """
        if layer_leaves is not None:
            # Tree mode: real openings + production group fold.
            query_batch, ds_roots, auth_paths = (
                generate_bound_queries_with_trees(
                    domain_size=self.domain_size,
                    soundness_parameter=self.soundness_parameter,
                    folding_steps=self.folding_steps,
                    transcript_state=transcript_state,
                    layer_leaves=layer_leaves,
                    fold_factor=fold_factor,
                    fold_fn=fold_fn,
                )
            )
            if list(merkle_roots) != list(ds_roots):
                return QueryVerificationResult(
                    is_valid=False,
                    failed_indices=[],
                    failure_reasons=[
                        "published roots != DS roots of supplied layers"
                    ],
                    soundness_achieved=0.0,
                )
            return verify_query_consistency(
                query_batch=query_batch,
                merkle_roots=ds_roots,
                folding_challenges=folding_challenges,
                transcript_state=transcript_state,
                auth_paths=auth_paths,
                fold_fn=fold_fn,
            )

        # Legacy stand-in mode (test-only scaffolding; see provenance
        # comment in generate_query_indices).
        query_batch = generate_query_indices(
            domain_size=self.domain_size,
            soundness_parameter=self.soundness_parameter,
            folding_steps=self.folding_steps,
            transcript_state=transcript_state
        )

        # Verify query consistency
        result = verify_query_consistency(
            query_batch=query_batch,
            merkle_roots=merkle_roots,
            folding_challenges=folding_challenges
        )
        return result

def get_fri_query_properties() -> dict:
    """Get FRI query processor properties and security parameters"""
    return {
        "security_model": "computational",
        "soundness_amplification": "multiple independent queries",
        "binding_mechanism": "Fiat-Shamir transcript",
        "verification_type": "Merkle authentication paths",
        "min_soundness_threshold": 0.8,
        "zero_knowledge": False,  # FRI queries are not zero-knowledge
        "query_binding": "challenge_derived_indices"
    }
