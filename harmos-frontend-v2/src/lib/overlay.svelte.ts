// One screen-ownership counter for every full-screen surface.
//
// The agent chamber, the watchtower panel and the Ask legend veil all
// freeze the deck behind them. Independent writers of body.overflow fight:
// closing one restores scrolling for the others and lets the floating orb
// sit on top of a modal. Depth is reference-counted here so the last
// surface to close restores the page, and the orb stows whenever a surface
// other than its own owns the screen.
//
// The count that drives the logic is a plain module variable, never read
// reactively. An $effect that calls claimScreen must not acquire a
// dependency on the very state claimScreen writes, or it re-triggers itself
// until Svelte aborts with effect_update_depth_exceeded. The exported
// mirror exists only so the render can observe the depth.

export const overlays = $state({ depth: 0 });

let depth = 0;
let savedOverflow = "";

/** Claim the screen. Returns an idempotent release function. */
export function claimScreen(): () => void {
  if (typeof document === "undefined") return () => {};
  if (depth === 0) savedOverflow = document.body.style.overflow;
  depth += 1;
  overlays.depth = depth;
  document.body.style.overflow = "hidden";
  let released = false;
  return () => {
    if (released) return;
    released = true;
    depth = Math.max(0, depth - 1);
    overlays.depth = depth;
    if (depth === 0) document.body.style.overflow = savedOverflow;
  };
}

/** True while any full-screen surface owns the page. */
export function screenClaimed(): boolean {
  return depth > 0;
}
