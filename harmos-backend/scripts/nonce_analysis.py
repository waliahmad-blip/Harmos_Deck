#!/usr/bin/env python3
"""E4 nonce analysis: al-Kindi's counting method applied to the ML-DSA-87 signer.

Rationale
---------
Al-Kindi (Risalat fi Istikhraj al-Mu'amma, c. 850 CE) did not break the cipher. He
counted what the ciphertext contained and showed it was not what it claimed to be.
This tool counts what the project's ML-DSA-87 signer emits and asks whether the
output contains structure that must not exist.

The e4/v2 defect is not repeated here. A signature is three fields with three
different distributions (FIPS 204, Alg 26 sigEncode, section 7.2):

    c_tilde  bytes 0..64      hash output (SHAKE256)  -> uniformity test is VALID
    z        bytes 64..4544   y + c*s1, near uniform  -> reported, never judged
    h        bytes 4544..4627 sparse hint (omega + k) -> structural check only

Each field is tested against its own expected distribution.

Hint encoding (FIPS 204 Alg 20/21, section 7.1): the first omega bytes hold hint
positions, ascending only WITHIN each polynomial; the last k bytes hold cumulative
per-polynomial counts. Position 0 is legal. The check follows Alg 21 exactly.

Exit codes
----------
    0  every verdict test ran and passed, and all instrumented tests ran and passed
    1  usage, input, or internal error (the exception type is named in the message)
    3  at least one gating test FAILED
    4  run completed but is INCOMPLETE: a gating test was skipped (for example no
       RNG injection point, or an unverified layout). NOT a pass, NOT a failure.

What a pass proves
------------------
A pass proves only the absence of the specific structures tested for: wrong
lengths, byte-identical signatures over distinct messages, non-uniform c_tilde,
malformed hints, frozen byte offsets, and (when RNG injection works) RNG
non-consumption or a repeated masking vector. It does not prove the signer is
correct, constant-time, free of other bugs, or that its key handling is safe.
"""

import argparse
import contextlib
import hashlib
import inspect
import json
import math
import os
import random
import secrets
import statistics
import sys
import time
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from importlib import metadata
from pathlib import Path
from typing import Any, NoReturn

REPORT_VERSION = "e4/v3"

# ML-DSA-87 parameters (FIPS 204 Table 1, section 4).
Q = 8380417
K = 8
L = 7
ETA = 2
TAU = 60
BETA = 120
GAMMA1 = 1 << 19
GAMMA2 = (Q - 1) // 32
OMEGA = 75
LAMBDA = 256

SIG_LEN = 4627
PK_LEN = 2592
C_TILDE_LEN = LAMBDA // 4
Z_COEFF_BITS = 1 + (GAMMA1 - 1).bit_length()
Z_LEN = L * 256 * Z_COEFF_BITS // 8
H_LEN = OMEGA + K
Z_COEFFS = L * 256

COUNT_MIN = 200
COUNT_MAX = 50000
COUNT_DEFAULT = 2000
V3_MIN_COUNT = 400
V3_DF = 255
V3_ALPHA = 0.001
FROZEN_SPAN = min(256, SIG_LEN)
SAME_MESSAGE_REPS = 4
HAMMING_PAIRS = 200
KEEP_MAX = 1000
I2_MESSAGES = 50
CALIBRATION_SIGS = 20
LONG_RUN_SECONDS = 10.0

KEY_ENV = "HARMOS_PQC_PRIVATE_KEY"
FIXTURE_SEED_HEX = hashlib.sha512(b"harmos/test-fixture/pqc-seed/v1").hexdigest()
FIXED_MESSAGE = b"harmos/e4/v3/fixed-message"
PROBE_MESSAGE = b"harmos/e4/v3/i1-probe"
SEED_KWARGS = ("rnd", "seed", "randomness", "entropy")
RNG_CALLABLE_KWARGS = ("rng", "random_source", "randbytes")
GATING_KINDS = ("verdict", "structural", "instrumented")

D1_NOTE = (
    "deterministic signing is PERMITTED by FIPS 204 and is safe, because rho "
    "derives from the private key and the message rather than from a random "
    "nonce. Judging it would be a false positive. (Precisely: the per-signature "
    "secret is rho'' = H(K || rnd || mu), where rnd is 32 random bytes in the "
    "hedged variant and 32 zero bytes in the deterministic variant.)"
)

TEST_CATALOG: tuple[tuple[str, str, str, str], ...] = (
    ("V1", "length_invariance", "verdict", "every signature is 4627 bytes"),
    ("V2", "duplicate_signatures", "verdict", "no repeat over distinct messages"),
    ("S1", "field_split_consistency", "structural", "64+4480+83 == 4627, roundtrip"),
    ("V3", "c_tilde_uniformity", "verdict", "chi-square on c_tilde, df=255"),
    ("V4", "hint_structure", "verdict", "FIPS 204 Alg 21 HintBitUnpack rules"),
    ("V5", "frozen_offset", "verdict", "no constant byte in first 256 offsets"),
    ("D1", "signing_mode", "diagnostic", "deterministic / hedged / mixed"),
    ("D2", "z_top_bit_distribution", "diagnostic", "top 4 bits of z words"),
    ("D3", "hamming_fraction", "diagnostic", "mean bit difference of pairs"),
    ("D4", "byte_entropy", "diagnostic", "Shannon entropy of the byte stream"),
    ("D6", "y_reuse_pairwise", "diagnostic", "pairs with |z1-z2| <= 2*beta everywhere"),
    ("I1", "rng_injection_available", "instrumented", "patch RNG or use a kwarg"),
    ("I2", "distinct_y_across_messages", "instrumented", "50 messages, 2 RNG modes"),
    ("I3", "rng_call_count", "instrumented", "RNG consumed at least once per sign"),
    ("D5", "rng_consumption", "instrumented", "RNG calls/bytes per signature"),
)


class E4Error(Exception):
    """Base class for every named error this tool raises."""


class UsageError(E4Error):
    """Invalid command-line input."""


class LayoutError(E4Error):
    """The FIPS 204 signature layout could not be verified."""


class SignerError(E4Error):
    """The signer could not be loaded or violated its contract."""


