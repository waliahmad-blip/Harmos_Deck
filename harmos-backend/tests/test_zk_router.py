# Router behaviour only: EZKL itself is not exercised here.
import pytest

from harmos.services.zk_router import EZKL, ENGINES, ZkEngineUnavailable, select_engine


def test_ezkl_is_declared_not_post_quantum():
    assert EZKL.curve == "BN254"
    assert EZKL.post_quantum is False


def test_registry_holds_ezkl_under_its_own_name():
    assert ENGINES["ezkl"] is EZKL


def test_unknown_engine_is_refused():
    with pytest.raises(ZkEngineUnavailable, match="unknown zk engine"):
        select_engine("nope")


def test_unavailable_engine_names_what_is_missing():
    if EZKL.available:
        assert select_engine("ezkl") is EZKL
        return
    with pytest.raises(ZkEngineUnavailable) as caught:
        select_engine("ezkl")
    assert "missing" in str(caught.value)


def test_engine_module_resolves_to_the_implementation():
    from harmos.services.zk_router import engine_module

    if not EZKL.available:
        with pytest.raises(ZkEngineUnavailable):
            engine_module("ezkl")
        return
    module = engine_module("ezkl")
    assert callable(module.prove)
    assert callable(module.verify)
