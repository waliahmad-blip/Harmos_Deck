import { api } from "./api";

export type ConnState = "live" | "offline";
export type Provenance = "live" | "sim" | "mock";

export const link = $state({
  state: "offline" as ConnState,
  gatewayUp: false,
  lastCheckedAt: 0,
  lastError: "",
});

export const auth = $state({
  required: false,
  lastPath: "",
});

export function clearAuthRequired(): void {
  auth.required = false;
  auth.lastPath = "";
}

export async function probeGateway(): Promise<boolean> {
  try {
    const res = await api.request<Record<string, unknown>>("/v1/ask/meta/health");
    link.gatewayUp = Boolean(res.ok);
    link.state = res.ok ? "live" : "offline";
    link.lastCheckedAt = Date.now();
    link.lastError = res.ok ? "" : (typeof res.error === "string" ? res.error : "health probe failed");
    return link.gatewayUp;
  } catch (e) {
    link.gatewayUp = false;
    link.state = "offline";
    link.lastCheckedAt = Date.now();
    link.lastError = e instanceof Error ? e.message : "gateway unreachable";
    return false;
  }
}
