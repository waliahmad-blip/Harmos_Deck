/**
 * Motion registry.
 *
 * Ledger: Section 29.2, D111, C15.
 *
 * Every animation a screen uses is registered here. A new screen may not reuse
 * an existing `id`, and may not reuse an existing `keyframes` name under a new
 * id. Reuse is recorded by adding the screen to `usedOn` - never by copying the
 * keyframes under a new name.
 *
 * WHY THIS EXISTS
 * The extraction of 2026-11-08 found 12 keyframe names defined in two or more
 * files, several with divergent values:
 *
 *   live-blink      opacity 0.30 in 3 files, 0.35 in 3 others
 *   dash-flow       stroke-dashoffset -120 in Synod, -140 in Oracle
 *   card-in         translateY+scale in Bastion, translateY only in ModuleGrid
 *   veil-in         3 independent definitions in ask/*
 *   toast-in        2 definitions
 *   radar-sweep     2 definitions
 *   spark-dot       2 definitions, different keyframe shape
 *   orbit           2 definitions
 *
 * A name that means two things is worse than two names, because a reader trusts
 * it. This file makes the collision visible and prevents the next one.
 */

export type MotionPurpose =
  | "entry"
  | "exit"
  | "ambient"
  | "state-change"
  | "emphasis"
  | "progress"
  | "celebration"
  | "error";

export interface MotionEntry {
  /** Unique. Never reused. */
  readonly id: string;
  /** What kind of motion this is. findOverAnimatedScreens() reads this to
   *  enforce the one-emphasis-per-view ceiling. Added 2026-11-15: before
   *  that the function compared `purpose`, a sentence, against "emphasis",
   *  so it could never fire. */
  readonly kind: MotionPurpose;
  /** The @keyframes name emitted in CSS. Never duplicated. */
  readonly keyframes: string;
  /** One sentence. "Looks good" is rejected at review. */
  readonly purpose: string;
  /** Why this motion and not none. The reviewer reads this line. */
  readonly rationale: string;
  /** Screens that use it. Reuse appends here; it never forks the keyframes. */
  readonly usedOn: readonly string[];
  /** Canonical duration token from THEME_CONTRACT.md section 4. */
  readonly duration: string;
  /** Canonical easing token from THEME_CONTRACT.md section 5. */
  readonly easing: string;
}

/**
 * Shared shell animations. These live in src/app.css because every screen may
 * use them, and they are the only entries a new screen may reuse without
 * registering anything.
 */
export const SHELL_MOTION: readonly MotionEntry[] = [
  {
    id: "shell.entry.hud",
    kind: "entry",
    keyframes: "hud-in",
    purpose: "A panel becomes available on first paint.",
    rationale:
      "Screens are dense; without an entry cue a reader cannot tell new data from stale.",
    usedOn: ["app.css (shell)"],
    duration: "--d-5",
    easing: "--ease-out",
  },
  {
    id: "shell.entry.row",
    kind: "entry",
    keyframes: "row-in",
    purpose: "A list row arrives as data streams in.",
    rationale:
      "Rows appear asynchronously; a row that pops with no motion reads as a glitch.",
    usedOn: ["app.css (shell)"],
    duration: "--d-4",
    easing: "--ease-out",
  },
  {
    id: "shell.entry.token",
    kind: "entry",
    keyframes: "tok-in",
    purpose: "A single value token, such as a hash fragment, resolves.",
    rationale:
      "Machine output resolves rather than appears; the motion says 'this is computed'.",
    usedOn: ["app.css (shell)"],
    duration: "--d-3",
    easing: "--ease-out",
  },
  {
    id: "shell.entry.wipe",
    kind: "entry",
    keyframes: "wipe-in",
    purpose: "A region is revealed left to right.",
    rationale:
      "Used where the region's extent matters, so the reveal direction carries meaning.",
    usedOn: ["app.css (shell)"],
    duration: "--d-7",
    easing: "--ease-out",
  },
  {
    id: "shell.entry.flip",
    kind: "entry",
    keyframes: "flip-in",
    purpose: "A card is replaced by its detail view.",
    rationale:
      "A same-size replacement needs spatial continuity or the reader loses the object.",
    usedOn: ["app.css (shell)"],
    duration: "--d-5",
    easing: "--ease-spring",
  },
  {
    id: "shell.ambient.breathe",
    kind: "ambient",
    keyframes: "breathe",
    purpose: "A live element signals that it is still updating.",
    rationale:
      "A static badge cannot distinguish 'live' from 'frozen'; a slow breathe can.",
    usedOn: ["app.css (shell)"],
    duration: "1.2s",
    easing: "--ease-in-out",
  },
  {
    id: "shell.ambient.pulse",
    kind: "ambient",
    keyframes: "pulse-glow",
    purpose: "An element is awaiting input.",
    rationale:
      "Reuses the one affordance the codebase already uses for 'this is actionable'.",
    usedOn: ["app.css (shell)"],
    duration: "--d-4",
    easing: "--ease-in-out",
  },
  {
    id: "shell.state.settle",
    kind: "state-change",
    keyframes: "settle",
    purpose: "A value stops changing and becomes final.",
    rationale:
      "The transition from pending to final is the product's core event; it needs a cue.",
    usedOn: ["app.css (shell)"],
    duration: "--d-9",
    easing: "--ease-spring",
  },
  {
    id: "shell.progress.sweep",
    kind: "progress",
    keyframes: "sweep-down",
    purpose: "A scan is in progress over a bounded region.",
    rationale:
      "Bounds the reader's expectation of how long the operation takes.",
    usedOn: ["app.css (shell)"],
    duration: "2s",
    easing: "linear",
  },
  {
    id: "shell.progress.charge",
    kind: "progress",
    keyframes: "charge",
    purpose: "A determinate operation advances.",
    rationale: "Mirrors real progress; ends when the operation ends.",
    usedOn: ["app.css (shell)"],
    duration: "--d-9",
    easing: "--ease-out",
  },
  {
    id: "shell.emphasis.shimmer",
    kind: "emphasis",
    keyframes: "shimmer-x",
    purpose: "A newly arrived value draws the eye once.",
    rationale:
      "One pass only. A repeating shimmer on settled data trains the reader to ignore it.",
    usedOn: ["app.css (shell)"],
    duration: "1s",
    easing: "--ease-in-out",
  },
  {
    id: "shell.error.bracket",
    kind: "error",
    keyframes: "bracket-flash",
    purpose: "A field failed validation.",
    rationale:
      "Colour alone is not accessible; the flash carries the same signal without colour.",
    usedOn: ["app.css (shell)"],
    duration: "--d-5",
    easing: "--ease-out",
  },
];

/**
 * Shell animations that are ALSO permitted without registration, because they
 * are primitive and carry no meaning on their own.
 */
