require import AllCore.

(* The KoalaBear prime *)
op p : int = 2130706433.

(* The fold, over integers (the algebraic identity holds over any ring) *)
op fold_az (az1 az2 r : int) : int = az1 + r * az2.
op fold_bz (bz1 bz2 r : int) : int = bz1 + r * bz2.
op fold_t  (az1 bz1 az2 bz2 : int) : int = az1 * bz2 + az2 * bz1.
op fold_cz (cz1 cz2 t r : int) : int = cz1 + r * t + r^2 * cz2.

(* Completeness: if both originals satisfy, the folded satisfies. *)
lemma fold_complete (az1 bz1 cz1 az2 bz2 cz2 r : int) :
  az1 * bz1 = cz1 =>
  az2 * bz2 = cz2 =>
  fold_az az1 az2 r * fold_bz bz1 bz2 r =
  fold_cz cz1 cz2 (fold_t az1 bz1 az2 bz2) r.
proof.
  move => h1 h2.
  rewrite /fold_az /fold_bz /fold_cz /fold_t.
  rewrite h1 h2.
  ring.
qed.

(* Soundness: if the first satisfies and the folded satisfies at r != 0,
   the second satisfies (over the field, r^2 != 0). *)
lemma fold_sound (az1 bz1 cz1 az2 bz2 cz2 r : int) :
  az1 * bz1 = cz1 =>
  (az1 + r * az2) * (bz1 + r * bz2) =
  cz1 + r * (az1 * bz2 + az2 * bz1) + r^2 * cz2 =>
  r^2 * (az2 * bz2) = r^2 * cz2.
proof.
  move => h1 hfold.
  rewrite h1 in hfold.
  smt.
qed.
