#!/usr/bin/env python3
"""Advisor gate runner: deterministic re-check of the KUN soundness chain.

Recomputes the ladder arithmetic of S17/S24/S25 from the exact rate and
re-measures the S19/S21 constants. Exit 0 only if every check passes.

  PYTHONPATH=src .venv/bin/python dev/kun/advisor_gate.py
  PYTHONPATH=src .venv/bin/python dev/kun/advisor_gate.py --sign

--sign appends a verdict line to docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md
(plain-text append only) carrying the sha256 of the review draft as read.
"""
from __future__ import annotations
import datetime
import hashlib
import math
import pathlib
import random
import sys

BACKEND = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BACKEND / "src"))
from harmos.lib.kun import fri as F  # noqa: E402
from harmos.lib.kun import batched as kb  # noqa: E402

DRAFT = BACKEND / "docs" / "DECISIONS" / "KUN-E1-R5-CORRECTIVE-REVIEW.md"
LEDGER = BACKEND / "docs" / "DECISIONS" / "KUN-ADVISOR-REVIEW-3.md"
FP = F.FP
P = kb.P
res: list[tuple[str, bool]] = []


def chk(name: str, ok: bool, detail: str = "") -> None:
    res.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + ((" :: " + detail) if detail else ""))


fri_src = (BACKEND / "src/harmos/lib/kun/fri.py").read_text()
bat_src = (BACKEND / "src/harmos/lib/kun/batched.py").read_text()

chk("A1 verify_deep binds qr0.v1 to _horner(coeffs, dom_e[z])",
    "qr0.v1 != _horner(coeffs, dom_e[z])" in fri_src)
chk("A2 verify_deep binds qr0.v2 to _horner(coeffs, dom_e[qr0.idx2])",
    "qr0.v2 != _horner(coeffs, dom_e[qr0.idx2])" in fri_src)
chk("A3 fp_from_bytes is a streaming mod-FP reduction",
    "v = (v * 256 + byte) % FP" in fri_src)
chk("A4 _sha is 128 bytes (1024 bits)", len(F._sha(b"probe")) == 128)
chk("A5 batched _decompose requires r >= 2", "if x != 1 or r < 2:" in bat_src)
chk("A6 batched _enc is 4-byte little", 'x.to_bytes(4, "little")' in bat_src)

rate = -math.log2(1633 / 2048)
chk("B1 rate = 0.32669 bits/query", abs(rate - 0.32669) < 5e-6, "%.8f" % rate)
bias = 1024 - math.log2(FP)
chk("B2 mod-FP bias = 2^-992.42", abs(bias - 992.42) < 0.01, "%.2f" % bias)
tmax = 1048576 * rate - 93
chk("B3 two-adicity T_max ~ 342466", abs(tmax - 342466) < 5, "%.0f" % tmax)


def ladder(T: int, w: int = 93, s: int = 16):
    q = math.ceil((T + w) / rate)
    n0 = 1
    while n0 < q:
        n0 <<= 1
    m = s * n0
    t = int(math.log2(n0))
    d = math.ceil((T + w + math.log2(t * m)) / math.log2(P))
    return q, n0, d


ROWS = [
    (300, 1203, 2048, 14), (500, 1816, 2048, 20), (1000, 3346, 4096, 36),
    (2000, 6407, 8192, 69), (3000, 9468, 16384, 101), (5000, 15590, 16384, 166),
    (10000, 30895, 32768, 327), (20000, 61505, 65536, 650),
    (50000, 153335, 262144, 1618), (100000, 306385, 524288, 3231),
    (200000, 612485, 1048576, 6458),
]
for T, q0, n0_0, d0 in ROWS:
    q, n0, d = ladder(T)
    chk("B4 ladder T=%d -> q=%d n0=%d deg=%d" % (T, q, n0, d),
        (q, n0, d) == (q0, n0_0, d0), "computed %d %d %d" % (q, n0, d))

n0_, s_ = 16, 16
m_ = s_ * n0_
rnd = random.Random(13)
ED = [k for k in range(m_) if k % s_ != 0]
N = 4000
for dlt in (0.05, 0.1, 0.2):
    half = max(1, int(round(dlt * m_ / 2)))
    rej = 0
    for _ in range(N):
        B = set(rnd.sample(ED, half))
        S = B | {(b + m_ // 2) % m_ for b in B}
        if rnd.randrange(m_) in S:
            rej += 1
    p = rej / N
    chk("C1 paired support delta=%.2f reject~delta" % dlt, abs(p - dlt) < 0.03, "%.4f" % p)

npass = sum(1 for _, ok in res if ok)
print()
print("ADVISOR GATE: %d/%d checks passed" % (npass, len(res)))

if "--sign" in sys.argv and npass == len(res):
    h = hashlib.sha256(DRAFT.read_bytes()).hexdigest()
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    with LEDGER.open("a") as fh:
        fh.write("\n## ADVISOR GATE RUN %s - %d/%d checks passed - draft sha256 %s\n"
                 % (stamp, npass, len(res), h))
    print("SIGNED ledger verdict (draft sha256 %s)" % h)

sys.exit(0 if npass == len(res) else 1)
