// Package failure ports the payment failure-mode simulator from the original
// Python implementation (services/payment_service/failure_modes.py) so demos
// and inject_failure.py behave identically against either service.
package failure

import (
	"math/rand"
	"sync"
	"time"
)

// Mode is one of: normal, latency, errors, intermittent.
type Mode string

const (
	ModeNormal       Mode = "normal"
	ModeLatency      Mode = "latency"
	ModeErrors       Mode = "errors"
	ModeIntermittent Mode = "intermittent"
)

// State holds the current failure-mode configuration.
type State struct {
	mu        sync.Mutex
	mode      Mode
	latencyMS int
	errorRate float64
	rng       *rand.Rand
}

// Snapshot is a read-only copy of the state for the admin API.
type Snapshot struct {
	Mode      string  `json:"mode"`
	LatencyMS int     `json:"latency_ms"`
	ErrorRate float64 `json:"error_rate"`
}

// NewState returns a State in normal mode with a deterministic RNG,
// matching the Python default seed.
func NewState() *State {
	return &State{
		mode: ModeNormal,
		rng:  rand.New(rand.NewSource(42)),
	}
}

// SetMode replaces the active failure mode.
func (s *State) SetMode(mode Mode, latencyMS int, errorRate float64) {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.mode = mode
	s.latencyMS = latencyMS
	s.errorRate = errorRate
}

// Get returns a snapshot of the current configuration.
func (s *State) Get() Snapshot {
	s.mu.Lock()
	defer s.mu.Unlock()
	return Snapshot{Mode: string(s.mode), LatencyMS: s.latencyMS, ErrorRate: s.errorRate}
}

// Process simulates one payment attempt. It returns whether the payment
// succeeded, the failure reason if not, and the simulated provider time.
// Unlike the Python version, the sleep only blocks this goroutine, so
// concurrent payments are unaffected.
func (s *State) Process() (ok bool, failureReason string, sleepMS float64) {
	s.mu.Lock()
	mode := s.mode
	latency := s.latencyMS
	errorRate := s.errorRate
	uniform := func(lo, hi float64) float64 { return lo + s.rng.Float64()*(hi-lo) }
	roll := s.rng.Float64()
	roll2 := s.rng.Float64()
	s.mu.Unlock()

	sleep := func(ms float64) {
		time.Sleep(time.Duration(ms * float64(time.Millisecond)))
	}

	switch mode {
	case ModeNormal:
		sleepMS = uniform(20, 80)
		sleep(sleepMS)
		return true, "", sleepMS

	case ModeLatency:
		sleepMS = float64(latency)
		sleep(sleepMS)
		if sleepMS > 1500 {
			return false, "provider_timeout", sleepMS
		}
		return true, "", sleepMS

	case ModeErrors:
		sleepMS = uniform(20, 60)
		sleep(sleepMS)
		if roll < errorRate {
			return false, "provider_error", sleepMS
		}
		return true, "", sleepMS

	case ModeIntermittent:
		if roll < 0.5 {
			sleepMS = float64(latency)
		} else {
			sleepMS = uniform(50, 150)
		}
		sleep(sleepMS)
		if roll2 < errorRate {
			if sleepMS > 800 {
				return false, "provider_timeout", sleepMS
			}
			return false, "provider_error", sleepMS
		}
		if sleepMS > 1500 {
			return false, "provider_timeout", sleepMS
		}
		return true, "", sleepMS
	}

	return true, "", 0
}
