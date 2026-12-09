"""
Wide-Digest Merkle Tree Implementation
Enhanced Merkle trees with 1024-bit digests for maximum quantum security
Following advisor guidance on commitment width screens
"""

from typing import List, Union, ByteString
import hashlib

class WideDigestMerkleTree:
    """Merkle tree with 1024-bit wide digests for maximum security"""
    
    def __init__(self, data_leaves: List[ByteString]):
        self.data_leaves = data_leaves
        self.digest_width = 128  # 1024 bits = 128 bytes
        self.tree_layers = []
        self.root = None
        self.security_level = "maximum_post_quantum"
        
    def _wide_hash(self, data: ByteString) -> bytes:
        """Create 1024-bit wide digest"""
        # Combine SHA-512 and BLAKE2b to get 1024 bits
        sha_part = hashlib.sha512(data).digest()
        blake_part = hashlib.blake2b(data, digest_size=64).digest()
        return sha_part + blake_part  # 128 bytes = 1024 bits
    
    def build_tree(self) -> bytes:
        """Build the wide-digest Merkle tree"""
        if not self.data_leaves:
            raise ValueError("No data leaves provided")
            
        # Start with leaf hashes
        current_layer = [self._wide_hash(leaf) for leaf in self.data_leaves]
        self.tree_layers.append(current_layer.copy())
        
        # Build tree layers
        while len(current_layer) > 1:
            next_layer = []
            # Process pairs
            for i in range(0, len(current_layer), 2):
                left = current_layer[i]
                right = current_layer[i+1] if i+1 < len(current_layer) else current_layer[i]
                # Hash pair to create parent node
                combined = left + right
                parent_hash = self._wide_hash(combined)
                next_layer.append(parent_hash)
                
            current_layer = next_layer
            self.tree_layers.append(current_layer.copy())
            
        self.root = current_layer[0] if current_layer else None
        return self.root
    
    def generate_proof(self, leaf_index: int) -> dict:
        """Generate authentication path for a leaf"""
        if not self.tree_layers:
            self.build_tree()
            
        if leaf_index >= len(self.data_leaves):
            raise IndexError("Leaf index out of range")
            
        # Generate authentication path
        proof_path = []
        current_index = leaf_index
        
        for layer in self.tree_layers[:-1]:  # Exclude root layer
            # Find sibling
            sibling_index = current_index ^ 1  # XOR to get sibling
            if sibling_index < len(layer):
                proof_path.append({
                    "index": sibling_index,
                    "hash": layer[sibling_index]
                })
            # Move to parent index
            current_index //= 2
            
        return {
            "leaf_index": leaf_index,
            "leaf_data": self.data_leaves[leaf_index],
            "authentication_path": proof_path,
            "root": self.root,
            "security_level": self.security_level
        }
    
    def verify_proof(self, proof: dict) -> bool:
        """Verify authentication path"""
        leaf_hash = self._wide_hash(proof["leaf_data"])
        current_hash = leaf_hash
        current_index = proof["leaf_index"]
        
        # Reconstruct root using authentication path
        for sibling_info in proof["authentication_path"]:
            if current_index % 2 == 0:
                # Current is left, sibling is right
                combined = current_hash + sibling_info["hash"]
            else:
                # Current is right, sibling is left
                combined = sibling_info["hash"] + current_hash
                
            current_hash = self._wide_hash(combined)
            current_index //= 2
            
        # Check if reconstructed root matches tree root
        return current_hash == proof["root"]

# Factory function
def create_wide_merkle_tree(data_leaves: List[ByteString]) -> WideDigestMerkleTree:
    """Create and build a wide-digest Merkle tree"""
    tree = WideDigestMerkleTree(data_leaves)
    tree.build_tree()
    return tree
