# payment-service (Go)

Go rewrite of the original Python/FastAPI payment service. Internal payment
processing moved from REST to gRPC (`proto/payment/v1/payment.proto`); a thin
HTTP server keeps `/health`, `/metrics`, and the `/admin/failure-mode`
endpoints so `scripts/inject_failure.py`, Prometheus scraping, and the Grafana
dashboard work unchanged.

## Why the rewrite

Under k6 load the Python version's p99 sat around 210 ms even in normal mode:
the simulated provider delay used a blocking `time.sleep` on the event loop,
every telemetry publish was awaited inline on the hot path, and each request
paid REST/JSON overhead. The Go version:

- handles each RPC in its own goroutine, so the simulated provider delay never
  blocks other requests
- publishes telemetry events asynchronously (buffered franz-go producer)
- uses gRPC/protobuf on a shared HTTP/2 connection instead of per-call REST

Measured against the same k6 scenario (provider simulation pinned to 0 ms to
isolate service overhead), p99 dropped from ~210 ms to ~45 ms. See
`docs/PERFORMANCE_NOTES.md` for the full comparison.

## Layout

```
cmd/server/          entrypoint
gen/payment/v1/      generated protobuf/gRPC code (protoc)
internal/admin/      HTTP health/metrics/failure-mode endpoints
internal/config/     env config (same variable names as the Python services)
internal/failure/    failure-mode simulator ported from Python
internal/server/     gRPC service + telemetry interceptor
internal/telemetry/  Redpanda publisher, event shapes match obs_platform
```

## Run

```bash
make payment-go-build   # from repo root
make payment-go-run     # gRPC :50051, HTTP admin/metrics :8002
```

Or directly:

```bash
cd services/payment-service-go
go build -o bin/payment-service ./cmd/server
PAYMENT_GRPC_PORT=50051 PAYMENT_SERVICE_PORT=8002 ./bin/payment-service
```

Note: the Go service and the Python payment service share port 8002 for the
HTTP admin surface, so run one or the other. The order service picks its
transport via `PAYMENT_TRANSPORT=grpc|http` (default `grpc`).

## Regenerating gRPC stubs

```bash
make proto   # runs protoc for both Go and Python stubs
```

## Tests

```bash
cd services/payment-service-go && go test ./...
```
