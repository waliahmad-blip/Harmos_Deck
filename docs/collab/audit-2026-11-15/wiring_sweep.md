> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.
> **Appendix to docs/collab/PROJECT_STATUS_AUDIT.md (2026-11-15).** Produced by a read-only audit subagent; copied verbatim from /tmp/harmos-audit/wiring_sweep.md. Rows are agent-measured. Items re-measured by the main session are listed in PROJECT_STATUS_AUDIT.md §0.3; where they disagree, the main document wins.

# Harmos AI declared-but-never-wired sweep

Repo: /data/Omen/AI_Projects/Harmos AI. Read-only. Generated 2026-11-15. Method scripts and raw data are in /tmp/harmos-audit/ (index.pkl, *.py, wire.json, wrappers.json).

Repo state check: `git status --porcelain` was identical before and after every command, including the pytest collection and the wire-audit import (diff of /tmp/harmos-audit/git_before.txt was empty).

## 0. Method and false-positive modes

- Index: every text file (.ts .svelte .js .mjs .py .md .html .json .yml .yaml .css .toml .txt, <3 MB, excluding node_modules .venv dist backups __pycache__ .git .git.pre-baseline, *.bak*, lockfiles) was tokenised into identifiers; 579 files. Reference count = identifier tokens in files other than the defining file (`ext`), plus occurrences in the defining file (`own`). `own=1` means the definition is the only occurrence in its own file.
- TS exports: regex `export (async )?(function|const|let|class|interface|type|enum) NAME` over harmos-frontend-v2/src (.ts, .svelte) and harmos-sdk. 331 exports found.
- Python: `ast` top-level def/async def/class in all non-venv .py (4,502). Candidate set = `src`-class files (not tests, not migrations, not scripts), not decorated, not `main`, not `_private`, not dunder. 1,769 candidates in backend, presenter, packages, sdk-python.
- Known false-negatives (symbol counted as used when it is not): same name defined elsewhere (e.g. `load`, `run`, `get`), name appearing in a comment/docstring/markdown. This makes the lists below a lower bound.
- Known false-positives (symbol counted as unused when it is used): `getattr`/string-dispatch by name, `importlib` loading, Svelte `{@render}`/dynamic component names assembled at runtime, templates assembling `var(--{token})`. I checked the dynamic CSS-token case (section 4) and found none broken. Python names in `__all__` were flagged `inall`; none of the dead list is in `__all__`.
- `ext=0` for a TS type/interface only means no other file names it; type-only exports are listed separately and are low significance.

## 1. Exported/public symbols never referenced elsewhere

### 1a. TypeScript (harmos-frontend-v2/src, harmos-sdk)

Counts: 331 exports scanned; 100 have zero references outside their own file (42 value exports, 58 type/interface exports). harmos-sdk: 0 flagged (all 7 exported interfaces + HarmosGateway are used or re-exported by index.ts; note harmos-sdk/src/resources/ is an empty directory and nothing in the repo imports harmos-sdk).

Whole modules with zero importers (verified by grep of `from "..."`, `import(`, and the whole repo):

| file | lines | evidence |
|---|---|---|
| harmos-frontend-v2/src/lib/glossary.ts | 171 | `grep -rn glossary` hits only scripts/plain-language-scan.mjs:190 (a path regex) and docs. docs/collab/CONTRACT.md:174 itself records "glossary.ts (171 L, **zero importers**)". Exports findGlossaryEntry :117, entryForTerm :107, entryForPlain :112, glossaryProblems :130 all own=1. |
| harmos-frontend-v2/src/lib/copy.ts | 274 | zero importers in src/ (only scripts/plain-language-scan.test.mjs names the path as a string). |
| harmos-frontend-v2/src/lib/motionRegistry.ts | 514 | zero importers. app.css:191 comment says entries cite names; MOTION_REGISTRY :418, findRegistryViolations :431, findOverAnimatedScreens :494 never called. |
| harmos-frontend-v2/src/lib/bitcoinTip.svelte.ts | 94 | untracked file, zero importers; startTip :82 and stopTip :89 own=1. docs/collab/laptop-drafts/FRONTEND_POLISH_TASK.md:70 records it as an open blocker. |
| harmos-frontend-v2/src/components/VerifyPanel.svelte | 232 | no importer (`grep VerifyPanel` hits only itself, motionRegistry.ts:349 string). Its only dependencies lib/verifyProof.ts (351 L) and lib/verifyCopy.ts (111 L) are therefore reachable only through an unmounted component. |
| harmos-frontend-v2/src/components/ModuleGrid.svelte | 101 | no importer; ModuleDock.svelte:3 and Cockpit.svelte:29 state it was retired. |

Value exports with `ext=0` (own=1 means not even used inside the file):

```
harmos-frontend-v2/src/lib/ask.svelte.ts:102 const askSession own=7 ext=0
harmos-frontend-v2/src/lib/ask.svelte.ts:112 function refreshAskSession own=7 ext=0
harmos-frontend-v2/src/lib/ask.svelte.ts:199 function submitQuestion own=2 ext=0
harmos-frontend-v2/src/lib/ask.svelte.ts:510 function loadLegend own=2 ext=0
harmos-frontend-v2/src/lib/ask.svelte.ts:578 function loadTrustStats own=2 ext=0
harmos-frontend-v2/src/lib/ask.svelte.ts:605 function loadWatches own=1 ext=0
harmos-frontend-v2/src/lib/ask.svelte.ts:638 function loadAppeals own=1 ext=0
harmos-frontend-v2/src/lib/ask.svelte.ts:770 const WATCH_STATUS_FACES own=1 ext=0
harmos-frontend-v2/src/lib/ask.svelte.ts:778 const APPEAL_STATUS_FACES own=3 ext=0
harmos-frontend-v2/src/lib/ask.svelte.ts:835 function appealStatusFace own=1 ext=0
harmos-frontend-v2/src/lib/ask.svelte.ts:965 const AWAIT_LINES own=3 ext=0
harmos-frontend-v2/src/lib/ask.svelte.ts:1019 const ASK_STORE_VERSION own=1 ext=0
harmos-frontend-v2/src/lib/ask.svelte.ts:1020 const ASK_STORE_SECTIONS own=1 ext=0
harmos-frontend-v2/src/lib/motion.svelte.ts:493 function beatPhase own=4 ext=0
harmos-frontend-v2/src/lib/motion.svelte.ts:504 function onBeat own=3 ext=0
harmos-frontend-v2/src/lib/motion.svelte.ts:531 function breathePhase own=2 ext=0
harmos-frontend-v2/src/lib/motion.svelte.ts:536 function driftPhase own=2 ext=0
harmos-frontend-v2/src/lib/bitcoinTip.svelte.ts:82 function startTip own=1 ext=0
harmos-frontend-v2/src/lib/bitcoinTip.svelte.ts:89 function stopTip own=1 ext=0
harmos-frontend-v2/src/lib/ask.api.ts:99 const ASK_API_BASE own=2 ext=0
harmos-frontend-v2/src/lib/ask.api.ts:441 const ASK_TIMEOUTS own=17 ext=0
harmos-frontend-v2/src/lib/ask.api.ts:451 function budgetSignal own=17 ext=0
harmos-frontend-v2/src/lib/ask.api.ts:484 class AskApiClient own=2 ext=0
harmos-frontend-v2/src/lib/ask.api.ts:828 function normalizeVerdict own=2 ext=0
harmos-frontend-v2/src/lib/ask.api.ts:845 function normalizeRepair own=2 ext=0
harmos-frontend-v2/src/lib/ask.api.ts:941 const ASK_LIMITS own=10 ext=0
harmos-frontend-v2/src/lib/ask.api.ts:1010 function cardLink own=1 ext=0
harmos-frontend-v2/src/lib/ask.api.ts:1031 const ASK_ROUTES own=2 ext=0
harmos-frontend-v2/src/lib/motionRegistry.ts:65 const SHELL_MOTION own=2 ext=0
harmos-frontend-v2/src/lib/motionRegistry.ts:203 const PRIMITIVE_MOTION own=2 ext=0
harmos-frontend-v2/src/lib/motionRegistry.ts:319 const SCREEN_MOTION own=2 ext=0
harmos-frontend-v2/src/lib/motionRegistry.ts:418 const MOTION_REGISTRY own=6 ext=0
harmos-frontend-v2/src/lib/motionRegistry.ts:431 function findRegistryViolations own=1 ext=0
harmos-frontend-v2/src/lib/motionRegistry.ts:494 function findOverAnimatedScreens own=2 ext=0
harmos-frontend-v2/src/lib/verifyProof.ts:11 const SIG_HEX_LEN own=2 ext=0
harmos-frontend-v2/src/lib/verifyProof.ts:12 const PK_HEX_LEN own=2 ext=0
harmos-frontend-v2/src/lib/verifyProof.ts:149 function signatureLengthsValid own=1 ext=0
harmos-frontend-v2/src/lib/glossary.ts:107 function entryForTerm own=1 ext=0
harmos-frontend-v2/src/lib/glossary.ts:112 function entryForPlain own=1 ext=0
harmos-frontend-v2/src/lib/glossary.ts:117 function findGlossaryEntry own=1 ext=0
harmos-frontend-v2/src/lib/glossary.ts:130 function glossaryProblems own=1 ext=0
harmos-frontend-v2/src/routes/ask/AskHome.svelte:597 function legendEntries own=2 ext=0
```

