<!-- Batch 17 — final engineering evaluation -->
# Final Engineering Evaluation

## What is implemented

The local system implements agricultural entities, versioned pricing and historical delivery values, payment instructions with idempotency and state transitions, a deterministic simulated B2C provider, callback inbox deduplication and unmatched-event recording, a transactional outbox, local worker retries and duplicate suppression, balanced settlement journal entries, explainable reconciliation exceptions, Docker packaging, and 19 automated tests.

The cloud design includes reusable Terraform networking, ECR, private RDS, ECS Fargate API and worker services, an ALB, encrypted SQS and DLQ, private encrypted S3 archival, Secrets Manager task-definition injection, least-privilege runtime/execution policies, CloudWatch logs/alarms/dashboard, and optional GitHub OIDC deployment.

## What is simulated or not yet live-validated

The payment provider is intentionally simulated. No real financial transaction is performed. AWS resources have not been provisioned from this sandbox because Terraform, Docker, AWS credentials, and a confirmed account/region/budget were not available. Terraform source has been statically reviewed but has not passed a live `terraform validate` or `plan` here. GitHub Actions is committed but has not run in a remote repository. The ALB development listener is HTTP; HTTPS/ACM is future hardening.

## Local performance method

Run:

```bash
. .venv/bin/activate
python scripts/benchmark_health.py --requests 200
```

The script reports min, median, p95, and maximum in-process `/healthz` latency. This is a smoke benchmark, not a capacity claim. A meaningful capacity test should run against PostgreSQL and the containerized stack with representative delivery, payment, callback, outbox, and worker workloads, then record concurrency, throughput, queue age, error rate, and resource utilization.

## Cost posture

The development design minimizes cost by using one small RDS instance, single-count ECS services, short CloudWatch retention, optional NAT disabled by default, and explicit teardown guidance. RDS, ALB, ECS/Fargate, NAT, CloudWatch, S3, and data transfer can all incur charges. Before a real apply, set a budget alert, use a non-production account or isolated environment, confirm region pricing, and destroy the stack after evidence collection. No cost estimate in this document should be treated as a live quote.

## Security review

Secrets are excluded from Git and injected from Secrets Manager. RDS is private and encrypted. S3 public access is blocked and lifecycle-managed. SQS uses managed encryption and a DLQ. Runtime and deployment identities are separated; GitHub Actions is branch-restricted through OIDC, and ECS task runtime permissions are limited to queue and archive operations. Remaining risks are the HTTP development listener, the documented OIDC thumbprint verification step, absent notification targets for alarms, and the need to validate Terraform with the selected provider release.

## Reviewer checklist

1. Run `pytest` and `ruff check .`.
2. Run `python scripts/benchmark_health.py --requests 200`.
3. Read [`docs/operations-runbook.md`](operations-runbook.md) and inspect failure tests.
4. Review [`docs/architecture.mmd`](architecture.mmd) and the generated architecture image.
5. Inspect Terraform without applying it; distinguish static review from live cloud evidence.
6. If deploying, use a short-lived role, a confirmed budget and teardown plan, and populate the database secret before ECS startup.
