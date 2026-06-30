# ClickHouse Ingestion Delay

## Symptoms
- Grafana/assistant show stale data
- Recent logs not appearing in ClickHouse queries
- Ingestor logs show write errors or retries
- `missing_telemetry` anomalies detected

## Likely Causes
- ClickHouse container OOM or slow merges
- Network issues between ingestor and ClickHouse
- Schema mismatch on insert
- ClickHouse disk full

## Investigation Steps
1. Check ClickHouse health: `curl http://localhost:8123/ping`
2. Query latest timestamps:
   ```sql
   SELECT max(timestamp) FROM logs;
   SELECT max(timestamp) FROM request_events;
   ```
3. Review ingestor error logs
4. Check Docker container memory usage

## Mitigation Steps
- Restart ClickHouse container
- Reduce batch size to lower memory pressure
- Run `OPTIMIZE TABLE` during low traffic (demo only)

## Prevention Ideas
- Set ClickHouse memory limits appropriate for Mac RAM
- Monitor insert error rate
- Use lite mode on 8GB Macs
