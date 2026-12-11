# KUN E1 — DEEP-FRI / Proximity-Gaps sourcing status

Canonical logic source: `docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md`.

Advisor sha512 at landing: `c9cd97c995def098f30a43e703957631cd86f09f2341177a7bc3826c4f3f4915a6c5403eed2489c8d36fcacd1c3471745c4b2d8c94d8a2646647b0933e8a582c`.

## Status

This document records source availability and source integrity for the E1
sourcing pass. It does not claim that DEEP-FRI or Proximity-Gaps theorems
have been fully mapped into a new KUN figure. No end-to-end I300 figure is
established here.

Every future figure must cite verifier version and security game. Never
average or max-pick across V-A/V-B/V-C/V-D.

## Source files and hashes

- `docs/refs/10467091.pdf` bytes=739868 sha512=`32faa4475dc0ad2985a2e65713b09badad2b0c425f39d0f8487eb691d56023d314df0413744843012c069191532d302fafc0c5eca601e5f04b3e4e06f8ea1b75`
- `docs/refs/2019-336.pdf` bytes=454453 sha512=`2d0582a59eb76d593cff66a5cd9100310654e34403cc34f9fb2df9dd9488915752ae7b878950602a94a73098ce10180502de73deae2c22379a1af581f1ff148c`
- `docs/refs/2020-654.pdf` bytes=805956 sha512=`b4e800694c98e31f4c81722d63e6142e48fc939ba5dbf229ba99388512dad2c56ebb8f0b06e155bd56248f4a24e0f0ab92263274a11ab5bff9de1307f7bdba95`
- `docs/refs/2021-582.pdf` bytes=994149 sha512=`56c2d30e262a8df08c3c88e0f8fc8a5849e3b586aa555e43395627cb5a5f2c382aa8abf23b44d487bebae6aff21cede2ae231b9e79d956fb3a4fa43ae76592fe`
- `docs/refs/2026-3182.pdf` bytes=701604 sha512=`84e9e419d94f83e51fe1b33f1ebeaa5988b91e6b62c0972cf27d116c0c9a6629169d65be45b0f6f9750e0c05c61c67025344681c61fd3ec0504c9e2f1eb2ee51`
- `docs/refs/ZK_STARKs_explained6.pdf` bytes=250113 sha512=`ff93f624c2ed9700ff82651a862c5ab04bfa8a40a497e72a70b4bf195a62c8a221db696b6ca3e76309657015804e4bc5e5b2caf300ec193bcbf65360cb117fff`
- `docs/refs/ethstark_rate_record.json` bytes=607 sha512=`34e46576c34ad72cd4b94caa1e83d084e0047e675717b0108fb53abb8b37f4d6afdbde627461ef5335ea8b462a4fead5fe606b2fbda338a582ef6c5894ebb4fb`
- `docs/refs/ethstark_thm3_extraction.md` bytes=3458 sha512=`239e38083e73d621f0516453ec75c3d4940322e833e7e56569c4017795ef42b7bc0caefbdf9780d74b9d72e21d1107c0102cb5aaed796c93acf3a9f53da2226b`
- `docs/refs/ethstark_v1_2.txt` bytes=137168 sha512=`c17fc3b53b2a6a5bd2a3fee0be4e1a3ae99ff82ad5b62685e6a428bdd0f4259e84438822db020cf7039ea9d6ff45abc3bc316896d1534c55fbe906680b092624`
- `docs/refs/fri_eccc2017_134_rev2_excerpts.md` bytes=4404 sha512=`87adb0ccc78efb4ef9b0202b3c823c00186333e127e816819dc153d800106dd6286e08502b453fbfffe999bbf8032ae70d1a34116ce48c2b3415fdf939593bc5`
- `docs/refs/fri_icalp2018.pdf` bytes=562655 sha512=`1b54435e0efdf8f13dd12be9debad7a127fe2fded45c2d10960037f96e14bc4625205fab24c43df51cde4dc267fb0e5ec2a4b4e0e1888b48216c385a8d5b16f1`
- `docs/refs/fri_icalp2018.txt` bytes=58245 sha512=`c84cf2e4e05e1459dc812319d6bd9db7061cf5178155eba6e6fc75ae493b71b8ffb35e777b93a86cb2305e561e9a73558f4df7119b15653f64e6aca9a9a00711`
- `docs/refs/fri_icalp2018_provenance.md` bytes=1021 sha512=`a3283ad8f7aa72d94e7cefca242a2b0b4ad6e0e4cb3d14b352fcec23cfd04ce32054d03214671dba6db544a21fe11baf58b4dccca3c6c210996d92909eb002d4`
- `docs/refs/habock_fri_summary_2022_1216.pdf` bytes=603278 sha512=`aaece3b9a6715fc507d60b088cc56e06bb9144f64e42318760c0d4c68f7a24a5bb2a97f9b9be4c934212a7cc3606ba488204d45f119f644fdca338488eaf9794`
- `docs/refs/habock_fri_summary_2022_1216_excerpts.md` bytes=3675 sha512=`9d01a66066e275b51c45742a7be4a3be69b74bde412d16018371c3492ae23b4191690d3995691563fa644b8ad0c3a4d266dee3b73002344193c42a0e8aa14d95`

## Source hit map from read-only extraction

- `docs/refs/10467091.pdf`: 120 source hits
  - line 1 needles=`Proximity Gap,proximity`
  - line 8 needles=`Proximity Gap,proximity`
  - line 12 needles=`Proximity Gap,proximity`
  - line 17 needles=`Proximity Gap,proximity`
  - line 19 needles=`Proximity Gap,proximity`
  - line 22 needles=`rate`
