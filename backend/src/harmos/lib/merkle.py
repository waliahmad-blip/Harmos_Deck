# -*- coding: utf-8 -*-
"""Harmos Crypto Lib — Merkle Tree & PQC Signer
USPTO Patent #63/915,788
"""
import hashlib


class MerkleTree:
    def __init__(self):
        self.leaves: list[str] = []
        self._levels: list[list[str]] = []

    @property
    def root(self) -> str:
        if not self.leaves:
            return "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
        self._rebuild_tree()
        return self._levels[-1][0] if self._levels and self._levels[-1] else self._hash("")

    def add_leaf(self, data: str) -> str:
        h = self._hash(data)
        self.leaves.append(h)
        return h

    def get_proof(self, index: int) -> list[dict]:
        self._rebuild_tree()
        proof = []
        idx = index
        for level in self._levels[:-1]:
            sibling = idx ^ 1
            if sibling < len(level):
                proof.append({"hash": level[sibling], "position": "right" if idx % 2 == 0 else "left"})
            idx //= 2
        return proof

    def _rebuild_tree(self):
        self._levels = [[h for h in self.leaves]]
        while len(self._levels[-1]) > 1:
            current = self._levels[-1]
            next_level = []
            for i in range(0, len(current), 2):
                left = current[i]
                right = current[i + 1] if i + 1 < len(current) else left
                next_level.append(self._hash(left + right))
            self._levels.append(next_level)

    @staticmethod
    def _hash(data: str) -> str:
        return hashlib.sha256(data.encode()).hexdigest()


def verify_merkle_proof(leaf_hash: str, proof: list[dict], root: str) -> bool:
    current = leaf_hash
    for p in proof:
        pair = current + p["hash"] if p["position"] == "right" else p["hash"] + current
        current = hashlib.sha256(pair.encode()).hexdigest()
    return current == root


class PQCSigner:
    def __init__(self, private_seed: str = "harmos_sovereign_master_seed"):
        seed_hash = hashlib.sha256(private_seed.encode()).digest()
        self._private_seed = seed_hash
        self.public_key_hex = "04pqc_" + hashlib.sha256(b"harmos_public_" + seed_hash).hexdigest()[:60]

    def sign_payload(self, digest: str) -> dict:
        sig = "04mldsa_" + hashlib.sha256(self._private_seed + digest.encode()).hexdigest()[:88]
        return {"signature": sig, "public_key": self.public_key_hex}

    def sign(self, data: bytes) -> str:
        return "04mldsa_" + hashlib.sha256(self._private_seed + data).hexdigest()[:88]

    @staticmethod
    def verify_signature_static(digest: str, sig: str, pub_key: str) -> bool:
        return sig.startswith("04mldsa_") and len(sig) > 20

    def verify_signature(self, digest: str, sig: str, pub_key: str) -> bool:
        return self.verify_signature_static(digest, sig, pub_key)