Type/interface exports with `ext=0` (low significance, listed for completeness):

```
harmos-frontend-v2/src/lib/gardenBus.svelte.ts:8 type SealListener own=3 ext=0
harmos-frontend-v2/src/lib/ask.svelte.ts:69 interface BridgedSession own=4 ext=0
harmos-frontend-v2/src/lib/ask.svelte.ts:153 interface PipelineStore own=2 ext=0
harmos-frontend-v2/src/lib/ask.svelte.ts:698 interface VerdictFace own=2 ext=0
harmos-frontend-v2/src/lib/motion.svelte.ts:69 type EasingName own=5 ext=0
harmos-frontend-v2/src/lib/motion.svelte.ts:98 interface TweenOptions own=2 ext=0
harmos-frontend-v2/src/lib/motion.svelte.ts:163 interface CountUpOptions own=2 ext=0
harmos-frontend-v2/src/lib/motion.svelte.ts:195 interface ScrambleOptions own=2 ext=0
harmos-frontend-v2/src/lib/motion.svelte.ts:265 interface TypewriterOptions own=2 ext=0
harmos-frontend-v2/src/lib/motion.svelte.ts:322 interface SeqStep own=2 ext=0
harmos-frontend-v2/src/lib/motion.svelte.ts:333 interface SequencerHandle own=2 ext=0
harmos-frontend-v2/src/lib/motion.svelte.ts:450 interface StaggerOptions own=2 ext=0
harmos-frontend-v2/src/lib/moduleStats.svelte.ts:59 interface ModuleHealth own=3 ext=0
harmos-frontend-v2/src/lib/bitcoinTip.svelte.ts:12 type TipState own=2 ext=0
harmos-frontend-v2/src/lib/ask.api.ts:108 type AskApiErrorCode own=4 ext=0
harmos-frontend-v2/src/lib/ask.api.ts:199 interface AskQueryBody own=2 ext=0
harmos-frontend-v2/src/lib/ask.api.ts:208 interface AskClaimCard own=3 ext=0
harmos-frontend-v2/src/lib/ask.api.ts:233 interface AskVerdictCard own=3 ext=0
harmos-frontend-v2/src/lib/ask.api.ts:264 interface AskReceiptStub own=3 ext=0
harmos-frontend-v2/src/lib/ask.api.ts:279 interface AskCacheBadge own=3 ext=0
harmos-frontend-v2/src/lib/ask.api.ts:310 interface AskLegendEntry own=3 ext=0
harmos-frontend-v2/src/lib/ask.api.ts:334 interface AskHistoryPage own=3 ext=0
harmos-frontend-v2/src/lib/ask.api.ts:345 interface AskFeedbackBody own=2 ext=0
harmos-frontend-v2/src/lib/ask.api.ts:350 interface AskFeedbackResult own=3 ext=0
harmos-frontend-v2/src/lib/ask.api.ts:357 interface AskAppealBody own=2 ext=0
harmos-frontend-v2/src/lib/ask.api.ts:372 interface AskWatchBody own=2 ext=0
harmos-frontend-v2/src/lib/ask.api.ts:422 interface AskTelemetryBody own=3 ext=0
harmos-frontend-v2/src/lib/ask.api.ts:429 interface AskAck own=7 ext=0
harmos-frontend-v2/src/lib/ask.api.ts:475 interface AskClientOptions own=2 ext=0
harmos-frontend-v2/src/lib/ask.api.ts:781 type AskTelemetryEvent own=2 ext=0
harmos-frontend-v2/src/lib/ask.api.ts:951 interface ValidationResult own=4 ext=0
harmos-frontend-v2/src/lib/ask.api.ts:1050 type AskRouteName own=1 ext=0
harmos-frontend-v2/src/lib/api.ts:91 interface ApiResponse own=2 ext=0
harmos-frontend-v2/src/lib/api.ts:119 interface EvaluateBody own=3 ext=0
harmos-frontend-v2/src/lib/api.ts:126 interface EvaluateResult own=3 ext=0
harmos-frontend-v2/src/lib/api.ts:132 interface LoginResult own=3 ext=0
harmos-frontend-v2/src/lib/motionRegistry.ts:28 type MotionPurpose own=2 ext=0
harmos-frontend-v2/src/lib/motionRegistry.ts:38 interface MotionEntry own=7 ext=0
harmos-frontend-v2/src/lib/revenue.ts:14 interface SplitShare own=2 ext=0
harmos-frontend-v2/src/lib/verifyProof.ts:17 type StepId own=4 ext=0
harmos-frontend-v2/src/lib/verifyProof.ts:18 type StepState own=10 ext=0
harmos-frontend-v2/src/lib/verifyProof.ts:19 type StepProvenance own=3 ext=0
harmos-frontend-v2/src/lib/verifyProof.ts:34 interface StepCopy own=3 ext=0
harmos-frontend-v2/src/lib/cockpit.svelte.ts:4 type RailSide own=2 ext=0
harmos-frontend-v2/src/lib/cockpit.svelte.ts:87 type SystemDeckId own=1 ext=0
harmos-frontend-v2/src/lib/bazar.svelte.ts:25 interface BazarSession own=5 ext=0
harmos-frontend-v2/src/lib/bazar.svelte.ts:89 type DealStateName own=1 ext=0
harmos-frontend-v2/src/lib/glossary.ts:23 interface GlossaryEntry own=9 ext=0
harmos-frontend-v2/src/lib/glossary.ts:89 type GlossaryEntryFromList own=3 ext=0
harmos-frontend-v2/src/lib/glossary.ts:90 type GlossaryTerm own=1 ext=0
harmos-frontend-v2/src/lib/glossary.ts:91 type GlossaryPlain own=1 ext=0
harmos-frontend-v2/src/lib/tutorial.svelte.ts:5 interface TourStep own=2 ext=0
harmos-frontend-v2/src/lib/live.svelte.ts:40 type ConnState own=4 ext=0
harmos-frontend-v2/src/lib/live.svelte.ts:45 type ConnPhase own=3 ext=0
harmos-frontend-v2/src/lib/live.svelte.ts:340 interface ConnSummary own=2 ext=0
harmos-frontend-v2/src/lib/copy.ts:257 type VerifyStep own=2 ext=0
harmos-frontend-v2/src/lib/copy.ts:258 type ProvenanceClaim own=1 ext=0
harmos-frontend-v2/src/lib/copy.ts:259 type InterpolationValues own=2 ext=0
```

Contradiction worth noting: harmos-frontend-v2/src/lib/ask.svelte.ts:196 docstring on `submitQuestion` says "Every screen calls this — no screen calls askApi.ask directly." `grep -rn submitQuestion src` returns only the definition and one own-file use; AskHome.svelte:40 imports `submitDraft` instead. Also stale backup files inside src/: BootSequence.svelte.bak-stage1/2/3, lib/api.ts.bak-paren, lib/ask.api.ts.bak_trustfix, routes/ask/AskHome.svelte.bak_trustfix.

### 1b. Python

Counts (candidates = 1,769): 35 have no reference anywhere else in the repo and none in their own file besides the definition; 719 are referenced only inside their own file (internal helpers or pydantic models; not listed); 159 are referenced only from tests (not from any other non-test .py); presenter: 0 fully dead, packages/crypto_core: 0 fully dead.

Fully unreferenced (reference count = 0 outside definition; also no hit in docs/markdown; spot-checked with repo-wide `grep -Iw` for attach_rate_class, require_role, build_verdict_response, stream_agent_reasoning, LocalEnclaveAdapter, retrieve_for_claims, biased_queries, planes_with_routes, install_metrics, artifact_descriptor, evidence_card_summary: each returns only its definition line):

