# AgriFlow

### Cloud-native agricultural settlement, payment processing, and reconciliation platform

AgriFlow is a cloud engineering portfolio project that models the operational and financial workflow between agricultural cooperatives, collection centres, and farmers.

The platform records produce deliveries, calculates farmer settlements using versioned pricing rules, processes simulated payment instructions, handles asynchronous payment events, and maintains auditable financial records.

The project demonstrates how a Python backend can be developed locally and deployed through infrastructure as code across two separate cloud environments:

- Amazon Web Services (AWS)
- Microsoft Azure

> **Financial disclaimer:** Payment processing is simulated. The project does not initiate real financial transactions or transfer money.

---

## 1. Business problem

Agricultural cooperatives need reliable ways to record produce deliveries, calculate settlement obligations, and reconcile payments to farmers.

A system that only records deliveries is insufficient. It must also account for payment lifecycle events, duplicate callbacks, asynchronous processing failures, and financial inconsistencies.

AgriFlow connects agricultural operations with financial settlement controls through a backend workflow.

### Core workflow

1. A farmer delivers produce to a collection centre.
2. The application records the delivery against the farmer and cooperative.
3. A versioned pricing rule determines the settlement value.
4. A payment instruction is created.
5. A simulated payment provider returns a submission outcome.
6. Provider callbacks update the payment lifecycle.
7. A transactional outbox records events for asynchronous processing.
8. A worker publishes and processes queued events.
9. Settlement journals record financial obligations and confirmed payments.
10. Reconciliation identifies inconsistencies and missing financial records.

The application separates operational records, payment state transitions, and accounting records so that financial activity can be inspected and reconciled.

---

## 2. Architecture

AgriFlow uses one shared application design with separate cloud infrastructure implementations.

The local environment supports development and testing. AWS and Azure provide alternative deployment environments. Both cloud environments do not need to run at the same time.

### Architecture rendering policy

The architecture documentation intentionally uses only:

- Standard Markdown tables
- Numbered lists
- Plain text flow descriptions
- Fenced code blocks

It does not require Mermaid, Graphviz, PlantUML, an image renderer, or a diagram plugin.

### Application architecture

The application is organised into five logical layers.

| Layer | Main responsibility | Representative components |
|---|---|---|
| Client | Sends requests and receives responses | API client, OpenAPI client, test client |
| API | Exposes HTTP endpoints and validates input | FastAPI routes, Pydantic schemas |
| Domain services | Applies business rules | Delivery, pricing, payment, settlement, reconciliation services |
| Persistence | Stores operational and financial state | PostgreSQL, SQLAlchemy, Alembic |
| Asynchronous processing | Publishes and processes background events | Transactional outbox, queue adapter, worker |

### Application request flow

The normal delivery-to-settlement flow is:

```text
API client
  -> FastAPI endpoint
  -> Input validation
  -> Domain service
  -> PostgreSQL transaction
  -> Delivery and settlement records
  -> HTTP response
```

The payment event flow is:

```text
Payment service
  -> Simulated payment provider
  -> Provider callback endpoint
  -> Callback validation
  -> Payment state update
  -> Idempotent financial effect
  -> Transactional outbox event
  -> Queue adapter
  -> Background worker
  -> Settlement journal and processing history
```

### Application component responsibilities

| Component | Responsibility | Primary dependency |
|---|---|---|
| FastAPI API | Receives HTTP requests and returns responses | Domain services |
| Delivery service | Records produce deliveries | PostgreSQL |
| Pricing service | Applies versioned pricing rules | PostgreSQL |
| Payment service | Creates and updates payment instructions | PostgreSQL, simulated provider |
| Callback processor | Validates and handles provider callbacks | PostgreSQL |
| Outbox publisher | Publishes committed database events | Queue adapter |
| Background worker | Processes asynchronous events | Queue adapter, PostgreSQL |
| Settlement journal | Records financial obligations and payments | PostgreSQL |
| Reconciliation service | Finds inconsistencies between records | PostgreSQL |

