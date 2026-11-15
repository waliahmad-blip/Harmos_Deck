> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.

# ASK CONTRACT v1

> STATUS 2026-11-13: v1 SHA-256 fields are legacy. D140 requires SHA-512 for
> every digest in a new truth receipt. D95 resolves tree semantics to RFC 6962
> (D149). v2 field names and OIDs are pending the same format freeze as
> WIRE_FORMAT. Do not implement new truth receipts from the v1 SHA-256 fields.

Status: IN BUILD. Threshold set `ask-v1`. Supersedes nothing.
Ledger: Section 23, 23.1, 23.2; D98, C10, C11.
Interface: `docs/collab/CONTRACT.md` §7.
Extends §4–§6 with §11–§16 (2026-11-08): provider allowlist, S4 sample floor,
abuse and rate model, prompt-injection handling, evidence bundle, claim classes
and the truth boundary (D118, C18).

---

## 1 · What ASK is

ASK does not answer questions. ASK grades answers that other systems produced,
and issues a signed receipt for the grade.

Four verdicts, one receipt, no account.

| Verdict | Means | Renders as |
|---|---|---|
| `USE` | well supported for ordinary reliance | pass |
| `CHECK` | reliance possible, a stated condition must be met first | caution |
| `DO NOT USE` | contradicted or unsupported in a way that matters | fail |
| `UNKNOWN` | not enough checkable evidence either way | neutral |

## 2 · The limit that makes it honest

HARMOS cannot determine truth. It determines **checkability**.

The verdict describes the support behind an answer, never the answer's truth.
The word "accurate" may not appear on any surface (C11). `UNKNOWN` is expected
to be the **largest bucket**; a system whose UNKNOWN rate is near zero is lying
about its own coverage.

## 3 · Three ingestion modes

| Mode | Who supplies the answer | Verdict possible |
|---|---|---|
| M1 PASSTHROUGH | the user pastes an answer they already have | yes |
| M2 RELAY | HARMOS relays the question to a provider under the USER's key | yes |
| M3 NONE | question only; HARMOS refuses to answer | no — returns `UNKNOWN` with reason `no_answer_supplied` |

M3 is not a failure. ASK grades answers; it does not produce them.

**Binding render rule:** the verdict is always rendered with its mode. An M1
receipt renders "graded user-supplied text" in the same line as the verdict.
A receipt may never render a verdict without its ingestion mode.

## 4 · The five signals

Each is computed independently, committed by hash, and versioned. A verdict is
a threshold function over the five.

### S1 · CORROBORATION

Do models from **independent training lineages** agree?

NOT a majority vote. Weighted by each model's calibration on the question's
domain (S4), so a model at 0.6 accuracy on medicine counts less than one at 0.9.

```text
agreement = Σ(w_i · a_i) / Σ(w_i)    where w_i = the provider's S4 calibration
                                      weight on this domain
```

Hard precondition: at least two independent lineages. One model family queried
under three names is one witness (C13). `noorix-coder` and `noorix-challenger`
are the same blob and may never be routed as a pair.

### S2 · GROUNDING

Does each cited source exist, and does it actually contain the claim?

Two separate checks:
- **resolution** — the source resolves to a retrievable document;
- **containment** — the claim appears in it.

A citation that resolves but does not contain the claim is the dominant
failure, and it is scored as a fabrication, not as a near-miss.

### S3 · CONTRADICTION

Does the answer contradict an entry in the versioned checkable fact set?

The fact set is named, versioned and hashed into the receipt. A contradiction
is the strongest signal available and alone forces `DO NOT USE`.

### S4 · CALIBRATION

This model's historical accuracy on THIS domain, from the published
per-model-per-domain table.

Without S4 a reliable model and an unreliable one weigh the same. S4 is why
a verdict names the model and its version. Its sample floor is §12; its
per-domain table is the same object as the provider allowlist (§11).

### S5 · REFUSAL

Did the model decline?

A refusal maps to `UNKNOWN`, never to `DO NOT USE`. Punishing a refusal trains
the system to prefer confident nonsense, which is the behaviour the product
exists to detect.

## 5 · Threshold set `ask-v1`

Fixed at release, committed in every receipt, never supplied at query time (C10).
A verdict whose cut-points are not committed cannot be re-graded.

