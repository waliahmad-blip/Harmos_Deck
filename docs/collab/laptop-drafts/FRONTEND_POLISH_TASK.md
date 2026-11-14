# FRONTEND_POLISH_TASK.md — Svelte 5 additive polish

Status: READY TO ISSUE, but BLOCKED until C21 lifts.
Do not send this to the builder before the sanitized builder is closure-clean
and the guard returns BUNDLE_GUARD_OK.

## 0. Measured framework facts

Read from harmos-frontend-v2/package.json and svelte.config.js:

| Item | Value |
|---|---|
| svelte | ^5.19.0 |
| @sveltejs/vite-plugin-svelte | ^5.0.3 |
| vite | ^6.1.0 |
| svelte-check | ^4.7.6 |
| svelte.config.js | uses vitePreprocess |
| SvelteKit | NOT present. This is Svelte 5 + Vite. |
| .svelte files | 96 |
| .svelte.ts / .svelte.js runes files | 11 |
| .jsx / .tsx / .vue in builder HEAD | none |
| Frontend files surviving closure | 144 of 144 |

Runes files observed: motion.svelte.ts, moduleStats.svelte.ts,
gateState.svelte.ts, bitcoinTip.svelte.ts, router.svelte.ts.

## 1. Hard constraints

- Svelte 5 runes + Vite 6. No React, no Vue, no SvelteKit migration.
- Every new duration and easing is ADDED to motionRegistry.ts.
  Existing entries must not be edited, retimed, or renamed. Additive diff only.
- Every colour derives from THEME_CONTRACT.md tokens. Variants via color-mix
  in OKLCH. No hardcoded hex, no hardcoded rgba.
- No second motion library. No GSAP, no Motion One, no animejs. The registry is
  the single source of motion truth.
- No new runtime dependency in phases 1 through 4.
- No new parallel state. Read the existing runes stores. Do not create a
  competing store for something that already has one.
- prefers-reduced-motion: new effects DISABLED, not slowed.
- Do not modify existing component animations. Add alongside them.
- Sound: off by default. This is a verification console. Silence is correct.

## 2. Scope

IN SCOPE, may edit:
    harmos-frontend-v2/src/lib/motionRegistry.ts        additive only
    harmos-frontend-v2/src/lib/motion.svelte.ts         additive only
    new files under harmos-frontend-v2/src/lib/ and src/components/
    THEME_CONTRACT.md                                   only if a token is
                                                        genuinely missing,
                                                        and flag it

OUT OF SCOPE, do not touch — other workers have uncommitted edits:
    harmos-frontend-v2/package.json
    harmos-frontend-v2/src/components/BootSequence.svelte
    harmos-frontend-v2/src/lib/api.ts
    harmos-frontend-v2/scripts/

OUT OF SCOPE, absolute:
    any backend file
    any T3 path
    WIRE_FORMAT.md
    the ledger

No drive-by refactors. No renaming. No reformatting untouched files.
The founder commits by explicit path.

## 3. Known blocker before phase 4

harmos-frontend-v2/src/lib/bitcoinTip.svelte.ts is UNTRACKED in the main repo.
The sanitized builder is built from HEAD tracked files only. Therefore this
file is ABSENT from the builder.

Consequence: phase 4 cannot be issued to the cloud seat until either
  a) the founder commits that file by explicit path, or
  b) phase 4 moves to the local seat.

Do not assume the store exists in the builder. Verify with:

    git -C "$B" ls-files | grep bitcoinTip

If it returns nothing, phase 4 is blocked. Report that, do not work around it.

## 4. Phase 1 — platform polish, zero new dependencies

Deliver complete before starting phase 2.

- Token-derived variants using color-mix in OKLCH for hover, active, focus,
  and glow states. No new palette values.
- Themed scrollbars: scrollbar-color and scrollbar-width, plus the
  ::-webkit-scrollbar family. Currently browser-default grey breaks the palette.
- @property registered custom properties to make gradient stops and hues
  genuinely interpolatable.
- A low-contrast animated mesh background behind the app shell, built from
  @property-animated gradients. Must never compete with text contrast.
- text-wrap: balance on headings, pretty on body where supported.
- content-visibility: auto on long Chronicle-style lists.
- @container queries for panel-level responsiveness instead of viewport
  guessing.
- Scroll-driven reveals via animation-timeline where supported, replacing
  IntersectionObserver work rather than adding to it.
- View Transitions for route changes, hooked into the existing
  router.svelte.ts. Must not alter routing behaviour.

Every feature-detected with @supports or CSS.supports. Fallback is a static,
correct presentation, never a broken one.

BROWSER SUPPORT: do not assert a support matrix from memory. Report what you
verified, how you verified it, and what the fallback does. Scroll-driven
animations and View Transitions have uneven support; treat both as progressive
enhancement only.

## 5. Phase 2 — Merkle tree visualization, SVG

SVG, not canvas. Crisp at any DPI, accessible, cheap.

- Renders the day tree, the checkpoint tree, and the registry as distinct
  views, with the per-tree domain tags from D-3 labelled.
- Leaf insertion and audit-path highlight timed from motionRegistry entries
  added in this phase.
- On verify, illuminate leaf to day_root, then to checkpoint_root, then to
  the anchor. The path is the explanation.
- Day tree is a sorted-set commitment. Do NOT offer or animate a consistency
  proof for a day tree. D149 forbids it.
- Proof must display the tree size it verifies against.
- Empty state is mandatory and truthful. See section 11.

## 6. Phase 3 — deterministic hash glyphs