- `docs/refs/2019-336.pdf`: 120 source hits
  - line 1 needles=`DEEP-FRI,FRI,soundness`
  - line 13 needles=`soundness`
  - line 17 needles=`soundness`
  - line 23 needles=`soundness`
  - line 30 needles=`DEEP-FRI,FRI,proximity`
  - line 31 needles=`FRI,soundness`
- `docs/refs/2020-654.pdf`: 120 source hits
  - line 1 needles=`Proximity Gap,proximity`
  - line 9 needles=`Proximity Gap,proximity`
  - line 13 needles=`Proximity Gap,proximity`
  - line 20 needles=`Proximity Gap,proximity`
  - line 22 needles=`Proximity Gap,proximity`
  - line 26 needles=`rate`
- `docs/refs/2021-582.pdf`: 120 source hits
  - line 48 needles=`FRI`
  - line 50 needles=`query`
  - line 53 needles=`FRI`
  - line 54 needles=`FRI`
  - line 62 needles=`soundness`
  - line 64 needles=`soundness`
- `docs/refs/2026-3182.pdf`: 48 source hits
  - line 15 needles=`rate`
  - line 36 needles=`rate`
  - line 64 needles=`rate`
  - line 78 needles=`rate`
  - line 89 needles=`rate`
  - line 91 needles=`rate`
- `docs/refs/ZK_STARKs_explained6.pdf`: 12 source hits
  - line 62 needles=`theorem`
  - line 141 needles=`challenge`
  - line 149 needles=`FRI`
  - line 156 needles=`FRI,proximity`
  - line 159 needles=`FRI`
  - line 168 needles=`rate`
- `docs/refs/ethstark_rate_record.json`: 4 source hits
  - line 3 needles=`rate`
  - line 4 needles=`alpha`
  - line 5 needles=`rate,alpha`
  - line 6 needles=`rate,alpha,page image`
- `docs/refs/ethstark_thm3_extraction.md`: 30 source hits
  - line 1 needles=`FRI,soundness,theorem`
  - line 3 needles=`BCI+20,BCI`
  - line 4 needles=`FRI`
  - line 7 needles=`FRI,soundness,theorem`
  - line 11 needles=`FRI`
  - line 13 needles=`proximity`
- `docs/refs/ethstark_v1_2.txt`: 120 source hits
  - line 56 needles=`FRI`
  - line 58 needles=`query`
  - line 61 needles=`FRI`
  - line 62 needles=`FRI`
  - line 96 needles=`soundness`
  - line 99 needles=`soundness`
- `docs/refs/fri_eccc2017_134_rev2_excerpts.md`: 26 source hits
  - line 1 needles=`FRI,theorem`
  - line 5 needles=`FRI`
  - line 11 needles=`FRI,theorem`
  - line 12 needles=`theorem`
  - line 13 needles=`soundness,theorem`
  - line 14 needles=`theorem`
- `docs/refs/fri_icalp2018.pdf`: 120 source hits
  - line 2 needles=`proximity`
  - line 27 needles=`proximity`
  - line 28 needles=`FRI`
  - line 31 needles=`proximity`
  - line 32 needles=`query`
  - line 33 needles=`FRI`
- `docs/refs/fri_icalp2018.txt`: 120 source hits
  - line 2 needles=`proximity`
  - line 26 needles=`proximity`
  - line 27 needles=`FRI`
  - line 30 needles=`proximity`
  - line 31 needles=`query`
  - line 32 needles=`FRI`
- `docs/refs/fri_icalp2018_provenance.md`: 6 source hits
  - line 1 needles=`FRI,theorem`
  - line 3 needles=`proximity`
  - line 12 needles=`soundness`
  - line 15 needles=`rate`
  - line 17 needles=`soundness,query`
  - line 20 needles=`theorem`
- `docs/refs/habock_fri_summary_2022_1216.pdf`: 120 source hits
  - line 1 needles=`FRI`
  - line 5 needles=`Haboeck`
  - line 12 needles=`BCI,FRI`
  - line 13 needles=`BCI,soundness`
  - line 14 needles=`FRI`
  - line 15 needles=`soundness,rate`
- `docs/refs/habock_fri_summary_2022_1216_excerpts.md`: 23 source hits
  - line 1 needles=`Haboeck,FRI`
  - line 5 needles=`FRI`
  - line 7 needles=`Haboeck`
  - line 9 needles=`FRI`
  - line 11 needles=`proximity,theorem`
  - line 12 needles=`DEEP-FRI,Proximity Gap,BCI+20,BCI,FRI,proximity`

## Exact excerpt cards

Exact source-window cards were generated in
`/tmp/kun300_final_sidework/e1_e2_exact_excerpts.md` during the M4/M5 wait.
They are not copied into the repository because page-image confirmation is
still an advisor/browser residual. The committed source files above are the
authoritative byte sources.

## Open work

* map DEEP-FRI soundness-bound statements to CURRENT FRI parameters;
* map Proximity-Gaps statements to the KUN proximity ledger;
* state explicitly what each source does and does not prove for KUN;
* only then allow E3 to consume the E1 result.

## Q300

Q300 remains advisor-gated by:
- `q300-binding`
- `wide-digest`
- `noninteractive`
- `q300-profile`
- `alternatives`


<!-- E1-THEOREM-LOCATOR-BEGIN -->
## E1 sourced theorem locator addendum

The E1 source hashes and theorem locator table now live in
`KUN-E1-E2-THEOREM-LOCATOR-REGISTER.md` and
`dev/kun/e1_e2_theorem_locator.json`. Theorem applicability to CURRENT FRI
parameters remains NOT ESTABLISHED.
<!-- E1-THEOREM-LOCATOR-END -->
