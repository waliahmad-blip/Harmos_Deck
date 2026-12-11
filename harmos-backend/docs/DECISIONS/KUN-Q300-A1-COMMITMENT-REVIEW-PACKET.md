# KUN A1 — Q300 commitment review evidence packet

Canonical logic source: `docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md`.

Advisor sha512 at landing: `fdcefbf4d5364797235f45141ecaa24fd098cae395a5ee1824d17a6167eb4c2ecbbc1e349e53026f378b57aef0b5afc8e27cc001fdbad0d1adcfa662edc68523`.

## Status

Q300_COMMITMENT_REVIEW_NOT_ESTABLISHED

NO_I300_END_TO_END_FIGURE_ESTABLISHED

Every future figure must cite verifier version and security game.
Never average or max-pick across V-A/V-B/V-C/V-D.

No production Q300 hash is selected.
The reviewed wide-state hash candidate remains open.
Q300 red gates remain open.
No red gate is flipped.

This is a research and evidence-gate packet. It does not prove quantum work,
does not prove noninteractive security, does not select a production Q300
hash, does not start a Q300 profile, and does not establish an end-to-end
I300 or Q300 figure.

Every future landing block must call dev/kun/fanin_gate.py with --check and
record the computed fan-in graph it used.


## A2 evidence already available

* Python/Rust 1,024-bit Merkle digest benchmark.
* Byte-identical roots.
* Benchmark CLI timing output.
* Explicit statement that no production Q300 hash is selected.
* Explicit statement that the reviewed wide-state hash candidate remains open.

A2 is evidence for the wide-digest measurement row only. It is not a reviewed
production hash candidate and not a Q300 commitment binding proof.

## Required A1 artifacts before any `q300-binding` flip

1. Exact Q300 commitment construction.
2. Domain tags, digest width, tree rule, odd-node promotion, and verifier parsing.
3. Reviewed wide-state hash candidate with mode/instance and domain separation.
4. Classical collision and second-preimage binding statement.
5. Merkle binding statement with exact failure probability.
6. Quantum query model, QROM assumptions if any, collision/preimage bounds under quantum adversaries, and reduction to the hash primitive.
7. Union-bound treatment over queries, rounds, chain links, and repeated commitments.
8. Composition with FRI proximity, FS, recursion, and Link-4 class bounds.
9. Verifier version, security game, CURRENT parameters, query count, and exact soundness-ledger row.
10. Advisor sign-off.

## Hard rule

Green tests do not prove quantum work.
Benchmarks do not prove soundness.
Digest width alone does not prove quantum security.
A2 benchmark evidence does not equal production hash approval.

## Source-ref hashes refreshed at landing

- `harmos-backend/docs/refs/10467091.pdf` bytes=739868 sha512=`32faa4475dc0ad2985a2e65713b09badad2b0c425f39d0f8487eb691d56023d314df0413744843012c069191532d302fafc0c5eca601e5f04b3e4e06f8ea1b75`
- `harmos-backend/docs/refs/2019-336.pdf` bytes=454453 sha512=`2d0582a59eb76d593cff66a5cd9100310654e34403cc34f9fb2df9dd9488915752ae7b878950602a94a73098ce10180502de73deae2c22379a1af581f1ff148c`
- `harmos-backend/docs/refs/2020-654.pdf` bytes=805956 sha512=`b4e800694c98e31f4c81722d63e6142e48fc939ba5dbf229ba99388512dad2c56ebb8f0b06e155bd56248f4a24e0f0ab92263274a11ab5bff9de1307f7bdba95`
- `harmos-backend/docs/refs/2021-582.pdf` bytes=994149 sha512=`56c2d30e262a8df08c3c88e0f8fc8a5849e3b586aa555e43395627cb5a5f2c382aa8abf23b44d487bebae6aff21cede2ae231b9e79d956fb3a4fa43ae76592fe`
- `harmos-backend/docs/refs/2026-3182.pdf` bytes=701604 sha512=`84e9e419d94f83e51fe1b33f1ebeaa5988b91e6b62c0972cf27d116c0c9a6629169d65be45b0f6f9750e0c05c61c67025344681c61fd3ec0504c9e2f1eb2ee51`
- `harmos-backend/docs/refs/ZK_STARKs_explained6.pdf` bytes=250113 sha512=`ff93f624c2ed9700ff82651a862c5ab04bfa8a40a497e72a70b4bf195a62c8a221db696b6ca3e76309657015804e4bc5e5b2caf300ec193bcbf65360cb117fff`
- `harmos-backend/docs/refs/ethstark_rate_record.json` bytes=607 sha512=`34e46576c34ad72cd4b94caa1e83d084e0047e675717b0108fb53abb8b37f4d6afdbde627461ef5335ea8b462a4fead5fe606b2fbda338a582ef6c5894ebb4fb`
- `harmos-backend/docs/refs/ethstark_thm3_extraction.md` bytes=3458 sha512=`239e38083e73d621f0516453ec75c3d4940322e833e7e56569c4017795ef42b7bc0caefbdf9780d74b9d72e21d1107c0102cb5aaed796c93acf3a9f53da2226b`
- `harmos-backend/docs/refs/ethstark_v1_2.txt` bytes=137168 sha512=`c17fc3b53b2a6a5bd2a3fee0be4e1a3ae99ff82ad5b62685e6a428bdd0f4259e84438822db020cf7039ea9d6ff45abc3bc316896d1534c55fbe906680b092624`
- `harmos-backend/docs/refs/fri_eccc2017_134_rev2_excerpts.md` bytes=4404 sha512=`87adb0ccc78efb4ef9b0202b3c823c00186333e127e816819dc153d800106dd6286e08502b453fbfffe999bbf8032ae70d1a34116ce48c2b3415fdf939593bc5`
- `harmos-backend/docs/refs/fri_icalp2018.pdf` bytes=562655 sha512=`1b54435e0efdf8f13dd12be9debad7a127fe2fded45c2d10960037f96e14bc4625205fab24c43df51cde4dc267fb0e5ec2a4b4e0e1888b48216c385a8d5b16f1`
- `harmos-backend/docs/refs/fri_icalp2018.txt` bytes=58245 sha512=`c84cf2e4e05e1459dc812319d6bd9db7061cf5178155eba6e6fc75ae493b71b8ffb35e777b93a86cb2305e561e9a73558f4df7119b15653f64e6aca9a9a00711`
- `harmos-backend/docs/refs/fri_icalp2018_provenance.md` bytes=1021 sha512=`a3283ad8f7aa72d94e7cefca242a2b0b4ad6e0e4cb3d14b352fcec23cfd04ce32054d03214671dba6db544a21fe11baf58b4dccca3c6c210996d92909eb002d4`
- `harmos-backend/docs/refs/habock_fri_summary_2022_1216.pdf` bytes=603278 sha512=`aaece3b9a6715fc507d60b088cc56e06bb9144f64e42318760c0d4c68f7a24a5bb2a97f9b9be4c934212a7cc3606ba488204d45f119f644fdca338488eaf9794`
- `harmos-backend/docs/refs/habock_fri_summary_2022_1216_excerpts.md` bytes=3675 sha512=`9d01a66066e275b51c45742a7be4a3be69b74bde412d16018371c3492ae23b4191690d3995691563fa644b8ad0c3a4d266dee3b73002344193c42a0e8aa14d95`

## Q300

Q300 remains advisor-gated by:
- `q300-binding`
- `wide-digest`
- `noninteractive`
- `q300-profile`
- `alternatives`


Status: NOT ESTABLISHED.
