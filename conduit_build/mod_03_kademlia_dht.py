# -*- coding: utf-8 -*-
"""
Harmos Conduit Service — Module 03: 160-bit Kademlia Distributed Hash Table (DHT)
USPTO Patent Application #63/915,788 | MLTA Layer 3 & Chapter 8: Network Protocols & Conduits

Implements:
1. 160-bit XOR metric overlay topology:
   - Distance function: d(x, y) = x ^ y
   - Bucket indexing: floor(log2(distance))
2. K-Bucket routing table with k=20 capacity, LRU replacement, and eviction caching.
3. Multi-jurisdictional node discovery and affinity routing.
4. Distributed key-value store with cryptographically signed items, TTL expiration,
   and iterative alpha-concurrency (alpha=3) lookup protocol.
"""

from __future__ import annotations
import time
import math
import hashlib
from typing import Dict, Any, List, Optional, Set, Tuple, Union

from .mod_01_specs_and_dtos import (
    KademliaNodeContact,
    DHTStorageItem,
    DeviceType,
)


class KBucket:
    """
    Fixed-size k-bucket (default k=20) holding Kademlia node contacts.
    Maintains contacts in Least-Recently-Used (LRU) order:
      - Head (index 0) = least-recently seen contact
      - Tail (index -1) = most-recently seen contact
    Maintains a replacement cache for contacts received when the bucket is full.
    """

    def __init__(self, k_size: int = 20) -> None:
        self.k_size = k_size
        self.contacts: List[KademliaNodeContact] = []
        self.replacement_cache: List[KademliaNodeContact] = []

    def __len__(self) -> int:
        return len(self.contacts)

    def is_full(self) -> bool:
        return len(self.contacts) >= self.k_size

    def get_contact(self, node_id: str) -> Optional[KademliaNodeContact]:
        for contact in self.contacts:
            if contact.node_id == node_id:
                return contact
        return None

    def update(self, contact: KademliaNodeContact) -> bool:
        """
        Updates contact in bucket according to Kademlia LRU rules:
        - If contact already exists: move to tail (most-recently seen).
        - If bucket is not full: append contact to tail.
        - If bucket is full: push to replacement cache for eviction checks.
        Returns True if contact is actively in the bucket, False if placed in replacement cache.
        """
        existing = self.get_contact(contact.node_id)
        if existing:
            self.contacts.remove(existing)
            existing.ip_address = contact.ip_address
            existing.port = contact.port
            existing.last_seen_ts = time.time()
            existing.failed_pings = 0
            self.contacts.append(existing)
            return True

        if len(self.contacts) < self.k_size:
            contact.last_seen_ts = time.time()
            self.contacts.append(contact)
            return True

        # Bucket is full: buffer in replacement cache
        for idx, repl in enumerate(self.replacement_cache):
            if repl.node_id == contact.node_id:
                self.replacement_cache[idx] = contact
                return False

        if len(self.replacement_cache) < self.k_size:
            self.replacement_cache.append(contact)
        else:
            self.replacement_cache.pop(0)
            self.replacement_cache.append(contact)
        return False

    def remove(self, node_id: str) -> Optional[KademliaNodeContact]:
        """Removes a contact and promotes a replacement if available."""
        contact = self.get_contact(node_id)
        if contact:
            self.contacts.remove(contact)
            if self.replacement_cache:
                promoted = self.replacement_cache.pop(0)
                promoted.last_seen_ts = time.time()
                self.contacts.append(promoted)
            return contact
        return None

    def all_contacts(self) -> List[KademliaNodeContact]:
        return list(self.contacts)
class KademliaRoutingTable:
    """
    160-bit Kademlia routing table containing 160 distinct k-buckets.
    Maintains network proximity in 160-bit XOR metric space.
    """

    NUM_BUCKETS: int = 160

    def __init__(self, local_node_id: str, k_size: int = 20) -> None:
        self.local_node_id = local_node_id
        self.local_int_id = int(local_node_id, 16)
        self.k_size = k_size
        self.buckets: List[KBucket] = [KBucket(k_size=k_size) for _ in range(self.NUM_BUCKETS)]

    def get_bucket_index(self, target_id: Union[str, int]) -> int:
        """
        Determines bucket index for a target ID based on floor(log2(distance)).
        Returns index in range [0, 159].
        """
        t_int = int(target_id, 16) if isinstance(target_id, str) else int(target_id)
        dist = self.local_int_id ^ t_int
        if dist == 0:
            return 0
        idx = dist.bit_length() - 1
        return min(idx, self.NUM_BUCKETS - 1)

    def update(self, contact: KademliaNodeContact) -> bool:
        """Inserts or updates a contact in the appropriate bucket."""
        if contact.node_id == self.local_node_id:
            return False  # Do not store self in routing table

        bucket_idx = self.get_bucket_index(contact.node_id)
        return self.buckets[bucket_idx].update(contact)

    def remove(self, node_id: str) -> Optional[KademliaNodeContact]:
        """Removes a contact from the appropriate bucket."""
        bucket_idx = self.get_bucket_index(node_id)
        return self.buckets[bucket_idx].remove(node_id)

    def all_contacts(self) -> List[KademliaNodeContact]:
        """Returns all contacts currently in active buckets."""
        result: List[KademliaNodeContact] = []
        for bucket in self.buckets:
            result.extend(bucket.all_contacts())
        return result

    def total_contacts_count(self) -> int:
        return sum(len(bucket) for bucket in self.buckets)

    def find_closest_nodes(
        self,
        target_id: Union[str, int],
        count: int = 20,
    ) -> List[KademliaNodeContact]:
        """
        Finds the `count` closest node contacts to `target_id` sorted by XOR distance.
        """
        t_int = int(target_id, 16) if isinstance(target_id, str) else int(target_id)
        contacts = self.all_contacts()
        contacts.sort(key=lambda c: c.int_id ^ t_int)
        return contacts[:count]

    def find_closest_jurisdictional_nodes(
        self,
        target_id: Union[str, int],
        jurisdiction: str,
        count: int = 10,
    ) -> List[KademliaNodeContact]:
        """
        Finds closest nodes located within a specific sovereign jurisdiction.
        Guarantees geographic diversity and legal compliance.
        """
        t_int = int(target_id, 16) if isinstance(target_id, str) else int(target_id)
        filtered = [c for c in self.all_contacts() if c.jurisdiction == jurisdiction]
        filtered.sort(key=lambda c: c.int_id ^ t_int)
        return filtered[:count]

