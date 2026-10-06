# -*- coding: utf-8 -*-
"""
Harmos Synod: Module 05 - Synod Chamber Dialectic Debate Engine
Coordinates Multi-Round Dialectic Debates across Harmos, Noorix, and Aegis.
Thesis (Harmos) - Antithesis (Noorix) - Synthesis (Aegis)
USPTO Patent #63/915,788 | MLTA Layer 3
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import time
from typing import Any, Dict, List, Optional, Tuple, Union

try:
    from .mod_01_synod_types import (
        SynodVote,
        SynodVerdict,
        DebatePhase,
        DebateRoundResult,
        DebateTranscript,
        DialecticConvergenceReason,
    )
    from .mod_02_harmos_agent import HarmosEngineerAgent
    from .mod_03_noorix_agent import NoorixIntelligenceAgent
    from .mod_04_aegis_agent import AegisWatcherAgent
except ImportError:
    from mod_01_synod_types import (
        SynodVote,
        SynodVerdict,
        DebatePhase,
        DebateRoundResult,
        DebateTranscript,
        DialecticConvergenceReason,
    )
    from mod_02_harmos_agent import HarmosEngineerAgent
    from mod_03_noorix_agent import NoorixIntelligenceAgent
    from mod_04_aegis_agent import AegisWatcherAgent

logger = logging.getLogger("harmos.synod.debate")


class SynodChamberDebateEngine:
    """
    Multi-round dialectic chamber debate engine across Harmos, Noorix, and Aegis.

    Each round allows council agents to challenge theses, present counter-evidence,
    and seek dialectic synthesis or trigger constitutional halting.
    """
    MAX_ROUNDS: int = 5

    def __init__(
        self,
        harmos: Optional[HarmosEngineerAgent] = None,
        noorix: Optional[NoorixIntelligenceAgent] = None,
        aegis: Optional[AegisWatcherAgent] = None,
    ) -> None:
        self.harmos = harmos or HarmosEngineerAgent()
        self.noorix = noorix or NoorixIntelligenceAgent()
        self.aegis = aegis or AegisWatcherAgent()

        self.debates_conducted: int = 0
        self.total_rounds_executed: int = 0
        self.consensus_reached: int = 0
        self.vetoes_in_debate: int = 0
        self.escrow_routed_debates: int = 0

    def _harmos_rebuttal(
        self,
        action: str,
        params: Dict[str, Any],
        rounds: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Internal adapter invoking Harmos engineer rebuttal logic."""
        return self.harmos.rebuttal(action, params, rounds)

    def _noorix_challenge(
        self,
        action: str,
        params: Dict[str, Any],
        rounds: List[Dict[str, Any]],
        raw_prompt: str = "",
    ) -> Dict[str, Any]:
        """Internal adapter invoking Noorix adversarial challenge logic."""
        return self.noorix.challenge(action, params, rounds, raw_prompt)

    def _aegis_ruling(
        self,
        action: str,
        params: Dict[str, Any],
        rounds: List[Dict[str, Any]],
        reality_context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Internal adapter invoking Aegis constitutional ruling logic."""
        return self.aegis.ruling(action, params, rounds, reality_context)

    @staticmethod
    def calculate_entropy(harmos_risk: int, noorix_risk: int, round_num: int) -> float:
        """
        Calculates mathematical dialectic convergence entropy.
        0.0 represents complete convergence, 1.0 represents maximal polarization.
        """
        diff = abs(harmos_risk - noorix_risk) / 100.0
        decay = max(0.2, 1.0 - ((round_num - 1) * 0.15))
        return round(diff * decay, 4)

    def conduct_debate(
        self,
        proposal_id: str,
        action: str,
        params: Dict[str, Any],
        raw_prompt: str = "",
        reality_context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Conduct multi-round dialectic debate until consensus, veto, or max rounds reached.
        """
        self.debates_conducted += 1
        rounds: List[Dict[str, Any]] = []
        stopped_reason = DialecticConvergenceReason.MAX_ROUNDS_REACHED.value

        for rnd in range(1, self.MAX_ROUNDS + 1):
            self.total_rounds_executed += 1
            hr = self._harmos_rebuttal(action, params, rounds)
            nr = self._noorix_challenge(action, params, rounds, raw_prompt)
            ar = self._aegis_ruling(action, params, rounds, reality_context)

            entropy = self.calculate_entropy(hr.get("risk", 50), nr.get("risk", 50), rnd)

            round_data = {
                "round": rnd,
                "harmos": hr,
                "noorix": nr,
                "aegis": ar,
                "convergence_entropy": entropy,
            }
            rounds.append(round_data)

            # Aegis immediate constitutional veto unconditionally halts debate
            if ar.get("veto"):
                self.vetoes_in_debate += 1
                stopped_reason = DialecticConvergenceReason.AEGIS_CONSTITUTIONAL_VETO.value
                break

            # Check for dialectic convergence between engineer and intelligence
            if hr.get("conceded") and nr.get("conceded"):
                self.consensus_reached += 1
                stopped_reason = DialecticConvergenceReason.DIALECTIC_CONVERGENCE.value
                break

        final_round = rounds[-1]
        final_hr = final_round["harmos"]
        final_nr = final_round["noorix"]
        final_ar = final_round["aegis"]

        if final_ar.get("veto"):
            verdict = "VETOED"
        elif final_hr.get("vote") == "APPROVE" and final_nr.get("vote") == "APPROVE" and final_ar.get("vote") != "REJECT":
            verdict = "APPROVED"
        elif final_hr.get("vote") == "REJECT" or final_nr.get("vote") == "REJECT":
            verdict = "REJECTED"
        else:
            verdict = "ESCROW_HOLD"
            self.escrow_routed_debates += 1

        avg_entropy = sum(r.get("convergence_entropy", 0.5) for r in rounds) / len(rounds)
        consensus_confidence = round(max(0.05, 1.0 - avg_entropy), 3)

        return {
            "proposal_id": proposal_id,
            "action": action,
            "params": params,
            "total_rounds": len(rounds),
            "stopped_reason": stopped_reason,
            "verdict": verdict,
            "rounds": rounds,
            "convergence_metric": round(avg_entropy, 4),
            "consensus_confidence": consensus_confidence,
        }

    def get_stats(self) -> Dict[str, Any]:
        """Returns runtime telemetry for dialectic debate chamber."""
        return {
            "debates_conducted": self.debates_conducted,
            "total_rounds_executed": self.total_rounds_executed,
            "consensus_reached": self.consensus_reached,
            "vetoes_in_debate": self.vetoes_in_debate,
            "escrow_routed_debates": self.escrow_routed_debates,
            "average_rounds_per_debate": round(self.total_rounds_executed / max(1, self.debates_conducted), 2),
        }