@dataclass
class TestResult:
    """Outcome of one test. `skipped` holds the reason when it did not run."""

    __test__ = False

    name: str
    kind: str
    passed: bool | None
    skipped: str | None = None
    detail: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return the JSON-ready form of this result."""
        return {
            "name": self.name,
            "kind": self.kind,
            "passed": self.passed,
            "skipped": self.skipped,
            "detail": self.detail,
        }


@dataclass
class SignerHandle:
    """A loaded signer plus optional independent verification."""

    sign: Callable[[bytes], bytes]
    raw_sign: Callable[..., Any]
    verify: Callable[[bytes, bytes], bool] | None
    pk_len: int | None
    key_source: str
    verify_note: str


# --------------------------------------------------------------------------- #
# Output helpers                                                              #
# --------------------------------------------------------------------------- #


def _out(text: str) -> None:
    sys.stdout.write(text + "\n")


def _err(text: str) -> None:
    sys.stderr.write(text + "\n")


# --------------------------------------------------------------------------- #
# Format knowledge                                                            #
# --------------------------------------------------------------------------- #


def verify_layout(
    *,
    omega: int = OMEGA,
    k: int = K,
    ell: int = L,
    lam: int = LAMBDA,
    gamma1: int = GAMMA1,
) -> dict[str, Any]:
    """Recompute the signature layout and compare it with the FIPS 204 values.

    Args:
        omega: Maximum number of hint ones.
        k: Number of rows of the matrix A.
        ell: Number of columns of the matrix A.
        lam: Collision strength lambda in bits.
        gamma1: Coefficient range of the masking vector y.

    Returns:
        The `parameters_verified` block of the report.

    Raises:
        LayoutError: If any recomputed length differs from 64, 4480, 83 or 4627.
    """
    c_len = lam // 4
    coeff_bits = 1 + (gamma1 - 1).bit_length()
    z_len = ell * 256 * coeff_bits // 8
    h_len = omega + k
    total = c_len + z_len + h_len
    expected = (64, 4480, 83, 4627)
    if (c_len, z_len, h_len, total) != expected:
        raise LayoutError(
            f"layout c_tilde={c_len} z={z_len} h={h_len} total={total} does not "
            f"match FIPS 204 ML-DSA-87 {expected}"
        )
    if BETA != TAU * ETA or GAMMA2 != 261888:
        raise LayoutError("beta != tau*eta or gamma2 != 261888")
    return {
        "sig_len": SIG_LEN,
        "pk_len": PK_LEN,
        "layout": f"c_tilde={c_len} z={z_len} h={h_len}",
        "layout_source": "FIPS 204 Alg 26 sigEncode (7.2), Alg 20/21 (7.1), Table 2",
        "arithmetic_check": f"{c_len}+{z_len}+{h_len}=={total}",
    }


def split_signature(sig: bytes) -> tuple[bytes, bytes, bytes]:
    """Split a signature into (c_tilde, z, h).

    Args:
        sig: A signature of exactly SIG_LEN bytes.

    Returns:
        The three encoded fields.

    Raises:
        LayoutError: If `sig` is not SIG_LEN bytes long.
    """
    if len(sig) != SIG_LEN:
        raise LayoutError(f"signature length {len(sig)} != {SIG_LEN}")
    z_end = C_TILDE_LEN + Z_LEN
    return sig[:C_TILDE_LEN], sig[C_TILDE_LEN:z_end], sig[z_end:]


def check_hint(hint: bytes, *, omega: int = OMEGA, k: int = K) -> str | None:
    """Check a packed hint with FIPS 204 Alg 21 (HintBitUnpack), section 7.1.

    The first `omega` bytes hold positions, ascending within each polynomial; the
    last `k` bytes hold cumulative counts. Leftover position bytes must be zero.

    Args:
        hint: The omega + k byte hint field.
        omega: Maximum number of hint ones.
        k: Number of polynomials in the hint vector.

    Returns:
        None when well formed, otherwise a short reason string.

    Raises:
        None.
    """
    if len(hint) != omega + k:
        return f"hint length {len(hint)} != {omega + k}"
    index = 0
    for poly in range(k):
        bound = hint[omega + poly]
        if bound > omega:
            return f"poly {poly}: cumulative count {bound} > omega {omega}"
        if bound < index:
            return f"poly {poly}: cumulative count {bound} < previous {index}"
        first = index
        while index < bound:
            if index > first and hint[index - 1] >= hint[index]:
                return f"poly {poly}: positions not strictly ascending at {index}"
            index += 1
    for pos in range(index, omega):
        if hint[pos] != 0:
            return f"non-zero padding at byte {pos} after last hint {index}"
    return None


def encode_hint(positions: list[list[int]], *, omega: int = OMEGA, k: int = K) -> bytes:
    """Encode hint positions with FIPS 204 Alg 20 (HintBitPack).

    Args:
        positions: k lists of coefficient positions, one list per polynomial.
        omega: Maximum number of hint ones.
        k: Number of polynomials.

    Returns:
        The omega + k byte encoding.

    Raises:
        LayoutError: If the input has the wrong shape or more than omega ones.
    """
    if len(positions) != k:
        raise LayoutError(f"expected {k} polynomials, got {len(positions)}")
    out = bytearray(omega + k)
    index = 0
    for poly, entries in enumerate(positions):
        for pos in sorted(entries):
            if index >= omega:
                raise LayoutError(f"more than omega={omega} hint positions")
            out[index] = pos
            index += 1
        out[omega + poly] = index
    return bytes(out)


def unpack_z(z: bytes, limit: int | None = None) -> list[int]:
    """Decode z coefficients (FIPS 204 BitPack with b = gamma1, 20-bit words).

    Two coefficients occupy 5 bytes, least-significant bits first. Each stored
    word is gamma1 - z_i.

    Args:
        z: The 4480 byte z field (or any multiple of 5 bytes).
        limit: Decode at most this many coefficients when given.

    Returns:
        Signed coefficients.

    Raises:
        None.
    """
    groups = len(z) // 5
    if limit is not None:
        groups = min(groups, (limit + 1) // 2)
    coeffs: list[int] = []
    for group in range(groups):
        word = int.from_bytes(z[5 * group : 5 * group + 5], "little")
        coeffs.append(GAMMA1 - (word & 0xFFFFF))
        coeffs.append(GAMMA1 - (word >> 20))
    return coeffs if limit is None else coeffs[:limit]


def pack_words(words: list[int]) -> bytes:
    """Pack 20-bit words two per five bytes (used to build synthetic z fields).

    Args:
        words: An even number of 20-bit integers.

    Returns:
        The packed bytes.

    Raises:
        LayoutError: If the count is odd or a word does not fit in 20 bits.
    """
    if len(words) % 2 != 0 or any(not 0 <= w < (1 << 20) for w in words):
        raise LayoutError("pack_words needs an even count of 20-bit words")
    out = bytearray()
    for i in range(0, len(words), 2):
        out += (words[i] | (words[i + 1] << 20)).to_bytes(5, "little")
    return bytes(out)


def _z_close(sig_a: bytes, sig_b: bytes) -> bool:
    za = unpack_z(sig_a[C_TILDE_LEN : C_TILDE_LEN + Z_LEN])
    zb = unpack_z(sig_b[C_TILDE_LEN : C_TILDE_LEN + Z_LEN])
    bound = 2 * BETA
    return all(abs(x - y) <= bound for x, y in zip(za, zb, strict=True))


def find_reused_y(sigs: list[bytes]) -> list[tuple[int, int]]:
    """Find signature pairs whose z fields differ by at most 2*beta everywhere.

    If two signatures share the masking vector y, then z1 - z2 = (c1 - c2)*s1 and
    every coefficient is bounded by 2*tau*eta = 2*beta = 240. Independent y makes
    that event negligible. The first four coefficients prefilter; hits are then
    confirmed over all 1792 coefficients. Only the signatures are needed.

    Args:
        sigs: Signatures of exactly SIG_LEN bytes.

    Returns:
        Index pairs (i, j), i < j, that look like a shared y.

    Raises:
        None.
    """
    bound = 2 * BETA
    heads = [unpack_z(s[C_TILDE_LEN : C_TILDE_LEN + 10], 4) for s in sigs]
    hits: list[tuple[int, int]] = []
    for i, (a0, a1, a2, a3) in enumerate(heads):
        for j in range(i + 1, len(heads)):
            b0, b1, b2, b3 = heads[j]
            near = (
                abs(a0 - b0) <= bound
                and abs(a1 - b1) <= bound
                and abs(a2 - b2) <= bound
                and abs(a3 - b3) <= bound
            )
            if near and _z_close(sigs[i], sigs[j]):
                hits.append((i, j))
    return hits


# --------------------------------------------------------------------------- #
# Statistics                                                                  #
# --------------------------------------------------------------------------- #


def chi_square_critical(df: int, alpha: float) -> float:
    """Upper critical value of chi-square via the Wilson-Hilferty approximation.

    x = df * (1 - h + z*sqrt(h))**3 with h = 2/(9*df) and z the normal quantile
    at 1 - alpha. Accuracy is about 1% for df around 255 and small alpha.

    Args:
        df: Degrees of freedom, at least 1.
        alpha: Significance level in (0, 0.5).

    Returns:
        The critical value.

    Raises:
        UsageError: If df or alpha is out of range.
    """
    if df < 1 or not 0.0 < alpha < 0.5:
        raise UsageError(f"invalid chi-square arguments df={df} alpha={alpha}")
    z = statistics.NormalDist().inv_cdf(1.0 - alpha)
    h = 2.0 / (9.0 * df)
    return df * (1.0 - h + z * math.sqrt(h)) ** 3


def chi_square_stat(counts: list[int]) -> float:
    """Pearson chi-square statistic against a uniform expectation.

    Args:
        counts: Observed counts per category.

    Returns:
        The statistic (0.0 when there are no observations).

    Raises:
        None.
    """
    total = sum(counts)
    if total == 0:
        return 0.0
    expected = total / len(counts)
    return sum((c - expected) ** 2 / expected for c in counts)


def shannon_entropy(counts: list[int]) -> float:
    """Shannon entropy in bits of a histogram.

    Args:
        counts: Observed counts per symbol.

    Returns:
        Entropy in bits (0.0 when empty).

    Raises:
        None.
    """
    total = sum(counts)
    if total == 0:
        return 0.0
    return -sum((c / total) * math.log2(c / total) for c in counts if c)


def message_for(label: bytes, index: int) -> bytes:
    """Build the distinct message number `index` for a labelled run.

    Args:
        label: Run label.
        index: Message number.

    Returns:
        A message unique per (label, index).

    Raises:
        None.
    """
    return b"harmos/e4/v3/" + label + b"/" + index.to_bytes(8, "big")


# --------------------------------------------------------------------------- #
# Streaming accumulator                                                       #
# --------------------------------------------------------------------------- #


class Accumulator:
    """Streaming counters so memory does not grow with --count.

    Holds a 16-byte digest per signature (duplicate detection), 256-bin counters,
    and at most KEEP_MAX raw signatures for the pairwise diagnostics.
    """

    def __init__(self) -> None:
        """Create empty counters."""
        self.n = 0
        self.n_ok = 0
        self.bad_len_count = 0
        self.bad_lengths: list[int] = []
        self.digests: set[bytes] = set()
        self.duplicates = 0
        self.ctilde: Counter[int] = Counter()
        self.z_b2: Counter[int] = Counter()
        self.z_b4: Counter[int] = Counter()
        self.all_bytes: Counter[int] = Counter()
        self.hint_bad = 0
        self.hint_first_bad: str | None = None
        self.hint_total = 0
        self.split_bad = 0
        self.first_head: bytes | None = None
        self.unvaried: set[int] = set(range(FROZEN_SPAN))
        self.kept: list[bytes] = []

    def add(self, sig: bytes) -> None:
        """Fold one signature into the counters.

        Args:
            sig: A signature (any length; wrong lengths are counted and skipped).

        Returns:
            None.

        Raises:
            None.
        """
        digest = hashlib.blake2b(sig, digest_size=16).digest()
        if digest in self.digests:
            self.duplicates += 1
        else:
            self.digests.add(digest)
        self.n += 1
        if len(sig) != SIG_LEN:
            self.bad_len_count += 1
            if len(self.bad_lengths) < 5:
                self.bad_lengths.append(len(sig))
            return
        self.n_ok += 1
        c_tilde, z, hint = split_signature(sig)
        if c_tilde + z + hint != sig:
            self.split_bad += 1
        self.ctilde.update(c_tilde)
        # z words are 20 bits, two per 5 bytes. Top nibble of word 0 is the low
        # nibble of byte 2; top nibble of word 1 is the high nibble of byte 4.
        self.z_b2.update(z[2::5])
        self.z_b4.update(z[4::5])
        self.all_bytes.update(sig)
        reason = check_hint(hint)
        if reason is not None:
            self.hint_bad += 1
            if self.hint_first_bad is None:
                self.hint_first_bad = reason
        self.hint_total += hint[OMEGA + K - 1]
        head = sig[:FROZEN_SPAN]
        if self.first_head is None:
            self.first_head = head
        elif self.unvaried and head != self.first_head:
            first = self.first_head
            self.unvaried = {p for p in self.unvaried if head[p] == first[p]}
        if len(self.kept) < KEEP_MAX:
            self.kept.append(sig)


# --------------------------------------------------------------------------- #
# Verdict, structural and diagnostic tests                                    #
# --------------------------------------------------------------------------- #


def _skip(name: str, kind: str, reason: str) -> TestResult:
    return TestResult(name, kind, None, skipped=reason)


def _v1(acc: Accumulator, pk_len: int | None, pk_note: str) -> TestResult:
    if acc.n == 0:
        return _skip("length_invariance", "verdict", "no signatures")
    pk_ok = pk_len is None or pk_len == PK_LEN
    passed = acc.bad_len_count == 0 and pk_ok
    detail = {
        "expected_sig_len": SIG_LEN,
        "checked": acc.n,
        "wrong_length_count": acc.bad_len_count,
        "sample_wrong_lengths": acc.bad_lengths,
        "public_key_len": pk_len,
        "public_key_expected": PK_LEN,
        "public_key_note": pk_note,
    }
    return TestResult("length_invariance", "verdict", passed, detail=detail)


def _v2(acc: Accumulator) -> TestResult:
    if acc.n < 2:
        return _skip("duplicate_signatures", "verdict", "fewer than 2 signatures")
    detail = {
        "distinct_messages_signed": acc.n,
        "duplicate_signatures": acc.duplicates,
        "note": "messages are distinct by construction; same-message repeats "
        "are legitimate under deterministic signing and are not tested here",
    }
    return TestResult(
        "duplicate_signatures", "verdict", acc.duplicates == 0, detail=detail
    )


def _s1(
    acc: Accumulator, layout: dict[str, Any] | None, error: str | None
) -> TestResult:
    if layout is None:
        return _skip(
            "field_split_consistency", "structural", f"layout unverified: {error}"
        )
    detail = dict(layout)
    detail["roundtrip_failures"] = acc.split_bad
    detail["checked"] = acc.n_ok
    passed = acc.split_bad == 0 and acc.n_ok > 0
    return TestResult("field_split_consistency", "structural", passed, detail=detail)


def _v3(acc: Accumulator, layout_error: str | None) -> TestResult:
    name = "c_tilde_uniformity"
    if layout_error is not None:
        return _skip(name, "verdict", f"layout unverified: {layout_error}")
    if acc.n_ok < V3_MIN_COUNT:
        return _skip(
            name,
            "verdict",
            f"count {acc.n_ok} < {V3_MIN_COUNT}: fewer than 25,600 c_tilde bytes; "
            "refusing an underpowered test",
        )
    counts = [acc.ctilde[v] for v in range(256)]
    stat = chi_square_stat(counts)
    critical = chi_square_critical(V3_DF, V3_ALPHA)
    detail = {
        "bytes_tested": sum(counts),
        "df": V3_DF,
        "statistic": round(stat, 3),
        "critical_value": round(critical, 3),
        "alpha": V3_ALPHA,
        "false_positive_rate": V3_ALPHA,
        "critical_method": "Wilson-Hilferty, accuracy about 1%",
        "note": "a healthy signer fails this test in about 1 run in 1000",
    }
    return TestResult(name, "verdict", stat <= critical, detail=detail)


def _v4(acc: Accumulator, layout_error: str | None) -> TestResult:
    name = "hint_structure"
    if layout_error is not None:
        return _skip(name, "verdict", f"layout unverified: {layout_error}")
    if acc.n_ok == 0:
        return _skip(name, "verdict", "no parsable signatures")
    detail = {
        "checked": acc.n_ok,
        "malformed": acc.hint_bad,
        "first_reason": acc.hint_first_bad,
        "mean_hint_count": round(acc.hint_total / acc.n_ok, 3),
        "omega": OMEGA,
        "rule": "FIPS 204 Alg 21: ascending within each polynomial, cumulative "
        "counts <= omega and non-decreasing, zero padding; position 0 is legal",
    }
    return TestResult(name, "verdict", acc.hint_bad == 0, detail=detail)


def _v5(acc: Accumulator) -> TestResult:
    name = "frozen_offset"
    if acc.n_ok < 2:
        return _skip(name, "verdict", "fewer than 2 parsable signatures")
    frozen = sorted(acc.unvaried)
    detail = {
        "offsets_checked": FROZEN_SPAN,
        "samples": acc.n_ok,
        "frozen_offsets": frozen[:20],
    }
    return TestResult(name, "verdict", not frozen, detail=detail)


def signing_mode(
    sign: Callable[[bytes], bytes], reps: int = SAME_MESSAGE_REPS
) -> tuple[str, int]:
    """Sign one fixed message `reps` times and classify the signer.

    Args:
        sign: Function mapping a message to a signature.
        reps: Number of repetitions.

    Returns:
        (mode, distinct) where mode is "deterministic", "hedged" or "mixed".

    Raises:
        None.
    """
    distinct = len({sign(FIXED_MESSAGE) for _ in range(reps)})
    if distinct == 1:
        return "deterministic", distinct
    if distinct == reps:
        return "hedged", distinct
    return "mixed", distinct


def _d1(mode: str, distinct: int) -> TestResult:
    detail = {
        "mode": mode,
        "distinct": distinct,
        "repetitions": SAME_MESSAGE_REPS,
        "note": D1_NOTE,
    }
    if mode == "mixed":
        detail["flag"] = "mixed behaviour: needs human review"
    return TestResult("signing_mode", "diagnostic", None, detail=detail)


def _d2(acc: Accumulator) -> TestResult:
    name = "z_top_bit_distribution"
    hist = [0] * 16
    for value, cnt in acc.z_b2.items():
        hist[value & 15] += cnt
    for value, cnt in acc.z_b4.items():
        hist[value >> 4] += cnt
    total = sum(hist)
    if total == 0:
        return _skip(name, "diagnostic", "no z data")
    expected = total / 16
    deviation = max(abs(c - expected) for c in hist) / expected * 100.0
    sigma = math.sqrt((15 / 16) / expected) * 100.0
    detail = {
        "words": total,
        "max_deviation_pct": round(deviation, 4),
        "sampling_sigma_pct": round(sigma, 4),
        "note": "no verdict: rejection (|z| < gamma1 - beta) trims the two edge "
        "bins by about 0.18%; c*s1 shifts z by at most beta=120 of 2^20",
    }
    return TestResult(name, "diagnostic", None, detail=detail)


def _d3(acc: Accumulator) -> TestResult:
    name = "hamming_fraction"
    pairs = min(HAMMING_PAIRS, len(acc.kept) // 2)
    if pairs == 0:
        return _skip(name, "diagnostic", "fewer than 2 signatures kept")
    diff_bits = 0
    for i in range(pairs):
        left = int.from_bytes(acc.kept[2 * i], "big")
        right = int.from_bytes(acc.kept[2 * i + 1], "big")
        diff_bits += (left ^ right).bit_count()
    total_bits = pairs * SIG_LEN * 8
    sd = math.sqrt(0.25 / total_bits)
    fraction = diff_bits / total_bits
    detail = {
        "pairs": pairs,
        "mean_fraction": round(fraction, 6),
        "one_sigma": round(sd, 6),
        "note": "no verdict: the sparse hint field (1.8% of bits) pulls the "
        "fraction a little under 0.5, which can span many sigma",
    }
    return TestResult(name, "diagnostic", None, detail=detail)


def _d4(acc: Accumulator) -> TestResult:
    name = "byte_entropy"
    if acc.n_ok == 0:
        return _skip(name, "diagnostic", "no signatures")
    counts = [acc.all_bytes[v] for v in range(256)]
    detail = {
        "entropy_bits": round(shannon_entropy(counts), 5),
        "maximum_bits": 8.0,
        "note": "below 8.0 is EXPECTED: the encoding is not uniform (sparse hint)",
    }
    return TestResult(name, "diagnostic", None, detail=detail)


def _d6(acc: Accumulator) -> TestResult:
    name = "y_reuse_pairwise"
    window = len(acc.kept)
    if window < 2:
        return _skip(name, "diagnostic", "fewer than 2 signatures kept")
    hits = find_reused_y(acc.kept)
    detail: dict[str, Any] = {
        "window": window,
        "pairs_compared": window * (window - 1) // 2,
        "bound": 2 * BETA,
        "shared_y_pairs": hits[:10],
        "output_only": True,
    }
    if hits:
        detail["finding"] = "SHARED MASKING VECTOR SUSPECTED: s1 may be recoverable"
    return TestResult(name, "diagnostic", None, detail=detail)


# --------------------------------------------------------------------------- #
# RNG control                                                                 #
# --------------------------------------------------------------------------- #


class RngStream:
    """Deterministic counter-based byte source that counts its own use."""

    def __init__(self, label: bytes, *, constant: bool) -> None:
        """Create a stream.

        Args:
            label: Domain-separation label.
            constant: When True every call returns the same bytes.
        """
        self.label = label
        self.constant = constant
        self.calls = 0
        self.bytes_out = 0

    def read(self, n: int) -> bytes:
        """Return `n` deterministic bytes and record the call.

        Args:
            n: Number of bytes.

        Returns:
            The bytes.
        """
        self.calls += 1
        self.bytes_out += n
        index = 0 if self.constant else self.calls
        seed = self.label + index.to_bytes(8, "big")
        return hashlib.shake_256(seed).digest(n)


@contextlib.contextmanager
def patched_rng(stream: RngStream) -> Iterator[None]:
    """Temporarily route os.urandom, secrets.token_bytes, random.randbytes.

    Args:
        stream: The byte source to route to.

    Returns:
        A context manager; the originals are restored on exit.

    Raises:
        None.
    """
    saved = (os.urandom, secrets.token_bytes, random.randbytes)

    def fake_urandom(n: int) -> bytes:
        return stream.read(n)

    def fake_token_bytes(nbytes: int | None = None) -> bytes:
        return stream.read(32 if nbytes is None else nbytes)

    def fake_randbytes(n: int) -> bytes:
        return stream.read(n)

    os.urandom = fake_urandom
    secrets.token_bytes = fake_token_bytes
    random.randbytes = fake_randbytes
    try:
        yield
    finally:
        os.urandom, secrets.token_bytes, random.randbytes = saved


def _as_bytes(value: Any) -> bytes:
    if isinstance(value, bytes | bytearray):
        return bytes(value)
    if isinstance(value, str):
        try:
            return bytes.fromhex(value.strip())
        except ValueError as exc:
            raise SignerError(
                f"signer returned a str that is not hex: {exc}"
            ) from exc
    raise SignerError(
        f"signer returned {type(value).__name__}, expected bytes or hex str"
    )


def _sign_patched(
    sign: Callable[[bytes], bytes],
) -> Callable[[bytes, RngStream], bytes]:
    def sign_with(message: bytes, stream: RngStream) -> bytes:
        with patched_rng(stream):
            return _as_bytes(sign(message))

    return sign_with


def _sign_kwarg(
    raw_sign: Callable[..., Any], name: str
) -> Callable[[bytes, RngStream], bytes]:
    def sign_with(message: bytes, stream: RngStream) -> bytes:
        value = stream.read if name in RNG_CALLABLE_KWARGS else stream.read(32)
        return _as_bytes(raw_sign(message, **{name: value}))

    return sign_with


def _try_sign(fn: Callable[[], bytes]) -> tuple[bytes | None, str | None]:
    try:
        return fn(), None
    except SignerError:
        raise
    except Exception as exc:
        return None, f"{type(exc).__name__}: {exc}"


def _find_injection_kwarg(raw_sign: Callable[..., Any]) -> tuple[str | None, str]:
    try:
        params = inspect.signature(raw_sign).parameters
    except (TypeError, ValueError) as exc:
        return None, f"signature not introspectable ({type(exc).__name__})"
    for name in (*SEED_KWARGS, *RNG_CALLABLE_KWARGS):
        if name in params:
            return name, "found"
    return None, f"no rng/seed parameter in {list(params)}"


@dataclass
class Injection:
    """A working way to control the signer's randomness."""

    mechanism: str
    sign_with: Callable[[bytes, RngStream], bytes]


