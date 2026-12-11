# KUN M6 — ProofMetadata truthful semantics

Canonical logic source: `docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md`.

Advisor sha512 before M6 landing: `4948363ee245f9403c85a1fa9886ae3387e389d33b6ea08d1b0588b91a9eabf2566412a4e8b0244db61ebf9bf1e4ee43a8a39948eadf268c2535c8c410a4b6d2`.

## Status

PROOF_METADATA_TRUTHFUL_SEMANTICS_LANDED

NO_I300_END_TO_END_FIGURE_ESTABLISHED

Every future figure must cite verifier version and security game.
Never average or max-pick across V-A/V-B/V-C/V-D.

No production Q300 hash is selected.
The reviewed wide-state hash candidate remains open.
Q300 red gates remain open.
No red gate is flipped.

This is an engineering honesty fix. It does not prove quantum work, does not
prove noninteractive security, does not select a production Q300 hash, does not
start a Q300 profile, and does not establish an end-to-end I300 or Q300 figure.

Every future landing block must call dev/kun/fanin_gate.py with --check and
record the computed fan-in graph it used.


## Change

`src/harmos/lib/kun/proof_agg/aggregator.py` no longer describes metadata as
dummy or approximate values. `domain_sizes`, `soundness_parameters`, and
`folding_steps` are derived from actual proof inputs when canonical named
fields are present, and otherwise from input-shape provenance only. These are
provenance-only labels, not soundness parameters. No value is invented from
thin air.

The timestamp field is an explicit digest-derived sequence value, not
wall-clock time.

`_serialize_query_data` and `_compress_authentication_paths` validate proof
shape, record missing optional fields as None, and hash canonical
representations instead of using simplified string serialization language.

## Hard rule

Benchmarks do not prove soundness.
Green tests do not prove quantum work.
A figure without verifier version and security game does not exist.
Never average or max-pick across V-A/V-B/V-C/V-D.

A1/A4/A5 formal gates remain NOT ESTABLISHED.
E1/E2 theorem mapping remains NOT ESTABLISHED.
E3 figure assembly remains NOT ESTABLISHED.
A4 Q300 profile remains NOT ESTABLISHED.

## Tests

`tests/test_kun_agg_metadata_truthfulness.py` pins:

* no fabricated metadata defaults;
* no simplified serialization language;
* digest-derived metadata sequence value;
* canonical helper shape validation;
* advisor red gates remain red;
* M3 fan-in hard gate remains present.

## Q300

Q300 remains advisor-gated by:
- `q300-binding`
- `wide-digest`
- `noninteractive`
- `q300-profile`
- `alternatives`
