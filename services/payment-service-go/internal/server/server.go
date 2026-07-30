// Package server implements the PaymentService gRPC API.
package server

import (
	"context"
	"encoding/json"
	"fmt"
	"time"

	"github.com/prometheus/client_golang/prometheus"
	"github.com/prometheus/client_golang/prometheus/promauto"

	paymentv1 "github.com/Rusha304/ai-native-observability-incident-debugging-platform/services/payment-service-go/gen/payment/v1"
	"github.com/Rusha304/ai-native-observability-incident-debugging-platform/services/payment-service-go/internal/failure"
	"github.com/Rusha304/ai-native-observability-incident-debugging-platform/services/payment-service-go/internal/telemetry"
)

// Metric names match the Python services so the existing Grafana dashboard
// keeps working when the Go service is swapped in.
var (
	paymentSuccess = promauto.NewCounterVec(
		prometheus.CounterOpts{Name: "payment_success_total", Help: "Successful payments"},
		[]string{"service"},
	)
	paymentFailure = promauto.NewCounterVec(
		prometheus.CounterOpts{Name: "payment_failure_total", Help: "Failed payments"},
		[]string{"service"},
	)
)

type PaymentServer struct {
	paymentv1.UnimplementedPaymentServiceServer

	ServiceName string
	State       *failure.State
	Publisher   *telemetry.Publisher
}

func New(serviceName string, state *failure.State, pub *telemetry.Publisher) *PaymentServer {
	return &PaymentServer{ServiceName: serviceName, State: state, Publisher: pub}
}

func (s *PaymentServer) ProcessPayment(
	ctx context.Context, req *paymentv1.ProcessPaymentRequest,
) (*paymentv1.ProcessPaymentResponse, error) {
	paymentID := telemetry.NewID("pay_")
	traceID := req.GetTraceId()

	s.emitBusinessLog("payment.started", "Payment processing started", "info", req, paymentID, traceID, 0)

	ok, reason, sleepMS := s.State.Process()

	if ok {
		paymentSuccess.WithLabelValues(s.ServiceName).Inc()
		s.publishCounter("payment_success_total", 1.0)
		s.emitBusinessLog("payment.succeeded", "Payment succeeded", "info", req, paymentID, traceID, sleepMS)
		return &paymentv1.ProcessPaymentResponse{
			PaymentId:   paymentID,
			OrderId:     req.GetOrderId(),
			Status:      paymentv1.PaymentStatus_PAYMENT_STATUS_SUCCEEDED,
			TraceId:     traceID,
			ProcessedAt: time.Now().UTC().Format(time.RFC3339Nano),
		}, nil
	}

	paymentFailure.WithLabelValues(s.ServiceName).Inc()
	s.publishCounter("payment_failure_total", 1.0)
	eventName := "payment.failed"
	if reason == "provider_timeout" {
		eventName = "payment.provider_timeout"
	}
	s.emitBusinessLog(eventName, fmt.Sprintf("Payment failed: %s", reason), "error", req, paymentID, traceID, sleepMS)

	return &paymentv1.ProcessPaymentResponse{
		PaymentId:     paymentID,
		OrderId:       req.GetOrderId(),
		Status:        paymentv1.PaymentStatus_PAYMENT_STATUS_FAILED,
		FailureReason: reason,
		TraceId:       traceID,
	}, nil
}

func (s *PaymentServer) GetFailureMode(
	ctx context.Context, _ *paymentv1.GetFailureModeRequest,
) (*paymentv1.FailureModeState, error) {
	snap := s.State.Get()
	return &paymentv1.FailureModeState{
		Mode:      snap.Mode,
		LatencyMs: int32(snap.LatencyMS),
		ErrorRate: snap.ErrorRate,
	}, nil
}

func (s *PaymentServer) SetFailureMode(
	ctx context.Context, req *paymentv1.SetFailureModeRequest,
) (*paymentv1.FailureModeState, error) {
	s.State.SetMode(failure.Mode(req.GetMode()), int(req.GetLatencyMs()), req.GetErrorRate())
	s.emitAdminLog(req.GetMode())
	snap := s.State.Get()
	return &paymentv1.FailureModeState{
		Mode:      snap.Mode,
		LatencyMs: int32(snap.LatencyMS),
		ErrorRate: snap.ErrorRate,
	}, nil
}

func (s *PaymentServer) HealthCheck(
	ctx context.Context, _ *paymentv1.HealthCheckRequest,
) (*paymentv1.HealthCheckResponse, error) {
	return &paymentv1.HealthCheckResponse{Status: "healthy", Service: s.ServiceName}, nil
}

func (s *PaymentServer) publishCounter(metricName string, value float64) {
	labels, _ := json.Marshal(map[string]string{"service": s.ServiceName})
	s.Publisher.PublishMetric(telemetry.NewMetricEvent(
		s.ServiceName, metricName, "counter", value, string(labels),
	))
}

func (s *PaymentServer) emitBusinessLog(
	eventName, message, level string,
	req *paymentv1.ProcessPaymentRequest,
	paymentID, traceID string,
	latencyMS float64,
) {
	event := telemetry.NewLogEvent(s.ServiceName)
	event.Level = level
	event.EventName = eventName
	event.Message = message
	event.TraceID = traceID
	event.OrderID = req.GetOrderId()
	event.UserID = req.GetUserId()
	event.PaymentID = paymentID
	event.LatencyMS = latencyMS
	s.Publisher.PublishLog(event)
}

func (s *PaymentServer) emitAdminLog(mode string) {
	event := telemetry.NewLogEvent(s.ServiceName)
	event.EventName = "payment.failure_mode_changed"
	event.Message = fmt.Sprintf("Failure mode set to %s", mode)
	s.Publisher.PublishLog(event)
}
