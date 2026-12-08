"""First-box experiment harness test — the runner executes and reports
finite, structured measurements on the actual operator (small n for speed).
The MEASURED VERDICT (contraction or not) is a finding, not an assertion;
this test only freezes that the experiment runs and reports honestly.
"""
import importlib.util
from pathlib import Path


def _load():
    p = Path(__file__).resolve().parents[1] / "dev" / "kun" / "k6_first_box_experiment.py"
    spec = importlib.util.spec_from_file_location("first_box", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_first_box_runner_executes_and_reports():
    m = _load()
    r = m.run_experiment(n=4)
    assert isinstance(r, dict)
    for key in ("sigma_max", "spectral_radius", "route_a_contraction_P_I",
                "order_preserving_global", "negative_entries"):
        assert key in r, f"missing measurement: {key}"
    assert r["sigma_max"] >= 0.0
    assert isinstance(r["route_a_contraction_P_I"], bool)
