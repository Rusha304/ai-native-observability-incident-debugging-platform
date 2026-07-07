// k6 throughput test for the telemetry ingestion pipeline.
//
// Uses a constant-arrival-rate executor so request rate is held steady
// regardless of service latency. The goal is to find the sustained
// events/sec the OTel -> Redpanda -> ClickHouse pipeline can absorb on a
// single node without consumer lag growing unbounded.
//
// Each POST /orders produces ~10 telemetry events across order-service,
// payment-service, and notification-service (http.request logs, request
// events, spans, and business logs). 800 orders/sec therefore pushes
// roughly 8K events/sec through Redpanda into ClickHouse.
//
// Run:
//   k6 run load/k6/telemetry_throughput.js
//   k6 run -e RATE=800 -e DURATION=10m load/k6/telemetry_throughput.js
//
// While running, watch consumer lag and insert batch sizes:
//   docker exec -it redpanda rpk group describe telemetry-ingestor
//   ClickHouse: SELECT count() FROM request_events WHERE timestamp >= now() - INTERVAL 1 MINUTE

import http from "k6/http";
import { check } from "k6";
import { Counter } from "k6/metrics";

const ORDER_URL = __ENV.ORDER_URL || "http://localhost:8001";
const RATE = parseInt(__ENV.RATE || "800"); // orders/sec at peak
const DURATION = __ENV.DURATION || "10m";

// Rough events produced per order across all three services.
const EVENTS_PER_ORDER = 10;

export const telemetryEvents = new Counter("telemetry_events_emitted");

export const options = {
  scenarios: {
    steady_ingest: {
      executor: "constant-arrival-rate",
      rate: RATE,
      timeUnit: "1s",
      duration: DURATION,
      preAllocatedVUs: 200,
      maxVUs: 600,
    },
  },
  thresholds: {
    http_req_failed: ["rate<0.02"],
    http_req_duration: ["p(99)<2000"],
  },
};

export default function () {
  const payload = JSON.stringify({
    user_id: `load_${__VU}`,
    amount: 99.99,
    currency: "USD",
    items: [{ sku: "sku_load", quantity: 1 }],
  });

  const res = http.post(`${ORDER_URL}/orders`, payload, {
    headers: { "Content-Type": "application/json" },
    tags: { name: "POST /orders (ingest)" },
  });

  check(res, { "status is 200": (r) => r.status === 200 });
  telemetryEvents.add(EVENTS_PER_ORDER);
}

export function handleSummary(data) {
  const reqs = data.metrics.http_reqs ? data.metrics.http_reqs.values.count : 0;
  const rate = data.metrics.http_reqs ? data.metrics.http_reqs.values.rate : 0;
  const summary = {
    orders_sent: reqs,
    orders_per_sec: Math.round(rate * 100) / 100,
    approx_events_per_sec: Math.round(rate * EVENTS_PER_ORDER),
  };
  console.log(`\nApprox pipeline throughput: ${summary.approx_events_per_sec} events/sec`);
  return {
    stdout: JSON.stringify(summary, null, 2) + "\n",
  };
}
