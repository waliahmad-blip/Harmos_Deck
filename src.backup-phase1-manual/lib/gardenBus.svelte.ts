// ═══════════════════════════════════════════════════════════════════════
// gardenBus.svelte.ts — the seam between product surfaces and the garden
// ─────────────────────────────────────────────────────────────────────
// Surfaces emit; the engine (mounted in App.svelte) listens. No prop
// drilling, no component knowing about three.js. USPTO #63/915,788.
// ═══════════════════════════════════════════════════════════════════════

export type SealListener = (strength: number) => void;

const listeners = new Set<SealListener>();

/** A receipt was sealed — the world should crystallize a little more. */
export function emitSeal(strength = 1): void {
  for (const fn of listeners) fn(strength);
}

/** Returns an unsubscribe disposer. */
export function onSeal(fn: SealListener): () => void {
  listeners.add(fn);
  return () => listeners.delete(fn);
}