export const PRIMITIVE_MOTION: readonly MotionEntry[] = [
  {
    id: "primitive.spin",
    kind: "progress",
    keyframes: "spin",
    purpose: "An indeterminate operation is running.",
    rationale: "The only honest motion for 'we do not know how long'.",
    usedOn: ["app.css (shell)"],
    duration: "1s",
    easing: "linear",
  },
  {
    id: "primitive.blink",
    kind: "ambient",
    keyframes: "blink-in",
    purpose: "A terminal cursor is active.",
    rationale: "Universal affordance; no screen should invent its own.",
    usedOn: ["app.css (shell)"],
    duration: "1s",
    easing: "steps(1)",
  },
  {
    id: "primitive.drift",
    kind: "ambient",
    keyframes: "drift-y",
    purpose: "A background element is alive but idle.",
    rationale:
      "At 15s it is below conscious attention and above the threshold of 'frozen'.",
    usedOn: ["app.css (shell)"],
    duration: "15s",
    easing: "--ease-in-out",
  },
];

/**
 * COLLISIONS - recorded, not yet resolved.
 *
 * Each of these is a keyframe name defined in two or more files with values
 * that differ. Resolving one means choosing the canonical definition, migrating
 * the callers, and deleting the copies. That is a per-screen change and is NOT
 * done here: doing it in bulk would touch 30+ components in one commit.
 */
export const KNOWN_COLLISIONS: readonly {
  keyframes: string;
  files: number;
  divergence: string;
}[] = [
  {
    keyframes: "live-blink",
    files: 6,
    divergence: "opacity 0.30 in three files, 0.35 in three others",
  },
  {
    keyframes: "dash-flow",
    files: 2,
    divergence: "stroke-dashoffset -120 (Synod) vs -140 (Oracle)",
  },
  {
    keyframes: "card-in",
    files: 2,
    divergence:
      "translateY(12px) scale(0.97) in Bastion; translateY(12px) only in ModuleGrid",
  },
  {
    keyframes: "veil-in",
    files: 3,
    divergence: "three independent definitions across ask/*",
  },
  {
    keyframes: "toast-in",
    files: 2,
    divergence: "app.css vs AnswerCard.svelte",
  },
  {
    keyframes: "radar-sweep",
    files: 2,
    divergence: "ThreatRadar vs VerdictStrip",
  },
  {
    keyframes: "spark-dot",
    files: 2,
    divergence: "app.css keyframe shape differs from TopBar's",
  },
  {
    keyframes: "orbit",
    files: 2,
    divergence: "Bastion vs ConsensusOrbital",
  },
  {
    keyframes: "card-rise",
    files: 2,
    divergence: "EvidenceDrawer only; name overlaps card-in intent",
  },
  {
    keyframes: "shake / shake-anim",
    files: 2,
    divergence: "same intent under two names; Bastion and ClearanceGate",
  },
  {
    keyframes: "scan-sweep",
    files: 2,
    divergence: "byte-identical in ClearanceGate and ClearanceGate",
  },
  {
    keyframes: "pulse-beat",
    files: 2,
    divergence: "byte-identical in ClearanceGate and ClearanceGate",
  },
];

/**
 * Screen-scoped animations registered so far.
 *
 * Intentionally short. Entries are added when a screen is touched, not in bulk,
 * so each addition has a reviewer who saw the screen.
 */
export const SCREEN_MOTION: readonly MotionEntry[] = [
  {
    id: "ask.verdict.stamp",
    kind: "emphasis",
    keyframes: "verdict-stamp-press",
    purpose: "The verdict is applied to the receipt.",
    rationale:
      "The verdict is the product's single most important event; a press conveys finality in one pass.",
    usedOn: ["ask/AskHome", "ask/VerdictStrip"],
    duration: "--d-9",
    easing: "--ease-spring",
  },
  {
    id: "ask.evidence.drawer",
    kind: "entry",
    keyframes: "evidence-drawer-slide",
    purpose: "The evidence panel opens beside the verdict.",
    rationale:
      "The drawer must not cover the verdict it explains, so the direction is forced.",
    usedOn: ["ask/EvidenceDrawer"],
    duration: "--d-7",
    easing: "--ease-out",
  },
  {
    id: "verify.state.anchor",
    kind: "state-change",
    keyframes: "anchor-confirm-seal",
    purpose: "A receipt transitions from signed-not-anchored to anchored.",
    rationale:
      "The three verify states are the contract's core distinction; the third state must be visibly distinct from the second.",
    usedOn: ["VerifyPanel"],
    duration: "1.2s",
    easing: "--ease-spring",
  },
];

/**
 * Phase-1 platform polish (src/lib/polish.css, src/lib/viewTransitions.ts).
 * FRONTEND_POLISH_TASK.md §4. Added 2026-11-15.
 *
 * Duration and easing values are app.css :root tokens (--dur-*, --ease-*).
 * Founder ruling 2026-11-15: app.css :root is the binding token layer, and
 * THEME_CONTRACT.md §9 records that ruling. The --d-* and --ease-in-out
 * names in the entries above were undefined until 2026-11-15. app.css now
 * defines them (THEME_CONTRACT §9.4).
 *
 * Every entry below is disabled, not slowed, under prefers-reduced-motion.
 * Every entry animates transform and/or opacity only.
 */
export const POLISH_MOTION: readonly MotionEntry[] = [
  {
    id: "polish.ambient.mesh",
    kind: "ambient",
    keyframes: "pl-mesh-drift",
    purpose: "The shell backdrop drifts below conscious attention.",
    rationale:
      "A flat fill reads as an empty page; a transform-only drift at 90s and 110s adds depth with no repaint and no competition with text.",
    usedOn: ["polish.css (.pl-mesh, opt-in, not mounted)"],
    duration: "90s (::before), 110s (::after)",
    easing: "--ease-beat",
  },
  {
    id: "polish.entry.reveal",
    kind: "entry",
    keyframes: "pl-reveal-rise",
    purpose: "A block fades up as it scrolls into view.",
    rationale:
      "Scroll-linked, so the reader's own scroll drives it and it stops when they stop; nothing animates on its own clock.",
    usedOn: ["polish.css (.pl-reveal, opt-in)"],
    duration: "scroll-linked (animation-timeline: view())",
    easing: "linear",
  },
  {
    id: "polish.exit.route",
    kind: "exit",
    keyframes: "pl-route-out",
    purpose: "The outgoing route fades as navigation begins.",
    rationale:
      "Without a cue, a route swap replaces the whole screen in one frame and the reader cannot tell navigation from a reload.",
    usedOn: ["viewTransitions.ts (every route change)"],
    duration: "--dur-fast",
    easing: "--ease-out",
  },
  {
    id: "polish.entry.route",
    kind: "entry",
    keyframes: "pl-route-in",
    purpose: "The incoming route fades in after navigation.",
    rationale:
      "Pairs with polish.exit.route; the slightly longer entry lets the new screen settle before the reader's eye lands on it.",
    usedOn: ["viewTransitions.ts (every route change)"],
    duration: "--dur-base",
    easing: "--ease-out",
  },
];

/**
 * Proof screens (ledger D158 §5, §7). Added 2026-11-15; no existing entry changed.
 * Every one is disabled under prefers-reduced-motion by the component CSS.
 */
