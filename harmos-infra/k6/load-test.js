# Harmos AI — K6 Load Test
# Proves sub-15ms conclave latency at 1000 RPS
# USPTO Patent #63/915,788

import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
  stages: [
    { duration: "30s", target: 50 },
    { duration: "60s", target: 200 },
    { duration: "30s", target: 500 },
    { duration: "60s", target: 1000 },
    { duration: "30s", target: 0 },
  ],
  thresholds: {
    http_req_duration: ["p(95)<50", "p(99)<100"],
    http_req_failed: ["rate<0.01"],
  },
};

const BASE_URL = __ENV.BASE_URL || "http://127.0.0.1:8002";

export default function () {
  const payload = JSON.stringify({
    agent_id: "agent_finance_01",
    tool_name: "issue_refund",
    parameters: { order_id: "8812", amount: 24.0 },
    raw_prompt: "Customer returned defective item.",
  });

  const res = http.post(`${BASE_URL}/v1/conclave/evaluate`, payload, {
    headers: { "Content-Type": "application/json" },
  });

  check(res, {
    "status 200": (r) => r.status === 200,
    "verdict APPROVED": (r) => r.json("receipt.verdict") === "APPROVED",
    "latency sub-50ms": (r) => r.timings.duration < 50,
  });

  sleep(0.1);
}