// One screen-ownership counter for every full-screen surface.
//
// The agent chamber, the watchtower panel and the Ask legend veil all
// freeze the deck behind them. Independent writers of body.overflow fight:
// closing one restores scrolling for the others and lets the floating orb
// sit on top of a modal. Depth is reference-counted here so the last
// surface to close is the one that restores the page, and the orb stows
// whenever a surface other than its own owns the screen.

export const overlays = $state({ depth: 0 });

let savedOverflow = "";

/** Claim the screen. Returns an idempotent release function. */
export function claimScreen(): () => void {
  if (typeof document === "undefined") return () => {};
  if (overlays.depth === 0) savedOverflow = document.body.style.overflow;
  overlays.depth += 1;
  document.body.style.overflow = "hidden";
  let released = false;
  return () => {
    if (released) return;
    released = true;
    overlays.depth = Math.max(0, overlays.depth - 1);
    if (overlays.depth === 0) document.body.style.overflow = savedOverflow;
  };
}

/** True while any full-screen surface owns the page. */
export function screenClaimed(): boolean {
  return overlays.depth > 0;
}
