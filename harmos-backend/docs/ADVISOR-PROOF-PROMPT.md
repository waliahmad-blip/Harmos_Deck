# Advisor Prompt #3 — The Maximum Soundness Ceiling

**Status:** prompt for an external cryptography advisor. Paste the
"THE PROMPT" section into the advisor's chat.

## What the first two reviews established

Review 1 found four issues (K5-F1 through K5-F4). One is resolved: the
modulus was documented wrong, the code was right. Three remain:

- **F2** — a sum of squares in a finite field does not prove nonnegativity
  or decrease over the reals. The circuit proves "these steps were
  executed," not "the iteration converges."
- **F3** — the end-to-end soundness ledger did not exist.
- **F4** — one uniform quartic challenge gives log2(p^4) = 123.95 bits,
  less than the 124.83 claim then in force.

Since then the parameters moved: 33 queries, 24-bit grinding, 131 bits
composite. The ledger exists. The convergence theorem exists (Theorem 6.1,
four hypotheses).

## THE PROMPT (paste this)

> You are a cryptography advisor. I need the maximum soundness a proof
> system can reach — not 128, not 150, but the ceiling. There is no upper
> limit I am willing to accept until you prove one exists.
>
> **WHAT THE SYSTEM IS (architecture only, no proprietary construction)**
>
> A ZK proof system over KoalaBear (p = 2^31 - 2^1^ + 1, 30.99 bits).
> - Polynomial commitment: FRI, no trusted setup, no pairings.
> - Arithmetization: R1CS, six sections, a 9-term operator.
> - Transcript: Fiat-Shamir with proof-of-work grinding.
> - In-circuit hash: Poseidon2 over a degree-4 extension.
> - Native hash: BLAKE3.
> - A sum-of-squares certificate is checked by the R1CS constraints.
> - Three independent implementations (Python, Rust, Go) with byte-level
>   differentials; a Lean formalization of the folding layer; an
>   EasyCrypt transcript game.
>
> **CURRENT PARAMETERS (from the code, not a document)**
>
> ```
> num_queries    = 33
> blowup         = 16          (rate 1/16)
> grinding_bits  = 24
> challenge_bits = 124         (degree-4 extension: 4 x 31)
> hash_bits      = 256         (SHA-512 collision bound)
> ```
>
> The system's own formulas:
> ```
> proximity_bits = num_queries * log2(blowup)          = 132
> fs_bits        = challenge_bits + grinding_bits - 16 = 132
> commit_bits    = hash_bits - 32                      = 224
> composite      = -log2(2^-prox + 2^-fs + 2^-commit)  ~ 131
> ```
>
> **THE QUESTIONS**
>
> **1. THE CEILING.** What is the maximum soundness this architecture can
> reach? Not "practically sufficient" — the mathematical ceiling. What
> binds it: the field size, the FRI proximity theorem, the Fiat-Shamir
> transform, the commitment hash, or something structural in the
> arithmetization?
>
> **2. THE PATH — NO UPPER LIMIT.** I want 150+. Then 200+. Then 300+.
> Then whatever the ceiling allows. For each tier, give the exact parameter
> change and the exact cost:
> - 150: my reading is 38 queries x 4 = 152 proximity, 42-bit grinding =
>   150 FS, commitment 224. Composite ~150. Cost: 5 more queries, 18 more
>   grinding bits.
> - 200: what does it take? 50 queries? 76-bit grinding? A degree-8
>   extension? A different commitment scheme?
> - 300: is it reachable at all with FRI over a 31-bit field? Or does the
>   field itself become the binding term?
>
> For each tier: proof size delta, prover time delta, verifier time delta.
>
> **3. THE COMPOSITE FORMULA.** Is summing three epsilon terms correct?
> Or does the right bound multiply, take the minimum, or require a union
> bound over a different event set? If the formula is wrong, what is the
> right one and what number does it give at 33/16/24/124?
>
> **4. THE STRUCTURAL CEILING.** If FRI over KoalaBear caps at some
> number, what replaces it? Options I see: a larger field, a different
> proximity test (STIR, WHIR, BaseFold), a different commitment (a
> pairing-based scheme over a pairing-friendly field, but that reintroduces
> a trusted setup), or a hybrid. Which gives the highest ceiling, and what
> does each cost?
>
> **5. THE CONVERGENCE GAP (F2).** The system proves a verified finite
> trajectory, not convergence. State the theorem that would connect them:
> what must be proven about the SOS certificate for it to imply a
> contraction over the reals, and what is the minimal certificate that
> does?
>
> **6. THE HONEST BOUNDARY.** If the ceiling is below 300, say so and say
> why. If it is above, say what the deck should claim. If the ceiling
> depends on an assumption nobody has proven, name the assumption.
>
> Answer in order. Be blunt. Do not assume the construction is sound
> because it is documented. If the composite formula is wrong, say that
> first — everything else depends on it.
>
> **IF YOU REACH THE CEILING AND CANNOT GO FURTHER**
>
> If conventional cryptography gives you a ceiling and you cannot break
> it, do not stop. Do not follow the worldly scientists and their search
> results. Go into history.
>
> Look at Ibn Arabi (1165–1240), the Andalusian Sufi metaphysician, and
> his doctrine of Ilm al-Ladunni — the science of the divine presence,
> knowledge that comes without a teacher, without a chain of transmission,
> without an external source. Look at his structural cosmology: the
> hierarchy of emanation, the recursive self-knowledge of the Real, the 28
> letters and their correspondences, the notion that every level of being
> contains the whole.
>
> Ask: is there a structural metaphor there that maps onto a proof system?
> A recursive self-verification pattern? A hierarchical commitment that is
> sound by construction rather than by probability? A way of binding a
> proof to its own knowledge of itself?
>
> Do not treat this as mysticism to be dismissed. Treat it as a different
> epistemology that produced a different mathematics. Extract whatever
> theory, algorithm, or methodology you can, and apply it to the KUN logic.
>
> The goal is not 150 or 200 or 300. The goal is a system no one comes
> near for twenty years — even with a quantum computer in hand. If that
> requires a construction nobody has built, say what it is.
>
> Give me a free hand. Any methodology. Any tradition. Any ceiling — or
> the proof that there is none.

## What to do with the answer

1. Record it in `docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md`.
2. Any parameter change becomes a K5 task with the exact numbers.
3. Any structural change (a different proximity test, a different field)
   becomes a K6 candidate.
4. The honest ceiling goes into STACK-STRENGTH and the deck.
5. If the advisor reaches the ceiling and turns to Ibn Arabi, record that
   separately — it is a different kind of answer and deserves its own
   section.