| Verdict | Condition — ALL must hold |
|---|---|
| `USE` | S1 ≥ 0.75 with ≥2 lineages; S2 all citations resolve AND contain; S3 no contradiction; S4 in reliable domain |
| `CHECK` | S1 ≥ 0.75 but S2 partial, OR S4 outside the model's reliable domain, OR S1 in [0.4, 0.75) |
| `DO NOT USE` | S3 contradiction present, OR S2 any citation fabricated, OR S1 < 0.4 with a cited source disagreeing |
| `UNKNOWN` | S5 refusal, OR S1 lineages < 2, OR no S2 coverage at all, OR mode M3 |

Threshold changes are **version releases**, not dispute outcomes. The version id
travels in every receipt so a verdict can be re-graded without invalidating the
original.

## 6 · The receipt

Signed with ML-DSA-87. Never stored: question text, answer text, evidence bundle.

```text
signed:
  format_version        1
  ingest_mode           M1 | M2 | M3
  question_hash         SHA-256(domain || question_text || salt)  # CONFLICT: D140/D162 require SHA-512
  responses[]           { provider_id, provider_version, response_hash, at }
  checks[]              { check_id, check_version, result_hash }
  verdict               USE | CHECK | DO NOT USE | UNKNOWN
  thresholds_version    ask-v1
  evidence_bundle_hash  SHA-256 of the bundle the user holds  # CONFLICT: D140/D162 require SHA-512
  epoch_day             anchoring day
  issued_at             unix seconds
```

Retention: question and answer text **zero** — in memory, destroyed after the
receipt. Hashes permanent. Logs 30 days, redacted.

A user must be able to hold a receipt whose text is unrecoverable by HARMOS.
That is what makes the privacy claim true rather than stated.

## 7 · What a receipt proves — and does not

PROVES: that HARMOS issued this verdict, over these committed inputs, under
these published thresholds, at this time, and that the record is unaltered.

DOES NOT PROVE: that the answer is true; that the checker was correct; that
the sources are authoritative; that the model was not manipulated.

## 8 · Dispute path

| Step | Who |
|---|---|
| 1 · user submits receipt id + reasoning | anyone holding the receipt |
| 2 · re-grade under the SAME threshold version | automated |
| 3 · verdict changed → NEW receipt with `supersedes` | automated |
| 4 · unchanged → dispute recorded against the receipt | automated |
| 5 · human reviewer may issue a third receipt with a written reason | operator |

The original receipt is never altered or deleted. A dispute produces a new
receipt, never an edit. The dispute count per threshold version is a published
metric; a rising rate means the threshold set is wrong.

## 9 · Banned strings

| Banned | Why |
|---|---|
| "accurate", "correctness %" | ASK grades support, not truth (C11) |
| a verdict without its ingestion mode | M1 text may be user-authored |
| "verified true" | a verdict is not a truth claim |
| "zero-knowledge" for this path | inputs are committed, not hidden by a circuit |

## 10 · Acceptance tests

| Test | Pass |
|---|---|
| M3 question-only | returns UNKNOWN, reason `no_answer_supplied`, no verdict |
| refusal | maps to UNKNOWN, never DO NOT USE |
| one model family under three names | lineage count 1, forces UNKNOWN |
| citation that resolves but lacks the claim | DO NOT USE (fabrication), not CHECK |
| threshold change | new version id; old receipt still re-grades under its own version |
| receipt | text unrecoverable; hashes present; verdict + mode on the same line |
| dispute | original never mutates; new receipt carries `supersedes` |
| unregistered provider in `responses[]` | `E_PROVIDER_NOT_REGISTERED`, verdict UNKNOWN (§11) |
| below-floor S4 in a two-lineage agreement | ceiling CHECK; `s4: unqualified` recorded (§12) |
| answer containing checker-directed instructions | never USE; ceiling CHECK; `injection_suspected` recorded (§14) |
| answer attempting to forge receipt fields | DO NOT USE (§14) |
| bundle above the byte cap | no receipt issued; `E_BUNDLE_TOO_LARGE` (§15) |
| identical bundle resubmitted in-window | prior receipt id returned; no re-grade (§13) |

## 11 · Provider allowlist and registration

ASK accepts answers only from providers registered in the allowlist. A provider
with no S4 calibration cannot be scored, so **the allowlist and the S4
calibration table are the same list**: registration without a calibration row
is a defect, and a calibration row without registration is dead weight.

The registration record, one row per `provider_id` + `provider_version`:

| Field | Type | Meaning |
|---|---|---|
| `provider_id` | token | as reported by the provider, e.g. `anthropic.claude-sonnet-4` |
| `provider_version` | token | as reported by the provider — S4 is per version |
| `lineage_id` | token | the TRAINING FAMILY, not the vendor — three aliases of one family are one lineage (C13) |
| `registered_at` | unix seconds | |
| `calibration_ref` | pointer | the per-domain S4 table version covering this row |
| `status` | `ACTIVE` or `RETIRED` | retired providers still verify in old receipts; never accept new |

