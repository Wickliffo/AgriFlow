# AgriFlow Infrastructure

This directory contains the infrastructure-as-code configurations for deploying AgriFlow to AWS and Microsoft Azure.

Both environments deploy the same Python application but use their respective managed cloud services. Their Terraform configurations and resource lifecycles are independent.

## 1. Infrastructure layout

```text
infra/
├── environments/
│   ├── dev/                 # AWS development environment
│   └── azure/
│       └── dev/             # Azure development environment
└── modules/
    ├── ecr/                 # AWS container registry module
    └── network/             # AWS networking module
```

Each environment is a separate Terraform root configuration.

The AWS reusable modules are not implicitly shared with Azure. Azure resources are defined in the Azure environment configuration.

## 2. Architecture comparison

| Responsibility | AWS | Azure |
|---|---|---|
| Application compute | ECS Fargate | Azure Container Apps |
| Container registry | Amazon ECR | Azure Container Registry |
| PostgreSQL | Amazon RDS | Azure Database for PostgreSQL Flexible Server |
| Messaging | Amazon SQS | Azure Service Bus |
| Dead-letter handling | SQS DLQ | Service Bus dead-letter subqueue |
| Secrets | AWS Secrets Manager | Azure Key Vault |
| Application identity | IAM task roles | Managed Identity |
| Network | VPC | Virtual Network |
| HTTP entry point | Application Load Balancer | Container Apps ingress |
| Monitoring | CloudWatch | Azure Monitor and Log Analytics |
| Infrastructure | Terraform | Terraform |
| CI/CD identity | GitHub OIDC with IAM | GitHub federation with Microsoft Entra ID |

## 3. AWS development environment

Location:

`infra/environments/dev/`

The AWS configuration provisions the development infrastructure, including:

- VPC and subnet tiers
- Internet gateway and routing
- ECR repositories
- RDS PostgreSQL
- ECS Fargate API and worker services
- Application Load Balancer
- SQS queue and dead-letter queue
- Secrets Manager integration
- S3 archive foundation
- CloudWatch monitoring resources
- Optional GitHub Actions OIDC role

### AWS network design

RDS is placed in private database subnets.

The cost-conscious development configuration places ECS tasks in public subnets with public IP assignment. Their security group restricts inbound application traffic to the load balancer security group.

This avoids NAT Gateway charges but is a development trade-off, not a production network recommendation.

The load balancer has no allowed client CIDRs by default. Configure a trusted CIDR before enabling access.

### AWS validation

From the repository root:

```bash
terraform fmt -check -recursive infra

terraform -chdir=infra/environments/dev init -backend=false

terraform -chdir=infra/environments/dev validate
```

Further guidance:

- [AWS foundations](../docs/aws-foundations.md)
- [AWS application deployment](../docs/aws-application-deployment.md)
- [Terraform provisioning](../docs/terraform.md)
- [CI/CD and AWS OIDC](../docs/ci-cd.md)

## 4. Azure development environment

Location:

`infra/environments/azure/dev/`

The Azure configuration provisions a separate development environment.

It includes:

- Resource group
- Virtual Network and delegated subnets
- Private PostgreSQL Flexible Server connectivity
- Azure Container Registry
- Azure Container Apps environment
- API Container App
- Worker Container App
- Azure Service Bus namespace and queue
- Key Vault
- User-assigned Managed Identity
- Azure role assignments
- Log Analytics workspace
- GitHub federated identity credential
- Database migration job

### Azure networking

The environment separates Container Apps and PostgreSQL networking.

PostgreSQL uses private networking and is not configured for public database access.

Container Apps use the configured virtual network integration and application ingress.

### Azure identity

The application uses Managed Identity for supported Azure service access.

The GitHub deployment identity uses federation with Microsoft Entra ID. The configured subject restricts authentication to the designated repository and branch.

This avoids relying on a long-lived Azure client secret for the federated deployment path.

### Azure deployment variables

The Azure environment uses Terraform variables for deployment configuration.

Important variables include:

| Variable | Purpose |
|---|---|
| `subscription_id` | Azure subscription identifier |
| `location` | Azure deployment region |
| `environment` | Environment name |
| `postgres_sku` | PostgreSQL compute tier |
| `postgres_storage_mb` | PostgreSQL storage allocation |
| `servicebus_sku` | Service Bus tier |
| `api_image_tag` | API container image tag |
| `worker_image_tag` | Worker container image tag |
| `github_repository` | GitHub repository for federation |
| `github_branch` | Branch allowed to federate |
| `deploy_container_apps` | Controls application resource deployment |

The checked-in variable defaults are intended as configuration defaults, not a substitute for reviewing deployment-specific values.

### Azure validation

```bash
terraform -chdir=infra/environments/azure/dev fmt -check -recursive

terraform -chdir=infra/environments/azure/dev validate
```

Before planning or applying, authenticate with Azure CLI and select the intended subscription.

For the subscription ID variable:

```bash
export TF_VAR_subscription_id="$(az account show --query id -o tsv)"
```

Review the plan before applying:

```bash
terraform -chdir=infra/environments/azure/dev plan
```

Apply only after reviewing the proposed resource changes:

```bash
terraform -chdir=infra/environments/azure/dev apply
```

The application deployment configuration depends on container images being available in ACR before the Container Apps resources are deployed.

## 5. Deployment workflow

The general workflow for either cloud is:

1. Validate application code and tests.
2. Build the API and worker container images.
3. Publish images to the target cloud registry.
4. Authenticate using the intended deployment identity.
5. Initialise the appropriate Terraform environment.
6. Review the Terraform plan.
7. Apply infrastructure changes.
8. Run database migrations.
9. Deploy or update application services.
10. Verify API endpoints, database connectivity, queue access and worker operation.
11. Inspect logs and monitoring.
12. Record deployment evidence.

AWS and Azure deployments must be executed from their respective Terraform directories.

Do not run Terraform from a parent directory containing multiple environment configurations.

## 6. State, secrets and cost controls

Terraform state and generated plans must not be committed to source control.

Keep the following local or in an appropriately protected state backend:

- `terraform.tfstate`
- `terraform.tfstate.backup`
- `*.tfplan`
- `*.tfvars`
- `.terraform/`
- Credentials and secret values
- Local `.env` files

The provider lock file `.terraform.lock.hcl` should be committed to preserve provider selections and checksums.

Before applying infrastructure:

1. Verify the cloud account and subscription.
2. Verify the selected region.
3. Review resource additions, modifications and deletions.
4. Check service availability and permissions.
5. Estimate costs and available credits.
6. Confirm networking and access restrictions.
7. Protect the Terraform state.
8. Understand how to destroy resources when they are no longer needed.

Cloud resources can incur charges independently of application traffic. Monitor usage and remove development resources when they are no longer required.

## 7. Implementation boundaries

- AWS and Azure are separate deployment environments.
- Deploying one environment must not implicitly modify the other.
- The application uses a queue abstraction to support different messaging providers.
- Payment processing remains simulated.
- S3 is provisioned as an archive foundation; a complete application-level archival writer is not implemented.
- Infrastructure provisioning does not by itself establish application or worker runtime health.
- Production readiness requires additional security, availability, recovery and operational validation.

See the root [AgriFlow README](../README.md) for the complete application architecture and project overview.
