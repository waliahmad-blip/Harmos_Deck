import Harmos.Kun.Fold

namespace Harmos.Kun

open Set

/-- The set of challenges at which a bad instance folds to a satisfying one. -/
def badChallenges {n m : ℕ} (i1 i2 : Instance n m) : Set F :=
  {r | satisfiesF (fold i1 i2 r)}

/-- If i1 satisfies and i2 does not, the only bad challenge is r = 0. -/
theorem badChallenges_eq_singleton {n m : ℕ} (i1 i2 : Instance n m)
    (h1 : satisfies i1) (h2 : ¬ satisfies i2) :
    badChallenges i1 i2 = {0} := by
  ext r
  simp only [badChallenges, mem_setOf_eq, mem_singleton_iff]
  constructor
  · intro hfold
    by_contra hr
    exact h2 (fold_soundness i1 i2 r h1 hfold hr)
  · intro hr
    rw [hr]
    intro k
    show (i1.az k + 0 * i2.az k) * (i1.bz k + 0 * i2.bz k) =
         i1.cz k + 0 * (i1.az k * i2.bz k + i2.az k * i1.bz k) + 0 ^ 2 * i2.cz k
    simpa using h1 k

/-- The number of bad challenges is at most 1. `Set.ncard` avoids the
    Fintype-on-subtype synthesis that `.toFinset.card` requires. -/
theorem badChallenges_card_le_one {n m : ℕ} (i1 i2 : Instance n m)
    (h1 : satisfies i1) (h2 : ¬ satisfies i2) :
    (badChallenges i1 i2).ncard ≤ 1 := by
  rw [badChallenges_eq_singleton i1 i2 h1 h2]
  simp

/-- The floor: 124.83 bits. -/
def FLOOR_BITS : ℚ := 12483 / 100

/-- Over N-1 fold steps (N ≤ 8), the total error is at most (N-1)/|F| < 2^-28. -/
theorem fold_chain_error (N : ℕ) (hN : N ≥ 2) (hN8 : N ≤ 8) :
    ((N - 1 : ℕ) : ℚ) / Fintype.card F < 1 / 2 ^ 28 := by
  rw [F_card]
  have hP : (P : ℚ) = 2130706433 := by norm_num [P]
  rw [hP]
  have hN' : (N - 1 : ℕ) ≤ 7 := by omega
  have hN'' : ((N - 1 : ℕ) : ℚ) ≤ 7 := by exact_mod_cast hN'
  have hpos : (0 : ℚ) < 2130706433 := by norm_num
  calc ((N - 1 : ℕ) : ℚ) / 2130706433
      ≤ 7 / 2130706433 := by gcongr
    _ < 1 / 2 ^ 28 := by norm_num

end Harmos.Kun