```
DEAD harmos-backend/src/harmos/api/v1/ask.py:967 Asy attach_rate_class doc/other-refs=0 inall=False
DEAD harmos-backend/src/harmos/api/v1/auth.py:122 Cla APIKeyCreatedResponse doc/other-refs=0 inall=False
DEAD harmos-backend/src/harmos/api/v1/billing.py:59 Cla StripeWebhookEvent doc/other-refs=0 inall=False
DEAD harmos-backend/src/harmos/api/v1/citadel.py:98 Cla PUFEnrollmentResponse doc/other-refs=0 inall=False
DEAD harmos-backend/src/harmos/api/v1/citadel.py:238 Cla CitadelHealthResponseDTO doc/other-refs=0 inall=False
DEAD harmos-backend/src/harmos/api/v1/conclave.py:151 Cla PolicyUpdateRequest doc/other-refs=0 inall=False
DEAD harmos-backend/src/harmos/api/v1/conduit.py:131 Cla DHTRecordDTO doc/other-refs=0 inall=False
DEAD harmos-backend/src/harmos/api/v1/genesis.py:39 Cla WASMSectionType doc/other-refs=0 inall=False
DEAD harmos-backend/src/harmos/api/v1/oracle.py:108 Cla EpistemicManifoldHistoryDTO doc/other-refs=0 inall=False
DEAD harmos-backend/src/harmos/api/v1/sentinel.py:64 Cla TPMPCRLogEntry doc/other-refs=0 inall=False
DEAD harmos-backend/src/harmos/api/v1/verify.py:349 Cla ProofTooLargeError doc/other-refs=0 inall=False
DEAD harmos-backend/src/harmos/api/v1/verify.py:1961 Fun build_verdict_response doc/other-refs=0 inall=False
DEAD harmos-backend/src/harmos/core/llm.py:37 Cla ModelProviderType doc/other-refs=0 inall=False
DEAD harmos-backend/src/harmos/core/llm.py:45 Cla SovereignRole doc/other-refs=0 inall=False
DEAD harmos-backend/src/harmos/core/llm.py:507 Cla LocalEnclaveAdapter doc/other-refs=0 inall=False
DEAD harmos-backend/src/harmos/core/llm.py:953 Asy stream_agent_reasoning doc/other-refs=0 inall=False
DEAD harmos-backend/src/harmos/deps.py:102 Fun require_role doc/other-refs=0 inall=False
DEAD harmos-backend/src/harmos/lib/merkle.py:598 Cla SessionLike doc/other-refs=0 inall=False
DEAD harmos-backend/src/harmos/lib/planes.py:364 Fun planes_with_routes doc/other-refs=0 inall=False
DEAD harmos-backend/src/harmos/models/ask.py:994 Fun is_valid_risk doc/other-refs=0 inall=False
DEAD harmos-backend/src/harmos/models/ask.py:1007 Fun is_valid_channel doc/other-refs=0 inall=False
DEAD harmos-backend/src/harmos/provers/ezkl_engine.py:181 Fun install_metrics doc/other-refs=0 inall=False
DEAD harmos-backend/src/harmos/provers/ezkl_engine.py:509 Fun artifact_descriptor doc/other-refs=0 inall=False
DEAD harmos-backend/src/harmos/schemas/bazar.py:837 Cla ModerationFlagOut doc/other-refs=0 inall=False
DEAD harmos-backend/src/harmos/schemas/bazar.py:901 Cla ApiError doc/other-refs=0 inall=False
DEAD harmos-backend/src/harmos/schemas/bazar.py:1015 Cla TreasuryStreamIn doc/other-refs=0 inall=False
DEAD harmos-backend/src/harmos/schemas/bazar.py:1043 Cla FunnelStatsOut doc/other-refs=0 inall=False
DEAD harmos-backend/src/harmos/schemas/conclave.py:16 Cla FindingDetailDTO doc/other-refs=0 inall=False
DEAD harmos-backend/src/harmos/services/ask_evidence.py:628 Fun evidence_card_summary doc/other-refs=0 inall=False
DEAD harmos-backend/src/harmos/services/ask_evidence.py:666 Fun biased_queries doc/other-refs=0 inall=False
DEAD harmos-backend/src/harmos/services/ask_evidence.py:682 Asy retrieve_for_claims doc/other-refs=0 inall=False
DEAD harmos-backend/src/harmos/services/ask_verdict.py:107 Cla AskCacheError doc/other-refs=0 inall=False
DEAD harmos-backend/src/harmos/services/fee_engine.py:58 Cla SettlementStatus doc/other-refs=0 inall=False
DEAD harmos-backend/src/harmos/services/stamp_service.py:63 Cla SanctionsClearanceStatus doc/other-refs=0 inall=False
DEAD harmos-backend/src/harmos/services/synod_service.py:97 Cla AgentPersonaRole doc/other-refs=0 inall=False
```

Referenced only from tests (alive in the test suite, not in the running app or scripts):

