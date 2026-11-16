# Frontend reconciliation worklist (2026-11-16)
> SUPERSEDED. The live frontend now carries the Q-DECK screens, the owner's boot screen and audio (ledger appendix U). The Q-DECK folder is removed from disk and kept in git history. Current facts: `docs/collab/PROJECT_ROADMAP_AND_STAGES_2026-11-16.md` section 2. This file is a snapshot.

Live app: `harmos-frontend-v2/` (kept as the base, per the founder's instruction).
Q-DECK versions: `harmos-frontend-qdeck/src/` (kept, unchanged).
Each row is a file that exists at the same path on both sides with different content.
Decide per file: keep local (default), take Q-DECK, or combine. Lines shown are local / Q-DECK.

| File (under src/) | Local lines | Q-DECK lines |
|---|---|---|
| `App.svelte` | 314 | 310 |
| `app.css` | 1415 | 1355 |
| `components/ActiveOperations.svelte` | 293 | 293 |
| `components/BootSequence.svelte` | 391 | 688 |
| `components/CommandPalette.svelte` | 510 | 510 |
| `components/ConsensusOrbital.svelte` | 111 | 111 |
| `components/DataProvenanceRibbon.svelte` | 49 | 49 |
| `components/DeckDock.svelte` | 121 | 121 |
| `components/DeckWidgets.svelte` | 210 | 210 |
| `components/EconomyFlow.svelte` | 164 | 164 |
| `components/EventTicker.svelte` | 501 | 501 |
| `components/FocusOverlay.svelte` | 606 | 606 |
| `components/GateLock.svelte` | 566 | 565 |
| `components/HarmosAgent.svelte` | 662 | 330 |
| `components/LockOverlay.svelte` | 112 | 112 |
| `components/ModuleDock.svelte` | 194 | 193 |
| `components/ModuleGrid.svelte` | 109 | 101 |
| `components/ModulePanel.svelte` | 547 | 547 |
| `components/OnboardingTour.svelte` | 154 | 154 |
| `components/QuickActionOrb.svelte` | 205 | 205 |
| `components/RailTelemetry.svelte` | 164 | 163 |
| `components/ReceiptStream.svelte` | 99 | 99 |
| `components/RevenueSplitRing.svelte` | 137 | 137 |
| `components/SovereignChamber.svelte` | 510 | 509 |
| `components/SquareTape.svelte` | 225 | 225 |
| `components/SystemDeck.svelte` | 491 | 491 |
| `components/ThreatRadar.svelte` | 73 | 73 |
| `components/TopBar.svelte` | 193 | 192 |
| `components/VerdictFeed.svelte` | 131 | 130 |
| `components/popups/DeckPopup.svelte` | 157 | 157 |
| `components/popups/OperatorPopup.svelte` | 167 | 167 |
| `components/popups/PopupSection.svelte` | 72 | 72 |
| `lib/api.ts` | 1319 | 1317 |
| `lib/bazar.svelte.ts` | 259 | 259 |
| `lib/cockpit.svelte.ts` | 127 | 132 |
| `lib/mock.ts` | 87 | 87 |
| `lib/revenue.ts` | 53 | 52 |
| `lib/router.svelte.ts` | 32 | 28 |
| `main.ts` | 13 | 10 |
| `routes/AgoraModule.svelte` | 974 | 973 |
| `routes/Auth.svelte` | 487 | 487 |
| `routes/CitadelModule.svelte` | 900 | 899 |
| `routes/Cockpit.svelte` | 581 | 581 |
| `routes/Codex.svelte` | 734 | 734 |
| `routes/ConduitModule.svelte` | 594 | 593 |
| `routes/CustodianModule.svelte` | 930 | 929 |
| `routes/Explorer.svelte` | 589 | 589 |
| `routes/FleetModule.svelte` | 1003 | 1002 |
| `routes/GenesisModule.svelte` | 646 | 645 |
| `routes/HeraldModule.svelte` | 857 | 856 |
| `routes/Landing.svelte` | 535 | 534 |
| `routes/MachinaModule.svelte` | 864 | 863 |
| `routes/OracleModule.svelte` | 1229 | 1215 |
| `routes/SentinelModule.svelte` | 1004 | 1003 |
| `routes/StampModule.svelte` | 1002 | 1001 |
| `routes/Studio.svelte` | 597 | 597 |
| `routes/SynodModule.svelte` | 1080 | 1079 |
| `routes/VerdictModule.svelte` | 1035 | 1034 |
| `routes/ask/AnswerCard.svelte` | 1336 | 1336 |
| `routes/ask/AskHome.svelte` | 1686 | 1685 |
| `routes/ask/EvidenceDrawer.svelte` | 1198 | 1198 |
| `routes/ask/PublicReceipt.svelte` | 1121 | 1120 |
| `routes/ask/RepairBlock.svelte` | 1094 | 1094 |
| `routes/ask/VerdictStrip.svelte` | 1189 | 1189 |
| `routes/bazar/AppealRoom.svelte` | 229 | 228 |
| `routes/bazar/BazarApp.svelte` | 630 | 629 |
| `routes/bazar/CourtDocket.svelte` | 316 | 315 |
| `routes/bazar/DealInvite.svelte` | 171 | 171 |
| `routes/bazar/DealRoom.svelte` | 575 | 575 |
| `routes/bazar/DealsInbox.svelte` | 220 | 220 |
| `routes/bazar/DisputeRoom.svelte` | 192 | 192 |
| `routes/bazar/EditListing.svelte` | 267 | 267 |
| `routes/bazar/EnterGate.svelte` | 387 | 386 |
| `routes/bazar/FlagDetail.svelte` | 279 | 279 |
| `routes/bazar/FlagsCabinet.svelte` | 199 | 199 |
| `routes/bazar/FoundRealm.svelte` | 195 | 195 |
| `routes/bazar/HeraldPassport.svelte` | 215 | 214 |
| `routes/bazar/ListingCard.svelte` | 242 | 242 |
| `routes/bazar/MyPassport.svelte` | 518 | 518 |
| `routes/bazar/ObserverVeil.svelte` | 179 | 179 |
| `routes/bazar/ProfileEdit.svelte` | 243 | 243 |
| `routes/bazar/RealmDashboard.svelte` | 213 | 213 |
| `routes/bazar/RealmDisputes.svelte` | 192 | 192 |
| `routes/bazar/RealmPage.svelte` | 192 | 191 |
| `routes/bazar/RealmRoster.svelte` | 273 | 273 |
| `routes/bazar/RealmStudio.svelte` | 264 | 263 |
| `routes/bazar/RealmWidgets.svelte` | 197 | 197 |
| `routes/bazar/SellListing.svelte` | 535 | 535 |
| `routes/bazar/SentinelConsole.svelte` | 255 | 255 |
| `routes/bazar/SettingsPage.svelte` | 264 | 264 |
| `routes/bazar/Square.svelte` | 574 | 574 |
| `routes/bazar/SynodBench.svelte` | 228 | 227 |
| `routes/bazar/w/ChainRiver.svelte` | 147 | 147 |
| `routes/bazar/w/CourtReveal.svelte` | 128 | 128 |
| `routes/bazar/w/DropZone.svelte` | 168 | 168 |
| `routes/bazar/w/MerkleRain.svelte` | 161 | 160 |
| `routes/bazar/w/TrustTags.svelte` | 150 | 150 |
| `routes/bazar/w/VerdictBadge.svelte` | 117 | 117 |
| `routes/bazar/w/WardConstellation.svelte` | 124 | 124 |
| `styles/bazar-exchange.css` | 76 | 74 |
| `styles/sovereign-tier.css` | 251 | 251 |

Total differing files: 101.

## Q-DECK-only file, not yet merged

- `src/components/AudioToggle.svelte` (Q-DECK). Not copied into the live app. It needs the audio state
  (`toggleAudio`, `audioEnabled`) that exists only in the Q-DECK `src/lib/cockpit.svelte.ts`. Nothing imports it.
  Bring it across together with that state, in the reconciliation of `lib/cockpit.svelte.ts` (row above).

## Outside src/ (recorded at removal of the Q-DECK folder)

Sixteen files outside `src/` also differed between the two frontends. The Q-DECK folder is removed. Its
full tree is in git history (`c360155`) and in the snapshot archive. Items: `CODE_STANDARD.md`,
`PROJECT-BLUEPRINT.md`, `PROJECT_STATUS.md`, `README.md`, `package.json`, `package-lock.json`, `tsconfig.json`,
`vite.config.ts`, and the `docs/` files (user guide, audits, blueprint, design). These are not in the live app's
build, except the root configs, which the live app keeps.

## Deep check: animation and graphics not yet in the live app (2026-11-16)

Line-level comparison of animation, transition, keyframe, canvas and timer code. A count means Q-DECK has that line and yours does not, verbatim. Reworded code can still appear here, so each file needs review.

Total: 231 lines across 24 files.

| File (under src/) | Q-DECK lines not in live app |
|---|---|
| `components/BootSequence.svelte` | 68 |
| `routes/OracleModule.svelte` | 24 |
| `routes/SynodModule.svelte` | 18 |
| `components/GateLock.svelte` | 14 |
| `routes/FleetModule.svelte` | 13 |
| `routes/Landing.svelte` | 12 |
| `routes/StampModule.svelte` | 11 |
| `routes/MachinaModule.svelte` | 9 |
| `routes/CitadelModule.svelte` | 9 |
| `routes/AgoraModule.svelte` | 8 |
| `components/SovereignChamber.svelte` | 7 |
| `routes/GenesisModule.svelte` | 6 |
| `routes/VerdictModule.svelte` | 5 |
| `routes/SentinelModule.svelte` | 5 |
| `components/HarmosAgent.svelte` | 5 |
| `routes/HeraldModule.svelte` | 4 |
| `routes/CustodianModule.svelte` | 4 |
| `routes/ConduitModule.svelte` | 2 |
| `components/EconomyFlow.svelte` | 2 |
| `routes/bazar/BazarApp.svelte` | 1 |
| `routes/Codex.svelte` | 1 |
| `components/ThreatRadar.svelte` | 1 |
| `components/FocusOverlay.svelte` | 1 |
| `app.css` | 1 |
