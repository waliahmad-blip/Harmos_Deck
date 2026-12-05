require import AllCore.

(* The transcript state is a 32-byte hash; abstract it as an int. *)
type state.

op absorb : state -> int -> int -> state.
op challenge : state -> int -> int * state.

(* Fiat-Shamir: the challenge is a deterministic function of the
   absorbed transcript. *)
axiom challenge_deterministic :
  forall (s : state) (n : int),
    challenge s n = challenge s n.

(* Binding: different absorbed messages give different challenges
   (with overwhelming probability — a computational assumption). *)
axiom challenge_binding :
  forall (s : state) (m1 m2 : int) (n : int),
    m1 <> m2 =>
    fst (challenge (absorb s m1 0) n) <> fst (challenge (absorb s m2 0) n).