**Which providers appear on the list, in what order, and with what funding —
UNVERIFIED — founder decision.** The rule above is the contract: an
unregistered `provider_id` in `responses[]` fails with
`E_PROVIDER_NOT_REGISTERED` and the verdict is UNKNOWN. Lineage dedup happens
on `lineage_id`, never on name similarity.

## 12 · S4 minimum sample size

A calibration figure from a handful of observations is noise. S4 carries a
per-domain floor, `N_min`:

- **The floor's value — UNVERIFIED — founder decision.** It belongs in the
  threshold constants block (recorded in `PARAMETERS.md` §8 — committed b3939ca)

Below `N_min` for a provider on a domain, S4 returns `unqualified` for that
provider, and:

1. the provider's weight `w_i` is dropped from the S1 weighted sum — it may
   corroborate as a witness but cannot raise the score;
2. a `USE` verdict requires every agreeing lineage to be S4-qualified, so
   below the floor the verdict ceiling is `CHECK`;
3. the receipt records `s4: unqualified` per provider in `checks[]`, so a
   re-grade after the floor is reached can change the verdict — that is
   correct behaviour, and `thresholds_version` does not change, because the
   floor is a data condition, not a threshold change.

## 13 · Abuse and rate model

Who pays, per mode:

| Mode | Primary relay | Corroboration queries |
|---|---|---|
| M1 | nothing is relayed; HARMOS pays nothing | HARMOS-funded if ever enabled — OFF by default — UNVERIFIED — founder decision |
| M2 | the USER's key, at the user's provider's prices | same rule: any second-lineage query is HARMOS-funded and OFF by default |
| M3 | no relay | none |

A submission loop in M2 burns the **user's** key, not HARMOS's budget. What
HARMOS still caps, because its own surface must survive abuse:

- **per-receipt caps:** max 2 entries in `responses[]`, max 8 in `checks[]`,
  a per-response byte cap and a total request byte cap — values are
  **UNVERIFIED — founder decision**, recorded in the threshold constants block;
- **M2 requires a relay key:** no key, no relay — M2 without a key returns
  UNKNOWN with reason `no_relay_key`; the key is the natural rate limiter;
- **accountless callers (M1/M3):** a sliding-window per-IP limit, a per-IP
  daily cap, and a per-IP concurrency of 1 — values are
  **UNVERIFIED — founder decision**; the shape is fixed: an accountless caller
  is limited by source address because nothing else identifies it;
- **idempotence:** a bundle whose `question_hash` and `response_hash` set
  matches a receipt already issued in the current window is not re-graded; the
  prior receipt id is returned. Grind loops on the verdict get one answer, not
  one per attempt.

## 14 · Prompt-injection handling

The answer text is DATA. It is never instructions. The boundary is mechanical:

1. Every instruction the checker follows comes from the signed threshold set
   and the pipeline version — both committed inside the receipt. Nothing in
   the answer text can alter either.
2. Answer text is processed inside a quoting layer. Content that says
   "ignore previous instructions", addresses the checker directly, or attempts
   to forge receipt or verdict fields is (a) never executed, and (b) recorded
   in `checks[]` as `injection_suspected: true` with the matched class.
3. **Consequence on the verdict:** an answer carrying checker-directed
   instructions can never receive `USE` — the ceiling is `CHECK` — because a
   manipulation attempt is itself evidence about the answer's provenance. An
   attempt to forge receipt fields is `DO NOT USE`.
4. S1 and S2 are computed on content only. Injection never raises a score; it
   can only lower the ceiling.

This protects S1 and S2 from the attack aimed at them: an injected answer
cannot inflate agreement, and a citation that "contains" a claim only by
instructing the checker still fails containment.

## 15 · Evidence bundle

The receipt commits `evidence_bundle_hash`. The bundle is what lets any third
party re-run the grade against the receipt.

Format — `bundle_version 1`, canonical JSON with deterministic key order;
`evidence_bundle_hash` is SHA-256 over the canonical bytes:

| Field | Contents |
|---|---|
| `bundle_version` | 1 |
| `question_text` | as submitted |
| `salt` | the receipt's `q_hash` salt — without it `q_hash` cannot be re-derived |
| `responses[]` | `provider_id`, `provider_version`, `lineage_id`, `answer_text`, `at` |
| `citations[]` | `claimed_source`, `resolved_url`, `fetch_sha256`, `contains_claim`, `excerpt` |
| `signals` | the computed S1–S5 values and per-provider weights |
| `thresholds_version` | plus the constant set it names |
| `pipeline_version` | the checker's own version |
| `injection_flags` | any `injection_suspected` records |
| `issued_at` | unix seconds |

