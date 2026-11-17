# ADR-2026-11-17: Deletion of packages/crypto_core

| Field | Value |
|---|---|
| **Status** | Accepted and executed |
| **Date** | 2026-11-17 |
| **Decision authority** | Founder (Harmos), advisory-reviewed |
| **Supersedes** | "Frozen research tree" designation (founder lifted all freezes 2026-11-17) |
| **Archive tag** | `archive/crypto_core-final` (annotated) |
| **Offline archive** | `~/crypto_core-archive.bundle` — 9,098,128 bytes, full git history, created 2026-11-17 |
| **Deletion commit** | recorded in changelog at commit time (see §8) |
| **Related decisions** | D15 (EZKL/sub-PQ prover deletion), PQ boundary ratchet, evidence-label doctrine |

---

## 1. Context

Harmos is a sovereign post-quantum platform. Its hard constraints: no
sub-post-quantum security boundary; finalized NIST standards first (FIPS
203/204/205, SHA-512/SHA3-512/SHAKE256/KMAC256); algorithm-agile envelopes
that fail closed with no downgrade; sovereignty (verification requires no
third party and no secret); and policy-enforced evidence labels (`MLDSA87`,
`SHARED_SECRET_MAC`, `EXTERNAL_RECORDED`, `NONE`, `PROTOCOL_MANDATED`).

`packages/crypto_core` was a ~2,043-line research package (8 modules, 5
tests) shipped in the monorepo behind an import-boundary convention test.
The backend was forbidden from importing it. It duplicated production
cryptographic functionality at a strictly weaker security level and sat
outside the PQ boundary ratchet's scan root (`src/harmos`), making it an
unmonitored sub-PQ island.

## 2. audited state at deletion (file by file)

| File | Lines | Defects found |
|---|---|---|
| `merkle.py` | 110 | SHA-256; **odd-leaf duplication** (CVE-2012-2459 shape: `[a,b,c]` and `[a,b,c,c]` share a root); **no domain separation** (leaf and node hashed identically); no proof serialization, no multi/consistency proofs |
| `receipt.py` | 152 | SHA-256 canonical digest; v1-only format (no assurance profile, no evidence label, no `digest_algorithm`); nonce = `sha256(receipt_id:time_ns)[:16]` instead of CSPRNG; signs via refusal stub → can never issue a receipt |
| `manifest.py` | 51 | SHA-256; no domain tag on the manifest root |
| `citadel.py` | 772 | `CitadelKeyVault` **dead on arrival** (calls the always-raising signer stub); **hardcoded seeds in source**; fabricated SGX quote packing returned with `status="VERIFIED"` (evidence-label violation); mixed 32/64-byte digests |
| `signer.py` | 54 | Correct fail-closed refusal stub (classical Ed25519+HMAC fallback previously removed); pointed at production `PQCSigner` |
| `zkml.py` | 508 | BN254 field arithmetic, Poseidon sponge, R1CS/QAP, "HALO2_KZG_RECURSIVE_SNARK" — **sub-post-quantum by construction** |
| `accelerated_prover.py` | 336 | NTT/SIMD acceleration for the same sub-PQ prover |
| `__init__.py` | 60 | Re-exported everything, including the dead vault and sub-PQ provers |
| `tests/test_crypto.py` | 74 | 5 tests; merkle test used 4 leaves only — never exercised the odd-leaf defect; 3 refusal tests correct |

## 3. Decision

**Delete `packages/crypto_core` outright.** No tombstone package, no
research sandbox. The advisory ruling (accepted in full) rejected
repair-in-place: a second full crypto implementation carries permanent
audit, ratchet-coverage and synchronization cost, and tree drift had
already produced three duplicate-merkle defects in the 2026-11-17 session
(verdict_service local merkle, crypto_core merkle, and the historical
hand-rolled root in sentinel).

The package was never published to any package index (consumer sweep
confirmed: references exist only in documentation and two gate scripts).
After deletion, `ImportError` is the fail-closed behavior; no stub release
is required. If a future publication is ever considered, a final tombstone
release must precede it to prevent dependency-confusion attacks.

## 4. What replaces it (nothing new — single-tree doctrine)

| Deleted | Production home (already built, converted, ratchet-covered) |
|---|---|
| merkle.py | `src/harmos/lib/merkle.py` — SHA-512, odd-node **promotion**, `v2-sha512` domain tags, single/multi/consistency proofs, 64-byte digests |
| receipt.py | `src/harmos/lib/receipt.py` + `receipt_v2.py` — assurance profile inside the signed message, required `digest_algorithm`, length-prefixed canonical transcripts, FIPS 204 contexts |
| manifest.py | `generate_code_manifest` in `lib/receipt.py` — SHA-512 |
| citadel.py | `src/harmos/services/citadel_service.py` — honest-label TEE model, real ML-KEM-1024 (vetted `cryptography` backend), SP 800-90A SHA-512 Hash_DRBG, HKDF-SHA512 sealed storage |
| signer.py | `PQCSigner` in `lib/merkle.py` — the one ML-DSA-87 signer, lazy resolution, `MissingKeyError` with no fallback |
| zkml.py / accelerated_prover.py | **Nothing.** Per D15: no PQ proof claim until a PQ-sound prover (FRI/STARK family, raw proofs, Keccak-family internal hash) is built. BN254/Poseidon work does not transfer. |