def _verified(handle: SignerHandle, message: bytes, sig: bytes | None) -> bool | None:
    if sig is None or handle.verify is None:
        return None
    return handle.verify(message, sig)


def probe_injection(handle: SignerHandle) -> tuple[Injection | None, dict[str, Any]]:
    """I1: find a working RNG injection point (a), then (b), else none (c).

    Mechanism (a) counts only if the patched functions are actually called while
    signing: a native RNG ignores Python-level patches, and a signer that merely
    keeps working proves nothing.

    Args:
        handle: The loaded signer.

    Returns:
        (Injection or None, detail dict listing every attempt).

    Raises:
        SignerError: If the signer returns a non-bytes value.
    """
    attempts: list[dict[str, Any]] = []
    detail: dict[str, Any] = {"attempts": attempts, "mechanism": None}

    # (a) monkeypatch the Python-level RNG entry points.
    stream = RngStream(b"i1/a", constant=False)
    sign_a = _sign_patched(handle.sign)
    sig, error = _try_sign(lambda: sign_a(PROBE_MESSAGE, stream))
    verified = _verified(handle, PROBE_MESSAGE, sig)
    length_ok = sig is not None and len(sig) == SIG_LEN
    attempts.append(
        {
            "mechanism": "a: monkeypatch os.urandom/secrets/random",
            "rng_calls": stream.calls,
            "length_ok": length_ok,
            "verified": verified,
            "error": error,
        }
    )
    if stream.calls >= 1 and length_ok and verified is True:
        detail["mechanism"] = "a"
        return Injection("a", sign_a), detail

    # (b) an explicit rng/seed argument on the signer.
    name, note = _find_injection_kwarg(handle.raw_sign)
    attempt_b: dict[str, Any] = {
        "mechanism": "b: explicit rng/seed kwarg",
        "note": note,
    }
    attempts.append(attempt_b)
    if name is not None:
        sign_b = _sign_kwarg(handle.raw_sign, name)
        const_1 = RngStream(b"i1/b", constant=True)
        const_2 = RngStream(b"i1/b", constant=True)
        varied = RngStream(b"i1/b/var", constant=False)
        s1, e1 = _try_sign(lambda: sign_b(PROBE_MESSAGE, const_1))
        s2, e2 = _try_sign(lambda: sign_b(PROBE_MESSAGE, const_2))
        s3, e3 = _try_sign(lambda: sign_b(PROBE_MESSAGE, varied))
        effective = s1 is not None and s1 == s2 and s3 is not None and s1 != s3
        ok_b = effective and len(s1 or b"") == SIG_LEN
        ok_b = ok_b and _verified(handle, PROBE_MESSAGE, s1) is True
        attempt_b.update(
            {"kwarg": name, "effective": effective, "errors": [e1, e2, e3]}
        )
        if ok_b:
            detail["mechanism"] = "b"
            return Injection("b", sign_b), detail

    # (c) nothing worked.
    detail["reason"] = (
        "no injection point: Python-level RNG patches were never reached (native "
        "RNG, or a deterministic signer that uses none) and no rng/seed argument "
        "exists. Unblock: expose an rnd/seed argument on PQCSigner.sign, or run a "
        "signer build whose randomness comes from a Python-level source."
    )
    return None, detail


