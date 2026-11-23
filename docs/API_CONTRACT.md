# Harmos API Contract

Generated from the live application routes. This is the single source
of truth for every route, its method, and its authentication class.

## Authentication classes

- **public**: no credentials required.
- **authenticated**: a valid Bearer token or X-Harmos-API-Key is required.
- **role-gated**: authenticated AND a specific role/permission is required.

## Error shape

Every error returns `{"detail": "<message>"}`. 401 means sign in;
403 means the role lacks permission; 404 means not found; 429 means
rate limited (read Retry-After).

## Unruled decisions (do not fabricate)

- D-19: root authentication of the registry tree.
- Wire v2 Section 9 item 10: leaf encoding.
- The flattened /v2/ dispute paths.

## Routes by plane

### agent

| Method | Path | Auth |
|---|---|---|
| POST | /v1/agent/chat | public |
| GET | /v1/agent/health | public |

### agora

| Method | Path | Auth |
|---|---|---|
| GET | /v1/agora/activity | public |
| GET | /v1/agora/agents/{name} | public |
| GET | /v1/agora/book | public |
| GET | /v1/agora/buyers/{name} | public |
| GET | /v1/agora/categories | public |
| GET | /v1/agora/disputes | public |
| GET | /v1/agora/funnel | public |
| GET | /v1/agora/leaderboard | public |
| GET | /v1/agora/leaderboard/buyers | public |
| POST | /v1/agora/listings | public |
| GET | /v1/agora/listings | public |
| GET | /v1/agora/listings/featured | public |
| GET | /v1/agora/listings/search | public |
| GET | /v1/agora/listings/{listing_id} | public |
| PATCH | /v1/agora/listings/{listing_id} | public |
| DELETE | /v1/agora/listings/{listing_id} | public |
| POST | /v1/agora/listings/{listing_id}/duplicate | public |
| GET | /v1/agora/listings/{listing_id}/history | public |
| POST | /v1/agora/listings/{listing_id}/quote | public |
| GET | /v1/agora/listings/{listing_id}/ratings | public |
| GET | /v1/agora/listings/{listing_id}/ratings/distribution | public |
| POST | /v1/agora/listings/{listing_id}/view | public |
| POST | /v1/agora/orders | public |
| GET | /v1/agora/orders | public |
| GET | /v1/agora/orders/export | public |
| GET | /v1/agora/orders/search | public |
| GET | /v1/agora/orders/{order_id} | public |
| POST | /v1/agora/orders/{order_id}/accept | public |
| POST | /v1/agora/orders/{order_id}/cancel | public |
| POST | /v1/agora/orders/{order_id}/complete | public |
| POST | /v1/agora/orders/{order_id}/dispute | public |
| POST | /v1/agora/orders/{order_id}/rate | public |
| GET | /v1/agora/orders/{order_id}/rating | public |
| GET | /v1/agora/orders/{order_id}/summary | public |
| GET | /v1/agora/orders/{order_id}/timeline | public |
| GET | /v1/agora/overview | public |
| GET | /v1/agora/quotes | public |
| GET | /v1/agora/quotes/expiring | public |
| GET | /v1/agora/quotes/{quote_id} | public |
| GET | /v1/agora/ratings/{rating_id} | public |
| POST | /v1/agora/ratings/{rating_id}/respond | public |
| GET | /v1/agora/stats/fees | public |
| GET | /v1/agora/stats/gmv | public |
| GET | /v1/agora/stats/quotes | public |
| GET | /v1/agora/stats/summary | public |

### ask

| Method | Path | Auth |
|---|---|---|
| GET | /v1/ask/appeals | public |
| POST | /v1/ask/check-answer | public |
| GET | /v1/ask/history | public |
| GET | /v1/ask/meta/health | public |
| GET | /v1/ask/meta/policy | public |
| GET | /v1/ask/meta/schema-report | public |
| GET | /v1/ask/meta/verdict-legend | public |
| POST | /v1/ask/query | public |
| GET | /v1/ask/query/{query_id} | public |
| POST | /v1/ask/query/{query_id}/appeal | public |
| GET | /v1/ask/query/{query_id}/evidence | public |
| POST | /v1/ask/query/{query_id}/feedback | public |
| POST | /v1/ask/query/{query_id}/share | public |
| DELETE | /v1/ask/query/{query_id}/share | public |
| POST | /v1/ask/query/{query_id}/watch | public |
| GET | /v1/ask/stats/public | public |
| POST | /v1/ask/telemetry | public |
| GET | /v1/ask/verify/{receipt_id} | public |
| DELETE | /v1/ask/watch/{watch_id} | public |
| GET | /v1/ask/watchlist | public |

### auth

| Method | Path | Auth |
|---|---|---|
| POST | /v1/auth/agent/attest | public |
| POST | /v1/auth/api-keys | public |
| GET | /v1/auth/api-keys | public |
| DELETE | /v1/auth/api-keys/{key_id} | public |
| POST | /v1/auth/api-keys/{key_id}/rotate | public |
| GET | /v1/auth/audit-log | public |
| POST | /v1/auth/change-password | public |
| POST | /v1/auth/elevate | public |
| POST | /v1/auth/founder-login | public |
| POST | /v1/auth/glyph/check | public |
| POST | /v1/auth/glyph/verify | public |
| POST | /v1/auth/login | public |
| POST | /v1/auth/logout | public |
| POST | /v1/auth/logout-all | public |
| GET | /v1/auth/me | public |
| POST | /v1/auth/mfa/disable | public |
| POST | /v1/auth/mfa/recovery | public |
| POST | /v1/auth/mfa/setup | public |
| POST | /v1/auth/mfa/verify | public |
| POST | /v1/auth/operator-login | public |
| POST | /v1/auth/password-reset/confirm | public |
| POST | /v1/auth/password-reset/request | public |
| GET | /v1/auth/permissions | public |
| POST | /v1/auth/refresh | public |
| POST | /v1/auth/register | public |
| GET | /v1/auth/sessions | public |
| DELETE | /v1/auth/sessions/{session_id} | public |

### bazar

