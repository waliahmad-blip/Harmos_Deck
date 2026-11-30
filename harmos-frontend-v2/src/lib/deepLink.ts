// Pure deep-link gate rule. Dependency-free: plain node --test loads it.
// The boot narrative is for first/root visits, not a wall on every URL.
// Any declared #/route lands directly on its screen (observer mode if locked).
export function skipBoot(path: string, trusted: boolean): boolean {
  if (trusted) return true;
  const p = (path ?? "").trim();
  return p !== "" && p !== "/";
}

// Public funnels are anonymous first-class: no observer lock on their actions.
// Enrolment creates an identity (not a funds action), so it joins /ask and
// /verify as a public door (LANE 2 doctrine).
export function publicFunnel(path: string): boolean {
  const p = (path ?? "").trim();
  return p === "/bazar/join" || p === "/ask" || p.startsWith("/ask/")
    || p === "/verify" || p.startsWith("/verify/");
}
