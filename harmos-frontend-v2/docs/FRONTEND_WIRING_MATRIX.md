# HARMOS Q-DECK — Frontend Wiring Matrix

- **Generated:** 2026-12-23 23:28 PKT · **Base commit:** `d5f51fce` (frontend-only scope)
- **Scope fence:** Only `harmos-frontend-v2/**` modified; backend/Rust untouched.
- **Raw `fetch()` / `WebSocket` / `EventSource` / `XHR` / `sendBeacon` outside seams:** **0**
- **`TODO` / `FIXME` in `src/`:** **0**
- **Live KUN probe (`GET /v1/kun/claim-status` via `:3001`):** `HTTP 404 ({"detail":"Not Found"})`
- **Screens (`src/routes/**`):** **70** ({'WIRED': 60, 'MISSING': 10})
- **Backend reverse map:** **394 / 821** consumed; **427** unconsumed.

> Flags: `L` loading · `E` empty · `R` error/refusal · `P` provenance chip (`LIVE`/`SIM`/`MOCK`).

## 1. Screen Wiring Matrix (70 Screens)

| Screen | Store(s)/Helper(s) | Seam Method(s) | Backend Path(s) | L/E/R/P | Verdict | Notes |
|---|---|---|---|---|---|---|
| `AgoraModule` | live.svelte.ts, comp:SignInGate | `api.rawPublic`, `gateway.agora.activity`, `gateway.agora.agent` (+30) | `/healthz`, `/v1/agora/activity` (+33) | `L/E/R/P` | **WIRED** | — |
| `Auth` | live.svelte.ts, comp:IdentityEventLedger, comp:PasskeySignIn | `api.login`, `api.rawPublic`, `api.request` | `/healthz`, `/v1/auth/founder-login` (+7) | `L/E/R/P` | **WIRED** | — |
| `CitadelModule` | live.svelte.ts, comp:SignInGate | `api.rawPublic`, `gateway.citadel.attestation`, `gateway.citadel.attestationVerify` (+27) | `/healthz`, `/v1/citadel/attestation` (+30) | `L/E/R/P` | **WIRED** | — |
| `Cockpit` | live.svelte.ts, moduleStats.svelte.ts, comp:ActiveOperations, comp:ConsensusM… | `api.evaluate`, `api.rawPublic`, `api.request` (+92) | `/healthz`, `/v1/agora/book` (+107) | `-/E/R/P` | **WIRED** | — |
| `Codex` | live.svelte.ts | `api.rawPublic` | `/healthz`, `/v1/conclave/telemetry` (+1) | `L/E/R/P` | **MISSING** | static guide (codex-ref.ts); /healthz via live.svelte.ts |
| `ConduitModule` | live.svelte.ts, comp:SignInGate | `api.rawPublic`, `gateway.conduit.bftPropose`, `gateway.conduit.bftRecords` (+12) | `/healthz`, `/v1/conclave/telemetry` (+15) | `L/E/R/P` | **WIRED** | — |
| `CustodianModule` | live.svelte.ts, comp:SignInGate, comp:WithdrawalCosign | `api.rawPublic`, `gateway.custodian.approveWithdrawal`, `gateway.custodian.auditWallet` (+37) | `/healthz`, `/v1/conclave/telemetry` (+37) | `L/E/R/P` | **WIRED** | — |
| `Explorer` | live.svelte.ts, comp:ReceiptProof, comp:SignInGate | `api.rawPublic`, `api.request`, `gateway.chronicle.anchor` (+5) | `/healthz`, `/v1/chronicle/anchors` (+8) | `L/E/R/P` | **WIRED** | — |
| `FleetModule` | live.svelte.ts, comp:SignInGate | `api.getFleetStatus`, `api.rawPublic`, `gateway.fleet.meshRebalance` | `/healthz`, `/v1/conclave/telemetry` (+3) | `L/E/R/P` | **WIRED** | — |
| `GenesisModule` | live.svelte.ts, comp:SignInGate | `api.rawPublic`, `gateway.genesis.attest`, `gateway.genesis.benchmark` (+12) | `/healthz`, `/v1/conclave/telemetry` (+15) | `L/E/R/P` | **WIRED** | — |
| `HeraldModule` | live.svelte.ts, comp:SignInGate | `api.rawPublic`, `gateway.herald.batchRetry`, `gateway.herald.broadcastReport` (+33) | `/healthz`, `/v1/conclave/telemetry` (+33) | `L/E/R/P` | **WIRED** | — |
| `KunClaims` | — | `gateway.kun.claimStatus` | `/v1/kun/claim-status` | `L/E/R/P` | **WIRED** | figure via live registry / kunNumbers.ts LAST KNOWN, NOT_CERTIFIABLE + claim withdrawn, live measured ceiling; stale fallback if 404 |
| `Landing` | live.svelte.ts | `api.rawPublic` | `/healthz`, `/v1/conclave/telemetry` (+1) | `-/E/-/P` | **WIRED** | entry portal shell; live.svelte.ts |
| `MachinaModule` | live.svelte.ts, comp:SignInGate | `api.rawPublic`, `gateway.machina.agentTelemetry`, `gateway.machina.certificates` (+10) | `/healthz`, `/v1/conclave/telemetry` (+13) | `L/E/R/P` | **WIRED** | — |
| `MarketplaceAdmin` | comp:ProvChip | `api.rawPublic`, `api.request` | `/healthz`, `/v1/conclave/telemetry` (+3) | `L/E/R/P` | **WIRED** | — |
| `OperatorProfile` | comp:ProvChip | `api.rawPublic`, `gateway.auth.agentAttest`, `gateway.auth.apiKeys` (+11) | `/healthz`, `/v1/auth/agent/attest` (+13) | `L/E/R/P` | **WIRED** | — |
| `OracleModule` | live.svelte.ts, comp:SignInGate | `api.rawPublic`, `gateway.oracle.cache`, `gateway.oracle.deepReasoning` (+12) | `/healthz`, `/v1/conclave/telemetry` (+15) | `L/E/R/P` | **WIRED** | — |
| `ProofCheck` | trees.ts, comp:ProvChip | `api.rawPublic`, `api.request` | `/healthz`, `/v1/conclave/telemetry` (+4) | `-/E/R/P` | **WIRED** | — |
| `ProofForge` | comp:SignInGate | `api.rawPublic` | `/healthz`, `/v1/conclave/telemetry` (+1) | `L/E/R/P` | **MISSING** | local/static public proof UI |
| `SentinelModule` | live.svelte.ts, comp:SignInGate | `api.rawPublic`, `api.request`, `gateway.sentinel.deadMansSwitch` (+4) | `/healthz`, `/v1/auth/permissions` (+7) | `L/E/R/P` | **WIRED** | — |
| `StampModule` | comp:ProvChip, comp:SignInGate | `api.rawPublic`, `gateway.stamp.createTwin`, `gateway.stamp.escrowCreate` (+4) | `/healthz`, `/v1/conclave/telemetry` (+6) | `L/E/R/P` | **WIRED** | — |
| `Studio` | live.svelte.ts, comp:SdkExport | `api.rawPublic`, `api.request`, `gateway.studio.agents` (+5) | `/healthz`, `/v1/conclave/telemetry` (+7) | `L/E/R/P` | **WIRED** | — |
| `SynodModule` | live.svelte.ts, comp:SignInGate | `api.rawPublic`, `gateway.synod.consensusMatrix`, `gateway.synod.escrowPending` (+5) | `/healthz`, `/v1/conclave/telemetry` (+8) | `L/E/R/P` | **WIRED** | — |
| `TreesView` | trees.ts, comp:ConsistencyPanel, comp:SignInGate | `api.raw`, `api.rawPublic`, `api.request` | `/healthz`, `/v1/conclave/telemetry` (+5) | `L/E/R/P` | **WIRED** | — |
| `VerdictModule` | live.svelte.ts, comp:SignInGate | `api.rawPublic`, `gateway.verdict.appeal`, `gateway.verdict.assignArbiter` (+28) | `/healthz`, `/v1/conclave/telemetry` (+30) | `L/E/R/P` | **WIRED** | — |
| `VerifyHome` | comp:ProvChip | `api.rawPublic` | `/healthz`, `/v1/conclave/telemetry` (+1) | `L/E/R/P` | **MISSING** | local/static public proof UI |
| `Waitlist` | comp:ProvChip | `api.rawPublic`, `api.request` | `/healthz`, `/v1/conclave/telemetry` (+2) | `L/E/R/P` | **WIRED** | — |
| `ask/AnswerCard` | ask.svelte.ts | `askApi.activeDoor`, `askApi.appeal`, `askApi.appeals` (+15) | `/v1/ask/appeals`, `/v1/ask/history{p}` (+11) | `L/E/R/P` | **WIRED** | — |
| `ask/AskHome` | ask.svelte.ts | `askApi.activeDoor`, `askApi.appeal`, `askApi.appeals` (+15) | `/v1/ask/appeals`, `/v1/ask/history{p}` (+11) | `L/E/R/P` | **WIRED** | — |
| `ask/AskWatchtower` | ask.svelte.ts | `askApi.activeDoor`, `askApi.appeal`, `askApi.appeals` (+15) | `/v1/ask/appeals`, `/v1/ask/history{p}` (+11) | `L/E/R/P` | **WIRED** | — |
| `ask/EvidenceDrawer` | ask.svelte.ts | `askApi.activeDoor`, `askApi.appeal`, `askApi.appeals` (+15) | `/v1/ask/appeals`, `/v1/ask/history{p}` (+11) | `L/E/R/P` | **WIRED** | — |
| `ask/PublicReceipt` | ask.svelte.ts, comp:ProvChip | `api.rawPublic`, `askApi.activeDoor`, `askApi.appeal` (+16) | `/healthz`, `/v1/ask/appeals` (+14) | `L/E/R/P` | **WIRED** | — |
| `ask/RepairBlock` | ask.svelte.ts | `askApi.activeDoor`, `askApi.appeal`, `askApi.appeals` (+15) | `/v1/ask/appeals`, `/v1/ask/history{p}` (+11) | `L/E/R/P` | **WIRED** | — |
| `ask/VerdictStrip` | ask.svelte.ts | `askApi.activeDoor`, `askApi.appeal`, `askApi.appeals` (+15) | `/v1/ask/appeals`, `/v1/ask/history{p}` (+11) | `-/E/R/P` | **WIRED** | — |
| `bazar/AppealRoom` | — | `gateway.bazar.disputeAppeal`, `gateway.bazar.disputeRoom` | `/v1/bazar/disputes/{p}`, `/v1/bazar/disputes/{p}/appeal` | `L/E/R/P` | **WIRED** | — |
| `bazar/BazarApp` | live.svelte.ts, comp:SignInGate | `api.rawPublic` | `/healthz`, `/v1/conclave/telemetry` (+1) | `-/E/R/P` | **WIRED** | — |
| `bazar/CourtDocket` | — | `gateway.bazar.dealRoom`, `gateway.bazar.dealsInbox` | `/v1/bazar/deals/{p}`, `/v1/bazar/deals{p})}` | `L/E/R/P` | **WIRED** | — |
| `bazar/DealInvite` | — | `gateway.bazar.dealPreview`, `gateway.bazar.telemetry` | `/v1/bazar/d/{p}/preview`, `/v1/bazar/telemetry` | `L/E/R/P` | **WIRED** | — |
| `bazar/DealRoom` | — | `gateway.bazar.dealAgree`, `gateway.bazar.dealCancel`, `gateway.bazar.dealConfirm` (+11) | `/v1/bazar/deals/{p}`, `/v1/bazar/deals/{p}/agree` (+11) | `L/E/R/P` | **WIRED** | — |
| `bazar/DealsInbox` | — | `gateway.bazar.dealsInbox` | `/v1/bazar/deals{p})}` | `L/E/R/P` | **WIRED** | — |
| `bazar/DelegationBundle` | comp:ProvChip | `api.rawPublic`, `gateway.bazar.signers` | `/healthz`, `/v1/bazar/signers` (+2) | `L/E/R/P` | **WIRED** | — |
| `bazar/DisputeRoom` | — | `gateway.bazar.disputeRoom` | `/v1/bazar/disputes/{p}` | `L/E/R/P` | **WIRED** | — |
| `bazar/EditListing` | comp:ProvChip | `api.rawPublic`, `gateway.bazar.listingCard`, `gateway.bazar.listingEdit` | `/healthz`, `/v1/bazar/listings/{p}` (+2) | `L/E/R/P` | **WIRED** | — |
| `bazar/EnterGate` | comp:ProvChip | `api.rawPublic`, `gateway.bazar.otpRequest`, `gateway.bazar.otpVerify` | `/healthz`, `/v1/bazar/auth/otp` (+3) | `L/E/R/P` | **WIRED** | — |
| `bazar/FlagDetail` | — | `gateway.bazar.sentinelFlag`, `gateway.bazar.sentinelFlagAction` | `/v1/bazar/sentinel/flags/{p}`, `/v1/bazar/sentinel/moderation/{p}/action` | `L/E/R/P` | **WIRED** | — |
| `bazar/FlagsCabinet` | — | `gateway.bazar.sentinelFlags` | `/v1/bazar/sentinel/flags{p}` | `L/E/R/P` | **WIRED** | — |
| `bazar/FoundRealm` | comp:ProvChip | `api.rawPublic`, `gateway.bazar.realmFound` | `/healthz`, `/v1/bazar/realms` (+2) | `L/E/R/P` | **WIRED** | — |
| `bazar/HeraldPassport` | — | `gateway.bazar.passport`, `gateway.bazar.vouch` | `/v1/bazar/heralds/{p}`, `/v1/bazar/heralds/{p}/vouch` | `L/E/R/P` | **WIRED** | — |
| `bazar/Join` | — | `api.rawPublic` | `/v1/bazar/auth/otp`, `/v1/bazar/auth/otp/verify` (+2) | `L/E/R/P` | **WIRED** | routed via api.rawPublic (separate session) |
| `bazar/ListingCard` | — | `gateway.bazar.dealOpen`, `gateway.bazar.listingCard` | `/v1/bazar/deals`, `/v1/bazar/listings/{p}` | `L/E/R/P` | **WIRED** | — |
| `bazar/MyPassport` | — | `gateway.bazar.heraldMe`, `gateway.bazar.notifications`, `gateway.proxy.keyMint` (+2) | `/v1/bazar/herald/me`, `/v1/bazar/notifications{p}` (+2) | `L/E/R/P` | **WIRED** | — |
| `bazar/ObserverVeil` | — | — | — | `-/E/-/P` | **MISSING** | presentational child widget (props-only) |
| `bazar/ProfileEdit` | comp:ProvChip | `api.rawPublic`, `gateway.bazar.heraldMe`, `gateway.bazar.heraldUpdate` | `/healthz`, `/v1/bazar/herald/me` (+3) | `L/E/R/P` | **WIRED** | — |
| `bazar/RealmDashboard` | comp:CapabilityConsole | `gateway.bazar.realmDashboard`, `gateway.identity.capability`, `gateway.identity.consumeCapability` (+1) | `/v1/bazar/realms/{p}/dashboard`, `/v1/identity/capabilities` (+2) | `L/E/R/P` | **WIRED** | — |
| `bazar/RealmDisputes` | — | `gateway.bazar.realmDisputes` | `/v1/bazar/realms/{p}/disputes{p}` | `L/E/R/P` | **WIRED** | — |
| `bazar/RealmPage` | comp:ProvChip | `api.rawPublic`, `gateway.bazar.listings`, `gateway.bazar.realmPage` | `/healthz`, `/v1/bazar/listings{p}` (+3) | `L/E/R/P` | **WIRED** | — |
| `bazar/RealmRoster` | — | `gateway.bazar.realmMemberAction`, `gateway.bazar.realmMembers` | `/v1/bazar/realms/{p}/members/{p}/action`, `/v1/bazar/realms/{p}/members{p}` | `L/E/R/P` | **WIRED** | — |
| `bazar/RealmStudio` | — | `gateway.bazar.realmArmFees`, `gateway.bazar.realmBranding`, `gateway.bazar.realmPage` (+1) | `/v1/bazar/realms/{p}`, `/v1/bazar/realms/{p}/branding` (+2) | `L/E/R/P` | **WIRED** | — |
| `bazar/RealmWidgets` | comp:ProvChip | `api.rawPublic`, `gateway.bazar.badgePayload`, `gateway.bazar.realmMintWidget` | `/healthz`, `/v1/bazar/realms/{p}/widgets` (+3) | `L/E/R/P` | **WIRED** | — |
| `bazar/SellListing` | comp:ProvChip | `api.rawPublic`, `gateway.bazar.listingCreate`, `gateway.bazar.listingPolish` (+2) | `/healthz`, `/v1/bazar/listings` (+4) | `L/-/R/P` | **WIRED** | — |
| `bazar/SentinelConsole` | — | `gateway.bazar.sentinelRealms`, `gateway.bazar.sentinelTreasury`, `gateway.bazar.sentinelWards` | `/v1/bazar/sentinel/realms`, `/v1/bazar/sentinel/treasury` (+1) | `L/E/R/P` | **WIRED** | — |
| `bazar/SettingsPage` | comp:ProvChip | `api.rawPublic`, `gateway.bazar.heraldMe`, `gateway.bazar.notifPrefs` | `/healthz`, `/v1/bazar/herald/me` (+3) | `L/E/R/P` | **WIRED** | — |
| `bazar/Square` | live.svelte.ts | `api.rawPublic`, `gateway.bazar.listings`, `gateway.bazar.telemetry` | `/healthz`, `/v1/bazar/listings{p}` (+3) | `L/E/R/P` | **WIRED** | — |
| `bazar/SynodBench` | comp:ProvChip | `api.rawPublic`, `gateway.bazar.dealRoom`, `gateway.bazar.dealsInbox` (+2) | `/healthz`, `/v1/bazar/deals/{p}` (+5) | `L/E/R/P` | **WIRED** | — |
| `bazar/w/ChainRiver` | — | — | — | `-/E/-/-` | **MISSING** | presentational child widget (props-only) |
| `bazar/w/CourtReveal` | — | — | — | `-/E/-/-` | **MISSING** | presentational child widget (props-only) |
| `bazar/w/DropZone` | — | — | — | `L/E/R/-` | **MISSING** | presentational child widget (props-only) |
| `bazar/w/TrustTags` | — | — | — | `-/E/-/-` | **MISSING** | presentational child widget (props-only) |
| `bazar/w/VerdictBadge` | — | — | — | `-/E/-/-` | **MISSING** | presentational child widget (props-only) |
| `bazar/w/WardConstellation` | — | — | — | `-/E/-/-` | **MISSING** | presentational child widget (props-only) |