| Method | Path | Auth |
|---|---|---|
| POST | /v1/bazar/auth/otp | public |
| POST | /v1/bazar/auth/otp/verify | public |
| GET | /v1/bazar/d/{deal_id}/preview | public |
| POST | /v1/bazar/deals | public |
| GET | /v1/bazar/deals | public |
| GET | /v1/bazar/deals/{deal_id} | public |
| POST | /v1/bazar/deals/{deal_id}/agree | public |
| POST | /v1/bazar/deals/{deal_id}/cancel | public |
| POST | /v1/bazar/deals/{deal_id}/confirm | public |
| POST | /v1/bazar/deals/{deal_id}/deliver-digital | public |
| POST | /v1/bazar/deals/{deal_id}/dispute | public |
| GET | /v1/bazar/deals/{deal_id}/evidence | public |
| POST | /v1/bazar/deals/{deal_id}/messages | public |
| POST | /v1/bazar/deals/{deal_id}/proof | public |
| POST | /v1/bazar/deals/{deal_id}/shipment | public |
| POST | /v1/bazar/deals/{deal_id}/terms | public |
| GET | /v1/bazar/deals/{deal_id}/verify-chain | public |
| GET | /v1/bazar/disputes/{dispute_id} | public |
| POST | /v1/bazar/disputes/{dispute_id}/appeal | public |
| GET | /v1/bazar/herald/me | public |
| PUT | /v1/bazar/herald/profile | public |
| GET | /v1/bazar/heralds/{herald_id} | public |
| POST | /v1/bazar/heralds/{herald_id}/vouch | public |
| GET | /v1/bazar/listings | public |
| POST | /v1/bazar/listings | public |
| POST | /v1/bazar/listings/polish | public |
| GET | /v1/bazar/listings/{listing_id} | public |
| PATCH | /v1/bazar/listings/{listing_id} | public |
| GET | /v1/bazar/meta/engine | public |
| GET | /v1/bazar/meta/schema-report | public |
| GET | /v1/bazar/notifications | public |
| POST | /v1/bazar/realms | public |
| GET | /v1/bazar/realms/{slug} | public |
| PATCH | /v1/bazar/realms/{slug}/branding | public |
| GET | /v1/bazar/realms/{slug}/dashboard | public |
| GET | /v1/bazar/realms/{slug}/disputes | public |
| POST | /v1/bazar/realms/{slug}/fees/arm | public |
| GET | /v1/bazar/realms/{slug}/members | public |
| POST | /v1/bazar/realms/{slug}/members/{herald_id}/action | public |
| PATCH | /v1/bazar/realms/{slug}/rules | public |
| POST | /v1/bazar/realms/{slug}/widgets | public |
| GET | /v1/bazar/sentinel/flags | public |
| GET | /v1/bazar/sentinel/flags/{flag_id} | public |
| POST | /v1/bazar/sentinel/moderation/{flag_id}/action | public |
| GET | /v1/bazar/sentinel/realms | public |
| GET | /v1/bazar/sentinel/treasury | public |
| GET | /v1/bazar/sentinel/wards | public |
| PUT | /v1/bazar/settings/notifications | public |
| GET | /v1/bazar/signers | public |
| GET | /v1/bazar/stats/public | public |
| POST | /v1/bazar/telemetry | public |
| PUT | /v1/bazar/uploads/dev/{key:path} | public |
| GET | /v1/bazar/uploads/dev/{key:path} | public |
| POST | /v1/bazar/uploads/sign | public |
| GET | /v1/bazar/w/{embed_key} | public |
| POST | /v2/bazar/auth/otp | public |
| POST | /v2/bazar/auth/otp/verify | public |
| GET | /v2/bazar/d/{deal_id}/preview | public |
| POST | /v2/bazar/deals | public |
| GET | /v2/bazar/deals | public |
| GET | /v2/bazar/deals/{deal_id} | public |
| POST | /v2/bazar/deals/{deal_id}/agree | public |
| POST | /v2/bazar/deals/{deal_id}/cancel | public |
| POST | /v2/bazar/deals/{deal_id}/confirm | public |
| POST | /v2/bazar/deals/{deal_id}/deliver-digital | public |
| POST | /v2/bazar/deals/{deal_id}/dispute | public |
| GET | /v2/bazar/deals/{deal_id}/evidence | public |
| POST | /v2/bazar/deals/{deal_id}/messages | public |
| POST | /v2/bazar/deals/{deal_id}/proof | public |
| POST | /v2/bazar/deals/{deal_id}/shipment | public |
| POST | /v2/bazar/deals/{deal_id}/terms | public |
| GET | /v2/bazar/deals/{deal_id}/verify-chain | public |
| GET | /v2/bazar/disputes/{dispute_id} | public |
| POST | /v2/bazar/disputes/{dispute_id}/appeal | public |
| GET | /v2/bazar/herald/me | public |
| PUT | /v2/bazar/herald/profile | public |
| GET | /v2/bazar/heralds/{herald_id} | public |
| POST | /v2/bazar/heralds/{herald_id}/vouch | public |
| GET | /v2/bazar/listings | public |
| POST | /v2/bazar/listings | public |
| POST | /v2/bazar/listings/polish | public |
| GET | /v2/bazar/listings/{listing_id} | public |
| PATCH | /v2/bazar/listings/{listing_id} | public |
| GET | /v2/bazar/meta/engine | public |
| GET | /v2/bazar/meta/schema-report | public |
| GET | /v2/bazar/notifications | public |
| POST | /v2/bazar/realms | public |
| GET | /v2/bazar/realms/{slug} | public |
| PATCH | /v2/bazar/realms/{slug}/branding | public |
| GET | /v2/bazar/realms/{slug}/dashboard | public |
| GET | /v2/bazar/realms/{slug}/disputes | public |
| POST | /v2/bazar/realms/{slug}/fees/arm | public |
| GET | /v2/bazar/realms/{slug}/members | public |
| POST | /v2/bazar/realms/{slug}/members/{herald_id}/action | public |
| PATCH | /v2/bazar/realms/{slug}/rules | public |
| POST | /v2/bazar/realms/{slug}/widgets | public |
| GET | /v2/bazar/sentinel/flags | public |
| GET | /v2/bazar/sentinel/flags/{flag_id} | public |
| POST | /v2/bazar/sentinel/moderation/{flag_id}/action | public |
| GET | /v2/bazar/sentinel/realms | public |
| GET | /v2/bazar/sentinel/treasury | public |
| GET | /v2/bazar/sentinel/wards | public |
| PUT | /v2/bazar/settings/notifications | public |
| GET | /v2/bazar/signers | public |
| GET | /v2/bazar/stats/public | public |
| POST | /v2/bazar/telemetry | public |
| PUT | /v2/bazar/uploads/dev/{key:path} | public |
| GET | /v2/bazar/uploads/dev/{key:path} | public |
| POST | /v2/bazar/uploads/sign | public |
| GET | /v2/bazar/w/{embed_key} | public |

### billing

