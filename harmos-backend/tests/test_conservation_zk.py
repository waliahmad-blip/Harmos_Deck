"""Conservation circuit: a false total must not pass as balanced."""
import json

import pytest

from harmos.provers.ezkl_engine import COMPILED, PK, SRS, VK, prove, verify

pytestmark = pytest.mark.skipif(
    not all(p.exists() for p in (COMPILED, VK, PK, SRS)),
    reason="ZK artefacts absent: pk.key, kzg.srs and the compiled circuit are gitignored",
)

AMOUNTS = [10.5, 20.25, 5.0, 4.25]


def test_balanced_batch_proves_and_balances(tmp_path):
    result = prove(AMOUNTS, 40.0, tmp_path / "balanced.json")
    assert result.verified is True
    assert result.residual == "0"
    assert result.balanced is True


def test_unbalanced_batch_proves_but_does_not_balance(tmp_path):
    result = prove(AMOUNTS, 41.0, tmp_path / "unbalanced.json")
    assert result.verified is True
    assert result.residual == "-1"
    assert result.balanced is False


def test_tampered_proof_is_not_accepted(tmp_path):
    path = tmp_path / "tampered.json"
    assert prove(AMOUNTS, 40.0, path).balanced is True
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["proof"][0] = "00" * 32
    path.write_text(json.dumps(payload), encoding="utf-8")
    try:
        result = verify(path)
    except Exception:
        return  # rejected loudly, which is also a rejection
    assert result.balanced is False