export const PROOF_MOTION: readonly MotionEntry[] = [
  {
    id: "trees.entry.leaf",
    kind: "entry",
    keyframes: "tr-leaf-in",
    purpose: "A leaf node settles into place when a tree is drawn.",
    rationale:
      "Leaves arriving in index order show the reader that position is the leaf's identity in the tree, which the proof walk depends on.",
    usedOn: ["trees/TreesView"],
    duration: "--d-3",
    easing: "--ease-out",
  },
  {
    id: "trees.emphasis.path",
    kind: "emphasis",
    keyframes: "tr-path-glow",
    purpose: "The audit path lights from the leaf up to the root on verify.",
    rationale:
      "The path is the explanation: lighting each step in order shows which siblings were hashed to reach the root the reader is checking.",
    usedOn: ["trees/TreesView"],
    duration: "--d-6",
    easing: "--ease-out",
  },
  {
    id: "boot.entry.movement",
    kind: "entry",
    keyframes: "bt-move-in",
    purpose: "Each movement's text rises in when the reader advances.",
    rationale:
      "A short rise marks the boundary between movements, so a reader who advances can tell a new idea has started.",
    usedOn: ["boot/ClearanceGate"],
    duration: "--d-5",
    easing: "--ease-out",
  },
  {
    id: "proof.state.value",
    kind: "state-change",
    keyframes: "pf-value-settle",
    purpose: "A proof value fades in when the backend answers.",
    rationale:
      "Marks the moment a value turns from pending to measured, so the reader can see which values arrived live on this load.",
    usedOn: ["boot/ProofPanel"],
    duration: "--d-4",
    easing: "--ease-out",
  },
];

/**
 * Profile console micro-UI and transition entries (Step 65 / Patch 2).
 */
export const PROFILE_MOTION: readonly MotionEntry[] = [
  {
    id: "profile.entry.card",
    kind: "entry",
    keyframes: "pf-card-enter",
    purpose: "Each Profile section card rises slightly and fades in on tab switch.",
    rationale:
      "Staggered 40ms vertical settle gives spatial continuity across tabs so dense operator panels read in order without jarring layout jumps.",
    usedOn: ["profile/OperatorProfile"],
    duration: "--d-4",
    easing: "--ease-out",
  },
  {
    id: "profile.state.toastIn",
    kind: "state-change",
    keyframes: "pf-toast-in",
    purpose: "Toast notification rises from the bottom-right corner and fades in.",
    rationale:
      "Signals completion of multi-item actions like revoke or preference reset without blocking the workspace or stealing focus.",
    usedOn: ["profile/OperatorProfile"],
    duration: "--d-3",
    easing: "--ease-out",
  },
  {
    id: "profile.exit.toastOut",
    kind: "exit",
    keyframes: "pf-toast-out",
    purpose: "Toast notification settles downward and fades out on dismiss.",
    rationale:
      "Gives a clean dismissal cue after auto-timeout or swipe so status feedback clears predictably rather than blinking away.",
    usedOn: ["profile/OperatorProfile"],
    duration: "--d-3",
    easing: "--ease-out",
  },
  {
    id: "profile.entry.dialog",
    kind: "entry",
    keyframes: "pf-dialog-in",
    purpose: "Confirmation modal fades and scales into position when opened.",
    rationale:
      "Draws attention directly to destructive confirmation counts while preserving backdrop context and smooth focus handoff.",
    usedOn: ["profile/ConfirmDialog"],
    duration: "--d-4",
    easing: "--ease-out",
  },
  {
    id: "profile.progress.sparkline",
    kind: "progress",
    keyframes: "pf-spark-draw",
    purpose: "Fourteen-day activity sparkline draws left to right when scrolled into view.",
    rationale:
      "Guides the eye along the real UTC day timeline from oldest to newest activity so sparse versus active days stand out immediately.",
    usedOn: ["profile/ProfileSparkline"],
    duration: "--d-6",
    easing: "--ease-out",
  },
  {
    id: "profile.state.copyMorph",
    kind: "state-change",
    keyframes: "pf-copy-morph",
    purpose: "Copy chip icon morphs into a checkmark for 1200ms after clipboard copy.",
    rationale:
      "Confirms single-value copy directly beside the cursor so the operator gets instant feedback without spawning a toast notification.",
    usedOn: ["profile/CopyChip"],
    duration: "--d-3",
    easing: "--ease-out",
  },
];

/**
 * Per-route holographic container beams (src/styles/holo-beams.css).
 * Transform/opacity only; frozen under prefers-reduced-motion: reduce.
 */
export const HOLO_BEAM_MOTION: readonly MotionEntry[] = [
  {
    id: "holo.ambient.bastion",
    kind: "ambient",
    keyframes: "holo-sweep-bastion",
    purpose: "Command sweep highlights the active Bastion telemetry container.",
    rationale:
      "Gives the primary command route a distinct optical signature using transform and opacity only without competing with live metrics.",
    usedOn: ["routes/Bastion"],
    duration: "9s",
    easing: "linear",
  },
  {
    id: "holo.ambient.witness",
    kind: "ambient",
    keyframes: "holo-vernier",
    purpose: "Horizontal vernier laser glides across the Witness soundness header.",
    rationale:
      "Distinguishes the cryptanalysis and soundness ledger route visually from operational consoles while remaining disabled under reduced motion.",
    usedOn: ["routes/Witness"],
    duration: "11s",
    easing: "linear",
  },
  {
    id: "holo.ambient.intercept",
    kind: "ambient",
    keyframes: "holo-curtain",
    purpose: "Vertical intercept curtain sweeps across the pre-settlement gate card.",
    rationale:
      "Reinforces the pre-settlement interception metaphor along a vertical axis without obscuring operator input controls.",
    usedOn: ["routes/Intercept"],
    duration: "8s",
    easing: "linear",
  },
  {
    id: "holo.ambient.mandate",
    kind: "ambient",
    keyframes: "holo-prism",
    purpose: "Slow vault prism refraction crosses the Mandate authority header.",
    rationale:
      "Marks the governance and sector-mandate surface with a deliberately slower ambient cadence appropriate to policy state.",
    usedOn: ["routes/Mandate"],
    duration: "14s",
    easing: "--ease-in-out",
  },
  {
    id: "holo.ambient.notary",
    kind: "ambient",
    keyframes: "holo-reticle-rail",
    purpose: "Archival scanline rail tracks along the isolated Notary verification header.",
    rationale:
      "Signals offline regulator verification mode with a restrained archival rail that stays strictly isolated from operator telemetry.",
    usedOn: ["routes/Notary"],
    duration: "12s",
    easing: "linear",
  },
];

/**
 * The complete registry.
 */
/**
 * Calibrated real-time telemetry instruments. Every ambient effect has a manual
 * pause control and is disabled by prefers-reduced-motion.
 */
