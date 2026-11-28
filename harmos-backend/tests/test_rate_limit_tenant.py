# -*- coding: utf-8 -*-
"""Rate limit — per-tenant key_func."""
from __future__ import annotations
import pytest
from unittest.mock import MagicMock
from harmos.middleware import _tenant_or_ip


def test_tenant_key_when_authenticated():
    """Authenticated request → tenant:<id>"""
    req = MagicMock()
    req.state.tenant_id = "tenant-abc"
    assert _tenant_or_ip(req) == "tenant:tenant-abc"


def test_ip_key_when_anonymous():
    """Anonymous request → ip:<addr>"""
    req = MagicMock()
    req.state.tenant_id = None
    req.client.host = "1.2.3.4"
    key = _tenant_or_ip(req)
    assert key.startswith("ip:")


def test_tenant_isolation():
    """Two tenants get different keys — no shared bucket."""
    req_a = MagicMock()
    req_a.state.tenant_id = "tenant-a"
    req_b = MagicMock()
    req_b.state.tenant_id = "tenant-b"
    assert _tenant_or_ip(req_a) != _tenant_or_ip(req_b)


def test_tenant_and_ip_do_not_collide():
    """tenant:foo and ip:foo are distinct keys."""
    req_t = MagicMock()
    req_t.state.tenant_id = "foo"
    req_i = MagicMock()
    req_i.state.tenant_id = None
    req_i.client.host = "foo"
    assert _tenant_or_ip(req_t) != _tenant_or_ip(req_i)
