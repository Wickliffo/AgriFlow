
# AWS Application Deployment

## Architecture

The AWS development environment provisions:

- Amazon RDS PostgreSQL
- Amazon ECS Fargate API service
- Amazon ECS Fargate worker service
- Amazon ECR repositories for API and worker images
- Application Load Balancer
- Amazon SQS standard queue and dead-letter queue
- AWS Secrets Manager integration
- Amazon CloudWatch log groups and alarms

The application uses the simulated payment provider. No real-money transfers or production payment-provider integration are claimed.

## Database

RDS PostgreSQL is deployed in private database subnets and is not publicly accessible.

RDS manages its master password through its managed Secrets Manager secret. ECS receives the database password through its execution role. The application constructs its PostgreSQL connection URL from the database host, port, name, username and injected password.

Database migrations must complete before the API and worker services start.

## Network design

The development configuration places ECS tasks in public subnets with public IP assignment to avoid NAT Gateway charges.

The ECS application security group allows inbound API traffic only from the ALB security group. RDS remains in private database subnets and accepts PostgreSQL connections only from the application security group.

This is a cost-conscious development trade-off. A production deployment should use private application subnets with controlled egress through NAT or appropriate VPC endpoints.

The ALB has no allowed client CIDRs by default. Configure a trusted CIDR before applying.

HTTP is available only for development when no ACM certificate is configured. When a certificate is supplied, HTTP redirects to HTTPS.

## Queue processing

The worker uses the SQS standard queue. Standard SQS delivery is at-least-once and messages may be duplicated or reordered.

The application therefore uses event processing history and idempotent journal references to protect financial effects.

Messages that repeatedly fail are handled by the SQS redrive policy and become visible in the DLQ.

## Deployment sequence

1. Validate the AWS account, region, permissions and budget.
2. Build and push API and worker images to ECR.
3. Apply the reviewed Terraform configuration.
4. Confirm that RDS, SQS, Secrets Manager, ECS and ALB resources are available.
5. Confirm that the RDS-managed secret is accessible to ECS.
6. Run the Alembic migration task.
7. Start the API and worker services.
8. Verify API readiness, worker logs, queue metrics and reconciliation.

The GitHub Actions workflow registers new ECS task definitions with the commit-specific image tags before updating the services.

## Limitations

The S3 archive bucket is provisioned as infrastructure foundation only. The application does not currently archive event payloads to S3.

The development environment is not a production payment platform. Authentication, provider-specific callback verification, production TLS configuration and a complete operational approval process remain deployment requirements.