export const LIVE_VIZ_MOTION: readonly MotionEntry[] = [
  {
    id: "viz.ambient.orbitalNetwork",
    kind: "ambient",
    keyframes: "ltd-radar-spin",
    purpose: "Rotates calibrated gateway dials and the orbital health sweep.",
    rationale: "Creates a persistent sense of live gateway observation while all plane status values remain driven by the existing health response.",
    usedOn: ["components/LiveTelemetryDeck"],
    duration: "7s–36s",
    easing: "linear",
  },
  {
    id: "viz.progress.directionalConduits",
    kind: "progress",
    keyframes: "ltd-packet-flow",
    purpose: "Moves directional telemetry through node-and-arrow plane connections.",
    rationale: "Makes the five-plane topology readable as a real connected network rather than a decorative status list.",
    usedOn: ["components/LiveTelemetryDeck"],
    duration: "1.8s",
    easing: "linear",
  },
  {
    id: "viz.progress.signalTrace",
    kind: "progress",
    keyframes: "ltd-trace-arrive",
    purpose: "Draws the measured round-trip signal path when samples update.",
    rationale: "Emphasizes acquisition of real measured responses while preserving every sample and extrema value.",
    usedOn: ["components/LiveTelemetryDeck"],
    duration: "1.1s",
    easing: "--ease-out",
  },
  {
    id: "viz.ambient.assuranceField",
    kind: "ambient",
    keyframes: "wsv-tile-breathe",
    purpose: "Runs a restrained opacity wave through live individual assurance checks.",
    rationale: "Differentiates the active verification field from static decoration without altering pass or fail meaning.",
    usedOn: ["components/WitnessSoundnessViz"],
    duration: "3.8s",
    easing: "--ease-in-out",
  },
  {
    id: "viz.ambient.assuranceDial",
    kind: "ambient",
    keyframes: "wsv-ring-rotate",
    purpose: "Rotates the calibrated dial surrounding the assurance pass ratio.",
    rationale: "Adds mechanical instrument depth around the unchanged live gate calculation.",
    usedOn: ["components/WitnessSoundnessViz"],
    duration: "28s",
    easing: "linear",
  },
  {
    id: "viz.progress.policyAperture",
    kind: "progress",
    keyframes: "igv-gate-scan",
    purpose: "Scans the policy aperture and accelerates during live evaluation.",
    rationale: "Gives operators immediate visual feedback while the existing instruction submission is in flight.",
    usedOn: ["components/InterceptGateViz"],
    duration: "0.7s–2.4s",
    easing: "--ease-in-out",
  },
  {
    id: "viz.ambient.interceptionDial",
    kind: "ambient",
    keyframes: "igv-aperture-spin",
    purpose: "Rotates calibrated aperture and verdict instrument markings.",
    rationale: "Unifies interception and history visuals as parts of the same precision gateway instrument.",
    usedOn: ["components/InterceptGateViz"],
    duration: "5s–32s",
    easing: "linear",
  },
  {
    id: "viz.progress.instructionPackets",
    kind: "progress",
    keyframes: "igv-packet-ingress",
    purpose: "Moves visible instruction packets toward and away from the policy chamber.",
    rationale: "Explains the directional ingress-to-verdict flow using the existing submission state only.",
    usedOn: ["components/InterceptGateViz"],
    duration: "1.5s",
    easing: "--ease-in-out",
  },
  {
    id: "viz.ambient.custodyOuterRing",
    kind: "ambient",
    keyframes: "mvv-rotate",
    purpose: "Rotates the calibrated custody vault and active governance nodes.",
    rationale: "Creates mechanical lock depth around live authority and custody status without introducing fake state.",
    usedOn: ["components/MandateVaultViz"],
    duration: "14s–48s",
    easing: "linear",
  },
  {
    id: "viz.ambient.custodyInnerRing",
    kind: "ambient",
    keyframes: "mvv-rotate-reverse",
    purpose: "Counter-rotates the inner custody ring and orbital satellites.",
    rationale: "Separates the inner authority mechanism from the outer custody instrument through layered mechanical motion.",
    usedOn: ["components/MandateVaultViz"],
    duration: "12s",
    easing: "linear",
  },
  {
    id: "viz.progress.governancePath",
    kind: "progress",
    keyframes: "mvv-path-flow",
    purpose: "Moves live governance flow from authority through policy and custody to enforcement.",
    rationale: "Makes the existing governance record readable as a directional connected path.",
    usedOn: ["components/MandateVaultViz"],
    duration: "1.8s",
    easing: "linear",
  },
  {
    id: "viz.progress.bastionPackets",
    kind: "progress",
    keyframes: "bs-packet-travel-a",
    purpose: "Moves measured pipeline packets between existing Bastion stages.",
    rationale: "Improves directional comprehension while retaining the original pipeline nodes and data wiring.",
    usedOn: ["routes/Bastion"],
    duration: "1.8s",
    easing: "--ease-in-out",
  },
];

/**
 * Calibrated surface instrumentation for NotaryForensicStage, ClearanceGate,
 * QuantumAchievementHero, KunSpecPanel, and ProfileScreen.
 */