```
TESTONLY harmos-backend/src/harmos/api/v1/ask.py:950 Fun ask_response_headers own=2 ext=3
TESTONLY harmos-backend/src/harmos/api/v1/ask.py:1001 Fun format_whatsapp_reply own=2 ext=6
TESTONLY harmos-backend/src/harmos/api/v1/auth.py:218 Cla TOTPHelper own=7 ext=4
TESTONLY harmos-backend/src/harmos/api/v1/verify.py:284 Cla VerifyRouterError own=19 ext=1
TESTONLY harmos-backend/src/harmos/api/v1/verify.py:323 Cla MissingConfigurationError own=5 ext=1
TESTONLY harmos-backend/src/harmos/api/v1/verify.py:335 Cla InvalidBatchIdError own=2 ext=3
TESTONLY harmos-backend/src/harmos/api/v1/verify.py:342 Cla InvalidDigestError own=5 ext=2
TESTONLY harmos-backend/src/harmos/api/v1/verify.py:356 Cla ArtifactNotFoundError own=5 ext=2
TESTONLY harmos-backend/src/harmos/api/v1/verify.py:636 Fun proof_rate_limit own=4 ext=2
TESTONLY harmos-backend/src/harmos/api/v1/verify.py:645 Fun artifact_rate_limit own=4 ext=1
TESTONLY harmos-backend/src/harmos/api/v1/verify.py:787 Fun is_valid_digest own=12 ext=2
TESTONLY harmos-backend/src/harmos/api/v1/verify.py:800 Fun validate_digest own=3 ext=3
TESTONLY harmos-backend/src/harmos/api/v1/verify.py:816 Fun is_valid_batch_id own=11 ext=1
TESTONLY harmos-backend/src/harmos/api/v1/verify.py:829 Fun validate_batch_id own=3 ext=2
TESTONLY harmos-backend/src/harmos/api/v1/verify.py:980 Cla ArtifactRegistry own=13 ext=28
TESTONLY harmos-backend/src/harmos/api/v1/verify.py:1192 Cla ProofSubmission own=13 ext=7
TESTONLY harmos-backend/src/harmos/api/v1/verify.py:1345 Cla EngineOutcome own=28 ext=1
TESTONLY harmos-backend/src/harmos/api/v1/verify.py:1479 Fun disposition_for own=6 ext=7
TESTONLY harmos-backend/src/harmos/api/v1/verify.py:1527 Cla VerdictCache own=12 ext=6
TESTONLY harmos-backend/src/harmos/api/v1/verify.py:1603 Cla TempProofWriter own=10 ext=6
TESTONLY harmos-backend/src/harmos/api/v1/verify.py:1797 Cla VerificationService own=8 ext=8
TESTONLY harmos-backend/src/harmos/api/v1/verify.py:2129 Fun describe_router own=4 ext=1
TESTONLY harmos-backend/src/harmos/api/v1/verify.py:2841 Fun run_known_answer_self_tests own=5 ext=5
TESTONLY harmos-backend/src/harmos/api/v1/verify.py:2869 Fun selftest_entrypoint own=2 ext=1
TESTONLY harmos-backend/src/harmos/lib/anchors_ots.py:99 Cla MalformedProof own=8 ext=2
TESTONLY harmos-backend/src/harmos/lib/epoch.py:83 Cla DigestFormatError own=8 ext=4
TESTONLY harmos-backend/src/harmos/lib/epoch.py:87 Cla DigestLengthError own=6 ext=7
TESTONLY harmos-backend/src/harmos/lib/epoch.py:91 Cla DigestHexError own=3 ext=6
TESTONLY harmos-backend/src/harmos/lib/epoch.py:95 Cla DigestTypeError own=7 ext=7
TESTONLY harmos-backend/src/harmos/lib/epoch.py:99 Cla DuplicateDigestError own=5 ext=4
TESTONLY harmos-backend/src/harmos/lib/epoch.py:103 Cla InclusionPathError own=6 ext=4
TESTONLY harmos-backend/src/harmos/lib/epoch.py:107 Cla LeafCountError own=13 ext=5
TESTONLY harmos-backend/src/harmos/lib/epoch.py:111 Cla DigestNotInEpochError own=4 ext=3
TESTONLY harmos-backend/src/harmos/lib/epoch.py:115 Cla ConsistencyRangeError own=6 ext=3
TESTONLY harmos-backend/src/harmos/lib/epoch.py:157 Fun normalize_digests own=4 ext=9
TESTONLY harmos-backend/src/harmos/lib/epoch.py:303 Fun epoch_root_bytes own=3 ext=3
TESTONLY harmos-backend/src/harmos/lib/epoch.py:350 Fun root_from_path own=3 ext=14
TESTONLY harmos-backend/src/harmos/lib/epoch.py:395 Fun verify_inclusion own=4 ext=21
TESTONLY harmos-backend/src/harmos/lib/epoch.py:465 Fun root_at_size own=2 ext=14
TESTONLY harmos-backend/src/harmos/lib/epoch.py:509 Fun verify_consistency own=2 ext=9
TESTONLY harmos-backend/src/harmos/lib/epoch.py:569 Fun checkpoint_leaf own=2 ext=10
TESTONLY harmos-backend/src/harmos/lib/merkle.py:458 Cla RotationError own=6 ext=4
TESTONLY harmos-backend/src/harmos/lib/merkle.py:837 Fun normalise_leaf own=12 ext=1
TESTONLY harmos-backend/src/harmos/lib/planes.py:359 Fun plane_count own=3 ext=2
TESTONLY harmos-backend/src/harmos/models/ask.py:988 Fun is_valid_domain own=1 ext=2
TESTONLY harmos-backend/src/harmos/models/ask.py:998 Fun is_valid_verdict_state own=1 ext=2
TESTONLY harmos-backend/src/harmos/services/ask_evidence.py:224 Fun tier_for_url own=2 ext=17
TESTONLY harmos-backend/src/harmos/services/ask_evidence.py:249 Fun authority_for own=2 ext=8
TESTONLY harmos-backend/src/harmos/services/ask_evidence.py:278 Fun freshness_for own=2 ext=9
TESTONLY harmos-backend/src/harmos/services/ask_evidence.py:324 Fun stance_for own=2 ext=6
TESTONLY harmos-backend/src/harmos/services/ask_evidence.py:614 Fun trim_snippet own=1 ext=3
TESTONLY harmos-backend/src/harmos/services/ask_evidence.py:753 Fun diff_bundles own=2 ext=6
TESTONLY harmos-backend/src/harmos/services/ask_evidence.py:889 Fun normalize_publisher own=1 ext=3
TESTONLY harmos-backend/src/harmos/services/ask_evidence.py:953 Fun bundle_from_rows own=1 ext=3
TESTONLY harmos-backend/src/harmos/services/ask_pipeline.py:556 Fun decompose_claims own=5 ext=8
TESTONLY harmos-backend/src/harmos/services/ask_pipeline.py:618 Fun bind_claims_to_evidence own=5 ext=3
TESTONLY harmos-backend/src/harmos/services/ask_pipeline.py:1696 Cla AskReceiptService own=3 ext=1
TESTONLY harmos-backend/src/harmos/services/ask_repair.py:55 Cla RepairError own=7 ext=6
TESTONLY harmos-backend/src/harmos/services/ask_repair.py:144 Fun should_repair own=3 ext=9
TESTONLY harmos-backend/src/harmos/services/ask_repair.py:161 Fun find_overclaims own=5 ext=3
TESTONLY harmos-backend/src/harmos/services/ask_repair.py:172 Fun build_issue_line own=3 ext=1
TESTONLY harmos-backend/src/harmos/services/ask_repair.py:231 Fun template_repair own=3 ext=9
TESTONLY harmos-backend/src/harmos/services/ask_repair.py:397 Fun parse_model_repair own=3 ext=11
TESTONLY harmos-backend/src/harmos/services/ask_repair.py:652 Fun scan_answer_code_risks own=2 ext=6
TESTONLY harmos-backend/src/harmos/services/ask_repair.py:813 Fun simplify_repair_text own=5 ext=2
TESTONLY harmos-backend/src/harmos/services/ask_repair.py:886 Fun interpret_repair_feedback own=2 ext=3
TESTONLY harmos-backend/src/harmos/services/ask_verdict.py:858 Fun normalize_question own=2 ext=10
TESTONLY harmos-backend/src/harmos/services/ask_verdict.py:1007 Fun risk_rank own=1 ext=5
TESTONLY harmos-backend/src/harmos/services/ask_verdict.py:1013 Fun grade_rank own=1 ext=3
TESTONLY harmos-backend/src/harmos/services/ask_verdict.py:1018 Fun cap_verdict own=1 ext=3
TESTONLY harmos-backend/src/harmos/services/ask_verdict.py:1029 Fun is_actionable own=1 ext=3
TESTONLY harmos-backend/src/harmos/services/chronicle_service.py:342 Cla DAGCycleDetectedError own=6 ext=2
TESTONLY harmos-backend/src/harmos/services/chronicle_service.py:497 Cla ZKProofSystem own=6 ext=1
TESTONLY harmos-backend/src/harmos/services/chronicle_service.py:1008 Cla ChronicleCryptoEngine own=22 ext=1
TESTONLY harmos-backend/src/harmos/services/chronicle_service.py:1237 Cla BN254ScalarField own=30 ext=1
TESTONLY harmos-backend/src/harmos/services/chronicle_service.py:1312 Cla PoseidonSpongeEmulation own=7 ext=1
TESTONLY harmos-backend/src/harmos/services/chronicle_service.py:1917 Cla AuditChannelEngine own=6 ext=4
TESTONLY harmos-backend/src/harmos/services/chronicle_service.py:2102 Cla MerkleDAGEngine own=4 ext=3
TESTONLY harmos-backend/src/harmos/services/chronicle_service.py:2705 Cla EVMAnchorSerializer own=4 ext=1
TESTONLY harmos-backend/src/harmos/services/chronicle_service.py:2975 Cla CrossChainAnchorEngine own=4 ext=3
TESTONLY harmos-backend/src/harmos/services/chronicle_service.py:3111 Cla ModelRegistry own=4 ext=1
TESTONLY harmos-backend/src/harmos/services/chronicle_service.py:3343 Cla ZKMLVerificationEngine own=4 ext=2
TESTONLY harmos-backend/src/harmos/services/chronicle_service.py:3530 Cla EpochCheckpointer own=7 ext=3
TESTONLY harmos-backend/src/harmos/services/chronicle_service.py:3792 Cla ChroniclePipeline own=3 ext=2
TESTONLY harmos-backend/src/harmos/services/citadel_service.py:94 Cla CitadelError own=15 ext=7
TESTONLY harmos-backend/src/harmos/services/citadel_service.py:109 Cla TPMUnavailableError own=2 ext=2
TESTONLY harmos-backend/src/harmos/services/citadel_service.py:117 Cla PUFUnavailableError own=6 ext=8
TESTONLY harmos-backend/src/harmos/services/citadel_service.py:121 Cla EntropyExhaustedError own=4 ext=4
TESTONLY harmos-backend/src/harmos/services/citadel_service.py:125 Cla AttestationError own=6 ext=7
TESTONLY harmos-backend/src/harmos/services/citadel_service.py:129 Cla QuoteVerificationError own=6 ext=5
TESTONLY harmos-backend/src/harmos/services/citadel_service.py:133 Cla SealedStorageError own=5 ext=6
TESTONLY harmos-backend/src/harmos/services/citadel_service.py:145 Cla KeyEpochError own=3 ext=2
TESTONLY harmos-backend/src/harmos/services/citadel_service.py:153 Cla MLKEMUnavailableError own=4 ext=12
TESTONLY harmos-backend/src/harmos/services/citadel_service.py:157 Cla KeyMaterialError own=11 ext=10
TESTONLY harmos-backend/src/harmos/services/citadel_service.py:783 Fun detect_tee_platform own=5 ext=6
TESTONLY harmos-backend/src/harmos/services/citadel_service.py:1098 Cla HashDRBG own=2 ext=15
TESTONLY harmos-backend/src/harmos/services/citadel_service.py:1429 Cla TEEAttestationEngine own=5 ext=4
TESTONLY harmos-backend/src/harmos/services/conclave_service.py:501 Cla RiskSeverity own=37 ext=2
TESTONLY harmos-backend/src/harmos/services/conclave_service.py:1508 Cla WorkerAgent own=5 ext=2
TESTONLY harmos-backend/src/harmos/services/conclave_service.py:1719 Cla RedTeamAgent own=5 ext=2
TESTONLY harmos-backend/src/harmos/services/conclave_service.py:2217 Cla RealityCheckerAgent own=5 ext=2
TESTONLY harmos-backend/src/harmos/services/conclave_service.py:2511 Cla ArbiterAgent own=6 ext=2
TESTONLY harmos-backend/src/harmos/services/conclave_service.py:2676 Cla ConclavePipeline own=4 ext=2
TESTONLY harmos-backend/src/harmos/services/conclave_service.py:3205 Cla ConclaveBenchmark own=3 ext=1
TESTONLY harmos-backend/src/harmos/services/conduit_service.py:103 Cla BFTPhase own=13 ext=4
TESTONLY harmos-backend/src/harmos/services/conduit_service.py:502 Cla ReplayWindow own=5 ext=2
TESTONLY harmos-backend/src/harmos/services/conduit_service.py:541 Cla P2PWireProtocol own=3 ext=5
TESTONLY harmos-backend/src/harmos/services/conduit_service.py:621 Cla NoiseKEMSessionManager own=3 ext=5
TESTONLY harmos-backend/src/harmos/services/conduit_service.py:810 Cla KBucket own=4 ext=2
TESTONLY harmos-backend/src/harmos/services/conduit_service.py:886 Cla KademliaRoutingTable own=3 ext=2
TESTONLY harmos-backend/src/harmos/services/conduit_service.py:963 Cla KademliaDHTEngine own=3 ext=2
TESTONLY harmos-backend/src/harmos/services/conduit_service.py:1126 Cla PBFTFederationEngine own=3 ext=3
TESTONLY harmos-backend/src/harmos/services/conduit_service.py:1434 Cla ORSet own=4 ext=3
TESTONLY harmos-backend/src/harmos/services/conduit_service.py:1570 Cla CRDTDeltaResolver own=3 ext=1
TESTONLY harmos-backend/src/harmos/services/conduit_service.py:1724 Cla ZeroTrustIngressSanitizer own=3 ext=3
TESTONLY harmos-backend/src/harmos/services/conduit_service.py:1919 Cla ConduitPipeline own=4 ext=1
TESTONLY harmos-backend/src/harmos/services/oracle_service.py:75 Cla CalibrationStatus own=6 ext=2
TESTONLY harmos-backend/src/harmos/services/oracle_service.py:366 Cla SemanticKnowledgeGraph own=4 ext=3
TESTONLY harmos-backend/src/harmos/services/oracle_service.py:593 Cla HybridRAGCorpusIndex own=4 ext=2
TESTONLY harmos-backend/src/harmos/services/oracle_service.py:782 Cla EpistemicCalibrationEngine own=4 ext=3
TESTONLY harmos-backend/src/harmos/services/oracle_service.py:1052 Cla RollingCUSUMDetector own=3 ext=1
TESTONLY harmos-backend/src/harmos/services/oracle_service.py:1292 Cla DynamicRiskRouter own=3 ext=3
TESTONLY harmos-backend/src/harmos/services/oracle_service.py:1510 Cla DeepReasoningEngine own=3 ext=1
TESTONLY harmos-backend/src/harmos/services/sentinel_service.py:235 Cla SentinelError own=13 ext=4
TESTONLY harmos-backend/src/harmos/services/sentinel_service.py:251 Cla BreakerOpenError own=9 ext=2
TESTONLY harmos-backend/src/harmos/services/sentinel_service.py:263 Cla WatchdogTimeoutError own=5 ext=2
TESTONLY harmos-backend/src/harmos/services/sentinel_service.py:267 Cla PulseVerificationError own=3 ext=2
TESTONLY harmos-backend/src/harmos/services/sentinel_service.py:271 Cla SlashKernelError own=10 ext=4
TESTONLY harmos-backend/src/harmos/services/sentinel_service.py:316 Cla AgentQuarantineStatus own=18 ext=14
TESTONLY harmos-backend/src/harmos/services/sentinel_service.py:334 Cla ContainmentAction own=22 ext=7
TESTONLY harmos-backend/src/harmos/services/sentinel_service.py:345 Cla BreakerState own=23 ext=26
TESTONLY harmos-backend/src/harmos/services/sentinel_service.py:494 Fun defcon_numeric own=8 ext=4
TESTONLY harmos-backend/src/harmos/services/sentinel_service.py:1070 Cla EnclaveMemoryWatchdog own=6 ext=12
TESTONLY harmos-backend/src/harmos/services/sentinel_service.py:1405 Cla CircuitBreaker own=8 ext=23
TESTONLY harmos-backend/src/harmos/services/sentinel_service.py:1858 Cla ContainmentController own=8 ext=11
TESTONLY harmos-backend/src/harmos/services/sentinel_service.py:2154 Cla PulseMonitor own=7 ext=17
TESTONLY harmos-backend/src/harmos/services/sentinel_service.py:2372 Cla DeadMansSwitchEngine own=5 ext=3
TESTONLY harmos-backend/src/harmos/services/sentinel_service.py:2480 Cla ByzantineQuarantineManager own=5 ext=16
TESTONLY harmos-backend/src/harmos/services/sentinel_service.py:2714 Cla SlashKernel own=6 ext=22
TESTONLY harmos-backend/src/harmos/services/stamp_service.py:367 Cla HardwarePUFTagEngine own=2 ext=3
TESTONLY harmos-backend/src/harmos/services/stamp_service.py:568 Cla DigitalTwinRegistry own=2 ext=3
TESTONLY harmos-backend/src/harmos/services/stamp_service.py:795 Cla MultisigEscrowManager own=2 ext=4
TESTONLY harmos-backend/src/harmos/services/stamp_service.py:1020 Cla MirrorStatementHonestyEngine own=2 ext=3
TESTONLY harmos-backend/src/harmos/services/stamp_service.py:1201 Cla SovereignFXOracle own=3 ext=3
TESTONLY harmos-backend/src/harmos/services/stamp_service.py:1271 Cla InstitutionalRateLockEngine own=2 ext=2
TESTONLY harmos-backend/src/harmos/services/stamp_service.py:1322 Cla CrossBorderComplianceEngine own=2 ext=2
TESTONLY harmos-backend/src/harmos/services/synod_service.py:58 Cla SynodVerdict own=7 ext=1
TESTONLY harmos-backend/src/harmos/services/synod_service.py:66 Cla DebatePhase own=3 ext=1
TESTONLY harmos-backend/src/harmos/services/synod_service.py:76 Cla ConstitutionalSeverity own=12 ext=1
TESTONLY harmos-backend/src/harmos/services/synod_service.py:85 Cla InvariantCategory own=10 ext=1
TESTONLY harmos-backend/src/harmos/services/synod_service.py:405 Cla HarmosEngineerAgent own=5 ext=4
TESTONLY harmos-backend/src/harmos/services/synod_service.py:725 Cla NoorixIntelligenceAgent own=5 ext=3
TESTONLY harmos-backend/src/harmos/services/synod_service.py:997 Cla AegisWatcherAgent own=5 ext=2
TESTONLY harmos-backend/src/harmos/services/synod_service.py:1251 Cla SynodChamberDebateEngine own=3 ext=1
TESTONLY harmos-backend/src/harmos/services/synod_service.py:1749 Cla SynodPipeline own=2 ext=2
TESTONLY harmos-backend/src/harmos/services/zk_router.py:14 Cla ZkEngineUnavailable own=4 ext=4
TESTONLY harmos-backend/src/harmos/services/zk_router.py:50 Fun select_engine own=2 ext=4
TESTONLY harmos-backend/src/harmos/services/zk_router.py:62 Fun engine_module own=1 ext=3
TESTONLY harmos-presenter/eval/run_eval.py:206 Fun print_report own=3 ext=2
```

