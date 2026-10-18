# HARMOS AI Q-DECK — PROJECT STATUS
# Generated: 2026-10-05
# Resume Reference: If chat window fills, give this file to the AI

## PROJECT IDENTITY
- Name: Harmos AI Q-Deck Frontend
- Stack: Svelte 5 + Vite + TypeScript + CSS Animations (NO WebGL)
- Port: 3001 (systemd service: harmos-frontend.service)
- Build Gate: `svelte-check --tsconfig ./tsconfig.json` must pass 0 errors
- Sacred Triad Colors: Cyan #00e5ff, Violet #a855f7, Amber #f59e0b
- Background: #020406
- Font: JetBrains Mono + Orbitron
- Router: Hash router (#/cockpit, #/synod, etc.)
- Gate: glyph-sequence lock (sequence intentionally undocumented)

## FLOW
BootSequence (story) → GateLock → Q-Deck Dashboard → Module Pages

## ROUTES (13 total) — ALL WIRED IN APP.SVELTE
| Route | Component | Status | Notes |
|-------|-----------|--------|-------|
| / | Landing.svelte | DONE | Redirects to cockpit if unlocked |
| /cockpit | Cockpit.svelte | DONE | ModuleGrid added below SovereignChamber |
| /auth | Auth.svelte | DONE | SovereignSigil removed, may need redesign |
| /studio | Studio.svelte | UNKNOWN | Not reviewed |
| /explorer | Explorer.svelte | UNKNOWN | Not reviewed |
| /synod | SynodModule.svelte | DONE | Glass UI, metrics, wards, mobile CSS |
| /oracle | OracleModule.svelte | DONE | Glass UI, metrics, wards, mobile CSS |
| /genesis | GenesisModule.svelte | DONE | Glass UI, metrics, wards, mobile CSS |
| /citadel | CitadelModule.svelte | DONE | Glass UI, metrics, wards, mobile CSS |
| /conduit | ConduitModule.svelte | DONE | Glass UI, metrics, wards, mobile CSS |
| /machina | MachinaModule.svelte | DONE | Glass UI, metrics, wards, mobile CSS |
| /stamp | StampModule.svelte | DONE | Glass UI, metrics, wards, mobile CSS |
| /fleet | FleetModule.svelte | DONE | Glass UI, metrics, wards, mobile CSS |

## COMPONENTS (Active)
- BootSequence.svelte — Rich triptych with live telemetry wings
- GateLock.svelte — CURRENTLY BEING REDESIGNED (Terminal Convergence)
- SovereignChamber.svelte — Centerpiece of cockpit
- TopBar.svelte — Navigation spine
- ModulePanel.svelte — Rail cards (has canvas sparkline)
- ModuleGrid.svelte — 8 module cards in cockpit center (NEW)
- FocusOverlay.svelte — Focus mode overlay
- SystemDeck.svelte — Command strip
- EventTicker.svelte — Live event feed
- OnboardingTour.svelte — First-time guide
- CommandPalette.svelte — ⌘K palette
- QuickActionOrb.svelte — Floating action button
- ReceiptStream.svelte — Receipt flow
- ThreatRadar.svelte — Threat visualization
- DataProvenanceRibbon.svelte — Truth footer
- ConsensusOrbital.svelte — Consensus display

## COMPONENTS (Deleted / To Delete)
| File | Status | Why |
|------|--------|-----|
| ConclaveConsole.svelte | DELETED | Dead code |
| CeremonyOverlay.svelte | DELETED | Dead code |
| ConduitMesh.svelte | SAFE TO DELETE | WebGL, unused |
| QuantumNoise.svelte | SAFE TO DELETE | WebGL, unused |
| SovereignSigil.svelte | SAFE TO DELETE | WebGL, unused |
| realmmap.ts | SAFE TO DELETE | Three.js, 18KB, no imports |
| AudioEngine.svelte | KEEP | Sound effects (wire later) |
| KeyboardChord.svelte | KEEP | Keyboard shortcuts |
| ModulePeek.svelte | KEEP | Hover previews |
| OriginBrief.svelte | KEEP | Onboarding story |
| RouteTransition.svelte | KEEP | Page transitions |
| ScreenWakeLock.svelte | KEEP | Prevents sleep |
| ToastStack.svelte | KEEP | Notifications |

## LIB FILES
- gateState.svelte.ts — Gate phase machine (story/lock/deck)
- router.svelte.ts — Hash router
- cockpit.svelte.ts — Cockpit state
- live.svelte.ts — Live data feed
- moduleStats.svelte.ts — Module statistics
- tutorial.svelte.ts — Tour logic
- api.ts — API contracts (has ConclaveConsole comments only)

## WHAT'S VERIFIED
✓ svelte-check: 0 errors, 22 warnings
✓ Build: passes, ~220KB single JS bundle
✓ Server: 200 OK on all 10 tested routes
✓ Three.js: Fully purged from bundle
✓ Mobile viewport meta tag present
✓ ModuleGrid navigation cards render in cockpit
✓ All 8 module pages have glass UI + mobile CSS

## WHAT'S NOT VERIFIED
✗ Mobile testing on real device (only DevTools simulated)
✗ GateLock redesign (in progress — Terminal Convergence)
✗ Studio/Explorer/Auth page quality (not reviewed)
✗ Live gateway data connection (all pages show static stubs)
✗ Cockpit empty space fix (CSS changed but not visually confirmed)
✗ ModuleGrid click navigation (wired but not end-to-end tested)

## WHAT'S LEFT TO BUILD
### Priority 1 (Critical)
1. GateLock holographic redesign — Terminal Convergence
   - Full screen layout (not popup)
   - 3 panels: telemetry + glyph matrix + threat radar
   - Alien glyph symbols (⬡ ⧆ ⧈ ⧉ ⊕ ⊗ ⊘ ⊙ ⧊ ⧋ ⧌ ⧍)
   - Glyph Matrix unlock (4-tap sequence, "H" shape)
   - All CSS animations (no WebGL)
   - Mobile responsive

2. Cockpit navigation — ModuleGrid cards clickable to module pages

### Priority 2 (Important)
3. Live gateway data — Wire fetch() from FastAPI :8002
4. Auth page redesign — World-class glass UI
5. Studio page redesign — World-class glass UI
6. Explorer page redesign — World-class glass UI
7. Landing page redesign — World-class glass UI

### Priority 3 (Polish)
8. Mobile testing all 13 routes on iPhone SE viewport
9. Clean remaining ghost components
10. Add sound effects (AudioEngine) to unlock
11. Add toast notifications (ToastStack) for actions
12. Screen wake lock for long sessions

## DESIGN STANDARD (Apply to ALL screens)
- Full screen — no empty space anywhere
- Glassmorphism panels with backdrop blur
- Sacred triad colors only
- Live CSS animations on every element
- Mobile-first responsive (test 375px width)
- Monospace labels + Orbitron headers
- All text readable, no overlap
- Production-grade: svelte-check 0 errors before build