## 2. Shared & Shell Components Calling the Seam

| Component | Status | Seam Method(s) | Backend Path(s) |
|---|---|---|---|
| `src/components/CommandPalette.svelte` | ACTIVE | `gateway.conclave.receipts` | — |
| `src/components/ConsistencyPanel.svelte` | ACTIVE | `api.raw` | `/v1/trees`, `/v1/trees/consistency` |
| `src/components/HarmosAgent.svelte` | ACTIVE | `api.rawPublic` | `/v1/presenter/ask`, `/v1/presenter/health`, `/v1/presenter/speak` (+1) |
| `src/components/IdentityEventLedger.svelte` | ACTIVE | `api.request` | `/v1/identity/events` |
| `src/components/PasskeySignIn.svelte` | ACTIVE | `api.request` | `/v1/identity/login/begin`, `/v1/identity/login/finish` |
| `src/components/NewsFeed.svelte` | ACTIVE | `api.request` | `/v1/oracle/news/health`, `/v1/oracle/news/{p}`, `/v1/oracle/news/{p}/correct` (+2) |
| `src/components/FxQuote.svelte` | ACTIVE | `api.request` | `/v1/stamp/fx/quotes/{p}` |
| `src/components/LiveRatesStrip.svelte` | ACTIVE | `api.request` | `/v1/billing/currencies/quotes` |
| `src/components/SystemVitals.svelte` | ACTIVE | `api.request` | `/v1/oracle/health`, `/v1/oracle/risk-tiers` |
| `src/components/HardwareAttestation.svelte` | ACTIVE | `api.request` | `/v1/citadel/entropy/health`, `/v1/citadel/pcr-registers`, `/v1/citadel/puf/calibration` (+1) |
| `src/components/CapabilityConsole.svelte` | ACTIVE | `gateway.identity.capability`, `gateway.identity.consumeCapability`, `gateway.identity.mintCapability` | `/v1/identity/capabilities`, `/v1/identity/capabilities/{p}`, `/v1/identity/capabilities/{p}/consume` |
| `src/components/EconomyFlow.svelte` | ACTIVE | `api.rawPublic`, `gateway.ledger.creditsBalance`, `gateway.ledger.financialSummary`, `gateway.machina.trades` | `/healthz`, `/v1/billing/credits/balance`, `/v1/billing/financial-summary` (+3) |
| `src/components/SystemDeck.svelte` | ACTIVE | `api.rawPublic`, `gateway.channels.health`, `gateway.ledger.usage`, `gateway.machina.networkStats` (+1) | `/healthz`, `/v1/auth/me`, `/v1/conclave/telemetry` (+3) |
| `src/components/GateLock.svelte` | RETIRED / UNMOUNTED | `api.rawPublic` | `/healthz`, `/v1/auth/glyph/check`, `/v1/auth/glyph/verify` |
| `src/components/ReceiptProof.svelte` | ACTIVE | `api.request` | `/v1/conclave/receipts/{p}/merkle-proof`, `/v1/receipts/{p}/merkle-proof` |
| `src/components/VerdictFeed.svelte` | ACTIVE | `api.rawPublic`, `gateway.synod.transcripts` | `/healthz`, `/v1/conclave/telemetry`, `/v1/synod/transcripts` (+1) |
| `src/components/SquareTape.svelte` | ACTIVE | `api.rawPublic`, `api.request`, `gateway.agora.stats`, `gateway.bazar.listings` (+24) | `/healthz`, `/v1/agora/stats/summary`, `/v1/bazar/listings{p}` (+26) |
| `src/components/ActiveOperations.svelte` | ACTIVE | `api.rawPublic`, `gateway.conclave.escrowPending`, `gateway.conclave.receipts`, `gateway.machina.channels` (+1) | `/healthz`, `/v1/conclave/escrow/pending`, `/v1/conclave/telemetry` (+3) |
| `src/components/SdkExport.svelte` | ACTIVE | `gateway.studio.exportSdk` | `/v1/studio/export-sdk` |
| `src/lib/trustGate.ts` | RETIRED / UNMOUNTED | `api.rawPublic` | `/v1/auth/glyph/check` |
| `src/lib/bitcoinTip.svelte.ts` | ACTIVE (external) | `api.fetchExternal` | `https://mempool.space/api/blocks/tip/height` |

