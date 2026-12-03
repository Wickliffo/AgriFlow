<!-- Batch 13 — AWS application deployment guide -->
# AWS Application Deployment

The application deployment layer provisions a private RDS PostgreSQL instance, an ECS Fargate cluster, independent API and worker task definitions/services, ECR-backed images, CloudWatch log groups, and an internet-facing ALB. The worker has no load balancer target and no public endpoint. RDS is placed in the private database subnets and is reachable only from the application security group.

The development configuration uses RDS-managed master-password storage and a Secrets Manager reference for the `DATABASE_URL` task-definition secret. Populate the created secret through an approved secret-management workflow before starting ECS tasks.

The ALB currently uses HTTP for a low-cost development path. HTTPS and an ACM certificate are a later hardening step; do not expose a real production deployment over HTTP.

Before applying, build and push immutable API and worker images to the ECR URLs output by Terraform, populate the database URL secret, and confirm that the account, region, budget, and teardown plan are correct.
