// Package telemetry publishes structured events to Redpanda using the same
// topics and JSON shapes as the Python services, so the telemetry-ingestor
// consumes them without changes.
package telemetry

import (
	"context"
	"encoding/json"
	"log"

	"github.com/twmb/franz-go/pkg/kgo"
)

const (
	TopicLogs     = "telemetry.logs"
	TopicRequests = "telemetry.requests"
	TopicSpans    = "telemetry.spans"
	TopicMetrics  = "telemetry.metrics"
)

// Publisher wraps a franz-go client. Produces are asynchronous so the
// payment hot path never waits on the broker — this is one of the main
// latency wins over the Python implementation, which awaited every publish
// inline in the request path.
type Publisher struct {
	client  *kgo.Client
	enabled bool
}

func NewPublisher(brokers string, enabled bool) (*Publisher, error) {
	if !enabled {
		return &Publisher{enabled: false}, nil
	}
	client, err := kgo.NewClient(
		kgo.SeedBrokers(brokers),
		kgo.ProducerLinger(0),
		kgo.AllowAutoTopicCreation(),
	)
	if err != nil {
		return nil, err
	}
	return &Publisher{client: client, enabled: true}, nil
}

func (p *Publisher) publish(topic string, payload any) {
	if !p.enabled || p.client == nil {
		return
	}
	data, err := json.Marshal(payload)
	if err != nil {
		log.Printf("telemetry: marshal failed for %s: %v", topic, err)
		return
	}
	record := &kgo.Record{Topic: topic, Value: data}
	p.client.Produce(context.Background(), record, func(_ *kgo.Record, err error) {
		if err != nil {
			log.Printf("telemetry: publish to %s failed: %v", topic, err)
		}
	})
}

func (p *Publisher) PublishLog(event LogEvent)         { p.publish(TopicLogs, event) }
func (p *Publisher) PublishRequest(event RequestEvent) { p.publish(TopicRequests, event) }
func (p *Publisher) PublishSpan(event SpanEvent)       { p.publish(TopicSpans, event) }
func (p *Publisher) PublishMetric(event MetricEvent)   { p.publish(TopicMetrics, event) }

// Close flushes buffered records and releases the client.
func (p *Publisher) Close(ctx context.Context) {
	if p.client != nil {
		_ = p.client.Flush(ctx)
		p.client.Close()
	}
}
