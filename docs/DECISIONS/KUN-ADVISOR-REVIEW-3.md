
R2 Rust flip landed (post-8235e49): harmos-kun-rs fully repinned to F_{p^11}
challenge space. challenge_sites_v3.rs registered in lib.rs (mod-P fix:
u128 % P on every 16-byte draw); batched.rs ext_mul11 schoolbook + descending
fold x^deg = -x^(deg-1) - 4*x^(deg-11), v3 draws for rho/rho_q/alpha;
batched_r1cs.rs layout alpha=rho+11=12 (rho 11 coeffs at slots 1..11),
stride 11, 121-aux ext-mul, RED table unshifted recurrence; recursion.rs
alphas flat 11r, rho_q 11-tuple write-back, cb stride 11; accumulate.rs
fixtures on alpha_ext11. Proof of parity: kun_b3r1cs_diff fingerprint
e0e7ce3d9bae75da... identical Python vs Rust, counts (1353,200,1553);
kun_batched_diff wire byte-identical 15176 hex chars (4 traces, n0=256,
final=16, q=8, fold=4); kun_recur_diff python cert verifies in Rust
(verify=1, len=11994); kun_accum_diff parse=1 consistent=1. cargo test
--lib 219/219. Python battery: challenge_sites 9/9, KUN battery 127/127,
differential_rust_cli 5/5 (b3 battery 7/7). test_rust_module_registered_
and_wrappers_delegate repinned to v3 source strings in lockstep. Figure
unchanged: end-to-end ~132 bits (eps_prox=2^-132 sole bottleneck),
challenge space F_{p^11}=340.8755. NO_I300_END_TO_END_FIGURE_ESTABLISHED
stands. Q300 red gates remain open.
