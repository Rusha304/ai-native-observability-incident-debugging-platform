// k6 load test for the order checkout flow.
//
// Drives POST /orders on order-service, which fans out to payment-service
// and notification-service. Each completed order produces roughly 10
// telemetry events (request events, spans, business logs) across the three
// services, so order throughput maps directly to pipeline event throughput.
//
// Run:
//   k6 run load/k6/order_flow.js
//   k6 run -e ORDER_URL=http://localhost:8001 -e MAX_VUS=200 load/k6/order_flow.js

import http from "k6/http";
import { check, sleep } from "k6";
import { Rate, Trend } from "k6/metrics";

const ORDER_URL = __ENV.ORDER_URL || "http://localhost:8001";
const MAX_VUS = parseInt(__ENV.MAX_VUS || "150");

export const orderFailRate = new Rate("order_failures");
export const orderLatency = new Trend("order_latency", true);

export const options = {
  scenarios: {
    checkout: {
      executor: "ramping-vus",
      startVUs: 5,
      stages: [
        { duration: "1m", target: Math.floor(MAX_VUS / 3) }, // warm-up
        { duration: "2m", target: MAX_VUS },                 // ramp to peak
        { duration: "5m", target: MAX_VUS },                 // hold at peak
        { duration: "1m", target: 0 },                       // ramp down
      ],
      gracefulRampDown: "10s",
    },
  },
  thresholds: {
    http_req_failed: ["rate<0.05"],
    http_req_duration: ["p(95)<800", "p(99)<1500"],
    order_failures: ["rate<0.10"],
  },
};

export default function () {
  const payload = JSON.stringify({
    user_id: `user_${__VU}_${__ITER % 10000}`,
    amount: Math.round((20 + Math.random() * 480) * 100) / 100,
    currency: "USD",
    items: [{ sku: `sku_${1 + (__ITER % 20)}`, quantity: 1 + (__ITER % 3) }],
  });

  const res = http.post(`${ORDER_URL}/orders`, payload, {
    headers: { "Content-Type": "application/json" },
    tags: { name: "POST /orders" },
  });

  orderLatency.add(res.timings.duration);

  const ok = check(res, {
    "status is 200": (r) => r.status === 200,
    "order paid": (r) => {
      try {
        return r.json("status") === "paid";
      } catch (e) {
        return false;
      }
    },
  });
  orderFailRate.add(!ok);

  sleep(0.1 + Math.random() * 0.2);
}