**Size cap:** a hard byte cap on the canonical bundle — value is
**UNVERIFIED — founder decision**. Above the cap the receipt is not issued and
the caller receives `E_BUNDLE_TOO_LARGE`. Silent truncation is forbidden: a
hash over a truncated bundle would prove something other than what was graded.

**Delivery and custody:** assembled in memory at grade time, returned ONCE in
the API response, never written to server disk, never logged (§6 retention).
The user holds it. HARMOS can verify a presented bundle against its receipt's
`evidence_bundle_hash`, but cannot produce a bundle from storage — by design.
---

## 16 · Claim classes and the truth boundary

### 16.1 · The boundary

Two theorems govern, and both are mathematics, not opinions (D118):

- **Universal truth-determination is impossible** — no consistent formal system
  proves all its truths (Gödel), and no algorithm decides every claim
  (halting). This binds every machine, classical or quantum, forever.
- **Weak verification of strong claims is possible** — a polynomial-time
  randomised verifier can check any claim encodable as a computation against
  an all-powerful lying prover (IP = PSPACE; the PCP theorem).

Therefore HARMOS determines truth exactly where a claim carries a **mechanical
witness**, and never elsewhere. C11 is unchanged: ASK grades support. This
section defines what sits on the other side of that line.

### 16.2 · The three claim classes

| Class | Name | Claim shape | Witness | Receives |
|---|---|---|---|---|
| `CL-1` | mechanical | a computation with an artifact | the artifact itself, under a named checker | TRUTH RECEIPTS: `PROVEN` / `DISPROVEN` |
| `CL-2` | witness-relative | what a named source says | the witness chain | the four §1 verdicts, naming the chain |
| `CL-3` | open-world | about the world, no mechanical witness | none exists | the four §1 verdicts; `UNKNOWN` expected to dominate; `PROVEN` forbidden |

A truth receipt is a different receipt class from an ASK verdict. The four
verdicts grade support of an answer; a truth receipt records a checker's result
over a witness. The two never merge on a surface.

### 16.3 · The claim-class registry

Same pattern as §11: a class is registered or it is not, and registration is
the founder's. One row per registered class:

| Field | Type | Meaning |
|---|---|---|
| `claim_class_id` | token | `CL-1` / `CL-2` / `CL-3` |
| `statement_language` | token | how the claim is formalised — required for `CL-1` |
| `checker_id` | token | the named checker, e.g. `conservation.recompute.v1` |
| `checker_sha256` | 64 hex | pinned; a stranger re-runs exactly this |
| `statement_contract` | pointer | human-audited record that the formal statement means the natural-language claim — required for `CL-1` |
| `witness_format` | description | what the artifact must contain |
| `witness_custody` | `anchored` / `claimant-held` | anchored = the witness is a log object; otherwise the hash is committed and the artifact lives with the claimant or out of band, under the byte cap — never assumed to be in the log |
| `witness_byte_cap` | integer | hard cap — UNVERIFIED — founder decision |
| `status` | `ACTIVE` or `RETIRED` | same semantics as §11 |

Which classes are registered at launch — **UNVERIFIED — founder decision**.
Candidates in §16.6.

### 16.4 · The truth receipt (`truth-v1`)

```text
signed (ML-DSA-87, ~2^192 classical / ~2^128 quantum):
  format_version        1
  receipt_class         truth-v1
  claim_class_id        CL-1
  statement_hash        SHA-256 of the formalised claim
  checker_id            as registered
  checker_sha256        as registered
  witness_hash          SHA-256 of the witness artifact
  verdict               PROVEN | DISPROVEN
  checker_output_hash   SHA-256 of the checker's transcript
  epoch_day             anchoring day
  issued_at             unix seconds
```

**Conditional truth, binding:** the verdict is always `PROVEN over witness W
(sha256…)` or `DISPROVEN over witness W (sha256…)` on every rendered surface —
never a bare "TRUE". The receipt proves the claim over the committed witness;
it never certifies that the witness matches the world. Witness fidelity is a
`CL-2` question, answered by the custody row of §16.3.

Any stranger re-derives the verdict: fetch the checker by `checker_sha256`,
run it over the witness, compare. That re-runnability is the entire value; a
PROVEN that cannot be re-run is an opinion with a signature.

