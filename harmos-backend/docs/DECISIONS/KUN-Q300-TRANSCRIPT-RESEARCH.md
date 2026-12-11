# KUN A3 — noninteractive transcript and FS reduction research map

Canonical logic source: `docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md`.

## Status

This document records the exact challenge-site surface from current source.
It does not prove a CMS19-style theorem applies to KUN.
It does not establish a noninteractive forgery probability.
It does not establish quantum work.

E3 remains blocked with status `NO_I300_END_TO_END_FIGURE_ESTABLISHED`.
Every future figure must cite verifier version and security game.
Never average or max-pick across V-A/V-B/V-C/V-D.

## Distinct challenge/domain tags found

- `kun/batch/alpha`
- `kun/batch/rho`

## Challenge-site surface

### `../harmos-kun-rs/src/batched.rs`

- hits: `61`
- line 47 needles=`sha512`
- line 111 needles=`sha512`
- line 114 needles=`challenge(`
- line 131 needles=`sha512`
- line 137 needles=`sha512`
- line 223 needles=`transcript`
- line 231 needles=`transcript`
- line 254 needles=`idx0`
- line 258 needles=`chain_roots`
- line 259 needles=`qfinal`
- line 271 needles=`round_roots`
- line 339 needles=`kun/batch/rho,challenge(`
- line 355 needles=`challenge(`
- line 356 needles=`kun/batch/alpha`
- line 368 needles=`transcript`
- line 370 needles=`transcript`
- line 373 needles=`transcript`
- line 376 needles=`transcript,idx0`
- line 377 needles=`rho_q`
- line 378 needles=`challenge(,rho_q`
- line 379 needles=`kun/batch/rho`
- line 381 needles=`idx0`
- line 389 needles=`rho_q`
- line 394 needles=`chain_roots`
- `37` more hits in raw source inventory

### `../harmos-kun-rs/src/bin/kun_batched_diff.rs`

- hits: `2`
- line 1 needles=`serialize`
- line 22 needles=`serialize`

### `../harmos-kun-rs/src/bin/kun_recur_diff.rs`

- hits: `2`
- line 1 needles=`serialize,deserialize`
- line 10 needles=`serialize,deserialize`

### `../harmos-kun-rs/src/recursion.rs`

- hits: `51`
- line 8 needles=`kun/recur/stmt/v1`
- line 10 needles=`_challenge(,challenge(`
- line 29 needles=`chain_roots`
- line 30 needles=`idx0`
- line 34 needles=`canonical`
- line 55 needles=`chain_roots`
- line 58 needles=`idx0`
- line 63 needles=`canonical`
- line 74 needles=`serialize`
- line 75 needles=`canonical`
- line 116 needles=`canonical,serialize`
- line 117 needles=`serialize,deserialize`
- line 167 needles=`chain_roots`
- line 169 needles=`chain_roots`
- line 171 needles=`idx0`
- line 192 needles=`chain_roots`
- line 193 needles=`idx0`
- line 211 needles=`chain_roots`
- line 214 needles=`chain_roots`
- line 217 needles=`idx0`
- line 227 needles=`idx0`
- line 230 needles=`_challenge(,challenge(`
- line 231 needles=`kun/batch/rho`
- line 237 needles=`idx0`
- `27` more hits in raw source inventory

### `src/harmos/lib/kun/batched.py`

- hits: `62`
- line 5 needles=`transcript`
- line 43 needles=`hashlib.sha512,sha512`
- line 46 needles=`_challenge(,challenge(`
- line 165 needles=`transcript`
- line 176 needles=`transcript`
- line 196 needles=`idx0`
- line 200 needles=`chain_roots`
- line 201 needles=`qfinal`
- line 213 needles=`round_roots`
- line 249 needles=`rho_q`
- line 250 needles=`kun/batch/rho,idx0`
- line 265 needles=`kun/batch/rho,_challenge(,challenge(`
- line 275 needles=`kun/batch/alpha,_challenge(,challenge(`
- line 282 needles=`transcript`
- line 284 needles=`transcript,idx0`
- line 285 needles=`kun/batch/rho,rho_q`
- line 286 needles=`idx0`
- line 290 needles=`kun/batch/rho,_challenge(,challenge(,idx0`
- line 292 needles=`rho_q`
- line 296 needles=`chain_roots`
- line 298 needles=`chain_roots`
- line 302 needles=`chain_roots`
- line 303 needles=`kun/batch/alpha,_challenge(,challenge(`
- line 304 needles=`chain_roots`
- `38` more hits in raw source inventory

### `src/harmos/lib/kun/batched_r1cs.py`

- hits: `23`
- line 13 needles=`canonical`
- line 135 needles=`canonical`
- line 146 needles=`hashlib.sha512,sha512,canonical`
- line 186 needles=`rho_q`
- line 187 needles=`chain_roots`
- line 188 needles=`qfinal`
- line 190 needles=`chain_roots`
- line 197 needles=`round_roots`
- line 202 needles=`_challenge(,challenge(,rho_q`
- line 203 needles=`kun/batch/rho`
- line 205 needles=`idx0`
- line 207 needles=`rho_q`
- line 209 needles=`chain_roots`
- line 210 needles=`chain_roots`
- line 212 needles=`_challenge(,challenge(`
- line 213 needles=`kun/batch/alpha`
- line 214 needles=`chain_roots`
- line 222 needles=`round_roots`
- line 224 needles=`_challenge(,challenge(`
- line 225 needles=`kun/batch/alpha`
- line 237 needles=`rho_q`
- line 280 needles=`idx0`
- line 288 needles=`qfinal`

