# AgriFlow

### Cloud-native agricultural settlement, payment processing and reconciliation platform

AgriFlow is a cloud engineering portfolio project that models the operational and financial workflow between agricultural cooperatives, collection centres and farmers.

The platform records produce deliveries, calculates farmer settlements using versioned pricing rules, processes simulated payment instructions, handles asynchronous payment events and maintains auditable financial records.

The project demonstrates how a Python backend can be developed locally and deployed using infrastructure-as-code across two separate cloud environments: **Amazon Web Services (AWS)** and **Microsoft Azure**.

> **Financial disclaimer:** Payment processing is simulated. The project does not initiate real financial transactions or transfer money.

---

## 1. Business problem

Agricultural cooperatives need reliable ways to record produce deliveries, calculate settlement obligations and reconcile payments to farmers.

A system that only records deliveries is insufficient. It must also account for payment lifecycle events, duplicate callbacks, asynchronous processing failures and financial inconsistencies.

AgriFlow addresses this through a backend workflow that connects agricultural operations with financial settlement controls.

### Core workflow

1. A farmer delivers produce to a collection centre.
2. The application records the delivery against the relevant farmer and cooperative.
3. A versioned pricing rule determines the settlement value.
4. A payment instruction is created.
5. A simulated payment provider returns a submission outcome.
6. Provider callbacks update the payment lifecycle.
7. A transactional outbox publishes events for asynchronous processing.
8. A worker processes events with retry and idempotency controls.
9. Settlement journals record financial obligations and confirmed payments.
10. Reconciliation identifies inconsistencies and missing financial records.

The application separates operational records, payment state transitions and accounting records so that financial activity can be inspected and reconciled.

---

## 2. Architecture overview

AgriFlow uses a shared application architecture with separate cloud infrastructure implementations.

The local environment supports development and testing. AWS and Azure provide alternative deployment environments rather than a requirement to run both clouds simultaneously.

### High-level application architecture

```text
[API Client] ---> [FastAPI Application]
                        |
                        +---> [(PostgreSQL)]
                        +---> [Delivery and Pricing Services]
                        +---> [Payment Services]
                                    |
                                    +---> [Simulated Payment Provider] ---> [Callback Processing] ---> [(PostgreSQL)]
                                    +---> [Transactional Outbox] ---> [Queue Backend]
                                                                            |
                                                                            v
                                                                   [Background Worker] ---> [(PostgreSQL)]

[(PostgreSQL)] ---> [Settlement Journal]
[(PostgreSQL)] ---> [Reconciliation]
```

### Cloud architecture

+-------------------------------------------------------------------+
| Source and delivery                                               |
| [GitHub Repository] ---> [GitHub Actions] ---> [Terraform]        |
+-------------------------------------------------------------------+
        |                                                |
        v                                                v
+-------------------------------+   +-------------------------------+
| AWS Environment               |   | Azure Environment             |
| [Application Load Balancer]   |   | [Azure Container Registry]    |
| [ECS Fargate API and Worker]  |   | [Azure Container Apps]        |
| [ECR]                         |   | [(Azure Database for           |
| [(RDS PostgreSQL)]            |   |  PostgreSQL)]                 |
| [SQS and Dead-Letter Queue]   |   | [Azure Service Bus]           |
| [AWS Secrets Manager]         |   | [Azure Key Vault]             |
| [CloudWatch]                  |   | [Managed Identity]            |
|                               |   | [Azure Monitor and Log        |
|                               |   |  Analytics]                   |
+-------------------------------+   +-------------------------------+

[GitHub Actions] ---> [ECR] and [ACR]
[Terraform]      ---> AWS Environment and Azure Environment

AWS flows:
[ALB] ---> [ECS] <--- [ECR]
[ECS] ---> [RDS], [SQS], [CloudWatch]
[AWS Secrets Manager] ---> [ECS]

Azure flows:
[ACR] ---> [ACA]
[ACA] ---> [PostgreSQL], [Service Bus], [Log Analytics]
[Managed Identity] ---> [ACR], [Service Bus], [Key Vault]

The diagram represents the intended service relationships. Individual resources and deployment capabilities are documented separately for each cloud.

---

## 3. Technology stack

