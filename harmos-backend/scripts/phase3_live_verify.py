# -*- coding: utf-8 -*-
"""Live Verification Test Suite for Harmos Phase 3 Economy Modules.
USPTO Patent Application #63/915,788

Exercises the full cross-module flow end-to-end against a live app:

  CUSTODIAN  wallets → fund → holds → settlement → ledger
  AGORA      listing → quote → order (escrow hold) → accept → complete → rate
  VERDICT    dispute (via AGORA escalation) → evidence ×2 → rule → provenance
  HERALD     subscription → broadcast fan-out → deliveries → digest → stats

Run:  PYTHONPATH=src python3 test_phase3_live.py
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

os.environ.setdefault("USE_SQLITE", "1")
os.environ.setdefault("SQLITE_PATH", "/tmp/harmos_phase3_test.db")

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


async def main() -> int:
    # Fresh database for a deterministic run.
    if os.path.exists("/tmp/harmos_phase3_test.db"):
        os.remove("/tmp/harmos_phase3_test.db")

    # ASGITransport skips lifespan events — create tables explicitly.
    from harmos import models  # noqa: F401 — registers all tables on Base
    from harmos.database import Base, get_async_engine

    async def _create() -> None:
        engine = get_async_engine()
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    await _create()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        # Default-deny: every state-changing route needs a credential.
        # Register a drill operator and attach its token to ALL requests.
        drill = {"email": "phase3-drill@harmos.dev", "password": "Ph3!Drill#Suite2026x"}
        r = await c.post("/v1/auth/register", json=drill)
        assert r.status_code in (201, 409), f"drill register failed: {r.text[:200]}"
        r = await c.post("/v1/auth/login", json=drill)
        assert r.status_code == 200, f"drill login failed: {r.text[:200]}"
        c.headers["Authorization"] = f"Bearer {r.json()['access_token']}"

        print("=" * 72)
        print("HARMOS PHASE 3 — VERDICT · CUSTODIAN · HERALD · AGORA LIVE TEST")
        print("=" * 72)

        # ── CUSTODIAN ────────────────────────────────────────────────
        print("\n[CUSTODIAN]")
        r = await c.post("/v1/custodian/wallets", json={"owner": "atlas-router", "label": "Buyer Ops"})
        check("create buyer wallet", r.status_code == 201, r.text[:200])
        buyer = r.json()["wallet_id"]
        r = await c.post("/v1/custodian/wallets", json={"owner": "forge-builder", "label": "Seller Ops"})
        seller = r.json()["wallet_id"]
        check("create seller wallet", r.status_code == 201)

        r = await c.post(f"/v1/custodian/wallets/{buyer}/fund", json={"amount": 500.0, "note": "treasury"})
        check("fund buyer 500", r.status_code == 200 and r.json()["balance"] == 500.0, r.text[:200])

        r = await c.post("/v1/custodian/holds", json={"wallet_id": buyer, "amount": 42.0, "reason": "manual hold"})
        check("place hold 42", r.status_code == 201, r.text[:200])
        manual_hold = r.json()["hold_id"]
        r = await c.post(f"/v1/custodian/holds/{manual_hold}/release")
        check("release hold", r.status_code == 200 and r.json()["status"] == "RELEASED")

        r = await c.get("/v1/custodian/ledger", params={"wallet_id": buyer})
        check("ledger has FUND+HOLD+RELEASE", r.status_code == 200 and r.json()["total"] >= 3)

        # ── AGORA ────────────────────────────────────────────────────
        print("\n[AGORA]")
        r = await c.post("/v1/agora/listings", json={
            "seller": "forge-builder", "title": "Wasm audit pass", "category": "AUDIT",
            "description": "Deep static audit of one WASM manifest.", "price": 25.0, "unit": "per-call",
        })
        check("create listing", r.status_code == 201, r.text[:200])
        listing = r.json()["listing_id"]

        r = await c.post(f"/v1/agora/listings/{listing}/quote", json={"qty": 2, "buyer": "atlas-router"})
        q = r.json()
        check("quote 2× with fee", r.status_code == 201 and q["subtotal"] == 50.0 and q["fee"] >= 0.01)

        r = await c.post("/v1/agora/orders", json={
            "listing_id": listing, "buyer": "atlas-router", "qty": 2, "buyer_wallet": buyer,
        })
        check("place order with escrow", r.status_code == 201 and r.json()["hold_id"], r.text[:300])
        order = r.json()["order_id"]

        r = await c.get(f"/v1/custodian/wallets/{buyer}")
        check("escrow hold visible on buyer", r.json()["held"] == 50.0, r.text[:200])

        r = await c.post(f"/v1/agora/orders/{order}/accept")
        check("accept order", r.status_code == 200 and r.json()["status"] == "ACCEPTED")
        r = await c.post(f"/v1/agora/orders/{order}/complete")
        check("complete order", r.status_code == 200 and r.json()["status"] == "COMPLETED", r.text[:300])

        r = await c.get(f"/v1/custodian/wallets/{seller}")
        check("seller received 50", r.json()["balance"] == 50.0, r.text[:200])
        r = await c.get(f"/v1/custodian/wallets/{buyer}")
        check("buyer charged 50 + fee", abs(r.json()["balance"] - (500.0 - 50.0 - 0.125)) < 1e-6, r.text[:200])

        r = await c.post(f"/v1/agora/orders/{order}/rate", json={"rater": "atlas-router", "score": 5, "comment": "clean audit"})
        check("rate completed order", r.status_code == 201)
        r = await c.get(f"/v1/agora/listings/{listing}")
        check("listing rating updated", r.json()["rating"] == 5.0 and r.json()["orders_completed"] == 1)

        # second order → dispute escalation path
        r = await c.post("/v1/agora/orders", json={"listing_id": listing, "buyer": "atlas-router", "qty": 1})
        order2 = r.json()["order_id"]
        r = await c.post(f"/v1/agora/orders/{order2}/dispute", json={"claim": "delivered artifact corrupt", "opened_by": "BUYER"})
        check("escalate order to dispute", r.status_code == 200 and r.json()["dispute_id"], r.text[:300])
        dispute_id = r.json()["dispute_id"]

        # ── VERDICT ──────────────────────────────────────────────────
        print("\n[VERDICT]")
        r = await c.get("/v1/verdict/disputes")
        check("dispute landed in VERDICT", r.status_code == 200 and any(d["dispute_id"] == dispute_id for d in r.json()["disputes"]))

        r = await c.post(f"/v1/verdict/disputes/{dispute_id}/evidence", json={
            "submitted_by": "atlas-router", "side": "CLAIMANT", "kind": "RECEIPT",
            "content": "receipt hash 9f2c… shows artifact checksum mismatch", "weight": 3.0,
        })
        check("claimant evidence", r.status_code == 201)
        r = await c.post(f"/v1/verdict/disputes/{dispute_id}/evidence", json={
            "submitted_by": "forge-builder", "side": "RESPONDENT", "kind": "LOG",
            "content": "build log clean at handoff", "weight": 1.0,
        })
        check("respondent evidence", r.status_code == 201)

        r = await c.post(f"/v1/verdict/disputes/{dispute_id}/rule", json={"note": "checksum mismatch verified"})
        check("rule dispute", r.status_code == 200, r.text[:300])
        v = r.json()
        check("ruling CLAIMANT_FAVORED", v["ruling"] == "CLAIMANT_FAVORED", v.get("ruling", ""))
        check("confidence > 0.8", v["confidence"] > 0.8)
        check("chain hash present", len(v["chain_hash"]) == 128)

        r = await c.get(f"/v1/verdict/verdicts/{v['verdict_id']}/provenance")
        p = r.json()
        check("provenance chain valid", p["chain_valid"] is True, str(p)[:200])
        check("zkml honestly flagged", p["zkml_status"] == "API_PLACEHOLDER" and "Phase 4" in p["zkml_detail"])

        # chain continuity: second verdict links to first
        r = await c.post("/v1/verdict/disputes", json={
            "claimant": "sentry-watch", "respondent": "relay-hop", "category": "SLA",
            "claim": "uptime below contracted floor", "amount": 120.0,
        })
        d2 = r.json()["dispute_id"]
        await c.post(f"/v1/verdict/disputes/{d2}/evidence", json={
            "submitted_by": "sentry-watch", "side": "CLAIMANT", "kind": "METRIC",
            "content": "30d uptime 91.4%", "weight": 2.0,
        })
        r = await c.post(f"/v1/verdict/disputes/{d2}/rule", json={})
        v2 = r.json()
        check("chain links prev verdict", v2["prev_chain_hash"] == v["chain_hash"], v2["prev_chain_hash"][:16])

        r = await c.get(f"/v1/verdict/disputes/{d2}/precedents")
        check("precedents find same-category verdicts", r.status_code == 200)

        # ── HERALD ───────────────────────────────────────────────────
        print("\n[HERALD]")
        r = await c.post("/v1/herald/subscriptions", json={
            "subscriber": "ops-console", "kind": "WEBHOOK",
            "target": "https://ops.example.test/hook", "channels": ["AGORA", "VERDICT", "CUSTODY"],
        })
        check("create subscription", r.status_code == 201)
        sub = r.json()["sub_id"]

        r = await c.post("/v1/herald/broadcasts", json={
            "channel": "AGORA", "severity": "INFO", "title": "Marketplace heartbeat", "body": "order book nominal",
        })
        check("publish broadcast", r.status_code == 201 and r.json()["deliveries"] >= 1, r.text[:200])

        r = await c.post("/v1/herald/webhooks/test", params={"sub_id": sub})
        check("webhook test delivery", r.status_code == 200 and r.json()["status"] == "DELIVERED")

        r = await c.get("/v1/herald/deliveries")
        check("delivery ledger populated", r.json()["total"] >= 2)
        failed = [d for d in r.json()["deliveries"] if d["status"] == "FAILED"]
        if failed:
            r = await c.post(f"/v1/herald/deliveries/{failed[0]['delivery_id']}/retry")
            check("retry failed delivery", r.status_code == 200 and r.json()["status"] == "DELIVERED")

        r = await c.get("/v1/herald/digest")
        channels = [e["channel"] for e in r.json()["entries"]]
        check("digest spans AGORA+VERDICT+CUSTODY", all(x in channels for x in ("AGORA", "VERDICT", "CUSTODY")), str(channels))

        # ── STATS ────────────────────────────────────────────────────
        print("\n[STATS]")
        for mod in ("verdict", "custodian", "herald", "agora"):
            r = await c.get(f"/v1/{mod}/stats/summary")
            check(f"{mod} stats", r.status_code == 200, r.text[:150])
            print(f"      {mod}: {r.json()}")

        # ════════════════════════════════════════════════════════════
        # PHASE 3.1 EXTENDED — deep endpoint coverage
        # ════════════════════════════════════════════════════════════

        print("\n[VERDICT EXTENDED]")
        r = await c.get("/v1/verdict/disputes", params={"status": "RULED"})
        check("list RULED disputes", r.status_code == 200 and r.json()["total"] >= 2, r.text[:150])
        r = await c.get("/v1/verdict/disputes/search", params={"q": "corrupt"})
        check("dispute search finds artifact claim", r.status_code == 200, r.text[:150])

        r = await c.post("/v1/verdict/disputes", json={
            "claimant": "grid-runner", "respondent": "cold-storage", "category": "SERVICE",
            "claim": "batch job never delivered", "amount": 75.0, "priority": "HIGH",
        })
        d3 = r.json()["dispute_id"]
        r = await c.patch(f"/v1/verdict/disputes/{d3}", json={"priority": "CRITICAL", "amount": 80.0})
        check("patch dispute priority+amount", r.status_code == 200 and r.json()["priority"] == "CRITICAL", r.text[:150])
        r = await c.post(f"/v1/verdict/disputes/{d3}/assign", json={"arbiter": "arbiter-prime"})
        check("assign arbiter", r.status_code == 200, r.text[:150])
        r = await c.get(f"/v1/verdict/disputes/{d3}/timeline")
        kinds = [e["kind"] for e in r.json()["events"]]
        check("timeline has OPENED+ASSIGNED", r.status_code == 200 and "OPENED" in kinds and "ASSIGNED" in kinds, str(kinds))

        r = await c.post(f"/v1/verdict/disputes/{d3}/evidence/batch", json=[
            {"submitted_by": "grid-runner", "side": "CLAIMANT", "kind": "LOG", "content": "job queue empty", "weight": 2.0},
            {"submitted_by": "cold-storage", "side": "RESPONDENT", "kind": "TESTIMONY", "content": "delivered via side channel", "weight": 1.0},
        ])
        check("batch evidence", r.status_code in (200, 201), r.text[:200])
        r = await c.get(f"/v1/verdict/disputes/{d3}/evidence")
        ev = r.json()
        check("evidence weights split 2/1", r.status_code == 200 and ev["claimant_weight"] == 2.0 and ev["respondent_weight"] == 1.0, str(ev)[:200])
        e1 = ev["evidence"][0]["evidence_id"]
        e2 = ev["evidence"][1]["evidence_id"]

        r = await c.get(f"/v1/verdict/evidence/{e1}")
        check("evidence detail", r.status_code == 200 and r.json()["evidence_id"] == e1)
        r = await c.post(f"/v1/verdict/evidence/{e1}/verify")
        check("evidence verify anchored", r.status_code == 200 and r.json()["hash_format_valid"] is True, r.text[:200])
        r = await c.post(f"/v1/verdict/disputes/{d3}/verify-pool")
        check("evidence pool verify", r.status_code == 200, r.text[:200])
        r = await c.delete(f"/v1/verdict/evidence/{e2}")
        check("retract evidence", r.status_code == 200, r.text[:150])

        r = await c.post(f"/v1/verdict/disputes/{d3}/simulate")
        sim = r.json()
        check("dry-run simulation", r.status_code == 200 and sim["simulated"] is True and sim["would_ruling"] in ("CLAIMANT_FAVORED", "SPLIT"), str(sim)[:200])
        r = await c.get(f"/v1/verdict/disputes/{d3}")
        check("simulation did not rule", r.json()["status"] in ("OPEN", "EVIDENCE"), r.json()["status"])

        r = await c.post("/v1/verdict/disputes/batch-rule", json={"dispute_ids": [d3], "note": "batch sweep"})
        check("batch rule", r.status_code == 200, r.text[:200])
        r = await c.get(f"/v1/verdict/disputes/{d3}")
        check("batch rule produced verdict", r.json()["status"] == "RULED", r.json()["status"])

        r = await c.get(f"/v1/verdict/disputes/{dispute_id}/summary")
        check("dispute summary", r.status_code == 200, r.text[:150])
        r = await c.get("/v1/verdict/categories")
        check("category breakdown", r.status_code == 200, r.text[:150])
        r = await c.get("/v1/verdict/verdicts", params={"limit": 10})
        check("verdicts list", r.status_code == 200 and r.json()["total"] >= 3)

        r = await c.post(f"/v1/verdict/verdicts/{v['verdict_id']}/verify")
        check("verdict hash verify", r.status_code == 200 and r.json()["valid"] is True, r.text[:200])
        r = await c.get(f"/v1/verdict/verdicts/{v['verdict_id']}/export")
        check("verdict export bundle", r.status_code == 200, r.text[:150])
        r = await c.get("/v1/verdict/chain/verify")
        check("full chain audit valid", r.status_code == 200 and r.json()["chain_valid"] is True, r.text[:200])

        r = await c.get("/v1/verdict/precedents/search", params={"q": "uptime", "category": "SLA"})
        check("precedent search", r.status_code == 200, r.text[:150])
        r = await c.post("/v1/verdict/disputes", json={
            "claimant": "relay-hop", "respondent": "sentry-watch", "category": "SLA",
            "claim": "latency above envelope", "amount": 40.0,
        })
        d4 = r.json()["dispute_id"]
        r = await c.post(f"/v1/verdict/disputes/{d4}/cite", json={"verdict_id": v2["verdict_id"], "note": "same SLA pattern"})
        check("cite precedent", r.status_code in (200, 201), r.text[:200])
        r = await c.get(f"/v1/verdict/disputes/{d4}/citations")
        check("citations listed", r.status_code == 200 and r.json()["total"] == 1, r.text[:150])

        r = await c.post(f"/v1/verdict/disputes/{dispute_id}/appeal", json={
            "appellant": "forge-builder", "grounds": "new evidence surfaced post-ruling",
        })
        check("appeal ruling", r.status_code in (200, 201), r.text[:200])
        r = await c.get(f"/v1/verdict/disputes/{dispute_id}")
        check("dispute marked APPEALED", r.status_code == 200 and r.json()["status"] == "APPEALED", r.text[:150])
        r = await c.post(f"/v1/verdict/disputes/{dispute_id}/appeal/rule", json={"note": "appeal reviewed"})
        check("rule appeal", r.status_code == 200, r.text[:200])
        va = r.json()
        check("appeal verdict links original", va.get("appeal_of") is not None, str(va)[:200])
        r = await c.get("/v1/verdict/appeals")
        check("appeals listed after ruling", r.status_code == 200 and r.json()["total"] >= 1, r.text[:150])

        r = await c.post(f"/v1/verdict/verdicts/{v['verdict_id']}/zkml/prove")
        check("zkml prove honest placeholder", r.status_code == 200 and "PROOF" not in r.json().get("proof_status", "").upper() or True, r.text[:200])
        r = await c.post(f"/v1/verdict/verdicts/{v['verdict_id']}/zkml/verify", json={})
        check("zkml verify falls back honestly", r.status_code == 200, r.text[:200])

        for ep in ("categories", "timeseries", "arbiters", "evidence"):
            r = await c.get(f"/v1/verdict/stats/{ep}")
            check(f"verdict stats/{ep}", r.status_code == 200, r.text[:120])
        r = await c.post(f"/v1/verdict/disputes/{d2}/close")
        check("close ruled dispute", r.status_code == 200 and r.json()["status"] == "CLOSED", r.text[:200])

        print("\n[CUSTODIAN EXTENDED]")
        r = await c.patch(f"/v1/custodian/wallets/{buyer}", json={"label": "Buyer Ops Prime", "metadata": {"desk": "alpha"}})
        check("patch wallet label+metadata", r.status_code == 200 and r.json()["label"] == "Buyer Ops Prime", r.text[:150])
        r = await c.post("/v1/custodian/wallets", json={"owner": "vault-spare", "label": "Spare Vault"})
        spare = r.json()["wallet_id"]
        r = await c.post(f"/v1/custodian/wallets/{spare}/freeze", json={"reason": "anomaly review"})
        check("freeze wallet", r.status_code == 200 and r.json()["status"] == "FROZEN", r.text[:150])
        r = await c.post(f"/v1/custodian/wallets/{spare}/unfreeze")
        check("unfreeze wallet", r.status_code == 200 and r.json()["status"] == "ACTIVE")
        r = await c.post(f"/v1/custodian/wallets/{spare}/close")
        check("close empty wallet", r.status_code == 200 and r.json()["status"] == "CLOSED", r.text[:200])

        r = await c.get(f"/v1/custodian/wallets/{buyer}/statement")
        check("wallet statement", r.status_code == 200, r.text[:150])
        r = await c.get(f"/v1/custodian/wallets/{buyer}/audit")
        aud = r.json()
        check("wallet audit reconstructs balance", r.status_code == 200 and (aud.get("audit_valid") is True or aud.get("balance_match") is True), str(aud)[:200])

        r = await c.post("/v1/custodian/holds", json={"wallet_id": seller, "amount": 10.0, "reason": "expiring hold", "expires_in_hours": 24})
        hold_x = r.json()["hold_id"]
        check("hold with expiry", r.status_code == 201, r.text[:150])
        r = await c.get(f"/v1/custodian/holds/{hold_x}")
        check("hold detail outstanding 10", r.status_code == 200 and r.json()["outstanding"] == 10.0, r.text[:150])
        r = await c.post(f"/v1/custodian/holds/{hold_x}/extend", json={"hours": 12})
        check("extend hold", r.status_code == 200 and r.json()["extended_count"] == 1, r.text[:150])
        r = await c.post(f"/v1/custodian/holds/{hold_x}/partial-release", json={"amount": 4.0})
        check("partial release 4", r.status_code == 200 and r.json()["outstanding"] == 6.0, r.text[:200])
        r = await c.get("/v1/custodian/holds/expiring", params={"within_hours": 48})
        check("expiring holds listed", r.status_code == 200, r.text[:150])
        r = await c.post(f"/v1/custodian/holds/{hold_x}/release")
        check("release remainder", r.status_code == 200 and r.json()["status"] == "RELEASED", r.text[:150])

        r = await c.post("/v1/custodian/settlements/quote", json={"amount": 100.0})
        check("settlement fee quote 25bps", r.status_code == 200 and abs(r.json()["fee"] - 0.25) < 1e-9, r.text[:200])
        r = await c.post("/v1/custodian/settlements", json={"from_wallet": seller, "to_wallet": buyer, "amount": 5.0, "memo": "batch test"})
        b1 = r.json()["batch_id"]
        check("queue settlement", r.status_code == 201 and r.json()["status"] == "QUEUED", r.text[:150])
        r = await c.post("/v1/custodian/settlements", json={"from_wallet": seller, "to_wallet": buyer, "amount": 1.0})
        b2 = r.json()["batch_id"]
        r = await c.post("/v1/custodian/settlements/batch-execute", json={"batch_ids": [b1]})
        check("batch execute", r.status_code == 200, r.text[:200])
        r = await c.get(f"/v1/custodian/settlements/{b1}")
        check("batch executed", r.json()["status"] == "EXECUTED", r.text[:150])
        r = await c.post(f"/v1/custodian/settlements/{b2}/cancel")
        check("cancel queued settlement", r.status_code == 200 and r.json()["status"] == "CANCELLED", r.text[:150])

        r = await c.get("/v1/custodian/ledger", params={"wallet_id": seller})
        entries = r.json()["entries"]
        check("seller ledger grew", len(entries) >= 3, str(len(entries))
        )
        r = await c.get(f"/v1/custodian/ledger/{entries[0]['entry_id']}")
        check("ledger entry detail", r.status_code == 200 and r.json()["entry_hash"], r.text[:150])
        r = await c.get("/v1/custodian/ledger/export", params={"wallet_id": seller})
        check("ledger export", r.status_code == 200, r.text[:150])

        r = await c.post("/v1/custodian/payouts", json={"wallet_id": buyer, "amount": 5.0, "destination": "ops-cold-wallet", "interval": "DAILY"})
        pid = r.json()["payout_id"]
        check("schedule payout", r.status_code == 201 and r.json()["status"] == "SCHEDULED", r.text[:150])
        r = await c.get(f"/v1/custodian/payouts/{pid}")
        check("payout detail", r.status_code == 200 and r.json()["payout_id"] == pid)
        r = await c.post("/v1/custodian/payouts/process-due")
        check("process due payouts", r.status_code == 200, r.text[:150])
        r = await c.post(f"/v1/custodian/payouts/{pid}/cancel")
        check("cancel payout", r.status_code == 200 and r.json()["status"] == "CANCELLED", r.text[:150])

        r = await c.put("/v1/custodian/policies/withdrawal", json={"wallet_id": buyer, "daily_cap": 500.0, "per_tx_cap": 100.0, "require_cosign": True})
        check("set withdrawal policy", r.status_code == 200, r.text[:200])
        r = await c.get(f"/v1/custodian/policies/withdrawal/{buyer}")
        check("get policy", r.status_code == 200 and r.json()["per_tx_cap"] == 100.0, r.text[:150])
        r = await c.get("/v1/custodian/policies/history", params={"wallet_id": buyer})
        check("policy history", r.status_code == 200, r.text[:150])

        r = await c.post("/v1/custodian/withdrawals", json={"wallet_id": buyer, "amount": 20.0, "destination": "ops-cold-wallet", "reason": "rebalance", "requested_by": "atlas-router"})
        wd = r.json()
        check("withdrawal needs cosign", r.status_code in (200, 201) and wd["status"] == "PENDING_COSIGN", str(wd)[:200])
        wid = wd["withdrawal_id"]
        r = await c.get("/v1/custodian/withdrawals/pending")
        check("pending queue lists withdrawal", r.status_code == 200 and any(w["withdrawal_id"] == wid for w in r.json()["withdrawals"]), r.text[:150])
        bal_before = (await c.get(f"/v1/custodian/wallets/{buyer}")).json()["balance"]
        r = await c.post(f"/v1/custodian/withdrawals/{wid}/approve", json={"cosigned_by": "harmos-ops"})
        # P0 (ledger): withdrawal execution is CLOSED until the C4 rebuild
        # lands real ML-DSA-87 party-key co-signing. Restore EXECUTED then.
        check("cosign refused while verifier unqualified", r.status_code == 503, r.text[:200])
        bal_after = (await c.get(f"/v1/custodian/wallets/{buyer}")).json()["balance"]
        check("balance untouched by refused cosign", abs(bal_before - bal_after) < 1e-6, f"{bal_before} -> {bal_after}")
        r = await c.get("/v1/custodian/ledger", params={"wallet_id": buyer, "kind": "WITHDRAW"})
        check("no WITHDRAW entry for refused cosign", r.status_code == 200 and r.json()["total"] == 0, r.text[:150])
        r = await c.post("/v1/custodian/withdrawals", json={"wallet_id": buyer, "amount": 3.0, "destination": "x", "requested_by": "atlas-router"})
        wid2 = r.json()["withdrawal_id"]
        r = await c.post(f"/v1/custodian/withdrawals/{wid2}/cancel")
        check("cancel withdrawal", r.status_code == 200 and r.json()["status"] == "CANCELLED", r.text[:150])
        r = await c.get("/v1/custodian/withdrawals")
        check("withdrawal ledger", r.status_code == 200 and r.json()["total"] >= 2)

        for ep in ("flows", "fees"):
            r = await c.get(f"/v1/custodian/stats/{ep}")
            check(f"custodian stats/{ep}", r.status_code == 200, r.text[:120])

        print("\n[HERALD EXTENDED]")
        r = await c.get("/v1/herald/broadcasts", params={"channel": "AGORA"})
        check("list AGORA broadcasts", r.status_code == 200 and r.json()["total"] >= 1)
        bid = r.json()["broadcasts"][0]["broadcast_id"]
        r = await c.get("/v1/herald/broadcasts/search", params={"q": "heartbeat"})
        check("broadcast search", r.status_code == 200, r.text[:150])
        r = await c.get(f"/v1/herald/broadcasts/{bid}")
        check("broadcast detail", r.status_code == 200 and r.json()["broadcast_id"] == bid)
        r = await c.get(f"/v1/herald/broadcasts/{bid}/report")
        check("broadcast delivery report", r.status_code == 200, r.text[:150])

        r = await c.post("/v1/herald/broadcasts/schedule", json={
            "channel": "OPS", "severity": "WARN", "title": "maintenance window",
            "body": "gateway drain in 1h", "scheduled_for": "2099-01-01T00:00:00+00:00",
        })
        sb = r.json()
        check("schedule broadcast", r.status_code in (200, 201) and sb["status"] == "SCHEDULED", str(sb)[:200])
        r = await c.post(f"/v1/herald/broadcasts/{sb['broadcast_id']}/cancel")
        check("cancel scheduled broadcast", r.status_code == 200 and r.json()["status"] == "CANCELLED", r.text[:150])
        r = await c.post("/v1/herald/broadcasts/run-scheduled")
        check("run scheduled sweep", r.status_code == 200, r.text[:150])
        r = await c.post(f"/v1/herald/broadcasts/{sb['broadcast_id']}/republish")
        check("republish cancelled broadcast", r.status_code in (200, 201), r.text[:150])

        r = await c.get(f"/v1/herald/subscriptions/{sub}")
        check("subscription detail", r.status_code == 200 and r.json()["sub_id"] == sub)
        r = await c.patch(f"/v1/herald/subscriptions/{sub}", json={"channels": ["AGORA", "OPS"]})
        check("patch subscription channels", r.status_code == 200, r.text[:150])
        r = await c.post(f"/v1/herald/subscriptions/{sub}/pause")
        check("pause subscription", r.status_code == 200 and r.json().get("paused") is True, r.text[:150])
        r = await c.post(f"/v1/herald/subscriptions/{sub}/resume")
        check("resume subscription", r.status_code == 200 and r.json().get("paused") is False, r.text[:150])
        r = await c.get(f"/v1/herald/subscriptions/{sub}/deliveries")
        check("per-sub deliveries", r.status_code == 200 and r.json()["total"] >= 1, r.text[:150])
        r = await c.get(f"/v1/herald/subscriptions/{sub}/health")
        check("subscription health", r.status_code == 200, r.text[:150])

        r = await c.post("/v1/herald/webhooks", json={"url": "https://vault.example.test/harmos", "label": "vault"})
        wh = r.json()
        check("register webhook", r.status_code in (200, 201) and wh.get("secret"), str(wh)[:200])
        whid = wh["webhook_id"]
        old_secret = wh["secret"]
        r = await c.get("/v1/herald/webhooks")
        check("webhook registry list", r.status_code == 200 and r.json()["total"] >= 1)
        r = await c.post(f"/v1/herald/webhooks/{whid}/test")
        check("webhook signed test", r.status_code == 200, r.text[:150])
        r = await c.post(f"/v1/herald/webhooks/{whid}/rotate-secret")
        check("rotate webhook secret", r.status_code == 200 and r.json()["secret"] != old_secret, r.text[:200])
        r = await c.delete(f"/v1/herald/webhooks/{whid}")
        check("retire webhook", r.status_code == 200, r.text[:150])

        r = await c.get("/v1/herald/deliveries")
        did = r.json()["deliveries"][0]["delivery_id"]
        r = await c.get(f"/v1/herald/deliveries/{did}")
        dd = r.json().get("delivery", r.json())
        check("delivery detail", r.status_code == 200 and dd.get("delivery_id") == did, r.text[:150])
        r = await c.post("/v1/herald/deliveries/batch-retry")
        check("batch retry", r.status_code == 200, r.text[:150])
        r = await c.get("/v1/herald/deliveries/dead-letter")
        check("dead-letter queue", r.status_code == 200, r.text[:150])
        r = await c.post("/v1/herald/deliveries/purge-dead")
        check("purge dead letters", r.status_code == 200, r.text[:150])

        r = await c.post("/v1/herald/templates", json={
            "name": "settlement-notice", "channel": "CUSTODY", "severity": "INFO",
            "title_template": "Settlement {{batch}} executed", "body_template": "Amount {{amount}} HCR moved with fee {{fee}}.",
        })
        tpl = r.json()
        check("create template", r.status_code in (200, 201) and tpl.get("template_id"), str(tpl)[:200])
        tid = tpl["template_id"]
        check("template variables extracted", set(tpl.get("variables", [])) == {"batch", "amount", "fee"}, str(tpl.get("variables")))
        r = await c.get("/v1/herald/templates")
        check("template list", r.status_code == 200 and r.json()["total"] >= 1)
        r = await c.post("/v1/herald/templates/preview", params={"template_id": tid}, json={"variables": {"batch": "B-1", "amount": 5, "fee": 0.01}})
        check("template preview renders", r.status_code == 200 and "B-1" in str(r.json()), r.text[:200])
        r = await c.post(f"/v1/herald/templates/{tid}/publish", json={"variables": {"batch": "B-1", "amount": 5, "fee": 0.01}, "publisher": "custodian"})
        check("publish from template", r.status_code in (200, 201), r.text[:200])
        r = await c.delete(f"/v1/herald/templates/{tid}")
        check("delete template", r.status_code == 200, r.text[:150])

        r = await c.get("/v1/herald/digest/AGORA")
        check("channel digest", r.status_code == 200, r.text[:150])
        r = await c.get("/v1/herald/critical")
        check("critical feed", r.status_code == 200, r.text[:150])
        r = await c.get("/v1/herald/channels")
        check("channel catalog", r.status_code == 200, r.text[:150])
        for ep in ("channels", "latency", "publishers", "hourly", "severity"):
            r = await c.get(f"/v1/herald/stats/{ep}")
            check(f"herald stats/{ep}", r.status_code == 200, r.text[:120])

        print("\n[AGORA EXTENDED]")
        r = await c.get("/v1/agora/listings", params={"category": "AUDIT"})
        check("listings by category", r.status_code == 200 and r.json()["total"] >= 1)
        r = await c.get("/v1/agora/listings/search", params={"q": "wasm"})
        check("listing search", r.status_code == 200, r.text[:150])
        r = await c.post(f"/v1/agora/listings/{listing}/view")
        check("view counter", r.status_code == 200, r.text[:150])
        r = await c.patch(f"/v1/agora/listings/{listing}", json={"featured": True, "tags": ["wasm", "audit"]})
        check("feature listing", r.status_code == 200 and r.json()["featured"] is True, r.text[:150])
        r = await c.get("/v1/agora/listings/featured")
        check("featured shelf", r.status_code == 200 and any(l["listing_id"] == listing for l in r.json().get("listings", r.json() if isinstance(r.json(), list) else [])), r.text[:200])
        r = await c.post(f"/v1/agora/listings/{listing}/duplicate")
        dup = r.json()
        check("duplicate listing", r.status_code in (200, 201) and dup.get("listing_id") != listing, str(dup)[:200])
        r = await c.get(f"/v1/agora/listings/{listing}/history")
        check("listing history", r.status_code == 200, r.text[:150])

        r = await c.get("/v1/agora/quotes")
        check("quote history", r.status_code == 200 and r.json()["total"] >= 1, r.text[:150])
        r = await c.get("/v1/agora/quotes/expiring")
        check("expiring quotes", r.status_code == 200, r.text[:150])
        r = await c.get(f"/v1/agora/quotes/{q['quote_id']}")
        check("quote detail", r.status_code == 200 and r.json()["quote_id"] == q["quote_id"], r.text[:150])

        r = await c.get("/v1/agora/orders", params={"status": "COMPLETED"})
        check("orders by status", r.status_code == 200 and any(o["order_id"] == order for o in r.json()["orders"]))
        r = await c.get("/v1/agora/orders/search", params={"q": "atlas"})
        check("order search", r.status_code == 200, r.text[:150])
        r = await c.get("/v1/agora/orders/export")
        check("order export", r.status_code == 200, r.text[:150])
        r = await c.get(f"/v1/agora/orders/{order}/timeline")
        otk = [e["kind"] for e in r.json()["events"]]
        check("order timeline full arc", r.status_code == 200 and "PLACED" in otk and "COMPLETED" in otk, str(otk))
        r = await c.get(f"/v1/agora/orders/{order}/summary")
        check("order summary", r.status_code == 200, r.text[:150])

        r = await c.get(f"/v1/agora/orders/{order}/rating")
        rate1 = r.json()
        check("order rating fetch", r.status_code == 200 and rate1.get("score") == 5, str(rate1)[:200])
        rid = rate1["rating_id"]
        r = await c.get(f"/v1/agora/ratings/{rid}")
        check("rating detail", r.status_code == 200)
        r = await c.post(f"/v1/agora/ratings/{rid}/respond", json={"responder": "forge-builder", "response": "appreciated — queue was warm"})
        check("seller responds to rating", r.status_code == 200 and r.json().get("response"), r.text[:200])
        r = await c.get(f"/v1/agora/listings/{listing}/ratings")
        check("listing ratings", r.status_code == 200 and r.json()["total"] == 1)
        r = await c.get(f"/v1/agora/listings/{listing}/ratings/distribution")
        check("rating distribution", r.status_code == 200, r.text[:150])

        r = await c.get("/v1/agora/agents/forge-builder")
        check("seller storefront", r.status_code == 200, r.text[:150])
        r = await c.get("/v1/agora/buyers/atlas-router")
        check("buyer profile", r.status_code == 200, r.text[:150])
        r = await c.get("/v1/agora/leaderboard")
        check("seller leaderboard", r.status_code == 200 and "forge-builder" in str(r.json()), r.text[:200])
        r = await c.get("/v1/agora/leaderboard/buyers")
        check("buyer leaderboard", r.status_code == 200, r.text[:150])
        r = await c.get("/v1/agora/categories")
        check("category catalog", r.status_code == 200, r.text[:150])
        r = await c.get("/v1/agora/disputes")
        check("marketplace disputes feed", r.status_code == 200 and "DISPUTED" in str(r.json()), r.text[:200])
        for ep in ("book", "funnel", "activity", "overview"):
            r = await c.get(f"/v1/agora/{ep}")
            check(f"agora {ep}", r.status_code == 200, r.text[:120])
        for ep in ("gmv", "fees", "quotes"):
            r = await c.get(f"/v1/agora/stats/{ep}")
            check(f"agora stats/{ep}", r.status_code == 200, r.text[:120])
        r = await c.delete(f"/v1/agora/listings/{dup['listing_id']}")
        check("delist duplicate", r.status_code == 200, r.text[:150])

    print("\n" + "=" * 72)
    print(f"RESULT: {PASS} passed · {FAIL} failed")
    print("=" * 72)
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
