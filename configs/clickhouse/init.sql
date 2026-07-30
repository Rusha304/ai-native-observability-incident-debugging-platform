CREATE DATABASE IF NOT EXISTS observability;

CREATE TABLE IF NOT EXISTS observability.logs
(
    id String,
    timestamp DateTime64(3),
    service_name LowCardinality(String),
    level LowCardinality(String),
    event_name LowCardinality(String),
    message String,
    trace_id String,
    span_id String,
    request_id String,
    route String,
    method String,
    status_code UInt16,
    latency_ms Float64,
    order_id String,
    payment_id String,
    user_id String,
    attributes_json String
)
ENGINE = MergeTree
PARTITION BY toYYYYMMDD(timestamp)
ORDER BY (timestamp, service_name, level, trace_id);

CREATE TABLE IF NOT EXISTS observability.request_events
(
    id String,
    timestamp DateTime64(3),
    service_name LowCardinality(String),
    route String,
    method String,
    status_code UInt16,
    latency_ms Float64,
    trace_id String,
    span_id String,
    request_id String,
    success UInt8,
    error_type String,
    attributes_json String
)
ENGINE = MergeTree
PARTITION BY toYYYYMMDD(timestamp)
ORDER BY (timestamp, service_name, route, status_code);

CREATE TABLE IF NOT EXISTS observability.span_events
(
    id String,
    timestamp DateTime64(3),
    trace_id String,
    span_id String,
    parent_span_id String,
    service_name LowCardinality(String),
    operation_name String,
    duration_ms Float64,
    status_code String,
    status_message String,
    attributes_json String
)
ENGINE = MergeTree
PARTITION BY toYYYYMMDD(timestamp)
ORDER BY (timestamp, trace_id, service_name);

CREATE TABLE IF NOT EXISTS observability.metric_events
(
    id String,
    timestamp DateTime64(3),
    service_name LowCardinality(String),
    metric_name LowCardinality(String),
    metric_type LowCardinality(String),
    value Float64,
    labels_json String,
    trace_id String,
    span_id String
)
ENGINE = MergeTree
PARTITION BY toYYYYMMDD(timestamp)
ORDER BY (timestamp, service_name, metric_name);

CREATE TABLE IF NOT EXISTS observability.anomalies
(
    event_id String,
    timestamp DateTime64(3),
    service_name LowCardinality(String),
    anomaly_type LowCardinality(String),
    severity LowCardinality(String),
    current_value Float64,
    baseline_value Float64,
    description String,
    evidence_query String,
    evidence_json String,
    created_at DateTime64(3)
)
ENGINE = MergeTree
PARTITION BY toYYYYMMDD(timestamp)
ORDER BY (timestamp, service_name, anomaly_type);

CREATE TABLE IF NOT EXISTS observability.assistant_questions
(
    id String,
    timestamp DateTime64(3),
    question String,
    answer_json String
)
ENGINE = MergeTree
PARTITION BY toYYYYMMDD(timestamp)
ORDER BY (timestamp, id);
