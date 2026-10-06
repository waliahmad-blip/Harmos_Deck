# -*- coding: utf-8 -*-
"""
Harmos Conduit Service — Module 05: Multi-Model CRDT Delta Resolver
USPTO Patent Application #63/915,788 | MLTA Layer 3 & Chapter 8: Network Protocols & Conduits

Implements:
1. Observed-Removed Set (OR-Set) with causal Lamport timestamps and unique add-tags.
   - Add-wins semantics for concurrent mutations.
2. Positive-Negative Counter (PN-Counter) with component-wise max resolution.
3. Last-Write-Wins Register (LWW-Register) with wall-clock and node-id tie-breaking.
4. Delta reconciliation and deterministic Merkle state digest calculation.
"""

from __future__ import annotations
import time
import json
import hashlib
import secrets
from typing import Dict, Any, List, Optional, Set, Tuple

from .mod_01_specs_and_dtos import (
    CRDTOpType,
    CRDTOperation,
    CRDTElement,
    PNCounterState,
    LWWRegisterState,
)


class ORSet:
    """
    Observed-Removed Set (Add-Wins CRDT Set).
    Each addition produces a globally unique tag.
    Deletions tombstone all tags observed at deletion time.
    """

    def __init__(self) -> None:
        # Maps tag -> (element_id, payload, lamport_clock, node_id)
        self.add_set: Dict[str, Tuple[str, Dict[str, Any], int, str]] = {}
        # Set of tombstoned tags
        self.remove_set: Set[str] = set()

    def add(
        self,
        element_id: str,
        payload: Dict[str, Any],
        tag: str,
        lamport_clock: int,
        node_id: str,
    ) -> None:
        """Adds an element with a unique tag."""
        self.add_set[tag] = (element_id, payload, lamport_clock, node_id)

    def remove(self, element_id: str, current_tags: Optional[Set[str]] = None) -> Set[str]:
        """
        Tombstones active tags associated with element_id.
        Returns the set of tags that were tombstoned.
        """
        tags_to_remove = set()
        if current_tags:
            tags_to_remove = current_tags
        else:
            for tag, (elem_id, _, _, _) in self.add_set.items():
                if elem_id == element_id:
                    tags_to_remove.add(tag)

        self.remove_set.update(tags_to_remove)
        return tags_to_remove

    def read_active_elements(self) -> Dict[str, CRDTElement]:
        """
        Returns currently active elements whose add-tags have not been completely tombstoned.
        """
        active_map: Dict[str, CRDTElement] = {}
        for tag, (elem_id, payload, _, _) in self.add_set.items():
            if tag not in self.remove_set:
                if elem_id not in active_map:
                    active_map[elem_id] = CRDTElement(
                        element_id=elem_id,
                        payload=payload,
                        active_tags=set(),
                    )
                active_map[elem_id].active_tags.add(tag)
                # Keep latest payload if multiple tags exist
                active_map[elem_id].payload = payload

        return active_map

    def merge_or_set(self, other: ORSet) -> None:
        """Commutative and associative set merge."""
        self.add_set.update(other.add_set)
        self.remove_set.update(other.remove_set)


class PNCounter:
    """
    Positive-Negative Counter CRDT.
    Maintains separate increment and decrement counters per sovereign node.
    """

    def __init__(self, counter_id: str) -> None:
        self.counter_id = counter_id
        self.p_map: Dict[str, int] = {}
        self.n_map: Dict[str, int] = {}

    def increment(self, node_id: str, delta: int = 1) -> None:
        self.p_map[node_id] = self.p_map.get(node_id, 0) + delta

    def decrement(self, node_id: str, delta: int = 1) -> None:
        self.n_map[node_id] = self.n_map.get(node_id, 0) + delta

    @property
    def value(self) -> int:
        return sum(self.p_map.values()) - sum(self.n_map.values())

    def merge(self, other_p: Dict[str, int], other_n: Dict[str, int]) -> None:
        """Merges counters using component-wise maximum."""
        for k, v in other_p.items():
            self.p_map[k] = max(self.p_map.get(k, 0), v)
        for k, v in other_n.items():
            self.n_map[k] = max(self.n_map.get(k, 0), v)

    def to_state(self) -> PNCounterState:
        return PNCounterState(
            counter_id=self.counter_id,
            positive_increments=dict(self.p_map),
            negative_decrements=dict(self.n_map),
        )
class LWWRegister:
    """
    Last-Write-Wins Register.
    Resolves concurrent updates via wall-clock timestamp, breaking ties with node_id.
    """

    def __init__(self, register_id: str, initial_value: Any = None, initial_node: str = "") -> None:
        self.register_id = register_id
        self.value = initial_value
        self.timestamp: float = time.time() if initial_value is not None else 0.0
        self.node_id = initial_node

    def set_value(self, value: Any, node_id: str, timestamp: Optional[float] = None) -> None:
        ts = timestamp if timestamp is not None else time.time()
        if ts > self.timestamp or (ts == self.timestamp and node_id > self.node_id):
            self.value = value
            self.timestamp = ts
            self.node_id = node_id

    def merge(self, remote_value: Any, remote_timestamp: float, remote_node_id: str) -> bool:
        """Merges remote register if its clock wins."""
        if remote_timestamp > self.timestamp or (remote_timestamp == self.timestamp and remote_node_id > self.node_id):
            self.value = remote_value
            self.timestamp = remote_timestamp
            self.node_id = remote_node_id
            return True
        return False

    def to_state(self) -> LWWRegisterState:
        return LWWRegisterState(
            register_id=self.register_id,
            value=self.value,
            timestamp=self.timestamp,
            node_id=self.node_id,
        )


