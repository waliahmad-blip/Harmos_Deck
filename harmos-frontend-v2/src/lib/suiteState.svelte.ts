import { HARMOS_SUITE_A, type SectorProfileId, type SuiteDepthRole, type SuiteRouteId } from "./harmosSuiteA";

export class SuiteState {
  depthRole = $state<SuiteDepthRole>("OPERATOR");
  sector = $state<SectorProfileId>("banking");

  setDepthRole(role: SuiteDepthRole) {
    this.depthRole = role;
  }

  setSector(profile: SectorProfileId) {
    this.sector = profile;
  }

  isIsolatedVerifier(routeId: SuiteRouteId): boolean {
    return HARMOS_SUITE_A.find((r) => r.id === routeId)?.isolatedVerifierView === true;
  }

  canShowInternalChrome(routeId: SuiteRouteId): boolean {
    return !this.isIsolatedVerifier(routeId);
  }
}

export const suiteState = new SuiteState();
