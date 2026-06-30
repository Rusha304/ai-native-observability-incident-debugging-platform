# Payment Provider Timeout

## Symptoms
- Orders fail with `payment_timeout` or `provider_timeout` failure reasons
- Elevated p95 latency on payment-service endpoints
- `payment.provider_timeout` events in structured logs
- order-service error rate increases downstream

## Likely Causes
- Payment provider experiencing degraded performance
- Network latency between payment-service and external provider
- Timeout threshold too aggressive for current provider latency
- Retry storms amplifying load on payment provider

## Investigation Steps
1. Check payment-service p95 latency in Grafana or ClickHouse:
   ```sql
   SELECT quantile(0.95)(latency_ms) FROM request_events
   WHERE service_name = 'payment-service'
     AND timestamp >= now() - INTERVAL 15 MINUTE;
   ```
2. Search for timeout logs:
   ```sql
   SELECT * FROM logs
   WHERE service_name = 'payment-service'
     AND event_name = 'payment.provider_timeout'
   ORDER BY timestamp DESC LIMIT 20;
   ```
3. Compare order failure timeline with payment latency spike
4. Check if failure mode was accidentally enabled via admin endpoint

## Useful Queries
```sql
SELECT timestamp, latency_ms, trace_id, order_id
FROM logs
WHERE service_name = 'payment-service'
  AND event_name IN ('payment.failed', 'payment.provider_timeout')
ORDER BY timestamp DESC LIMIT 50;
```

## Mitigation Steps
- Increase payment timeout temporarily if provider is slow but recovering
- Enable circuit breaker to stop retry storms
- Route traffic to backup payment provider if available
- Reset failure mode: `make reset-failure`

## Prevention Ideas
- Set adaptive timeouts based on historical p95
- Add circuit breaker with half-open recovery
- Monitor payment provider SLA dashboards
- Alert on p95 latency before timeouts cascade to orders
