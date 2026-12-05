# Harmos Disclosure Pack (draft — K5 preparation)

## 1. Repository map

| Path | Contents | Notes |
|---|---|---|
| harmos-backend/src/harmos | the platform | planes, services, models, schemas |
| harmos-backend/src/harmos/lib/seal | the seal layer | fail-closed guard, 23-field contract |
| harmos-backend/src/harmos/lib/kun | the ZK circuit | 8 R1CS sections + FRI + folding |
| harmos-backend/src/harmos/lib/kun/ml | the ZKML adaptation | GKR sumcheck, exp table, softmax |
| harmos-kun-rs | the Rust mirror | byte-identical differentials |
| harmos-kun-go | the Go mirror | byte-identical differentials |
| harmos-kun-cuda | the CUDA kernels | FRI fold + Merkle, honest benchmarks |
| harmos-backend/formal | Lean + EasyCrypt | fold completeness/soundness proven |
| harmos-backend/tests | 5,600+ tests | full suite green locally |

## 2. The cryptographic claims (with their proofs)

| Claim | Proof artifact |
|---|---|
| ML-DSA-87 signatures are valid FIPS 204 | ACVP 1,737/1,737 |
| Seal chains are tamper-evident | property + tamper tests |
| Revocation is fresh | rotation + TTL tests |
| KUN soundness >= 124.83 bits | docs/DECISIONS/KUN-SOUNDNESS.md |
| Fold preserves the floor | Lean: fold_soundness, fold_chain_error |
| Poseidon2-HB is a bijection | gcd(7, p-1)=1 + 400k-sample injectivity |
| Blake3 matches the reference | 4,353-length sweep + 300 soak + 60 keyed |
| Three implementations agree | Python/Rust/Go differentials, byte-identical |
| Softmax claim verifies | P3 milestone 1 tests |
| Inner hash is Poseidon2 | founder ruling C, docs/DECISIONS/A7-INNER-HASH-RULING.md |

## 3. Known limitations (stated, not hidden)

| Limitation | Tracked at |
|---|---|
| Genesis root is 1-of-1 provisional | F1 (ceremony design drafted) |
| No FIPS 140-3 module validation | CBOM §8 standard 26 |
| Transcript binding is an axiom | K3 §126.3 |
| exp-table membership proof unwired | P3 milestone 2 (designed) |
| 7B-scale ZKML not viable | §128.2 (119B constraints, measured) |
| Two CVEs ignored, justified | docs/CVE-JUSTIFICATIONS.md (pending promotion) |
| Zero production users | — |

## 4. Reproduction instructions

Every claim in §2 is reproducible with:
    cd harmos-backend && .venv/bin/python -m pytest tests/ -q
and the formal layer with:
    cd formal/lean && lake build

## 5. Contact

Founder: wali.ahmad@harmos.ai
