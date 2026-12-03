# AgriFlow

AgriFlow is a cloud engineering portfolio project for agricultural delivery settlement and payment reconciliation. It records produce deliveries, calculates settlement obligations, simulates B2C payment outcomes, processes callbacks and asynchronous events, maintains a balanced operational journal, and reconciles payment records.

The project is being built in three levels:

1. **Local MVP:** FastAPI, PostgreSQL, a simulated payment provider, a callback inbox, a transactional outbox, a local worker, settlement journaling, reconciliation, tests, and Docker.
2. **AWS deployment:** Terraform, VPC networking, ECR, ECS Fargate, ALB, RDS PostgreSQL, SQS/DLQ, IAM, Secrets Manager, S3 where justified, and CloudWatch.
3. **Advanced evidence:** GitHub Actions with AWS OIDC, failure injection, recovery evidence, performance and cost evaluation, security review, and portfolio documentation.

## Current status

The repository has completed the local MVP and the cloud/advanced implementation batches through **Batch 17**. The local behavior is tested; AWS Terraform, GitHub OIDC, and live deployment remain reviewable but unvalidated until an authorized account, region, budget, and teardown plan are provided.

## Engineering principles

- Build and validate locally before deploying to AWS.
- Preserve financial history; do not silently overwrite or delete financial records.
- Treat external callbacks as untrusted input.
- Guarantee idempotent financial effects, not exactly-once event delivery.
- Do not automatically retry an uncertain B2C payout.
- Separate deployment identities from runtime identities.
- Keep the project runnable locally after cloud resources are destroyed.
- Distinguish implemented, tested, simulated, and future-work features.

## Repository layout

```text
app/                 Application package
  api/               HTTP routes
  core/              Settings and cross-cutting concerns
  models/            Database models
  schemas/           API schemas
  services/          Business services
  repositories/      Persistence access
  integrations/      Payment and external-system adapters
  workers/           Asynchronous worker code
tests/               Unit, integration, and failure tests
migrations/          Database migrations
database/            Database support files
infra/               Terraform environments and modules
docker/              Container support files
monitoring/          Dashboards and monitoring definitions
docs/                Architecture and operational documentation
.github/workflows/   CI/CD workflows
```

## Development prerequisites

The target local toolchain is Python 3.12+, Git, Docker, Docker Compose, and PostgreSQL through Docker Compose. Terraform and the AWS CLI are needed only for Level 2. See [`docs/environment.md`](docs/environment.md) for the inspected environments and current limitations.

## Local development commands

After the development dependencies are installed, the local workflow is:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev]'
pytest
ruff check .
python scripts/benchmark_health.py --requests 200
```

The containerized local stack is defined in [`docker-compose.yml`](docker-compose.yml). See [`docs/containers.md`](docs/containers.md) for Docker startup, logs, health checks, and teardown instructions.

Do not copy real payment credentials into this repository. Use `.env.example` as the configuration reference and keep real values in an untracked `.env` file or a managed secret store.

See [`docs/final-evaluation.md`](docs/final-evaluation.md) for implemented-versus-simulated scope, performance methodology, cost posture, security review, and reviewer checklist. See [`docs/operations-runbook.md`](docs/operations-runbook.md) for failure recovery and DLQ replay.

## Scope exclusions

AgriFlow does not include a dedicated frontend, machine learning, Kubernetes, unnecessary microservices, multiple cloud providers, or real financial transactions. Daraja integration is a later sandbox adapter; the local MVP uses a simulated provider.