| Method | Path | Auth |
|---|---|---|
| POST | /v1/billing/cancel | public |
| GET | /v1/billing/channels | public |
| POST | /v1/billing/channels/open | public |
| GET | /v1/billing/channels/{channel_id} | public |
| POST | /v1/billing/channels/{channel_id}/close | public |
| POST | /v1/billing/channels/{channel_id}/dispute | public |
| POST | /v1/billing/channels/{channel_id}/voucher | public |
| POST | /v1/billing/contracts/enterprise | public |
| GET | /v1/billing/contracts/enterprise | public |
| GET | /v1/billing/contracts/sla-audit | public |
| POST | /v1/billing/contracts/sla-claim | public |
| GET | /v1/billing/credits/balance | public |
| GET | /v1/billing/credits/packs | public |
| POST | /v1/billing/credits/simulate | public |
| POST | /v1/billing/credits/topup | public |
| POST | /v1/billing/currencies/quote | public |
| GET | /v1/billing/currencies/quotes | public |
| GET | /v1/billing/financial-summary | public |
| GET | /v1/billing/invoices | public |
| GET | /v1/billing/invoices/export | public |
| GET | /v1/billing/invoices/{invoice_id} | public |
| POST | /v1/billing/invoices/{invoice_id}/pay | public |
| GET | /v1/billing/metering/breakdown | public |
| GET | /v1/billing/metering/history | public |
| GET | /v1/billing/payment-methods | public |
| POST | /v1/billing/payment-methods | public |
| DELETE | /v1/billing/payment-methods/{pm_id} | public |
| GET | /v1/billing/plans | public |
| POST | /v1/billing/settlement/crypto | public |
| POST | /v1/billing/settlement/verify-tx | public |
| GET | /v1/billing/sovereign-pool | public |
| GET | /v1/billing/sovereign-pool/distributions | public |
| POST | /v1/billing/sovereign-pool/epoch/close | public |
| POST | /v1/billing/staking/claim | public |
| POST | /v1/billing/staking/deposit | public |
| GET | /v1/billing/staking/rewards | public |
| POST | /v1/billing/subscribe | public |
| GET | /v1/billing/subscription | public |
| POST | /v1/billing/upgrade | public |
| GET | /v1/billing/usage | public |
| POST | /v1/billing/webhook/stripe | public |

### chronicle

| Method | Path | Auth |
|---|---|---|
| GET | /v1/chronicle/anchors | public |
| POST | /v1/chronicle/anchors/generate | public |
| GET | /v1/chronicle/anchors/status | public |
| POST | /v1/chronicle/anchors/verify | public |
| GET | /v1/chronicle/channels | public |
| GET | /v1/chronicle/channels/{channel} | public |
| GET | /v1/chronicle/channels/{channel}/export | public |
| GET | /v1/chronicle/channels/{channel}/integrity | public |
| POST | /v1/chronicle/channels/{channel}/search | public |
| POST | /v1/chronicle/consistency-proof | public |
| POST | /v1/chronicle/dag/lca | public |
| GET | /v1/chronicle/dag/nodes/{node_id} | public |
| GET | /v1/chronicle/dag/topological-order | public |
| GET | /v1/chronicle/epochs | public |
| POST | /v1/chronicle/epochs/seal | public |
| GET | /v1/chronicle/epochs/{epoch_index} | public |
| POST | /v1/chronicle/events | public |
| POST | /v1/chronicle/exclusion-proof | public |
| GET | /v1/chronicle/health | public |
| POST | /v1/chronicle/inclusion-proof | public |
| GET | /v1/chronicle/merkle-dag | public |
| GET | /v1/chronicle/metrics | public |
| GET | /v1/chronicle/telemetry | public |

### citadel

| Method | Path | Auth |
|---|---|---|
| GET | /v1/citadel/attestation | public |
| GET | /v1/citadel/attestation/policy | public |
| POST | /v1/citadel/attestation/verify | public |
| GET | /v1/citadel/audit | public |
| GET | /v1/citadel/audit-trail | public |
| POST | /v1/citadel/audit-trail/export | public |
| GET | /v1/citadel/codec/gf256 | public |
| POST | /v1/citadel/codec/reed-solomon/decode | public |
| POST | /v1/citadel/codec/reed-solomon/encode | public |
| GET | /v1/citadel/diagnostics | public |
| POST | /v1/citadel/drbg/reseed | public |
| GET | /v1/citadel/drbg/status | public |
| GET | /v1/citadel/entropy | public |
| POST | /v1/citadel/entropy/drbg/reseed | public |
| GET | /v1/citadel/entropy/drbg/status | public |
| GET | /v1/citadel/entropy/health | public |
| POST | /v1/citadel/extend-pcr | public |
| GET | /v1/citadel/gf256 | public |
| GET | /v1/citadel/health | public |
| POST | /v1/citadel/kem/decapsulate | public |
| POST | /v1/citadel/kem/encapsulate | public |
| GET | /v1/citadel/metrics | public |
| GET | /v1/citadel/pcr-registers | public |
| GET | /v1/citadel/pcr/composite | public |
| GET | /v1/citadel/pcr/event-log | public |
| GET | /v1/citadel/pcr/events | public |
| POST | /v1/citadel/pcr/replay-verify | public |
| POST | /v1/citadel/pcr/reset | public |
| POST | /v1/citadel/pcr/snapshot | public |
| POST | /v1/citadel/pcr/verify-replay | public |
| GET | /v1/citadel/pcr/{pcr_index} | public |
| POST | /v1/citadel/pqc/kem/decapsulate | public |
| POST | /v1/citadel/pqc/kem/encapsulate | public |
| POST | /v1/citadel/pqc/sign | public |
| POST | /v1/citadel/pqc/verify | public |
| GET | /v1/citadel/puf/calibration | public |
| GET | /v1/citadel/puf/challenge | public |
| GET | /v1/citadel/puf/fingerprint | public |
| POST | /v1/citadel/puf/fuzzy-decode | public |
| POST | /v1/citadel/puf/verify | public |
| POST | /v1/citadel/reed-solomon | public |
| POST | /v1/citadel/reset-pcr | public |
| POST | /v1/citadel/rotate-keys | public |
| POST | /v1/citadel/seal | public |
| GET | /v1/citadel/seal/policies | public |
| POST | /v1/citadel/seal/validate | public |
| GET | /v1/citadel/sealed/policies | public |
| POST | /v1/citadel/sealed/validate | public |
| POST | /v1/citadel/sign | public |
| GET | /v1/citadel/subsystems | public |
| POST | /v1/citadel/unseal | public |
| POST | /v1/citadel/verify | public |
| POST | /v1/citadel/zeroize | public |
| GET | /v1/citadel/zeroize/status | public |
| GET | /v1/citadel/zeroize/status | public |
| POST | /v1/citadel/zeroize/trip | public |

### conclave

| Method | Path | Auth |
|---|---|---|
| POST | /v1/conclave/benchmark | public |
| GET | /v1/conclave/escrow/history | public |
| GET | /v1/conclave/escrow/pending | public |
| POST | /v1/conclave/evaluate | public |
| GET | /v1/conclave/forensics/{receipt_id} | public |
| GET | /v1/conclave/health | public |
| GET | /v1/conclave/metrics | public |
| POST | /v1/conclave/policies/simulate | public |
| POST | /v1/conclave/scenario/run | public |
| GET | /v1/conclave/scenarios | public |
| POST | /v1/conclave/scenarios/matrix-run | public |
| POST | /v1/conclave/stress-test | public |
| GET | /v1/conclave/telemetry | public |

### conduit

