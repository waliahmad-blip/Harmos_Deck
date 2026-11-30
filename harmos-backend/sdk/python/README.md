# Harmos SDK - Python

Two operations. No trust in Harmos required for verification.

## Install

    pip install harmos-sdk

## Register a marketplace

    from harmos_sdk import HarmosClient

    with HarmosClient(api_key="harmos_live_...") as client:
        result = client.register_marketplace(
            slug="my-market",
            name="My Market",
            realm_type="B2B",
        )
        print(result.realm_id)
        print(result.signer.public_key_hex)
        print(result.seed_hex)   # shown ONCE - store it

The server stores only `public_key_hex`. The private key derived from
`seed_hex` never leaves your machine.

## Verify a signature

    from harmos_sdk import HarmosClient

    with HarmosClient() as client:          # no api_key needed
        result = client.verify(
            key_id="key_abc123",
            payload=b'{"order":42}',
            signature_hex="9a4f...",
        )
        if result.verified:
            print("valid")
        else:
            print("invalid:", result.reason_code)

`verified: false` is a result, not an error. The HTTP status is 200 either
way, and `reason_code` names why.

## Errors

| Exception | Status | Meaning |
|---|---|---|
| `HarmosAuthError` | 401/403 | credential missing, invalid, or lacks scope |
| `HarmosConflictError` | 409 | resource already exists |
| `HarmosValidationError` | 422 | request body failed validation |
| `HarmosUnavailableError` | 503 | signer unavailable; see `retry_after_s` |
| `HarmosError` | other | base class, carries status and body |
