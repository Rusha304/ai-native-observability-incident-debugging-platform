# High Order Failure Rate

## Symptoms
- Spike in `order_failure_total` Prometheus metric
- Many orders returning `status: failed`
- `order.payment_failed` events in logs
- Customers reporting checkout failures

## Likely Causes
- payment-service degradation or timeouts
- payment-service error injection (demo mode)
- Downstream dependency unreachable
- order-service internal errors

## Investigation Steps
1. Check order-service error rate:
   ```sql
   SELECT countIf(success=0)/count() AS error_rate
   FROM request_events
   WHERE service_name = 'order-service'
     AND timestamp >= now() - INTERVAL 15 MINUTE;
   ```
2. Correlate with payment-service health
3. Review recent anomalies in ClickHouse `anomalies` table
4. Check trace IDs for failed orders to find slow spans

## Useful Queries
```sql
SELECT event_name, count() AS cnt
FROM logs
WHERE service_name = 'order-service'
  AND level IN ('error', 'warning')
  AND timestamp >= now() - INTERVAL 15 MINUTE
GROUP BY event_name;
```

## Mitigation Steps
- Fix root cause in payment-service first
- Enable graceful degradation messaging for customers
- Scale order-service if CPU-bound (unlikely in demo)

## Prevention Ideas
- End-to-end SLO monitoring on checkout success rate
- Synthetic canary orders every minute
- Automated rollback on elevated failure rate
