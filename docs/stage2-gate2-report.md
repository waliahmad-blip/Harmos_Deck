> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.

# Stage 2 — Gate 2 Report (ZK Conservation)

Date: 2026-11-03   Branch: stage1-real-pqc

## Result

Battery: 7 PASS / 0 FAIL (was 6 before this stage).
Suite: 1076 passed, 3 of them ZK conservation tests.

## What exists

Circuit: sum(amounts) - claimed_total, output public.
  inputs  amounts[1,4], claimed_total[1,1]
  output  residual, public
  scale   input 8, param 8
Engine: ezkl 23.0.5, halo2/KZG over BN254. NOT post-quantum.
Artefacts committed: conservation.onnx, settings.json, vk.key (263431 B),
  manifest.json, example proof.json.
Artefacts NOT committed (regenerable, gitignored): pk.key 553 MB,
  kzg.srs 16 MB, conservation.compiled.
SRS: sha256 41509f380362a8d14401c5ae92073154922fe23e45459ce6f696f58607655db7,
  16777476 bytes, downloaded from the public source EZKL ships with.
vk: sha256 6756b82378ca0608d1051281c1f7f22c0fed8670459774a5f4fd461896fd1dc0.

## The defect that mattered (F50)

The first circuit proved only that a sum was computed. A batch claiming 41.0
against amounts summing to 40.0 verified True, because the claimed total was
never an input to the circuit. The proof was real and the claim was empty.

Redesign: the claim became an input, the residual became a public output, and
the verifier enforces residual == 0. A valid proof of a non-zero residual is
a rejection.

Evidence:
  balanced   -> verified True,  residual 0,  balanced True
  unbalanced -> verified True,  residual -1, balanced False
  tampered   -> not accepted

## Limitations, stated rather than hidden

1. test_conservation_zk.py SKIPS in CI. pk.key and kzg.srs are gitignored,
   so the dynamic proof tests run only on a machine where the artefacts were
   generated. Gate 2 therefore rests partly on local evidence.
2. The API surface named in the Ledger (api/v1/verify.py, router #22,
   POST /verify/proof/{batch_id}) is DEFERRED. No consumer exists yet, and
   building an HTTP surface for an unconsumed proof is scaffolding.
3. BN254 has a finite security lifetime and is not post-quantum. The manifest
   declares post_quantum false and check_zk_artifacts.py fails the gate if that
   ever changes.