Modules in harmos-backend/src/harmos that no other src module imports (AST import graph; imported only by scripts/tests):
- harmos/lib/epoch.py, harmos/lib/anchors_ots.py (scripts/anchor_epoch.py and tests/test_epoch_anchor.py)
- harmos/lib/planes.py (tests/test_epoch_anchor.py only)
- harmos/services/zk_router.py (tests/test_zk_router.py only; `grep -rn zk_router src` has no importer)

Presenter module reachability (import graph): harmos-presenter/voice/asr.py, voice/vad.py, voice/session.py have zero importers. voice/tts.py is imported by api/app.py:52 only for `DISCLOSURE_LINE`. corpus/ingest/load_pakistan_feed.py has no importer (it is reachable only by command line, suspected).

## 2. Config keys / settings fields defined but never read

### 2a. harmos-backend/src/harmos/config.py `Settings` (52 fields)

Method: attribute/word token references to the field name (and its lower-case form) in any other .py, then `grep -E "settings\.FIELD|getattr(settings,'FIELD')|environ.*FIELD"` for the ambiguous names, then a repo-wide `grep -w` in yml/md/Dockerfile/.tf/.sh. pydantic `env_prefix` is not set (config.py:18-23), so the env var name equals the field name case-insensitively.

Never read by any code (15 fields, config.py line in parentheses):
- WORKERS (:34), LOG_LEVEL (:29)
- REDIS_URL (:48), REDIS_PREFIX (:49) — `redis>=5.1.0` is in pyproject.toml:24 and docker-compose.yml:48 sets REDIS_URL, but `grep -rIn "import redis|from redis|aioredis"` over src/scripts returns nothing
- RATE_LIMIT_DEFAULT (:59), RATE_LIMIT_EVALUATE (:60), RATE_LIMIT_SYNOD (:61) — slowapi is wired in main.py:19-27,104-107 via `harmos.middleware.limiter`, but none of these three strings is read anywhere
- OFFLINE_QUEUE_MAX_AGE_H (:93), OFFLINE_RETRY_BACKOFF_S (:94)
- FEE_ENGINE_ENABLED (:98)
- CHANNEL_OPENING_FEE_USD (:101), TWIN_REGISTRATION_FEE_USD (:102), ESCROW_CONTRACT_FEE_USD (:103), CROSS_BORDER_FEE_USD (:104), PASSPORT_ISSUANCE_FEE_USD (:105)

