
# AgriFlow

AgriFlow is a cloud engineering portfolio project for agricultural delivery settlement and payment reconciliation.

It models a cooperative-to-farmer workflow:

1. A farmer delivers produce to a collection centre.
2. The system calculates the settlement value using a versioned pricing rule.
3. A payment instruction is created for the farmer.
4. A simulated payment provider returns a submission outcome.
5. Provider callbacks update the payment lifecycle.
6. A transactional outbox publishes payment events.
7. A worker processes events idempotently.
8. Settlement journals record financial obligations and confirmed payments.
9. Reconciliation identifies inconsistencies and missing records.

The application is designed to run locally before cloud deployment.

## Project scope

AgriFlow demonstrates:

- Python and FastAPI backend development
- PostgreSQL relational data modelling
- SQLAlchemy and Alembic migrations
- Payment state transitions and idempotency
- Callback inbox and transactional outbox patterns
- Local queue and AWS SQS integration
- Worker retries and event processing history
- Balanced operational settlement journals
- Financial reconciliation
- Docker and Docker Compose
- Terraform-based AWS infrastructure
- GitHub Actions and AWS OIDC deployment

The payment provider is simulated. No real money is transferred.

## Architecture

The local system uses FastAPI, PostgreSQL, a simulated provider and a local worker.

The cloud design uses:

- Amazon RDS PostgreSQL
- Amazon ECS Fargate
- Amazon ECR
- Application Load Balancer
- Amazon SQS and DLQ
- AWS Secrets Manager
- Amazon CloudWatch
- Terraform
- GitHub Actions with OIDC

S3 is provisioned as an archive foundation, but application-level event archival is not yet implemented.

## Engineering principles

- Build and validate locally before deploying.
- Preserve financial history.
- Never silently overwrite posted journal entries.
- Use reversal entries for accounting corrections.
- Treat provider callbacks as untrusted input.
- Guarantee idempotent financial effects, not exactly-once event delivery.
- Do not automatically retry uncertain payouts.
- Keep deployment and runtime identities separate.
- Keep AWS resources optional so the local application remains usable after cloud teardown.
- Distinguish implemented, tested, simulated and planned capabilities.

## Repository layout

```text
app/
  api/
    routes/
  core/
  db/
  integrations/
  models/
  schemas/
  services/
  workers/

tests/
  unit/
  integration/
  failure/

migrations/
  versions/

infra/
  environments/
    dev/
  modules/
    ecr/
    network/

scripts/
docs/
monitoring/
docker/
.github/
  workflows/
```

## Local environment

The project uses:

- Python 3.12+
- PostgreSQL
- FastAPI
- SQLAlchemy
- Alembic
- Docker
- Docker Compose

See [Environment](docs/environment.md).

## Local verification

Activate the existing virtual environment:

```bash
cd ~/Documents/AgriFlow
source .venv/bin/activate
```

Run:

```bash
pytest -q
ruff check .
python -m compileall -q app tests migrations
```

Check the migration history:

```bash
alembic heads
alembic history
```

The expanded tests must pass before the project is treated as ready for AWS.

## Local containers

The local stack is defined in `docker-compose.yml`.

It includes PostgreSQL, a one-time migration service, the API and the worker.

See [Containers](docs/containers.md).

## AWS deployment

Terraform is maintained under `infra/environments/dev`.

The development design uses ECS tasks in public subnets to avoid NAT Gateway charges, while RDS remains private. The ALB has no allowed client CIDRs by default.

A trusted CIDR must be configured before the ALB is accessible.

AWS deployment remains subject to:

- AWS Educate account permissions
- Available services in the selected region
- IAM restrictions
- Budget and credits
- Resource teardown planning
- Terraform validation and reviewed plans

See [Terraform](docs/terraform.md) and [AWS Application Deployment](docs/aws-application-deployment.md).

## Security and limitations

The simulated provider is not a production payment integration.

Provider-specific callback authentication, production API authentication, a complete S3 archival writer and production network hardening remain separate requirements.

Do not commit `.env`, database credentials, AWS credentials, private keys or payment-provider secrets.

## Scope exclusions

AgriFlow does not include:

- Machine learning
- Kubernetes
- A dedicated frontend
- Unnecessary microservices
- Multiple cloud providers
- Real financial transactions
- Production Safaricom payment processing