class CRDTDeltaResolver:
    """
    Unified multi-model CRDT coordinator.
    Manages OR-Sets, PN-Counters, and LWW-Registers while producing causal delta operations
    and deterministic Merkle state digests for fast mesh reconciliation.
    """

    def __init__(self, local_node_id: str) -> None:
        self.local_node_id = local_node_id
        self.lamport_clock: int = 0
        self.or_set = ORSet()
        self.pn_counters: Dict[str, PNCounter] = {}
        self.lww_registers: Dict[str, LWWRegister] = {}
        self.operations_log: List[CRDTOperation] = []

    def _tick_clock(self, received_clock: int = 0) -> int:
        self.lamport_clock = max(self.lamport_clock, received_clock) + 1
        return self.lamport_clock

    def create_operation(
        self,
        op_type: str,
        element_id: str,
        payload: Optional[Dict[str, Any]] = None,
    ) -> CRDTOperation:
        """
        Locally originates a CRDT operation, increments the Lamport clock, and applies it.
        """
        clk = self._tick_clock()
        tag = f"tag_{self.local_node_id}_{clk}_{secrets.token_hex(4)}"
        op_id = f"op_{clk}_{secrets.token_hex(6)}"
        safe_payload = payload or {}

        op = CRDTOperation(
            op_id=op_id,
            op_type=op_type,
            element_id=element_id,
            payload=safe_payload,
            tag=tag,
            lamport_clock=clk,
            node_id=self.local_node_id,
            timestamp=time.time(),
        )
        self.apply_operation(op)
        return op

    def apply_operation(self, op: CRDTOperation) -> bool:
        """
        Applies a local or remote CRDT delta operation to the underlying data models.
        """
        self._tick_clock(op.lamport_clock)
        self.operations_log.append(op)

        if op.op_type == CRDTOpType.ADD.value:
            self.or_set.add(
                element_id=op.element_id,
                payload=op.payload,
                tag=op.tag,
                lamport_clock=op.lamport_clock,
                node_id=op.node_id,
            )
            return True

        elif op.op_type == CRDTOpType.REMOVE.value:
            tags_to_tombstone = set(op.payload.get("tags", [])) if "tags" in op.payload else None
            self.or_set.remove(op.element_id, current_tags=tags_to_tombstone)
            return True

        elif op.op_type == CRDTOpType.INCREMENT.value:
            delta = int(op.payload.get("delta", 1))
            if op.element_id not in self.pn_counters:
                self.pn_counters[op.element_id] = PNCounter(op.element_id)
            self.pn_counters[op.element_id].increment(op.node_id, delta)
            return True

        elif op.op_type == CRDTOpType.DECREMENT.value:
            delta = int(op.payload.get("delta", 1))
            if op.element_id not in self.pn_counters:
                self.pn_counters[op.element_id] = PNCounter(op.element_id)
            self.pn_counters[op.element_id].decrement(op.node_id, delta)
            return True

        elif op.op_type == CRDTOpType.LWW_SET.value:
            val = op.payload.get("value")
            if op.element_id not in self.lww_registers:
                self.lww_registers[op.element_id] = LWWRegister(op.element_id)
            self.lww_registers[op.element_id].merge(val, op.timestamp, op.node_id)
            return True

        return False

    def merge_remote_deltas(self, deltas: List[CRDTOperation]) -> int:
        """Applies a batch of causal operations received from a remote mesh peer."""
        applied_count = 0
        known_op_ids = {op.op_id for op in self.operations_log}
        for delta in deltas:
            if delta.op_id not in known_op_ids:
                if self.apply_operation(delta):
                    applied_count += 1
                    known_op_ids.add(delta.op_id)
        return applied_count

    def compute_state_digest(self) -> str:
        """
        Computes a deterministic cryptographic hash representing the complete active state.
        Allows instant peer Merkle tip comparison without exchanging entire state blobs.
        """
        active_elements = self.or_set.read_active_elements()
        elem_items = sorted([(k, sorted(list(v.active_tags))) for k, v in active_elements.items()])
        counters = sorted([(k, v.value) for k, v in self.pn_counters.items()])
        registers = sorted([(k, str(v.value)) for k, v in self.lww_registers.items()])

        state_blob = json.dumps({
            "elements": elem_items,
            "counters": counters,
            "registers": registers,
        }, sort_keys=True)
        return hashlib.sha256(state_blob.encode("utf-8")).hexdigest()

    def get_summary(self) -> Dict[str, Any]:
        return {
            "lamport_clock": self.lamport_clock,
            "total_operations_recorded": len(self.operations_log),
            "active_elements_count": len(self.or_set.read_active_elements()),
            "pn_counters_count": len(self.pn_counters),
            "lww_registers_count": len(self.lww_registers),
            "merkle_state_digest": self.compute_state_digest(),
        }

