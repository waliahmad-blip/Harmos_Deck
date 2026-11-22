# -*- coding: utf-8 -*-
"""Harmos API v2 — the merged dispute surface.

Verdict and bazar are two halves of one dispute lifecycle. v2 mounts both under
one prefix so a dispute is one resource path, not two. No clients exist yet, so
there is no deprecation window. The v1 routes remain for now.
"""
from fastapi import APIRouter

from harmos.api.v1.verdict import router as verdict_router
from harmos.api.v1.bazar import router as bazar_router

v2_router = APIRouter(prefix="/v2")

v2_router.include_router(verdict_router, tags=["Verdict v2"])
v2_router.include_router(bazar_router, tags=["Bazar v2"])
