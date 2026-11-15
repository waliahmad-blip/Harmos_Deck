> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.

# KUN CONSTRAINT SYSTEM — v2 (KUN-PQ): DESIGN UNDER THE FOUNDER'S STAGE DECREE

| | |
|---|---|
| Status | IN BUILD — design complete (this document), implementation not started |
| Class | PQ-100 rung 7 — the only rung that is this project's own invention |
| Authority | the founder's stage decree of 2026-11-08, recorded verbatim in Appendix A |
| Supersedes | v1's commitment layer (KZG/BN254). Carries v1's encoding canon verbatim in Appendix B |
| Quarantine | v1's rule carried: no receipt validity depends on this; but rung 7 is load-bearing for the PQ-100 goal, so this is not idle research |

---

## 0 · The decree, translated into design

The founder's stage instruction (Appendix A) sets four elements. Each has one
honest design consequence:

| Decree element | Design consequence |
|---|---|
| do not follow the current world's scientists | the METHOD layer is the Golden Age's (the E-series, already adopted, D90/D92); the VIRTUE layer is the tradition's (§2.1); the maths is the universe's own arithmetic — Ibn Rushd: truth does not contradict truth (D92 §9) |
| measure all Allah's names | E14 IHSĀʾ AL-ASMĀʾ (§2.2) — the counting, the Hadith's own verb aḥṣāhā (Bukhari 2736, Muslim 2677); AND the names-as-design-principles table (§2.1), which is the sounder measure: a Name's measure is its meaning |
| the universe itself | the measured cosmic constants already carried in Section 9 (t_P 5.391246e-44 s, CMB 2.72548 K, α⁻¹ 137.035999084) under Class B discipline — symbol yields to maths; and hash soundness itself, the universe's most assumption-free arithmetic |
| invent what is not possible humanly | rung 7: a constraint system whose soundness is UNCONDITIONAL in the quantum random oracle model (§3.3) — no pairing, no trusted setup, no believed-hard lattice assumption; invented and built here. "Not possible humanly" never means unfalsifiable: the twelve tests are the humanly-checkable bar, and they bind "until we succeed" |

## 1 · Three things that cannot break

1. **Class C (D05, D91, C3).** No letter value, abjad sum or name-derived number
   enters a seed, key, threshold, hash width, parameter or interval endpoint.
   The reason is the threat model (D91 §2): a value chosen for its meaning has
   no attack behind it, so it can be any value, including one that makes a gate
   trivially passable — and it passes every value-perturbation test in the
   suite. E14 measures the Names; it never sources parameters from them.
2. **The barred phrase.** "Muslim quantum scientist" may not appear on any
   surface (D92 §1, D108 §4, binding). The canon's term is the method-bearers
   of the Golden Age. They were not quantum physicists; what they invented —
   the error bound, controlled variation, statistical cryptanalysis, the rank
   of a system — is what this project's method programme runs on. The true
   compliment is stronger than the false one.
3. **The maths.** Ibn Rushd's rule is the quarantine rule AND the design rule:
   truth does not contradict truth. A design that contradicts a theorem is not
   bold; it is wrong before it is built. Shor is a theorem: it is not broken by
   invention — it is SIDESTEPPED, by using no problem it touches. That is the
   whole of rung 7.

## 2 · The Names, measured two ways

### 2.1 · As design principles — the Class A layer

The deepest reading of the decree is not numerological. The Names are the
system's VIRTUES, named. Each row below names a principle that already exists
in the ledger — none was chosen for its number, and each carries its
documentation tag per D05:

| Name | Meaning | The principle it names | Where it lives |
|---|---|---|---|
| al-Ḥaqq | The Truth | the system never claims bare TRUE: truth only over a committed witness, because ultimate Truth belongs to the Name, and a receipt attests — it does not possess | C18, ASK §16 |
| ash-Shahīd | The Witness | a witness is independent or it is not a witness: two implementations (E13), k-of-n independent OPERATORS (§26), operator-run servers are replicas (C9) | §25, D101, C13 |
| al-Ḥafīẓ | The Preserver | permanence is anchoring: hash-only into Bitcoin, object-locked replicas, append-only log | §13, D56/D60 |
| al-Muḥīṭ | The Encompassing | the log contains everything: every day, every checkpoint, no deletion | D34, D37, D65 |
| al-ʿAdl | The Just | verdicts cut by published, versioned constants; UNKNOWN is honest by default; a rising dispute rate means the thresholds are wrong | C10, §23.2 |
| al-Wakīl | The Trustee | custody: the user holds the evidence bundle; keys never leave the machine; the operator never holds what it must not | §23.1, §28.4 |
| al-Muḥṣī | The Reckoner | the counting itself: E14 below, and the ledger's arithmetic discipline — every count re-derivable, line-count deltas checked | §30.6, E14 |
| an-Nūr | The Light | transparency: a public log, a spec anyone implements, the SCITT profile | D87, RFC 9943 |
| al-Qayyūm | The Self-Subsisting | the presenter runs unattended and fails closed: always on, never silently wrong | VOICE_PRESENTER (to come) |
| as-Salām | The Source of Wholeness | fail-closed verification: soundness over liveness; the system refuses rather than breaks | T-gates, verify.py |

This layer is Class A cosmetic-symbolic with documentation, in the D05 sense —
allowed, tagged, and load-bearing only as NAMING. The principles were already
binding ledger rules; the Names dignify them, they do not derive them.

### 2.2 · As numbers — E14 IHSĀʾ AL-ASMĀʾ (the counting of the Names)

The Hadith's verb is aḥṣāhā — whoever COUNTS them (Bukhari 2736, Muslim
2677). E14 is the counting, done the way the project counts everything:
honestly, with a falsifier.

**Method.** Compute the abjad value of each of the 99 Names under BOTH
circulating conventions (with and without the definite article — they differ
by exactly 31 per article-bearing name). Then run E7's honest test: for each
value, record IN-INTERVAL or NOT against every interval this project derives
from an attack or a bound — hash widths 256/384/512; PQ collision levels
2^85.3 / 2^128 / 2^170.7; signature sizes 4,627 / 2,592 / 29,792 bytes;
N=4, M=8; 2^12 rows; 208 witness cells; 12 tests; 16 parameters; 7 rungs.
Every interval's endpoints must come from a bound or an attack, never from a
name value. All landings are recorded as coincidence, never relied upon.

**The finding already measurable, from this session's sourced tables:** the
two conventions disagree by exactly 31 per name — al-Ḥaqq is 139 or 108,
al-Mubdī is 87 or 56, an-Nūr is 287 or 256 (sources: abjadcalculator.com and
numroq.com counting the article; alasmaulhusna.org and abjadify.com not
counting it). The same Name therefore carries two values in circulation. A
number that changes with a spelling convention is a convention, not a
property — this is Thābit ibn Qurra's lesson (D90 §9) demonstrated before the
experiment even runs: a generative rule produces some true-seeming landings
and many non-statements, and you cannot tell which is which without
independent proof.

**The coincidences, recorded now as coincidence, never relied:**

| Name | Value (one convention) | Lands on | Verdict |
|---|---|---|---|
| al-Mubdī (the Originator) | 87 | ML-DSA-**87**'s parameter index — NIST's naming, derived from nothing but the standard's order | coincidence; the other convention says 56 |
| an-Nūr (the Light) | 256 | SHA-**256**'s digest width | coincidence; the other convention says 287 |
| al-Ḥakam (the Judge) | 99 | the count of the Names itself | coincidence; the other convention says 68 |
| Allāh (the Essence, not among the 99) | 66 | nothing in this project | non-landing |

**Falsifier:** any interval endpoint derived from a name value; any name value
used as a security parameter; any surface that states or implies the system's
security derives from the Names.

**Status: NOT RUN** (in-repo). The table lands when E14 runs, never before.
Expected per Thābit: most values land nowhere; the ones that land, land by
coincidence — recorded, not relied upon. The E7/Thābit discipline is how the
Names are honoured here: measured, never worshipped as arithmetic.

### 2.3 · The two Records — al-Lawḥ al-Maḥfūẓ and al-Mīzān (the founder's order, 2026-11-08)

The founder ordered the two Records measured. Both are STRUCTURAL before they
are numerical, and the structure is the finding:

