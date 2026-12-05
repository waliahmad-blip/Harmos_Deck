import Harmos.Kun.Fold
import Mathlib.Tactic.FinCases

namespace Harmos.Kun

/-- Test vector 1: az = [1,2,3,4], bz = [5,6,7,8], cz = az*bz. -/
def testI1 : Instance 4 1 where
  az := fun
    | 0 => 1 | 1 => 2 | 2 => 3 | 3 => 4
  bz := fun
    | 0 => 5 | 1 => 6 | 2 => 7 | 3 => 8
  cz := fun
    | 0 => 5 | 1 => 12 | 2 => 21 | 3 => 32
  x := fun _ => 1

/-- Test vector 2: different values. -/
def testI2 : Instance 4 1 where
  az := fun
    | 0 => 2 | 1 => 3 | 2 => 4 | 3 => 5
  bz := fun
    | 0 => 7 | 1 => 8 | 2 => 9 | 3 => 10
  cz := fun
    | 0 => 14 | 1 => 24 | 2 => 36 | 3 => 50
  x := fun _ => 2

/-- The fold at r = 12345 produces these az values (matches Python). -/
example : (fold testI1 testI2 12345).az 0 = (1 + 12345 * 2 : F) := by rfl
example : (fold testI1 testI2 12345).az 1 = (2 + 12345 * 3 : F) := by rfl
example : (fold testI1 testI2 12345).az 2 = (3 + 12345 * 4 : F) := by rfl
example : (fold testI1 testI2 12345).az 3 = (4 + 12345 * 5 : F) := by rfl

/-- The folded instance satisfies (completeness on the test vector).

    `native_decide` on the whole `∀ k : Fin 4` cannot synthesize
    `Decidable (satisfiesF ...)` — the instance chain does not close over
    the structure projection. `intro k; fin_cases k` reduces to four
    concrete `ZMod P` equalities, each of which `native_decide` closes. -/
example : satisfiesF (fold testI1 testI2 12345) := by
  intro k
  fin_cases k <;> native_decide

end Harmos.Kun