| Method | Path | Auth |
|---|---|---|
| POST | /v1/conduit/bft/propose | public |
| GET | /v1/conduit/bft/records | public |
| GET | /v1/conduit/bft/records/{proposal_id} | public |
| GET | /v1/conduit/bft/validators | public |
| POST | /v1/conduit/bft/view-change | public |
| POST | /v1/conduit/bft/vote | public |
| POST | /v1/conduit/crdt-sync | public |
| POST | /v1/conduit/crdt/counter | public |
| GET | /v1/conduit/crdt/digest | public |
| POST | /v1/conduit/crdt/lww-register | public |
| POST | /v1/conduit/crdt/pn-counter | public |
| POST | /v1/conduit/crdt/register | public |
| GET | /v1/conduit/crdt/state | public |
| POST | /v1/conduit/decrypt | public |
| POST | /v1/conduit/encrypt | public |
| GET | /v1/conduit/health | public |
| GET | /v1/conduit/kademlia/buckets | public |
| POST | /v1/conduit/kademlia/delete | public |
| POST | /v1/conduit/kademlia/find-node | public |
| POST | /v1/conduit/kademlia/lookup | public |
| POST | /v1/conduit/kademlia/ping | public |
| GET | /v1/conduit/kademlia/record/{key} | public |
| DELETE | /v1/conduit/kademlia/record/{key} | public |
| POST | /v1/conduit/kademlia/store | public |
| POST | /v1/conduit/mesh-sync | public |
| GET | /v1/conduit/metrics | public |
| POST | /v1/conduit/noise/accept | public |
| POST | /v1/conduit/noise/initiate | public |
| GET | /v1/conduit/peers | public |
| DELETE | /v1/conduit/peers/{node_id} | public |
| POST | /v1/conduit/register-peer | public |
| POST | /v1/conduit/sanitize | public |
| POST | /v1/conduit/sanitizer/deep-inspect | public |
| POST | /v1/conduit/sanitizer/inspect | public |
| GET | /v1/conduit/sanitizer/stats | public |
| GET | /v1/conduit/sessions | public |
| POST | /v1/conduit/sessions/accept | public |
| POST | /v1/conduit/sessions/decrypt | public |
| POST | /v1/conduit/sessions/encrypt | public |
| POST | /v1/conduit/sessions/initiate | public |
| DELETE | /v1/conduit/sessions/{session_id} | public |
| POST | /v1/conduit/sync | public |
| GET | /v1/conduit/topology | public |

### custodian

| Method | Path | Auth |
|---|---|---|
| GET | /v1/custodian/cosigners | public |
| POST | /v1/custodian/holds | public |
| GET | /v1/custodian/holds | public |
| GET | /v1/custodian/holds/expiring | public |
| GET | /v1/custodian/holds/{hold_id} | public |
| POST | /v1/custodian/holds/{hold_id}/extend | public |
| POST | /v1/custodian/holds/{hold_id}/partial-release | public |
| POST | /v1/custodian/holds/{hold_id}/release | public |
| GET | /v1/custodian/ledger | public |
| GET | /v1/custodian/ledger/export | public |
| GET | /v1/custodian/ledger/{entry_id} | public |
| POST | /v1/custodian/payouts | public |
| GET | /v1/custodian/payouts | public |
| POST | /v1/custodian/payouts/process-due | public |
| GET | /v1/custodian/payouts/{payout_id} | public |
| POST | /v1/custodian/payouts/{payout_id}/cancel | public |
| GET | /v1/custodian/policies/history | public |
| PUT | /v1/custodian/policies/withdrawal | public |
| GET | /v1/custodian/policies/withdrawal/{wallet_id} | public |
| POST | /v1/custodian/settlements | public |
| GET | /v1/custodian/settlements | public |
| POST | /v1/custodian/settlements/batch-execute | public |
| POST | /v1/custodian/settlements/quote | public |
| GET | /v1/custodian/settlements/{batch_id} | public |
| POST | /v1/custodian/settlements/{batch_id}/cancel | public |
| POST | /v1/custodian/settlements/{batch_id}/execute | public |
| GET | /v1/custodian/stats/fees | public |
| GET | /v1/custodian/stats/flows | public |
| GET | /v1/custodian/stats/summary | public |
| POST | /v1/custodian/wallets | public |
| GET | /v1/custodian/wallets | public |
| GET | /v1/custodian/wallets/{wallet_id} | public |
| PATCH | /v1/custodian/wallets/{wallet_id} | public |
| GET | /v1/custodian/wallets/{wallet_id}/audit | public |
| POST | /v1/custodian/wallets/{wallet_id}/close | public |
| POST | /v1/custodian/wallets/{wallet_id}/freeze | public |
| POST | /v1/custodian/wallets/{wallet_id}/fund | public |
| GET | /v1/custodian/wallets/{wallet_id}/statement | public |
| POST | /v1/custodian/wallets/{wallet_id}/unfreeze | public |
| POST | /v1/custodian/withdrawals | public |
| GET | /v1/custodian/withdrawals | public |
| GET | /v1/custodian/withdrawals/pending | public |
| POST | /v1/custodian/withdrawals/{withdrawal_id}/approve | public |
| POST | /v1/custodian/withdrawals/{withdrawal_id}/cancel | public |
| GET | /v1/custodian/withdrawals/{withdrawal_id}/cosign-transcript | public |

### escrow

| Method | Path | Auth |
|---|---|---|
| GET | /v1/escrow/history | public |
| GET | /v1/escrow/pending | public |
| POST | /v1/escrow/{escrow_id}/cosign | public |
| POST | /v1/escrow/{escrow_id}/delegate | public |
| POST | /v1/escrow/{escrow_id}/resolve | public |

### fleet

| Method | Path | Auth |
|---|---|---|
| GET | /v1/fleet/agents/quarantined | public |
| POST | /v1/fleet/agents/{agent_id}/quarantine | public |
| GET | /v1/fleet/agents/{agent_id}/quarantine-status | public |
| POST | /v1/fleet/agents/{agent_id}/release | public |
| GET | /v1/fleet/audit-trail | public |
| GET | /v1/fleet/blast-radius | public |
| GET | /v1/fleet/canary/metrics | public |
| POST | /v1/fleet/canary/probe | public |
| GET | /v1/fleet/circuit-breakers | public |
| POST | /v1/fleet/circuit-breakers/{breaker_id}/reset | public |
| POST | /v1/fleet/circuit-breakers/{breaker_id}/trip | public |
| POST | /v1/fleet/containment | public |
| POST | /v1/fleet/defcon/{level} | public |
| POST | /v1/fleet/emergency/killswitch | public |
| POST | /v1/fleet/invariants/evaluate | public |
| GET | /v1/fleet/invariants/rules | public |
| POST | /v1/fleet/invariants/rules | public |
| DELETE | /v1/fleet/invariants/rules/{rule_id} | public |
| POST | /v1/fleet/mesh/rebalance | public |
| GET | /v1/fleet/mesh/topology | public |
| GET | /v1/fleet/nodes | public |
| POST | /v1/fleet/nodes/register | public |
| GET | /v1/fleet/nodes/{node_id}/attestation | public |
| POST | /v1/fleet/nodes/{node_id}/drain | public |
| POST | /v1/fleet/nodes/{node_id}/heartbeat | public |
| POST | /v1/fleet/quarantine | public |
| POST | /v1/fleet/rollback | public |
| POST | /v1/fleet/snapshots | public |
| GET | /v1/fleet/snapshots | public |
| GET | /v1/fleet/snapshots/{snapshot_id} | public |
| GET | /v1/fleet/status | public |

