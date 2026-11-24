"""Deterministic deal-leaf vector — the formula must never drift."""
from harmos.models.bazar import merkle_leaf

for prev, t, payload, ts in [("", "agreed", '{"a":1}', 1.0),
                             ("x" * 128, "proof_sealed", '{}', 2.5)]:
    print(merkle_leaf(prev, t, payload, ts))
