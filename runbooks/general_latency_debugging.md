# General Latency Debugging

## Symptoms
- Elevated p95/p99 latency across one or more services
- Slow checkout experience
- Timeout errors without clear single root cause
- Latency anomalies in anomaly detector

## Likely Causes
- Downstream dependency slow (payment, notification)
- Resource contention on local Mac (Docker + Python services)
- Failure injection enabled (demo)
- Cascading retries

## Investigation Steps
1. Compare p95 by service in Grafana
2. Find slowest spans:
   ```sql
   SELECT service_name, operation_name, duration_ms, trace_id
   FROM span_events
   WHERE timestamp >= now() - INTERVAL 15 MINUTE
   ORDER BY duration_ms DESC LIMIT 20;
   ```
3. Trace specific slow requests by trace_id
4. Check payment failure mode: `curl http://localhost:8002/admin/failure-mode`

## Useful Queries
```sql
SELECT service_name, quantile(0.95)(latency_ms) AS p95
FROM request_events
WHERE timestamp >= now() - INTERVAL 15 MINUTE
GROUP BY service_name;
```

## Mitigation Steps
- Identify bottleneck service from span analysis
- Reset demo failure injection
- Reduce traffic concurrency during investigation

## Prevention Ideas
- Distributed tracing on all service calls
- SLO dashboards per dependency
- Load test before releases
