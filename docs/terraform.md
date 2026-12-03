
# Terraform Provisioning

Terraform infrastructure is maintained under `infra/environments/dev`, with reusable modules under `infra/modules`.

The development environment provisions:

- VPC and subnet tiers
- Internet gateway and route tables
- ECR repositories
- RDS PostgreSQL
- ECS Fargate API and worker services
- Application Load Balancer
- SQS and dead-letter queue
- Secrets Manager integration
- CloudWatch logs, dashboard and alarms
- Optional GitHub Actions OIDC role

## Initial validation

From the repository root:

```bash
terraform fmt -check -recursive infra

terraform -chdir=infra/environments/dev init -backend=false

terraform -chdir=infra/environments/dev validate
```

## Development variables

Copy the example:

```bash
cd infra/environments/dev

cp terraform.tfvars.example terraform.tfvars
```

Review the AWS region, availability zones, subnet CIDRs and allowed ALB ingress CIDRs.

The ALB ingress list is empty by default. Add a trusted public IP in CIDR notation before applying.

## Development network trade-off

ECS tasks use public subnets with public IP assignment to avoid NAT Gateway charges.

The application security group accepts inbound API traffic only from the ALB security group. RDS remains private.

A production network should use private ECS subnets with controlled outbound access through NAT or appropriate VPC endpoints.

## State management

Terraform state must be protected and must never be committed.

The repository includes `backend.hcl.example` as a design template. A real remote state bucket must be created with encryption, versioning, access controls and a documented ownership and teardown plan before remote state is enabled.

Commit `.terraform.lock.hcl` after provider initialization. Do not commit `.terraform/`, state files or plans.

## Image delivery

The ECR module creates separate API and worker repositories with immutable tags and scan-on-push enabled.

Use Git commit SHA tags rather than relying on `latest`.

## Apply checkpoint

Do not run `terraform apply` until:

1. The AWS account and region are confirmed.
2. AWS Educate permissions and service availability are confirmed.
3. A budget and cost limit are understood.
4. The plan has been reviewed.
5. A teardown procedure is documented.

The development RDS instance, ECS tasks, ALB and related services can incur charges. Confirm the account's actual pricing and credits before provisioning.