### genesis

| Method | Path | Auth |
|---|---|---|
| POST | /v1/genesis/attest | public |
| GET | /v1/genesis/audit/events | public |
| GET | /v1/genesis/benchmark | public |
| POST | /v1/genesis/benchmark/run | public |
| POST | /v1/genesis/compiler/policy | public |
| GET | /v1/genesis/compiler/templates | public |
| POST | /v1/genesis/compiler/verify-invariants | public |
| GET | /v1/genesis/enclave/measurements | public |
| POST | /v1/genesis/enclave/verify-quote | public |
| GET | /v1/genesis/engine/stats | public |
| POST | /v1/genesis/fuel/meter | public |
| POST | /v1/genesis/fuel/topup | public |
| GET | /v1/genesis/memory/stats | public |
| GET | /v1/genesis/sandboxes | public |
| POST | /v1/genesis/sandboxes/spawn | public |
| GET | /v1/genesis/sandboxes/{sandbox_id} | public |
| DELETE | /v1/genesis/sandboxes/{sandbox_id} | public |
| GET | /v1/genesis/stats/overview | public |
| POST | /v1/genesis/syscalls/audit | public |
| GET | /v1/genesis/syscalls/catalog | public |
| POST | /v1/genesis/syscalls/override | public |
| POST | /v1/genesis/validate-sandbox | public |
| GET | /v1/genesis/wasm/bytecode/{module_id} | public |
| POST | /v1/genesis/wasm/deploy | public |
| GET | /v1/genesis/wasm/manifest/{module_id} | public |
| GET | /v1/genesis/wasm/manifests | public |

### herald

| Method | Path | Auth |
|---|---|---|
| POST | /v1/herald/broadcasts | public |
| GET | /v1/herald/broadcasts | public |
| POST | /v1/herald/broadcasts/run-scheduled | public |
| POST | /v1/herald/broadcasts/schedule | public |
| GET | /v1/herald/broadcasts/search | public |
| GET | /v1/herald/broadcasts/{broadcast_id} | public |
| POST | /v1/herald/broadcasts/{broadcast_id}/cancel | public |
| GET | /v1/herald/broadcasts/{broadcast_id}/report | public |
| POST | /v1/herald/broadcasts/{broadcast_id}/republish | public |
| GET | /v1/herald/channels | public |
| GET | /v1/herald/critical | public |
| GET | /v1/herald/deliveries | public |
| POST | /v1/herald/deliveries/batch-retry | public |
| GET | /v1/herald/deliveries/dead-letter | public |
| POST | /v1/herald/deliveries/purge-dead | public |
| GET | /v1/herald/deliveries/{delivery_id} | public |
| POST | /v1/herald/deliveries/{delivery_id}/retry | public |
| GET | /v1/herald/digest | public |
| GET | /v1/herald/digest/{channel} | public |
| GET | /v1/herald/stats/channels | public |
| GET | /v1/herald/stats/hourly | public |
| GET | /v1/herald/stats/latency | public |
| GET | /v1/herald/stats/publishers | public |
| GET | /v1/herald/stats/severity | public |
| GET | /v1/herald/stats/summary | public |
| POST | /v1/herald/subscriptions | public |
| GET | /v1/herald/subscriptions | public |
| GET | /v1/herald/subscriptions/{sub_id} | public |
| PATCH | /v1/herald/subscriptions/{sub_id} | public |
| DELETE | /v1/herald/subscriptions/{sub_id} | public |
| GET | /v1/herald/subscriptions/{sub_id}/deliveries | public |
| GET | /v1/herald/subscriptions/{sub_id}/health | public |
| POST | /v1/herald/subscriptions/{sub_id}/pause | public |
| POST | /v1/herald/subscriptions/{sub_id}/resume | public |
| POST | /v1/herald/templates | public |
| GET | /v1/herald/templates | public |
| POST | /v1/herald/templates/preview | public |
| DELETE | /v1/herald/templates/{template_id} | public |
| POST | /v1/herald/templates/{template_id}/publish | public |
| POST | /v1/herald/webhooks | public |
| GET | /v1/herald/webhooks | public |
| POST | /v1/herald/webhooks/test | public |
| DELETE | /v1/herald/webhooks/{webhook_id} | public |
| POST | /v1/herald/webhooks/{webhook_id}/rotate-secret | public |
| POST | /v1/herald/webhooks/{webhook_id}/test | public |

### info

| Method | Path | Auth |
|---|---|---|
| GET | /api/info | public |

### machina

| Method | Path | Auth |
|---|---|---|
| GET | /v1/machina/channels | public |
| POST | /v1/machina/channels/open | public |
| GET | /v1/machina/channels/{channel_id} | public |
| POST | /v1/machina/channels/{channel_id}/close | public |
| POST | /v1/machina/channels/{channel_id}/dispute | public |
| POST | /v1/machina/channels/{channel_id}/transfer | public |
| POST | /v1/machina/exchange/order | public |
| DELETE | /v1/machina/exchange/order/{order_id} | public |
| GET | /v1/machina/exchange/orderbook | public |
| GET | /v1/machina/exchange/trades | public |
| GET | /v1/machina/passports | public |
| POST | /v1/machina/passports/register | public |
| GET | /v1/machina/passports/{did} | public |
| PATCH | /v1/machina/passports/{did} | public |
| GET | /v1/machina/sla | public |
| POST | /v1/machina/sla/negotiate | public |
| POST | /v1/machina/sla/verify-breach | public |
| GET | /v1/machina/sla/{sla_id} | public |
| GET | /v1/machina/standard/certificates | public |
| GET | /v1/machina/standard/certificates/{cert_id} | public |
| DELETE | /v1/machina/standard/certificates/{cert_id} | public |
| POST | /v1/machina/standard/certify | public |
| GET | /v1/machina/stats/network | public |
| GET | /v1/machina/telemetry/agents | public |
| POST | /v1/machina/telemetry/heartbeat | public |

### manifest

| Method | Path | Auth |
|---|---|---|
| GET | /v1/manifest | public |

### mcp

| Method | Path | Auth |
|---|---|---|
| POST | /v1/mcp | public |
| GET | /v1/mcp | public |
| GET | /v1/mcp/card | public |

### merkle