The real-hardware TPM PCR read path (`read_pcr_sha256`) was evaluated for
porting per the advisory condition: production `citadel_service.py` models
PCRs in software with honest labels and does not currently read hardware
PCRs. The read path was **not ported** in this change; if hardware TPM
support is added later it must live under `src/harmos` (ratchet-covered),
fail closed on absent device/malformed output, refuse SHA-1-only banks,
carry no seeds, use CSPRNG nonces, ship negative tests, and label local
reads as node self-reports (`EXTERNAL_RECORDED` at best for classical
AK-signed quotes).

## 5. Replacement enforcement (added)

1. **Import-boundary gate** — `scripts/check_import_boundary.py`
   (production-grade rewrite): asserts (A) package absence including
   dangling symlinks; (B) no reference across `src/`, `scripts/`, `tests/`
   outside an exact-path reviewed allowlist (3 entries: the gate itself,
   `verify_all.py`'s self-check plant, `test_no_simulated_pq.py`);
   (C) liveness self-check on every invocation — 11 attack forms must be
   detected, near-misses must be clean, stale allowlist entries and
   unreadable files are malfunctions (exit 2), never vacuous passes.
   Exit codes: 0 clean / 1 violation / 2 malfunction. No override exists.
2. **151 regression tests** — `tests/test_import_boundary_gate.py`
   (tmp_path-isolated; covers every attack form, near-miss, malfunction
   path, CRLF line numbers, allowlist staleness, import safety, and the
   exact `verify_all.py:877` plant).
3. **PQ ratchet widening** — scan root extended to `scripts/`
   (`packages/` no longer exists). Same exact-count, only-tightens
   doctrine.

## 6. Hardcoded seeds in git history

Literals `harmos_sovereign_master_seed_uspto_63_915_788` and
`harmos_silicon_puf_seed_die_0x994a` exist in history since baseline
`9559eb6`, including the era of the deleted Ed25519+HMAC fallback signer.

**History is not rewritten.** Rewriting changes commit hashes, breaking
changelog references and anchored code-manifest roots — undermining the
platform's own verifiability story.

Disposition:
- The vault never produced production signatures: its signer was classical
  then refusal-only, and production keys derive exclusively from
  `HARMOS_PQC_PRIVATE_KEY` (OS CSPRNG, fresh generation confirmed).
- **Any key ID ever derived from these literals is permanently retired;
  verifiers must refuse them.**
- Secret scanners: allowlist the historical occurrences by fingerprint.
- Counsel: review the USPTO application number embedded in the seed string
  (application numbers are not secret, but presence in source is a
  disclosure choice).

## 7. Risks accepted and follow-ups

| Risk | Disposition |
|---|---|
| Patent exhibits | Deletion does not change what was filed. Tag `archive/crypto_core-final` is the record of repo contents at filing. Counsel to review claims (PUF vault, "Halo2 KZG recursive SNARK") against the snapshot and confirm the provisional's 12-month conversion date. |
| Public overclaim | Any README/site/deck describing TEE vault or recursive-SNARK capability as shipped now overclaims. Evidence-label doctrine applies to prose; corrections queued in the documentation pass. |
| Code-manifest continuity | The production manifest generator scans `src/` and is unaffected by `packages/` removal; the deletion commit is recorded in the changelog so verifiers can explain any root change. |
| Secret-scanner noise | History will keep triggering scanners; allowlisted by fingerprint (§6). |
| Documentation drift | 10+ docs reference the package (PROJECT_MANIFEST, THREAT_MODEL, BLUEPRINT.v2, master ledger, roadmap, architecture, resume files, wiring sweep). Each gains a deletion note pointing at this ADR; historical audit documents are annotated, never rewritten. |

## 8. Execution record

- Consumer sweep: no code imports; docs + 2 gate scripts only. ✓
- Archive: annotated tag + offline bundle created before deletion. ✓
- Test coverage pre-check: production already asserts odd-leaf promotion
  (`check_odd_leaf_promotion`), missing-key refusal, and receipt refusal
  without a signer — nothing to port. ✓
- Deletion: `git rm -rqf packages/crypto_core`; `packages/` removed. ✓
- Gate: exit 0 — package absent, 190 files scanned, 3 allowlisted,
  self-check fired. ✓
- Suite after deletion: **1976 passed, 3 skipped** (1825 prior + 151 gate
  tests). ✓
- Deletion commit hash: appended to the changelog and this ADR at commit
  time.

## 9. Reversal

Restoring the package requires a new founder decision and a new ADR
superseding this one. The archive tag and bundle are the only sanctioned
sources. The import-boundary gate and its allowlist must be updated in the
same commit as any restoration; the PQ ratchet must cover the restored
tree before it may ship.