Read by exactly one module and otherwise inert: ADMIN_PASSWORD_HASH (auth.py:269), DB_POOL_SIZE/DB_MAX_OVERFLOW/DB_ECHO (database.py only), JWT_ALGORITHM/JWT_REFRESH_EXPIRE_DAYS/API_KEY_PREFIX (core/security.py only), CORS_ORIGINS (main.py), CREDIT_COSTS (billing.py), PLATFORM_SLASHING_PCT/EXCHANGE_COMMISSION_BPS (fee_engine.py), PROXY_* (proxy_service.py), HARMOS_INFERENCE_* (ask_pipeline.py). These are read; listed only so the reader knows the single-consumer set.

Backend feature flags outside Settings: bazar_flags.py is a moderation-flag service, not a feature-flag table. Env-read toggles are BAZAR_SENTINEL_HERALD (bazar_flags.py:484), BAZAR_SYNOD_ENABLED (bazar_synod.py:152), BAZAR_OTP_MODE and BAZAR_UPLOAD_MODE (bazar_integrations.py:493-494). All read.

### 2b. harmos-presenter/config/settings.py `Settings` (18 fields + `tts_api_key` property)

Read by application code through `settings.<field>`: gateway_base_url, chat_model, intent_model, embed_model, rerank_model (harmos-presenter/__main__.py:81-97), host, port (__main__.py:105-108). `grep -rhoE "\b(settings|cfg|s)\.[a-z_]+"` over the presenter returns only those seven attributes plus `settings.load`.

Never read through `settings.<field>` (11 fields): asr_model (:58), tts_base_url (:59), tts_model (:60), tts_key_env (:61), voice_clone_consent (:62), voice_clip_path (:63), corpus_dir (:64), dossiers_dir (:65), ledger_path (:66), default_language (:69), supported_languages (:70), plus the `tts_api_key` property (:~72). Hits for these names elsewhere are function parameter names or docstrings (voice/asr.py:116,131,140; voice/tts.py:15,28,169,186-188; corpus/refresh.py:27) — the voice modules receive them as arguments, and nothing calls those modules with settings values. They are validated at load (fail-closed) but never consumed. corpus_dir/dossiers_dir/ledger_path are enforced to exist yet `cmd_serve` takes `--store` on the command line instead (__main__.py:79). `HARMOS_PRESENTER_ALLOW_REMOTE` is read inside settings.py only.

### 2c. Frontend env

`import.meta.env.*`: only `VITE_API_URL` (api.ts:89, ask.api.ts:79, live.svelte.ts:194,258,259,396). vite-env.d.ts declares no custom ImportMetaEnv keys. No other VITE_* read or declared. No feature-flag object exists in src/.

## 3. Environment variable names: read in code vs declared

Sources scanned for *reads*: `os.environ.get/[]/setdefault/pop`, `os.getenv`, `"X" in os.environ`, `environ.get` (backend src/scripts/migrations/tests, presenter, packages, run_gateway.py, sdk-python), helper wrappers taking a name (bazar_synod._env*, bazar_engine, bazar_integrations), constants named *_ENV/SLOT_*, pydantic BaseSettings fields (backend config.py, no prefix), pydantic `env_prefix="HARMOS_VERIFY_"` (verify.py:427, 11 fields), presenter slot reader `_read()` with prefix `HARMOS_PRESENTER_` (19 slots), `process.env`/`import.meta.env` (frontend). 129 distinct names.

Sources scanned for *declarations*: root .env.example (names only; harmos-backend/.env was NOT opened), harmos-backend/docker-compose.yml, harmos-backend/Dockerfile, harmos-infra/ (helm values.yaml, ci-pipeline.yml, terraform, k6). Docs (.md) were checked separately (`in_md_docs`).

### 3a. Declared but never read by code (names only)

| name | declared in | note |
|---|---|---|
| HARMOS_ENV | .env.example, docker-compose.yml:43, helm values.yaml:51 | Settings field is `ENV` (config.py:26), no env_prefix, so `HARMOS_ENV` is ignored (`extra="ignore"`). Suspected consequence: in compose the backend runs with the code default ENV=development, not production (unless a .env that was not opened sets ENV). |
| HARMOS_LOG_LEVEL | .env.example, helm values.yaml:52 | Settings field `LOG_LEVEL` is itself never read. Doubly dead. |
| HARMOS_HOST, HARMOS_PORT | .env.example, docker-compose.yml:44-45 | Read only by run_gateway.py:24-25 (the dev launcher). Backend Dockerfile CMD hardcodes `--host 0.0.0.0 --port 8002` (Dockerfile:36). Compose values are not consumed by the container. |
| OPENAI_API_BASE | .env.example | no code reads it (Settings has no such field). |
| CHANGE_ME | .env.example | placeholder token, not a variable. |
| POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB | docker-compose.yml:9-11, ci-pipeline.yml | consumed by the postgres image, not by Harmos code (expected). |
| UV_COMPILE_BYTECODE, UV_LINK_MODE | Dockerfile | consumed by uv (expected). |
| BASE_URL | harmos-infra/k6/load-test.js | k6 script variable (expected). |

### 3b. Read by code but not declared in .env.example / compose / helm / infra (names only, 116 of 129)

Grouped. `*` = no mention in any .md doc either.

- HARMOS_PQC_PRIVATE_KEY (34 non-test read sites; the signer seed; documented in 5 md files; absent from .env.example)
- HARMOS_VERIFY_* (11 slots, no defaults, verify.py:56-66 raise at import when missing): ARTIFACT_ROOT*, CACHE_MAX_ENTRIES*, CACHE_TTL_SECONDS*, MAX_ARTIFACT_BYTES, MAX_PROOF_BYTES, RATE_LIMIT_ARTIFACT*, RATE_LIMIT_PROOF*, TEMP_DIR*, TEMP_WRITE_ATTEMPTS*, TEMP_WRITE_BACKOFF_SECONDS*, TEMP_WRITE_BACKOFF_MAX_SECONDS*. The backend container (compose, Dockerfile) sets none of them; conftest.py:6-8,36-43 documents that verify.py raises MissingConfigurationError at import without them, so the compose backend service is suspected to fail at start.
- HARMOS_PRESENTER_* (19 slots, all required, fail-closed): none declared in any example/compose file; only README/VOICE docs mention a few.
- HARMOS_OTS_CALENDAR_ALICE*, HARMOS_OTS_CALENDAR_BOB*, HARMOS_OTS_CALENDARS*, HARMOS_OTS_BITCOIN_RPC_URL*, _USER*, _PASSWORD* (lib/anchors_ots.py:68-73)
- HARMOS_INFERENCE_BASE*, HARMOS_INFERENCE_KEY*, HARMOS_INFERENCE_MODEL* (config.py:70-72)
- HARMOS_AGENT_MODEL, HARMOS_AGENT_OLLAMA, HARMOS_AGENT_EMBED, HARMOS_AGENT_INDEX, HARMOS_AGENT_SYSTEM*, HARMOS_AGENT_MAX_PROMPT_CHARS* (api/v1/agent.py:45-104, scripts/agent_ingest.py:21-23)
- HARMOS_DB_URL* (migrations/env.py:18), HARMOS_DB_PATH (scripts/replicate_log.py:89), HARMOS_ALLOW_BAZAR_TEARDOWN (migrations/versions/0002_bazar_baseline.py:918), HARMOS_SIGNER_SEED*, HARMOS_PUF_SEED* (packages/crypto_core), NOORIX_MODEL* (bazar_realm.py:744), OLLAMA_BASE* (bazar_synod.py:157)
- BAZAR_*: ENGINE_INTERVAL_S*, ENGINE_JITTER_S*, ENGINE_MAX_BACKOFF_S*, OTP_MODE*, UPLOAD_MODE*, DEV_UPLOAD_BASE*, SENTINEL_HERALD*, SYNOD_ENABLED*, SYNOD_KEEP_ALIVE*, SYNOD_MAX_TOKENS*, SYNOD_MODEL*, SYNOD_QUORUM*, SYNOD_WARDS*, SYNOD_WARD_TIMEOUT_S*
- WHATSAPP_TOKEN, WHATSAPP_PHONE_ID, WHATSAPP_OTP_TEMPLATE*, WHATSAPP_NOTICE_TEMPLATE*, WHATSAPP_TEMPLATE_LANG*, R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_BUCKET, R2_PUBLIC_BASE
- VITE_API_URL (frontend; documented in 3 md files)
- Settings fields not in .env.example: ENV*, DEBUG*, HOST*, PORT*, LOG_LEVEL, WORKERS*, DB_POOL_SIZE*, DB_MAX_OVERFLOW*, DB_ECHO*, ADMIN_PASSWORD_HASH*, API_KEY_PREFIX, CORS_ORIGINS*, ALLOW_PLAN_SELF_SELECT, ANTHROPIC_DEFAULT_MODEL*, ANTHROPIC_HAIKU_MODEL*, OPENAI_DEFAULT_MODEL*, PROXY_KEY_PREFIX*, PROXY_LOCAL_URL*, PROXY_LOCAL_MODEL*, PROXY_RATE_PER_MIN*, PROXY_MAX_TOKENS_CAP*, PROXY_UPSTREAM_TIMEOUT*, RATE_LIMIT_DEFAULT*, RATE_LIMIT_EVALUATE*, RATE_LIMIT_SYNOD*, OFFLINE_QUEUE_MAX_AGE_H*, OFFLINE_RETRY_BACKOFF_S*, FEE_ENGINE_ENABLED*, PLATFORM_SLASHING_PCT*, EXCHANGE_COMMISSION_BPS*, and the five *_FEE_USD*, PLANS*, CREDIT_COSTS. (Most have code defaults; this is "undeclared", not "broken".)
- Declared in .env.example and read by the backend: ANTHROPIC_API_KEY, OPENAI_API_KEY, DATABASE_URL, DATABASE_URL_SYNC, REDIS_URL (field read: no, see 2a), SECRET_KEY, JWT_*, USE_SQLITE.

