// Package admin serves the HTTP surface the rest of the tooling expects:
// /health, /metrics, and the /admin/failure-mode endpoints used by
// scripts/inject_failure.py. The payment hot path itself is gRPC-only.
package admin

import (
	"encoding/json"
	"fmt"
	"net/http"

	"github.com/prometheus/client_golang/prometheus/promhttp"

	"github.com/Rusha304/ai-native-observability-incident-debugging-platform/services/payment-service-go/internal/failure"
)

type failureModeRequest struct {
	Mode      string  `json:"mode"`
	LatencyMS int     `json:"latency_ms"`
	ErrorRate float64 `json:"error_rate"`
}

func NewMux(serviceName string, state *failure.State) *http.ServeMux {
	mux := http.NewServeMux()

	mux.HandleFunc("/health", func(w http.ResponseWriter, r *http.Request) {
		writeJSON(w, http.StatusOK, map[string]string{
			"status":  "healthy",
			"service": serviceName,
			"runtime": "go",
		})
	})

	mux.Handle("/metrics", promhttp.Handler())

	mux.HandleFunc("/admin/failure-mode", func(w http.ResponseWriter, r *http.Request) {
		switch r.Method {
		case http.MethodGet:
			writeJSON(w, http.StatusOK, state.Get())
		case http.MethodPost:
			var req failureModeRequest
			if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
				writeJSON(w, http.StatusBadRequest, map[string]string{"error": "invalid JSON body"})
				return
			}
			if !validMode(req.Mode) {
				writeJSON(w, http.StatusBadRequest, map[string]string{
					"error": fmt.Sprintf("unknown mode %q", req.Mode),
				})
				return
			}
			state.SetMode(failure.Mode(req.Mode), req.LatencyMS, req.ErrorRate)
			writeJSON(w, http.StatusOK, state.Get())
		default:
			w.WriteHeader(http.StatusMethodNotAllowed)
		}
	})

	return mux
}

func validMode(mode string) bool {
	switch failure.Mode(mode) {
	case failure.ModeNormal, failure.ModeLatency, failure.ModeErrors, failure.ModeIntermittent:
		return true
	}
	return false
}

func writeJSON(w http.ResponseWriter, code int, payload any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(payload)
}