## 3. Seam Boundary & Auth Surfaces

- `src/lib/api.ts`: primary seam (`VITE_API_URL ?? same-host`; dev proxy `/v1`, `/healthz`, `/api` -> `:8002`). Owns `request()` (deck bearer in memory only), `requestAs()` (isolated caller token; 401 never clears deck token, fixed in `ea60fee0`), `raw()`, `rawPublic()`, `fetchSameOrigin()`, `fetchExternal()`, `uploadPut()`, `wsStream()`.
- `src/lib/ask.api.ts`: Ask product seam (`__ASK_API_BASE__` -> `VITE_API_URL` -> same-host), bridged by `src/lib/ask.svelte.ts`.
- Separate auth surfaces: (1) Deck JWT (`#/auth`, `#/profile`), (2) Bazar Herald (`bazarSession.ts`, `#/bazar/join`, `#/bazar/enter`), (3) Ask credential bridge (`ask.svelte.ts`). Legacy `GateLock` / `trustGate` keypad is retired and unmounted (`78d0520c`).

## 4. Backend Route Reverse Map (By Family)

| Family | Total BE | Consumed | Unconsumed |
|---|---:|---:|---:|
| `agent` | 2 | 0 | 2 |
| `agora` | 45 | 35 | 10 |
| `api` | 2 | 0 | 2 |
| `ask` | 20 | 13 | 7 |
| `auth` | 27 | 16 | 11 |
| `bazar` | 55 | 46 | 9 |
| `billing` | 41 | 3 | 38 |
| `chronicle` | 23 | 6 | 17 |
| `citadel` | 55 | 29 | 26 |
| `conclave` | 18 | 6 | 12 |
| `conduit` | 43 | 16 | 27 |
| `custodian` | 45 | 36 | 9 |
| `escrow` | 5 | 0 | 5 |
| `fleet` | 31 | 8 | 23 |
| `genesis` | 26 | 18 | 8 |
| `healthz` | 1 | 1 | 0 |
| `herald` | 45 | 34 | 11 |
| `identity` | 8 | 8 | 0 |
| `kun` | 1 | 1 | 0 |
| `machina` | 25 | 12 | 13 |
| `manifest` | 1 | 1 | 0 |
| `marketplace` | 2 | 2 | 0 |
| `mcp` | 3 | 0 | 3 |
| `merkle` | 1 | 1 | 0 |
| `oracle` | 51 | 20 | 31 |
| `policies` | 3 | 2 | 1 |
| `presenter` | 4 | 4 | 0 |
| `proof` | 1 | 0 | 1 |
| `proxy` | 7 | 3 | 4 |
| `receipts` | 7 | 2 | 5 |
| `sentinel` | 44 | 14 | 30 |
| `stamp` | 36 | 8 | 28 |
| `studio` | 20 | 8 | 12 |
| `synod` | 25 | 8 | 17 |
| `trees` | 2 | 2 | 0 |
| `verdict` | 33 | 28 | 5 |
| `verdicts` | 5 | 0 | 5 |
| `verify` | 2 | 0 | 2 |
| `waitlist` | 29 | 1 | 28 |
| `ws` | 27 | 2 | 25 |