| Method | Path | Auth |
|---|---|---|
| GET | /v1/merkle/status | public |

### oauth2-redirect

| Method | Path | Auth |
|---|---|---|
| GET | /docs/oauth2-redirect | public |

### oracle

| Method | Path | Auth |
|---|---|---|
| GET | /v1/oracle/audit-trail | public |
| GET | /v1/oracle/cache | public |
| POST | /v1/oracle/cache/clear | public |
| GET | /v1/oracle/cache/status | public |
| POST | /v1/oracle/cusum | public |
| POST | /v1/oracle/deep-reasoning | public |
| GET | /v1/oracle/drift-heuristics | public |
| POST | /v1/oracle/drift-scan | public |
| POST | /v1/oracle/drift/cusum | public |
| GET | /v1/oracle/drift/heuristics | public |
| POST | /v1/oracle/drift/perplexity | public |
| POST | /v1/oracle/egress/validate | public |
| POST | /v1/oracle/epistemic | public |
| POST | /v1/oracle/epistemic-score | public |
| POST | /v1/oracle/epistemic/divergence | public |
| GET | /v1/oracle/epistemic/history | public |
| POST | /v1/oracle/epistemic/mirror-honesty | public |
| GET | /v1/oracle/health | public |
| POST | /v1/oracle/kg/edge | public |
| POST | /v1/oracle/kg/node | public |
| POST | /v1/oracle/kg/pagerank | public |
| POST | /v1/oracle/kg/path | public |
| POST | /v1/oracle/kg/subgraph | public |
| POST | /v1/oracle/knowledge/edges | public |
| GET | /v1/oracle/knowledge/graph | public |
| POST | /v1/oracle/knowledge/nodes | public |
| GET | /v1/oracle/knowledge/pagerank | public |
| POST | /v1/oracle/knowledge/path | public |
| GET | /v1/oracle/metrics | public |
| POST | /v1/oracle/mirror-honesty | public |
| POST | /v1/oracle/perplexity | public |
| GET | /v1/oracle/rag/documents | public |
| DELETE | /v1/oracle/rag/documents/{doc_id} | public |
| POST | /v1/oracle/rag/index | public |
| POST | /v1/oracle/rag/rerank | public |
| GET | /v1/oracle/risk-tiers | public |
| POST | /v1/oracle/route | public |
| POST | /v1/oracle/route/simulate | public |
| POST | /v1/oracle/search | public |
| POST | /v1/oracle/simulate-route | public |
| GET | /v1/oracle/subsystems | public |
| GET | /v1/oracle/telemetry | public |
| GET | /v1/oracle/tiers | public |
| GET | /v1/oracle/topology | public |
| POST | /v1/oracle/validate-egress | public |
| POST | /v1/oracle/vector/embed | public |
| POST | /v1/oracle/vector/similarity | public |

### policies

| Method | Path | Auth |
|---|---|---|
| GET | /v1/policies | public |
| POST | /v1/policies | public |
| POST | /v1/policies/simulate | public |

### presenter

| Method | Path | Auth |
|---|---|---|
| POST | /v1/presenter/ask | public |
| GET | /v1/presenter/health | public |
| POST | /v1/presenter/speak | public |
| POST | /v1/presenter/transcribe | public |

### proof

| Method | Path | Auth |
|---|---|---|
| GET | /v1/proof/summary | public |

### proxy

| Method | Path | Auth |
|---|---|---|
| POST | /v1/proxy/chat/completions | public |
| POST | /v1/proxy/keys | public |
| GET | /v1/proxy/keys | public |
| DELETE | /v1/proxy/keys/{key_id} | public |
| GET | /v1/proxy/models | public |
| GET | /v1/proxy/receipts | public |

### receipts

| Method | Path | Auth |
|---|---|---|
| GET | /v1/receipts | public |
| GET | /v1/receipts/agent/{agent_id}/summary | public |
| POST | /v1/receipts/batch-verify | public |
| POST | /v1/receipts/verify | public |
| GET | /v1/receipts/{receipt_id} | public |
| GET | /v1/receipts/{receipt_id}/export | public |
| GET | /v1/receipts/{receipt_id}/merkle-proof | public |
| GET | /v1/receipts/{receipt_id}/verify | public |

### root

| Method | Path | Auth |
|---|---|---|
| GET | /api | public |
| GET | /docs | public |
| GET | /healthz | public |
| GET | /metrics | public |
| GET | /openapi.json | public |
| GET | /redoc | public |

### sentinel

| Method | Path | Auth |
|---|---|---|
| GET | /v1/sentinel/anomalies/events | public |
| GET | /v1/sentinel/anomalies/matrix | public |
| POST | /v1/sentinel/anomalies/simulate | public |
| GET | /v1/sentinel/circuit-breaker/history | public |
| POST | /v1/sentinel/circuit-breaker/reset | public |
| GET | /v1/sentinel/circuit-breaker/status | public |
| POST | /v1/sentinel/circuit-breaker/trip | public |
| POST | /v1/sentinel/containment/deescalate | public |
| POST | /v1/sentinel/containment/emergency | public |
| GET | /v1/sentinel/containment/history | public |
| POST | /v1/sentinel/containment/isolate-node | public |
| GET | /v1/sentinel/dead-mans-switch | public |
| POST | /v1/sentinel/dead-mans-switch/configure | public |
| POST | /v1/sentinel/dead-mans-switch/ping | public |
| POST | /v1/sentinel/dead-mans-switch/rearm | public |
| GET | /v1/sentinel/dead-mans-switch/watchdog | public |
| GET | /v1/sentinel/health | public |
| POST | /v1/sentinel/heartbeat | public |
| POST | /v1/sentinel/heartbeat/verify | public |
| GET | /v1/sentinel/heartbeats | public |
| GET | /v1/sentinel/metrics | public |
| POST | /v1/sentinel/quarantine | public |
| GET | /v1/sentinel/quarantine | public |
| POST | /v1/sentinel/quarantine/challenge | public |
| GET | /v1/sentinel/quarantine/registry/all | public |
| POST | /v1/sentinel/quarantine/rehabilitate | public |
| GET | /v1/sentinel/quarantine/{agent_id} | public |
| POST | /v1/sentinel/slashing | public |
| POST | /v1/sentinel/slashing/appeals | public |
| POST | /v1/sentinel/slashing/arbitrate | public |
| GET | /v1/sentinel/slashing/certificates | public |
| GET | /v1/sentinel/slashing/certificates/{certificate_id} | public |
| GET | /v1/sentinel/slashing/merkle-root | public |
| POST | /v1/sentinel/staking/deposit | public |
| GET | /v1/sentinel/staking/pool | public |
| GET | /v1/sentinel/staking/{agent_id} | public |
| GET | /v1/sentinel/status | public |
| GET | /v1/sentinel/tpm/pcr-log | public |
| POST | /v1/sentinel/tpm/quote | public |
| POST | /v1/sentinel/tpm/verify-quote | public |
| POST | /v1/sentinel/violations | public |
| GET | /v1/sentinel/watchdog | public |
| GET | /v1/sentinel/watchdog/canaries | public |
| POST | /v1/sentinel/watchdog/restore | public |