export const CALIBRATED_SURFACE_MOTION: readonly MotionEntry[] = [
  {
    id: "notary.ambient.breathe",
    kind: "ambient",
    keyframes: "nfs-ambient-breathe",
    purpose: "Subtle archival luminance breathes behind the isolated Notary bench.",
    rationale: "Provides depth on the standalone regulator workstation without competing with cryptographic verification fields or print layout.",
    usedOn: ["components/NotaryForensicStage"],
    duration: "7.5s",
    easing: "--ease-in-out",
  },
  {
    id: "notary.progress.loupeSweep",
    kind: "progress",
    keyframes: "nfs-loupe-sweep",
    purpose: "Optical inspection prism sweeps vertically across the engraved document lens.",
    rationale: "Accelerates while live receipt lookup or bundle verification is in flight so regulators immediately perceive active forensic inspection.",
    usedOn: ["components/NotaryForensicStage"],
    duration: "4.6s",
    easing: "--ease-in-out",
  },
  {
    id: "notary.ambient.caliperPan",
    kind: "ambient",
    keyframes: "nfs-caliper-pan",
    purpose: "Precision vernier caliper arcs oscillate gently around the Notary seal press.",
    rationale: "Distinguishes the isolated archival regulator verifier with a deliberate caliper motion distinct from Bastion and Mandate rotors.",
    usedOn: ["components/NotaryForensicStage"],
    duration: "16s",
    easing: "--ease-in-out",
  },
  {
    id: "notary.progress.railFlow",
    kind: "progress",
    keyframes: "nfs-rail-flow",
    purpose: "Directional proof conduit pulses along verified stages of the 5-stage Notary rail.",
    rationale: "Shows server-authoritative progression from API lookup through signature, chain link, evidence root, and appeal status.",
    usedOn: ["components/NotaryForensicStage"],
    duration: "1.8s",
    easing: "linear",
  },
  {
    id: "notary.ambient.stagePulse",
    kind: "ambient",
    keyframes: "nfs-stage-pulse",
    purpose: "Status LED and hairline indicators pulse softly across Notary forensic stages.",
    rationale: "Confirms the forensic bench is live and responsive to server verification responses rather than displaying a static printout.",
    usedOn: ["components/NotaryForensicStage"],
    duration: "2.2s",
    easing: "--ease-in-out",
  },
  {
    id: "notary.ambient.prismGlint",
    kind: "ambient",
    keyframes: "nfs-prism-glint",
    purpose: "Expanding verification halo highlights active or passed forensic stage hexagons.",
    rationale: "Draws immediate focus to the stages confirmed by the backend without violating the one-emphasis-per-view ceiling.",
    usedOn: ["components/NotaryForensicStage"],
    duration: "2.6s",
    easing: "--ease-out",
  },
  {
    id: "clearance.ambient.irisRotate",
    kind: "ambient",
    keyframes: "cg-iris-rotate",
    purpose: "Four-blade optical iris rotates around the ClearanceGate authentication core.",
    rationale: "Signals an active security boundary awaiting operator bearer credentials or WebAuthn passkey ceremony without blocking input.",
    usedOn: ["components/ClearanceGate"],
    duration: "20s",
    easing: "linear",
  },
  {
    id: "clearance.progress.handshakeFlow",
    kind: "progress",
    keyframes: "cg-handshake-flow",
    purpose: "Credential handshake rail activates when a token is staged or unlocked.",
    rationale: "Gives concrete directional feedback from credential entry through fail-closed gateway authentication to operator clearance.",
    usedOn: ["components/ClearanceGate"],
    duration: "1.4s",
    easing: "linear",
  },
  {
    id: "clearance.ambient.breathe",
    kind: "ambient",
    keyframes: "cg-ambient-breathe",
    purpose: "Soft backdrop glow breathes behind the frosted ClearanceGate dialog.",
    rationale: "Aligns the modal surface with the calibrated instrument language established across the primary routes.",
    usedOn: ["components/ClearanceGate"],
    duration: "6.8s",
    easing: "--ease-in-out",
  },
  {
    id: "hero.progress.lightningArc",
    kind: "progress",
    keyframes: "qah-lightning-arc",
    purpose: "Streams a holographic lightning conduit across the calibrated bit-security ruler span.",
    rationale: "Connects the legacy conditional accounting marker to the live classical and non-claimable development figures with kinetic clarity.",
    usedOn: ["components/QuantumAchievementHero"],
    duration: "1.8s",
    easing: "linear",
  },
  {
    id: "hero.ambient.quantumRay",
    kind: "ambient",
    keyframes: "qah-quantum-ray",
    purpose: "Pulses vertical holographic quantum light-ray beacons behind the live classical and development markers.",
    rationale: "Elevates live payload-driven security values visually on the calibrated ruler while staying disabled under reduced motion.",
    usedOn: ["components/QuantumAchievementHero"],
    duration: "2.8s",
    easing: "--ease-in-out",
  },
  {
    id: "witness.progress.raySweep",
    kind: "progress",
    keyframes: "wsv-ray-sweep",
    purpose: "Sweeps a holographic optical ray across the live classical reference beam in the soundness chart.",
    rationale: "Draws immediate visual focus to the payload-driven classical security line without hardcoding static bit values.",
    usedOn: ["components/WitnessSoundnessViz"],
    duration: "2.6s",
    easing: "linear",
  },
  {
    id: "hero.ambient.qmatrixDrift",
    kind: "ambient",
    keyframes: "qah-qmatrix-drift",
    purpose: "Drifts subtle vertical columns of faint quantum-bit numerals behind the split telemetry readouts.",
    rationale: "Provides a restrained, light computational matrix backdrop that reinforces precision without competing with the primary figures or violating reduced-motion rules.",
    usedOn: ["components/QuantumAchievementHero"],
    duration: "18s",
    easing: "linear",
  },
  {
    id: "merkle.ambient.astrolabeOrbit",
    kind: "ambient",
    keyframes: "ma-astrolabe-orbit",
    purpose: "Slowly rotates the outer degree bezel of the Celestial Astrolabe Merkle ring.",
    rationale: "Conveys live orbital readiness around the receipt constellation while keeping star coordinates stationary for pointer accuracy.",
    usedOn: ["components/MerkleAscent"],
    duration: "96s",
    easing: "linear",
  },
  {
    id: "merkle.ambient.astrolabeCounter",
    kind: "ambient",
    keyframes: "ma-astrolabe-counter",
    purpose: "Counter-rotates the inner calibration reticle around the Merkle Root core.",
    rationale: "Creates subtle instrument depth without obscuring hash labels or proof paths.",
    usedOn: ["components/MerkleAscent"],
    duration: "64s",
    easing: "linear",
  },
  {
    id: "merkle.progress.proofPulse",
    kind: "progress",
    keyframes: "ma-proof-pulse",
    purpose: "Streams luminous pulses inward along the active sibling inclusion proof arcs.",
    rationale: "Makes leaf-to-root hash verification and tamper propagation immediately legible.",
    usedOn: ["components/MerkleAscent"],
    duration: "2.2s",
    easing: "linear",
  },
  {
    id: "merkle.ambient.coreBreathe",
    kind: "ambient",
    keyframes: "ma-core-breathe",
    purpose: "Pulses the atmospheric halo surrounding the central Merkle Root core.",
    rationale: "Anchors visual hierarchy at the center of the constellation while staying disabled under reduced motion.",
    usedOn: ["components/MerkleAscent"],
    duration: "4.4s",
    easing: "--ease-in-out",
  },
  {
    id: "hero.ambient.caliperDrift",
    kind: "ambient",
    keyframes: "qah-caliper-drift",
    purpose: "Calibrated optical highlight glides across the bit-security accounting ruler.",
    rationale: "Draws the eye along the gap between legacy conditional accounting and non-claimable HARMOS-2000 development arithmetic.",
    usedOn: ["components/QuantumAchievementHero"],
    duration: "4.4s",
    easing: "--ease-in-out",
  },
  {
    id: "hero.ambient.tickScan",
    kind: "ambient",
    keyframes: "qah-tick-scan",
    purpose: "Hairline footer accent scans beneath each quantum accounting readout card.",
    rationale: "Matches the calibrated KPI hairline rhythm used across the live telemetry surfaces without inflating visual weight.",
    usedOn: ["components/QuantumAchievementHero"],
    duration: "5.2s",
    easing: "--ease-in-out",
  },
  {
    id: "hero.ambient.breathe",
    kind: "ambient",
    keyframes: "qah-ambient-breathe",
    purpose: "Subtle amber luminance breathes across the top edge of the accounting panel.",
    rationale: "Reinforces the non-claimable development posture calmly across the accounting container header.",
    usedOn: ["components/QuantumAchievementHero"],
    duration: "7.2s",
    easing: "--ease-in-out",
  },
  {
    id: "kunSpec.progress.squeezeFlow",
    kind: "progress",
    keyframes: "ksp-squeeze-flow",
    purpose: "Dashed extraction conduits flow between the sponge state, squeeze bank, and output.",
    rationale: "Clarifies the directional relationship between lane capacity, 12 squeezes, and the 768-byte output register.",
    usedOn: ["components/KunSpecPanel"],
    duration: "1.6s",
    easing: "linear",
  },
  {
    id: "kunSpec.ambient.conePulse",
    kind: "ambient",
    keyframes: "ksp-cone-pulse",
    purpose: "Lane coverage bar pulses gently inside the HARMOS-2000 specification schematic.",
    rationale: "Highlights the full lane coverage register in the specification schematic without disclosing internal construction mechanics.",
    usedOn: ["components/KunSpecPanel"],
    duration: "3.4s",
    easing: "--ease-in-out",
  },
  {
    id: "kunSpec.ambient.breathe",
    kind: "ambient",
    keyframes: "ksp-ambient-breathe",
    purpose: "Warm amber wash breathes gently behind the HARMOS-2000 specification blueprint.",
    rationale: "Maintains visual coherence with the calibrated Witness cryptanalysis deck while respecting reduced-motion preferences.",
    usedOn: ["components/KunSpecPanel"],
    duration: "7.4s",
    easing: "--ease-in-out",
  },
  {
    id: "profile.progress.railFlow",
    kind: "progress",
    keyframes: "ps-rail-flow",
    purpose: "Signal dashes travel along the institutional sector routing bus.",
    rationale: "Connects the four institutional sector profiles to the active deployment posture reflected in MandateVaultViz.",
    usedOn: ["components/ProfileScreen"],
    duration: "1.8s",
    easing: "linear",
  },
  {
    id: "profile.ambient.sectorScan",
    kind: "ambient",
    keyframes: "ps-sector-scan",
    purpose: "Hairline bottom bars sweep softly beneath operator identity cells.",
    rationale: "Unifies the session identity grid with the calibrated instrument language of the Mandate custody dashboard.",
    usedOn: ["components/ProfileScreen"],
    duration: "5.4s",
    easing: "--ease-in-out",
  },
];