def run_i2(injection: Injection) -> tuple[TestResult, dict[str, Any]]:
    """I2: distinct masking vectors across messages, under two RNG regimes.

    z is parsed directly from each signature, so internals are reachable. With a
    non-repeating RNG no two signatures or z fields may match. With a CONSTANT RNG
    the same message must reproduce its signature, and distinct messages must
    still give distinct c_tilde and z (rho'' = H(K || rnd || mu) depends on the
    message), with no pair satisfying |z1 - z2| <= 2*beta everywhere.

    Args:
        injection: A working RNG control.

    Returns:
        (the I2 result, per-signature RNG usage statistics for D5).

    Raises:
        SignerError: If the signer returns a non-bytes value.
    """
    name = "distinct_y_across_messages"
    messages = [message_for(b"i2", i) for i in range(I2_MESSAGES)]
    stream = RngStream(b"i2/var", constant=False)
    sigs: list[bytes] = []
    per_sig_calls: list[int] = []
    for msg in messages:
        before = stream.calls
        sigs.append(injection.sign_with(msg, stream))
        per_sig_calls.append(stream.calls - before)
    stats = {
        "signatures": len(sigs),
        "min_calls_per_signature": min(per_sig_calls),
        "mean_calls_per_signature": sum(per_sig_calls) / len(per_sig_calls),
        "mean_bytes_per_signature": stream.bytes_out / len(sigs),
    }
    if any(len(s) != SIG_LEN for s in sigs):
        return TestResult(
            name, "instrumented", False, detail={"error": "length"}
        ), stats
    z_of = [s[C_TILDE_LEN : C_TILDE_LEN + Z_LEN] for s in sigs]
    var_dup_sig = len(set(sigs)) != len(sigs)
    var_dup_z = len(set(z_of)) != len(z_of)
    var_reuse = find_reused_y(sigs)

    const = RngStream(b"i2/const", constant=True)
    rep_1 = injection.sign_with(messages[0], const)
    rep_2 = injection.sign_with(messages[0], const)
    if rep_1 != rep_2:
        reason = (
            "control incomplete: same message under a constant RNG gave different "
            "signatures, so the injection does not control all signer entropy"
        )
        return _skip(name, "instrumented", reason), stats
    csigs = [injection.sign_with(m, const) for m in messages]
    c_of = [s[:C_TILDE_LEN] for s in csigs]
    cz_of = [s[C_TILDE_LEN : C_TILDE_LEN + Z_LEN] for s in csigs]
    const_dup_c = len(set(c_of)) != len(c_of)
    const_dup_z = len(set(cz_of)) != len(cz_of)
    const_reuse = find_reused_y(csigs)

    findings = {
        "varying_rng_duplicate_signature": var_dup_sig,
        "varying_rng_duplicate_z": var_dup_z,
        "varying_rng_shared_y_pairs": var_reuse[:5],
        "constant_rng_same_message_identical": True,
        "constant_rng_duplicate_c_tilde": const_dup_c,
        "constant_rng_duplicate_z": const_dup_z,
        "constant_rng_shared_y_pairs": const_reuse[:5],
    }
    passed = not (
        var_dup_sig
        or var_dup_z
        or var_reuse
        or const_dup_c
        or const_dup_z
        or const_reuse
    )
    detail = {
        "messages": I2_MESSAGES,
        "z_source": "parsed from the signature bytes (full form, not reduced)",
        "findings": findings,
    }
    return TestResult(name, "instrumented", passed, detail=detail), stats