### Unconsumed Backend Endpoints

<details><summary><code>agent</code> (2 unconsumed)</summary>

- `GET /v1/agent/health`
- `POST /v1/agent/chat`

</details>

<details><summary><code>agora</code> (10 unconsumed)</summary>

- `GET /v1/agora/orders/export`
- `GET /v1/agora/orders/{p}`
- `GET /v1/agora/orders/{p}/rating`
- `GET /v1/agora/overview`
- `GET /v1/agora/quotes/{p}`
- `GET /v1/agora/ratings/{p}`
- `GET /v1/agora/stats/quotes`
- `POST /v1/agora/orders/{p}/accept`
- `POST /v1/agora/orders/{p}/cancel`
- `POST /v1/agora/orders/{p}/complete`

</details>

<details><summary><code>api</code> (2 unconsumed)</summary>

- `GET /api/info`
- `GET /v1/api`

</details>

<details><summary><code>ask</code> (7 unconsumed)</summary>

- `GET /v1/ask/history`
- `GET /v1/ask/meta/health`
- `GET /v1/ask/meta/policy`
- `GET /v1/ask/meta/schema-report`
- `GET /v1/ask/query/{p}/evidence`
- `POST /v1/ask/check-answer`
- `POST /v1/ask/telemetry`

</details>

<details><summary><code>auth</code> (11 unconsumed)</summary>

- `GET /v1/auth/audit-log`
- `POST /v1/auth/change-password`
- `POST /v1/auth/elevate`
- `POST /v1/auth/glyph/check`
- `POST /v1/auth/glyph/verify`
- `POST /v1/auth/logout`
- `POST /v1/auth/mfa/recovery`
- `POST /v1/auth/operator-login`
- `POST /v1/auth/password-reset/confirm`
- `POST /v1/auth/password-reset/request`
- `POST /v1/auth/register`

</details>

<details><summary><code>bazar</code> (9 unconsumed)</summary>

- `GET /v1/bazar/meta/engine`
- `GET /v1/bazar/meta/schema-report`
- `GET /v1/bazar/notifications`
- `GET /v1/bazar/realms/{p}/disputes`
- `GET /v1/bazar/realms/{p}/members`
- `GET /v1/bazar/sentinel/flags`
- `GET /v1/bazar/stats/public`
- `GET /v1/bazar/uploads/dev/{p}`
- `PUT /v1/bazar/uploads/dev/{p}`

</details>

<details><summary><code>billing</code> (38 unconsumed)</summary>

- `DELETE /v1/billing/payment-methods/{p}`
- `GET /v1/billing/channels`
- `GET /v1/billing/channels/{p}`
- `GET /v1/billing/contracts/enterprise`
- `GET /v1/billing/contracts/sla-audit`
- `GET /v1/billing/credits/packs`
- `GET /v1/billing/invoices`
- `GET /v1/billing/invoices/export`
- `GET /v1/billing/invoices/{p}`
- `GET /v1/billing/metering/breakdown`
- `GET /v1/billing/metering/history`
- `GET /v1/billing/payment-methods`
- `GET /v1/billing/plans`
- `GET /v1/billing/sovereign-pool`
- `GET /v1/billing/sovereign-pool/distributions`
- `GET /v1/billing/staking/rewards`
- `GET /v1/billing/subscription`
- `GET /v1/billing/usage`
- `POST /v1/billing/cancel`
- `POST /v1/billing/channels/open`
- `POST /v1/billing/channels/{p}/close`
- `POST /v1/billing/channels/{p}/dispute`
- `POST /v1/billing/channels/{p}/voucher`
- `POST /v1/billing/contracts/enterprise`
- `POST /v1/billing/contracts/sla-claim`
- `POST /v1/billing/credits/simulate`
- `POST /v1/billing/credits/topup`
- `POST /v1/billing/currencies/quote`
- `POST /v1/billing/invoices/{p}/pay`
- `POST /v1/billing/payment-methods`
- `POST /v1/billing/settlement/crypto`
- `POST /v1/billing/settlement/verify-tx`
- `POST /v1/billing/sovereign-pool/epoch/close`
- `POST /v1/billing/staking/claim`
- `POST /v1/billing/staking/deposit`
- `POST /v1/billing/subscribe`
- `POST /v1/billing/upgrade`
- `POST /v1/billing/webhook/stripe`

</details>

<details><summary><code>chronicle</code> (17 unconsumed)</summary>