### Cloud architecture

The same application can be deployed to either AWS or Azure.

| Deployment concern | AWS implementation | Azure implementation |
|---|---|---|
| Application compute | Amazon ECS Fargate | Azure Container Apps |
| Container registry | Amazon ECR | Azure Container Registry |
| Relational database | Amazon RDS for PostgreSQL | Azure Database for PostgreSQL Flexible Server |
| Message queue | Amazon SQS | Azure Service Bus |
| Failed-message handling | SQS Dead-Letter Queue | Service Bus dead-letter support |
| Secret storage | AWS Secrets Manager | Azure Key Vault |
| Application identity | IAM task roles | Managed Identity |
| Deployment federation | GitHub OIDC with AWS IAM | GitHub federated credentials with Microsoft Entra ID |
| Logging and monitoring | Amazon CloudWatch | Azure Monitor and Log Analytics |
| Infrastructure | Terraform | Terraform |

### Cloud deployment flow

The deployment process is shared at a high level:

```text
Developer change
  -> GitHub repository
  -> GitHub Actions
  -> Automated tests and quality checks
  -> Docker image build
  -> Cloud container registry
  -> Terraform plan review
  -> Terraform apply
  -> Cloud application deployment
  -> Health and operational verification
```

The target cloud is selected by the infrastructure directory and deployment workflow. AWS and Azure resource lifecycles remain separate.

### AWS runtime flow

```text
API client
  -> Application Load Balancer
  -> ECS Fargate API task
  -> Amazon RDS PostgreSQL

ECS Fargate API task
  -> Amazon SQS
  -> SQS Dead-Letter Queue when processing fails
  -> ECS Fargate worker task
  -> Amazon RDS PostgreSQL

ECS Fargate API and worker tasks
  -> Amazon ECR for container images
  -> AWS Secrets Manager for secrets
  -> Amazon CloudWatch for logs and monitoring
```

### Azure runtime flow

```text
API client
  -> Container Apps ingress
  -> Container Apps API
  -> Azure Database for PostgreSQL Flexible Server

Container Apps API
  -> Azure Service Bus
  -> Container Apps worker
  -> Azure Database for PostgreSQL Flexible Server

Container Apps API and worker
  -> Azure Container Registry for container images
  -> Azure Key Vault for secrets
  -> Azure Monitor and Log Analytics for logs and monitoring
```

### Infrastructure ownership

| Area | Local | AWS | Azure |
|---|---|---|---|
| Application runtime | Docker Compose | ECS Fargate | Azure Container Apps |
| Database | Local PostgreSQL or Docker PostgreSQL | Amazon RDS PostgreSQL | Azure Database for PostgreSQL Flexible Server |
| Queue | Local queue adapter | Amazon SQS | Azure Service Bus |
| Secrets | `.env` for local development | AWS Secrets Manager | Azure Key Vault |
| Container image | Local Docker image | Amazon ECR | Azure Container Registry |
| Infrastructure code | Not required | `infra/environments/dev/` | `infra/environments/azure/dev/` |
| Observability | Docker logs | CloudWatch | Azure Monitor and Log Analytics |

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

The project deliberately uses a Python backend and managed cloud services. It does not require a separate frontend, Kubernetes cluster, or a collection of independently deployed microservices.

---

## 4. Application design

### API and domain services

FastAPI exposes the application's HTTP interface.

Domain logic is separated into services for:

- Agricultural operations
- Pricing
- Payments
- Callback processing
- Settlement
- Reconciliation

This separation keeps business rules independent from the infrastructure used to deploy the application.

### Database and migrations

PostgreSQL stores the application's operational and financial records.

SQLAlchemy provides database interaction. Alembic manages schema evolution through versioned migrations.

The database is the system of record for:

- Farmers
- Cooperatives
- Collection centres
- Produce deliveries
- Pricing rules
- Payment instructions
- Provider callbacks
- Outbox events
- Settlement journals
- Reconciliation results
- Worker processing history

### Payment lifecycle