| Area | Technologies |
|---|---|
| Language | Python |
| API framework | FastAPI |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Database migrations | Alembic |
| Data validation | Pydantic |
| Dependency management | uv |
| Application containers | Docker |
| Local orchestration | Docker Compose |
| AWS infrastructure | Terraform, ECS Fargate, RDS, ECR, ALB |
| AWS messaging | SQS and Dead-Letter Queue |
| AWS security | IAM, Secrets Manager, OIDC |
| AWS monitoring | CloudWatch |
| Azure compute | Azure Container Apps |
| Azure database | Azure Database for PostgreSQL Flexible Server |
| Azure registry | Azure Container Registry |
| Azure messaging | Azure Service Bus |
| Azure security | Managed Identity, Entra ID, Key Vault |
| Azure monitoring | Azure Monitor, Log Analytics |
| CI/CD | GitHub Actions |
| Infrastructure as code | Terraform |
| Testing | pytest |
| Code quality | Ruff |

The project deliberately uses a Python backend and managed cloud services. It does not require a separate frontend, Kubernetes cluster or a collection of independently deployed microservices.

---

## 4. Application design

### API and domain services

FastAPI exposes the application's HTTP interface. Domain logic is separated into services for agricultural operations, payments, callbacks, settlement and reconciliation.

This separation keeps business rules independent of the infrastructure used to deploy the application.

### Database and migrations

PostgreSQL stores the application's operational and financial records.

SQLAlchemy provides database interaction, while Alembic manages schema evolution through versioned migrations.

### Payment lifecycle

Payment processing models submission outcomes and subsequent provider callbacks.

The simulated provider makes it possible to exercise payment state transitions without connecting to a real payment gateway.

Callback processing must account for repeated or untrusted events. The application uses callback processing controls and idempotent financial effects to prevent duplicate event delivery from silently creating duplicate financial outcomes.

### Transactional outbox

The transactional outbox pattern connects database transactions to asynchronous messaging.

Instead of relying on a database update and queue publication succeeding as one distributed transaction, the application records an event in the database transaction and publishes it through a separate processing step.

This supports reliable event publication and recovery from temporary messaging failures.

### Queue abstraction

The worker is designed around a queue backend abstraction.

The supported backends are:

- Local queue for development and testing.
- Amazon SQS for AWS deployments.
- Azure Service Bus for Azure deployments.

The queue adapter handles provider-specific messaging operations while keeping the worker's business processing independent of the selected cloud queue.

### Worker processing

The worker processes queued events and records processing history.

The design accounts for retries, message completion and duplicate delivery. It does not claim exactly-once message delivery; instead, it aims to make financial effects idempotent.

### Settlement journals and reconciliation

Settlement journals preserve financial history and record balanced accounting entries.

Posted journal entries should not be silently overwritten. Corrections should use reversal entries so that the original financial history remains auditable.

Reconciliation checks for inconsistencies between payment records and settlement records.

---

## 5. Cloud implementation: AWS

The AWS environment is maintained separately under:

`infra/environments/dev/`

### AWS service mapping

| Responsibility | AWS service |
|---|---|
| API and worker compute | Amazon ECS Fargate |
| Container images | Amazon ECR |
| Relational database | Amazon RDS PostgreSQL |
| HTTP entry point | Application Load Balancer |
| Asynchronous messaging | Amazon SQS |
| Failed-message handling | SQS Dead-Letter Queue |
| Secrets | AWS Secrets Manager |
| Logs and monitoring | Amazon CloudWatch |
| Object storage foundation | Amazon S3 |
| Infrastructure | Terraform |
| Deployment identity | IAM and GitHub OIDC |

### Network design

The development environment uses a VPC with public and private subnet tiers.

RDS is placed in private database subnets.

For the cost-conscious development design, ECS tasks use public subnets with public IP assignment. Their security group restricts inbound application traffic to the load balancer security group.

This avoids the cost of a NAT Gateway in the development environment. It is a deliberate development trade-off, not a production network recommendation.

The load balancer has no allowed client CIDRs by default. A trusted CIDR must be configured before public access is enabled.

### AWS deployment documentation

- [AWS foundations and networking](docs/aws-foundations.md)
- [AWS application deployment](docs/aws-application-deployment.md)
- [Terraform provisioning](docs/terraform.md)
- [Cloud security](docs/cloud-security.md)
- [CI/CD and AWS OIDC](docs/ci-cd.md)

---

## 6. Cloud implementation: Azure

The Azure environment is maintained independently under:

`infra/environments/azure/dev/`

It deploys the same application using Azure-managed services and a separate Terraform configuration.

### Azure service mapping

| Responsibility | Azure service |
|---|---|
| API and worker compute | Azure Container Apps |
| Container images | Azure Container Registry |
| Relational database | Azure Database for PostgreSQL Flexible Server |
| Asynchronous messaging | Azure Service Bus |
| Secrets | Azure Key Vault |
| Application identity | User-assigned Managed Identity |
| Identity federation | Microsoft Entra ID federated credentials |
| Logs and monitoring | Azure Monitor and Log Analytics |
| Networking | Azure Virtual Network |
| Infrastructure | Terraform |