Caveat: HARMOS_ENV is the only declared name whose meaning silently differs from the code (the code reads ENV).

## 4. CSS custom properties used with var(--x) but never defined

Method: all var(--x) uses vs all definitions (`--x:` in .css/.svelte/.ts/.html, `style:--x`, `setProperty('--x'`, `@property --x`) across harmos-frontend-v2/src, index.html, public/. 196 distinct used, 263 distinct defined, 5 used-never-defined. All 5 have a fallback; none is a broken (fallback-less) reference.

| property | use sites | fallback |
|---|---|---|
| --card-accent-rgb | src/components/ModuleGrid.svelte:71,72,79 | yes: `122,160,210`. ModuleGrid.svelte is itself unimported (section 1). |
| --edge-c | src/styles/sovereign-tier.css:77,83,89,95 | yes: `var(--proof-glow)` |
| --reveal-delay | src/app.css:1086 (two uses on the same line) | yes: `0ms` |
| --ring-color | src/app.css:916 | yes: `var(--intel)` |
| --triad-delay | src/app.css:1238 | yes: `0s` |

None of the five is set by any `style=`, `style:`, `setProperty`, or JS template (I grepped `setProperty(` for non-literal names and `style=".*--{`; the only runtime-assembled names are `var(--{token})` at EvidenceDrawer.svelte:434, PublicReceipt.svelte:277, and the five tokens (alert, amber, ink-faint, intel, proof) from ask.svelte.ts all resolve to defined properties).

`--g-color`: exists and is defined. Defined by inline style at src/components/GateLock.svelte:298 (`style="--g-color:{g.color};--g-glow:{g.glow}"`), used at GateLock.svelte:462,463,465. Not undefined. If someone reported it as undefined, the likely cause is a static grep of `--g-color:` in CSS files, which misses the inline-style definition.

## 5. Backend specifics

### 5a. pgvector

