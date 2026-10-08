// Hash-based router — two routes, zero dependencies
// USPTO Patent #63/915,788

function currentPath(): string {
  if (typeof window === "undefined") return "/";
  const hash = window.location.hash.replace(/^#/, "");
  return hash.startsWith("/") ? hash : "/";
}

export const route = $state({ path: currentPath() });

if (typeof window !== "undefined") {
  window.addEventListener("hashchange", () => {
    route.path = currentPath();
  });
}

export function go(path: string) {
  window.location.hash = path;
}