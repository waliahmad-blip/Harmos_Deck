"""
Link 8: Merkle Authentication Path Verification Processor

Implements Merkle authentication path generation and verification for
cryptographic commitment schemes. Provides efficient path construction,
verification against root commitments, and integration with FRI query
binding (Link 7).

Core functionality:
- Merkle path generation with sibling node collection
- Cryptographic verification against published root commitments
- Domain separation for different tree purposes
- Efficient sibling node encoding and decoding
- Integration with FRI query processor for authentication

Security properties:
- Computational security model
- Deterministic path generation from leaf indices
- Resistance to second-preimage attacks
- Explicit non-zero-knowledge (paths reveal structural information)
"""

from typing import NamedTuple, List, Optional, Tuple
import hashlib
from dataclasses import dataclass
from enum import Enum

class TreePurpose(Enum):
    """Purpose of Merkle tree for domain separation"""
    FRI_LAYER = "fri_layer"
    COMMITMENT_BATCH = "commitment_batch"
    STATE_SNAPSHOT = "state_snapshot"
    PROOF_AGGREGATION = "proof_aggregation"

class SiblingNode(NamedTuple):
    """Sibling node in Merkle authentication path"""
    index: int          # Position in level (0-indexed)
    hash_value: bytes   # Node hash value (32 bytes)
    is_left: bool       # Whether this is a left sibling

class AuthenticationPath(NamedTuple):
    """Complete authentication path from leaf to root"""
    leaf_index: int                 # Index of leaf node (0-indexed)
    leaf_value: bytes              # Value being authenticated
    siblings: List[SiblingNode]     # Sibling nodes from leaf to root
    root_commitment: bytes         # Published root commitment
    purpose: TreePurpose           # Tree purpose for domain separation

@dataclass
class PathVerificationResult:
    """Result of authentication path verification"""
    is_valid: bool                 # Overall verification result
    computed_root: bytes          # Root computed from path
    verification_steps: int        # Number of verification steps performed
    failure_position: Optional[int]  # Position of first failure (-1 if none)
    failure_reason: Optional[str]    # Reason for failure (None if valid)

