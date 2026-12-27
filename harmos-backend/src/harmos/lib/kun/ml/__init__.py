"""ml package boundary.

Invariants (section 22): this module is a deterministic, fail-closed
import boundary with no ambient state, no hidden I/O and no typed
security figures. __all__ is derived from the names actually defined
or imported here; no export is invented.
"""
"""KUN-ML — the ZKML adaptation (P3).

Governing spec: docs/STACK-STRENGTH.md §4/§6.4 and docs/CBOM.md §3.4
(DeepProve-over-Plonky3 architecture: GKR for the linear layers, LogUp
for the nonlinearities, shared transcript with the physics circuit).
Status: CANDIDATE — milestone 1 is one matmul + one softmax end to end.
"""

__all__: list[str] = []
