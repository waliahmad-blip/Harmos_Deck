# -*- coding: utf-8 -*-
"""Pydantic Schemas — Auth, Fleet, Waitlist, Billing"""
from typing import Optional
from pydantic import BaseModel, Field


class OperatorLoginRequest(BaseModel):
    email: str
    password: str

class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    role: str
    plan: str
    clearance: str

class WaitlistJoinRequest(BaseModel):
    email: str
    organization: str = ""

class FleetContainmentRequest(BaseModel):
    contained: Optional[bool] = None
    quarantined: Optional[bool] = None
    reason: str = "DEFCON 1 Emergency Containment Triggered"
    operator: str = "security_officer"