/**
 * Prime Vector universal return-to-Bastion instrument (src/components/PrimeVectorButton.svelte).
 */
export const PRIME_VECTOR_MOTION: readonly MotionEntry[] = [
  {
    id: "primeVector.ambient.edgeSpark",
    kind: "ambient",
    keyframes: "pvb-spark-pulse",
    purpose: "Pulses a sparking edge glow along the tucked left-center Prime Vector handle.",
    rationale: "Keeps the edge-hidden return-to-Bastion dock discoverable on every route without occupying viewport corner space.",
    usedOn: ["components/PrimeVectorButton"],
    duration: "1.9s",
    easing: "--ease-in-out",
  },

  {
    id: "primeVector.ambient.edgeSweep",
    kind: "ambient",
    keyframes: "pvb-edge-sweep",
    purpose: "Luminous beam sweeps periodically across the Prime Vector return chassis.",
    rationale: "Makes the persistent return-to-Bastion control immediately findable on every route without pulling attention away from primary data.",
    usedOn: ["components/PrimeVectorButton"],
    duration: "5.6s",
    easing: "--ease-out",
  },
  {
    id: "primeVector.ambient.gimbalOrbit",
    kind: "ambient",
    keyframes: "pvb-gimbal-orbit",
    purpose: "Precision micro-gimbal arcs orbit the hexagonal Prime Vector emblem.",
    rationale: "Provides a crisp aerospace-grade homing cue that tightens on pointer hover while respecting reduced-motion settings.",
    usedOn: ["components/PrimeVectorButton"],
    duration: "11s",
    easing: "linear",
  },
  {
    id: "primeVector.ambient.originPulse",
    kind: "ambient",
    keyframes: "pvb-origin-pulse",
    purpose: "Expanding ring radiates from the central origin node inside the emblem.",
    rationale: "Signifies live navigation readiness back to the Bastion command screen across all five routes including isolated Notary.",
    usedOn: ["components/PrimeVectorButton"],
    duration: "2.6s",
    easing: "--ease-out",
  },
  {
    id: "primeVector.progress.chevronWave",
    kind: "progress",
    keyframes: "pvb-chevron-wave",
    purpose: "Three homing chevrons ripple sequentially toward the origin vector apex.",
    rationale: "Conveys directional return movement visually so operators recognize the control's destination in a single glance.",
    usedOn: ["components/PrimeVectorButton"],
    duration: "1.8s",
    easing: "--ease-in-out",
  },
  {
    id: "primeVector.ambient.railScan",
    kind: "ambient",
    keyframes: "pvb-rail-scan",
    purpose: "Calibrated gradient hairline scans smoothly along the lower edge of the button.",
    rationale: "Harmonizes the universal return button with the calibrated hairline instrumentation used throughout the Harmos console.",
    usedOn: ["components/PrimeVectorButton"],
    duration: "4.2s",
    easing: "--ease-in-out",
  },
];

export const WITNESS_GLOW_MOTION: readonly MotionEntry[] = [
  {
    id: "witness.ambient.soundnessGlow",
    kind: "ambient",
    keyframes: "wsv-soundness-glow",
    purpose: "Pulses the five live soundness ledger bars with calibrated luminance.",
    rationale: "Makes verified ledger and ceiling metrics immediately prominent on Witness while honoring reduced-motion rules.",
    usedOn: ["components/WitnessSoundnessViz"],
    duration: "2.8s",
    easing: "--ease-in-out",
  },
];

