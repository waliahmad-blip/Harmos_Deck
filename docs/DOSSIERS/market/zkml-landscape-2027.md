> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.

# ZKML LANDSCAPE — 2027 dossier

| | |
|---|---|
| Compiled | 2026-11-09 |
| Tier | market |
| Sources | the founder's domain-knowledge order of 2026-11-09 (KZG vs FRI/STIR/WHIR vs lattice-proofs landscape; StarkWare circle STARKs; the deployed-STARK digest warning); the master ledger, D85 §5 (the industry-wide digest warning: most deployed STARKs hash at 256 bits, ~85-bit PQ collision); standard collision bounds for the classical counterpart (birthday bound). Items the order left undated carry the compiled date and re-date monthly via live-feed-sources.md (2.14). |
| Rule | dated + sourced or it does not exist |

## 1. The three proof families

- KZG: classical, requires a trusted setup (founder's
  domain-knowledge order, 2026-11-09).
- FRI / STIR / WHIR: post-quantum, transparent (no trusted setup),
  proof sizes on the order of 40-200KB (founder's
  domain-knowledge order, 2026-11-09).
- Lattice-based proofs: research-stage (founder's
  domain-knowledge order, 2026-11-09).
- Dossier note: the corpus records the families and their measured
  trade-offs (setup model, PQ status, size class). It does not rank
  them by adjective (C19/C14; comparisons cite measured properties).

## 2. StarkWare circle STARKs

- StarkWare's circle STARKs: the named deployed line in the
  transparent-STARK family (founder's domain-knowledge order,
  2026-11-09).

## 3. The digest-width warning (binding market fact)

- Most deployed STARKs hash at 256 bits, which holds only ~85-bit
  collision resistance against a quantum attacker (master ledger,
  D85 §5; founder's domain-knowledge order, 2026-11-09).
- The same 256-bit digest holds ~128-bit classical collision
  resistance (standard birthday bound; recorded so the security
  number carries classical AND quantum values, order 2.3.4, C5).
- The warning, as the order states it: moving to STARKs without
  widening the digest moves the problem, not solves it (founder's
  domain-knowledge order, 2026-11-09; master ledger, D85 §5).

## 4. What this dossier does not say

- No claim that any listed family is broken; the recorded facts are
  family properties and the digest-width warning (D85 §5).
- No HARMOS product positioning here - project claims live in
  project-facts sources (tier separation, VOICE_PRESENTER §6/§7).

## 5. Refresh contract

- Re-dates monthly through live-feed-sources.md (2.14): proof-system
  releases, digest-width movements in deployed systems.
- Tier: market. Retrieval class: market questions.