def run_i3(injection: Injection) -> TestResult:
    """I3: the signer must consume the RNG at least once per signature.

    FIPS 204 draws rnd once per signature; the rejection loop derives each y from
    rho'' and a counter, so RNG calls are not expected per attempt. Zero calls
    means a fixed or cached value.

    Args:
        injection: A working RNG control.

    Returns:
        The I3 result.

    Raises:
        SignerError: If the signer returns a non-bytes value.
    """
    stream = RngStream(b"i3", constant=False)
    injection.sign_with(PROBE_MESSAGE, stream)
    detail = {
        "calls": stream.calls,
        "bytes": stream.bytes_out,
        "note": "lower bound only: rejection-loop attempts cannot be observed "
        "from outside, and FIPS 204 does not draw randomness per attempt",
    }
    return TestResult(
        "rng_call_count", "instrumented", stream.calls >= 1, detail=detail
    )


def _skipped_instrumented(reason: str, detail: dict[str, Any]) -> list[TestResult]:
    names = ("rng_injection_available", "distinct_y_across_messages")
    first = TestResult(names[0], "instrumented", None, skipped=reason, detail=detail)
    rest = [
        _skip(names[1], "instrumented", f"skipped: {names[0]} unavailable"),
        _skip("rng_call_count", "instrumented", f"skipped: {names[0]} unavailable"),
        _skip("rng_consumption", "instrumented", f"skipped: {names[0]} unavailable"),
    ]
    return [first, *rest]


def run_instrumented(handle: SignerHandle, mode: str) -> list[TestResult]:
    """Run I1, I2, I3 and D5.

    Args:
        handle: The loaded signer.
        mode: Result of D1 ("deterministic", "hedged", "mixed").

    Returns:
        The four instrumented results (skipped ones carry the reason).

    Raises:
        SignerError: If the signer returns a non-bytes value.
    """
    injection, detail = probe_injection(handle)
    if injection is None:
        if mode == "deterministic":
            detail["note"] = (
                "D1 reports a deterministic signer: there may be no RNG to inject. "
                "This is permitted by FIPS 204 but the instrumented tests still "
                "cannot run, so the run is INCOMPLETE; D6 covers y reuse from output."
            )
        return _skipped_instrumented(detail["reason"], detail)
    i1 = TestResult("rng_injection_available", "instrumented", True, detail=detail)
    i2, stats = run_i2(injection)
    i3 = run_i3(injection)
    d5 = TestResult(
        "rng_consumption",
        "instrumented",
        stats["min_calls_per_signature"] >= 1,
        detail=stats,
    )
    return [i1, i2, i3, d5]


# --------------------------------------------------------------------------- #
# Signer loading                                                              #
# --------------------------------------------------------------------------- #


def _independent_verifier(
    seed_hex: str,
) -> tuple[Callable[[bytes, bytes], bool] | None, int | None, str]:
    try:
        from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import mldsa
    except ImportError as exc:
        return None, None, f"unavailable: ImportError: {exc}"
    try:
        private = mldsa.MLDSA87PrivateKey.from_seed_bytes(bytes.fromhex(seed_hex))
        public = private.public_key()
        raw = public.public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
    except (ValueError, AttributeError, UnsupportedAlgorithm) as exc:
        return None, None, f"unavailable: {type(exc).__name__}: {exc}"

    def verify(message: bytes, sig: bytes) -> bool:
        try:
            public.verify(sig, message)
        except InvalidSignature:
            return False
        return True

    return (
        verify,
        len(raw),
        "derived from the env seed via cryptography, not read from PQCSigner",
    )


