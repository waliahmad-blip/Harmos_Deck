// Hash-based router — two routes, zero dependencies
// USPTO Patent #63/915,788

import { routeTransition } from "./viewTransitions";

function currentPath(): string {
  if (typeof window === "undefined") return "/";
  const hash = window.location.hash.replace(/^#/, "").split("?")[0];
  return hash.startsWith("/") ? hash : "/";
}

function currentRaw(): string {
  if (typeof window === "undefined") return "/";
  const hash = window.location.hash.replace(/^#/, "");
  return hash.startsWith("/") ? hash : "/";
}

// path = query-stripped (routing) · raw = full hash incl. ?query (deep links)
export const route = $state({ path: currentPath(), raw: currentRaw() });

if (typeof window !== "undefined") {
  window.addEventListener("hashchange", () => {
    routeTransition(() => {
      route.path = currentPath();
      route.raw = currentRaw();
    });
  });
}

export function go(path: string) {
  window.location.hash = path;
}