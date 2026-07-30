package server

import (
	"context"
	"encoding/json"
	"strconv"
	"time"

	"google.golang.org/grpc"
	"google.golang.org/grpc/metadata"
	"google.golang.org/grpc/status"

	"github.com/Rusha304/ai-native-observability-incident-debugging-platform/services/payment-service-go/internal/telemetry"
)

// TelemetryUnaryInterceptor mirrors the Python ObservabilityMiddleware: every
// RPC emits a log event, a request event, and a span event to Redpanda with
// the caller's trace id so cross-service traces line up in ClickHouse.
func TelemetryUnaryInterceptor(serviceName string, pub *telemetry.Publisher) grpc.UnaryServerInterceptor {
	return func(
		ctx context.Context,
		req any,
		info *grpc.UnaryServerInfo,
		handler grpc.UnaryHandler,
	) (any, error) {
		start := time.Now()
		traceID, requestID := incomingIDs(ctx)
		spanID := telemetry.NewID("")[:16]

		resp, err := handler(ctx, req)

		latencyMS := float64(time.Since(start)) / float64(time.Millisecond)
		code := status.Code(err)
		success := 1
		errorType := ""
		level := "info"
		spanStatus := "OK"
		if err != nil {
			success = 0
			errorType = "grpc_error"
			level = "error"
			spanStatus = "ERROR"
		}

		logEvent := telemetry.NewLogEvent(serviceName)
		logEvent.Level = level
		logEvent.EventName = "grpc.request"
		logEvent.Message = info.FullMethod + " " + code.String()
		logEvent.TraceID = traceID
		logEvent.SpanID = spanID
		logEvent.RequestID = requestID
		logEvent.Route = info.FullMethod
		logEvent.Method = "GRPC"
		logEvent.LatencyMS = latencyMS
		pub.PublishLog(logEvent)

		reqEvent := telemetry.NewRequestEvent(serviceName)
		reqEvent.Route = info.FullMethod
		reqEvent.Method = "GRPC"
		reqEvent.LatencyMS = latencyMS
		reqEvent.TraceID = traceID
		reqEvent.SpanID = spanID
		reqEvent.RequestID = requestID
		reqEvent.Success = success
		reqEvent.ErrorType = errorType
		if err == nil {
			reqEvent.StatusCode = 200
		} else {
			reqEvent.StatusCode = 500
		}
		pub.PublishRequest(reqEvent)

		spanEvent := telemetry.NewSpanEvent(serviceName)
		spanEvent.TraceID = traceID
		spanEvent.SpanID = spanID
		spanEvent.OperationName = "GRPC " + info.FullMethod
		spanEvent.DurationMS = latencyMS
		spanEvent.StatusCode = spanStatus
		pub.PublishSpan(spanEvent)

		statusCode := 200
		if err != nil {
			statusCode = 500
		}
		labels, _ := json.Marshal(map[string]string{
			"method": "GRPC",
			"route":  info.FullMethod,
			"status": strconv.Itoa(statusCode),
		})
		pub.PublishMetric(telemetry.NewMetricEvent(
			serviceName, "http_requests_total", "counter", 1.0, string(labels),
		))
		pub.PublishMetric(telemetry.NewMetricEvent(
			serviceName,
			"http_request_duration_seconds",
			"histogram",
			latencyMS/1000.0,
			string(labels),
		))

		return resp, err
	}
}

func incomingIDs(ctx context.Context) (traceID, requestID string) {
	md, ok := metadata.FromIncomingContext(ctx)
	if ok {
		if vals := md.Get("x-trace-id"); len(vals) > 0 {
			traceID = vals[0]
		}
		if vals := md.Get("x-request-id"); len(vals) > 0 {
			requestID = vals[0]
		}
	}
	if traceID == "" {
		traceID = telemetry.NewID("")
	}
	if requestID == "" {
		requestID = telemetry.NewID("req_")
	}
	return traceID, requestID
}