Payment processing models submission outcomes and later provider callbacks.

The simulated provider makes it possible to exercise payment state transitions without connecting to a real payment gateway.

The callback flow is:

```text
Payment instruction created
  -> Payment submitted to simulated provider
  -> Submission result stored
  -> Provider callback received
  -> Callback validated
  -> Payment state updated
  -> Duplicate callback checked
  -> Financial effect applied once
  -> Outbox event recorded
```

Callback processing accounts for repeated or untrusted events. Idempotent financial effects prevent duplicate event delivery from creating duplicate financial outcomes.

### Transactional outbox

The transactional outbox pattern connects database transactions to asynchronous messaging.

The application does not depend on a database update and queue publication succeeding as one distributed transaction.

Instead, it follows this sequence:

```text
1. Update business records.
2. Record an outbox event in the same database transaction.
3. Commit the transaction.
4. Read pending outbox events.
5. Publish each event through the selected queue adapter.
6. Mark successfully published events.
7. Retry events that could not be published.
```

This design supports reliable event publication and recovery from temporary messaging failures.

### Queue abstraction

The worker is designed around a queue backend abstraction.

Supported backends include:

| Environment | Queue backend |
|---|---|
| Local development and testing | Local queue |
| AWS | Amazon SQS |
| Azure | Azure Service Bus |

The queue adapter handles provider-specific messaging operations. Worker business logic remains independent of the selected cloud queue.

### Worker processing

The worker processes queued events and records processing history.

The design accounts for:

- Retryable failures
- Message completion
- Duplicate delivery
- Processing history
- Dead-letter handling
- Idempotent financial effects

The system does not claim exactly-once message delivery. It makes financial effects safe when a message is delivered more than once.

### Settlement journals and reconciliation

Settlement journals preserve financial history and record balanced accounting entries.

Posted journal entries should not be silently overwritten. Corrections should use reversal entries so that the original financial history remains auditable.

Reconciliation checks for inconsistencies between payment records and settlement records.

Examples of reconciliation checks include:

- A confirmed payment without a settlement record
- A settlement obligation without a payment instruction
- A payment amount that differs from the expected settlement amount
- A payment record with no matching provider reference
- An event that was delivered more than once
- A failed worker event that requires manual review

---

## 5. Cloud implementation: AWS

The AWS environment is maintained separately under:

```text
infra/environments/dev/
```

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

### AWS runtime responsibilities

| AWS resource | Responsibility |
|---|---|
| Application Load Balancer | Receives HTTP traffic and forwards requests to the API service |
| ECS API task | Runs the FastAPI application |
| ECS worker task | Processes asynchronous events |
| Amazon ECR | Stores application container images |
| Amazon RDS PostgreSQL | Stores operational and financial records |
| Amazon SQS | Delivers background processing events |
| SQS Dead-Letter Queue | Holds messages that exceed retry limits |
| AWS Secrets Manager | Stores runtime secrets |
| Amazon CloudWatch | Stores logs and supports monitoring |
| Amazon S3 | Provides the foundation for future archive storage |

### AWS request and worker flow

```text
HTTP client
  -> Application Load Balancer
  -> ECS Fargate API task
  -> Amazon RDS PostgreSQL

ECS Fargate API task
  -> Transactional outbox record in Amazon RDS PostgreSQL
  -> Amazon SQS
  -> ECS Fargate worker task
  -> Amazon RDS PostgreSQL

ECS API and worker tasks
  -> AWS Secrets Manager
  -> Amazon CloudWatch
```

### AWS network design

The development environment uses a VPC with public and private subnet tiers.

| Network area | Resource placement |
|---|---|
| Public subnets | Application Load Balancer and development ECS tasks |
| Private database subnets | Amazon RDS PostgreSQL |
| Application security group | Restricts inbound application traffic to the load balancer security group |
| Database security group | Allows database traffic only from approved application resources |

For the cost-conscious development design, ECS tasks use public subnets with public IP assignment. Their security group restricts inbound application traffic to the load balancer security group.

