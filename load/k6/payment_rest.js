// Direct benchmark of the Python payment service over REST.
//
// Counterpart to payment_grpc.js — same VU count and duration, hitting
// POST /payments on the original FastAPI implementation. Pin the provider
// simulation to 0ms first (see payment_grpc.js) so both benchmarks measure
// service and transport overhead only.
//
// Run:
//   k6 run load/k6/payment_rest.js
//   k6 run -e VUS=100 -e DURATION=3m load/k6/payment_rest.js

import http from "k6/http";
import { check, sleep } from "k6";

const PAYMENT_URL = __ENV.PAYMENT_URL || "http://localhost:8002";
const VUS = parseInt(__ENV.VUS || "100");
const DURATION = __ENV.DURATION || "3m";

export const options = {
  scenarios: {
    payments: {
      executor: "constant-vus",
      vus: VUS,
      duration: DURATION,
    },
  },
  thresholds: {
    http_req_duration: ["p(99)<500"],
  },
};

export default function () {
  const payload = JSON.stringify({
    order_id: `ord_${__VU}_${__ITER}`,
    user_id: `user_${__VU}`,
    amount: 99.99,
    currency: "USD",
  });

  const res = http.post(`${PAYMENT_URL}/payments`, payload, {
    headers: { "Content-Type": "application/json" },
    tags: { name: "POST /payments" },
  });

  check(res, {
    "status is 200": (r) => r.status === 200,
    "payment succeeded": (r) => {
      try {
        return r.json("status") === "succeeded";
      } catch (e) {
        return false;
      }
    },
  });

  sleep(0.01);
}