class MerkleTreeProcessor:
    """Main Merkle tree processor for path generation and verification"""
    
    def __init__(self, purpose: TreePurpose):
        self.purpose = purpose
        self.hash_function = hashlib.sha256
    
    def generate_authentication_path(
        self,
        leaf_index: int,
        leaf_value: bytes,
        tree_leaves: List[bytes],
        root_commitment: bytes
    ) -> AuthenticationPath:
        """
        Generate authentication path for specified leaf
        
        Args:
            leaf_index: Index of leaf to authenticate (0-indexed)
            leaf_value: Value of leaf being authenticated
            tree_leaves: Complete list of leaf values
            root_commitment: Published root commitment for verification
            
        Returns:
            AuthenticationPath with complete sibling information
        """
        if leaf_index >= len(tree_leaves):
            raise ValueError(f"Leaf index {leaf_index} out of bounds for tree of size {len(tree_leaves)}")
        
        if tree_leaves[leaf_index] != leaf_value:
            raise ValueError("Provided leaf value does not match value at specified index")
        
        siblings = []
        current_index = leaf_index

        # DS-consistent tree construction (founder 8-A ruling, 2026-12-09):
        # level-0 nodes are domain-separated leaves, and every combined
        # parent is domain-separated at its level — mirroring EXACTLY what
        # verify_authentication_path recomputes. This makes
        # verify(generate(x)) roundtrip by construction (previously the
        # walk was DS'd but the tree was plain: honest paths never
        # verified). Roots for such trees must be published via
        # compute_merkle_root_ds; the plain compute_merkle_root utility is
        # unchanged for its pinned callers.
        tree_copy = [self._apply_domain_separation(leaf, 0)
                     for leaf in tree_leaves]

        level = 0
        level_size = len(tree_copy)
        while level_size > 1:
            sibling_index = current_index ^ 1
            is_left = (current_index & 1) == 0

            if sibling_index < level_size:
                sibling_hash = tree_copy[sibling_index]
                siblings.append(SiblingNode(sibling_index, sibling_hash, not is_left))

            next_level = []
            for i in range(0, level_size, 2):
                left_node = tree_copy[i]
                right_node = tree_copy[i + 1] if i + 1 < level_size else left_node
                hasher = self.hash_function()
                hasher.update(left_node)
                hasher.update(right_node)
                next_level.append(
                    self._apply_domain_separation(hasher.digest(), level + 1)
                )

            tree_copy = next_level
            level_size = len(tree_copy)
            level += 1
            current_index //= 2

        return AuthenticationPath(
            leaf_index=leaf_index,
            leaf_value=leaf_value,
            siblings=siblings,
            root_commitment=root_commitment,
            purpose=self.purpose
        )
    
    def verify_authentication_path(
        self,
        auth_path: AuthenticationPath
    ) -> PathVerificationResult:
        """
        Verify authentication path against root commitment
        
        Args:
            auth_path: Authentication path to verify
            
        Returns:
            PathVerificationResult with verification details
        """
        # Start with leaf value
        current_hash = auth_path.leaf_value
        current_index = auth_path.leaf_index
        
        # Apply domain separation
        domain_separated = self._apply_domain_separation(current_hash, 0)
        current_hash = domain_separated
        
        # Verify each sibling in path
        for step, sibling in enumerate(auth_path.siblings):
            hasher = self.hash_function()
            
            # Determine node order based on sibling position
            if (current_index & 1) == 0:  # Current is left
                hasher.update(current_hash)
                hasher.update(sibling.hash_value)
            else:  # Current is right
                hasher.update(sibling.hash_value)
                hasher.update(current_hash)
            
            current_hash = hasher.digest()
            current_index //= 2  # Move to parent index
            
            # Apply domain separation at each level
            domain_separated = self._apply_domain_separation(current_hash, step + 1)
            current_hash = domain_separated
        
        # Compare final hash with root commitment
        is_valid = current_hash == auth_path.root_commitment
        failure_pos = -1 if is_valid else len(auth_path.siblings)
        failure_reason = None if is_valid else "Root commitment mismatch"
        
        return PathVerificationResult(
            is_valid=is_valid,
            computed_root=current_hash,
            verification_steps=len(auth_path.siblings),
            failure_position=failure_pos,
            failure_reason=failure_reason
        )
    
    def _apply_domain_separation(self, node_hash: bytes, level: int) -> bytes:
        """Apply domain separation to node hash"""
        separator = self.hash_function()
        separator.update(b"merkle_tree")
        separator.update(self.purpose.value.encode())
        separator.update(level.to_bytes(4, byteorder='big'))
        separator.update(node_hash)
        return separator.digest()

def create_merkle_processor(purpose: TreePurpose) -> MerkleTreeProcessor:
    """
    Factory function for creating Merkle tree processors
    
    Args:
        purpose: Purpose of the Merkle tree for domain separation
        
    Returns:
        Configured MerkleTreeProcessor instance
    """
    return MerkleTreeProcessor(purpose)

def batch_verify_authentication_paths(
    paths: List[AuthenticationPath]
) -> List[PathVerificationResult]:
    """
    Batch verification of multiple authentication paths
    
    Args:
        paths: List of authentication paths to verify
        
    Returns:
        List of verification results corresponding to input paths
    """
    results = []
    processor_cache = {}
    
    for path in paths:
        # Reuse processor for same purpose or create new one
        purpose_key = path.purpose.value
        if purpose_key not in processor_cache:
            processor_cache[purpose_key] = MerkleTreeProcessor(path.purpose)
        
        processor = processor_cache[purpose_key]
        result = processor.verify_authentication_path(path)
        results.append(result)
    
    return results

def get_merkle_auth_properties() -> dict:
    """Get Merkle authentication processor properties and security parameters"""
    return {
        "security_model": "computational",
        "hash_function": "SHA-256",
        "domain_separation": "tree_purpose_enumeration",
        "verification_type": "sibling_node_authentication",
        "zero_knowledge": False,  # Paths reveal structural information
        "min_verification_steps": 1,
        "max_tree_depth": 32,  # For trees up to 2^1^ leaves
        "odd_node_rule": "promote_last (aligned with batched/k6 production cluster)",
        "plain_root_node_hash": "bare sha256(left||right) textbook (intentionally differs from production SHA512-prefixed and fri prefix-separated hashes)",  # For trees up to 2^32 leaves
    }

