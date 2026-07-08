// Direct benchmark of the Go payment service over gRPC.
//
// Used for the REST-vs-gRPC comparison in docs/PERFORMANCE_NOTES.md.
// Pin the provider simulation to 0ms first so the numbers measure service
// and transport overhead, not the simulated provider:
//
//   curl -X POST localhost:8002/admin/failure-mode \
//     -H 'Content-Type: application/json' \
//     -d '{"mode": "latency", "latency_ms": 0}'
//
// Run:
//   k6 run load/k6/payment_grpc.js
//   k6 run -e VUS=100 -e DURATION=3m load/k6/payment_grpc.js

import grpc from "k6/net/grpc";
import { check, sleep } from "k6";

const TARGET = __ENV.PAYMENT_GRPC_TARGET || "localhost:50051";
const VUS = parseInt(__ENV.VUS || "100");
const DURATION = __ENV.DURATION || "3m";

const client = new grpc.Client();
client.load(["../../proto"], "payment/v1/payment.proto");

export const options = {
  scenarios: {
    payments: {
      executor: "constant-vus",
      vus: VUS,
      duration: DURATION,
    },
  },
  thresholds: {
    grpc_req_duration: ["p(95)<100", "p(99)<200"],
  },
};

export default function () {
  client.connect(TARGET, { plaintext: true, reflect: false });

  const res = client.invoke("payment.v1.PaymentService/ProcessPayment", {
    order_id: `ord_${__VU}_${__ITER}`,
    user_id: `user_${__VU}`,
    amount: 99.99,
    currency: "USD",
    trace_id: "",
  });

  check(res, {
    "status OK": (r) => r && r.status === grpc.StatusOK,
    "payment succeeded": (r) =>
      r && r.message && r.message.status === "PAYMENT_STATUS_SUCCEEDED",
  });

  client.close();
  sleep(0.01);
}
