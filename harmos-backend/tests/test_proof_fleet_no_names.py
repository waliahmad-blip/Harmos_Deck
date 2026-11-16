"""The public proof summary never names a model or a model host (front-facing rule)."""

from types import SimpleNamespace

from harmos.services import proof_service

TAGS = {"models": [
    {"name": "alpha-model:latest", "size": 1, "details": {"family": "alpha", "parameter_size": "7B"}},
    {"name": "beta-model:8b", "size": 2, "details": {"family": "beta", "parameter_size": "8B"}},
]}


def test_fleet_reports_a_count_only(monkeypatch):
    monkeypatch.setattr(proof_service.httpx, "get",
                        lambda *a, **k: SimpleNamespace(json=lambda: TAGS))
    field = proof_service._model_fleet()
    assert field["source"] == "live"
    assert field["value"] == {"count": 2}
    for word in ("alpha", "beta", "7B", "8B", "latest", "models"):
        assert word not in str(field)


def test_unreachable_host_is_named_without_its_address(monkeypatch):
    def boom(*a, **k):
        raise OSError("connection refused")
    monkeypatch.setattr(proof_service.httpx, "get", boom)
    field = proof_service._model_fleet()
    assert field["value"] is None
    assert "127.0.0.1" not in str(field) and "11434" not in str(field)