This avoids the cost of a NAT Gateway in the development environment. It is a development trade-off and is not a production network recommendation.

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

```text
infra/environments/azure/dev/
```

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

### Azure runtime responsibilities

| Azure resource | Responsibility |
|---|---|
| Container Apps ingress | Receives HTTP traffic |
| Container Apps API | Runs the FastAPI application |
| Container Apps worker | Processes asynchronous events |
| Azure Container Registry | Stores application container images |
| PostgreSQL Flexible Server | Stores operational and financial records |
| Azure Service Bus | Delivers background processing events |
| Azure Key Vault | Stores runtime secrets |
| Managed Identity | Provides application identity without embedded long-lived credentials |
| Log Analytics | Stores application and worker logs |
| Azure Monitor | Supports monitoring and operational visibility |

### Azure request and worker flow

```text
HTTP client
  -> Container Apps ingress
  -> Container Apps API
  -> Azure Database for PostgreSQL Flexible Server

Container Apps API
  -> Transactional outbox record in PostgreSQL
  -> Azure Service Bus
  -> Container Apps worker
  -> Azure Database for PostgreSQL Flexible Server

Container Apps API and worker
  -> Azure Key Vault
  -> Managed Identity
  -> Azure Monitor and Log Analytics
```

### Azure networking and identity

The Azure environment uses a VNet with dedicated subnets for Container Apps and PostgreSQL.

PostgreSQL is configured for private networking rather than public database access.

Managed Identity provides an application identity for accessing supported Azure services without embedding long-lived credentials in application configuration.

GitHub federation is configured for the `azure-migration` branch. GitHub Actions can use an identity-based authentication path without storing an Azure client secret.

### Azure deployment status and verification

The development infrastructure, container images, API application, worker application, and database migration job have been provisioned.

The API OpenAPI document and documentation endpoints returned HTTP 200 during deployment verification.

The worker resource was provisioned successfully. Its runtime message processing still requires independent verification through application and worker logs.

### Azure Terraform validation

```bash
cd ~/Documents/AgriFlow

terraform -chdir=infra/environments/azure/dev fmt -check -recursive
terraform -chdir=infra/environments/azure/dev validate
```

The Azure deployment is separate from the existing AWS environment. Azure changes should not silently replace or destroy AWS resources.

---

## 7. Local development

### Prerequisites

- Python 3.12 or a compatible version supported by the project
- uv
- PostgreSQL, or Docker and Docker Compose
- Git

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

Update the local values required by the application.

Do not commit `.env` or place real credentials in source control.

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

Automated tests cover application behaviour, integrations, and important financial workflows.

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

The project should pass its automated tests, static checks, and infrastructure validation before changes are committed or deployed.

---

## 9. CI/CD and infrastructure workflow

The project uses GitHub Actions for automated development workflows and cloud deployment integration.

Terraform manages infrastructure instead of manually creating and maintaining individual cloud resources.

### General deployment process

1. Make and review application changes.
2. Run automated tests and code-quality checks.
3. Build container images.
4. Publish images to the appropriate cloud registry.
5. Review Terraform changes and the execution plan.
6. Apply infrastructure changes in the intended environment.
7. Deploy or update the application.
8. Verify API availability and database connectivity.
9. Verify worker operation through logs and message processing checks.
10. Inspect operational health.

AWS and Azure use separate infrastructure roots, credentials, and cloud resource configurations.

GitHub OIDC and Azure federated identity avoid the need to store long-lived cloud deployment credentials in GitHub repository secrets where federation is supported.

See [CI/CD and AWS OIDC](docs/ci-cd.md) for the existing pipeline implementation.

---

## 10. Security and operational controls

Security and reliability are part of the application design and deployment design.

Key controls include:

- Environment-based configuration
- Separation of application and infrastructure configuration
- Private database networking in cloud environments
- Managed identities or IAM roles for cloud resource access
- GitHub OIDC federation for supported deployment workflows
- Secret storage through the relevant cloud secret-management service
- Queue-based asynchronous processing
- Dead-letter handling for failed SQS messages
- Idempotent processing of financial effects
- Callback validation and duplicate-event controls
- Auditable settlement journal entries
- Terraform plan review before infrastructure changes are applied

