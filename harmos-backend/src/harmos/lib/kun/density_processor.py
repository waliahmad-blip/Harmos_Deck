"""
Link 4: Density handoff processor (Review-7 δ-scope enforcement)
Consumes δ-density statements from proximity linkage and aggregates
chain-accepted measurements only.
"""

from typing import Dict, Any, List, Union
from dataclasses import dataclass
import math

@dataclass
class DensityHandoff:
    """Structure representing a δ-density handoff statement"""
    domain_size: int
    batch_size: int
    delta_scope: str  # Must be "chain-accepted only" per Review-7
    theorem_mapping: str
    curve_degree: str
    l_parameter: int
    timestamp: float = 0.0  # Optional metadata

class DensityAggregator:
    """Processes δ-density handoff statements with Review-7 compliance"""
    
    def __init__(self, security_threshold: float = 0.1):
        self.security_threshold = security_threshold
        self.accepted_densities: List[DensityHandoff] = []
        self.rejected_densities: List[DensityHandoff] = []
        
    def process_handoff(self, handoff: DensityHandoff) -> Dict[str, Any]:
        """
        Process δ-density handoff per Review-7 guidance:
        Only chain-accepted measurements are aggregated
        """
        # Verify δ-scope compliance (Review-7)
        if handoff.delta_scope != "chain-accepted only":
            self.rejected_densities.append(handoff)
            return {
                "status": "REJECTED",
                "reason": "δ-scope violation - not chain-accepted only",
                "handoff": handoff
            }
        
        # Validate theorem mapping
        if "BCI+20 Thm 1.5" not in handoff.theorem_mapping:
            self.rejected_densities.append(handoff)
            return {
                "status": "REJECTED",
                "reason": "Invalid theorem mapping",
                "handoff": handoff
            }
        
        # Validate curve form
        if handoff.curve_degree != "T-1":
            self.rejected_densities.append(handoff)
            return {
                "status": "REJECTED",
                "reason": "Invalid curve degree form",
                "handoff": handoff
            }
        
        # Validate l-parameter
        if handoff.l_parameter != handoff.domain_size - 1:
            self.rejected_densities.append(handoff)
            return {
                "status": "REJECTED",
                "reason": "l-parameter mismatch",
                "handoff": handoff
            }
        
        # Accept valid handoff
        self.accepted_densities.append(handoff)
        return {
            "status": "ACCEPTED",
            "reason": "Valid δ-density handoff per Review-7",
            "handoff": handoff
        }
    
    def aggregate_density_measurements(self) -> Dict[str, Union[float, int]]:
        """
        Aggregate accepted δ-density measurements into statistical summary
        Returns security-weighted density metrics
        """
        if not self.accepted_densities:
            return {
                "total_accepted": 0,
                "total_rejected": len(self.rejected_densities),
                "average_domain_size": 0.0,
                "min_security_bound": float('inf'),
                "max_security_bound": 0.0,
                "weighted_density_estimate": 0.0
            }
        
        domain_sizes = [dh.domain_size for dh in self.accepted_densities]
        batch_sizes = [dh.batch_size for dh in self.accepted_densities]
        
        # Calculate weighted density estimate (security-aware)
        total_weighted = sum(
            batch_size * (1.0 - self.security_threshold) 
            for batch_size in batch_sizes
        )
        
        avg_domain_size = sum(domain_sizes) / len(domain_sizes)
        
        return {
            "total_accepted": len(self.accepted_densities),
            "total_rejected": len(self.rejected_densities),
            "average_domain_size": avg_domain_size,
            "min_security_bound": self.security_threshold,
            "max_security_bound": self.security_threshold,  # Fixed per Review-7
            "weighted_density_estimate": total_weighted,
            "acceptance_rate": len(self.accepted_densities) / 
                              (len(self.accepted_densities) + len(self.rejected_densities))
        }
    
    def generate_link5_handoff(self) -> Dict[str, Any]:
        """
        Generate handoff statement for Link 5 with aggregated δ-density
        """
        stats = self.aggregate_density_measurements()
        
        return {
            "link_version": "KUN-LINK4",
            "density_aggregation": stats,
            "review_compliance": "Review-7 δ-scope enforced",
            "theorem_reference": "BCI+20 Thm 1.5 applied",
            "next_link_ready": True,
            "timestamp": math.floor(math.time()) if hasattr(math, 'time') else 0
        }

def create_handoff_statement(
    domain_size: int, 
    batch_size: int,
    theorem_mapping: str = "BCI+20 Thm 1.5 applied",
    curve_degree: str = "T-1"
) -> DensityHandoff:
    """Factory function for creating valid δ-density handoff statements"""
    return DensityHandoff(
        domain_size=domain_size,
        batch_size=batch_size,
        delta_scope="chain-accepted only",  # Review-7 compliance
        theorem_mapping=theorem_mapping,
        curve_degree=curve_degree,
        l_parameter=domain_size - 1
    )
