import Mathlib.Data.ZMod.Basic
import Mathlib.Tactic

namespace Harmos.Kun

/-- The KoalaBear prime: 2^31 - 2^24 + 1. -/
def P : ℕ := 2130706433

/-- P is prime (verified by native computation). -/
theorem P_prime : Nat.Prime P := by native_decide

/-- The KoalaBear field. -/
abbrev F := ZMod P

instance : Fact (Nat.Prime P) := ⟨P_prime⟩

/-- The field has P elements. -/
theorem F_card : Fintype.card F = P := ZMod.card P

/-- P > 2^30, so the field is large. -/
theorem F_card_gt : Fintype.card F > 2 ^ 30 := by
  rw [F_card]; norm_num [P]

end Harmos.Kun
