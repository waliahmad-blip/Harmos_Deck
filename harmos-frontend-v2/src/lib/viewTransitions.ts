// Route view transitions — FRONTEND_POLISH_TASK.md phase 1.
//
// Wraps the router's state update in document.startViewTransition, so every
// route change crossfades: hash links, go() calls, back and forward alike.
// Keyframes pl-route-out / pl-route-in live in polish.css and are registered
// in motionRegistry.ts (polish.exit.route, polish.entry.route).
//
// Routing behaviour is unchanged:
//   · Without View Transitions support, or under prefers-reduced-motion,
//     apply() runs synchronously, exactly as before.
//   · With support, apply() runs inside the update callback, after the old
//     view is captured. That is about one frame later. Code after go() could
//     never see the new route synchronously anyway: hashchange is already an
//     async event.
//   · apply() reads window.location, so overlapping transitions settle on
//     the latest hash. If the browser skips the transition, or the callback
//     never runs, a timeout applies the route. A route change is never lost.
//
// Reduced motion is read from motion.svelte.ts, the existing store. No new
// state is created here.

import { tick } from "svelte";
import { reducedMotion } from "./motion.svelte";

/** If the update callback has not run by then, apply the route anyway. */
const APPLY_DEADLINE_MS = 500;

export function routeTransition(apply: () => void): void {
  if (
    typeof document === "undefined" ||
    typeof document.startViewTransition !== "function" ||
    reducedMotion()
  ) {
    apply();
    return;
  }

  let applied = false;
  const applyOnce = () => {
    if (applied) return;
    applied = true;
    apply();
  };
  const deadline = setTimeout(applyOnce, APPLY_DEADLINE_MS);

  try {
    const transition = document.startViewTransition(async () => {
      clearTimeout(deadline);
      applyOnce();
      await tick();
    });
    // A skipped transition rejects these promises. That is expected and must
    // not surface as an unhandled rejection.
    transition.ready.catch(() => {});
    transition.updateCallbackDone.catch(() => {});
    transition.finished.catch(() => {});
  } catch {
    clearTimeout(deadline);
    applyOnce();
  }
}
