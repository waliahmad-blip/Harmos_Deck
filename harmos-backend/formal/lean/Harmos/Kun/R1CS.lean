import Harmos.Kun.Field

namespace Harmos.Kun

/-- An R1CS instance with n constraints and m public inputs. -/
structure Instance (n m : ℕ) where
  az : Fin n → F
  bz : Fin n → F
  cz : Fin n → F
  x  : Fin m → F

/-- A folded instance carries the cross-term T. -/
structure FoldedInstance (n m : ℕ) where
  az : Fin n → F
  bz : Fin n → F
  cz : Fin n → F
  x  : Fin m → F
  t  : Fin n → F

/-- R1CS satisfaction: az[k] * bz[k] = cz[k] for every constraint k. -/
def satisfies {n m : ℕ} (i : Instance n m) : Prop :=
  ∀ k : Fin n, i.az k * i.bz k = i.cz k

/-- Folded-instance satisfaction. -/
def satisfiesF {n m : ℕ} (i : FoldedInstance n m) : Prop :=
  ∀ k : Fin n, i.az k * i.bz k = i.cz k

end Harmos.Kun