- `grep -rIil "pgvector|pg_vector|pg-vector"` over the whole repo (excluding node_modules, .venv, backups, .git, .git.pre-baseline, __pycache__): zero files. There is no mention of pgvector in any compose file, Dockerfile, helm chart, terraform, pyproject, code, or doc.
- Images declared in the repo: harmos-backend/docker-compose.yml:5 `postgres:16-alpine`, :23 `redis:7-alpine`; harmos-infra/ci-pipeline.yml:13 `postgres:16-alpine`; Dockerfile `python:3.12-slim`. None includes the vector extension.
- Code: `grep` for `pgvector|ivfflat|hnsw|CREATE EXTENSION|vector(` in .py/.sql returns no database vector usage. `import asyncpg|psycopg` appears nowhere in src/scripts (asyncpg is declared in pyproject.toml:21 but not imported by name). src/harmos/database.py builds either a sqlite/aiosqlite engine (USE_SQLITE) or `DATABASE_URL`/`DATABASE_URL_SYNC` via SQLAlchemy. A SQLite file harmos.db with -wal/-shm sidecars exists at the repo root, which suggests (suspected, .env not opened) the live backend runs in SQLite mode.
- The pgvector container on this machine is `ourchemistry_postgres`, image `pgvector/pgvector:pg16`, Up, publishing 0.0.0.0:5432->5432. It belongs to a different project (ourchemistry-enterprise; HARMOS_MASTER_LEDGER_v1.6.md:2694 and docs/collab/HANDOFF.md:767 list it as another project's container). The Harmos config default `DATABASE_URL` points at localhost:5432 (config.py:37-38), so if a Harmos process were started without USE_SQLITE it would reach that other project's Postgres on the same port; no Harmos code uses the vector type or operators.

### 5b. VectorMath

harmos-backend/src/harmos/services/oracle_service.py:271. `DIMENSION = 128` (line 274); `text_to_embedding(text, dimension=128)` (line ~333). Not semantic embeddings: it is deterministic feature hashing. Docstring: "Deterministic multi-head feature hashing projecting natural text into a calibrated high-dimensional continuous semantic space." Three heads: SHA-256 unigram token hashing into a bucket with sign and log1p(len) weight; MD5 character tri-gram hashing (weight 0.45); SHA-256 bigram hashing (weight 0.75); then L2-normalised. No model, no learned weights, no pretrained vocabulary; texts with different words that mean the same thing share no signal. Storage: in-memory only. `SemanticKnowledgeGraph.nodes`/`adjacency` (line ~364) and `self.doc_vectors: Dict[str, List[float]] = {}` (line 607) are plain Python dicts; nothing is persisted to the database (no embedding column in models/ or migrations/). Used by api/v1/oracle.py:893-898,1049,1068-1070 (chunk ranking, cosine similarity, norm endpoints). A real embedding path exists only in the presenter (corpus/embed.py via the gateway `embed_model`, stored by corpus/store.py as blobs) and in the agent RAG scripts (HANDOFF.md:150 mentions noorix-embed 1024 dims).

### 5c. ask_verdict.py:747

Quoted (services/ask_verdict.py:743-755):

    def consensus_from_answers(answers: Sequence[str]) -> Tuple[str, Dict[str, Any]]:
        """Cheap L1 consensus: token-overlap agreement across model answers.

        This is deliberately humble — Jaccard overlap on content words, not
        embeddings, not a judge model. L2 (council lite) replaces this with
        the real Synod; ...

What the code does: tokenises each answer to `[a-z0-9]{4,}` words, computes pairwise Jaccard overlap, averages it, returns "agree" if mean >= 0.55, "conflict" if <= 0.22, else "partial" (ask_verdict.py:~770-790). Fewer than two answers returns `("", {})`.

What actually runs: the only production call site, ask_pipeline.py:2148, passes a single-element list: `consensus_from_answers([generated.text])`. With one answer the function returns `""` immediately, so `model_consensus` handed to `synthesize_verdict` (Gate 7, ask_verdict.py:~705 and the green path line ~723 "Independent models agree with this answer.") is always empty. Gate 7 ("conflict") and the "agree" reason are unreachable from the live pipeline. They are exercised only by tests (tests/ask/test_ask_plane.py:353-358, tests/redteam/test_redteam_ask.py:915-922).

### 5d. Containers

`docker ps -a` (podman reports none): 12 containers, 11 running. Matching pgvector/postgres/harmos/qdrant/vector: `ourchemistry_postgres` (pgvector/pgvector:pg16, Up, healthy) and `qdrant` (qdrant/qdrant:latest, status Created, never started). No container belonging to Harmos. `docker images` shows pgvector/pgvector:pg16 only.

## 6. Presenter, counts

### faster-whisper
- Installed: yes. harmos-presenter/.venv/lib/python3.12/site-packages/faster_whisper (+ faster_whisper-1.2.1.dist-info, ctranslate2 4.9.0, onnxruntime 1.32.0, av 19.0.2, tokenizers 0.23.3; directory mtime Nov 15 02:34). voice/asr.py:15 docstring still says "FASTER-WHISPER IS NOT INSTALLED (verified 2026-11-10)"; that is out of date.
- Imported: one place, voice/asr.py:110 `from faster_whisper import WhisperModel  # noqa: F401`, inside `_require_engine`. The imported name is never used.
- voice/asr.py is contract-only. `_require_engine` (asr.py:~106-122):

      if engine_fn is not None:
          return engine_fn
      try:
          from faster_whisper import WhisperModel  # noqa: F401
      except ImportError as exc:
          raise AsrError(... "faster-whisper is not installed ...") from exc
      raise AsrError(
          f"{label}: no engine bound - faster-whisper is installed but "
          "this build wires the real engine at the live phase ...; pass engine_fn to use the installed engine")

  With `engine_fn=None` it always raises, installed or not. `WhisperModel` is never instantiated; no `.transcribe(` call exists. `transcribe_frames` (:124) and `transcribe_file` (:184) work only when the caller injects `engine_fn`. No file in the presenter calls either function (grep: only asr.py itself). voice/vad.py and voice/session.py likewise have zero importers; voice/tts.py is imported only for `DISCLOSURE_LINE` (api/app.py:52).

### Presenter size and tests
- Python files excluding .venv/__pycache__: 41 (includes the untracked __init__.py and __main__.py); lines: 6,127. Largest: corpus/chunking.py 469, eval/run_eval.py 315, corpus/ingest/load_live_feed.py 310.
- Test files: 0. `find` for test_*, *_test.py, *battery*, prove_* inside harmos-presenter and anywhere in the repo for battery*/prove_*: none; `git ls-files | grep -iE "battery|prove_"`: none; `git log --all --name-only -- harmos-presenter | grep -iE "test|battery|prove"`: none. Test functions: 0. The README (line 8-9) says "every file landed with a battery; the receipts live in git" — the receipts are commit-message text ("battery 13/13 PASS"; commit 9684909 names prove_settings.py) and the battery scripts are not in the tree. The only checks that exist in the tree are eval/run_eval.py (+ 3 .jsonl eval sets) and scripts/verify_local.sh.

### Backend and frontend counts
- harmos-backend: 178 .py files, 120,569 lines (src/harmos: 107 files, 91,757 lines). Test files by name: 25 (4 outside the pytest tree: scripts/rank_test.py, test_conclave_live.py, test_phase3_live.py, test_phase4a_live.py). `def test_` statically: 1,077 in those files. pytest collection, run from /tmp with `-c /dev/null`, dummy SECRET_KEY, PYTHONDONTWRITEBYTECODE, `-p no:cacheprovider`, backend .venv, 1.27 s, no network: `1686 tests collected` across 21 modules, 0 collection errors (conftest.py injects fixture seed/verify slots). Largest: tests/test_citadel_live.py 436, tests/test_epoch_anchor.py 395, tests/test_verify_router.py 183, tests/test_sentinel_live.py 159, tests/ask/test_ask_plane.py 149, tests/redteam/test_redteam_ask.py 143.
- harmos-frontend-v2: src has 127 .ts/.svelte/.css files, 51,454 lines. Test files: 1 (scripts/plain-language-scan.test.mjs, 9 test()/it() calls, run via `npm run scan:copy:test`). No unit/component tests under src/; `npm run check` is svelte-check + tsc.
- packages/crypto_core/tests/test_crypto.py: 1 file, 3 `def test` matches. harmos-sdk, harmos-sdk-python: 0 tests.

## 7. Routes: frontend calls vs backend routes

I did NOT run `harmos-backend/scripts/wire_audit.py` directly: its main() writes `harmos-backend/reports/wire_audit_<timestamp>.txt` (lines ~137-140 `REPORTS.mkdir(exist_ok=True)`, `out.write_text`). Instead I imported its functions (`backend_paths`, `backend_streams`, `frontend_calls`, `normalise`, `to_regex`) unchanged from a script in /tmp using the backend .venv, with dummy env values, and reproduced main()'s classification without the file write. Repo status was unchanged afterwards.

wire_audit result (literal `/v1/` strings in lib/api.ts and lib/*.api.ts, comments stripped): backend routes 741 (OpenAPI paths), websocket streams 5, frontend call strings 642; WIRED 636; WIRED STREAMS 5; DEAD STREAMS 0; DEAD-BACKEND 105; DEAD-FRONTEND 3.

### 7a. Frontend calls with no backend route (DEAD-FRONTEND, 3), all in lib/api.ts and all with zero call sites
```
api.ts:649  gateway.conduit.noiseTerminate  DELETE /v1/conduit/noise/sessions/{id}   (backend has only POST /conduit/noise/initiate and /noise/accept, conduit.py:1181,1188)
api.ts:707  gateway.machina.verifyBreach    POST   /v1/machina/sla/{id}/verify-breach (backend has POST /machina/sla/verify-breach, machina.py:589)
api.ts:739  gateway.studio.exportSdk        GET    /v1/studio/agents/{id}/export-sdk  (backend has POST .../export-dockerfile, studio.py:745)
```

### 7b. The wire_audit "WIRED 636" figure overstates wiring
wire_audit counts a route as wired when a literal URL appears in api.ts, which is a table of wrappers. I parsed `export const gateway = {...}` (api.ts:437-1317): 661 wrappers in 28 groups. A wrapper is "called" if `gateway.<group>.<name>` appears in any other .ts/.svelte file under src/.
- Wrappers with no `gateway.group.name` call site: 352 of 661. Of those, 302 also have no `.name(` call anywhere (no alias use either).
- Groups with every wrapper uncalled: waitlist 29/29, auth 17/17, billing 35/35, ws 21/21, escrow 2/2, zkml 2/2. Heavily uncalled: sentinel 31/41, fleet 24/31, conduit 24/34, citadel 23/36, conclave 21/30, oracle 18/30, machina 17/25, genesis 15/26, studio 13/19, stamp 11/16. Best wired: ledger 0/6 uncalled, custodian 6/43, bazar 2/53, verdict 8/40, herald 10/45, agora 12/45.
- Backend routes with neither a called wrapper nor a direct fetch/ask.api/api-class call: 401 of 741 (upper bound on the uncalled set; 5 wrappers have no parseable URL: conclave.evaluate, conclave.receipts, fleet.status, ledger.usage, bazar.uploadPut, so a few of the 401 may be reached by them). By prefix: citadel 34, billing 33, stamp 30, sentinel 29, conduit 27, oracle 26, waitlist 26, chronicle 23, fleet 22, auth 18, synod 17, ws 16, machina 15, agora 10, studio 10, conclave 9, genesis 9, herald 7, receipts 6, verdict 6, custodian 5, escrow 5, proxy 3, ask 3, bazar 2, agent 2, mcp 2, verify 2, plus /api, /api/info, /healthz, /metrics. Several of these are expected server-to-server or SDK-only (auth/login via `api.login` class method, waitlist, mcp, proxy, verify, healthz, metrics), so treat as "not called by the Svelte UI", not "dead".
- Backend routes with no literal caller at all (wire_audit DEAD-BACKEND, 105): chronicle 21, stamp 18, oracle 17, citadel 16, synod 12, conduit 5, ask 3, agent 2, mcp 2, proxy 2, verify 2, conclave 1, /api, /api/info, /healthz, /metrics. Full list in /tmp/harmos-audit/dead_backend_literal.json.
- Known calls outside api.ts: live.svelte.ts:396 `/v1/conclave/telemetry`, HarmosAgent.svelte:49,86 `/v1/agent/health` and `/v1/agent/chat`, live.svelte.ts:195 `/healthz`; these are counted as called.
- SDKs: every `/v1/` URL in harmos-sdk/src/client.ts and harmos-sdk-python/harmos/client.py resolves to an existing backend path (method not checked).

Complete list of uncalled wrappers (group.name, api.ts line, first URL): /tmp/harmos-audit/wrappers.json (`strict == 0`).


---
> **2026-11-17 update:** `packages/crypto_core` was deleted by founder ruling. References above are historical. See `docs/adr/ADR-2026-11-17-crypto-core-deletion.md` (archive tag `archive/crypto_core-final`). Production crypto doctrine: `harmos.lib` single tree.
