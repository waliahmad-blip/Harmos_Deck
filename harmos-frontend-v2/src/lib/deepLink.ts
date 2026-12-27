export function isNotaryRoute(path: string): boolean {
  return path === "/notary" || path.startsWith("/notary/");
}

export function publicFunnel(path: string): boolean {
  return isNotaryRoute(path);
}

export function skipBoot(path: string, hasToken: boolean): boolean {
  return hasToken || isNotaryRoute(path) || path === "/" || path === "/witness" || path === "/intercept" || path === "/mandate";
}
