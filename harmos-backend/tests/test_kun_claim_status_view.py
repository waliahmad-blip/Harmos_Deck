"""The KUN claim-status view must not be able to invent a status.

Source-level pins: it calls the endpoint through the one fetch authority
(api.ts), it contains NO raw fetch(), and the status cell binds {row.status}
verbatim rather than a local literal.
"""
import pathlib

FE = pathlib.Path(__file__).resolve().parents[1].parent / "harmos-frontend-v2"
VIEW = FE / "src" / "routes" / "KunClaims.svelte"
APP = FE / "src" / "App.svelte"


def test_view_exists_and_calls_the_endpoint_through_api_ts():
    assert VIEW.exists()
    t = VIEW.read_text(encoding="utf-8")
    assert "/v1/kun/claim-status" in t
    assert "api.request" in t
    assert "fetch(" not in t


def test_view_renders_the_status_verbatim():
    t = VIEW.read_text(encoding="utf-8")
    assert "{row.status}" in t
    assert "{row.verifier_gate" in t
    assert "{data.disclaimer}" in t


def test_screen_is_registered_in_the_lazy_map():
    a = APP.read_text(encoding="utf-8")
    assert "KunClaims.svelte" in a
    assert "kunclaims:" in a
