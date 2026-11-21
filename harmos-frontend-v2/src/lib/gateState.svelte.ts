// gateState — the front door's shared flag.
// phase: "story" (boot playing) → "deck" (pages live).
// OBSERVER MODE: phase "deck" with unlocked=false — every page renders
// live, navigation is free, and any action click summons the sovereign
// lock overlay (lockOpen). The lock is the demo: visitors experience
// Harmos verification first-hand. Session-persisted by GateLock.
export const gate = $state({
  phase: "story" as "splash" | "story" | "lock" | "deck",
  unlocked: false,
  lockOpen: false,
  pendingClick: null as HTMLElement | null,
});
