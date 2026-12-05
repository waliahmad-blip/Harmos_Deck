import Harmos.Kun.R1CS

namespace Harmos.Kun

/-- The Nova fold (STACK-STRENGTH §6.3). -/
def fold {n m : ℕ} (i1 i2 : Instance n m) (r : F) : FoldedInstance n m :=
  { az := fun k => i1.az k + r * i2.az k
    bz := fun k => i1.bz k + r * i2.bz k
    cz := fun k => i1.cz k + r * (i1.az k * i2.bz k + i2.az k * i1.bz k) + r ^ 2 * i2.cz k
    x  := fun k => i1.x k + r * i2.x k
    t  := fun k => i1.az k * i2.bz k + i2.az k * i1.bz k }

/-- Completeness: if both originals satisfy, the folded instance satisfies
    for every challenge r. -/
theorem fold_completeness {n m : ℕ} (i1 i2 : Instance n m) (r : F)
    (h1 : satisfies i1) (h2 : satisfies i2) :
    satisfiesF (fold i1 i2 r) := by
  intro k
  show (i1.az k + r * i2.az k) * (i1.bz k + r * i2.bz k) =
       i1.cz k + r * (i1.az k * i2.bz k + i2.az k * i1.bz k) + r ^ 2 * i2.cz k
  calc (i1.az k + r * i2.az k) * (i1.bz k + r * i2.bz k)
      = i1.az k * i1.bz k
        + r * (i1.az k * i2.bz k + i2.az k * i1.bz k)
        + r ^ 2 * (i2.az k * i2.bz k) := by ring
    _ = i1.cz k
        + r * (i1.az k * i2.bz k + i2.az k * i1.bz k)
        + r ^ 2 * i2.cz k := by rw [h1 k, h2 k]

/-- Soundness: if the first original satisfies and the folded instance
    satisfies at a nonzero challenge, the second original satisfies.

    `change ... at hk` forces the definitional unfolding of the structure
    literal — `simp only [fold]` does not reduce projections of literals. -/
theorem fold_soundness {n m : ℕ} (i1 i2 : Instance n m) (r : F)
    (h1 : satisfies i1) (hfold : satisfiesF (fold i1 i2 r)) (hr : r ≠ 0) :
    satisfies i2 := by
  intro k
  have hk := hfold k
  change (i1.az k + r * i2.az k) * (i1.bz k + r * i2.bz k) =
         i1.cz k + r * (i1.az k * i2.bz k + i2.az k * i1.bz k) + r ^ 2 * i2.cz k at hk
  have expand : (i1.az k + r * i2.az k) * (i1.bz k + r * i2.bz k)
      = i1.az k * i1.bz k
        + r * (i1.az k * i2.bz k + i2.az k * i1.bz k)
        + r ^ 2 * (i2.az k * i2.bz k) := by ring
  rw [expand, h1 k] at hk
  have h : r ^ 2 * (i2.az k * i2.bz k) = r ^ 2 * i2.cz k := by
    linear_combination hk
  have hr2 : r ^ 2 ≠ 0 := pow_ne_zero 2 hr
  exact mul_left_cancel₀ hr2 h

end Harmos.Kun
