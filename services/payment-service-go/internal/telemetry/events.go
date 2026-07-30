package telemetry

import (
	"crypto/rand"
	"encoding/hex"
	"time"
)

// Event shapes mirror obs_platform/telemetry/event_models.py so the Go
// service feeds the same Redpanda topics and ClickHouse tables as the
// Python services.

type LogEvent struct {
	ID             string  `json:"id"`
	Timestamp      string  `json:"timestamp"`
	ServiceName    string  `json:"service_name"`
	Level          string  `json:"level"`
	EventName      string  `json:"event_name"`
	Message        string  `json:"message"`
	TraceID        string  `json:"trace_id"`
	SpanID         string  `json:"span_id"`
	RequestID      string  `json:"request_id"`
	Route          string  `json:"route"`
	Method         string  `json:"method"`
	StatusCode     int     `json:"status_code"`
	LatencyMS      float64 `json:"latency_ms"`
	OrderID        string  `json:"order_id"`
	PaymentID      string  `json:"payment_id"`
	UserID         string  `json:"user_id"`
	AttributesJSON string  `json:"attributes_json"`
}

type RequestEvent struct {
	ID             string  `json:"id"`
	Timestamp      string  `json:"timestamp"`
	ServiceName    string  `json:"service_name"`
	Route          string  `json:"route"`
	Method         string  `json:"method"`
	StatusCode     int     `json:"status_code"`
	LatencyMS      float64 `json:"latency_ms"`
	TraceID        string  `json:"trace_id"`
	SpanID         string  `json:"span_id"`
	RequestID      string  `json:"request_id"`
	Success        int     `json:"success"`
	ErrorType      string  `json:"error_type"`
	AttributesJSON string  `json:"attributes_json"`
}

type SpanEvent struct {
	ID             string  `json:"id"`
	Timestamp      string  `json:"timestamp"`
	TraceID        string  `json:"trace_id"`
	SpanID         string  `json:"span_id"`
	ParentSpanID   string  `json:"parent_span_id"`
	ServiceName    string  `json:"service_name"`
	OperationName  string  `json:"operation_name"`
	DurationMS     float64 `json:"duration_ms"`
	StatusCode     string  `json:"status_code"`
	StatusMessage  string  `json:"status_message"`
	AttributesJSON string  `json:"attributes_json"`
}

type MetricEvent struct {
	ID          string  `json:"id"`
	Timestamp   string  `json:"timestamp"`
	ServiceName string  `json:"service_name"`
	MetricName  string  `json:"metric_name"`
	MetricType  string  `json:"metric_type"`
	Value       float64 `json:"value"`
	LabelsJSON  string  `json:"labels_json"`
	TraceID     string  `json:"trace_id"`
	SpanID      string  `json:"span_id"`
}

// NewID mirrors obs_platform/utils/ids.py: prefix + 32 hex chars.
func NewID(prefix string) string {
	buf := make([]byte, 16)
	if _, err := rand.Read(buf); err != nil {
		return prefix + "0000000000000000"
	}
	return prefix + hex.EncodeToString(buf)
}

// Now returns an ISO-8601 UTC timestamp matching the Python events.
func Now() string {
	return time.Now().UTC().Format("2006-01-02T15:04:05.000000+00:00")
}

func NewLogEvent(service string) LogEvent {
	return LogEvent{
		ID:             NewID("log_"),
		Timestamp:      Now(),
		ServiceName:    service,
		Level:          "info",
		AttributesJSON: "{}",
	}
}

func NewRequestEvent(service string) RequestEvent {
	return RequestEvent{
		ID:             NewID("req_"),
		Timestamp:      Now(),
		ServiceName:    service,
		Success:        1,
		AttributesJSON: "{}",
	}
}

func NewSpanEvent(service string) SpanEvent {
	return SpanEvent{
		ID:             NewID("span_"),
		Timestamp:      Now(),
		ServiceName:    service,
		StatusCode:     "OK",
		AttributesJSON: "{}",
	}
}

func NewMetricEvent(service, name, metricType string, value float64, labelsJSON string) MetricEvent {
	return MetricEvent{
		ID:          NewID("met_"),
		Timestamp:   Now(),
		ServiceName: service,
		MetricName:  name,
		MetricType:  metricType,
		Value:       value,
		LabelsJSON:  labelsJSON,
	}
}