export const INSTITUTIONAL_ENTRY_MOTION: readonly MotionEntry[] = [
  {
    id: "boot.ambient.orbit",
    kind: "ambient",
    keyframes: "boot-orbit-spin",
    purpose: "Rotates the calibrated initialization orbit around the Harmos emblem.",
    rationale: "Provides calm sovereign instrument cadence during the 3-movement boot sequence while freezing under reduced motion.",
    usedOn: ["components/BootSequence"],
    duration: "18s",
    easing: "linear",
  },
  {
    id: "boot.ambient.drift",
    kind: "ambient",
    keyframes: "boot-ambient-drift",
    purpose: "Subtle luminance drifts across the upper edge of the boot stage.",
    rationale: "Adds atmospheric depth behind the initialization movements without competing with typography or progress controls.",
    usedOn: ["components/BootSequence"],
    duration: "7.5s",
    easing: "--ease-in-out",
  },
  {
    id: "sectorGateway.ambient.scan",
    kind: "ambient",
    keyframes: "sg-portal-scan",
    purpose: "Hairline accent scans along the lower edge of each sovereign domain portal.",
    rationale: "Unifies the four institutional entry portals with the calibrated instrument language used across the Harmos console.",
    usedOn: ["components/SectorGateway"],
    duration: "5.6s",
    easing: "--ease-in-out",
  },
  {
    id: "sectorLanding.progress.flow",
    kind: "progress",
    keyframes: "sl-flow-dash",
    purpose: "Directional dashes travel along each private domain schematic conduit.",
    rationale: "Visualizes pre-settlement instruction interception and receipt sealing flow for each institutional sector briefing.",
    usedOn: ["components/SectorLanding"],
    duration: "1.8s",
    easing: "linear",
  },
  {
    id: "sectorLanding.ambient.pulse",
    kind: "ambient",
    keyframes: "sl-pulse-node",
    purpose: "Status nodes pulse softly inside each private domain architecture diagram.",
    rationale: "Signals active fail-closed enforcement inside the sector schematic while respecting manual pause and reduced-motion rules.",
    usedOn: ["components/SectorLanding"],
    duration: "2.2s",
    easing: "--ease-in-out",
  },
  {
    id: "boot.ambient.gyroRev",
    kind: "ambient",
    keyframes: "boot-gyro-rev",
    purpose: "Counter-rotates the inner gyro ring inside the BootSequence emblem.",
    rationale: "Creates layered mechanical depth around the Harmos hexagonal emblem while freezing under reduced motion.",
    usedOn: ["components/BootSequence"],
    duration: "14s",
    easing: "linear",
  },
  {
    id: "boot.progress.scanBeam",
    kind: "progress",
    keyframes: "boot-scan-beam",
    purpose: "Sweeps a vertical optical scan beam across the Harmos hexagonal crest.",
    rationale: "Communicates live cryptographic initialization across the three briefing movements without competing with copy.",
    usedOn: ["components/BootSequence"],
    duration: "3.2s",
    easing: "--ease-in-out",
  },
  {
    id: "boot.ambient.corePing",
    kind: "ambient",
    keyframes: "boot-core-ping",
    purpose: "Radiates an expanding verification ring from the BootSequence emblem core.",
    rationale: "Signals active gateway readiness and harmonizes the boot emblem with PrimeVectorButton origin rings.",
    usedOn: ["components/BootSequence"],
    duration: "2.8s",
    easing: "--ease-out",
  },
  {
    id: "boot.progress.railMarch",
    kind: "progress",
    keyframes: "boot-rail-march",
    purpose: "Animates dashed handshake conduits between HEALTH, POLICY, and VAULT nodes.",
    rationale: "Shows directional progression across the three initialization handshake channels as movements advance.",
    usedOn: ["components/BootSequence"],
    duration: "1.2s",
    easing: "linear",
  },
  {
    id: "sectorGateway.ambient.holoSweep",
    kind: "ambient",
    keyframes: "sg-holo-sweep",
    purpose: "Passes a diagonal holographic beam periodically across each domain portal card.",
    rationale: "Matches the sovereign HUD optical language across the four institutional entry cards while staying GPU-composited.",
    usedOn: ["components/SectorGateway"],
    duration: "7.2s",
    easing: "--ease-out",
  },
  {
    id: "sectorLanding.ambient.reticleSpin",
    kind: "ambient",
    keyframes: "sl-reticle-spin",
    purpose: "Rotates a calibrated precision reticle around the active domain gate node.",
    rationale: "Highlights the fail-closed interception boundary inside the private institutional schematic.",
    usedOn: ["components/SectorLanding"],
    duration: "12s",
    easing: "linear",
  },
  {
    id: "sectorLanding.progress.packetGlide",
    kind: "progress",
    keyframes: "sl-packet-glide",
    purpose: "Glides an instruction packet along the pre-settlement conduit toward the cutoff gate.",
    rationale: "Makes machine-speed instruction interception immediately legible in the banking domain briefing.",
    usedOn: ["components/SectorLanding"],
    duration: "2.1s",
    easing: "--ease-in-out",
  },
  {
    id: "sectorLanding.ambient.capScan",
    kind: "ambient",
    keyframes: "sl-cap-scan",
    purpose: "Sweeps a calibrated hairline accent beneath each domain capability card.",
    rationale: "Unifies the private institutional capability cards with the hairline telemetry rhythm used across Bastion and Witness.",
    usedOn: ["components/SectorLanding"],
    duration: "4.8s",
    easing: "--ease-in-out",
  },
  {
    id: "boot.ambient.auroraBreathe",
    kind: "ambient",
    keyframes: "bh-aurora-breathe",
    purpose: "Breathes an atmospheric quantum aurora behind the monumental Harmos H emblem.",
    rationale: "Creates a calm, uncongested institutional atmosphere on the entry stage while respecting reduced-motion preferences.",
    usedOn: ["components/BootSequence"],
    duration: "9s",
    easing: "--ease-in-out",
  },
  {
    id: "boot.ambient.haloPulse",
    kind: "ambient",
    keyframes: "bh-halo-pulse",
    purpose: "Pulses the outer containment halo around the enlarged Harmos H emblem.",
    rationale: "Draws visual focus to the interactive Harmos emblem without cluttering the stage.",
    usedOn: ["components/BootSequence"],
    duration: "4.8s",
    easing: "--ease-in-out",
  },
  {
    id: "boot.ambient.lensDrift",
    kind: "ambient",
    keyframes: "bh-lens-drift",
    purpose: "Rotates the holographic lens sweep and dashed inner ring around the Harmos H logo.",
    rationale: "Provides smooth optical instrumentation motion around the centerpiece emblem.",
    usedOn: ["components/BootSequence"],
    duration: "8s",
    easing: "linear",
  },
  {
    id: "boot.reveal.ghostMaterialize",
    kind: "progress",
    keyframes: "bh-ghost-materialize",
    purpose: "Materializes hovered pipeline or domain briefing copy with a blur-to-sharp ghost hologram dissolve.",
    rationale: "Keeps the entry stage completely uncongested while revealing full institutional copy on hover and auto-dissolving afterward.",
    usedOn: ["components/BootSequence"],
    duration: "380ms",
    easing: "--ease-out",
  },
];