### Azure deployment architecture

[API Consumers] ---> [Container Apps Ingress] ---> [Container Apps API]
                                                     |        |
[Azure Container Registry] ---> [Container Apps API] |        +---> [(PostgreSQL Flexible Server)]
[Azure Container Registry] ---> [Container Apps Worker]       +---> [Transactional Outbox] ---> [Azure Service Bus]
                                                                                                       |
                                                                                                       v
                                                                                           [Container Apps Worker] ---> [(PostgreSQL Flexible Server)]

[Managed Identity] ---> [Azure Container Registry], [Azure Service Bus], [Azure Key Vault]
[Container Apps API]    ---> [Log Analytics]
[Container Apps Worker] ---> [Log Analytics]

### Networking and identity

The Azure environment uses a VNet with dedicated subnets for Container Apps and PostgreSQL.

PostgreSQL is configured for private networking rather than public database access.

Managed Identity provides an application identity for accessing supported Azure services without embedding long-lived credentials in application configuration.

GitHub federation is configured for the `azure-migration` branch so that GitHub Actions can be granted an identity-based authentication path without storing an Azure client secret.

### Deployment status and verification

The development infrastructure, container images, API application, worker application and database migration job have been provisioned.

The API's OpenAPI document and documentation endpoints returned HTTP 200 during deployment verification.

The worker resource was provisioned successfully, but its runtime processing logs still require independent verification. Resource provisioning alone is not evidence that the worker is processing messages successfully.

### Azure Terraform validation

```bash
cd ~/Documents/AgriFlow

terraform -chdir=infra/environments/azure/dev fmt -check -recursive
terraform -chdir=infra/environments/azure/dev validate
```

The Azure deployment is deliberately separate from the existing AWS environment. Azure changes should not silently replace or destroy AWS resources.

---

## 7. Local development

### Prerequisites

- Python 3.12 or a compatible version supported by the project.
- uv.
- PostgreSQL, or Docker and Docker Compose.
- Git.

### Clone the repository

```bash
git clone https://github.com/Wickliffo/AgriFlow.git
cd AgriFlow
```

### Install dependencies

```bash
uv sync
```

### Configure environment variables

Start from the example configuration:

```bash
cp .env.example .env
```

Update the local values required by the application. Do not commit `.env` or put real credentials in source control.

### Run the local environment

The repository includes a Docker Compose configuration for the local application stack.

```bash
docker compose up --build
```

Inspect the running services:

```bash
docker compose ps
```

Follow application logs:

```bash
docker compose logs -f
```

Stop the stack:

```bash
docker compose down
```

For database persistence and migration instructions, follow the environment and container documentation.

- [Development environment](docs/environment.md)
- [Container development](docs/containers.md)

---

## 8. Testing and code quality

Automated tests cover application behaviour, integrations and important financial workflows.

### Run the test suite

```bash
pytest -q
```

### Run static checks

```bash
ruff check .
```

### Compile application modules

```bash
python -m compileall -q app tests migrations
```

### Inspect migration history

```bash
alembic heads
alembic history
```

### Validate Azure Terraform

```bash
terraform -chdir=infra/environments/azure/dev fmt -check -recursive
terraform -chdir=infra/environments/azure/dev validate
```

The project should pass its automated tests, static checks and infrastructure validation before changes are committed or deployed.

---

## 9. CI/CD and infrastructure workflow

The project uses GitHub Actions for automated development workflows and cloud deployment integration.

The infrastructure is managed with Terraform rather than manually creating and maintaining individual cloud resources.

The general deployment process is:

1. Make and review application changes.
2. Run automated tests and code-quality checks.
3. Build container images.
4. Publish images to the appropriate cloud registry.
5. Review Terraform changes and the execution plan.
6. Apply infrastructure changes in the intended environment.
7. Deploy or update the application.
8. Verify API availability, database connectivity and worker operation.
9. Inspect logs and operational health.

AWS and Azure use separate infrastructure roots, credentials and cloud resource configurations.

GitHub OIDC and Azure federated identity avoid the need to store long-lived cloud deployment credentials in GitHub repository secrets where federation is supported.

See [CI/CD and AWS OIDC](docs/ci-cd.md) for the existing pipeline implementation.

---

## 10. Security and operational controls

Security and reliability are considered part of the application design rather than deployment-only concerns.

Key controls include:

- Environment-based configuration.
- Separation of application and infrastructure configuration.
- Private database networking in the cloud environments.
- Managed identities or IAM roles for cloud resource access.
- GitHub OIDC federation for supported deployment workflows.
- Secret storage through the relevant cloud secret-management service.
- Queue-based asynchronous processing.
- Dead-letter handling for failed SQS messages.
- Idempotent processing of financial effects.
- Callback validation and duplicate-event controls.
- Auditable settlement journal entries.
- Terraform plan review before applying infrastructure changes.

### Cost and state management

Cloud resources can incur charges even when application traffic is low.

The development environments use cost-conscious service choices where practical. Resource usage and account credits should be checked before deployment.

Terraform state contains infrastructure metadata and may contain sensitive values. It must be protected and must not be committed to Git.

Generated Terraform plans, local variable files, credentials and environment files must also remain outside source control.

See [Cloud security](docs/cloud-security.md), [Terraform provisioning](docs/terraform.md) and [Operations runbook](docs/operations-runbook.md).

---

## 11. Repository structure

```text
AgriFlow/
├── app/
│   ├── api/
│   │   └── routes/
│   ├── core/
│   ├── db/
│   ├── integrations/
│   ├── models/
│   ├── schemas/
│   ├── services/
│   └── workers/
├── migrations/
│   └── versions/
├── tests/
│   ├── unit/
│   ├── integration/
│   └── failure/
├── infra/
│   ├── environments/
│   │   ├── dev/
│   │   └── azure/
│   │       └── dev/
│   └── modules/
├── docs/
│   ├── architecture-decisions/
│   ├── architecture.mmd
│   └── architecture.png
├── scripts/
├── monitoring/
├── docker/
├── .github/
│   └── workflows/
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
├── uv.lock
├── alembic.ini
└── README.md
```

---

## 12. Engineering decisions and scope

AgriFlow prioritises a focused, maintainable backend over unnecessary technology complexity.

The main engineering decisions are:

- A modular Python application instead of unnecessary microservices.
- PostgreSQL as the relational system of record.
- A transactional outbox for reliable asynchronous event publication.
- A queue abstraction to support different cloud messaging services.
- Idempotent financial processing instead of assuming exactly-once delivery.
- Immutable financial history through journal and reversal-entry practices.
- Terraform for repeatable infrastructure provisioning.
- Managed cloud services instead of self-managed infrastructure where appropriate.
- Separate AWS and Azure environments to demonstrate portability without coupling their resource lifecycles.

See [ADR 0001: Focused Portfolio Scope](docs/architecture-decisions/0001-focused-portfolio-scope.md).

---

## 13. Known limitations

AgriFlow is an engineering portfolio project, not a production financial platform.

The following boundaries are important:

- The payment provider is simulated; no real money is transferred.
- Production payment-provider integration and authentication require additional work.
- Production API authentication and authorisation require further hardening.
- The S3 archive foundation does not yet include a complete application-level event archival writer.
- Cloud deployment does not automatically establish production readiness.
- Azure worker runtime processing still requires independent log and operational verification.
- Production network hardening, monitoring thresholds, recovery procedures and operational testing require further validation.
- Cloud availability, service quotas, permissions and costs depend on the target account and region.

The project distinguishes implemented application behaviour from provisioned infrastructure and capabilities that still require operational verification.

---

## 14. Documentation

| Document | Description |
|---|---|
| [Architecture decisions](docs/architecture-decisions/0001-focused-portfolio-scope.md) | Project scope and engineering decisions |
| [AWS foundations](docs/aws-foundations.md) | AWS networking and infrastructure foundations |
| [AWS deployment](docs/aws-application-deployment.md) | AWS application deployment |
| [Terraform](docs/terraform.md) | Infrastructure provisioning and state management |
| [CI/CD](docs/ci-cd.md) | GitHub Actions and AWS OIDC |
| [Cloud security](docs/cloud-security.md) | IAM, messaging, secrets and security |
| [Containers](docs/containers.md) | Local Docker development |
| [Environment](docs/environment.md) | Development environment |
| [Operations runbook](docs/operations-runbook.md) | Operational checks and recovery procedures |
| [Final evaluation](docs/final-evaluation.md) | Implementation status and engineering evaluation |
| [Infrastructure guide](infra/README.md) | Terraform environment organisation |

---

## 15. Project status

AgriFlow has an implemented application workflow, automated tests, container packaging and separate AWS and Azure infrastructure configurations.

The Azure development environment has been provisioned and the API deployment has been verified at the HTTP documentation endpoints. Worker runtime processing still requires further verification.

The AWS implementation is maintained separately and should be evaluated against the deployment and operational evidence in its documentation.

The project should be assessed on its demonstrated engineering decisions, application behaviour, infrastructure design, security boundaries and verification evidence—not simply on the number of cloud services used.

---

## License

See [LICENSE](LICENSE).