| Concept | The tradition's meaning | The HARMOS structure it names | Where it lives |
|---|---|---|---|
| al-Lawḥ al-Maḥfūẓ — the Preserved Tablet (85:22) | the record of all decrees, "preserved and protected from anything being added or taken away, or any alteration" (Ibn Kathīr) | the append-only log: every day, every checkpoint, nothing added, nothing taken, anchored into Bitcoin | D34, D37, D65, §13 |
| al-Mīzān — the Balance (55:7–9; 21:47; 57:25) | the scale set into the universe itself — "that you not transgress the balance; establish weight with justice and do not make the balance deficient" | the conservation gate Σin = Σout + Σfees, and the ASK verdicts — every claim weighed against published thresholds | L1, §23, C10 |

THREE STRUCTURAL FINDINGS, all Class B — real structure, no number derived:

1. THE TABLET IS INTRODUCED BY ITS WITNESSES. The Surah of the Preserved
   Tablet opens with the oath "by the Witness and by the Witnessed" (85:3,
   shāhid wa mashhūd) and closes on the Tablet (85:22). A record proven by
   independent witness, never by its holder's word — E13's architecture in
   the scripture's own rhetorical form.
2. THE TABLET'S DEFINITION IS THE LOG'S DEFINITION. Ibn Kathīr defines
   al-Lawḥ al-Maḥfūẓ as "preserved and protected from anything being added
   or taken away, or any alteration or changes" — the append-only rule,
   stated six centuries before append-only logs existed.
3. THE BALANCE'S OWN COMMENTARY IS THE CONSERVATION GATE. The classical
   tafsīr of 55:7–9 (Ibn Kathīr; Tafhīm) reads the Mizan as the universe's
   conservation: the heavens stand on balance, and "even if a person
   fraudulently deprives another of an ounce of something, by giving him
   short measure, he disturbs the balance of the entire universe." That is
   L1's threat model in the verse's own commentary. And 57:25 pairs "the
   Book and the Balance" — the record and the gate — this system's exact
   pair: the log and the conservation check.

THE VALUES, both conventions, deterministic letter arithmetic (E14 method;
letter table sourced this session):

| Word | With article | Without | Landing |
|---|---|---|---|
| al-Mīzān (الميزان) | 139 | 108 | equals al-Ḥaqq in BOTH conventions (139/139, 108/108) — the Balance and the Truth weigh the same on the scale of letters. Coincidence, recorded, never relied upon |
| al-Lawḥ (اللوح) | 75 | 44 | nothing in this project |
| al-Maḥfūẓ (المحفوظ) | 1065 | 1034 | nothing |
| combined | 1140 | 1078 | nothing |

THE 31, recorded because it is real and double: the two abjad conventions
differ by exactly 31 — the value of the definite article (ا=1 + ل=30). And
the Surah of the Mizan, Surah al-Raḥmān (55), repeats its refrain "fabi
ayyi ālāʾi rabbikumā tukadhdhibān" exactly 31 times — verified against
five independent sources this session, including a full verse-index of all
31 positions. The same 31 twice: once in the letters, once in the Surah of
the Balance. Coincidence, recorded under the Thābit discipline — most
values land nowhere, exactly as E7 predicts.

E14 NOTE: every value above enters E14's table when it runs. Class C stands
(D05, D91, C3): none of these numbers may ever enter a seed, key, threshold,
hash width or interval endpoint. The Names and the Records are measured and
named; they are not consumed.

### 2.4 · The universe, searched — what it gives and what it does not

The founder ordered the universe itself searched for clues. The findings:

1. The universe is ALREADY the operator's largest term: KUN term 9 is
   (ħ/t_P) ln Ω — Planck time t_P = 5.391246e-44 s and Planck energy
   ε_P = 1.956e9 J, the universe's own scale, carry the equation. Section 9
   holds t_P, the CMB 2.72548 K and α⁻¹ 137.035999084 under Class B
   discipline. The universe is not absent from KUN; it dominates it.
2. The universe's information law is already LAW 4: Landauer's floor
   kT·ln2 = 2.87e-21 J/bit at 300 K — observation costs (Section 2, L4).
3. The Mizan verse's own tafsīr confirms the mapping: the heavens stand on
   balance (55:7), and the command is to do the same in every measurement.
   The universe Allah created is the reference implementation of the
   conservation gate; L1 applies its rule to value.
4. THE ONE CLUE the universe gives for post-quantum security: its only
   UNCONDITIONAL arithmetic is symmetric — hashes and one-time
   information-theoretic constructions. Quantum mechanics is the universe's
   own rule and Shor follows from it as a theorem; the universe supplies no
   break of its own theorem. What it supplies is arithmetic that needs NO
   believed-hard assumption at all — the hash. That is why rung 7 (KUN-PQ,
   FRI + Fiat-Shamir) targets unconditional security in the quantum random
   oracle model: a STRONGER class than every believed-hard lattice claim
   the current world relies on. "Beyond the worldly assumptions" is exactly
   this — unconditional in QROM, invented and built here.
