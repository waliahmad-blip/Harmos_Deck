# -*- coding: utf-8 -*-
"""ACVP harness — controls."""
from __future__ import annotations

import json

import pytest

from harmos.services.acvp_harness import AcvpError, load_vectors, run


def test_1_load_refuses_a_missing_file(tmp_path):
    with pytest.raises(AcvpError, match="not found"):
        load_vectors(str(tmp_path / "absent.json"))


def test_2_load_refuses_a_malformed_file(tmp_path):
    p = tmp_path / "bad.json"
    p.write_text("{not json", encoding="utf-8")
    with pytest.raises(AcvpError, match="unreadable"):
        load_vectors(str(p))


def test_3_load_refuses_a_file_without_test_groups(tmp_path):
    p = tmp_path / "no_groups.json"
    p.write_text(json.dumps({"foo": "bar"}), encoding="utf-8")
    with pytest.raises(AcvpError, match="testGroups"):
        load_vectors(str(p))


def test_4_run_refuses_an_unsupported_algorithm(tmp_path):
    p = tmp_path / "v.json"
    p.write_text(json.dumps({"testGroups": []}), encoding="utf-8")
    with pytest.raises(AcvpError, match="unsupported"):
        run(str(p), "RSA")