def _import_pqc_signer() -> type:
    sys.dont_write_bytecode = True
    root = str(Path(__file__).resolve().parent.parent)
    if root not in sys.path:
        sys.path.insert(0, root)
    try:
        from harmos.lib.merkle import PQCSigner
    except ImportError as exc:
        raise SignerError(
            f"cannot import harmos.lib.merkle.PQCSigner: ImportError: {exc}"
        ) from exc
    return PQCSigner


def load_signer() -> SignerHandle:
    """Load PQCSigner from the environment seed and run a preflight signature.

    Assumptions about PQCSigner that could not be checked when this was written:
    it constructs without required arguments and `.sign(bytes)` returns bytes.
    Unblock if wrong: adapt this one function.

    Args:
        None.

    Returns:
        A SignerHandle.

    Raises:
        SignerError: If the key is missing, the class cannot be imported or built,
            or it violates the contract. No substitute key is ever used.
    """
    seed_hex = os.environ.get(KEY_ENV, "")
    if not seed_hex:
        raise SignerError(f"{KEY_ENV} is not set; refusing to substitute a key")
    key_source = "fixture" if seed_hex == FIXTURE_SEED_HEX else "environment"
    cls = _import_pqc_signer()
    required = [
        p.name
        for p in inspect.signature(cls).parameters.values()
        if p.default is p.empty
        and p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY)
    ]
    if required:
        raise SignerError(
            f"PQCSigner requires arguments {required}; this tool does not guess them"
        )
    try:
        signer = cls()
    except Exception as exc:
        raise SignerError(f"PQCSigner() raised {type(exc).__name__}: {exc}") from exc
    method = getattr(signer, "sign", None)
    if not callable(method):
        raise SignerError("PQCSigner has no callable sign()")

    def sign(message: bytes) -> bytes:
        return _as_bytes(method(message))

    verify, pk_len, note = _independent_verifier(seed_hex)
    if verify is not None and not verify(PROBE_MESSAGE, sign(PROBE_MESSAGE)):
        verify = None
        note = "disabled: PQCSigner signature did not verify under the derived key"
    return SignerHandle(sign, method, verify, pk_len, key_source, note)


# --------------------------------------------------------------------------- #
# Verdict, report                                                             #
# --------------------------------------------------------------------------- #


def decide(tests: list[TestResult]) -> tuple[str, str | None]:
    """Combine results into PASS, FAIL or INCOMPLETE.

    A skipped gating test yields INCOMPLETE, never PASS. A failure outranks it.

    Args:
        tests: All test results.

    Returns:
        (verdict, incomplete_reason or None).

    Raises:
        None.
    """
    gating = [t for t in tests if t.kind in GATING_KINDS]
    if any(t.passed is False for t in gating):
        return "FAIL", None
    skipped = [f"{t.name}: {t.skipped}" for t in gating if t.skipped is not None]
    if skipped:
        return "INCOMPLETE", "; ".join(skipped)
    return "PASS", None


def exit_code(verdict: str) -> int:
    """Map a verdict to the documented exit code.

    Args:
        verdict: "PASS", "FAIL" or "INCOMPLETE".

    Returns:
        0, 3 or 4.

    Raises:
        UsageError: For an unknown verdict.
    """
    codes = {"PASS": 0, "FAIL": 3, "INCOMPLETE": 4}
    if verdict not in codes:
        raise UsageError(f"unknown verdict {verdict!r}")
    return codes[verdict]


def _summary(tests: list[TestResult]) -> dict[str, int]:
    verdict_like = [t for t in tests if t.kind in ("verdict", "structural")]
    ran = [t for t in verdict_like if t.skipped is None]
    instrumented = [t for t in tests if t.kind == "instrumented"]
    return {
        "verdict_tests_run": len(ran),
        "verdict_tests_passed": sum(1 for t in ran if t.passed is True),
        "diagnostics_run": sum(
            1 for t in tests if t.kind == "diagnostic" and t.skipped is None
        ),
        "instrumented_run": sum(1 for t in instrumented if t.skipped is None),
        "instrumented_skipped": sum(1 for t in instrumented if t.skipped is not None),
    }


def _provider() -> str:
    try:
        return f"cryptography {metadata.version('cryptography')}"
    except metadata.PackageNotFoundError:
        return "cryptography unknown"


def build_report(
    *,
    count: int,
    handle: SignerHandle,
    mode: str,
    layout: dict[str, Any] | None,
    layout_error: str | None,
    tests: list[TestResult],
) -> dict[str, Any]:
    """Assemble the e4/v3 report.

    Args:
        count: Number of signatures analysed.
        handle: The signer used.
        mode: Result of D1.
        layout: Verified layout block, or None.
        layout_error: Why the layout is unverified, if it is.
        tests: All test results in report order.

    Returns:
        The report dictionary.

    Raises:
        None.
    """
    verdict, reason = decide(tests)
    verified = (
        layout
        if layout is not None
        else {"layout": "unverified", "error": layout_error}
    )
    stamp = datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
    return {
        "report_version": REPORT_VERSION,
        "generated_at": stamp,
        "count": count,
        "signer": {
            "provider": _provider(),
            "key_source": handle.key_source,
            "signing_mode": mode,
            "verification": handle.verify_note,
        },
        "parameters_verified": verified,
        "tests": [t.as_dict() for t in tests],
        "verdict": verdict,
        "incomplete_reason": reason,
        "summary": _summary(tests),
    }


def _status(test: dict[str, Any]) -> str:
    if test["skipped"] is not None:
        return "SKIP"
    if test["passed"] is None:
        return "INFO"
    return "PASS" if test["passed"] else "FAIL"


def format_report(report: dict[str, Any]) -> str:
    """Render the report for humans.

    Args:
        report: A report from build_report.

    Returns:
        Multi-line text.

    Raises:
        None.
    """
    signer = report["signer"]
    lines = [
        f"E4 nonce analysis  {report['report_version']}  {report['generated_at']}",
        f"signatures: {report['count']}   key_source: {signer['key_source']}"
        f"   signing_mode: {signer['signing_mode']}",
        f"layout: {report['parameters_verified'].get('layout')}",
        "",
    ]
    for test in report["tests"]:
        lines.append(f"[{_status(test)}] {test['name']} ({test['kind']})")
        if test["skipped"] is not None:
            lines.append(f"      skipped: {test['skipped']}")
        for key, value in test["detail"].items():
            lines.append(f"      {key}: {json.dumps(value, sort_keys=True)}")
    lines.append("")
    lines.append(f"summary: {json.dumps(report['summary'], sort_keys=True)}")
    if report["incomplete_reason"]:
        lines.append(f"incomplete_reason: {report['incomplete_reason']}")
    lines.append(f"VERDICT: {report['verdict']}")
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# Real run                                                                    #
# --------------------------------------------------------------------------- #


def _layout_or_error() -> tuple[dict[str, Any] | None, str | None]:
    try:
        return verify_layout(), None
    except LayoutError as exc:
        return None, str(exc)


def _calibrate(handle: SignerHandle) -> float:
    scratch = Accumulator()
    start = time.perf_counter()
    for i in range(CALIBRATION_SIGS):
        scratch.add(handle.sign(message_for(b"calib", i)))
    return (time.perf_counter() - start) / CALIBRATION_SIGS


