# KUN E1/E2 — sourced theorem locator register

Canonical logic source: `docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md`.

Advisor sha512 before E1/E2 locator landing: `2ac348379d35a7e197f142836b3bd10dd4d352da6c69d5bb0b4558b37937480bb56550004d6457fe8fa7aee6cd4c05c96d9a9b7764c3938c64cc083d839417e1`.

## Status

SOURCE_PRESENT_THEOREM_MAPPING_NOT_ESTABLISHED

NO_I300_END_TO_END_FIGURE_ESTABLISHED

Every future figure must cite verifier version and security game.
Never average or max-pick across V-A/V-B/V-C/V-D.

No production Q300 hash is selected. The reviewed wide-state hash candidate remains open.
Q300 red gates remain open. No red gate is flipped.

This is a source-locator and evidence-status artifact. It does not prove
theorem applicability, does not establish parameter mapping, does not publish
an end-to-end I300 figure, does not establish a Q300 profile, and does not
start a production Q300 hash selection.

Every future landing block must call dev/kun/fanin_gate.py with --check and
record the computed fan-in graph it used.


## Source files and hashes

- `harmos-backend/docs/refs/10467091.pdf` bytes=739868 sha512=`32faa4475dc0ad2985a2e65713b09badad2b0c425f39d0f8487eb691d56023d314df0413744843012c069191532d302fafc0c5eca601e5f04b3e4e06f8ea1b75`
- `harmos-backend/docs/refs/2019-336.pdf` bytes=454453 sha512=`2d0582a59eb76d593cff66a5cd9100310654e34403cc34f9fb2df9dd9488915752ae7b878950602a94a73098ce10180502de73deae2c22379a1af581f1ff148c`
- `harmos-backend/docs/refs/2020-654.pdf` bytes=805956 sha512=`b4e800694c98e31f4c81722d63e6142e48fc939ba5dbf229ba99388512dad2c56ebb8f0b06e155bd56248f4a24e0f0ab92263274a11ab5bff9de1307f7bdba95`
- `harmos-backend/docs/refs/2021-582.pdf` bytes=994149 sha512=`56c2d30e262a8df08c3c88e0f8fc8a5849e3b586aa555e43395627cb5a5f2c382aa8abf23b44d487bebae6aff21cede2ae231b9e79d956fb3a4fa43ae76592fe`
- `harmos-backend/docs/refs/ethstark_thm3_extraction.md` bytes=3458 sha512=`239e38083e73d621f0516453ec75c3d4940322e833e7e56569c4017795ef42b7bc0caefbdf9780d74b9d72e21d1107c0102cb5aaed796c93acf3a9f53da2226b`
- `harmos-backend/docs/refs/ethstark_v1_2.txt` bytes=137168 sha512=`c17fc3b53b2a6a5bd2a3fee0be4e1a3ae99ff82ad5b62685e6a428bdd0f4259e84438822db020cf7039ea9d6ff45abc3bc316896d1534c55fbe906680b092624`
- `harmos-backend/docs/refs/fri_eccc2017_134_rev2_excerpts.md` bytes=4404 sha512=`87adb0ccc78efb4ef9b0202b3c823c00186333e127e816819dc153d800106dd6286e08502b453fbfffe999bbf8032ae70d1a34116ce48c2b3415fdf939593bc5`
- `harmos-backend/docs/refs/fri_icalp2018.txt` bytes=58245 sha512=`c84cf2e4e05e1459dc812319d6bd9db7061cf5178155eba6e6fc75ae493b71b8ffb35e777b93a86cb2305e561e9a73558f4df7119b15653f64e6aca9a9a00711`
- `harmos-backend/docs/refs/fri_icalp2018_provenance.md` bytes=1021 sha512=`a3283ad8f7aa72d94e7cefca242a2b0b4ad6e0e4cb3d14b352fcec23cfd04ce32054d03214671dba6db544a21fe11baf58b4dccca3c6c210996d92909eb002d4`
- `harmos-backend/docs/refs/habock_fri_summary_2022_1216.pdf` bytes=603278 sha512=`aaece3b9a6715fc507d60b088cc56e06bb9144f64e42318760c0d4c68f7a24a5bb2a97f9b9be4c934212a7cc3606ba488204d45f119f644fdca338488eaf9794`
- `harmos-backend/docs/refs/habock_fri_summary_2022_1216_excerpts.md` bytes=3675 sha512=`9d01a66066e275b51c45742a7be4a3be69b74bde412d16018371c3492ae23b4191690d3995691563fa644b8ad0c3a4d266dee3b73002344193c42a0e8aa14d95`

## Theorem locator table

| ID | Source | Locator | Status |
|---|---|---|---|
| `E1-DEEP-FRI` | `harmos-backend/docs/refs/2019-336.pdf` | `DEEP-FRI soundness-bound statement` | `MAPPED — KUN-E1-THEOREM-MAPPING.md; DEEP sampling not implemented in KUN fold path; headroom 1-3*sqrt(rho) recorded` |
| `E1-PROXIMITY-GAPS` | `harmos-backend/docs/refs/2020-654.pdf` | `Proximity-Gaps theorem statement` | `MAPPED — KUN-E1-THEOREM-MAPPING.md; Thm 1.2/1.4 + Cor 1.3 at rho=1/16 Johnson regime; eps_J exponent residual open` |
| `E1-BCI-BATCHED-FRI` | `harmos-backend/docs/refs/ethstark_thm3_extraction.md` | `ethSTARK Theorem 3 / batched FRI soundness extraction` | `MAPPED — KUN-E1-THEOREM-MAPPING.md; V-C rows reproduced first-hand; eps_C formula-form page-image residual open` |
| `E2-HABOECK` | `harmos-backend/docs/refs/habock_fri_summary_2022_1216.pdf` | `Haboeck FRI summary theorem and parameter setting` | `NOT ESTABLISHED` |
| `E2-FRI-ECCC` | `harmos-backend/docs/refs/fri_eccc2017_134_rev2_excerpts.md` | `FRI ECCC theorem numbering and provenance excerpts` | `NOT ESTABLISHED` |

## Required work before E3 can consume E1/E2

1. Extract exact theorem statements and assumptions from primary sources.
2. Map each theorem to CURRENT FriConfig and exact KUN verifier path.
3. State explicitly what each source does and does not prove for KUN.
4. Confirm formula-form, rate/alpha, and page-image residuals.
5. Do not change numeric terms by source availability alone.
6. Advisor review before any final figure.

## Q300

Q300 remains advisor-gated by:
- `q300-binding`
- `wide-digest`
- `noninteractive`
- `q300-profile`
- `alternatives`


<!-- A1A4A5-E1E2-RELATION-BEGIN -->
## A1/A4/A5 relation

The A1/A4/A5 evidence packets do not change the E1/E2 sourced theorem locator
register or the parameter-mapping status. Theorem applicability remains
NOT ESTABLISHED.
<!-- A1A4A5-E1E2-RELATION-END -->
