package failure

import "testing"

func TestNormalModeSucceeds(t *testing.T) {
	s := NewState()
	ok, reason, sleepMS := s.Process()
	if !ok {
		t.Fatalf("normal mode should succeed, got failure: %s", reason)
	}
	if sleepMS < 20 || sleepMS > 80 {
		t.Fatalf("normal mode sleep out of range: %f", sleepMS)
	}
}

func TestLatencyModeTimesOutPast1500ms(t *testing.T) {
	s := NewState()
	s.SetMode(ModeLatency, 1501, 0)
	ok, reason, _ := s.Process()
	if ok || reason != "provider_timeout" {
		t.Fatalf("expected provider_timeout, got ok=%v reason=%q", ok, reason)
	}
}

func TestErrorsModeRespectsErrorRate(t *testing.T) {
	s := NewState()
	s.SetMode(ModeErrors, 0, 1.0)
	ok, reason, _ := s.Process()
	if ok || reason != "provider_error" {
		t.Fatalf("expected provider_error at error_rate=1.0, got ok=%v reason=%q", ok, reason)
	}

	s.SetMode(ModeErrors, 0, 0.0)
	ok, _, _ = s.Process()
	if !ok {
		t.Fatal("expected success at error_rate=0.0")
	}
}

func TestSetModeIsReflectedInSnapshot(t *testing.T) {
	s := NewState()
	s.SetMode(ModeIntermittent, 1000, 0.3)
	snap := s.Get()
	if snap.Mode != "intermittent" || snap.LatencyMS != 1000 || snap.ErrorRate != 0.3 {
		t.Fatalf("unexpected snapshot: %+v", snap)
	}
}
