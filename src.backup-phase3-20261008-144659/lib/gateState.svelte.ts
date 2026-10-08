// gateState — the front door's shared flag.
// phase: "story" (boot playing) → "lock" (passcode inline) → "deck" (unlocked).
// Session-persisted by GateLock; unified experience.
export const gate = $state({ phase: "story" as "story" | "lock" | "deck", unlocked: false });