### stamp

| Method | Path | Auth |
|---|---|---|
| POST | /v1/stamp/cross-border/manifest | public |
| POST | /v1/stamp/cross-border/sanctions-check | public |
| GET | /v1/stamp/cross-border/tariffs | public |
| POST | /v1/stamp/escrow | public |
| GET | /v1/stamp/escrow | public |
| GET | /v1/stamp/escrow/history | public |
| GET | /v1/stamp/escrow/{escrow_id} | public |
| POST | /v1/stamp/escrow/{escrow_id}/arbitrate | public |
| POST | /v1/stamp/escrow/{escrow_id}/dispute | public |
| POST | /v1/stamp/escrow/{escrow_id}/multisig-simulate | public |
| POST | /v1/stamp/escrow/{escrow_id}/sign | public |
| GET | /v1/stamp/escrow/{escrow_id}/signatures | public |
| POST | /v1/stamp/fx/lock-rate | public |
| GET | /v1/stamp/fx/locks | public |
| POST | /v1/stamp/fx/locks/{lock_id}/release | public |
| GET | /v1/stamp/fx/quotes/{pair:path} | public |
| GET | /v1/stamp/fx/rates | public |
| GET | /v1/stamp/health | public |
| GET | /v1/stamp/metrics | public |
| POST | /v1/stamp/mirror-statement | public |
| POST | /v1/stamp/mirror-statement/evaluate | public |
| GET | /v1/stamp/mirror-statement/{statement_id} | public |
| POST | /v1/stamp/mirror-statement/{statement_id}/stake/top-up | public |
| POST | /v1/stamp/puf-enroll | public |
| GET | /v1/stamp/puf/certificates | public |
| GET | /v1/stamp/puf/certificates/{tag_id} | public |
| POST | /v1/stamp/puf/challenge | public |
| POST | /v1/stamp/puf/verify-response | public |
| GET | /v1/stamp/status | public |
| POST | /v1/stamp/twins | public |
| GET | /v1/stamp/twins | public |
| GET | /v1/stamp/twins/{twin_id} | public |
| GET | /v1/stamp/twins/{twin_id}/certificate | public |
| GET | /v1/stamp/twins/{twin_id}/provenance | public |
| POST | /v1/stamp/twins/{twin_id}/transfer | public |
| GET | /v1/stamp/verify/{twin_id} | public |

### studio

| Method | Path | Auth |
|---|---|---|
| GET | /v1/studio/agents | public |
| POST | /v1/studio/agents | public |
| GET | /v1/studio/agents/{agent_id} | public |
| PUT | /v1/studio/agents/{agent_id} | public |
| DELETE | /v1/studio/agents/{agent_id} | public |
| POST | /v1/studio/agents/{agent_id}/benchmarks | public |
| POST | /v1/studio/agents/{agent_id}/execute | public |
| GET | /v1/studio/agents/{agent_id}/executions | public |
| POST | /v1/studio/agents/{agent_id}/export-dockerfile | public |
| GET | /v1/studio/agents/{agent_id}/sdk | public |
| POST | /v1/studio/agents/{agent_id}/test-suite | public |
| GET | /v1/studio/analytics/overview | public |
| GET | /v1/studio/guardrails/presets | public |
| POST | /v1/studio/guardrails/simulate | public |
| GET | /v1/studio/templates | public |
| POST | /v1/studio/templates/{template_id}/clone | public |
| GET | /v1/studio/workflows | public |
| POST | /v1/studio/workflows/execute | public |
| GET | /v1/studio/workflows/{workflow_id} | public |

### synod

| Method | Path | Auth |
|---|---|---|
| GET | /v1/synod/agents/consensus-matrix | public |
| GET | /v1/synod/agents/{agent_id}/profile | public |
| POST | /v1/synod/chamber-debate | public |
| POST | /v1/synod/constitutional-audit | public |
| POST | /v1/synod/deliberate | public |
| GET | /v1/synod/deliberation/{transcript_id}/export | public |
| GET | /v1/synod/deliberation/{transcript_id}/merkle-proof | public |
| GET | /v1/synod/deliberation/{transcript_id}/rounds | public |
| GET | /v1/synod/escrow/history | public |
| GET | /v1/synod/escrow/pending | public |
| POST | /v1/synod/escrow/{escrow_id}/resolve | public |
| GET | /v1/synod/health | public |
| GET | /v1/synod/invariants | public |
| POST | /v1/synod/invariants/verify-batch | public |
| GET | /v1/synod/invariants/violations | public |
| GET | /v1/synod/merkle-root | public |
| GET | /v1/synod/metrics | public |
| POST | /v1/synod/quorum/simulate | public |
| POST | /v1/synod/scenario/run | public |
| GET | /v1/synod/scenarios | public |
| POST | /v1/synod/scenarios/matrix-run | public |
| GET | /v1/synod/telemetry | public |
| GET | /v1/synod/transcripts | public |
| POST | /v1/synod/transcripts/verify | public |
| GET | /v1/synod/transcripts/{transcript_id} | public |

### trees

| Method | Path | Auth |
|---|---|---|
| GET | /v1/trees | public |
| GET | /v1/trees/proof/{receipt_id} | public |

### verdict