- SVG glyph derived from actual digest bytes. Same input produces the same
  glyph, always. No randomness, no time input.
- Used for key IDs and receipt digests.
- Must be labelled as an identification aid, NOT a verification result.
  A matching glyph is not proof of anything. State that in the component's
  accessible description.
- No security property may be implied by the glyph's appearance.

## 7. Phase 4 — anchor confirmation depth  BLOCKED, see section 3

- Depth meter with the D-14 states: PENDING below 6 confirmations, SETTLED at
  6 or more, REORGED when the root leaves the canonical chain.
- Calendar availability is a SEPARATE indicator. Calendar loss must not render
  as INVALID or as loss of anchoring.
- Never display "permanent" before a block height exists.
- Subtle pulse on new block, registry-timed.

## 8. Phase 5 — ambient shader  OPTIONAL, approval required

Only after phases 1 through 4 are accepted, and only with explicit founder
approval measured against cost.

- CSS mesh from phase 1 is the baseline. The shader is an enhancement, never
  a requirement.
- Single full-bleed fragment plane. One draw call.
- Lazy-loaded. DPR capped at 1.5. Paused on tab-hide.
- Behind a capability check with the CSS fallback intact.
- Disabled on prefers-reduced-motion.
- Report measured bundle-size and frame-time cost before and after.
- If a library is proposed, report its exact version, licence, maintenance
  status, and byte cost. Do not invent version numbers.

## 9. Accessibility requirements — previously unspecified, now binding

- Every colour variant produced by color-mix must be MEASURED for contrast
  against its actual background. Report the ratios. Do not eyeball it.
- Focus indicators must remain visible after the new variants are applied.
  Tab through every touched surface and report.
- The Merkle SVG needs a text alternative describing what it shows and the
  current verification state. Decorative sub-elements marked aria-hidden.
- Hash glyphs need an accessible label stating they are identification aids.
- Any new interactive element is keyboard reachable and operable.
- Anchor status changes announced via a polite live region, not a modal.
- No information conveyed by colour alone.
- prefers-reduced-motion honoured everywhere, verified by toggling it.

## 10. Performance and bundle budgets

- Animate transform and opacity only. No animating width, height, top, left,
  or anything that triggers layout.
- No layout thrash. No forced synchronous reflow in an animation path.
- Report bundle size before and after each phase.
- Phases 1 through 4 add ZERO new runtime dependencies. State that explicitly
  in the diff summary.
- Report frame timing on the mesh background and on the Merkle animation.
- content-visibility applied where lists are long.

## 11. Truthful empty states — critical

Measured deployment fact: ask_receipts holds zero rows, no epoch root exists,
nothing is anchored.

Therefore:
- The Merkle tree renders an honest empty state, not sample leaves.
- The anchor meter renders an honest unanchored state, not a fake height.
- Hash glyphs render only for real digests.
- Synthetic or demo data is FORBIDDEN in any production path. If demo data is
  useful for development, it sits behind an explicit dev-only flag, is clearly
  labelled on screen, and cannot appear in a production build.

A visualization that implies receipts exist when none do is a false claim,
and it is worse than no visualization.

## 12. Claim discipline review gate

Before submitting the diff, grep your own additions for forbidden strings and
concepts. None of these may appear in any label, tooltip, aria description,
or animation caption:

- "zero-knowledge" or "ZK" applied to the conservation proof
- "post-quantum", "quantum-safe", "quantum-resistant", "quantum-proof" applied
  to the conservation proof or to BN254
- "permanent" before a Bitcoin block height exists
- "accurate" as a verdict
- any superlative without its measure, comparator, and date

The conservation proof is public-input and not post-quantum. It is quarantined;
no receipt validity depends on it. Visuals must not outrun the ledger.

## 13. Acceptance procedure

The builder cannot run Bash. Bash is denied in the builder seat. Therefore:

1. Read harmos-frontend-v2/package.json and REPORT the actual script names.
   Do not invent commands. Do not assume a "check" or "build" script exists.
2. Output the diff and a test plan naming the exact commands the founder
   should run, taken from the scripts you actually read.
3. Do NOT claim tests pass. You cannot run them.
4. The founder runs type-check, lint, build, and any test script, plus a
   manual pass with prefers-reduced-motion toggled and keyboard navigation.

## 14. Deliverable format

Per phase:
- the diff
- list of files added and files modified
- motionRegistry entries ADDED, with a statement that no existing entry changed
- any THEME_CONTRACT token added, flagged
- contrast measurements
- bundle size before and after
- browser support verified, with method and fallback behaviour
- test plan with real script names
- explicit statement of what is NOT done

## 15. Rollback

Each phase must be independently revertable. No phase may depend on a later
phase. If phase 2 is reverted, phase 1 still works.

## 16. Founder review checklist

    [ ] C21 lifted before this task was issued
    [ ] Framework unchanged: Svelte 5 + Vite 6
    [ ] motionRegistry diff is additive only
    [ ] No hardcoded colours; all from tokens
    [ ] No second motion library
    [ ] No new runtime dependency in phases 1-4
    [ ] No new parallel state
    [ ] Out-of-scope files untouched
    [ ] bitcoinTip blocker resolved or phase 4 deferred
    [ ] Contrast measured and reported
    [ ] Keyboard and focus verified
    [ ] Reduced-motion verified by toggling
    [ ] Empty states truthful; no synthetic data in production paths
    [ ] Claim-discipline grep clean
    [ ] Bundle size reported
    [ ] Real script names used in the test plan
    [ ] Founder ran the battery
    [ ] Committed by explicit path