### `src/harmos/lib/kun/fri_config.py`

- hits: `1`
- line 15 needles=`Fiat-Shamir,transcript`

### `src/harmos/lib/kun/fri_query/query_binding.py`

- hits: `43`
- line 6 needles=`Fiat-Shamir,transcript`
- line 33 needles=`Fiat-Shamir`
- line 55 needles=`transcript`
- line 58 needles=`Fiat-Shamir`
- line 64 needles=`Fiat-Shamir,transcript`
- line 71 needles=`transcript`
- line 73 needles=`transcript`
- line 74 needles=`sha256`
- line 75 needles=`transcript`
- line 76 needles=`query_index_derivation`
- line 88 needles=`query_binding`
- line 100 needles=`sha256`
- line 102 needles=`sha256`
- line 106 needles=`sha256`
- line 107 needles=`transcript`
- line 108 needles=`query_binding`
- line 132 needles=`transcript`
- line 190 needles=`sha256`
- line 191 needles=`transcript`
- line 192 needles=`query_index_derivation`
- line 197 needles=`sha256`
- line 198 needles=`transcript`
- line 199 needles=`query_binding`
- line 251 needles=`transcript`
- `19` more hits in raw source inventory

### `src/harmos/lib/kun/k6_linked_mode.py`

- hits: `4`
- line 10 needles=`kun/batch/rho,_challenge(,challenge(`
- line 24 needles=`transcript`
- line 25 needles=`Fiat-Shamir`
- line 50 needles=`kun/batch/rho,_challenge(,challenge(`

### `src/harmos/lib/kun/poseidon2_hb.py`

- hits: `3`
- line 1 needles=`Poseidon2`
- line 7 needles=`Poseidon2`
- line 17 needles=`Poseidon2`

### `src/harmos/lib/kun/recursion.py`

- hits: `56`
- line 28 needles=`kun/recur/stmt/v1`
- line 32 needles=`hashlib.sha512,sha512`
- line 52 needles=`canonical`
- line 53 needles=`chain_roots`
- line 55 needles=`chain_roots`
- line 56 needles=`canonical`
- line 57 needles=`idx0,rho_q`
- line 58 needles=`idx0`
- line 60 needles=`canonical`
- line 75 needles=`chain_roots`
- line 77 needles=`idx0`
- line 81 needles=`canonical`
- line 89 needles=`serialize`
- line 91 needles=`canonical`
- line 101 needles=`chain_roots`
- line 106 needles=`round_roots`
- line 107 needles=`chain_roots`
- line 108 needles=`chain_roots`
- line 109 needles=`chain_roots`
- line 111 needles=`_challenge(,challenge(`
- line 112 needles=`kun/batch/alpha`
- line 116 needles=`round_roots`
- line 121 needles=`rho_q`
- line 122 needles=`kun/batch/rho,idx0`
- `32` more hits in raw source inventory

### `src/harmos/lib/kun/relation_link4.py`

- hits: `3`
- line 21 needles=`Fiat-Shamir`
- line 183 needles=`idx0,rho_q`
- line 184 needles=`kun/batch/rho,idx0`

### `src/harmos/lib/kun/transcript.py`

- hits: `7`
- line 1 needles=`transcript`
- line 3 needles=`transcript`
- line 5 needles=`transcript`
- line 12 needles=`challenge(`
- line 18 needles=`transcript`
- line 41 needles=`challenge(`
- line 52 needles=`challenge(`

### `src/harmos/lib/kun/transcript_p2.py`

- hits: `8`
- line 1 needles=`transcript,Poseidon2`
- line 4 needles=`transcript`
- line 7 needles=`Poseidon2`
- line 9 needles=`transcript`
- line 10 needles=`transcript`
- line 24 needles=`transcript`
- line 28 needles=`transcript`
- line 58 needles=`challenge(`

### `src/harmos/lib/kun/zk_blinding.py`

- hits: `14`
- line 6 needles=`Fiat-Shamir`
- line 72 needles=`canonical`
- line 106 needles=`_challenge(,challenge(,derive_challenge`
- line 107 needles=`transcript`
- line 109 needles=`Fiat-Shamir`
- line 115 needles=`transcript`
- line 116 needles=`transcript`
- line 121 needles=`hashlib.sha512,sha512`
- line 122 needles=`transcript`
- line 123 needles=`transcript`
- line 130 needles=`derive_challenge,derive_challenge_stream`
- line 131 needles=`transcript`
- line 136 needles=`_challenge(,challenge(,derive_challenge,transcript`
- line 168 needles=`hashlib.sha512,sha512`


## Research questions

1. What is the exact ordered transcript for the production verifier path?
2. Which challenge draws are public-coin, which are root-derived, and which are proof-local?
3. Does the proof system fit the hypotheses of a CMS19-style FS theorem, or is the oracle model different?
4. Are there adaptive commitments, recursion, hash-chain links, or stateful transcripts requiring a strengthened theorem?
5. What is the exact security game: interactive FS-oracle, noninteractive ROM/QROM, or work?
6. What is the quantum query model for SHA-512-based commitments?

## Hard boundary

No production Q300 hash is selected. The reviewed wide-state hash candidate remains open.
Q300 red gates remain open. No red gate is flipped.

No Poseidon2 challenge role is introduced by this research map.
Production FS challenge discipline remains SHA-512 128-bit draws mod P.