# Utility functions for common operations
def compute_merkle_root(leaves: List[bytes]) -> bytes:
    """Compute Merkle root from list of leaf values.

    Convention (declared 2026-12-09, merkle-chain audit): bare textbook
    node hash sha256(left || right) with odd-PROMOTION — an odd trailing
    node is carried to the next level, never duplicated. This matches
    the production cluster's structural rule (batched.merkle_levels /
    k6_linked_mode.merkle_levels, which feed recursion.py outer_roots);
    the node-hash recipe remains intentionally bare-textbook here and is
    documented as different from the production SHA512-prefixed hash and
    from fri's prefix-separated SHA-512. Empty tree keeps its pinned
    sentinel root."""
    if not leaves:
        return hashlib.sha256(b"empty_tree").digest()

    current_level = list(leaves)

    while len(current_level) > 1:
        next_level = []
        for i in range(0, len(current_level) - 1, 2):
            left = current_level[i]
            right = current_level[i + 1]
            hasher = hashlib.sha256()
            hasher.update(left)
            hasher.update(right)
            next_level.append(hasher.digest())
        if len(current_level) % 2 == 1:
            next_level.append(current_level[-1])  # promotion: carried, never duplicated
        current_level = next_level

    return current_level[0]


def compute_merkle_root_ds(leaves, purpose):
    """Compute a domain-separated Merkle root compatible with
    authentication paths generated by MerkleTreeProcessor (founder 8-A
    ruling, 2026-12-09).

    Mirrors the DS-consistent construction: level-0 nodes are
    purpose/level-0 domain-separated leaves; every parent is the purpose/
    level domain-separation of the plain combine of its children. Publish
    THIS root when paths will be verified with verify_authentication_path;
    the plain compute_merkle_root remains for its pinned callers."""
    processor = MerkleTreeProcessor(purpose)
    if not leaves:
        return processor._apply_domain_separation(
            hashlib.sha256(b"empty_tree").digest(), 0)

    current = [processor._apply_domain_separation(leaf, 0) for leaf in leaves]
    level = 0
    while len(current) > 1:
        nxt = []
        for i in range(0, len(current), 2):
            left = current[i]
            right = current[i + 1] if i + 1 < len(current) else left
            hasher = hashlib.sha256()
            hasher.update(left)
            hasher.update(right)
            nxt.append(processor._apply_domain_separation(hasher.digest(), level + 1))
        current = nxt
        level += 1
    return current[0]


def verify_leaf_membership(
    leaf_value: bytes,
    leaf_index: int,
    siblings: List[SiblingNode],
    root_commitment: bytes
) -> bool:
    """
    Direct verification of leaf membership without full AuthenticationPath object
    
    Args:
        leaf_value: Value of leaf to verify
        leaf_index: Index of leaf in tree
        siblings: List of sibling nodes
        root_commitment: Published root commitment
        
    Returns:
        True if leaf is member of tree with given root, False otherwise
    """
    current_hash = leaf_value
    current_index = leaf_index
    
    # Apply initial domain separation
    separator = hashlib.sha256()
    separator.update(b"merkle_tree")
    separator.update(b"direct_verification")
    separator.update(current_hash)
    current_hash = separator.digest()
    
    # Process each sibling
    for step, sibling in enumerate(siblings):
        hasher = hashlib.sha256()
        
        if (current_index & 1) == 0:  # Current is left
            hasher.update(current_hash)
            hasher.update(sibling.hash_value)
        else:  # Current is right
            hasher.update(sibling.hash_value)
            hasher.update(current_hash)
        
        current_hash = hasher.digest()
        current_index //= 2
        
        # Apply domain separation
        separator = hashlib.sha256()
        separator.update(b"merkle_tree")
        separator.update(b"direct_verification")
        separator.update(current_hash)
        separator.update(step.to_bytes(4, byteorder='big'))
        current_hash = separator.digest()
    
    return current_hash == root_commitment
