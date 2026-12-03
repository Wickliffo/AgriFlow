# AgriFlow Infrastructure

Terraform is organized by environment and reusable module. The current code provides the development VPC, subnet tiers, route tables, optional NAT, and ALB/application/database security groups.

The infrastructure intentionally separates public ingress from private application and database tiers. Later batches add ECR, RDS, ECS, ALB listeners, SQS, Secrets Manager, S3, and CloudWatch resources.

Before applying any environment:

1. Confirm the AWS region and budget.
2. Configure an AWS identity outside Git.
3. Review the plan.
4. Confirm whether NAT gateways and other billable resources are necessary.
5. Record teardown steps and verify them after testing.
