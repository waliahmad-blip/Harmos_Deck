"""
KUN Soundness Optimizer
Production-grade implementation for maximum soundness optimization
"""

import math
from typing import Dict, List
import datetime

class SoundnessOptimizer:
    """Optimize KUN parameters for maximum achievable soundness"""
    
    def __init__(self):
        self.base_field_bits = 31  # KoalaBear
        self.recommended_extension_degree = 11  # Advisor recommendation
        self.security_targets = [150, 200, 300, 384, 512]
        
    def calculate_required_extension_degree(self, target_bits: int, degree_bound: int = 16) -> int:
        """
        Calculate minimum extension degree using advisor's formula
        k >= (s + log2(d))/log2(p)
        """
        log_d = math.log2(degree_bound)
        log_p = self.base_field_bits
        min_extension_degree = math.ceil((target_bits + log_d) / log_p)
        return min_extension_degree
    
    def calculate_effective_soundness(self, extension_degree: int, allocation_margin: int = 32) -> float:
        """Calculate effective soundness with margins"""
        challenge_space_bits = extension_degree * self.base_field_bits
        effective_bits = challenge_space_bits - allocation_margin
        return effective_bits
    
    def optimize_for_target(self, target_bits: int) -> Dict:
        """Optimize parameters for specific target"""
        # Try different degree bounds
        degree_bounds = [8, 16, 32, 64, 128]
        results = []
        
        for degree_bound in degree_bounds:
            extension_degree = self.calculate_required_extension_degree(target_bits, degree_bound)
            effective_bits = self.calculate_effective_soundness(extension_degree)
            
            results.append({
                "target_bits": target_bits,
                "degree_bound": degree_bound,
                "extension_degree": extension_degree,
                "challenge_space_bits": extension_degree * self.base_field_bits,
                "effective_bits": effective_bits,
                "sufficient": effective_bits >= target_bits
            })
        
        # Find the best (lowest extension degree that's sufficient)
        sufficient_results = [r for r in results if r["sufficient"]]
        if sufficient_results:
            best_result = min(sufficient_results, key=lambda x: x["extension_degree"])
        else:
            best_result = max(results, key=lambda x: x["effective_bits"])
            
        return {
            "target_analysis": best_result,
            "all_results": results,
            "status": "sufficient" if best_result["sufficient"] else "insufficient"
        }
    
    def get_maximum_achievable_soundness(self) -> Dict:
        """Calculate maximum achievable soundness with current setup"""
        # Using degree-11 extension as recommended by advisor (~340.88 bits)
        challenge_space_bits = self.recommended_extension_degree * self.base_field_bits
        conservative_margin = 32  # Conservative safety margin
        effective_bits = challenge_space_bits - conservative_margin
        
        supported_targets = [t for t in self.security_targets if t <= effective_bits]
        
        return {
            "configuration": {
                "base_field_bits": self.base_field_bits,
                "extension_degree": self.recommended_extension_degree,
                "challenge_space_bits": challenge_space_bits,
                "conservative_margin": conservative_margin
            },
            "effective_soundness_bits": effective_bits,
            "supported_targets": supported_targets,
            "advisor_compliant": True,
            "status": "optimal_for_current_setup"
        }

# Global optimizer instance
SOUNDNESS_OPTIMIZER = SoundnessOptimizer()

def get_soundness_optimizer():
    """Get the soundness optimizer instance"""
    return SOUNDNESS_OPTIMIZER
