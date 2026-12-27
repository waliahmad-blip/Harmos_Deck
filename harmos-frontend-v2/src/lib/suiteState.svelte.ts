import { CONSOLE_ROUTES, type ConsoleDepthRole, type ConsoleRouteId, type SectorProfileId } from "./consoleRoutes";

export class ConsoleState {
  depthRole = $state<ConsoleDepthRole>("OPERATOR");
  sector = $state<SectorProfileId>("banking");

  setDepthRole(role: ConsoleDepthRole) {
    this.depthRole = role;
  }

  setSector(profile: SectorProfileId) {
    this.sector = profile;
  }

  isIsolatedVerifier(routeId: ConsoleRouteId): boolean {
    return CONSOLE_ROUTES.find((r) => r.id === routeId)?.isolatedVerifierView === true;
  }

  canShowInternalChrome(routeId: ConsoleRouteId): boolean {
    return !this.isIsolatedVerifier(routeId);
  }
}

export const consoleState = new ConsoleState();
export const suiteState = consoleState;
