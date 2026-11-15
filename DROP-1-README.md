> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.

# HARMOS BAZAR — DROP 1 · DATA CORE (Backend Foundation)
Date: 2026-10-14 · Phase 1 of 6 · Status: production-grade, runtime-verified

## Contents (3 files, 3,558 lines — each ≥ 1000)

| File | Lines | What it is |
|---|---|---|
| src/harmos/models/bazar.py | 1,440 | All 18 ORM tables + vocabularies + seal helpers (merkle_leaf, herald-id minting, Verdict delta clamp) |
| src/harmos/schemas/bazar.py | 1,047 | 45+ Pydantic v2 contracts for every endpoint + SCHEMA_REGISTRY endpoint↔contract map |
| migrations/versions/0002_bazar_baseline.py | 1,071 | Alembic migration: 18 tables + 96 indexes + genesis realm seed + SQLite FTS5 search + invariant checks + teardown safety gate |

## Phase-0 locks encoded as mechanics (not promises)

- realm_id on every realm-scoped table — enforced by a post-migration invariant check that FAILS the migration if violated
- fees_enabled=False on the genesis realm; flip requires the sealed 30-day notice (fee_flip_notice_at)
- OTP codes stored as SHA-256 digests only; phone stored + hashed twin for privacy-preserving joins
- payment proofs: R2 key + content hash + masked_meta only — raw PII never persists
- downgrade() refuses to destroy sealed evidence unless HARMOS_ALLOW_BAZAR_TEARDOWN=1
- OFAC exclusion enforced at OTP-request and listing-create validators
- first verified phone in the genesis realm auto-becomes owner (service rule, Drop 2)

## Verified in the sandbox before shipping

- All 3 files AST-parse clean
- models import against real SQLAlchemy 2.x; 18 model classes map; defaults flush correctly on in-memory SQLite (fees disabled, 70/20/10 armed, 72h window)
- merkle_leaf deterministic; herald IDs mint as HLD-XXXX-XXXX-XX

## Install (later — when you say go)

1. Copy `src/harmos/models/bazar.py` → same path in the backend repo
2. Copy `src/harmos/schemas/bazar.py` → same path
3. Copy migration → `migrations/versions/0002_bazar_baseline.py`
4. Register the models import in `src/harmos/models/__init__.py` (one line — Drop 2 includes it)
5. `alembic upgrade head` — the migration self-verifies and seeds realm "bazar"

Do NOT run anything yet. Drops 2-5 complete the service layer, routers,
WhatsApp client, and frontend before any of this touches your machine.

USPTO Provisional #63/915,788 (filed; utility not yet made)