def run_real(count: int, *, instrumented: bool) -> dict[str, Any]:
    """Sign `count` distinct messages, analyse, and build the report.

    Args:
        count: Number of signatures, already range-checked.
        instrumented: Whether to attempt the instrumented tests.

    Returns:
        The report dictionary.

    Raises:
        E4Error: On signer, layout or usage problems.
    """
    layout, layout_error = _layout_or_error()
    handle = load_signer()
    mode, distinct = signing_mode(handle.sign)
    per_sig = _calibrate(handle)
    estimate = per_sig * (count + 4 * I2_MESSAGES)
    long_run = estimate > LONG_RUN_SECONDS
    if long_run:
        _err(f"estimated runtime about {estimate:.0f} s for {count} signatures")
    acc = Accumulator()
    step = max(1, count // 10)
    for i in range(count):
        acc.add(handle.sign(message_for(b"main", i)))
        if long_run and i and i % step == 0:
            _err(f"progress {i}/{count}")
    tests = [
        _v1(acc, handle.pk_len, handle.verify_note),
        _v2(acc),
        _v3(acc, layout_error),
        _v4(acc, layout_error),
        _v5(acc),
        _s1(acc, layout, layout_error),
        _d1(mode, distinct),
        _d2(acc),
        _d3(acc),
        _d4(acc),
        _d6(acc),
    ]
    if instrumented:
        tests.extend(run_instrumented(handle, mode))
    else:
        tests.extend(_skipped_instrumented("disabled by --no-instrumented", {}))
    return build_report(
        count=count,
        handle=handle,
        mode=mode,
        layout=layout,
        layout_error=layout_error,
        tests=tests,
    )


# --------------------------------------------------------------------------- #
# Self-test                                                                   #
# --------------------------------------------------------------------------- #


class _Checker:
    def __init__(self) -> None:
        self.total = 0
        self.failures: list[str] = []

    def check(self, what: str, condition: bool) -> None:
        self.total += 1
        if condition:
            _out(f"  ok  {what}")
        else:
            _out(f"  FAIL  {what}")
            self.failures.append(what)


def _synth_signature(label: bytes, index: int) -> bytes:
    material = hashlib.shake_256(label + index.to_bytes(8, "big")).digest(
        C_TILDE_LEN + Z_LEN + 64
    )
    extra = material[C_TILDE_LEN + Z_LEN :]
    positions = [
        sorted({extra[p * 4 + q] for q in range(extra[p * 4 + 3] % 4)})
        for p in range(K)
    ]
    return material[: C_TILDE_LEN + Z_LEN] + encode_hint(positions)


def _population(label: bytes, count: int) -> list[bytes]:
    return [_synth_signature(label, i) for i in range(count)]


def _acc_from(sigs: list[bytes]) -> Accumulator:
    acc = Accumulator()
    for sig in sigs:
        acc.add(sig)
    return acc


def _with_hint(sig: bytes, hint: bytes) -> bytes:
    return sig[: C_TILDE_LEN + Z_LEN] + hint


def _fake_signature(
    key: bytes, rnd: bytes, message: bytes, *, reuse_bug: bool
) -> bytes:
    mu = hashlib.shake_256(key + message).digest(64)
    seed_y = rnd if reuse_bug else key + rnd + mu
    raw = hashlib.shake_256(b"y" + seed_y).digest(3 * Z_COEFFS)
    noise = hashlib.shake_256(mu).digest(Z_COEFFS)
    span = (1 << 20) - 2000
    words = [
        1000
        + int.from_bytes(raw[3 * i : 3 * i + 3], "big") % span
        + noise[i] % 241
        - 120
        for i in range(Z_COEFFS)
    ]
    c_tilde = hashlib.shake_256(key + rnd + mu + b"c").digest(C_TILDE_LEN)
    hint = encode_hint([[mu[p]] for p in range(K)])
    return c_tilde + pack_words(words) + hint


class _FakeSigner:
    """Pure-Python signer stand-in with a selectable randomness source."""

    def __init__(self, source: str, *, reuse_bug: bool = False) -> None:
        self.source = source
        self.reuse_bug = reuse_bug
        self.key = b"self-test-key"
        self.counter = 0

    def _native(self) -> bytes:
        self.counter += 1
        return hashlib.shake_256(b"native" + self.counter.to_bytes(8, "big")).digest(32)

    def sign(self, message: bytes) -> bytes:
        rnd = os.urandom(32) if self.source == "python" else self._native()
        return _fake_signature(self.key, rnd, message, reuse_bug=self.reuse_bug)

    def sign_kw(self, message: bytes, rnd: bytes | None = None) -> bytes:
        value = self._native() if rnd is None else rnd
        return _fake_signature(self.key, value, message, reuse_bug=self.reuse_bug)


def _length_verify(message: bytes, sig: bytes) -> bool:
    return len(sig) == SIG_LEN and bool(message)


def _fake_handle(fake: _FakeSigner, *, kwarg_form: bool = False) -> SignerHandle:
    method = fake.sign_kw if kwarg_form else fake.sign
    return SignerHandle(fake.sign, method, _length_verify, None, "fixture", "stub")


def _constant_stub(message: bytes) -> bytes:
    return b"constant:" + FIXED_MESSAGE[:4] + bytes(len(message) * 0)


class _VaryingStub:
    def __init__(self, distinct_values: int) -> None:
        self.calls = 0
        self.distinct_values = distinct_values

    def __call__(self, message: bytes) -> bytes:
        self.calls += 1
        return message + (self.calls % self.distinct_values).to_bytes(2, "big")


def _self_test_controls(ck: _Checker, clean: list[bytes]) -> None:
    acc = _acc_from(clean)
    ck.check(
        "control: V1 passes on clean 4627-byte streams",
        _v1(acc, PK_LEN, "t").passed is True,
    )
    ck.check("control: V2 passes on distinct signatures", _v2(acc).passed is True)
    ck.check("control: V5 passes on clean streams", _v5(acc).passed is True)
    ck.check(
        "control: V3 passes on hash-derived c_tilde", _v3(acc, None).passed is True
    )
    ck.check("control: V4 passes on well-formed hints", _v4(acc, None).passed is True)
    ck.check("control: S1 passes", _s1(acc, verify_layout(), None).passed is True)
    cross = encode_hint([[200], [3], [], [0, 255], [], [], [], [9]])
    ck.check(
        "control: hint restart across polynomials and position 0 accepted",
        check_hint(cross) is None,
    )
    ck.check(
        "control: V3 refuses below 400 signatures",
        _v3(_acc_from(clean[:300]), None).skipped is not None,
    )


def _self_test_detectors(ck: _Checker, clean: list[bytes]) -> None:
    short = [*clean[:299], clean[300][:4626]]
    ck.check(
        "V1 fires on a 4626-byte signature",
        _v1(_acc_from(short), PK_LEN, "t").passed is False,
    )
    ck.check(
        "V1 fires on a wrong public-key length",
        _v1(_acc_from(clean), 2591, "t").passed is False,
    )
    dup = [*clean[:299], clean[0]]
    ck.check("V2 fires on a duplicated signature", _v2(_acc_from(dup)).passed is False)
    masked = [bytes(b & 0x0F for b in s[:C_TILDE_LEN]) + s[C_TILDE_LEN:] for s in clean]
    ck.check(
        "V3 fires on c_tilde masked to 0x0F",
        _v3(_acc_from(masked), None).passed is False,
    )
    desc = encode_hint([[], [], [], [], [], [], [], []])
    desc_bad = bytearray(desc)
    desc_bad[0], desc_bad[1] = 10, 5
    for poly in range(K):
        desc_bad[OMEGA + poly] = 2
    ck.check(
        "V4 fires on descending indices (check_hint)",
        check_hint(bytes(desc_bad)) is not None,
    )
    acc_desc = _acc_from([_with_hint(clean[0], bytes(desc_bad)), *clean[1:20]])
    ck.check(
        "V4 fires on descending indices (end to end)",
        _v4(acc_desc, None).passed is False,
    )
    over = bytearray(H_LEN)
    over[OMEGA] = 76
    ck.check("V4 fires on 76 hints with omega=75", check_hint(bytes(over)) is not None)
    pad = bytearray(encode_hint([[1, 2], [], [], [], [], [], [], []]))
    pad[50] = 7
    ck.check("V4 fires on non-zero padding", check_hint(bytes(pad)) is not None)
    acc_pad = _acc_from([_with_hint(clean[0], bytes(pad)), *clean[1:20]])
    ck.check(
        "V4 padding violation fails end to end", _v4(acc_pad, None).passed is False
    )
    stuck = [s[:100] + b"\x42" + s[101:] for s in clean]
    ck.check(
        "V5 fires on a constant byte position", _v5(_acc_from(stuck)).passed is False
    )


def _self_test_diagnostics(ck: _Checker, clean: list[bytes]) -> None:
    mode_c, _ = signing_mode(_constant_stub)
    ck.check("D1 on a constant stub reports deterministic", mode_c == "deterministic")
    mode_v, _ = signing_mode(_VaryingStub(1000))
    ck.check("D1 on a varying stub reports hedged", mode_v == "hedged")
    mode_m, _ = signing_mode(_VaryingStub(2))
    ck.check("D1 on a two-valued stub reports mixed", mode_m == "mixed")
    acc = _acc_from(clean)
    frac = _d3(acc).detail["mean_fraction"]
    ck.check("D3 on clean data is within 0.4..0.6", 0.4 <= frac <= 0.6)
    masked = [bytes(b & 0x0F for b in s) for s in clean]
    entropy = _d4(_acc_from(masked)).detail["entropy_bits"]
    ck.check("D4 on masked bytes is well below 8.0", entropy < 5.0)
    ck.check("D2 on uniform z is small", _d2(acc).detail["max_deviation_pct"] < 3.0)
    base = [1000 + (i * 7919) % 900000 for i in range(Z_COEFFS)]
    shared_a = bytes(C_TILDE_LEN) + pack_words(base) + bytes(H_LEN)
    shared_b = (
        bytes(C_TILDE_LEN)
        + pack_words([w + (i % 200) - 100 for i, w in enumerate(base)])
        + bytes(H_LEN)
    )
    ck.check(
        "D6 detects a shared masking vector",
        find_reused_y([shared_a, shared_b]) == [(0, 1)],
    )
    ck.check(
        "D6 stays quiet on independent signatures", find_reused_y(clean[:100]) == []
    )


def _self_test_logic(ck: _Checker, clean: list[bytes]) -> None:
    crit = chi_square_critical(V3_DF, V3_ALPHA)
    ck.check(
        "chi-square critical value is derived, 320 < x < 340", 320.0 < crit < 340.0
    )
    ok = TestResult("a", "verdict", True)
    bad = TestResult("b", "verdict", False)
    skipped = TestResult("c", "instrumented", None, skipped="why")
    ck.check("decide: all passed gives PASS", decide([ok])[0] == "PASS")
    ck.check(
        "decide: a skipped gating test gives INCOMPLETE, never PASS",
        decide([ok, skipped])[0] == "INCOMPLETE",
    )
    ck.check("decide: a failure gives FAIL", decide([ok, bad, skipped])[0] == "FAIL")
    ck.check(
        "exit codes are 0 / 3 / 4",
        (exit_code("PASS"), exit_code("FAIL"), exit_code("INCOMPLETE")) == (0, 3, 4),
    )
    try:
        verify_layout(omega=74)
        layout_caught = False
    except LayoutError:
        layout_caught = True
    ck.check("layout mismatch is detected", layout_caught)
    acc = _acc_from(clean)
    gated = [_v3(acc, "x"), _v4(acc, "x"), _s1(acc, None, "x")]
    ck.check("layout failure skips V3, V4 and S1", all(t.skipped for t in gated))
    ck.check("count parser rejects 100 with the range shown", _count_message(100))
    ck.check("count parser rejects non-integers", _count_message("abc"))


SELF_TEST_POPULATION = 500


def _count_message(text: int | str) -> str:
    """Judge a --count value without ever raising or printing.

    bool is rejected first because isinstance(True, int) is True in Python, so a
    plain range check would treat True as the integer 1 (or, with a lower bound
    of 1, silently accept it). A flag value of True is a type error, not a count.

    Args:
        text: The candidate value, normally an int from argparse or a str.

    Returns:
        An empty string when acceptable, otherwise a deterministic refusal message.

    Raises:
        None.
    """
    bounds = f"between {COUNT_MIN} and {COUNT_MAX} inclusive"
    if isinstance(text, bool):
        return f"--count must be an integer, not bool ({text!r}); valid: {bounds}"
    if isinstance(text, str):
        stripped = text.strip()
        try:
            value = int(stripped, 10)
        except ValueError:
            return f"--count {text[:40]!r} is not an integer; valid: {bounds}"
        if "_" in stripped:
            return f"--count {text[:40]!r} is not an integer; valid: {bounds}"
    elif isinstance(text, int):
        value = text
    else:
        return f"--count must be an integer, got type {type(text).__name__}"
    if COUNT_MIN <= value <= COUNT_MAX:
        return ""
    if value.bit_length() < 64:
        shown = str(value)
    else:
        shown = "an integer with more than 19 digits"
    return f"--count must be {bounds} (min {COUNT_MIN}, max {COUNT_MAX}); got {shown}"


def self_test() -> int:
    """Run every self-test helper and report.

    The population is 500 because the helpers index clean[300] and the V3
    control needs at least 400 signatures (V3_MIN_COUNT).

    Args:
        None.

    Returns:
        0 when every check passed, 1 otherwise.

    Raises:
        None.
    """
    ck = _Checker()
    clean = _population(b"clean", SELF_TEST_POPULATION)
    steps = (
        _self_test_controls,
        _self_test_detectors,
        _self_test_diagnostics,
        _self_test_logic,
    )
    for step in steps:
        try:
            step(ck, clean)
        except Exception as exc:
            ck.failures.append(f"{step.__name__} raised {type(exc).__name__}: {exc}")
    _out(f"self-test: {ck.total} checks, {len(ck.failures)} failed")
    if ck.failures:
        _out("SELF-TEST FAILED")
        for reason in ck.failures:
            _out(f"  - {reason}")
        return 1
    _out("SELF-TEST PASSED - every verdict test fires in both directions")
    return 0


class _Parser(argparse.ArgumentParser):
    """ArgumentParser whose usage errors exit 1, as the spec requires."""

    def error(self, message: str) -> NoReturn:
        """Write usage and the error to stderr, then exit 1 (not argparse's 2).

        Args:
            message: The argparse error text.

        Returns:
            Never returns.

        Raises:
            SystemExit: Always, with code 1.
        """
        self.exit(1, f"{self.format_usage()}{self.prog}: error: {message}\n")


def _build_parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog="nonce_analysis.py",
        description="E4: al-Kindi style statistical audit of the ML-DSA-87 signer.",
    )
    parser.add_argument("--self-test", action="store_true", help="run the self-test")
    parser.add_argument(
        "--count",
        type=int,
        default=COUNT_DEFAULT,
        help=f"signatures to analyse ({COUNT_MIN}..{COUNT_MAX})",
    )
    parser.add_argument("--json", action="store_true", help="JSON on stdout")
    parser.add_argument("--report", metavar="PATH", default=None, help="write JSON")
    parser.add_argument("--list-tests", action="store_true", help="list tests")
    parser.add_argument(
        "--no-instrumented",
        action="store_true",
        help="skip instrumented tests (verdict becomes INCOMPLETE, exit 4)",
    )
    return parser