- `GET /v1/chronicle/channels/{p}`
- `GET /v1/chronicle/channels/{p}/export`
- `GET /v1/chronicle/channels/{p}/integrity`
- `GET /v1/chronicle/dag/nodes/{p}`
- `GET /v1/chronicle/dag/topological-order`
- `GET /v1/chronicle/epochs`
- `GET /v1/chronicle/epochs/{p}`
- `GET /v1/chronicle/health`
- `GET /v1/chronicle/metrics`
- `GET /v1/chronicle/telemetry`
- `POST /v1/chronicle/channels/{p}/search`
- `POST /v1/chronicle/consistency-proof`
- `POST /v1/chronicle/dag/lca`
- `POST /v1/chronicle/epochs/seal`
- `POST /v1/chronicle/events`
- `POST /v1/chronicle/exclusion-proof`
- `POST /v1/chronicle/inclusion-proof`

</details>

<details><summary><code>citadel</code> (26 unconsumed)</summary>

- `GET /v1/citadel/attestation/policy`
- `GET /v1/citadel/audit`
- `GET /v1/citadel/audit-trail`
- `GET /v1/citadel/codec/gf256`
- `GET /v1/citadel/entropy/drbg/status`
- `GET /v1/citadel/gf256`
- `GET /v1/citadel/health`
- `GET /v1/citadel/metrics`
- `GET /v1/citadel/pcr/composite`
- `GET /v1/citadel/pcr/event-log`
- `GET /v1/citadel/pcr/events`
- `GET /v1/citadel/pcr/{p}`
- `GET /v1/citadel/sealed/policies`
- `POST /v1/citadel/audit-trail/export`
- `POST /v1/citadel/codec/reed-solomon/decode`
- `POST /v1/citadel/codec/reed-solomon/encode`
- `POST /v1/citadel/entropy/drbg/reseed`
- `POST /v1/citadel/pcr/reset`
- `POST /v1/citadel/pcr/verify-replay`
- `POST /v1/citadel/pqc/kem/decapsulate`
- `POST /v1/citadel/pqc/kem/encapsulate`
- `POST /v1/citadel/pqc/sign`
- `POST /v1/citadel/pqc/verify`
- `POST /v1/citadel/puf/fuzzy-decode`
- `POST /v1/citadel/sealed/validate`
- `POST /v1/citadel/zeroize/trip`

</details>

<details><summary><code>conclave</code> (12 unconsumed)</summary>

- `GET /v1/conclave/escrow/history`
- `GET /v1/conclave/forensics/{p}`
- `GET /v1/conclave/health`
- `GET /v1/conclave/receipts/{p}/export`
- `GET /v1/conclave/scenarios`
- `POST /v1/conclave/benchmark`
- `POST /v1/conclave/escrow/{p}/cosign`
- `POST /v1/conclave/escrow/{p}/delegate`
- `POST /v1/conclave/escrow/{p}/resolve`
- `POST /v1/conclave/scenario/run`
- `POST /v1/conclave/scenarios/matrix-run`
- `POST /v1/conclave/stress-test`

</details>

<details><summary><code>conduit</code> (27 unconsumed)</summary>

- `DELETE /v1/conduit/kademlia/record/{p}`
- `DELETE /v1/conduit/peers/{p}`
- `GET /v1/conduit/bft/records/{p}`
- `GET /v1/conduit/crdt/digest`
- `GET /v1/conduit/kademlia/record/{p}`
- `GET /v1/conduit/metrics`
- `GET /v1/conduit/sessions`
- `POST /v1/conduit/bft/view-change`
- `POST /v1/conduit/bft/vote`
- `POST /v1/conduit/crdt/counter`
- `POST /v1/conduit/crdt/lww-register`
- `POST /v1/conduit/crdt/pn-counter`
- `POST /v1/conduit/crdt/register`
- `POST /v1/conduit/decrypt`
- `POST /v1/conduit/encrypt`
- `POST /v1/conduit/kademlia/delete`
- `POST /v1/conduit/kademlia/find-node`
- `POST /v1/conduit/kademlia/ping`
- `POST /v1/conduit/kademlia/store`
- `POST /v1/conduit/noise/accept`
- `POST /v1/conduit/noise/initiate`
- `POST /v1/conduit/sanitizer/deep-inspect`
- `POST /v1/conduit/sanitizer/inspect`
- `POST /v1/conduit/sessions/accept`
- `POST /v1/conduit/sessions/decrypt`
- `POST /v1/conduit/sessions/encrypt`
- `POST /v1/conduit/sessions/initiate`

</details>

<details><summary><code>custodian</code> (9 unconsumed)</summary>

- `GET /v1/custodian/holds/{p}`
- `GET /v1/custodian/ledger`
- `GET /v1/custodian/ledger/export`
- `GET /v1/custodian/payouts/{p}`
- `GET /v1/custodian/policies/history`
- `GET /v1/custodian/settlements/{p}`
- `GET /v1/custodian/wallets/{p}`
- `GET /v1/custodian/withdrawals/pending`
- `PATCH /v1/custodian/wallets/{p}`

</details>

<details><summary><code>escrow</code> (5 unconsumed)</summary>

- `GET /v1/escrow/history`
- `GET /v1/escrow/pending`
- `POST /v1/escrow/{p}/cosign`
- `POST /v1/escrow/{p}/delegate`
- `POST /v1/escrow/{p}/resolve`

</details>

<details><summary><code>fleet</code> (23 unconsumed)</summary>

- `DELETE /v1/fleet/invariants/rules/{p}`
- `GET /v1/fleet/agents/quarantined`
- `GET /v1/fleet/agents/{p}/quarantine-status`
- `GET /v1/fleet/canary/metrics`
- `GET /v1/fleet/invariants/rules`
- `GET /v1/fleet/mesh/topology`
- `GET /v1/fleet/nodes/{p}/attestation`
- `GET /v1/fleet/snapshots`
- `GET /v1/fleet/snapshots/{p}`
- `POST /v1/fleet/agents/{p}/quarantine`
- `POST /v1/fleet/agents/{p}/release`
- `POST /v1/fleet/canary/probe`
- `POST /v1/fleet/circuit-breakers/{p}/reset`
- `POST /v1/fleet/circuit-breakers/{p}/trip`
- `POST /v1/fleet/containment`
- `POST /v1/fleet/invariants/evaluate`
- `POST /v1/fleet/invariants/rules`
- `POST /v1/fleet/nodes/register`
- `POST /v1/fleet/nodes/{p}/drain`
- `POST /v1/fleet/nodes/{p}/heartbeat`
- `POST /v1/fleet/quarantine`
- `POST /v1/fleet/rollback`
- `POST /v1/fleet/snapshots`

</details>

<details><summary><code>genesis</code> (8 unconsumed)</summary>

- `GET /v1/genesis/audit/events`
- `GET /v1/genesis/wasm/bytecode/{p}`
- `GET /v1/genesis/wasm/manifest/{p}`
- `POST /v1/genesis/benchmark/run`
- `POST /v1/genesis/compiler/policy`
- `POST /v1/genesis/compiler/verify-invariants`
- `POST /v1/genesis/enclave/verify-quote`
- `POST /v1/genesis/syscalls/override`

</details>

<details><summary><code>herald</code> (11 unconsumed)</summary>

- `DELETE /v1/herald/subscriptions/{p}`
- `GET /v1/herald/broadcasts/{p}`
- `GET /v1/herald/channels`
- `GET /v1/herald/deliveries`
- `GET /v1/herald/deliveries/{p}`
- `GET /v1/herald/digest/{p}`
- `GET /v1/herald/stats/publishers`
- `GET /v1/herald/subscriptions/{p}`
- `GET /v1/herald/subscriptions/{p}/deliveries`
- `PATCH /v1/herald/subscriptions/{p}`
- `POST /v1/herald/webhooks/test`

</details>

<details><summary><code>machina</code> (13 unconsumed)</summary>

