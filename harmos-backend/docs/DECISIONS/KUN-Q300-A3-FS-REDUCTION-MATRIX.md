# KUN A3 — FS reduction theorem applicability matrix

Generated read-only from `/tmp` artifacts while M1 runs. This is a research matrix, not a theorem.

Canonical logic source: `docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md`.

## Status

The advisor red gate `noninteractive` remains open.
No exact transcript theorem is proved here.
No CMS19-style theorem applicability is established here.
No noninteractive forgery probability is established.
No quantum work figure is established.

E3 remains blocked with status `NO_I300_END_TO_END_FIGURE_ESTABLISHED`.
Every future figure must cite verifier version and security game.
Never average or max-pick across V-A/V-B/V-C/V-D.

## Hypothesis matrix

| Hypothesis | KUN evidence surface | Current verdict | Required proof work |
|---|---|---|---|
| Public-coin interactive protocol | `kun/batch/rho`, `kun/batch/alpha`, transcript and query-binding sites are inventoried. | NOT ESTABLISHED | Classify each verifier message as public-coin or prover-supplied; write round structure. |
| Fixed transcript order | Source hit map lists canonical/serialize/deserialize and challenge sites. | NOT ESTABLISHED | Write byte-level transcript order, including roots, final values, query indices, chain roots, and recursion statements. |
| Round-by-round soundness | Four-term interactive ledger and Link-4 sourced bounds exist. | NOT ESTABLISHED | Prove round-by-round soundness or identify a theorem whose hypotheses exactly match. |
| No adaptive commitments | Batched proof uses root0, per-query chain roots, final root, and recursion statement hashes. | NOT PROVED | Analyze adaptivity of roots and per-query challenges; prove no adversarial state-restoration gap. |
| FS oracle model | Production FS challenges are SHA-512 128-bit draws mod P. | PARTIAL / ENGINEERING | State whether the oracle is ROM, QROM, or concrete hash; avoid silent model switching. |
| State restoration | Recursion certificates and accumulator chains bind statement hashes. | NOT PROVED | Prove state-restoration resistance or use a theorem that handles stateful transcripts. |
| Quantum reduction | A2 benchmark exists, but no quantum reduction is written. | NOT ESTABLISHED | Specify quantum query model and prove a quantum FS reduction if required. |
| Noninteractive figure | Three-quantities document says noninteractive is NOT ESTABLISHED. | NOT ESTABLISHED | Only publish after exact transcript + reduction + version + game. |

## Transcript-map evidence windows from /tmp

### lines 1-4

```text
# KUN300 A3 — noninteractive transcript research packet

Generated read-only while A2 runs. This is **not** a theorem, a soundness figure, or a repo change.

```

### lines 7-12

```text
## Status

The advisor red gate `noninteractive` remains open. This packet only records the transcript and FS-challenge surface from source.
It does **not** prove a CMS19-style theorem applies to KUN, does not establish a noninteractive forgery probability, and does not establish quantum work.

E3 remains blocked with status `NO_I300_END_TO_END_FIGURE_ESTABLISHED`. No figure is published.
```

### lines 16-21

```text
* Every future figure must cite verifier version and security game.
* Never average or max-pick across V-A/V-B/V-C/V-D.
* Do not turn a transcript inventory into a noninteractive soundness claim.
* Do not claim a quantum reduction until the exact transcript and FS reduction are written and reviewed.
* Keep production FS challenge discipline separate from candidate-only hashes.

```

### lines 17-22

```text
* Never average or max-pick across V-A/V-B/V-C/V-D.
* Do not turn a transcript inventory into a noninteractive soundness claim.
* Do not claim a quantum reduction until the exact transcript and FS reduction are written and reviewed.
* Keep production FS challenge discipline separate from candidate-only hashes.

## Distinct domain tags found in source
```

### lines 22-27

```text
## Distinct domain tags found in source

- `kun/batch/alpha`
- `kun/batch/rho`

## Exact challenge-site surface
```

### lines 23-28

```text

- `kun/batch/alpha`
- `kun/batch/rho`

## Exact challenge-site surface

```

### lines 35-40

