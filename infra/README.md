
# AgriFlow Infrastructure

Terraform is organised by environment and reusable modules.

The development environment provisions:

- VPC and subnet tiers
- Internet gateway and route tables
- ECR repositories
- RDS PostgreSQL
- ECS Fargate API and worker services
- Application Load Balancer
- SQS and dead-letter queue
- Secrets Manager integration
- S3 archive foundation
- CloudWatch logs, alarms and dashboard
- Optional GitHub Actions OIDC role

## Network design

RDS is placed in private database subnets.

For the cost-conscious development environment, ECS tasks use public subnets with public IP assignment. Their security group accepts inbound API traffic only from the ALB security group.

This avoids NAT Gateway charges. It is a development trade-off, not a production network recommendation.

The ALB has no allowed client CIDRs by default. Configure a trusted CIDR before applying.

## Validation

```bash
terraform fmt -check -recursive infra

terraform -chdir=infra/environments/dev init -backend=false

terraform -chdir=infra/environments/dev validate
```

## Apply requirements

Before applying:

1. Confirm the AWS account and region.
2. Confirm AWS Educate service and IAM permissions.
3. Review the Terraform plan.
4. Confirm available credits and expected charges.
5. Restrict ALB ingress.
6. Protect Terraform state.
7. Document resource teardown.

Never commit Terraform state, generated plans, credentials or secret values.

## Implementation boundaries

The S3 bucket is provisioned as a foundation. The application does not currently archive event payloads to S3.

The cloud environment is not considered deployed until the ECS services, database, queue, load balancer and application health checks have been verified in the target account.
