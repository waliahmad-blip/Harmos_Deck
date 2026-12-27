# -*- coding: utf-8 -*-
"""Harmos API v1 Master Router — Aggregates all 21 module routers.
USPTO Patent #63/915,788
"""
from fastapi import APIRouter

from harmos.api.v1.conclave import router as conclave_router
from harmos.api.v1.marketplace import router as marketplace_router
from harmos.api.v1.identity_sso import router as identity_sso_router
from harmos.api.v1.trees import router as trees_router
from harmos.api.v1.proof import router as proof_router
from harmos.api.v1.kun import router as kun_router
from harmos.api.v1.synod import router as synod_router
from harmos.api.v1.oracle import router as oracle_router
from harmos.api.v1.citadel import router as citadel_router
from harmos.api.v1.stamp import router as stamp_router
from harmos.api.v1.sentinel import router as sentinel_router
from harmos.api.v1.chronicle import router as chronicle_router
from harmos.api.v1.conduit import router as conduit_router
from harmos.api.v1.genesis import router as genesis_router
from harmos.api.v1.machina import router as machina_router
from harmos.api.v1.studio import router as studio_router
from harmos.api.v1.auth import router as auth_router
from harmos.api.v1.fleet import router as fleet_router
from harmos.api.v1.waitlist import router as waitlist_router
from harmos.api.v1.websocket import router as ws_router
from harmos.api.v1.billing import router as billing_router
from harmos.api.v1.verdict import router as verdict_router
from harmos.api.v1.custodian import router as custodian_router
from harmos.api.v1.herald import router as herald_router
from harmos.api.v1.agora import router as agora_router
from harmos.api.v1.agent import router as agent_router
from harmos.api.v1.presenter import router as presenter_router
from harmos.api.v1.mcp import router as mcp_router
from harmos.api.v1.system_bridge import router as system_bridge_router
from harmos.api.v1.proxy import receipts_router, router as proxy_router
from harmos.api.v1.ask import router as ask_router
from harmos.api.v1.oracle_news import router as oracle_news_router

api_router = APIRouter(prefix="/v1")
api_router.include_router(system_bridge_router, tags=["System Bridge"])

api_router.include_router(conclave_router, tags=["Conclave"])
api_router.include_router(identity_sso_router, tags=["Identity"])
api_router.include_router(synod_router, tags=["Synod"])
api_router.include_router(oracle_router, tags=["Oracle"])
api_router.include_router(oracle_news_router, tags=["Oracle News"])
api_router.include_router(citadel_router, tags=["Citadel"])
api_router.include_router(stamp_router, tags=["Stamp"])
api_router.include_router(sentinel_router, tags=["Sentinel"])
api_router.include_router(chronicle_router, tags=["Chronicle"])
api_router.include_router(conduit_router, tags=["Conduit"])
api_router.include_router(genesis_router, tags=["Genesis"])
api_router.include_router(machina_router, tags=["Machina"])
api_router.include_router(studio_router, tags=["Studio"])
api_router.include_router(auth_router, tags=["Auth"])
api_router.include_router(fleet_router, tags=["Fleet"])
api_router.include_router(waitlist_router, tags=["Waitlist"])
api_router.include_router(ws_router, tags=["WebSocket"])
api_router.include_router(billing_router, tags=["Billing"])
api_router.include_router(verdict_router, tags=["Verdict"])
api_router.include_router(kun_router, tags=["KUN"])
api_router.include_router(custodian_router, tags=["Custodian"])
api_router.include_router(herald_router, tags=["Herald"])
api_router.include_router(agora_router, tags=["Agora"])
api_router.include_router(agent_router, tags=["Agent"])
api_router.include_router(presenter_router, tags=["Presenter"])
api_router.include_router(mcp_router, tags=["MCP"])

api_router.include_router(proxy_router, tags=["Proxy"])
api_router.include_router(receipts_router, tags=["Receipts"])
api_router.include_router(ask_router, tags=["Ask"])
api_router.include_router(trees_router, tags=["Trees"])
api_router.include_router(proof_router, tags=["Proof"])
api_router.include_router(marketplace_router, tags=["Marketplace"])

@api_router.api_route("/bazar", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
@api_router.api_route("/bazar/{rest:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
def marketplace_retired(rest: str = "") -> dict:
    """Marketplace concept retired; fail closed with HTTP 410 Gone."""
    from fastapi import HTTPException
    raise HTTPException(status_code=410, detail="marketplace retired")
