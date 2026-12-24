# -*- coding: utf-8 -*-
"""KUN-FL install switch (stage L1).
ON is TRUE (L2b-2): the shipped names route to the LIFTED path; the pre-install base-field behaviour stays reachable as *_legacy. Setting ON to
True routes the shipped API through the lifted element-valued proofs built and
parity-proven in Stages 1a-1c-C / A1-A2.
The adapters return the SHIPPED dataclasses (FriProof / QueryRound) populated
with element values, so no type is added and no call site changes shape yet.
Flipping ON (stage L2) is a separate landing together with the pin sweep.
Fail-closed: an unimplemented parameter combination RAISES rather than being
silently ignored.
"""
from harmos.lib.kun import fri_lifted as _L
from harmos.lib.kun import fri_lifted_deep as _D
ON = True
def _shipped_round(qr, cls):
    return cls(idx=qr.idx, idx2=qr.idx2, v1=qr.v1, v2=qr.v2,
               path1=list(qr.path1), path2=list(qr.path2))
def prove_lifted(evals, num_queries):
    from harmos.lib.kun import fri as _F
    p = _L.prove_ext(list(evals), int(num_queries))
    return _F.FriProof(
        roots=list(p.roots), n0=p.n0,
        final_values=list(p.final_values),
        queries=[[_shipped_round(qr, _F.QueryRound) for qr in ch] for ch in p.queries],
        deep_s=0, deep_evals=(), deep_statement=b"", folded_values=(),
    )
def verify_lifted(proof, min_queries=None):
    from harmos.lib.kun.fri_config import QUERY_CAP as _QP_MAX
    if len(proof.queries) > _QP_MAX:
        return False
    if min_queries is not None and len(proof.queries) < min_queries:
        return False
    p = _L.FriProofExt(
        n0=proof.n0, roots=list(proof.roots), final_values=list(proof.final_values),
        queries=[[_L.QueryRoundExt(qr.idx, qr.idx2, qr.v1, qr.v2,
                                   list(qr.path1), list(qr.path2)) for qr in ch]
                 for ch in proof.queries],
    )
    return _L.verify_ext(p)
def prove_deep_lifted(evals, num_queries, s, statement_root):
    from harmos.lib.kun import fri as _F
    p = _D.prove_deep_ext(list(evals), int(num_queries), s=int(s),
                          statement_root=statement_root)
    return _F.FriProof(
        roots=list(p.roots), n0=p.n0,
        final_values=list(p.final_values),
        queries=[[_shipped_round(qr, _F.QueryRound) for qr in ch] for ch in p.queries],
        deep_s=p.deep_s, deep_evals=tuple(p.deep_evals),
        deep_statement=p.deep_statement, folded_values=tuple(p.folded_values),
    )
def verify_deep_lifted(proof, min_queries=None, statement_root=None):
    p = _D.DeepProofExt(
        n0=proof.n0, deep_s=proof.deep_s, roots=list(proof.roots),
        final_values=list(proof.final_values),
        queries=[[_D.DeepQueryRound(qr.idx, qr.idx2, qr.v1, qr.v2,
                                    list(qr.path1), list(qr.path2)) for qr in ch]
                 for ch in proof.queries],
        deep_evals=tuple(proof.deep_evals), deep_statement=proof.deep_statement,
        folded_values=tuple(proof.folded_values),
    )
    return _D.verify_deep_ext(p, min_queries=min_queries, statement_root=statement_root)


# --- KUN-FL L3: batched v4 adapters (the shipped v4 names route here when ON) ---
from harmos.lib.kun import batched_v4_lifted as _B4L  # noqa: E402


def v4_fold_lifted(vals, alpha, f):
    return _B4L._fold(vals, alpha, f)


def v4_combine_lifted(rho, payload):
    return _B4L._combine(rho, payload)


def v4_prove_lifted(traces, n0=64, final_size=8, q=2, fold_factor=2):
    return _B4L.batched_prove_v4_lifted(traces, n0=n0, final_size=final_size,
                                        q=q, fold_factor=fold_factor)


def v4_verify_lifted(pr):
    return _B4L.batched_verify_v4_lifted(pr)


def v4_serialize_v5(pr):
    return _B4L.serialize_v5(pr)


def v4_deserialize_v5(data):
    return _B4L.deserialize_v5(data)
