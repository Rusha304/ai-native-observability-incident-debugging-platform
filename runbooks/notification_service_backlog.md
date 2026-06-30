# Notification Service Backlog

## Symptoms
- `notification.failed` events increasing
- Orders succeed (paid) but customers don't receive confirmations
- notification-service latency elevated
- No impact on checkout success rate

## Likely Causes
- Email/SMS provider rate limiting
- notification-service overloaded
- Invalid recipient data
- Network issues to notification provider

## Investigation Steps
1. Check notification success vs failure:
   ```sql
   SELECT event_name, count() FROM logs
   WHERE service_name = 'notification-service'
     AND timestamp >= now() - INTERVAL 15 MINUTE
   GROUP BY event_name;
   ```
2. Verify orders are still completing successfully
3. Check notification-service request latency

## Mitigation Steps
- Retry failed notifications with exponential backoff
- Queue notifications for async processing
- Switch to backup notification channel

## Prevention Ideas
- Decouple notifications from order path (async queue)
- Monitor notification delivery SLA separately from checkout SLA
