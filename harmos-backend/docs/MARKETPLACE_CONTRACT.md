# Harmos Marketplace Integration Contract

**Version:** 1.1
**Status:** M1 + M2 live

## What you get

For every transaction: ML-DSA-87 quantum-proof signatures, tamper-evident chain, independent verification by any party, cross-realm reputation.

## Flow

1. `POST /v1/marketplace/register` → realm_id, signer, seed_hex, delegation
2. Store seed_hex securely (Harmos never sees it again)
3. Sign payloads locally with seed_hex
4. `POST /v1/marketplace/verify` → verified: bool (any party can call)
5. Share receipt; buyer verifies independently

**Private key never leaves your infrastructure.** Harmos stores only public_key_hex.

## Registration

`POST /v1/marketplace/register` — auth: herald session

Request: `{slug, name, realm_type, tagline?, accent?}`

Response (201): `{realm_id, signer: {key_id, public_key_hex, key_class, realm_scope}, delegation: {body, signature_hex}, seed_hex, created_at}`

Errors: 409 duplicate slug, 503 signer unavailable (retry with Retry-After)

**CRITICAL:** seed_hex is 64 hex chars. Store in vault. Losing it requires re-registration.

## Verification

`POST /v1/marketplace/verify` — auth: none (public)

Request: `{key_id, payload_b64, signature_hex, context?}`

Response (200): `{verified: bool, key_id, public_key_hex, realm_id, checked_at, reason}`

`verified: false` is a result, not an error. HTTP 200 always.

## Signing protocol

- Algorithm: ML-DSA-87 (FIPS 204)
- Digest: SHA-512
- Signature: 9,254 hex chars
- Context: `HARMOS-SIG-V2:marketplace:verify` (default)

Canonical JSON: `json.dumps(payload, sort_keys=True, separators=(",", ":"))`

## Multi-tenant model

Each marketplace is a realm. Isolated: signers, fees, rules, branding. Shared: Herald identity, reputation, court, chain.

## Security properties

| Property | Guarantee |
|---|---|
| Signature unforgeability | ML-DSA-87 (FIPS 204) |
| Chain tamper-evidence | SHA-512 Merkle chain |
| Replay prevention | Context-bound signatures |
| Key isolation | Private key never leaves tenant |
| Verifier independence | Any party verifies without trusting Harmos |

## Changelog

| Version | Date | Changes |
|---|---|---|
| 1.0 | 2026-11-27 | M1 shipped |
| 1.1 | 2026-11-27 | M2 shipped: POST /v1/marketplace/verify |
