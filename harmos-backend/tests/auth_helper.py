"""Issue real API-key credentials through the auth plane, the way the stamp suite does."""

import asyncio

from harmos.services.identity_service import identity_store


def issue_api_headers(client, email, password, tenant_name):
    client.post("/v1/auth/register", json={
        "email": email, "password": password, "tenant_name": tenant_name, "plan": "enterprise"})
    tenant = identity_store.get_tenant(email)
    assert tenant is not None, "registration did not persist the tenant"
    tenant.plan = "enterprise"
    asyncio.run(identity_store.save_tenant(tenant))
    r = client.post("/v1/auth/login", json={"email": email, "password": password})
    token = r.json()["access_token"]
    r = client.post(
        "/v1/auth/api-keys",
        headers={"Authorization": f"Bearer {token}"},
        json={"label": tenant_name, "scopes": ["read", "write"], "is_test": True},
    )
    return {"X-Harmos-API-Key": r.json()["api_key"]}
