import dataclasses
import math
import random

import pytest

from harmos.lib.kun import fri
from harmos.lib.kun.raw_config import (
    CURRENT_BATCHING,
    CURRENT_RAW,
    BatchingConfig,
    HARMOS_FP,
    RawFriConfig,
)


def test_raw_config_rejects_grinding_credit():
    with pytest.raises(ValueError):
        RawFriConfig(256, 16, 16, 51, grinding_bits=24)


def test_raw_config_rejects_domain_smaller_than_blowup_times_degree():
    with pytest.raises(ValueError):
        RawFriConfig(128, 16, 16, 51)


def test_raw_config_challenge_alphabet_and_fs_arithmetic():
    assert abs(CURRENT_RAW.challenge_alphabet_bits() - 31.584962501169027) < 1e-12
    expected_fs = 31.584962501169027 - math.log2(51)
    assert abs(CURRENT_RAW.fs_bits() - expected_fs) < 1e-12
    assert CURRENT_RAW.proximity_bits() is None
    with pytest.raises(NotImplementedError):
        CURRENT_RAW.total_bits()


def test_batching_challenge_space_is_separate():
    assert abs(CURRENT_BATCHING.challenge_bits_exact() - 340.875531561941898) < 1e-9
    assert CURRENT_BATCHING.challenge_bits_floor() == 340
    assert BatchingConfig().challenge_bits_floor() == 340


def test_prove_configured_accepts_low_degree_and_verifies():
    evals = fri.poly_evals([1, 2, 3, 5], 256)
    proof = fri.prove_configured(evals, CURRENT_RAW)
    assert fri.verify_configured(proof, CURRENT_RAW)


def test_prove_configured_rejects_random_vector():
    random.seed(7)
    evals = [random.randrange(HARMOS_FP) for _ in range(256)]
    with pytest.raises(ValueError):
        fri.prove_configured(evals, CURRENT_RAW)


def test_verify_configured_rejects_query_count_mismatch():
    evals = fri.poly_evals([1, 2, 3, 5], 256)
    proof = fri.prove_configured(evals, CURRENT_RAW)
    shortened = dataclasses.replace(proof, queries=proof.queries[:-1])
    assert not fri.verify_configured(shortened, CURRENT_RAW)


def test_verify_configured_rejects_wrong_domain_config():
    evals = fri.poly_evals([1, 2, 3, 5], 256)
    proof = fri.prove_configured(evals, CURRENT_RAW)
    other = RawFriConfig(128, 8, 16, 51)
    assert not fri.verify_configured(proof, other)


def test_unbiased_query_index_is_deterministic_and_in_range():
    seed = fri._sha(b"test")
    first = fri._unbiased_query_index(seed, 0, 256)
    assert first == fri._unbiased_query_index(seed, 0, 256)
    assert 0 <= first < 256
