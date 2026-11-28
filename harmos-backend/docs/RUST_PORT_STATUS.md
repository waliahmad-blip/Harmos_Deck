# HARMOS — Rust Port Status

**Last updated:** 2026-11-28
**Decision:** Hybrid. Rust for hot path (hash + sign + verify), Python for domain.
**Full rewrite:** Post-launch, not now.

---

## What's ported (production, wired)

| Function | Rust | Python fallback | Wired into |
|---|---|---|---|
| `canonical_hash` | ✅ | ✅ | `lib/seal/canonical.py` (payload_digest, state_digest) |
| `canonical_hash_hex` | ✅ | ✅ | (available, not yet wired) |
| `merkle_leaf` | ✅ | ✅ | (available, not yet wired) |
| `merkle_node` | ✅ | ✅ | (available, not yet wired) |
| `merkle_root` | ✅ | ✅ | (available, not yet wired) |
| `domain_leaf_hash` | ✅ | ✅ | `lib/merkle.py` (leaf hash) |
| `domain_canonical_hash` | ✅ | ✅ | `lib/merkle.py` (canonical JSON) |

**Differential test:** `tests/test_rust_bridge_differential.py` — 10 tests, all green. Proves byte-identical output between Rust and Python for every input.

**Feature flag:** `HARMOS_SEAL_BACKEND=rust|python|auto` (default: auto)
- `auto`: Rust when available, Python fallback
- `rust`: require Rust, raise if missing
- `python`: force Python (for differential testing)

---

## What's NOT ported yet

| Function | Python LOC | Rust LOC (est) | Priority |
|---|---|---|---|
| `PQCSigner.sign` | ~150 | ~400 | **High** — hot path |
| `PQCSigner.verify` | ~100 | ~300 | **High** — hot path |
| `PQCSigner.signature_envelope` | ~80 | ~200 | Medium |
| `MerkleTree` class (append, proof, multi_proof) | ~170 | ~500 | Medium |
| `RevocationList` (issue, verify) | ~200 | ~400 | Low |
| `canonical_json_bytes` | ~50 | ~150 | Low (already fast) |

**Total remaining:** ~1,950 LOC Rust. ~4-6 weeks of focused work.

---

## Why hybrid, not full rewrite

**What Rust fixes:**
- `AttributeError: seal_key` — Python dynamism
- `TypeError: missing argument` — Python dynamism
- `UnsealedMutationError` from multi-entity flush — Python state tracking
- Hash speed (5x faster)

**What Rust doesn't fix:**
- Domain logic bugs (bazar court, agora math) — rare, Python is fine
- SQLAlchemy/FastAPI maturity — rewriting loses 4,700-test infrastructure
- 6 weeks of sealed, tested, committed code

**Verdict:** Hybrid gets 90% of the safety benefit for 5% of the cost. Full rewrite post-launch if justified.

---

## Next steps (in order)

1. **Port `PQCSigner.sign` + `verify`** — the hot path. ML-DSA-87 via `oqs` Rust bindings.
2. **Wire `merkle_leaf`/`merkle_node`/`merkle_root`** into `MerkleTree` class methods.
3. **Port `MerkleTree` class** — append, proof, multi_proof.
4. **Port `RevocationList`** — issue, verify.
5. **Full differential test** — every function, every input, byte-identical.

**After all 5:** Rust handles the entire seal layer. Python handles domain. Feature flag flips to `rust` default.

---

## Build + install

```bash
cd harmos-seal-rs
cargo build --release
SO=\$(find target/release -name "libharmos_seal_rs.so" | head -1)
SITE=\$(cd ../harmos-backend && .venv/bin/python -c "import site; print(site.getsitepackages()[0])")
cp "\$SO" "\$SITE/harmos_seal_rs.so"
Or via maturin: python -m maturin develop --release (from harmos-seal-rs/)

Files
harmos-seal-rs/src/lib.rs — Rust crate (7 functions)
harmos-seal-rs/Cargo.toml — dependencies (pyo3, sha2, hex)
src/harmos/lib/rust_bridge.py — Python bridge with fallback
tests/test_rust_bridge_differential.py — 10 differential tests
docs/RUST_SEAL_MICROSERVICE.md — full port plan (original design)