- `DELETE /v1/machina/exchange/order/{p}`
- `DELETE /v1/machina/standard/certificates/{p}`
- `GET /v1/machina/channels/{p}`
- `GET /v1/machina/passports/{p}`
- `GET /v1/machina/standard/certificates/{p}`
- `PATCH /v1/machina/passports/{p}`
- `POST /v1/machina/channels/open`
- `POST /v1/machina/channels/{p}/close`
- `POST /v1/machina/channels/{p}/dispute`
- `POST /v1/machina/channels/{p}/transfer`
- `POST /v1/machina/exchange/order`
- `POST /v1/machina/standard/certify`
- `POST /v1/machina/telemetry/heartbeat`

</details>

<details><summary><code>mcp</code> (3 unconsumed)</summary>

- `GET /v1/mcp`
- `GET /v1/mcp/card`
- `POST /v1/mcp`

</details>

<details><summary><code>oracle</code> (31 unconsumed)</summary>

- `DELETE /v1/oracle/rag/documents/{p}`
- `GET /v1/oracle/audit-trail`
- `GET /v1/oracle/cache/status`
- `GET /v1/oracle/drift/heuristics`
- `GET /v1/oracle/epistemic/history`
- `GET /v1/oracle/knowledge/graph`
- `GET /v1/oracle/knowledge/pagerank`
- `GET /v1/oracle/metrics`
- `GET /v1/oracle/tiers`
- `POST /v1/oracle/cache/clear`
- `POST /v1/oracle/cusum`
- `POST /v1/oracle/drift/cusum`
- `POST /v1/oracle/drift/perplexity`
- `POST /v1/oracle/egress/validate`
- `POST /v1/oracle/epistemic`
- `POST /v1/oracle/epistemic/divergence`
- `POST /v1/oracle/epistemic/mirror-honesty`
- `POST /v1/oracle/kg/edge`
- `POST /v1/oracle/kg/node`
- `POST /v1/oracle/kg/path`
- `POST /v1/oracle/kg/subgraph`
- `POST /v1/oracle/knowledge/edges`
- `POST /v1/oracle/knowledge/nodes`
- `POST /v1/oracle/knowledge/path`
- `POST /v1/oracle/mirror-honesty`
- `POST /v1/oracle/perplexity`
- `POST /v1/oracle/rag/index`
- `POST /v1/oracle/rag/rerank`
- `POST /v1/oracle/route/simulate`
- `POST /v1/oracle/vector/embed`
- `POST /v1/oracle/vector/similarity`

</details>

<details><summary><code>policies</code> (1 unconsumed)</summary>

- `POST /v1/policies/simulate`

</details>

<details><summary><code>proof</code> (1 unconsumed)</summary>

- `GET /v1/proof/summary`

</details>

<details><summary><code>proxy</code> (4 unconsumed)</summary>

- `GET /v1/proxy/models`
- `GET /v1/proxy/receipts`
- `GET /v1/proxy/{p}/verify`
- `POST /v1/proxy/chat/completions`

</details>

<details><summary><code>receipts</code> (5 unconsumed)</summary>

- `GET /v1/receipts`
- `GET /v1/receipts/agent/{p}/summary`
- `GET /v1/receipts/{p}`
- `GET /v1/receipts/{p}/export`
- `POST /v1/receipts/batch-verify`

</details>

<details><summary><code>sentinel</code> (30 unconsumed)</summary>

- `GET /v1/sentinel/anomalies/events`
- `GET /v1/sentinel/circuit-breaker/history`
- `GET /v1/sentinel/containment/history`
- `GET /v1/sentinel/health`
- `GET /v1/sentinel/heartbeats`
- `GET /v1/sentinel/metrics`
- `GET /v1/sentinel/quarantine/registry/all`
- `GET /v1/sentinel/quarantine/{p}`
- `GET /v1/sentinel/slashing/certificates/{p}`
- `GET /v1/sentinel/slashing/merkle-root`
- `GET /v1/sentinel/staking/{p}`
- `GET /v1/sentinel/tpm/pcr-log`
- `GET /v1/sentinel/watchdog/canaries`
- `POST /v1/sentinel/anomalies/simulate`
- `POST /v1/sentinel/containment/deescalate`
- `POST /v1/sentinel/containment/emergency`
- `POST /v1/sentinel/containment/isolate-node`
- `POST /v1/sentinel/dead-mans-switch/rearm`
- `POST /v1/sentinel/heartbeat`
- `POST /v1/sentinel/heartbeat/verify`
- `POST /v1/sentinel/quarantine/challenge`
- `POST /v1/sentinel/quarantine/rehabilitate`
- `POST /v1/sentinel/slashing`
- `POST /v1/sentinel/slashing/appeals`
- `POST /v1/sentinel/slashing/arbitrate`
- `POST /v1/sentinel/staking/deposit`
- `POST /v1/sentinel/tpm/quote`
- `POST /v1/sentinel/tpm/verify-quote`
- `POST /v1/sentinel/violations`
- `POST /v1/sentinel/watchdog/restore`

</details>

<details><summary><code>stamp</code> (28 unconsumed)</summary>

- `GET /v1/stamp/cross-border/tariffs`
- `GET /v1/stamp/escrow/history`
- `GET /v1/stamp/escrow/{p}`
- `GET /v1/stamp/escrow/{p}/signatures`
- `GET /v1/stamp/fx/locks`
- `GET /v1/stamp/health`
- `GET /v1/stamp/metrics`
- `GET /v1/stamp/mirror-statement/{p}`
- `GET /v1/stamp/puf/certificates`
- `GET /v1/stamp/puf/certificates/{p}`
- `GET /v1/stamp/twins/{p}`
- `GET /v1/stamp/twins/{p}/certificate`
- `GET /v1/stamp/twins/{p}/provenance`
- `POST /v1/stamp/cross-border/manifest`
- `POST /v1/stamp/cross-border/sanctions-check`
- `POST /v1/stamp/escrow/{p}/arbitrate`
- `POST /v1/stamp/escrow/{p}/dispute`
- `POST /v1/stamp/escrow/{p}/multisig-simulate`
- `POST /v1/stamp/escrow/{p}/sign`
- `POST /v1/stamp/fx/lock-rate`
- `POST /v1/stamp/fx/locks/{p}/release`
- `POST /v1/stamp/mirror-statement`
- `POST /v1/stamp/mirror-statement/evaluate`
- `POST /v1/stamp/mirror-statement/{p}/stake/top-up`
- `POST /v1/stamp/puf-enroll`
- `POST /v1/stamp/puf/challenge`
- `POST /v1/stamp/puf/verify-response`
- `POST /v1/stamp/twins/{p}/transfer`

</details>

<details><summary><code>studio</code> (12 unconsumed)</summary>

- `DELETE /v1/studio/agents/{p}`
- `GET /v1/studio/agents/{p}`
- `GET /v1/studio/agents/{p}/executions`
- `GET /v1/studio/agents/{p}/sdk`
- `GET /v1/studio/workflows/{p}`
- `POST /v1/studio/agents/{p}/benchmarks`
- `POST /v1/studio/agents/{p}/export-dockerfile`
- `POST /v1/studio/agents/{p}/test-suite`
- `POST /v1/studio/guardrails/simulate`
- `POST /v1/studio/templates/{p}/clone`
- `POST /v1/studio/workflows/execute`
- `PUT /v1/studio/agents/{p}`

</details>

<details><summary><code>synod</code> (17 unconsumed)</summary>

