"""
Link 5: Verifier path manifest processor
Consumes δ-density aggregation from Link 4 and generates 
verifier path hops with provenance tracking.
"""

from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict
from enum import Enum
import time
import hashlib

class HopType(Enum):
    """Types of verification hops in the path"""
    DENSITY_AGGREGATION = "density_aggregation"
    PROXIMITY_CHECK = "proximity_check"
    COMMITMENT_BINDING = "commitment_binding"
    FRI_QUERY = "fri_query"
    STATEMENT_BINDING = "statement_binding"

@dataclass
class VerifierHop:
    """Represents a single hop in the verification path"""
    hop_id: str
    hop_type: HopType
    source_module: str
    target_module: str
    provenance_hash: str
    timestamp: float
    security_bound: float
    metadata: Dict[str, Any]

class VerifierPathManifest:
    """Generates and manages verifier path manifests with provenance tracking"""
    
    def __init__(self, security_threshold: float = 0.1):
        self.security_threshold = security_threshold
        self.hops: List[VerifierHop] = []
        self.manifest_id = self._generate_manifest_id()
        
    def _generate_manifest_id(self) -> str:
        """Generate unique manifest identifier"""
        timestamp = str(time.time()).encode()
        return hashlib.sha256(timestamp).hexdigest()[:16]
    
    def _compute_provenance_hash(self, data: Dict[str, Any]) -> str:
        """Compute provenance hash for data integrity"""
        serialized = str(sorted(data.items())).encode()
        return hashlib.sha256(serialized).hexdigest()[:32]
    
    def add_hop_from_link4(self, link4_output: Dict[str, Any]) -> VerifierHop:
        """
        Add verification hop based on Link 4 δ-density aggregation
        """
        # Validate Link 4 output structure
        if "density_aggregation" not in link4_output:
            raise ValueError("Invalid Link 4 output: missing density_aggregation")
        
        density_data = link4_output["density_aggregation"]
        
        # Create hop data with provenance
        hop_data = {
            "hop_type": "density_aggregation",
            "source": "link4_density_processor",
            "target": "verifier_path_manifest",
            "density_stats": density_data,
            "security_threshold": self.security_threshold,
            "review_compliance": link4_output.get("review_compliance", "unknown")
        }
        
        provenance_hash = self._compute_provenance_hash(hop_data)
        
        hop = VerifierHop(
            hop_id=f"hop_{len(self.hops)}",
            hop_type=HopType.DENSITY_AGGREGATION,
            source_module="link4_density_processor",
            target_module="verifier_path_manifest",
            provenance_hash=provenance_hash,
            timestamp=time.time(),
            security_bound=self.security_threshold,
            metadata=hop_data
        )
        
        self.hops.append(hop)
        return hop
    
    def add_proximity_check_hop(self, proximity_data: Dict[str, Any]) -> VerifierHop:
        """Add proximity check verification hop"""
        hop_data = {
            "hop_type": "proximity_check",
            "source": "link3_proximity_linkage",
            "target": "verifier_path_manifest",
            "proximity_metrics": proximity_data
        }
        
        provenance_hash = self._compute_provenance_hash(hop_data)
        
        hop = VerifierHop(
            hop_id=f"hop_{len(self.hops)}",
            hop_type=HopType.PROXIMITY_CHECK,
            source_module="link3_proximity_linkage",
            target_module="verifier_path_manifest",
            provenance_hash=provenance_hash,
            timestamp=time.time(),
            security_bound=self.security_threshold,
            metadata=hop_data
        )
        
        self.hops.append(hop)
        return hop
    
    def generate_manifest(self) -> Dict[str, Any]:
        """
        Generate complete verifier path manifest for downstream consumption
        """
        if not self.hops:
            return {
                "manifest_id": self.manifest_id,
                "status": "EMPTY",
                "hops": [],
                "summary": {
                    "total_hops": 0,
                    "security_bound": self.security_threshold,
                    "generated_at": time.time()
                }
            }
        
        # Convert hops to serializable format
        serializable_hops = []
        for hop in self.hops:
            hop_dict = asdict(hop)
            hop_dict["hop_type"] = hop.hop_type.value
            serializable_hops.append(hop_dict)
        
        # Generate summary statistics
        hop_types = [hop.hop_type.value for hop in self.hops]
        type_counts = {}
        for hop_type in hop_types:
            type_counts[hop_type] = type_counts.get(hop_type, 0) + 1
        
        return {
            "manifest_id": self.manifest_id,
            "status": "READY",
            "hops": serializable_hops,
            "summary": {
                "total_hops": len(self.hops),
                "hop_type_distribution": type_counts,
                "security_bound": self.security_threshold,
                "first_hop_timestamp": min(hop.timestamp for hop in self.hops),
                "last_hop_timestamp": max(hop.timestamp for hop in self.hops),
                "generated_at": time.time()
            }
        }
    
    def validate_provenance_chain(self) -> Dict[str, Any]:
        """
        Validate the provenance chain integrity of all hops
        """
        if not self.hops:
            return {
                "validation_status": "EMPTY_CHAIN",
                "issues": [],
                "verified_hops": 0
            }
        
        issues = []
        verified_count = 0
        
        for i, hop in enumerate(self.hops):
            # Recompute hash to verify integrity
            recomputed_hash = self._compute_provenance_hash(hop.metadata)
            if recomputed_hash != hop.provenance_hash:
                issues.append(f"Hop {i} ({hop.hop_id}) provenance hash mismatch")
            else:
                verified_count += 1
        
        status = "VALID" if not issues else "ISSUES_FOUND"
        
        return {
            "validation_status": status,
            "issues": issues,
            "verified_hops": verified_count,
            "total_hops": len(self.hops)
        }

def process_link4_handoff(link4_output: Dict[str, Any]) -> Dict[str, Any]:
    """
    Factory function to process Link 4 handoff and generate initial manifest
    """
    manifest = VerifierPathManifest()
    
    # Add density aggregation hop from Link 4
    hop = manifest.add_hop_from_link4(link4_output)
    
    # Generate complete manifest
    result = manifest.generate_manifest()
    result["initial_hop_added"] = asdict(hop)
    result["initial_hop_added"]["hop_type"] = hop.hop_type.value
    
    return result