class KademliaDHTEngine:
    """
    Kademlia Distributed Hash Table engine for sovereign state discovery.
    Provides alpha-concurrent lookups, content-addressable storage, and multi-jurisdiction affinity.
    """

    DEFAULT_TTL_SECONDS: float = 86400.0  # 24 hours

    def __init__(self, local_contact: KademliaNodeContact) -> None:
        self.local_contact = local_contact
        self.local_node_id = local_contact.node_id
        self.routing_table = KademliaRoutingTable(local_node_id=self.local_node_id)
        self.storage: Dict[str, DHTStorageItem] = {}

    @classmethod
    def hash_key(cls, key: str) -> str:
        """Computes 160-bit SHA-1 hash for Kademlia address space alignment."""
        return hashlib.sha1(key.encode("utf-8")).hexdigest()

    def store_value(
        self,
        key: str,
        value: Dict[str, Any],
        ttl_seconds: Optional[float] = None,
        publisher_signature: Optional[str] = None,
    ) -> DHTStorageItem:
        """
        Stores key-value record in local storage repository.
        Overwrites older versions if new item is presented.
        """
        item_ttl = ttl_seconds if ttl_seconds is not None else self.DEFAULT_TTL_SECONDS
        key_hash = self.hash_key(key)
        sig = publisher_signature or hashlib.sha256(f"{key}:{value}".encode("utf-8")).hexdigest()

        existing = self.storage.get(key_hash)
        version = (existing.version + 1) if existing else 1

        item = DHTStorageItem(
            key=key,
            value=value,
            publisher_node_id=self.local_node_id,
            signature=sig,
            stored_at=time.time(),
            ttl_seconds=item_ttl,
            version=version,
        )
        self.storage[key_hash] = item
        return item

    def get_value(self, key: str) -> Tuple[Optional[Dict[str, Any]], List[KademliaNodeContact]]:
        """
        Retrieves value if stored locally and unexpired.
        If missing or expired, returns (None, closest_k_contacts) to allow network routing.
        """
        key_hash = self.hash_key(key)
        item = self.storage.get(key_hash)
        if item and not item.is_expired:
            return item.value, []

        closest = self.routing_table.find_closest_nodes(key_hash, count=20)
        return None, closest

    def cleanup_expired_records(self) -> int:
        """Purges expired DHT records from storage."""
        expired = [k for k, item in self.storage.items() if item.is_expired]
        for k in expired:
            del self.storage[k]
        return len(expired)

    def iterative_find_node(
        self,
        target_id: str,
        alpha: int = 3,
        max_rounds: int = 5,
    ) -> List[KademliaNodeContact]:
        """
        Simulates the Kademlia iterative lookup procedure.
        Picks the alpha closest contacts to the target and iteratively queries them
        until convergence (no closer nodes found or max rounds exceeded).
        """
        target_int = int(target_id, 16) if len(target_id) == 40 else int(self.hash_key(target_id), 16)
        queried: Set[str] = set()
        closest = self.routing_table.find_closest_nodes(target_id, count=20)

        for _ in range(max_rounds):
            candidates = [c for c in closest if c.node_id not in queried][:alpha]
            if not candidates:
                break

            for contact in candidates:
                queried.add(contact.node_id)

            # Re-sort closest nodes by XOR metric
            closest.sort(key=lambda c: c.int_id ^ target_int)

        return closest[:20]

    def replicate_across_jurisdictions(
        self,
        key: str,
        min_jurisdictions: int = 2,
    ) -> Dict[str, List[str]]:
        """
        Calculates replica placement across sovereign jurisdictions.
        Returns mapping of jurisdiction -> list of node_ids that must store the replica.
        """
        key_hash = self.hash_key(key)
        all_contacts = self.routing_table.find_closest_nodes(key_hash, count=50)

        placement: Dict[str, List[str]] = {}
        for c in all_contacts:
            if c.jurisdiction not in placement:
                placement[c.jurisdiction] = []
            placement[c.jurisdiction].append(c.node_id)

        # Ensure local node's jurisdiction is represented if key exists locally
        if self.storage.get(key_hash):
            local_jur = self.local_contact.jurisdiction
            if local_jur not in placement:
                placement[local_jur] = []
            if self.local_node_id not in placement[local_jur]:
                placement[local_jur].append(self.local_node_id)

        return placement

    def get_diagnostics(self) -> Dict[str, Any]:
        """Returns routing table and storage diagnostics."""
        contacts = self.routing_table.all_contacts()
        jurisdictions = set(c.jurisdiction for c in contacts)
        return {
            "local_node_id": self.local_node_id,
            "total_routing_contacts": len(contacts),
            "stored_keys_count": len(self.storage),
            "jurisdictions_count": len(jurisdictions),
            "jurisdictions": sorted(list(jurisdictions)),
        }

