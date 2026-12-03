
# Cloud Messaging and Security

## Messaging

The cloud event path uses an encrypted SQS standard queue with a dead-letter queue and a redrive policy.

SQS standard queues provide at-least-once delivery. Duplicate and out-of-order messages are possible. AgriFlow uses event IDs and database-backed processing history to make repeated processing safe.

The worker acknowledges an SQS message only after its database transaction succeeds. Failed messages remain unacknowledged and are handled through the queue visibility timeout and redrive policy.

## Database credentials

RDS manages its master password in Secrets Manager.

The ECS execution role is allowed to retrieve the RDS-managed secret. The password is injected into the container as `DB_PASSWORD`. The application constructs its database connection URL at runtime.

Database credentials must never be embedded in images, task-definition environment values, source files or Git-tracked Terraform variable files.

## IAM

The ECS task role is limited to the application queue operations.

The ECS execution role handles image retrieval, log delivery and secret retrieval.

The GitHub Actions role uses OIDC rather than long-lived AWS access keys. Its trust policy restricts the repository and branch.

## Network controls

RDS is private and accepts PostgreSQL traffic only from the application security group.

The development deployment places ECS tasks in public subnets to avoid NAT Gateway charges. The application security group permits inbound API traffic only from the ALB security group.

The ALB has no client CIDR access by default. Add a trusted client CIDR before applying.

This network design is intended for a restricted development environment, not production.

## S3

The S3 archive bucket has public access blocked, server-side encryption and a lifecycle policy.

The current application does not yet write event archives to S3. No production archival capability is claimed.

## Operational monitoring

CloudWatch resources monitor DLQ visibility, API errors, queue age and ECS running task count.

Review alarms and logs during any failure-injection or recovery exercise. Never copy real financial or personal information into test fixtures or incident reports.
