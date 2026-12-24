"""POST /v1/auth/sessions/revoke-others: revoke every OTHER session, keep the current one."""
import asyncio
import time

from harmos.api.v1 import auth as A


def _sess(sid, tid, jti, now):
    return A.ActiveSession(sid, tid, jti, "127.0.0.1", "pytest", now, now, now + 3600)


def test_revoke_others_keeps_current_session(monkeypatch):
    now = time.time()
    s1 = _sess("sid1", "t1", "jti-1", now)
    s2 = _sess("sid2", "t1", "jti-2", now)
    s3 = _sess("sid3", "t1", "jti-3", now)
    s4 = _sess("sid4", "t2", "jti-4", now)
    for s in (s1, s2, s3, s4):
        monkeypatch.setitem(A.SESSIONS_DB, s.session_id, s)
    monkeypatch.setattr(A, "extract_bearer_token", lambda req: "tok")
    monkeypatch.setattr(A, "decode_token", lambda tok: {"jti": "jti-1"})

    async def _noop_save(s):
        return None
    monkeypatch.setattr(A.identity_store, "save_session", _noop_save)

    calls = []
    monkeypatch.setattr(A.token_registry, "revoke_jti", lambda jti, exp: calls.append(jti))

    res = asyncio.run(A.revoke_other_sessions(None, {"tenant_id": "t1"}))
    assert res["status"] == "success"
    assert res["revoked"] == 2
    assert s1.is_revoked is False, "the caller's own session must survive"
    assert s2.is_revoked is True and s3.is_revoked is True
    assert s4.is_revoked is False, "another tenant must be untouched"
    assert sorted(calls) == ["jti-2", "jti-3"]


def test_revoke_others_requires_an_identifiable_session(monkeypatch):
    monkeypatch.setattr(A, "extract_bearer_token", lambda req: "tok")
    monkeypatch.setattr(A, "decode_token", lambda tok: None)
    try:
        asyncio.run(A.revoke_other_sessions(None, {"tenant_id": "t1"}))
        raise AssertionError("must refuse when the current session is unknown")
    except Exception as exc:
        assert "Cannot identify the current session" in str(exc)