- `GET /v1/synod/agents/{p}/profile`
- `GET /v1/synod/deliberation/{p}/export`
- `GET /v1/synod/deliberation/{p}/merkle-proof`
- `GET /v1/synod/deliberation/{p}/rounds`
- `GET /v1/synod/escrow/history`
- `GET /v1/synod/health`
- `GET /v1/synod/metrics`
- `GET /v1/synod/scenarios`
- `GET /v1/synod/transcripts/{p}`
- `POST /v1/synod/chamber-debate`
- `POST /v1/synod/constitutional-audit`
- `POST /v1/synod/deliberate`
- `POST /v1/synod/escrow/{p}/resolve`
- `POST /v1/synod/invariants/verify-batch`
- `POST /v1/synod/scenario/run`
- `POST /v1/synod/scenarios/matrix-run`
- `POST /v1/synod/transcripts/verify`

</details>

<details><summary><code>verdict</code> (5 unconsumed)</summary>

- `GET /v1/verdict/appeals`
- `GET /v1/verdict/categories`
- `GET /v1/verdict/disputes/{p}/precedents`
- `GET /v1/verdict/disputes/{p}/summary`
- `POST /v1/verdict/disputes/{p}/evidence/batch`

</details>

<details><summary><code>verdicts</code> (5 unconsumed)</summary>

- `GET /v1/verdicts`
- `GET /v1/verdicts/{p}`
- `GET /v1/verdicts/{p}/export`
- `GET /v1/verdicts/{p}/provenance`
- `POST /v1/verdicts/{p}/verify`

</details>

<details><summary><code>verify</code> (2 unconsumed)</summary>

- `GET /v1/verify/revocation-list`
- `GET /v1/verify/revocation-status`

</details>

<details><summary><code>waitlist</code> (28 unconsumed)</summary>

- `DELETE /v1/waitlist/webhooks/{p}`
- `GET /v1/waitlist/analytics/demographics`
- `GET /v1/waitlist/cohorts`
- `GET /v1/waitlist/compliance-frameworks`
- `GET /v1/waitlist/enterprise-pipeline`
- `GET /v1/waitlist/export/csv`
- `GET /v1/waitlist/faq`
- `GET /v1/waitlist/health`
- `GET /v1/waitlist/leaderboard`
- `GET /v1/waitlist/pow/challenge`
- `GET /v1/waitlist/referral/{p}`
- `GET /v1/waitlist/stats`
- `GET /v1/waitlist/ticket/{p}`
- `GET /v1/waitlist/ticket/{p}/badge`
- `GET /v1/waitlist/webhooks`
- `PATCH /v1/waitlist/ticket/{p}`
- `POST /v1/waitlist/admin/purge-spammers`
- `POST /v1/waitlist/cohorts`
- `POST /v1/waitlist/cohorts/invite`
- `POST /v1/waitlist/enterprise-survey`
- `POST /v1/waitlist/pow/verify`
- `POST /v1/waitlist/redeem-invite`
- `POST /v1/waitlist/simulate-load`
- `POST /v1/waitlist/ticket/lookup`
- `POST /v1/waitlist/ticket/{p}/resend-confirmation`
- `POST /v1/waitlist/ticket/{p}/verify-signature`
- `POST /v1/waitlist/ticket/{p}/vip-boost`
- `POST /v1/waitlist/webhooks`

</details>

<details><summary><code>ws</code> (25 unconsumed)</summary>

- `DELETE /v1/ws/channels/{p}`
- `DELETE /v1/ws/clients/{p}`
- `GET /v1/ws/alerts/active`
- `GET /v1/ws/clients`
- `GET /v1/ws/filters/redaction-rules`
- `GET /v1/ws/replay/{p}`
- `GET /v1/ws/simulator/status`
- `GET /v1/ws/stats/channels`
- `GET /v1/ws/topology/cockpit`
- `POST /v1/ws/alerts/ack`
- `POST /v1/ws/broadcast`
- `POST /v1/ws/channels/create`
- `POST /v1/ws/emit/defcon`
- `POST /v1/ws/emit/heartbeat`
- `POST /v1/ws/emit/receipt`
- `POST /v1/ws/filters/redaction-rules`
- `POST /v1/ws/filters/simulate`
- `POST /v1/ws/health/sweep`
- `POST /v1/ws/replay/{p}/purge`
- `POST /v1/ws/simulator/start`
- `POST /v1/ws/simulator/stop`
- `WEBSOCKET /v1/ws/conclave`
- `WEBSOCKET /v1/ws/machina`
- `WEBSOCKET /v1/ws/sentinel`
- `WEBSOCKET /v1/ws/synod`

</details>

## 5. BACKEND REQUESTS (Read-Only Findings)

1. **Restart stale gateway on `:8002` (PID `2154`, started Dec 21):** `router.py` mounts `kun.router`, yet live `:8002/openapi.json` has `kun paths=[]` (`GET /v1/kun/claim-status` returns `404`). `KunClaims.svelte` renders the labelled `MOCK · backend not running / stale` fallback (`LAST KNOWN` from `src/lib/kunNumbers.ts` at `28dcd2d0`, `NOT_CERTIFIABLE`, `claim withdrawn`; unconfirmed sub-fields `null` until served live).
2. **Contract defect (`scripts/plane-coverage-ledger.json`):** Plane name `review vote` contains a space in `docs/API_CONTRACT.md` / `src/lib/api-contract.ts` — fix at the generator source.
3. **Unconsumed families:** `agent` (2), `mcp` (3), `escrow` (5), `verdicts` (5), plus partial coverage across `billing`, `citadel`, `conduit`, `fleet`, `oracle`, `sentinel`, `stamp`, `waitlist`, `ws`.

---

## Step 41 Verified Snapshot (2026-12-24, baseline `c3ee546f`)

Historical sections above remain unchanged for audit continuity. Current frontend state on `harmos-frontend-v2`:

- **Auth & Account:** Forgot/reset password (`#/reset-password`, URL token stripping), passkey registration (`PasskeySignIn.svelte` + `src/lib/passkey.ts`), `.core-logo` screen-blend (`src/styles/sovereign-tier.css`), unused `a:focus-visible` selector removed (`Auth.svelte`), scopes/sessions/API keys/password change + audit log (`OperatorProfile.svelte`).
- **API Seam Coverage (zero raw `fetch()` outside `src/lib/api.ts` and `src/lib/ask.api.ts`; `CommandPalette.svelte:489` is a comment block):**
  - `src/lib/api.ts`: `gateway.trees.*` (`list`, `consistency`, `proof`), `gateway.proof.summary`, `gateway.verify.*` (`conservation`, `revocationList`, `revocationStatus`), `gateway.presenter.*` (`health`, `ask`, `speak`, `transcribe`), `gateway.conclave.merkleStatus()`, `bazar` (`50/50` via `DISPUTE_API_PREFIX`), `agora` (`41/41`), `verdict` (`34/34`), `merkle` (`1/1`), `receipts` (`8/8`).
  - `src/lib/ask.api.ts`: added `health()` (`/v1/ask/meta/health`), `policy()` (`/v1/ask/meta/policy`), and `evidence()` (`/v1/ask/query/{query_id}/evidence`) — `18/18` live routes wrapped.
  - `src/lib/api-contract.ts`: added `/v1/trees/consistency` and `/v1/verify/revocation-status`.
- **Core Proof/Tree Surfaces:** `TreesView.svelte`, `VerifyHome.svelte`, `ProofCheck.svelte`, `ProofForge.svelte`, and `ReceiptProof.svelte` wired with `ProvChip` and error/loading handling; `HarmosAgent.svelte` routed through `gateway.presenter.*` and `BootStatusPanel.svelte` through `gateway.trees.list()` / `gateway.verify.revocationList()`.
- **Copy, Boot & Voice:**
  - `BootSequence.svelte`: clean H logo, blue center pulse, `VERIFICATION CORE`, all 10 `BEATS` rewritten, `CORE TOOLS`.
  - `BootStatusPanel.svelte`, `ProofPanel.svelte`, `HarmosAgent.svelte`, `MerkleAscent.svelte`: plain-English labels.
  - All `70/70` disk routes covered with plain-English subtitles (`Bazar` = people & community trading; `Agora` = AI agents; `KunClaims.svelte` reads live registry ceilings with `src/lib/kunNumbers.ts` LAST KNOWN fallback; `NOT_CERTIFIABLE` and `claim withdrawn` strictly preserved). `PasskeySignIn.svelte` text left unchanged to preserve `interaction.test.mjs` test 35.
  - `src/lib/speechText.js`: TTS pronunciation normalization added for hyphenated standards, acronyms, and long hex digests.