```text
- line 131 `sha512` :: `sha512(&buf)`
- line 137 `sha512` :: `sha512(&buf)`
- line 223 `transcript` :: `fn query_indices(n0: usize, q: usize, transcript: &[u8]) -> Vec<usize> {`
- line 231 `transcript` :: `let dg = h(&[transcript, &cb[..]]);`
- line 254 `idx0` :: `pub idx0: usize,`
- line 258 `chain_roots` :: `pub chain_roots: Vec<[u8; 64]>,`
```

### lines 36-41

```text
- line 137 `sha512` :: `sha512(&buf)`
- line 223 `transcript` :: `fn query_indices(n0: usize, q: usize, transcript: &[u8]) -> Vec<usize> {`
- line 231 `transcript` :: `let dg = h(&[transcript, &cb[..]]);`
- line 254 `idx0` :: `pub idx0: usize,`
- line 258 `chain_roots` :: `pub chain_roots: Vec<[u8; 64]>,`
- line 259 `qfinal` :: `pub qfinal: u64,`
```

### lines 41-46

```text
- line 259 `qfinal` :: `pub qfinal: u64,`
- line 271 `round_roots` :: `pub round_roots: Vec<[u8; 64]>,`
- line 339 `kun/batch/rho,challenge(` :: `let rho = challenge(&[b"kun/batch/rho".as_slice(), &root0[..]]);`
- line 355 `challenge(` :: `let alpha = challenge(&[`
- line 356 `kun/batch/alpha` :: `b"kun/batch/alpha".as_slice(),`
- line 368 `transcript` :: `let mut transcript = Vec::new();`
```

### lines 43-48

```text
- line 339 `kun/batch/rho,challenge(` :: `let rho = challenge(&[b"kun/batch/rho".as_slice(), &root0[..]]);`
- line 355 `challenge(` :: `let alpha = challenge(&[`
- line 356 `kun/batch/alpha` :: `b"kun/batch/alpha".as_slice(),`
- line 368 `transcript` :: `let mut transcript = Vec::new();`
- line 370 `transcript` :: `transcript.extend_from_slice(rt);`
- line 373 `transcript` :: `transcript.extend_from_slice(&enc(*v));`
```

### lines 44-49

```text
- line 355 `challenge(` :: `let alpha = challenge(&[`
- line 356 `kun/batch/alpha` :: `b"kun/batch/alpha".as_slice(),`
- line 368 `transcript` :: `let mut transcript = Vec::new();`
- line 370 `transcript` :: `transcript.extend_from_slice(rt);`
- line 373 `transcript` :: `transcript.extend_from_slice(&enc(*v));`
- line 376 `transcript,idx0` :: `for &idx0 in &query_indices(n0, q, &transcript) {`
```

### lines 45-50

```text
- line 356 `kun/batch/alpha` :: `b"kun/batch/alpha".as_slice(),`
- line 368 `transcript` :: `let mut transcript = Vec::new();`
- line 370 `transcript` :: `transcript.extend_from_slice(rt);`
- line 373 `transcript` :: `transcript.extend_from_slice(&enc(*v));`
- line 376 `transcript,idx0` :: `for &idx0 in &query_indices(n0, q, &transcript) {`
- line 377 `rho_q` :: `// K6-B1: per-query challenge rho_q + its OWN committed fold chain`
```

### lines 46-51

```text
- line 368 `transcript` :: `let mut transcript = Vec::new();`
- line 370 `transcript` :: `transcript.extend_from_slice(rt);`
- line 373 `transcript` :: `transcript.extend_from_slice(&enc(*v));`
- line 376 `transcript,idx0` :: `for &idx0 in &query_indices(n0, q, &transcript) {`
- line 377 `rho_q` :: `// K6-B1: per-query challenge rho_q + its OWN committed fold chain`
- line 378 `challenge(,rho_q` :: `let rho_q = challenge(&[`
```

### lines 47-52

```text
- line 370 `transcript` :: `transcript.extend_from_slice(rt);`
- line 373 `transcript` :: `transcript.extend_from_slice(&enc(*v));`
- line 376 `transcript,idx0` :: `for &idx0 in &query_indices(n0, q, &transcript) {`
- line 377 `rho_q` :: `// K6-B1: per-query challenge rho_q + its OWN committed fold chain`
- line 378 `challenge(,rho_q` :: `let rho_q = challenge(&[`
- line 379 `kun/batch/rho` :: `b"kun/batch/rho".as_slice(),`
```

### lines 50-55

```text
- line 377 `rho_q` :: `// K6-B1: per-query challenge rho_q + its OWN committed fold chain`
- line 378 `challenge(,rho_q` :: `let rho_q = challenge(&[`
- line 379 `kun/batch/rho` :: `b"kun/batch/rho".as_slice(),`
- line 381 `idx0` :: `&(idx0 as u32).to_be_bytes()[..],`
- line 389 `rho_q` :: `rpow = rpow * rho_q as u128 % P as u128;`
- line 394 `chain_roots` :: `let mut chain_roots_q = vec![root0];`
```

### lines 56-61

```text
- line 397 `chain_roots` :: `let ck = (chain_roots_q.len() - 1) as u32;`
- line 398 `challenge(` :: `let alpha_q = challenge(&[`
- line 399 `kun/batch/alpha` :: `b"kun/batch/alpha".as_slice(),`
- line 400 `chain_roots` :: `&chain_roots_q.last().unwrap()[..],`
- line 406 `chain_roots` :: `chain_roots_q.push(stk_q.last().unwrap()[0]);`
- line 410 `idx0` :: `let mut i = idx0;`
```

### lines 69-74

```text
- line 482 `round_roots` :: `if pr.round_roots.is_empty() {`
- line 485 `round_roots` :: `let final_root = pr.round_roots.last().unwrap();`
- line 486 `kun/batch/rho,challenge(` :: `if pr.rho != challenge(&[b"kun/batch/rho".as_slice(), &pr.root0[..]]) {`
- `21` more hits in raw `source_hitmap.json`

### `../harmos-kun-rs/src/bin/kun_batched_diff.rs`
```

### lines 75-80

```text

- hits: `2`
- line 1 `serialize` :: `use harmos_kun_rs::batched::{prove, serialize};`
- line 22 `serialize` :: `let hexs: String = serialize(&pr).iter().map(|b| format!("{:02x}", b)).collect();`

### `../harmos-kun-rs/src/bin/kun_recur_diff.rs`
```

## Required research outputs

1. `docs/DECISIONS/KUN-NONINTERACTIVE-TRANSCRIPT.md` — exact byte-level transcript.
2. `docs/DECISIONS/KUN-FS-REDUCTION.md` — theorem statement, assumptions, applicability proof.
3. `docs/DECISIONS/KUN-QUANTUM-FS-SCOPE.md` — quantum model and reduction boundary.
4. A versioned noninteractive figure only after advisor review.

## Q300

Q300 remains advisor-gated by:
- `q300-binding`
- `wide-digest`
- `noninteractive`
- `q300-profile`
- `alternatives`