export const SANDBOX_AND_LASER_MOTION: readonly MotionEntry[] = [
  {
    id: "topbar.ambient.laserBeam",
    kind: "ambient",
    keyframes: "tb-laser-beam",
    purpose: "Sweeps a dual-layer optical laser beam across the sticky menu bar rail.",
    rationale: "Makes primary navigation and the active route boundary immediately legible against dense telemetry panels while freezing under reduced motion.",
    usedOn: ["components/TopBar"],
    duration: "4.4s",
    easing: "linear",
  },
  {
    id: "topbar.ambient.laserSheen",
    kind: "ambient",
    keyframes: "tb-laser-sheen",
    purpose: "Passes a restrained specular sheen across the menu bar glass chassis.",
    rationale: "Separates the persistent command header optically from scrolling content using GPU-composited transform and opacity only.",
    usedOn: ["components/TopBar"],
    duration: "7.8s",
    easing: "--ease-out",
  },
  {
    id: "topbar.ambient.sandboxBeacon",
    kind: "ambient",
    keyframes: "tb-sandbox-beacon",
    purpose: "Pulses the optical laser reticle indicator on the Sandbox menu trigger.",
    rationale: "Highlights the non-settlement Forensic Sandbox entry control inside the primary navigation bar without violating the emphasis ceiling.",
    usedOn: ["components/TopBar"],
    duration: "2.4s",
    easing: "--ease-in-out",
  },
  {
    id: "sandbox.ambient.auraDrift",
    kind: "ambient",
    keyframes: "sb-aura-drift",
    purpose: "Drifts calibrated plasma fields behind the Forensic Sandbox containment chamber.",
    rationale: "Establishes distinct spatial atmosphere for the non-settlement detonation workbench while pausing on operator toggle or reduced motion.",
    usedOn: ["routes/Sandbox"],
    duration: "14s",
    easing: "--ease-in-out",
  },
  {
    id: "sandbox.ambient.reactorCw",
    kind: "ambient",
    keyframes: "sb-reactor-cw",
    purpose: "Rotates the outer calibrated magnetic containment ring clockwise around the blast core.",
    rationale: "Gives the Sandbox a radial containment chamber geometry visually distinct from Notary linear archival rails.",
    usedOn: ["routes/Sandbox"],
    duration: "22s",
    easing: "linear",
  },
  {
    id: "sandbox.ambient.reactorCcw",
    kind: "ambient",
    keyframes: "sb-reactor-ccw",
    purpose: "Counter-rotates the inner flux barrier ring inside the Sandbox containment core.",
    rationale: "Creates layered gyroscopic depth around the active pre-settlement blast shield without competing with payload text.",
    usedOn: ["routes/Sandbox"],
    duration: "13s",
    easing: "linear",
  },
  {
    id: "sandbox.progress.vectorFire",
    kind: "progress",
    keyframes: "sb-vector-fire",
    purpose: "Streams curved photon trajectories from adversarial emitters toward the central blast shield.",
    rationale: "Shows directional ingress of clean or mutated instruction vectors into the pre-settlement interception core.",
    usedOn: ["routes/Sandbox"],
    duration: "1.35s",
    easing: "linear",
  },
  {
    id: "sandbox.ambient.shockwaveRing",
    kind: "ambient",
    keyframes: "sb-shockwave-ring",
    purpose: "Radiates a containment shockwave halo from the blast shield during active vector interception.",
    rationale: "Provides immediate kinetic feedback differentiating clean laminar pass-through from fail-closed adversarial deflection.",
    usedOn: ["routes/Sandbox"],
    duration: "2.2s",
    easing: "--ease-out",
  },
  {
    id: "sandbox.progress.scopeWave",
    kind: "progress",
    keyframes: "sb-scope-wave",
    purpose: "Scrolls the live forensic waveform trace across the right-hand telemetry oscilloscope.",
    rationale: "Visualizes real-time gate signal stability versus adversarial anomaly spikes inside the chamber HUD.",
    usedOn: ["routes/Sandbox"],
    duration: "2.1s",
    easing: "linear",
  },
  {
    id: "sandbox.ambient.barOscillate",
    kind: "ambient",
    keyframes: "sb-bar-oscillate",
    purpose: "Modulates vertical spectrum telemetry bars inside the Sandbox forensic oscilloscope.",
    rationale: "Keeps the diagnostic telemetry bay visibly alive and responsive to staged mutation vectors.",
    usedOn: ["routes/Sandbox"],
    duration: "1.7s",
    easing: "--ease-in-out",
  },
  {
    id: "sandbox.ambient.coreBreathe",
    kind: "ambient",
    keyframes: "sb-core-breathe",
    purpose: "Pulses the central hexagonal pre-settlement blast shield inside the reactor chamber.",
    rationale: "Anchors the operator eye on the active disposition state inside the radial containment schematic.",
    usedOn: ["routes/Sandbox"],
    duration: "3.1s",
    easing: "--ease-in-out",
  },
];

export const MOTION_REGISTRY: readonly MotionEntry[] = [
  ...SHELL_MOTION,
  ...PRIMITIVE_MOTION,
  ...SCREEN_MOTION,
  ...POLISH_MOTION,
  ...PROOF_MOTION,
  ...PROFILE_MOTION,
  ...HOLO_BEAM_MOTION,
  ...LIVE_VIZ_MOTION,
  ...CALIBRATED_SURFACE_MOTION,
  ...PRIME_VECTOR_MOTION,
  ...WITNESS_GLOW_MOTION,
  ...INSTITUTIONAL_ENTRY_MOTION,
  ...SANDBOX_AND_LASER_MOTION,
];

/**
 * Returns every violation of the registry rules. Empty means clean.
 *
 * This is the function the scan calls (scripts/motion-registry-check.mjs,
 * the last step of `npm run check`). It is written so the scan cannot
 * disagree with the registry about what the rule is. It includes the
 * emphasis ceiling from findOverAnimatedScreens(); before 2026-11-15 it did
 * not, and nothing called either function.
 *
 * `entries` defaults to the real registry; a test passes a fixture.
 */
export function findRegistryViolations(
  entries: readonly MotionEntry[] = MOTION_REGISTRY,
): string[] {
  const problems: string[] = [];

  const byId = new Map<string, number>();
  for (const entry of entries) {
    byId.set(entry.id, (byId.get(entry.id) ?? 0) + 1);
  }
  for (const [id, count] of byId) {
    if (count > 1) {
      problems.push(`duplicate id: ${id} (${count} entries)`);
    }
  }

  const byKeyframes = new Map<string, string[]>();
  for (const entry of entries) {
    const list = byKeyframes.get(entry.keyframes) ?? [];
    list.push(entry.id);
    byKeyframes.set(entry.keyframes, list);
  }
  for (const [kf, ids] of byKeyframes) {
    if (ids.length > 1) {
      problems.push(`duplicate keyframes "${kf}" under ids: ${ids.join(", ")}`);
    }
  }

  const collisionNames = new Set(KNOWN_COLLISIONS.map((c) => c.keyframes));
  for (const entry of entries) {
    const base = entry.keyframes.split(" ")[0];
    if (collisionNames.has(base)) {
      problems.push(
        `registered keyframes "${entry.keyframes}" is in KNOWN_COLLISIONS; ` +
          `resolve the collision before registering a canonical version`,
      );
    }
  }

  for (const entry of entries) {
    if (entry.usedOn.length === 0) {
      problems.push(`entry ${entry.id} lists no screen in usedOn`);
    }
    if (entry.purpose.trim().split(/\s+/).length < 4) {
      problems.push(`entry ${entry.id} purpose is too short to be a sentence`);
    }
    if (entry.rationale.trim().length < 40) {
      problems.push(
        `entry ${entry.id} rationale does not explain why motion is warranted`,
      );
    }
  }

  problems.push(...findOverAnimatedScreens(entries));

  return problems;
}

/**
 * Emphasis ceiling, scoped correctly.
 *
 * The ledger's deck rule (Section 11) is one VERIFIED-stamp animation per slide.
 * That is a ceiling on EMPHASIS, not on animation total. A screen legitimately
 * needs entry, exit, ambient live-state, progress and error motion.
 *
 * The real constraint: at most ONE emphasis or celebration animation per view,
 * because two things competing for attention means neither wins.
 */
export function findOverAnimatedScreens(
  entries: readonly MotionEntry[] = MOTION_REGISTRY,
): string[] {
  const count = new Map<string, number>();
  for (const entry of entries) {
    if (entry.kind !== "emphasis" && entry.kind !== "celebration") {
      continue;
    }
    for (const screen of entry.usedOn) {
      count.set(screen, (count.get(screen) ?? 0) + 1);
    }
  }
  const over: string[] = [];
  for (const [screen, n] of count) {
    if (n > 1) {
      over.push(
        `${screen}: ${n} emphasis animations (ceiling is 1 per view)`,
      );
    }
  }
  return over;
}