def _report_path_problem(path: str) -> str:
    target = Path(path)
    parent = target.parent
    if not parent.is_dir():
        return f"error: --report {path}: parent directory {parent} does not exist"
    if target.is_dir():
        return f"error: --report {path}: path is a directory"
    if not os.access(parent, os.W_OK):
        return f"error: --report {path}: directory {parent} is not writable"
    return ""


def _write_report(path: str, payload: str) -> str:
    try:
        target = Path(path)
        target.write_text(payload + "\n", encoding="utf-8")
        target.chmod(0o644)
    except OSError as exc:
        return (
            f"error: cannot write report {path}: {type(exc).__name__} errno={exc.errno}"
        )
    return ""


def _enforce_no_instrumented(report: dict[str, Any], disabled: bool) -> dict[str, Any]:
    if disabled and report["verdict"] == "PASS":
        report["verdict"] = "INCOMPLETE"
        report["incomplete_reason"] = "instrumented tests disabled by --no-instrumented"
    return report


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point.

    Args:
        argv: Argument list, or None to use sys.argv.

    Returns:
        0 pass, 1 usage or internal error, 3 a gating test failed, 4 INCOMPLETE.

    Raises:
        SystemExit: From argparse for --help (0) or a usage error (1).
    """
    args = _build_parser().parse_args(argv)
    if args.self_test:
        return self_test()
    if args.list_tests:
        for test_id, name, kind, description in TEST_CATALOG:
            _out(f"{test_id}  {name}  {kind}  {description}")
        return 0
    refusal = _count_message(args.count)
    if refusal:
        _err(refusal)
        return 1
    if args.report is not None:
        problem = _report_path_problem(args.report)
        if problem:
            _err(problem)
            return 1
    try:
        report = run_real(args.count, instrumented=not args.no_instrumented)
        report = _enforce_no_instrumented(report, args.no_instrumented)
        payload = json.dumps(report, indent=2, sort_keys=True)
        if args.json:
            _out(payload)
            _err(format_report(report))
        else:
            _out(format_report(report))
        if args.report is not None:
            failure = _write_report(args.report, payload)
            if failure:
                _err(failure)
                return 1
        return exit_code(report["verdict"])
    except E4Error as exc:
        _err(f"error: {type(exc).__name__}: {exc}")
        return 1
    except Exception as exc:
        _err(f"internal error: {type(exc).__name__}: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