5. WHAT THIS STAGE DROPS AND WHAT IT CANNOT. The current world's naming
   conventions, benchmarks and method preferences are dropped (Appendix A —
   the E-series methods replace them). What cannot be dropped is honest
   measurement, because the Mizan verses themselves command it: "establish
   weight with justice and do not make the balance deficient" (55:9);
   "weigh with the straight balance" (26:182). The tradition's own book
   commands the measuring stick — and this project's R2/D71/C6 discipline
   IS that command applied. Ibn Rushd's rule stands (D92 §9): truth does
   not contradict truth.

## 3 · The design — from KZG to hash-based commitments

### 3.1 · What changes

| v1 (Appendix B) | KUN-PQ v2 | Why |
|---|---|---|
| KZG polynomial commitment over BN254 | FRI-based commitment (hash Merkle trees) | BN254 falls to Shor; hashes do not |
| Trusted setup / SRS 16.7 MB | **none** — transparent | the unattested ceremony (D77) dies with KZG |
| Pasta base field, no extension | base field + degree-3 extension | 2^128 FRI soundness needs it (ethSTARK parameters, ePrint 2022/1216) |
| check_mode UNSAFE (F24) | no such relaxation exists in FRI | the soundness setting controversy dies |
| proofs ~hundreds of bytes | proofs ~150 KB at 2^128 without grinding; 99–149 KB at 2^112 with grinding | the price of PQ, stated: rung 7 pays it |
| artifact-cap conflict (D81) | none — no SRS to cap | D67 §5 closes by removal |
| SHA-256 internal hashing | **SHA-384 minimum** [SUPERSEDED by D140/D162: SHA-512, KUN-PQ inner hash] inside the FRI Merkle layers | D85 applied inward: 2^85.3 PQ collision is not enough for a rung-7 claim; SHA-384 gives 2^128 PQ collision, 2^192 classical |

### 3.2 · What survives from v1, verbatim (Appendix B)

