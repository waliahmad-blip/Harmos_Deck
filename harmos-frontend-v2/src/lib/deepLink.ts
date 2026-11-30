// Pure deep-link gate rule. Dependency-free: plain node --test loads it.
// The boot narrative is for first/root visits, not a wall on every URL.
// Any declared #/route lands directly on its screen (observer mode if locked).
export function skipBoot(path: string, trusted: boolean): boolean {
  if (trusted) return true;
  const p = (path ?? "").trim();
  return p !== "" && p !== "/";
}
