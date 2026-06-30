# Redpanda Consumer Lag

## Symptoms
- Telemetry ingestor falling behind
- ClickHouse data stale (recent events missing)
- Growing consumer lag in Redpanda Console
- Anomaly detector reporting missing telemetry

## Likely Causes
- telemetry-ingestor not running
- ClickHouse write bottleneck
- Kafka broker resource constraints
- High traffic burst overwhelming ingestor batch size

## Investigation Steps
1. Verify telemetry-ingestor process is running
2. Check Redpanda Console for consumer group lag
3. Monitor ingestor flush logs for errors
4. Check ClickHouse insert latency

## Useful Queries
```sql
SELECT max(timestamp) AS latest_event FROM request_events;
SELECT count() FROM request_events
WHERE timestamp >= now() - INTERVAL 5 MINUTE;
```

## Mitigation Steps
- Restart telemetry-ingestor
- Increase `TELEMETRY_BATCH_SIZE` or reduce flush interval
- Scale ingestor workers (add partitions)
- Increase Redpanda memory in docker-compose

## Prevention Ideas
- Alert on consumer lag threshold
- Monitor latest event timestamp vs wall clock
- Auto-restart ingestor on health check failure