### Cost and state management

Cloud resources can incur charges even when application traffic is low.

Development environments use cost-conscious service choices where practical. Resource usage and account credits should be checked before deployment.

Terraform state contains infrastructure metadata and may contain sensitive values. It must be protected and must not be committed to Git.

Generated Terraform plans, local variable files, credentials, and environment files must also remain outside source control.

See the following documents:

- [Cloud security](docs/cloud-security.md)
- [Terraform provisioning](docs/terraform.md)
- [Operations runbook](docs/operations-runbook.md)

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

The existing `docs/architecture.mmd` and `docs/architecture.png` files may be retained as optional design artifacts. The README architecture documentation does not depend on them rendering successfully.

---

## 12. Engineering decisions and scope

AgriFlow prioritises a focused and maintainable backend over unnecessary technology complexity.

The main engineering decisions are:

- Use a modular Python application instead of unnecessary microservices.
- Use PostgreSQL as the relational system of record.
- Use a transactional outbox for reliable asynchronous event publication.
- Use a queue abstraction to support different cloud messaging services.
- Use idempotent financial processing instead of assuming exactly-once delivery.
- Preserve financial history through journals and reversal entries.
- Use Terraform for repeatable infrastructure provisioning.
- Use managed cloud services instead of self-managed infrastructure where appropriate.
- Keep AWS and Azure environments separate to demonstrate portability without coupling their resource lifecycles.

See [ADR 0001: Focused Portfolio Scope](docs/architecture-decisions/0001-focused-portfolio-scope.md).

---

## 13. Known limitations

AgriFlow is an engineering portfolio project, not a production financial platform.

The following boundaries apply:

- The payment provider is simulated. No real money is transferred.
- Production payment-provider integration and authentication require additional work.
- Production API authentication and authorisation require further hardening.
- The S3 archive foundation does not yet include a complete application-level event archival writer.
- Cloud deployment does not automatically establish production readiness.
- Azure worker runtime processing requires independent log and operational verification.
- Production network hardening, monitoring thresholds, recovery procedures, and operational testing require further validation.
- Cloud availability, service quotas, permissions, and costs depend on the target account and region.

The project distinguishes implemented application behaviour from provisioned infrastructure and capabilities that require operational verification.

---

## 14. Documentation

| Document | Description |
|---|---|
| [Architecture decisions](docs/architecture-decisions/0001-focused-portfolio-scope.md) | Project scope and engineering decisions |
| [AWS foundations](docs/aws-foundations.md) | AWS networking and infrastructure foundations |
| [AWS deployment](docs/aws-application-deployment.md) | AWS application deployment |
| [Terraform](docs/terraform.md) | Infrastructure provisioning and state management |
| [CI/CD](docs/ci-cd.md) | GitHub Actions and AWS OIDC |
| [Cloud security](docs/cloud-security.md) | IAM, messaging, secrets, and security |
| [Containers](docs/containers.md) | Local Docker development |
| [Environment](docs/environment.md) | Development environment |
| [Operations runbook](docs/operations-runbook.md) | Operational checks and recovery procedures |
| [Final evaluation](docs/final-evaluation.md) | Implementation status and engineering evaluation |
| [Infrastructure guide](infra/README.md) | Terraform environment organisation |

---

## 15. Project status

AgriFlow has an implemented application workflow, automated tests, container packaging, and separate AWS and Azure infrastructure configurations.

The Azure development environment has been provisioned. The API deployment has been verified through HTTP documentation endpoints. Worker runtime processing requires further verification.

The AWS implementation is maintained separately and should be evaluated against the deployment and operational evidence in its documentation.

The project should be assessed on its engineering decisions, application behaviour, infrastructure design, security boundaries, and verification evidence.

---

## License

See [LICENSE](LICENSE).