- **Deferred / External Items:** `/v1/verify/conservation` UI caller (requires verified POST request shape), 18 unwrapped `/v1/stamp/*` routes, backend `:8002` restart for `/v1/kun/claim-status`, backend presenter knowledge corpus updates, and interactive real-browser QA (mic/STT/TTS, visual layout).

---

## Step 48 Verified Snapshot (2026-12-24, baseline `28dcd2d0`, KUN-FL L7 `28dcd2d0`)

- **Step 43 (`c689dc40`):** Cleared retired hardware/TEE/WASM/PQ wording across 14 files (`retired-claim`: 12 → 0) and updated stale `Codex.svelte` council/inference copy.
- **Step 45 (`4e9bffcb`):** Centralized KUN fallback constants in `src/lib/kunNumbers.ts`; refactored `src/routes/KunClaims.svelte` with `<ProvChip/>`, loading/empty/error states, live ceiling/profile reads (no stale fallback ceilings mixed into a live reply), and optional parsing for live figure/width/root/commit fields.
- **Step 47 (`e9b52f6f`):** Cleared genuine user-visible `numeral-in-prose` (42 → 28; remaining mostly comments) and `missing-status` (94 → 72; remaining mostly TS identifiers/CSS/`wasMoved`) hits across 15 files (`plain-language-scan`: 138 → 102 errors).
- **Step 48 (this commit):** Updated `src/lib/kunNumbers.ts` to landed commit `28dcd2d0` (`KUN-FL L7`, `end_to_end_bits: 992.0`, reported `gate 60/60`, `2 029 passed / 0 failed`). Unconfirmed ceiling/deep-layer/metadata sub-fields are `null` (`not reported`) so earlier L6 values are never attributed to `28dcd2d0`. `NOT_CERTIFIABLE`, `claim withdrawn`, and `MOCK · backend not running / stale` fallback remain intact; `KunClaims.svelte` null-guards `deep_fs_bits` and flags pre-L7 open items for live verification.

---

## Step 52 Verified Snapshot (2026-12-24, baseline `836926cb`)

- **Step 49A (`168ea1d4`):** Added live `figure` block parsing to `KunClaims.svelte` and moved `src/lib/kunNumbers.ts` fallback to L7 `28dcd2d0`.
- **Step 51 (`836926cb`):** Tightened primary nav (`TopBar`, `ModuleDock`, `Landing` quick strip) to `Bazar · Agora · Verify · KUN` + `Profile`; rebuilt `OperatorProfile.svelte` with `Identity`, `Security`, `Activity`, `Reputation & Standing`, `Preferences`, and `Labs · Operator Console` (`BETA · SIM` badges when not live; deep links preserved); wired `gateway.conclave.merkleStatus()`; cached `bzToken()` out of Svelte 5 derivations/templates.
- **Step 52 (this commit):** Filled `src/lib/kunNumbers.ts` fallback with confirmed `28dcd2d0` values (`HARMOS-W2048-v1`, `256`-byte roots, `num_queries: 130`, `proximity_bits: 1040.0`, `fs_bits: 1081.888725`, `commit_bits: 992.0`, `challenge_bits: 1073.888725`, `hash_bits: 1024`, `end_to_end_bits: 992.0`, ceilings `526.15` / `682`, `claim_withdrawn: true`); rendered exact withdrawn-claim copy and the compact breakdown panel in `KunClaims.svelte` reading live endpoint values first with `LAST KNOWN · backend not running` fallback only when unreachable or omitted.

---

## Step 53–54 Verified Snapshot (2026-12-24, baseline `4599e7ac`)

- **Step 53 prefix-aware OpenAPI verification (`:8002`):**
  - `bazar`: `50/50` (`src/lib/api.ts:1403` uses `${DISPUTE_API_PREFIX}/bazar/stats/public${qs(...)}`)
  - `agora`: `41/41`
  - `trees`: `3/3` (`src/lib/api.ts:1430, 1433, 1435`)
  - `proof`: `1/1`
  - `verify`: `3/3` (`src/lib/api.ts:1451` handles `revocation-status`)
  - `presenter`: `4/4`
  - `ask`: `18/18` (`meta/health`, `meta/policy`, `query/{id}/evidence` present)
  - `merkle`: `1/1` (called via `gateway.conclave.merkleStatus()`)
  - `receipts`: `8/8` (`14` caller files)
  - `auth`: `24/26` (unmatched: retired `/v1/auth/glyph/check`, `/v1/auth/glyph/verify`)
  - `stamp`: `15/34` (`19` unwrapped routes queued for Step 55)
  - `kun`: `0/0` on live `:8002` pending backend restart (`KunClaims.svelte` reads live `figure.*` once served)
- **Raw `fetch()` audit:** `0` real raw `fetch()` calls outside `src/lib/api.ts` and `src/lib/ask.api.ts` (`CommandPalette.svelte:489` is a comment).
- **KUN plain-language scan:** `src/routes/KunClaims.svelte` has `0` errors (`27` `inline-english` warnings). Repo total before Step 54: `210` files, `102` errors, `1,690` warnings.
- **`PublicReceipt.svelte`:** delegates loading to `loadReceipt(receiptId)` with `verify.loading`/`verify.error`, `<ProvChip/>`, and loading/error views.
- **Step 54 (this commit):** Generalized `SynodModule.svelte:721` footer count (`16 PANELS · 16 ENDPOINTS` → `SYNOD PANELS · MAPPED ENDPOINTS`) and synced this matrix through Step 53.

---

## Step 55 Verified Snapshot (2026-12-24, baseline `62a04d71`)

- **`src/lib/api.ts` (`stamp` plane):** Added all 19 previously unwrapped `/v1/stamp/*` wrappers (`cross-border/sanctions-check`, `cross-border/tariffs`, `escrow/history`, `escrow/{id}/multisig-simulate`, `escrow/{id}/signatures`, `fx/locks`, `fx/locks/{id}/release`, `fx/quotes/{pair}`, `health`, `metrics`, `mirror-statement/{id}`, `mirror-statement/{id}/stake/top-up`, `puf/certificates`, `puf/certificates/{id}`, `puf/challenge`, `puf/verify-response`, `twins/{id}/certificate`, `twins/{id}/provenance`, `twins/{id}/transfer`) → `stamp` coverage **`34/34`**.
- **`src/routes/VerifyHome.svelte`:** Added paste-JSON conservation statement checker calling `POST /v1/verify/conservation` (`gateway.verify.conservation`) with required-field check, `<ProvChip/>`, and loading/error/JSON result display.
- **`src/routes/OperatorProfile.svelte`:** Added shareable `#/profile?section=<tab>` deep-linking (via `route.raw` + `go()`), upgraded Bazar deal links to `#/bazar/deal/<id>`, and surfaced live `gateway.bazar.engineHealth()` status inside `Labs`.
- **Intentional carry-overs / backend-owned:** `:8002` restart for live `GET /v1/kun/claim-status`, `POST /v1/auth/sessions/revoke-others`, presenter service docs refresh, `API_PLANES` `"review vote"` check, `schemaReport` admin helper, and `App.svelte` global focus/disabled CSS warnings.
