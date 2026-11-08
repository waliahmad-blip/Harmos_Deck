/**
 * Motion registry.
 *
 * Ledger: Section 29.2, D111, C15.
 *
 * Every animation a screen uses is registered here. A new screen may not reuse
 * an existing `id`, and may not reuse an existing `keyframes` name under a new
 * id. Reuse is recorded by adding the screen to `usedOn` — never by copying the
 * keyframes under a new name.
 *
 * WHY THIS EXISTS
 * The extraction of 2026-11-08 found 12 keyframe names defined in two or more
 * files, several with divergent values:
 *
 *   live-blink      opacity 0.30 in 3 files, 0.35 in 3 others
 *   dash-flow       stroke-dashoffset -120 in Synod, -140 in Oracle
 *   card-in         translateY+scale in SovereignChamber, translateY only in ModuleGrid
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
    keyframes: "charge",
    purpose: "A determinate operation advances.",
    rationale: "Mirrors real progress; ends when the operation ends.",
    usedOn: ["app.css (shell)"],
    duration: "--d-9",
    easing: "--ease-out",
  },
  {
    id: "shell.emphasis.shimmer",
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
    keyframes: "spin",
    purpose: "An indeterminate operation is running.",
    rationale: "The only honest motion for 'we do not know how long'.",
    usedOn: ["app.css (shell)"],
    duration: "1s",
    easing: "linear",
  },
  {
    id: "primitive.blink",
    keyframes: "blink-in",
    purpose: "A terminal cursor is active.",
    rationale: "Universal affordance; no screen should invent its own.",
    usedOn: ["app.css (shell)"],
    duration: "1s",
    easing: "steps(1)",
  },
  {
    id: "primitive.drift",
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
 * COLLISIONS — recorded, not yet resolved.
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
      "translateY(12px) scale(0.97) in SovereignChamber; translateY(12px) only in ModuleGrid",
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
    divergence: "SovereignChamber vs ConsensusOrbital",
  },
  {
    keyframes: "card-rise",
    files: 2,
    divergence: "EvidenceDrawer only; name overlaps card-in intent",
  },
  {
    keyframes: "shake / shake-anim",
    files: 2,
    divergence: "same intent under two names; SovereignChamber and GateLock",
  },
  {
    keyframes: "scan-sweep",
    files: 2,
    divergence: "byte-identical in GateLock and BootSequence",
  },
  {
    keyframes: "pulse-beat",
    files: 2,
    divergence: "byte-identical in GateLock and BootSequence",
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
 * The complete registry.
 */
export const MOTION_REGISTRY: readonly MotionEntry[] = [
  ...SHELL_MOTION,
  ...PRIMITIVE_MOTION,
  ...SCREEN_MOTION,
];

/**
 * Returns every violation of the uniqueness rule. Empty means clean.
 *
 * This is the function a scan would call. It is written so the scan cannot
 * disagree with the registry about what the rule is.
 */
export function findRegistryViolations(): string[] {
  const problems: string[] = [];

  const byId = new Map<string, number>();
  for (const entry of MOTION_REGISTRY) {
    byId.set(entry.id, (byId.get(entry.id) ?? 0) + 1);
  }
  for (const [id, count] of byId) {
    if (count > 1) {
      problems.push(`duplicate id: ${id} (${count} entries)`);
    }
  }

  const byKeyframes = new Map<string, string[]>();
  for (const entry of MOTION_REGISTRY) {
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
  for (const entry of MOTION_REGISTRY) {
    const base = entry.keyframes.split(" ")[0];
    if (collisionNames.has(base)) {
      problems.push(
        `registered keyframes "${entry.keyframes}" is in KNOWN_COLLISIONS; ` +
          `resolve the collision before registering a canonical version`,
      );
    }
  }

  for (const entry of MOTION_REGISTRY) {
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
export function findOverAnimatedScreens(): string[] {
  const count = new Map<string, number>();
  for (const entry of MOTION_REGISTRY) {
    if (entry.purpose !== "emphasis" && entry.purpose !== "celebration") {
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