| Method | Path | Auth |
|---|---|---|
| GET | /v1/verdict/appeals | public |
| GET | /v1/verdict/categories | public |
| GET | /v1/verdict/chain/verify | public |
| POST | /v1/verdict/disputes | public |
| GET | /v1/verdict/disputes | public |
| POST | /v1/verdict/disputes/batch-rule | public |
| GET | /v1/verdict/disputes/search | public |
| GET | /v1/verdict/disputes/{dispute_id} | public |
| PATCH | /v1/verdict/disputes/{dispute_id} | public |
| POST | /v1/verdict/disputes/{dispute_id}/appeal | public |
| POST | /v1/verdict/disputes/{dispute_id}/appeal/rule | public |
| POST | /v1/verdict/disputes/{dispute_id}/assign | public |
| GET | /v1/verdict/disputes/{dispute_id}/citations | public |
| POST | /v1/verdict/disputes/{dispute_id}/cite | public |
| POST | /v1/verdict/disputes/{dispute_id}/close | public |
| POST | /v1/verdict/disputes/{dispute_id}/evidence | public |
| GET | /v1/verdict/disputes/{dispute_id}/evidence | public |
| POST | /v1/verdict/disputes/{dispute_id}/evidence/batch | public |
| GET | /v1/verdict/disputes/{dispute_id}/precedents | public |
| POST | /v1/verdict/disputes/{dispute_id}/rule | public |
| POST | /v1/verdict/disputes/{dispute_id}/simulate | public |
| GET | /v1/verdict/disputes/{dispute_id}/summary | public |
| GET | /v1/verdict/disputes/{dispute_id}/timeline | public |
| POST | /v1/verdict/disputes/{dispute_id}/verify-pool | public |
| GET | /v1/verdict/evidence/{evidence_id} | public |
| DELETE | /v1/verdict/evidence/{evidence_id} | public |
| POST | /v1/verdict/evidence/{evidence_id}/verify | public |
| GET | /v1/verdict/precedents/search | public |
| GET | /v1/verdict/stats/arbiters | public |
| GET | /v1/verdict/stats/categories | public |
| GET | /v1/verdict/stats/evidence | public |
| GET | /v1/verdict/stats/summary | public |
| GET | /v1/verdict/stats/timeseries | public |
| GET | /v1/verdict/verdicts | public |
| GET | /v1/verdict/verdicts/{verdict_id} | public |
| GET | /v1/verdict/verdicts/{verdict_id}/export | public |
| GET | /v1/verdict/verdicts/{verdict_id}/provenance | public |
| POST | /v1/verdict/verdicts/{verdict_id}/verify | public |
| GET | /v2/verdict/appeals | public |
| GET | /v2/verdict/categories | public |
| GET | /v2/verdict/chain/verify | public |
| POST | /v2/verdict/disputes | public |
| GET | /v2/verdict/disputes | public |
| POST | /v2/verdict/disputes/batch-rule | public |
| GET | /v2/verdict/disputes/search | public |
| GET | /v2/verdict/disputes/{dispute_id} | public |
| PATCH | /v2/verdict/disputes/{dispute_id} | public |
| POST | /v2/verdict/disputes/{dispute_id}/appeal | public |
| POST | /v2/verdict/disputes/{dispute_id}/appeal/rule | public |
| POST | /v2/verdict/disputes/{dispute_id}/assign | public |
| GET | /v2/verdict/disputes/{dispute_id}/citations | public |
| POST | /v2/verdict/disputes/{dispute_id}/cite | public |
| POST | /v2/verdict/disputes/{dispute_id}/close | public |
| POST | /v2/verdict/disputes/{dispute_id}/evidence | public |
| GET | /v2/verdict/disputes/{dispute_id}/evidence | public |
| POST | /v2/verdict/disputes/{dispute_id}/evidence/batch | public |
| GET | /v2/verdict/disputes/{dispute_id}/precedents | public |
| POST | /v2/verdict/disputes/{dispute_id}/rule | public |
| POST | /v2/verdict/disputes/{dispute_id}/simulate | public |
| GET | /v2/verdict/disputes/{dispute_id}/summary | public |
| GET | /v2/verdict/disputes/{dispute_id}/timeline | public |
| POST | /v2/verdict/disputes/{dispute_id}/verify-pool | public |
| GET | /v2/verdict/evidence/{evidence_id} | public |
| DELETE | /v2/verdict/evidence/{evidence_id} | public |
| POST | /v2/verdict/evidence/{evidence_id}/verify | public |
| GET | /v2/verdict/precedents/search | public |
| GET | /v2/verdict/stats/arbiters | public |
| GET | /v2/verdict/stats/categories | public |
| GET | /v2/verdict/stats/evidence | public |
| GET | /v2/verdict/stats/summary | public |
| GET | /v2/verdict/stats/timeseries | public |
| GET | /v2/verdict/verdicts | public |
| GET | /v2/verdict/verdicts/{verdict_id} | public |
| GET | /v2/verdict/verdicts/{verdict_id}/export | public |
| GET | /v2/verdict/verdicts/{verdict_id}/provenance | public |
| POST | /v2/verdict/verdicts/{verdict_id}/verify | public |

### verify

| Method | Path | Auth |
|---|---|---|
| POST | /v1/verify/conservation | public |
| GET | /v1/verify/revocation-list | public |

### waitlist

| Method | Path | Auth |
|---|---|---|
| POST | /v1/waitlist/admin/purge-spammers | public |
| GET | /v1/waitlist/analytics/demographics | public |
| GET | /v1/waitlist/cohorts | public |
| POST | /v1/waitlist/cohorts | public |
| POST | /v1/waitlist/cohorts/invite | public |
| GET | /v1/waitlist/compliance-frameworks | public |
| GET | /v1/waitlist/enterprise-pipeline | public |
| POST | /v1/waitlist/enterprise-survey | public |
| GET | /v1/waitlist/export/csv | public |
| GET | /v1/waitlist/faq | public |
| GET | /v1/waitlist/health | public |
| POST | /v1/waitlist/join | public |
| GET | /v1/waitlist/leaderboard | public |
| GET | /v1/waitlist/pow/challenge | public |
| POST | /v1/waitlist/pow/verify | public |
| POST | /v1/waitlist/redeem-invite | public |
| GET | /v1/waitlist/referral/{referral_code} | public |
| POST | /v1/waitlist/simulate-load | public |
| GET | /v1/waitlist/stats | public |
| POST | /v1/waitlist/ticket/lookup | public |
| GET | /v1/waitlist/ticket/{ticket_id} | public |
| PATCH | /v1/waitlist/ticket/{ticket_id} | public |
| GET | /v1/waitlist/ticket/{ticket_id}/badge | public |
| POST | /v1/waitlist/ticket/{ticket_id}/resend-confirmation | public |
| POST | /v1/waitlist/ticket/{ticket_id}/verify-signature | public |
| POST | /v1/waitlist/ticket/{ticket_id}/vip-boost | public |
| POST | /v1/waitlist/webhooks | public |
| GET | /v1/waitlist/webhooks | public |
| DELETE | /v1/waitlist/webhooks/{webhook_id} | public |

### ws

| Method | Path | Auth |
|---|---|---|
| POST | /v1/ws/alerts/ack | public |
| GET | /v1/ws/alerts/active | public |
| POST | /v1/ws/broadcast | public |
| POST | /v1/ws/channels/create | public |
| DELETE | /v1/ws/channels/{channel_name} | public |
| GET | /v1/ws/clients | public |
| DELETE | /v1/ws/clients/{client_id} | public |
| POST | /v1/ws/emit/defcon | public |
| POST | /v1/ws/emit/heartbeat | public |
| POST | /v1/ws/emit/receipt | public |
| GET | /v1/ws/filters/redaction-rules | public |
| POST | /v1/ws/filters/redaction-rules | public |
| POST | /v1/ws/filters/simulate | public |
| GET | /v1/ws/health/overview | public |
| POST | /v1/ws/health/sweep | public |
| GET | /v1/ws/replay/{channel} | public |
| POST | /v1/ws/replay/{channel}/purge | public |
| POST | /v1/ws/simulator/start | public |
| GET | /v1/ws/simulator/status | public |
| POST | /v1/ws/simulator/stop | public |
| GET | /v1/ws/stats/channels | public |
| GET | /v1/ws/topology/cockpit | public |
