# -*- coding: utf-8 -*-
"""Live Verification Test Suite for Harmos Phase 4 Track A — Security & Data Core.

Exercises the durable identity plane end-to-end against a live app:

  IDENTITY     register → login → /me → sessions → logout
  PERSISTENCE  DB rows written → memory wiped → hydrate → login still works
  API KEYS     issue → authenticate via X-Harmos-API-Key → revoke → rotate
  MFA          setup → TOTP verify → login gate → disable
  PASSWORDS    change-password → reset request/confirm guards
  RBAC/MISC    permissions introspection, elevation guard, rate-limit wiring

Run:  rm -f /tmp/harmos_phase4a_test.db && PYTHONPATH=src python3 test_phase4a_live.py
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

os.environ.setdefault("USE_SQLITE", "1")
os.environ.setdefault("SQLITE_PATH", "/tmp/harmos_phase4a_test.db")
os.environ.setdefault("ALLOW_PLAN_SELF_SELECT", "1")  # dev drill: legacy plan self-select

from httpx import ASGITransport, AsyncClient

from harmos.main import app

PASS = 0
FAIL = 0


def check(label: str, ok: bool, detail: str = "") -> None:
    global PASS, FAIL
    if ok:
        PASS += 1
        print(f"  ✓ {label}")
    else:
        FAIL += 1
        print(f"  ✗ {label}  {detail}")


DB_PATH = "/tmp/harmos_phase4a_test.db"
USER1 = {"email": "tracka-operator@harmos.dev", "password": "Str0ng!Passw0rd#2026", "plan": "team"}
USER2 = {"email": "tracka-auditor@harmos.dev", "password": "An0ther!Str0ng#Key42"}


async def main() -> int:
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    # ASGITransport skips lifespan events — create tables + hydrate explicitly.
    from harmos import models  # noqa: F401 — registers all tables on Base
    from harmos.database import Base, get_async_engine
    from harmos.models.identity import IDENTITY_TABLES
    from harmos.services.identity_service import identity_store
    from harmos.api.v1.auth import ADMIN_EMAIL, TOTPHelper

    async def _create() -> None:
        engine = get_async_engine()
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    await _create()
    await identity_store.hydrate()
    await identity_store.ensure_admin(ADMIN_EMAIL)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        print("=" * 72)
        print("HARMOS PHASE 4 TRACK A — SECURITY & DATA CORE LIVE TEST")
        print("=" * 72)

        # ── 0 · PLATFORM ─────────────────────────────────────────────
        print("\n[PLATFORM]")
        r = await c.get("/healthz")
        check("gateway healthy", r.status_code == 200 and r.json()["status"] == "HEALTHY", r.text[:200])
        check("identity tables registered", len(IDENTITY_TABLES) == 5, str(IDENTITY_TABLES))
        check(
            "all 5 identity table names",
            set(IDENTITY_TABLES) == {
                "identity_users", "identity_sessions", "identity_api_keys",
                "identity_audit_events", "identity_login_attempts",
            },
        )
        check("slowapi limiter wired", hasattr(app.state, "limiter"))
        check("identity store hydrated", identity_store.hydrated)
        check("identity store DB available", identity_store.db_available)

        # ── 1 · REGISTRATION ─────────────────────────────────────────
        print("\n[REGISTRATION]")
        r = await c.post("/v1/auth/register", json=USER1)
        check("register operator → 201", r.status_code == 201, r.text[:200])
        r = await c.post("/v1/auth/register", json=USER2)
        check("register auditor → 201", r.status_code == 201, r.text[:200])
        r = await c.post("/v1/auth/register", json=USER1)
        check("duplicate email → 409", r.status_code == 409, r.text[:200])
        r = await c.post("/v1/auth/register", json={"email": "weak@harmos.dev", "password": "short"})
        check("weak password → 422", r.status_code == 422, r.text[:200])
        check("admin seeded in memory", ADMIN_EMAIL in identity_store.tenants)

        # ── 2 · LOGIN / TOKENS ───────────────────────────────────────
        print("\n[LOGIN & TOKENS]")
        r = await c.post("/v1/auth/login", json={"email": USER1["email"], "password": "Wr0ng!Passw0rd#000"})
        check("wrong password → 401", r.status_code == 401, r.text[:200])
        r = await c.post("/v1/auth/login", json=USER1)
        check("operator login → 200", r.status_code == 200, r.text[:200])
        tok = r.json()
        check("token pair issued", bool(tok.get("access_token")) and bool(tok.get("refresh_token")))
        check("role echoed", tok.get("role") in ("Operator Tier", "team", "free") or bool(tok.get("role")))
        auth = {"Authorization": f"Bearer {tok['access_token']}"}
        r = await c.get("/v1/auth/me", headers=auth)
        me = r.json()
        check("/me with JWT", r.status_code == 200 and me["tenant_id"] == USER1["email"], r.text[:200])
        check("/me reports plan", me.get("plan") == "team")
        check("/me reports mfa disabled", me.get("mfa_enabled") is False)

        r = await c.post("/v1/auth/login", json={"email": ADMIN_EMAIL, "password": os.environ["HARMOS_TEST_ADMIN_PASSWORD"]})
        check("admin login → 200", r.status_code == 200, r.text[:200])
        admin_tok = r.json()
        check("admin plan is sovereign", admin_tok.get("plan") == "sovereign")
        admin_auth = {"Authorization": f"Bearer {admin_tok['access_token']}"}

        r = await c.get("/v1/auth/me")
        check("/me without token → 401", r.status_code == 401, r.text[:200])

        # ── 3 · REFRESH ROTATION (RTR) ───────────────────────────────
        print("\n[REFRESH ROTATION]")
        r = await c.post("/v1/auth/refresh", json={"refresh_token": tok["refresh_token"]})
        check("refresh → new pair", r.status_code == 200 and bool(r.json().get("access_token")), r.text[:200])
        r2 = await c.post("/v1/auth/refresh", json={"refresh_token": tok["refresh_token"]})
        check("refresh replay → 401", r2.status_code == 401, r2.text[:200])

        # ── 4 · SESSIONS ─────────────────────────────────────────────
        print("\n[SESSIONS]")
        # Second login → two sessions; revoke the FIRST one using the second
        # token (revoking our own current session would kill our own token).
        r = await c.post("/v1/auth/login", json=USER1)
        check("second login → 200", r.status_code == 200, r.text[:200])
        auth2 = {"Authorization": f"Bearer {r.json()['access_token']}"}
        r = await c.get("/v1/auth/sessions", headers=auth2)
        body = r.json()
        check("sessions listed (≥2)", r.status_code == 200 and body["total_active"] >= 2, r.text[:200])
        sid = body["sessions"][0]["session_id"]
        r = await c.delete(f"/v1/auth/sessions/{sid}", headers=auth2)
        check("revoke session → 200", r.status_code == 200, r.text[:200])
        sess_obj = identity_store.sessions.get(sid)
        check("session flagged revoked in store", bool(sess_obj and sess_obj.is_revoked))
        r = await c.post("/v1/auth/logout-all", headers=auth2)
        check("logout-all → 200", r.status_code == 200, r.text[:200])
        check(
            "all operator sessions revoked",
            all(s.is_revoked for s in identity_store.sessions.values() if s.tenant_id == USER1["email"]),
        )
        r = await c.post("/v1/auth/login", json=USER1)
        check("re-login after logout-all → 200", r.status_code == 200, r.text[:200])
        auth = {"Authorization": f"Bearer {r.json()['access_token']}"}

        # ── 5 · API KEYS (DB-validated) ──────────────────────────────
        print("\n[API KEYS]")
        r = await c.post("/v1/auth/api-keys", headers=admin_auth,
                         json={"label": "track-a-ci", "scopes": ["read"], "is_test": True})
        key_body = r.json()
        check("issue api key", r.status_code == 200 and bool(key_body.get("api_key")), r.text[:200])
        raw_key = key_body["api_key"]
        key_id = key_body["key_id"]
        check("key prefix harmos_test_", raw_key.startswith("harmos_test_"), raw_key[:24])

        key_header = {"X-Harmos-API-Key": raw_key}
        r = await c.get("/v1/auth/me", headers=key_header)
        check("auth via API key → 200", r.status_code == 200 and r.json()["tenant_id"] == ADMIN_EMAIL, r.text[:200])
        r = await c.get("/v1/auth/me", headers={"X-Harmos-API-Key": "harmos_live_forged_deadbeefdeadbeef"})
        check("forged API key → 401", r.status_code == 401, r.text[:200])
        r = await c.get("/v1/auth/me", headers={"X-Harmos-API-Key": "hrm_legacy_prefix_nope"})
        check("legacy-prefix key → 401", r.status_code == 401, r.text[:200])

        r = await c.get("/v1/auth/api-keys", headers=admin_auth)
        check("list api keys", r.status_code == 200 and len(r.json()) >= 1, r.text[:200])
        check("raw key never listed", all("raw_key" not in k for k in r.json()))

        r = await c.post(f"/v1/auth/api-keys/{key_id}/rotate", headers=admin_auth)
        rot = r.json()
        check("rotate api key", r.status_code == 200 and bool(rot.get("new_api_key")), r.text[:200])
        r = await c.get("/v1/auth/me", headers={"X-Harmos-API-Key": raw_key})
        check("old key dead after rotate → 401", r.status_code == 401)
        r = await c.get("/v1/auth/me", headers={"X-Harmos-API-Key": rot["new_api_key"]})
        check("rotated key live → 200", r.status_code == 200)

        r = await c.delete(f"/v1/auth/api-keys/{key_id}", headers=admin_auth)
        check("revoke api key → 200", r.status_code == 200, r.text[:200])
        r = await c.get("/v1/auth/me", headers={"X-Harmos-API-Key": rot["new_api_key"]})
        check("revoked key → 401", r.status_code == 401)

        # ── 6 · MFA LIFECYCLE ────────────────────────────────────────
        print("\n[MFA / TOTP]")
        r = await c.post("/v1/auth/mfa/setup", headers=auth)
        mfa = r.json()
        check("mfa setup → secret + 10 backup codes",
              r.status_code == 200 and bool(mfa.get("secret")) and len(mfa.get("backup_codes", [])) == 10,
              r.text[:200])
        check("otpauth url well-formed", mfa.get("otpauth_url", "").startswith("otpauth://totp/"))

        bad = await c.post("/v1/auth/mfa/verify", headers=auth, json={"code": "000000"})
        check("mfa verify wrong code → 400", bad.status_code == 400, bad.text[:200])
        good_code = TOTPHelper.generate_totp(mfa["secret"])
        r = await c.post("/v1/auth/mfa/verify", headers=auth, json={"code": good_code})
        check("mfa verify correct code → 200", r.status_code == 200, r.text[:200])

        r = await c.post("/v1/auth/login", json=USER1)
        check("login without mfa_code → 403", r.status_code == 403, r.text[:200])
        r = await c.post("/v1/auth/login", json={**USER1, "mfa_code": TOTPHelper.generate_totp(mfa["secret"])})
        check("login with mfa_code → 200", r.status_code == 200, r.text[:200])
        auth = {"Authorization": f"Bearer {r.json()['access_token']}"}

        r = await c.post("/v1/auth/mfa/recovery",
                         json={"email": USER1["email"], "recovery_code": mfa["backup_codes"][0]})
        check("mfa recovery code → emergency token", r.status_code == 200 and "emergency_access_token" in r.json(), r.text[:200])
        r = await c.post("/v1/auth/mfa/recovery",
                         json={"email": USER1["email"], "recovery_code": mfa["backup_codes"][0]})
        check("recovery code single-use → 401", r.status_code == 401, r.text[:200])

        r = await c.post("/v1/auth/mfa/disable", headers=auth, json={
            "password": USER1["password"], "code": TOTPHelper.generate_totp(mfa["secret"]),
        })
        check("mfa disable → 200", r.status_code == 200, r.text[:200])

        # ── 7 · RBAC INTROSPECTION & ELEVATION ───────────────────────
        print("\n[RBAC & ELEVATION]")
        r = await c.get("/v1/auth/permissions", headers=auth)
        check("permissions introspection", r.status_code == 200 and len(r.json()["effective_permissions"]) > 0, r.text[:200])
        r = await c.post("/v1/auth/elevate", headers=auth, json={
            "target_clearance": "TOP_SECRET", "reason": "track-a verification", "mfa_code": "123456",
        })
        check("elevation without MFA → 403", r.status_code == 403, r.text[:200])
        r = await c.get("/v1/auth/audit-log", headers=auth)
        check("audit log queryable", r.status_code == 200 and "chain_integrity_verified" in r.json(), r.text[:200])

        # ── 8 · PASSWORD LIFECYCLE ───────────────────────────────────
        print("\n[PASSWORD LIFECYCLE]")
        r = await c.post("/v1/auth/change-password", headers=auth, json={
            "old_password": USER1["password"], "new_password": "N3w!Str0nger#Passw0rd99",
        })
        check("change-password → 200", r.status_code == 200, r.text[:200])
        r = await c.post("/v1/auth/login", json=USER1)
        check("old password dead → 401", r.status_code == 401)
        r = await c.post("/v1/auth/login", json={"email": USER1["email"], "password": "N3w!Str0nger#Passw0rd99"})
        check("new password live → 200", r.status_code == 200, r.text[:200])

        r = await c.post("/v1/auth/password-reset/request", json={"email": USER1["email"]})
        check("reset request → 200 (no account leak)", r.status_code == 200, r.text[:200])
        r = await c.post("/v1/auth/password-reset/request", json={"email": "ghost@nowhere.dev"})
        check("reset for unknown → 200 (no leak)", r.status_code == 200)
        r = await c.post("/v1/auth/password-reset/confirm",
                         json={"token": "deadbeef" * 8, "new_password": "N3w!Str0nger#Passw0rd99"})
        check("reset confirm bogus token → 400", r.status_code == 400, r.text[:200])

        # ── 9 · PERSISTENCE ACROSS RESTART (the core Track A proof) ──
        print("\n[PERSISTENCE ACROSS RESTART]")
        stats_before = await identity_store.stats()
        check("users in DB ≥ 3 (2 users + admin)", stats_before.get("users_in_db", 0) >= 3, str(stats_before))
        check("sessions in DB ≥ 1", stats_before.get("sessions_in_db", 0) >= 1)
        check("login attempts in DB ≥ 3", stats_before.get("login_attempts_in_db", 0) >= 3)

        # Simulate a full gateway restart: drop ALL in-memory identity state.
        identity_store.tenants.clear()
        identity_store.sessions.clear()
        identity_store.api_keys.clear()
        identity_store._hydrated = False
        check("memory wiped (0 tenants)", len(identity_store.tenants) == 0)

        counts = await identity_store.hydrate()
        check("hydrate reloads users from DB", counts["users"] >= 3, str(counts))
        check("hydrate reloads sessions from DB", counts["sessions"] >= 1)
        check("admin back after restart", ADMIN_EMAIL in identity_store.tenants)
        check("operator back after restart", USER1["email"] in identity_store.tenants)

        r = await c.post("/v1/auth/login",
                         json={"email": USER1["email"], "password": "N3w!Str0nger#Passw0rd99"})
        check("login works after restart (password from DB)", r.status_code == 200, r.text[:200])
        r = await c.post("/v1/auth/login", json={"email": ADMIN_EMAIL, "password": os.environ["HARMOS_TEST_ADMIN_PASSWORD"]})
        check("admin login works after restart", r.status_code == 200, r.text[:200])
        check("revoked session stays revoked after restart",
              all(s.is_revoked for s in identity_store.sessions.values()
                  if s.session_id == sid), "session resurrected!")

        # ── 10 · MAINTENANCE ─────────────────────────────────────────
        print("\n[MAINTENANCE]")
        purged = await identity_store.cleanup_expired()
        check("cleanup_expired runs", isinstance(purged, dict) and "sessions" in purged, str(purged))
        stats_after = await identity_store.stats()
        check("stats endpoint complete",
              all(k in stats_after for k in ("users_in_db", "sessions_in_db", "api_keys_in_db",
                                             "audit_events_in_db", "login_attempts_in_db")))
        plans = identity_store.tenant_count_by_plan()
        check("plan distribution computed", plans.get("team", 0) >= 1 and plans.get("sovereign", 0) >= 1, str(plans))

    print("\n" + "=" * 72)
    print(f"RESULT: {PASS} passed, {FAIL} failed")
    print("=" * 72)
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
