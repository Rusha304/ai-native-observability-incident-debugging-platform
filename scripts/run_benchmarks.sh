#!/usr/bin/env bash
set -euo pipefail

# Run k6 load test scenarios and store JSON summaries under benchmarks/results/.
#
# Usage:
#   bash scripts/run_benchmarks.sh
#   DURATION=30s bash scripts/run_benchmarks.sh   # shorter run for CI
#
# Prerequisites:
#   - k6 installed (brew install k6)
#   - Local stack running (make infra-up-lite && make dev)
#   - Failure modes reset (make reset-failure)
#   - payment_rest.js requires Python payment (PAYMENT_TRANSPORT=http); payment_grpc.js needs Go (default)

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
RESULTS_DIR="$ROOT_DIR/benchmarks/results"
K6_DIR="$ROOT_DIR/load/k6"

TIMESTAMP=$(date +%Y%m%d_%H%M%S)
DURATION="${DURATION:-1m}"
RATE="${RATE:-400}"
VUS="${VUS:-50}"

mkdir -p "$RESULTS_DIR"

echo "=== k6 Benchmark Suite ==="
echo "Timestamp: $TIMESTAMP"
echo "Duration:  $DURATION"
echo "Results:   $RESULTS_DIR"
echo ""

run_k6() {
    local script="$1"
    local name="$2"
    shift 2
    local outfile="$RESULTS_DIR/${name}_${TIMESTAMP}.json"

    echo "--- Running $name ($script) ---"
    if k6 run \
        --summary-export="$outfile" \
        "$@" \
        "$K6_DIR/$script" 2>&1; then
        echo "  -> Results: $outfile"
    else
        echo "  -> FAILED (exit $?), results may be partial"
    fi
    echo ""
}

run_k6 "telemetry_throughput.js" "telemetry_throughput" \
    -e "RATE=$RATE" -e "DURATION=$DURATION"

run_k6 "payment_rest.js" "payment_rest" \
    -e "VUS=$VUS" -e "DURATION=$DURATION"

run_k6 "payment_grpc.js" "payment_grpc" \
    -e "VUS=$VUS" -e "DURATION=$DURATION"

echo "=== Done ==="
echo "Results stored in: $RESULTS_DIR"
ls -la "$RESULTS_DIR"/*"$TIMESTAMP"* 2>/dev/null || echo "(no result files — services may not be running)"
