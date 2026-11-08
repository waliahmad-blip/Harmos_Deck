# ASK CONTRACT v1

Status: IN BUILD. Threshold set `ask-v1`. Supersedes nothing.
Ledger: Section 23, 23.1, 23.2; D98, C10, C11.
Interface: `docs/collab/CONTRACT.md` §7.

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
agreement = Σ(w_i · a_i) / Σ(w_i) w_i = calibration on this domain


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

Without S4 a reliable model and an unreliable one weigh the same. S4 is why a
verdict names the model and its version.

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
signed:
format_version 1
ingest_mode M1 | M2 | M3
question_hash SHA-256(domain || question_text || salt)
responses[] { provider_id, provider_version, response_hash, at }
checks[] { check_id, check_version, result_hash }
verdict USE | CHECK | DO NOT USE | UNKNOWN
thresholds_version ask-v1
evidence_bundle_hash SHA-256 of the bundle the user holds
epoch_day anchoring day
issued_at unix seconds


Retention: question and answer text **zero** — in memory, destroyed after the
receipt. Hashes permanent. Logs 30 days, redacted.

A user must be able to hold a receipt whose text is unrecoverable by HARMOS.
That is what makes the privacy claim true rather than stated.

## 7 · What a receipt proves — and does not

PROVES: that HARMOS issued this verdict, over these committed inputs, under
these published thresholds, at this time, and that the record is unaltered.

DOES NOT PROVE: that the answer is true; that the checker was correct; that the
sources are authoritative; that the model was not manipulated.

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