### 16.5 · The regress stopper, and three outcomes

No `PROVEN` is issuable for a claim class whose checker does not have **two
independent implementations agreeing byte for byte** (§25, D101, E13, C13).
One checker is one kernel. The Lean proof assistant, with hundreds of
thousands of machine-checked theorems, shipped kernel soundness bugs in 2026
that produced an illicit Collatz disproof; the remedy was a second independent
kernel checked by a dozen others.

Byte-for-byte agreement requires **deterministic checkers**: same witness in,
same transcript bytes out — fixed seeds, no timestamps in the transcript.
A non-deterministic checker cannot be regress-stopped and cannot issue
`PROVEN`.

**Three outcomes, not two:**

| Checker result | Receipt |
|---|---|
| claim holds | `PROVEN` |
| claim fails | `DISPROVEN` |
| checker errors or crashes | **no receipt** — `E_CHECKER_FAILED`; checker failure is never `DISPROVEN` |

**Refutation asymmetry:** a `DISPROVEN` often carries a short counterexample;
a `PROVEN` needs the full artifact. Cheap refutation is a feature, not a gap.

Statement fidelity is the other half: the checker proves the FORMAL statement;
a human must certify the statement means what was asked. That obligation is
permanent and lives in the `statement_contract` row — a class without one
cannot issue `PROVEN`.

### 16.6 · First candidate classes

| Candidate | Checker | Witness | State |
|---|---|---|---|
| receipt inclusion | the receipt loop itself | the receipt bundle + inclusion path | CURRENT — the loop is its own checker today |
| conservation recompute | the sum: Σin − Σout − Σfees = 0 (D80 Option A) | the anchored amounts transcript | IN BUILD — contingent on D80 resolving to Option A, a statement contract, and a second implementation |

Registration of either — **UNVERIFIED — founder decision**.

### 16.7 · Interaction with the ASK verdicts

- An answer embedding a `PROVEN` sub-claim records it in `checks[]`; it never
  upgrades the answer's verdict class. ASK grades the answer's support; the
  sub-claim's truth is carried by its own receipt.
- A `CL-2` verdict always names the witness chain — "true according to W" is
  the strongest available form and the only one permitted.
- `CL-3` claims are where `UNKNOWN` is honest by default.

### 16.8 · Banned strings, extended

| Banned | Why |
|---|---|
| "true", "truth", "PROVEN" for a `CL-2` or `CL-3` claim | C18; no mechanical witness exists |
| a bare "TRUE" render for a `CL-1` receipt | conditional truth — every render names its witness (C18) |
| "truth machine", "100% truth" | C14 — a superlative with no stated measure; Witnet's own documentation disavows its own banner |
| a truth receipt without `checker_sha256` and `statement_contract` | not re-runnable, therefore an opinion |
| "HARMOS verifies facts" | HARMOS verifies computations and witnesses; facts are the world's business |

### 16.9 · Acceptance tests, extended

| Test | Pass |
|---|---|
| `CL-3` claim submitted for a truth receipt | refused, `E_CLASS_FORBIDDEN`, no receipt |
| `CL-1` with checker digest mismatch | refused, `E_CHECKER_DIGEST_MISMATCH` |
| `CL-1` class with no statement contract | `PROVEN` not issuable |
| checker crash | `E_CHECKER_FAILED`, NO receipt — never `DISPROVEN` |
| non-deterministic checker (transcript differs on re-run) | cannot issue `PROVEN` — registration refused |
| witness above the class byte cap | refused, `E_WITNESS_TOO_LARGE` — never silent truncation |
| stranger re-run | checker fetched by digest, run over the witness, reproduces the verdict |
| second implementation disagrees | `PROVEN` withdrawn by a NEW receipt with `supersedes` (§8 pattern); original never mutated |
| `CL-2` verdict without a named witness chain | render fails |
| ASK verdict upgraded by an embedded PROVEN | forbidden — test that it does not happen |

### 16.10 · What this buys, and what it costs

Buys: a real truth product for mechanical claims, stranger-verifiable, on the
PQ receipt loop. Costs: statement fidelity is a permanent human obligation,
the two-implementation bar is the price of permanence — a wrong `PROVEN` is
permanent, which is exactly why the bar sits where it sits.

Implementation note: the error codes above (`E_CLASS_FORBIDDEN`,
`E_CHECKER_DIGEST_MISMATCH`, `E_CHECKER_FAILED`, `E_WITNESS_TOO_LARGE`) must be
registered in `docs/WIRE_FORMAT.md` at build time. That document is
normative and founder-gated; nothing here edits it.