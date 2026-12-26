# HTTP 5xx Incident Runbook

## SLA Policy
- Monthly SLA allows up to 0.10% total 5xx errors (counting only HTTP 503 and HTTP 504).
- If 24-hour 5xx error rate exceeds 0.10%, page the on-call engineer immediately.

## HTTP 503 (Service Unavailable)
- First step: check the database connection pool saturation and active pod restarts.
- Verify `/healthz` returns HTTP 200 before changing load balancer weights.
- If a deploy happened in the last 30 minutes, roll back immediately before deeper debugging.
- Confirm circuit breakers are not stuck open on upstream auth services.

## HTTP 504 (Gateway Timeout)
- First step: inspect upstream P99 latency and slow query logs over the last 15 minutes.
- Check gateway read timeout settings (default: 30s) against recent downstream changes.
- Do not retry non-idempotent POST requests automatically during a 504 spike.

## Escalation
- Post triage findings and verified error-rate numbers to `#incident-triage`.