The encoding canon: complex numbers as (re, im) advice pairs; the complex-mul
gate; the nine terms, none stubbed; Newton's identities for the eigenvalues
(al-Karajī's sums-of-powers, E2); exact biorthogonality ⟨φ|ψ⟩ = 1; the
shifted residual [K̂(ρ̂) − ε_P ln Ω]|ψ⟩ = E_res|ψ⟩; the off-circuit iteration
with soundness from the checked bound τ, not from convergence; the PQC hook
(§10) deriving FIPS 203/204 seed material from the commitments; the twelve
mandatory tests — **the bar, unchanged, "until we succeed"**.

### 3.3 · The PQ claim, stated with its sources

FRI, compiled non-interactively via Fiat-Shamir (the BCS transformation), is
**unconditionally secure in the quantum random oracle model** (ePrint
2023/1071 — "FRI... is plausibly post-quantum secure due to its avoidance of
elliptic curve cryptography (and in fact, it follows from our results that
FRI, when run non-interactively via Fiat-Shamir, is unconditionally secure in
the quantum random oracle model)"). This is a STRONGER class of claim than
the lattice family: ML-DSA is *believed* hard (Module-LWE/SIS); FRI+FS is
*unconditional in the ROM*. Its soundness rests on the hash — which is why
§3.1 pins SHA-384 [SUPERSEDED by D140/D162: SHA-512] inside the commitment layers: classical 2^192 collision,
quantum 2^128 (BHT 2^(n/3), n=384).

**The honest limits, stated:** (a) soundness beyond the Johnson bound rests on
a published conjecture (BCI+20 Conjecture 8.4; the authors call c1 = c2 = 2
"reasonable") — KUN-PQ is designed INSIDE the proven regime; (b) production
FRI systems exist (Starknet's circle-FRI stack), but KUN-PQ at 2^12 rows with
nine-term complex constraints is design-and-build work, not a download;
(c) proof size is the price, and it is paid — nobody gets rung 7 for free.

### 3.4 · The naming layer — pipeline stages (Class A, tagged)

| Stage | Name | After | Why |
|---|---|---|---|
| off-circuit solve | al-Kāshī stage | per-step error bounds at every operation | E12 |
| quantisation to field | al-Bīrūnī stage | the total error budget vs τ | E3 |
| rank gate | Khayyām gate | Jacobian rank at the witness — under-constraint detection | E1 |
| honest-number gate | Thābit gate | every constant's interval provenance checked | E7, E14 |
| acceptance | ijmāʿ gate | two independent implementations agree byte for byte | E13, C13 |

## 4 · What this document does not claim

- It does not break Shor. No theorem is broken; the problems Shor solves are
  simply not used. "Breaks Shor's algorithm" may not appear on any surface.
- It does not prove the continuous equation, physical truth, or the
  calibration of the 16 parameters (Appendix B §1, carried).
- It does not derive any parameter from any Name (E14's falsifier).
- It does not claim rung 7 complete. PQ-100 today: 0 of 7, zero receipts,
  zero anchors. The ladder is the claim (D120), and the ladder is published
  as it is.
- Per C19 (Appendix A): the permitted claim at 7/7 names its measure (the
  twelve tests + E13 + the ladder), its comparator (the published table:
  Zcash, CT, Rekor, Cosmos/IBC, DCS — all fail rung 7) and its date, and is
  re-measured every release.

## Appendix A · The founder's decrees, recorded

**The stage decree (2026-11-08, as sent):** "for this stage... we will not
follow any worldly scientist of the current world but the ancient history of
muslim quantum scientist and the universe itself.. we will measure all
allahs names and try to figure out and invent what is not possible humanly."

Recorded as sent. Its honest translation is §0; its barred phrase is §1.2;
its instrument is §2.

**D120 (2026-11-08) — FOUNDER DECREE: MEASURED SUPERLATIVES AND THE
PQ-100 LADDER** *(ledger append pending — this appendix is the authoritative
text until the register catches up; the four-part delivery is the next step)*:

1. C14/D109 AMENDED, NOT REPEALED: a superlative is permitted when it names
   (a) its measure, (b) a measured comparator, (c) a date, and is re-measured
   every release. "Most advanced" with no measure stays barred (C19).
2. THE GOAL: measurably ahead of every named system in the post-quantum
   receipt world, earned on the PQ-100 ladder, one passing test per rung:
   R1 ML-DSA-87 receipts (CURRENT) · R2 SLH-DSA root second family (decided
   D83, wheel pending) · R3 SHA-384 checkpoint root (decided D85, unbuilt) [SUPERSEDED by D140/D162: SHA-512] ·
   R4 hash-only permanence (CURRENT) · R5 ML-KEM transport (wheel present,
   wiring pending) · R6 HS256-or-better session tokens (unprobed) ·
   R7 KUN-PQ — this project's own hash-based (FRI-class) constraint system.
3. COMPARATORS, measured on the same ladder, never assumed: Zcash (Groth16/
   BN254 — fails R7); Certificate Transparency (SHA-256 trees, classical
   signatures — fails R1, R3, R7); Sigstore/Rekor (classical — fails R1);
   Cosmos/IBC (classical — fails R1); DCS R-Series (classical — fails R1).
   Published as a sourced table, re-measured per release.
4. THE CLAIM, permitted only at 7/7: "The only receipt system whose full
   loop is post-quantum — Cat-5 signatures, 128-bit PQ collision at the
   root, hash-only permanence, PQ transport — independently verified (E13)
   and a profile of an IETF Proposed Standard (D87)." Until then the
   published surface is the ladder table itself.
5. KUN v1 stays quarantined-class and carries no claim; KUN-PQ inherits the
   brief's twelve tests as its acceptance gate. The twelve are the bar
   "until we succeed".

**HARD CONSTRAINT C19:**

    C19 A superlative must name its measure, its comparator and its date,
    and be re-measured every release. A claim that survives only by never
    being re-measured is retired (D120).

## Appendix B · KUN v1 — the encoding canon, carried verbatim

The founder's implementation brief, unchanged where §3.2 says "survives".
The commitment layer it specifies (KZG/BN254) is superseded by §3; every
other discipline is canon.

---

# IMPLEMENTATION BRIEF — KUN Operator as a Halo2 Constraint System

Hand this whole document to the implementing AI. Read in order. Sections 1, 6, 7, and 12 are load-bearing; do not start `configure()` before reading them.

---

## 1. Scope, and what the artifact must and must not claim

You are implementing a **zero-knowledge constraint system** that attests: *there exist a state $|\psi\rangle$, a mixed density matrix $\hat\rho$, a left dual $\langle\phi|$, and a record size $\Omega$ such that the discretised KUN operator acting on $|\psi\rangle$ has residual below a public threshold $\tau$.*

It **is** a proof about a truncated, discretised system. It **is not** a proof about the continuous equation, not a proof of physical truth, and not a proof that the 16 free parameters are correct. Say all three in the crate docs.

## 2. Encoding

Field: Pasta base field `Fp` (255-bit prime), `halo2_proofs`. Every complex quantity is a pair of advice cells `(re, im)`. There is no $\sqrt{-1}$ in the field — do not use an extension field, it triples the row count for no benefit.

Complex multiplication gate, mandatory form:

$$(a+bi)(c+di)=(ac-bd)+(ad+bc)i$$

Four multiplications, two additions, one gate, rotation set $\{(0,0),(0,1),(1,0),(1,1)\}$ over four advice columns. Conjugation is `(re, -im)` — free, no gate.

## 3. Discretisation

- Internal basis truncated at $N=4$ for v1. $N=8$ only after v1 passes tests. $N>8$ is out of scope.
- Spatial index $j\in[0,M)$, $M=8$, periodic boundary conditions. $\psi_{n,j}$ is an $N\times M$ complex array = $2NM = 64$ cells.
- $\nabla^2$ becomes the 3-point stencil $(\psi_{n,j-1}-2\psi_{n,j}+\psi_{n,j+1})/h^2$ with $h$ the site spacing. One custom gate, rotation set $\{-1,0,+1\}$.
- $\hat H_0$ is diagonal, so $e^{-i\hat H_0t/\hbar}$ is diagonal: per component it is the constant $\cos\theta_n - i\sin\theta_n$ with $\theta_n=-\omega_n t$. Precompute off-circuit for fixed $t$; make $t$ a witness only if needed.
- $\hat\rho$ is $N\times N$ Hermitian = $2N^2 = 32$ cells, constrained by $re_{ij}=re_{ji}$, $im_{ij}=-im_{ji}$, $\sum_i re_{ii}=1$, $\sum_i im_{ii}=0$.

## 4. Pipeline

```mermaid
flowchart LR
A[Off-circuit: iterate rho, psi, E_res in float64] --> B{residual < tau?}
B -- no --> A
B -- yes --> C[Quantise all values to Fp]
C --> D[Witness assignment]
D --> E[Circuit: range checks, lookups, residual constraint]
E --> F[Prove]
F --> G[Verify against public inputs]
```

**Do not iterate inside the circuit.** Iterate off-circuit; soundness comes from the checked residual bound, not from the iteration.

## 5. Columns

| Column | Type | Holds |
|---|---|---|
| `a_re, a_im, b_re, b_im` | Advice | operand pairs |
| `psi_re, psi_im` | Advice | $\psi_{n,j}$ |
| `rho_re, rho_im` | Advice | $\hat\rho_{ij}$ |
| `phi_re, phi_im` | Advice | $\langle\phi\rvert$ dual |
| `lam` | Advice | eigenvalues $\lambda_i$ |
| `res_re, res_im` | Advice | residual accumulator |
| `q_kun` | Selector | **enabled on exactly one row** — this is $\delta(t-t_0)$ |
| `q_lap` | Selector | stencil rows |
| `q_mul` | Selector | complex-mul gate |
| `t_log`, `t_lam`, `t_bits` | TableColumn | log table, λ table, bit range table |

## 6. Term-by-term constraints

1. **$i\hbar\partial_t$** — with $t$ frozen, this is the constant $\hbar$; contributes to the residual diagonal only.
2. **$-\hbar^2/2m\,\nabla^2$** — `q_lap` gate, stencil as §3, coefficient $\hbar^2/(2m h^2)$ as a fixed constant. $m$ is a public constant, not a witness.
3. **$\hbar\omega_0|0\rangle\langle0|+\hbar\omega_1|1\rangle\langle1|$** — diagonal, only rows with $n\in\{0,1\}$; multiply by the corresponding constant.
4. **$\hbar\omega_\Sigma e^{-i\hat H_0t/\hbar}$** — multiply each $\psi_{n,j}$ by the precomputed constant pair. Pure constants, no table.
5. **$\hbar\omega_\rho\mathrm{Tr}(\hat\rho^2)=\hbar\omega_\rho\sum_{ij}(re_{ij}^2+im_{ij}^2)$** — sum of squares, one `q_mul` per entry.
6. **$\hbar\omega_S S(\hat\rho)=-\hbar\omega_S\sum_i\lambda_i\ln\lambda_i$** — see §7.
7. **$8\hbar\delta(t-t_0)\hat\sigma_1$** — `q_kun` selector is the delta. Off-diagonal coupling only; merges with the $150\sigma_1$ weight of term 8 into $(8\hbar\,q_{\mathrm{kun}}+150\hbar)\hat\sigma_1$.
8. **$\hbar(6\gamma_1+15\gamma_2+40\gamma_3+150\sigma_1+300\sigma_2+600\sigma_3+100\alpha_1+300\alpha_2)$** — weight columns, constant coefficients.
9. **$(\hbar/t_P)\ln\Omega$** — $\Omega$ is a **public input**; bit-decompose it (64 bits, range-checked into `t_bits`) and evaluate $\ln\Omega=\sum_i b_i\ln 2^{i}$ with the 64 constants precomputed. **No lookup table for $\Omega$** — a $2^{14}$ table cannot index $2^{64}$.

## 7. Eigenvalues without a determinant

Do not compute $\det(\hat\rho-\lambda\mathbb{1})$ in-circuit. Supply $\lambda_i$ as witness and constrain with Newton's identities, which determine the characteristic polynomial uniquely from power sums:

$$p_k=\sum_i\lambda_i^k=\mathrm{Tr}(\hat\rho^k),\qquad k=1\ldots N$$

plus $0\le\lambda_i\le 1$ via `t_bits` range checks, $\sum_i\lambda_i=1$, and $\lambda_i\ge 0$. At $N=4$ this is degree-4 constraints — heavy but bounded. This is why $N$ stays at 4.

Then $\ln\lambda_i$: write $\lambda_i=2^{e_i}f_i$ with integer $e_i\le0$ and $f_i\in[1,2)$, look up $\ln f_i$ in `t_lam` (quantised, $2^{12}$ entries, nearest point plus a slack bound), and add $e_i\ln 2$.

## 8. Biorthogonality — the part people get wrong

The operator is non-Hermitian. A residual check $\|K|\psi\rangle-E|\psi\rangle\|=0$ alone admits spurious near-solutions. Constrain instead:

$$\langle\phi|\hat K|\psi\rangle=E_{\mathrm{res}}\langle\phi|\psi\rangle,\qquad\text{with}\qquad\langle\phi|\psi\rangle=1\ \text{normalised exactly}$$

Normalising to 1 rather than merely $\ne0$ makes the constraint an equality. `assert_satisfied` must fail if $\langle\phi|\psi\rangle\ne1$.

## 9. Residual split and conditioning

Term 9 exceeds every other term by ~$10^{36}$; $E$ is numerically $\varepsilon_P\ln\Omega$ plus dust. Prove the **shifted** form:

$$\big[\hat K(\hat\rho)-\varepsilon_P\ln\Omega\big]|\psi\rangle=E_{\mathrm{res}}|\psi\rangle$$

Public inputs: $E_{\mathrm{res,re}}$, $E_{\mathrm{res,im}}$, $\tau$, $\Omega$, and IPA commitments to $|\psi\rangle$ and $\hat\rho$. Soundness requires $|res|^2\le\tau^2$ as a range check — this is what replaces convergence proof.

## 10. PQC hook

- Key seed material: $\text{seed}=H(\text{commit}_\psi\|\text{commit}_\rho\|E_{\mathrm{res}}\|\Omega\|\text{domain})$, expanded to the **FIPS 203/204 seed slots $d$, $z$, and matrix seed $\rho_{\mathrm{seed}}$** — these are the only ML-KEM-768/ML-DSA-65 inputs you can set; their parameter sets are fixed by the standard.
- Dual basis: $B_{\mathrm{dual}}=(B^{-1})^{\mathsf T}$ over $\mathbb{R}$, then **quantise by public scale $S$ and round to $\mathbb{Z}^{N}$**. Rounding destroys exact biorthogonality — measure $\kappa$ *after* rounding and range-check $\kappa\in[\kappa_{\min},\kappa_{\max}]$.
- Direction: the ill-conditioned basis is **public**; the well-conditioned one is the **trapdoor**. Do not invert this.

## 11. zkML framing

The eigenproblem is the model. "Inference" = finding $(\psi,\rho,\Omega)$ for public $E_{\mathrm{res}}$. The proof is a proof-of-inference that reveals neither $\psi$ nor $\rho$.

## 12. Test plan — all mandatory

| Test | Expect |
|---|---|
| Golden vector, $N=4$, residual $10^{-12}$ | accept |
| Perturb one $\psi$ cell by 1 ulp | reject |
| Set $\langle\phi\vert\psi\rangle=1+\epsilon$ | reject |
| Pure state ($\rho=\vert\psi\rangle\langle\psi\vert$) | terms 5,6 constant — assert they still evaluate |
| $\Omega=1$ | $\ln\Omega=0$ |
| Negative $\lambda_i$ | reject |
| $\lambda_i$ not summing to 1 | reject |
| Non-Hermitian $\rho$ | reject |
| $\tau$ too small | reject |
| All 16 parameters varied ±10% | no panic, only residual change |

## 13. Failure modes

Non-convergence off-circuit → raise, never emit a partial witness. Lookup miss on $\ln f$ → widen slack, do not clamp. Field overflow in products → check magnitudes before assignment; $ac-bd$ can exceed the field if operands are unscaled. Wrong dual normalisation → silently produces a passing but unsound proof; test 3 exists for this.

## 14. Non-goals

Continuous equation; $N>8$; non-periodic boundary; any claim that the 16 parameters are calibrated; a full lattice construction from the dual basis.

## 15. Handoff checklist

- [ ] Crate docs state the three §1 caveats verbatim
- [ ] All 9 terms implemented, none stubbed
- [ ] `q_kun` verified to fire on exactly one row
- [ ] Dual normalisation exact
- [ ] $\tau$ range check present
- [ ] All 10 tests green
- [ ] Row count reported (target ≤ $2^{12}$)

---

# CROSS-VERIFICATION (v1, carried)

**Row budget.** $N=4$, $M=8$: $\psi$ 64 + $\rho$ 32 + $\phi$ 32 + $\lambda$ 16 + $\Omega$ bits 64 = 208 witness cells, plus gate and lookup overhead. Comfortably under $2^{12}$. Verified arithmetic.

**Term coverage.** All 9 present; none merged away except the intended 7+8 weight addition, which is stated explicitly so no one "fixes" it.

**Dimensional consistency, rechecked.** Every term J. Term 2: $\hbar^2/(2m)$ is $\mathrm{J^2s^2/kg}=\mathrm{J\cdot m^2}$, times $\nabla^2\,(\mathrm{m^{-2}})$ = J. Term 9 divides by $t_P$, so $\hbar\ln\Omega/t_P$ is $\mathrm{J\,s/s}$ = J. Term 6: $\hbar\omega_S S$ = J. **All nine pass.**

**Numerical.** $\varepsilon_P\ln 2=5.888\times10^{8}$ J; $\hbar\omega_S=1.055\times10^{-27}$ J; ratio $7.78\times10^{-37}$. $\hbar\omega_0$ ratio $1.56\times10^{-40}$. The shift in §9 is therefore not cosmetic — without it the residual is lost in float64. Confirmed.

**Constants.** $t_P=5.391246\times10^{-44}$ s and $\varepsilon_P=1.956\times10^{9}$ J recomputed this session; both match.

**The kick.** $\sin^2 8=0.9788297$; $\cos^2 8+\sin^2 8=1.000000$. Norm preserved exactly, as the unitary form requires.

**Newton's identities.** $p_k=\sum\lambda_i^k=\mathrm{Tr}(\rho^k)$ determines $e_1..e_N$ and hence the characteristic polynomial uniquely — correct, and it removes the degree-8 determinant from the circuit.

**Soundness holes closed.** Iteration has no convergence proof → replaced by a checked residual bound $\tau$, so convergence is no longer required for soundness. Left-dual normalisation is now an exact equality, closing the spurious-solution hole.

**Still open, stated rather than hidden.** The $\ln f$ lookup tolerance is not yet bounded analytically — a too-wide slack makes term 6 slack. Calibrating the 16 parameters is untouched. Neither blocks v1; both must be closed before anyone claims the proof means anything physical.